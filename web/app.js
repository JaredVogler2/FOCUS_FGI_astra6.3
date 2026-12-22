"use strict";
const $ = (s) => document.querySelector(s);
const esc = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const fmt = (x) => (x == null ? "Unknown" : x.toLocaleString("en-US"));
const date = (x, hour = false) =>
  !x
    ? "Unknown"
    : new Date(x).toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        timeZone: "UTC",
      }) + (hour && x.length > 10 ? " · " + x.slice(11, 16) : "");
const shift = new URLSearchParams(location.search).get("shift") || "day";
const shiftPath = (id, view) =>
  "?" + orgParams(new URLSearchParams({ shift: id })) + "#" + view;
const hours = () =>
  D.frozen.start.slice(11, 16) + "–" + D.frozen.end.slice(11, 16) + " UTC";
const shiftLabel = () =>
  creditLabel(D.schedule[shift]) +
  " · " +
  hours() +
  (D.schedule[shift].shift_number === 3
    ? " · Starts " +
      date(D.cutoff) +
      " (prior day) · " +
      overnightCredit(D.schedule[shift])
    : "");
let elapsed = 360,
  trackTeam = "",
  trackPerson = "",
  trackState = "Needs attention",
  playing = false,
  clockTimer,
  progress = null,
  trackGen = 0,
  closeFilter = "All";
const navs = {
  tracker: ["Shift tracker", "trend"],
  priorities: ["Priority work", "flag"],
  mechanics: ["Mechanic history", "person"],
  overview: ["Overview", "grid"],
  dispatch: ["Lead dispatch", "list"],
  mechanic: ["My work", "person"],
  fleet: ["Fleet outlook", "plane"],
  customer: ["Customer view", "calendar"],
  quality: ["Quality", "shield"],
  inspections: ["Inspections", "list"],
  supply: ["Supply chain", "box"],
  support: ["Support desk", "headset"],
  engineering: ["Engineering", "network"],
  performance: ["Performance", "bars"],
  outlook: ["Fleet plan", "plane"],
  economics: ["Fleet decisions", "trend"],
  reference: ["Scale replay", "clock"],
  sources: ["Data sources", "database"],
};
let handoffs = [],
  D,
  reviews = [],
  page,
  filters = {},
  segment = "All",
  offset = 0,
  chartRange = 14,
  person = "",
  team = "",
  chat = [],
  context = "";
const drawer = $("#drawer"),
  finder = $("#finder");
const badge = (s, c = "") =>
  `<span class="badge ${c}"><i class="dot"></i>${esc(s)}</span>`;
const info = (s) =>
  `<button class="info" aria-label="${esc(s)}" data-tip="${esc(s)}">${ico("info", 15)}</button>`;
const act = (s, a, cls = "btn", icon = "") =>
  `<button class="${cls}" data-action="${esc(a)}">${icon ? ico(icon, 16) : ""}${s}</button>`;
const link = (url, label, cls = "plain") =>
  `<a class="${cls}" href="#${url}">${label}${ico("arrow", 15)}</a>`;
const title = (name, sub, action = "") =>
  `<div class="title"><div><h1>${name}</h1><p>${sub}</p></div><div class="row">${action}</div></div>`;
const initials = (s) =>
  s
    .split(" ")
    .map((x) => x[0])
    .join("")
    .slice(0, 2);
const avatar = (s) =>
  `<span class="avatar ${["blue", "purple", "green", "orange"][s.charCodeAt(1) % 4]}">${esc(initials(s))}</span>`;
const unique = (a) => [...new Set(a)].sort();
const job = (k) => D.jobs.find((j) => j.id === k);
const part = (k) => D.parts.find((p) => p.id === k);
const aircraft = (k) => D.fleet.find((a) => a.id === k);
const next = () => D.jobs.filter((j) => j.status === "This shift");
const root = (j) => j.reason === "parts" || j.reason === "hold";
const why = (j) =>
  ({
    parts: "Awaiting arrival",
    hold: "Active hold",
    "unresolved dependency or cycle": "Predecessor",
  })[j.reason] || j.reason;
const latest = (k) =>
  handoffs.findLast((h) => h.job === k && h.elapsed <= elapsed);
const status = (j) =>
  badge(
    j.status,
    j.status === "Blocked" ? "red" : j.status === "Forecast" ? "blue" : "green",
  );
const helpRate =
  "Synthetic units per additional late hour for this aircraft. Shared by its jobs, never additive. Priority sorts by rate, then downstream count and time. This is not a guaranteed saving.";
const helpScore =
  "Closed work, 0–100. 60 points for throughput, 40 for plan adherence, less a sequence deduction. Based on standard person-minutes after verified relief.";
const helpShift =
  "Named and verified at the cutoff. Recheck prerequisites and current restrictions before work. Synthetic plan only.";
const helpBlocked =
  "Includes direct material or hold stops and every unplaced dependent operation. Open a row to trace its cause.";
const choose = (name, values, current, all = "") =>
  `<select aria-label="${esc(name)}" data-select="${esc(name)}">${all ? `<option value="">${esc(all)}</option>` : ""}${values.map((v) => `<option ${current === v ? "selected" : ""}>${esc(v)}</option>`).join("")}</select>`;
