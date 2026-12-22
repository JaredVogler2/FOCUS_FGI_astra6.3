"""Bind a service publication to one immutable, synthetic ECD opening."""

from decision_data import DIGESTS, STUDY
from etrac import minute
from fleet_source import CAL
from run_times import timing
from workload import digest, encode
from .ledger import ensure, Ledger

CONTRACT = "fgi-service-v1"


def checkpoints(model, scene):
    """Explicitly synthetic complete-through marks at the fixture boundary."""
    r = model.row(scene)
    facts = r["inputs"]
    revisions = {
        "scope_and_constraints": facts["physical_normalized"],
        "roster_and_assumptions": facts["assumptions"],
        "availability": r["availability_id"],
        "penalty_terms": digest(encode([model.terms, facts["anchor"]])),
    }
    return {k: dict(revision=v, through=r["cutoff"]) for k, v in revisions.items()}


def manifest(model, scene, marks):
    r = model.row(scene)
    run = timing(r, model.run_info["limit_s"])
    ensure(marks == checkpoints(model, scene), 409, "inconsistent_source_cut")
    ensure(
        run["passed"] is not False and r["status"] == "VERIFIED",
        409,
        "board_failed_gate",
    )
    identity = model.identity(scene)
    ensure(
        identity["synthetic"] is True
        and identity["scenario"] == "synthetic-arrival-outlook",
        409,
        "wrong_timeline",
    )
    cut = minute(identity["cutoff"])
    return dict(
        contract=CONTRACT,
        identity=identity,
        cut=cut,
        until=cut + CAL.value,
        study=STUDY,
        study_revision=DIGESTS[scene],
        source=marks,
        result_digest=digest(encode(r)),
        board_digest=r["board"],
        cell_digest=r["cells"],
        rows=run["display_rows"],
        fallback=run["fallback"],
        ordinary=run["ordinary"],
        historical_board_s=run["board_s"],
        historical_forecast_s=run["forecast_s"],
    )


def current(model, row, doc, at):
    """No displacement of a new cutoff by a late finishing process."""
    approved = manifest(model, row["scene"], checkpoints(model, row["scene"]))
    ensure(doc == approved, 503, "revision_mismatch")
    if row["kind"] == "withdraw":
        return "withdrawn"
    if at < row["at"] or at < doc["cut"]:
        return "future"
    if at >= doc["until"]:
        return "expired"
    return "current"


def last_verified(db, model, head):
    """Find the last unwithdrawn historical publication. Never use for dispatch."""
    prior = db.execute(
        """SELECT p.* FROM publications p
        WHERE p.kind='publish' AND p.epoch<? AND p.scene!=?
          AND NOT EXISTS (SELECT 1 FROM publications later
                           WHERE later.scene=p.scene AND later.epoch>p.epoch)
        ORDER BY p.epoch DESC LIMIT 1""",
        (head["epoch"], head["scene"]),
    ).fetchone()
    if not prior:
        return None
    previous = Ledger.load(prior)
    ensure(
        previous == manifest(model, prior["scene"], checkpoints(model, prior["scene"])),
        503,
        "previous_manifest_invalid",
    )
    return dict(
        publication=prior["epoch"],
        plan_id=prior["plan"],
        scene=prior["scene"],
        board_digest=previous["board_digest"],
        historical_only=True,
    )
