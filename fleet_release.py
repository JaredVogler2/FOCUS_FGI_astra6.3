"""Reproducible local research selection and read-only, hash-bound replay exports."""

import argparse
from collections import Counter
from datetime import date
from functools import lru_cache
from copy import deepcopy
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED
import json
import zlib
from pathlib import Path

from benchmark import restore as forecast
from etrac import Operation, materialize, minute, stamp
from audit_fleet import audit, METHODS
from fleet_decision import decision
from fleet_evaluation import stages
from fleet_intake import require
from fleet_organization import directory, select as select_org
from fleet_views import RECENT_CUTS, published_choice, read as opening_view
from fleet_source import (
    CAL,
    IMPACT,
    INSPECTED,
    SCENES,
    SUITES,
    ZONE,
    capture,
    supplements,
)
from fgi_scope import Result
from model import PenaltyClock, Rule, goal
from planner import price
from shift_cycle import fingerprint, restore as dispatch
from workload import digest, encode

ROOT = Path(__file__).parent / "evidence"
FILES = ("dispatch.json", "lead.html", "forecast.json", "crew.json", "cycle.json")
ARCHIVE = "fleet-artifacts"
# The measured fixture uses namespaced job keys and repeating inspection SOIs.
# This reversible projection is specific to its synthetic nine checks per line.
CHECKS = {
    f"{a}-{i * 10:04}": (f"CHECK-{i + 1:02}", "00" + a[1:])
    for a in INSPECTED
    for i in range(9)
}


FOCUS = ("critical", "protected", "unknown", "development")


def exposure(terms, first, latest, finish, penalty, *, minutes=CAL.value):
    """Hypothetical cost of one later stop, all other releases held fixed."""
    if penalty is None or finish is None:
        return None
    anchor = PenaltyClock(terms["basis"], terms["day_offset"], terms["minute_of_day"])
    row = Result(
        "synthetic",
        date.fromisoformat(latest),
        (),
        (),
        "in_scope",
        date.fromisoformat(first),
    )
    due = goal(row, ZONE, anchor)
    rule = Rule(
        tuple(terms["curve"]),
        "handoff" if terms["lag"] else "release",
        terms["lag"],
        anchor,
    )
    require(
        due is not None and price(rule, finish - due) == penalty,
        "Cannot reconcile base price",
    )
    require(type(minutes) is int and minutes >= 0, "Delay must be non-negative minutes")
    return price(rule, finish + minutes - due) - penalty


def focused(item, focus):
    """Review filters never override the frozen timing or mechanic assignment."""
    if not focus:
        return True
    p = item["preference"]
    if p is None:
        return False
    if p["protected"]:
        return focus == "protected"
    slack = p["slack_minutes"]
    if slack is None:
        return focus == "unknown"
    if focus == "critical":
        return slack < p["training_minutes"]
    return focus == "development" and p["verified_alternative"] is not None


def operation(job, aircraft):
    soi, line = CHECKS.get(job, (job, "00" + aircraft[1:] if "-CI-" in job else None))
    return dict(job=job, aircraft=aircraft, soi=soi, line_number=line)


def public_choice(choice, assignment):
    """Expose reasons without converting assessment records into personal scores."""
    seats = choice["seats"]
    require(
        tuple(o["bemsid"] for o in seats) == assignment.bemsids
        and tuple(o["after"] for o in seats) == assignment.crew
        and all(
            o["soi"] == assignment.job and o["start"] == assignment.start for o in seats
        ),
        "Assignment preferences disagree with the frozen crew",
    )
    witnessed = any(
        o["mode"] == "development" and o["satisfied"] is not None for o in seats
    )
    return dict(
        protected=assignment.protected,
        slack_minutes=choice["slack_minutes"],
        training_minutes=choice["training_minutes"],
        verified_alternative=stamp(choice["witness"]["start"]) if witnessed else None,
        seats=[
            dict(
                bemsid=o["bemsid"],
                role=o["role"],
                mode=o["mode"],
                reason=o["reason"],
                satisfied=o["satisfied"],
                changed=o["before"] != o["after"],
            )
            for o in seats
        ],
    )


def load_decision(home):
    study = [
        json.loads((home / f"fleet-{suite}.json").read_bytes()) for suite in SUITES
    ]
    verdict = json.loads((home / "fleet-decision.json").read_bytes())
    require(verdict == decision(study), "Unverified fleet decision")
    held = next(x for x in study if x["suite"] == "heldout")
    return verdict, held


class ArtifactError(RuntimeError):
    """A required archive failed integrity checks."""


UNVERIFIED = "The published evidence is missing or inconsistent. Reload after the release is verified."