async function api(path, body) {
  if (reviewTab.handles(path, body))
    return reviewTab.request(path, body, shift);
  const r = await fetch(
    "./api/v1/" +
      path +
      (shift === "day" ||
      path.startsWith("blocker-review") ||
      path.startsWith("economics") ||
      path.startsWith("outlook")
        ? ""
        : (path.includes("?") ? "&" : "?") +
          "shift=" +
          encodeURIComponent(shift)),
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  if (r.headers.get("X-FGI-Workspace") === "synthetic-tab") reviewTab.enable();
  if (!r.ok && !r.headers.get("content-type")?.includes("application/json"))
    throw Error("Service unavailable. Please try again.");
  const x = await r.json();
  if (!r.ok)
    throw Object.assign(Error(x.error || "Request failed"), {
      status: r.status,
    });
  return x;
}
function toast(message) {
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => ($("#toast").hidden = true), 3800);
}
const isFleet = (current) => current === "economics" || current === "outlook";
function chrome() {
  const study =
    isFleet(page) && new URLSearchParams(location.search).has("study");
  const group = (s, ids) =>
    `<div class="navgroup">${s}</div>` +
    ids
      .map(
        (k) =>
          `<a href="${study && isFleet(k) ? "./" : ""}#${k}" ${!study && page === k ? 'aria-current="page" class="active"' : ""}>${ico(navs[k][1])}${navs[k][0]}</a>`,
      )
      .join("");
  $("#nav").innerHTML =
    `<div class="logo"><svg width="32" height="32" viewBox="0 0 34 34" aria-hidden="true"><path d="M1 6h32l-5 6H9z" fill="#eff7ff"/><path d="M5 15h21l-5 6H12z" fill="#6cb7ff"/><path d="M9 24h10l-5 6z" fill="#3980ff"/></svg>FOCUS <small>FGI</small></div>` +
    (isFleet(page) && !study ? "" : shiftStart.switcher("nav")) +
    (isFleet(page) && !study
      ? '<nav id="evNav" aria-label="Selected fleet"><div class="navgroup">Checking fleet…</div></nav>'
      : group("Operations", [
          "outlook",
          "overview",
          "priorities",
          "tracker",
          "dispatch",
          "mechanic",
          "fleet",
          "customer",
        ]) +
        group("Support", [
          "quality",
          "inspections",
          "supply",
          "support",
          "engineering",
        ]) +
        `<a href="./?cut=busy&amp;view=training#outlook" id="trainingLink">${ico("shield")}Certification &amp; training</a>` +
        group("Insights", [
          "economics",
          "performance",
          "mechanics",
          "reference",
          "sources",
        ]) +
        `<a href="./?study=all#outlook" id="schedulingStudy" ${study ? 'aria-current="page" class="active"' : ""}>${ico("bars")}Scheduling study</a>
    <a href="./analytics" id="runTimesLink">${ico("clock")}Run times</a>`) +
    `<details class="refLinks"><summary>${ico("database")}Developer guides</summary>
     <a href="./guide/index.html" id="integrationGuide">${ico("help")}Integration guide</a>
     <a href="./api-docs/index.html" id="apiDocs">${ico("box")}API reference</a></details>` +
    (isFleet(page) && !study
      ? `<div class="navgroup">Separate demo · UTC</div><a id="roleEntry" href="#overview">${ico("grid")}12-aircraft overview</a>`
      : "") +
    `<div class="navfoot">${act("Help & guide", "help", "navbtn", "help")}${isFleet(page) && !study ? shiftStart.switcher("nav") : ""}</div>`;
  $("#nav").scrollTop = 0;
  phoneBar();
  if (isFleet(page)) {
    $("#top").innerHTML = fleetView.top();
    return;
  }
  $("#top").innerHTML =
    `<button class="icon mobile" aria-label="Navigation" data-action="menu">${ico("menu")}</button>
 <button class="search" aria-label="Search SOI, line, part or BEMSID" data-action="search">${ico("search")}<span>Search SOI, line, people...</span><kbd>/</kbd></button>
 <div style="flex:1"></div><select class="shiftpick" data-select="Shift snapshot" aria-label="Shift snapshot" data-tip="Choose a credited shift. Third shift starts the prior evening at 22:00 UTC.">${Object.entries(
   D.schedule,
 )
   .map(
     ([id, name]) =>
       `<option value="${id}" ${shift === id ? "selected" : ""}>${date(name.credit_date)} · ${shiftOrdinal(name.shift_number)}</option>`,
   )
   .join(
     "",
   )}</select><span class="sim"><i class="dot"></i> Synthetic data</span>
 ${act("Ask FOCUS", "ask", "btn ask", "spark")}<button class="icon" aria-label="View help" data-action="help">${ico("help", 21)}</button>`;
}
function metric(label, value, detail, icon, color, action, hint) {
  return `<div class="metric"><div class="label">${label} ${info(hint)}</div><div class="symbol ${color}">${ico(icon, 19)}</div><div class="value">${value}</div><small>${detail}</small><button class="linkarea" aria-label="Explore ${label}" data-action="${action}"></button></div>`;
}
function chart(series = D.trend) {
  const values = series.slice(-chartRange),
    w = 560,
    h = 188,
    L = 32,
    R = 18,
    T = 12,
    B = 29;
  const low = values.some((r) => r.score != null && r.score < 50) ? 0 : 50;
  const x = (i) =>
      values.length === 1 ? w / 2 : L + ((w - L - R) * i) / (values.length - 1),
    y = (v) => T + ((100 - v) * (h - T - B)) / (100 - low);
  const pts = values.map((r, i) => [
    x(i),
    r.score === null ? null : y(r.score),
  ]);
  const line = pts
    .map(([a, b], i) =>
      b === null
        ? ""
        : i && pts[i - 1][1] !== null
          ? `C${a - (x(1) - L) / 2},${pts[i - 1][1]} ${a - (x(1) - L) / 2},${b} ${a},${b}`
          : `M${a},${b}`,
    )
    .join(" ");
  const labels = new Set();
  let lastX = Infinity;
  for (let i = values.length - 1; i >= 0; i--) {
    if (
      values[i].credit_date !== values[i + 1]?.credit_date &&
      lastX - x(i) >= 60
    ) {
      labels.add(i);
      lastX = x(i);
    }
  }
  return `<section class="panel chart"><div class="between"><h2>Performance trend ${info(helpScore)}</h2>${choose("Chart range", ["14 shifts", "7 shifts"], chartRange + " shifts")}</div>
 <div class="legend"><span><i></i>Shift score</span><span><i class="dashed"></i>Target 90</span></div>
 <svg viewBox="0 0 ${w} ${h}" role="group" aria-label="Review a closed shift">
 <defs><linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#4285ff" stop-opacity=".23"/><stop offset="1" stop-color="#4285ff" stop-opacity=".01"/></linearGradient></defs>
 ${(low === 0 ? [0, 20, 40, 60, 80, 90, 100] : [50, 60, 70, 80, 90, 100]).map((v) => `<text x="1" y="${y(v) + 4}">${v}</text><line x1="${L}" x2="${w - R}" y1="${y(v)}" y2="${y(v)}" stroke="${v === 90 ? "#e89a28" : "#e7edf5"}" stroke-dasharray="${v === 90 ? "6 5" : "3 3"}"/>`).join("")}
 ${values.length > 1 && values.every((x) => x.score != null) ? `<path d="${line}L${w - R},${h - B}H${L}Z" fill="url(#fill)"/>` : ""}<path d="${line}" fill="none" stroke="#2867ef" stroke-width="3"/>
 ${values
   .map(
     (
       r,
       i,
     ) => `<g tabindex="0" role="button" data-action="delta:${r.plan_id}" aria-label="Review ${creditLabel(r)}, score ${r.score ?? "withheld"}" data-tip="${creditLabel(r)} · Score ${r.score ?? "withheld"} · Review SOIs">
 ${r.score === null ? `<text x="${x(i)}" y="${h - B - 5}" text-anchor="middle">?</text>` : `<circle cx="${x(i)}" cy="${y(r.score)}" r="${r.selected || i === values.length - 1 ? 5 : 3.4}" fill="${r.selected || i === values.length - 1 ? "#2867ef" : "white"}" stroke="#2867ef" stroke-width="2"/>`}
 <rect x="${x(i) - 14}" y="4" width="28" height="${h - B}" fill="transparent"/>${labels.has(i) ? `<text text-anchor="middle" x="${Math.min(w - 24, x(i))}" y="${h - 6}">${date(r.credit_date)}</text>` : ""}</g>`,
   )
   .join("")}</svg></section>`;
}
function risk() {
  const list = D.fleet
    .map((a) => ({
      ...a,
      blocked: D.jobs.filter(
        (j) => inScopeRow(j) && j.aircraft === a.id && j.reason,
      ).length,
    }))
    .filter((a) => a.blocked)
    .sort((a, b) => b.rate - a.rate)
    .slice(0, 5);
  return `<section class="panel risk"><div class="between"><h2>Aircraft at risk ${info(helpRate)}</h2>${link("fleet", "View fleet")}</div><small>Top blocked aircraft by late-hour rate</small>
 <div class="risklist">${list.length ? "" : '<p class="muted">No blocked work in this organization.</p>'}${list.map((a, i) => `<button class="riskitem" data-air="${a.id}" data-tip="${a.blocked} blocked jobs · Release unknown · ${a.rate} units per late hour"><span>${a.id}</span><div class="track"><div style="width:${(a.rate / list[0].rate) * 100}%;background:${["#ed6556", "#f18752", "#f0a539", "#f2b44d", "#f2bf63"][i]}"></div></div><b>${a.rate} u/h</b></button>`).join("")}</div>
 <div class="row foot">${ico("info", 15)} ${D.penalty == null ? "Fleet penalty unknown · " + D.fleet.filter((a) => !a.finish).length + " releases unresolved" : fmt(D.penalty) + " units · All aircraft"}</div></section>`;
}
function overview() {
  queueMicrotask(refreshOverview);
  return (
    title(
      "Shift overview",
      `${ico("calendar", 15)} ${shiftLabel()} · Frozen plan ${D.frozen.id.slice(0, 8)}`,
      `<div class="overviewActions">${organizationControl()}${link("dispatch", "Open dispatch", "btn primary")}</div>`,
    ) +
    `<div class="pulse mb" id="overviewPulse" aria-live="polite">Checking provisional progress…</div>
    <div class="evPortal"><span>${ico("plane", 18)} This UTC role exercise uses the earlier assignment policy.</span>${link("outlook", "Open fleet plan with part ECDs", "plain")}</div>
    <div id="overviewBody">${management.level === "fgi" ? overviewBody(D.trend) : '<section class="panel">Checking closed shift evidence…</section>'}</div>`
  );
}
async function refreshOverview() {
  const box = $("#overviewBody"),
    strip = $("#overviewPulse");
  if (!box || !strip) return;
  const { level, unit } = management;
  const query = new URLSearchParams({ level, unit });
  if (level !== "fgi") {
    api("rollup?" + query)
      .then((d) => {
        if (!box.isConnected) return;
        if (d.revision !== D.revision)
          throw Error("Plan changed. Refresh this view.");
        box.innerHTML = overviewBody(d.trend);
        labelTables();
      })
      .catch((e) => {
        if (box.isConnected) box.textContent = e.message;
      });
  }
  try {
    const t = await api("tracker?" + query + "&elapsed=" + elapsed);
    if (!strip.isConnected) return;
    if (t.plan_id !== D.frozen.id || t.revision !== D.revision)
      throw Error("Plan changed. Refresh this view.");
    const n = t.summary;
    strip.innerHTML = `<div class="row pulseTime">${ico("trend", 18)} <div><strong>${clockText(elapsed)} · Intrashift</strong><small>Provisional · ${scopeText()}</small></div></div>
      <div class="pulseValues"><span><b>${n.confirmed_due}/${n.due}</b> due jobs confirmed</span><span><b>${n.late}</b> past due</span><span><b>${n.blocked}</b> blocked</span></div>
      <div class="row">${link("priorities", "Priorities", "plain")}${act("Tracker", "overviewtrack", "btn", "arrow")}</div>`;
  } catch (e) {
    if (strip.isConnected)
      strip.textContent = "Intrashift evidence unavailable. " + e.message;
  }
}
function overviewBody(trend) {
  const jobs = D.jobs.filter(inScopeRow),
    assigned = jobs.filter((j) => j.status === "This shift");
  const parts = D.parts.filter((p) => jobs.some((j) => j.soi === p.soi));
  const score = trend.at(-1).score;
  const change =
    score === null || trend.at(-2)?.score == null
      ? null
      : (score - trend.at(-2).score).toFixed(1);
  return (
    `<div class="grid metrics">
 ${metric("Last shift score", score === null ? "Withheld" : score + "<span>/ 100</span>", change === null ? "Comparison unavailable" : `<b class="${change >= 0 ? "positive" : "negative"}">${ico("trend", 15)} ${change >= 0 ? "+" : ""}${change}</b> vs previous shift`, "bars", "blue", "go:performance", helpScore)}
 ${metric("Assigned jobs", assigned.length, `<b class="positive">${unique(assigned.flatMap((j) => j.crew)).length} people</b> · ${assigned.filter((j) => j.protected).length} protected jobs`, "list", "green", "go:dispatch", helpShift)}
 ${metric("Blocked jobs", jobs.filter((j) => j.reason).length, "" + jobs.filter(root).length + " direct blockers · " + jobs.filter((j) => j.reason && !root(j)).length + " dependent", "alert", "red", "go:support", helpBlocked)}
 ${metric("Late parts", parts.length, "Across " + unique(parts.map((p) => p.aircraft)).length + " aircraft", "box", "orange", "go:supply", "Open shortages past the required time. Estimated arrival does not release work.")}
 </div><div class="grid split">${chart(trend)}${risk()}</div>` + queue()
  );
}

function table(headers, rows) {
  return rows.length
    ? `<div class="tablewrap"><table><thead><tr>${headers.map((h) => "<th>" + h + "</th>").join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`
    : '<div class="empty">No matching records. Try a different filter.</div>';
}
function crew(j) {
  if (!j.crew.length)
    return `<span class="muted">${j.reason === "parts" ? "Supply chain" : j.reason === "hold" ? "Production support" : "Awaiting release"}</span>`;
  return `<div class="row" data-tip="${j.crew.join(", ")}">${avatar(j.crew[0])}${j.crew[0]}${j.crew.length > 1 ? " +1" : ""}</div>`;
}
function jobrow(j) {
  return `<tr data-job="${j.id}"><td><button class="jobtitle" data-job="${j.id}">${j.title} ${j.protected ? ico("lock", 13) : ""}</button><small>SOI ${j.soi} · ${j.team}</small></td>
 <td>${j.aircraft}<small>Line ${j.line_number}</small></td><td>${crew(j)}</td><td>${j.start ? (j.status === "Forecast" ? date(j.start, true) : j.start.slice(11, 16) + " – " + j.end.slice(11, 16)) : why(j)}</td><td>${status(j)}<span class="obsSignal" id="signal-${j.soi}"></span>${latest(j.id) ? "<small>" + latest(j.id).state + "</small>" : ""}</td><td><b>${j.rate}</b> <span class="muted">u/h</span></td><td>${ico("right", 15)}</td></tr>`;
}
const columns = [
  "Operation",
  "Aircraft",
  "Assigned to / owner",
  "UTC / constraint",
  "Status",
  "Rate " + info(helpRate),
  "",
];
function queue() {
  const rows = D.jobs.filter(
    (j) =>
      inScopeRow(j) &&
      j.status !== "Forecast" &&
      (segment === "All" || j.status === segment),
  );
  return `<section class="panel tablepanel"><div class="between toolbar"><div class="row"><h2>Priority work</h2><span class="count">${rows.length}</span>${info(helpRate)}</div><div class="chips">${["All", "This shift", "Blocked"].map((v) => act(v, "segment:" + v, v === segment ? "on" : "")).join("")}</div></div>${table(columns, rows.slice(0, 6).map(jobrow))}<div class="between paging"><small>Top 6 by exposure and dependencies</small>${link("jobs", "View all jobs")}</div></section>`;
}
function jobsForPage() {
  let rows = D.jobs.slice();
  if (page === "dispatch")
    rows = next().sort((a, b) => a.start.localeCompare(b.start));
  if (page === "mechanic")
    rows = next()
      .filter((j) => j.crew.includes(person))
      .sort((a, b) => a.start.localeCompare(b.start));
  if (page === "quality") rows = rows.filter((j) => j.team === "Quality");
  if (page === "support") rows = rows.filter((j) => j.reason);
  rows = rows.filter(inScopeRow);
  return rows.filter(
    (j) =>
      (!filters.air || j.aircraft === filters.air) &&
      (!filters.team || j.team === filters.team) &&
      (!filters.state || j.status === filters.state) &&
      (!filters.owner ||
        (filters.owner === "Supply chain"
          ? j.reason === "parts"
          : filters.owner === "Production support"
            ? j.reason === "hold"
            : !root(j))) &&
      (!filters.protected || j.protected),
  );
}
function jobpage() {
  const desc = {
    jobs: [
      "All work",
      "Scheduled and unplaced operations · Ranked by aircraft rate and dependencies",
    ],
    dispatch: [
      "Lead dispatch",
      "Frozen dispatch · " + shiftLabel() + " · Start order, then exposure",
    ],
    mechanic: [
      "My work",
      "Select a crew member to view assignments or send engineering feedback.",
    ],
    quality: [
      "Quality queue",
      "Inspection and release gates · Open a job to check every predecessor.",
    ],
    support: [
      "Support desk",
      "Resolve direct stops first. Select a dependent job to trace its root cause.",
    ],
  }[page];
  const people = unique(
    next()
      .filter(inScopeRow)
      .flatMap((j) => j.crew),
  );
  if (page === "mechanic" && !people.includes(person)) person = people[0] || "";
  const rows = jobsForPage();
  const n = 12;
  return (
    title(
      ...desc,
      (page === "quality"
        ? link("inspections", "Inspection replay", "btn")
        : "") + act("Export CSV", "export", "btn", "download"),
    ) +
    `<div class="scopeFilter mb">${organizationControl()}</div>` +
    (page === "mechanic"
      ? !person
        ? '<div class="notice">No assignments for this organization in this shift.</div>'
        : `<section class="panel between mb"><div class="row">${avatar(person)}<div><h2>${person}</h2><small>${rows.length} assignments · ${rows.reduce((a, j) => a + j.minutes, 0)} standard minutes</small></div></div>${choose("Crew member", people, person)}</section>`
      : "") +
    (page === "quality"
      ? `<div class="notice">${ico("shield")} Inspection appointments require actual predecessor release. Forecast slots are provisional.</div>`
      : "") +
    (page === "dispatch"
      ? `<div class="notice">${ico("check")} Verified at ${D.cutoff.slice(11, 16)} UTC · ${rows.filter((j) => latest(j.id)).length} acknowledged · ${rows.filter((j) => latest(j.id)?.state === "Completion reported").length} completion reports · ${next().filter((j) => j.protected).length} locked assignments · Recheck live restrictions before work.</div>`
      : "") +
    (["dispatch", "mechanic", "quality"].includes(page)
      ? watchAssignments(rows)
      : "") +
    `<div class="filters">${choose(
      "Aircraft",
      localFleet().map((a) => a.id),
      filters.air,
      "All aircraft",
    )}
 ${
   !["quality", "mechanic"].includes(page)
     ? choose(
         "Team",
         D.organization.filter(inScopeRow).map((t) => t.team),
         filters.team,
         "All teams",
       )
     : ""
 }
 ${["jobs", "quality"].includes(page) ? choose("Status", ["This shift", "Blocked", "Forecast"], filters.state, "All statuses") : ""}
 ${page === "support" ? choose("Owner", ["Supply chain", "Production support", "Dependent"], filters.owner, "All blockers") : ""}
 ${page === "dispatch" ? act("Protected only", "pins", filters.protected ? "btn primary" : "btn", "lock") : ""}
 ${act("Reset", "reset", "plain")}</div>
 <section class="panel tablepanel"><div class="between toolbar"><h2>${page === "quality" ? "Inspections" : page === "support" ? "Blocked operations" : "Operations"} <span class="count">${rows.length}</span></h2>${act("Report issue", "report", "btn", "flag")}</div>
 ${table(columns, rows.slice(offset, offset + n).map(jobrow))}
 <div class="between paging"><small>${rows.length ? offset + 1 : 0}–${Math.min(offset + n, rows.length)} of ${rows.length}</small><div class="row"><button class="btn" data-action="prev" ${offset === 0 ? "disabled" : ""}>Previous</button><button class="btn" data-action="next" ${offset + n >= rows.length ? "disabled" : ""}>Next</button></div></div></section>` +
    (["support", "quality", "mechanic"].includes(page)
      ? ticketPanel(
          page === "quality"
            ? "Quality"
            : page === "mechanic"
              ? "My reports"
              : "Support",
        )
      : "")
  );
}
function localFleet() {
  if (management.level === "fgi") return D.fleet.slice();
  const jobs = D.jobs.filter(inScopeRow);
  return D.fleet
    .map((a) => {
      const matching = jobs.filter((j) => j.aircraft === a.id);
      return {
        ...a,
        open: matching.length,
        blocked: matching.filter((j) => j.reason).length,
      };
    })
    .filter((a) => a.open);
}
function fleetPage() {
  const safe = page === "customer",
    internal = !location.pathname.endsWith("/customer"),
    scoped = internal && management.level !== "fgi";
  const rows = (internal ? localFleet() : D.fleet.slice()).sort((a, b) =>
    safe ? a.goal.localeCompare(b.goal) : b.rate - a.rate,
  );
  const known = rows.filter((a) => a.finish);
  return (
    title(
      safe ? "Customer lookahead" : "Fleet outlook",
      `Scheduled 744 goals · ${known.length} of ${rows.length} releases modeled · UTC`,
      safe
        ? (location.pathname.endsWith("/customer")
            ? ""
            : '<a class="btn" href="./customer?shift=' +
              shift +
              '" target="_blank" rel="noopener">Clean view' +
              (scoped ? " · all FGI" : "") +
              "</a>") + act("Print outlook", "print", "btn", "download")
        : link("economics", "Fleet decisions", "btn primary") +
            link("customer", "Customer view", "btn"),
    ) +
    (internal
      ? `<div class="scopeFilter mb">${organizationControl()}</div>`
      : "") +
    (scoped
      ? `<p class="mb muted">Open and blocked counts reflect the selected work. Release dates${safe ? "" : " and penalties"} cover the entire aircraft.</p>`
      : "") +
    `<div class="notice">${ico("info")}Through-completion forecast as of ${date(D.cutoff, true)} UTC. Dates are estimates, not commitments. Unknown means open work lacks a verified placement.</div>
 <section class="panel tablepanel"><div class="between toolbar"><h2>Aircraft milestones</h2>${safe ? badge("Customer summary", "blue") : scoped ? badge("Whole-aircraft penalties", "blue") : D.penalty == null ? badge("Total penalty unknown", "orange") : badge(fmt(D.penalty) + " fleet units", "blue")}</div>` +
    table(
      [
        "Aircraft",
        "744 goal",
        "Forecast release",
        "Open jobs",
        "Blocked",
        ...(safe ? [] : ["Late rate", "Penalty units"]),
        "Outlook",
      ],
      rows.map(
        (a) =>
          `<tr ${safe ? "" : 'data-air="' + a.id + '"'}><td>${safe ? a.id : act(a.id, "air:" + a.id, "plain")}</td><td>${date(a.goal)}</td><td>${date(a.finish, true)}</td><td>${a.open}</td><td>${a.blocked}</td>${safe ? "" : `<td>${a.rate} u/h</td><td>${fmt(a.cost)}</td>`}<td>${!a.finish ? badge("Under review", "orange") : a.finish.slice(0, 10) > a.goal ? badge("Past goal", "red") : badge("On target", "green")}</td></tr>`,
      ),
    ) +
    "</section>"
  );
}
let supplyReading = false,
  supplyGen = 0;
const withObservations = () =>
  page === "tracker" ||
  page === "inspections" ||
  (page === "supply" && supplyReading);
const currentMaterials = () =>
  withObservations() && progress?.asof === instant(elapsed)
    ? progress.materials
    : D.etracs;
const instant = (m) =>
  new Date(Date.parse(D.cutoff) + m * 60000).toISOString().slice(0, 16) +
  "+00:00";
const estimateText = (p) =>
  date(p.ecd, true) + (p.ecd?.length === 10 ? " · date only" : "");
const needText = (p) =>
  p.late == null
    ? "Need unknown"
    : p.late
      ? p.late + " h late"
      : "Not past need";
async function readTracker(minute) {
  const t = await api("tracker?elapsed=" + minute);
  if (
    t.plan_id !== D.frozen.id ||
    t.revision !== D.revision ||
    t.asof !== instant(minute)
  )
    throw Error("Observation and plan do not match. Refresh before acting.");
  return t;
}
function supply() {
  const stamp = supplyReading ? instant(elapsed) : D.cutoff;
  const rev = ++supplyGen;
  if (supplyReading)
    queueMicrotask(async () => {
      try {
        const t = await readTracker(elapsed);
        if (rev !== supplyGen || page !== "supply") return;
        progress = t;
        $("#supplyBoard").innerHTML = materialBoard(t.materials);
        labelTables();
      } catch (e) {
        if (rev === supplyGen && $("#supplyBoard"))
          $("#supplyBoard").textContent = e.message;
      }
    });
  return (
    title(
      "Supply chain",
      "Synthetic ETRAC · " +
        date(stamp, true) +
        " UTC · Ranked by aircraft rate",
      act("How impact works", "help", "btn", "help"),
    ) +
    `<div class="evPortal"><span>${ico("box", 18)} Review original ECDs, the 3-week scheduling cap and actual arrivals in the Eastern fleet plan.</span><a href="./?cut=busy&amp;view=parts#outlook" class="plain">Open parts &amp; holds ${ico("arrow", 15)}</a></div>
     <div class="scopeFilter mb">${organizationControl()}</div><div class="between mb"><div role="group" aria-label="Material evidence time" class="materialSwitch">
 <button aria-pressed="${!supplyReading}" data-action="supply:opening">At cutoff · ${clockAt(0)}</button>
 <button aria-pressed="${supplyReading}" data-action="supply:tracker">Intrashift · ${clockAt(elapsed)}</button></div>
 ${link("tracker", "Set tracker time")}</div>
 <div class="notice">${ico("box")} <span>${supplyReading ? "Provisional observations. The dispatch list and crew stay frozen." : "Opening snapshot. Arrival simulations use the original cutoff."} An ECD is an estimated arrival. A required part must be in hand for firm dispatch.</span></div>
 <div id="supplyBoard" aria-live="polite">${supplyReading ? "Loading observations…" : materialBoard(D.etracs)}</div>` +
    ticketPanel("Supply chain")
  );
}
function materialBoard(rows) {
  if (management.level !== "fgi")
    rows = rows.filter((p) => job(p.soi) && inScopeRow(job(p.soi)));
  const active = rows
    .filter((p) => p.active && job(p.soi))
    .sort((a, b) => job(a.soi).rank - job(b.soi).rank);
  const changes = rows.filter(
    (p) => !p.active || p.history.length > 1 || p.recorded_at > D.cutoff,
  );
  const count = active.filter((p) => p.ecd_state === "Past ECD").length;
  const unknown = active.filter((p) => !p.ecd).length;
  const affected = unique(
    active.flatMap((p) => [p.soi, ...job(p.soi).downstream]),
  );
  return (
    `<section class="panel tablepanel"><div class="between toolbar"><div><h2>Late part impact</h2><small>${affected.length} distinct jobs on affected paths · ${count} past ECD · ${unknown} ECD unknown</small></div>${badge(active.length + " unresolved", active.length ? "red" : "green")}</div>` +
    table(
      [
        "Part",
        "Line / aircraft",
        "SOI · Task",
        "Need · UTC",
        "ECD · UTC",
        "Jobs affected",
        "Late rate",
        supplyReading ? "Action" : "What if?",
      ],
      active.map((p) => {
        const j = job(p.soi);
        return `<tr data-job="${p.soi}"><td><button class="jobtitle" data-job="${p.soi}">${p.name}</button><small>${p.part_number} · ${act(p.id, "impact:" + p.id, "plain")}</small></td><td>${p.line_number}<small>${j.aircraft}</small></td><td>${p.soi}<small>${j.title}</small></td><td>${date(p.need, true)}<small class="${p.late ? "negative" : ""}">${needText(p)}</small></td>
 <td>${estimateText(p)}<small class="${p.ecd_state === "Past ECD" ? "negative" : ""}">${p.ecd_state}</small></td>
 <td>${1 + j.downstream.length}<small>${j.status === "This shift" ? "On dispatch" : ""}</small></td>
 <td>${j.rate} u/h</td><td>${supplyReading ? act("Intervene", "supplyreport:" + p.id, "plain", "flag") : act("Arrival at cutoff", "scenario:" + p.id, "plain", "trend")}</td></tr>`;
      }),
    ) +
    "</section>" +
    (changes.length ? materialLog(changes, "Updates & arrivals") : "") +
    '<p class="small muted mt">Select an ETRAC number to review its history. Job counts include downstream dependencies and can overlap. Rates are per aircraft.</p>'
  );
}
function impactPanel(id) {
  const p = currentMaterials().find((r) => r.id === id);
  if (!p) throw Error("No matching ETRAC at this time.");
  const j = job(p.soi);
  const events = p.history
    .slice()
    .sort((a, b) => b.recorded_at.localeCompare(a.recorded_at));
  openPanel(
    "ETRAC " + id,
    `<h3>${p.name} · ${p.part_number}</h3><div class="row">${badge(p.ecd_state, p.active ? "orange" : "green")} ${badge(p.status)}</div>` +
      details({
        "Line number": p.line_number,
        "Shop Order Identifier (SOI)": j
          ? act(p.soi, "detail:" + p.soi, "plain")
          : p.soi,
        Task: j?.title || "Closed at cutoff",
        "Needed by": date(p.need, true),
        "Arrival ECD": estimateText(p),
        "Dependent jobs": j?.downstream.length ?? "—",
      }) +
      `<h3>ETRAC history</h3><p class="muted small">Latest records first · UTC · Estimates never confirm arrival.</p>
 ${events.map((r) => `<div class="deltaRow"><div class="between"><b>${date(r.recorded_at, true)}</b>${badge(r.status, r.status === "received" ? "green" : "blue")}</div><span>ECD · ${estimateText(r)}</span><small>Effective ${date(r.effective_at, true)} · Recorded ${date(r.recorded_at, true)}</small></div>`).join("")}
 <div class="row mt">${j ? act("View SOI", "detail:" + p.soi, "btn") : ""}${p.active && j ? act("Report to supply chain", "supplyreport:" + p.id, "btn primary", "flag") : ""}</div>
 <h3>Downstream jobs</h3>${chain(j?.downstream || [])}`,
    withObservations()
      ? "Provisional at " + clockText(elapsed)
      : "At cutoff · " + date(D.cutoff, true) + " UTC",
  );
}
function reportImpact(p) {
  if (!p?.active) throw Error("This impact is no longer active.");
  report(p.soi);
  $("#report [name=kind]").value = "Material";
  $("#report textarea").value =
    `${withObservations() ? clockText(elapsed) : clockText(0)} · ${p.id} · ${p.name} · ${materialText(p)}. Please confirm when the part is in hand.`;
  updateRoute();
}
function scoreDetails() {
  return `<h3>How the score works</h3><p>Pool frozen standard person-minutes. Subtract verified relief once. Throughput credits eligible extra work, while adherence counts only earned planned work.</p>
 <div class="formula">60 × throughput + 40 × adherence<br>− 10 × out-of-sequence / frozen</div><p>Throughput = (planned earned + eligible extra) / net plan, capped at 100%. Adherence = planned earned / net plan. Clamp to 0–100 and round once. Incomplete evidence or no net obligation withholds a score.</p><p>Target 90 is illustrative. Investigate blockers and evidence before attributing a shortfall. This synthetic measure is for teams, never individual appraisal.</p>`;
}
let reviewFilter = "All reviews";
function ticketPanel(scope) {
  const available = reviews
    .filter((t) => scopedMember(t.evidence))
    .filter((t) =>
      scope === "My reports"
        ? t.history[0].actor === person
        : scope === "Support"
          ? true
          : scope === "Engineering"
            ? t.recipients.some((x) => x.endsWith("engineering"))
            : t.recipients.includes(scope) ||
              (scope === "Supply chain" &&
                t.recipients.includes("Fulfillment")),
    );
  const rows = available
    .filter((t) => {
      if (reviewFilter === "Open") return t.state !== "Closed";
      if (reviewFilter === "Carried over")
        return t.carried && t.state !== "Closed";
      if (reviewFilter === "Closed") return t.state === "Closed";
      return true;
    })
    .sort(
      (a, b) =>
        Number(a.state === "Closed") - Number(b.state === "Closed") ||
        (job(a.job)?.rank ?? Infinity) - (job(b.job)?.rank ?? Infinity) ||
        a.evidence.rank - b.evidence.rank ||
        a.id - b.id,
    );
  const carried = available.filter(
    (t) => t.carried && t.state !== "Closed",
  ).length;
  return (
    `<section class="reviewPanel panel tablepanel mt"><div class="between toolbar"><h2>${scope === "My reports" ? scope : "Issue reviews"} <span class="count">${rows.length}</span></h2>
    ${choose("Review status", ["All reviews", "Open", "Carried over", "Closed"], reviewFilter)}
    ${act("New report", "report", "btn", "plus")}</div>
    ${carried ? `<div class="paging small muted">${carried} open from earlier shifts · Original job evidence stays with each review.</div>` : ""}` +
    (rows.length
      ? table(
          ["Issue", "SOI", "Original rate", "Owner", "Status", "Last response"],
          rows.map(
            (t) =>
              `<tr><td>${act("#" + t.id + " · " + esc(t.kind), "ticket:" + t.id, "plain")}<small>${creditLabel(t.origin)}</small></td><td>${esc(t.job)}<small>${D.completed[t.job] ? "Completed" : esc(job(t.job)?.status || "Outside current work")}</small></td><td>${t.evidence.rate == null ? "Unknown" : fmt(t.evidence.rate) + " u/h"}</td><td>${t.recipients.map(esc).join("<br>")}</td><td>${badge(t.state, t.state === "Closed" ? "green" : "orange")}</td><td>${esc(t.history.at(-1).note.slice(0, 44))}</td></tr>`,
          ),
        )
      : `<div class="empty">${available.length ? "No matching reviews. Try another status." : "No reports in this queue yet. Submit a job issue to start a review."}</div>`) +
    "</section>"
  );
}
function engineering() {
  return (
    title(
      "Engineering feedback",
      "Mechanic observations · Manufacturing and industrial engineering",
      act("Report issue", "report", "btn primary", "flag"),
    ) +
    `<div class="notice">${ico("network")} Manufacturing engineering and Industrial engineering both review precedence reports. Industrial engineering also reviews durations. Reviews never overwrite approved dependencies.</div>
 <div class="filters">${organizationControl()}${choose("Discipline", ["Manufacturing engineering", "Industrial engineering"], team, "All disciplines")}</div>` +
    ticketPanel(team || "Engineering") +
    `<section class="panel mt"><div class="between"><h2>Explore the precedence network</h2>${act("Find operation", "search", "btn", "search")}</div><p class="muted mt">Select an operation to inspect the release path and planned duration.</p>${chain(["WO-4101", "WO-4104", "WO-4107", "WO-4109", "WO-4111"])}</section>`
  );
}
function sources() {
  return (
    title(
      "Data sources",
      "Synthetic snapshot · " + D.revision,
      `<a class="btn" href="./openapi.json" target="_blank" rel="noopener">OpenAPI ${ico("arrow", 16)}</a>`,
    ) +
    `<section class="panel"><h2>Authority by record</h2>${Object.entries(
      D.sources,
    )
      .map(
        ([k, v]) =>
          `<div class="source"><strong>${k}</strong><span>${v}</span></div>`,
      )
      .join("")}</section>
 <section class="panel mt"><h2>Integration access</h2>
 <div class="row mt sourceGuides" role="group" aria-label="Integration guides">
   <a class="btn" href="./guide/index.html">Kiro handoff</a>
   <a class="btn" href="./guide/catalog.html">Data dictionary</a>
   <a class="btn" href="./api-docs/index.html">API reference</a>
 </div>
 <p class="muted mt">REST v1 · Read-only MCP tools over stdio · Synchronous Agent Communication Protocol discovery and runs. The inspections endpoint uses its own synthetic plan and evidence revision.</p>
 <p class="muted mt">${reviewTab.enabled ? "This demo keeps feedback, handoffs and team reasons in this tab." : "People using this local service share feedback, handoffs and team reasons."} Reports leave the opening plan unchanged.</p>
 <div class="row mt sourceLinks"><a class="plain" href="./api/v1/sources?shift=${shift}" target="_blank" rel="noopener">Provenance JSON</a><a class="plain" href="./agents" target="_blank" rel="noopener">Agent catalog</a></div></section>`
  );
}

function chain(ids) {
  return `<div class="chain">${
    ids.length
      ? ids
          .map((k) => {
            const j = job(k),
              p = currentMaterials().find((x) => x.id === k);
            if (D.completed[k])
              return `<div class="node"><span>SOI ${k} · ${date(D.completed[k], true)}</span>${badge("Completed", "green")}</div>`;
            return j
              ? `<button class="node" data-job="${k}"><span>${k} · ${j.title}</span>${status(j)}</button>`
              : p
                ? act(k + " · " + p.name, "impact:" + k, "btn", "box")
                : act(k, "air:" + k, "btn", "plane");
          })
          .join("")
      : "<small>None</small>"
  }</div>`;
}
function details(obj) {
  return (
    "<dl>" +
    Object.entries(obj)
      .map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`)
      .join("") +
    "</dl>"
  );
}
function openPanel(name, body, subtitle = "") {
  stopClock();
  if (finder.open) finder.close();
  drawer.innerHTML = `<div class="between dhead"><h2>${name}</h2><button data-action="close" class="icon" aria-label="Close panel">${ico("close", 22)}</button></div><div class="dbody">${subtitle ? `<p class="muted">${subtitle}</p>` : ""}${body}</div>`;
  reviewTab.notice(drawer);
  if (!drawer.open) drawer.showModal();
  drawer.scrollTop = 0;
  drawer.querySelector("button").focus();
  labelTables();
}
// A response belongs to its original open panel. An Escape, a new role or a
// different action must never let that response replace someone's current draft.
const activePanel = (node) => drawer.open && drawer.contains(node);
async function loadPanel(title, message, read) {
  openPanel(title, `<p class="muted" role="status">${esc(message)}</p>`);
  const pending = drawer.querySelector("[role=status]");
  try {
    const result = await read();
    if (activePanel(pending)) return result;
  } catch (err) {
    if (activePanel(pending)) pending.textContent = err.message;
  }
}
function observationCard(j, t) {
  const r = t.rows.find((x) => x.soi === j.soi);
  const impacts = t.materials.filter((p) => p.soi === j.soi);
  if (!r && !impacts.length) return "";
  const alerts = r ? isAttention(r) : impacts.some((p) => p.active);
  return `<section class="observation ${alerts ? "attention" : ""}"><div class="between"><b>Tracker · ${date(t.asof, true)} UTC</b>
    ${r ? badge(r.state, r.state === "Confirmed" ? "green" : alerts ? "red" : "blue") : badge("Observation", "blue")}</div>
    ${r?.reason ? `<span>${r.reason}</span>` : ""}
    ${r?.observed ? `<span>Finished ${r.finished.slice(11, 16)} · Confirmed ${r.observed.slice(11, 16)}</span>` : ""}
    ${impacts.map((p) => `<span>${p.id} · ${p.part_number} · ${p.name} · ECD ${estimateText(p)} · ${p.ecd_state}</span>`).join("")}
    ${r?.state === "Blocked" ? "<b>Blocked. Check with the lead before starting.</b>" : ""}
    <small>Provisional observations leave the opening plan unchanged.</small>
    ${r && alerts ? act("Intervene", "intervene:" + j.soi, "plain", "flag") : ""}</section>`;
}
function partDetail(p) {
  return `<div class="issue"><h3>${ico("box")} ${p.id} · ${p.name}</h3><p>${p.part_number} · Line ${p.line_number} · SOI ${p.soi}<br>At cutoff · ${needText(p)}. ECD ${estimateText(p)} · ${p.ecd_state}. No actual arrival at cutoff.</p>${act("Simulate arrival at cutoff", "scenario:" + p.id, "btn", "trend")}</div>`;
}
async function inspect(k) {
  const j = job(k);
  if (!j) return;
  const detail = await loadPanel(
    j.title,
    "Checking the assignment and latest observations…",
    async () => {
      const pair = await Promise.all([api("jobs/" + k), readTracker(elapsed)]);
      if (pair[0].revision !== D.revision)
        throw Error("Schedule changed. Refresh this view.");
      return pair;
    },
  );
  if (!detail) return;
  const [result, t] = detail;
  progress = t;
  openPanel(
    j.title,
    `<div class="row mt">${status(j)}${j.protected ? badge("Protected", "blue") : ""}${j.rework ? badge("Rework", "orange") : ""}</div>
 ${details({ Aircraft: act(j.aircraft, "air:" + j.aircraft, "plain"), ...(j.line_number ? { "Line number": j.line_number, "Shop Order Identifier (SOI)": j.soi } : {}), "Responsible team": j.team, "Assigned crew": j.crew.join(", ") || "Unassigned", "Start · UTC": date(j.start, true), Duration: j.minutes + " min", Tool: j.tool || "None", "Late rate": j.rate + " units / h" })}
 ${
   j.reason
     ? `<h3>What blocks this job?</h3>${result.causes.map((c) => `<div class="issue">${c.path.join(" → ")}<p>${c.reason}</p></div>`).join("") || why(j)}${result.causes
         .flatMap((c) => c.path.filter(part))
         .map((x) => partDetail(part(x)))
         .join("")}`
     : ""
 }
 ${observationCard(j, t)}
 ${j.status === "This shift" ? act("If this job slips", "miss:" + j.soi, "btn mt", "trend") : ""}
 ${crewEvidence(j)}
 ${handoffPanel(j)}
 <h3>Why this priority?</h3><p>${j.aircraft} carries ${j.rate} units per late hour. ${j.downstream.length} later operations depend on this job. Priority reflects the rate, then the number of dependent jobs, then timing. It does not override safety or locks.</p>
 <h3>Predecessors</h3>${chain(j.parents)}<h3>Direct successors</h3>${chain(j.children)}
 <div class="row mt">${act("Report issue", "report:" + k, "btn primary", "flag")}${act("Ask about job", "ask:" + k, "btn", "spark")}</div>
 <p class="muted small">Source · ${D.sources.plan} · ${D.revision}</p>`,
    k + " · " + j.aircraft,
  );
}
function airPanel(k) {
  const a = aircraft(k),
    rows = D.jobs.filter((j) => j.aircraft === k && inScopeRow(j));
  if (!a) return;
  openPanel(
    k,
    details({
      "Goal date": date(a.goal),
      "Forecast release": date(a.finish, true),
      "Modeled penalty": fmt(a.cost),
      Rate: a.rate + " u/h",
      "Blocked jobs": rows.filter((j) => j.reason).length,
    }) +
      "<h3>Direct blockers</h3>" +
      chain(rows.filter(root).map((j) => j.id)) +
      "<h3>Open operations</h3>" +
      chain(rows.map((j) => j.id)),
    scopeText() + " · Release and penalty cover the whole aircraft",
  );
}
function showScore() {
  if (page === "performance" && !perfResult)
    return openPanel(
      "Score guide",
      scoreDetails() + "<p>Choose a closed period to see the calculation.</p>",
    );
  const r =
    page === "performance" && perfResult
      ? [perfResult.summary]
      : D.history.slice(-4);
  const score =
    page === "performance" && perfResult
      ? perfResult.summary.score
      : D.trend.at(-1).score;
  if (score == null) return openPanel("Score withheld", scoreDetails());
  const sum = (k) => r.reduce((a, t) => a + t[k], 0),
    net = sum("B") - sum("E");
  openPanel(
    "Score · " + score.toFixed(1) + " / 100",
    scoreDetails() +
      details({
        "Frozen minutes": sum("B"),
        "Verified relief": sum("E"),
        "Net obligation": net,
        "Earned on plan": sum("P"),
        "Eligible extra": sum("X"),
        "Out of sequence": sum("S"),
        "Throughput points": (
          60 * Math.min(1, (sum("P") + sum("X")) / net)
        ).toFixed(2),
        "Adherence points": ((40 * sum("P")) / net).toFixed(2),
        "Sequence deduction": ((10 * sum("S")) / sum("B")).toFixed(2),
      }),
  );
}
function showHelp() {
  openPanel(
    "Workspace guide",
    `<h3>Start with your role</h3><p>This separate exercise uses UTC. For role shortcuts and the guided shift, use the <a class="plain" href="./?cut=busy#outlook">Eastern Fleet plan ${ico("arrow", 16)}</a></p>
 <p>Leads use Dispatch to see the next shift. Mechanics use My work to check their crew and report issues. Quality checks inspection gates. Supply chain traces shortages. Engineering reviews feedback and requests details.</p>
 <h3>Who owns this work?</h3><p>Choose Organization to see an MBU, a superintendent position or one team. Tap a name in the path to broaden or narrow the view. The selection follows you across role views and shifts. Job exports use the same filters. Related operations and whole-aircraft forecasts stay visible for context. The large fleet replay has a separate roster.</p>
 <h3>How do customer inspections work?</h3><p>Choose Inspections for a separate synthetic work list. Actual findings consume the estimate one at a time. Only an explicit completion of the write-up releases unused estimates. Resolve the tags and pass revalidation before closing the baseline SOI. Only dispatched SOIs earn completion credit.</p>
 <h3>What am I looking at?</h3><p>${helpShift} The clock is fixed to a synthetic shift. “This shift” is a verified booking, not evidence of completion. “Forecast” is future work. “Blocked” means unplaced.</p>
 <h3>Which job matters most?</h3><p>${helpRate} A missing release makes the fleet total unknown.</p>
 <h3>What identifies a job?</h3><p>SOI means Shop Order Identifier. Each SOI is one job. ETRAC links a part and its estimated arrival (ECD) to the affected line and SOI. Review the history under Supply chain.</p><h3>How does a shift close?</h3><p>The opening snapshot freezes the dispatch list and crew. Shift tracker shows provisional progress and new material issues without changing that plan. Switch to the next snapshot to see the confirmed delta in Performance. Only verified completions count, and new or missing rows do not earn credit.</p><h3>Which day counts?</h3><p>Third shift starts at 22:00 site time the prior evening. Sunday at 22:00 is Monday’s third shift. Wednesday at 22:00 is Thursday’s. The physical cutoff still controls 744 eligibility.</p><h3>How do I check a team?</h3><p>Choose an organization in Priorities, Tracker or Performance. In Performance, select a shift, a credit date or an inclusive date range. You can also compare the same shift type across days.</p><h3>Find evidence</h3><p>Press / to search. Select an operation to follow predecessor links or submit a report. Ask FOCUS traces IDs in this snapshot. Escape closes a panel.</p>
 ${scoreDetails()}<p><b>Synthetic data only.</b> Role views are demonstrations, not access controls. Never enter real records or personal details.</p>`,
  );
}
function report(k) {
  const j = job(k) || jobsForPage()[0] || D.jobs.find(inScopeRow);
  if (!j) return toast("No matching work in this organization.");
  const opt = (v, s = "") => `<option value="${esc(v)}">${esc(v + s)}</option>`;
  const option = (x) => opt(x.id, " · " + x.title);
  const jobs = D.jobs
    .filter((x) => inScopeRow(x) || x.id === j.id)
    .map(option)
    .join("");
  openPanel(
    "Report a job issue",
    `<form id="report"><label>Operation<select name="job">${jobs}</select></label>
 <label>Issue type<select name="kind">${Object.keys(D.routes)
   .map((x) => opt(x))
   .join("")}</select></label>
 <div class="notice" id="route"></div>
 <label id="relation">Proposed change<select name="relation"><option>Review</option><option>Add predecessor</option><option>Remove predecessor</option></select></label>
 <label id="observed">Observed elapsed minutes<input name="observed" type="number" min="1" max="10080" step="1" placeholder="Minutes worked on the operation"></label>
 <label id="related">Related operation<select name="related"><option value="">Choose an operation</option>${D.jobs.map(option).join("")}</select></label>
 <label>Reported by<select name="actor">${[
   ...new Set([
     ...(page === "mechanic" && person ? [person] : []),
     ...j.crew,
     "Shift lead",
     ...unique(
       next()
         .filter(inScopeRow)
         .flatMap((x) => x.crew),
     ),
   ]),
 ]
   .map((x) => opt(x))
   .join("")}</select></label>
 <label>Observation<textarea name="note" required maxlength="800" rows="5" placeholder="Which step needs to change and why? Use synthetic examples only."></textarea></label>
 <p class="error" role="alert"></p><button class="btn primary">Send to review</button></form>`,
    "Review requests cannot change the verified plan.",
  );
  $("#report [name=job]").value = j.id;
  $("#report [name=kind]").value =
    page === "supply"
      ? "Material"
      : page === "quality"
        ? "Inspection"
        : team === "Industrial engineering"
          ? "Duration"
          : "Precedence";
  updateRoute();
}
function updateRoute() {
  const kind = $("#report [name=kind]").value;
  $("#route").textContent =
    "Goes to " + D.review_recipients[kind].join(" and ");
  $("#related").hidden = kind !== "Precedence";
  $("#related select").required = !$("#related").hidden;
  $("#relation").hidden = kind !== "Precedence";
  $("#observed").hidden = kind !== "Duration";
  $("#observed input").disabled = kind !== "Duration";
  $("#observed input").required = kind === "Duration";
  const j = job($("#report [name=job]").value);
  if (kind === "Precedence") {
    const r = $("#relation select").value;
    $("#route").textContent +=
      " · Current predecessors: " + (j.parents.join(", ") || "none");
    if (r !== "Review")
      $("#route").textContent +=
        ". The related operation must finish before " + j.id + " starts.";
  } else if (kind === "Duration")
    $("#route").textContent += " · Planned duration: " + j.minutes + " min";
}
function ticket(id) {
  const t = reviews.find((r) => r.id === +id);
  if (!t) return;
  const steps = D.steps[t.state] || [],
    original = t.evidence;
  openPanel(
    "Issue #" + t.id + " · " + t.kind,
    `<div class="between mt">${badge(t.state, "blue")}<strong>${t.recipients.map(esc).join(" · ")}</strong></div>
 ${original.related_work ? `<p class="muted mt">Related SOI ${esc(original.related_work.soi)} · ${esc(original.related_work.team)} · ${esc(original.related_work.mbu)} · ${esc(original.related_work.superintendent)}</p>` : ""}
 <div class="notice mt">${ico("calendar")}<span>${t.carried ? "Carried over from " : "Reported in "}${creditLabel(t.origin)} · Plan ${esc(t.origin.plan_id.slice(0, 8))}<br>Line ${esc(original.line_number)} · ${esc(original.team)} · ${esc(original.title)}</span></div>
 ${t.relation ? details({ Change: t.relation, "Related → target": t.related + " → " + t.job, "Original parents": esc(original.parents.join(", ") || "None"), "Original downstream jobs": original.downstream.length }) : ""}
 ${t.observed ? details({ Planned: original.minutes + " min", Observed: t.observed + " min", Difference: (t.variance > 0 ? "+" : "") + t.variance + " min" }) : ""}
 ${chain([t.job, ...(t.related ? [t.related] : [])])}
 ${t.history.map((e) => `<div class="entry"><b>${esc(e.actor)} · ${e.state}</b><small>${creditLabel(e)} · Recorded ${e.created.slice(0, 16).replace("T", " ")} UTC</small><p>${esc(e.note)}</p></div>`).join("")}
 ${
   steps.length
     ? `<form id="reply"><input type="hidden" name="ticket" value="${t.id}"><input type="hidden" name="version" value="${t.version}">
 <label>Respond as<select name="actor">${unique([
   ...t.recipients,
   t.history[0].actor,
   "Shift lead",
 ])
   .map((x) => `<option>${esc(x)}</option>`)
   .join("")}</select></label>
 <label>Next step<select name="state">${steps.map((x) => `<option>${x}</option>`).join("")}</select></label>
 <label>Response<textarea name="note" rows="3" required maxlength="800"></textarea></label><p class="error" role="alert"></p><button class="btn primary">Save response</button></form>`
     : badge("Review complete", "green")
 }
 <p class="muted">The reporter can read replies in My work. Accepted recommendations still require independent validation and a new schedule.</p>`,
  );
}
function find() {
  if (drawer.open) drawer.close();
  finder.innerHTML = `<div class="row">${ico("search")}<input type="search" aria-label="Search" placeholder="SOI, line, aircraft, part or mechanic"><button class="icon" data-action="close" aria-label="Close search">${ico("close")}</button></div><div id="matches"></div>`;
  finder.showModal();
  finder.querySelector("input").focus();
  matches("");
}
function matches(x) {
  const q = x.trim().toLowerCase();
  const terms = q.split(/\s+/);
  const contains = (fields) =>
    terms.every((w) => fields.join(" ").toLowerCase().includes(w));
  if (page === "inspections") {
    $("#matches").innerHTML =
      inspection.matches(contains) ||
      '<div class="empty">No matching inspection evidence</div>';
    return;
  }
  const people = q
    ? D.mechanics
        .filter(
          (m) => scopedMember(m) && contains(["BEMSID", m.bemsid, m.name]),
        )
        .slice(0, 6)
        .map((m) =>
          act(
            m.name + " · " + m.bemsid,
            "worker:" + m.bemsid,
            "node",
            "person",
          ),
        )
        .join("")
    : "";
  const ids = [
    ...localFleet()
      .filter((a) => q && a.id.toLowerCase().includes(q))
      .map((a) => a.id),
    ...currentMaterials()
      .filter(
        (p) =>
          q &&
          scopedMember(job(p.soi)) &&
          contains([
            p.name,
            "ETRAC",
            p.id,
            p.part_number,
            "SOI",
            p.soi,
            "Line",
            p.line_number,
          ]),
      )
      .map((p) => p.id),
    ...D.jobs
      .filter(inScopeRow)
      .filter((j) =>
        contains([
          j.title,
          j.team,
          j.aircraft,
          "SOI",
          j.soi,
          "Line",
          j.line_number,
          ...j.crew,
          ...j.bemsids,
        ]),
      )
      .map((j) => j.id),
  ];
  $("#matches").innerHTML =
    people +
    (ids.length
      ? chain(ids.slice(0, 18))
      : people
        ? ""
        : '<div class="empty">No matching records</div>');
}
function ask(k) {
  const ci = page === "inspections" && inspection.active();
  if (ci && !k) context = ci;
  openPanel(
    "Ask FOCUS",
    `${management.level === "fgi" ? "" : '<div class="notice">Ask FOCUS can trace work across teams. Summary answers cover all FGI.</div>'}<p class="muted">Evidence guide · Synthetic opening plan at ${clockText(0)}. ${withObservations() ? "Includes observations through " + clockText(elapsed) + "." : "Use Shift tracker for intrashift questions."} Select a link to inspect a source record.</p><div id="conversation"></div>
 <div class="suggestions">${(ci ? ["All customer inspections", "Trace " + ci, "Why wait for revalidation?"] : [...(withObservations() ? ["Shift progress"] : []), "Top blockers", "Late parts", "Explain score"]).map((s) => act(s, "query:" + s, "btn")).join("")}</div>
 <form id="ask"><div class="row"><input name="question" placeholder="${ci ? "How many findings are open?" : "Why is WO-4111 blocked?"}" aria-label="Ask about work" required maxlength="500"><button class="btn primary" aria-label="Send question">${ico("send")}</button></div><p class="error" role="alert"></p></form>`,
  );
  conversation();
  if (k) return query("Trace " + k);
  else $("#ask input").focus();
}
function conversation() {
  $("#conversation").innerHTML = chat
    .map(
      ([q, r]) =>
        `<div class="question">${esc(q)}</div><p>${esc(r.answer)}</p>${isFleet(r.source) ? fleetView.links(r) : r.source === "inspections" ? inspection.links(r) : chain(r.links)}<small class="evSource">Source · ${esc(r.source)} · ${date(new Date(r.asof).toISOString(), true)} UTC · ${esc(r.revision)}</small>`,
    )
    .join("");
  drawer.scrollTop = drawer.scrollHeight;
}
async function query(q) {
  const form = $("#ask");
  if (!activePanel(form) || form.matches('[aria-busy="true"]')) return;
  const buttons = drawer.querySelectorAll(".suggestions button, #ask button");
  for (const button of buttons) button.disabled = true;
  form.querySelector(".error").textContent = "";
  form.setAttribute("aria-busy", "true");
  try {
    if (
      [
        "Shift progress",
        "Top blockers",
        "Late parts",
        "Explain score",
      ].includes(q)
    )
      context = "";
    const r = await api("ask", {
      question: isFleet(page) ? fleetView.question(q) : q,
      context: isFleet(page) ? fleetView.context() : context,
      ...(withObservations() ? { elapsed } : {}),
    });
    if (!activePanel(form)) return;
    context = r.context;
    chat.push([q, r]);
    if (form.elements.question.value === q) form.reset();
    conversation();
    form.elements.question.focus();
  } catch (e) {
    if (activePanel(form)) form.querySelector(".error").textContent = e.message;
  } finally {
    form.removeAttribute("aria-busy");
    for (const button of buttons) button.disabled = false;
  }
}

function render() {
  const views = {
    overview,
    tracker,
    dispatch: jobpage,
    mechanic: jobpage,
    quality: jobpage,
    inspections: inspection.pageHtml,
    support: jobpage,
    jobs: jobpage,
    customer: fleetPage,
    fleet: fleetPage,
    supply,
    engineering,
    performance: managementView,
    priorities: priorityView,
    mechanics: mechanicsView,
    sources,
    economics: fleetView.page,
    outlook: fleetView.page,
    reference,
  };
  $("#main").innerHTML = views[page]();
  scopeBar();
  labelTables();
}
const compactNav = matchMedia("(max-width: 1100px)");
let menuReturn;
function setMenu(open, restore = true) {
  const visible = open && compactNav.matches;
  const wasOpen = document.body.classList.contains("menu");
  if (visible && !wasOpen) menuReturn = document.activeElement;
  document.body.classList.toggle("menu", visible);
  for (const trigger of document.querySelectorAll('[data-action="menu"]')) {
    trigger.setAttribute("aria-controls", "nav");
    trigger.setAttribute("aria-expanded", String(visible));
  }
  for (const target of document.querySelectorAll("#shell, #dock, .skip"))
    target.inert = visible;
  if (visible) {
    $("#nav").scrollTop = 0;
    $("#nav a")?.focus({ preventScroll: true });
  } else if (wasOpen && restore) {
    const returnTo =
      menuReturn?.isConnected &&
      menuReturn.offsetWidth &&
      menuReturn !== document.body
        ? menuReturn
        : $("#top .mobile");
    returnTo?.focus({ preventScroll: true });
  }
}
compactNav.addEventListener("change", () => setMenu(false, false));
function route() {
  stopClock();
  const previous = page;
  page = location.hash.slice(1);
  context = "";
  if (!Object.hasOwn(navs, page) && page !== "jobs") page = "overview";
  filters = {};
  offset = 0;
  segment = "All";
  setMenu(false, false);
  drawer.close();
  finder.close();
  if (isFleet(previous) || isFleet(page)) chat = [];
  document.title = (navs[page]?.[0] || "All work") + " · FOCUS FGI";
  rememberFilters();
  chrome();
  render();
  setMenu(false, false);
  window.scrollTo(0, 0);
}
function download() {
  const data = [
    [
      "SOI",
      "Line number",
      "Credit date",
      "Shift",
      "Frozen plan ID",
      "Title",
      "Aircraft",
      "Team",
      "BEMSID",
      "Superintendent position",
      "MBU",
      "Status",
      "UTC start",
      "UTC finish",
      "Crew",
      "Protected",
      "Reason",
      "Revision",
    ],
    ...jobsForPage().map((j) => [
      j.soi,
      j.line_number,
      j.status === "This shift" ? D.schedule[shift].credit_date : "",
      j.status === "This shift" ? D.schedule[shift].shift_number : "",
      j.status === "This shift" ? D.frozen.id : "",
      j.title,
      j.aircraft,
      j.team,
      j.bemsids.join("; "),
      j.superintendent,
      j.mbu,
      j.status,
      j.start,
      j.end,
      j.crew.join("; "),
      j.protected,
      j.reason,
      D.revision,
    ]),
  ];
  saveCsv(data, page);
}
function saveCsv(data, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(
      [
        data
          .map((row) =>
            row
              .map((x) => '"' + String(x ?? "").replaceAll('"', '""') + '"')
              .join(","),
          )
          .join("\r\n"),
      ],
      { type: "text/csv" },
    ),
  );
  a.download = "synthetic-" + name + ".csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
async function action(s) {
  const [k, v] = s.split(":");
  if (k === "econ") return fleetView.action(v);
  if (k === "ci") return inspection.action(v);
  if (Object.hasOwn(managerActions, k)) return managerActions[k](v);
  if (k === "show") {
    trackState = v;
    return render();
  }
  if (k === "supply") {
    supplyReading = v === "tracker";
    return render();
  }
  if (k === "impact") return impactPanel(v);
  if (k === "supplyreport")
    return reportImpact(currentMaterials().find((p) => p.id === v));
  if (k === "detail") return inspect(v);
  if (k === "play") return toggleClock();
  if (k === "delta") return showDelta(v);
  if (k === "deltaexport") return downloadDelta();
  if (k === "scaledelta") {
    const close = await loadPanel(
      "Reference closeout",
      "Checking original assignments and the following snapshot…",
      () =>
        api(
          "reference/closure?scene=" +
            v +
            (ref.sample === "inspections" ? "&sample=inspections" : ""),
        ),
    );
    if (close && page === "reference" && ref.scene === v) showClose(close);
    return;
  }
  if (k === "intervene") return intervene(v);
  if (k === "trackteam") {
    trackTeam = v;
    trackPerson = "";
    trackState = "All";
    return render();
  }
  if (k === "focus") {
    trackState = "Needs attention";
    return refreshTracker();
  }
  if (k === "rnext" || k === "rprev") {
    ref.offset += k === "rnext" ? 25 : -25;
    return render();
  }
  if (k === "go") {
    if (page === "overview" && v === "performance") {
      management.period = "shift";
      management.plan_id = D.trend.at(-1).plan_id;
    }
    location.hash = v;
    return;
  }
  if (k === "segment") segment = v;
  else if (k === "prev") offset -= 12;
  else if (k === "next") offset += 12;
  else if (k === "pins") {
    offset = 0;
    filters.protected = !filters.protected;
  } else if (k === "reset") {
    offset = 0;
    filters = {};
  } else if (k === "team")
    return openPanel(
      v + " · Team evidence",
      teamInfo(v) +
        table(
          ["UTC", "Net min", "Earned", "Extra", "Sequence"],
          D.history
            .filter((x) => x.team === v)
            .reverse()
            .map(
              (x) =>
                `<tr><td>${date(x.at, true)}</td><td>${x.B - x.E}</td><td>${x.P}</td><td>${x.X}</td><td>${x.S}</td></tr>`,
            ),
        ),
    );
  else if (k === "scenario") return scenario(v);
  else if (k === "print") return window.print();
  else if (k === "ticket") {
    const entries = await loadPanel(
      "Review",
      "Checking the current response…",
      () => api("reviews"),
    );
    if (!entries) return;
    reviews = entries;
    return ticket(v);
  } else
    return {
      menu: () => setMenu(!document.body.classList.contains("menu")),
      search: find,
      ask,
      close: () => {
        finder.close();
        drawer.close();
      },
      help: () =>
        isFleet(page)
          ? fleetView.action(
              new URLSearchParams(location.search).has("study")
                ? "studyHelp"
                : "help",
            )
          : showHelp(),
      air: airPanel,
      score: showScore,
      report,
      query,
      export: download,
    }[k]?.(v);
  render();
}
document.addEventListener("click", async (e) => {
  const t = e.target.closest("[data-action],[data-job],[data-air],[data-tip]");
  $("#tip").hidden = true;
  if (e.target === $("#shade") || e.target.closest("#nav a, #nav .navbtn"))
    setMenu(false);
  const section = e.target.closest("#evNav a[data-fleet-tab]");
  if (
    section &&
    !e.ctrlKey &&
    !e.metaKey &&
    !e.shiftKey &&
    !e.altKey &&
    e.button === 0
  ) {
    e.preventDefault();
    const tab = section.dataset.fleetTab;
    return fleetView.action(
      page === "outlook" && tab === "planes" ? "start" : tab,
    );
  }
  if (e.target === drawer || e.target === finder) {
    const r = e.target.getBoundingClientRect();
    if (
      e.clientX < r.left ||
      e.clientX > r.right ||
      e.clientY < r.top ||
      e.clientY > r.bottom
    )
      e.target.close();
  }
  if (!t) return;
  try {
    if (t.dataset.action) await action(t.dataset.action);
    else if (t.dataset.job) await inspect(t.dataset.job);
    else if (t.dataset.air) airPanel(t.dataset.air);
    else if (t.matches("button.info")) showTip(t);
    else if (t.closest("[data-job]"))
      await inspect(t.closest("[data-job]").dataset.job);
  } catch (err) {
    toast(err.message);
  }
});
document.addEventListener("change", (e) => {
  const t = e.target,
    s = t.dataset.select;
  if (t.closest("#report")) updateRoute();
  if (!s) return;
  if (s === "Shift snapshot") {
    location.href =
      page === "inspections"
        ? inspection.selectSection(t.value)
        : shiftPath(t.value, page);
    return;
  }
  if (s === "Review status") {
    reviewFilter = t.value;
    return render();
  }
  if (s === "Tracker team") {
    trackTeam = t.value;
    trackPerson = "";
    return render();
  }
  if (s === "Tracker crew") {
    trackPerson = t.value;
    return refreshTracker();
  }
  if (s === "Tracker status") {
    trackState = t.value;
    return refreshTracker();
  }
  if (s === "Delta status") {
    closeFilter = t.value;
    return deltaTable();
  }
  if (s === "Closed shift") {
    return showDelta(t.value);
  }

  if (s === "Evidence sample") {
    ref.sample =
      t.value === "Customer inspections"
        ? "inspections"
        : t.value === "12-hour control"
          ? "control"
          : "current";
    ref.offset = 0;
    ref.q = "";
    return render();
  }
  if (s === "Replay cut" || s === "Replay state") {
    ref[s === "Replay cut" ? "scene" : "status"] = t.value;
    ref.offset = 0;
    return render();
  }
  if (s === "Chart range") chartRange = parseInt(t.value);
  else if (s === "Discipline") team = t.value;
  else if (s === "Crew member") {
    person = t.value;
    filters = {};
  } else
    filters[
      { Aircraft: "air", Team: "team", Status: "state", Owner: "owner" }[s]
    ] = t.value;
  offset = 0;
  render();
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    p = Object.fromEntries(new FormData(form));
  const button = form.querySelector("button");
  if (form.id === "rsFind")
    return fleetView.action("committed", $("#rsQuery").value);
  if (form.id === "fleetFilter") return fleetView.filter(p);
  if (form.id === "replay") {
    ref.q = p.q.trim();
    ref.offset = 0;
    return render();
  }
  if (!["ask", "handoff", "report", "reply"].includes(form.id)) return;
  button.disabled = true;
  try {
    if (form.id === "ask") return await query(p.question);
    if (form.id === "handoff") {
      await api("handoffs", {
        ...p,
        elapsed,
        version: +p.version,
        revision: D.revision,
      });
      handoffs = await api("handoffs");
      render();
      if (activePanel(form)) return await inspect(p.job);
      return toast("Handoff recorded.");
    }
    if (form.id === "reply") {
      p.ticket = +p.ticket;
      p.version = +p.version;
    }
    if (p.observed) p.observed = Number(p.observed);
    const result = await api("reviews", { ...p, revision: D.revision });
    reviews = await api("reviews");
    render();
    if (activePanel(form)) ticket(result.ticket);
    else toast("Feedback recorded.");
  } catch (err) {
    if (activePanel(form))
      form.querySelector(".error").textContent = err.message;
    else toast(err.message);
  } finally {
    button.disabled = false;
  }
});
document.addEventListener("input", (e) => {
  if (e.target.closest("#finder")) matches(e.target.value);
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    setMenu(false);
    $("#tip").hidden = true;
  }
  if (
    !location.pathname.endsWith("/customer") &&
    !document.body.classList.contains("menu") &&
    e.key === "/" &&
    !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName) &&
    D
  ) {
    e.preventDefault();
    if (isFleet(page)) return fleetView.find();
    find();
  }
});
function showTip(t) {
  const tip = $("#tip"),
    r = t.getBoundingClientRect();
  tip.textContent = t.dataset.tip;
  tip.hidden = false;
  tip.style.left =
    Math.max(
      10,
      Math.min(
        innerWidth - tip.offsetWidth - 12,
        r.left + r.width / 2 - tip.offsetWidth / 2,
      ),
    ) + "px";
  tip.style.top =
    (r.top > tip.offsetHeight + 15
      ? r.top - tip.offsetHeight - 8
      : r.bottom + 8) + "px";
}
for (const ev of ["mouseover", "focusin"])
  document.addEventListener(ev, (e) => {
    const t = e.target.closest("[data-tip]");
    if (t) showTip(t);
  });
