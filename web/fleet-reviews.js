"use strict";

// Review events have a separate lifecycle from the immutable shift evidence.
// Hosted exercises keep only the synthetic event inputs in the current tab.
function fleetReviews({ current, namespace, time, opts, selection }) {
  let live,
    currentOpening,
    horizon,
    filter = "",
    queueMode = "all",
    teamSearch = "",
    selectedJob = "",
    focusJob,
    jumpToTeam = false,
    jumpToMisses = false,
    step = 0,
    pageAt = 0,
    logPeriod = "day",
    missGroup = "",
    needSearch = "",
    saving = false;
  const storage = () =>
    "focus.fgi.blockers.v2@" +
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
    // Keep ordinary period reads GET-only. Tab evidence stays in a request
    // body whenever present. Never put a teammate's notes in a URL.
    const r =
      options.performance && !options.event && !journal?.length
        ? await api(
            "blocker-review?" +
              new URLSearchParams({
                timeline,
                scene: d.scene,
                plan_id: d.plan_id,
                ...options.performance,
              }),
          )
        : await api("blocker-review", body);
    if (
      !r.synthetic ||
      r.plan_id !== d.plan_id ||
      r.scene !== d.scene ||
      r.timeline !== timeline ||
      r.revision !== d.revision ||
      r.policy !== "synthetic-miss-reasons-v2" ||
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
      teamSearch = "";
      queueMode = "all";
      filter = "";
      refresh();
    }
  }

  function download() {
    const doc = {
      synthetic: true,
      policy: live.policy,
      version: live.version,
      revision: live.revision,
      cutoff: live.cutoff,
      score: live.score,
      scene: live.scene,
      plan: live.plan_id,
      timeline: live.timeline,
      scope: { level: live.level, unit: live.unit },
      cases: live.cases,
      opening: live.opening,
      opening_plan: live.opening_id,
      automatically_captured: live.miss_census,
      misses: live.duties.filter((x) => x.capture),
      unresolved: live.duties.filter((x) => x.outcome === "Unresolved"),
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
  let watching = false;
  function entry(shortcut) {
    // The app helpers and hosted-mode flag are available only after boot.
    if (!watching && !reviewTab.enabled) {
      window.addEventListener("focus", checkShared);
      document.addEventListener("visibilitychange", checkShared);
      setInterval(checkShared, 60000);
      watching = true;
    }
    const id = namespace() + ":" + current().plan_id;
    if (id !== horizon) {
      horizon = id;
      teamSearch = "";
      queueMode = "all";
      currentOpening = undefined;
      filter = "";
      selectedJob = "";
      jumpToTeam = false;
      jumpToMisses = false;
      missGroup = "";
      needSearch = "";
    }
    pageAt = 0;
    const queue = shortcut === "team-queue";
    if (focusJob) {
      const { timeline, opening, scene, job, destination } = focusJob;
      focusJob = undefined;
      if (timeline === namespace() && scene === current().scene) {
        pick(opening);
        if (destination === "team") {
          teamSearch = job;
          logPeriod = "shift";
          jumpToTeam = true;
        } else {
          needSearch = job;
          jumpToMisses = true;
          missGroup = destination === "unresolved" ? "unresolved" : "";
        }
      }
    }
    if (queue) pick(current().scene);
    queueMicrotask(() => refresh(false, queue));
    return '<section class="br" id="brView" aria-label="Blocker review"><p class="evHint" role="status">Checking frozen work and review history…</p></section>';
  }
  function pick(opening, job = "", followup = false, suggestion) {
    horizon = namespace() + ":" + current().plan_id;
    currentOpening = opening;
    teamSearch = "";
    queueMode = "all";
    selectedJob = job ? { key: job, suggestion } : "";
    jumpToMisses = followup;
    jumpToTeam = false;
    missGroup = followup ? "automatic" : "";
    needSearch = "";
    filter = "";
    pageAt = 0;
  }
  function checkShared() {
    if (
      !reviewTab.enabled &&
      !document.hidden &&
      !saving &&
      !drawer.open &&
      $("#brView") &&
      !$("#brView[aria-busy]") &&
      !$("#brView :focus")
    )
      refresh(true);
  }
  async function refresh(background = false, queue = false) {
    const panel = $("#brView"),
      d = current(),
      order = ++step;
    if (!panel || !d) return;
    if (!background) shiftStart.status("Team reasons", "Checking shift");
    const [level, unit] = selection.unit().split(":");
    panel.setAttribute("aria-busy", "true");
    // Do not allow a report or export against the previous opening or scope
    // while the user sees the new selection. Background reads stay unobtrusive.
    if (
      !background &&
      live &&
      (currentOpening !== live.opening ||
        level !== live.level ||
        unit !== live.unit)
    )
      panel.innerHTML =
        '<p class="evHint" role="status">Checking assignments for the selected shift and organization…</p>';
    try {
      const info = await request({ opening: currentOpening, level, unit });
      if (!panel.isConnected || d !== current() || step !== order) return;
      if (
        info.level !== level ||
        info.unit !== unit ||
        (currentOpening && currentOpening !== info.opening)
      )
        throw Error("Different reporting scope.");
      if (
        background &&
        (drawer.open ||
          saving ||
          $("#brView :focus") ||
          info.version === live?.version)
      )
        return;
      currentOpening = info.opening;
      render(panel, info);
      // A shortcut may select the waiting list. Never infer a reviewer.
      if (queue && !drawer.open) $("#brGoQueue").click();
      if (selectedJob) {
        const { key, suggestion } = selectedJob;
        selectedJob = "";
        if (!drawer.open && info.duties.some((x) => x.job === key))
          report(
            key,
            "",
            suggestion === null ? "other" : suggestion,
            suggestion !== undefined,
          );
        else
          toast(
            "Choose the opening shift and organization for this assignment.",
          );
      }
    } catch (err) {
      if (!panel.isConnected || order !== step) return;
      if (background) {
        const target = $("#brSync");
        if (target)
          target.textContent =
            "Refresh failed. Check the shared log before reporting.";
        return;
      }
      shiftStart.status("Team reasons", "Unavailable");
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
    const waiting = live.cases.filter((c) => actions(c).length).length;
    const opening = data.openings.find((s) => s.scene === data.opening);
    shiftStart.status(
      data.closed ? "Closed reasons" : "Open reasons",
      date(opening.credit_date) + " · Shift " + opening.shift_number,
    );
    const toggle = data.closed ? data.scene : data.openings.at(-2)?.scene;
    const m = data.miss_census;
    const shortcut = (id, label, n) =>
      `<button id="${id}"><strong>${fmt(n)}</strong>${label}</button>`;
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
    for (const key of Object.keys(options)) {
      const n = data.cases.filter((c) => needsAction(c, key)).length;
      options[key] += " · " + fmt(n) + " waiting";
    }
    panel.innerHTML = `
      <div class="brTitle"><div><h2>Reasons &amp; review</h2><p>Review cutoff · ${time(data.cutoff)} ET. The opening plan stays frozen.</p></div>
      <div class="brOpenActions">
      ${toggle ? `<button class="btn" id="brSwitch">${data.closed ? "Go to open shift" : "See last close"}</button>` : ""}
      <button class="btn primary" id="brReport" ${data.duties.length ? "" : "disabled"}>${ico("flag", 16)} Log reason · Shift ${data.openings.find((s) => s.scene === data.opening).shift_number}</button></div></div>
      <div class="brFilters">${choice("Opening shift", "brOpening", openings, data.opening)}
      ${choice("Impacted organization", "brScope", fleetScopeOptions(data.units), data.level + ":" + data.unit)}</div>
      <nav class="brActions evPanel" aria-label="Follow up">
        ${shortcut("brGoTeam", "Shift reports", data.cases.filter((c) => c.opening === data.opening).length)}
        ${m ? shortcut("brGoNeeds", "Need a reason", m.needed) + shortcut("brGoSignal", "Signal only", m.signal) : ""}
        ${shortcut("brGoQueue", "Pending · all shifts", waiting)}
      </nav>
      ${
        r
          ? `<div class="brMetrics evPanel">
        ${tile("Original score", labelScore(r?.raw.score), r ? "At close" : "After close")}
        ${tile("Adjusted score", labelScore(r?.adjusted.score), r ? "Reviewed target" : "After close")}
        ${tile("Relief", fmt(relief) + " min", "Approved only")}
        ${tile("Earned", r?.raw.P == null ? "—" : fmt(r.raw.P) + " min", "Confirmed output")}
      </div>
      ${math(r.raw, r.adjusted)}`
          : ""
      }
      <section class="brCard evPanel" id="brLog" aria-label="Team reason log">
        <div class="brTitle"><h3>Team reason log <span class="count" id="brTotal"></span></h3><button id="brRefresh" class="btn">Refresh log</button></div>
        <p id="brSync">${data.storage === "tab" ? "Synthetic preview · Only this tab can see these entries." : "Mechanics, leads and managers on this local server share this log. It refreshes while idle."} Use synthetic observations only.</p>
        <div class="brFilters">
          ${choice("Reports for", "brRange", { day: "Credited day · " + date(data.openings.find((o) => o.scene === data.opening).credit_date), shift: "Selected opening", all: "All shifts through cutoff" }, logPeriod)}
          <label>Find a report<input id="brFind" type="search" placeholder="SOI, BEMSID, part or note" maxlength="100" value="${esc(teamSearch)}"></label>
        </div>
        <div id="brTeam" aria-live="polite"></div>
      </section>
      <section class="brCard evPanel" id="brLedger" aria-label="Missed assignments"></section>
      <div class="brColumns">
      <div id="brQueue" class="evPanel brCard"><h3>Review queue <span class="count" id="brActionCount"></span></h3>
        <p>All shifts through this cutoff. Pending counts include outstanding predecessor team acknowledgments. A report can need both engineering groups.</p>
        ${choice("Review desk or work owner", "brDesk", options, filter)}
        ${choice("Show", "brQueueMode", { all: "All reports", waiting: "Waiting for action", done: "No action pending" }, queueMode)}
        <button class="btn" id="brPacket">${ico("download", 16)} Export filtered queue</button>
        <div id="brCases" aria-live="polite"></div>
      </div>
      <div class="evPanel brCard"><h3>Predecessor signals</h3>
        <p id="brSignal"></p>
        <div id="brDiscover"></div>
        <button class="plain" id="brMissing">Report a missing link →</button>
      </div></div>
      <details class="evPanel brCard"><summary>Who reviews the report and how does the score change?</summary>
        <p>Missing precedence goes to Manufacturing engineering and Industrial engineering to review the job network. Missing parts and search time go to Fulfillment. These reports and “Other reason” always stay in the target, even after confirmation.</p>
        <p>A recorded predecessor still open at the scheduled start is a signal. A finished operation might have made downstream work possible. Log this as a partial release. Scheduling still requires full SOI completion on a finish prerequisite. Both engineering desks must verify that the work was unavailable for the entire assignment before a recorded delay can qualify.</p>
        <p>Quality reviews inspection holds, Tool support checks tooling, and Production support checks access. An owner acknowledgment and an automatic signal each carry zero relief.</p>
        <p>The independent reviewer can approve only after every required group confirms that the blocker prevented the whole missed assignment. Completion never earns relief. A confirmed miss stays in the raw record. The adjusted score uses the same earned minutes and removes the missed SOI’s frozen person-minutes from the target once. A reversal restores the target. An unknown result or a zero target has no score.</p>
        <p>One synthetic reviewer may try different roles. A real system needs independent authenticated reviewers and evidence. These demonstrations have no authority to release work, alter the network or grade employees.</p>
      </details>
      <div class="brFoot"><span>${data.storage === "tab" ? "Synthetic decisions stay in this tab." : "Synthetic decisions stay in the local review log."} No private information.</span>
        <button class="plain" id="brDownload">Export reviews</button>
        ${data.storage === "tab" ? '<button id="brClear" class="plain">Reset this blocker trial</button>' : ""}</div>`;
    if (toggle)
      $("#brSwitch").onclick = () => {
        $("#brOpening").value = toggle;
        $("#brOpening").dispatchEvent(new Event("change"));
      };
    $("#brOpening").onchange = (e) => {
      currentOpening = e.target.value;
      teamSearch = "";
      missGroup = "";
      needSearch = "";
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
    $("#brQueueMode").onchange = (e) => {
      queueMode = e.target.value;
      showCases();
    };
    $("#brPacket").onclick = exportQueue;
    function jump(selector) {
      const box = $(selector);
      box.tabIndex = -1;
      box.focus({ preventScroll: true });
      box.scrollIntoView({ block: "start" });
    }
    $("#brGoTeam").onclick = () => {
      $("#brFind").value = teamSearch = "";
      $("#brRange").value = logPeriod = "shift";
      showTeam();
      jump("#brLog");
    };
    $("#brGoQueue").onclick = () => {
      $("#brDesk").value = filter = "";
      $("#brQueueMode").value = queueMode = "waiting";
      showCases();
      jump("#brQueue");
    };
    if (m)
      for (const [button, group] of [
        ["#brGoNeeds", "needed"],
        ["#brGoSignal", "signal"],
      ]) {
        $(button).onclick = () => {
          $("#brBucket").value = missGroup = group;
          $("#brNeedle").value = needSearch = "";
          showMisses();
          jump("#brLedger");
        };
      }
    $("#brRefresh").onclick = () => refresh();
    $("#brRange").onchange = (e) => {
      logPeriod = e.target.value;
      showTeam();
    };
    $("#brFind").oninput = (e) => {
      teamSearch = e.target.value;
      showTeam();
    };
    $("#brReport").onclick = () => report("", "", "other");
    $("#brMissing").onclick = () => report();
    $("#brMissing").disabled = !data.duties.length;
    $("#brDownload").onclick = download;
    if ($("#brClear")) $("#brClear").onclick = clearTab;
    showTeam();
    showLedger();
    showCases();
    discover();
    if (jumpToMisses && m) {
      jumpToMisses = false;
      jump("#brLedger");
    }
    if (jumpToTeam) {
      jumpToTeam = false;
      jump("#brLog");
    }
  }

  function pageRows(box, rows, format, activate, start, more) {
    const size = 5,
      limit = Math.min(start + size, rows.length);
    box.innerHTML =
      rows
        .slice(start, limit)
        .map(
          (item, i) =>
            `<button class="brIssue" data-row="${start + i}" ${box.id === "brCases" ? `data-case="${item.id}"` : ""}>${format(item)}</button>`,
        )
        .join("") || '<p class="brBlank">No matching entries.</p>';
    if (rows.length > size) {
      box.insertAdjacentHTML(
        "beforeend",
        `<div class="brPager">
        <button class="btn" data-step="-1" ${!start ? "disabled" : ""}>Back</button>
        <span>${start + 1}–${limit} of ${fmt(rows.length)}</span>
        <button class="btn" data-step="1" ${limit >= rows.length ? "disabled" : ""}>Next</button></div>`,
      );
      for (const b of box.querySelectorAll("[data-step]"))
        b.onclick = () => {
          more(start + size * Number(b.dataset.step));
          box.querySelector("button")?.focus();
        };
    }
    for (const b of box.querySelectorAll("[data-row]"))
      b.onclick = () => activate(rows[Number(b.dataset.row)]);
  }

  function showTeam(start = 0) {
    const day = live.openings.find((o) => o.scene === live.opening).credit_date;
    const query = $("#brFind").value.trim().toLowerCase();
    const reports = live.cases
      .flatMap((c) => {
        if (
          (logPeriod === "day" && c.credit_date !== day) ||
          (logPeriod === "shift" && c.opening !== live.opening)
        )
          return [];
        return c.observations.map((o) => ({
          c,
          o,
          entry: c.history[o.history_index],
        }));
      })
      .filter(({ c, entry }) =>
        [
          c.job,
          c.soi,
          c.reference,
          c.affected.team,
          c.affected.aircraft,
          entry.by,
          entry.person,
          entry.note,
          live.release_checks[entry.release],
          live.labels[c.cause],
          ...c.routed_to,
        ]
          .join(" ")
          .toLowerCase()
          .includes(query),
      )
      .sort((a, b) => b.o.serial - a.o.serial);
    $("#brTotal").textContent = fmt(reports.length);
    pageRows(
      $("#brTeam"),
      reports,
      ({
        c,
        o,
        entry,
      }) => `<span><b>${esc(live.labels[c.cause])} · ${esc(c.job)}</b>
        ${reviewBadge(c, true)}</span>
        <small>${date(c.credit_date)} · Shift ${c.shift_number} · ${o.observed_at ? time(o.observed_at) + " ET" : "Time unspecified"} · ${esc(team(c.affected.team))} · ${esc(entry.by)} ${esc(entry.person)}</small>
        <span class="brQuote">${esc(entry.note)}</span>
        ${entry.release === "partial" ? "<strong>Partial release reported · log only</strong>" : ""}
        <small>${entry.action === "observe" ? "Update · " : ""}${c.reference ? esc(c.reference) + " · " : ""}${esc(c.routed_to.join(" + "))} · Review #${c.id} →</small>`,
      ({ c }) => thread(c.id),
      start,
      showTeam,
    );
  }

  function reviewBadge(c, log = false) {
    if (c.recheck) return badge("Recheck approval", "red");
    if (log && live.feedback_only[c.cause])
      return badge("Feedback only", "blue");
    return badge(
      c.status,
      c.status === "Approved"
        ? "green"
        : c.status === "Declined"
          ? "red"
          : "blue",
    );
  }

  const why = {
    needed: "Needs a reason",
    signal: "Signal only",
    reported: "Reported",
    both: "Report + signal",
    unresolved: "Outcome unknown",
  };
  function showLedger() {
    const m = live.miss_census,
      box = $("#brLedger");
    if (!m) {
      box.innerHTML =
        "<h3>Open shift</h3><p>Log a reason as soon as work is interrupted. The next cutoff captures each SOI still open against this shift’s plan.</p>";
      return;
    }
    const categories = {
      "": "All misses · " + fmt(m.missed),
      automatic: "No team report · " + fmt(m.needed + m.signal),
      ...Object.fromEntries(
        Object.entries(why).map(([k, v]) => [k, v + " · " + fmt(m[k])]),
      ),
    };
    box.innerHTML = `<div class="brTitle"><h3>Missed assignments <span class="count">${fmt(m.missed)}</span></h3>
      ${badge(fmt(m.needed + m.signal) + " without a report", m.needed + m.signal ? "orange" : "green")}</div>
      <p>Each SOI still open at close is captured once. ${fmt(m.both + m.reported)} have a team report, ${fmt(m.signal)} have only a predecessor signal and ${fmt(m.needed)} need a reason. ${fmt(m.unresolved)} unresolved outcomes are separate.</p>
      <div class="brFilters">${choice("Evidence", "brBucket", categories, missGroup)}
        <label>Find assignment<input type="search" id="brNeedle" maxlength="100" value="${esc(needSearch)}" placeholder="SOI, aircraft or BEMSID"></label></div>
      <div id="brMisses" aria-live="polite"></div>`;
    $("#brBucket").onchange = (e) => {
      missGroup = e.target.value;
      showMisses();
    };
    $("#brNeedle").oninput = (e) => {
      needSearch = e.target.value;
      showMisses();
    };
    showMisses();
  }
  function showMisses(start = 0) {
    const rows = live.duties
      .filter(
        (d) =>
          (missGroup === "unresolved"
            ? d.outcome === "Unresolved"
            : d.capture &&
              (!missGroup ||
                (missGroup === "automatic"
                  ? !d.reports.length
                  : d.reason_status === missGroup))) &&
          [d.job, d.soi, d.aircraft, ...d.bemsids]
            .join(" ")
            .toLowerCase()
            .includes(needSearch.trim().toLowerCase()),
      )
      .sort(
        (a, b) =>
          Number(b.protected) - Number(a.protected) ||
          a.start.localeCompare(b.start) ||
          a.job.localeCompare(b.job),
      );
    pageRows(
      $("#brMisses"),
      rows,
      (
        d,
      ) => `<span><b>${esc(d.job)} · ${esc(team(d.team))}</b>${badge(why[d.reason_status || "unresolved"], d.reports.length ? "blue" : "orange")}</span>
      <small>${d.protected ? "Protected · " : ""}${esc(d.aircraft)} · ${esc(d.bemsids.join(", "))} · ${fmt(d.minutes)} person-min</small>
      <small>${d.capture ? esc(d.capture.fact) + " · " + time(d.capture.at) + " ET" : "Check the completion evidence"}</small>
      ${d.delayed.length ? `<small>Check prerequisite · ${esc(d.delayed.map((x) => x.job).join(", "))}</small>` : ""}
      <strong>${d.reports.length ? "Review " + d.reports.map((x) => "#" + x).join(", ") : "Log reason"} →</strong>`,
      (d) =>
        d.reports.length ? thread(d.reports[0]) : report(d.job, "", "other"),
      start,
      showMisses,
    );
  }

  function actions(c) {
    const pending = [...c.pending];
    if (c.status === "Awaiting decision" || c.recheck)
      pending.push(live.reviewer);
    if (c.source?.team && !c.seen) pending.push(live.owner_role);
    return pending;
  }
  function needsAction(c, desk) {
    const open = actions(c);
    if (!desk) return open.length > 0;
    if (desk.startsWith("team/"))
      return (
        desk === "team/" + c.source?.team && open.includes(live.owner_role)
      );
    return open.includes(desk);
  }
  function inDesk(c) {
    if (!filter) return true;
    if (filter === live.owner_role) return !!c.source?.team;
    if (filter === live.reviewer)
      return c.status === "Awaiting decision" || !!c.resolution;
    if (filter.startsWith("team/")) return filter === "team/" + c.source?.team;
    return c.routed_to.includes(filter);
  }
  function queueRows() {
    const scoped = live.cases.filter(inDesk);
    const waiting = scoped.filter((c) => needsAction(c, filter));
    const done = scoped.filter((c) => !needsAction(c, filter));
    // Work outstanding requests oldest first. Keep history in reverse order.
    waiting.reverse();
    return {
      waiting: waiting.length,
      rows:
        queueMode === "waiting"
          ? waiting
          : queueMode === "done"
            ? done
            : [...waiting, ...done],
    };
  }
  function showCases(start = 0) {
    const { rows, waiting } = queueRows();
    const box = $("#brCases");
    $("#brActionCount").textContent = fmt(waiting) + " pending";
    $("#brPacket").disabled = !rows.length;
    if (!rows.length) {
      box.innerHTML = '<p class="brBlank">No reports in this queue.</p>';
      return;
    }
    pageRows(
      box,
      rows,
      (c) => {
        const pending = actions(c);
        return `<span><b>#${c.id} · ${esc(live.labels[c.cause])}</b>${reviewBadge(c)}</span>
      <strong>${esc(c.job)} · ${esc(team(c.affected.team))}</strong>
      <small>${esc(c.reference || "No reference")} · ${date(c.credit_date)} · Shift ${c.shift_number} · ${fmt(c.minutes)} min</small>
      <small>${esc(pending.length ? "Waiting for " + pending.join(" and ") : c.reason || c.status)}</small>
      ${c.source ? `<small>Work owner · ${esc(target(c.source))}</small>` : ""}`;
      },
      (c) => thread(c.id),
      start,
      showCases,
    );
  }

  function exportQueue() {
    const { rows } = queueRows();
    if (!rows.length) return;
    // Force user-supplied text and zero-padded source labels to stay literal
    // when opened in a spreadsheet. The JSON export preserves exact inputs.
    const literal = (value) =>
      typeof value === "string" && /^(?:\s*[=+@-]|0\d)/.test(value)
        ? "'" + value
        : value;
    const header = [
      "Timeline",
      "Review cutoff",
      "Policy",
      "Visible version",
      "Desk filter",
      "Queue filter",
      "Report",
      "Opening plan",
      "Credited day",
      "Shift",
      "Aircraft",
      "Line",
      "SOI",
      "Job key",
      "Team",
      "Superintendent",
      "MBU",
      "Observed UTC",
      "Reported as",
      "Reported by",
      "Reason",
      "Note",
      "Predecessor SOI or reference",
      "Release observation",
      "Upstream team",
      "Upstream acknowledgment",
      "Routed to",
      "Waiting for",
      "Feedback only",
      "Status",
      "Outcome",
      "Verified relief minutes",
      "Team observations",
      "Latest observed UTC",
      "Latest reporter",
      "Latest note",
      "Latest release observation",
      "Approval needs recheck",
    ];
    const records = rows.map((c) => {
      const first = c.history[0];
      const when = c.observations.at(-1);
      const latest = c.history[when.history_index];
      return [
        live.timeline,
        live.cutoff,
        live.policy,
        live.version,
        filter || "All reviewers",
        queueMode,
        c.id,
        c.plan,
        c.credit_date,
        c.shift_number,
        c.affected.aircraft,
        c.line,
        c.soi,
        c.job,
        c.affected.team,
        c.affected.superintendent,
        c.affected.mbu,
        c.observed_at,
        first.by,
        first.person,
        live.labels[c.cause],
        first.note,
        c.reference,
        first.release && live.release_checks[first.release],
        c.source?.team,
        c.source?.team ? (c.seen ? "Acknowledged" : "Pending") : null,
        c.routed_to.join(" | "),
        actions(c).join(" | "),
        live.feedback_only[c.cause] ? "Yes" : "No",
        c.status,
        c.outcome,
        c.relieved,
        c.observations.length,
        when.observed_at,
        latest.person || latest.by,
        latest.note,
        latest.release && live.release_checks[latest.release],
        c.recheck ? "Yes" : "No",
      ].map(literal);
    });
    saveCsv(
      [header, ...records],
      "review-queue-" + live.timeline + "-" + live.scene,
    );
  }

  function discover() {
    const rows = live.duties.filter((d) => d.delayed.length);
    $("#brSignal").textContent = live.closed
      ? fmt(rows.length) +
        " missed SOIs had a late or open prerequisite. Check whether completed steps allowed work to start."
      : "This opening is still active. The next cutoff checks the outcome. You can report a blocker now.";
    const list = $("#brDiscover");
    list.innerHTML =
      rows
        .slice(pageAt, pageAt + 4)
        .map((d, i) => {
          const p = d.delayed[0];
          return `<button class="brIssue" data-index="${i}">
        <span><b>${esc(d.job)} · ${fmt(d.minutes)} min</b>${ico("arrow", 16)}</span>
        <small>Check ${esc(p.job)} · ${esc(team(p.team))}${d.delayed.length > 1 ? " + " + (d.delayed.length - 1) : ""}</small>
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

  const starts = { 1: 6, 2: 14, 3: 22 };
  function noteInputs({ shift_number: shift, credit_date: day }) {
    // These are credited dates in the fixed January exercise, independent of
    // the phone's time zone. Third shift begins on the prior calendar date.
    const previous = date(new Date(Date.parse(day) - 86400000));
    const windowLabel =
      shift === 3
        ? previous + " 22:00 to " + date(day) + " 06:00"
        : date(day) + (shift === 1 ? " 06:00 to 14:00" : " 14:00 to 22:00");
    return `${choice("Report as", "brBy", map(live.reporters), live.reporters[0])}
      <div id="brPersonChoice"></div>
      <label>Observed time · Eastern, optional<input id="brWhen" type="time" aria-describedby="brWindow">
      <small id="brWindow">${esc(windowLabel)} ET · End time excluded</small></label>
      <label>What did you observe?<input id="brNote" maxlength="240" required placeholder="Use only synthetic observations"></label>`;
  }

  function setupAuthor(crew) {
    function who() {
      const selected = $("#brPerson")?.value || "";
      const people = crew();
      $("#brPersonChoice").innerHTML =
        $("#brBy").value === live.reporters[0] && people.length
          ? choice(
              "Assigned BEMSID",
              "brPerson",
              { "": "Unspecified", ...map(people) },
              people.includes(selected) ? selected : "",
            )
          : "";
    }
    $("#brWhen").oninput = (e) => {
      if (e.target.getAttribute("aria-invalid") === "true") {
        e.target.removeAttribute("aria-invalid");
        e.target.form.querySelector("[role=alert]").textContent = "";
      }
    };
    $("#brBy").onchange = who;
    return who;
  }

  function noteFields(form, shift) {
    const fields = {};
    if ($("#brPerson")?.value) fields.person = $("#brPerson").value;
    if ($("#brWhen").value) {
      const startHour = starts[shift];
      const [h, m] = $("#brWhen").value.split(":").map(Number);
      fields.observed_minute = ((h - startHour + 24) % 24) * 60 + m;
      if (fields.observed_minute >= 480) {
        $("#brWhen").setAttribute("aria-invalid", "true");
        form.querySelector("[role=alert]").textContent =
          "Enter a time during shift " +
          shift +
          " starting at " +
          startHour +
          ":00 ET.";
        return;
      }
    }
    return fields;
  }

  function report(
    job = "",
    predecessor = "",
    initialCause = "missing",
    fromQueue = false,
  ) {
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
      "Log a reason",
      `<form id="brNew" class="brForm">
      <p>${esc($("#brOpening").selectedOptions[0].textContent)} · Original work list</p>
      <label>Find a frozen SOI<input type="search" id="brSearch" autocomplete="off" placeholder="SOI, aircraft or BEMSID"></label>
      ${choice("Impacted SOI", "brJob", choices, initial)}
      <p id="brTask"></p>
      ${choice("What blocked the work?", "brCause", live.labels, predecessor ? "delay" : initialCause)}
      ${fromQueue ? '<p id="brSuggestion">Review this category before sending. The support signal cannot establish a reason on its own.</p>' : ""}
      <div id="brReference"></div>
      <div id="brReleaseChoice" hidden>${choice("Prerequisite status", "brRelease", live.release_checks, "unknown")}
      <p>Choose partial release if a completed step allowed downstream work. Only the reason log changes. Scheduling waits for full SOI completion.</p></div>
      <div class="brRoute" id="brRoute"></div>
      ${noteInputs(live.openings.find((o) => o.scene === live.opening))}
      <p role="alert" class="error"></p>
      <button class="btn primary" type="submit">Send for review</button></form>`,
      "Submitting does not change the plan or the score.",
    );
    const form = $("#brNew");
    const shift = live.openings.find(
      (o) => o.scene === live.opening,
    ).shift_number;
    const who = setupAuthor(
      () => live.duties.find((x) => x.job === $("#brJob").value)?.bemsids || [],
    );
    function arrange() {
      who();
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
      if (fromQueue)
        $("#brSuggestion").hidden = d?.job !== initial || kind !== initialCause;
      $("#brRoute").textContent =
        "Send to " +
        live.routes[kind].join(" and ") +
        ". " +
        (live.feedback_only[kind] ||
          "Reporting never changes the score on its own.");
      const related = kind === "delay" || kind === "missing";
      $("#brReleaseChoice").hidden = !related;
      const prior = $("#brRef")?.value;
      const examples =
        kind === "delay"
          ? d?.delayed || []
          : related
            ? live.duties.filter((x) => x.job !== d?.job)
            : [];
      $("#brReference").innerHTML =
        `<label>${related ? "Predecessor SOI key" : "Evidence or ticket ID"}${live.feedback_only[kind] ? " · optional" : ""}
        <input id="brRef" placeholder="${related ? "Enter the exact job key" : "Synthetic reference"}" list="brKeys" maxlength="80" autocomplete="off" ${live.feedback_only[kind] ? "" : "required"}></label>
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
        live.duties
          .filter((d) =>
            [d.job, d.soi, d.aircraft, team(d.team), ...d.bemsids]
              .join(" ")
              .toLowerCase()
              .includes(needle),
          )
          .map((d) => [d.job, choices[d.job]]),
      );
      $("#brJob").innerHTML = opts(visible, selected);
      if (selected !== $("#brJob").value) {
        if (fromQueue) $("#brCause").value = "other";
        $("#brRef").value = "";
        $("#brRelease").value = "unknown";
      }
      arrange();
    };
    $("#brJob").onchange = () => {
      if (fromQueue) $("#brCause").value = "other";
      $("#brRef").value = "";
      $("#brRelease").value = "unknown";
      arrange();
    };
    $("#brCause").onchange = () => {
      $("#brRef").value = "";
      $("#brRelease").value = "unknown";
      arrange();
    };
    arrange();
    form.onsubmit = (e) => {
      e.preventDefault();
      e.stopPropagation();
      const fields = noteFields(form, shift);
      if (!fields) return;
      if (!$("#brReleaseChoice").hidden) fields.release = $("#brRelease").value;
      save(form, {
        ...fields,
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
    const times = new Map(
      c.observations.map((x) => [x.history_index, x.observed_at]),
    );
    const history = c.history
      .map(
        (
          h,
          i,
        ) => `<div class="brEvent"><b>${esc(h.by)} · ${esc(h.action === "observe" ? "Added observation" : h.action)}</b>
        <small>${esc(h.at)} cutoff ${esc(h.person)} ${times.get(i) ? " · Observed " + time(times.get(i)) + " ET" : ""}</small>
        ${h.release ? `<small>${esc(live.release_checks[h.release])}</small>` : ""}
        <p>${esc(h.note)}</p></div>`,
      )
      .join("");
    const actionLabels = {
      acknowledge: "Acknowledge ownership",
      confirm: live.feedback_only[c.cause]
        ? "Confirm feedback"
        : "Confirm blocker",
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
       ${choice("Respond as", "brDeskRole", map(desks), desks.includes(filter) ? filter : filter.startsWith("team/") && desks.includes(live.owner_role) ? live.owner_role : desks[0])}
       <label>Decision<select id="brDecision"></select></label>
       <div id="brProof" hidden>${choice("What does the release evidence show?", "brCheck", live.release_checks, "unknown")}</div>
       <p id="brPolicy"></p>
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
      <p>Reference · <b>${esc(c.reference || "Unspecified")}</b></p>${source}
      <ul>${statuses}</ul>
      <div class="brRoute"><strong>${esc(c.status)} · ${fmt(c.relieved)} of ${fmt(c.minutes)} min relieved</strong>
      <p ${c.recheck ? 'class="brCaution"' : ""}>${esc(c.reason || "Relief can lower the expected target once. It never earns output.")}</p></div>
      <details class="brUpdate">
        <summary>Add a team observation</summary>
        <form id="brObserve" class="brForm">
          <p>${esc(c.job)} · ${date(c.credit_date)} · Shift ${c.shift_number} · ${esc(team(c.affected.team))}</p>
          <p>Everyone viewing this team log can see the update. The original report, dispatch list and score stay unchanged.</p>
          ${noteInputs(c)}
          ${["missing", "delay"].includes(c.cause) ? choice("Prerequisite status", "brRelease", live.release_checks, "unknown") + "<p>A partial release stays in the log. Scheduling requires full SOI completion.</p>" : ""}
          <p role="alert" class="error"></p>
          <button class="btn primary" type="submit">Add observation</button>
        </form>
      </details>
      ${decision}<h3>Review history</h3>${history}</div>`,
      "Synthetic roles for testing. No live approval or change to the network.",
    );
    const observation = $("#brObserve");
    setupAuthor(() => c.bemsids)();
    observation.onsubmit = (e) => {
      e.preventDefault();
      e.stopPropagation();
      const fields = noteFields(observation, c.shift_number);
      if (!fields) return;
      if ($("#brRelease")) fields.release = $("#brRelease").value;
      save(observation, {
        ...fields,
        action: "observe",
        id,
        by: $("#brBy").value,
        note: $("#brNote").value.trim(),
      });
    };
    const form = $("#brRespond");
    if (!form) return;
    function check() {
      $("#brProof").hidden =
        c.cause !== "delay" || $("#brDecision").value !== "confirm";
      $("#brCheck").value = "unknown";
    }
    $("#brDecision").onchange = check;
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
      check();
      $("#brPolicy").textContent =
        by === live.owner_role
          ? "Acknowledgment records receipt of the issue. It does not assign blame or award relief."
          : by === live.reviewer
            ? "Check the supporting evidence. Approve only when the blocker prevented the whole missed assignment. Reversals restore the target."
            : live.feedback_only[c.cause] ||
              (c.cause === "delay"
                ? "Choose “Blocked throughout” only when the prerequisite was unavailable throughout the assignment. Record any partial release. An open SOI alone is insufficient."
                : "Confirm only if the evidence shows this blocker prevented the whole assignment.");
    }
    $("#brDeskRole").onchange = controls;
    controls();
    form.onsubmit = (e) => {
      e.preventDefault();
      e.stopPropagation();
      save(form, {
        ...($("#brProof").hidden ? {} : { release: $("#brCheck").value }),
        action: $("#brDecision").value,
        by: $("#brDeskRole").value,
        id,
        note: $("#brRationale").value.trim(),
      });
    };
  }

  // Keep a note on a stale write, never resubmit automatically. A decision
  // must be entered against a freshly opened review and its current evidence.
  function offerRefresh(form, event, base, panel) {
    const reload = document.createElement("button");
    reload.type = "button";
    reload.className = "btn brRetry";
    reload.textContent = "Refresh and keep my draft";
    form.append(reload);
    reload.onclick = async () => {
      if (saving || !activePanel(form)) return;
      saving = true;
      const id = ++step;
      const submit = form.querySelector('[type="submit"]');
      reload.disabled = submit.disabled = true;
      try {
        const info = await request({
          opening: base.opening,
          level: base.level,
          unit: base.unit,
        });
        if (!activePanel(form) || !panel.isConnected || step !== id) return;
        if (
          info.opening_id !== base.opening_id ||
          info.plan_id !== base.plan_id ||
          info.unit !== base.unit ||
          info.level !== base.level ||
          info.version <= base.version ||
          (event.id && !info.cases.some((c) => c.id === event.id))
        ) {
          throw Error(
            "The shift or report changed. Copy your note before reopening the team log.",
          );
        }
        render(panel, info);
        reload.remove();
        if (event.action === "observe") {
          // Rebuild the thread so stale technical and approval actions cannot
          // use the newly loaded version. Only restore reporting fields.
          const fields = [
            "brBy",
            "brPerson",
            "brNote",
            "brWhen",
            "brRelease",
          ].map((k) => [k, $("#" + k)?.value]);
          thread(event.id);
          $(".brUpdate").open = true;
          for (const [k, v] of fields) {
            const element = $("#" + k);
            if (element && v != null) element.value = v;
            if (k === "brBy") element.onchange();
          }
          form = $("#brObserve");
        }
        form.querySelector("[role=alert]").textContent = "";
        const status = document.createElement("p");
        status.className = "brRoute brRetry";
        status.role = "status";
        status.textContent =
          "Team log refreshed. Review your draft and submit when ready. Nothing was sent.";
        form.querySelector('[type="submit"]').before(status);
        form.querySelector('[type="submit"]').disabled = false;
        form.querySelector('[type="submit"]').focus();
      } catch (err) {
        if (activePanel(form))
          form.querySelector("[role=alert]").textContent = err.message;
      } finally {
        reload.disabled = submit.disabled = false;
        saving = false;
      }
    };
  }

  async function save(form, event) {
    const panel = $("#brView"),
      d = current(),
      base = live;
    if (!panel || saving) return;
    saving = true;
    form.querySelector('[type="submit"]').disabled = true;
    form.querySelector(".brRetry")?.remove();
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
      if (event.action === "report") {
        filter = "";
        queueMode = "all";
        teamSearch = "";
        logPeriod = "day";
      }
      render(panel, info);
      if (activePanel(form)) thread(event.id || info.version);
      toast(
        event.action === "report"
          ? "Reported for review"
          : event.action === "observe"
            ? "Added to the team log"
            : "Review recorded",
      );
    } catch (err) {
      if (activePanel(form)) {
        form.querySelector("[role=alert]").textContent = err.message;
        if (
          err.status === 409 &&
          !reviewTab.enabled &&
          ["report", "observe"].includes(event.action)
        ) {
          offerRefresh(form, event, base, panel);
        }
      }
    } finally {
      saving = false;
      if (activePanel(form))
        form.querySelector('[type="submit"]').disabled = false;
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

  function followUp(h, r) {
    const shifts = r.trend.filter((s) => s.selected && s.planned != null);
    if (
      !h ||
      shifts.length !== h.shifts.length ||
      !h.shifts.every(
        (s, i) =>
          s.scene === shifts[i].scene &&
          s.plan_id === shifts[i].plan_id &&
          s.credit_date === shifts[i].credit_date &&
          s.shift_number === shifts[i].shift_number &&
          s.unresolved === shifts[i].unresolved &&
          s.missed ===
            shifts[i].planned - shifts[i].earned - shifts[i].unresolved &&
          s.reported + s.automatic_only === s.missed,
      ) ||
      [
        "missed",
        "reported",
        "automatic_only",
        "automatic_only_minutes",
        "unresolved",
      ].some((k) => h[k] !== h.shifts.reduce((n, x) => n + x[k], 0))
    )
      throw Error("Follow-up evidence differs from the closed period.");
    if (!shifts.length)
      return '<p class="brPeriodNone">No closed assignment evidence for this selection.</p>';
    const rows = h.shifts
      .slice()
      .reverse()
      .map(
        (s) =>
          `<li><span><strong>${date(s.credit_date)} · Shift ${s.shift_number}</strong><small>${fmt(s.reported)} of ${fmt(s.missed)} misses with team reports${s.unresolved ? " · " + fmt(s.unresolved) + " unknown" : ""}</small></span>
        ${
          s.automatic_only
            ? `<button class="plain" data-action="econ:gaps-${esc(s.scene)}">Review ${fmt(s.automatic_only)} without a report →</button>`
            : `<span>${s.missed ? "All reported" : "No confirmed misses"}</span>`
        }</li>`,
      );
    return `<details class="brHandoff">
      <summary><b>${fmt(h.automatic_only)} without a team report</b> · ${fmt(h.missed)} missed${h.unresolved ? " · " + fmt(h.unresolved) + " unknown" : ""}${r.coverage.complete ? "" : " · Closed shifts only"}</summary>
      <p>Each confirmed miss is captured at close. ${fmt(h.reported)} have a team report. The remaining ${fmt(h.automatic_only_minutes)} planned person-minutes have automatic evidence only. A predecessor signal can help identify the cause. No automatic capture changes the score.</p>
      <ul>${rows.join("")}</ul></details>`;
  }

  async function scores(box, r, query) {
    const d = current(),
      root = box.querySelector(".brCompare");
    if (!root) return;
    const selected = r.trend.filter((s) => s.selected);
    const key = selected.length === 1 ? selected[0].scene : "";
    const link = `<button class="plain" data-action="econ:cases-${key}">Team reasons &amp; review →</button>`;
    try {
      const { raw, adjusted, rechecks, handoff } = await request({
        performance: query,
      });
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
       ${rechecks ? `<p class="brCaution"><b>Recheck approved relief · ${fmt(rechecks)}</b> A later partial-release report conflicts with an approval. Only an independent reversal restores the target.</p>` : ""}
       ${changes.length ? `<div class="brChanges">${changes.join("")}</div>` : ""}
       ${r.coverage.complete ? math(r.summary, adjusted.summary) : "<p>Incomplete period. Both overall scores are withheld.</p>"}
       ${followUp(handoff, r)}`;
    } catch (err) {
      if (root.isConnected)
        root.innerHTML = `<p>Adjusted result unavailable. ${esc(err.message)}</p>${link}`;
    }
  }
  function focus(opening, scene, job, destination) {
    focusJob = { timeline: namespace(), opening, scene, job, destination };
  }
  return { entry, pick, scores, focus };
}
