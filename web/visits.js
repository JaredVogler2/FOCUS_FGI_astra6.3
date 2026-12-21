"use strict";

// A separate page. Only the allowlisted customer projection is requested.
(() => {
  const cuts = [
    "initial",
    "quiet",
    "busy",
    "late",
    "removal",
    "fallback",
    "recovery",
  ];
  const query = new URLSearchParams(location.search);
  const group = query.get("timeline") || "outlook";
  let scene = query.get("cut") || "busy";
  let visits = [],
    ticket = 0;
  const $ = (key) => document.getElementById(key);
  const labels = {
    firm: "On shift board",
    forecast: "Forecast",
    recorded: "Recorded",
    unscheduled: "No window",
  };
  const eastern = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const calendarYear = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    year: "numeric",
  });
  const format = (value) => eastern.format(new Date(value)) + " ET";
  function node(tag, text, style = "") {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    if (style) element.className = style;
    return element;
  }
  function windowCard(label, item) {
    const box = node("div", null, "fqWindow");
    box.append(
      node("span", label),
      node("b", labels[item.status], "fqStatus " + item.status),
      node("strong", item.at ? format(item.at) : "Time unknown"),
    );
    if (item.end) box.append(node("small", "Until " + format(item.end)));
    return box;
  }
  function row(item) {
    const card = node("article", null, "fqCard");
    const name = node(
      "h2",
      item.aircraft + " · Inspection " + String(item.number).padStart(2, "0"),
    );
    const windows = node("div", null, "fqWindows");
    windows.append(
      windowCard("Initial inspection", item.opening),
      windowCard("Revalidation", item.revalidation),
    );
    card.append(name, windows);
    return card;
  }
  function render() {
    const key = $("visitMode").value,
      plane = $("visitPlane").value;
    const matches = (item) => key === "all" || item.status === key;
    const priority = (item) =>
      Math.min(
        ...[item.opening, item.revalidation].map((x) =>
          matches(x) && x.at && (x.status !== "recorded" || key === "recorded")
            ? Date.parse(x.at)
            : Infinity,
        ),
      );
    const rows = visits
      .filter(
        (v) =>
          (!plane || plane === v.aircraft) &&
          (matches(v.opening) || matches(v.revalidation)),
      )
      .sort(
        (a, b) =>
          priority(a) - priority(b) ||
          a.aircraft.localeCompare(b.aircraft) ||
          a.number - b.number,
      );
    $("visitCount").textContent = rows.length
      ? rows.length + " matching inspection" + (rows.length === 1 ? "" : "s")
      : "No matching inspections at this cutoff.";
    $("visitList").replaceChildren(...rows.map(row));
  }
  function valid(data) {
    const moment = (x) =>
      typeof x === "string" && Number.isFinite(Date.parse(x));
    const visit = (x) =>
      Object.hasOwn(labels, x.status) &&
      (x.status === "unscheduled"
        ? x.at === null && x.end === null
        : moment(x.at) &&
          (x.status === "recorded"
            ? x.end === null
            : moment(x.end) && Date.parse(x.end) > Date.parse(x.at)));
    return (
      data.synthetic === true &&
      data.timeline === group &&
      data.scene === scene &&
      moment(data.cutoff) &&
      Array.isArray(data.visits) &&
      data.visits.every(
        (x) =>
          typeof x.aircraft === "string" &&
          Number.isInteger(x.number) &&
          visit(x.opening) &&
          visit(x.revalidation),
      )
    );
  }
  async function read() {
    const id = ++ticket;
    $("visitList").replaceChildren();
    $("visitCount").textContent = "Checking appointment windows…";
    $("visitCut").textContent = "";
    $("visitPlane").disabled = $("visitMode").disabled = true;
    $("visitPrev").disabled = cuts.indexOf(scene) <= 0;
    $("visitNext").disabled = cuts.indexOf(scene) < 0 || scene === cuts.at(-1);
    try {
      if (!cuts.includes(scene) || !["outlook", "economics"].includes(group))
        throw Error();
      const reply = await fetch(
        "./api/v1/" + group + "/visits?scene=" + scene,
        { cache: "no-store" },
      );
      if (!reply.ok) throw Error();
      const data = await reply.json();
      if (id !== ticket) return;
      if (!valid(data)) throw Error();
      visits = data.visits;
      const selected = $("visitPlane").value;
      const planes = [...new Set(visits.map((x) => x.aircraft))];
      $("visitPlane").replaceChildren(
        new Option("All aircraft", ""),
        ...planes.map((k) => new Option(k, k)),
      );
      if (planes.includes(selected)) $("visitPlane").value = selected;
      $("visitCut").textContent =
        "As of " +
        format(data.cutoff) +
        " · " +
        calendarYear.format(new Date(data.cutoff)) +
        " · " +
        (group === "outlook" ? "Parts forecast" : "Arrivals only");
      $("visitPlane").disabled = $("visitMode").disabled = false;
      render();
    } catch {
      if (id !== ticket) return;
      visits = [];
      $("visitList").replaceChildren();
      $("visitCount").textContent =
        "Visit information is unavailable. Check the link or refresh this page.";
    }
  }
  function move(step) {
    const next = cuts[cuts.indexOf(scene) + step];
    if (!next) return;
    scene = next;
    history.replaceState(
      null,
      "",
      "?" + new URLSearchParams({ timeline: group, cut: scene }),
    );
    read();
  }
  $("visitPlane").onchange = $("visitMode").onchange = render;
  $("visitPrev").onclick = () => move(-1);
  $("visitNext").onclick = () => move(1);
  read();
})();