def verified_read(reader, *args):
    """Treat bad publication files as unavailable, independently of request errors."""
    try:
        return reader(*args)
    except (
        OSError,
        ValueError,
        TypeError,
        LookupError,
        OverflowError,
        ZeroDivisionError,
        BadZipFile,
        EOFError,
        zlib.error,
    ) as exc:
        # Preserve the verification failure for local investigation. Do not
        # disclose paths or return unverified figures to an API consumer.
        raise ArtifactError(UNVERIFIED) from exc


@lru_cache(maxsize=RECENT_CUTS)
def checked_dispatch(data):
    """Reuse only identical, canonical opening bytes. Check the row on every read."""
    frozen = dispatch(data)
    require(data == encode(frozen.payload()), "Noncanonical frozen shift")
    return frozen


def check_artifact(row, key, data):
    if key == "dispatch.json":
        frozen = checked_dispatch(data)
        require(
            frozen.id == row["plan_id"]
            and frozen.materials == fingerprint(row["inputs"]["normalized"])
            and frozen.labor == row["inputs"]["assumptions"]
            and len(frozen.assignments) == row["next_shift"]
            and len(frozen.appointments) == row["appointments"],
            "Wrong frozen shift",
        )
    elif key == "crew.json":
        require(digest(data) == row["crew_id"], "Wrong preference report")
    elif key == "cycle.json":
        require(
            encode({k: v for k, v in row.items() if k != "paired"}) == data,
            "Wrong publication receipt",
        )
    elif key == "lead.html":
        require(digest(data) == row["board"], "Wrong lead board")
    elif key == "forecast.json":
        require(digest(data) == row["forecast"], "Wrong forecast")
    else:
        raise ValueError("Unknown economic artifact")


def extract(root, row, key):
    """Read one expected member into memory and verify it before returning."""
    require(
        key in FILES and row["scene"] in SCENES and row["method"] in METHODS,
        "Invalid archive key",
    )
    with ZipFile(root / (row["scene"] + ".zip")) as bundle:
        names = bundle.namelist()
        require(
            sorted(names) == sorted(f"{m}/{k}" for m in METHODS for k in FILES),
            "Invalid archive contents",
        )
        entry = bundle.getinfo(f"{row['method']}/{key}")
        require(0 < entry.file_size < 8_000_000, "Unexpected replay member size")
        data = bundle.read(entry)
    check_artifact(row, key, data)
    return data


def pack(home, run, target):
    """Preserve all measured methods for independent reconstruction."""
    report = json.loads((home / "fleet-heldout.json").read_bytes())
    audit(report)
    pack_report(report, run, target)


def pack_report(report, run, target):
    """Archive only the heldout replay already verified by its study-specific audit."""
    require(
        report == json.loads((run / "report.json").read_bytes()),
        "Unmatched held-out run",
    )
    target.mkdir(parents=True, exist_ok=False)
    for scene in SCENES:
        group = [r for r in report["rows"] if r["scene"] == scene]
        with ZipFile(target / (scene + ".zip"), "x") as bundle:
            for row in group:
                for key in FILES:
                    data = (run / scene / row["method"] / key).read_bytes()
                    check_artifact(row, key, data)
                    entry = ZipInfo(f"{row['method']}/{key}")
                    entry.create_system = 3
                    bundle.writestr(
                        entry, data, compress_type=ZIP_DEFLATED, compresslevel=6
                    )
        for row in group:
            for key in FILES:
                require(
                    extract(target, row, key)
                    == (run / scene / row["method"] / key).read_bytes(),
                    "Failed archive round trip",
                )


def verify_archive(home=ROOT, *, witnesses=True):
    """Recreate only exogenous facts, then audit actual saved bookings and displays."""
    report = json.loads((home / "fleet-heldout.json").read_bytes())
    audit(report)
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        require(
            capture(directory / "source", report["size"], "heldout")
            == report["source"],
            "Different synthetic source",
        )
        (directory / "settings.json").write_bytes(
            encode({k: v for k, v in report.items() if k != "rows"})
        )
        for row in report["rows"]:
            out = directory / row["scene"] / row["method"]
            out.mkdir(parents=True)
            for key in FILES:
                (out / key).write_bytes(extract(home / ARCHIVE, row, key))
        return audit(report, directory, witnesses=witnesses)