for (const ev of ["mouseout", "focusout", "scroll"])
  document.addEventListener(ev, () => ($("#tip").hidden = true), true);
window.addEventListener("hashchange", () => {
  if (D && !location.pathname.endsWith("/customer")) {
    route();
    if (!reviewTab.enabled)
      refreshLog().catch(() => toast("Journal unavailable"));
  }
});
async function init() {
  if (location.pathname.endsWith("/customer")) {
    const ci =
      new URLSearchParams(location.search).get("view") === "inspections";
    D = await api(ci ? "inspections/customer" : "customer");
    page = "customer";
    document.body.className = "customer";
    $("#main").innerHTML = ci ? inspection.customer() : fleetPage();
    labelTables();
    return;
  }
  const snapshot = await api("snapshot");
  if (reviewTab.enabled && !location.hash && !location.search) {
    history.replaceState(null, "", "./?cut=busy#outlook");
  }
  const state = reviewTab.enabled
    ? await reviewTab.restore($("#main"), shift)
    : await Promise.all([api("reviews"), api("handoffs")]);
  if (!state) return;
  D = snapshot;
  [reviews, handoffs] = state;
  person = next()[0]?.crew[0] || "";
  initializeSelection();
  route();
  if (reviewTab.enabled) return;
  setInterval(() => {
    if (!document.hidden && !drawer.open && !finder.open)
      refreshLog().catch(() =>
        toast("Journal unavailable. Refresh before acting."),
      );
  }, 15000);
}
init().catch(
  (e) =>
    ($("#main").innerHTML =
      '<div class="empty">Unable to load the verified board. ' +
      esc(e.message) +
      ' <a href="./">Reset and retry</a></div>'),
);

