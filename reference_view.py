"""Read-only bridge to the matched reference run, separate from demo work."""

import json
from functools import cached_property
from pathlib import Path
from threading import Lock

from audit_report import audit
from benchmark import capture_reference, lead, restore
from experience_benchmark import load_labor
from operations import stamp
from refresh import Store
from shift_cycle import compare
from verify import verify_board
from workload import SCENES, Calendar, digest, protected


def readiness(target):
    """Summarize the selected audited trial. File publication cannot pass display SLA."""
    ordinary = [r for r in target["rows"] if r["ordinary"]]
    rendered = target.get("display_check") == "chromium-desktop-and-phone"
    worst = max(ordinary, key=lambda r: r["board_s"])
    return {
        "limit_s": 900,
        "ordinary_paths": len(ordinary),
        "fallbacks": sum(r["fallback"] for r in ordinary),
        "measured_display": rendered,
        "passed": sum(r["within_900s"] for r in ordinary) if rendered else None,
        "slowest_display_s": worst["board_s"] if rendered else None,
        "slowest_scene": worst["scene"] if rendered else None,
        "slowest_mode": worst["mode"] if rendered else None,
        "slowest_forecast_s": max(r["forecast_s"] for r in ordinary),
    }


class ReferenceView:
    def __init__(self, home=None, inspection_home=None, *, inspection=False):
        self.home = Path(home) if home else None
        self.inspection_home = inspection_home
        self.inspection = inspection
        path = (
            self.home / "report.json"
            if home
            else Path(__file__).parent
            / "evidence"
            / ("inspection-scale.json" if inspection else "reference.json")
        )
        self.report = json.loads(path.read_bytes())
        if inspection:
            from check_inspection_scale import audit as check_ci

            # Rebuild the original census and verify every served cut in _load.
            # An archived summary has no access to the source or board files.
            check_ci(self.report)
        else:
            audit(self.report, self.home)
        self.current = self.report
        if not self.home and not inspection:
            self.current = json.loads(
                path.with_name("render-verified.json").read_bytes()
            )
            audit(self.current)
        self.calendar = Calendar(self.report.get("shift_minutes", 720))
        self.lock = Lock()
        self.scene = None
        self.baselines = {}

    @cached_property
    def inspection_run(self):
        return ReferenceView(self.inspection_home, inspection=True)

    def select(self, sample):
        if sample == "inspections":
            return self.inspection_run
        if sample not in ("control", "current"):
            raise ValueError("Unknown reference sample")
        return self

    def _receipt(self, scene):
        return next(
            r
            for r in self.report["rows"]
            if r["scene"] == scene and r["mode"] == "full"
        )

    def _load(self, scene, receipt, *, include_rows=True):
        # Sizes, names and scene order are fixed by the published benchmark.
        pins = [
            b
            for i in range(SCENES.index(scene), len(SCENES))
            for b in protected(50000, i, self.calendar)
        ]
        source = self.home / "source"
        if digest((source / scene).read_bytes()) != receipt["source"]:
            raise ValueError("Source changed")
        c, _, _ = Store(self.calendar).pull(source, scene, "full", pins)
        if "experience" in receipt:
            c, _ = load_labor(source, c, receipt["experience"]["labor"])
        if self.inspection:
            from check_inspection_scale import attach

            c = attach(source, c, self.report["inspections"])
        root = self.home / scene / "full"
        forecast = (root / "forecast.json").read_bytes()
        board = (root / "lead.html").read_bytes()
        if digest(forecast) != receipt["forecast"] or digest(board) != receipt["board"]:
            raise ValueError("Plan changed")
        plan = restore(forecast)
        captured = capture_reference(
            c,
            plan,
            self.calendar.value,
            receipt["source"],
            self.report["labor"] if self.inspection else None,
        )
        if self.inspection:
            ci = receipt["inspections"]
            if (
                captured.id != ci["plan_id"]
                or captured.inspection_revision != ci["revision"]
                or len(captured.appointments) != ci["appointments"]
            ):
                raise ValueError("Inspection plan changed")
        verify_board(c, plan, board, three_shift=self.calendar is Calendar.THREE_SHIFT)
        shift = set(lead(c, plan))
        if (
            len(captured.source.open_work),
            len(shift),
            plan.total,
            sum(c.is_operation(b.key) for b in plan.work),
        ) != (
            receipt["open"],
            receipt["next_shift"],
            receipt["penalty"],
            receipt["planned"],
        ):
            raise ValueError("Plan and receipt disagree")
        if self.baselines.setdefault(scene, captured) != captured:
            raise ValueError("Reference baseline changed")
        if not include_rows:
            return board
        rows = []
        identity = {}
        if self.inspection:
            for k, state in c.inspections.balances.items():
                link = state.spec.link
                identity[k] = (link.soi, link.line_number, "Close baseline")
                identity.update(
                    (t.key, (t.key, link.line_number, "CI rework")) for t in state.tags
                )
        for b in plan.work:
            if not c.is_operation(b.key):
                continue
            j = c.jobs[b.key]
            rows.append(
                (
                    b.key,
                    j.aircraft,
                    "This shift" if b in shift else "Forecast",
                    b.start,
                    b.crew,
                    j.rework,
                    b in pins,
                    "",
                )
            )
        for k, why in plan.blocked.items():
            if not c.is_operation(k):
                continue
            j = c.jobs[k]
            rows.append((k, j.aircraft, "Blocked", None, (), j.rework, False, why))
        self.identity = identity
        # Appointments occupy crew capacity, but are kept out of job search
        # and the SOI performance denominator.
        self.rows = rows
        self.cutoff = stamp(c.cutoff)
        self.scene = scene

    def board(self, scene):
        """Return the complete, verified static document, independent of page filters."""
        if not self.home or scene not in SCENES:
            raise ValueError("Choose a cut from an attached reference run")
        with self.lock:
            # Reopen the original files and validate the census and every booking.
            # The filtered view could be stale and only contains the requested page.
            return self._load(scene, self._receipt(scene), include_rows=False)

    def closure(self, scene):
        """Reconcile verified artifacts separately from offline readiness measurement."""
        if not self.home or scene not in SCENES[1:]:
            raise ValueError("Choose a reference cut with an attached prior plan")
        previous = SCENES[SCENES.index(scene) - 1]
        with self.lock:
            for name in (previous, scene):
                if name not in self.baselines:
                    self._load(name, self._receipt(name), include_rows=False)
            before, after = self.baselines[previous], self.baselines[scene]
        result = compare(before, after.source)
        if self.calendar is Calendar.THREE_SHIFT:
            info = self._receipt(previous)["shift"]
            result.update(
                credit_date=info["credit_date"], shift_number=info["shift_number"]
            )
        return {
            **result,
            "previous_scene": previous,
            "scene": scene,
            "board": self._receipt(previous)["board"],
            "next_plan_id": after.id,
            "protected_earned": sum(
                r["protected"] and r["state"] == "Completed" for r in result["outcomes"]
            ),
        }

    def page(self, q):
        scene = q.get("scene", "initial")
        if scene not in SCENES:
            raise ValueError("Unknown scenario")
        sample = q.get("sample", "control")
        if self.inspection != (sample == "inspections") or sample not in (
            "current",
            "control",
            "inspections",
        ):
            raise ValueError("Unknown reference sample")
        # Explicitly attached local evidence always takes precedence over the samples.
        target = self.current if sample == "current" else self.report
        receipts = [r for r in target["rows"] if r["scene"] == scene]
        receipt = next(r for r in receipts if r["mode"] == "full")
        response = dict(
            scenes=SCENES,
            receipt=receipt,
            attached=bool(self.home),
            readiness=readiness(target),
            pull_timing={r["mode"]: r["pull_s"] for r in receipts},
            timing={r["mode"]: [r["board_s"], r["forecast_s"]] for r in receipts},
            fallback_paths=[r["mode"] for r in receipts if r["fallback"]],
        )
        if "rendered" in receipt:
            response["display_timing"] = {
                r["mode"]: [r["file_s"], r["desktop_s"], r["board_s"], r["forecast_s"]]
                for r in receipts
            }
        if not self.home:
            return response
        skip = int(q.get("offset", "0"))
        if skip < 0:
            raise ValueError("Negative offset")
        query = q.get("q", "").upper()
        state = q.get("status", "")
        with self.lock:
            if scene != self.scene:
                self._load(scene, receipt)
            rows, cutoff, identity = self.rows, self.cutoff, self.identity
            plan = self.baselines[scene]
        records = [
            r
            for r in rows
            if (not state or state == r[2])
            and (
                not query
                or query in r[0].upper()
                or query in r[1].upper()
                or any(query in name.upper() for name in r[4])
                or any(query in field.upper() for field in identity.get(r[0], ())[:2])
            )
        ]
        items = [
            dict(
                job=k,
                soi=identity[k][0] if k in identity else k,
                line_number=identity[k][1] if k in identity else None,
                activity=identity[k][2]
                if k in identity
                else ("Rework" if rework else "Baseline"),
                aircraft=a,
                status=status,
                start=stamp(t),
                crew=crew,
                rework=rework,
                protected=pin,
                reason=reason,
            )
            for k, a, status, t, crew, rework, pin, reason in records[skip : skip + 25]
        ]
        return {
            **response,
            "plan_id": plan.id,
            "cutoff": cutoff,
            **(
                {"appointments": [a.public() for a in plan.appointments]}
                if self.inspection
                else {}
            ),
            "count": len(records),
            "items": items,
        }
