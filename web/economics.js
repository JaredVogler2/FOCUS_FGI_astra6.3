"use strict";

// This replay is its own timeline. It cannot modify role data or frozen duties.
const fleetView = (() => {
  const cuts = {
    initial: "Initial snapshot",
    quiet: "Overnight",
    busy: "Heavy changes",
    late: "Late corrections",
    removal: "Holds released",
    fallback: "Verified fallback",
    recovery: "Recovery",
  };
  const methods = {
    baseline: "Frozen baseline",
    delay: "Delay dispatch",
    search: "Bounded search",
    capacity: "Capacity search",
    closeout: "Closeout search",
    restart: "Second start",
  };
  const namespace = () => (page === "outlook" ? "outlook" : "economics");
  const ahead = () => namespace() === "outlook";
  const views = {
    command: "Command center",
    planes: "Aircraft",
    work: "Work list",
    parts: "Parts & holds",
    tracker: "Tracker",
    blockers: "Team reasons",
    results: "Results",
    people: "Crew",
    training: "Training",
    inspections: "Quality",
    evidence: "Evidence",
  };
  const focuses = {
    critical: "Limited slack",
    protected: "Protected",
    unknown: "Unknown slack",
    development: "Verified openings",
  };
  const reasons = {
    pre_gate: "Before 744",
    no_open_work: "No open work",
    unknown_date: "Missing 744",
  };
  const request = new URLSearchParams(location.search),
    requested = request.get("cut"),
    requestedView = request.get("view");
  let stream = null,
    scene = Object.hasOwn(cuts, requested)
      ? requested
      : location.hash === "#outlook"
        ? "busy"
        : "removal",
    data = null,
    view = Object.hasOwn(views, requestedView) ? requestedView : "planes",
    planeFilter = "",
    reference = "baseline",
    queryText = "",
    air = "",
    state = "",
    start = 0;
  let unitKey = request.get("scope") || "fgi:",
    groupPage = null;
  const org = () => groupPage?.scope || null;
  const member = (a) => !org() || Object.hasOwn(org().aircraft, a.aircraft);
  function rememberOrganization(value) {
    if (value === unitKey) return;
    unitKey = value;
    groupPage = null;
    reset();
    const url = new URL(location.href);
    if (value === "fgi:") url.searchParams.delete("scope");
    else url.searchParams.set("scope", value);
    history.replaceState(null, "", url);
    fleetNavigation();
  }
  const selection = { unit: () => unitKey, remember: rememberOrganization };
  let sequence = 0,
    visibleWork = [];
  const local = new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: "America/New_York",
  });
  const time = (stamp) => (stamp ? local.format(new Date(stamp)) : "Unknown");
  const sign = (n) =>
    n == null ? "Unknown" : (n > 0 ? "+" : n < 0 ? "−" : "") + fmt(Math.abs(n));
  const tone = (v) => (v == null || !v ? "" : v < 0 ? "evGain" : "evCost");
  const all = (dict) => Object.values(dict).reduce((a, b) => a + b, 0);
  // Switching a reference changes only the comparison. All assignment
  // links and delay exposures continue to use the same frozen plan.
  function compared(a) {
    const prior = a.alternatives[reference];
    return {
      ...a,
      before: prior.penalty,
      prior_finish: prior.finish,
      change:
        prior.penalty == null || a.penalty == null
          ? null
          : a.penalty - prior.penalty,
      minutes_changed:
        !prior.finish || !a.finish
          ? null
          : (Date.parse(a.finish) - Date.parse(prior.finish)) / 60000,
    };
  }
  const active = () =>
    data.aircraft
      .filter((a) => a.status === "in_scope" && member(a))
      .map(compared);
  const partial = () => data.penalty == null;
  const button = (label, cmd, classes = "btn", icon = "") =>
    act(label, "econ:" + cmd, classes, icon);
  const opts = (pairs, value) =>
    Object.entries(pairs)
      .map(
        ([k, label]) =>
          `<option value="${esc(k)}" ${value === k ? "selected" : ""}>${esc(label)}</option>`,
      )
      .join("");
  const outlook = arrivalView({
    current: () => data,
    button,
    time,
    facts,
    org,
  });
  const follow = fleetFollow({
    namespace,
    selection,
    outlook,
    current: () => data,
    button,
    time,
    opts,
    facts,
    partDetail,
  });
  const training = fleetTraining({
    namespace,
    selection,
    current: () => data,
    time,
    opts,
    button,
  });
  const inspections = fleetInspections({
    namespace,
    selection,
    current: () => data,
    time,
    opts,
    button,
  });
  const reviews = fleetReviews({
    namespace,
    current: () => data,
    time,
    opts,
    selection,
  });
  const command = fleetCommand({
    current: () => data,
    button,
    time,
    opts,
    sign,
    selection,
    follow,
    cuts,
  });
  const results = fleetResults({
    reviews,
    current: () => data,
    time,
    opts,
    namespace,
    selection,
  });
  const study = fleetStudy({
    namespace,
    methods,
    cuts,
    opts,
    sign,
    time,
    tone,
    facts,
    current: () => scene,
  });
  const board = () =>
    `<a class="btn primary" id="evBoard" target="_blank" rel="noopener" title="All FGI · Frozen assignments for the opening shift" href="./api/v1/${namespace()}/board?scene=${scene}">${ico("list")} Open lead board ${ico("arrow", 16)}</a>`;
  function top() {
    if (study.active()) return study.top();
    return `<button class="icon mobile" aria-label="Navigation" data-action="menu">${ico("menu")}</button>
    <div id="shiftContext">Synthetic fleet</div>
    ${shiftStart.switcher("top")}
    <button class="btn ask" data-action="econ:ask" id="evAsk" aria-label="Ask about this fleet">${ico("spark", 17)} Ask FOCUS</button>
    <button class="icon" data-action="econ:help" aria-label="Fleet guide">${ico("help", 21)}</button>`;
  }
  function pageHtml() {
    if (stream !== namespace()) {
      sequence++;
      if (stream) {
        const params = new URLSearchParams(location.search);
        const target = params.get("view");
        const cut = params.get("cut");
        unitKey = params.get("scope") || "fgi:";
        groupPage = null;
        reset();
        reference = "baseline";
        view = Object.hasOwn(views, target) ? target : "planes";
        scene = Object.hasOwn(cuts, cut) ? cut : ahead() ? "busy" : "removal";
      } else {
        // The hosted landing page selects a timeline once its snapshot arrives.
        const cut = new URLSearchParams(location.search).get("cut");
        scene = Object.hasOwn(cuts, cut) ? cut : ahead() ? "busy" : "removal";
      }
      data = null;
      stream = namespace();
    }
    if (!ahead() && ["parts", "command"].includes(view)) view = "planes";
    if (study.active()) return study.page();
    fleetNavigation();
    outlook.dock(view);
    queueMicrotask(load);
    return '<section class="ev" id="ev"><div class="panel" role="status">Checking fleet decision and cutoff…</div></section>';
  }
  async function load() {
    const id = ++sequence,
      root = $("#ev");
    if (!root) return;
    try {
      const answer = await api(namespace() + "?scene=" + scene);
      if (id !== sequence || !root.isConnected) return;
      if (
        answer.scene !== scene ||
        !answer.synthetic ||
        ahead() !== (answer.scenario === "synthetic-arrival-outlook")
      )
        throw Error("Mismatched decision evidence.");
      data = answer;
      groupPage = null;
      if (reference === data.method)
        reference = data.method === "baseline" ? "delay" : "baseline";
      paint();
    } catch (e) {
      if (id === sequence && root.isConnected)
        root.innerHTML = `<div class="panel" role="alert">Fleet decision unavailable. ${esc(e.message)} ${button("Retry", "reload")}</div>`;
    }
  }
  function studyTarget() {
    const params = new URLSearchParams({ cut: scene, study: "all" });
    if (unitKey !== "fgi:") params.set("scope", unitKey);
    return `./?${params}#${namespace()}`;
  }
  // Keep fleet navigation on the measured timeline. The smaller UTC role
  // simulation has its own assignments, organizations, and shift controls.
  function fleetTarget(key, target = namespace()) {
    const params = new URLSearchParams({ cut: scene });
    if (key !== "planes") params.set("view", key);
    if (unitKey !== "fgi:") params.set("scope", unitKey);
    return "./?" + params + "#" + target;
  }
  function fleetNavigation() {
    const portal = $("#switchPlan");
    if (portal) portal.setAttribute("href", fleetTarget(view, "outlook"));
    const nav = $("#evNav");
    if (!nav) return;
    if (!data || data.scene !== scene) {
      nav.innerHTML = '<div class="navgroup">Checking fleet…</div>';
      return;
    }
    const mode = namespace();
    function tab(key, label, icon) {
      return `<a href="${esc(fleetTarget(key))}" data-fleet-tab="${key}" ${key === "training" ? 'id="trainingLink"' : ""} ${view === key ? 'aria-current="page" class="active"' : ""}>${ico(icon)}${label}</a>`;
    }
    const cross = ahead() ? "economics" : "outlook";
    const counter = ["parts", "command"].includes(view) ? "planes" : view;
    nav.innerHTML = `<div class="navgroup">${ahead() ? "Operations · ET" : "Arrivals only · ET"}</div>
    ${tab("planes", ahead() ? "Fleet plan" : "Fleet decisions", "plane")}
    ${ahead() ? tab("command", "Command center", "grid") : ""}
    <a href="./api/v1/${mode}/board?scene=${scene}" id="fleetLead" target="_blank" rel="noopener" aria-label="Lead board, opens in new tab">${ico("list")}Lead board ${ico("external", 14)}</a>
    ${tab("work", "Work list", "search")}
    ${tab("tracker", "Tracker", "trend")}
    ${tab("blockers", "Team reasons", "flag")}
    ${tab("results", "Results", "bars")}
    ${tab("people", "Crew", "person")}
    <div class="navgroup">Support</div>
    ${ahead() ? tab("parts", "Parts &amp; holds", "box") : ""}
    ${tab("inspections", "Quality", "shield")}
    <a href="./visits.html?cut=${scene}&amp;timeline=${mode}" id="fleetVisits" target="_blank" rel="noopener noreferrer" aria-label="Customer visits, opens in new tab">${ico("calendar")}Customer visits ${ico("external", 14)}</a>
    ${tab("training", "Certification &amp; training", "network")}
    <div class="navgroup">Analysis &amp; timing</div>
    ${tab("evidence", "Plan evidence", "database")}
    <a href="${esc(studyTarget())}" id="schedulingStudy">${ico("bars")}Scheduling study</a>
    <a href="./analytics?cut=${scene}&amp;timeline=${mode}" id="runTimesLink">${ico("clock")}Run times</a>
    <a href="${esc(fleetTarget(counter, cross))}" id="switchFleet">${ico("trend")}${ahead() ? "Arrivals-only study" : "ECD fleet plan"}</a>`;
  }
  function headline() {
    const d = data,
      unknown = partial(),
      cost = unknown ? d.subtotal : d.penalty;
    const baseline = d.comparison.find((m) => m.method === reference).subtotal;
    const change = cost - baseline;
    const highest = Math.max(1, ...d.comparison.map((m) => m.subtotal));
    const rate =
      baseline && change != null && change < 0
        ? pct(-change, baseline) + " lower"
        : "";
    const compare =
      change == null
        ? "Different coverage"
        : change === 0
          ? "Same cost"
          : rate || sign(change) + " units";
    return `<div class="evHeadline">
      <div class="evCostIntro"><div class="evOver">${unknown ? "Common priced subtotal" : "Modeled fleet penalty"} ${info("Each aircraft is charged on its forecast milestone using its own synthetic curve. A missing finish or unconfirmed rule withholds the fleet total.")}</div>
        <div class="evNumber">${fmt(cost)} <span>units</span></div>
        <div class="evNote"><strong>${compare}</strong> ${unknown ? "for the same " + d.priced + " vs " + methods[reference].toLowerCase() : "vs " + methods[reference].toLowerCase()}</div>
        <a class="evStudyLink" href="${esc(studyTarget())}">${ico("bars", 16)} Compare across shifts ${ico("arrow", 14)}</a>
      </div>
      <div class="evBars" aria-label="Modeled cost by method">
        ${d.comparison
          .map(
            (
              m,
            ) => `<div class="evBar ${m.method === d.method ? "evWinner" : ""}">
        <div><span>${methods[m.method]} ${m.method === d.method ? ico("check", 16) : ""}</span><b>${fmt(m.subtotal)}</b></div>
        <div class="evRail" aria-hidden="true"><i style="width:${(m.subtotal * 100) / highest}%"></i></div></div>`,
          )
          .join("")}
      </div>
    </div>
    ${unknown ? `<div class="evWarn" role="status">${ico("alert")}<div><strong>Fleet total unknown.</strong> ${d.eligible - d.finished} finishes missing${d.finished > d.priced ? " and " + (d.finished - d.priced) + " more with an unconfirmed penalty clock" : ""}. The bars compare only the same priced aircraft. ${button("Review gaps", "gaps", "plain")}</div></div>` : ""}`;
  }
  function pct(part, total) {
    return ((100 * part) / total).toFixed(1) + "%";
  }
  function tiles() {
    const d = data;
    function tile(action, icon, value, heading, sub) {
      return `<button class="evTile" data-action="econ:${action}"><span class="evTileTitle">${ico(icon)} ${heading}</span>
      <strong>${value}</strong><span>${sub}</span>${ico("right", 16)}</button>`;
    }
    return `<div class="evTiles">
      ${tile("gaps", "plane", d.priced + " <em>/ " + d.eligible + "</em>", "Aircraft priced", d.finished + " forecast finishes")}
      ${tile("committed", "lock", fmt(d.next_shift), "Frozen SOIs", d.protected + " protected · " + d.appointments + " duties")}
      ${tile("blocked", "box", fmt(all(d.blocked)), "Blocked SOIs", fmt(d.open) + " open jobs")}
      ${tile("evidence", "clock", d.board_s.toFixed(1) + "<em> s</em>", d.ordinary ? "Board ready" : "Cold board", "Forecast " + d.forecast_s.toFixed(1) + " s")}
    </div>`;
  }
  function paint() {
    const root = $("#ev"),
      d = data;
    if (!root || !d || scene !== d.scene) return;
    root.classList.toggle("fp", ahead());
    root.innerHTML = `<div class="evHeading">
      <div><h1></h1><p>${ico("calendar", 15)} <span><span class="rsOpen">Open plan · </span>${time(d.cutoff)} ET · Credited ${date(d.credit_date)} · Shift ${d.shift_number}</span></p></div>
      <div class="evActions"><select id="evCut" aria-label="Planning cutoff">${opts(cuts, scene)}</select>${board()}</div>
    </div>
    ${ahead() ? '<section id="roleHome" aria-labelledby="roleTitle" hidden></section>' : ""}
    ${
      ahead()
        ? `<div id="cmdLaunch"><button data-action="econ:command">${ico("grid", 17)} Command center ${ico("right", 15)}</button>
           <button data-action="econ:cmd-interventions">Interventions</button>
           <button data-action="econ:cmd-impact">Job impact</button>
           <button data-action="econ:cmd-risk">Forecast risk</button></div>
           <div id="cmdNormal">${outlook.summary(reference, methods)}${outlook.alert()}</div>`
        : `<div class="evPortal"><span>${ico("box", 18)} This control waits for actual arrivals.</span><a class="plain" id="switchPlan" href="${esc(fleetTarget(view, "outlook"))}">Use the ECD-based fleet plan ${ico("arrow", 15)}</a></div>
    <div class="evOverview">${headline()}${tiles()}</div>`
    }
    <div class="evViews" role="group" aria-label="Fleet sections">${Object.entries(
      views,
    )
      .filter(([key]) => key !== "command" && (ahead() || key !== "parts"))
      .map(
        ([key, text]) =>
          `<button data-action="econ:${key}" aria-pressed="${view === key}">${text}</button>`,
      )
      .join("")}</div>
    <div id="evScopePanel"></div><div id="evBody"></div>
    <footer class="evFoot"><span>${esc(d.label)} · Synthetic research only</span><span>Plan ${esc(d.plan_id.slice(0, 12))}</span></footer>`;
    body(false);
  }
  function body(scroll = true, shortcut = "") {
    const box = $("#evBody");
    if (!box || !data || data.scene !== scene) return;
    sequence++;
    for (const b of document.querySelectorAll(".evViews button"))
      b.setAttribute("aria-pressed", b.dataset.action === "econ:" + view);
    $("#ev").dataset.view = view;
    $(".evHeading h1").textContent = ahead()
      ? view === "planes"
        ? "Fleet plan"
        : views[view]
      : "Fleet decisions";
    $(".rsOpen").hidden = view !== "results" && view !== "blockers";
    shiftStart.context(data, view, ahead(), time);
    refreshStart();
    outlook.dock(view);
    fleetNavigation();
    const url = new URL(location.href);
    // Only a fixed, synthetic lesson may prefill a search in its own tab.
    // Discard the hint so it cannot follow the user to another cutoff or job.
    if (
      ahead() &&
      scene === "busy" &&
      unitKey === "fgi:" &&
      url.searchParams.get("example") === "first-shift"
    ) {
      if (view === "work") {
        reset();
        queryText = firstShiftJob;
        state = "Committed";
      }
      if (view === "tracker") shortcut = "first-shift";
    }
    url.searchParams.delete("example");
    if (view !== "training") url.searchParams.delete("window");
    if (view !== "tracker" && view !== "command")
      for (const k of ["at", "queue"]) url.searchParams.delete(k);
    if (view !== "command")
      for (const key of ["panel", "tier", "tail", "trial", "from"])
        url.searchParams.delete(key);
    if (view === "command") url.searchParams.delete("queue");
    if (unitKey === "fgi:") url.searchParams.delete("scope");
    else url.searchParams.set("scope", unitKey);
    url.searchParams.set("cut", scene);
    if (ahead()) {
      url.searchParams.delete("study");
      url.searchParams.delete("against");
    }
    if (view === "planes") url.searchParams.delete("view");
    else url.searchParams.set("view", view);
    history.replaceState(null, "", url);
    const comparisonLink = $(".evStudyLink");
    if (comparisonLink) comparisonLink.setAttribute("href", studyTarget());
    const control = $("#evScopePanel");
    control.innerHTML = "";
    if (["planes", "work", "parts", "people"].includes(view)) {
      const choices = fleetScopeOptions(data.reporting.units);
      const allowed = Object.hasOwn(choices, unitKey);
      control.innerHTML = scopePicker(choices, allowed);
      if (!allowed) {
        box.innerHTML =
          '<p class="evPanel evHint" role="status">That organization is unavailable at this cutoff. Select another organization or a different shift.</p>';
        return;
      }
      if (unitKey !== "fgi:" && !org()) {
        loadGroup(box, sequence, scroll);
        return;
      }
    }
    box.innerHTML = {
      planes,
      command: command.page,
      work,
      parts: outlook.parts,
      tracker: follow.tracker,
      training,
      inspections,
      blockers: reviews.entry,
      results,
      people,
      evidence,
    }[view](shortcut);
    labelTables();
    if (scroll) $(".evViews").scrollIntoView({ block: "nearest" });
  }
  function refreshStart() {
    const box = $("#roleHome");
    if (!box) return;
    $("#ev").toggleAttribute("data-role-view", shiftStart.hasRole());
    // A filtered landing page must wait for its verified organization totals.
    box.hidden = view !== "planes" || !data || (unitKey !== "fgi:" && !org());
    box.innerHTML = box.hidden
      ? ""
      : shiftStart.home(data, org(), unitKey, follow.reviewTime());
    if (!box.hidden && unitKey !== "fgi:" && shiftStart.hasRole())
      box.insertAdjacentHTML(
        "beforeend",
        '<p class="rsFleetNote">Fleet penalty, totals below and lead board cover all FGI.</p>',
      );
  }
  function scopePicker(choices, allowed) {
    const s = org(),
      paths = data.reporting.paths;
    const active = s ? paths.filter((p) => p[s.level] === s.unit) : [];
    const first = active[0];
    const title = !s
      ? ""
      : s.level === "superintendent"
        ? s.unit + " · Both MBUs"
        : first.mbu +
          " › " +
          first.superintendent +
          " › " +
          fleetUnitName(first.team);
    const label = !allowed
      ? "<option selected disabled>Outside this shift</option>"
      : "";
    const countLink = (text, n, key) =>
      button(`<strong>${fmt(n)}</strong> ${text}`, key, "plain evScopeLink");
    const guidance =
      "Synthetic roster at cutoff. Position " +
      data.shift_number +
      " covers both MBUs on this shift. Work belongs to the task team, including jobs scheduled later. Filters leave all aircraft penalties, the top summary and the full board unchanged.";
    return `<section class="evScope" aria-label="Opening organization">
      <div class="evScopeChoice"><label for="evScope">Organization</label>${info(guidance)}
      <select id="evScope" aria-label="Opening organization">${label}${opts(choices, unitKey)}</select></div>
      ${
        s
          ? `<div class="evScopeData"><span class="evScopeTitle">${esc(title)}</span>
        <div>${countLink("open", s.open, "reset")}${countLink("frozen", s.next_shift, "committed")}${ahead() ? countLink("conditional", s.conditional_sois, "pending") : countLink("blocked", all(s.blocked), "blocked")}</div></div>
        <p>Summary, penalty and board cover all FGI.</p>`
          : ""
      }
      ${unitKey !== "fgi:" ? button("All FGI", "all-org", "plain evScopeReset") : ""}
    </section>`;
  }
  // A lead may switch tabs while a cold projection is still building.
  // Reuse only an in-flight read for the same plan and opening filter.
  let pendingGroup;
  async function readGroup(d, level, unit) {
    const path =
      namespace() + "/forecast?" + new URLSearchParams({ scene, level, unit });
    if (pendingGroup?.data === d && pendingGroup.path === path)
      return pendingGroup.response;
    const current = { data: d, path, response: api(path) };
    pendingGroup = current;
    try {
      return await current.response;
    } finally {
      if (pendingGroup === current) pendingGroup = null;
    }
  }
  async function loadGroup(box, id, scroll) {
    const d = data,
      [level, unit] = unitKey.split(":");
    box.innerHTML =
      '<p role="status" class="evPanel evHint">Checking open SOIs, crew and linked blockers…</p>';
    try {
      const result = await readGroup(d, level, unit);
      if (id !== sequence || !box.isConnected || currentScopeChanged()) return;
      const s = result.scope;
      if (
        !follow.matches(result, d) ||
        !s ||
        s.level !== level ||
        s.unit !== unit ||
        s.organization_model !== d.reporting.organization_model ||
        result.total !== s.open ||
        s.open !== all(s.aircraft) ||
        s.open !== s.baseline + s.rework ||
        s.open > d.open ||
        s.next_shift > d.next_shift ||
        s.conditional_sois !== all(s.conditional_by_aircraft)
      )
        throw Error("The organization totals do not match this plan.");
      groupPage = result;
      const refocus = document.activeElement === $("#evScope");
      body(scroll);
      if (refocus) $("#evScope")?.focus({ preventScroll: true });
    } catch (e) {
      if (id === sequence && box.isConnected && !currentScopeChanged())
        box.innerHTML = `<p role="alert" class="evPanel evHint">Organization unavailable. ${esc(e.message)} ${button("Retry", "retry-org")}</p>`;
    }
    function currentScopeChanged() {
      return d !== data || unitKey !== level + ":" + unit;
    }
  }
  function planes() {
    const d = data;
    const filters = {
      "": "All aircraft",
      exposure: "8h delay exposure",
      higher: "Higher cost",
      lower: "Lower cost",
      unknown: "Missing prices",
      outside: "Outside scope",
    };
    if (org()) delete filters.outside;
    const aircraft = d.aircraft.filter(member).map(compared);
    const visible = aircraft.filter((a) => {
      if (planeFilter === "exposure") return a.status === "in_scope";
      if (planeFilter === "higher") return a.change > 0;
      if (planeFilter === "lower") return a.change < 0;
      if (planeFilter === "unknown")
        return a.status === "in_scope" && a.penalty == null;
      if (planeFilter === "outside") return a.status !== "in_scope";
      return true;
    });
    const up = active().filter((a) => a.change > 0),
      down = active().filter((a) => a.change < 0);
    const gross = (rows) => sign(rows.reduce((sum, a) => sum + a.change, 0));
    const risk = planeFilter === "exposure";
    const value = (a) => (risk ? a.delay_480 : a.change);
    const byMagnitude = (a, b) => {
      const bucket = (p) =>
        p.status !== "in_scope" ? 2 : p.change == null ? 0 : 1;
      return (
        bucket(a) - bucket(b) ||
        Math.abs(value(b)) - Math.abs(value(a)) ||
        a.aircraft.localeCompare(b.aircraft)
      );
    };
    const largest = Math.max(1, ...aircraft.map((a) => Math.abs(value(a))));
    function row(a) {
      const outside = a.status !== "in_scope",
        missing = !outside && a.penalty == null;
      const label = outside
        ? reasons[a.status]
        : missing
          ? a.finish
            ? "Clock unknown"
            : "Finish unknown"
          : a.change < 0
            ? "Lower cost"
            : a.change > 0
              ? "Higher cost"
              : "Unchanged";
      return `<button class="evPlane" data-action="econ:inspect-${a.aircraft}" aria-label="Inspect ${a.aircraft} · ${risk && value(a) != null ? sign(value(a)) + " units for eight hours" : label}">
        <span class="evName"><strong>${a.aircraft}</strong><small>${"744 · " + (a.scheduled ? date(a.scheduled) : "Missing")}</small></span>
        <span class="evFinish">${outside ? "Outside scope" : time(a.finish)}<small>${outside ? "" : a.lag ? "Handoff" : "Release"}${org() ? " · " + fmt(org().aircraft[a.aircraft]) + " SOIs" : ""}</small></span>
        <span class="evUnits">${outside ? "—" : fmt(a.penalty)}<small>${outside ? "" : a.before == null ? "Unpriced" : "from " + fmt(a.before)}</small></span>
        <span class="evDelta ${tone(value(a))}">${value(a) == null ? label : sign(value(a))}
          ${value(a) != null ? `<i aria-hidden="true"><i style="width:${(Math.abs(value(a)) / largest) * 100}%"></i></i>` : ""}</span>
        ${ico("right", 15)}
      </button>`;
    }
    return `<section class="evPanel">
      <div class="evSection"><div>${
        risk
          ? `<h2>If one finish slips eight hours</h2><p>Each row holds all other finishes fixed. These separate scenarios cannot be added or attributed to individual SOIs.</p>`
          : `<h2>Where the cost changed ${info("Change equals the selected penalty minus the chosen comparison plan for that aircraft. Longer waits can help the fleet if other costs fall further.")}</h2>
      <p><b class="evGain">${gross(down)}</b> across ${down.length} aircraft · <b class="evCost">${gross(up)}</b> across ${up.length} · ${partial() ? "Priced aircraft only" : "vs " + methods[reference].toLowerCase()}</p>`
      }</div>
      <div class="evComparisons">
      <label>Compare with<select id="evReference" aria-label="Comparison plan">${opts(Object.fromEntries(Object.entries(methods).filter(([name]) => name !== data.method)), reference)}</select></label>
      <label>Show<select id="evAircraftFilter" aria-label="Aircraft comparison">${opts(filters, planeFilter)}</select></label></div></div>
      <div class="evPlane evLabels"><span>Aircraft</span><span>Forecast finish · ET</span><span>Penalty</span><span>${risk ? "8h extra units" : "Change · units"}</span><span></span></div>
      ${visible.length ? visible.sort(byMagnitude).map(row).join("") : '<p class="empty">No aircraft match this filter.</p>'}
    </section>`;
  }
  function partDetail(key) {
    if (ahead()) return outlook.detail(key);
    const p = data.impact;
    if (!p) return "";
    const ecd = p.ecd?.length === 10 ? p.ecd : time(p.ecd);
    return `<h3>Material impact · ${esc(p.aircraft)}</h3>
      ${facts([
        ["ETRAC", p.etrac_id],
        ["Part", p.part_number],
        ["Line", p.line_number],
        ["Impacted SOI", p.soi],
        ["ECD", ecd],
        ["Status", p.ecd_state],
        ["Last recorded", time(p.recorded_at)],
      ])}
      <p>${p.active ? "Blocked until actual arrival in this control. See Fleet plan for the ECD forecast." : "The actual arrival has cleared this shortage."}</p>
      ${p.active ? button("Find blocked SOI", "impact", "btn", "box") : ""}`;
  }
  function inspect(key) {
    const source = data.aircraft.find((p) => p.aircraft === key);
    if (!source) return;
    const a = compared(source);
    const outside = a.status !== "in_scope",
      clock =
        a.clock === "unconfirmed"
          ? "Unconfirmed"
          : "Original 744 · +" +
            a.day_offset +
            " day" +
            (a.day_offset === 1 ? "" : "s") +
            " · " +
            String(Math.floor(a.clock_minute / 60)).padStart(2, "0") +
            ":" +
            String(a.clock_minute % 60).padStart(2, "0") +
            " ET";
    const shift =
      a.minutes_changed == null
        ? "Unknown"
        : !a.minutes_changed
          ? "Unchanged"
          : fmt(Math.abs(a.minutes_changed)) +
            " min " +
            (a.minutes_changed > 0 ? "later" : "earlier");
    const note = outside
      ? reasons[a.status] + ". Excluded from this cutoff."
      : a.penalty == null
        ? a.finish
          ? "The penalty clock is unconfirmed. A finish alone cannot determine cost."
          : "Open work lacks a forecast finish. No cost can be inferred."
        : a.change > 0
          ? "This aircraft costs more under the selected plan. Check the combined change across the fleet."
          : a.change < 0
            ? "This aircraft costs less under the selected plan."
            : "The two plans have the same modeled cost for this aircraft.";
    const details = [
      ["Latest scheduled 744", a.scheduled || "Missing"],
      ["Original scheduled 744", a.original],
      ["Liability clock", clock],
      ["Stops at", a.lag ? "Handoff · release + " + a.lag + " min" : "Release"],
      ...(!outside
        ? [
            ["Compared with", methods[reference]],
            ["Prior finish", time(a.prior_finish)],
            ["Selected finish", time(a.finish)],
            ["Finish change", shift],
            ["Prior units", fmt(a.before)],
            ["Selected units", fmt(a.penalty)],
            ["Cost change", sign(a.change)],
            [
              "If finish slips 8h",
              a.delay_480 == null ? "Unknown" : sign(a.delay_480) + " units",
            ],
          ]
        : []),
    ];
    openPanel(
      esc(key) + " · Decision",
      `<div class="evDetail">
      <p>${note}</p>${facts(details)}
      ${ahead() || data.impact?.aircraft === key ? partDetail(key) : ""}
      <h3>Penalty curve</h3>
      <p>Each additional late minute is charged at the rate for its tier.</p>
      <div class="evTiers">${a.curve.map(([t, rate]) => `<div><span>From ${fmt(t)} min</span><b>${rate} units / min</b></div>`).join("")}</div>
      ${
        outside
          ? ""
          : `<p>The 8h sensitivity holds other aircraft fixed. A single late SOI may have a different effect.</p>
        <div class="suggestions">${button("View " + key + " work", "jobs-" + key, "btn primary", "list")}${button("Limited slack", "tight-" + key, "btn", "clock")}</div>`
      }
      </div>`,
      "Synthetic Eastern replay · " + time(data.cutoff) + " ET",
    );
  }
  function facts(pairs) {
    return `<dl class="evFacts">${pairs.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>`;
  }
  function work() {
    queueMicrotask(list);
    return `<section class="evPanel">
      <div class="evSection evWorkHeading"><div><h2>Open work</h2><p>${fmt((org() || data).baseline)} baseline · ${fmt((org() || data).rework)} rework · ${fmt(data.conditional)} ${org() ? "fleet " : ""}estimates kept separate</p></div>${button("Show jobs", "show-jobs", "plain evSkip")}</div>
      <form id="fleetFilter" class="evFilters">
        <label>Find a job<input type="search" name="q" autocomplete="off" maxlength="150" value="${esc(queryText)}" placeholder="SOI, part, line or BEMSID"></label>
        <label>Aircraft<select name="air">${opts({ "": "All aircraft", ...Object.fromEntries(active().map((a) => [a.aircraft, a.aircraft])) }, air)}</select></label>
        <label>Work status<select name="status">${opts({ "": "All statuses", Committed: "Committed", Forecast: "Forecast", ...(ahead() ? { Conditional: "Conditional forecast" } : { Blocked: "Blocked" }), ...focuses }, state)}</select></label>
        <button class="btn primary" type="submit">Search</button><button class="btn" type="button" data-action="econ:reset">Clear</button>
      </form>
      <div id="evList" tabindex="-1" aria-live="polite"></div></section>`;
  }
  function jumpToWork() {
    const list = $("#evList");
    if (!list) return;
    list.focus({ preventScroll: true });
    list.scrollIntoView({ block: "start" });
  }
  function filter(p, jump = true) {
    queryText = p.q.trim();
    air = p.air;
    state = p.status;
    start = 0;
    list();
    if (jump && innerWidth <= 700) jumpToWork();
  }
  async function list() {
    const id = ++sequence,
      box = $("#evList");
    if (!box) return;
    box.innerHTML =
      '<p role="status" class="evHint">Checking the frozen plan against the forecast…</p>';
    const q = new URLSearchParams({ scene, offset: start });
    if (org()) {
      q.set("level", org().level);
      q.set("unit", org().unit);
    }
    if (queryText) q.set("q", queryText);
    if (air) q.set("aircraft", air);
    if (state) q.set(Object.hasOwn(focuses, state) ? "focus" : "status", state);
    try {
      const results =
        groupPage && !start && !queryText && !air && !state
          ? groupPage
          : await api(namespace() + "/forecast?" + q);
      if (id !== sequence || !box.isConnected) return;
      if (
        !follow.matches(results, data) ||
        (results.scope
          ? results.scope.level + ":" + results.scope.unit
          : "fgi:") !== unitKey ||
        results.scope?.open !== org()?.open
      )
        throw Error("The plan changed during this read.");
      visibleWork = results.items;
      const workLabel =
        state === "Committed"
          ? "Frozen plan"
          : ["Forecast", "Conditional"].includes(state)
            ? "Forecast only"
            : Object.hasOwn(focuses, state)
              ? focuses[state]
              : "Work list";
      shiftStart.status(
        workLabel,
        date(data.credit_date) + " · Shift " + data.shift_number,
        fleetScopeOptions(data.reporting.units)[unitKey],
      );
      const rows = results.items.map(
        (
          x,
        ) => `<tr><td>${follow.link(x)}${x.line_number ? `<small>Line ${esc(x.line_number)}</small>` : ""}${x.material ? `<small>${esc(x.material.part_number)} · ${esc(x.material.ecd_state)}</small>` : ""}</td>
        <td>${button(esc(x.aircraft), "inspect-" + x.aircraft, "plain")}</td><td>${x.start ? time(x.start) : esc(why(x))}</td>
        <td>${x.crew.length ? esc(x.crew.join(" · ")) : "Unassigned"}${x.bemsids.length ? `<small>${esc(x.bemsids.join(" · "))}</small>` : ""}${x.preference ? button("Crew details", "crew-" + encodeURIComponent(x.job), "plain") : ""}</td>
        <td>${badge(x.conditional ? "Conditional" : x.status, x.status === "Committed" ? "green" : x.reason || x.conditional ? "orange" : "blue")}${x.preference ? `<small>${x.preference.protected ? "Protected" : x.preference.slack_minutes == null ? "Unknown slack" : fmt(x.preference.slack_minutes) + " min slack"}</small>` : ""}</td></tr>`,
      );
      function pager() {
        return `<div class="evPage"><span>${results.total ? fmt(start + 1) + "–" + fmt(start + rows.length) + " of " + fmt(results.total) : "0 matches"}</span>
          <button ${!start ? "disabled" : ""} class="btn" data-action="econ:previous">Previous</button>
          <button ${results.next_offset == null ? "disabled" : ""} class="btn" data-action="econ:next">Next</button></div>`;
      }
      const hint = {
        Conditional:
          "These forecast bookings depend on a part or clearance. Open an SOI to trace the dependency and dates. None of these bookings is on the firm list.",
        critical:
          "These unprotected, committed SOIs have less than " +
          data.training_minutes +
          " minutes of usable slack with other bookings fixed. Check protected work and unknown slack separately.",
        protected:
          "These frozen SOIs retain their required time and mechanics.",
        unknown:
          "No verified slack is available for these unprotected SOIs. Do not treat them as training opportunities.",
        development:
          "These committed jobs have an independently verified alternative start and an assessed opportunity. The original assignment still stands.",
      };
      box.innerHTML = `<p class="evHint">${hint[state] || "Only committed SOIs belong to the frozen plan. Future crew and times are estimates. See the board for unscored inspection duties."}</p>
        ${pager()}${table(["SOI", "Aircraft", "Start ET / blocker", "Crew", "Status"], rows)}${rows.length > 12 ? pager() : ""}`;
      labelTables();
    } catch (e) {
      if (id === sequence && box.isConnected) {
        shiftStart.status("Work list", "Unavailable");
        box.innerHTML = `<p class="evHint" role="alert">${esc(e.message)}</p>`;
      }
    }
  }
  function crewDetail(job) {
    const row = visibleWork.find((x) => x.job === job);
    if (!row || !row.preference) return;
    const p = row.preference;
    const details = p.seats
      .map((seat) => {
        const outcome =
          seat.satisfied == null
            ? "Skipped"
            : seat.satisfied
              ? "Target met"
              : "Target unavailable";
        return `<h3>${esc(seat.bemsid)} · ${esc(seat.role)}</h3>${facts([
          [
            "Preference",
            seat.mode === "unknown"
              ? "No usable estimate"
              : seat.mode === "critical"
                ? "Experienced"
                : "Development",
          ],
          ["Outcome", outcome],
          ["Reason", seat.reason],
          [
            "Crew assignment",
            seat.changed ? "Changed before freeze" : "Unchanged",
          ],
        ])}`;
      })
      .join("");
    openPanel(
      esc(row.soi) + " · Crew details",
      `<div class="evDetail">
      <p>Only approved, task-specific assessments can break a tie. The job time and fleet economics are fixed.</p>
      ${facts([
        ["Frozen start", time(row.start)],
        [
          "Usable slack",
          p.slack_minutes == null ? "Unknown" : fmt(p.slack_minutes) + " min",
        ],
        ["Training threshold", fmt(p.training_minutes) + " min"],
      ])}
      ${p.verified_alternative ? `<p>A later start at ${time(p.verified_alternative)} ET passed an independent schedule check. This is a slack test. The frozen start still applies.</p>` : ""}
      ${details}</div>`,
      esc(row.aircraft) + " · Eastern time · Synthetic evidence",
    );
  }
  function people() {
    const c = (org() || data).crew;
    function targets(label, r, desc) {
      return `<div class="evPanel evPad"><h2>${label}</h2><p>${desc}</p><div class="evTarget">${r.satisfied} <em>/ ${r.opportunities} targets met</em></div>
        <div class="evRail"><i style="width:${r.opportunities ? (r.satisfied * 100) / r.opportunities : 0}%"></i></div>
        <p>${r.before} met before preference matching · ${r.changed} assignments changed</p></div>`;
    }
    function exceptions(name, reasons) {
      return `<section class="evPanel evPad"><h2>${name} · ${fmt(all(reasons))}</h2>${Object.keys(reasons).length ? facts(Object.entries(reasons)) : "<p>None at this cutoff</p>"}</section>`;
    }
    return `<div class="evPortal"><span>${ico("shield", 18)} Find work where an additional certification could provide a backup.</span>${button("Certification &amp; training →", "training", "plain")}</div><div class="evColumns">
       ${targets("Critical work", c.critical, "Prefer higher approved experience below " + data.training_minutes + " minutes of usable slack.")}
       ${targets("Development", c.development, "Prefer lower approved experience with at least " + data.training_minutes + " verified minutes.")}
       ${exceptions("Unmet targets", c.unmet)}${exceptions("Skipped seats", c.skipped)}
      </div><section class="evPanel evPad"><h2>How to read these numbers</h2>
      <p>Each target uses assessed peers in the same qualified role. Crew eligibility, experienced leads, mentoring, transfer time and commitments remain binding. Historical touches alone cannot establish proficiency.</p>
      <p>A verified development opportunity needs a later slot that keeps the entire schedule feasible and preserves all modeled finishes. Other bookings stay fixed. Missing slack never qualifies for training.</p>
      <p>The figures measure assignment preferences. They do not rate individual employees.</p></section>`;
  }
  function evidence() {
    const d = data,
      prior = d.previous;
    const tableRows = d.comparison.map(
      (r) =>
        `<tr><td><strong>${methods[r.method]}</strong>${r.method === d.method ? " · selected" : ""}</td><td>${fmt(r.subtotal)}</td><td>${r.priced} / ${d.eligible}</td><td>${r.board_s.toFixed(2)} s</td><td>${r.forecast_s.toFixed(2)} s</td></tr>`,
    );
    return `<section class="evPanel">
      <div class="evSection"><div><h2>Matched methods</h2><div class="evActions">
      <a class="plain stCompare" href="${esc(studyTarget())}">${ico("bars", 16)} Compare across shifts ${ico("arrow", 15)}</a>
      <a class="plain" href="${new URL(".", location.href).pathname}analytics?cut=${scene}&amp;timeline=${namespace()}">Run times by shift ${ico("arrow", 15)}</a></div><p>All times start at the earlier of first pull and cutoff. Each method delivered a complete desktop and phone board.</p></div></div>
      ${table(["Method", partial() ? "Subtotal only" : "Fleet penalty", "Priced", "Board", "Forecast"], tableRows)}
      <div class="evHint">${d.ordinary ? (d.fallback ? "Ordinary cycle including full fallback." : "Ordinary cycle.") : scene === "initial" ? "Initial build measured separately." : "Exceptional recovery measured separately."}
       The slowest ordinary ${methods[d.method].toLowerCase()} board across the method study took ${d.max_ordinary_s.toFixed(2)} s against a 900 s limit. Local synthetic timing only.</div>
    </section>
    <div class="evColumns">
      <section class="evPanel evPad"><h2>Cost and coverage</h2>${facts([
        [partial() ? "Common subtotal" : "Modeled total", fmt(d.subtotal)],
        [
          partial() ? "Bound on covered aircraft" : "Fleet lower bound",
          fmt(d.covered_bound),
        ],
        [
          "Gap upper limit",
          d.covered_bound
            ? (
                Math.ceil(
                  (10000 * (d.subtotal - d.covered_bound)) / d.covered_bound,
                ) / 100
              ).toFixed(2) + "%"
            : "Unknown",
        ],
        ...(d.quality
          ? [
              [
                "Further improvement at most",
                fmt(d.quality.remaining) + " units",
              ],
              ...(d.quality.captured_bp != null
                ? [
                    [
                      "Improvement captured at least",
                      (d.quality.captured_bp / 100).toFixed(2) + "%",
                    ],
                  ]
                : []),
            ]
          : []),
        ["Priced / eligible", d.priced + " / " + d.eligible],
        ["Scope gate", "Physical site date"],
        ["Status", d.label],
      ])}<p>${d.quality ? "The offline check uses integer prices and a second calculation of the best possible release order under relaxed constraints." : "The bound is a cost floor obtained by relaxing shared resource limits."} Only the same priced aircraft enter this comparison. The gap can be smaller, including zero.</p></section>
      <section class="evPanel evPad"><h2>Shift constraints</h2>${facts([
        ["Protected SOIs", d.protected],
        ["Special certificate holders", d.specialists],
        ["Inspectors", d.inspectors],
        [
          "ETRAC",
          ahead()
            ? d.availability.parts.filter((p) => p.restricted).length +
              " open impacts"
            : d.part
              ? [d.part, d.part_state].filter(Boolean).join(" · ")
              : "No impact reported",
        ],
        ["Inspection estimates", d.conditional],
        ...(ahead()
          ? [["Conditional SOIs", d.availability.conditional_sois]]
          : []),
        ...Object.entries(d.blocked),
      ])}${partDetail()}<p>Estimated inspection findings stay off the board.</p></section>
      <section class="evPanel evPad"><h2>Previous frozen shift</h2>${
        prior
          ? facts([
              ["Previous plan", prior.plan_id.slice(0, 12)],
              ["Committed SOIs", prior.planned],
              ["Completed", prior.earned],
              ["Still open", prior.still_open],
              ["Unresolved", prior.unresolved],
              [
                "Closure score",
                prior.score == null ? "Withheld" : prior.score + " / 100",
              ],
            ])
          : "<p>No earlier snapshot.</p>"
      }
        <p>Synthetic completions are fixed across all methods. This demonstrates how the previous shift closes and cannot predict team performance.</p></section>
      <section class="evPanel evPad"><h2>New shift vs previous forecast</h2>
       ${
         d.churn
           ? facts([
               ["Unchanged", d.churn.kept],
               ["Changed time or crew", d.churn.changed],
               ["Removed", d.churn.removed],
               ["Added", d.churn.added],
             ])
           : "<p>No earlier forecast.</p>"
       }
       <p>Only a frozen plan commits work. Changes to a projection do not earn performance credit.</p></section>
    </div>
    <details class="evPanel evPad"><summary>Timing by stage</summary>
    <p>First verified economic incumbent at ${d.first_incumbent_s.toFixed(2)} s. Readiness includes the rest of search, crew checks and the full display.</p>
    ${table(
      ["Stage", "Duration", "Cumulative"],
      d.stages.map(
        (s) =>
          `<tr><td>${esc(s.name)}</td><td>${s.seconds.toFixed(2)} s</td><td>${s.elapsed.toFixed(2)} s</td></tr>`,
      ),
    )}
    </details>
    <details class="evPanel evPad"><summary>Source revisions and exports</summary>
      ${facts([
        ["Inputs", d.revision],
        ["Synthetic terms", d.terms_revision],
        ["Frozen plan", d.plan_id],
        ["Forecast", d.forecast_revision],
      ])}
      <div class="evActions">
       ${[
         ["", "Decision"],
         ...(ahead() ? [["/parts", "Part dates"]] : []),
         ["/dispatch", "Frozen shift"],
         ["/forecast", "Work list"],
       ]
         .map(
           ([path, title]) =>
             `<a class="btn" href="./api/v1/${namespace()}${path}?scene=${scene}" target="_blank" rel="noopener">${title} JSON</a>`,
         )
         .join("")}
      </div></details>`;
  }
  function help() {
    openPanel(
      "Fleet guide",
      `${shiftStart.guide(view, ahead(), view === "command" ? command.chapter() : "")}<h3>More help</h3><div class="evDetail rsTopics">
      ${ahead() ? "<details><summary>How do part dates work?</summary><p>ETRAC supplies a part, line, SOI and estimated arrival date (ECD). Open Parts &amp; holds for the original, the date used in scheduling and the booked SOI start. The planner uses at most three calendar weeks from the physical cutoff. An overdue ECD without an arrival stays flagged. The forecast uses the next available slot provisionally.</p><p>Actual arrival clears a part restriction. Hold releases need their own evidence. A conditional booking cannot be dispatched. Intrashift updates cannot rewrite a frozen list.</p></details>" : ""}
      <details><summary>Read one cutoff at a time</summary><p>The Eastern experiment has seven consecutive shifts. Overnight starts at 22:00 and earns next-day reporting credit. Planning uses the local date at the instant work is frozen.</p></details>
      <details><summary>Follow the fleet total</summary><p>Compare lower and higher penalties together. Select an aircraft to see both finishes, its 744 history and its penalty tiers. An unknown total remains unknown even when the priced subtotal falls.</p></details>
      <details><summary>Compare two plans</summary><p>On Aircraft, change Compare with to see which releases moved and how their penalties changed. The board and selected cost stay fixed. Capacity search tests orders for the shared workforce. Closeout search tests nearby slots and qualified crew around aircraft release times. Both methods verify the full schedule before accepting a change.</p></details>
      <details><summary>Check delay exposure</summary><p>Choose 8h delay exposure under Aircraft to price a slip in one release or handoff. Each row is a separate scenario. To review current work, open an aircraft and choose Limited slack. Use the Work list to check Protected and Unknown slack separately.</p></details>
      <details><summary>Find an assignment</summary><p>Open the verified lead board to see the frozen SOIs, appointments, assigned crews and protections. In the work list, future bookings are provisional. Use the slash key to search.</p></details>
      <details><summary>Choose an organization</summary><p>Task teams own work at the opening cutoff. Each synthetic shift shares one superintendent position across both MBUs. Select an MBU, position or team to narrow aircraft, SOIs, crew and part impacts. Related work may belong to another team. The board and total penalty always cover the full fleet. The Results view uses the roster at the time each shift opened.</p></details>
      <details><summary>Check customer inspections</summary><p>Open Quality to see reserve replacement, real findings and the write-up gate on each line. Open the separate customer lookahead for appointment windows only. A forecast alone does not confirm a visit.</p></details>
      <details><summary>Plan training</summary><p>Open Training to check which work packages have no qualified backup. Review the scope, isolated cost of an eight-hour delay and candidate BEMSIDs. Confirm eligibility, credentials, assessment and release time before acting. The review cannot change the schedule.</p></details>
      <details><summary>Follow a shift</summary><p>Open Tracker to review the frozen list by team, BEMSID or SOI. Choose an observation time to see only reports available then. At Close, compare the same commitments to the next snapshot. Standard confirmations arrive together in this fixture.</p></details>
      <details><summary>Log a reason</summary><p>Choose Team reasons. Select the opening shift, check team reports, and log what happened against the frozen SOI. Missing links go to Manufacturing engineering and Industrial engineering. Part shortages and searches go to Fulfillment. All three remain in the performance target. A partial release is evidence for review only. The scheduler keeps the full job prerequisite.</p></details>
      <details><summary>Clear a review queue</summary><p>Use Go to open shift for work in progress or See last close for the most recent completed shift. Select Need a reason to find gaps. Choose a desk and Waiting for action to see its oldest open requests first. Export filtered queue includes every matching page. Pending reports include unacknowledged predecessor work.</p></details>
      <details><summary>Read closed results</summary><p>Results compares each earlier frozen list against its next available snapshot. Group shifts by credited day, position, team or MBU. A partial period has no final score. Choose a shift to inspect the original tracker or board. These sparse synthetic postings cannot measure actual team productivity.</p></details>
      <details><summary>Trace a dependency</summary><p>Choose an SOI in Work list or Tracker. Each linked predecessor or successor shows the relation, required crew, tool and parts at the planning cutoff.</p></details>
      <details><summary>Check the evidence</summary><p>Review the matched methods, projection changes, crew opportunities and timing under Evidence. The other role views use a separate UTC exercise.</p></details>
    </div>`,
    );
  }
  function ask() {
    openPanel(
      "Ask FOCUS",
      `<p class="muted">${cuts[scene]} · ${time(data.cutoff)} ET · Synthetic fleet · Answers cover all teams</p>
      <div id="conversation"></div>
      <div class="suggestions">${shiftStart
        .prompts(
          [
            ...(ahead()
              ? [
                  "Interventions at minute " +
                    (view === "command"
                      ? command.observation()
                      : follow.reviewMinute()),
                  "Job impact",
                  "Forecast risk",
                  "Which ECD was capped?",
                  "Which jobs depend on the valve?",
                  "Part updates",
                ]
              : []),
            "Run times for this shift",
            "Why this method?",
            "Compare fleet costs",
            "Missing coverage",
            "Crew preferences",
            "Training priorities",
            "Customer inspections",
            "Valid excuses",
            "Delay exposure",
            "Which part?",
            "Tracker at minute 360",
            "Shift close",
            "Closed results",
            "How much better?",
          ],
          ahead(),
        )
        .map((s) => act(s, "query:" + s, "btn"))
        .join("")}</div>
      <form id="ask"><div class="row"><input name="question" placeholder="How did A02 change?" required aria-label="Ask about work" maxlength="500"><button class="btn primary" aria-label="Send question">${ico("send")}</button></div><p class="error" role="alert"></p></form>`,
    );
    conversation();
    $("#ask input").focus();
  }
  function links(response) {
    const cut = response.context.split(":")[1];
    if (page !== response.source || scene !== cut)
      return `<a href="./?cut=${encodeURIComponent(cut)}#${response.source === "outlook" ? "outlook" : "economics"}" class="plain">Open measured cutoff ${ico("arrow", 15)}</a>`;
    if (response.study_revision)
      return `<a href="${esc(studyTarget())}" class="plain">Open scheduling study ${ico("arrow", 15)}</a>`;
    const decision = new URLSearchParams({
      cut: scene,
      view: "command",
      panel: response.decision_panel || "overview",
    });
    if (response.observation_minute != null)
      decision.set(
        "at",
        response.observation_minute === 480
          ? "close"
          : String(response.observation_minute),
      );
    const section =
      response.section === "command"
        ? `<a class="btn" href="./?${esc(decision.toString())}#outlook">Open command center ${ico("arrow", 15)}</a>`
        : response.section === "training"
          ? button("Review training", "training", "btn")
          : response.section === "inspections"
            ? button("Open Quality", "inspections", "btn")
            : response.section === "blockers"
              ? button("Open team reason log", "blockers", "btn")
              : "";
    const jobs = (response.jobs || [])
      .map((k) => follow.link({ job: k }))
      .join("");
    return `<div class="suggestions">${section}${response.links.map((k) => button(esc(k), "inspect-" + k)).join("")}${jobs}</div>`;
  }
  function focusTab() {
    if (view === "command") {
      window.scrollTo(0, 0);
      $("#cmdNav [aria-pressed=true]")?.focus({ preventScroll: true });
      return;
    }
    const nav = $(".evViews");
    if (ahead() && innerWidth <= 700) {
      window.scrollTo(0, 0);
      const selected = $(".evViews [aria-pressed=true]");
      (selected?.offsetWidth
        ? selected
        : $('#dock [aria-pressed="true"]')
      )?.focus({ preventScroll: true });
      return;
    }
    if (
      nav &&
      (nav.getBoundingClientRect().top > innerHeight * 0.48 ||
        nav.getBoundingClientRect().top < 65)
    )
      nav.scrollIntoView({ block: "start" });
    $(".evViews [aria-pressed=true]")?.focus({ preventScroll: true });
  }
  function reset() {
    queryText = "";
    air = "";
    state = "";
    start = 0;
    planeFilter = "";
  }
  function action(key, search = "") {
    if (key === "studyHelp") return study.help();
    if (key === "help") return help();
    if (key === "reload") return load();
    if (!data || scene !== data.scene) return;
    if (key === "ask") return ask();
    if (ahead() && (key === "command" || key.startsWith("cmd-"))) {
      if (drawer.open) drawer.close();
      const at = view === "tracker" ? follow.reviewMinute() : undefined;
      view = "command";
      command.select(key === "command" ? "overview" : key.slice(4), at);
      body(false);
      focusTab();
      return;
    }
    if (key === "command" && !ahead()) return;
    if (view === "command" && key === "tracker")
      follow.setMinute(command.observation());
    if (key === "start") {
      view = "planes";
      body(false);
      window.scrollTo(0, 0);
      $("#roleTitle")?.focus({ preventScroll: true });
      return;
    }
    const shortcuts = {
      "review-queue": "tracker",
      "latest-results": "results",
      "team-queue": "blockers",
      "coverage-gaps": "training",
      "open-findings": "inspections",
    };
    if (Object.hasOwn(shortcuts, key)) {
      view = shortcuts[key];
      body(false, key);
      focusTab();
      return;
    }
    if (key === "exposure") {
      view = "planes";
      planeFilter = "exposure";
      body(false);
      $("#evBody").scrollIntoView({ block: "start" });
      $("#evAircraftFilter")?.focus({ preventScroll: true });
      return;
    }
    if (key === "all-org") {
      rememberOrganization("fgi:");
      body(false);
      return;
    }
    if (key === "retry-org") return body(false);
    if (key === "show-jobs") return jumpToWork();
    if (key === "timing")
      return location.assign(
        "./analytics?cut=" + scene + "&timeline=" + namespace(),
      );
    if (view === "command" && key.startsWith("joblog-")) {
      reviews.focus(scene, scene, decodeURIComponent(key.slice(7)), "team");
      view = "blockers";
      body(false);
      focusTab();
      return;
    }
    const closedJob =
      view === "command" && /^(miss|unresolved)-(.+)$/.exec(key);
    if (key === "close-reasons" || key === "close-results" || closedJob) {
      const control = $("#evCut");
      if (control.selectedIndex + 1 < control.options.length) {
        view = key === "close-results" ? "results" : "blockers";
        control.selectedIndex++;
        if (closedJob)
          reviews.focus(
            scene,
            control.value,
            decodeURIComponent(closedJob[2]),
            closedJob[1],
          );
        control.dispatchEvent(new Event("change", { bubbles: true }));
      }
      return;
    }
    if (
      key.startsWith("report-") ||
      key.startsWith("cases-") ||
      key.startsWith("gaps-")
    ) {
      if (drawer.open) drawer.close();
      if (key.startsWith("report-")) {
        const job = decodeURIComponent(key.slice(7));
        reviews.pick(
          scene,
          job,
          false,
          view === "command" ? command.suggestion(job) : undefined,
        );
      } else if (key.startsWith("gaps-")) reviews.pick(key.slice(5), "", true);
      else reviews.pick(key.slice(6) || undefined);
      view = "blockers";
      body(false);
      focusTab();
      return;
    }
    if (key.startsWith("crew-"))
      return crewDetail(decodeURIComponent(key.slice(5)));
    if (ahead() && key.startsWith("linked-"))
      return outlook.linked(decodeURIComponent(key.slice(7)), follow);
    if (key.startsWith("trace-"))
      return follow.open(decodeURIComponent(key.slice(6)));
    if (key.startsWith("inspect-")) return inspect(key.slice(8));
    if (key === "previous" || key === "next") {
      start += key === "previous" ? -50 : 50;
      $("#fleetFilter").scrollIntoView({ block: "start" });
      return list();
    }
    if (Object.hasOwn(views, key)) {
      if (drawer.open) drawer.close();
      view = key;
    } else if (key === "gaps") {
      view = "planes";
      planeFilter = partial() ? "unknown" : "";
    } else {
      view = "work";
      reset();
      if (key.startsWith("jobs-")) {
        air = key.slice(5);
        drawer.close();
      }
      if (key.startsWith("tight-")) {
        air = key.slice(6);
        state = "critical";
        drawer.close();
      }
      if (key === "pending" || key.startsWith("pending-")) {
        state = "Conditional";
        if (key !== "pending") air = key.slice(8);
      }
      if (key === "committed") {
        state = "Committed";
        queryText = search.trim();
      }
      if (Object.hasOwn(focuses, key)) state = key;
      if (key === "blocked") state = "Blocked";
      if (key === "impact" && data.impact?.active) {
        state = "Blocked";
        air = data.impact.aircraft;
        queryText = data.impact.soi;
        drawer.close();
      }
    }
    body(false);
    focusTab();
  }
  function find() {
    if (study.active()) return $("#studyCohort")?.focus();
    if (!data || scene !== data.scene || drawer.open) return;
    reset();
    view = "work";
    body(false);
    $("#fleetFilter input")?.focus();
  }
  document.addEventListener("change", (e) => {
    if (e.target.id === "evScope") {
      rememberOrganization(e.target.value);
      body(false);
      $("#evScope")?.focus({ preventScroll: true });
    }
    if (e.target.id === "evCut") {
      scene = e.target.value;
      reference = "baseline";
      reset();
      if (
        !["results", "blockers", "training", "inspections"].includes(view) &&
        !(ahead() && ["parts", "command"].includes(view))
      )
        view = "planes";
      chat = [];
      context = "";
      data = null;
      const url = new URL(location.href);
      url.searchParams.set("cut", scene);
      if (view === "command") {
        url.searchParams.delete("tail");
        url.searchParams.delete("trial");
        url.searchParams.delete("from");
        if (scene === "recovery" && url.searchParams.get("at") === "close")
          url.searchParams.delete("at");
      }
      history.replaceState(null, "", url);
      render();
    }
    if (e.target.id === "evReference") {
      reference = e.target.value;
      paint();
      $("#evReference").focus({ preventScroll: true });
    }
    if (e.target.id === "evAircraftFilter") {
      planeFilter = e.target.value;
      body(false);
      $("#evAircraftFilter").focus({ preventScroll: true });
    }
    if (e.target.matches("#fleetFilter select"))
      filter(Object.fromEntries(new FormData(e.target.form)), false);
  });
  return {
    page: pageHtml,
    refreshStart,
    startTarget: () => fleetTarget("planes", "outlook"),
    top,
    action,
    filter,
    links,
    find,
    context: () => namespace() + ":" + scene,
    question: (text) =>
      ahead() &&
      view === "command" &&
      /\b(interventions?|who needs help|intervene|command cent(?:er|re))\b/i.test(
        text,
      ) &&
      !/\b(minute|close|cutoff|scene|outlook|plan|replay)\b/i.test(text) &&
      text.length < 480
        ? text + " at minute " + command.observation()
        : text,
  };
})();