function handoffPanel(j) {
  if (j.status !== "This shift") return "";
  const h = latest(j.id),
    done = h?.state === "Completion reported",
    state = !h || done ? "Acknowledged" : "Completion reported";
  return `<section class="handoff"><h3>Shift handoff</h3>
 <p>${h ? esc(h.actor) + " · " + h.state : "Waiting for acknowledgment"}</p>
 <form id="handoff">
 <input type="hidden" name="job" value="${j.id}"><input type="hidden" name="version" value="${h?.id || 0}"><input type="hidden" name="state" value="${state}">
 <label>Crew member<select name="actor">${j.crew.map((n) => `<option ${person === n ? "selected" : ""}>${n}</option>`).join("")}</select></label>
 <p class="error" role="alert"></p>
 <button class="btn">${done ? "Retract completion report" : h ? "Report completion" : "Acknowledge assignment"}</button></form>
 <small>Report time ${clockAt(elapsed)} UTC · Unconfirmed reports never release work or change the score.</small></section>`;
}

function scenario(k) {
  const p = part(k),
    s = p.scenario;
  openPanel(
    "If " + k + " arrived at cutoff",
    `<div class="notice">${ico("shield")} Independently verified simulation · Frozen plan unchanged</div>
 <h3>${p.name} · ${p.aircraft}</h3><p>Assume one actual arrival at ${D.cutoff.slice(11, 16)} and solve the fleet again with the same protected commitments. The ECD only estimates arrival.</p>
 ${details({ "Current release": "Unknown", "Simulated release · UTC": date(s.release, true), "Simulated aircraft cost": fmt(s.cost) + " units", "Known releases": s.coverage + " of " + D.fleet.length, "Protected assignments kept": s.protected_kept, "Changed shift bookings": s.displaced.length })}
 <p>Unresolved finishes prevent a fleet savings claim.</p>
 <h3>Other releases delayed or lost</h3>${chain(s.moved_later)}
 <h3>Newly placed jobs · ${s.newly_placed.length}</h3><p class="muted small">Links below show the original plan.</p>${chain(s.newly_placed)}
 ${s.displaced.length ? `<details class="mt"><summary>Displaced or reassigned shift work (${s.displaced.length})</summary>${chain(s.displaced)}</details>` : ""}`,
  );
}
async function refreshLog() {
  const [r, h] = await Promise.all([api("reviews"), api("handoffs")]);
  if (
    JSON.stringify(r) === JSON.stringify(reviews) &&
    JSON.stringify(h) === JSON.stringify(handoffs)
  )
    return;
  reviews = r;
  handoffs = h;
  if (!drawer.open && !finder.open) render();
}

