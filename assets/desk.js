"use strict";
const $ = (x) => document.getElementById(x),
  esc = (x) =>
    String(x ?? "").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";");
const icon = (name, n = 17) =>
  '<svg aria-hidden="true" viewBox="0 0 24 24" width="' +
  n +
  '" height="' +
  n +
  '" stroke="currentColor" fill="none" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
  (shapes[name] || shapes.check)
    .map(
      ([tag, attrs]) =>
        "<" +
        tag +
        " " +
        Object.entries(attrs)
          .map(([k, v]) => k + '="' + esc(v) + '"')
          .join(" ") +
        "/>",
    )
    .join("") +
  "</svg>";
const cap = location.hash.slice(1),
  labels = {
    CUSTOMER_NOT_REACHABLE: "Unreachable",
    ADDRESS_ISSUE: "Address issue",
    COD_NOT_READY: "Cash unavailable",
    CUSTOMER_REFUSED: "Refused",
    FUTURE_DELIVERY_REQUESTED: "Later delivery",
  },
  langs = { en: "English", hi: "Hindi", ta: "Tamil", hinglish: "Hinglish" };
const sections = [
  [
    "inbox",
    "Recovery desk",
    "Review failed deliveries and manage the next attempt.",
  ],
  [
    "chart-column",
    "Analytics",
    "Outcomes, response times and estimated economics.",
  ],
  ["activity", "Activity", "Latest recorded event for each shipment."],
  ["plug", "Integrations", "Connection settings for this environment."],
];
const rescue = (r) =>
    ["address_update", "reattempt", "prepaid"].includes(r.outcome),
  closed = (r) => ["Closed", "Resolved", "Stopped"].includes(r.state);
const badge = (s) => '<span class="badge ' + esc(s) + '">' + esc(s) + "</span>",
  sp = '<div class="spacer"></div>';
const initials = (s) =>
  esc(
    s
      .split(" ")
      .slice(0, 2)
      .map((x) => x[0])
      .join("")
      .toUpperCase()
      .padEnd(2, s.slice(1, 2).toUpperCase()),
  );
const avatar = (s) =>
  '<div class="avatar ' +
  ["", "green", "amber", "red"][s.charCodeAt(0) % 4] +
  '">' +
  initials(s) +
  "</div>";
const date = (t, short = false) =>
  new Date(t * 1000).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "numeric",
    month: "short",
    ...(short ? {} : { hour: "2-digit", minute: "2-digit" }),
  });
const duration = (n) =>
  n == null
    ? "—"
    : n < 60
      ? "<1 min"
      : n < 3600
        ? Math.round(n / 60) + " min"
        : (n / 3600).toFixed(1) + " h";
const pct = (n, d) => (d ? Math.round((n * 100) / d) + "%" : "—"),
  money = (n) =>
    n == null
      ? "—"
      : "₹" +
        n.toLocaleString("en-IN", {
          minimumFractionDigits: 2,
          maximumFractionDigits: 2,
        });
const zero = (h, p) =>
  '<div class="blank">' +
  icon("inbox", 32) +
  "<h2>" +
  h +
  "</h2>" +
  p +
  "</div>";
let page = 0,
  view = 0,
  seg = 0,
  tab = 0,
  selected = "",
  snapshot = null,
  busy = false,
  first = true,
  last = "",
  timer,
  version = 0;
