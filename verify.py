"""Independent reconstruction. No decoder, ledger, priorities or scoring imports."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from model import admit


def check(ok, why):
    if not ok:
        raise ValueError(why)


def verify(c, plan):
    admit(c)
    check(
        plan.inspection_revision == (c.inspections.revision if c.inspections else None),
        "inspection revision",
    )
    required = {k: r for r in c.rows if r.status == "in_scope" for k in r.open_jobs}
    by_key = {b.key: b for b in plan.work}
    check(
        len(by_key) == len(plan.work)
        and not by_key.keys() & plan.blocked.keys()
        and by_key.keys() | plan.blocked.keys() == required.keys()
        and all(plan.blocked.values()),
        "census",
    )
    for parent, observer in c.required_pairs:
        check((parent in by_key) == (observer in by_key), "incomplete paired work")
    if c.inspections is not None:
        verify_inspections(c, by_key)
    for k, reason in plan.blocked.items():
        j = c.jobs[k]
        if required[k].active_constraints or j.hold:
            check(reason == "hold", "hold reason")
        elif j.requirements is None:
            check(
                reason == "unknown certification requirements", "certification reason"
            )
        elif any(part not in c.receipts for part in j.parts):
            check(reason == "parts", "parts reason")
        elif any(
            e.parent not in required and e.parent not in c.completed for e in j.parents
        ):
            check(reason == "external or missing predecessor", "external reason")
        elif any(
            e.parent not in by_key and e.parent not in c.completed for e in j.parents
        ):
            check(reason == "unresolved dependency or cycle", "dependency reason")
        else:
            check(reason == "no placement within horizon", "unplaced reason")
    check(all(by_key.get(b.key) == b for b in c.locks), "protected")
    slots = {s.start: s for s in c.slots}
    times = dict(c.completed)
    duties = defaultdict(list)
    tools = Counter()
    for s in c.slots:
        for name, a in s.external:
            check(name in s.roster, "external roster")
            duties[s.shift, name].append((s.start, s.end, a, s.end))
    for b in plan.work:
        j = c.jobs[b.key]
        a = j.aircraft
        end = b.start + j.minutes
        times[b.key] = b.start, end
        check(not required[b.key].active_constraints and not j.hold, "hold")
        check(all(x in c.receipts for x in j.parts), "parts")
        check(b.start in slots, "window")
        s = slots[b.start]
        check(
            a in s.allowed
            and end <= s.end
            and b.start >= j.earliest
            and (j.latest is None or j.latest >= end)
            and (s.last_start is None or b.start <= s.last_start),
            "calendar",
        )
        if j.tool:
            tools[b.start, j.tool] += 1
            check(tools[b.start, j.tool] <= s.tools.get(j.tool, 0), "tool")
        check(len(set(b.crew)) == len(b.crew) == len(j.roles), "crew size")
        for name, role in zip(b.crew, j.roles):
            p = s.roster.get(name)
            check(
                p
                and p.pool == role
                and p.team == j.team
                and (
                    (p.team is None and p.bemsid is None)
                    or (p.team is not None and p.bemsid is not None)
                )
                and p.valid_from <= b.start
                and end <= p.valid_until,
                "qualification",
            )
            check(j.requirements is not None, "missing certification census")
            if j.requirements:
                valid = {
                    h.name
                    for h in p.holdings
                    if h.active and h.start <= b.start and h.end >= end
                }
                check(
                    all(valid.intersection(group) for group in j.requirements),
                    "certification",
                )
            duties[s.shift, name].append((b.start, end, a, s.end))
    active = Counter()
    population = {}
    for (shift, name), spans in duties.items():
        roster = slots[spans[0][0]].roster
        if shift not in population:
            population[shift] = Counter(p.pool for p in roster.values())
        person = roster[name]
        active[shift, person.pool] += 1
        check(
            100 * active[shift, person.pool] <= 85 * population[shift][person.pool],
            "activation",
        )
        spans.sort()
        minutes = sum(y - x for x, y, _, _ in spans)
        for (_, end, a, limit), (start, _, other, _) in zip(spans, spans[1:]):
            check(end <= start, "overlap")
            if a != other:
                check(end + 15 <= min(limit, start), "transfer")
                minutes += 15
        check(minutes <= person.budget, "budget")
    # Reject even zero-lag cycles independently of endpoint inequalities.
    from graphlib import CycleError, TopologicalSorter

    graph = TopologicalSorter()
    for k in by_key:
        start, end = times[k]
        for edge in c.jobs[k].parents:
            check(edge.parent in times, "predecessor")
            graph.add(k, edge.parent)
            x, y = times[edge.parent]
            check(
                {
                    "FS": start - y >= edge.lag,
                    "SS": start - x >= edge.lag,
                    "FF": end - y >= edge.lag,
                    "SF": end - x >= edge.lag,
                    "SAME": start == x,
                    "OVERLAP": x <= start < y,
                    "AFTER": start >= y,
                }[edge.kind],
                "edge",
            )
    try:
        graph.prepare()
    except CycleError as exc:
        raise ValueError("cycle") from exc
    expected, prices = {}, {}
    for r in c.rows:
        if r.status != "in_scope":
            continue
        a = r.aircraft
        expected[a] = prices[a] = None
        if any(k not in by_key for k in r.open_jobs):
            continue
        release = max(times[k][1] for k in r.open_jobs)
        expected[a] = release
        if a not in c.rules:
            continue
        rule = c.rules[a]
        if rule.milestone == "handoff":
            expected[a] += rule.lag
        clock = rule.clock
        anchor = {
            "original_744": r.first_scheduled_date or r.scheduled_date,
            "current_744": r.scheduled_date,
            "fixed": clock.anchor,
            "unconfirmed": None,
        }[clock.basis]
        if anchor is None:
            continue
        day = anchor + timedelta(days=clock.day_offset)
        hh, mm = divmod(clock.minute_of_day, 60)
        naive = datetime(day.year, day.month, day.day, hh, mm)
        z = ZoneInfo(c.zone)
        # Independently round-trip possible UTC instants through the site zone.
        physical = {
            int(naive.replace(tzinfo=z, fold=f).timestamp() / 60) for f in (0, 1)
        }
        valid = [
            m
            for m in physical
            if datetime.fromtimestamp(m * 60, z).replace(tzinfo=None) == naive
        ]
        if len(valid) != 1:
            continue
        due = valid[0]
        remaining = expected[a] - due
        prices[a] = 0
        for threshold, rate in reversed(rule.curve):
            if remaining > threshold:
                prices[a] += (remaining - threshold) * rate
                remaining = threshold
    check(expected == plan.finish and prices == plan.penalties, "economics")
    return True


def verify_board(c, plan, data, *, three_shift=False):
    """Read rendered cells back independently, including crew, timing and protection."""
    from html.parser import HTMLParser

    if c.inspections or plan.inspection_revision:
        verify(c, plan)

    class Reader(HTMLParser):
        def __init__(self):
            super().__init__()
            self.rows = []
            self.cells = None
            self.cell = None

        def handle_starttag(self, tag, attrs):
            if tag == "tr":
                self.cells = []
            if tag == "td":
                self.cell = ""

        def handle_data(self, text):
            if self.cell is not None:
                self.cell += text

        def handle_endtag(self, tag):
            if tag == "td":
                self.cells.append(self.cell)
                self.cell = None
            if tag == "tr" and self.cells:
                self.rows.append(self.cells)

    def minute(t):
        return datetime.fromtimestamp(t * 60, ZoneInfo("UTC")).isoformat(
            " ", timespec="minutes"
        )[:16]

    parser = Reader()
    parser.feed(data.decode())
    parser.close()
    starts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    expected = []
    actual_lines = {}
    if c.inspections:
        graph = c.inspections
        actual_lines = {
            t.key: s.spec.link.line_number
            for s in graph.balances.values()
            for t in s.tags
        }
        real = len(plan.blocked.keys() - graph.activities.keys())
        estimates = sum(a.phase == "estimate" for a in graph.activities.values())
        check(
            f"{real} real SOIs unplaced in horizon · {estimates} estimates in forecast only".encode()
            in data,
            "inspection board summary",
        )
    for b in sorted(plan.work, key=lambda b: (b.start, b.key)):
        if b.start not in starts:
            continue
        job = c.jobs[b.key]
        crew = ", ".join(
            name + " (" + job.roles[i] + ")" for i, name in enumerate(b.crew)
        )
        key = b.key
        kind = "Rework" if job.rework else "Baseline"
        if c.inspections:
            phase = c.inspections.activities.get(key)
            if phase:
                check(phase.phase in ("opening", "revalidation"), "estimate on board")
                kind = "Open inspection" if phase.phase == "opening" else "Revalidate"
                owner = graph.balances[phase.baseline].spec.link
                key = owner.soi + " · Line " + owner.line_number
            elif key in graph.balances:
                kind = "Close baseline"
                owner = graph.balances[key].spec.link
                key = owner.soi + " · Line " + owner.line_number
            elif key in actual_lines:
                kind = "CI rework"
                key = key + " · Line " + actual_lines[key]
        expected.append(
            [
                minute(b.start),
                minute(b.start + job.minutes),
                job.aircraft,
                key,
                kind,
                crew,
                job.tool or "—",
                ", ".join(job.parts) or "—",
                "Yes" if b in c.locks else "",
            ]
        )
    check(parser.rows == expected, "board projection")
    if three_shift:
        # Independently derive the physical and credited intervals from the cutoff.
        local = datetime.fromtimestamp(c.cutoff * 60, ZoneInfo(c.zone))
        number = {6: 1, 14: 2, 22: 3}.get(local.hour)
        check(number is not None and local.minute == 0, "shift cutoff")
        day = local.date() + timedelta(days=int(number == 3))
        check(f"<p>Credited {day} · Shift {number}</p>".encode() in data, "credit date")
        window = f"<p>{minute(c.cutoff)} – {minute(c.cutoff + 480)} UTC · {len(expected)} assignments"
        check(window.encode() in data, "physical window")
    return expected


def verify_inspections(c, by_key):
    """Reconstruct balances, phase gates and eligibility independently of compilation."""
    from dataclasses import replace
    from model import Edge

    graph = c.inspections
    first = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    lead = {b.key for b in by_key.values() if b.start in first}
    opened = {k for r in c.rows for k in r.open_jobs}
    groups = defaultdict(lambda: defaultdict(list))
    for k, activity in graph.activities.items():
        check(
            k in opened
            and activity.baseline in graph.balances
            and activity.phase in ("opening", "estimate", "revalidation"),
            "unknown inspection activity",
        )
        groups[activity.baseline][activity.phase].append(k)
    estimates, deferred = set(), set()
    for k, state in graph.balances.items():
        spec = state.spec
        parent = graph.originals[k]
        check(
            spec.key == k and spec.link.aircraft == parent.aircraft,
            "inspection identity",
        )
        active = set()
        for tag in state.tags:
            check(c.jobs[tag.key] == tag.work, "CI demand")
            check((tag.key in opened) == (tag.state == "open"), "CI census")
            if tag.state == "open":
                active.add(tag.key)
            if tag.state == "resolved":
                check(
                    c.completed.get(tag.key, (None, None))[1] == tag.ended,
                    "CI completion",
                )
            else:
                check(tag.key not in c.completed, "unconfirmed CI completion")
        if state.closed is not None:
            check(
                state.validated is not None
                and state.writeup is not None
                and not active
                and c.completed[k][1] == state.closed
                and k not in opened
                and k not in groups,
                "unverified baseline closure",
            )
            continue
        check(k in opened, "missing inspection baseline")
        if state.validated is not None:
            check(
                state.writeup is not None
                and not active
                and k not in groups
                and c.jobs[k] == parent,
                "stale validation",
            )
            continue
        deferred.add(k)
        phases = groups[k]
        check(
            len(phases["opening"]) == int(state.started is None), "inspection opening"
        )
        check(len(phases["revalidation"]) == 1, "missing inspection revalidation")
        review = phases["revalidation"][0]
        if state.writeup is None or active:
            deferred.add(review)
        count = (
            0
            if state.writeup is not None or state.failed
            else max(0, spec.expected - len(state.tags))
        )
        check(len(phases["estimate"]) == count, "incorrect CI allowance")
        check(
            c.jobs[k] == replace(parent, parents=(*parent.parents, Edge(review))),
            "baseline gate",
        )
        start = [Edge(x) for x in phases["opening"]]
        for reserve in phases["estimate"]:
            deferred.add(reserve)
            estimates.add(reserve)
        templates = [(review, spec.validation)]
        templates.extend((x, spec.opening) for x in phases["opening"])
        templates.extend((x, spec.estimate) for x in phases["estimate"])
        for key, template in templates:
            j = c.jobs[key]
            dependencies = set(parent.parents) | set(template.parents)
            if key == review or key in estimates:
                dependencies.update(start)
            if key == review:
                dependencies.update(Edge(t) for t in active | set(phases["estimate"]))
            check(set(j.parents) == dependencies, "inspection precedence")
            ends = [end for end in (parent.latest, template.latest) if end is not None]
            check(
                set(j.parts) == set(parent.parts) | set(template.parts)
                and j
                == replace(
                    template,
                    parents=j.parents,
                    parts=j.parts,
                    earliest=max(parent.earliest, template.earliest),
                    latest=min(ends) if ends else None,
                    hold=parent.hold or template.hold,
                ),
                "inspection appointment constraints",
            )
    check(
        graph.deferred == deferred and graph.estimates == estimates,
        "inspection admission",
    )
    check(not deferred.intersection(lead), "conditional work on lead board")
    check(
        not any(
            lock.key in deferred or lock.key in graph.activities for lock in c.locks
        ),
        "conditional lock",
    )
