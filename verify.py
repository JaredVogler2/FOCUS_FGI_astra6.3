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
    required = {k: r for r in c.rows if r.status == "in_scope" for k in r.open_jobs}
    by_key = {b.key: b for b in plan.work}
    check(
        len(by_key) == len(plan.work)
        and not by_key.keys() & plan.blocked.keys()
        and by_key.keys() | plan.blocked.keys() == required.keys()
        and all(plan.blocked.values()),
        "census",
    )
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
        midnight = datetime.fromisoformat(str(r.scheduled_date)).replace(
            tzinfo=ZoneInfo(c.zone)
        )
        due = int((midnight + timedelta(days=1)).timestamp() / 60)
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
    for b in sorted(plan.work, key=lambda b: (b.start, b.key)):
        if b.start not in starts:
            continue
        job = c.jobs[b.key]
        crew = ", ".join(
            name + " (" + job.roles[i] + ")" for i, name in enumerate(b.crew)
        )
        expected.append(
            [
                minute(b.start),
                minute(b.start + job.minutes),
                job.aircraft,
                b.key,
                "Rework" if job.rework else "Baseline",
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