class Replay:
    """Seven immutable cutoffs. Every response identifies its own planning evidence."""

    def __init__(self, home=ROOT):
        checked = published_choice(home, forward=False) if home == ROOT else None
        if checked is not None:
            verdict, doc = checked
        elif home == ROOT:
            # A fresh selection is always required for different evidence.
            # Keep this instance's mutable objects out of the study cache.
            from fleet_study_view import study

            suites, choice, _ = study()
            verdict, doc = deepcopy(
                (choice, next(x for x in suites if x["suite"] == "heldout"))
            )
        else:
            verdict, doc = load_decision(home)
        self.home = home / ARCHIVE
        import run_times

        self.run_info = run_times.describe(doc)
        self.size = doc["size"]
        self.suite = doc["suite"]
        self.source = doc["source"]
        self.selected = verdict["selected"]
        self.rows = {(r["scene"], r["method"]): r for r in doc["rows"]}
        facts = supplements(SUITES["heldout"])
        require(
            {digest(encode(facts))}
            == {row["inputs"]["assumptions"] for row in doc["rows"]},
            "Different penalty terms or part records",
        )
        self.terms = facts["terms"]
        self.material = facts["material"]
        self.threshold = doc["preference"]["training_minutes"]
        self.comparison = verdict["table"][self.selected]

    forecast_statuses = ("", "Committed", "Forecast", "Blocked")

    def materials(self, at, *, history=False):
        return materialize(
            self.material,
            {IMPACT: Operation("0013", IMPACT)},
            at,
            zone=ZONE,
            history=history,
        )

    def row(self, scene):
        if scene not in SCENES:
            raise ValueError("Choose a measured fleet cutoff")
        return self.rows[scene, self.selected]

    def artifact(self, scene, key):
        row = self.row(scene)
        require(key in FILES, "Unknown economic artifact")
        try:
            return extract(self.home, row, key)
        except (
            OSError,
            KeyError,
            ValueError,
            TypeError,
            EOFError,
            BadZipFile,
            zlib.error,
        ) as exc:
            raise ArtifactError("Invalid archived shift") from exc

    def identity(self, scene):
        r = self.row(scene)
        return dict(
            synthetic=True,
            scene=scene,
            method=self.selected,
            plan_id=r["plan_id"],
            cutoff=r["cutoff"],
            revision=r["inputs"]["normalized"],
            forecast_revision=r["forecast"],
            **r["credit"],
        )

    def frozen(self, scene):
        return (
            self.identity(scene)
            | checked_dispatch(self.artifact(scene, "dispatch.json")).public()
        )

    def summary(self, scene):
        r = self.row(scene)
        x = r["inputs"]
        control = self.rows[scene, "baseline"]
        impacts = self.materials(minute(r["cutoff"]), history=True)
        impact = next((p for p in impacts if p["soi"] == IMPACT), None)
        require(
            (x["part"], x["part_state"])
            == ((impact["status"], impact["ecd_state"]) if impact else (None, None)),
            "Inconsistent receipt state",
        )
        if impact:
            impact["aircraft"] = "A13"
        planes = []
        for a in sorted(x["scope"]):
            first, latest = x["anchor"][a]
            before, after = control["prices"].get(a), r["prices"].get(a)
            t0, t1 = control["finishes"].get(a), r["finishes"].get(a)
            terms = self.terms[a]

            def point(t):
                return stamp(t) if t is not None else None

            planes.append(
                dict(
                    aircraft=a,
                    status=x["scope"][a],
                    scheduled=None if latest == "None" else latest,
                    original=first,
                    before=before,
                    alternatives={
                        method: dict(
                            penalty=self.rows[scene, method]["prices"].get(a),
                            finish=point(self.rows[scene, method]["finishes"].get(a)),
                        )
                        for method in METHODS
                    },
                    penalty=after,
                    delay_480=exposure(terms, first, latest, t1, after),
                    finish=point(t1),
                    prior_finish=point(t0),
                    minutes_changed=t1 - t0 if None not in (t0, t1) else None,
                    change=after - before if None not in (before, after) else None,
                    milestone="handoff" if terms["lag"] else "release",
                    lag=terms["lag"],
                    clock="unconfirmed"
                    if t1 is not None and after is None
                    else terms["basis"],
                    day_offset=terms["day_offset"],
                    clock_minute=terms["minute_of_day"],
                    curve=terms["curve"],
                )
            )
        methods = []
        for method in METHODS:
            entry = self.rows[scene, method]
            methods.append(
                dict(
                    method=method,
                    selected=entry["selected"],
                    penalty=entry["penalty"],
                    subtotal=entry["subtotal"],
                    priced=len(entry["known_priced"]),
                    board_s=entry["board_s"],
                    forecast_s=entry["forecast_s"],
                )
            )
        # Only the zero-offset necessary condition can strengthen the
        # resource bound. The buffered proposal is purely a ranking device.
        ranked = next(
            (
                t["details"]
                for t in r["trials"]
                if t["name"] == "order-0" and t["decision"] == "ranking"
            ),
            None,
        )
        covered_bound = r["bound"]["covered"]
        if ranked:
            require(
                ranked["covered_names"] == r["known_priced"] and ranked["offset"] == 0,
                "Mismatched ordering bound",
            )
            covered_bound = max(covered_bound, ranked["covered_bound"])
        return deepcopy(
            self.identity(scene)
            | dict(
                label=r["label"],
                suite="heldout",
                ordinary=r["ordinary"],
                reporting=directory(self.identity(scene)),
                eligible=len(r["finishes"]),
                finished=len(r["known_finished"]),
                priced=len(r["known_priced"]),
                blocked=r["blocked"],
                open=x["open"],
                baseline=x["baseline"],
                rework=x["rework"],
                conditional=x["forecast_only"],
                penalty=r["penalty"],
                subtotal=r["subtotal"],
                bound=covered_bound if r["penalty"] is not None else None,
                covered_bound=covered_bound,
                training_minutes=self.threshold,
                part=x["part"],
                part_state=x["part_state"],
                impact=impact,
                specialists=x["special"],
                inspectors=x["inspectors"],
                change=r["paired"]["economics"]["total_change"],
                known_change=r["paired"]["economics"]["covered_change"],
                crew=r["crew"],
                churn=r["churn"],
                previous=r["closure"],
                projected=r["projection"],
                paired_dispatch=r["paired"]["dispatch"],
                next_shift=r["next_shift"],
                appointments=r["appointments"],
                protected=r["protected"],
                fallback=x["fallback"],
                board_s=r["board_s"],
                forecast_s=r["forecast_s"],
                max_ordinary_s=self.comparison["max_board_s"],
                stages=stages(r),
                first_incumbent_s=r["incumbent_s"],
                terms_revision=x["assumptions"],
                aircraft=planes,
                comparison=methods,
            )
        )

    @lru_cache(maxsize=2)
    def _items(self, scene):
        p = forecast(self.artifact(scene, "forecast.json"))
        frozen = checked_dispatch(self.artifact(scene, "dispatch.json"))
        choices = json.loads(self.artifact(scene, "crew.json"))
        source = dict(frozen.source.open_work)
        lead = {b.job: b for b in frozen.assignments}
        items = []
        for b in sorted(p.work, key=lambda b: (b.start, b.key)):
            if b.key not in source:
                continue
            fields = operation(b.key, source[b.key])
            assignment = lead.get(b.key)
            if assignment:
                require(
                    all(
                        getattr(assignment, k) == v
                        for k, v in fields.items()
                        if k != "soi"
                    )
                    and (assignment.source_soi or b.key) == fields["soi"]
                    and assignment.crew == b.crew
                    and assignment.start == b.start,
                    "SOI differs from frozen dispatch",
                )
            items.append(
                dict(
                    **fields,
                    crew=list(b.crew),
                    bemsids=list(assignment.bemsids) if assignment else [],
                    start=stamp(b.start),
                    status="Committed" if b.key in lead else "Forecast",
                    preference=public_choice(choices[b.key], assignment)
                    if assignment
                    else None,
                    reason=None,
                )
            )
        for k, why in sorted(p.blocked.items()):
            if k in source:
                items.append(
                    dict(
                        **operation(k, source[k]),
                        bemsids=[],
                        start=None,
                        crew=[],
                        status="Blocked",
                        preference=None,
                        reason=why,
                    )
                )
        for impact in self.materials(frozen.source.at, history=True):
            impact["aircraft"] = impact["job"][:3]
            # Expose the material line only once that impact has been observed.
            # Leave any original frozen line and assignment untouched.
            for item in items:
                if item["job"] == impact["soi"]:
                    require(
                        item["aircraft"] == impact["aircraft"]
                        and item["line_number"] in (None, impact["line_number"]),
                        "ETRAC conflicts with SOI identity",
                    )
                    item["material"] = impact
                    if item["status"] != "Committed":
                        item["line_number"] = impact["line_number"]
        r = self.row(scene)
        require(
            len(items) == r["inputs"]["open"]
            and Counter(x["reason"] for x in items if x["reason"]) == r["blocked"]
            and sum(x["status"] == "Committed" for x in items) == r["next_shift"],
            "Unreconciled real work projection",
        )
        return tuple(items)

    def page(
        self,
        scene,
        *,
        q="",
        aircraft="",
        offset=0,
        status="",
        focus="",
        level=None,
        unit="",
    ):
        row = self.row(scene)
        if isinstance(offset, str) and offset.isascii() and offset.isdecimal():
            offset = int(offset)
        if (
            type(offset) is not int
            or offset < 0
            or not isinstance(q, str)
            or len(q) > 150
        ):
            raise ValueError("Invalid forecast search")
        if (
            focus not in ("", *FOCUS)
            or (focus and status not in ("", "Committed"))
            or status not in self.forecast_statuses
            or aircraft
            and aircraft not in row["finishes"]
        ):
            raise ValueError("Invalid forecast filter")
        view = opening_view(self, scene)
        selected, scope = select_org(self, scene, level, unit, view=view)
        if view is None:
            records = self._items(scene)
        elif focus or status == "Committed":
            # Only committed work has a crew preference. Keep the ordering
            # of the complete forecast when applying team and search filters.
            records = view.committed
        else:
            records = view.items
        needle = q.casefold().strip()
        items = [
            x
            for x in records
            if (selected is None or x["job"] in selected)
            and (not aircraft or x["aircraft"] == aircraft)
            and (
                not status
                or x["status"] == status
                or (status == "Conditional" and x.get("conditional"))
            )
            and focused(x, focus)
            and (
                not needle
                or needle in x["soi"].casefold()
                or needle in x["job"].casefold()
                or needle in (x["line_number"] or "")
                or (
                    "material" in x
                    and any(
                        needle in x["material"][k].casefold()
                        for k in ("part_number", "etrac_id", "line_number")
                    )
                )
                or any(needle in name.casefold() for name in x["bemsids"])
                or needle in x["aircraft"].casefold()
            )
        ]
        page = deepcopy(items[offset : offset + 50])
        if view is not None:
            for item in page:
                item["crew"] = list(item["crew"])
                item["bemsids"] = list(item["bemsids"])
        return self.identity(scene) | dict(
            scope=scope,
            total=len(items),
            offset=offset,
            items=page,
            next_offset=offset + 50 if offset + 50 < len(items) else None,
        )


