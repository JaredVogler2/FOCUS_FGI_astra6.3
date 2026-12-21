"""Read-only forecast, physical dispatch and visible ECD history for the same plan."""

from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmark import capture_reference, restore as forecast
from etrac import materialize, minute, stamp
from fleet_intake import require
from fleet_release import ARCHIVE, Replay, serve
from fleet_source import CAL, SCENES, SUITES, ZONE, supplements
from forward_archive import load_index
from forward_decision import ROOT, summary
from forward_delivery import evidence
from forward_projection import check
from forward_impact import affected, page_number, upstream
from forward_risk import supplier_risk
from forward_source import INDEX, capture, read, supplement
from forward_supply import cap
from refresh import Store
from workload import digest, encode


def basis(p):
    if p["actual_arrival"]:
        return "Actual arrival"
    if not p["restricted"]:
        return "Impact removed"
    if p["capped"]:
        return "3-week cap"
    if p["overdue"]:
        return "Overdue ECD"
    return "Part ECD" if p["used"] is not None else "No estimate"


class ForwardReplay(Replay):
    """Load only a matched six-method selection with all 42 heldout paths."""

    forecast_statuses = Replay.forecast_statuses + ("Conditional",)

    def __init__(self, home=ROOT):
        verdict, doc = summary(home)
        method = verdict["selected"]
        self._open(home, doc, method, verdict["table"][method]["max_board_s"])

    def _open(self, home, doc, method, max_time):
        self.home = home / ARCHIVE
        import run_times

        self.run_info = run_times.describe(doc)
        self.size = doc["size"]
        self.suite = doc["suite"]
        self.source = doc["source"]
        self.selected = method
        self.rows = {(r["scene"], r["method"]): r for r in doc["rows"]}
        self.threshold = doc["preference"]["training_minutes"]
        self.comparison = {"max_board_s": max_time}
        self.pending = load_index(home, doc)
        self.limits = {}
        # The online bound is always available. An optional independent
        # certificate must match the exact measured data before it can tighten it.
        prices = home / "prices-heldout.json"
        if prices.exists():
            from forward_quality import claims, load

            self.limits = claims(doc, self.selected, load(prices))
        facts = supplements(SUITES[self.suite])
        extra = supplement(facts["material"])
        require(
            {digest(encode(facts))} == {r["inputs"]["assumptions"] for r in doc["rows"]}
            and digest(encode(extra)) == self.source["forward"],
            "Wrong forward release inputs",
        )
        self.terms = facts["terms"]
        self.material = [
            r
            | dict(
                status="received"
                if r.get("actual_arrival")
                else r.get("status", "open")
            )
            for r in extra["material"]
        ]

    def identity(self, scene):
        return super().identity(scene) | dict(
            scenario="synthetic-arrival-outlook",
            availability_revision=self.row(scene)["availability_id"],
        )

    def materials(self, at, *, history=False):
        rows = materialize(self.material, INDEX, at, zone=ZONE, history=history)
        arrivals = {
            (p["etrac_id"], p["recorded_at"], p["effective_at"]): p.get(
                "actual_arrival"
            )
            for p in self.material
            if minute(p["recorded_at"]) <= at and minute(p["effective_at"]) <= at
        }
        for r in rows:
            r["actual_arrival"] = arrivals[
                (r["id"], r["recorded_at"], r["effective_at"])
            ]
            r["aircraft"] = r["job"][:3]
        return rows

    def parts(self, scene, *, impact="", offset=0, level=None, unit=""):
        from fleet_follow import context
        from fleet_organization import select

        offset = page_number(offset)
        require(
            isinstance(impact, str) and (impact or not offset),
            "Provide an impact for paging",
        )
        row = self.row(scene)
        info = deepcopy(row["availability"])
        cutoff = minute(row["cutoff"])
        visible = {p["id"]: p for p in self.materials(cutoff, history=True)}
        require(
            set(visible) == {p["impact"] for p in info["parts"]}, "Missing part record"
        )
        for p in info["parts"]:
            item = visible[p["impact"]]
            require(
                (
                    item["soi"],
                    item["part_number"],
                    item["line_number"],
                    item["ecd"],
                    item["actual_arrival"],
                    item["active"],
                )
                == (
                    p["soi"],
                    p["part"],
                    p["line"],
                    p["ecd"],
                    p["actual_arrival"],
                    p["restricted"],
                ),
                "Part record differs from forecast",
            )
            history = []
            for cut in SCENES[: SCENES.index(scene) + 1]:
                previous = self.row(cut)
                for e in previous["availability"]["parts"]:
                    if e["impact"] == p["impact"]:
                        history.append(
                            dict(
                                scene=cut,
                                cutoff=previous["cutoff"],
                                ecd=e["ecd"],
                                used_at=e["used_at"],
                                actual_arrival=e["actual_arrival"],
                                capped=e["capped"],
                                basis=basis(e),
                                scheduled=e["scheduled"],
                            )
                        )
            p.update(
                basis=basis(p),
                risk=supplier_risk(p, row, self.terms[p["aircraft"]]),
                name=item["name"],
                need=item["need"],
                history=history,
                source_history=item["history"],
            )
        info.update(
            cap_days=21,
            cap_at=stamp(cap(cutoff, ZONE)),
            zone=ZONE,
            policy=row["inputs"]["arrival_policy"].copy(),
        )
        selected, scope = select(self, scene, level, unit)
        effect = None
        if impact:
            require(
                any(p["impact"] == impact for p in info["parts"]),
                "Unknown part impact at this cutoff",
            )
            effect = affected(
                context(self, scene), info, impact, offset, selected=selected
            )
        return self.identity(scene) | dict(
            availability=info, effect=effect, scope=scope
        )

    def summary(self, scene):
        data = super().summary(scene)
        info = self.parts(scene)["availability"]
        for plane in data["aircraft"]:
            plane["conditional_sois"] = info["conditional_by_aircraft"].get(
                plane["aircraft"], 0
            )
        limits = self.limits.get(scene)
        if limits:
            require(
                limits["lower"] >= data["covered_bound"],
                "Inconsistent independent bound",
            )
            data.update(
                covered_bound=limits["lower"],
                bound=limits["lower"] if limits["full"] else None,
            )
        data.update(
            availability=info,
            placed=self.row(scene)["placed"],
            quality=deepcopy(limits),
        )
        return data

    @lru_cache(maxsize=2)
    def _items(self, scene):
        pending = self.pending[scene]
        records = super()._items(scene)
        for row in records:
            row["conditional"] = row["job"] in pending
            require(
                not row["conditional"] or row["status"] == "Forecast",
                "Conditional work on dispatch",
            )
        require(
            sum(r["conditional"] for r in records)
            == self.row(scene)["availability"]["conditional_sois"],
            "Incomplete conditional work list",
        )
        return records

    def reconstruct(self, scene, frozen):
        from fleet_follow import index

        row = self.row(scene)
        with TemporaryDirectory() as tmp:
            root = Path(tmp) / "source"
            require(
                capture(root, self.size, self.suite) == self.source,
                "Synthetic outlook changed",
            )
            sample = read(root, Store(CAL, zone=ZONE), scene, self.source, "full")
        facts = sample.report
        require(
            facts["normalized"] == row["inputs"]["normalized"]
            and facts["assumptions"] == row["inputs"]["assumptions"],
            "Wrong cutoff context",
        )
        plan = forecast(self.artifact(scene, "forecast.json"))
        checked = check(sample.view, plan)
        case = sample.view.physical
        require(
            checked.complete
            and checked.conditional == self.pending[scene]
            and evidence(checked) == row["availability"]
            and capture_reference(
                case, checked.firm, CAL.value, facts["normalized"], facts["assumptions"]
            )
            == frozen,
            "Forecast and accepted commitments differ from measured data",
        )
        return index(
            case,
            plan,
            frozen,
            self.materials(case.cutoff),
            conditional=checked.conditional,
        )

    def conditions(self, scene, ctx, key):
        """Trace upstream assumptions without inferring clearance or completion."""
        return upstream(ctx, key, self.parts(scene)["availability"])

    def live(self, scene, at):
        """Display newly observed material facts without rescheduling the SOI."""
        planned = {p["impact"]: p for p in self.row(scene)["availability"]["parts"]}
        return [
            dict(
                impact=x["id"],
                soi=x["soi"],
                part=x["part_number"],
                line=x["line_number"],
                ecd=x["ecd"],
                actual_arrival=x["actual_arrival"],
                active=x["active"],
                recorded_at=x["recorded_at"],
                changed=x["id"] not in planned
                or planned[x["id"]]["recorded_at"] != x["recorded_at"],
                planned_at=planned.get(x["id"], {}).get("used_at"),
            )
            for x in self.materials(at)
        ]