function toast(t) {
  if (!t) return;
  $("toast").hidden = false;
  $("toast").textContent = t;
  clearTimeout(timer);
  timer = setTimeout(() => ($("toast").hidden = true), 5000);
}
async function api(path, body) {
  const audio = body instanceof Blob;
  const r = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": audio ? "application/octet-stream" : "application/json",
      ...(cap
        ? { "X-Chat": cap }
        : { Authorization: "Bearer " + (sessionStorage.token || "") }),
    },
    body: audio ? body : JSON.stringify(body),
  });
  if (r.status === 401) {
    $("entry").hidden = false;
    $("shell").hidden = true;
    throw Error(sessionStorage.token ? "Check your operations token." : "");
  }
  if (!r.ok)
    throw Error(
      r.status === 422
        ? audio
          ? "Could not transcribe. Type your message instead."
          : "Check your message. Financial offers, links and sensitive details are blocked."
        : r.status === 409
          ? "Action unavailable. Check case status and configuration."
          : "Request failed (" + r.status + "). Try again.",
    );
  return await r.json();
}
function priority(r) {
  if (closed(r)) return [0, "Closed case"];
  const age = (Date.now() / 1000 - (r.attempted || r.created)) / 60;
  const reason =
    {
      CUSTOMER_REFUSED: 32,
      ADDRESS_ISSUE: 26,
      COD_NOT_READY: 22,
      CUSTOMER_NOT_REACHABLE: 18,
      FUTURE_DELIVERY_REQUESTED: 10,
    }[r.reason_code] || 10;
  const attempt = Math.min(25, Math.max(0, (r.attempt_no - 1) * 15)),
    agePts = age >= 120 ? 20 : age >= 30 ? 12 : age >= 15 ? 5 : 0;
  const review =
    r.flag || r.state === "Syncing" ? 30 : r.state === "Human" ? 20 : 0;
  return [
    Math.min(100, reason + attempt + agePts + review),
    "Reason +" +
      reason +
      " · Attempts +" +
      attempt +
      " · Age +" +
      agePts +
      " · Review +" +
      review,
  ];
}
function rows() {
  return snapshot.rows.filter((r) => r.mode === $("mode").value);
}
function opts(id, all, dict) {
  let old = $(id).value;
  $(id).innerHTML =
    '<option value="">' +
    all +
    "</option>" +
    Object.entries(dict)
      .map(([k, t]) => '<option value="' + esc(k) + '">' + esc(t) + "</option>")
      .join("");
  $(id).value = Object.hasOwn(dict, old) ? old : "";
}
function stats(all) {
  const done = all.filter((r) => r.state === "Resolved"),
    times = done.map((r) => r.finished - r.created).sort((a, b) => a - b),
    resc = all.filter(rescue).length;
  const med = times.length
    ? (times[Math.floor(times.length / 2)] +
        times[Math.floor((times.length - 1) / 2)]) /
      2
    : null;
  $("metrics").innerHTML = [
    [
      "Contacted",
      all.filter((r) => r.sent).length,
      all.filter((r) => r.read).length + " replied",
      "messages-square",
    ],
    ["Resolved", done.length, "Including returns", "circle-check"],
    [
      "Rescue rate",
      pct(resc, all.length),
      resc + " of " + all.length + " shipments",
      "zap",
    ],
    ["Median time", duration(med), "To accepted action", "clock-3"],
    [
      "Cost / rescue",
      money(snapshot.cost[$("mode").value]),
      "Estimated per action",
      "indian-rupee",
    ],
  ]
    .map(
      ([label, v, hint, ic], i) =>
        '<section class="metric ' +
        (i == 2 ? "hero" : "") +
        '"><div>' +
        label +
        '<span class="ico ' +
        (i === 1 ? "green" : "") +
        '">' +
        icon(ic, 16) +
        "</span></div><strong>" +
        esc(v) +
        "</strong><small>" +
        esc(hint) +
        "</small></section>",
    )
    .join("");
}
function filtered() {
  const terms = $("q").value.toLowerCase().trim();
  return rows()
    .filter(
      (r) =>
        [
          true,
          !closed(r),
          (!!r.flag && !closed(r)) || r.state === "Human",
          r.state === "Resolved",
        ][seg] &&
        [r.awb, r.city, r.brand].join(" ").toLowerCase().includes(terms) &&
        ["brand", "reason", "lang", "state"].every(
          (k) =>
            !$(k).value || $(k).value === r[k === "reason" ? "reason_code" : k],
        ),
    )
    .map((r) => ({ ...r, score: priority(r)[0] }))
    .sort(
      (a, b) =>
        ($("sort").value === "priority"
          ? b.score - a.score
          : $("sort").value === "created"
            ? a.created - b.created
            : 0) || b.updated - a.updated,
    );
}
function list() {
  const result = filtered(),
    n = result.length;
  $("segments").innerHTML = ["All", "Open", "Review", "Resolved"]
    .map(
      (t, i) =>
        '<button class="' +
        (seg === i ? "chosen" : "") +
        '" data-seg="' +
        i +
        '">' +
        t +
        "</button>",
    )
    .join("");
  $("count").textContent = n;
  page = Math.min(page, Math.max(0, Math.ceil(n / 30) - 1));
  const set = result.slice(page * 30, page * 30 + 30);
  if (!result.some((r) => r.id === selected)) {
    selected = set[0]?.id || "";
    tab = 0;
  }
  $("list").innerHTML =
    set
      .map(
        (r) =>
          '<button class="row ' +
          (r.id === selected ? "active" : "") +
          '" data-id="' +
          r.id +
          '">' +
          avatar(r.brand) +
          "<div><b>" +
          esc(r.awb) +
          "</b><small>" +
          esc(r.brand) +
          '</small></div><div class="reason">' +
          esc(r.flag || labels[r.reason_code]) +
          "<small>" +
          esc(r.city) +
          " · " +
          esc(r.lang.toUpperCase()) +
          '</small></div><div title="' +
          esc(priority(r)[1]) +
          '" class="priority ' +
          (r.score >= 65 ? "high" : r.score >= 40 ? "mid" : "low") +
          '">' +
          (r.score ? icon("chevrons-up", 14) + r.score : "—") +
          "</div>" +
          badge(r.state) +
          "</button>",
      )
      .join("") ||
    zero(
      "No matching shipments",
      "Clear filters, load demo cases or sync your sandbox.",
    );
  $("range").textContent = n
    ? page * 30 + 1 + "–" + (page * 30 + set.length) + " of " + n
    : "0 results";
  $("prev").disabled = !page;
  $("next").disabled = page * 30 + 30 >= n;
  detail().catch((e) => toast(e.message));
}
function message(e) {
  const who = {
    agent: "Relay",
    customer: cap ? "You" : "Customer",
    desk: "Operations",
  }[e.role];
  return (
    '<div class="message">' +
    (e.role === "agent"
      ? '<div class="ico">' + icon("sparkles", 15) + "</div>"
      : "") +
    '<div class="bubble ' +
    esc(e.role) +
    '"><small>' +
    who +
    " &nbsp;·&nbsp; " +
    date(e.at) +
    "</small>" +
    esc(e.text) +
    "</div></div>"
  );
}
const pair = (k, v) =>
  '<div class="pair"><span>' + esc(k) + "</span><b>" + esc(v) + "</b></div>";
