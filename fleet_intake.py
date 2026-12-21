"""Read matched, versioned synthetic inputs, validate scope and resolve hard facts."""

from collections import Counter
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

from etrac import Operation, materialize
from fleet_crew import Approval, Evidence
from fleet_source import CAL, FLEET, IMPACT, INSPECTED, ZONE, pins
from inspection_events import Fact, Inspection, Link
from inspections import prepare
from model import Edge, Holding, Job, PenaltyClock, Person, Rule, admit, eligible
from refresh import InvalidCache
from workload import SCENES, digest, encode


@dataclass(frozen=True)
class Input:
    case: object
    evidence: Evidence
    report: dict


def require(test, message):
    if not test:
        raise ValueError(message)


def expected(i):
    # Explicit independent fixture truth, including a 22:00 calendar boundary.
    omitted = (
        {"A28", "A29"},
        {"A28", "A29"},
        set(),
        {"A02", "A23"},
        set(),
        set(),
        {"A27"},
    )
    return set(FLEET) - omitted[i]


def check_scope(c, i, truth):
    shape = [(1, 14), (1, 22), (2, 6), (2, 14), (2, 22), (3, 6), (3, 14)]
    day, hour = shape[i]
    local = datetime.fromtimestamp(c.cutoff * 60, ZoneInfo(ZONE))
    require(
        c.zone == ZONE and local == datetime(2031, 1, day, hour, tzinfo=ZoneInfo(ZONE)),
        "physical cutoff",
    )
    require(
        {r.aircraft for r in c.rows} == set(FLEET) and len(c.rows) == 30,
        "fleet membership",
    )
    active = {r.aircraft for r in c.rows if r.status == "in_scope"}
    require(active == expected(i), "independent expected eligibility")
    require(
        digest(encode(sorted(c.completed))) == truth["completed"],
        "missing prior completion",
    )
    for r in c.rows:
        a = r.aircraft
        status = (
            "in_scope"
            if a in active
            else "unknown_date"
            if a == "A23"
            else "no_open_work"
            if a == "A27"
            else "pre_gate"
        )
        require(r.status == status, "wrong out-of-scope reason")
        require(
            digest(encode(sorted(r.open_jobs))) == truth["opened"][a],
            "open work changed",
        )
        holds = (
            ("open review",)
            if a == "A29" and i < 4
            else ("late stop",)
            if a == "A01" and i == 3
            else ()
        )
        require(r.active_constraints == holds, "wrong carryover constraints")
        first = truth["first"][a]
        due = (
            "2031-01-04"
            if a == "A02" and i == 3
            else "2031-01-02"
            if a == "A02" and i >= 4
            else "None"
            if a == "A23" and i == 3
            else first
        )
        require(
            str(r.first_scheduled_date) == first and str(r.scheduled_date) == due,
            "wrong scheduled or original date",
        )


def staffing(c, supplement, i):
    lo, count = supplement["scarce"]
    duration = CAL.value * 160
    fit = Holding("fit", c.cutoff, c.cutoff + duration)
    rare = Holding("special", c.cutoff, c.cutoff + duration)
    rosters = {}
    slots = []
    variant = supplement.get("structure", {})
    observed = variant.get("observations")
    stations = variant.get("stationed_from", {})
    shortage = i in (2, 3, 5)
    for s in c.slots:
        shift = s.shift
        if shift not in rosters:
            constrained = shortage and shift < 3
            roster = {}
            for n, (name, p) in enumerate(s.roster.items()):
                if p.pool == "work":
                    typical = lo <= n < lo + count
                    skills = (
                        (fit, rare)
                        if typical and (not constrained or n == lo)
                        else (fit,)
                    )
                else:
                    skills = (
                        () if constrained and n >= CAL.mechanics + 3 else p.holdings
                    )
                roster[name] = replace(
                    p, bemsid="SIM-" + name, team=p.pool, holdings=skills
                )
            for n in range(160, 168):
                role = "specialist" if n < 166 else "mentor"
                name = CAL.person(i + shift, n)
                roster[name] = Person(
                    role, team="work", bemsid="SIM-" + name, holdings=(fit,)
                )
            if observed:
                # Up to two activations, including simultaneous inspections.
                for n in range(168, 171):
                    name = CAL.person(i + shift, n)
                    roster[name] = Person(
                        "observer",
                        team="observation",
                        bemsid="SIM-" + name,
                        holdings=(Holding("observe", c.cutoff, c.cutoff + duration),),
                    )
            rosters[shift] = roster
        outside = tuple((name, "A28" if i < 2 else "outside") for name, _ in s.external)
        slots.append(
            replace(
                s,
                roster=rosters[shift],
                external=outside,
                allowed=s.allowed - {a for a, t in stations.items() if s.start < t},
                tools={
                    "kit": supplement["tool_count"] if shift or i != 2 else 2,
                    **({"gauge": 2} if observed else {}),
                },
            )
        )
    return tuple(slots)


