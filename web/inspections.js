"use strict";

// Separate sample census. The lead list, original outlook and previous close each
// belong to an explicit inspection plan ID, independent of the control workspace.
const inspection = (() => {
  const params = new URLSearchParams(location.search);
  let selected = params.get("ci") || "",
    section = params.get("ci_view") || "dispatch",
    data = null,
    version = 0,
    timer,
    highlight = "",
    tagFilter = "All findings";
  const labels = {
    dispatch: "Lead list",
    tags: "Actual tags",
    outlook: "Forecast",
    close: "Previous shift",
  };
  const choose = () =>
    data?.items.find((r) => r.soi === selected) || data?.items[0];
  const color = (c) =>
    c.closed || c.can_validate || c.validated
      ? "green"
      : c.open
        ? "orange"
        : c.started
          ? "blue"
          : "";
  const hoursOf = (m) => fmt(Math.round(m / 6) / 10) + " h";
  const delta = (n) => (n == null ? "Unknown" : (n > 0 ? "+" : "") + fmt(n));
  const id = (v) => esc(v.slice(0, 10));
  const pick = (label, action, active) =>
    `<button type="button" data-action="ci:${action}" aria-pressed="${active}">${esc(label)}</button>`;
  const tip =
    "Estimate one hour of mechanic time per unissued finding in this synthetic case. The forecast uses real crew limits. No estimated finding can appear on the lead list.";
  const selectSection = (r) => {
    const query = orgParams(new URLSearchParams({ shift: r, elapsed: "0" }));
    if (selected) query.set("ci", selected);
    return "?" + query + "#inspections";
  };
  function remember() {
    if (page !== "inspections") return;
    rememberFilters();
    const url = new URL(location.href);
    url.searchParams.set("ci", selected);
    url.searchParams.set("ci_view", section);
    if (url.href !== location.href) history.replaceState(null, "", url);
  }
  function pageHtml() {
    const n = D.shifts.indexOf(shift);
    const next = D.shifts[n + 1];
    const nextText = next ? "Next snapshot" : "Replay first shift";
    const navigation = `<a class="btn" href="./customer?view=inspections&amp;shift=${esc(shift)}" target="_blank" rel="noopener">Customer lookahead ${ico("arrow", 15)}</a>
    <a class="btn primary" id="ciNext" href="${esc(selectSection(next || "day"))}">${nextText} ${ico("arrow", 15)}</a>`;
    queueMicrotask(load);
    return (
      title(
        "Customer inspections",
        "Separate synthetic work list · " + shiftLabel(),
        navigation,
      ) +
      `<div class="scopeFilter mb">${organizationControl()}</div>
      ${management.level === "fgi" ? "" : '<p class="mb muted">Counts for all nine baselines and their forecast stay visible across teams. The lead list, findings and closed assignments reflect your selection.</p>'}
      <div class="ci">
      <section class="panel ciClock" aria-label="Inspection observation time">
        <div class="row"><span class="ciTime">${ico("clock", 19)} <strong id="ciAt">${clockText(elapsed)}</strong></span><span id="ciMode"></span></div>
        <button class="btn" data-action="ci:minute-0">Cutoff</button>
        <input type="range" min="0" max="${D.span - 1}" step="1" id="ciMinute" aria-label="Inspection observation minute" value="${elapsed}" aria-valuetext="${clockText(elapsed)}">
        <button class="btn" data-action="ci:minute-${D.span - 1}">Last minute</button>
        ${info("Move the clock to review posted evidence. The lead list and forecast stay at the opening cutoff. Next snapshot loads the following shift’s verified plan.")}
      </section>
      <div id="ciNotice" role="status"></div>
      <div id="ciBody" aria-busy="true"></div></div>`
    );
  }
  async function load() {
    const seq = ++version,
      body = $("#ciBody");
    if (page !== "inspections" || !body) return;
    body.setAttribute("aria-busy", "true");
    $("#ciNotice").textContent = "Reading the inspection ledger…";
    try {
      const packet = await api("inspections?elapsed=" + elapsed);
      if (seq !== version || page !== "inspections" || body !== $("#ciBody"))
        return;
      if (
        packet.scenario !== "inspections" ||
        packet.cutoff !== D.cutoff ||
        packet.shift !== shift ||
        packet.asof !== instant(elapsed) ||
        !packet.forecast.verified ||
        (data && data.plan_id !== packet.plan_id)
      )
        throw Error(
          "Inspection snapshot changed. Reload the page to check its published plan.",
        );
      data = packet;
      selected = choose().soi;
      if (
        !Object.hasOwn(labels, section) ||
        (!packet.previous && section === "close")
      )
        section = "dispatch";
      body.setAttribute("aria-busy", "false");
      $("#ciNotice").textContent = "";
      update();
    } catch (e) {
      if (seq !== version || page !== "inspections" || body !== $("#ciBody"))
        return;
      body.innerHTML = "";
      body.setAttribute("aria-busy", "false");
      $("#ciNotice").innerHTML =
        `<div class="notice">${esc(e.message)} ${act("Retry", "ci:retry")}</div>`;
    }
  }
  function setTime(at, delay = 0) {
    elapsed = at;
    clearTimeout(timer);
    ++version;
    $("#ciAt").textContent = clockText(at);
    $("#ciMinute").value = at;
    $("#ciMinute").setAttribute("aria-valuetext", clockText(at));
    $("#ciMode").textContent = "Reading…";
    $("#ciBody").setAttribute("aria-busy", "true");
    timer = setTimeout(load, delay);
  }
  document.addEventListener("input", (e) => {
    if (e.target.id === "ciMinute") setTime(Number(e.target.value), 75);
  });
  document.addEventListener("change", (e) => {
    if (e.target.id === "ciSelect") select(e.target.value);
    if (e.target.id === "ciFilter") {
      tagFilter = e.target.value;
      highlight = "";
      refreshRows();
      $("#ciFilter").focus({ preventScroll: true });
    }
  });
  function update() {
    if (page !== "inspections" || !$("#ciBody")) return;
    remember();
    const next = D.shifts[D.shifts.indexOf(shift) + 1];
    $("#ciNext").href = selectSection(next || "day");
    $("#ciMode").innerHTML = elapsed
      ? badge("Intrashift", "blue")
      : badge("At cutoff", "green");
    const a = data.current,
      f = data.forecast,
      r = choose();
    const stats = [
      [
        "Open findings",
        a.open,
        `${a.issued} written · ${a.resolved} resolved`,
        "Actual outstanding rework at the observation time. Resolved and cancelled findings never refill the reserve.",
      ],
      [
        "Estimates left",
        a.estimated,
        `${data.opening.estimated} at cutoff · ${a.released} released`,
        tip,
      ],
      [
        "Finding effort",
        hoursOf(a.actual_minutes + a.estimated_minutes),
        `${hoursOf(a.actual_minutes)} actual + ${hoursOf(a.estimated_minutes)} estimated`,
        "Remaining finding effort in person-hours. A two-person task lasting 90 minutes contributes three hours. Inspection duties and baseline closure are separate.",
      ],
      [
        "Release impact",
        f.delta_minutes == null
          ? "Unknown"
          : (f.delta_minutes > 0 ? "+" : "") + hoursOf(f.delta_minutes),
        `${r.aircraft} · Cutoff forecast`,
        "Difference in aircraft release from two verified runs at the same cutoff. The comparison removes only unissued findings. See Forecast for modeled penalty and limits.",
      ],
    ];
    $("#ciBody").innerHTML =
      `<section class="panel ciTotals" aria-label="All inspection baselines">
      ${stats.map(([label, v, sub, hint]) => `<div><div class="row">${label} ${info(hint)}</div><strong>${esc(v)}</strong><small>${esc(sub)}</small></div>`).join("")}
    </section>
    <div class="ciColumns">
      <section class="panel ciList" aria-label="Select inspection baseline">
      <div class="between"><h2>Baseline SOIs</h2><span class="count">${data.items.length}</span></div>
      <select id="ciSelect" aria-label="Baseline SOI">${data.items.map((x) => `<option value="${esc(x.soi)}" ${x.soi === selected ? "selected" : ""}>${esc(x.soi)} · ${esc(x.current.phase)}</option>`).join("")}</select>
      <div id="ciOptions">${data.items
        .map(
          (
            x,
          ) => `<button data-action="ci:select-${esc(x.soi)}" aria-pressed="${x.soi === selected}">
        <span>${esc(x.soi)}</span><small>${esc(x.current.phase)}</small>${ico("right", 15)}</button>`,
        )
        .join("")}</div>
      </section>
      ${detail(r)}
    </div>
    <section class="panel tablepanel" id="ciRecords" tabindex="-1">
      <div class="between toolbar">
       <div class="materialSwitch ciTabs" role="group" aria-label="Inspection records">
        ${Object.entries(labels)
          .filter(([k]) => k !== "close" || data.previous)
          .map(([k, l]) => pick(l, "tab-" + k, k === section))
          .join("")}
       </div>
       <div id="ciTools"></div>
      </div>
      <div id="ciResults"></div>
    </section>
    <div class="ciSource">Synthetic inspection plan ${id(data.plan_id)} · Evidence ${id(data.revision)} · UTC
      <a class="plain" href="./api/v1/inspections?shift=${esc(shift)}&amp;elapsed=${elapsed}" target="_blank" rel="noopener">Source JSON ${ico("arrow", 14)}</a></div>`;
    refreshRows();
  }
  function gate(c) {
    if (c.closed)
      return "Baseline completion is confirmed. Its successors still need their own required releases.";
    if (c.validated)
      return "Revalidation passed. Complete the baseline SOI and record its closure.";
    if (c.can_validate)
      return "All findings are addressed. Quality can revalidate the baseline.";
    if (c.writeup)
      return "Write-up is complete. Address every remaining tag before revalidation.";
    if (c.started)
      return "Keep the estimate until the inspection or write-up is explicitly complete. New tags enter planning at the next cutoff.";
    return "Start the baseline inspection. Each new tag will replace one estimate in the forecast.";
  }
  function detail(r) {
    const c = r.current;
    const steps = [
      ["Start", c.started],
      ["Write-up", c.writeup],
      ["Address tags", c.writeup && !c.open ? true : null],
      ["Revalidate", c.validated],
      ["Close SOI", c.closed],
    ];
    const current = steps.findIndex(([, v]) => !v);
    const parts = data.materials.filter((p) =>
      r.tags.some((t) => t.soi === p.soi),
    );
    const segments = [
      ["addressed", c.resolved + c.cancelled, "Addressed"],
      ["open", c.open, "Open tags"],
      ["reserve", c.estimated, "Estimated"],
      ["released", c.released, "Released"],
    ];
    const n = r.expected + c.excess;
    return `<section class="panel ciDetail" id="ciDetail" tabindex="-1" aria-label="Baseline inspection detail">
      <div class="between"><div class="row"><h2>${esc(r.soi)}</h2>${badge(c.phase, color(c))}</div>
        <small>${esc(r.aircraft)} · Line ${esc(r.line_number)}</small></div>
      <ol class="ciSteps" aria-label="Inspection progress">${steps
        .map(
          ([label, v], i) =>
            `<li class="${v ? "done" : i === current ? "active" : ""}" ${i === current ? 'aria-current="step"' : ""}>
        <span>${v ? ico("check", 16) : i + 1}</span>${label}
        <small>${v === true ? "Clear" : v ? date(v, true) : "Pending"}</small></li>`,
        )
        .join("")}</ol>
      <div class="between"><h3>Finding workload ${info(tip)}</h3>
       <strong id="ciWritten">${c.issued} written · ${r.expected} expected</strong></div>
      <div class="ciBar" role="img" aria-label="${segments.map(([, v, l]) => v + " " + l).join(", ")}">
      ${segments.map(([k, v]) => (v ? `<span class="ci-${k}" style="width:${(v * 100) / n}%"></span>` : "")).join("")}</div>
      <div class="ciLegend">${segments.map(([k, v, l]) => `<div><i class="ci-${k}"></i><span>${l}</span><strong data-amount="${k}">${v}</strong></div>`).join("")}</div>
      <div class="ciGuide">${ico("flag", 17)} <p>${gate(c)}${c.excess ? ` <b>${c.excess} above estimate. All actual tags are included.</b>` : ""}</p></div>
      ${parts
        .map(
          (
            p,
          ) => `<div class="ciPart ${p.active ? "waiting" : "received"}">${ico("box")}<div><b>${esc(p.soi)} · ${esc(p.part_number)} · ${p.active ? "Awaiting arrival" : "Received"}</b>
          <div>ETRAC ${esc(p.etrac_id)} · ECD ${date(p.ecd, true)} UTC${p.active ? " · Confirm arrival before release." : " · Posted " + date(p.recorded_at, true) + " UTC"}</div></div></div>`,
        )
        .join("")}
      <div class="between ciDetailFooter">
        <small>${hoursOf(c.actual_minutes)} of actual rework · ${hoursOf(c.estimated_minutes)} reserved</small>
        <div class="row">${act("Ask about this SOI", "ask:" + r.soi, "plain", "spark")}${act("View tags (" + c.issued + ")", "ci:showtags", "btn", "list")}</div>
      </div></section>`;
  }
  function list() {
    const duties = data.appointments.map((a) => ({
      ...a,
      role: a.phase === "opening" ? "Open inspection" : "Revalidation",
      state: a.observed
        ? a.phase === "opening"
          ? "Started"
          : "Passed"
        : a.end <= data.asof
          ? "Check status"
          : "Scheduled",
    }));
    const rows = data.assignments.map((a) => ({
      ...a,
      role: a.protected
        ? "Protected"
        : data.items.some((x) => x.soi === a.soi)
          ? "Close baseline"
          : "CI rework",
    }));
    return [...rows, ...duties]
      .filter(scopedMember)
      .sort(
        (a, b) => a.start.localeCompare(b.start) || a.soi.localeCompare(b.soi),
      );
  }
  function dispatch() {
    const rows = list();
    const assigned = rows.filter((a) => !a.phase).length,
      duties = rows.length - assigned;
    const title = `<h3>${assigned} ${assigned === 1 ? "SOI" : "SOIs"} · ${duties} inspection ${duties === 1 ? "duty" : "duties"}</h3>
     <p>Frozen at ${clockText(0)}. Status as of ${clockText(elapsed)}. Only real SOI completions count toward performance.</p>`;
    const content = rows.map((a) => {
      const finished = ["Confirmed", "Started", "Passed"].includes(a.state);
      const alert = ["Overdue", "Blocked", "Check status"].includes(a.state);
      const key = data.items.some(
        (r) => r.soi === a.soi || r.tags.some((t) => t.soi === a.soi),
      )
        ? act(esc(a.soi), "ci:find-" + a.soi, "plain")
        : esc(a.soi);
      return `<tr class="${a.phase ? "ciDuty" : ""}"><td>${key}<small>${esc(a.aircraft)} · Line ${esc(a.line_number)}</small></td>
         <td>${esc(a.role)}${a.phase ? "<small>Unscored duty</small>" : ""}</td>
         <td>${esc(a.start.slice(11, 16))}–${esc(a.end.slice(11, 16))}</td>
         <td><div>${a.crew.map((n, i) => `<span class="ciName">${esc(n)} <small>${esc(a.bemsids[i])}</small></span>`).join("")}</div></td>
         <td>${badge(a.state, finished ? "green" : alert ? "red" : "blue")}</td></tr>`;
    });
    return (
      `<div class="ciIntro">${title}</div>` +
      table(["SOI", "Activity", "UTC", "Assigned crew", "Observed"], content)
    );
  }
  function filteredTags() {
    return choose()
      .tags.filter(scopedMember)
      .filter(
        (t) =>
          tagFilter === "All findings" ||
          (tagFilter === "On lead list"
            ? t.committed
            : tagFilter === "Open"
              ? t.state === "open"
              : t.state !== "open"),
      )
      .sort(
        (a, b) =>
          (a.state !== "open") - (b.state !== "open") ||
          a.soi.localeCompare(b.soi),
      );
  }
  function tags() {
    const r = choose(),
      rows = filteredTags();
    const filtered = `<div class="ciIntro between">
     <h3>${esc(r.soi)} · ${rows.length} of ${r.current.issued} findings</h3>
     <select id="ciFilter" aria-label="Filter actual inspection tags">
     ${["All findings", "Open", "On lead list", "Addressed"].map((s) => `<option ${tagFilter === s ? "selected" : ""}>${s}</option>`).join("")}</select></div>`;
    if (!r.tags.length)
      return (
        filtered +
        '<p class="empty">No tags have been issued. Estimated work stays in the forecast.</p>'
      );
    return (
      filtered +
      table(
        [
          "Actual SOI",
          "Issued UTC",
          "Effort",
          "Lead list at cutoff",
          "Current state",
        ],
        rows.map((t) => {
          const impact = data.materials.find((p) => p.soi === t.soi);
          const status = t.committed
            ? "Assigned"
            : !t.known_at_cutoff
              ? "Written this shift"
              : t.blocked_at_cutoff
                ? why({ reason: t.blocked_at_cutoff })
                : t.forecast_start
                  ? "Future work"
                  : "Previously addressed";
          return `<tr id="ciTag-${esc(t.soi)}" ${highlight === t.soi ? 'class="ciMatch" tabindex="-1"' : ""}>
        <td>${act(esc(t.soi), "ask:" + t.soi, "plain", "spark")}<small>${esc(t.team)}</small></td>
        <td>${date(t.issued, true)}</td>
        <td>${hoursOf(t.minutes)} · ${t.workers} ${t.workers === 1 ? "person" : "people"}</td>
        <td>${esc(status)}</td><td>${badge(t.state === "open" ? "Open" : t.state === "resolved" ? "Resolved" : "Cancelled", t.state === "open" ? "orange" : "green")}
        ${impact ? `<small>${esc(impact.part_number)} · ${esc(impact.status)}</small>` : ""}</td></tr>`;
        }),
      )
    );
  }
  function outlook() {
    const f = data.forecast;
    const intro = `<div class="ciIntro"><h3>Through completion · ${clockText(0)} cutoff</h3>
      <p>Conditional on future write-up completion, all actual findings being addressed and successful revalidation. The comparison removes only unissued findings. Both runs enforce crew and release constraints.</p></div>`;
    const comparison = table(
      [
        "Modeled case",
        esc(choose().aircraft) + " release · UTC",
        "Fleet penalty",
      ],
      [
        `<tr><td>Including estimates</td><td>${date(f.release, true)}</td><td>${fmt(f.fleet_penalty)}</td></tr>`,
        `<tr><td>Without estimates</td><td>${date(f.without_estimates, true)}</td><td>${fmt(f.without_estimates_penalty)}</td></tr>`,
        `<tr><td>Difference</td><td>${f.delta_minutes == null ? "Unknown" : delta(f.delta_minutes / 60) + " h"}</td><td>${delta(f.delta_units)}</td></tr>`,
      ],
    );
    const note = `<div class="ciIntro"><p>Synthetic units only. ${f.fleet_penalty == null ? "A missing release at cutoff leaves the total unknown." : "Changes reflect the sample schedule and assumed workload."} Revalidation slots are conditional until the actual gates clear.</p></div>`;
    const rows = data.items.map(
      (r) => `<tr><td>${act(esc(r.soi), "ci:select-" + r.soi, "plain")}</td>
      <td>${r.opening.open} actual · ${r.opening.estimated} est.</td>
      <td>${r.opening.started ? "Started" : date(r.forecast_opening, true)}</td>
      <td>${r.opening.validated ? "Passed" : date(r.forecast_recheck, true)}</td>
      <td>${r.opening.closed ? "Closed" : date(r.forecast_close, true)}</td></tr>`,
    );
    return (
      intro +
      comparison +
      note +
      table(
        ["SOI", "Cutoff workload", "Start UTC", "Recheck UTC", "Close UTC"],
        rows,
      )
    );
  }
  function close() {
    const p = data.previous;
    const rows = p.outcomes.filter(scopedMember);
    const done = rows.filter((a) => a.state === "Completed");
    const total = (items) => items.reduce((sum, a) => sum + a.minutes, 0);
    return (
      (management.level !== "fgi"
        ? `<div class="ciIntro"><h3>${creditLabel(p)} · ${done.length} of ${rows.length} completed</h3><p>${total(done)} of ${total(rows)} planned person-minutes confirmed for ${esc(scopeText())}. Whole inspection shift score ${fmt(p.score)}. Opening and revalidation duties carry no SOI credit.</p></div>`
        : `<div class="ciIntro"><h3>${creditLabel(p)} · ${p.earned} of ${p.planned} completed · Score ${fmt(p.score)}</h3>
        <p>${p.earned_minutes} of ${p.planned_minutes} planned person-minutes confirmed. ${p.unplanned.length} completions outside the plan. Opening and revalidation duties carry no SOI credit.</p></div>`) +
      table(
        ["Frozen SOI", "Team", "Crew", "Effort", "At next cutoff"],
        rows.map(
          (a) => `<tr><td>${esc(a.soi)}</td>
       <td>${esc(a.team)}</td><td>${esc(a.crew.join(" · "))}</td><td>${hoursOf(a.minutes)}</td>
       <td>${badge(a.state, a.state === "Completed" ? "green" : "orange")}</td></tr>`,
        ),
      )
    );
  }
  function refreshRows() {
    $("#ciResults").innerHTML = { dispatch, tags, outlook, close }[section]();
    $("#ciTools").innerHTML = ["tags", "dispatch"].includes(section)
      ? act("Export CSV", "ci:export", "btn", "download")
      : "";
    labelTables();
  }
  function download() {
    const d = data;
    if (section === "dispatch")
      return saveCsv(
        [
          [
            "Plan ID",
            "Frozen UTC",
            "SOI",
            "Aircraft",
            "Line",
            "Activity",
            "Starts UTC",
            "Ends UTC",
            "Crew",
            "BEMSIDs",
            "Observed UTC",
            "Observed state",
            "Scored SOI",
          ],
          ...list().map((a) => [
            d.plan_id,
            d.cutoff,
            a.soi,
            a.aircraft,
            a.line_number,
            a.role,
            a.start,
            a.end,
            a.crew.join(" / "),
            a.bemsids.join(" / "),
            d.asof,
            a.state,
            !a.phase,
          ]),
        ],
        "inspection-lead-" + shift,
      );
    const x = choose();
    return saveCsv(
      [
        [
          "Plan ID",
          "Observed UTC",
          "Aircraft",
          "Line",
          "Baseline",
          "Actual SOI",
          "Issued UTC",
          "State",
          "People",
          "Person minutes",
          "Assigned at cutoff",
        ],
        ...filteredTags().map((t) => [
          d.plan_id,
          d.asof,
          x.aircraft,
          x.line_number,
          x.soi,
          t.soi,
          t.issued,
          t.state,
          t.workers,
          t.minutes,
          t.committed,
        ]),
      ],
      "inspection-tags-" + x.soi,
    );
  }
  function select(k) {
    if (!data?.items.some((x) => x.soi === k)) return;
    const selector = $("#ciSelect") === document.activeElement;
    selected = k;
    highlight = "";
    tagFilter = "All findings";
    update();
    if (selector) $("#ciSelect").focus({ preventScroll: true });
    else
      $("#ciOptions button[aria-pressed=true]").focus({ preventScroll: true });
  }
  function navigate(k) {
    const base = data.items.find(
      (r) => r.soi === k || r.tags.some((t) => t.soi === k),
    );
    if (!base) return toast("This SOI is outside the selected observation.");
    finder.close();
    drawer.close();
    section = k === base.soi ? "dispatch" : "tags";
    selected = base.soi;
    highlight = k;
    tagFilter = "All findings";
    update();
    const dest = $("#ciTag-" + k) || $("#ciDetail");
    dest.scrollIntoView({ block: "center" });
    dest.focus({ preventScroll: true });
  }
  function action(key) {
    if (key === "retry") return load();
    if (key.startsWith("minute-")) return setTime(Number(key.slice(7)));
    if (!data || data.asof !== instant(elapsed))
      return toast("Wait for the observation to finish loading.");
    if (key === "export") return download();
    if (key.startsWith("select-")) return select(key.slice(7));
    if (key.startsWith("find-")) return navigate(key.slice(5));
    if (key === "showtags" || key.startsWith("tab-")) {
      section = key === "showtags" ? "tags" : key.slice(4);
      highlight = "";
      tagFilter = "All findings";
      update();
      const button = $(".ciTabs button[aria-pressed=true]");
      button.focus({ preventScroll: true });
      $("#ciRecords").scrollIntoView({ block: "start" });
    }
  }
  function matches(contains) {
    if (!data || data.asof !== instant(elapsed)) return "";
    const hits = [];
    for (const r of data.items) {
      for (const t of [r, ...r.tags.filter(scopedMember)]) {
        const p = data.materials.find((x) => x.soi === t.soi),
          a = list().find((x) => x.soi === t.soi);
        if (
          contains([
            "Line",
            "SOI",
            r.aircraft,
            r.line_number,
            t.soi,
            p?.etrac_id,
            p?.part_number,
            p?.name,
            a?.crew,
            a?.bemsids,
          ])
        ) {
          hits.push(
            act(
              esc(t.soi) + " · " + esc(t.state || r.current.phase),
              "ci:find-" + t.soi,
              "node",
              "shield",
            ),
          );
        }
      }
    }
    return hits.join("");
  }
  function links(r) {
    const when = Math.round(
      (Date.parse(r.asof) - Date.parse(D.cutoff)) / 60000,
    );
    return `<div class="chain">${r.links
      .map((k) => {
        if (page === "inspections" && elapsed === when)
          return act(esc(k), "ci:find-" + k, "node", "shield");
        const q = new URLSearchParams({
          shift,
          elapsed: String(when),
          ci: r.links[0],
        });
        if (k !== r.links[0]) q.set("ci_view", "tags");
        return `<a class="node" href="?${esc(q)}#inspections">${esc(k)} ${ico("arrow", 15)}</a>`;
      })
      .join("")}</div>`;
  }
  function customer() {
    document.title = "Customer inspections · FOCUS FGI";
    const rows = D.items.map(
      (r) => `<tr><td>${esc(r.aircraft)} · Inspection ${r.inspection}</td>
      <td>${badge(r.phase, r.closed ? "green" : "blue")}</td>
      <td>${r.open}</td>
      <td>${r.validated ? "Passed · " + date(r.validated, true) : date(r.forecast_recheck, true)}</td>
      <td>${r.closed ? "Closed · " + date(r.closed, true) : date(r.forecast_close, true)}</td></tr>`,
    );
    return (
      title(
        "Inspection lookahead",
        creditLabel(D) + " · Published " + date(D.cutoff, true) + " UTC",
      ) +
      `<div class="notice">${ico("calendar")} Forecast times depend on the inspection, resolution of all findings and a successful recheck. Unknown times await confirmation.</div>
      <section class="panel tablepanel">${table(["Aircraft", "Phase", "Open findings", "Recheck UTC", "Close UTC"], rows)}</section>`
    );
  }
  return {
    pageHtml,
    customer,
    action,
    links,
    matches,
    selectSection,
    active: () => choose()?.soi,
  };
})();
