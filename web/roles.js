"use strict";

// Presentation only. Never pass this choice to the API, a journal, an identity
// field, the scheduler or the customer view. A new tab can have a different role.
const shiftStart = (() => {
  const roles = {
    lead: {
      name: "Lead",
      icon: "list",
      task: "Dispatch the team and follow up on delays",
      actions: ["committed", "review", "reasons"],
      tip: "Check the people and times on the lead board. For one team, use Organization and open committed work. Tracker keeps those assignments fixed.",
      ask: "Tracker at minute 360",
    },
    mechanic: {
      name: "Mechanic",
      icon: "person",
      task: "Find my jobs and report what stopped work",
      actions: ["find", "reasons", "tracker"],
      tip: "BEMSID is your mechanic ID. Each shop order identifier (SOI) is one job. Verify the line and crew before starting. A missing part or time spent searching goes to Fulfillment and stays in the target.",
      ask: "Valid excuses",
    },
    manager: {
      name: "Manager",
      icon: "bars",
      task: "Check progress by team, position or MBU",
      actions: ["review", "results", "risk"],
      tip: "Check the review queue first. Use Results for a closed shift, day or date range. Compare the same group and check coverage before interpreting the score.",
      ask: "Closed results",
    },
    supply: {
      name: "Supply chain",
      short: "Supply",
      icon: "box",
      task: "Trace ETRACs, parts and fulfillment issues",
      actions: ["parts", "conditional", "fulfillment"],
      tip: "Compare the original part estimate (ECD) with the date used for scheduling. The 21-day cap is a planning assumption. Verify the actual arrival and any remaining holds.",
      ask: "Part updates",
    },
    engineering: {
      name: "Engineering",
      short: "Eng.",
      icon: "network",
      task: "Review manufacturing and industrial engineering feedback",
      actions: ["network", "work", "critical"],
      tip: "Review missing links with both engineering groups. A report of partial release stays in the log. The scheduler still requires full SOI completion on a finish prerequisite.",
      ask: "Valid excuses",
    },
    quality: {
      name: "Quality",
      icon: "shield",
      task: "Check findings, write-up and revalidation",
      actions: ["quality", "visits", "qlog"],
      tip: "Match the aircraft, line and SOI. An explicit write-up completion releases unused reserve. Resolve the findings and check the gates before revalidation.",
      ask: "Customer inspections",
    },
    training: {
      name: "Training",
      icon: "grid",
      task: "Find scarce certifications and qualified backups",
      actions: ["training", "crew", "critical"],
      tip: "Look for packages with no backup. Check team, shift, certifications, coverage and release time. A training recommendation cannot qualify or assign a mechanic.",
      ask: "Training priorities",
    },
    support: {
      name: "Support desk",
      short: "Support",
      icon: "headset",
      task: "Triage tool, access and production issues",
      actions: ["support", "review", "critical"],
      tip: "In Team reasons, choose your review desk and Waiting for action. Read the evidence before responding. Acknowledging a report leaves the opening plan intact.",
      ask: "Valid excuses",
    },
    liaison: {
      name: "Customer liaison",
      short: "Liaison",
      icon: "calendar",
      task: "Check visit windows and inspection status",
      actions: ["visits", "quality", "conditional"],
      tip: "Use Customer visits for a limited lookahead. Check the cutoff and distinguish the initial inspection from revalidation. Keep internal crew, cost and findings private.",
      ask: "Customer inspections",
    },
  };
  const storage = "focus.fgi.view.v1@" + new URL(".", location.href).pathname;
  let selected;
  function role() {
    if (selected === undefined) {
      selected = "";
      try {
        const saved = sessionStorage.getItem(storage);
        if (Object.hasOwn(roles, saved)) selected = saved;
      } catch {
        // With storage blocked, this page still supports role changes.
      }
    }
    return roles[selected];
  }
  const practice = () =>
    `<button type="button" class="rsPractice" data-start="practice">${ico("help", 17)}Practice a shift</button>`;
  const film = (chapter = "") => {
    const target = chapter
      ? `href="./walkthrough.html#${chapter}"`
      : 'href="./walkthrough.html"';
    const label = chapter ? "Watch this chapter" : "Watch video";
    return `<a class="rsFilm" ${target} target="_blank" rel="noopener noreferrer" aria-label="${label} with narration in a new tab"><svg width="17" height="17" viewBox="0 0 20 20" fill="none" aria-hidden="true"><circle cx="10" cy="10" r="9" stroke="currentColor" stroke-width="1.6"/><path fill="currentColor" d="M8 5.6l6.3 4.4L8 14.4z"/></svg>${label}</a>`;
  };
  function switcher(place) {
    const item = role();
    return `<button type="button" class="rsSwitch" data-start="choose" data-place="${place}" aria-haspopup="dialog" aria-label="${item ? "Change role, current view " + item.name : "Choose role"}" title="${item ? item.name + " · Change role" : "Choose role"}">
      ${ico(item?.icon || "person", 17)}<span>${item?.name || "Choose role"}</span><span class="rsShort">${item?.short || item?.name || "Role"}</span>${ico("down", 14)}</button>`;
  }
  function choose() {
    const current = role();
    const here = !!$("#roleHome");
    const atStart = here && !$("#roleHome").hidden;
    openPanel(
      current ? "Change role" : "Choose a role",
      `<div class="rsPicker">
      <p>This changes your shortcuts and help in this tab. It does not sign you in, grant access or change the shift plan.</p>
      ${
        atStart
          ? ""
          : here
            ? '<button type="button" class="plain rsReturn" data-start="home">Go to my Fleet plan ' +
              ico("arrow", 16) +
              "</button>"
            : `<a class="plain rsReturn" href="${isFleet(page) ? esc(fleetView.startTarget()) : "./?cut=busy#outlook"}">Open role home · Eastern plan ` +
              ico("arrow", 16) +
              "</a>"
      }
      <div class="rsChoices">${Object.entries(roles)
        .map(
          ([id, r]) =>
            `<button type="button" data-role-choice="${id}" aria-pressed="${selected === id}">${ico(r.icon, 20)}<span><b>${r.name}</b><small>${r.task}</small></span>${ico(selected === id ? "check" : "right", 17)}</button>`,
        )
        .join("")}</div>
      <div class="rsTools">${current ? '<button type="button" class="plain" data-role-choice="">Clear role</button>' : ""}${film()}${practice()}</div></div>`,
    );
  }
  function change(id) {
    if (id !== "" && !Object.hasOwn(roles, id)) return;
    selected = id;
    let stored = true;
    try {
      if (id) sessionStorage.setItem(storage, id);
      else sessionStorage.removeItem(storage);
    } catch {
      stored = false;
    }
    if (drawer.open) drawer.close();
    for (const node of document.querySelectorAll(".rsSwitch"))
      node.outerHTML = switcher(node.dataset.place);
    // Refresh only the shortcuts. Keep the selected record, filters, cutoff,
    // observation and drafts on the current page.
    fleetView.refreshStart();
    const home = $("#roleHome");
    const onHome = home && !home.hidden;
    const target = onHome
      ? $("#roleTitle")
      : $("#top .rsSwitch") || $("#top .mobile") || $("#nav .rsSwitch");
    target?.focus({ preventScroll: true });
    if (onHome) window.scrollTo(0, 0);
    if (!onHome || !stored)
      toast(
        (role()?.name ? role().name + " view" : "Role cleared") +
          (stored
            ? " · Open Fleet plan for shortcuts."
            : " · Storage off. This change lasts until reload."),
      );
  }

  // The small strip always refers to the view being read. Results and review
  // logs can refer to an earlier opening than the cutoff at the top of the page.
  function status(label, detail, note = "") {
    const el = $("#shiftContext");
    if (!el) return;
    el.innerHTML = `<span class="rsSim">Synthetic</span><span class="rsWhen"><b>${esc(label)}</b><small>${esc(detail)}</small></span>${note ? `<span class="rsNote">${esc(note)}</span>` : ""}`;
    el.title = [label, detail, note].filter(Boolean).join(" · ");
  }
  function context(d, view, ahead, time) {
    const label = {
      command: "Command center",
      planes: "Plan & forecast",
      work: "Work list",
      people: "Frozen crew",
      parts: "Parts forecast",
      training: "Training",
      inspections: "Inspections",
      evidence: "Plan evidence",
      tracker: "Tracker",
      results: "Results",
      blockers: "Team reasons",
    }[view];
    status(
      label,
      date(d.credit_date) + " · Shift " + d.shift_number,
      (ahead ? "Opened " : "Arrivals only · ") + time(d.cutoff) + " ET",
    );
  }
  function home(d, scope, unitKey, reviewTime) {
    const r = role();
    const title = (s) => `<h2 id="roleTitle" tabindex="-1">${s}</h2>`;
    if (!r)
      return `<div class="rsWelcome"><div>${title("What’s your role?")}${film()}</div>
        <div class="rsPopular">${["lead", "mechanic", "manager"].map((id) => `<button type="button" data-role-choice="${id}">${ico(roles[id].icon, 16)}${roles[id].name}</button>`).join("")}
        <button type="button" data-start="choose" aria-haspopup="dialog">All roles ${ico("right", 15)}</button></div>${practice()}</div>`;
    const s = scope || d;
    const conditional = scope
      ? s.conditional_sois
      : d.availability.conditional_sois;
    const material = d.availability.parts.filter(
      (p) => p.restricted && (!scope || scope.parts[p.impact] > 0),
    );
    const flagged = material.filter((p) => p.capped || p.overdue);
    const exposure = d.aircraft
      .filter(
        (a) =>
          a.status === "in_scope" &&
          (!scope || scope.aircraft[a.aircraft] > 0) &&
          a.delay_480 != null,
      )
      .sort((a, b) => b.delay_480 - a.delay_480)[0];
    const label = fleetScopeOptions(d.reporting.units)[unitKey];
    const options = {
      committed: [
        "list",
        "Check assignments",
        fmt(s.next_shift) +
          " committed SOIs · " +
          fmt(s.protected) +
          " protected",
        "committed",
      ],
      review: ["trend", "Review progress", reviewTime, "review-queue"],
      reasons: [
        "flag",
        "Team reasons",
        "Read or log a delay this shift",
        "cases-" + d.scene,
      ],
      tracker: [
        "trend",
        "Check progress",
        "Compare postings with the plan",
        "tracker",
      ],
      results: [
        "bars",
        "See closed results",
        !d.previous
          ? "First snapshot · no close yet"
          : scope
            ? "Compare shifts, days and teams"
            : Number.isFinite(d.previous.score)
              ? "Last shift · " +
                d.previous.score.toFixed(1) +
                " / 100 original"
              : "Last shift · score unavailable",
        "latest-results",
      ],
      risk: [
        "plane",
        "Check delay risk",
        exposure
          ? "8h slip · " +
            exposure.aircraft +
            " +" +
            fmt(exposure.delay_480) +
            " units"
          : "Check aircraft price coverage",
        "exposure",
      ],
      parts: [
        "box",
        "Review part dates",
        fmt(material.length) +
          " restricted · " +
          fmt(flagged.length) +
          " capped or overdue",
        "parts",
      ],
      conditional: [
        "clock",
        "Conditional work",
        fmt(conditional) + " SOIs awaiting a part or clearance",
        "pending",
      ],
      fulfillment: [
        "flag",
        "Fulfillment reports",
        "Select Fulfillment in pending reviews",
        "team-queue",
      ],
      network: [
        "network",
        "Review missing links",
        "Choose an engineering review desk",
        "team-queue",
      ],
      support: [
        "headset",
        "Review team reports",
        "Choose a desk to see pending cases",
        "team-queue",
      ],
      qlog: [
        "flag",
        "Review quality holds",
        "Select Quality in pending reviews",
        "team-queue",
      ],
      work: [
        "search",
        "Trace a job",
        fmt(s.open) + " open SOIs · check dependencies",
        "reset",
      ],
      critical: [
        "clock",
        "Check limited slack",
        "Under " + fmt(d.training_minutes) + " min · unprotected jobs",
        "critical",
      ],
      quality: [
        "shield",
        "Inspect findings",
        "Review open tags and write-up status",
        "open-findings",
      ],
      visits: [
        "calendar",
        "Customer visits",
        "All FGI · separate lookahead",
        "visits",
      ],
      training: [
        "grid",
        "Find coverage gaps",
        "Check packages with no backup",
        "coverage-gaps",
      ],
      crew: [
        "person",
        "Review crew choices",
        fmt(s.crew.seats) + " assigned seats · check experience",
        "people",
      ],
    };
    function card(key) {
      if (key === "find")
        return `<form class="rsFind" id="rsFind" autocomplete="off"><label for="rsQuery">${ico("search", 15)} Find committed work</label><div><input id="rsQuery" type="search" maxlength="150" aria-label="Synthetic BEMSID or SOI" placeholder="Synthetic BEMSID or SOI"><button type="submit" aria-label="Search committed work">${ico("arrow", 18)}</button></div></form>`;
      const [icon, name, text, cmd] = options[key];
      const caption = `${ico(icon, 19)}<span><b>${esc(name)}</b><small>${esc(text)}</small></span>`;
      if (key === "visits")
        return `<a class="rsCard" href="./visits.html?cut=${d.scene}&amp;timeline=outlook" target="_blank" rel="noopener noreferrer" aria-label="Customer visits, all FGI, opens in a new tab">${caption}${ico("external", 17)}</a>`;
      return `<button type="button" class="rsCard" data-shortcut="${cmd}">${caption}${ico("right", 16)}</button>`;
    }
    return `<div class="rsBar"><div>${title(r.name + " · What needs attention?")}<button class="rsUnit" type="button" data-start="scope" aria-label="Change organization, ${esc(label)}">${ico("filter", 13)} ${esc(label)}</button></div>${practice()}</div>
      <div class="rsCards">${r.actions.map(card).join("")}</div>`;
  }

  const guides = {
    command: [
      "Decide where to intervene",
      "Start with Act now. Check the reporting time and contact the owner. Verify status means evidence is incomplete. The latest closed score is separate from this shift’s progress. Job impact shows individual fleet comparisons. Forecast risk uses synthetic scenarios.",
    ],
    planes: [
      "Read the opening plan",
      "Frozen SOIs are assigned for this shift. Conditional work still needs a part or clearance. The fleet penalty and lead board cover all FGI, even when Organization narrows the work list.",
    ],
    work: [
      "Find an assignment",
      "Set Work status to Committed. Search for a synthetic BEMSID or SOI. Open the SOI for times, prerequisites and Report a blocker. A forecast start alone cannot release work.",
    ],
    tracker: [
      "Decide who needs help",
      "Check the observation time and scope. Use Review queue to find what to check first. Due unconfirmed can mean a posting delay. The opening plan is fixed until close.",
    ],
    results: [
      "Identify the shift being scored",
      "The next cutoff closes the previous plan. Check Closed plan and Scope before reading the score. The original score uses earned standard minutes against frozen minutes. A dash means no score is available.",
    ],
    blockers: [
      "Record why a job stopped",
      "Check Opening shift, then choose Log reason. Missing links go to both engineering groups. Missing parts and search time go to Fulfillment. These reports leave the target unchanged.",
    ],
    parts: [
      "Check an ETRAC",
      "Compare the supplier date, planning date and actual arrival. Open the linked SOIs to see what depends on the part. Verify any other holds separately.",
    ],
    people: [
      "Check experience and eligibility",
      "Review who was eligible and why a preference was skipped. Experience can break a tie. Certification, team, shift and availability still apply.",
    ],
    training: [
      "Identify a backup",
      "Choose a time window and select No backup. Check the affected jobs, the qualifications needed and the candidate’s current workload.",
    ],
    inspections: [
      "Check inspection readiness",
      "Match line, aircraft and SOI. Compare reserved estimates with actual findings. Verify write-up completion and resolution before revalidation.",
    ],
    evidence: [
      "Verify this decision",
      "Check fleet coverage, plan identifier and runtime. Compare costs only when the same aircraft have prices. Board and forecast readiness are measured separately.",
    ],
  };
  function guide(view, ahead, chapter = "") {
    const r = role();
    const [title, help] = ahead
      ? guides[view]
      : [
          "Arrivals-only study",
          "This comparison waits for actual part arrival. Use the Eastern Fleet plan for ECD projections and role shortcuts.",
        ];
    return `<section class="rsGuide"><h3>${title}</h3><p>${help}</p>
      ${r && ahead ? `<h3>${r.name} guide</h3><p>${r.tip}</p>` : ""}
      <div class="rsTools">${film(chapter)}${practice()}${switcher("help")}</div>
      <details class="rsQR">
        <summary>Video QR code &amp; shift card</summary>
        <img src="./video-qr.png" loading="lazy" width="205" height="205" alt="QR code for the narrated walkthrough on the public FOCUS FGI demo">
        <span>Scan for the full walkthrough on the public demo site. The Command center chapter starts at 5:20.</span>
        <div class="rsTools">
          <a href="./video-qr.png" download="FOCUS-FGI-video-QR.png">Save QR code</a>
          <a href="./shift-card.pdf" target="_blank" rel="noopener noreferrer">Print shift card (PDF)</a>
        </div>
      </details></section>`;
  }
  function prompts(items, ahead) {
    const first = ahead && role()?.ask;
    return first && items.includes(first)
      ? [first, ...items.filter((s) => s !== first)]
      : items;
  }

  document.addEventListener("click", (e) => {
    const target = e.target.closest(
      "[data-start],[data-role-choice],[data-shortcut]",
    );
    if (!target || !D || document.body.classList.contains("customer")) return;
    const { start, roleChoice, shortcut } = target.dataset;
    if (roleChoice !== undefined) return change(roleChoice);
    if (shortcut && target.closest("#roleHome"))
      return fleetView.action(shortcut);
    if (start === "choose") {
      setMenu(false);
      return choose();
    }
    if (start === "practice") return shiftPractice();
    if (start === "home") {
      drawer.close();
      return fleetView.action("start");
    }
    if (start === "scope") {
      const field = $("#evScope");
      field?.scrollIntoView({ block: "center" });
      field?.focus({ preventScroll: true });
    }
  });
  return {
    switcher,
    context,
    status,
    home,
    guide,
    prompts,
    hasRole: () => !!role(),
  };
})();
