"use strict";

// Shared organization selection for phone and desktop management views.
const management = {
  level: "fgi",
  unit: "",
  period: "shift",
  group: "team",
  duty: "all",
  date: "",
  start: "",
  end: "",
  plan_id: "",
};
let perfResult = null,
  perfGen = 0,
  priorityStatus = "Open priorities",
  priorityQuery = "",
  priorityPage = 0,
  watchGen = 0;
let directorySearch = "",
  directoryTeam = "",
  rosterShift = "on";
const priorityViews = {
  open: "Open priorities",
  attention: "Needs attention",
  impact: "If missed",
  assigned: "This shift",
  blocked: "Blocked at cutoff",
};
const scopeNames = {
  fgi: "All FGI",
  mbu: "MBU",
  superintendent: "Superintendent",
  team: "Team",
};
const shiftOrdinal = (n) => ["", "1st", "2nd", "3rd"][n];
function creditLabel(x) {
  return date(x.credit_date) + " · " + shiftOrdinal(x.shift_number) + " shift";
}
function overnightCredit(x) {
  if (x.shift_number !== 3) return "";
  const day = (s) =>
    new Date(s).toLocaleDateString("en-US", {
      weekday: "long",
      timeZone: "UTC",
    });
  // Dates in this UTC exercise are already site dates. A viewer's phone may be elsewhere.
  return day(x.at || x.start) + " 22:00 → " + day(x.credit_date) + " credit";
}
function scopeText() {
  return management.level === "fgi"
    ? "All FGI"
    : scopeNames[management.level] + " · " + management.unit;
}
function inScopeRow(row) {
  return (
    management.level === "fgi" || row[management.level] === management.unit
  );
}
function selectField(label, key, options, value) {
  return `<label class="field"><span>${label}</span><select aria-label="${label}" data-manage="${key}">${options.map(([k, v]) => `<option value="${esc(k)}" ${String(value) === String(k) ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label>`;
}
// The fixture records one position per team and one MBU per position.
// Keep the reporting unit from the actual record when one was captured.
function scopedMember(record) {
  if (management.level === "fgi") return true;
  if (!record) return false;
  if (record[management.level]) return inScopeRow(record);
  return D.organization.some((r) => r.team === record.team && inScopeRow(r));
}
function organizationControl() {
  const option = (level, unit, title) =>
    `<option value="${esc(level + "|" + unit)}" ${level === management.level && unit === management.unit ? "selected" : ""}>${esc(title)}</option>`;
  const branches = unique(D.organization.map((r) => r.mbu)).map((mbu) => {
    const positions = D.organization.filter((r) => r.mbu === mbu);
    const units = unique(positions.map((r) => r.superintendent)).map(
      (position) => {
        const teams = positions
          .filter((r) => r.superintendent === position)
          .map((row) => option("team", row.team, "Team · " + row.team))
          .join("");
        return (
          option("superintendent", position, position + " · Supt.") + teams
        );
      },
    );
    return `<optgroup label="${esc(mbu)}">${option("mbu", mbu, "MBU · " + mbu)}${units.join("")}</optgroup>`;
  });
  return `<label class="field orgselect"><span>Organization</span><select aria-label="Organization" title="Choose an MBU, superintendent position or team" data-manage="organization">
 ${option("fgi", "", "All FGI")}${branches.join("")}
 </select></label>`;
}

function orgParams(params) {
  if (management.level !== "fgi") {
    params.set("level", management.level);
    params.set("unit", management.unit);
  }
  return params;
}
function scopeBar() {
  const { level, unit } = management;
  if (level === "fgi" || !$("#main [data-manage=organization]")) return;
  const rows = D.organization.filter(inScopeRow);
  if (!rows.length) throw Error("Unknown organization in this shift");
  const levels = ["mbu", "superintendent", "team"];
  const label = (key, name) => (key === "fgi" ? "All FGI" : name);
  const pick = (l, u) =>
    `<button type="button" class="orgJump" data-org-jump="${esc(l + "|" + u)}">${esc(label(l, u))}</button>`;
  const tree = [
    pick("fgi", ""),
    ...levels.slice(0, levels.indexOf(level)).map((k) => pick(k, rows[0][k])),
    `<b aria-current="true">${esc(label(level, unit))}</b>`,
  ];
  const child = levels[levels.indexOf(level) + 1];
  const options = child
    ? unique(rows.map((r) => r[child])).map((v) => pick(child, v))
    : [];
  const title =
    page === "inspections"
      ? "Lead list, tags and previous assignments"
      : page === "customer" || page === "fleet"
        ? "Aircraft with matching work"
        : "Showing";
  const bar = `<div class="orgPath mb" role="group" aria-label="Selected organization"><div><span class="orgTitle">${title}</span>
   ${tree.map((item, i) => `<span class="orgNode">${i ? '<span aria-hidden="true">›</span>' : ""}${item}</span>`).join("")}</div>
   ${options.length ? `<div><span>${child === "team" ? "Teams" : "Positions"}</span>${options.join("")}</div>` : ""}</div>`;
  $("#main").insertAdjacentHTML("afterbegin", bar);
}
function selectOrganization(value) {
  const [level, unit] = value.split("|");
  if (
    !(level === "fgi" && !unit) &&
    !D.organization.some((row) => row[level] === unit)
  )
    return;
  setOrg(level, unit);
  rememberFilters();
  render();
  const control = $('#main [data-manage="organization"]');
  if (control) control.focus({ preventScroll: true });
}
document.addEventListener("click", (e) => {
  const target = e.target.closest("[data-org-jump]");
  if (target) selectOrganization(target.dataset.orgJump);
});
function setOrg(level, unit) {
  management.level = level;
  management.unit = unit;
  trackTeam = trackPerson = "";
  filters.team = filters.air = directoryTeam = "";
  priorityPage = 0;
  offset = 0;
}
function initializeSelection() {
  const params = new URLSearchParams(location.search);
  function valid(key, values) {
    if (
      params.has(key) &&
      (params.getAll(key).length !== 1 || !values.includes(params.get(key)))
    )
      throw Error(
        "Invalid " + key + " in this link. Reset the filters to continue.",
      );
  }
  valid("shift", D.shifts);
  valid("level", Object.keys(scopeNames));
  valid("work", Object.keys(priorityViews));
  valid("period", ["shift", "day", "range"]);
  valid("duty", ["1", "2", "3", "all"]);
  valid("group", ["mbu", "team", "superintendent"]);
  valid(
    "plan_id",
    D.trend.map((x) => x.plan_id),
  );
  if (params.has("elapsed")) {
    const t = params.get("elapsed");
    if (
      params.getAll("elapsed").length !== 1 ||
      !/^\d{1,3}$/.test(t) ||
      Number(t) >= D.span
    )
      throw Error("Invalid observation time. Use a minute in this shift.");
    elapsed = Number(t);
  }
  priorityStatus = priorityViews[params.get("work") || "open"];

  const list = D.trend;
  const v = management;
  v.date = v.end = list.at(-1).credit_date;
  v.start = list[Math.max(0, list.length - 21)].credit_date;
  v.plan_id = list.at(-1).plan_id;
  const level = params.get("level"),
    unit = params.get("unit");
  if (params.getAll("unit").length > 1) throw Error("Choose one organization.");
  if (["mbu", "superintendent", "team"].includes(level)) {
    if (!D.organization.some((o) => o[level] === unit))
      throw Error("Unknown organization in this link.");
    setOrg(level, unit);
  } else if (unit) throw Error("Choose a level for this organization.");
  if (["day", "range", "shift"].includes(params.get("period")))
    v.period = params.get("period");
  if (["1", "2", "3", "all"].includes(params.get("duty")))
    v.duty = params.get("duty");
  if (["team", "superintendent", "mbu"].includes(params.get("group")))
    v.group = params.get("group");
  if (list.some((x) => x.plan_id === params.get("plan_id")))
    v.plan_id = params.get("plan_id");
  for (const k of ["date", "start", "end"]) {
    const value = params.get(k) || "";
    if (
      /^\d{4}-\d{2}-\d{2}$/.test(value) &&
      Number.isFinite(Date.parse(value)) &&
      new Date(value).toISOString().slice(0, 10) === value
    )
      v[k] = value;
    else if (params.has(k)) throw Error("Invalid credit date in this link.");
    if (params.getAll(k).length > 1)
      throw Error("Duplicate date in this link.");
  }
  if (v.period === "range" && (!params.has("start") || !params.has("end")))
    throw Error("Both credit dates are needed for a range.");
}
function rememberFilters() {
  const target = new URL(location.href);
  const v = management,
    q = target.searchParams;
  for (const k of [...Object.keys(v), "elapsed", "work"]) q.delete(k);
  if (!isFleet(page)) {
    q.delete("study");
    q.delete("against");
  }
  if (page !== "inspections") {
    q.delete("ci");
    q.delete("ci_view");
  }
  if (elapsed !== 360 && page !== "performance") q.set("elapsed", elapsed);
  if (page === "priorities" && priorityStatus !== priorityViews.open) {
    const choice = Object.entries(priorityViews).find(
      ([, v]) => v === priorityStatus,
    );
    if (choice) q.set("work", choice[0]);
  }
  if (v.level !== "fgi") {
    q.set("level", v.level);
    q.set("unit", v.unit);
  }
  if (page === "performance") {
    if (v.group !== "team") q.set("group", v.group);
    if (v.period === "shift") {
      if (v.plan_id && v.plan_id !== D.trend.at(-1).plan_id)
        q.set("plan_id", v.plan_id);
    } else {
      q.set("period", v.period);
      if (v.duty !== "all") q.set("duty", v.duty);
      for (const k of v.period === "day" ? ["date"] : ["start", "end"])
        q.set(k, v[k]);
    }
  }
  if (target.href !== location.href) history.replaceState(null, "", target);
}
function phoneBar() {
  const links = [
    ["overview", "Overview"],
    ["priorities", "Priorities"],
    ["tracker", "Tracker"],
    ["performance", "Performance"],
  ];
  $("#dock").innerHTML =
    links
      .map(
        ([key, label]) =>
          `<a href="#${key}" ${page === key ? 'aria-current="page"' : ""}>${ico(navs[key][1], 20)}${label}</a>`,
      )
      .join("") +
    `<button data-action="menu" aria-label="More views">${ico("menu", 20)}More</button>`;
}
function performanceFilters() {
  const v = management,
    choices = D.trend;
  if (!v.plan_id) {
    v.date = v.end = choices.at(-1).credit_date;
    v.start = choices[Math.max(0, choices.length - 21)].credit_date;
    v.plan_id = choices.at(-1).plan_id;
  }
  const dateField = (field, label) =>
    `<label class="field"><span>${label}</span><input type="date" required aria-label="${label}" data-manage="${field}" value="${esc(v[field])}"></label>`;
  return `<section class="panel periodbox mb" aria-label="Performance filters">
 <div class="between"><div role="group" class="materialSwitch periods" aria-label="Reporting period">
 ${[
   ["shift", "Shift"],
   ["day", "Day"],
   ["range", "Date range"],
 ]
   .map(
     ([k, x]) =>
       `<button data-action="period:${k}" aria-pressed="${k === v.period}">${x}</button>`,
   )
   .join("")}</div>
 ${act("Reset", "perfreset", "plain")}</div>
 <div class="reportfields">${organizationControl()}
 ${
   v.period === "shift"
     ? selectField(
         "Closed shift",
         "plan_id",
         choices
           .slice()
           .reverse()
           .map((x) => [x.plan_id, creditLabel(x)]),
         v.plan_id,
       )
     : (v.period === "day"
         ? dateField("date", "Credit date")
         : dateField("start", "From") + dateField("end", "Through")) +
       selectField(
         "Shift type",
         "duty",
         [
           ["all", "All shifts"],
           ["3", "3rd · 22:00–06:00"],
           ["1", "1st · 06:00–14:00"],
           ["2", "2nd · 14:00–22:00"],
         ],
         v.duty,
       )
 }
 </div>
 <div class="scopeHint">${ico("calendar", 14)}<span>3rd shift starts at 22:00 the prior day. Closed shifts only · ${date(choices[0].credit_date)} – ${date(choices.at(-1).credit_date)}, ${choices.at(-1).credit_date.slice(0, 4)} · Site time ${D.zone}</span></div>
 </section>`;
}
function managementView() {
  queueMicrotask(loadPerformance);
  return (
    title(
      "Performance",
      "Closed shift results · " + scopeText(),
      act("Score guide", "score", "btn", "info"),
    ) +
    performanceFilters() +
    '<div id="performanceResults" aria-live="polite"><div class="panel">Checking frozen plans…</div></div>'
  );
}
async function loadPerformance() {
  const id = ++perfGen;
  const box = $("#performanceResults");
  if (!box || page !== "performance") return;
  perfResult = null;
  rememberFilters();
  const guide = $('#main [data-action="score"]');
  if (guide) guide.disabled = true;
  try {
    const q = new URLSearchParams(management);
    if (
      management.period === "range" &&
      (!management.start ||
        !management.end ||
        management.end < management.start)
    ) {
      box.innerHTML =
        '<div class="panel empty">Choose both dates, with the end on or after the start.</div>';
      return;
    }
    if (management.period === "day" && !management.date) {
      box.innerHTML = '<div class="panel empty">Choose a credit date.</div>';
      return;
    }
    box.setAttribute("aria-busy", "true");
    box.innerHTML =
      '<section class="panel" role="status">Checking the selected shifts…</section>';
    const data = await api("rollup?" + q);
    if (id !== perfGen || !box.isConnected) return;
    if (data.revision !== D.revision)
      throw Error("Plan revision changed. Reload the page.");
    perfResult = data;
    const r = data.summary;
    const shifts = data.trend.filter((x) => x.selected);
    if (!r.count) {
      box.innerHTML =
        '<div class="panel empty"><b>No closed shift for this selection.</b><p>Select a different credit date, shift type or organization. The score is withheld.</p></div>';
      return;
    }
    const score = r.score;
    const gap = r.gap === null ? "Unknown" : fmt(r.gap) + " min";
    const status =
      score == null
        ? "Withheld · incomplete evidence or no obligation"
        : score === 90
          ? "On target"
          : Math.abs(90 - score).toFixed(1) +
            " points " +
            (score < 90 ? "below" : "above") +
            " target 90";
    const one = shifts.length === 1;
    const selected = one ? shifts[0] : null;
    const titleText = one
      ? creditLabel(selected)
      : shifts.length + " closed shifts";
    const desc = one
      ? "Physical start " +
        date(selected.at, true) +
        " · Ends " +
        date(instantFrom(selected.at, D.span), true) +
        " UTC" +
        (selected.shift_number === 3 ? " · " + overnightCredit(selected) : "")
      : "Pooled person-minutes · Inclusive credit dates";
    const total =
      score == null
        ? '<div class="withheld">Score withheld</div>'
        : `<div class="gauge" style="--score:${score}%"><div><strong>${score.toFixed(1)}</strong><small>out of 100</small></div></div>`;
    const coverage = data.coverage;
    const note =
      coverage && !coverage.complete
        ? `<div role="status" class="incomplete mb">${ico("clock", 17)}<span><b>${coverage.closed} of ${coverage.expected} shifts closed</b> · The score includes only closed shifts in this selection.</span></div>`
        : "";
    box.innerHTML =
      note +
      `<div class="grid split performanceGrid">
    <section class="panel scorepanel"><div class="between"><h2>${one ? "Shift score" : "Period score"}</h2>${info(helpScore)}</div>${total}
    <div class="between"><small>${status}</small>${act("Show calculation", "score", "plain")}</div></section>
    ${chart(trendThroughSelection(data))}
  </div>
  <section class="panel closed mb"><div class="between"><div><h2>${one ? "Shift close" : "Period total"} · ${r.earned} of ${r.planned} completed</h2><p class="muted">${titleText} · ${scopeText()}</p></div>
  ${one ? act("Review delta", "delta:" + selected.plan_id, "btn primary", "list") : act("View shifts", "jumpcloses", "btn primary", "list")}</div>
  <div class="track"><div style="width:${(100 * r.earned) / (r.planned || 1)}%"></div></div><div class="between small muted"><span>${fmt(r.P)} / ${fmt(r.B)} person-minutes</span><span>${gap} gap · ${r.unresolved} unresolved</span></div><p class="muted">${desc}</p></section>
  <section class="panel tablepanel mb"><div class="toolbar between"><h2>Performance by group</h2>
  ${selectField(
    "Group by",
    "group",
    [
      ["team", "Team"],
      ["superintendent", "Superintendent position"],
      ["mbu", "MBU"],
    ],
    data.group,
  )}</div>
  ${table(
    [
      scopeNames[data.group],
      "Score",
      "Completed",
      "Planned min",
      "Earned min",
      "Gap min",
      "Unresolved",
    ],
    data.groups.map(
      (g, i) =>
        `<tr><td>${act(g.name, "perfgroup:" + i, "plain")}</td><td>${scoreBadge(g.score)}</td><td>${g.earned} / ${g.planned}</td><td>${fmt(g.B)}</td><td>${fmt(g.P)}</td><td>${fmt(g.gap)}</td><td>${g.unresolved}</td></tr>`,
    ),
  )}</section>
  <section class="panel tablepanel mb" id="selectedCloses"><div class="toolbar between"><h2>Closed shifts</h2>${act("Export CSV", "periodexport", "btn", "download")}</div>
  ${table(
    [
      "Credited shift",
      "Physical start · UTC",
      "Score",
      "Completed",
      "Earned / planned min",
      "Gap min",
    ],
    shifts
      .slice()
      .reverse()
      .map(
        (x) =>
          `<tr><td>${act(creditLabel(x), "delta:" + x.plan_id, "plain")}</td><td><span>${date(x.at, true)}${x.shift_number === 3 ? `<small>${overnightCredit(x)}</small>` : ""}</span></td><td>${scoreBadge(x.score)}</td><td>${x.earned} / ${x.planned}</td><td>${fmt(x.P)} / ${fmt(x.B)}</td><td>${fmt(x.gap)}</td></tr>`,
      ),
  )}</section>
  <p class="muted small">Review the SOI evidence before attributing a gap. A missed job can have material, staffing, access or quality constraints.</p>`;
    labelTables();
  } catch (e) {
    if (id === perfGen && box.isConnected) box.textContent = e.message;
  } finally {
    if (id === perfGen && box.isConnected) {
      box.removeAttribute("aria-busy");
      if (guide) guide.disabled = false;
    }
  }
}
function trendThroughSelection(data) {
  // Never plot dates after an earlier selected period or outside a chosen duty type.
  const last = data.trend.findLastIndex((r) => r.selected);
  return data.trend
    .slice(0, last + 1)
    .filter((r) => data.duty === "all" || r.kind === data.duty);
}
function scoreBadge(value) {
  return badge(
    value === null ? "Withheld" : value.toFixed(1),
    value !== null && value >= 90 ? "green" : "orange",
  );
}
function instantFrom(stamp, minutes) {
  return new Date(Date.parse(stamp) + minutes * 60000).toISOString();
}
function exportPeriod() {
  const rows = perfResult.trend.filter((r) => r.selected);
  saveCsv(
    [
      [
        "Scope",
        "Shifts closed",
        "Shifts in selection",
        "Credit date",
        "Shift",
        "Actual opening UTC",
        "Score",
        "Planned SOIs",
        "Completed SOIs",
        "Frozen min",
        "Verified relief",
        "Earned min",
        "Extra",
        "Sequence",
        "Gap min",
        "Unresolved",
        "Plan ID",
      ],
      ...rows.map((r) => [
        scopeText(),
        perfResult.coverage.closed,
        perfResult.coverage.expected,
        r.credit_date,
        r.shift_number,
        r.at,
        r.score ?? "Withheld",
        r.planned,
        r.earned,
        r.B,
        r.E,
        r.P,
        r.X,
        r.S,
        r.gap,
        r.unresolved,
        r.plan_id,
      ]),
    ],
    "performance",
  );
}

let impacts = null,
  impactRequest = null;
function loadMisses() {
  if (!impactRequest)
    impactRequest = api("miss-impact")
      .then((data) => {
        if (data.plan_id !== D.frozen.id || data.revision !== D.revision)
          throw Error("Original plan changed.");
        impacts = new Map(
          data.items.map((x, index) => [x.soi, { ...x, order: index }]),
        );
        if (
          impacts.size !== D.frozen.assignments.length ||
          D.frozen.assignments.some((a) => !impacts.has(a.soi))
        ) {
          impacts = null;
          throw Error("Incomplete impact evidence.");
        }
        return impacts;
      })
      .catch((e) => {
        impactRequest = null;
        throw e;
      });
  return impactRequest;
}
function missLabel(x) {
  const hit = x.largest_increase;
  if (x.lost?.length) return "Release at risk · " + x.lost.join(", ");
  if (hit) return `${hit.aircraft} · +${fmt(hit.delta)} units`;
  return x.outcome;
}
const signed = (n, unit) =>
  n == null ? "Unknown" : (n > 0 ? "+" : "") + fmt(n) + " " + unit;
async function missPanel(soi) {
  openPanel(
    "If this job slips",
    '<div id="missRead" role="status">Verifying the opening scenario…</div>',
    soi,
  );
  const wait = $("#missRead");
  try {
    const x = (await loadMisses()).get(soi);
    if (!wait.isConnected || !drawer.open) return;
    const r = progress?.rows.find((row) => row.soi === soi);
    const state =
      r && progress.asof === instant(elapsed)
        ? `<div class="notice">${ico("clock")}<span>Tracker · ${clockText(elapsed)} · ${esc(r.state)}<br>Scenario uses only the opening snapshot.</span></div>`
        : "";
    wait.innerHTML =
      state +
      `<h3>${esc(missLabel(x))}</h3>` +
      (x.verified
        ? `<p>Assume ${soi} misses this shift. Its dependent work also waits until at least ${date(D.frozen.end, true)} UTC. All ${x.unaffected} other shift assignments keep their exact times and crews.</p>
       ${details({ "Affected shift jobs": x.deferred.length, "Fleet penalty change": signed(x.fleet_delta, "units"), "Aircraft with comparable costs": x.priced + " of " + x.fleet_size })}
       <h3>Release effects · UTC</h3>
       ${x.effects
         .map(
           (
             row,
           ) => `<div class="missEffect"><div class="between">${act(esc(row.aircraft), "air:" + row.aircraft, "plain", "plane")} ${badge(signed(row.delta, "units"), row.delta > 0 ? "orange" : "blue")}</div>
       <p>${date(row.release, true)} → ${date(row.simulated, true)}</p>
       <small>${row.delay_minutes === null ? "Timing change unknown" : row.delay_minutes === 0 ? "Release unchanged" : signed(row.delay_minutes, "minutes")}</small></div>`,
         )
         .join("")}
       <small>Includes the target aircraft and every changed release. Unknown finishes or missing rates withhold the fleet total. Each miss is a separate scenario and impacts can overlap.</small>
       ${x.newly_unplaced.length ? `<h3>Newly unplaced</h3>${chain(x.newly_unplaced)}` : ""}`
        : `<p>${x.protected.length ? "This chain contains a protected commitment." : "The solver could not verify a recovery."} Escalate to the lead. No change in timing or cost can be verified.</p>${chain(x.protected)}`) +
      `<h3>Shift jobs on this path</h3>${chain(x.deferred)}
       <p class="muted small">Synthetic analysis at cutoff · Plan ${D.frozen.id.slice(0, 8)}. Dispatch and performance stay unchanged.</p>`;
    labelTables();
  } catch (e) {
    if (wait.isConnected) wait.textContent = "Impact unavailable. " + e.message;
  }
}
function priorityView() {
  queueMicrotask(loadPriorities);
  return (
    title(
      "Priority work",
      "Dispatch and blockers · Select If missed to model a delay",
      link("tracker", "Track shift", "btn"),
    ) +
    `<div class="priorityFilters mb">${organizationControl()}
 ${selectField(
   "Work list",
   "priorityStatus",
   Object.values(priorityViews).map((s) => [s, s]),
   priorityStatus,
 )}
 <label class="field"><span>Search priority work</span><input id="prioritySearch" type="search" placeholder="SOI, line or mechanic" value="${esc(priorityQuery)}"></label></div>
 <div id="priorities" aria-live="polite">Checking assignment evidence…</div>`
  );
}
async function loadPriorities() {
  const box = $("#priorities");
  if (!box) return;
  try {
    const t = await readTracker(elapsed);
    if (!box.isConnected) return;
    progress = t;
    renderPriorities();
  } catch (e) {
    if (box.isConnected) box.textContent = e.message;
  }
}
function renderPriorities() {
  if (!$("#priorities") || !progress) return;
  const box = $("#priorities");
  const testMiss = priorityStatus === "If missed";
  if (testMiss && !impacts) {
    box.textContent = "Verifying missed-job scenarios…";
    loadMisses()
      .then(() => {
        if (box.isConnected && priorityStatus === "If missed")
          renderPriorities();
      })
      .catch((e) => {
        if (box.isConnected && priorityStatus === "If missed")
          box.textContent = "Impact unavailable. " + e.message;
      });
    return;
  }
  const observed = new Map(progress.rows.map((r) => [r.soi, r]));
  const instant = clockText(elapsed);
  const items = D.jobs.filter((j) => {
    const row = observed.get(j.id);
    if (!inScopeRow(j) || j.status === "Forecast") return false;
    if (testMiss && (!row || row.state === "Confirmed")) return false;
    if (priorityStatus === "Needs attention" && !(row && isAttention(row)))
      return false;
    if (priorityStatus === "Blocked at cutoff" && j.status !== "Blocked")
      return false;
    if (priorityStatus === "This shift" && j.status !== "This shift")
      return false;
    if (priorityStatus === "Open priorities" && row?.state === "Confirmed")
      return false;
    return [
      j.id,
      j.aircraft,
      j.line_number,
      j.title,
      j.team,
      ...j.crew,
      ...j.bemsids,
    ]
      .join(" ")
      .toLowerCase()
      .includes(priorityQuery.trim().toLowerCase());
  });
  if (testMiss)
    items.sort((a, b) => impacts.get(a.soi).order - impacts.get(b.soi).order);
  const size = 12;
  priorityPage = Math.min(
    priorityPage,
    Math.max(0, Math.floor((items.length - 1) / size) * size),
  );
  const cards = items
    .slice(priorityPage, priorityPage + size)
    .map((j) => {
      const r = observed.get(j.id);
      const owner =
        j.reason === "parts"
          ? "Supply chain"
          : j.reason === "hold"
            ? "Production support"
            : j.reason
              ? "Predecessor"
              : j.crew.join(", ");
      return `<article class="priorityCard"><div class="between"><small>Line ${j.line_number} · ${j.soi}</small>${badge(j.rate == null ? "Unknown rate" : fmt(j.rate) + " u/h", "blue")}</div>
  <button class="jobtitle" data-job="${j.id}">${j.title}</button>
  <div class="muted small">${j.team} · ${j.downstream.length} dependent SOIs</div>
  <div class="row statusline">${r ? badge(r.state, r.state === "Confirmed" ? "green" : isAttention(r) ? "red" : "blue") : badge("Blocked at cutoff", "orange")}
   <span>${j.start ? j.start.slice(11, 16) + "–" + j.end.slice(11, 16) : why(j)}</span></div>
  <p>${r?.reason || owner}</p>
  ${testMiss ? act(esc(missLabel(impacts.get(j.soi))), "miss:" + j.soi, "missButton btn", "trend") : ""}
  <div class="between footline">${act("Inspect", "detail:" + j.id, "plain", "right")}
  ${r && isAttention(r) ? act("Intervene", "intervene:" + j.id, "plain", "flag") : j.reason ? act("Report", "report:" + j.id, "plain", "flag") : ""}</div>
  </article>`;
    })
    .join("");
  $("#priorities").innerHTML =
    `<div class="between mb"><b>${items.length} SOIs · ${scopeText()}</b><small>Tracker ${instant} ${info(helpRate)}</small></div>
 ${testMiss ? `<div class="notice">${ico("info")}<span>Protected work and lost releases first, then later releases by largest individual aircraft penalty increase. Unpriced work needs review. Tap an impact for details. Scenarios overlap and leave dispatch unchanged.</span></div>` : ""}
 <div class="priorityCards">${cards || '<p class="empty">No matches for these filters.</p>'}</div><div class="between paging"><small>${items.length ? priorityPage + 1 : 0}–${Math.min(items.length, priorityPage + size)} of ${items.length}</small><div class="row">
 <button class="btn" data-action="priorityprev" ${priorityPage ? "" : "disabled"}>Previous</button><button class="btn" data-action="prioritynext" ${priorityPage + size >= items.length ? "disabled" : ""}>Next</button></div></div>`;
}
function mechanicsView() {
  queueMicrotask(renderMechanics);
  return (
    title(
      "Mechanic history",
      "Labor clocks through " +
        date(D.cutoff, true) +
        " UTC · Synthetic identifiers",
      act("Assignment rules", "touchhelp", "btn", "help"),
    ) +
    `<div class="scopeFilter mb">${organizationControl()}</div>
 <div class="notice">${ico("shield")}<span>Team, shift and task certifications come first. Touches measure prior time entries on the same SOI. They do not establish proficiency.</span></div>
 <div class="priorityFilters mb"><label class="field"><span>Find a mechanic or SOI</span><input type="search" id="mechanicSearch" placeholder="BEMSID, name or SOI" value="${esc(directorySearch)}"></label>
 ${selectField("Roster team", "directoryTeam", [["", "All teams"], ...D.organization.filter(inScopeRow).map((t) => [t.team, t.team])], directoryTeam)}
 ${selectField(
   "Duty roster",
   "rosterShift",
   [
     ["on", "On this shift"],
     ["all", "All mechanics"],
     ["1", "1st shift"],
     ["2", "2nd shift"],
     ["3", "3rd shift"],
   ],
   rosterShift,
 )}</div>
 <section class="panel tablepanel" id="mechanicRows"></section>`
  );
}
function renderMechanics() {
  const box = $("#mechanicRows");
  if (!box) return;
  const q = directorySearch.trim().toLowerCase();
  const rows = D.mechanics.filter(
    (m) =>
      scopedMember(m) &&
      (rosterShift === "all" ||
        (rosterShift === "on"
          ? m.on_shift !== false
          : m.shift_numbers?.includes(Number(rosterShift)))) &&
      (!directoryTeam || m.team === directoryTeam) &&
      [m.bemsid, m.name, ...m.assignments, ...m.history.map((h) => h.soi)]
        .join(" ")
        .toLowerCase()
        .includes(q),
  );
  box.innerHTML =
    `<div class="between toolbar"><h2>${rosterShift === "all" ? "Mechanic directory" : "Shift roster"} · ${rows.length}</h2><small>Open a profile for transaction details</small></div>` +
    table(
      [
        "Mechanic / BEMSID",
        "Team",
        "Duty roster",
        "Assigned SOIs",
        "Historical SOI · touches",
      ],
      rows.map(
        (
          m,
        ) => `<tr><td>${act(m.name, "worker:" + m.bemsid, "jobtitle")}<small>${m.bemsid}</small></td><td>${m.team}</td>
 <td>${rosterBadge(m)}</td><td>${m.assignments.length}</td><td><span class="touchlinks">${m.history.map((h) => act(h.soi + " · " + h.touches, "labor:" + m.bemsid + "|" + h.soi, "plain")).join("") || "No posted time"}</span></td></tr>`,
      ),
    );
  labelTables();
}
function assignmentHelp() {
  openPanel(
    "How the crew is chosen",
    `<p>This UTC exercise demonstrates the earlier touch-based preference. ${link("economics", "Fleet decisions", "plain")} uses approved task assessments and verifies later opportunities against the full schedule.</p><h3>1. Keep the verified schedule</h3><p>Every SOI, time, finish, penalty and protected commitment stays fixed. Forecast crews stay unchanged.</p>
 <h3>2. Check eligibility</h3><p>Only the assigned team on this shift qualifies. All required credentials must cover the entire task. The solver rechecks travel, hours, simultaneous demand and other duties.</p>
 <h3>3. Consider SOI touches</h3><p>Below ${D.crew_policy.critical_minutes} minutes of estimated slack, prefer more prior touches. At or above that threshold, prefer fewer for practice. A touch is one distinct valid posted labor transaction on this SOI. Unknown history or slack keeps the original crew.</p>
 <p>Slack measures time to the next fixed dependency, station limit or aircraft goal and release bound. It does not authorize a delay. The threshold is synthetic. Quality inspections are excluded from this crew preference.</p>
 <div class="notice">${D.crew_policy.changed} crew choices changed before freeze. No task moved.</div>`,
  );
}
function rosterBadge(m) {
  const shiftName = (m.shift_numbers || []).map(shiftOrdinal).join(", ");
  return badge(
    shiftName + (m.on_shift ? " · On shift" : " · Off shift"),
    m.on_shift ? "green" : "",
  );
}
function workerPanel(id) {
  const m = D.mechanics.find((r) => r.bemsid === id);
  if (!m) return;
  openPanel(
    m.name,
    details({
      BEMSID: m.bemsid,
      Team: m.team,
      "Duty roster": rosterBadge(m),
      "Superintendent position": m.superintendent,
      MBU: m.mbu,
      "Roster credentials":
        m.qualifications.map((q) => q.name).join(", ") || "None",
    }) +
      `<h3>Frozen assignments</h3>${chain(m.assignments)}<h3>Labor history by SOI</h3>
 <p class="muted small">Tap a SOI for its posted time entries. Counted through ${date(D.cutoff, true)} UTC.</p>` +
      table(
        ["SOI", "Touches", "Clock min", "Last clock"],
        m.history.map(
          (h) =>
            `<tr><td>${act(h.soi, "labor:" + m.bemsid + "|" + h.soi, "plain")}</td><td>${h.touches}</td><td>${h.minutes}</td><td>${date(h.last_clock, true)}</td></tr>`,
        ),
      ) +
      act("How crews are chosen", "touchhelp", "plain", "help"),
  );
}
async function laborPanel(key) {
  const [bemsid, soi] = key.split("|");
  const r = await loadPanel(
    "Labor transactions",
    "Checking the clock revision…",
    async () => {
      const response = await api(
        "labor?" + new URLSearchParams({ bemsid, soi }),
      );
      if (
        response.revision !== D.revision ||
        response.labor_revision !== D.frozen.labor_revision
      )
        throw Error("Clock revision changed");
      return response;
    },
  );
  if (!r) return;
  openPanel(
    "Labor transactions",
    `<div class="between mt">${act(bemsid, "worker:" + bemsid, "plain")}${badge(r.touches + " touches", "blue")}</div>
 <h3>SOI ${soi}</h3>${chain([soi])}<p>One touch per valid posted transaction. Corrections replace earlier versions. Voids and duplicate imports add no touches.</p>` +
      table(
        ["Transaction", "Start UTC", "End UTC", "Minutes"],
        r.items.map(
          (x) =>
            `<tr><td>${x.transaction_id}</td><td>${date(x.start, true)}</td><td>${date(x.end, true)}</td><td>${x.minutes}</td></tr>`,
        ),
      ),
  );
}
function crewEvidence(j) {
  const r = j.choice;
  if (!r) return "";
  const note = {
    Critical: "Prefer more touches",
    Development: "Prefer fewer touches",
    "Unknown history": "History unavailable",
    "Unknown slack": "Margin unconfirmed",
    Protected: "Crew locked",
    "Outside policy": "Outside experience preference",
  }[r.mode];
  return `<section class="crewEvidence"><div class="between"><h3>Crew selection · Earlier policy</h3>${act("Rules", "touchhelp", "plain", "help")}</div>
 <p>${badge(r.mode, r.mode === "Critical" ? "orange" : "blue")} ${r.slack_minutes === null ? "Slack unknown" : r.slack_minutes + " min slack"} · ${note}</p>
 <p>Team ${j.team} · ${shiftOrdinal(D.schedule[shift].shift_number)} shift · Required ${j.qualifications?.map((g) => g.join(" or ")).join(", ") || "None"}</p>
 ${r.bemsids.map((id, i) => `<div class="between crewMember">${act(j.crew[i] + " · " + id, "worker:" + id, "plain")} ${act(r.touches[i] == null ? "Unknown history" : r.touches[i] + " touches", "labor:" + id + "|" + j.soi, "plain")}</div>`).join("")}
 <small>${r.changed ? "Adjusted before freeze. Original touch count " + r.before_touches.join(" + ") + "." : "Original crew retained."} All tasks kept their verified times.</small></section>`;
}

const managerActions = {
  miss: missPanel,
  overviewtrack: () => {
    trackTeam = trackPerson = "";
    trackState = "Needs attention";
    location.hash = "tracker";
  },
  period: (k) => {
    management.period = k;
    render();
  },
  perfreset: () => {
    setOrg("fgi", "");
    Object.assign(management, {
      period: "shift",
      date: "",
      plan_id: "",
      duty: "all",
      group: "team",
    });
    render();
  },
  perfgroup: (k) => {
    const r = perfResult.groups[Number(k)];
    setOrg(perfResult.group, r.name);
    management.group = "team";
    render();
  },
  jumpcloses: () => $("#selectedCloses").scrollIntoView({ block: "start" }),
  periodexport: exportPeriod,
  priorityprev: () => {
    priorityPage = Math.max(0, priorityPage - 12);
    renderPriorities();
    window.scrollTo(0, 0);
  },
  prioritynext: () => {
    priorityPage += 12;
    renderPriorities();
    window.scrollTo(0, 0);
  },
  touchhelp: assignmentHelp,
  worker: workerPanel,
  labor: laborPanel,
  tracked: () => {
    trackTeam =
      page === "quality" &&
      D.organization.some((o) => o.team === "Quality" && inScopeRow(o))
        ? "Quality"
        : filters.team || "";
    trackPerson = page === "mechanic" ? person : "";
    trackState = "All";
    location.hash = "tracker";
  },
};
function watchAssignments(rows) {
  const id = ++watchGen;
  queueMicrotask(async () => {
    const box = $("#watch");
    if (!box) return;
    try {
      const t = await readTracker(elapsed);
      if (id !== watchGen || !box.isConnected) return;
      const ids = new Set(rows.map((j) => j.soi));
      const selected = t.rows.filter((r) => ids.has(r.soi));
      const alerts = selected.filter(isAttention);
      const confirmed = selected.filter((r) => r.state === "Confirmed");
      box.querySelector(".confirmed").textContent = confirmed.length;
      box.querySelector(".attentionCount").textContent = alerts.length;
      box.setAttribute("aria-busy", "false");
      for (const r of selected) {
        const label = document.getElementById("signal-" + r.soi);
        if (label)
          label.innerHTML = badge(
            r.state,
            r.state === "Confirmed" ? "green" : isAttention(r) ? "red" : "blue",
          );
      }
    } catch (e) {
      if (box.isConnected) {
        box.querySelector("small").textContent =
          "Tracker unavailable. Check current restrictions before work.";
        box.setAttribute("aria-busy", "false");
      }
    }
  });
  // Reserve the final height before any observation arrives. Replacing a single
  // loading line can move a control out from under a click or tap.
  return `<div class="between panel watch mb" id="watch" aria-live="polite" aria-busy="true">
    <div><b>${clockText(elapsed)} · Provisional</b>
    <small><span class="confirmed">–</span> confirmed · <span class="attentionCount">–</span> need attention · Original roster retained</small></div>
    ${act("Tracker", "tracked", "plain", "trend")}</div>`;
}
document.addEventListener("change", (e) => {
  const key = e.target.dataset.manage;
  if (!key) return;
  const value = e.target.value;
  if (key === "organization") {
    selectOrganization(value);
  } else if (key === "priorityStatus") {
    priorityStatus = value;
    rememberFilters();
    priorityPage = 0;
    renderPriorities();
  } else if (key === "rosterShift") {
    rosterShift = value;
    renderMechanics();
  } else if (key === "directoryTeam") {
    directoryTeam = value;
    renderMechanics();
  } else if (Object.hasOwn(management, key)) {
    management[key] = value;
    if (key === "group") render();
    else loadPerformance();
  }
});
document.addEventListener("input", (e) => {
  if (e.target.id === "prioritySearch") {
    priorityQuery = e.target.value;
    priorityPage = 0;
    renderPriorities();
  }
  if (e.target.id === "mechanicSearch") {
    directorySearch = e.target.value;
    renderMechanics();
  }
});
document.addEventListener("keydown", (e) => {
  const t = e.target.closest("g[data-action]");
  if (t && ["Enter", " "].includes(e.key)) {
    e.preventDefault();
    t.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  }
});
