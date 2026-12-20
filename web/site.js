const $ = (id) => document.getElementById(id);
const staff = location.pathname === "/desk";
const slot = staff ? "deskToken" : "caseToken";
const form = $(staff ? "login" : "request");
const panel = $("panel");
let busy = false,
  timer,
  last = "";
const area = { SKK: "Sarai Kale Khan", AV: "Anand Vihar" };
const time = (t) =>
  new Date(t).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata" }) +
  " IST";
const left = (d, end) =>
  Math.max(0, Math.ceil((Date.parse(end) - Date.parse(d.server_time)) / 1000));
function summary(n) {
  return (
    area[n.area] +
    " · " +
    n.group +
    " · " +
    n.people +
    (n.people === 1 ? " person" : " people") +
    (n.step_free ? " · Step-free" : "")
  );
}
function render(d) {
  if (staff) {
    return (
      "<h2>" +
      d.label +
      " · " +
      d.available +
      " available</h2>" +
      (d.offers
        .map(
          (o) =>
            '<div class="card"><b>' +
            summary(o) +
            "</b><p>Respond within " +
            left(d, o.expires_at) +
            's</p><div class="row"><button data-id="' +
            o.offer_id +
            '" value="accept">Accept</button><button class="secondary" data-id="' +
            o.offer_id +
            '" value="decline">Decline</button></div></div>',
        )
        .join("") || "<p>No pending requests. Listening for updates…</p>") +
      '<button class="secondary" value="reset">Switch desk</button>'
    );
  }
  const titles = {
    confirmed: "Request accepted",
    waiting: "Waiting for a reply",
    cancelled: "Request cancelled",
    exhausted: "No shelter confirmed",
  };
  const waiting = d.state === "waiting";
  return (
    "<h2>" +
    titles[d.state] +
    "</h2><p>" +
    summary(d) +
    "</p>" +
    d.history
      .map(
        (o) =>
          '<div class="card"><b>' +
          o.label +
          "</b> · <strong>" +
          o.outcome +
          "</strong><br>" +
          (o.decided_at
            ? time(o.decided_at)
            : "Trying for " + left(d, o.expires_at) + "s") +
          "</div>",
      )
      .join("") +
    (d.state === "exhausted"
      ? "<p>All suitable desks have been tried.</p>"
      : "") +
    (waiting
      ? '<button class="secondary" value="cancel">Cancel request</button>'
      : '<button value="reset">New request</button>')
  );
}
async function send(path, body) {
  const token = sessionStorage[slot];
  const res = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      [staff ? "X-Desk-Key" : "X-Request-Key"]: token,
      "Content-Type": "application/json",
    },
    body: body ? JSON.stringify(body) : undefined,
    signal: AbortSignal.timeout(7000),
  });
  const data = await res.json();
  if (!res.ok) {
    if (res.status === 401 || res.status === 404 || res.status === 422) reset();
    throw new Error(
      typeof data.detail === "string" ? data.detail : "Check your details",
    );
  }
  return data;
}
function reset() {
  clearTimeout(timer);
  delete sessionStorage[slot];
  delete sessionStorage.pending;
  panel.hidden = true;
  last = "";
  form.reset();
  form.hidden = false;
  if (!staff) {
    form.elements.people.disabled = false;
    $("feedback").textContent = "";
    form.querySelector("details").open = false;
  }
}
async function refresh(action, id) {
  if (busy) return;
  clearTimeout(timer);
  busy = true;
  let again = true;
  try {
    if (action === "cancel") await send("requests/current/cancel", {});
    if (id) await send("offers/" + id + "/decision", { decision: action });
    let d;
    if (!staff && sessionStorage.pending) {
      d = await send("requests", JSON.parse(sessionStorage.pending));
      delete sessionStorage.pending;
    } else d = await send(staff ? "desk" : "requests/current");
    $("error").textContent = "";
    form.hidden = true;
    panel.hidden = false;
    const html = render(d);
    if (last !== html) panel.innerHTML = last = html;
    again = staff || d.state === "waiting";
  } catch (err) {
    $("error").textContent =
      err.message + (sessionStorage[slot] ? " · refreshing status…" : "");
  } finally {
    busy = false;
    if (again && sessionStorage[slot]) timer = setTimeout(refresh, 2000);
  }
}
panel.onclick = (e) => {
  if (busy || e.target.tagName !== "BUTTON") return;
  if (e.target.value === "reset") reset();
  else refresh(e.target.value, e.target.dataset.id);
};
if (staff) {
  $("heading").textContent = "Shelter desk";
  $("scope").hidden = true;
  $("home").href = "/";
  $("home").textContent = "Find shelter";
  document.querySelector('a[href="/desk"]').hidden = true;
  $("request").hidden = true;
} else {
  form.elements.group.onchange = () => {
    const single = form.elements.group.value === "individual";
    form.elements.people.disabled = single;
    if (single) form.elements.people.value = 1;
  };
}
form.onsubmit = (e) => {
  e.preventDefault();
  if (busy) return;
  const f = form.elements;
  if (staff) sessionStorage[slot] = f.key.value.trim();
  else {
    sessionStorage[slot] = crypto.randomUUID();
    sessionStorage.pending = JSON.stringify({
      group: f.group.value,
      area: f.area.value,
      people: +f.people.value,
      step_free: f.step.checked,
      consent: f.consent.checked,
    });
  }
  form.hidden = true;
  refresh();
};
form.hidden = !!sessionStorage[slot];
if (form.hidden) refresh();
async function suggest(hosted) {
  const text = $("phrase").value.trim();
  if (!text) { $("phrase").focus(); return; }
  const msg = $("feedback");
  $("hint").disabled = true;
  msg.textContent = "Checking your description…";
  async function draft(hosted) {
    const r = await fetch("/api/draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, hosted }),
      signal: AbortSignal.timeout(27000),
    });
    if (!r.ok) throw Error();
    return r.json();
  }
  try {
    const { fields } = await (hosted ? draft(true).catch(() => draft(false)) : draft(false));
    if (form.hidden || $("phrase").value.trim() !== text) {
      msg.textContent = "";
      return;
    }
    const f = form.elements;
    f.consent.checked = false;
    f.area.value = fields.area || "";
    f.group.value = fields.group || "";
    f.area.required = f.group.required = true;
    f.people.disabled = false;
    f.people.value = fields.people || "";
    if (fields.group === "individual" && fields.people === 1)
      f.group.onchange();
    const questions = [
      !fields.area && "Which landmark is nearest?",
      !fields.group && "Is this for a family or one individual?",
      !fields.people && "How many people need shelter?",
    ].filter(Boolean);
    msg.textContent = questions.length
      ? questions.join(" ")
      : "Review the details below.";
  } catch {
    msg.textContent = "Please fill in the form below.";
  } finally {
    $("hint").disabled = false;
  }
}

if (!staff) {
  let hosted = false;
  $("hint").onclick = () => suggest(hosted);
  fetch("/api/options")
    .then((res) => res.json())
    .then(({ intake_enabled, provider }) => {
      if (!intake_enabled || $("phrase").value) return;
      $("privacy").textContent = (provider === "groq" ? "Groq" : "Amazon Bedrock") +
        " processes your description. Leave out names and phone numbers.";
      $("privacy").hidden = false;
      hosted = true;
    })
    .catch(() => {});
}
