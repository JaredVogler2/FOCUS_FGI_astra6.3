"""One end-to-end replay. All durations share the earlier pull/cutoff origin."""

from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from math import isfinite
from time import perf_counter
from zoneinfo import ZoneInfo

from benchmark import capture_reference, changes, lead, restore, serialize
from fleet_board import render
from fleet_bound import lower_bound
from fleet_cost import known_subtotal
from fleet_crew import CrewPolicy, metrics, prefer
from fleet_intake import read, require
from fleet_search import SearchPolicy, optimize
from fleet_slack import Margin, verify_margin
from fleet_source import CAL, ZONE
from refresh import Store
from model import Booking
from shift_calendar import credit
from shift_cycle import compare as close, restore as thaw
from verify import verify, verify_board
from workload import digest, encode


@dataclass(frozen=True)
class Budget:
    limit_s: float = 900
    verify_s: float = 120
    publication_s: float = 45

    def __post_init__(self):
        if (
            not all(
                isfinite(x) and x > 0
                for x in (self.limit_s, self.verify_s, self.publication_s)
            )
            or self.verify_s + self.publication_s >= self.limit_s
            or self.limit_s > 900
        ):
            raise ValueError("Invalid readiness budget")

    def search_until(self, start):
        return start + self.limit_s - self.verify_s - self.publication_s


CYCLE_BUDGET = Budget()
POLICY = SearchPolicy()
CREW = CrewPolicy(training_minutes=150, roles=frozenset({"work", "specialist"}))


def origin(pulled, cut):
    if not all(isfinite(x) for x in (pulled, cut)):
        raise ValueError("Invalid timing origin")
    return min(pulled, cut)


@dataclass(frozen=True)
class Previous:
    frozen: object
    projected: tuple
    inspections: tuple


def commitments(c, p):
    """Return current SOIs, appointments and next-window forecasts separately."""
    start = c.cutoff
    end = start + CAL.value
    next_end = end + CAL.value
    current = tuple(lead(c, p))
    duties, following, visits = [], [], []
    for b in p.work:
        if b.start >= next_end:
            continue
        if c.is_operation(b.key):
            if b.start >= end:
                following.append(b)
        elif b.key not in c.inspections.estimates:
            (duties if b.start < end else visits).append(b)
    return current, tuple(duties), tuple(following), tuple(visits)


def transition(previous, frozen, work, duties):
    if previous is None:
        return dict(churn=None, inspection_churn=None, closure=None)
    result = close(previous.frozen, frozen.source)
    return dict(
        churn=changes(previous.projected, work),
        inspection_churn=changes(previous.inspections, duties),
        closure={
            k: result[k]
            for k in (
                "plan_id",
                "planned",
                "earned",
                "still_open",
                "unresolved",
                "score",
            )
        },
    )


def verify_development(c, p):
    """Materialize every claimed development opening, including unchanged assignments."""
    checked = 0
    for k, row in p.crew_choices.items():
        if not any(
            x["mode"] == "development" and x["satisfied"] is not None
            for x in row["seats"]
        ):
            continue
        raw = row["witness"]
        require(
            raw and row["slack_minutes"] >= row["training_minutes"] > 0,
            "unproved development margin",
        )
        booking = Booking(raw["key"], raw["start"], tuple(raw["crew"]))
        verify_margin(c, p, k, Margin(row["slack_minutes"], booking))
        checked += 1
    return checked


def paired_observations(c, p):
    """A required observation in this benchmark must actually be staffed."""
    placed = {b.key: b for b in p.work} if c.required_pairs else {}
    rows = {}
    for parent, observer in c.required_pairs:
        require(parent in placed and observer in placed, "missing required observation")
        left, right = placed[parent], placed[observer]
        (mode,) = [e.kind for e in c.jobs[observer].parents if e.parent == parent]
        end = left.start + c.jobs[parent].minutes
        require(
            left.start == right.start
            if mode == "SAME"
            else mode == "OVERLAP" and left.start <= right.start < end,
            "invalid observation timing",
        )
        (staff,) = right.crew
        rows[observer] = dict(
            parent=parent,
            mode=mode,
            observed_at=left.start,
            until=end,
            witnessed_at=right.start,
            observer=staff,
        )
    return rows


def forecast_summary(c, p):
    placed = [b for b in p.work if c.is_operation(b.key)]
    blocked = Counter(why for k, why in p.blocked.items() if c.is_operation(k))
    slots = {}
    for s in c.slots:
        when = datetime.fromtimestamp(
            (c.cutoff + s.shift * CAL.value) * 60, ZoneInfo(c.zone)
        )
        slots[s.start] = credit(when, c.zone)["credit_date"]
    per_day = Counter(slots[b.start] for b in placed)
    return dict(
        placed=len(placed),
        blocked=dict(blocked),
        conditional_blocked=sum(not c.is_operation(k) for k in p.blocked),
        known_finished=sorted(k for k, v in p.finish.items() if v is not None),
        known_priced=sorted(k for k, v in p.penalties.items() if v is not None),
        penalty=p.total,
        subtotal=known_subtotal(p),
        prices=p.penalties,
        finishes=p.finish,
        days=len(per_day),
        peak_credited_day=max(per_day.values(), default=0),
        schedule=digest(encode(sorted((b.key, b.start) for b in p.work))),
        blocked_keys=digest(encode(sorted(p.blocked))),
    )


