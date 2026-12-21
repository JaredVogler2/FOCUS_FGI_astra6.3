"""Read-only certification coverage on a verified synthetic fleet plan.

A work package here is team, credited shift, roster role and the complete set
of certification requirements. It is not an authoritative course catalog.
A candidate must be on the roster and lack exactly one qualifying credential.
Every substitution is hypothetical. No booking, qualification or score is saved.
"""

from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache
import gzip
import json
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from etrac import stamp
from experience import _eligible
from fleet_follow import context
from fleet_intake import require
from fleet_release import exposure, operation, public_choice
from fleet_results import UNITS, organization, reporting_units
from fleet_slack import Duties
from fleet_source import CAL
from management import scope
from model import Booking, Holding, Person, Slot
from replay_graph import LIMIT, ReadGraph, file_for
from shift_calendar import credit
from training_risk import slip_costs
from workload import digest


WINDOWS = {"shift": 1, "day": 3, "week": 21}
FIXED_ROLES = {"lead", "mentor", "observer"}


def physical_roster(path, expected, first, count):
    """Read only the requested shifts after authenticating the entire source.

    This uses the measured normalization contract in replay_graph.encode_source.
    Partial calendars cannot be used to schedule the fleet.
    """
    with gzip.open(path, "rb") as source:
        data = source.read(LIMIT + 1)
    require(
        len(data) <= LIMIT and digest(data) == expected, "Wrong training roster source"
    )
    lines = data.splitlines()
    require(json.loads(lines[0])[0] == first, "Different roster cutoff")
    locks = tuple(
        Booking(item["key"], item["start"], tuple(item["crew"]))
        for item in json.loads(lines[2])
    )
    slots = []
    last = None
    for line in lines[5 + int(lines[3].startswith(b"[")) : -2]:
        shift, start, end, allowed, tools, external, latest, staff = json.loads(line)
        if shift >= count:
            break
        if shift != last:
            roster = {
                name: Person(
                    pool,
                    valid_from,
                    until,
                    budget,
                    tuple(Holding(*x) for x in holdings),
                    team,
                    bemsid,
                )
                for name, pool, bemsid, team, budget, valid_from, until, holdings in staff
            }
            require(len(roster) == len(staff), "Duplicate roster entry")
            template = staff
            last = shift
        else:
            require(staff == template, "Roster changed within one normalized shift")
        slots.append(
            Slot(
                start,
                end,
                shift,
                frozenset(allowed),
                roster,
                tools,
                tuple(map(tuple, external)),
                latest,
            )
        )
    return tuple(slots), locks


def roster(replay, scene, c, count):
    if not isinstance(c, ReadGraph):
        return tuple(s for s in c.slots if s.shift < count), c.locks
    facts = replay.row(scene)["inputs"]
    folder = replay.home.parent
    if "physical_normalized" in facts:
        folder = folder.parent
    return physical_roster(
        file_for(folder / "job-network", scene),
        facts.get("physical_normalized", facts["normalized"]),
        c.cutoff,
        count,
    )


def qualifications(slot, job, role):
    """Separate current authorization from one possible new certificate.

    The new certificate must satisfy every still-unsatisfied group. Expired
    coverage is never current. Do not propose overrides of inactive records.
    """
    qualified = []
    missing = []
    first = slot.start
    end = first + job.minutes
    for name, person in slot.roster.items():
        if (
            not person.bemsid
            or not job.team
            or person.team != job.team
            or person.pool != role
            or not person.valid_from <= first < end <= person.valid_until
            or job.requirements is None
        ):
            continue
        if _eligible(person, job, role, first):
            qualified.append(name)
            continue
        held = {
            h.name
            for h in person.holdings
            if h.active and h.start <= first and end <= h.end
        }
        groups = [set(g) for g in job.requirements if held.isdisjoint(g)]
        disallowed = {
            h.name
            for h in person.holdings
            if not h.active and h.start < end and first < h.end
        }
        options = set.intersection(*groups) - disallowed if groups else set()
        if options:
            missing.append((name, tuple(sorted(options))))
    return tuple(qualified), tuple(missing)