async function detail() {
  const gen = ++version;
  if (!selected) {
    last = "";
    $("detail").innerHTML = zero(
      "Choose a shipment",
      "The conversation and action history will appear here.",
    );
    return;
  }
  const s = await api("case/" + selected);
  if (gen !== version || selected !== s.id) return;
  let key = JSON.stringify(s) + tab;
  if (key === last) return;
  const old = $("custom"),
    draft = old?.value || "",
    focus = old === document.activeElement,
    same = $("detail").dataset.cid === s.id;
  $("detail").dataset.cid = s.id;
  last = key;
  const human = s.state === "Human",
    can = !closed(s) && s.state !== "Syncing";
  const [score, factors] = priority(s);
  let contents =
    tab === 0
      ? s.events
          .filter((e) => e.role !== "system")
          .map(message)
          .join("")
      : tab === 1
        ? s.events
            .map(
              (e) =>
                '<div class="event"><small>' +
                date(e.at) +
                "</small><b>" +
                esc(e.event) +
                "</b><p>" +
                esc(e.text) +
                "</p></div>",
            )
            .join("")
        : "<h2>Decision record</h2>" +
          pair("Priority", score + "/100") +
          "<p>" +
          esc(factors) +
          '</p><p class="note">Queue urgency uses attempt count and age. It is not a return probability.</p>' +
          pair("Routing", s.source) +
          pair(
            "Intent signal",
            s.confidence == null ? "Rule-based" : s.confidence + "/100",
          ) +
          "<p>Similarity or model estimate, uncalibrated.</p>" +
          pair("Review", s.flag || "None") +
          pair("Language", langs[s.lang]) +
          pair("Carrier action", s.outcome || "Pending") +
          pair("Write issues", s.failures) +
          pair("Channel", s.channel) +
          pair("Attempted", date(s.attempted || s.created));
  $("detail").innerHTML =
    '<div class="detailtop"><div class="flex">' +
    avatar(s.brand) +
    "<div><h2>" +
    esc(s.awb) +
    "</h2><small>" +
    esc(s.brand) +
    " · " +
    esc(s.city) +
    " · Attempt " +
    s.attempt_no +
    "</small></div>" +
    sp +
    badge(s.state) +
    '</div><div class="tabs">' +
    ["Conversation", "Timeline", "Insights"]
      .map(
        (k, i) =>
          '<button data-tab="' +
          i +
          '" class="' +
          (i === tab ? "chosen" : "") +
          '">' +
          k +
          "</button>",
      )
      .join("") +
    '</div></div><div class="tools">' +
    icon(s.flag ? "flag" : "sparkles", 15) +
    esc(s.flag || labels[s.reason_code]) +
    sp +
    '<button data-tab="2">' +
    (score ? "Priority " + score : "View details") +
    '</button></div><div class="scroll" id="thread">' +
    contents +
    '</div><div class="actions"><button id="open">' +
    icon("external-link") +
    "Customer chat</button>" +
    (can && s.invite ? '<button id="invite">Telegram</button>' : "") +
    sp +
    (can
      ? '<button id="take" class="primary">' +
        icon(human ? "play" : "headset") +
        (human ? "Resume agent" : "Take over") +
        "</button>"
      : "") +
    (human
      ? '<form id="customForm"><input id="custom" placeholder="Write a safe desk reply" maxlength="320" required><button aria-label="Send reply">' +
        icon("send") +
        '</button></form><select id="canned" aria-label="Approved template"><option value="thanks">Checking shipment</option><option value="slot">Ask for slot</option><option value="ADDRESS_ISSUE">Ask for address</option><option value="pin">Ask for PIN</option><option value="close_politely">Close politely</option></select><button id="template">Send template</button>'
      : "") +
    "</div>";
  if (tab !== 2) $("thread").scrollTop = $("thread").scrollHeight;
  $("detail")
    .querySelectorAll("[data-tab]")
    .forEach(
      (b) =>
        (b.onclick = () => {
          tab = Number(b.dataset.tab);
          detail().catch((e) => toast(e.message));
        }),
    );
  $("open").onclick = () =>
    window.open("/#" + s.token, "_blank", "noopener,noreferrer");
  if (can)
    $("take").onclick = () =>
      act("case/" + s.id, { text: human ? "release" : "take" });
  if ($("invite"))
    $("invite").onclick = async () => {
      try {
        let j = await api("invite/" + s.id, {});
        prompt("Share privately · valid for 15 minutes", j.url);
      } catch (e) {
        toast(e.message);
      }
    };
  if (human) {
    if (same) {
      $("custom").value = draft;
      if (focus) $("custom").focus();
    }
    $("customForm").onsubmit = async (e) => {
      e.preventDefault();
      if (await act("case/" + s.id, { text: "custom:" + $("custom").value }))
        if ($("custom")) $("custom").value = "";
    };
    $("template").onclick = () =>
      act("case/" + s.id, { text: $("canned").value });
  }
}
const panel = (t, content) =>
  '<section class="card pad"><h2>' + esc(t) + "</h2>" + content + "</section>";
