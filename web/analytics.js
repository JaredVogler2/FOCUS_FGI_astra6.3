"use strict";

(() => {
  const $ = (selector) => document.querySelector(selector);
  const url = new URL(location.href);
  const timeline = url.searchParams.get("timeline") || "outlook";
  const path = "./api/v1/" + timeline + "/runtime";
  const scenes = {
    initial: "Initial snapshot",
    quiet: "Overnight",
    busy: "Heavy changes",
    late: "Late corrections",
    removal: "Holds released",
    fallback: "Verified fallback",
    recovery: "Recovery",
  };
  const labels = [
    [
      "collection",
      "Data collection",
      "Read the inputs, validate revisions and rebuild the shift state. Includes any delay from cutoff to first pull. A failed cache check and a full fallback stay in this interval.",
    ],
    [
      "solver",
      "Solver",
      "Search candidate sequences and independently verify the improving plans. The first verified candidate is a milestone inside this interval.",
    ],
    [
      "crew",
      "Crew assignment",
      "Assign eligible mechanics and check task-specific experience preferences without changing protected work.",
    ],
    [
      "verification",
      "Final checks",
      "Check the forecast, firm dispatch and evidence for permitted alternative starts. Includes verification of the through-completion plan.",
    ],
    [
      "staging",
      "Prepare board",
      "Generate and independently read back the frozen dispatch and lead board. Check every assignment and inspection appointment.",
    ],
    [
      "desktop",
      "Desktop display",
      "Load the complete board at 1,440 pixels wide, check the layout and compare every visible cell.",
    ],
    [
      "phone",
      "Phone & publish",
      "Repeat at 390 pixels, recheck the files and publish the verified board. The 15-minute clock stops here.",
    ],
    [
      "forecast",
      "Forecast release",
      "Publish and recheck the separate forecast after the board. This is only the additional time to forecast readiness.",
    ],
  ];
  const groups = [
    ["Data", 0, 1],
    ["Solver", 1, 2],
    ["Crew & checks", 2, 4],
    ["Board & display", 4, 7],
  ];
  const fmt = (n) => n.toLocaleString("en-US");
  const seconds = (n) => n.toFixed(2) + " s";
  function duration(n) {
    if (n === null) return "—";
    const sec = Math.round(n);
    return n < 59.5
      ? n.toFixed(1) + " s"
      : Math.floor(sec / 60) + "m " + String(sec % 60).padStart(2, "0") + "s";
  }
  function day(r) {
    return new Date(r.credit_date + "T12:00:00Z").toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      timeZone: "UTC",
    });
  }
  function cutoff(r) {
    return (
      new Date(r.cutoff).toLocaleString("en-US", {
        timeZone: "America/New_York",
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hourCycle: "h23",
      }) + " ET"
    );
  }
  const shift = (r) => day(r) + " · Shift " + r.shift_number;
  const outcome = (r) =>
    r.ordinary
      ? r.passed
        ? "Within 15 min"
        : "Over 15 min"
      : r.scene === "initial"
        ? "Initial build"
        : "Recovery";
  const anchor = (r) => "./?cut=" + r.scene + "#" + timeline;
  let log, chosen;
  let appSource = "",
    appCommit = "";
  function showBuild(header) {
    const build = $("#build");
    const note = $("#deployment");
    const match = /^(vercel-main|vercel|connect-bundle)\/([a-f0-9]{40})$/.exec(
      header,
    );
    if (match) {
      [, appSource, appCommit] = match;
      const label = {
        "vercel-main": "Vercel · built from main",
        vercel: "Vercel build",
        "connect-bundle": "Connect bundle",
      }[appSource];
      build.textContent = label + " · " + appCommit.slice(0, 8);
      const code = document.createElement("code");
      code.textContent = appCommit;
      note.append(label + " · App commit ", code);
      build.hidden = false;
    } else {
      note.textContent = "App commit unavailable for this session.";
    }
    const identifiers = $("#identifiers");
    build.onclick = () => {
      identifiers.open = true;
      identifiers.querySelector("summary").focus();
    };
    if (location.hash === build.hash) {
      identifiers.open = true;
      identifiers.scrollIntoView();
    }
  }
  function sum(r, from, to) {
    return r.phases.slice(from, to).reduce((n, s) => n + s.seconds, 0);
  }
  function strip(r, limit) {
    return `<span class="strip" aria-hidden="true">${groups.map(([_, from, to], i) => `<i class="g${i}" style="width:${(sum(r, from, to) * 100) / limit}%"></i>`).join("")}</span>`;
  }
  function service() {
    const d = log;
    const missed = d.ordinary_count - d.passed_count;
    $("#source").textContent =
      (timeline === "outlook"
        ? "ECD-based fleet plan"
        : "Arrivals-only control") +
      " · " +
      fmt(d.size) +
      " jobs at peak · Synthetic replay";
    $("#service").innerHTML = `
    <div class="goal ${missed ? "missed" : ""}"><span>Within 15 minutes</span>
    <strong>${d.passed_count} <small>of ${d.ordinary_count}</small></strong>
    <span>Normal shifts</span></div>
    <div><span>Median board</span><strong>${duration(d.median_board_s)}</strong><span>Normal shifts</span></div>
    <div><span>Slowest normal board</span><strong>${duration(d.worst_board_s)}</strong><span>${scenes[d.worst_scene] || "No normal runs"}</span></div>
    <div><span>Full fallbacks</span><strong>${d.fallback_count}</strong><span>Included in time</span></div>`;
    $("#budget").textContent =
      `Search has up to ${d.limit_s - d.verify_reserve_s - d.publication_reserve_s} seconds from the common start, including input collection. The budget reserves ${d.verify_reserve_s} seconds for verification and ${d.publication_reserve_s} seconds for publication.`;
    $("#legend").innerHTML = groups
      .map(([label], i) => `<span><i class="g${i}"></i>${label}</span>`)
      .join("");
  }
  function displayList() {
    const kind = $("#filter").value;
    const list = log.runs.filter(
      (r) =>
        kind === "all" ||
        (kind === "normal"
          ? r.ordinary
          : kind === "exception"
            ? !r.ordinary
            : String(r.shift_number) === kind),
    );
    if (!list.some((r) => r.scene === chosen)) chosen = list.at(-1)?.scene;
    const max = Math.max(1, ...log.runs.map((r) => r.board_s));
    $("#scale").textContent = "0 – " + seconds(max);
    $("#runs").innerHTML =
      list
        .map(
          (
            r,
          ) => `<button class="run" data-run="${r.scene}" title="${groups.map(([key, a, b]) => key + " " + seconds(sum(r, a, b))).join(" · ")}" aria-pressed="${r.scene === chosen}">
        <span class="runTop"><b>${scenes[r.scene]}</b><strong>${seconds(r.board_s)}</strong></span>
        ${strip(r, max)}
        <span class="runEnd"><span>${shift(r)}</span><span class="${r.passed === false ? "failed" : ""}">${r.ordinary ? (r.fallback ? "Fallback · " + outcome(r) : outcome(r)) : "Separate"}</span></span>
      </button>`,
        )
        .join("") || '<p class="caption">No matching shift.</p>';
    $("#jump").innerHTML = list
      .map((r) => `<option value="${r.scene}">${shift(r)}</option>`)
      .join("");
    select(chosen);
  }
  function select(scene) {
    const r = log.runs.find((x) => x.scene === scene);
    if (!r) return;
    chosen = scene;
    for (const b of document.querySelectorAll("[data-run]"))
      b.setAttribute("aria-pressed", String(b.dataset.run === scene));
    $("#jump").value = scene;
    const current = new URL(location.href);
    current.searchParams.set("cut", scene);
    history.replaceState(null, "", current);
    $("#back").href = anchor(r);
    const tone = r.ordinary ? (r.passed ? "onTime" : "failed") : "cold";
    const remaining = log.limit_s - r.board_s;
    const margin = !r.ordinary
      ? "Separate timing"
      : remaining === 0
        ? "At displayed limit"
        : duration(Math.abs(remaining)) +
          (remaining >= 0 ? " to spare" : " over limit");
    const bits = r.phases.map((p, i) => {
      const [key, title, note] = labels[i];
      const extra =
        i === 1
          ? ` The first verified candidate was ready ${seconds(r.first_incumbent_s)} after the clock started.`
          : i === 0
            ? ` The first pull began ${r.pre_pull_s.toFixed(6)} s after the start. The run fetched ${r.fetched} aircraft files and reused ${r.reused} derived aircraft records.`
            : "";
      return `<details class="stage" data-phase="${key}"><summary>
        <span>${title}</span><span>${seconds(p.seconds)}</span><b>${seconds(p.elapsed)}</b>
      </summary><p>${note}${extra}</p></details>`;
    });
    $("#detail").innerHTML = `
      <div class="runHeading"><div><div class="kicker">${shift(r)}</div><h2 id="runName">${scenes[scene]}</h2></div>
      <span class="tag ${tone}">${outcome(r)}</span></div>
      <p class="caption">Cutoff ${cutoff(r)} · ${fmt(r.open)} open SOIs</p>
      <div class="finish">
        <div><span>Verified lead board</span><strong id="boardSeconds">${seconds(r.board_s)}</strong><span>${margin}</span></div>
        <div><span>Verified forecast</span><strong id="forecastSeconds">${seconds(r.forecast_s)}</strong><span>+${seconds(r.forecast_s - r.board_s)} after board</span></div>
      </div>
      ${r.fallback ? '<p class="fallback">The cache check failed. A full rebuild and its verification are included in this normal cycle.</p>' : ""}
      <div class="phaseHeading"><h3>Stage</h3><span>Duration</span><span>Elapsed</span></div>
      ${bits.slice(0, 7).join("")}
      <div class="ready">Board published · ${fmt(r.display_rows)} rows checked on both screens</div>
      ${bits[7]}
      <div class="links"><a href="${anchor(r)}">Open fleet plan →</a><a href="./api/v1/${timeline}/board?scene=${r.scene}" target="_blank" rel="noopener">Lead board →</a></div>
    `;
    $("#lineage").innerHTML =
      `<p>Method <code>${log.method}</code> · Input mode <code>${r.mode}</code></p>
    <p>Measurement commit <code>${log.commit}</code></p><p>Plan <code>${r.plan_id}</code></p><p>Input <code>${r.revision}</code></p><p>Forecast <code>${r.forecast_revision}</code></p><a href="${path}">Full timing data (JSON) →</a>`;
  }
  function download() {
    const fields = [
      "scene",
      "cutoff",
      "credit_date",
      "shift_number",
      "mode",
      "ordinary",
      "fallback",
      "open",
      "fetched",
      "reused",
      "pre_pull_s",
      "first_incumbent_s",
      "board_s",
      "forecast_s",
      "passed",
      "display_rows",
      "plan_id",
      "forecast_revision",
    ];
    const header = [
      "timeline",
      "jobs_at_peak",
      "method",
      "measurement_commit",
      ...fields,
      ...labels.map(([key]) => key + "_duration_s"),
      "app_source",
      "app_commit",
    ];
    const lines = log.runs.map((r) => [
      timeline,
      log.size,
      log.method,
      log.commit,
      ...fields.map((k) => r[k] ?? ""),
      ...r.phases.map((s) => s.seconds),
      appSource,
      appCommit,
    ]);
    const csv =
      [header, ...lines]
        .map((line) =>
          line
            .map((v) => '"' + String(v).replaceAll('"', '""') + '"')
            .join(","),
        )
        .join("\r\n") + "\r\n";
    const a = document.createElement("a");
    a.href = URL.createObjectURL(
      new Blob([csv], { type: "text/csv;charset=utf-8" }),
    );
    a.download = "focus-" + timeline + "-runs.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }
  async function load() {
    if (!["outlook", "economics"].includes(timeline)) throw Error();
    const response = await fetch(path, { cache: "no-store" });
    if (!response.ok) throw Error();
    const d = await response.json();
    if (
      !d.synthetic ||
      d.limit_s !== 900 ||
      (timeline === "outlook") !==
        (d.scenario === "synthetic-arrival-outlook") ||
      !/^[a-z]+$/.test(d.method) ||
      !/^[a-f0-9]{40}$/.test(d.commit) ||
      !Number.isInteger(d.size) ||
      d.runs.length !== Object.keys(scenes).length ||
      d.runs.at(-1).plan_id !== d.plan_id
    )
      throw Error();
    const hash = (x) => /^[a-f0-9]{64}$/.test(x);
    for (const [i, r] of d.runs.entries()) {
      if (
        Object.keys(scenes)[i] !== r.scene ||
        ![1, 2, 3].includes(r.shift_number) ||
        ![r.plan_id, r.forecast_revision, r.revision].every(hash) ||
        !["full", "reuse", "delta"].includes(r.mode) ||
        ![r.display_rows, r.open, r.fetched, r.reused].every(
          Number.isInteger,
        ) ||
        r.phases.length !== labels.length ||
        r.phases.some((p, k) => p.key !== labels[k][0] || p.seconds < 0) ||
        Math.abs(sum(r, 0, 7) - r.board_s) > 0.0001 ||
        Math.abs(sum(r, 0, 8) - r.forecast_s) > 0.0001
      )
        throw Error();
    }
    log = d;
    const cut = url.searchParams.get("cut");
    chosen = Object.hasOwn(scenes, cut) ? cut : "busy";
    service();
    displayList();
    $("#filter").onchange = displayList;
    $("#jump").onchange = (e) => select(e.target.value);
    $("#runs").onclick = (e) => {
      const button = e.target.closest("[data-run]");
      if (!button) return;
      select(button.dataset.run);
      if (innerWidth < 870) {
        $("#flow").focus({ preventScroll: true });
        $("#flow").scrollIntoView({ block: "start" });
      }
    };
    $("#csv").onclick = download;
    $("#csv").disabled = false;
    $("#analytics").hidden = false;
    showBuild(response.headers.get("X-FGI-Release"));
  }
  load().catch(() => {
    $("#source").textContent = "Run history unavailable";
    $("#problem").hidden = false;
    $("#problem").innerHTML =
      '<p>We could not verify the timing record. Refresh to try again.</p><a href="./analytics">Retry ECD history</a>';
  });
})();