def replacement(duties, ctx, protected, slot, booking, position, incoming):
    """One independent seat, at the booked time. Check both sides of a swap.

    Caller checks current or hypothetical incoming qualifications. Only
    personnel change. All other resource usage and the original times stand.
    """
    c = ctx.case
    job = c.jobs[booking.key]
    start = slot.start
    shift = slot.shift
    outgoing = booking.crew[position]
    if incoming in booking.crew or booking.key in protected:
        return None
    if (start, incoming) in duties.owner:
        other = duties.owner[start, incoming]
        if other is None or other in protected:
            return None
        old = ctx.bookings[other]
        if outgoing in old.crew:
            return None
        vacated = c.jobs[other]
        role = vacated.roles[old.crew.index(incoming)]
        if not _eligible(slot.roster[outgoing], vacated, role, start):
            return None
        if duties.possible(incoming, slot, start, job) and duties.possible(
            outgoing, slot, start, vacated
        ):
            return ("exchange", other)
        return None
    active = duties.active[shift, job.roles[position]]
    active += int((shift, incoming) not in duties.spans)
    active -= int(len(duties.spans[shift, outgoing]) == 1)
    if active > duties.capacity[shift][job.roles[position]]:
        return None
    if duties.possible(incoming, slot, job=job) and duties.possible(
        outgoing, slot, remove=start
    ):
        return ("direct", None)
    return None


def linked(ctx, key):
    job = ctx.case.jobs[key]
    end = ctx.bookings[key].start + job.minutes
    children = set()
    for child, edge in ctx.children.get(key, ()):
        if (
            child not in ctx.bookings
            or edge.kind not in ("FS", "AFTER")
            or edge.lag < 0
        ):
            continue
        release = end + (edge.lag if edge.kind == "FS" else 0)
        if 0 <= ctx.bookings[child].start - release < CAL.value:
            children.add(child)
    return children


def cost_order(value):
    # Unpriced fleet runs disable the economic tiebreaker for all packages.
    return (True, None) if value is None else (False, -value)


@dataclass
class Seat:
    key: str
    position: int
    role: str
    qualified: int
    required: int
    backup: bool
    fixed: bool
    critical: bool | None
    price: int | None
    downstream: set
    candidates: list

    def priority(self):
        return (
            self.fixed,
            self.backup,
            self.qualified > self.required,
            cost_order(self.price),
            self.critical is not True,
            -len(self.downstream),
            self.qualified,
            self.key,
            self.position,
        )