function breakdown(all, k, dictionary = {}) {
  const set = [...new Set(all.map((x) => x[k]))];
  return (
    set
      .map((key) => {
        const items = all.filter((x) => x[k] === key),
          n = items.filter(rescue).length,
          distribution = k === "reason_code";
        const value = distribution
          ? pct(items.length, all.length)
          : pct(n, items.length);
        return (
          '<div class="bars"><div class="flex">' +
          esc(dictionary[key] || key) +
          sp +
          "<small>" +
          (distribution ? items.length + " cases" : n + " / " + items.length) +
          "</small><b>" +
          value +
          '</b></div><div class="bar"><div style="width:' +
          value +
          '"></div></div></div>'
        );
      })
      .join("") || "<p>No data yet.</p>"
  );
}
function analytics(all) {
  let answered = all.filter((r) => r.first),
    n = all.filter(rescue).length,
    done = all.filter((r) => r.state === "Resolved");
  let series = "";
  for (let i = 6; i >= 0; i--) {
    let day = date(Date.now() / 1000 - 86400 * i, true),
      group = all.filter((r) => date(r.created, true) === day),
      rate = pct(group.filter(rescue).length, group.length);
    series +=
      '<div class="column" title="' +
      group.length +
      ' contacts"><b>' +
      rate +
      '</b><i style="height:' +
      (group.length ? (group.filter(rescue).length / group.length) * 74 : 0) +
      '%"></i><small>' +
      day +
      "</small></div>";
  }
  return (
    '<div class="analysis">' +
    panel(
      "Recovery by contact date",
      '<p>Last seven days · IST</p><div class="graph">' + series + "</div>",
    ) +
    panel(
      "Potential freight avoided",
      '<strong class="large">' +
        money(150 * n) +
        " – " +
        money(200 * n) +
        "</strong><p>Scenario only, if each accepted rescue prevents one return. No delivery scans verified.</p>" +
        pair("Rescue actions", n) +
        pair("Returns", all.filter((x) => x.outcome === "rto").length) +
        pair(
          "Average first reply",
          duration(
            answered.length
              ? answered.reduce((a, b) => a + b.first - b.created, 0) /
                  answered.length
              : null,
          ),
        ),
    ) +
    panel("Failure reasons", breakdown(all, "reason_code", labels)) +
    panel(
      "Resolution paths",
      pair("Agent only", done.filter((r) => !r.assisted).length) +
        pair("Desk assisted", done.filter((r) => r.assisted).length) +
        pair(
          "Pending writes",
          all.filter((r) => r.state === "Syncing").length,
        ) +
        pair(
          "Write issues recorded",
          all.reduce((a, r) => a + (r.failures || 0), 0),
        ) +
        pair(
          "Disputed attempts",
          all.filter((r) => r.flag === "Disputed attempt").length,
        ) +
        pair("Opted out", all.filter((r) => r.state === "Stopped").length),
    ) +
    panel("Rescue rate by brand", breakdown(all, "brand")) +
    panel("Rescue rate by language", breakdown(all, "lang", langs)) +
    "</div>"
  );
}
function integrations() {
  const c = snapshot.services;
  return (
    '<div class="analysis">' +
    [
      [
        "database",
        "Case storage",
        c.database,
        c.database === "SQLite"
          ? "Local development database. Use PostgreSQL on Vercel."
          : "Encrypted records · PostgreSQL",
      ],
      [
        "workflow",
        "TMS sandbox",
        snapshot.connected,
        "TMS_API_KEY · 50 shipments per manual sync",
      ],
      [
        "sparkles",
        "Gemini routing",
        c.gemini,
        "GEMINI_API_KEY · Only categorized signals leave the app.",
      ],
      [
        "send",
        "Telegram",
        c.telegram,
        "BOT_NAME, BOT_SECRET and BOT_TOKEN · Register the webhook, then invite a customer.",
      ],
      [
        "phone-call",
        "Twilio callback",
        c.voice,
        "One consenting test number · Requires a public HTTPS deployment.",
      ],
      [
        "mic",
        "Voice notes",
        c.transcription,
        "SPEECH_URL and SPEECH_TOKEN · Private speech worker",
      ],
      [
        "shield-check",
        "Evaluation hooks",
        c.evaluation,
        "EVAL_ENABLED · Switch off after judging.",
      ],
    ]
      .map(
        ([ic, name, state, hint]) =>
          '<div class="card pad"><div class="flex"><div class="ico">' +
          icon(ic) +
          "</div><h2>" +
          name +
          "</h2>" +
          sp +
          '<span class="badge ' +
          (state ? "green" : "") +
          '">' +
          (typeof state === "string"
            ? esc(state)
            : state
              ? "Configured"
              : "Off") +
          '</span></div><p class="note">' +
          hint +
          "</p></div>",
      )
      .join("") +
    '</div><p class="note">Configuration indicators reflect server settings. Run provider tests to verify delivery.</p>'
  );
}
function render() {
  if (!snapshot) return;
  const all = rows();
  $("desk").hidden = view !== 0;
  $("other").hidden = view === 0;
  $("metrics").hidden = view >= 2;
  $("title").textContent = sections[view][1];
  $("current").textContent = sections[view][1];
  $("subtitle").textContent = sections[view][2];
  $("demo").hidden = $("sync").hidden = view !== 0;
  $("csv").hidden = view > 1;
  $("nav").innerHTML = sections
    .map(
      ([ic, name], i) =>
        '<button data-view="' +
        i +
        '" class="' +
        (i === view ? "active" : "") +
        '">' +
        icon(ic) +
        name +
        "</button>",
    )
    .join("");
  $("health").innerHTML =
    '<i class="dot"></i>' +
    esc(snapshot.services.database) +
    " online<small>" +
    ($("mode").value === "Demo" ? "Simulated events" : "Sandbox workspace") +
    "</small>";
  if (view < 2) stats(all);
  if (view === 0) list();
  else if (view === 1) $("other").innerHTML = analytics(all);
  else if (view === 2)
    $("other").innerHTML = panel(
      "Latest activity",
      all
        .slice(0, 100)
        .map(
          (r) =>
            '<button class="row" data-id="' +
            r.id +
            '">' +
            avatar(r.brand) +
            "<div><b>" +
            esc(r.awb) +
            "</b><small>" +
            esc(r.brand) +
            "</small></div><div>" +
            esc(r.last || r.outcome || r.state) +
            "<small>" +
            date(r.updated) +
            "</small></div>" +
            badge(r.state) +
            "</button>",
        )
        .join("") || "<p>No events yet.</p>",
    );
  else $("other").innerHTML = integrations();
}
async function refresh() {
  if (busy) return;
  busy = true;
  try {
    if (cap) {
      const c = await api("chat");
      $("portal").hidden = false;
      $("who").innerHTML =
        avatar(c.brand) +
        "<div><h2>" +
        esc(c.brand) +
        "</h2><small>" +
        esc(c.mode) +
        " · " +
        esc(langs[c.lang]) +
        "</small></div>" +
        sp +
        badge(c.state);
      let key = JSON.stringify(c.events);
      if (key !== last) {
        $("history").innerHTML = c.events.map(message).join("");
        $("history").scrollTop = $("history").scrollHeight;
        last = key;
      }
      $("compose").hidden = c.state === "Stopped";
      $("mic").hidden =
        !c.voice || !window.MediaRecorder || !navigator.mediaDevices;
    } else {
      snapshot = await api("desk");
      $("entry").hidden = true;
      $("shell").hidden = false;
      if (first) {
        $("mode").value =
          snapshot.rows.some((r) => r.mode === "Sandbox") ||
          !snapshot.rows.length
            ? "Sandbox"
            : "Demo";
        first = false;
      }
      $("sync").disabled = !snapshot.connected;
      const brands = [...new Set(snapshot.rows.map((x) => x.brand))].sort();
      if ($("brand").length !== brands.length + 1)
        opts(
          "brand",
          "All brands",
          Object.fromEntries(brands.map((x) => [x, x])),
        );
      render();
    }
    $("live").innerHTML =
      '<i class="dot"></i>Live · ' +
      new Date().toLocaleTimeString("en-IN", {
        hour: "2-digit",
        minute: "2-digit",
        timeZone: "Asia/Kolkata",
      }) +
      " IST";
  } catch (e) {
    $("live").textContent = "Offline";
    $("health").textContent = "Connection lost";
    toast(e.message);
  } finally {
    busy = false;
  }
}
async function act(path, b = {}) {
  try {
    const j = await api(path, b);
    if (path === "poll") toast(j.scanned + " shipments scanned");
    if (path === "chat") $("text").value = "";
    if (path === "demo" || path === "poll") {
      reset();
      $("mode").value = path === "demo" ? "Demo" : "Sandbox";
    }
    await refresh();
    return true;
  } catch (e) {
    toast(e.message);
    return false;
  }
}
function reset() {
  page = 0;
  seg = 0;
  selected = "";
  tab = 0;
  for (const k of ["q", "brand", "reason", "lang", "state"]) $(k).value = "";
}
function theme() {
  document.documentElement.classList.toggle(
    "dark",
    localStorage.theme === "dark",
  );
  $("theme").innerHTML =
    localStorage.theme === "dark"
      ? icon("sun") + "Light mode"
      : icon("moon") + "Dark mode";
}
document
  .querySelectorAll(".logo")
  .forEach((n) => (n.innerHTML = $("logo").innerHTML));