def inspections(c, data):
    policies = []
    for a in INSPECTED:
        for n in range(9):
            k = f"{a}-{n * 10:04}"
            appointment = Job(a, 45, ("qa",), team="qa", requirements=(("inspect",),))
            estimate = Job(a, 60, rework=True, team="work", requirements=(("fit",),))
            policies.append(
                Inspection(
                    Link(a, "00" + a[1:], f"CHECK-{n + 1:02}"),
                    k,
                    30,
                    appointment,
                    estimate,
                    appointment,
                )
            )
    events = []
    for kind, t, seq, tag in data:
        work = replace(policies[0].estimate, minutes=90) if kind == "issued" else None
        events.append(
            Fact(f"CI-event-{seq}", policies[0].link, kind, t, t, seq, tag, work)
        )
    return prepare(c, policies, events)


def enrich(c, supplement, i):
    slots = staffing(c, supplement, i)
    rules = {}
    for a, item in supplement["terms"].items():
        lag = item["lag"]
        basis = "unconfirmed" if i == 3 and a == "A26" else item["basis"]
        clock = PenaltyClock(basis, item["day_offset"], item["minute_of_day"])
        rules[a] = Rule(
            tuple(tuple(x) for x in item["curve"]),
            "handoff" if lag else "release",
            lag,
            clock,
        )
    impacts = materialize(
        supplement["material"], {IMPACT: Operation("0013", IMPACT)}, c.cutoff, zone=ZONE
    )
    receipts = set(c.receipts)
    if impacts and not impacts[0]["active"]:
        receipts.add(impacts[0]["id"])
    jobs = {}
    families = {}
    cross = {
        "A03-0181": "A28-0000",
        "A04-0171": "A29-0000",
        "A08-0204": "A16-0212",
        "A11-0206": "A04-0217",
        "A20-0203": "A07-0208",
    }
    variant = supplement.get("structure", {})
    interval = variant.get("joint_interval", 0)
    inspections_at = {
        child: (parent, mode) for parent, child, mode in variant.get("observations", ())
    }
    require(
        len(inspections_at) == len(variant.get("observations", ())),
        "duplicate observation",
    )
    for key, j in c.jobs.items():
        n = int(key.split("-")[-1])
        team = j.roles[0]
        req = j.requirements or (("fit",),)
        roles = j.roles
        if team == "work" and n == 129 and "added" not in key:
            roles = (
                ("mentor", "specialist")
                if int(j.aircraft[1:]) % 4 == 0
                else ("specialist",)
            )
        if team == "work" and n % 50 == 14:
            req = (("fit",), ("special",))
        if (
            interval
            and roles == ("work",)
            and n % interval == 45
            and "added" not in key
        ):
            roles = ("work", "specialist")
        edges = j.parents
        tool = j.tool
        if key in inspections_at:
            parent, mode = inspections_at[key]
            # This is the observed step's definition in these source revisions.
            # Keep any existing parts. Use the sole tool slot for its gauge.
            require(
                roles == ("work",) and not tool and edges in ((), (Edge(parent),)),
                "unexpected observation source",
            )
            team, roles, req, tool = (
                "observation",
                ("observer",),
                (("observe",),),
                "gauge",
            )
            edges = (Edge(parent, mode),)
        if key in cross:
            edges = (*edges, Edge(cross[key]))
        parts = j.parts
        if key == IMPACT and impacts:
            parts = (*parts, impacts[0]["id"])
        jobs[key] = replace(
            j,
            roles=roles,
            requirements=req,
            team=team,
            parents=edges,
            parts=parts,
            tool=tool,
        )
        family = (n + supplement["family_offset"]) % 12
        if "specialist" in roles:
            family = supplement["specialist_tasks"][j.aircraft]
        families[key] = f"task-{family}"
    c = replace(
        c,
        jobs=jobs,
        slots=slots,
        rules=rules,
        receipts=frozenset(receipts),
        required_pairs=tuple(
            (parent, child) for child, (parent, _) in inspections_at.items()
        ),
    )
    c = inspections(c, supplement["inspection_events"])
    admit(c)
    for n in range(12):
        families[f"A06-CI-{n:02}"] = f"task-{n}"
    evidence = Evidence(
        c.cutoff, (Approval(*r) for r in supplement["approvals"]), families=families
    )
    return c, evidence, impacts