def seats(ctx, slots, locks, choices, costs, count):
    c = ctx.case
    end = c.cutoff + count * CAL.value
    require(
        {s.shift for s in slots} == set(range(count))
        and all(
            c.cutoff + s.shift * CAL.value
            <= s.start
            < s.end
            <= c.cutoff + (s.shift + 1) * CAL.value
            for s in slots
        ),
        "Incomplete training calendar",
    )
    relevant = [b for b in ctx.plan.work if c.cutoff <= b.start < end]
    require(
        all(ctx.bookings.get(b.key) == b for b in locks), "Mismatched protected crew"
    )
    fixed = {b.key for b in locks}
    fixed.update(x for pair in c.required_pairs for x in pair)
    fixed.update(
        b.key
        for b in relevant
        if not c.is_operation(b.key)
        or any(role.lower() in FIXED_ROLES for role in c.jobs[b.key].roles)
    )
    duties = Duties(
        SimpleNamespace(slots=slots, jobs=c.jobs), SimpleNamespace(work=relevant)
    )
    when = {
        n: credit(
            datetime.fromtimestamp((c.cutoff + n * CAL.value) * 60, ZoneInfo(c.zone)),
            c.zone,
        )
        for n in range(count)
    }
    profiles = {}
    groups = defaultdict(list)
    support = Counter()
    for b in relevant:
        s = duties.slots[b.start]
        j = c.jobs[b.key]
        number = when[s.shift]["shift_number"]
        if not c.is_operation(b.key) or j.team not in UNITS:
            support[j.team, number] += len(b.crew)
            continue
        require(
            j.requirements is not None and len(b.crew) == len(j.roles),
            "Unknown qualification evidence",
        )
        slack = choices.get(b.key, {})
        margin = slack.get("slack_minutes")
        critical = None if margin is None else margin < slack["training_minutes"]
        flow = linked(ctx, b.key)
        for position, (worker, role) in enumerate(zip(b.crew, j.roles)):
            key = (j.team, number, role, j.requirements)
            signature = (key, b.start, j.minutes)
            if signature not in profiles:
                profiles[signature] = qualifications(s, j, role)
            current, possible = profiles[signature]
            require(worker in current, "Unqualified incumbent in training evidence")
            blocked = b.key in fixed

            def replacement_for(name):
                return replacement(duties, ctx, fixed, s, b, position, name)

            available = not blocked and any(
                replacement_for(name) for name in current if name not in b.crew
            )
            paths = []
            if not blocked:
                for name, options in possible:
                    if name in b.crew:
                        continue
                    method = replacement_for(name)
                    paths.extend(
                        (s.roster[name].bemsid, course, method) for course in options
                    )
            groups[key].append(
                Seat(
                    b.key,
                    position,
                    role,
                    len(current),
                    j.roles.count(role),
                    available,
                    blocked,
                    critical,
                    None if costs is None else costs[b.key],
                    flow,
                    paths,
                )
            )
    return groups, support


def peak(items):
    values = [s.price for s in items]
    return max(values) if values and None not in values else None


def example(ctx, seat):
    b = ctx.bookings[seat.key]
    job = ctx.case.jobs[seat.key]
    return operation(seat.key, job.aircraft) | dict(
        start=stamp(b.start),
        position=seat.position,
        committed=seat.key in ctx.commitments,
        conditional=seat.key in ctx.conditional,
        protected=seat.fixed,
        backup=seat.backup,
        critical=seat.critical,
        tight_links=sorted(seat.downstream),
        slip_cost=seat.price,
    )


def trainees(ctx, seats):
    # Collapse genuinely interchangeable courses only when their seat sets
    # match. A person on two different requirement paths is still one person.
    paths = defaultdict(list)
    for seat in seats:
        for name, course, check in seat.candidates:
            paths[name, course].append((seat, check))
    equivalents = defaultdict(list)
    for (name, course), items in paths.items():
        key = name, tuple((s.key, s.position) for s, _ in items)
        equivalents[key].append(course)
    for (name, _), courses in equivalents.items():
        items = paths[name, courses[0]]
        matches = [(seat, check) for seat, check in items if check]
        seat, method = (matches or items)[0]
        options = [s for s, _ in matches]
        yield dict(
            bemsid=name,
            learn=sorted(courses),
            matches=len(items),
            priority=None,
            additional=0,
            trial_seats=[(s.key, s.position) for s in options],
            coverage=[
                dict(job=s.key, position=s.position, exchange=method[1])
                for s, method in matches
            ],
            slack_unknown=sum(s.critical is None for s in options),
            options=len(matches),
            direct=sum(check[0] == "direct" for _, check in matches),
            uncovered=sum(not s.backup for s in options),
            critical=sum(s.critical is True for s in options),
            tight=sum(bool(s.downstream) for s in options),
            slip_cost=peak(options),
            example=example(ctx, seat),
            method=method[0] if method else "capacity",
            exchange=method[1] if method else None,
        )


def rank_candidate(item):
    return (
        not item["options"],
        not item["uncovered"],
        cost_order(item["slip_cost"]),
        -item["critical"],
        -item["tight"],
        -item["uncovered"],
        -item["options"],
        -item["direct"],
        -item["matches"],
        item["bemsid"],
        item["learn"],
    )


