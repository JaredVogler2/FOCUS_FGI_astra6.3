"use strict";

// All derived figures and paired outcomes come from the checked study API.
// The study has no update path to the dispatch or forecast.
function fleetStudy({
  namespace,
  methods,
  cuts,
  opts,
  sign,
  time,
  tone,
  facts,
  current,
}) {
  const url = new URL(location.href);
  let cohort = url.searchParams.get("study") || "all",
    against = url.searchParams.get("against") || "baseline",
    filter = "all",
    record = null,
    request = 0;
  const active = () => new URLSearchParams(location.search).has("study");
  const projected = () => namespace() === "outlook";
  const returnCut = () =>
    Object.hasOwn(cuts, url.searchParams.get("cut"))
      ? url.searchParams.get("cut")
      : current();
  const back = (view = "planes") => {
    const params = new URLSearchParams({ cut: returnCut() });
    if (view !== "planes") params.set("view", view);
    if (url.searchParams.has("scope"))
      params.set("scope", url.searchParams.get("scope"));
    return `./?${esc(params.toString())}#${namespace()}`;
  };
  const seconds = (n) => (n == null ? "Not measured" : n.toFixed(2) + " s");
  const ratio = (x) => [x.wins, x.ties, x.losses].join(" / ");
  const href = () =>
    `${namespace()}/study?${new URLSearchParams({ cohort, against })}`;
  const clockNames = {
    full: "Full rebuild",
    delta: "Incremental",
    reuse: "Verified reuse",
  };
  const filters = {
    all: "All cutoffs",
    full: "Fully priced",
    partial: "Partial only",
    fallback: "Ordinary fallback",
  };
  function top() {
    return `<button class="icon mobile" aria-label="Navigation" data-action="menu">${ico("menu")}</button>
      <div class="evTop">${ico("bars", 20)} Fleet study <span>· Synthetic workloads</span></div>
      <div style="flex:1"></div>
      <a class="btn" id="studyBack" href="${back()}">Shift view ${ico("arrow", 15)}</a>
      <button class="icon" aria-label="Study guide" data-action="econ:studyHelp">${ico("help", 21)}</button>`;
  }
  function page() {
    // On a phone keep the study's return links in this Eastern replay.
    $("#dock").innerHTML =
      [
        ["planes", "Fleet", "plane"],
        ["work", "Work", "list"],
        ["tracker", "Tracker", "trend"],
        ["results", "Results", "bars"],
      ]
        .map(
          ([view, name, icon]) =>
            `<a href="${back(view)}">${ico(icon, 20)}${name}</a>`,
        )
        .join("") +
      `<button data-action="menu" aria-label="More views">${ico("menu", 20)}More</button>`;
    queueMicrotask(() => load());
    return '<section id="study" class="ev" aria-busy="true"><div class="panel" role="status">Checking paired costs and delivery…</div></section>';
  }
  async function load(focus) {
    const box = $("#study"),
      id = ++request;
    if (!box) return;
    box.setAttribute("aria-busy", "true");
    try {
      const result = await api(href());
      if (id !== request || !box.isConnected) return;
      if (
        !result.synthetic ||
        result.timeline !== (projected() ? "outlook" : "control") ||
        result.cohort !== cohort ||
        result.against !== against ||
        !result.methods.some((t) => t.method === result.method)
      )
        throw Error("Unexpected study identity.");
      record = result;
      paint();
      if (focus) $("#" + focus)?.focus({ preventScroll: true });
    } catch (e) {
      if (id === request && box.isConnected)
        box.innerHTML = `<div role="alert" class="panel">Study unavailable. ${esc(e.message)} <a class="btn" href="./?study=all#${namespace()}">Reset filters</a></div>`;
    } finally {
      if (id === request) box.removeAttribute("aria-busy");
    }
  }
  function label(code) {
    const option = record.options.find((o) => o.key === code);
    return option ? option.title : code;
  }
  function title(key) {
    return (
      `<strong>${esc(methods[key])}</strong>` +
      (key === record.method
        ? ' <small class="stSelected">Selected</small>'
        : "")
    );
  }
  function heading(chosen) {
    const baseline = record.methods.find((t) => t.method === against);
    const d = chosen.full.mean_delta;
    const delta =
      d === 0
        ? "Same mean"
        : baseline.mean > 0
          ? ((100 * Math.abs(d)) / baseline.mean).toFixed(2) +
            "% " +
            (d < 0 ? "lower" : "higher")
          : sign(d) + " units";
    const workloads = Object.fromEntries(
      record.options.map((o) => [
        o.key,
        o.title + (o.unseen ? " · unseen" : ""),
      ]),
    );
    const target = new URLSearchParams({
      study: cohort,
      against,
      cut: returnCut(),
      ...(url.searchParams.has("scope")
        ? { scope: url.searchParams.get("scope") }
        : {}),
    });
    const paths = [
      ["outlook", "ECD forecast"],
      ["economics", "Arrivals only"],
    ]
      .map(([key, name]) =>
        key === namespace()
          ? `<span aria-current="page">${name}</span>`
          : `<a href="./?${esc(target.toString())}#${key}">${name}</a>`,
      )
      .join("");
    return `<div class="stContext">
      <nav aria-label="Study timeline">${paths}</nav>
      <span>All FGI · ${record.cases.length} paired cutoffs · Synthetic</span></div>
      <div class="evHeading"><div><h1>Scheduling study</h1>
      <p>${esc(methods[chosen.method])} · ${esc(record.label)}</p></div>
      <div class="stOptions">
      <label>Workloads<select id="studyCohort">${opts(workloads, cohort)}</select></label>
      <label>Compare with<select id="studyAgainst">${opts(methods, against)}</select></label></div></div>
      <div class="stHero">
        <div><div class="evOver">Mean fleet penalty ${info("Mean of fully priced cutoffs in this view. Overlapping forecasts cannot be added to estimate realized savings.")}</div>
        <strong id="studyMean">${fmt(chosen.mean)}</strong>
        <p>${delta} vs ${esc(methods[against].toLowerCase())}</p></div>
        <div><div class="evOver">Full-cost wins ${info("Wins compare the selected method to your reference. Only cases with identical coverage can be compared.")}</div>
        <strong id="studyWins">${chosen.full.wins} <small>/ ${chosen.full.cases}</small></strong>
        <p>${chosen.full.ties} ties · ${chosen.full.losses} losses</p></div>
        <div><div class="evOver">Slowest shift board ${info("Ordinary cycles include rebuilding after a failed refresh. Every board required full desktop and phone readback.")}</div>
        <strong>${seconds(chosen.board_max)}</strong>
        <p>${chosen.passed} of ${chosen.ordinary} within ${record.limit} s</p></div>
      </div>`;
  }
  function rationale(chosen) {
    return `<details id="studyWhy" class="evPanel evPad"><summary>Why ${esc(chosen.name)}?</summary>
      <p>${esc(chosen.approach)}</p>
      <p>The selection uses the full study. Each candidate had to preserve hard rules and comparable coverage. To replace the incumbent it had to reduce fleet cost on development and unseen workloads, with no increases on comparable totals or subtotals. Every ordinary board had to pass within 15 minutes.</p>
      <h3>What each method tried</h3>
      <dl class="stProfiles">${record.methods.map((m) => `<div><dt>${esc(m.name)}</dt><dd>${esc(m.approach)}</dd></div>`).join("")}</dl>
      <p>The result is the best verified plan found. The bounds below show how much improvement could still be possible.</p></details>`;
  }
  function results() {
    const largest = Math.max(...record.methods.map((m) => m.mean), 1);
    return `<section class="evPanel"><div class="evSection"><div>
      <h2>Cost across fully priced cutoffs</h2>
      <p>Lower is better. Each change compares the same shifts with ${esc(methods[against].toLowerCase())}. Partial costs stay separate.</p></div></div>
      <div class="stMethods">${record.methods
        .map(
          (
            m,
          ) => `<div class="stMethod${m.method === record.method ? " stWinner" : ""}">
        <div>${title(m.method)}</div>
        <div class="stChart">
         <div class="stSum"><b>${fmt(m.mean)}</b><span class="${tone(m.full.mean_delta)}">${m.method === against ? "Reference" : sign(m.full.mean_delta) + " units"}</span></div>
         <div class="evRail" aria-hidden="true"><i style="width:${(100 * m.mean) / largest}%"></i></div></div>
        <div class="stPair">${ratio(m.full)} <small>wins / ties / losses</small></div>
        <div class="stPair">${fmt(m.full.worst_regression)} <small>worst increase</small></div></div>`,
        )
        .join("")}</div>
      <p id="studySelection"><b>Why this selection? </b>${esc(record.selection_reason)}</p>
      <div class="evHint">Overlapping forecasts measure plan quality. Adding the differences would overstate potential savings. Filters cannot change which method was selected.</div>
      </section>`;
  }
  const percent = (bp) =>
    bp === null ? "Unknown" : (bp / 100).toFixed(2) + "%";
  const mostRoom = () =>
    record.cases.find(
      (t) =>
        t.quality.full && t.quality.remaining === record.bounds.max_remaining,
    );
  function bounds() {
    const b = record.bounds;
    const floor = b.minimum_captured_bp;
    const sample = mostRoom();
    return `<section class="evPanel evPad stCert">
      <h2>How much better could a schedule get? ${info("An independent check sets a lower bound on cost. The difference between the plan and the bound is the most any better plan could save. That improvement may be impossible to achieve.")}</h2>
      <p>Based on ${b.full} fully priced cutoffs. ${b.partial} partial cutoffs are excluded. These limits always use the frozen baseline.</p>
      <div class="stRange">
        <div><strong id="studyShare">${percent(floor)}</strong><span>Minimum share of possible improvement already captured ${info("Reduction from the frozen baseline divided by the largest possible reduction. Rounded down. The minimum uses only the " + b.ratios + " cutoffs with room to measure improvement.")}</span>
        ${floor === null ? "" : `<div class="evRail" aria-hidden="true"><i style="width:${floor / 100}%"></i></div>`}</div>
        <div><strong id="studyGap">${percent(b.worst_bp)}</strong><span>Maximum gap above the optimum ${info("Divide the largest possible remaining improvement by the lower bound at each cutoff. Round up and report the largest percentage.")}</span></div>
        <div><strong id="studyRoom">${fmt(b.max_remaining)}</strong><span>Most units still possible at one cutoff</span>
        ${sample ? `<button id="studyRoomCut" class="plain">${esc(label(sample.suite))} · ${esc(cuts[sample.scene])} ${ico("arrow", 14)}</button>` : ""}</div>
      </div>
    </section>`;
  }
  function proof(t) {
    const q = t.quality;
    const scope = q.full ? "Whole fleet" : "Priced aircraft only";
    return `<div class="stBounds">
      <strong>Independent check · ${scope}</strong>
      <div class="stBody"><div>${facts([
        ["Lower bound", fmt(q.lower)],
        ["Possible further reduction", "Up to " + fmt(q.remaining)],
        ["Gap limit", percent(q.upper_bp)],
      ])}</div>${
        q.full
          ? `<div>${facts([
              ["Frozen baseline", fmt(q.baseline_total)],
              ["Reduction vs frozen", fmt(q.reduction)],
              ["Share captured, at least", percent(q.captured_bp)],
            ])}</div>`
          : `<p>Fleet improvement is unknown. The check covers the same ${t.priced} priced aircraft in both plans.</p>`
      }
      </div>
    </div>`;
  }
  function timings(chosen) {
    return `<section class="evPanel"><div class="evSection"><div><h2>Readiness by method</h2>
       <p>Ordinary cycles from the earlier of cutoff or first pull. Times include verification, publication and ordinary rebuilds.</p></div></div>
       ${table(
         [
           "Method",
           "Board median",
           "Board max",
           "Fallback max",
           "Forecast max",
           "Passed",
         ],
         record.methods.map(
           (m) =>
             `<tr><td>${title(m.method)}</td><td>${seconds(m.board_median)}</td><td>${seconds(m.board_max)}</td><td>${seconds(m.fallback_max)}</td><td>${seconds(m.forecast_max)}</td><td>${m.passed} / ${m.ordinary}</td></tr>`,
         ),
       )}
       <div class="evHint">${chosen.initial_max == null ? "This selection covers heavy changes and late corrections. Replication A also measures initial, fallback and recovery cycles." : `Separate maxima for ${esc(methods[chosen.method].toLowerCase())} include the initial board at ${seconds(chosen.initial_max)} and exceptional recovery at ${seconds(chosen.recovery_max)}.`} Local tests cannot predict production latency.</div>
       </section>`;
  }
  function diagnostic(chosen) {
    const c = chosen.churn;
    return `<div class="evColumns">
      <section class="evPanel evPad"><h2>Gaps in pricing</h2>${facts([
        ["Cutoffs without a fleet total", chosen.partial.cases],
        ["Subtotal wins / ties / losses", ratio(chosen.partial)],
        ["Worst subtotal increase", fmt(chosen.partial.worst_regression)],
        ["Timed out", chosen.limited],
      ])}<p>Only the same priced aircraft count toward a subtotal. Missing clocks or finishes keep the fleet total unknown.</p></section>
      <section class="evPanel evPad"><h2>Crew and commitments</h2>${facts([
        [
          "Critical targets met",
          fmt(chosen.critical.satisfied) +
            " / " +
            fmt(chosen.critical.opportunities),
        ],
        [
          "Development targets met",
          fmt(chosen.development.satisfied) +
            " / " +
            fmt(chosen.development.opportunities),
        ],
        [
          "Retained / reassigned or moved",
          fmt(c.kept) + " / " + fmt(c.changed),
        ],
        ["Removed / added", fmt(c.removed) + " / " + fmt(c.added)],
      ])}<p>Changes compare each new shift with the earlier forecast. Only the protected subset was committed. Crew preferences cannot move work or increase fleet cost.</p></section>
      </div>`;
  }
  function contributors(t) {
    const details = t.contributors;
    if (!details.largest.length)
      return '<div class="stContributions"><strong>All paired aircraft charges are unchanged.</strong></div>';
    const unit = (m) => {
      const n = Math.abs(m);
      const days = Math.floor(n / 1440);
      const hrs = Math.floor(n / 60) % 24;
      const parts = [
        days && fmt(days) + "d",
        hrs && hrs + "h",
        n % 60 && (n % 60) + "m",
      ].filter(Boolean);
      return parts.join(" ") + (m < 0 ? " earlier" : " later");
    };
    return `<div class="stContributions">
      <strong>Largest changes in aircraft charges</strong>
      <small>From ${esc(methods[record.against])} to ${esc(methods[record.method])} · synthetic units</small>
      ${details.largest
        .map(
          (x) => `<div class="stContribution">
      <div><b>${esc(x.aircraft)}</b> · ${unit(x.minutes)}<small>${fmt(x.before)} → ${fmt(x.after)} units</small></div>
      <b class="${tone(x.change)}">${sign(x.change)}</b></div>`,
        )
        .join("")}
      <div class="stContribution"><span>Other ${details.other_priced} priced aircraft</span>
      <b class="${tone(details.other_change)}">${sign(details.other_change)}</b></div>
      <div class="stContribution stNet"><strong>${t.total_change === null ? "Net subtotal change" : "Net fleet change"}</strong><b class="${tone(t.total_change ?? t.partial_change)}">${sign(t.total_change ?? t.partial_change)}</b></div>
    </div>`;
  }
  function examples() {
    const visible = record.cases.filter(
      (t) =>
        filter === "all" ||
        (filter === "partial"
          ? t.total_change === null
          : filter === "full"
            ? t.total_change !== null
            : t.fallback),
    );
    if (!visible.length)
      return '<p class="evHint" role="status">No matching cutoffs in this selection. Choose All workloads or Replication A for the fallback run.</p>';
    return visible
      .map((t) => {
        const partial = t.total_change === null;
        const change = partial ? t.partial_change : t.total_change;
        const source = label(t.suite);
        return `<details class="stCut" data-case="${esc(t.suite)}-${esc(t.scene)}" data-type="${partial ? "partial" : "full"}">
          <summary><div><strong>${esc(cuts[t.scene])}</strong><small>${esc(source)} · ${time(t.cutoff)} ET</small></div>
          <div>${t.priced} / ${t.eligible} priced<small>${fmt(t.blocked)} blocked SOIs</small></div>
          <div class="stChange"><b class="${tone(change)}">${sign(change)}</b><small>${partial ? "Subtotal only" : "Fleet change"}</small></div>
          ${ico("right", 16)}</summary>
          <div class="stBody"><div>${facts([
            [
              methods[record.method] + " · " + (partial ? "subtotal" : "total"),
              fmt(t.selected_subtotal),
            ],
            [
              methods[record.against] +
                " · " +
                (partial ? "subtotal" : "total"),
              fmt(t.reference_subtotal),
            ],
            [t.lower + " lower charges", sign(t.decreases)],
            [t.higher + " higher charges", sign(t.increases)],
            ["Net fleet change", sign(t.total_change)],
          ])}</div>
          <div>${facts([
            ["Missing finishes", t.unknown_finish.join(", ") || "None"],
            ["Unconfirmed prices", t.unknown_price.join(", ") || "None"],
            ...(projected()
              ? [
                  ["Booked / open SOIs", fmt(t.placed) + " / " + fmt(t.open)],
                  ["Conditional SOIs", fmt(t.conditional)],
                  ["Capped / past ECD", fmt(t.capped) + " / " + fmt(t.overdue)],
                  ["Frozen SOIs", fmt(t.frozen)],
                ]
              : []),
            ["Protected assignments", fmt(t.protected)],
            [
              "Board / forecast",
              seconds(t.board_s) + " / " + seconds(t.forecast_s),
            ],
            ["Frozen plan", t.plan_id.slice(0, 12)],
          ])}</div></div>
          ${contributors(t)}
          ${proof(t)}
          ${t.suite === "heldout" ? `<a class="plain" href="./?cut=${encodeURIComponent(t.scene)}#${namespace()}">Inspect this shift ${ico("arrow", 14)}</a>` : ""}
        </details>`;
      })
      .join("");
  }
  function paint() {
    const chosen = record.methods.find((t) => t.method === record.method);
    $("#study").innerHTML =
      heading(chosen) +
      rationale(chosen) +
      results() +
      bounds() +
      timings(chosen) +
      diagnostic(chosen) +
      `<section class="evPanel">
      <div class="evSection"><div><h2>Paired cutoffs</h2><p>Open a cutoff to reconcile lower and higher charges for the selected method.</p></div>
      <select id="studyFilter" aria-label="Cutoff coverage">${opts(filters, filter)}</select></div>
      <div id="studyRows">${examples()}</div></section>
      <details class="evPanel evPad" id="studyRefresh"><summary>Input refresh comparison</summary>
      <p>Always shows ${esc(label(record.refresh_suite))}. Full, incremental and verified reuse had to reproduce the same selected assignments and forecast. ${clockNames[record.refresh_choice]} had the lowest median board time.</p>
      ${table(
        [
          "Path",
          "Pull median",
          "Board median",
          "Board max",
          "Forecast max",
          "Failure shift",
        ],
        record.refresh.map(
          (x) =>
            `<tr><td>${clockNames[x.mode]}</td><td>${seconds(x.pull_median)}</td><td>${seconds(x.board_median)}</td><td>${seconds(x.board_max)}</td><td>${seconds(x.forecast_max)}</td><td>${seconds(x.failure_board)}</td></tr>`,
        ),
      )}
      <p>The regular full pull on the failure shift is the control. Both incremental paths paid for the failed lookup and verified rebuild.</p></details>
      <footer class="evFoot"><span>Measured commit ${esc(record.commit.slice(0, 12))} · Synthetic only</span>
        <a class="btn" target="_blank" rel="noopener" href="./api/v1/${esc(href())}">Study JSON ${ico("arrow", 15)}</a></footer>`;
    labelTables();
    $("#studyRoomCut")?.addEventListener("click", () => {
      const sample = mostRoom();
      filter = "full";
      $("#studyFilter").value = filter;
      $("#studyRows").innerHTML = examples();
      const detail = $(
        `.stCut[data-case="${CSS.escape(sample.suite)}-${CSS.escape(sample.scene)}"]`,
      );
      detail.open = true;
      detail.querySelector("summary").focus({ preventScroll: true });
      detail.scrollIntoView({ block: "start" });
    });
  }
  document.addEventListener("change", (e) => {
    if (e.target.id === "studyFilter") {
      filter = e.target.value;
      $("#studyRows").innerHTML = examples();
      return;
    }
    if (!["studyCohort", "studyAgainst"].includes(e.target.id)) return;
    cohort = $("#studyCohort").value;
    against = $("#studyAgainst").value;
    const u = new URL(location.href);
    u.searchParams.set("study", cohort);
    u.searchParams.set("against", against);
    history.replaceState(null, "", u);
    load(e.target.id);
  });
  function help() {
    openPanel(
      "Study guide",
      `<div class="evDetail">
       <h3>One timeline at a time</h3><p>The ECD forecast reserves future capacity on supplier estimates. Only the physical release can authorize work. The arrivals-only control waits for cleared restrictions. The two studies can price different aircraft. A comparison always stays inside one study.</p>
       <h3>Read the comparison</h3><p>The selected method must improve fully priced development and unseen cases without a matched loss or timeout. Hard constraints, covered aircraft and protected jobs must be preserved. A local 900-second delivery limit applies to every ordinary shift.</p>
       <h3>Change the reference</h3><p>Choose a workload and compare any method with the reference. A negative change costs fewer synthetic units. Wins, ties and losses refer to individual cutoffs. A worst increase of zero means there was no regression.</p>
       <h3>Keep partial cases separate</h3><p>Use Partial only under Paired cutoffs for missing finishes or prices. Each subtotal covers exactly the same aircraft on each side.</p>
       <h3>Read the tradeoff</h3><p>Open a paired cutoff for the largest increase and decrease, plus the combined change across all other priced aircraft. These values compare two complete plans. They cannot isolate the effect of changing one job.</p>
       <h3>Read the gap</h3><p>A lower bound comes from relaxing some hard rules. A plan that achieves it may be impossible. For a baseline of 150 units, selected cost of 110 and lower bound of 100, at most 10 more units could be saved. The plan captured at least 40 of 50 possible units, or 80%. Changing Compare with leaves this calculation fixed.</p>
       <h3>Trace the decision</h3><p>Unseen workloads were held out for this comparison. The earlier fixtures are repeat measurements. Open a Replication A cutoff to inspect its verified board, crew and supporting evidence. Study JSON contains both the measurement and the offline certificate revisions.</p></div>`,
    );
  }
  return { active, page, top, help };
}