@lru_cache(maxsize=1)
def replay():
    return verified_read(Replay)


def get(name, params):
    if name == "economics/study":
        from fleet_study_view import results

        if params.keys() - {"cohort", "against"}:
            raise ValueError("Unsupported study option")
        return results(**params)
    return serve(replay(), "economics", name, params, "removal")


def serve(model, namespace, name, params, default):
    """Both experiments are immutable. Never combine artifacts between them."""
    scene = params.get("scene", default)
    options = {k: v for k, v in params.items() if k != "scene"}
    if name == namespace + "/runtime":
        from run_times import history

        require(not options, "Only a through-cutoff is supported")
        return history(model, params.get("scene", SCENES[-1]))
    if name == namespace + "/performance":
        from fleet_results import performance

        return performance(model, scene, **options)
    allowed = {
        namespace + "/forecast": {
            "aircraft",
            "q",
            "offset",
            "status",
            "focus",
            "level",
            "unit",
        },
        namespace + "/training": {"window", "level", "unit"},
        namespace + "/inspections": {"level", "unit"},
        namespace + "/tracker": {"elapsed", "team", "level", "unit"},
        namespace + "/job": {"key"},
    }
    if options.keys() - allowed.get(name, set()):
        raise ValueError("Unsupported economic replay option")
    if name == namespace:
        return model.summary(scene)
    if name == namespace + "/board":
        return model.artifact(scene, "lead.html")
    if name == namespace + "/dispatch":
        return model.frozen(scene)
    if name == namespace + "/forecast":
        return model.page(scene, **options)
    if name in (namespace + "/inspections", namespace + "/visits"):
        from fleet_inspection import lookahead

        return lookahead(model, scene, public=name.endswith("/visits"), **options)
    if name == namespace + "/training":
        from fleet_training import training

        return training(model, scene, **options)
    if name == namespace + "/tracker":
        from fleet_follow import tracker

        return tracker(model, scene, **options)
    if name == namespace + "/job":
        from fleet_follow import job

        key = options.get("key")
        require(isinstance(key, str) and key, "Provide a measured job key")
        view = opening_view(model, scene)
        if view and key in view.links:
            return deepcopy(view.links[key])
        return job(model, scene, key)
    raise KeyError(name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    commands = cli.add_mutually_exclusive_group(required=True)
    commands.add_argument("--pack", type=Path, metavar="HELDOUT_RUN")
    commands.add_argument("--verify", action="store_true")
    cli.add_argument("--evidence", type=Path, default=ROOT)
    args = cli.parse_args()
    if args.verify:
        print(json.dumps(verify_archive(args.evidence), indent=2))
    else:
        pack(args.evidence, args.pack, args.evidence / ARCHIVE)
