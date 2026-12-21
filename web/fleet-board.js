(() => {
  const $ = (id) => document.getElementById(id);
  const rows = [...document.querySelectorAll("tbody tr")];
  const meta = JSON.parse($("metadata").textContent);
  const head = [...document.querySelectorAll("thead th")].map(
    (c) => c.textContent,
  );
  const get = (row) => [...row.cells].map((c) => c.textContent);
  const planes = new Set();
  const facts = (title, pairs) => {
    $("title").textContent = title;
    $("facts").replaceChildren();
    for (const [key, detail] of pairs) {
      const dt = document.createElement("dt"),
        dd = document.createElement("dd");
      dt.textContent = key;
      dd.textContent = detail;
      $("facts").append(dt, dd);
    }
    $("details").showModal();
  };
  $("help").onclick = () =>
    facts("Shift guide", [
      [
        "Frozen plan",
        "This is the verified next shift at the planning cutoff. Progress during the shift leaves the original commitments in place.",
      ],
      [
        "Credit date",
        "A shift opening at 22:00 local earns credit on the next day. Eligibility still uses the actual calendar date at the cutoff.",
      ],
      [
        "Protected",
        "The assigned people and start time are fixed. All changes require a new planning decision.",
      ],
      [
        "Inspections",
        "Opening and revalidation are appointments. Only real SOIs count as job commitments. Conditional findings appear in the forecast.",
      ],
      [
        "Verified margin",
        "How far a job can move in the forecast with other reservations and every aircraft finish preserved. A margin does not authorize delaying work.",
      ],
      [
        "Source",
        "All inputs are synthetic. Readiness and receipts require confirmation in an operational system.",
      ],
    ]);
  rows.forEach((r, i) => {
    const m = meta[i],
      cells = get(r);
    planes.add(cells[2]);
    r.tabIndex = 0;
    r.title = "View assignment · " + m.local;
    r.dataset.protected = cells[8] ? "yes" : "no";
    r.dataset.index = i;
    r.onclick = () =>
      facts(cells[3], [
        ["Aircraft", cells[2]],
        ["Site time", m.local],
        ["Team", m.team],
        ["Crew", cells[5]],
        ["BEMSID", m.people.join(", ")],
        ["Work type", cells[4]],
        ["Tool", cells[6]],
        ["Parts", cells[7]],
        ["Predecessors", m.parents.join(", ") || "No direct SOI predecessor"],
        ["Commitment", cells[8] ? "Protected" : "Frozen for this shift"],
        ["Verified margin", m.margin == null ? "Unknown" : m.margin + " min"],
      ]);
    r.onkeydown = (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        r.click();
      }
    };
  });
  [...planes].sort().forEach((a) => $("aircraft").add(new Option(a, a)));
  const cache = rows.map((r, i) => ({
    cells: get(r),
    text: [...get(r), meta[i].team, ...meta[i].people].join(" ").toLowerCase(),
  }));
  function render() {
    const q = $("search").value.trim().toLowerCase();
    const a = $("aircraft").value,
      filter = $("scope").value;
    let count = 0;
    rows.forEach((r, i) => {
      const { cells, text } = cache[i];
      const kind = cells[4];
      const selected =
        !filter ||
        (filter === "Protected" && cells[8] === "Yes") ||
        (filter === "Inspection duties" &&
          ["Open inspection", "Revalidate"].includes(kind)) ||
        (filter === "Rework" && kind.toLowerCase().includes("rework"));
      r.hidden = !(selected && (!a || a === cells[2]) && text.includes(q));
      if (!r.hidden) count++;
    });
    $("count").textContent = count
      ? count + " of " + rows.length + " assignments"
      : "No matches. Clear filters to see all assignments.";
  }
  $("search").oninput = render;
  $("scope").onchange = $("aircraft").onchange = render;
  $("reset").onclick = () => {
    for (const k of ["search", "scope", "aircraft"]) $(k).value = "";
    render();
  };
  $("clock").onclick = () => {
    const site = $("clock").getAttribute("aria-pressed") !== "true";
    $("clock").setAttribute("aria-pressed", String(site));
    $("clock").textContent = site ? "Show UTC times" : "Show site times";
    document.querySelectorAll("thead th").forEach((cell, i) => {
      if (i < 2)
        cell.textContent = site ? ["Site start", "Site end"][i] : head[i];
    });
    rows.forEach((row, i) => {
      for (const index of [0, 1]) {
        const cell = row.cells[index];
        cell.textContent = site
          ? index === 0
            ? meta[i].starts
            : meta[i].ends
          : cache[i].cells[index];
        cell.dataset.label =
          (index === 0 ? "Start " : "End ") + (site ? "local" : "UTC");
      }
    });
  };
  $("save").onclick = () => {
    const body = [head.concat(["BEMSID", "Site time", "Frozen plan"])];
    rows.forEach((r, i) => {
      if (!r.hidden)
        body.push([
          ...cache[i].cells,
          meta[i].people.join("; "),
          meta[i].local,
          document.querySelector(".lock").title,
        ]);
    });
    const csv = body
      .map((line) =>
        line
          .map((value) => {
            const v = /^[=+@\-\t\r]/.test(value) ? "'" + value : value;
            return '"' + v.replaceAll('"', '""') + '"';
          })
          .join(","),
      )
      .join("\r\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const a = document.createElement("a");
    a.download = "fgi-dispatch.csv";
    a.href = url;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  render();
})();