function labelTables() {
  document.querySelectorAll("table").forEach((table) => {
    const headers = [...table.querySelectorAll("th")].map((th) =>
      th.textContent.trim(),
    );
    table
      .querySelectorAll("tbody tr")
      .forEach((tr) =>
        [...tr.cells].forEach((td, i) => (td.dataset.label = headers[i])),
      );
  });
}
function teamInfo(name) {
  const last = D.history.findLast((r) => r.team === name);
  const priorities = next()
    .filter((j) => j.team === name)
    .slice(0, 3)
    .map((j) => j.id);
  const blocked = D.jobs
    .filter((j) => j.team === name && j.reason)
    .slice(0, 3)
    .map((j) => j.id);
  return `<h3>Last closed shift</h3>${details({ "Shift score": D.teams.find((t) => t.name === name).score + " / 100", "Net planned minutes": last.B - last.E, "Earned planned minutes": last.P, "Remaining gap": last.B - last.E - last.P })}
 <h3>Highest exposure this shift</h3>${chain(priorities)}
 <h3>Current blockers</h3>${chain(blocked)}
 <p class="muted small">Today’s constraints do not establish the cause of a previous shift’s gap.</p>
 <h3>Closed shift history</h3>`;
}

const ref = {
  scene: "initial",
  q: "",
  status: "This shift",
  offset: 0,
  sample:
    new URLSearchParams(location.search).get("sample") === "inspections"
      ? "inspections"
      : "current",
};
let generation = 0;
function readiness(r) {
  const { receipt, display_timing, fallback_paths = [], readiness: test } = r;
  const timings = display_timing || r.timing;
  const columns = display_timing
    ? ["Input pull", "Verified file", "Desktop", "Phone", "Forecast"]
    : ["Input pull", "Verified file", "Forecast"];
  const paths = {
    full: "Full rebuild",
    delta: "Incremental",
    reuse: "Verified reuse",
  };
  const scope =
    "This synthetic trial includes every ordinary refresh path. Initial builds and exceptional recovery are timed separately. Live systems and physical phones remain untested.";
  const measured = test.measured_display && display_timing;
  const verdict = measured
    ? badge(
        `${test.passed}/${test.ordinary_paths} within ${test.limit_s / 60} min`,
        test.passed === test.ordinary_paths ? "green" : "red",
      )
    : badge("Display unmeasured", "orange");
  const note = measured
    ? `Verified all ${fmt(receipt.rendered.verified_rows)} assignments on desktop, then phone. The phone time includes both checks.`
    : "File readiness only. This trial did not measure a browser.";
  const noteFallback = fallback_paths.length
    ? " The affected paths include the full rebuild in the original timer."
    : "";
  const slowest = measured
    ? `<div class="clockStats">
    <div><small>Slowest usable board</small><strong>${test.slowest_display_s.toFixed(2)} s</strong>
    <small>${esc(paths[test.slowest_mode])} · ${esc(test.slowest_scene)}</small></div>
    <div><small>Slowest forecast</small><strong>${test.slowest_forecast_s.toFixed(2)} s</strong><small>Separate publication</small></div>
    <div><small>Fallbacks timed</small><strong>${test.fallbacks}</strong><small>Full rebuilds included</small></div>
  </div>`
    : "";
  const cut = receipt.ordinary
    ? "Ordinary cycle"
    : receipt.scene === "initial"
      ? "Initial build · separate timing"
      : "Recovery · separate timing";
  return `<section class="panel tablepanel mb" id="readiness">
    <div class="between toolbar" id="cycleHealth"><div><h2>15-minute test ${info(scope)}</h2><small class="muted">Ordinary cycles in this trial</small></div>${verdict}</div>
    ${slowest}
    <details class="clockHelp"><summary>How is readiness measured?</summary>
      <p>${scope} The clock starts at the earlier of cutoff or first input pull. A verified file includes the solve, independent checks and full readback. A usable board requires the entire dispatch list to render. Forecast publication is timed separately from the same start.</p>
    </details>
    <div class="between toolbar"><h2>Verified readiness</h2>${badge(cut, "blue")}</div>
    ${table(
      ["Refresh path", ...columns],
      Object.keys(paths).map(
        (k) =>
          `<tr><td>${paths[k]}${fallback_paths.includes(k) ? "<small>Fallback included</small>" : ""}</td>${[r.pull_timing[k], ...timings[k]].map((t, j) => `<td data-stage="${columns[j]}">${t.toFixed(3)} s</td>`).join("")}</tr>`,
      ),
    )}
    <div class="paging small muted">Cumulative seconds from cutoff or first pull. ${note}${noteFallback}</div>
    <div class="paging small muted">${fmt(receipt.planned)} placed · ${fmt(receipt.open - receipt.planned)} blocked · ${receipt.protected} protected · ${receipt.forecast.slice(0, 12)} · Synthetic benchmark, separate from the role demo</div>
  </section>`;
}

