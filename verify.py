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
    required = {k:r for r in c.rows if r.status == "in_scope" for k in r.open_jobs}
    by_key = {b.key:b for b in plan.work}
    check(len(by_key) == len(plan.work) and not by_key.keys() & plan.blocked.keys()
          and by_key.keys() | plan.blocked.keys() == required.keys()
          and all(plan.blocked.values()), "census")
    for k, reason in plan.blocked.items():
        j = c.jobs[k]
        if required[k].active_constraints or j.hold:
            check(reason == "hold", "hold reason")
        elif j.requirements is None:
            check(reason == "unknown certification requirements", "certification reason")
        elif any(part not in c.receipts for part in j.parts):
            check(reason == "parts", "parts reason")
        elif any(e.parent not in required and e.parent not in c.completed for e in j.parents):
            check(reason == "external or missing predecessor", "external reason")
        elif any(e.parent not in by_key and e.parent not in c.completed for e in j.parents):
            check(reason == "unresolved dependency or cycle", "dependency reason")
        else:
            check(reason == "no placement within horizon", "unplaced reason")
    check(all(by_key.get(b.key) == b for b in c.locks), "protected")
    slots = {s.start:s for s in c.slots}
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
        check(a in s.allowed and end <= s.end and b.start >= j.earliest
              and (j.latest is None or j.latest >= end)
              and (s.last_start is None or b.start <= s.last_start), "calendar")
        if j.tool:
            tools[b.start,j.tool] += 1
            check(tools[b.start,j.tool] <= s.tools.get(j.tool,0), "tool")
        check(len(set(b.crew)) == len(b.crew) == len(j.roles), "crew size")
        for name, role in zip(b.crew, j.roles):
            p = s.roster.get(name)
            check(p and p.pool == role and p.valid_from <= b.start
                  and end <= p.valid_until, "qualification")
            check(j.requirements is not None, "missing certification census")
            if j.requirements:
                valid = {h.name for h in p.holdings if h.active and
                         h.start <= b.start and h.end >= end}
                check(all(valid.intersection(group) for group in j.requirements),
                      "certification")
            duties[s.shift,name].append((b.start,end,a,s.end))
    active = Counter()
    population = {}
    for (shift,name), spans in duties.items():
        roster = slots[spans[0][0]].roster
        if shift not in population:
            population[shift] = Counter(p.pool for p in roster.values())
        person = roster[name]
        active[shift,person.pool] += 1
        check(100*active[shift,person.pool] <= 85*population[shift][person.pool],
              "activation")
        spans.sort()
        minutes = sum(y-x for x,y,_,_ in spans)
        for (_,end,a,limit),(start,_,other,_) in zip(spans, spans[1:]):
            check(end <= start, "overlap")
            if a != other:
                check(end + 15 <= min(limit,start), "transfer")
                minutes += 15
        check(minutes <= person.budget, "budget")
    # Reject even zero-lag cycles independently of endpoint inequalities.
    from graphlib import TopologicalSorter, CycleError
    graph = TopologicalSorter()
    for k in by_key:
        start,end = times[k]
        for edge in c.jobs[k].parents:
            check(edge.parent in times, "predecessor")
            graph.add(k,edge.parent)
            x,y = times[edge.parent]
            check({"FS":start-y >= edge.lag, "SS":start-x >= edge.lag,
                   "FF":end-y >= edge.lag, "SF":end-x >= edge.lag,
                   "SAME":start == x, "OVERLAP":x <= start < y,
                   "AFTER":start >= y}[edge.kind], "edge")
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
        midnight = datetime.fromisoformat(str(r.scheduled_date)).replace(tzinfo=ZoneInfo(c.zone))
        due = int((midnight + timedelta(days=1)).timestamp()/60)
        remaining = expected[a] - due
        prices[a] = 0
        for threshold, rate in reversed(rule.curve):
            if remaining > threshold:
                prices[a] += (remaining-threshold)*rate
                remaining = threshold
    check(expected == plan.finish and prices == plan.penalties, "economics")
    return True