def shortlist(people, goals):
    """Greedily add complementary certification paths, never summing alternatives.

    This asks for at least one *option* per target seat. One worker can be an
    alternative for several jobs even if they could not staff them together.
    """
    pending = {(s.key, s.position) for s in goals}
    order = 0
    while pending:
        # The input order settles coverage ties by risk, flow and direct fit.
        idx, added = max(
            ((i, pending.intersection(p["trial_seats"])) for i, p in enumerate(people)),
            key=lambda row: len(row[1]),
        )
        require(added, "Training coverage has no matching witness")
        order += 1
        people[idx].update(priority=order, additional=len(added))
        pending.difference_update(added)
    for person in people:
        del person["trial_seats"]
    people.sort(key=lambda p: (p["priority"] is None, p["priority"]))
    return order


def package(ctx, key, items):
    team, shift, role, requirements = key
    seats = sorted(items, key=Seat.priority)
    people = sorted(trainees(ctx, seats), key=rank_candidate)
    free = [s for s in seats if not s.fixed]
    gaps = [s for s in free if not s.backup]
    thin = [s for s in gaps if s.qualified == s.required]
    reach = [s for s in seats if any(test for _, _, test in s.candidates)]
    new = [s for s in reach if not s.backup]
    sole = any(s.qualified == s.required for s in new)
    band = (
        "single"
        if sole
        else "gap"
        if new
        else "flex"
        if reach
        else "capacity"
        if people
        else "review"
        if gaps
        else "covered"
    )
    courses = shortlist(people, new or reach)
    examples = seats[:5]
    return dict(
        **organization(team, shift),
        shift_number=shift,
        role=role,
        requirements=[list(g) for g in requirements],
        band=band,
        shortlist=courses,
        seats=len(seats),
        fixed=len(seats) - len(free),
        minimum_qualified=min(s.qualified for s in seats),
        thin=len(thin),
        no_backup=len(gaps),
        potential=len(reach),
        new_coverage=len(new),
        critical=sum(s.critical is True for s in seats),
        slack_unknown=sum(s.critical is None for s in seats),
        tight=sum(bool(s.downstream) for s in seats),
        conditional=sum(s.key in ctx.conditional for s in seats),
        committed=sum(s.key in ctx.commitments for s in seats),
        slip_cost=peak(seats),
        target_cost=peak(new or reach),
        candidates=len({t["bemsid"] for t in people}),
        flexible=len({t["bemsid"] for t in people if t["options"]}),
        examples=[example(ctx, s) for s in examples],
        jobs=sorted({s.key for s in seats}),
        people=people,
    )


BANDS = ("single", "gap", "flex", "capacity", "review", "covered")


def rank_package(row):
    return (
        BANDS.index(row["band"]),
        cost_order(row["target_cost"]),
        -row["critical"],
        -row["tight"],
        row["minimum_qualified"],
        -row["new_coverage"],
        -row["potential"],
        row["team"],
        row["shift_number"],
        row["role"],
        row["requirements"],
    )


@lru_cache(maxsize=2)
def analyze(replay, scene, window):
    """Build once against ALL crew, before any organization is selected."""
    ctx = context(replay, scene)
    row = replay.row(scene)
    slots, locks = roster(replay, scene, ctx.case, WINDOWS[window])
    choices = json.loads(replay.artifact(scene, "crew.json"))
    require(
        ctx.plan.finish == row["finishes"] and ctx.plan.penalties == row["prices"],
        "Training projection differs from measured forecast",
    )

    for a in ctx.frozen.assignments:
        public_choice(choices[a.job], a)
    require(
        all(
            choice["training_minutes"] == replay.threshold
            for choice in choices.values()
        ),
        "Inconsistent slack policy",
    )

    def increase(aircraft, minutes):
        return exposure(
            replay.terms[aircraft],
            *row["inputs"]["anchor"][aircraft],
            row["finishes"][aircraft],
            row["prices"][aircraft],
            minutes=minutes,
        )

    costs = slip_costs(
        ctx, {a: terms["lag"] for a, terms in replay.terms.items()}, increase
    )
    groups, support = seats(ctx, slots, locks, choices, costs, WINDOWS[window])
    packages = sorted(
        [package(ctx, key, items) for key, items in groups.items()], key=rank_package
    )
    return (
        packages,
        support,
        dict(
            complete_cost=costs is not None,
            end=stamp(ctx.case.cutoff + WINDOWS[window] * CAL.value),
            # A blocked job cannot be put into a dated training window.
            undated=len(ctx.plan.blocked),
            threshold=replay.threshold,
        ),
    )