def fingerprint(c, evidence):
    """Bind actual demand, slots, roster order, source clocks and qualifications."""
    h = sha256()

    def add(x):
        h.update(encode(x))
        h.update(b"\n")

    add([c.cutoff, c.zone, c.inspections.revision, c.completed, sorted(c.receipts)])
    add(
        [
            [
                r.aircraft,
                str(r.scheduled_date),
                str(r.first_scheduled_date),
                r.status,
                r.open_jobs,
                r.active_constraints,
            ]
            for r in c.rows
        ]
    )
    add([asdict(b) for b in c.locks])
    if c.required_pairs:
        add(c.required_pairs)
    add({a: asdict(v) for a, v in c.rules.items()})
    add(
        [
            [
                k,
                j.aircraft,
                j.minutes,
                j.roles,
                j.team,
                j.parts,
                j.requirements,
                j.earliest,
                j.latest,
                j.hold,
                j.tool,
                j.rework,
                [(e.parent, e.kind, e.lag) for e in j.parents],
            ]
            for k, j in sorted(c.jobs.items())
        ]
    )
    for s in c.slots:
        add(
            [
                s.shift,
                s.start,
                s.end,
                sorted(s.allowed),
                s.tools,
                s.external,
                s.last_start,
                [
                    [
                        n,
                        p.pool,
                        p.bemsid,
                        p.team,
                        p.budget,
                        p.valid_from,
                        p.valid_until,
                        [(x.name, x.start, x.end, x.active) for x in p.holdings],
                    ]
                    for n, p in s.roster.items()
                ],
            ]
        )
    add(evidence.families)
    add([asdict(x) for _, x in sorted(evidence.latest.items())])
    return h.hexdigest()


def read(root, store, scene, checksum, mode="reuse"):
    i = SCENES.index(scene)
    raw = (root / "receipts.json").read_bytes()
    require(digest(raw) == checksum, "source revision")
    doc = json.loads(raw)
    require(
        store.calendar == CAL
        and store.zone == ZONE
        and mode in ("full", "delta", "reuse"),
        "source calendar or mode",
    )
    inputs, reference = doc["inputs"][scene]
    truth = (root / f"truth-{scene}.json").read_bytes()
    assumptions = (root / "assumptions.json").read_bytes()
    require(
        digest((root / scene).read_bytes()) == inputs
        and digest(truth) == reference
        and digest(assumptions) == doc["assumptions"],
        "source content mismatch",
    )
    locks = pins(doc["size"], i)
    fallback = False
    try:
        c, fetched, reused = store.pull(root, scene, mode, locks)
    except InvalidCache:
        fallback = True
        c, fetched, reused = store.pull(root, scene, "full", locks)
    check_scope(c, i, json.loads(truth))
    c, approval, parts = enrich(c, json.loads(assumptions), i)
    real = {k: j for k, j in eligible(c).items() if c.is_operation(k)}
    rework = sum(j.rework for j in real.values())
    if i == 2:
        require(
            len(real) == doc["size"] and rework == doc["size"] * 2 // 5, "heavy census"
        )
    s = c.slots[0]
    report = dict(
        source=inputs,
        assumptions=doc["assumptions"],
        normalized=fingerprint(c, approval),
        mode=mode,
        fetched=fetched,
        reused=reused,
        fallback=fallback,
        scope={r.aircraft: r.status for r in c.rows},
        expected=sorted(expected(i)),
        baseline=len(real) - rework,
        rework=rework,
        open=len(real),
        part=parts[0]["status"] if parts else None,
        part_state=parts[0]["ecd_state"] if parts else None,
        special=sum(
            any(x.name == "special" for x in p.holdings) for p in s.roster.values()
        ),
        inspectors=sum(bool(p.holdings) for p in s.roster.values() if p.pool == "qa"),
        forecast_only=len(c.inspections.estimates),
        locked=len(c.locks),
        anchor={
            r.aircraft: [str(r.first_scheduled_date), str(r.scheduled_date)]
            for r in c.rows
        },
        holds=dict(Counter(x for r in c.rows for x in r.active_constraints)),
    )
    if c.required_pairs:
        report.update(
            mixed=sum(j.roles == ("work", "specialist") for j in real.values()),
            restricted_slots=sum("A15" not in s.allowed for s in c.slots),
        )
    return Input(c, approval, report)