$("theme").onclick = () => {
  localStorage.theme = localStorage.theme === "dark" ? "light" : "dark";
  theme();
};
theme();
$("out").innerHTML = icon("log-out") + "Sign out";
$("out").onclick = () => {
  sessionStorage.removeItem("token");
  location.reload();
};
$("login").onsubmit = (e) => {
  e.preventDefault();
  sessionStorage.token = $("token").value;
  $("token").value = "";
  refresh();
};
$("compose").onsubmit = async (e) => {
  e.preventDefault();
  $("send").disabled = true;
  await act("chat", { text: $("text").value });
  $("send").disabled = false;
};
$("glass").innerHTML = icon("search");
$("mobile").innerHTML = icon("menu");
$("filters").innerHTML = icon("sliders-horizontal");
$("prev").innerHTML = icon("chevron-left");
$("next").innerHTML = icon("chevron-right");
$("send").innerHTML = icon("send");
$("mic").innerHTML = icon("mic");
$("sync").innerHTML = icon("refresh-cw") + "Sync TMS";
$("csv").innerHTML = icon("download") + "Export CSV";
$("filters").onclick = () => ($("extra").hidden = !$("extra").hidden);
$("clear").onclick = () => {
  reset();
  render();
};
$("mobile").onclick = () =>
  document.querySelector("aside").classList.toggle("open");
