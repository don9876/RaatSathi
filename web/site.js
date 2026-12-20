import { setupVoice } from "./voice.js";
const $ = (id) => document.getElementById(id),
  ss = sessionStorage,
  hi = localStorage.lang === "hi",
  t = (a, b) => (hi ? b : a);
const esc = (s) =>
  String(s)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const put = (id, en, h) => ($(id).textContent = t(en, h));
const directory = location.pathname === "/directory",
  desk = location.pathname === "/desk";
document.documentElement.lang = hi ? "hi" : "en";
$("lang").textContent = t("हिन्दी", "English");
$("lang").onclick = () => {
  localStorage.lang = hi ? "en" : "hi";
  location.reload();
};
$("nav").innerHTML = [
  ["/", t("Find shelter", "आश्रय खोजें")],
  ["/directory", t("Directory", "सूची")],
  ["/desk", t("Caretaker", "प्रबंधक")],
]
  .map(
    ([url, name]) =>
      `<a class="${location.pathname === url ? "active" : ""}" href="${url}">${name}</a>`,
  )
  .join("");
put("help", "Delhi helpline · 14461", "दिल्ली हेल्पलाइन · 14461");
let errorTimer;
function warn(s) {
  $("error").textContent = s;
  clearTimeout(errorTimer);
  errorTimer = setTimeout(() => ($("error").textContent = ""), 5000);
}
async function api(path, body, key) {
  const headers = { "Content-Type": "application/json" };
  if (key) headers[desk ? "X-Desk-Key" : "X-Request-Key"] = key;
  const r = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    body: body ? JSON.stringify(body) : undefined,
    headers,
    signal: AbortSignal.timeout(
      ["guide", "assistant"].includes(path) ? 27000 : 8000,
    ),
  });
  if (!r.ok) {
    const msg = (await r.json()).detail;
    throw Object.assign(
      new Error(
        typeof msg === "string" ? msg : t("Check the form", "जानकारी जाँचें"),
      ),
      { status: r.status },
    );
  }
  return r.json();
}
window.addEventListener("unhandledrejection", () => {
  warn(t("Connection lost. Please reload.", "संपर्क टूट गया। पेज पुनः खोलें।"));
});
const opt = await api("options"),
  areas = Object.fromEntries(opt.areas.map((a) => [a.code, a]));
const areaLabel = (code) => areas[code]?.[hi ? "hi" : "label"] || code;
const startPoint = (code) => areas[code]?.point || code.split(",").map(Number);
const clock = (date, now) => {
  let s = Math.max(0, Math.ceil((Date.parse(date) - Date.parse(now)) / 1000));
  return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
};
const describe = (o) =>
  esc(areaLabel(o.area)) +
  " · " +
  o.people +
  " " +
  t("people", "लोग") +
  (o.step_free ? " · " + t("Step-free", "बिना सीढ़ी") : "");
let timer,
  busy = false,
  rev = 0;
async function inbox(action, id) {
  if (busy) return;
  busy = true;
  clearTimeout(timer);
  try {
    if (action)
      await api(
        "offers/" + id + "/decision",
        { decision: action },
        ss.operator,
      );
    const d = await api("desk", null, ss.operator);
    $("queue").innerHTML =
      `<div class="row"><span class="badge">${d.offers.length} ${t("waiting", "लंबित")}</span>${d.totals ? "<b>" + (d.totals.confirmed || 0) + " " + t("accepted", "स्वीकृत") + "</b>" : esc(d.label)}</div>` +
      (d.offers
        .map(
          (o) =>
            `<section class="card"><div class="event"><b>NS ${o.shelter_id || d.shelter_id} · ${esc(o.label || d.label)}</b><b>${clock(o.expires_at, d.server_time)}</b></div><h3>${o.group === "family" ? t("Family", "परिवार") : t("Individual", "व्यक्ति")} · ${describe(o)}</h3><span>${o.available ?? d.available} ${t("places available", "स्थान उपलब्ध")}</span><div class="row"><button data-act="accept" data-id="${o.offer_id}" class="primary">${t("Accept", "स्वीकार करें")}</button><button data-act="decline" data-id="${o.offer_id}">${t("Decline", "अस्वीकार")}</button></div></section>`,
        )
        .join("") ||
        "<p>" +
          t(
            "No pending requests. This inbox refreshes automatically.",
            "अभी कोई अनुरोध नहीं है। सूची अपने आप अपडेट होगी।",
          ) +
          "</p>");
    $("login").hidden = true;
    $("logout").hidden = false;
  } catch (e) {
    if (e.status === 401) {
      delete ss.operator;
      $("login").hidden = false;
      $("queue").innerHTML = "";
    }
    warn(e.message);
  } finally {
    busy = false;
    if (ss.operator) timer = setTimeout(() => inbox(), 2000);
  }
}
function consoleUI() {
  $("desk").hidden = false;
  $("desk").innerHTML =
    `<div class="heading"><h1>${t("Caretaker inbox", "आश्रय अनुरोध")}</h1><button id="logout" hidden>${t("Sign out", "बाहर निकलें")}</button></div><form class="panel" id="login"><label>${t("Private desk key", "प्रबंधक कुंजी")}<input type="password" required id="secret"></label><button class="primary">${t("Open inbox", "अनुरोध देखें")}</button></form><div id="queue"></div>`;
  $("login").onsubmit = (e) => {
    e.preventDefault();
    ss.operator = $("secret").value.trim();
    $("secret").value = "";
    inbox();
  };
  $("logout").onclick = () => {
    delete ss.operator;
    location.reload();
  };
  $("queue").onclick = (e) => {
    if (e.target.dataset.act) inbox(e.target.dataset.act, e.target.dataset.id);
  };
  if (ss.operator) inbox();
}
let chatting = !directory,
  ready = false,
  subset = null;