function scaleOptions(r) {
  const values = r.primary_attached
    ? ["Attached run", "Customer inspections"]
    : ["Three shifts", "12-hour control", "Customer inspections"];
  const v =
    ref.sample === "inspections"
      ? "Customer inspections"
      : ref.sample === "control"
        ? "12-hour control"
        : values[0];
  return `<div class="filters"><span class="muted">Evidence sample</span>${choose("Evidence sample", values, v)}</div>`;
}
function inspectionScale(r) {
  const b = r.receipt.inspections;
  if (!b) return "";
  return `<section class="panel mb"><div class="between toolbar"><h2>Customer inspection workload</h2>${link("inspections", "Explore tag replay")}</div>
   <div class="clockStats">
    <div><small>Forecast only</small><strong>${fmt(b.forecast_only)}</strong><small>${fmt(b.blocked_estimates)} held · ${fmt(b.released)} estimates released</small></div>
    <div><small>Open actual tags</small><strong>${fmt(b.open_actual)}</strong><small>${fmt(b.issued)} written · ${fmt(b.actual_minutes / 60)} h remaining</small></div>
    <div><small>Inspection duties</small><strong>${fmt(b.appointments)}</strong><small>In addition to ${fmt(r.receipt.next_shift)} assigned SOIs</small></div>
   </div>
   <p class="muted small mt">${fmt(b.families)} baseline inspections · ${fmt(b.closed_writeups)} explicit write-up completions. The full lead board includes the scheduled inspection duties. Only SOIs count in the job list and performance.</p>
   ${
     r.appointments?.length
       ? `<details class="mt"><summary>See ${r.appointments.length} scheduled inspection duties</summary>${table(
           ["Baseline", "Aircraft", "Line", "Activity", "Crew", "UTC"],
           r.appointments.map(
             (a) =>
               `<tr><td>${esc(a.soi)}</td><td>${esc(a.aircraft)}</td><td>${esc(a.line_number)}</td><td>${a.phase === "opening" ? "Opening" : "Revalidation"}</td><td>${esc(a.crew.join(", "))}</td><td>${esc(a.start.slice(11, 16))}–${esc(a.end.slice(11, 16))}</td></tr>`,
           ),
         )}</details>`
       : ""
   }
   </section>`;
}
function reference() {
  const id = ++generation;
  api("reference?" + new URLSearchParams(ref))
    .then((r) => {
      if (id !== generation || page !== "reference") return;
      const receipt = r.receipt;
      const summary = (name, value) =>
        `<div class="metric"><div class="label">${name}</div><div class="value">${fmt(value)}</div></div>`;
      $("#reference").innerHTML =
        scaleOptions(r) +
        `<div class="notice evidenceClock">${ico("calendar")}<span>${receipt.shift ? creditLabel(receipt.shift) + " · Physical start " + date(receipt.shift.opening, true) + " UTC · Peak " + fmt(receipt.shift.peak_credited_day) + " jobs per credited day" : "12-hour synthetic control · Separate from the three-shift roster"}${receipt.experience ? " · " + fmt(receipt.experience.transactions) + " clocks · " + receipt.experience.changed + " crew changes, no task moved" : ""}</span></div>
    <div class="grid metrics">
  ${summary("Open jobs", receipt.open)}${summary("Assigned this shift", receipt.next_shift)}${summary("Releases modeled", receipt.covered + " / " + receipt.eligible)}${summary("Penalty units", receipt.penalty)}</div>
  ` +
        readiness(r) +
        inspectionScale(r) +
        (r.attached
          ? `<div class="between mb"><div><b>Verified plan ${r.plan_id.slice(0, 8)}</b><small class="muted"> · ${date(r.cutoff, true)} UTC</small></div>
 <div class="row boardLinks"><a id="completeBoard" target="_blank" rel="noopener" class="btn primary" href="./api/v1/reference/board?scene=${encodeURIComponent(ref.scene)}${receipt.inspections ? "&amp;sample=inspections" : ""}">Open all ${fmt(receipt.next_shift + (receipt.inspections?.appointments || 0))} assignments ${ico("arrow", 15)}</a>
 ${ref.scene !== "initial" ? act("Review prior shift", "scaledelta:" + ref.scene, "btn", "list") : ""}</div></div><form id="replay" class="filters"><input name="q" value="${esc(ref.q)}" placeholder="Aircraft, SOI or person ID" aria-label="Replay search" maxlength="64" style="max-width:300px">${choose("Replay state", ["This shift", "Forecast", "Blocked"], ref.status, "All work")}<button class="btn primary">Search replay</button></form>
  <section class="panel tablepanel"><div class="between toolbar"><h2>${fmt(r.count)} matching ${r.count === 1 ? "job" : "jobs"}</h2><small>Cutoff · ${date(r.cutoff, true)} UTC</small></div>` +
            table(
              [
                "Job",
                "Aircraft",
                "Type",
                "Crew",
                "Start UTC / reason",
                "Status",
              ],
              r.items.map(
                (x) =>
                  `<tr><td>${esc(x.soi)} ${x.protected ? ico("lock", 13) : ""}${x.line_number ? "<small>Line " + esc(x.line_number) + "</small>" : ""}</td><td>${esc(x.aircraft)}</td><td>${esc(x.activity)}</td><td>${esc(x.crew.join(", ")) || "—"}</td><td>${x.start ? date(x.start, true) : esc(x.reason)}</td><td>${status(x)}</td></tr>`,
              ),
            ) +
            `<div class="between paging"><small>${r.count ? ref.offset + 1 : 0}–${Math.min(ref.offset + 25, r.count)} of ${fmt(r.count)}</small><div class="row"><button class="btn" data-action="rprev" ${ref.offset === 0 ? "disabled" : ""}>Previous</button><button class="btn" data-action="rnext" ${ref.offset + 25 >= r.count ? "disabled" : ""}>Next</button></div></div></section>`
          : `<div class="notice">Summary only. Start with ${receipt.inspections ? "--inspection-reference" : "--reference"} pointing to a completed 50,000-job run to search its verified bookings.</div>`);
      labelTables();
    })
    .catch((e) => {
      if (id === generation && $("#reference"))
        $("#reference").textContent = "Verification unavailable. " + e.message;
    });
  return (
    title(
      "Scale replay",
      "Read-only · 30 aircraft · 30,000 baseline and 20,000 rework jobs at initial cutoff",
      choose(
        "Replay cut",
        ["initial", "quiet", "busy", "late", "removal", "fallback", "recovery"],
        ref.scene,
      ),
    ) +
    '<div id="reference" aria-live="polite" class="mt">Checking benchmark evidence…</div>'
  );
}

