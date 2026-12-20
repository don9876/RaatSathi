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
function duration(seconds) {
  return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
}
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
            duration(left(d, o.expires_at)) +
            '</p><div class="row"><button data-id="' +
            o.offer_id +
            '" value="accept">Accept</button><button class="secondary" data-id="' +
            o.offer_id +
            '" value="decline">Decline</button></div></div>',
        )
        .join("") || "<p>No pending requests. Listening for updates…</p>") +
      '<button class="secondary" value="reset">Switch desk</button>'
    );
  }
  const waiting = d.state === "waiting";
  const current = d.history.at(-1);
  const next = d.upcoming[0];
  const title = {
    confirmed: "Request accepted",
    cancelled: "Request cancelled",
    exhausted: d.history.length
      ? "No desk accepted yet"
      : "No space for this group",
    waiting: "Waiting for a reply",
  }[d.state];
  const past = d.history.filter((o) => o.outcome !== "pending");
  const labels = {
    expired: "No reply · expired",
    declined: "Declined",
    unavailable: "Filled up",
    accepted: "Accepted",
  };
  return (
    `<h2>${title}</h2><p>${summary(d)}</p>` +
    (waiting
      ? `<div class="active">
       <div class="line"><b>${current.label}</b><strong>${duration(left(d, current.expires_at))}</strong></div>
       <progress max="${Date.parse(current.expires_at) - Date.parse(current.created_at)}" value="${left(d, current.expires_at) * 1000}" aria-label="Time left"></progress>
       ${next ? `Next · ${next.label} if there’s no reply` : "Last matching desk"}
       </div>
       ${next ? `<button value="next" data-id="${current.offer_id}">Move to ${next.label} →</button>` : ""}
       <button class="secondary" value="cancel">Cancel request</button>`
      : "") +
    (past.length
      ? `<h3>Request history</h3>` +
        past
          .map(
            (o) =>
              `<div class="event"><div class="line"><b>${o.label}</b>${labels[o.outcome] || (o === current ? "Cancelled" : "Skipped")}</div>${time(o.decided_at)}</div>`,
          )
          .join("")
      : "") +
    (d.state === "exhausted"
      ? `<p>${past.length ? "No more matching desks remain." : "No desk currently fits your group and access needs."} Call 14461 for assistance.</p><a class="directory" href="/directory">Browse Delhi shelters →</a>`
      : "") +
    (waiting ? "" : '<button value="reset">New request</button>')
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
    preview();
  }
}
async function refresh(action, id) {
  if (busy) return;
  clearTimeout(timer);
  busy = true;
  let again = true;
  try {
    if (action === "cancel") await send("requests/current/cancel", {});
    if (action === "next") await send("requests/current/next/" + id, {});
    else if (id) await send("offers/" + id + "/decision", { decision: action });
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
  if (!text) {
    $("phrase").focus();
    return;
  }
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
    const { fields } = await (hosted
      ? draft(true).catch(() => draft(false))
      : draft(false));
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
    preview();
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

let version = 0;
async function preview() {
  const seq = ++version,
    f = form.elements,
    box = $("matches");
  box.replaceChildren();
  if (
    !f.area.value ||
    !f.group.value ||
    !f.people.value ||
    !f.people.validity.valid
  )
    return;
  try {
    const response = await fetch("/api/matches", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        area: f.area.value,
        group: f.group.value,
        people: +f.people.value,
        step_free: f.step.checked,
        consent: false,
      }),
    });
    if (!response.ok) return;
    const rows = await response.json();
    if (seq !== version) return;
    if (!rows.length) {
      box.textContent =
        "No matching space right now. Call 14461 for assistance.";
      return;
    }
    box.innerHTML =
      `<details><summary>${rows.length} matching ${rows.length === 1 ? "desk" : "desks"} · ${rows[0].label} first</summary>` +
      rows
        .map(
          (r) =>
            `<div class="line"><b>${r.label}</b>${r.km} km · ${r.available} places</div>`,
        )
        .join("") +
      "</details>";
  } catch {
    /* Matching still runs on submission. */
  }
}
if (!staff) {
  form.addEventListener("change", (e) => {
    if (["area", "group", "people", "step"].includes(e.target.name)) preview();
  });
  form.elements.people.oninput = preview;
  preview();
  let hosted = false;
  $("hint").onclick = () => suggest(hosted);
  fetch("/api/options")
    .then((res) => res.json())
    .catch(() => ({}))
    .then(({ intake_enabled, provider, voice_enabled }) => {
      import("./voice.js").then(({ setupVoice }) =>
        setupVoice(form, voice_enabled),
      );
      if (!intake_enabled || $("phrase").value) return;
      $("privacy").textContent =
        (provider === "groq" ? "Groq" : "Amazon Bedrock") +
        " processes your description. Leave out names and phone numbers.";
      $("privacy").hidden = false;
      hosted = true;
    })
    .catch(() => {});
}