class InterfaceFixture(ForwardReplay):
    """This branch is only an interface fixture, never a release fallback."""

    def __init__(self):
        from forward_archive import load

        home = ROOT.parent / "interface" / "forward"
        require(
            digest((home / "heldout.json").read_bytes())
            == "46b0517a6f0ce18d8f2b0771f0725f514edfca66a2afa6b67c1cc57d9dbb3368",
            "Wrong UI fixture",
        )
        doc = load(home)
        rows = [r for r in doc["rows"] if r["method"] == "restart"]
        require(
            doc["size"] == 9000 and len(doc["rows"]) == 42 and len(rows) == 7,
            "Expected seven 9000-job rehearsal shifts",
        )
        high = max(r["board_s"] for r in rows if r["ordinary"])
        self._open(home, doc, "restart", high)


@lru_cache(maxsize=1)
def replay():
    return InterfaceFixture()


def get(name, params):
    model = replay()
    if name == "outlook/parts":
        require(
            not (params.keys() - {"scene", "impact", "offset", "level", "unit"}),
            "Unsupported material option",
        )
        return model.parts(
            params.get("scene", "busy"),
            impact=params.get("impact", ""),
            offset=params.get("offset", 0),
            level=params.get("level"),
            unit=params.get("unit", ""),
        )
    return serve(model, "outlook", name, params, "busy")