function overview() {
  ++rev;
  trip++;
  route?.remove();
  pins.clearLayers();
  origin = null;
  selected = null;
  matches = [];
  rows = [];
  proposal = [];
  subset = null;
  $("review").hidden = true;
  $("consent").checked = false;
  $("submit").disabled = true;
  $("cards").replaceChildren();
  $("more").hidden = true;
  $("filter").hidden = true;
  const points = catalog.records.filter((r) => r.point);
  for (const r of points)
    L.circleMarker(r.point, {
      radius: 6,
      weight: 1,
      color: "white",
      fillColor: "#07685a",
      fillOpacity: 0.9,
    })
      .addTo(pins)
      .bindTooltip(esc(r.label))
      .on("click", () => detail(r.id));
  map.fitBounds(
    points.map((r) => r.point),
    { padding: [15, 15] },
  );
  $("resultTitle").textContent =
    points.length + t(" mapped shelters", " आश्रय नक्शे पर");
  put(
    "legend",
    "Delhi overview · Matches appear after you share your needs.",
    "दिल्ली का नक्शा · जानकारी देने पर विकल्प दिखेंगे।",
  );
}

let proposal = [];
let catalog,
  byId,
  map,
  pins,
  route,
  origin,
  tiles = 0,
  rows = [],
  matches = [],
  selected,
  limit = 8,
  picking = false,
  active = null;