document.addEventListener("click", (e) => {
  const nav = e.target.closest("[data-view]"),
    item = e.target.closest("[data-id]"),
    segment = e.target.closest("[data-seg]");
  if (!e.target.closest("#mobile,aside") || nav)
    document.querySelector("aside").classList.remove("open");
  if (nav) {
    view = +nav.dataset.view;
    render();
  }
  if (item) {
    if (view !== 0) {
      reset();
      view = 0;
    }
    selected = item.dataset.id;
    tab = 0;
    render();
    if (innerWidth <= 850) $("detail").scrollIntoView({ behavior: "smooth" });
  }
  if (segment) {
    seg = +segment.dataset.seg;
    page = 0;
    selected = "";
    render();
  }
});
opts("brand", "All brands", {});
opts("lang", "Languages", langs);
opts("reason", "All reasons", labels);
opts(
  "state",
  "All statuses",
  Object.fromEntries(
    [
      "Waiting",
      "Confirm",
      "Active",
      "Resolved",
      "Closed",
      "Stopped",
      "Human",
      "Syncing",
    ].map((x) => [x, x]),
  ),
);
for (const k of ["sort", "reason", "brand", "q", "lang", "state", "mode"])
  $(k).oninput = () => {
    if (k === "mode") reset();
    page = 0;
    selected = "";
    render();
  };
