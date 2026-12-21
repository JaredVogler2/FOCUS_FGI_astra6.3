"use strict";

// Review events have a separate lifecycle from the immutable shift evidence.
// Hosted exercises keep only the synthetic event inputs in the current tab.
function fleetReviews({ current, namespace, time, opts, selection }) {
  let live,
    currentOpening,
    horizon,
    filter = "",
    selectedJob = "",
    step = 0,
    pageAt = 0,
    saving = false;
  const storage = () =>
    "focus.fgi.blockers.v1@" +
    new URL(".", location.href).pathname +
    namespace();
  const labelScore = (value) => (value == null ? "—" : value.toFixed(1));
  const team = (name) => (name ? fleetUnitName(name) : "Owner unknown");
  const target = (item) =>
    item
      ? [team(item.team), item.mbu, item.superintendent, item.aircraft]
          .filter(Boolean)
          .join(" · ")
      : "Owner unknown";
  const map = (items) => Object.fromEntries(items.map((key) => [key, key]));
  function readJournal(key) {
    if (!reviewTab.enabled) return;
    let saved;
    try {
      const raw = sessionStorage.getItem(key);
      if (!raw) return [];
      saved = JSON.parse(raw);
      if (!Array.isArray(saved)) throw Error();
    } catch {
      throw Error(
        "Cannot read this tab’s reviews. Check session storage or reset this blocker trial.",
      );
    }
    return saved;
  }
  async function request(options) {
    const d = current(),
      timeline = namespace(),
      key = storage();
    const journal = readJournal(key);
    const body = { timeline, scene: d.scene, plan_id: d.plan_id, ...options };
    if (journal) body.journal = journal;
    const r = await api("blocker-review", body);
    if (
      !r.synthetic ||
      r.plan_id !== d.plan_id ||
      r.scene !== d.scene ||
      r.timeline !== timeline ||
      r.revision !== d.revision ||
      r.policy !== "synthetic-whole-missed-soi-v1" ||
      (r.storage === "tab") !== !!journal
    )
      throw Error(
        "The selected plan or review source changed. Refresh to continue.",
      );
    if (options.event) {
      if (
        !r.appended ||
        r.version !== options.version + 1 ||
        r.appended.at !== d.scene
      )
        throw Error("No matching review confirmation.");
      if (journal) {
        if (JSON.stringify(journal) !== JSON.stringify(readJournal(key)))
          throw Error("Review changed. Refresh the queue.");
        sessionStorage.setItem(key, JSON.stringify(journal.concat(r.appended)));
      }
    }
    return r;
  }

  function clearTab() {
    if (saving || !reviewTab.enabled) return;
    if (
      confirm(
        "Clear this timeline’s synthetic blocker reports and decisions in this tab?",
      )
    ) {
      sessionStorage.removeItem(storage());
      filter = "";
      refresh();
    }
  }

  function download() {
    const doc = {
      policy: live.policy,
      scene: live.scene,
      plan: live.plan_id,
      timeline: live.timeline,
      scope: { level: live.level, unit: live.unit },
      cases: live.cases,
    };
    const href = URL.createObjectURL(
      new Blob([JSON.stringify(doc, null, 2)], { type: "application/json" }),
    );
    const link = document.createElement("a");
    link.href = href;
    link.download =
      "synthetic-reviews-" + live.timeline + "-" + live.scene + ".json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(href), 3000);
  }

  const choice = (label, id, pairs, value) =>
    `<label>${esc(label)}<select id="${id}">${opts(pairs, value)}</select></label>`;
  function entry() {
    const id = namespace() + ":" + current().plan_id;
    if (id !== horizon) {
      horizon = id;
      currentOpening = undefined;
      filter = "";
      selectedJob = "";
    }
    pageAt = 0;
    queueMicrotask(refresh);
    return '<section class="br" id="brView" aria-label="Blocker review"><p class="evHint" role="status">Checking frozen work and review history…</p></section>';
  }
  function pick(opening, job = "") {
    horizon = namespace() + ":" + current().plan_id;
    currentOpening = opening;
    selectedJob = job;
    filter = "";
    pageAt = 0;
  }
  async function refresh() {
    const panel = $("#brView"),
      d = current(),
      order = ++step;
    if (!panel || !d) return;
    const [level, unit] = selection.unit().split(":");
    panel.setAttribute("aria-busy", "true");
    try {
      const info = await request({ opening: currentOpening, level, unit });
      if (!panel.isConnected || d !== current() || step !== order) return;
      if (
        info.level !== level ||
        info.unit !== unit ||
        (currentOpening && currentOpening !== info.opening)
      )
        throw Error("Different reporting scope.");
      currentOpening = info.opening;
      render(panel, info);
      if (selectedJob) {
        const key = selectedJob;
        selectedJob = "";
        if (!drawer.open && info.duties.some((x) => x.job === key)) report(key);
        else
          toast(
            "Choose the opening shift and organization for this assignment.",
          );
      }
    } catch (err) {
      if (!panel.isConnected || order !== step) return;
      panel.innerHTML = `<div class="evPanel brCard"><p role="alert">Reviews unavailable. ${esc(err.message)}</p>
        <button class="btn" id="brAgain">Show all FGI</button>
        ${reviewTab.enabled ? '<button class="btn" id="brClear">Reset this blocker trial</button>' : ""}</div>`;
      $("#brAgain").onclick = () => {
        selection.remember("fgi:");
        currentOpening = undefined;
        refresh();
      };
      if ($("#brClear")) $("#brClear").onclick = clearTab;
    } finally {
      if (order === step) panel.removeAttribute("aria-busy");
    }
  }

  function render(panel, data) {
    live = data;
    const r = live.score;
    const openings = Object.fromEntries(
      [...data.openings]
        .reverse()
        .map((s) => [
          s.scene,
          date(s.credit_date) +
            " · Shift " +
            s.shift_number +
            (s.scene === data.scene ? " · Open" : " · Closed"),
        ]),
    );
    const count = live.cases.filter(
      (x) => x.pending.length || x.status === "Awaiting decision",
    ).length;
    const relief = r?.adjusted.E || 0;
    const tile = (name, value, sub) =>
      `<div><span>${name}</span><strong>${value}</strong><small>${sub}</small></div>`;
    const desks = [
      ...new Set(Object.values(data.routes).flat()),
      data.reviewer,
    ];
    const owners = Array.from(
      new Set(data.cases.map((x) => x.source?.team).filter(Boolean)),
    );
    const options = {
      "": "All reviewers",
      ...map(desks),
      [data.owner_role]: "Predecessor teams",
      ...Object.fromEntries(
        owners.map((t) => ["team/" + t, "Owner · " + team(t)]),
      ),
    };
    if (!Object.hasOwn(options, filter)) filter = "";
    panel.innerHTML = `
      <div class="brTitle"><div><h2>Blocker review</h2><p>Evidence through ${time(data.cutoff)} ET. Reports never change a frozen plan.</p></div>
      <button class="btn primary" id="brReport" ${data.duties.length ? "" : "disabled"}>${ico("flag", 16)} Report blocker</button></div>
      <div class="brFilters">${choice("Opening shift", "brOpening", openings, data.opening)}
      ${choice("Impacted organization", "brScope", fleetScopeOptions(data.units), data.level + ":" + data.unit)}</div>
      <div class="brMetrics evPanel">
        ${tile("Original score", labelScore(r?.raw.score), r ? "At close" : "After close")}
        ${tile("Adjusted score", labelScore(r?.adjusted.score), r ? "Reviewed target" : "After close")}
        ${tile("Relief", fmt(relief) + " min", "Approved only")}
        ${tile("Earned", r?.raw.P == null ? "—" : fmt(r.raw.P) + " min", "Confirmed output")}
      </div>
      ${r ? math(r.raw, r.adjusted) : ""}
      <div class="brColumns">
      <div class="evPanel brCard"><h3>Review queue <span class="count">${count} pending</span></h3>
        <p>All openings through this cutoff for the impacted organization.</p>
        ${choice("Review desk or work owner", "brDesk", options, filter)}
        <div id="brCases"></div>
      </div>
      <div class="evPanel brCard"><h3>Check predecessor delays</h3>
        <p id="brSignal"></p>
        <div id="brDiscover"></div>
        <button class="plain" id="brMissing">Report a missing link →</button>
      </div></div>
      <details class="evPanel brCard"><summary>Who reviews the report and how does the score change?</summary>
        <p>A recorded prerequisite can be late. A missing link requires a report with the related SOI. Manufacturing engineering and Industrial engineering each check both types. The predecessor team can acknowledge its assignment. This records who owns the work, without assigning fault.</p>
        <p>The independent reviewer can approve only after every required group confirms that the blocker prevented the whole missed assignment. Completion never earns relief. A confirmed miss stays in the raw record. The adjusted score uses the same earned minutes and removes the missed SOI’s frozen person-minutes from the target once. A reversal restores the target. An unknown result or a zero target has no score.</p>
        <p>One synthetic reviewer may try different roles. A real system needs independent authenticated reviewers and evidence. These demonstrations have no authority to release work, alter the network or grade employees.</p>
      </details>
      <div class="brFoot"><span>${data.storage === "tab" ? "Synthetic decisions stay in this tab." : "Synthetic decisions stay in the local review log."} No private information.</span>
        <button class="plain" id="brDownload">Export reviews</button>
        ${data.storage === "tab" ? '<button id="brClear" class="plain">Reset this blocker trial</button>' : ""}</div>`;
    $("#brOpening").onchange = (e) => {
      currentOpening = e.target.value;
      pageAt = 0;
      refresh();
    };
    $("#brScope").onchange = (e) => {
      selection.remember(e.target.value);
      pageAt = 0;
      refresh();
    };
    $("#brDesk").onchange = (e) => {
      filter = e.target.value;
      showCases();
    };
    $("#brReport").onclick = () => report();
    $("#brMissing").onclick = () => report();
    $("#brMissing").disabled = !data.duties.length;
    $("#brDownload").onclick = download;
    if ($("#brClear")) $("#brClear").onclick = clearTab;
    showCases();
    discover();
  }

  function showCases() {
    const rows = live.cases.filter(
      (c) =>
        !filter ||
        c.routed_to.includes(filter) ||
        (filter === live.reviewer &&
          (c.status === "Awaiting decision" || c.resolution)) ||
        (filter === live.owner_role && c.source?.team) ||
        (c.source?.team && filter === "team/" + c.source.team),
    );
    $("#brCases").innerHTML =
      rows
        .map(
          (c) => `<button class="brIssue" data-case="${c.id}">
      <span><b>#${c.id} · ${esc(live.labels[c.cause])}</b>${badge(c.status, c.status === "Approved" ? "green" : c.status === "Declined" ? "red" : "blue")}</span>
      <strong>${esc(c.job)} · ${esc(team(c.affected.team))}</strong>
      <small>${esc(c.reference)} · ${esc(c.opening)} · ${fmt(c.minutes)} min</small>
      <small>${esc(c.pending.length ? "Waiting for " + c.pending.join(" and ") : c.reason || c.status)}</small>
      ${c.source ? `<small>Work owner · ${esc(target(c.source))}</small>` : ""}
    </button>`,
        )
        .join("") || '<p class="brBlank">No reports in this queue.</p>';
    for (const b of $("#brCases").querySelectorAll("button"))
      b.onclick = () => thread(+b.dataset.case);
  }

  function discover() {
    const rows = live.duties.filter((d) => d.delayed.length);
    $("#brSignal").textContent = live.closed
      ? fmt(rows.length) +
        " missed SOIs had a prerequisite still open or late at the planned start. Check causality before reporting."
      : "This opening is still active. The next cutoff checks the outcome. You can report a blocker now.";
    const list = $("#brDiscover");
    list.innerHTML =
      rows
        .slice(pageAt, pageAt + 4)
        .map((d, i) => {
          const p = d.delayed[0];
          return `<button class="brIssue" data-index="${i}">
        <span><b>${esc(d.job)} · ${fmt(d.minutes)} min</b>${ico("arrow", 16)}</span>
        <small>Waiting on ${esc(p.job)} · ${esc(team(p.team))}${d.delayed.length > 1 ? " + " + (d.delayed.length - 1) : ""}</small>
      </button>`;
        })
        .join("") +
      (rows.length > 4
        ? `<div class="brPager"><button id="brPrev" class="btn" ${!pageAt ? "disabled" : ""}>Back</button>
      <span>${pageAt + 1}–${Math.min(pageAt + 4, rows.length)} of ${rows.length}</span><button id="brNext" class="btn" ${pageAt + 4 >= rows.length ? "disabled" : ""}>Next</button></div>`
        : "");
    for (const b of list.querySelectorAll("[data-index]")) {
      const d = rows[pageAt + Number(b.dataset.index)];
      b.onclick = () => report(d.job, d.delayed[0].job);
    }
    if ($("#brPrev"))
      $("#brPrev").onclick = () => {
        pageAt -= 4;
        discover();
      };
    if ($("#brNext"))
      $("#brNext").onclick = () => {
        pageAt += 4;
        discover();
      };
  }

  function report(job = "", predecessor = "") {
    if (!live.duties.length) return;
    const initial =
      job ||
      live.duties.find((x) => x.outcome === "Still open")?.job ||
      live.duties[0].job;
    const choices = Object.fromEntries(
      live.duties.map((d) => [
        d.job,
        d.job + " · " + team(d.team) + " · " + d.outcome,
      ]),
    );
    openPanel(
      "Report a blocker",
      `<form id="brNew" class="brForm">
      <p>${esc($("#brOpening").selectedOptions[0].textContent)} · Original work list</p>
      <label>Find a frozen SOI<input type="search" id="brSearch" autocomplete="off" placeholder="Filter by SOI or aircraft"></label>
      ${choice("Impacted SOI", "brJob", choices, initial)}
      <p id="brTask"></p>
      ${choice("What blocked the work?", "brCause", live.labels, predecessor ? "delay" : "missing")}
      <div id="brReference"></div>
      <div class="brRoute" id="brRoute"></div>
      ${choice("Report as", "brBy", map(live.reporters), live.reporters[0])}
      <label>What did you observe?<input id="brNote" maxlength="240" required placeholder="Use only synthetic observations"></label>
      <p role="alert" class="error"></p>
      <button class="btn primary" type="submit">Send for review</button></form>`,
      "Submitting does not change the plan or the score.",
    );
    const form = $("#brNew");
    function arrange() {
      const d = live.duties.find((x) => x.job === $("#brJob").value);
      form.querySelector("button").disabled = !d;
      $("#brTask").textContent = d
        ? d.aircraft +
          " · " +
          time(d.start) +
          " ET · " +
          d.minutes +
          " person-minutes"
        : "No matching SOI.";
      const kind = $("#brCause").value;
      $("#brRoute").textContent =
        "Required review · " + live.routes[kind].join(" and ");
      const related = kind === "delay" || kind === "missing";
      const prior = $("#brRef")?.value;
      const examples =
        kind === "delay"
          ? d?.delayed || []
          : live.duties.filter((x) => x.job !== d?.job);
      $("#brReference").innerHTML =
        `<label>${related ? "Predecessor SOI key" : "Evidence or ticket ID"}
        <input id="brRef" placeholder="${related ? "Enter the exact job key" : "Synthetic reference"}" list="brKeys" maxlength="80" autocomplete="off" required></label>
        <datalist id="brKeys">${examples.map((x) => `<option value="${esc(x.job)}">${esc(team(x.team))}</option>`).join("")}</datalist>
        <p>${kind === "missing" ? "Use a proposed predecessor absent from the network. You can type a job outside this list. An unmatched reference stays with engineering for investigation." : kind === "delay" ? "Use a recorded finish prerequisite. Choose missing precedence if the link is absent." : "Reference the evidence needed by the reviewing group."}</p>`;
      $("#brRef").value =
        kind === "delay" ? predecessor || examples[0]?.job || "" : prior || "";
      predecessor = "";
    }
    $("#brSearch").oninput = (e) => {
      const needle = e.target.value.trim().toLowerCase();
      const selected = $("#brJob").value;
      const visible = Object.fromEntries(
        Object.entries(choices).filter(([job, label]) =>
          label.toLowerCase().includes(needle),
        ),
      );
      $("#brJob").innerHTML = opts(visible, selected);
      if (selected !== $("#brJob").value) $("#brRef").value = "";
      arrange();
    };
    $("#brJob").onchange = () => {
      $("#brRef").value = "";
      arrange();
    };
    $("#brCause").onchange = () => {
      $("#brRef").value = "";
      arrange();
    };
    arrange();
    form.onsubmit = (e) => {
      e.preventDefault();
      e.stopPropagation();
      save(form, {
        action: "report",
        by: $("#brBy").value,
        opening: live.opening,
        plan: live.opening_id,
        job: $("#brJob").value,
        cause: $("#brCause").value,
        reference: $("#brRef").value.trim(),
        note: $("#brNote").value.trim(),
      });
    };
  }

  function thread(id) {
    const c = live.cases.find((x) => x.id === id);
    if (!c) return;
    const desks = [...c.pending];
    if (c.source?.team && !c.seen) desks.push(live.owner_role);
    if (c.status === "Awaiting decision" || c.status === "Approved")
      desks.push(live.reviewer);
    const history = c.history
      .map(
        (h) => `<div class="brEvent"><b>${esc(h.by)} · ${esc(h.action)}</b>
        <small>${esc(h.at)} cutoff</small><p>${esc(h.note)}</p></div>`,
      )
      .join("");
    const actionLabels = {
      acknowledge: "Acknowledge ownership",
      confirm: "Confirm blocker",
      decline: "Decline",
      approve: "Approve full relief",
      deny: "Deny relief",
      reverse: "Reverse relief",
    };
    const statuses = c.routed_to
      .map(
        (d) =>
          `<li>${esc(d)} <b>${esc(c.decisions[d] ? (c.decisions[d] === "confirm" ? "Confirmed" : "Declined") : "Pending")}</b></li>`,
      )
      .join("");
    const decision = desks.length
      ? `<form id="brRespond" class="brForm">
       ${choice("Respond as", "brDeskRole", map(desks), desks[0])}
       <label>Decision<select id="brDecision"></select></label><p id="brPolicy"></p>
       <label>Evidence and rationale<input id="brRationale" maxlength="240" placeholder="Synthetic review detail" required></label>
       <p role="alert" class="error"></p><button class="btn primary" type="submit">Record decision</button>
    </form>`
      : "";
    const source = c.source
      ? `<p>Predecessor owner · ${esc(target(c.source))} · ${c.seen ? "Acknowledged" : "Awaiting acknowledgment"}</p>`
      : ["missing", "delay"].includes(c.cause)
        ? "<p>Predecessor owner unknown</p>"
        : "";
    openPanel(
      "Review #" + id,
      `<div class="brThread">
      <h3>${esc(live.labels[c.cause])}</h3>
      <p><b>${esc(c.job)}</b> · ${esc(c.opening)} opening · ${esc(c.outcome)}</p>
      <p>Impacted team · ${esc(target(c.affected))}</p>
      <p>Reference · <b>${esc(c.reference)}</b></p>${source}
      <ul>${statuses}</ul>
      <div class="brRoute"><strong>${esc(c.status)} · ${fmt(c.relieved)} of ${fmt(c.minutes)} min relieved</strong>
      <p>${esc(c.reason || "Relief can lower the expected target once. It never earns output.")}</p></div>
      ${decision}<h3>Review history</h3>${history}</div>`,
      "Synthetic roles for testing. No live approval or change to the network.",
    );
    const form = $("#brRespond");
    if (!form) return;
    function controls() {
      const by = $("#brDeskRole").value;
      const keys =
        by === live.owner_role
          ? ["acknowledge"]
          : by === live.reviewer
            ? c.status === "Approved"
              ? ["reverse"]
              : ["approve", "deny"]
            : ["confirm", "decline"];
      $("#brDecision").innerHTML = opts(
        Object.fromEntries(keys.map((key) => [key, actionLabels[key]])),
        keys[0],
      );
      $("#brPolicy").textContent =
        by === live.owner_role
          ? "Acknowledgment records receipt of the issue. It does not assign blame or award relief."
          : by === live.reviewer
            ? "Check the supporting evidence. Approve only when the blocker prevented the whole missed assignment. Reversals restore the target."
            : "Confirm only if the evidence shows the blocker prevented this whole assignment. Keep proposed network changes in engineering review.";
    }
    $("#brDeskRole").onchange = controls;
    controls();
    form.onsubmit = (e) => {
      e.preventDefault();
      e.stopPropagation();
      save(form, {
        action: $("#brDecision").value,
        by: $("#brDeskRole").value,
        id,
        note: $("#brRationale").value.trim(),
      });
    };
  }

  async function save(form, event) {
    const panel = $("#brView"),
      d = current(),
      base = live;
    if (!panel || saving) return;
    saving = true;
    form.querySelector("button").disabled = true;
    const id = ++step;
    try {
      const info = await request({
        opening: base.opening,
        level: base.level,
        unit: base.unit,
        version: base.version,
        event,
      });
      if (current() !== d || !panel.isConnected || step !== id) return;
      filter = "";
      render(panel, info);
      if (activePanel(form)) thread(event.id || info.version);
      toast(
        event.action === "report" ? "Reported for review" : "Review recorded",
      );
    } catch (err) {
      if (activePanel(form))
        form.querySelector("[role=alert]").textContent = err.message;
    } finally {
      saving = false;
      if (activePanel(form)) form.querySelector("button").disabled = false;
    }
  }

  function math(raw, adjusted) {
    const show = (id, row) => {
      if (
        !row ||
        row.P == null ||
        row.B == null ||
        row.E == null ||
        row.B === row.E
      )
        return id + " · No complete score";
      return (
        id +
        " · 100 × " +
        fmt(row.P) +
        " ÷ " +
        fmt(row.B - row.E) +
        " = " +
        labelScore(row.score)
      );
    };
    const changed =
      adjusted.E > raw.E && raw.score != null && adjusted.score != null;
    const gain = changed
      ? 100 * raw.P * (1 / (adjusted.B - adjusted.E) - 1 / (raw.B - raw.E))
      : 0;
    const change = changed
      ? `<p>Target ${fmt(raw.B - raw.E)} → ${fmt(adjusted.B - adjusted.E)} person-minutes. ${gain === 0 ? "No change in attainment." : "Change before rounding · +" + (gain < 0.001 ? "less than 0.001" : gain.toFixed(3)) + " points."}${gain && raw.score === adjusted.score ? " Both scores round to the same tenth." : ""}</p>`
      : "";
    return `${change}<details class="brMath"><summary>How the 0–100 score works</summary>
      <p>Plan attainment is the share of frozen person-minutes earned by confirmed completions. These synthetic shifts have no extra-work credit or sequence deductions.</p>
      <p>${show("Original", raw)}</p><p>${show("Adjusted", adjusted)}</p>
      <p>Verified relief lowers the target once. Earned output stays at ${raw?.P == null ? "an unknown value" : fmt(raw.P) + " minutes"}. The score does not measure fleet penalty or individual proficiency.</p>
    </details>`;
  }

  async function scores(box, r, query) {
    const d = current(),
      root = box.querySelector(".brCompare");
    if (!root) return;
    const selected = r.trend.filter((s) => s.selected);
    const key = selected.length === 1 ? selected[0].scene : "";
    const link = `<button class="plain" data-action="econ:cases-${key}">Review blockers →</button>`;
    try {
      const { raw, adjusted } = await request({ performance: query });
      if (!root.isConnected || current() !== d) return;
      if (
        raw.score !== r.score ||
        raw.summary.B !== r.summary.B ||
        raw.summary.P !== r.summary.P ||
        adjusted.summary.P !== raw.summary.P ||
        adjusted.summary.B !== raw.summary.B ||
        raw.coverage.complete !== r.coverage.complete ||
        adjusted.coverage.complete !== r.coverage.complete ||
        JSON.stringify(raw.trend.map((x) => [x.selected, x.plan_id])) !==
          JSON.stringify(r.trend.map((x) => [x.selected, x.plan_id]))
      )
        throw Error("Score evidence differs from the selected plan.");
      const changes = (r.coverage.complete ? adjusted.groups : [])
        .filter((t) => t.E)
        .map(
          (t) =>
            `<span>${esc(team(t.name))} · ${fmt(t.E)} min · ${labelScore(t.score)} adjusted</span>`,
        );
      root.innerHTML = `<div class="brTitle"><div><h3>Plan attainment · 0–100</h3>
      <p>Original <b>${labelScore(raw.score)}</b> &nbsp; Adjusted <b>${labelScore(adjusted.score)}</b>
       &nbsp; Approved relief <b>${adjusted.summary.E == null ? "—" : fmt(adjusted.summary.E) + " min"}</b></p></div>${link}</div>
       ${changes.length ? `<div class="brChanges">${changes.join("")}</div>` : ""}
       ${r.coverage.complete ? math(r.summary, adjusted.summary) : "<p>Incomplete period. Both overall scores are withheld.</p>"}`;
    } catch (err) {
      if (root.isConnected)
        root.innerHTML = `<p>Adjusted result unavailable. ${esc(err.message)}</p>${link}`;
    }
  }
  return { entry, pick, scores };
}