def training(replay, scene, *, window="day", level="fgi", unit=""):
    require(isinstance(window, str) and window in WINDOWS, "Unknown training window")
    tree = [organization(team, shift) for team in UNITS for shift in (1, 2, 3)]
    member = scope(tree, dict(level=level, unit=unit))
    packages, support, scope_info = analyze(replay, scene, window)
    rows = [p for p in packages if member(p)]
    fields = (
        "seats",
        "fixed",
        "thin",
        "no_backup",
        "critical",
        "tight",
        "slack_unknown",
        "potential",
        "new_coverage",
        "committed",
        "conditional",
    )
    total = {k: sum(p[k] for p in rows) for k in fields}
    total["people"] = len(
        {t["bemsid"] for r in rows for t in r["people"] if t["options"]}
    )
    total["support"] = sum(
        n
        for (team, shift), n in support.items()
        if team in UNITS and member(organization(team, shift))
    )
    return (
        replay.identity(scene)
        | scope_info
        | dict(
            window=window,
            shifts=WINDOWS[window],
            level=level,
            unit=unit,
            units=reporting_units(tree),
            summary=dict(total),
            unmapped=sum(n for (team, _), n in support.items() if team not in UNITS),
            packages=[deepcopy(p) | dict(rank=i) for i, p in enumerate(rows, 1)],
        )
    )


def highlights(
    replay, scene, *, window="day", level="fgi", unit="", bemsid="", offset=0
):
    """A bounded, source-linked read for chat and MCP. No full staff dump."""
    require(type(offset) is int and offset >= 0, "Use a nonnegative package offset")
    require(isinstance(bemsid, str) and len(bemsid) <= 64, "Invalid training BEMSID")
    result = training(replay, scene, window=window, level=level, unit=unit)
    packages = result.pop("packages")
    useful = []
    for row in packages:
        paths = row.pop("people")
        row.pop("jobs")
        if bemsid:
            paths = [p for p in paths if p["bemsid"] == bemsid]
            if not paths:
                continue
        row["examples"] = row["examples"][:2]
        row["paths"] = [
            {k: v for k, v in person.items() if k != "coverage"} for person in paths[:3]
        ]
        useful.append(row)
    return result | dict(
        packages=useful[offset : offset + 5],
        total_packages=len(useful),
        bemsid=bemsid,
        offset=offset,
        next_offset=offset + 5 if len(useful) > offset + 5 else None,
        guidance="Review only. Up to three paths per package. Each option is independent. The summary covers the whole selected organization.",
    )


def explain_training(replay, scene):
    d = highlights(replay, scene)
    totals = d["summary"]
    text = (
        f"Next three shifts across FGI. {totals['no_backup']} seats have no qualified backup at the planned time. "
        f"{totals['new_coverage']} could gain an option after one additional certification. "
    )
    jobs = []
    if d["packages"]:
        p = d["packages"][0]
        if p["paths"]:
            first = p["paths"][0]
            course = " or ".join(first["learn"])
            text += (
                f"Review {course} for {p['team']} on shift {p['shift_number']}. "
                f"There are {p['flexible']} possible trainees with same-time options in that package. "
            )
            jobs = [first["example"]["job"]]
            if p["target_cost"] is not None:
                text += f"The largest isolated eight-hour slip adds {p['target_cost']:,} synthetic fleet units. "
        else:
            text += "No additional one-certificate path was found. "
    if not d["complete_cost"]:
        text += "Fleet cost is incomplete, so price ranking is off. "
    return (
        text
        + "Review training separately. No qualification or assignment has changed.",
        jobs,
    )