$("prev").onclick = () => {
  page--;
  selected = "";
  list();
  $("list").scrollTop = 0;
};
$("next").onclick = () => {
  page++;
  selected = "";
  list();
  $("list").scrollTop = 0;
};
for (const [id, path] of [
  ["demo", "demo"],
  ["sync", "poll"],
])
  $(id).onclick = async () => {
    $(id).disabled = true;
    await act(path);
    $(id).disabled = false;
  };
$("csv").onclick = () => {
  const cols = [
    "awb",
    "brand",
    "city",
    "lang",
    "reason_code",
    "state",
    "outcome",
    "attempt_no",
    "priority",
    "flag",
    "source",
    "confidence",
    "created_ist",
  ];
  const quote = (x) =>
    '"' +
    String(x ?? "")
      .replace(/^[\s]*[=+@-]/, "'$&")
      .replaceAll('"', '""') +
    '"';
  const lines = (view === 0 ? filtered() : rows()).map((r) =>
    cols
      .map((k) =>
        quote(
          k === "priority"
            ? priority(r)[0]
            : k === "created_ist"
              ? date(r.created)
              : r[k],
        ),
      )
      .join(","),
  );
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(["\ufeff" + [cols.join(","), ...lines].join("\r\n")], {
      type: "text/csv",
    }),
  );
  a.download = "Relay-" + $("mode").value + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
};
let recording;
$("mic").onclick = async () => {
  if (recording?.state === "recording") {
    recording.stop();
    return;
  }
  if (
    !confirm(
      "Send up to 25 seconds of audio to the configured private transcription worker? Review the draft before sending.",
    )
  )
    return;
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const rec = new MediaRecorder(stream),
      parts = [];
    recording = rec;
    rec.ondataavailable = (e) => parts.push(e.data);
    rec.onstop = async () => {
      stream.getTracks().forEach((t) => t.stop());
      $("mic").classList.remove("record");
      $("mic").innerHTML = icon("mic");
      try {
        toast("Transcribing…");
        let j = await api(
          "chat/transcribe",
          new Blob(parts, { type: rec.mimeType }),
        );
        $("text").value = j.text;
        toast("Review the transcript before sending.");
      } catch (e) {
        toast(e.message);
      }
    };
    rec.start();
    $("mic").classList.add("record");
    $("mic").innerHTML = icon("circle-stop");
    setTimeout(() => {
      if (rec.state === "recording") rec.stop();
    }, 25000);
  } catch (e) {
    stream?.getTracks().forEach((t) => t.stop());
    toast("Microphone unavailable. Type your message instead.");
  }
};
refresh();
setInterval(() => {
  if (!document.hidden && $("entry").hidden) refresh();
}, 6000);