const need = () => ({
  area: $("area").value,
  people: +$("people").textContent,
  group: $("family").classList.contains("active") ? "family" : "individual",
  step_free: $("step").checked,
  consent: $("consent").checked,
});
function chooseArea(code) {
  if (!areas[code]) {
    $("custom")?.remove();
    const option = new Option(code, code);
    option.id = "custom";
    $("area").add(option);
  }
  $("area").value = code;
}
function group(type, num) {
  for (const k of ["family", "individual"]) {
    $(k).classList.toggle("active", type === k);
    $(k).setAttribute("aria-pressed", type === k);
  }
  const n = type === "individual" ? 1 : Math.max(1, Math.min(8, num));
  $("people").textContent = n;
  $("minus").disabled = n === 1;
  $("plus").disabled = type === "individual" || n === 8;
}
function initMap() {
  map = L.map("map", { zoomControl: false, scrollWheelZoom: false });
  L.control.zoom({ position: "topright" }).addTo(map);
  const layer = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution:
      '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  });
  const fallback = L.layerGroup().addTo(map);
  for (const a of opt.areas)
    L.marker(a.point, {
      interactive: false,
      icon: L.divIcon({
        className: "place",
        html: esc(areaLabel(a.code)),
        iconAnchor: [0, -15],
      }),
    }).addTo(fallback);
  layer.on("tileload", () => {
    if (!tiles++) {
      fallback.remove();
      $("mapnote").textContent = "";
    }
  });
  layer
    .on("tileerror", () => {
      if (!tiles)
        put(
          "mapnote",
          "Base map unavailable · location points only",
          "मानचित्र उपलब्ध नहीं · केवल स्थान",
        );
    })
    .addTo(map);
  pins = L.layerGroup().addTo(map);
  $("fit").onclick = () => (origin ? draw(true) : overview());
  $("pin").onclick = () => {
    picking = !picking;
    $("pinNote").textContent = picking ? t("Tap map", "नक्शे पर चुनें") : "";
    if (picking)
      $("map").scrollIntoView({ block: "center", behavior: "smooth" });
  };
  map.on("click", (e) => {
    if (!picking) return;
    const { lat, lng } = e.latlng;
    if (lat < 28.4 || lat > 28.89 || lng < 76.83 || lng > 77.36)
      return warn(t("Choose a Delhi location", "दिल्ली में स्थान चुनें"));
    chooseArea(lat.toFixed(5) + "," + lng.toFixed(5));
    $("pin").click();
    refresh();
  });
}
function draw(fit = false) {
  trip++;
  pins.clearLayers();
  route?.remove();
  $("mapnote").textContent = tiles ? "" : $("mapnote").textContent;
  origin = startPoint(active?.area || need().area);
  L.marker(origin, {
    icon: L.divIcon({ className: "origin", iconSize: [18, 18] }),
  })
    .addTo(pins)
    .bindTooltip(t("Starting point", "प्रस्थान स्थान"));
  const coords = [origin],
    seen = new Set();
  const list = active ? [selected, ...active.upcoming] : rows;
  for (const [i, r] of list.entries()) {
    if (!r?.point) continue;
    if (coords.length < 7 || r.id === selected?.id) coords.push(r.point);
    const key = r.point.join();
    if (i > Math.max(29, limit - 1) && r.id !== selected?.id) {
      if (!seen.has(key)) {
        L.circleMarker(r.point, {
          radius: 5,
          color: "#fff",
          fillOpacity: 1,
          fillColor: "#07685a",
          weight: 1,
        })
          .addTo(pins)
          .bindTooltip(esc(r.label))
          .on("click", () => detail(r.id));
        seen.add(key);
      }
      continue;
    }
    if (seen.has(key) && r.id !== selected?.id) continue;
    seen.add(key);
    const marker = L.marker(r.point, {
      title: r.label,
      icon: L.divIcon({
        className: "pin" + (r.id === selected?.id ? " chosen" : ""),
        iconSize: [32, 32],
        html: String(i + 1),
      }),
    }).addTo(pins);
    marker.bindTooltip(esc(r.label));
    marker.on("click", () => detail(r.id));
  }
  if (fit) map.fitBounds(coords, { padding: [50, 50], maxZoom: 15 });
}
function distance(r) {
  return r.km == null
    ? t("No map point", "स्थान अज्ञात")
    : r.km.toFixed(2) + t(" km", " किमी");
}
function cards() {
  const q = $("filter").value.toLowerCase().trim();
  rows = matches.filter((r) =>
    subset
      ? subset.has(r.id)
      : !q ||
        r.label.toLowerCase().includes(q) ||
        r.id === q.replace(/^(?:ns\s*)?0*/, ""),
  );
  if (!active) {
    $("review").hidden = !need().area || (chatting && !ready);
    const n = need();
    $("summary").textContent =
      describe(n) +
      " · " +
      (n.group === "family"
        ? t("Family", "परिवार")
        : t("Individual", "व्यक्ति"));
    const visible = rows.some((r) => r.id === selected?.id);
    if (!visible && (q || subset)) {
      selected = rows.find((r) => r.eligible);
      proposal = [];
      $("consent").checked = false;
    } else if (!selected && !q && !subset) {
      selected = matches.find((r) => r.eligible);
    }
    $("selection").innerHTML = selected
      ? t("First choice", "पहला विकल्प") +
        " · NS " +
        selected.id +
        "<p>" +
        esc(selected.label) +
        "</p>"
      : t("No suitable shelter", "कोई उपयुक्त आश्रय नहीं");
    if (proposal.length > 1)
      $("selection").innerHTML +=
        "<p>" +
        t("Then", "फिर") +
        " · " +
        proposal
          .slice(1)
          .map((x) => "NS " + x)
          .join(" → ") +
        "</p>";
    $("submit").disabled = !selected && !(directory && ss.case);
  }
  $("resultTitle").textContent =
    rows.length +
    " " +
    (directory ? t("shelters", "आश्रय") : t("matches", "विकल्प"));
  $("cards").innerHTML =
    rows
      .slice(0, limit)
      .map(
        (r, i) =>
          `<article class="card ${selected?.id === r.id ? "selected" : ""}"><div class="row"><span class="badge">${i + 1} · NS ${r.id}</span><b>${r.km != null ? distance(r) : r.point ? t("Mapped", "मानचित्र पर") : distance(r)}</b></div><h3>${esc(r.label)}</h3><span class="tag">${r.available} ${t("places", "स्थान")}${r.step_free ? t(" · Step-free", " · बिना सीढ़ी") : ""}</span><div class="row"><button data-info="${r.id}">${t("Details", "विवरण")}</button>${!active && r.eligible && r.id !== selected?.id ? `<button data-use="${r.id}">${t("Choose", "चुनें")}</button>` : ""}${!r.eligible ? "<small>" + (origin ? t("Outside criteria", "अनुपयुक्त") : t("Choose a start", "स्थान चुनें")) + "</small>" : ""}</div></article>`,
      )
      .join("") ||
    "<p>" +
      t("Try another name or NS code.", "दूसरा नाम या कोड खोजें।") +
      "</p>";
  $("more").hidden = rows.length <= limit;
}
async function refresh(order = []) {
  if (chatting && !ready) return overview();
  if (!need().area) {
    overview();
    if (directory) {
      matches = catalog.records;
      rows = matches;
      $("filter").hidden = false;
      cards();
      $("review").hidden = true;
    }
    return;
  }
  $("filter").hidden = false;
  put(
    "legend",
    "Straight-line distances · Blue start · Gold choice · Access and places simulated",
    "सीधी दूरी · नीला प्रारंभ · सुनहरा चयन · पहुँच व उपलब्धता काल्पनिक",
  );
  proposal = Array.isArray(order) ? order : [];
  const version = ++rev;
  $("consent").checked = false;
  $("submit").disabled = true;
  const n = need();
  try {
    const ranked = await api("matches", { ...n, consent: false });
    if (version !== rev || active) return;
    const good = new Set(ranked.map((r) => r.id));
    matches = ranked.map((r) => ({ ...r, eligible: true }));
    if (proposal.length)
      matches.sort(
        (a, b) =>
          (proposal.includes(a.id) ? proposal.indexOf(a.id) : 4) -
          (proposal.includes(b.id) ? proposal.indexOf(b.id) : 4),
      );
    proposal = proposal.filter((x) => good.has(x));
    if (directory)
      matches.push(
        ...catalog.records
          .filter((r) => !good.has(r.id))
          .map((r) => ({
            ...r,
            km: r.point
              ? map.distance(startPoint(n.area), r.point) / 1000
              : null,
          })),
      );
    selected = matches.find((r) => r.eligible);
    limit = 8;
    draw(true);
    cards();
  } catch (e) {
    warn(e.message);
  }
}
function use(id) {
  if (active) return;
  proposal = [];
  selected = matches.find((r) => r.id === id && r.eligible);
  $("consent").checked = false;
  cards();
  draw(true);
  $("selection").scrollIntoView({ block: "center", behavior: "smooth" });
}
function detail(id) {
  const r = byId[id],
    modal = $("modal");
  const dest = origin && r.point?.join(",");
  modal.innerHTML = `<div class="row"><span class="badge">DUSIB · NS ${id}</span><button id="close" style="margin-left:auto">×</button></div><h2>${esc(r.label)}</h2><b>${t("Listed capacity", "कुल क्षमता")} · ${r.capacity}</b><p>${t("Reported overnight occupancy", "रात में दर्ज उपस्थिति")}</p>${catalog.dates.map((d, i) => `<div class="event">${d}<b>${r.night[i] ?? "—"}</b></div>`).join("")}<p><a target="_blank" rel="noopener" href="https://delhishelterboard.in/occupancy-report/ns-detail.php?nsid=${id}">DUSIB ↗</a></p><p>${t("Confirm access and availability on 14461 before travel.", "यात्रा से पहले 14461 पर पुष्टि करें।")}</p>${dest ? `<div class="row"><button id="walk">${t("Walking route", "पैदल मार्ग")}</button><a target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&origin=${origin.join(",")}&destination=${dest}&travelmode=walking">Google Maps ↗</a></div>` : "<p>" + (r.point ? t("Choose a starting location for directions.", "मार्ग के लिए पहले स्थान चुनें।") : distance(r)) + "</p>"}${!active && matches.some((x) => x.id === id && x.eligible) ? '<button class="primary" id="pick">' + t("Choose this shelter", "यह आश्रय चुनें") + "</button>" : ""}`;
  modal.showModal();
  $("close").onclick = () => modal.close();
  if ($("pick"))
    $("pick").onclick = () => {
      modal.close();
      use(id);
    };
  if (dest)
    $("walk").onclick = () => {
      modal.close();
      walk(r);
    };
}
let trip = 0;
async function walk(r) {
  const seq = ++trip;
  route?.remove();
  $("map").scrollIntoView({ block: "center" });
  map.fitBounds([origin, r.point], { padding: [40, 40], maxZoom: 16 });
  put("mapnote", "Finding route…", "मार्ग खोज रहे हैं…");
  try {
    const path = [origin, r.point].map(([a, b]) => b + "," + a).join(";");
    const res = await fetch(
      "https://routing.openstreetmap.de/routed-foot/route/v1/driving/" +
        path +
        "?overview=full&geometries=geojson",
      { signal: AbortSignal.timeout(8000) },
    );
    const data = (await res.json()).routes[0];
    if (seq !== trip) return;
    route = L.geoJSON(data.geometry, {
      style: { color: "#324fc1", weight: 5 },
    }).addTo(map);
    map.fitBounds(route.getBounds(), { padding: [36, 36] });
    $("mapnote").textContent =
      "NS " +
      r.id +
      " · " +
      (data.distance / 1000).toFixed(1) +
      " km · " +
      Math.ceil(data.duration / 60) +
      t(" min walk", " मिनट पैदल");
  } catch {
    if (seq === trip)
      put(
        "mapnote",
        "No walking route · try Google Maps in Details",
        "मार्ग उपलब्ध नहीं · Google Maps खोलें",
      );
  }
}
function renderStatus(d) {
  active = d;
  $("search").hidden = true;
  $("status").hidden = false;
  const waiting = d.state === "waiting",
    o = d.history.at(-1),
    next = d.upcoming[0];
  const title = {
    waiting: t("Awaiting reply", "उत्तर की प्रतीक्षा"),
    confirmed: t("Request accepted", "अनुरोध स्वीकृत"),
    exhausted: t("No acceptance", "स्वीकृति नहीं मिली"),
    cancelled: t("Request cancelled", "अनुरोध रद्द"),
  };
  const labels = {
    declined: t("Declined", "अस्वीकृत"),
    cancelled: t("Skipped", "छोड़ा"),
    expired: t("Timed out", "समय समाप्त"),
    unavailable: t("Filled", "भर गया"),
    accepted: t("Accepted", "स्वीकृत"),
    pending: t("Waiting", "प्रतीक्षा"),
  };
  $("status").innerHTML =
    `<div class="kicker">${describe(d)}</div><h2>${title[d.state]}</h2>${o ? "<p>NS " + o.shelter_id + " · " + esc(o.label) + "</p>" : ""}${waiting ? `<strong>${clock(o.expires_at, d.server_time)}</strong>${next ? `<p>${t("Next", "अगला")} · ${esc(next.label)}</p><button class="primary" data-next="${o.offer_id}">${t("Try next now", "अगला चुनें")}</button>` : ""}<button id="cancel">${t("Cancel request", "रद्द करें")}</button>` : `<p>${t("Call 14461 to confirm real availability before travel.", "यात्रा से पहले 14461 पर पुष्टि करें।")}</p><button id="reset">${t("New request", "नया अनुरोध")}</button>`}${o ? ` <button data-info="${o.shelter_id}">${t("View details", "विवरण")}</button>` : ""}${d.history.map((h) => `<div class="event">NS ${h.shelter_id}<b>${h === o && d.state === "cancelled" ? title.cancelled : labels[h.outcome]}</b>${new Date(h.decided_at || h.created_at).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit" })}</div>`).join("")}`;
  $("status").insertAdjacentHTML(
    "beforeend",
    '<button class="link" id="speakState">' +
      t("Read status aloud", "स्थिति सुनें") +
      "</button>",
  );
  $("speakState").onclick = () =>
    speak(
      title[d.state] +
        " " +
        (o?.label || "") +
        (waiting && next ? t(". Next is ", ". अगला ") + next.label : ""),
    );
  if ($("status").dataset.current !== o?.offer_id + d.state) {
    $("status").dataset.current = o?.offer_id + d.state;
    selected = o ? byId[o.shelter_id] : null;
    matches = [selected, ...d.upcoming].filter(Boolean).map((r) => ({
      ...r,
      eligible: true,
      km: r.point ? map.distance(startPoint(d.area), r.point) / 1000 : null,
    }));
    $("filter").hidden = true;
    $("directorySearch").hidden = true;
    $("filter").value = "";
    cards();
    draw(true);
  }
}
async function check(action) {
  if (busy) return;
  busy = true;
  clearTimeout(timer);
  try {
    const d = ss.pending
      ? await api("requests", JSON.parse(ss.pending), ss.case)
      : await api(
          "requests/current" + (action ? "/" + action : ""),
          action ? {} : null,
          ss.case,
        );
    delete ss.pending;
    renderStatus(d);
    if (d.state === "waiting") timer = setTimeout(() => check(), 2000);
  } catch (e) {
    warn(e.message);
    if (
      [401, 404, 422].includes(e.status) ||
      (e.status === 409 && ss.pending)
    ) {
      delete ss.case;
      delete ss.pending;
      $("search").hidden = false;
      refresh();
    } else timer = setTimeout(() => check(), 2500);
  } finally {
    busy = false;
  }
}
function speak(text) {
  if (!window.speechSynthesis)
    return warn(t("Read aloud unavailable", "आवाज़ उपलब्ध नहीं"));
  speechSynthesis.cancel();
  const msg = new SpeechSynthesisUtterance(text);
  msg.lang = hi ? "hi-IN" : "en-IN";
  msg.onerror = (e) => {
    if (e.error !== "interrupted")
      warn(
        t("Voice unavailable on this device", "इस उपकरण पर आवाज़ उपलब्ध नहीं"),
      );
  };
  speechSynthesis.speak(msg);
}
function guide() {
  const form = $("search");
  put("assistantTitle", "Ask Saathi", "साथी से पूछें");
  put(
    "privacy",
    opt.intake_enabled
      ? "Replies use an online service. Omit personal details."
      : "Keyword mode · use short phrases.",
    opt.intake_enabled
      ? "ऑनलाइन सेवा · निजी जानकारी न दें।"
      : "छोटे वाक्य लिखें।",
  );
  put("clear", "Start over", "फिर से शुरू करें");
  put("listen", "Read aloud", "सुनें");
  $("phrase").placeholder = t(
    "Tell Saathi what you need…",
    "अपनी ज़रूरत बताएं…",
  );
  $("phrase").ariaLabel = t("Your reply", "जवाब");
  $("hint").ariaLabel = t("Send reply", "जवाब भेजें");
  $("language").value = hi ? "hi-IN" : "en-IN";
  put("mic", "Speak", "बोलें");
  setupVoice(form, opt.voice_enabled);
  let history = [],
    memory = {},
    reply = "";
  const ask = {
    area: t(
      "Which Delhi landmark are you near?",
      "आप दिल्ली में किस जगह के पास हैं?",
    ),
    people: t("How many people need shelter?", "कितने लोगों के लिए जगह चाहिए?"),
    group: t("Family or individual?", "परिवार या अकेले?"),
    step_free: t(
      "Do you need step-free access? Yes or no?",
      "क्या बिना सीढ़ी का प्रवेश चाहिए? हाँ या नहीं?",
    ),
  };
  function say(text, me = false) {
    const div = document.createElement("div");
    div.textContent = text;
    if (me) div.className = "me";
    else reply = text;
    $("chat").append(div);
    $("chat").scrollTop = $("chat").scrollHeight;
  }
  const clear = () => {
    history = [];
    memory = {};
    ready = false;
    $("filter").value = "";
    $("step").checked = false;
    $("area").value = "";
    group("individual", 1);
    $("chat").replaceChildren();
    $("phrase").value = "";
    $("feedback").textContent = "";
    say(
      t(
        "Where in Delhi are you, and who needs shelter?",
        "आप दिल्ली में कहाँ हैं और किसे आश्रय चाहिए?",
      ),
    );
  };
  clear();
  function mode() {
    $("mode").hidden = !chatting;
    $("manual").hidden = chatting;
    $("assistant").open = chatting;
    $("mode").textContent = chatting
      ? t("Use manual search", "फ़ॉर्म से खोजें")
      : t("Ask Saathi instead", "साथी से पूछें");
    $("consent").checked = false;
  }
  mode();
  $("mode").onclick = () => {
    chatting = !chatting;
    if (chatting) clear();
    mode();
    refresh();
  };
  $("assistantTitle").addEventListener("click", (e) => {
    if ($("mode").disabled) e.preventDefault();
  });
  $("assistant").addEventListener("toggle", () => {
    if ($("assistant").open !== chatting) $("mode").click();
  });
  $("clear").onclick = () => {
    clear();
    $("consent").checked = false;
    refresh();
  };
  $("listen").onclick = () => speak(reply);
  $("phrase").onkeydown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      $("hint").click();
    }
  };
  $("hint").onclick = async () => {
    const text = $("phrase").value.trim();
    if (!text) return $("phrase").focus();
    say(text, true);
    $("phrase").value = "";
    $("mode").disabled = $("hint").disabled = $("clear").disabled = true;
    $("review").hidden = true;
    $("speech").textContent = "";
    $("consent").checked = false;
    put("feedback", "Checking…", "जाँच रहे हैं…");
    try {
      const d = await api("guide", {
        memory,
        text,
        history,
        language: hi ? "hi" : "en",
      });
      memory = d.memory;
      $("feedback").textContent =
        d.mode === "keywords" && opt.intake_enabled
          ? t(
              "Online assistant unavailable · using keywords",
              "ऑनलाइन सेवा उपलब्ध नहीं · शब्द मिलान",
            )
          : "";
      if (d.informational && ready) {
        $("review").hidden = false;
      } else {
        ready =
          !d.ask && !d.informational && !d.unrecognized && d.choices.length > 0;
        if (ready) {
          chooseArea(memory.area);
          group(memory.group, memory.people);
          $("step").checked = memory.step_free;
          subset = null;
          $("filter").value = "";
          await refresh(d.choices.map((r) => r.id));
        } else overview();
      }
      if (d.reply) say(d.reply);
      else if (d.unrecognized)
        say(
          t(
            "I didn't understand that. Try a landmark, group size or access need.",
            "समझ नहीं आया। जगह, संख्या या ज़रूरत लिखें।",
          ),
        );
      else if (d.ask) say(ask[d.ask]);
      else if (d.choices.length) {
        const first = d.choices[0];
        say(
          t(
            d.total +
              " matches across Delhi. " +
              (first.km == null
                ? "First option: "
                : "Nearest mapped choice from " +
                  areaLabel(memory.area) +
                  ": ") +
              first.label +
              " · " +
              distance(first) +
              " · " +
              first.available +
              " places.",
            "दिल्ली में " +
              d.total +
              " विकल्प। " +
              first.label +
              " · " +
              distance(first) +
              " · " +
              first.available +
              " स्थान।",
          ),
        );
      } else
        say(
          t(
            "No matching space. Call 14461.",
            "जगह नहीं मिली। 14461 पर कॉल करें।",
          ),
        );
      history = [...history, { user: text, reply }].slice(-6);
    } catch (e) {
      if (ready) $("review").hidden = false;
      warn(e.message);
      $("feedback").textContent = "";
      $("phrase").value = text;
    } finally {
      $("mode").disabled = $("hint").disabled = $("clear").disabled = false;
    }
  };
}
async function requester() {
  catalog = await api("catalog");
  byId = Object.fromEntries(catalog.records.map((r) => [r.id, r]));
  $("app").hidden = false;
  put("kicker", "Delhi  /  Night shelters", "दिल्ली  /  रैन बसेरे");
  put(
    "title",
    directory ? "Shelter directory" : "Find shelter tonight",
    directory ? "आश्रय सूची" : "आज रात के लिए आश्रय",
  );
  put(
    "scope",
    "Availability and responses are simulated. No beds are reserved.",
    "उपलब्धता और उत्तर काल्पनिक हैं। वास्तविक बुकिंग नहीं होती।",
  );
  put("areaTitle", "Starting landmark", "प्रस्थान स्थान");
  put("pin", "＋ Set start on map", "＋ नक्शे पर चुनें");
  put("typeTitle", "Who needs shelter?", "आश्रय किसे चाहिए?");
  put("family", "Family", "परिवार");
  put("individual", "Individual", "व्यक्ति");
  put("number", "People", "लोग");
  put("stepText", "Step-free entrance", "बिना सीढ़ी का प्रवेश");
  put("consentText", "I have everyone’s consent", "सभी की सहमति है");
  put("submit", "Send request →", "अनुरोध भेजें →");
  put(
    "rule",
    "Up to 3 desks · " + opt.offer_ttl_seconds / 60 + " min each",
    "अधिकतम 3 आश्रय · " + opt.offer_ttl_seconds / 60 + " मिनट प्रति आश्रय",
  );
  put(
    "legend",
    "Straight-line distances · Blue start · Gold choice · Access and places simulated",
    "सीधी दूरी · नीला प्रारंभ · सुनहरा चयन · पहुँच व उपलब्धता काल्पनिक",
  );
  put("more", "Show more", "और दिखाएँ");
  put("fit", "Recenter", "केंद्र पर जाएँ");
  $("filter").placeholder = t(
    "Filter by name or NS code",
    "नाम या कोड से खोजें",
  );
  $("area").add(new Option(t("Choose a landmark", "स्थान चुनें"), ""));
  for (const a of opt.areas)
    $("area").add(new Option(areaLabel(a.code), a.code));

  initMap();
  guide();
  $("area").onchange = $("step").onchange = refresh;
  for (const k of ["family", "individual", "minus", "plus"])
    $(k).onclick = () => {
      const n = need();
      group(
        ["family", "individual"].includes(k) ? k : n.group,
        n.people + (k === "minus" ? -1 : k === "plus" ? 1 : 0),
      );
      refresh();
    };
  $("lookup").onkeydown = (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      $("suggest").querySelector("button")?.click();
    }
  };
  $("lookup").oninput = () => {
    const q = $("lookup").value.trim().toLowerCase();
    const options = [
      ...opt.areas.map((a) => ({ label: areaLabel(a.code), value: a.code })),
      ...catalog.records
        .filter((r) => r.point)
        .map((r) => ({
          label: r.label + " · NS " + r.id,
          value: r.point.join(","),
        })),
    ];
    const found = options
      .filter((r) => r.label.toLowerCase().includes(q))
      .slice(0, 6);
    $("suggest").innerHTML = !q
      ? ""
      : found
          .map(
            (r) =>
              `<button type="button" data-area="${r.value}">${esc(r.label)}</button>`,
          )
          .join("") ||
        t("No local match. Set start on map.", "नक्शे पर स्थान चुनें।");
  };
  $("suggest").onclick = (e) => {
    if (e.target.dataset.area) {
      chooseArea(e.target.dataset.area);
      $("lookup").value = "";
      $("suggest").replaceChildren();
      refresh();
    }
  };
  $("lookup").placeholder = t(
    "Find landmark or shelter",
    "स्थान या आश्रय खोजें",
  );
  put("locate", "Search places", "स्थान खोजें");

  if (directory) {
    $("stats").hidden = false;
    $("stats").innerHTML = [
      [catalog.records.length, t("DUSIB records", "आश्रय")],
      [
        catalog.records.filter((r) => r.point).length,
        t("Mapped sites", "स्थान सहित"),
      ],
      [catalog.dates.length, t("Nights of data", "रातों के आँकड़े")],
    ]
      .map(([v, k]) => `<div><strong>${v}</strong>${k}</div>`)
      .join("");
    if (opt.agent_enabled) {
      $("directorySearch").hidden = false;
      put("natural", "Search by description", "विवरण खोजें");
      put(
        "queryStatus",
        "Enter a locality and group above. Omit personal details.",
        "ऊपर स्थान और समूह लिखें। निजी जानकारी न दें।",
      );
      $("natural").onclick = async () => {
        const text = $("filter").value.trim();
        if (!text) return $("filter").focus();
        $("natural").disabled = true;
        try {
          const d = await api("assistant", { text });
          if ($("filter").value.trim() !== text) return;
          if (!d.records)
            return warn(t("Add a locality or code", "स्थान या कोड जोड़ें"));
          subset = new Set(d.records.map((r) => String(r.code)));
          limit = 8;
          cards();
          if (origin) draw(true);
          put(
            "queryStatus",
            "Listed capacity only. Edit to clear.",
            "केवल दर्ज क्षमता। बदलने के लिए लिखें।",
          );
        } catch {
          warn(t("Use the name or code filter", "नाम या कोड से खोजें"));
        } finally {
          $("natural").disabled = false;
        }
      };
    }
  }
  $("filter").oninput = () => {
    subset = null;
    limit = 8;
    cards();
    if (origin) draw(true);
  };
  $("more").onclick = () => {
    limit += 12;
    cards();
    if (origin) draw();
  };
  $("app").addEventListener("click", (e) => {
    const b = e.target;
    if (b.dataset.info) detail(b.dataset.info);
    if (b.dataset.use) use(b.dataset.use);
    if (b.dataset.next) check("next/" + b.dataset.next);
    if (b.id === "cancel") check("cancel");
    if (b.id === "reset") {
      delete ss.case;
      delete ss.pending;
      location.reload();
    }
  });
  if (directory && ss.case) {
    put("submit", "View current request", "अनुरोध देखें");
    $("consent").required = false;
  }
  $("search").onsubmit = (e) => {
    e.preventDefault();
    if (ss.case && directory) {
      location.href = "/";
      return;
    }
    if (
      (chatting && !ready) ||
      !selected ||
      busy ||
      $("hint").disabled ||
      $("submit").disabled
    )
      return;
    ss.case = crypto.randomUUID();
    ss.pending = JSON.stringify({
      ...need(),
      preferred: selected.id,
      backups: proposal.slice(1),
    });
    $("search").hidden = true;
    check();
  };
  if (ss.case && !directory) {
    $("search").hidden = true;
    check();
  } else await refresh();
}
if (desk) consoleUI();
else await requester();
$("loading").hidden = true;
