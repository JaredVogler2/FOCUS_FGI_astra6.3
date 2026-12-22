"use strict";

// A read-only lesson in a drawer. Fetch each step on demand so this never
// delays the board. No route change, assignment, score or journal submission.
const firstShiftJob = "A00-0180";
function shiftPractice() {
  const job = firstShiftJob;
  const steps = [
    {
      label: "Plan",
      title: "Who has the job?",
      elapsed: 0,
      state: "Upcoming",
      help:
        "Open Work list. Set Work status to Committed and search for the shop order identifier (SOI) " +
        job +
        ". Check the mechanic ID (BEMSID) and time.",
      question: "Which list should the team dispatch from?",
      answers: ["Conditional forecast", "Frozen assignments"],
      correct: 1,
      why: "Only committed jobs are on the frozen list. Protected means the assigned crew and time must stay fixed.",
      href: "cut=busy&view=work&example=first-shift",
      open: "Work list",
    },
    {
      label: "Track",
      title: "Does the crew need help?",
      elapsed: 465,
      state: "Due unconfirmed",
      help: "In Tracker, choose the 13:45 observation and open the review queue. Search for the same SOI under Find assignment.",
      question: "What would you do first?",
      answers: ["Check progress and posting time", "Record a final miss"],
      correct: 0,
      why: "A confirmation may still be pending. Check with the crew. If work stopped, open the SOI and use Report a blocker to record the reason.",
      href: "cut=busy&view=tracker&at=465&queue=review&example=first-shift",
      open: "Tracker",
    },
    {
      label: "Close",
      title: "What changed at close?",
      elapsed: 480,
      state: "Completed",
      help: "In Tracker, choose 14:00 · Close. Check the posting beside the same job. The crew and due time still come from the opening plan.",
      question: "What does the 14:00 posting tell you?",
      answers: [
        "The work finished at exactly 14:00",
        "The close recorded a completion",
      ],
      correct: 1,
      why: "A posting time tells you when the evidence appeared. Work can finish earlier. The next snapshot records the outcome against the original list.",
      href: "cut=busy&view=tracker&at=close&example=first-shift",
      open: "Shift close",
    },
    {
      label: "Results",
      title: "Whose score is this?",
      help: "The 14:00 snapshot opens Shift 2 and closes Shift 1. Open Results at Late corrections and check Closed plan and Scope.",
      question: "What does this result measure?",
      answers: ["Plan attainment across FGI", "This mechanic’s proficiency"],
      correct: 0,
      why: "For this original close, divide earned by frozen standard minutes and multiply by 100. Sparse synthetic postings explain the low score. They cannot measure individual productivity.",
      href: "cut=late&view=results",
      open: "Results",
    },
  ];
  const clock = (value) =>
    new Date(value).toLocaleTimeString("en-US", {
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
      timeZone: "America/New_York",
    });
  openPanel("Practice a shift", '<div id="rsLesson"></div>');
  const node = $("#rsLesson"),
    cache = [],
    answers = [];
  let index = 0;
  function verify(valid) {
    if (!valid) throw Error("Practice evidence changed");
  }
  async function read(step) {
    const results = step.elapsed === undefined;
    const data = await api(
      results
        ? "outlook/performance?scene=late"
        : "outlook/tracker?scene=busy&elapsed=" + step.elapsed,
    );
    verify(
      data.synthetic &&
        data.scenario === "synthetic-arrival-outlook" &&
        data.credit_date === "2031-01-02" &&
        data.plan_id &&
        data.revision,
    );
    if (results) {
      const r = data.results,
        s = r.summary;
      const closed = r.trend.filter((t) => t.selected);
      verify(
        data.scene === "late" &&
          data.closed_through === "busy" &&
          data.shift_number === 2 &&
          r.revision === data.revision &&
          r.level === "fgi" &&
          r.period === "shift" &&
          r.coverage.complete &&
          closed.length === 1 &&
          closed[0].scene === "busy" &&
          closed[0].plan_id === cache[0].plan &&
          closed[0].credit_date === data.credit_date &&
          closed[0].shift_number === 1 &&
          Date.parse(closed[0].closed_at) === Date.parse(cache[2].asof) &&
          s.P === cache[2].earned &&
          s.B === cache[2].frozen &&
          s.B > 0 &&
          Number.isFinite(r.score) &&
          r.score === cache[2].score,
      );
      return {
        facts: [
          ["All FGI · Shift 1", r.score.toFixed(1) + " / 100"],
          ["Earned minutes", fmt(s.P)],
          ["Frozen minutes", fmt(s.B)],
        ],
      };
    }
    const rows = data.items.filter((t) => t.job === job);
    verify(
      data.scene === "busy" &&
        data.shift_number === 1 &&
        clock(data.cutoff) === "06:00" &&
        data.level === "fgi" &&
        data.elapsed === step.elapsed &&
        data.closed === (step.elapsed === 480) &&
        rows.length === 1 &&
        Date.parse(data.asof) ===
          Date.parse(data.cutoff) + step.elapsed * 60000,
    );
    const item = rows[0],
      identity = JSON.stringify([
        data.plan_id,
        data.revision,
        data.method,
        data.forecast_revision,
        data.availability_revision,
        item.soi,
        item.start,
        item.end,
        item.bemsids,
        item.protected,
      ]);
    verify(
      item.soi === job &&
        item.protected &&
        item.bemsids.length &&
        item.state === step.state &&
        (step.elapsed !== 465 || item.review_order != null) &&
        (!step.elapsed || identity === cache[0].identity) &&
        (!data.closed || item.observed === data.asof),
    );
    return {
      plan: data.plan_id,
      identity,
      asof: data.asof,
      earned: data.earned_minutes,
      frozen: data.planned_minutes,
      score: data.score,
      facts: [
        [
          job + " · " + clock(data.asof) + " ET",
          step.elapsed ? item.state : "Committed · Protected",
        ],
        ["Assigned BEMSID", item.bemsids.join(", ")],
        ["Frozen time", clock(item.start) + "–" + clock(item.end) + " ET"],
        ...(item.observed ? [["Posted", clock(item.observed) + " ET"]] : []),
      ],
    };
  }
  function focus() {
    drawer.scrollTop = 0;
    node.querySelector("h3")?.focus({ preventScroll: true });
  }
  async function display() {
    const step = steps[index];
    if (!step) {
      node.innerHTML = `<div class="rsDone">${ico("check", 24)}<h3 tabindex="-1">You followed one shift</h3></div>
      <p>Start from committed work. Use Tracker to help the crew. Compare the same plan at close, then check the period and team in Results.</p>
      <p>Your original view and filters are unchanged.</p>
      <div class="rsTools"><button class="plain" id="rsAgain">Practice again</button>
      <button class="btn primary" data-action="close">Return to my view</button></div>`;
      $("#rsAgain").onclick = shiftPractice;
      focus();
      return;
    }
    node.innerHTML =
      '<p role="status">Checking the synthetic shift record…</p>';
    try {
      cache[index] ??= await read(step);
    } catch {
      if (!activePanel(node)) return;
      node.innerHTML =
        '<p role="alert">This example could not be verified against its opening plan. Your shift is unchanged.</p><button class="btn" id="rsRetry">Try again</button>';
      $("#rsRetry").onclick = display;
      return;
    }
    if (!activePanel(node)) return;
    const current = cache[index];
    node.innerHTML = `<div class="rsSteps">${steps.map((s, i) => `<span ${i === index ? 'aria-current="step"' : ""} class="${i < index ? "rsPast" : ""}">${i + 1}. ${s.label}</span>`).join("")}</div>
      <div class="rsEyebrow">Synthetic example · Jan 2 · Shift 1 · All FGI</div>
      <h3 tabindex="-1">${step.title}</h3>
      <dl class="rsTicket">${current.facts.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join("")}</dl>
      <p>${step.help}</p>
      <a class="rsTry" href="./?${esc(step.href)}#outlook" target="_blank" rel="noopener noreferrer">${step.elapsed === undefined ? "Open Results" : "See this job in " + step.open} in a new tab ${ico("external", 14)}</a>
      <div class="rsQuiz" role="group" aria-labelledby="rsQuestion"><b id="rsQuestion">${step.question}</b>
      ${step.answers.map((a, i) => `<button type="button" data-answer="${i}">${a}${ico("right", 15)}</button>`).join("")}</div>
      <div id="rsFeedback" role="status"></div>
      <div class="rsTools"><button id="rsPrev" class="btn" ${index ? "" : "disabled"}>Back</button>
        <button id="rsNext" class="btn primary" disabled>${steps[index + 1] ? "Next · " + steps[index + 1].label : "Finish"} ${ico("arrow", 15)}</button></div>`;
    function answer(n) {
      answers[index] = n;
      const correct = n === step.correct,
        feedback = $("#rsFeedback");
      for (const b of node.querySelectorAll("[data-answer]")) {
        b.setAttribute("aria-pressed", String(Number(b.dataset.answer) === n));
        b.className = correct ? "rsRight" : "rsWrong";
      }
      $("#rsNext").disabled = !correct;
      feedback.className = correct ? "rsRight" : "rsWrong";
      feedback.innerHTML = `<strong>${correct ? "Correct." : "Try again."}</strong> ${step.why}`;
    }
    for (const b of node.querySelectorAll("[data-answer]"))
      b.onclick = () => {
        answer(Number(b.dataset.answer));
        $("#rsFeedback").scrollIntoView({ block: "nearest" });
      };
    if (answers[index] !== undefined) answer(answers[index]);
    $("#rsPrev").onclick = () => {
      index--;
      display();
    };
    $("#rsNext").onclick = () => {
      index++;
      display();
    };
    focus();
  }
  display();
}
