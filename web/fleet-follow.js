"use strict";

// A read-only lens on the same archived SOIs. Keep this state independent
// of the UTC training exercise, which has its own clock and credentials.
function fleetFollow({
  current,
  button,
  time,
  opts,
  facts,
  partDetail,
  namespace,
  selection,
  outlook,
}) {
  const moments = [0, 120, 240, 360, 465, 479];
  const review = (item) => item.review_order != null;
  const link = (r) =>
    button(esc(r.soi || r.job), "trace-" + encodeURIComponent(r.job), "plain");
  const batch = 40;
  let lastCut,
    scope,
    elapsed,
    state,
    search,
    offset,
    serial = 0;
  function matches(row, d) {
    return (
      d === current() &&
      [
        "scene",
        "method",
        "revision",
        "plan_id",
        "forecast_revision",
        "availability_revision",
      ].every((k) => row[k] === d[k])
    );
  }
  function bookmark() {
    const url = new URL(location.href);
    url.searchParams.set("cut", current().scene);
    for (const [key, value] of Object.entries({
      scope: scope === "fgi:" ? "" : scope,
      at: elapsed === 480 ? "close" : elapsed === 360 ? "" : String(elapsed),
      queue: state,
    })) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    history.replaceState(null, "", url);
  }
  const reviewMinute = () => (current().plan_id === lastCut ? elapsed : 360);
  function reviewTime() {
    const at = reviewMinute();
    return (
      (at === 480 ? "Close" : "Review queue") +
      " · " +
      time(Date.parse(current().cutoff) + at * 60000) +
      " ET"
    );
  }
  function tracker(shortcut) {
    if (current().plan_id !== lastCut) {
      const params = new URL(location.href).searchParams;
      const valid = params.get("cut") === current().scene;
      scope = selection.unit();
      state = (valid && params.get("queue")) || "";
      search = "";
      offset = 0;
      const at = valid && params.get("at");
      elapsed =
        at === "close" ? 480 : (moments.find((n) => String(n) === at) ?? 360);
      lastCut = current().plan_id;
    }
    if (scope !== selection.unit()) {
      scope = selection.unit();
      state = search = "";
      offset = 0;
    }
    if (shortcut === "review-queue") {
      state = "review";
      search = "";
      offset = 0;
    }
    if (shortcut === "first-shift") search = firstShiftJob;
    queueMicrotask(read);
    return `<section id="evTracker" class="evPanel" aria-label="Frozen shift tracker"></section>`;
  }
  async function read(focus) {
    const box = $("#evTracker"),
      id = ++serial,
      d = current();
    if (!box || !d) return;
    shiftStart.status("Tracker", "Checking observation");
    const q = new URLSearchParams({ scene: d.scene, elapsed });
    const [level, unit] = scope.split(":");
    if (scope !== "fgi:") {
      q.set("level", level);
      q.set("unit", unit || "");
    }
    box.innerHTML =
      '<p class="evHint" role="status">Checking the frozen SOIs and timestamped confirmations…</p>';
    try {
      if (!Object.hasOwn(fleetScopeOptions(d.reporting.units), scope))
        throw Error(
          "This reporting unit is unavailable on the selected shift.",
        );
      const row = await api(namespace() + "/tracker?" + q);
      if (serial !== id || !box.isConnected) return;
      if (
        !matches(row, d) ||
        row.elapsed !== elapsed ||
        row.level + ":" + row.unit !== scope ||
        row.items.filter(review).length !== row.to_review
      )
        throw Error("Different plan or observation time.");
      show(box, row);
      if (focus) box.querySelector(focus)?.focus({ preventScroll: true });
    } catch (err) {
      if (serial === id && box.isConnected) {
        shiftStart.status("Tracker", "Unavailable");
        box.innerHTML = `<div class="evHint" role="alert">Shift observations unavailable. ${esc(err.message)} <button class="btn">Retry</button> <button class="btn" id="evAll">Reset filters</button></div>`;
        box.querySelector("button").onclick = () => read();
        box.querySelector("#evAll").onclick = () => {
          scope = "fgi:";
          selection.remember(scope);
          elapsed = 360;
          state = search = "";
          offset = 0;
          read("#evUnit");
        };
      }
    }
  }
  function show(box, r) {
    const cuts = Object.fromEntries(
      [...moments, ...(r.has_following ? [480] : [])].map((m) => {
        const t = time(Date.parse(r.cutoff) + m * 60_000);
        return [m, t + (m === 0 ? " · Open" : m === 480 ? " · Close" : "")];
      }),
    );
    const modes = {
      "": "All states",
      review: "Needs review",
      protected: "Protected SOIs",
      critical: "Limited slack",
      ...Object.fromEntries(
        Object.entries(r.states).map(([k, n]) => [k, k + " (" + n + ")"]),
      ),
    };
    if (!Object.hasOwn(modes, state)) state = "";
    const score = r.closed && r.score != null ? r.score.toFixed(1) : "—";
    const rule = r.closed
      ? "Close uses observed completions against the frozen list. The score weights standard labor minutes. Missing evidence withholds the score."
      : "Ordinary confirmations post at the next cutoff. A missing confirmation prompts a check. No score until close.";
    const scopes = fleetScopeOptions(r.units);
    if (!Object.hasOwn(scopes, scope))
      throw Error("Unavailable reporting unit.");
    shiftStart.status(
      r.closed ? "Shift close" : "In progress",
      time(r.asof) + " ET",
      "Shift " + r.shift_number + " · " + scopes[scope],
    );
    box.innerHTML = `<div class="evSection"><div><h2>${r.closed ? "Shift close" : "Intrashift tracker"}</h2>
      <p>${time(r.asof)} ET · ${esc(scopes[scope])} · ${r.planned} frozen SOIs</p></div>
      ${badge(r.closed ? "Adjacent snapshot" : "Provisional", r.closed ? "green" : "blue")}</div>
      <div class="evFilters evTrackFilters">
        <label>Observation · ET<select id="evMoment">${opts(cuts, String(elapsed))}</select></label>
        <label>Scope<select id="evUnit">${opts(scopes, scope)}</select></label>
        <label>Show<select id="evStatus">${opts(modes, state)}</select></label>
        <label>Find assignment<input type="search" id="evLook" maxlength="120" value="${esc(search)}" placeholder="SOI, line, BEMSID"></label>
      </div>
      <dl class="evTotals">
        <div><dt>Shift score ${info("The closed score here is 100 times completed standard minutes divided by frozen standard minutes. This is the original close. See Results for approved relief. The original fixture has no excused minutes, extra work credit or deductions.")}</dt><dd id="evClosedScore">${score}</dd></div>
        <div><dt>Confirmed</dt><dd>${fmt(r.confirmed)} <small>of ${fmt(r.planned)}</small></dd></div>
        <div><dt>${r.closed ? "Unconfirmed" : "Due unconfirmed"}</dt><dd>${fmt(r.due_unconfirmed)} <small>of ${fmt(r.due)} due</small></dd></div>
        <div><dt>Earned min</dt><dd>${fmt(r.earned_minutes)} <small>of ${fmt(r.planned_minutes)}</small></dd></div>
      </dl>
      <div class="evTrackNote"><div><b>${r.to_review} to review.</b> ${rule} ${r.has_following ? "" : "No following cutoff is available."}
      Position and MBU are synthetic. Posting gaps alone cannot measure productivity.</div>
      ${namespace() === "outlook" ? button("Interventions", "cmd-interventions", "btn", "grid") : ""}
      ${button("Team reasons", r.closed ? "close-reasons" : "cases-" + r.scene, "btn", "flag")}
      <button class="btn" id="evReview">${state === "review" ? "Show all" : "Review queue"}</button></div>
      ${outlook.live(r)}
      <div id="evRows" aria-live="polite"></div>`;
    const rerun = (id) => {
      state = "";
      offset = 0;
      read(id);
    };
    $("#evMoment").onchange = (e) => {
      elapsed = Number(e.target.value);
      rerun("#evMoment");
    };
    $("#evUnit").onchange = (e) => {
      scope = e.target.value;
      selection.remember(scope);
      search = "";
      rerun("#evUnit");
    };
    $("#evLook").oninput = (e) => {
      search = e.target.value;
      offset = 0;
      rows(r);
    };
    $("#evStatus").onchange = (e) => {
      state = e.target.value;
      offset = 0;
      rows(r);
    };
    $("#evReview").onclick = () => {
      state = state === "review" ? "" : "review";
      offset = 0;
      search = "";
      show(box, r);
      $("#evRows").scrollIntoView({ block: "start" });
      $("#evReview").focus({ preventScroll: true });
    };
    rows(r);
  }
  function intervention(row) {
    if (!row || !review(row) || offset !== 0) return "";
    const price =
      row.delay_480 == null
        ? "The cost of a later finish is unknown."
        : `An 8-hour slip in ${esc(row.aircraft)}’s finish adds <strong>${fmt(row.delay_480)} units</strong> if other finishes stay fixed.`;
    const task = {
      "Check predecessor": "Check the predecessor posting",
      Blocked: "Check the material hold",
      "Due unconfirmed": "Confirm progress with the assigned crew",
      "Still open": "Review the open work at handoff",
      Unresolved: "Reconcile missing completion evidence",
    }[row.state];
    return `<section id="evIntervention" aria-label="First review in this list">
      <div class="evOver">Review ${fmt(row.review_order)} · ${esc(row.aircraft)}${row.protected ? " · Protected" : ""}</div>
      <div><strong>${task}</strong> ${link(row)}</div>
      <p>${price} This amount applies once to the aircraft.</p>
      <details><summary>How is review order set?</summary>
        Check protected work first, then material blocks. Within those groups, check zero slack, unknown slack, limited slack, then the rest. Flag missing costs first within each group, then sort by the aircraft’s eight-hour exposure and due time.
        <p>Several jobs can share this exposure. It cannot be added across jobs or claimed as savings. The queue never changes dispatch or certifies completion.</p>
      </details>
    </section>`;
  }
  function rows(r) {
    bookmark();
    const q = search.trim().toUpperCase();
    const accepts = {
      review,
      protected: (x) => x.protected,
      critical: (x) =>
        !x.protected &&
        x.slack_minutes != null &&
        x.slack_minutes < x.training_minutes,
    };
    const selected = r.items.filter(
      (x) =>
        (!state || (accepts[state]?.(x) ?? x.state === state)) &&
        (!q ||
          [x.soi, x.aircraft, x.job, x.line_number, ...x.bemsids].some((v) =>
            v?.toUpperCase().includes(q),
          )),
    );
    const priority = (x) =>
      x.review_order ??
      r.to_review +
        (x.state === "In window" ? 1 : x.state === "Upcoming" ? 2 : 3);
    selected.sort(
      (a, b) =>
        priority(a) - priority(b) || Date.parse(a.end) - Date.parse(b.end),
    );
    const page = selected.slice(offset, offset + batch);
    const line = (
      x,
    ) => `<tr><td>${link(x)}<small>${review(x) ? "Review " + fmt(x.review_order) + " · " : ""}${esc(x.aircraft)}${x.line_number ? " · " + esc(x.line_number) : ""}</small>${review(x) ? `<small>${x.delay_480 == null ? "8h cost unknown" : "Aircraft +" + fmt(x.delay_480) + " units / 8h"}</small>` : ""}</td>
      <td>${badge(x.state, review(x) ? "orange" : x.finished ? "green" : "blue")}<small>${esc(x.reason || (x.observed ? "Posted " + time(x.observed) + " ET" : x.due ? "Check posting" : ""))}</small></td>
      <td>${time(x.end)}<small>${x.protected ? "Protected" : x.slack_minutes == null ? "Unknown slack" : fmt(x.slack_minutes) + " min slack"}</small></td>
      <td>${esc(x.bemsids.join(" · "))}<small>${esc(x.team)} · ${fmt(x.minutes)} labor min</small></td></tr>`;
    const pager =
      () => `<div class="evPage"><span>${page.length ? fmt(offset + 1) + "–" + fmt(offset + page.length) + " of " + fmt(selected.length) : "0 matches"}</span>
      <button class="btn" data-step="-1" ${offset === 0 ? "disabled" : ""}>Previous</button>
      <button class="btn" data-step="1" ${offset + batch >= selected.length ? "disabled" : ""}>Next</button></div>`;
    const box = $("#evRows");
    box.innerHTML =
      intervention(page[0]) +
      pager() +
      table(
        ["SOI", "Observation", "Due ET", "Assigned BEMSID"],
        page.map(line),
      ) +
      (page.length > 12 ? pager() : "");
    for (const b of box.querySelectorAll("[data-step]"))
      b.onclick = () => {
        offset += batch * Number(b.dataset.step);
        rows(r);
        box.scrollIntoView({ block: "start" });
      };
    $("#evReview").textContent =
      state === "review" ? "Show all" : "Review queue";
    labelTables();
  }
  const relation = {
    FS: "Finish to start",
    SS: "Start to start",
    FF: "Finish to finish",
    SF: "Start to finish",
    SAME: "Start together",
    OVERLAP: "Starts during predecessor",
    AFTER: "After completion",
  };
  function label(x) {
    if (x.phase === "estimate")
      return "Forecast reserve " + Number(x.job.split("/").pop());
    return x.phase || x.state;
  }
  function edges(title, links) {
    return `<h3>${title} · ${links.length}</h3>${
      links.length
        ? links
            .map(
              (x) =>
                `<div class="evEdge"><div>${x.traversable ? link(x) : esc(x.soi || x.job)} <small>${esc(x.aircraft)}</small></div>
       <div>${esc(relation[x.relation])}${x.lag_minutes ? " · " + x.lag_minutes + " min" : ""}
       <small>${esc(label(x))}${x.end ? " · " + time(x.end) + " ET" : ""}</small></div></div>`,
            )
            .join("")
        : "<p>None in this view.</p>"
    }`;
  }
  function detail(r, d) {
    const x = r.node;
    const cert =
      r.requirements == null
        ? "Unknown"
        : r.requirements.map((g) => g.join(" or ")).join(" and ") ||
          "None specified";
    const evidence = [
      ["Aircraft", x.aircraft],
      ["SOI", x.soi],
      ...(x.line_number ? [["Line", x.line_number]] : []),
      ...(x.phase ? [["Inspection", label(x)]] : []),
      ["State at cutoff", x.state],
      ...(r.reason ? [["Blocked by", r.reason]] : []),
      ...(x.start && x.start !== x.end ? [["Start ET", time(x.start)]] : []),
      ...(x.end ? [["Finish ET", time(x.end)]] : []),
      ["Duration", fmt(r.minutes) + " min"],
      ["Team", r.team || "Per role"],
      ["Required roles", r.roles.join(" · ")],
      ["Each worker needs", cert],
      ["Tool", r.tool || "None specified"],
      ...r.holds.map((h) => ["Hold", h]),
      ...r.parts.map((p) => [
        p.part,
        p.received
          ? "In hand"
          : r.conditions
            ? "Awaiting actual arrival"
            : "Awaiting arrival",
      ]),
    ];
    return `<div class="evDetail" id="evNetwork">${facts(evidence)}
      ${x.state === "Committed" && !x.phase ? button("Report a blocker", "report-" + encodeURIComponent(x.job), "btn", "flag") : ""}
      ${x.phase === "estimate" ? "<p>This reserve is forecast work. A real tag must be written before dispatch.</p>" : ""}
      ${r.conditions ? outlook.detail(null, r.conditions) : x.job === d.impact?.soi ? partDetail() : ""}
      <p>Dependencies at the planning cutoff. Follow a linked SOI to inspect its own requirements. Times after the frozen shift are forecasts.</p>
      ${edges("Predecessors", r.predecessors)}${edges("Successors in scope", r.successors)}
      </div>`;
  }
  async function open(key, history = [], returnToList = null) {
    const d = current();
    if (!d) return;
    openPanel(
      "SOI evidence",
      '<div id="evChecking" role="status">Verifying the source and dependency network…</div>',
    );
    const box = $("#evChecking");
    try {
      const r = await api(
        namespace() + "/job?" + new URLSearchParams({ scene: d.scene, key }),
      );
      if (!box.isConnected || !drawer.open) return;
      if (!matches(r, d) || r.node.job !== key)
        throw Error("Dependency facts changed.");
      openPanel(
        esc(r.node.soi || key),
        (history.length
          ? '<button class="plain" id="evTraceBack">← Previous SOI</button>'
          : returnToList
            ? '<button class="plain" id="evLinkedBack">← Linked work</button>'
            : "") + detail(r, d),
        "Planning evidence · " + time(d.cutoff) + " ET",
      );
      if (returnToList && !history.length)
        $("#evLinkedBack").onclick = returnToList;
      if (history.length)
        $("#evTraceBack").onclick = () =>
          open(history.at(-1), history.slice(0, -1), returnToList);
      for (const b of drawer.querySelectorAll('[data-action^="econ:trace-"]'))
        b.onclick = (e) => {
          e.stopPropagation();
          open(
            decodeURIComponent(b.dataset.action.slice("econ:trace-".length)),
            [...history, key].slice(-32),
            returnToList,
          );
        };
    } catch (err) {
      if (box.isConnected && drawer.open)
        box.textContent = "Evidence unavailable. " + err.message;
    }
  }
  function setMinute(at) {
    if (!moments.includes(at) && at !== 480) return;
    lastCut = current().plan_id;
    elapsed = at;
    state = search = "";
    offset = 0;
    scope = selection.unit();
  }
  return { tracker, reviewTime, reviewMinute, setMinute, link, open, matches };
}
