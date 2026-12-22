"use strict";

// This view only reads results closed by the current snapshot. It never
// updates the frozen list or the separate intrashift tracker.
const fleetGroups = {
  team: "Team",
  superintendent: "Superintendent position",
  mbu: "MBU",
};
const fleetUnitName = (key) => ({ work: "Work", qa: "Quality" })[key] || key;
function fleetScopeOptions(units) {
  const scopes = { "fgi:": "All FGI" };
  for (const k of ["mbu", "superintendent", "team"]) {
    const label = fleetGroups[k];
    for (const unit of units[k])
      scopes[k + ":" + unit] =
        (k === "superintendent" ? "" : label + " · ") + fleetUnitName(unit);
  }
  return scopes;
}
function fleetResults({ current, time, opts, namespace, selection, reviews }) {
  const groups = fleetGroups,
    name = fleetUnitName;
  const shiftName = (t) => date(t.credit_date) + " · Shift " + t.shift_number;
  const showScore = (v) => (v == null ? "—" : v.toFixed(1));
  let selected,
    filters,
    sequence = 0;
  function results(shortcut) {
    const d = current();
    if (d.plan_id !== selected || shortcut === "latest-results") {
      filters = { period: "shift", group: "team", level: "fgi", unit: "" };
      selected = d.plan_id;
    }
    [filters.level, filters.unit] = selection.unit().split(":");
    queueMicrotask(() => refresh());
    return '<section id="evResults" aria-label="Closed shift results" class="fr"></section>';
  }
  function choice(key, label, options, value) {
    return `<label>${esc(label)}<select name="${key}" aria-label="${esc(label)}">${opts(options, value)}</select></label>`;
  }
  function controls(data) {
    const r = data.results,
      f = filters;
    const shifts = Object.fromEntries(
      r.trend
        .slice()
        .reverse()
        .map((t) => [t.scene, shiftName(t)]),
    );
    const days = Object.fromEntries(
      r.trend
        .slice()
        .reverse()
        .map((t) => [
          t.credit_date,
          date(t.credit_date) + ", " + t.credit_date.slice(0, 4),
        ]),
    );
    const scopes = fleetScopeOptions(data.units);
    const timeFields =
      f.period === "shift"
        ? choice(
            "opening",
            "Closed plan",
            shifts,
            f.opening || data.closed_through,
          )
        : (f.period === "day"
            ? choice("date", "Credited day", days, f.date || r.last)
            : choice("start", "First day", days, f.start) +
              choice("end", "Last day", days, f.end)) +
          choice(
            "duty",
            "Shift",
            {
              all: "All shifts",
              1: "1 · Day",
              2: "2 · Evening",
              3: "3 · Overnight",
            },
            f.duty || "all",
          );
    return `<section id="frCriteria" aria-label="Result filters">
       ${choice("period", "Period", { shift: "One shift", day: "One day", range: "Date range" }, r.period)}
       ${timeFields}
       ${choice("scope", "Scope", scopes, f.level + ":" + f.unit)}
       ${choice("group", "Break down by", groups, f.group)}
    </section>`;
  }
  function select(e, r) {
    e.stopPropagation();
    const key = e.target.name;
    const value = e.target.value;
    if (key === "scope") {
      [filters.level, filters.unit] = value.split(":");
      selection.remember(value);
    } else if (key === "period") {
      const { level, unit, group } = filters;
      filters = { period: value, level, unit, group };
      if (value === "range")
        Object.assign(filters, { start: r.first, end: r.last });
      if (value === "day") filters.date = r.last;
    } else filters[key] = value;
    if (filters.period === "range" && filters.start > filters.end) {
      if (key === "start") filters.end = value;
      if (key === "end") filters.start = value;
    }
    refresh(key);
  }
  function chart(t) {
    const width = t.score == null ? 0 : t.score;
    return `<span class="frMeter" aria-hidden="true"><span style="width:${width}%"></span></span>`;
  }
  function headline(r) {
    const s = r.summary,
      c = r.coverage;
    const range =
      r.period === "shift"
        ? shiftName(r.trend.find((x) => x.selected))
        : r.period === "day"
          ? date(filters.date)
          : date(filters.start) + " – " + date(filters.end);
    const alt =
      r.period !== "shift" && r.duty !== "all" ? " · Shift " + r.duty : "";
    const title = (r.unit ? name(r.unit) : "All FGI") + " · " + range + alt;
    shiftStart.status(
      "Results",
      range + alt,
      c.complete ? "Closed period" : "Partial period",
    );
    const explanation = c.complete
      ? "No score for this selection. Check evidence and net planned minutes."
      : "A final score needs all " +
        c.expected +
        " shifts. The breakdown includes only closed shifts.";
    const count =
      s.planned == null
        ? "No frozen work"
        : fmt(s.earned) + " of " + fmt(s.planned) + " SOIs earned";
    return `<div class="frLead evPanel">
      <div class="frScore">
        <div class="evOver">Plan performance ${info("A 0–100 score from standard person-minutes. Opening the next shift closes this result. A dash means evidence or work is missing.")}</div>
        <div class="frGrade"><strong id="frGrade">${showScore(r.score)}</strong> <span>/ 100</span></div>
        <div id="frScope">${esc(title)}</div>
      </div>
      <div class="frFacts">
        <div class="frHeadline"><strong>${count}</strong><span id="frCoverage">${c.closed} of ${c.expected} ${c.expected === 1 ? "shift" : "shifts"} closed</span></div>
        ${r.score === null ? `<p class="frPending">${esc(explanation)}</p>` : ""}
        <dl>${[
          ["Frozen min", s.B],
          ["Earned min", s.P],
          ["Gap min", s.gap],
          ["Unresolved SOIs", s.unresolved],
        ]
          .map(
            ([label, value]) =>
              `<div><dt>${label}</dt><dd>${value == null ? "—" : fmt(value)}</dd></div>`,
          )
          .join("")}</dl>
      </div>
    </div>`;
  }
  function breakdown(r) {
    const rows = r.groups
      .slice()
      .sort(
        (a, b) => (b.gap ?? -1) - (a.gap ?? -1) || a.name.localeCompare(b.name),
      );
    return `<section id="frGroups" class="evPanel">
      <div class="frTitle"><h3>${esc(groups[r.group])} breakdown</h3>${info("Largest gap first. Gap is the frozen plan less verified relief and earned planned work, in standard person-minutes.")}</div>
      <p class="frSmall">${r.coverage.complete ? "Sorted by minutes still due" : "Closed shifts only · partial coverage"}</p>
        ${
          rows
            .map(
              (t) => `<article>
          <div class="frHeadline"><strong>${esc(name(t.name))}</strong><b>${showScore(t.score)} <small>/ 100</small></b></div>
          ${chart(t)}
          <div class="frHeadline frSmall"><span>${fmt(t.earned)} / ${fmt(t.planned)} SOIs</span><span>${fmt(t.gap)} min gap</span></div>
        </article>`,
            )
            .join("") ||
          '<p class="frSmall">No closed assignments match these filters.</p>'
        }
      </section>`;
  }
  function trail(r) {
    const rows = r.trend.filter((t) => t.selected).reverse();
    const scope =
      r.level === "fgi"
        ? ""
        : "&amp;scope=" + encodeURIComponent(r.level + ":" + r.unit);
    return `<section id="frHistory" class="evPanel">
      <div class="frTitle"><h3>Frozen shift plans</h3>${info("Check a plan against the next source snapshot. The board contains the original commitments and crew names. The tracker includes the final posting at Close.")}</div>
      <p class="frSmall">Eastern time · third shift starts the prior evening</p>
      ${
        rows
          .map(
            (t) => `<article>
       <div class="frHeadline"><strong>${shiftName(t)}</strong><b>${showScore(t.score)} <small>/ 100</small></b></div>
       <p class="frSmall">${time(t.cutoff)} to ${time(t.closed_at)} ET<br>Plan ${esc(t.plan_id.slice(0, 12))} · ${t.planned == null ? "No work in scope" : fmt(t.earned) + " / " + fmt(t.planned) + " SOIs"}</p>
       <div class="frLinks">
        <a aria-label="See tracker for ${shiftName(t)}" href="./?cut=${encodeURIComponent(t.scene)}&amp;view=tracker&amp;at=close${t.planned ? scope : ""}#${namespace()}">${scope && !t.planned ? "All FGI tracker" : "See tracker"} ${ico("arrow", 14)}</a>
        <a aria-label="Open board for ${shiftName(t)}" href="./api/v1/${namespace()}/board?scene=${encodeURIComponent(t.scene)}" target="_blank" rel="noopener">Open board ${ico("arrow", 14)}</a>
       </div></article>`,
          )
          .join("") ||
        '<p class="frSmall">No snapshot pairs have closed in this period.</p>'
      }
    </section>`;
  }
  function present(box, data) {
    const r = data.results;
    if (!r) {
      shiftStart.status("Results", "No close yet");
      box.innerHTML =
        '<div class="evPanel frEmpty"><h2>No closed shifts yet</h2><p>The next snapshot closes this frozen list. Choose a later planning cutoff to see the result, or open Tracker to check progress.</p></div>';
      return;
    }
    box.innerHTML = `<div class="frTitle"><h2>Closed shift results</h2><span>Evidence through ${time(data.cutoff)} ET</span></div>
      ${headline(r)}
      ${controls(data)}
      <section class="brCompare evPanel" aria-label="Reviewed plan attainment"><p role="status">Checking approved relief…</p></section>
      <p class="frNote">Synthetic postings are sparse. Review missing confirmations and constraints before interpreting the score. Position and MBU are illustrative groups.</p>
      <div class="frColumns">${breakdown(r)}${trail(r)}</div>
      <details class="evPanel frGuide"><summary>How do I read these results?</summary><div>${scoreDetails()}
      <p>Compare the assignments frozen at the start with confirmations visible at the next snapshot. Temporary progress reports never change the list. An unconfirmed job earns no credit, and a disappearance alone does not prove completion. Inspection estimates earn no SOI credit.</p>
      <p>On the original close, relief is ${fmt(r.summary.E)} minutes, eligible extra work is ${fmt(r.summary.X)} and out-of-sequence work is ${fmt(r.summary.S)}. The gap uses minutes of planned work only. A missing score is never entered as zero.</p>
      <p>Each synthetic team belongs to one MBU. Each shift number has an illustrative superintendent position. There is no connection to an employee record. Third shift at 22:00 Eastern earns the following day’s credit. Its planning date still uses the physical cutoff.</p></div></details>`;
    box
      .querySelector("#frCriteria")
      .addEventListener("change", (e) => select(e, r));
  }
  async function refresh(focus) {
    const box = $("#evResults"),
      d = current(),
      id = ++sequence;
    if (!box || !d) return;
    shiftStart.status("Results", "Checking period");
    const query = new URLSearchParams({
      scene: d.scene,
      ...(d.scene === "initial" ? {} : filters),
    });
    box.setAttribute("aria-busy", "true");
    if (!box.childElementCount)
      box.innerHTML =
        '<p class="evHint" role="status">Reconciling each frozen list to its next snapshot…</p>';
    try {
      if (d.scene !== "initial" && filters.level === "superintendent") {
        const before = await api(namespace() + "/performance?scene=" + d.scene);
        if (id !== sequence || !box.isConnected) return;
        if (before.plan_id !== d.plan_id || before.revision !== d.revision)
          throw Error("Different closing snapshot.");
        if (!before.units.superintendent.includes(filters.unit)) {
          shiftStart.status("Results", "No prior shift");
          box.innerHTML = `<div class="evPanel frEmpty"><h2>No closed shift for ${esc(filters.unit)}</h2><p>Choose a later cutoff to see this position, or review earlier shifts across FGI.</p><button class="btn">All FGI</button></div>`;
          box.querySelector("button").onclick = () => {
            selection.remember("fgi:");
            filters.level = "fgi";
            filters.unit = "";
            refresh();
          };
          return;
        }
      }
      const data = await api(namespace() + "/performance?" + query);
      if (id !== sequence || !box.isConnected) return;
      const r = data.results;
      if (
        current() !== d ||
        ![
          "method",
          "plan_id",
          "forecast_revision",
          "availability_revision",
          "scene",
          "revision",
          "cutoff",
        ].every((k) => data[k] === d[k]) ||
        (r &&
          (r.revision !== d.revision ||
            r.period !== filters.period ||
            r.level !== filters.level ||
            r.unit !== filters.unit ||
            r.group !== filters.group ||
            r.duty !== (filters.duty || "all") ||
            r.trend.some(
              (t) =>
                t.selected !==
                (filters.period === "shift"
                  ? t.scene === (filters.opening || data.closed_through)
                  : (r.duty === "all" || t.kind === r.duty) &&
                    (r.period === "day"
                      ? filters.date === t.credit_date
                      : filters.start <= t.credit_date &&
                        t.credit_date <= filters.end)),
            )))
      )
        throw Error("Result scope changed during refresh.");
      present(box, data);
      if (r) reviews.scores(box, r, { ...filters });
      if (focus)
        box.querySelector(`[name="${focus}"]`)?.focus({ preventScroll: true });
    } catch (e) {
      if (id !== sequence || !box.isConnected) return;
      shiftStart.status("Results", "Unavailable");
      box.innerHTML = `<div class="evPanel frEmpty" role="alert">Results unavailable. ${esc(e.message)} <button class="btn" type="button">Reset filters</button></div>`;
      box.querySelector("button").onclick = () => {
        filters = { period: "shift", group: "team", level: "fgi", unit: "" };
        selection.remember("fgi:");
        refresh();
      };
    } finally {
      if (id === sequence) box.removeAttribute("aria-busy");
    }
  }
  return results;
}
