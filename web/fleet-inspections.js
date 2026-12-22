"use strict";

// Internal review of the immutable SOI plan. The customer page has a separate read model.
function fleetInspections({
  current,
  namespace,
  selection,
  time,
  opts,
  button,
}) {
  let request = 0,
    aircraft = "",
    mode = "all",
    search = "",
    data;
  const labels = {
    recorded: "Recorded",
    firm: "On board",
    forecast: "Forecast",
    unscheduled: "No window",
  };
  const visitKeys = ["opening", "revalidation"];
  const onBoard = (c) => visitKeys.some((k) => c[k].status === "firm");
  const involved = (c) => c.opening.status === "recorded";
  const trace = (key) =>
    button(esc(key), "trace-" + encodeURIComponent(key), "plain");
  const total = (rows, key) => rows.reduce((sum, c) => sum + c[key], 0);
  const dateText = (value) => (value ? esc(time(value)) + " ET" : "Pending");
  const when = (c) =>
    Math.min(
      ...visitKeys.map((k) =>
        c[k].status !== "recorded" && c[k].at ? Date.parse(c[k].at) : Infinity,
      ),
    );

  function entry(shortcut) {
    if (shortcut === "open-findings") {
      aircraft = search = "";
      mode = "issues";
    }
    queueMicrotask(read);
    return '<section class="fq" id="fqPanel" aria-label="Fleet customer inspections"><p class="evHint evPanel" role="status">Checking inspection records and the frozen board…</p></section>';
  }
  async function read() {
    const root = $("#fqPanel"),
      opening = current(),
      id = ++request;
    if (!root || !opening) return;
    root.setAttribute("aria-busy", "true");
    const [level, unit] = selection.unit().split(":");
    const q = new URLSearchParams({ scene: opening.scene, level });
    if (unit) q.set("unit", unit);
    try {
      const r = await api(namespace() + "/inspections?" + q);
      if (!root.isConnected || current() !== opening || request !== id) return;
      if (
        !r.synthetic ||
        r.level !== level ||
        r.unit !== unit ||
        [
          "plan_id",
          "scene",
          "revision",
          "forecast_revision",
          "method",
          "availability_revision",
        ].some((k) => r[k] !== opening[k])
      )
        throw Error(
          "Inspection evidence differs from this shift or organization.",
        );
      data = r;
      render(root);
    } catch (err) {
      if (!root.isConnected || request !== id) return;
      root.innerHTML = `<div class="evPanel evHint"><p role="alert">Inspections unavailable. ${esc(err.message)}</p><button id="fqReset" class="btn">Retry for all FGI</button></div>`;
      $("#fqReset").onclick = () => {
        selection.remember("fgi:");
        read();
      };
    } finally {
      if (root.isConnected && request === id) root.removeAttribute("aria-busy");
    }
  }
  function render(root) {
    const rows = data.checks;
    const aircraftChoices = Object.fromEntries(
      rows.map((c) => [c.aircraft, c.aircraft + " · Line " + c.line]),
    );
    if (!Object.hasOwn(aircraftChoices, aircraft)) aircraft = "";
    const link =
      "./visits.html?" +
      new URLSearchParams({ cut: data.scene, timeline: namespace() });
    root.innerHTML = `<header class="fqHeader">
      <div><h2>Customer inspections</h2>
      <p>${dateText(data.cutoff)} · ${esc(new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", year: "numeric" }).format(new Date(data.cutoff)))} · Shift ${data.shift_number} · Synthetic</p></div>
      <a class="btn" id="fqShare" href="${esc(link)}" target="_blank" rel="noopener noreferrer" aria-label="Customer lookahead, opens in new tab">Customer lookahead ${ico("external", 15)}</a></header>
      <div class="fqFilters">
        <label>Participating organization<select id="fqScope">${opts(fleetScopeOptions(current().reporting.units), selection.unit())}</select></label>
        <label>Aircraft<select id="fqPlane">${opts({ "": "All aircraft", ...aircraftChoices }, aircraft)}</select></label>
        <label>Show<select id="fqMode">${opts({ all: "All inspections", board: "On shift board", active: "Started", issues: "Open findings", ready: "Ready to revalidate" }, mode)}</select></label>
        <label>Find SOI or tag<input id="fqSearch" type="search" value="${esc(search)}" placeholder="Check, line or job"></label>
      </div>
      <div class="fqStats" id="fqStats" aria-live="polite"></div>
      <details class="fqHelp"><summary>What replaces the reserve?</summary>
      <p>Each baseline has a synthetic allowance of 30 possible findings. A real tag replaces one estimate, even after that tag is resolved. An explicit write-up completion clears unused allowance. Revalidation still waits for all open findings. A validation pass is separate from baseline completion.</p>
      <p>Only appointments on the frozen board have a committed crew. Future windows are tentative. A note about a completed step cannot release a successor. The organization filter follows the owners of the SOI and inspection on the opening shift. Related work stays visible for context.</p>
      <p>The standalone customer view starts with all synthetic visits at this cutoff. It omits job details, internal findings, employee assignments and financial data.</p>
      </details>
      <div id="fqList" class="fqList"></div>`;
    $("#fqScope").onchange = (e) => {
      selection.remember(e.target.value);
      read();
    };
    $("#fqPlane").onchange = (e) => {
      aircraft = e.target.value;
      list();
    };
    $("#fqSearch").oninput = (e) => {
      search = e.target.value;
      list();
    };
    $("#fqMode").onchange = (e) => {
      mode = e.target.value;
      list();
    };
    list();
  }
  function list() {
    const query = search.trim().toLowerCase();
    const matches = {
      all: () => true,
      board: onBoard,
      active: involved,
      issues: (c) => c.outstanding > 0,
      ready: (c) => c.can_validate,
    };
    const rows = data.checks
      .filter(
        (c) =>
          (!aircraft || c.aircraft === aircraft) &&
          matches[mode](c) &&
          [c.soi, c.key, c.aircraft, c.line, ...c.findings.map((t) => t.job)]
            .join(" ")
            .toLowerCase()
            .includes(query),
      )
      .sort(
        (a, b) =>
          Number(involved(b)) - Number(involved(a)) ||
          Number(onBoard(b)) - Number(onBoard(a)) ||
          when(a) - when(b) ||
          a.key.localeCompare(b.key),
      );
    const tile = (label, n, hint) =>
      `<div><span>${label}</span><strong>${fmt(n)}</strong><small>${hint}</small></div>`;
    const issued = rows.reduce((sum, c) => sum + c.findings.length, 0);
    $("#fqStats").innerHTML =
      tile(
        "Baseline checks",
        rows.length,
        rows.filter(involved).length + " started",
      ) +
      tile("On shift board", rows.filter(onBoard).length, "Firm visits") +
      tile("Reserve", total(rows, "remaining"), "Estimated findings") +
      tile(
        "Open findings",
        total(rows, "outstanding"),
        fmt(issued) + " tags issued",
      );
    $("#fqList").innerHTML =
      rows.map(card).join("") ||
      '<p class="evHint evPanel">No inspections match these filters.</p>';
  }
  function appointment(label, visit) {
    return `<div class="fqWindow"><span>${label}</span>
      <b class="fqStatus ${esc(visit.status)}">${esc(labels[visit.status])}</b>
      <strong>${visit.at ? dateText(visit.at) : "Time unknown"}</strong>
      ${visit.end ? `<small>Until ${dateText(visit.end)}</small>` : ""}
      ${visit.crew.length ? `<small>Inspector · ${esc(visit.crew.join(", "))}</small>` : ""}</div>`;
  }
  function card(c) {
    const count = c.findings.length;
    const unused = Math.max(0, c.expected - count - c.remaining);
    const released = c.writeup
      ? `Write-up complete · ${dateText(c.writeup)} · ${unused} unused estimates released`
      : c.opening.status === "recorded"
        ? "Waiting for write-up completion"
        : "Awaiting inspection start";
    const tagRows = c.findings
      .map(
        (t) =>
          `<li>${trace(t.job)}<span>${esc(t.state)} · ${t.resolved ? dateText(t.resolved) : t.scheduled ? (t.committed ? "On board · " : "Forecast · ") + dateText(t.scheduled) : "No scheduled time"}</span></li>`,
      )
      .join("");
    return `<article class="fqCard" data-inspection="${esc(c.key)}">
      <header><div><small>${esc(c.aircraft)} · Line ${esc(c.line)}</small><h3>${esc(c.soi)}</h3></div>
      <b class="fqStage">${esc(c.phase)}</b></header>
      <div class="fqWindows">${appointment("Initial inspection", c.opening)}${appointment("Revalidation", c.revalidation)}</div>
      <div class="fqDemand"><strong>${fmt(count)} issued · ${fmt(c.outstanding)} open · ${fmt(c.remaining)} reserved</strong>
      <p>${released}</p></div>
      <details><summary>Findings and baseline SOI</summary>
        <p>${trace(c.key)} · ${c.closed ? "Completed " + dateText(c.closed) : "Forecast finish · " + dateText(c.baseline_finish)}</p>
        <p>Allowance ${fmt(c.expected)} · ${fmt(c.reserve_minutes)} reserve minutes · ${fmt(c.open_minutes)} open rework minutes</p>
        ${tagRows ? `<ul>${tagRows}</ul>` : "<p>No findings issued at this cutoff.</p>"}
      </details></article>`;
  }
  return entry;
}
