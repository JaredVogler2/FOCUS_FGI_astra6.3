"use strict";

// Staffing recommendations never write to the booking or qualifications ledger.
function fleetTraining({ current, namespace, selection, time, opts, button }) {
  const labels = {
    single: "No spare holder",
    gap: "No backup",
    flex: "More flexibility",
    capacity: "Check capacity",
    review: "Staffing review",
    covered: "Covered",
  };
  const windows = {
    shift: "Opening shift",
    day: "Next 3 shifts",
    week: "Next 21 shifts",
  };
  const request = new URLSearchParams(location.search);
  let horizon = Object.hasOwn(windows, request.get("window"))
    ? request.get("window")
    : "day";
  let latest = 0,
    data,
    selected = 0,
    search = "",
    mode = "all",
    list = "short",
    offset = 0;
  const human = (value) =>
    String(value).slice(0, 1).toUpperCase() + String(value).slice(1);
  const roleName = (role) =>
    ({ qa: "Inspector", work: "Mechanic" })[role] || human(role);
  const slackText = (item, n) =>
    item.slack_unknown === n
      ? "Slack unknown"
      : fmt(item.critical) +
        " with limited slack" +
        (item.slack_unknown
          ? " · " + fmt(item.slack_unknown) + " unknown"
          : "");
  const join = (values) => values.map(human).join(" or ");
  const path = (p) =>
    p.requirements.map(join).join(" + ") || "No certificate groups";
  const label = (p) => (p.people.length ? join(p.people[0].learn) : path(p));
  const cost = (n) => (n == null ? "Unknown" : fmt(n) + " u");
  const trace = (key) =>
    button(esc(key), "trace-" + encodeURIComponent(key), "plain");
  const choice = (name, id, pairs, value) =>
    `<label>${esc(name)}<select id="${id}">${opts(pairs, value)}</select></label>`;
  const find = (value) =>
    String(value).toLowerCase().includes(search.trim().toLowerCase());
  const fits = (p, t) =>
    find(t.bemsid) ||
    find(t.learn.join(" ")) ||
    find(p.role) ||
    find(p.team) ||
    find(path(p));
  const match = (p) =>
    !search.trim() ||
    find(p.role) ||
    find(p.team) ||
    find(path(p)) ||
    p.jobs.some(find) ||
    p.people.some((t) => fits(p, t));
  const linked = (p) => p.jobs.find((k) => search.trim() && find(k));
  const rule =
    "One delayed SOI is moved 8 hours later in a timing model. Delays propagate through job links and booked crew order. The increase is priced across the fleet. It is not an alternate schedule or a forecast of course savings.";
  const noCredit =
    "Planning review only. Qualification and proficiency need separate approval. No change to staffing, scheduled work or performance.";
  const rankInfo =
    "First look for jobs with no spare certificate holder or no available backup. Rank reachable needs within each group by the largest isolated delay cost, critical seats, tight links and qualified coverage.";
  const availability =
    "We check the roster, complete credentials, validity, budget, transfers, activation and other bookings. A direct substitution uses an available worker. An exchange also requires the incumbent to be eligible for the other job at the same start.";
  const gapInfo =
    "One seat is one assigned role on one SOI. Backup means a qualified substitute or a two-way exchange at the same time. Protected work, paired observations and lead or mentor duties stay fixed.";

  function entry(shortcut) {
    queueMicrotask(() => read(shortcut === "coverage-gaps" ? "gap" : "all"));
    return '<section class="tn" id="tnView" aria-label="Certification and training"><p class="evPanel evHint" role="status">Checking coverage against the verified roster…</p></section>';
  }

  async function read(initial = "all") {
    const root = $("#tnView"),
      d = current(),
      id = ++latest;
    if (!root || !d) return;
    const [level, unit] = selection.unit().split(":");
    const filters = new URLSearchParams({
      scene: d.scene,
      window: horizon,
      level,
    });
    if (unit) filters.set("unit", unit);
    const route = new URL(location.href);
    if (horizon === "day") route.searchParams.delete("window");
    else route.searchParams.set("window", horizon);
    history.replaceState(null, "", route);
    root.setAttribute("aria-busy", "true");
    root.innerHTML =
      '<div class="evPanel evHint" role="status">Matching the roster, certification gaps and dependencies…</div>';
    try {
      const r = await api(namespace() + "/training?" + filters);
      if (!root.isConnected || current() !== d || latest !== id) return;
      if (
        !r.synthetic ||
        [
          "scene",
          "revision",
          "method",
          "plan_id",
          "forecast_revision",
          "availability_revision",
        ].some((k) => r[k] !== d[k]) ||
        r.window !== horizon ||
        r.unit !== unit ||
        r.level !== level
      )
        throw Error("Training evidence belongs to another snapshot or scope.");
      data = r;
      selected = 0;
      search = "";
      offset = 0;
      mode = initial;
      render(root);
    } catch (err) {
      if (!root.isConnected || latest !== id) return;
      root.innerHTML = `<div class="evPanel evHint"><p role="alert">Training analysis unavailable. ${esc(err.message)}</p><button class="btn" id="tnRetry">Retry for all FGI</button></div>`;
      $("#tnRetry").onclick = () => {
        selection.remember("fgi:");
        read();
      };
    } finally {
      if (id === latest) root.removeAttribute("aria-busy");
    }
  }

  function render(root) {
    const d = data,
      s = d.summary;
    const tile = (title, n, sub, tip) =>
      `<div><span>${title} ${info(tip)}</span><strong>${fmt(n)}</strong><small>${sub}</small></div>`;
    root.innerHTML = `
      <div class="tnHead"><div><h2>Certification &amp; training</h2>
      <p>${time(d.cutoff)} to ${time(d.end)} ET · ${fmt(s.committed)} committed seats · ${fmt(s.seats - s.committed)} forecast</p></div>
      <button class="btn" id="tnExport">${ico("download", 16)} Export candidates</button></div>
      <div class="tnFilters">
        ${choice("Organization", "tnUnit", fleetScopeOptions(d.units), d.level + ":" + d.unit)}
        ${choice("Look ahead", "tnWindow", windows, horizon)}
        ${choice("Packages", "tnShow", { all: "All packages", gap: "No backup", courses: "Training options", critical: "Limited slack" }, mode)}
        <label>Find a match<input type="search" id="tnFind" placeholder="BEMSID, SOI or certificate" maxlength="96" autocomplete="off"></label>
      </div>
      <div class="evPanel tnStats">
        ${tile("No backup", s.no_backup, "of " + fmt(s.seats - s.fixed) + " seats reviewed", gapInfo)}
        ${tile("No spare holder", s.thin, "no extra qualified person", "Only enough people on this shift have all required credentials to fill these seats. This is a subset of No backup.")}
        ${tile("Could gain backup", s.new_coverage, "after certification", "Each seat has at least one hypothetical backup after one additional certification. Alternatives may compete for the same person.")}
        ${tile("Possible trainees", s.people, "distinct rostered people", availability)}
      </div>
      ${d.complete_cost ? "" : `<p class="tnNotice">Fleet cost is incomplete. Delay-cost ranking is off for every package. ${fmt(d.undated)} undated jobs across FGI have no shift for this analysis.</p>`}
      <div id="tnLayout" class="tnLayout"></div>
      <details class="evPanel tnHelp"><summary>How priorities, gaps and training paths work</summary>
        <p>Each synthetic package groups a team, credited shift, roster role and complete certificate requirements. Every “or” means one alternative meets that requirement. “+” means both are needed. Work on other teams still occupies people and resources.</p>
        <p>${gapInfo} ${availability}</p><p>${rankInfo} ${rule} Counts and costs for individual options cannot be added together.</p>
        <p>Limited slack is below the verified ${fmt(d.threshold)}-minute threshold. A tight link is a finish prerequisite followed in less than eight hours after release. Unknown slack cannot qualify a training assignment. A suggestion here identifies a future course, never who may perform critical work now.</p>
        <p>Start with the course that offers backups for the most uncovered seats. Repeat for seats still lacking an option. If no uncovered seat is reachable, the shortlist adds other alternatives. Ties favor larger individual delay impacts, critical needs and direct coverage. Every option is tested in isolation. This shortlist does not claim the fewest courses or simultaneous coverage.</p>
        <p>${fmt(s.fixed)} fixed seats · ${fmt(s.slack_unknown)} without verified slack · ${fmt(s.conditional)} conditional · ${fmt(s.support)} supporting seats outside the SOI list. Across FGI, ${fmt(d.unmapped)} supporting seats have no mapped organization and ${fmt(d.undated)} jobs are undated. ${noCredit}</p>
      </details>`;
    $("#tnUnit").onchange = (e) => {
      selection.remember(e.target.value);
      read();
    };
    $("#tnWindow").onchange = (e) => {
      horizon = e.target.value;
      read();
    };
    $("#tnShow").onchange = (e) => {
      mode = e.target.value;
      selected = 0;
      layout();
    };
    $("#tnFind").oninput = (e) => {
      search = e.target.value;
      selected = 0;
      layout();
    };
    $("#tnExport").onclick = download;
    layout();
  }

  const rows = () =>
    data.packages.filter(
      (p) =>
        match(p) &&
        (mode === "gap"
          ? p.no_backup
          : mode === "courses"
            ? p.flexible
            : mode === "critical"
              ? p.critical
              : true),
    );
  function shown(p) {
    if (!search.trim()) return p.people;
    if (linked(p))
      return p.people.filter((t) => t.coverage.some((s) => find(s.job)));
    return p.people.filter((t) => fits(p, t));
  }

  function layout() {
    const root = $("#tnLayout"),
      queue = rows();
    $("#tnExport").disabled = !queue.some((p) => shown(p).length);
    if (!queue.length) {
      root.innerHTML =
        '<div class="evPanel tnEmpty" role="status">No packages match. Change the organization, horizon or search.</div>';
      return;
    }
    if (!queue.some((p) => p.rank === selected)) selected = queue[0].rank;
    const current = queue.find((p) => p.rank === selected);
    const summary = (p) =>
      "#" +
      p.rank +
      " · " +
      label(p) +
      " · Shift " +
      p.shift_number +
      " · " +
      fleetUnitName(p.team);
    root.innerHTML = `<aside class="evPanel tnQueue" aria-label="Training priorities">
      <div class="tnHead"><h3>Priorities <span class="count">${queue.length}</span></h3>${info(rankInfo)}</div>
      <div class="tnSelect">${choice("Work package", "tnPackage", Object.fromEntries(queue.map((p) => [String(p.rank), summary(p)])), String(selected))}</div>
      <div class="tnQueueList">
      ${queue
        .map(
          (
            p,
          ) => `<button class="tnRow" data-rank="${p.rank}" aria-pressed="${p.rank === selected}">
        <span class="tnNumber">${p.rank}</span><span class="tnDescription">
          <strong>${esc(label(p))}</strong>
          <small>${esc(fleetUnitName(p.team))} · Shift ${p.shift_number} · ${esc(roleName(p.role))}</small>
          <span>${badge(labels[p.band], p.band === "single" || p.band === "gap" ? "orange" : p.band === "flex" ? "blue" : "")}
          ${p.target_cost == null ? "" : `<b>${cost(p.target_cost)}</b>`}</span>
        </span></button>`,
        )
        .join("")}</div></aside>
      <section class="evPanel tnDetail" id="tnDetail"></section>`;
    $("#tnPackage").onchange = (e) => {
      selected = Number(e.target.value);
      detail(queue.find((p) => p.rank === selected));
    };
    for (const b of root.querySelectorAll("[data-rank]"))
      b.onclick = () => {
        selected = Number(b.dataset.rank);
        detail(queue.find((p) => p.rank === selected));
      };
    detail(current);
  }

  function detail(p) {
    for (const b of $("#tnLayout").querySelectorAll("[data-rank]"))
      b.setAttribute("aria-pressed", String(Number(b.dataset.rank) === p.rank));
    $("#tnPackage").value = p.rank;
    const matchJob = linked(p);
    const message = p.new_coverage
      ? `${fmt(p.new_coverage)} of ${fmt(p.no_backup)} uncovered seats could gain a backup after certification.`
      : p.potential
        ? `Additional certification could provide options for ${fmt(p.potential)} seats.`
        : p.candidates
          ? "People are one credential away, but no same-time substitution passed the staffing checks. Review capacity."
          : p.fixed === p.seats
            ? "The package is fixed. Crew changes are excluded."
            : "No one-credential path found on this roster.";
    const risk = p.target_cost ?? p.slip_cost;
    const focus = shown(p);
    offset = 0;
    list = search.trim() ? "all" : p.shortlist ? "short" : "all";
    $("#tnDetail").innerHTML =
      `<div class="tnOver">Priority ${p.rank} · ${esc(p.mbu)} · ${esc(p.superintendent)} · Shift ${p.shift_number}</div>
      <div class="tnHead"><h3>${esc(label(p))}</h3>${badge(labels[p.band], p.no_backup ? "orange" : "blue")}</div>
      <p>${esc(fleetUnitName(p.team))} · ${esc(roleName(p.role))} · Requires ${esc(path(p))}</p>
      <div class="tnRisk"><strong>${message}</strong>
        <p>${fmt(p.minimum_qualified)} qualified at minimum · ${fmt(p.seats)} seats · ${slackText(p, p.seats)} · ${fmt(p.tight)} with tight links</p>
        <div><span>8h delay exposure ${info(rule)}</span><b>${cost(risk)}</b></div>
        <small>${p.target_cost == null ? "All package seats" : "Seats with a training option"} · Largest single impact in synthetic penalty units</small>
      </div>
      ${matchJob ? `<p>Matching work · ${trace(matchJob)} · Candidates below can cover a matching SOI after training. Figures show their entire package.</p>` : ""}
      <div class="tnHead"><h4>Course candidates</h4>
        ${p.people.length ? choice("Show people", "tnList", { short: "Shortlist · " + p.shortlist, feasible: "Same-time options · " + p.flexible, all: "All paths · " + p.people.length }, list) : ""}</div>
      <p>${fmt(p.candidates)} one credential away · ${fmt(p.flexible)} with a same-time option. Review each seat separately.</p>
      <div id="tnPeople" aria-live="polite"></div>
      <h4>Work behind this priority</h4><p>Up to five examples, with uncovered seats first.</p>
      <div class="tnExamples">${p.examples
        .map(
          (s) => `<div>${trace(s.job)}<span>
        ${esc(s.aircraft)} · ${time(s.start)} ET · ${s.committed ? "Committed" : s.conditional ? "Conditional" : "Forecast"}
        <small>${s.protected ? "Fixed" : s.backup ? "Backup found" : "No backup"} · ${s.critical == null ? "Slack unknown" : s.critical ? "Limited slack" : "Slack verified"} · ${s.tight_links.length} tight links · ${cost(s.slip_cost)}</small></span></div>`,
        )
        .join("")}</div>
      <p>${noCredit}</p>`;
    if ($("#tnList"))
      $("#tnList").onchange = (e) => {
        list = e.target.value;
        offset = 0;
        people(p, focus);
      };
    people(p, focus);
  }

  function people(p, focus) {
    const rows = focus.filter((t) =>
      list === "short" ? t.priority : list === "feasible" ? t.options : true,
    );
    const n = 6,
      last = Math.min(offset + n, rows.length),
      box = $("#tnPeople");
    box.innerHTML =
      rows
        .slice(offset, last)
        .map(
          (t, i) => `<button class="tnPerson" data-candidate="${i}">
      <span><b>${esc(t.bemsid)}</b> ${t.priority ? badge("Shortlist " + t.priority, "green") : ""}<small>Add ${esc(join(t.learn))}</small></span>
      <span><strong>${t.options ? fmt(t.options) + (t.options === 1 ? " option" : " options") : "Check capacity"}</strong><small>${t.priority ? fmt(t.additional) + (t.additional === 1 ? " new seat" : " new seats") : fmt(t.uncovered) + " without backup"}</small></span>
      ${ico("arrow", 15)}</button>`,
        )
        .join("") ||
      '<p class="tnEmpty">No matching candidates in this list.</p>';
    if (rows.length > n)
      box.insertAdjacentHTML(
        "beforeend",
        `<div class="tnHead tnPages"><button class="btn" id="tnBack" ${!offset ? "disabled" : ""}>Back</button>
      <span>${offset + 1}–${last} of ${fmt(rows.length)}</span><button class="btn" id="tnNext" ${last === rows.length ? "disabled" : ""}>Next</button></div>`,
      );
    for (const b of box.querySelectorAll("[data-candidate]"))
      b.onclick = () => person(p, rows[offset + Number(b.dataset.candidate)]);
    if ($("#tnNext")) {
      const jump = (delta) => {
        offset += delta;
        people(p, focus);
        box.querySelector("button")?.focus();
      };
      $("#tnBack").onclick = () => jump(-n);
      $("#tnNext").onclick = () => jump(n);
    }
  }

  function person(p, t) {
    const s = t.example;
    openPanel(
      esc(t.bemsid),
      `<section class="tn tnPersonPanel">
      <div class="tnOver">${esc(p.mbu)} · ${esc(p.superintendent)} · Shift ${p.shift_number}</div>
      <h3>Review ${esc(join(t.learn))} training</h3>
      <p>${esc(fleetUnitName(p.team))} · ${esc(roleName(p.role))} · Requires ${esc(path(p))}</p>
      <div class="tnRisk"><strong>${fmt(t.options)} of ${fmt(t.matches)} matching seats offer a same-time option.</strong>
      <p>${fmt(t.direct)} direct · ${fmt(t.options - t.direct)} exchanges · ${fmt(t.uncovered)} currently without backup</p>
      <p>${slackText(t, t.options)} · ${fmt(t.tight)} tight links · ${cost(t.slip_cost)} peak exposure</p></div>
      <h4>Review the evidence</h4>
      <div class="tnEvidence">${trace(s.job)} <span>${esc(s.aircraft)} · ${time(s.start)} ET</span></div>
      <p>${t.method === "direct" ? "After certification this worker could cover the seat at its planned time." : t.method === "exchange" ? "After certification a same-time exchange could work. The incumbent also qualifies for the other assignment." : "The roster matches, but staffing limits or other bookings prevent substitution. No coverage gain counted."}</p>
      ${t.exchange ? `<div class="tnEvidence"><span>Exchange with</span>${trace(t.exchange)}</div>` : ""}
      ${
        t.coverage.length > 1
          ? `<details class="tnPaths"><summary>All ${fmt(t.options)} individual options</summary>
        ${t.coverage.map((x) => `<div class="tnEvidence">${trace(x.job)} ${x.exchange ? `<span>↔</span> ${trace(x.exchange)}` : "<span>Direct</span>"}</div>`).join("")}</details>`
          : ""
      }
      <p>${availability}</p>
      <h4>Before enrollment</h4>
      <p>Confirm the approved work package, course prerequisites, release time and mentor. Check effectiveness, expiry and task-specific assessment before any assignment. Unknown slack is never a training slot.</p>
      <p>${noCredit}</p></section>`,
      "Synthetic certification opportunity",
    );
  }

  function download() {
    const records = [
      [
        "Timeline",
        "Plan",
        "Forecast",
        "Window",
        "Priority",
        "MBU",
        "Position",
        "Team",
        "Shift",
        "Role",
        "Requires",
        "BEMSID",
        "Add one of",
        "Shortlist",
        "Additional seats",
        "Individual options",
        "No backup",
        "Direct",
        "Tight links",
        "Limited slack",
        "Unknown slack",
        "Peak 8h slip (synthetic u)",
        "Example",
        "Mode",
        "Exchange SOI",
        "Possible jobs after certification",
      ],
    ];
    for (const p of rows())
      for (const t of shown(p)) {
        records.push([
          namespace(),
          data.plan_id,
          data.forecast_revision,
          data.window,
          p.rank,
          p.mbu,
          p.superintendent,
          p.team,
          p.shift_number,
          p.role,
          path(p),
          t.bemsid,
          join(t.learn),
          t.priority,
          t.additional,
          t.options,
          t.uncovered,
          t.direct,
          t.tight,
          t.critical,
          t.slack_unknown,
          t.slip_cost ?? "Unknown",
          t.example.job,
          t.method,
          t.exchange,
          t.coverage
            .map((x) => x.job + " [" + (x.position + 1) + "]")
            .join(" | "),
        ]);
      }
    saveCsv(records, "training-" + data.scene);
  }
  return entry;
}