function clockAt(minute) {
  return new Date(Date.parse(D.cutoff) + minute * 60000)
    .toISOString()
    .slice(11, 16);
}
function clockText(minutes) {
  return clockAt(minutes) + " UTC";
}
const isAttention = (r) => r.state === "Blocked" || r.state === "Overdue";
const issueStates = [
  "Needs attention",
  "All",
  "Overdue",
  "Blocked",
  "Confirmed",
  "In window",
  "Upcoming",
  "Reported",
];
function shiftNav() {
  const n = D.shifts.indexOf(shift);
  return n < D.shifts.length - 1
    ? `<a class="btn primary" href="${shiftPath(D.shifts[n + 1], "performance")}">Next snapshot · ${D.frozen.end.slice(11, 16)} ${ico("arrow", 15)}</a>`
    : `<a class="btn" href="${shiftPath("day", "tracker")}">Replay first shift</a>`;
}
function tracker() {
  const crew = unique(
    D.frozen.assignments
      .filter((a) => inScopeRow(a) && (!trackTeam || a.team === trackTeam))
      .flatMap((a) => a.crew),
  );
  queueMicrotask(refreshTracker);
  return (
    title(
      "Shift tracker",
      shiftLabel() + " · Provisional observations",
      shiftNav(),
    ) +
    `<section class="panel replayBar"><div class="between"><div class="row">${badge("Plan frozen", "blue")}<b>${D.frozen.id.slice(0, 8)}</b> ${info("Every job, mechanic, slot and standard minute is fixed at the opening cutoff. Next snapshot shows the confirmed close and a new plan.")}</div><small>Simulated clock · 15 min per second</small></div>
 <div class="row scrub"><button class="btn" data-action="play" id="play">${playing ? "Pause" : "Play"}</button><strong id="when">${clockText(elapsed)}</strong>
 <input type="range" min="0" max="${D.span - 1}" step="1" value="${elapsed}" id="scrub" aria-label="Observation minute">
 <span class="small muted">${clockAt(D.span)} close</span></div>
 </section>
 <div class="filters trackfilters">${organizationControl()}${choose(
   "Tracker team",
   D.organization.filter(inScopeRow).map((t) => t.team),
   trackTeam,
   "All teams",
 )}${choose("Tracker crew", crew, trackPerson, "All crew")}${choose("Tracker status", issueStates, trackState)}${link("dispatch", "Frozen dispatch")}</div>
 <div id="tracking"><p class="muted">Loading observations…</p></div>`
  );
}
function stopClock() {
  playing = false;
  clearInterval(clockTimer);
  if ($("#play")) $("#play").textContent = "Play";
}
function toggleClock() {
  if (playing) return stopClock();
  if (elapsed >= D.span - 1) elapsed = 0;
  playing = true;
  $("#play").textContent = "Pause";
  clockTimer = setInterval(() => {
    if (page !== "tracker" || drawer.open || finder.open || document.hidden)
      return stopClock();
    elapsed = Math.min(D.span - 1, elapsed + 15);
    if (elapsed === D.span - 1) stopClock();
    $("#scrub").value = elapsed;
    refreshTracker();
  }, 1000);
}
let scrubTimer;
document.addEventListener("input", (e) => {
  if (e.target.id !== "scrub") return;
  stopClock();
  elapsed = Number(e.target.value);
  $("#when").textContent = clockText(elapsed);
  clearTimeout(scrubTimer);
  trackGen++;
  scrubTimer = setTimeout(refreshTracker, 75);
});
function paceChart(rows) {
  const start = Date.parse(D.cutoff),
    minute = (x) => (Date.parse(x) - start) / 60000;
  const total = rows.reduce((v, r) => v + r.minutes, 0) || 1;
  const x = (m) => 38 + (m * 495) / D.span,
    y = (v) => 145 - (v * 128) / total;
  const path = (key, end) => {
    let n = 0,
      path = "M38 145";
    for (const r of rows
      .filter((r) => r[key])
      .sort((a, b) => a[key].localeCompare(b[key]))) {
      const t = minute(r[key]);
      n += r.minutes;
      path += " H" + x(t) + " V" + y(n);
    }
    return path + " H" + x(end);
  };
  const earned = rows
    .filter((r) => r.finished)
    .reduce((n, r) => n + r.minutes, 0);
  return `<div class="between"><h2>Plan vs confirmed</h2>${info("Cumulative standard person-minutes, credited only when completion evidence becomes visible. Reports from the floor appear separately.")}</div>
 <div class="legend"><span><i></i>Frozen plan</span><span><i style="border-color:#06846d"></i>Confirmed</span></div>
 <svg viewBox="0 0 556 178" aria-label="Cumulative plan and confirmed minutes by time" role="img">
 ${[0, 0.25, 0.5, 0.75, 1].map((f) => `<line x1="38" x2="533" y1="${y(f * total)}" y2="${y(f * total)}" stroke="#e6ebf2"/><text x="31" y="${y(f * total) + 4}" text-anchor="end">${Math.round(f * total)}</text>`).join("")}
 ${[0, 120, 240, 360, D.span].map((m) => `<text x="${x(m)}" y="165" text-anchor="middle">${clockAt(m)}</text>`).join("")}
 <path d="${path("end", D.span)}" fill="none" stroke="#2867ef" stroke-width="3"/>
 <path d="${path("observed", elapsed)}" fill="none" stroke="#06846d" stroke-width="3"/>
 <line x1="${x(elapsed)}" x2="${x(elapsed)}" y1="8" y2="145" stroke="#71849e" stroke-dasharray="4,4"/>
 <circle cx="${x(elapsed)}" cy="${y(earned)}" r="5" fill="#06846d" stroke="white" stroke-width="2"/></svg>`;
}
async function refreshTracker() {
  if (page !== "tracker" || !$("#tracking")) return;
  const n = ++trackGen;
  rememberFilters();
  $("#when").textContent = clockText(elapsed);
  try {
    const t = await readTracker(elapsed);
    if (n !== trackGen || page !== "tracker") return;
    progress = t;
    const rows = t.rows.filter(
      (r) =>
        inScopeRow(r) &&
        (!trackTeam || r.team === trackTeam) &&
        (!trackPerson || r.crew.includes(trackPerson)),
    );
    const due = rows.filter((r) => r.due),
      confirmed = rows.filter((r) => r.state === "Confirmed"),
      late = due.filter((r) => !r.finished),
      blocked = rows.filter((r) => r.state === "Blocked");
    const minutes = (items) => fmt(items.reduce((n, r) => n + r.minutes, 0));
    const visible = rows
      .filter(
        (r) =>
          trackState === "All" ||
          (trackState === "Needs attention" && isAttention(r)) ||
          (trackState === "Reported" && r.reported === "Completion reported") ||
          r.state === trackState,
      )
      .sort((a, b) => job(a.job).rank - job(b.job).rank);
    const signals = t.materials.filter(
      (p) =>
        job(p.soi) &&
        inScopeRow(job(p.soi)) &&
        (!trackTeam || job(p.soi).team === trackTeam) &&
        (!trackPerson || job(p.soi).crew.includes(trackPerson)) &&
        (p.effective_at > D.cutoff ||
          p.recorded_at > D.cutoff ||
          p.ecd_state === "Past ECD"),
    );
    $("#tracking").innerHTML = `<div class="grid metrics">
 ${metric("Due by now", due.length + "<span>/ " + rows.length + "</span>", minutes(due) + " planned minutes", "clock", "blue", "show:All", "Jobs due by their frozen end time.")}
 ${metric("Confirmed", confirmed.length, minutes(confirmed) + " earned minutes", "check", "green", "show:Confirmed", "Source confirmations so far. Handoffs alone do not earn credit.")}
 ${metric("Past due", late.length, minutes(late) + " minutes outstanding", "alert", "red", "show:Needs attention", "Unconfirmed jobs already due, including blocked jobs.")}
 ${metric("Blocked", blocked.length, "Material or predecessor", "box", "orange", "show:Blocked", "These jobs remain on the original list. Contact the owner to intervene.")}
 </div>
 <div class="grid split"><section class="panel chart">${paceChart(rows)}</section>
 <section class="panel teamPace"><div class="between"><h2>${scopeText()}</h2><small>Confirmed / due</small></div>
 ${t.teams
   .filter((r) =>
     D.organization.some((o) => o.team === r.team && inScopeRow(o)),
   )
   .map(
     (r) =>
       `<button class="paceTeam" data-action="trackteam:${r.team}"><div class="between"><b>${r.team}</b><span>${r.confirmed_due} / ${r.due} · <strong class="${r.late ? "negative" : "positive"}">${r.late} late</strong></span></div><div class="track"><div style="width:${(100 * (r.due - r.late)) / (r.due || 1)}%;background:${r.late ? "#e69c31" : "#129878"}"></div></div></button>`,
   )
   .join("")}</section></div>
 <section class="panel tablepanel mb"><div class="between toolbar"><h2>${trackState === "All" ? "Frozen assignments" : trackState} <span class="count">${visible.length}</span></h2><small>${date(t.asof, true)} UTC · Ranked by exposure</small></div>
 ${table(
   ["Operation", "Frozen crew", "Due UTC", "Progress", "Reason / evidence", ""],
   visible.map(
     (
       r,
     ) => `<tr data-job="${r.job}"><td><button class="jobtitle" data-job="${r.job}">${job(r.job).title}</button><small>SOI ${r.soi} · Line ${r.line_number} · ${job(r.job).rate} u/h</small></td><td>${crew(job(r.job))}</td>
 <td>${r.end.slice(11, 16)}${r.late_minutes ? `<small class="negative">${r.late_minutes} min late</small>` : ""}</td>
 <td>${badge(r.state, r.finished ? "green" : isAttention(r) ? "red" : "blue")}${r.reported ? `<small>${r.reported}</small>` : ""}</td>
 <td>${r.reason || (r.observed ? "Seen " + r.observed.slice(11, 16) : r.reported === "Completion reported" ? "Awaiting confirmation" : "—")}</td>
 <td>${isAttention(r) ? act("Intervene", "intervene:" + r.job, "plain", "flag") : act("Details", "detail:" + r.job, "plain")}</td></tr>`,
   ),
 )}
 </section>
 ${signals.length ? materialLog(signals, "ETRAC changes & missed ECDs") : ""}
 <p class="muted small mt">The tracker cannot move a job or change its crew. Only the next cutoff closes this shift. Reported work is provisional until the source confirms it.</p>`;
    labelTables();
  } catch (e) {
    if (n === trackGen && $("#tracking")) {
      $("#tracking").textContent = e.message;
      stopClock();
    }
  }
}
function intervene(key) {
  stopClock();
  report(key);
  const row = progress.rows.find((r) => r.job === key);
  const impacts = progress.materials.filter((m) => m.job === key && m.active);
  const kind = impacts.length
    ? "Material"
    : row.reason
      ? "Precedence"
      : "Access";
  $("#report [name=kind]").value = kind;
  if (kind === "Precedence")
    $("#report [name=related]").value = row.waiting_for[0] || "";
  $("#report textarea").value =
    `${clockText(elapsed)} · ${key} · ${row.reason || row.late_minutes + " minutes past due"}. ${impacts.length ? impacts.map(materialText).join(" / ") : "Please check progress and dependencies."}`;
  updateRoute();
}
function materialText(p) {
  return `${p.part_number} · Line ${p.line_number} · SOI ${p.soi} · ECD ${estimateText(p)}`;
}
function materialLog(rows, name = "ETRAC at planning cutoff") {
  return (
    `<section class="panel tablepanel mt"><div class="between toolbar"><h2>${name}</h2><small>Latest known per impact · UTC</small></div>` +
    table(
      ["ETRAC / part", "Line", "SOI · Task", "ECD", "State", "Recorded"],
      rows.map(
        (p) =>
          `<tr><td>${act(p.id, "impact:" + p.id, "plain")} · ${p.name}<small>${p.part_number}</small></td><td>${p.line_number}</td><td>${job(p.job) ? act(p.job, "detail:" + p.job, "plain") : p.job}</td><td>${estimateText(p)}</td><td>${badge(p.ecd_state, p.active ? (p.ecd_state === "Past ECD" ? "red" : "orange") : "green")}<small>${p.status}</small></td><td>${date(p.recorded_at, true)}</td></tr>`,
      ),
    ) +
    "</section>"
  );
}

let selectedClose;
async function showDelta(id) {
  const scoped =
    ["performance", "overview"].includes(page) && management.level !== "fgi";
  const args = new URLSearchParams({
    plan_id: id,
    ...(scoped ? { level: management.level, unit: management.unit } : {}),
  });
  const c =
    id === D.last_close.plan_id && !scoped
      ? D.last_close
      : await loadPanel("Shift results", "Checking the closing snapshot…", () =>
          api("closure?" + args),
        );
  if (c) showClose(c);
}
function showClose(c) {
  selectedClose = c;
  closeFilter = "All";
  const heading = c.scene
    ? `<div class="notice">Synthetic refresh benchmark · ${c.previous_scene} → ${c.scene}. Only explicit events earn credit. Sparse evidence tests the refresh paths and carries no workforce meaning.</div>
    <p class="small">Original board ${c.board.slice(0, 10)} · Next plan ${c.next_plan_id.slice(0, 8)}${c.credit_date ? " · " + creditLabel(c) : ""}</p>`
    : `<label class="row mt">Closed shift<select data-select="Closed shift" aria-label="Closed shift">${D.trend
        .slice()
        .reverse()
        .map(
          (x) =>
            `<option value="${x.plan_id}" ${c.plan_id === x.plan_id ? "selected" : ""}>${creditLabel(x)}</option>`,
        )
        .join("")}</select></label>`;
  openPanel(
    c.scene ? "Reference closeout" : "Shift reconciliation",
    `${heading}
 <p class="muted">${c.unit ? c.unit + " · " : ""}Opening plan ${c.plan_id.slice(0, 8)} · Closed ${date(c.end, true)} UTC</p>
 ${details({ "Frozen jobs": c.planned, Completed: c.earned, "Still open": c.still_open, Unresolved: c.unresolved, "Jobs completed": c.planned ? ((100 * c.earned) / c.planned).toFixed(1) + "%" : "—", "Earned / planned minutes": fmt(c.earned_minutes) + " / " + fmt(c.planned_minutes), Score: c.score === null ? "Withheld" : c.score + " / 100" })}
 <p class="muted small">Each job earns its original duration × crew size once. Missing evidence withholds a grade. Neither the next dispatch list nor mechanic reports count as source completions.</p>
 ${c.new_open ? `<details><summary>Outside the frozen plan · ${c.new_open.length} new · ${c.unplanned.length} other completions</summary><p>New open work · ${c.new_open.join(", ") || "None"}</p><p>Other completions · ${c.unplanned.join(", ") || "None"}</p></details>` : ""}
 <div class="between mt"><h3>Original assignments</h3>${choose("Delta status", ["All", "Completed", "Still open", "Unresolved"], closeFilter)}</div>
 <div class="filters"><input id="deltaSearch" type="search" placeholder="SOI, line, BEMSID or crew" aria-label="Search assignments">
 ${act("Export matches", "deltaexport", "btn", "list")}</div><small id="deltaCount"></small><div id="deltaRows"></div>`,
  );
  deltaTable();
}
document.addEventListener("input", (e) => {
  if (e.target.id === "deltaSearch") deltaTable();
});
function deltaMatches() {
  const q = $("#deltaSearch").value.trim().toLowerCase();
  return selectedClose.outcomes.filter(
    (r) =>
      (closeFilter === "All" || r.state === closeFilter) &&
      [
        "SOI",
        r.soi,
        "Line",
        r.line_number,
        r.aircraft,
        r.team,
        r.superintendent,
        r.mbu,
        ...r.crew,
        ...(r.bemsids || []),
      ]
        .join(" ")
        .toLowerCase()
        .includes(q),
  );
}
function downloadDelta() {
  const c = selectedClose;
  saveCsv(
    [
      [
        "SOI",
        "Line number",
        "Aircraft",
        "Team",
        "Crew",
        "BEMSID",
        "Superintendent position",
        "MBU",
        "Credit date",
        "Shift",
        "Planned start UTC",
        "Planned end UTC",
        "Protected",
        "Standard person-minutes",
        "Outcome",
        "Finished UTC",
        "Observed UTC",
        "Plan ID",
        "Opening source",
        "Closing source",
      ],
      ...deltaMatches().map((r) => [
        r.soi,
        r.line_number,
        r.aircraft,
        r.team,
        r.crew.join("; "),
        (r.bemsids || []).join("; "),
        r.superintendent,
        r.mbu,
        c.credit_date,
        c.shift_number,
        r.start,
        r.end,
        r.protected,
        r.minutes,
        r.state,
        r.finished,
        r.observed,
        c.plan_id,
        c.opening,
        c.closing,
      ]),
    ],
    "close-" + c.plan_id.slice(0, 8),
  );
}
function deltaTable() {
  const items = deltaMatches();
  $("#deltaCount").textContent =
    items.length + " of " + selectedClose.planned + " assignments";
  $("#deltaRows").innerHTML =
    items
      .map(
        (
          r,
        ) => `<div class="deltaRow"><div class="between"><strong>SOI ${r.soi} · ${r.line_number ? "Line " + r.line_number : r.aircraft}</strong>${badge(r.state, r.state === "Completed" ? "green" : "orange")}</div>
 <small>${r.team} · ${r.crew.join(", ")}${r.bemsids?.length ? " · " + r.bemsids.join(", ") : ""} · ${r.minutes} person-min${r.protected ? " · Protected" : ""}</small>
 <div>Planned ${r.start.slice(11, 16)}–${r.end.slice(11, 16)} · ${r.finished ? "Finished " + r.finished.slice(11, 16) + " · Seen " + r.observed.slice(11, 16) : "No completion at cutoff"}</div>
 ${r.state === "Still open" && job(r.job) ? act("See current placement", "detail:" + r.job, "plain") : ""}</div>`,
      )
      .join("") || '<div class="empty">No outcomes here.</div>';
}
