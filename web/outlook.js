"use strict";

// The outlook uses physical Eastern time. A supplier estimate can book work in
// the forecast. Only an actual arrival or withdrawal can clear that impact.
function arrivalView({ current, button, time, facts, org }) {
  const now = () => current().availability;
  const original = (value) =>
    !value ? "Unknown" : value.length === 10 ? value : time(value) + " ET";
  const due = (s) => (s ? time(s) + " ET" : "Unavailable");
  const basis = (p) =>
    p.capped
      ? "3-week cap"
      : p.overdue
        ? "Overdue ECD"
        : p.actual_arrival
          ? "In hand"
          : p.basis;
  const note =
    "Every planning cutoff sets a new limit three calendar weeks later at the same local time. The original ECD stays in the source. The earlier planning date never proves that a part arrived.";
  const dependency =
    "These are booked SOIs that still need a part or formal hold clearance. Successor counts can overlap. Firm dispatch excludes them.";
  const linkedCount = (p) => (org() ? org().parts[p.impact] : p.successors + 1);
  const sum = (p) =>
    p.restricted ? (org() ? linkedCount(p) : p.contingent + 1) : 0;
  const trace = (p) =>
    button(esc(p.soi), "trace-" + encodeURIComponent(p.soi), "plain");
  function summary(reference, methods) {
    const d = current(),
      a = now();
    const partial = d.penalty == null;
    const prior = d.comparison.find((m) => m.method === reference).subtotal;
    const delta = d.subtotal - prior;
    const change =
      delta === 0
        ? "Same cost"
        : prior
          ? ((100 * Math.abs(delta)) / prior).toFixed(1) +
            "% " +
            (delta < 0 ? "lower" : "higher")
          : fmt(Math.abs(delta)) + " more";
    const metric = (
      cmd,
      icon,
      label,
      n,
      msg,
    ) => `<button class="fpMetric" data-action="econ:${cmd}">
          <span>${ico(icon, 17)} ${label}${ico("right", 14)}</span><b>${n}</b><small>${msg}</small></button>`;
    return `<div class="fpSnapshot" id="fpSnapshot">
        <div class="fpPrice">
          <div class="fpEyebrow">${partial ? "Priced subtotal" : "Fleet penalty"} ${info("Synthetic units for all aircraft with known finishes and price rules. Crew preferences cannot increase this total.")}</div>
          <strong>${fmt(d.subtotal)} <small>units</small></strong>
          <span><b class="${delta > 0 ? "fpHigher" : ""}">${change}</b> vs ${methods[reference].toLowerCase()}${partial ? " · same priced set" : ""}</span>
        </div>
        ${metric("gaps", "plane", "Finishes", fmt(d.finished) + "<em> / " + d.eligible + "</em>", fmt(d.priced) + " priced")}
        ${metric("committed", "lock", "Frozen SOIs", fmt(d.next_shift), d.protected + " protected")}
        ${metric("pending", "box", "Conditional", fmt(a.conditional_sois), "Forecast only")}
        ${metric("timing", "clock", "Board ready", d.board_s.toFixed(1) + "<em> s</em>", "Run times · Forecast " + d.forecast_s.toFixed(1) + " s")}
      </div>
      ${partial ? `<div class="evWarn" role="status">${ico("alert", 18)}<span><strong>Fleet penalty · Total unknown.</strong> ${d.finished} finishes, ${d.priced} prices. ${button("Review missing rule", "gaps", "plain")}</span></div>` : ""}`;
  }
  function alert() {
    const a = now();
    const flagged = a.parts.filter((p) => p.capped || p.overdue);
    if (!flagged.length) return "";
    return `<div class="fpSignal" id="fpSignal">
       ${ico("box", 21)}
       <div>${flagged.map((p) => `<p><b>${esc(basis(p))} · ${esc(p.part)}</b><span>${p.capped ? "Original ECD" : "Past ECD"} ${esc(original(p.ecd))} <span aria-hidden="true">→</span> ${p.capped ? "used" : "provisional from"} ${esc(due(p.used_at))}</span></p>`).join("")}</div>
       ${button("Review parts", "parts", "plain", "arrow")}</div>`;
  }

  function milestone(label, value, extra, sel = false) {
    return `<div class="${sel ? "fpChosen" : ""}"><dt>${label}</dt><dd>${esc(value)}<small>${esc(extra)}</small></dd></div>`;
  }
  function explanation(p) {
    if (p.capped)
      return "The supplier date is beyond three weeks. FGI used the 21-day limit for scheduling. Confirm the delivery plan before releasing work.";
    if (p.overdue)
      return "The ECD passed without an actual arrival. Request a revised ECD. The next available slot is provisional.";
    if (p.actual_arrival)
      return "The actual arrival clears this part restriction. Other requirements still apply.";
    return "This booking depends on the estimated arrival. Confirm the part is in hand before releasing work.";
  }
  function timeline(p) {
    return `<details class="fpHistory"><summary>Planning history · ${p.history.length} ${p.history.length === 1 ? "snapshot" : "snapshots"}</summary>
          ${p.history
            .slice()
            .reverse()
            .map(
              (
                h,
              ) => `<div><strong>${time(h.cutoff)} ET · ${esc(h.basis)}</strong>
          <span>Original ECD ${esc(original(h.ecd))}</span>
          <span>${h.actual_arrival ? "Actual arrival " + esc(original(h.actual_arrival)) : "Used " + esc(due(h.used_at))} · SOI start ${time(h.scheduled)} ET</span></div>`,
            )
            .join("")}
      </details>`;
  }
  function supplyGap(p) {
    const risk = p.risk;
    if (!risk) return "";
    const gap = risk.booking_gap_minutes;
    const amount = risk.minimum_aircraft_penalty_increase;
    const hours = (n) =>
      [
        Math.floor(n / 1440) + "d",
        Math.floor((n % 1440) / 60) + "h",
        (n % 60) + "m",
      ]
        .filter((k) => !k.startsWith("0"))
        .join(" ");
    const caption =
      gap == null
        ? "Start unknown"
        : gap
          ? "Delivery needed " + hours(gap) + " earlier"
          : "Start falls after the supplier ECD";
    const detail =
      amount == null
        ? "Penalty exposure unknown."
        : amount
          ? "If the supplier date holds, " +
            esc(p.aircraft) +
            " alone incurs at least " +
            fmt(amount) +
            " extra units."
          : "The supplier date alone establishes no additional penalty. Check successor timing.";
    return `<div class="fpGap"><b>${caption}</b> ${info("This sensitivity compares the original ECD with the start and aircraft milestone. It holds the original price rules fixed and ignores processing time. It cannot establish the fleet impact or be added to another part.")}<p>${detail}</p></div>`;
  }
  function card(p) {
    const delivery = p.actual_arrival
      ? original(p.actual_arrival)
      : due(p.used_at);
    const state =
      p.capped || p.overdue ? "orange" : p.actual_arrival ? "green" : "blue";
    return `<article class="fpCard evPanel" data-impact="${esc(p.impact)}">
      <div class="fpCardTitle">
        <div><span class="fpOver">ETRAC · ${esc(p.impact)}</span><h3>${esc(p.name)}</h3></div>
        ${badge(esc(basis(p)), state)}
      </div>
      <div class="fpIdentity">${esc(p.part)} <span>·</span> Line ${esc(p.line)} <span>·</span> ${trace(p)}</div>
      <dl class="fpDates">
        ${milestone("Original ECD", original(p.ecd), "Supplier estimate")}
        ${milestone(p.actual_arrival ? "Actual arrival" : "Used for scheduling", delivery, p.actual_arrival ? "Confirmed in hand" : p.capped ? "Cutoff + 3 weeks" : p.overdue ? "Provisional" : "From ECD", true)}
        ${milestone("SOI start", due(p.scheduled), "Forecast booking")}
      </dl>
      <p>${esc(explanation(p))}</p>${supplyGap(p)}
      <div class="fpImpactCount"><span>${fmt(p.successors)} downstream SOIs${org() ? " across FGI" : ""} ${info("Direct and indirect successors of this SOI. Counts can overlap with other material and hold impacts.")}</span>
        <span>${fmt(sum(p))} dependent on this part</span>
        ${button("View " + fmt(linkedCount(p)) + " linked SOIs", "linked-" + encodeURIComponent(p.impact), "plain fpRelated", "list")}</div>
      ${timeline(p)}
      <footer>${button("Trace SOI", "trace-" + encodeURIComponent(p.soi), "btn", "network")}
      ${button("Aircraft " + esc(p.aircraft), "inspect-" + p.aircraft, "plain", "plane")}</footer>
      </article>`;
  }
  function effectBody(x, p) {
    const distance = (n) =>
      n ? fmt(n) + " " + (n === 1 ? "link" : "links") : "Direct impact";
    const item = (r) => {
      const extra = [...r.other_impacts, ...r.holds];
      const label = r.committed
        ? "Committed"
        : r.conditional
          ? "Conditional"
          : "Forecast";
      return `<li class="fpLinkedRow">
        <div>${button(esc(r.key), "trace-" + encodeURIComponent(r.key), "plain", "network")}${badge(label, r.committed ? "green" : r.conditional ? "orange" : "blue")}</div>
        <p>${esc(r.aircraft)} · ${esc(due(r.start))}</p>
        <small>${distance(r.steps)}${r.via ? " · via " + esc(r.via) : ""}</small>
        ${extra.length ? `<small class="fpAlso">Also waiting on ${extra.map(esc).join(", ")}</small>` : ""}
      </li>`;
    };
    return `<section id="fpLinked">
      <div class="fpLinkedHead">
        <span class="fpOver">${esc(x.impact)} · Line ${esc(p.line)}</span>
        <h3>${fmt(x.waiting_on_part)} of ${fmt(x.total)} waiting on this part</h3>
        <p>${esc(p.part)} · ${esc(basis(p))}</p>
        <p>Original ECD ${esc(original(p.ecd))}</p>
        <strong>${p.actual_arrival ? "Arrived " + esc(original(p.actual_arrival)) : p.restricted ? "Used for scheduling " + esc(due(p.used_at)) : "Impact removed"}</strong>
      </div>
      <p>${x.active ? (org() ? "These SOIs depend on the part. The direct job and intermediate dependencies can belong to other teams." : "The first SOI needs this part. Its linked jobs can also depend on other parts or holds.") : "This part has cleared. Check each job for any remaining restrictions."}</p>
      <div class="fpLinkedIntro">${fmt(x.total)} linked SOIs · ${fmt(Object.keys(x.by_aircraft).length)} aircraft ${info("When included, the direct job comes first, followed by linked SOIs in booking order. Each appears once. A link can be a predecessor, a simultaneous duty or an inspection. Conditional jobs stay out of dispatch.")}</div>
      <ul>${x.items.map(item).join("")}</ul>
      ${
        x.offset || x.next_offset != null
          ? `<div class="fpPager"><button class="btn" id="fpLinkedPrev" ${!x.offset ? "disabled" : ""}>Previous</button>
        <span>${fmt(x.offset + 1)}–${fmt(x.offset + x.items.length)} of ${fmt(x.total)}</span>
        <button class="btn" id="fpLinkedNext" ${x.next_offset == null ? "disabled" : ""}>Next</button></div>`
          : ""
      }
      </section>`;
  }
  async function linked(impact, follow, offset = 0) {
    const d = current();
    const p = d?.availability.parts.find((entry) => entry.impact === impact);
    if (!p) return;
    openPanel(
      "Linked work",
      '<div role="status" id="fpReading">Verifying the part, jobs and other restrictions…</div>',
    );
    const anchor = $("#fpReading");
    try {
      const res = await api(
        "outlook/parts?" +
          new URLSearchParams({
            scene: d.scene,
            impact,
            offset,
            ...(org() ? { level: org().level, unit: org().unit } : {}),
          }),
      );
      if (!anchor.isConnected || !drawer.open || current() !== d) return;
      if (
        !follow.matches(res, d) ||
        res.effect?.root !== p.soi ||
        res.effect?.impact !== impact ||
        res.effect.offset !== offset ||
        res.effect.total !== linkedCount(p) ||
        res.scope?.level !== org()?.level ||
        res.scope?.unit !== org()?.unit
      )
        throw Error("These jobs belong to a different snapshot.");
      openPanel(
        "Linked work",
        effectBody(res.effect, p),
        "Opening plan · " +
          time(d.cutoff) +
          " ET" +
          (org() ? " · " + fleetUnitName(org().unit) : ""),
      );
      const back = () => linked(impact, follow, offset);
      for (const b of drawer.querySelectorAll('[data-action^="econ:trace-"]')) {
        b.onclick = (e) => {
          e.stopPropagation();
          follow.open(
            decodeURIComponent(b.dataset.action.slice("econ:trace-".length)),
            [],
            back,
          );
        };
      }
      if ($("#fpLinkedPrev")) {
        $("#fpLinkedPrev").onclick = () =>
          linked(impact, follow, Math.max(0, offset - 50));
        $("#fpLinkedNext").onclick = () =>
          linked(impact, follow, res.effect.next_offset);
      }
    } catch (err) {
      if (anchor.isConnected && drawer.open)
        anchor.textContent = "Linked work unavailable. " + err.message;
    }
  }
  function parts() {
    const s = org();
    const a = s
      ? {
          ...now(),
          parts: now().parts.filter((p) => s.parts[p.impact]),
          holds: now()
            .holds.filter((h) => s.holds[h.aircraft])
            .map((h) => ({ ...h, affected: s.holds[h.aircraft] })),
          conditional_sois: s.conditional_sois,
        }
      : now();
    const d = s
      ? {
          ...current(),
          open: s.open,
          placed: s.open - Object.values(s.blocked).reduce((n, x) => n + x, 0),
        }
      : current();
    const sorted = a.parts
      .slice()
      .sort(
        (l, r) =>
          Number(r.capped) - Number(l.capped) ||
          Number(r.overdue) - Number(l.overdue) ||
          sum(r) - sum(l),
      );
    return `<section class="fpParts" aria-labelledby="fpPartsTitle">
      <div class="fpSub"><div><h2 id="fpPartsTitle">Parts &amp; holds</h2>
      <p>${esc(d.cutoff.slice(0, 4))} · ${a.parts.filter((p) => p.restricted).length} open part impacts · ${a.holds.length} open hold${a.holds.length === 1 ? "" : "s"}</p></div>
      ${a.conditional_sois ? button("See " + fmt(a.conditional_sois) + " conditional SOIs", "pending", "btn", "list") : ""}</div>
      <div class="fpGuide">${ico("clock", 18)}<span><b>3-week limit · ${time(a.cap_at)} ET</b> ${info(note)}<br>Later ECDs use this limit. Date-only ECDs start at Eastern midnight.</span></div>
      <div class="fpGrid">${sorted.map(card).join("")}</div>
      ${!sorted.length ? (s ? '<div class="evPanel fpEmpty">No part impacts touch this organization at this cutoff.</div>' : `<div class="evPanel fpEmpty">No part impacts were known at this cutoff. <a class="plain" href="./?cut=busy&amp;view=parts#outlook">Review heavy changes ${ico("arrow", 15)}</a></div>`) : ""}
      ${
        a.holds.length
          ? `<section class="fpHolds evPanel"><h3>Hold release estimates ${info("These synthetic estimates are separate from ECDs. The three-week cap applies only to parts. Only explicit clearance releases firm work.")}</h3>
      <p>Physical holds stay active until cleared. Dates below are synthetic planning assumptions.</p>
      ${a.holds
        .map(
          (
            h,
          ) => `<div class="fpHold"><span>${button(esc(h.aircraft), "inspect-" + h.aircraft, "plain")} · ${esc(h.hold)}</span><span>Release <b>${due(h.estimate)}</b></span><span>First SOI <b>${due(h.scheduled)}</b></span>
      ${button(fmt(h.affected) + " SOIs", "pending-" + h.aircraft, "plain", "list")}</div>`,
        )
        .join("")}</section>`
          : ""
      }
      <p class="fpRule">${info(dependency)} ${fmt(d.placed)} of ${fmt(d.open)} jobs booked. ${fmt(a.conditional_sois)} still depend on an arrival or clearance. These jobs and their affected successors stay out of firm dispatch. Counts by part and hold can overlap.</p>
    </section>`;
  }
  function detail(key, evidence) {
    const items =
      evidence?.parts || now().parts.filter((p) => !key || p.aircraft === key);
    const holds =
      evidence?.holds || now().holds.filter((h) => !key || h.aircraft === key);
    return `${evidence?.conditional ? '<p class="fpDependency">Conditional forecast. Confirm the following availability before dispatch.</p>' : ""}
       ${items
         .map(
           (p) => `<h3>${esc(p.name)} · ${esc(basis(p))}</h3>
        ${facts([
          ["ETRAC", p.impact],
          ["Part", p.part],
          ["Line", p.line],
          ["SOI", p.soi],
          ["Original ECD", original(p.ecd)],
          [
            p.actual_arrival ? "Actual arrival" : "Used for scheduling",
            p.actual_arrival ? original(p.actual_arrival) : due(p.used_at),
          ],
          ["SOI booking", due(p.scheduled)],
          ["Downstream SOIs", fmt(p.successors)],
        ])}
        <p>${esc(explanation(p))}</p>${supplyGap(p)}${timeline(p)}`,
         )
         .join("")}
       ${holds.map((h) => `<p><strong>${esc(h.aircraft)} · ${esc(h.hold)}</strong> remains active. Estimated release ${due(h.estimate)}.</p>`).join("")}
       ${items.length || holds.length ? button("Open parts & holds", "parts", "btn", "box") : ""}`;
  }
  function live(r) {
    const changed = r.live_parts?.filter((p) => p.changed) || [];
    if (!changed.length) return "";
    return `<div class="fpLive"><b>Fleet material update · plan unchanged</b>
       ${changed.map((p) => `<p>${esc(p.part)} · ${esc(p.soi)} · ${p.actual_arrival ? "Arrived " + esc(original(p.actual_arrival)) : "ECD " + esc(original(p.ecd))}. ${p.planned_at ? "Opening forecast used " + due(p.planned_at) + "." : "New since cutoff."}</p>`).join("")}</div>`;
  }
  function dock(view) {
    const actions = [
      ["planes", "Fleet", "plane"],
      ["work", "Work list", "list"],
      ["tracker", "Tracker", "trend"],
      ["results", "Results", "bars"],
    ];
    $("#dock").innerHTML =
      actions
        .map(
          ([key, title, icon]) =>
            `<button data-action="econ:${key}" aria-pressed="${key === view || (key === "planes" && ["parts", "people", "evidence"].includes(view))}">${ico(icon, 20)}${title}</button>`,
        )
        .join("") +
      `<button data-action="menu" aria-label="More views" aria-controls="nav" aria-expanded="false">${ico("menu", 20)}More</button>`;
  }
  return { summary, alert, parts, detail, live, dock, linked };
}