def check_display(probe, path, device, expected):
    if not expected or probe is None or probe(path, device) != expected:
        raise ValueError(f"Incomplete {device} display")


def stage(out, name, data):
    pending = out / (name + ".pending")
    with pending.open("xb") as f:
        f.write(data)
    require(pending.read_bytes() == data, "staging mismatch")
    return pending


def publish(c, plan, sample, out, probe, elapsed):
    """Verify the actual frozen file and all cells on both clients before promotion."""
    data = serialize(plan)
    detached = restore(data)
    verify(c, detached)
    frozen = capture_reference(
        c,
        detached,
        CAL.value,
        sample.report["normalized"],
        sample.report["assumptions"],
    )
    dispatch = stage(out, "dispatch.json", encode(frozen.payload()))
    require(thaw(dispatch.read_bytes()) == frozen, "frozen document changed")
    evidence = stage(out, "crew.json", encode(plan.crew_choices))
    html = render(c, plan, frozen)
    page = stage(out, "lead.html", html)
    cells = verify_board(c, detached, page.read_bytes(), three_shift=True)
    require(
        len(cells) == len(frozen.assignments) + len(frozen.appointments)
        and frozen.id.encode() in html,
        "frozen dispatch census",
    )
    staged = elapsed()
    check_display(probe, page, "desktop", cells)
    desktop = elapsed()
    check_display(probe, page, "phone", cells)
    require(
        page.read_bytes() == html and thaw(dispatch.read_bytes()) == frozen,
        "board changed during delivery",
    )
    dispatch.replace(out / "dispatch.json")
    evidence.replace(out / "crew.json")
    page.replace(out / "lead.html")
    ready = elapsed()
    pending = stage(out, "forecast.json", data)
    verify(c, restore(pending.read_bytes()))
    pending.replace(out / "forecast.json")
    forecast = elapsed()
    result = dict(
        plan_id=frozen.id,
        board=digest(html),
        forecast=digest(data),
        crew_id=digest(encode(plan.crew_choices)),
        cells=digest(encode(cells)),
        display_rows=len(cells),
        staged_s=round(staged, 5),
        desktop_s=round(desktop, 5),
        board_s=round(ready, 5),
        forecast_s=round(forecast, 5),
    )
    return frozen, ready, result


def run_cycle(
    root,
    out,
    store,
    scene,
    method,
    mode,
    checksum,
    previous,
    probe,
    *,
    cutoff_clock=None,
    budget=CYCLE_BUDGET,
    policy=POLICY,
    crew=CREW,
):
    pull = perf_counter()
    start = origin(pull, pull if cutoff_clock is None else cutoff_clock)

    def elapsed():
        return perf_counter() - start

    ordinary = scene not in ("initial", "recovery")
    sample = read(root, store, scene, checksum, mode)
    c = sample.case
    fallback_verified = None
    if sample.report["fallback"]:
        # Charge both the failed read and a fresh independent reconstruction.
        control = read(root, Store(CAL, zone=ZONE), scene, checksum, "full")
        require(
            control.case == c
            and control.report["normalized"] == sample.report["normalized"],
            "fallback differs from full rebuild",
        )
        fallback_verified = control.report["normalized"]
        del control
    fetched = elapsed()
    solution = optimize(
        c,
        method,
        policy=policy,
        deadline=budget.search_until(start) if ordinary else None,
    )
    economic = elapsed()
    selected = solution.plan
    plan = prefer(c, selected, sample.evidence, crew)
    crew_ready = elapsed()
    witnesses = verify_development(c, plan)
    observations = paired_observations(c, plan)
    verified = elapsed()
    out.mkdir(parents=True, exist_ok=False)
    frozen, ready, report = publish(c, plan, sample, out, probe, elapsed)
    # Pure diagnostics after both readiness milestones. Neither is a dispatch dependency.
    work, duties, following, visits = commitments(c, plan)
    delta = transition(previous, frozen, work, duties)
    bound = lower_bound(c, plan)
    when = datetime.fromtimestamp(c.cutoff * 60, ZoneInfo(c.zone))
    report.update(
        scene=scene,
        method=method,
        ordinary=ordinary,
        inputs=sample.report,
        fallback_verified=fallback_verified,
        cutoff=when.isoformat(timespec="minutes"),
        credit=credit(when, c.zone),
        pre_pull_s=round(pull - start, 6),
        pull_s=round(fetched, 5),
        incumbent_s=round(fetched + solution.first_incumbent_s, 5),
        solve_s=round(economic, 5),
        crew_s=round(crew_ready, 5),
        witness_s=round(verified, 5),
        within_900s=ready <= budget.limit_s if ordinary else None,
        verified=True,
        selected=solution.selected,
        status=solution.status,
        label=solution.label,
        bound=asdict(bound),
        trials=[asdict(t) for t in solution.trials],
        training_witnesses=witnesses,
        observations=observations,
        crew=metrics(plan),
        next_shift=len(work),
        appointments=len(duties),
        protected=sum(b in c.locks for b in work),
        projection=len(following),
        projected_duties=len(visits),
        preferences_preserved=(
            selected.finish == plan.finish
            and selected.penalties == plan.penalties
            and [(b.key, b.start) for b in selected.work]
            == [(b.key, b.start) for b in plan.work]
        ),
        **delta,
        **forecast_summary(c, plan),
    )
    return report, Previous(frozen, following, visits), plan, work
