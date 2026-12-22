"use strict";

// One operating view on the ECD timeline. Requests carry the planning cutoff
// explicitly. The observation time never edits a booking or an earned minute.
function fleetCommand({
  current,
  button,
  time,
  opts,
  sign,
  selection,
  follow,
  cuts,
}) {
  const labels = {
    overview: "Overview",
    interventions: "Interventions",
    impact: "Job impact",
    risk: "Forecast risk",
  };
  const tiers = {
    act: "Act now",
    watch: "At risk",
    check: "Verify status",
    handoff: "Handoff",
    monitor: "Monitor",
    done: "Confirmed",
  };
  const kinds = {
    supplier: "Original ECD",
    part: "Part late",
    expedite: "Earlier ECD",
    handoff: "Handoff",
    quality: "Inspection",
    assembly: "Assembly",
    job: "Last SOI",
  };
  const moments = [0, 120, 240, 360, 465, 479];
  const localDay = new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "America/New_York",
  });
  const clock = new Intl.DateTimeFormat("en-US", {
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
    timeZone: "America/New_York",
  });
  const day = (x) => (x ? localDay.format(new Date(x)) : "Unknown");
  const hour = (x) => (x ? clock.format(new Date(x)) : "—");
  const percent = (x) => (x == null ? "Unknown" : fmt(x) + "%");
  const duration = (x) => {
    const n = Math.abs(x),
      d = Math.floor(n / 1440),
      h = Math.floor((n % 1440) / 60),
      m = n % 60;
    return [d ? d + "d" : "", h ? h + "h" : "", m || !n ? m + "m" : ""]
      .filter(Boolean)
      .join(" ");
  };
  const go = (
    text,
    panel,
    { filter = "", tail = "", test = "", classes = "plain", icon = "" } = {},
  ) =>
    `<button type="button" class="${classes}" data-cmd-panel="${esc(panel)}" data-filter="${esc(filter)}" data-tail="${esc(tail)}" data-trial="${esc(test)}">${icon ? ico(icon, 16) : ""}${text}</button>`;
  const tag = (tier, n = "") =>
    `<span class="cmTag cm-${tier}">${esc(tiers[tier])}${n === "" ? "" : " · " + fmt(n)}</span>`;
  const trace = (k, label) =>
    button(esc(label || k), "trace-" + encodeURIComponent(k), "plain cmSOI");
  const inspect = (a) =>
    button(esc(a), "inspect-" + a, "plain cmPlane", "plane");
  const empty = (s) => `<p class="cmEmpty">${esc(s)}</p>`;
  const title = (label, more = "") =>
    `<div class="cmTitle"><h2>${label}</h2>${more}</div>`;
  const materialDate = (d) => (d && d.length === 10 ? date(d) : time(d));
  const picked = () => selection.unit().split(":");
  const suggestions = new Map();
  let panel = "overview",
    at = 360,
    filter = "",
    tail = "",
    q = "",
    offset = 0,
    last = "",
    test = "",
    serial = 0,
    pending = false;
  function select(key, minute) {
    if (!Object.hasOwn(labels, key)) return;
    panel = key;
    at = minute ?? (last === current().plan_id ? at : 360);
    filter = tail = q = test = "";
    offset = 0;
    pending = true;
  }
  function bookmark() {
    const url = new URL(location.href);
    for (const [k, v] of Object.entries({
      panel: panel === "overview" ? "" : panel,
      at: at === 480 ? "close" : at === 360 ? "" : String(at),
      tier: filter,
      tail,
      trial: test,
    })) {
      if (v) url.searchParams.set(k, v);
      else url.searchParams.delete(k);
    }
    // Free text and the session review log are never placed in navigation URLs.
    history.replaceState(null, "", url);
  }
  function page() {
    const d = current(),
      args = new URLSearchParams(location.search);
    if (!pending) {
      const p = args.get("panel");
      panel = Object.hasOwn(labels, p) ? p : "overview";
      const value = args.get("at");
      at =
        value === "close"
          ? 480
          : (moments.find((n) => String(n) === value) ?? 360);
      const f = args.get("tier");
      filter = Object.hasOwn(
        panel === "interventions" ? tiers : panel === "impact" ? kinds : {},
        f,
      )
        ? f
        : "";
      const a = args.get("tail") || "";
      tail =
        panel !== "overview" &&
        d.aircraft.some((r) => r.aircraft === a && r.status === "in_scope")
          ? a
          : "";
      test =
        /^[\w-]{1,80}$/.test(args.get("trial") || "") &&
        ["impact", "interventions"].includes(panel)
          ? args.get("trial")
          : "";
      q = test;
      offset = 0;
    }
    if (last && last !== d.plan_id && d.scene === "recovery" && at === 480)
      at = 360;
    last = d.plan_id;
    pending = false;
    bookmark();
    queueMicrotask(() => refresh());
    return `<div id="cmdCenter" class="cm">${controls(d)}<div id="cmdBody" tabindex="-1" aria-live="polite"></div></div>`;
  }
  function controls(d) {
    const groups = fleetScopeOptions(d.reporting.units);
    const when = Object.fromEntries(
      [...moments, ...(d.scene !== "recovery" ? [480] : [])].map((n) => [
        n,
        time(Date.parse(d.cutoff) + n * 60000) +
          (n === 0 ? " · Open" : n === 480 ? " · Close" : ""),
      ]),
    );
    return `<div class="cmControls" id="cmdControls">
     <nav aria-label="Command views" id="cmdNav">${Object.entries(labels)
       .map(
         ([k, v]) =>
           `<button data-cmd-panel="${k}" type="button" aria-label="${v}" aria-pressed="${k === panel}"><span class="cmWide">${v}</span><span class="cmSmall">${{ overview: "Overview", interventions: "Actions", impact: "Impact", risk: "Risk" }[k]}</span></button>`,
       )
       .join("")}</nav>
     <div class="cmSelects"><label>Organization<select id="evScope" aria-label="Opening organization">${Object.hasOwn(groups, selection.unit()) ? "" : "<option selected disabled>Outside this shift</option>"}${opts(groups, selection.unit())}</select></label>
     <label>Observation · ET<select id="cmdAt">${d.scene === "recovery" && at === 480 ? "<option selected disabled>No close</option>" : ""}${opts(when, String(at))}</select></label></div></div>`;
  }
  function valid(root, version, opening) {
    return (
      root.isConnected &&
      version === serial &&
      current() === opening &&
      $("#ev")?.dataset.view === "command"
    );
  }
  async function refresh(target = "") {
    const root = $("#cmdCenter"),
      slot = $("#cmdBody"),
      d = current(),
      v = ++serial;
    if (!root || !slot || !d) return;
    suggestions.clear();
    const [level, unit] = picked();
    if (
      !Object.hasOwn(fleetScopeOptions(d.reporting.units), selection.unit())
    ) {
      slot.innerHTML = empty(
        "This position is outside the opening roster. Choose an organization available at this cutoff.",
      );
      return;
    }
    slot.setAttribute("aria-busy", "true");
    slot.innerHTML =
      '<p class="cmLoading" role="status">Checking observations and forecast evidence…</p>';
    const query = new URLSearchParams({
      scene: d.scene,
      panel,
      elapsed: at,
      level,
      unit,
      filter,
      aircraft: tail,
      offset,
      q,
    });
    for (const key of ["filter", "aircraft", "q", "unit"])
      if (!query.get(key)) query.delete(key);
    try {
      const payload = await api("outlook/decisions?" + query);
      if (!valid(root, v, d)) return;
      if (
        !follow.matches(payload, d) ||
        !payload.synthetic ||
        payload.contract !== "fgi-decisions-v1" ||
        payload.authority !== "read-only" ||
        payload.economic_scope !== "fleet" ||
        payload.panel !== panel ||
        payload.elapsed !== at ||
        payload.level !== level ||
        payload.unit !== unit ||
        payload.filter !== filter ||
        payload.q !== q ||
        payload.aircraft !== tail ||
        payload.closed !== (at === 480) ||
        (payload.page && payload.page.offset !== offset) ||
        payload.fleet.history.at(-1)?.total !== d.penalty ||
        (payload.study.available && !payload.study.revision)
      )
        throw Error(
          "Plan, scope or forecast evidence changed. Reopen the current cutoff.",
        );
      if (panel === "interventions") {
        for (const row of payload.page.items)
          suggestions.set(row.job, row.report_cause);
      }
      slot.innerHTML = screen(payload);
      if (target === "list") {
        $("#cmdList")?.scrollIntoView({ block: "start" });
        $("#cmdList")?.focus({ preventScroll: true });
      } else if (target === "top") {
        root.scrollIntoView({ block: "start" });
        $("#cmdNav [aria-pressed=true]")?.focus({ preventScroll: true });
      } else if (target) $("#" + target)?.focus({ preventScroll: true });
    } catch (error) {
      if (valid(root, v, d))
        slot.innerHTML = `<div role="alert" class="cmNote cmWarn">${esc(error.message)} <button id="cmdRetry" class="btn">Retry</button> ${go("Reset view", "overview")}</div>`;
    } finally {
      if (valid(root, v, d)) slot.removeAttribute("aria-busy");
    }
  }
  function screen(d) {
    const open = d.fleet.history.at(-1),
      scoped = d.level !== "fgi",
      s = d.selection;
    const label = scoped
      ? fleetScopeOptions(d.units)[selection.unit()]
      : "All FGI";
    const gaps = open.unknown.length
      ? `<div class="cmNote cmWarn">${ico("alert", 17)}<span><b>Fleet total unavailable.</b> ${fmt(open.priced)} of ${fmt(open.aircraft)} priced. Check ${esc(open.unknown.join(", "))}. Known subtotal ${fmt(open.subtotal)} units. Fleet changes and cost percentiles are withheld.</span></div>`
      : "";
    const load = d.study.available
      ? ""
      : `<div class="cmNote cmWarn" role="alert">${ico("alert")}${esc(d.study.issue)} Job impacts and risk estimates are withheld.</div>`;
    const history = d.closed
      ? "Closed with the next snapshot"
      : "Provisional through " + time(d.asof) + " ET";
    return `<div class="cmMeta"><span>${ico("lock", 14)} <b>${fmt(s.commitments)} frozen SOIs</b><span class="cmWide">· ${esc(label)} · ${history}</span><span class="cmSmall">· ${d.closed ? "Closed" : "Provisional"}</span></span>
          <span>${scoped ? "Fleet costs" : "Synthetic"} ${info("The opening locks assignments and prices. The observation selector changes only what was known during the shift. All times are Eastern. Costs are synthetic units for the entire eligible fleet.")}</span></div>
          ${load}${gaps}${{ overview, interventions, impact, risk }[d.panel](d)}
          <div class="cmBottom"><span>${ico("database", 15)} Opening ${time(d.cutoff)} ET · ${fmt(d.runtime.open)} SOIs · ${d.runtime.fallback ? "Verified fallback" : d.runtime.ordinary ? "Ordinary run" : "Separate build"}</span>
          ${button(`Board ${d.runtime.board_s.toFixed(1)}s · Forecast ${d.runtime.forecast_s.toFixed(1)}s`, "timing", "plain", "clock")}
          <details><summary>Source details</summary><dl>${[
            ["Opening plan", d.plan_id],
            ["Input revision", d.revision],
            ["Forecast", d.forecast_revision],
            ["Part assumptions", d.availability_revision],
            ["Study", d.study.revision || "Unavailable"],
          ]
            .map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`)
            .join("")}</dl>
          <p>${fmt(d.runtime.display_rows)} board rows checked. Archived planning times exclude this separate offline study. ${d.runtime.ordinary ? (d.runtime.passed ? "The ordinary board passed the 15-minute test." : "The ordinary board missed the 15-minute test.") : "This run is outside the ordinary time gate."}</p></details></div>`;
  }
  function scoreTrend(history) {
    if (!history.length) return "";
    return `<div class="cmClosed">${history
      .map(
        (
          h,
          i,
        ) => `<div class="cmBarPoint ${i === history.length - 1 ? "latest" : ""}" title="${time(h.cutoff)} ET · ${esc(cuts[h.scene])}"><span>${date(h.credit_date)} · S${h.shift_number}</span>
     <div class="cmMeter"><i style="width:${h.score ?? 0}%"></i></div><b>${h.score?.toFixed(1) ?? "—"}</b></div>`,
      )
      .join("")}</div>`;
  }
  function overview(d) {
    const h = d.fleet.history.at(-1),
      closed = d.scores.at(-1),
      s = d.selection,
      n = s.counts;
    const fleet = d.risk?.fleet,
      priority = n.act + n.watch;
    const action = d.closed ? `${fmt(n.handoff)}` : fmt(priority);
    const note = d.closed
      ? "Open at close"
      : `${fmt(n.act)} act now · ${fmt(n.watch)} at risk`;
    const currentPrice = h.total == null ? "Unknown" : fmt(h.total);
    const delta = d.fleet.difference;
    const compare = d.fleet.previous
      ? delta != null
        ? sign(delta) + " units since last cut"
        : d.fleet.added.length || d.fleet.exited.length
          ? `${d.fleet.added.length} entered · ${d.fleet.exited.length} exited`
          : "Coverage changed"
      : "First snapshot";
    return `<section class="cmKpis" aria-label="Shift and aircraft overview">
      ${go(`<span>${ico("flag", 16)} ${d.closed ? "Handoff" : "Intervene"}</span><strong>${action}<small> / ${fmt(s.commitments)}</small></strong><span>${note}</span>`, "interventions", { filter: d.closed ? "handoff" : "", classes: "cmKpi cmPrimary" })}
      <button class="cmKpi" data-action="econ:${d.closed ? "close-results" : "results"}"><span>${ico("bars", 16)} ${d.closed ? "Closed" : "Last closed"} score</span>
        <strong>${closed?.score?.toFixed(1) ?? "—"}<small> / 100</small></strong>
        <span>${closed ? date(closed.credit_date) + " · Shift " + closed.shift_number + " · Original" : "No closed shift in scope"}</span></button>
      ${go(`<span>${ico("plane", 16)} Fleet penalty</span><strong>${currentPrice}</strong><span>${esc(compare)}</span>`, "impact", { classes: "cmKpi" })}
      ${go(`<span>${ico("trend", 16)} P90 fleet cost</span><strong>${fmt(fleet?.cost.p90)}</strong><span>Synthetic scenarios · units</span>`, "risk", { classes: "cmKpi" })}
    </section>
    <div class="cmGrid">
     <section class="cmCard cmAction">${title(d.closed ? "Handoff at close" : "Who needs help?", go("All interventions " + ico("arrow", 15), "interventions"))}
       <p class="cmSub">${d.closed ? "Each remaining SOI needs a reason check." : `Support requests and overrun reports · ${fmt(n.check)} separate status checks`}</p>
       ${
         d.priority.length
           ? d.priority
               .slice(0, 4)
               .map((r) => shortAction(r))
               .join("")
           : empty(
               d.closed
                 ? "No open handoffs in scope."
                 : "No current support request or projected overrun. Continue monitoring.",
             )
       }
       <div class="cmBottomLine">${go(`Verify status · ${fmt(n.check)}`, "interventions", { filter: "check", classes: "btn" })}${button("Shift tracker", "tracker", "plain", "trend")}</div>
     </section>
     <section class="cmCard">${title("Cost of delay", go("Job impact " + ico("arrow", 15), "impact"))}
       <p class="cmSub">Largest tested increases in fleet units. Each case stands alone.</p>
       ${d.biggest.length ? d.biggest.map((r) => `<div class="cmCase">${go(`<span><b>${esc(r.key)}</b><small>${esc(r.label)}</small></span><strong>${sign(r.delta)} ${ico("right", 15)}</strong>`, "impact", { test: r.case, classes: "cmCaseLink" })}</div>`).join("") : empty(h.total == null ? "Price coverage is incomplete." : "No verified increase to rank.")}
       ${
         d.risk
           ? `<div class="cmDivider"></div>${title("Forecast to watch", go("Risk " + ico("arrow", 15), "risk"))}
       ${d.risk.aircraft
         .slice(0, 2)
         .map((r) =>
           go(
             `<b>${esc(r.aircraft)}</b> <span>${percent(r.hold_pct)} hold</span> <strong>${r.p90_slip > 0 ? "+" + duration(r.p90_slip) : "On plan"} · P90</strong>`,
             "risk",
             { tail: r.aircraft, classes: "cmWatch" },
           ),
         )
         .join("")}`
           : ""
       }
     </section>
     <section class="cmCard">${title("Aircraft movement", info("Changes in forecast finish from the prior planning cutoff for aircraft present in both. A movement can reflect new inputs. It does not establish a cost saving."))}
       <p class="cmSub">${d.fleet.previous ? "Since " + esc(cuts[d.fleet.previous]) + " · common aircraft in scope" : "No earlier cutoff in this replay."}</p>
       ${motion("Later", d.later)}${motion("Earlier", d.earlier)}
       ${d.fleet.previous ? `<p class="cmSub">All FGI · Entered ${esc(d.fleet.added.join(", ") || "none")} · Exited ${esc(d.fleet.exited.join(", ") || "none")}</p>` : ""}
     </section>
     <section class="cmCard">${title("Closed shift scores", button("Results", d.closed ? "close-results" : "results", "plain", "bars"))}
        ${
          closed
            ? `<p class="cmSub">Original score · ${fmt(closed.P)} of ${fmt(closed.B)} standard minutes earned in the latest close.</p>
        ${scoreTrend(d.scores)}<p class="cmSub">Approved relief is shown separately in Results.</p>`
            : empty(
                "No closed score for this organization yet. Intrashift observations are provisional.",
              )
        }
     </section>
    </div>
    <details class="cmCard cmGuide"><summary>How to read this view</summary><p>Act on support requests first. Verify missing confirmations separately. For a specific SOI, compare one delay at a time in Job impact. Use Forecast risk to plan a contingency.</p>
    <p>The closed score pools standard minutes on the original shift. Fleet costs use forecast finishes and synthetic penalty rules. P90 is the smallest outcome covering at least 90% of scenario weight.</p>
    ${priceHistory(d)}</details>`;
  }
  function motion(label, rows) {
    const row = (r) =>
      `<div class="cmChange">${inspect(r.aircraft)} <span>${day(r.before)} → ${day(r.after)}</span> <strong class="${label === "Later" ? "cmRed" : "cmGreen"}">${label === "Later" ? "+" : "−"}${duration(r.minutes)}</strong></div>`;
    return `<details class="cmMovement"><summary>${label} · ${fmt(rows.length)} ${rows.length ? `<small>${esc(rows[0].aircraft)} · ${duration(rows[0].minutes)} ${label.toLowerCase()}</small>` : ""}</summary>${rows.length ? rows.map(row).join("") : empty("No matching aircraft.")}</details>`;
  }
  function priceHistory(d) {
    return `<div class="cmHistory">${d.fleet.history.map((h) => `<div><b>${esc(cuts[h.scene])}</b><span>${fmt(h.priced)} / ${fmt(h.aircraft)} priced</span><strong>${fmt(h.total)}</strong></div>`).join("")}</div>`;
  }
  function response(r) {
    if (r.response_minutes == null)
      return r.tier === "done"
        ? "Confirmed"
        : r.tier === "handoff"
          ? "At close"
          : r.remaining < 0
            ? "Past planned end"
            : `Due ${hour(r.end)}`;
    return r.response_minutes < 0
      ? duration(-r.response_minutes) + " past target"
      : r.response_minutes === 0
        ? "Respond now"
        : "Respond in " + duration(r.response_minutes);
  }
  function shortAction(r) {
    return go(
      `<span class="cmFirst">${tag(r.tier)} <b>${esc(r.soi)}</b> · ${esc(r.aircraft)}<small>${esc(r.cause)} · ${esc(r.owner)}</small>
      ${r.delta > 0 ? `<small class="cmExposure">Tested handoff · ${sign(r.delta)} fleet units</small>` : ""}</span>
       <span class="cmWhen">${esc(response(r))} ${ico("right", 14)}</span>`,
      "interventions",
      { test: r.job, classes: "cmRow" },
    );
  }

  function toolbar(d) {
    const action = panel === "interventions";
    const categories = action ? tiers : kinds;
    const total = Object.values(d.buckets).reduce((a, b) => a + b, 0);
    return `<div class="cmTools"><div class="cmFilters">
   <form id="cmdSearch" autocomplete="off"><label for="cmdQuery">${action ? "SOI, owner or BEMSID" : "SOI, line, part or impact"}</label>
     <div><input type="search" maxlength="80" id="cmdQuery" placeholder="${action ? "Find assigned work" : "Find a comparison"}" value="${esc(q)}">
     <button aria-label="Search results" type="submit">${ico("search", 18)}</button></div></form>
   ${planePicker(d)}
   ${filter || tail || q ? go("Clear filters", panel, { classes: "plain", icon: "close" }) : ""}</div>
   <div class="cmFacets" role="group" aria-label="${action ? "Intervention type" : "Scenario type"}">${Object.entries(
     { "": "All", ...categories },
   )
     .filter(([k]) => !k || d.buckets[k] || filter === k)
     .map(
       ([k, v]) =>
         `<button data-cmd-filter="${k}" aria-pressed="${filter === k}">${v} <span>${fmt(k ? d.buckets[k] || 0 : total)}</span></button>`,
     )
     .join("")}</div></div>`;
  }
  function planePicker(d) {
    const options = Object.fromEntries(d.selection.aircraft.map((a) => [a, a]));
    return `<label class="cmAir">Aircraft<select id="cmdPlane">${opts({ "": "All in scope", ...options }, tail)}</select></label>`;
  }
  function listing(d, render) {
    const p = d.page;
    if (!p)
      return empty("No verified study. Job cost comparisons are unavailable.");
    if (!p.count)
      return `<div id="cmdList" tabindex="-1">${empty("No results for these filters.")}${go("View all", panel, { classes: "btn" })}</div>`;
    const range = `${fmt(offset + 1)}–${fmt(offset + p.items.length)} of ${fmt(p.count)}`;
    const pages = `<div class="cmPages"><span>${range}</span>${
      p.count > 20
        ? `<button type="button" class="btn" data-cmd-page="${Math.max(0, offset - 20)}" ${offset === 0 ? "disabled" : ""}>Previous</button>
       <button type="button" class="btn" data-cmd-page="${p.next_offset ?? offset}" ${p.next_offset == null ? "disabled" : ""}>Next</button>`
        : ""
    }</div>`;
    return `<div id="cmdList" tabindex="-1">${pages}${p.items.map((r, i) => render(r, i, d)).join("")}${p.count > 20 ? pages : ""}</div>`;
  }
  function interventions(d) {
    return `<section class="cmCard cmList">${title("Interventions", button("Shift tracker", "tracker", "plain", "trend"))}
       <p class="cmSub">${d.closed ? "The next snapshot closes the shift. Check each open SOI in Team reasons." : `Work the active requests first. A missing posting alone calls for a check. ${info("Act now covers active part restrictions and current support requests. At risk means the reported finish exceeds the planned end. Verify status includes stale reports, missing confirmations and unconfirmed prerequisites.")}`}</p>
       <details class="cmGuide"><summary>Evidence and response targets</summary>
       <p>Synthetic support signals are separate from teammate reports in Team reasons. A response target is the earlier of the planned end and ${fmt(d.policy.response_minutes)} minutes after the report. It is a follow-up reminder. It cannot authorize work or change a score.</p>
       <p>Reports more than ${fmt(d.policy.refresh_minutes)} minutes old require confirmation. A post or a cleared request cannot release a successor. Protected work comes first within each category, followed by response time and downstream checks.</p>
       <div class="cmCauses">${d.selection.causes.map((x) => `<div>${tag(x.tier, x.count)} <span>${esc(x.cause)}</span><small>${esc(x.owner)}</small></div>`).join("")}</div>
       </details>
       ${toolbar(d)}${listing(d, actionRow)}</section>`;
  }
  function actionRow(r, i, d) {
    const e = r.evidence;
    const status = r.tier === "act" || r.tier === "watch";
    const attention = r.tier !== "done" && r.tier !== "monitor";
    const crew = r.bemsids.map((x) => esc(x)).join(" · ");
    return `<article class="cmItem" data-tier="${r.tier}" data-key="${esc(r.job)}">
       <div class="cmLine"><span>${tag(r.tier)} ${trace(r.job, r.soi)} ${inspect(r.aircraft)} ${r.protected ? `<span class="cmProtect">${ico("lock", 14)} Protected</span>` : ""}</span>
       <b class="${status && r.response_minutes < 0 ? "cmRed" : ""}">${esc(response(r))}</b></div>
       <div class="cmActionDetail"><div><h3>${esc(r.cause)}</h3><p>${esc(r.action)}</p></div>
        <div><small>Contact</small><b>${esc(r.owner)}</b><small>${esc(fleetUnitName(r.team))} · ${hour(r.start)}–${hour(r.end)} ET</small></div></div>
       <div class="cmAssignment">${ico("person", 16)} ${crew || "Crew evidence unavailable"} ${r.line ? " · Line " + esc(r.line) : ""} ${r.waiting_jobs.length ? ` · ${fmt(r.waiting_jobs.length)} downstream checks` : ""}</div>
       <details ${test === r.job || (i === 0 && status) ? "open" : ""}><summary>Evidence &amp; follow-up</summary>
       <div class="cmFacts">
       ${facts("Tracker", r.state)}${facts("Due", time(r.end) + " ET")}
       ${facts("Verified slack", r.slack == null ? "Unknown" : duration(r.slack))}
       ${facts("Response target", r.respond_by ? time(r.respond_by) + " ET" : "None")}
       ${e ? facts(e.source, e.label + (e.stale ? " · Stale" : "")) + facts("Observed / logged", hour(e.effective) + " / " + hour(e.recorded) + " ET") : ""}
       ${e?.estimate ? facts("Reported finish estimate", time(e.estimate) + " ET") : ""}
       ${r.confirmed_at ? facts("Completion posted", time(r.confirmed_at) + " ET") : ""}
       </div>
       ${r.waiting_for.length ? `<p>Awaiting full SOI confirmation · ${r.waiting_for.map((k) => trace(k)).join(" ")}</p>` : ""}
       ${r.waiting_jobs.length ? `<p>Linked assignments to check · ${r.waiting_jobs.map((k) => trace(k)).join(" ")}</p>` : ""}
       ${r.etracs.length ? `<p>Active part restrictions · ${r.etracs.map((x) => esc(x)).join(" · ")}</p>` : ""}
       ${r.scenario ? go(`Tested handoff · ${r.delta == null ? "Fleet change unknown" : sign(r.delta) + " fleet units"} ${ico("arrow", 14)}`, "impact", { test: r.scenario, classes: "plain cmExplain" }) : `<p>Job-level cost unavailable for this assignment.</p>`}
       <div class="cmLinks">${button("SOI details", "trace-" + encodeURIComponent(r.job), "btn", "list")}
       ${attention ? button(d.closed ? "Review at next cutoff" : "Log a reason", (d.closed ? (r.tier === "handoff" ? "miss-" : "unresolved-") : "report-") + encodeURIComponent(r.job), "btn", "flag") : ""}
       ${!d.closed ? button("Team reasons for this SOI", "joblog-" + encodeURIComponent(r.job), "plain") : ""}</div></details></article>`;
  }
  function facts(label, value) {
    return `<div><small>${esc(label)}</small><b>${esc(value)}</b></div>`;
  }
  function impact(d) {
    return `<section class="cmCard cmList">${title("Job impact", button("Parts &amp; holds", "parts", "plain", "box"))}
   <p class="cmSub">One change at a time against ${fmt(d.fleet.history.at(-1).total)} fleet units. ${info("Each comparison uses this opening’s eligible fleet and penalty rules. A positive delta is the added cost in the alternative. A negative value is a reduction in that alternative. Effects may overlap.")}</p>
   <div class="cmNote">${ico("network", 18)}<span><b>Read each case separately.</b> These tests can affect the same jobs. Never add the changes together.</span></div>
   <details class="cmGuide"><summary>Which jobs and alternatives were tested?</summary>
    <p>Each test changes a readiness assumption for one forecast SOI. We test the last movable SOI by aircraft and task team, direct handoffs into the following shift, and unresolved dated part impacts. A missing case means no quote.</p>
    <p>The independent checker validates the full forecast, the work that has physical clearance and the original frozen assignments. A later job can move to an open slot or exchange with a ready job. Successors must still satisfy their prerequisites. Earlier ECDs use available space only. Unchanged cost means this repair found no fleet effect.</p>
    <p>A handoff tests a late successor start while keeping the predecessor’s commitment fixed. All results use bounded search and synthetic penalty rules.</p>
    ${priceHistory(d)}</details>
   ${d.page ? toolbar(d) : ""}${listing(d, impactRow)}</section>`;
  }
  function impactRow(r, i, d) {
    const part = r.material;
    const delta =
      r.delta == null
        ? "Unknown"
        : r.delta === 0
          ? "No change"
          : sign(r.delta) + " units";
    const effect =
      r.after && r.before
        ? Math.round((Date.parse(r.after) - Date.parse(r.before)) / 60000)
        : null;
    const owner = part
      ? "Fulfillment"
      : r.kind === "handoff"
        ? "Shift lead"
        : r.team === "qa"
          ? "Quality"
          : "Assembly lead";
    return `<article class="cmItem cmScenario" data-case="${esc(r.case)}">
   <div class="cmLine"><span><span class="cmTag">${esc(kinds[r.kind])}</span> ${trace(r.key)} ${inspect(r.aircraft)}</span>
   <strong class="${r.delta > 0 ? "cmRed" : r.delta < 0 ? "cmGreen" : ""}">${delta}</strong></div>
   <h3>${esc(r.label)}</h3>
   <p>${esc(owner)} · ${time(r.start)} ET · ${r.conditional ? "Conditional forecast" : "Forecast"} · ${r.children ? fmt(r.children) + " downstream SOIs" : "No downstream SOI"}</p>
   ${
     part
       ? `<div class="cmPart"><b>${esc(part.part)}</b> · Line ${esc(part.line)} · ${esc(part.impact)}
     <div>Supplier ECD ${materialDate(part.ecd)} · Scheduling ${time(part.used)} ET ${part.capped ? '<b class="cmCapped">3-week cap</b>' : ""}</div></div>`
       : ""
   }
   ${r.parent ? `<p>From committed SOI ${trace(r.parent)} · ${go("Check assignment", "interventions", { test: r.parent })}</p>` : ""}
   <details ${i === 0 || test === r.case ? "open" : ""}><summary>${r.verified ? "Compare both forecasts" : "Why no quote?"}</summary>
     ${
       r.verified
         ? `<div class="cmFacts">${facts("Readiness assumption", time(r.ready) + " ET")}${facts("Alternative start", time(r.alternative_start) + " ET")}
     ${facts("Opening fleet units", fmt(d.fleet.history.at(-1).total))}${facts("Alternative fleet units", fmt(r.total))}
     ${facts(r.aircraft + " finish", time(r.before) + " ET")}${facts("Alternative finish", time(r.after) + " ET")}</div>
     <p>${fmt(r.changes)} bookings moved · ${fmt(r.exchanges)} exchanges · ${effect === 0 ? "Same aircraft finish" : duration(effect) + (effect > 0 ? " later" : " earlier")}.</p>
     ${r.differences.map((x) => `<div class="cmChange">${inspect(x.aircraft)} <span>${time(x.before)} → ${time(x.after)} ET</span><b>${sign(x.delta)} units</b></div>`).join("")}
     <p>${ico("check", 15)} Full schedule verified. The opening commitments stay fixed.</p>`
         : empty(r.reason)
     }
     <div class="cmLinks">${button("Trace SOI", "trace-" + encodeURIComponent(r.key), "btn", "network")}
     ${part ? button("Part dependencies", "linked-" + encodeURIComponent(part.impact), "btn", "box") : ""}
     ${go("Forecast risk", "risk", { tail: r.aircraft })}</div>
   </details></article>`;
  }

  function risk(d) {
    const f = d.risk?.fleet;
    if (!f) return empty("No matching scenario distribution for this opening.");
    const rows = d.risk.aircraft;
    const hold = percent(f.all_hold_pct);
    return `<div class="cmRisk">
    <div class="cmRiskTop">
      <div><div class="cmOver">Fleet outlook · Synthetic</div><h2>What if work slips?</h2>
        <p>${fmt(f.paths.length)} weighted scenarios. The weights are synthetic assumptions for testing.</p></div>
      <div><small>Scenario weight where all aircraft hold</small><strong>${hold}</strong></div>
      <div><small>P50 fleet cost</small><strong>${fmt(f.cost.p50)}</strong><small>synthetic units</small></div>
      <div><small>P90 fleet cost</small><strong>${fmt(f.cost.p90)}</strong><small>synthetic units</small></div>
    </div>
    <section class="cmCard cmAssumptions">
      <details><summary>How to read P50, P90 and the ${fmt(f.paths.length)} scenarios</summary>
      <p>Imagine the nine scenarios as 100 weighted outcomes. P50 is the first date or cost that covers at least 50 of them. P90 covers at least 90. Hold is the weight that finishes by the opening forecast. On time uses the configured 744 penalty clock. Each path tests all applicable aircraft together.</p>
      <p>The stress cases delay the last movable forecast SOI in the stated category on each applicable aircraft. The supplier case keeps the original dates beyond the three-week cap. Unaffected aircraft stay in the calculation. Weights are illustrative and require calibration before operational use.</p>
      <div class="cmPaths">${f.paths.map((p) => `<div><b>${percent(p.weight)}</b><span>${esc(p.label)}<small>${fmt(p.assumptions)} SOIs tested · ${fmt(p.later)} aircraft later</small></span><strong>${sign(p.delta)} <small>fleet units</small></strong></div>`).join("")}</div>
      <p>Last aircraft across FGI · P50 ${time(f.last.p50)} ET · P90 ${time(f.last.p90)} ET. Percentiles use complete joint paths.</p></details>
    </section>
    <section class="cmCard cmList">
     ${title("Aircraft confidence", planePicker(d))}
     <p class="cmSub">Each bar shows the weight of scenarios that finish by the opening forecast. The lowest values appear first.</p>
     <div class="cmRiskRows">${rows.length ? rows.map((r, i) => riskRow(r, i)).join("") : empty("No open aircraft in this selection.")}</div></section></div>`;
  }
  function riskRow(r, i) {
    const driver = r.drivers[0];
    return `<article class="cmRiskRow" data-aircraft="${esc(r.aircraft)}">
    <div class="cmRiskLine">
      <div>${inspect(r.aircraft)}<small>${r.price == null ? "Price unknown" : fmt(r.price) + " units"}</small></div>
      <div><small>Hold forecast</small><b>${percent(r.hold_pct)}</b><div class="cmMeter"><i style="width:${r.hold_pct ?? 0}%"></i></div></div>
      <div><small>Opening</small><b>${time(r.finish)}</b></div>
      <div><small>P50</small><b>${time(r.p50)}</b></div>
      <div><small>P90</small><b>${time(r.p90)}</b></div>
      <div><small>P90 slip</small><strong class="${r.p90_slip > 0 ? "cmRed" : ""}">${r.p90_slip == null ? "Unknown" : r.p90_slip > 0 ? "+" + duration(r.p90_slip) : "None"}</strong></div>
    </div>
    <details ${i === 0 ? "open" : ""}><summary>${driver ? "Largest weighted delay · " + esc(driver.label) : "No later outcome in these scenarios"}</summary>
       <p>Penalty clock ${time(r.target)}${r.target ? " ET" : ""} · On time ${percent(r.on_time_pct)}. Times are Eastern.</p>
       ${r.drivers.length ? `<p>Ordered by scenario weight × minutes later.</p><div class="cmPaths">${r.drivers.map((x) => `<div><b>${percent(x.weight)}</b><span>${esc(x.label)}<small>${time(x.finish)} ET</small></span><strong>+${duration(x.slip)}</strong></div>`).join("")}</div>` : ""}
       <div class="cmLinks">${go("Tested jobs", "impact", { tail: r.aircraft, classes: "btn" })}
       ${go("Interventions", "interventions", { tail: r.aircraft, classes: "btn" })}${button("Penalty rules", "inspect-" + r.aircraft, "plain")}</div>
    </details>
    </article>`;
  }
  function update(focus) {
    const existing = $("#cmdControls");
    if (!existing) return;
    existing.outerHTML = controls(current());
    bookmark();
    refresh(focus);
  }
  document.addEventListener("click", (e) => {
    const target = e.target.closest("#cmdCenter button");
    if (!target) return;
    if (target.id === "cmdRetry") return refresh();
    const action = target.dataset;
    if (action.cmdPanel !== undefined) {
      if (!Object.hasOwn(labels, action.cmdPanel)) return;
      panel = action.cmdPanel;
      filter = action.filter || "";
      tail = action.tail || "";
      q = test = action.trial || "";
      offset = 0;
      update("top");
    } else if (action.cmdFilter !== undefined) {
      filter = action.cmdFilter;
      offset = 0;
      update("list");
    } else if (action.cmdPage !== undefined) {
      offset = Number(action.cmdPage);
      update("list");
    }
  });
  document.addEventListener("change", (e) => {
    if (!e.target.closest("#cmdCenter")) return;
    if (e.target.id === "evScope") {
      tail = filter = test = q = "";
      offset = 0;
      bookmark();
      return;
    }
    if (e.target.id === "cmdAt") {
      at = Number(e.target.value);
    } else if (e.target.id === "cmdPlane") {
      tail = e.target.value;
      test = q = "";
    } else return;
    offset = 0;
    update(e.target.id);
  });
  document.addEventListener("submit", (e) => {
    if (e.target.id !== "cmdSearch") return;
    e.preventDefault();
    q = $("#cmdQuery").value.trim();
    test = "";
    offset = 0;
    update("list");
  });
  return {
    page,
    select,
    observation: () => at,
    chapter: () =>
      ({
        overview: "command",
        interventions: "actions",
        impact: "impact",
        risk: "confidence",
      })[panel],
    suggestion: (job) => suggestions.get(job) ?? null,
  };
}
