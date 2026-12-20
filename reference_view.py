"""Read-only bridge to the matched reference run, separate from demo work."""

import json
from pathlib import Path
from threading import Lock

from audit_report import audit
from benchmark import lead, restore
from operations import stamp
from refresh import Store
from verify import verify, verify_board
from workload import SCENES, digest, protected


class ReferenceView:
    def __init__(self, home=None):
        self.home = Path(home) if home else None
        path = (
            self.home / "report.json"
            if home
            else Path(__file__).parent / "evidence/reference.json"
        )
        self.report = json.loads(path.read_bytes())
        audit(self.report, self.home)
        self.lock = Lock()
        self.scene = None

    def _load(self, scene, receipt):
        # Sizes, names and scene order are fixed by the published benchmark.
        pins = [
            b
            for i in range(SCENES.index(scene), len(SCENES))
            for b in protected(50000, i)
        ]
        source = self.home / "source"
        if digest((source / scene).read_bytes()) != receipt["source"]:
            raise ValueError("Source changed")
        c, _, _ = Store().pull(source, scene, "full", pins)
        root = self.home / scene / "full"
        forecast = (root / "forecast.json").read_bytes()
        board = (root / "lead.html").read_bytes()
        if digest(forecast) != receipt["forecast"] or digest(board) != receipt["board"]:
            raise ValueError("Plan changed")
        plan = restore(forecast)
        verify(c, plan)
        verify_board(c, plan, board)
        shift = set(lead(c, plan))
        rows = []
        for b in plan.work:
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
            j = c.jobs[k]
            rows.append((k, j.aircraft, "Blocked", None, (), j.rework, False, why))
        if (len(rows), len(shift), plan.total, len(plan.work)) != (
            receipt["open"],
            receipt["next_shift"],
            receipt["penalty"],
            receipt["planned"],
        ):
            raise ValueError("Plan and receipt disagree")
        self.rows = rows
        self.cutoff = stamp(c.cutoff)
        self.scene = scene

    def page(self, q):
        scene = q.get("scene", "initial")
        if scene not in SCENES:
            raise ValueError("Unknown scenario")
        receipts = [r for r in self.report["rows"] if r["scene"] == scene]
        receipt = next(r for r in receipts if r["mode"] == "full")
        response = dict(
            scenes=SCENES,
            receipt=receipt,
            attached=bool(self.home),
            timing={r["mode"]: [r["board_s"], r["forecast_s"]] for r in receipts},
        )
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
            rows, cutoff = self.rows, self.cutoff
        records = [
            r
            for r in rows
            if (not state or state == r[2])
            and (not query or query in r[0] or any(query in name for name in r[4]))
        ]
        items = [
            dict(
                job=k,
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
        return {**response, "cutoff": cutoff, "count": len(records), "items": items}
