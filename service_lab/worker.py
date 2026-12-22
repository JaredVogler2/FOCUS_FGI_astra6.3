"""Offline publication worker. No HTTP route can call this module.

The producer here is the already solved synthetic schedule. Reconstruct
the original hard inputs, assignments, projection, forecast and board before
an atomic handoff. Neither an API read nor a failed promotion can trigger a solve.
"""

import argparse
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter

from benchmark import restore, capture_reference
from decision_data import read as study
from fleet_intake import require
from fleet_release import FILES, check_artifact, checked_dispatch
from fleet_source import CAL, SCENES, ZONE
from forward_delivery import evidence
from forward_projection import check
from forward_release import replay
from forward_source import read, capture
from refresh import Store
from verify import verify_board
from workload import digest, encode

from .ledger import Ledger, Error, ensure
from .manifest import checkpoints, manifest, last_verified


def verify(model, scene, source, marks):
    """Check the same archive bytes bound to the historical display timings."""
    expected = manifest(model, scene, marks)
    entry = model.row(scene)
    files = {name: model.artifact(scene, name) for name in FILES}
    for name, body in files.items():
        check_artifact(entry, name, body)
    sample = read(source, Store(CAL, zone=ZONE), scene, model.source, "full")
    raw = sample.report
    c = sample.view.physical
    require(
        all(
            raw[k] == entry["inputs"][k]
            for k in (
                "normalized",
                "physical_normalized",
                "assumptions",
                "anchor",
                "open",
            )
        ),
        "Reconstructed source changed",
    )
    plan = restore(files["forecast.json"])
    result = check(sample.view, plan)
    require(
        result.complete
        and plan.finish == entry["finishes"]
        and plan.penalties == entry["prices"]
        and result.conditional == model.pending[scene]
        and evidence(result) == entry["availability"],
        "Forecast or availability mismatch",
    )
    frozen = checked_dispatch(files["dispatch.json"])
    require(
        frozen
        == capture_reference(
            c, result.firm, CAL.value, raw["normalized"], raw["assumptions"]
        ),
        "Wrong dispatch reference",
    )
    cells = verify_board(c, result.firm, files["lead.html"], three_shift=True)
    require(
        len(cells) == expected["rows"]
        and digest(encode(cells)) == expected["cell_digest"]
        and frozen.id.encode() in files["lead.html"],
        "Changed lead board",
    )
    return expected


def fixture(model, scene, marks):
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / "source"
        require(
            capture(source, model.size, model.suite) == model.source,
            "Incorrect source package",
        )
        return verify(model, scene, source, marks)


def promote(store, model, scene, marks, expected, now):
    """Use a generation comparison after the slow work and enforce the cutoff again."""
    ensure(type(expected) is int and expected >= 0)
    started = perf_counter()
    try:
        candidate = fixture(model, scene, marks)
        elapsed = perf_counter() - started
        with store.session(write=True) as db:
            at = now()
            ensure(
                type(at) is int and candidate["cut"] <= at < candidate["until"],
                409,
                "not_current_shift",
            )
            prior = store.current(db)
            if prior:
                old = store.load(prior)
                ensure(
                    candidate["cut"] >= old["cut"] and at >= prior["at"],
                    409,
                    "publication_would_reverse_time",
                )
                if old["cut"] == candidate["cut"]:
                    ensure(
                        store.epoch(db) == expected and old == candidate,
                        409,
                        "frozen_shift",
                    )
                if prior["kind"] == "publish" and old["cut"] == candidate["cut"]:
                    store.audit(
                        db,
                        at,
                        "synthetic-worker",
                        "publisher",
                        "worker",
                        "recheck",
                        200,
                        expected,
                    )
                    return dict(
                        epoch=expected, reused=True, verification_s=round(elapsed, 4)
                    )
            epoch = store.append_publication(db, "publish", candidate, expected, at)
        return dict(epoch=epoch, reused=False, verification_s=round(elapsed, 4))
    except (Error, ValueError, KeyError, OSError, sqlite3.Error) as exc:
        # One failed candidate cannot partially advance any of the pointers.
        with store.session(write=True) as db:
            store.audit(
                db,
                now(),
                "synthetic-worker",
                "publisher",
                "worker",
                "reject",
                exc.status if isinstance(exc, Error) else 409,
                store.epoch(db),
            )
        raise


def withdraw(store, model, expected, now):
    """Withdraw the current publication. Retain a checked prior reference for review.

    A previous shift is never a usable substitute dispatch. The history remains
    append-only, and a subsequent recovery must pass the same worker again.
    """
    with store.session(write=True) as db:
        head = store.current(db)
        ensure(
            head and head["epoch"] == expected and head["kind"] == "publish",
            409,
            "publication_changed",
        )
        source = store.load(head)
        previous = last_verified(db, model, head)
        at = now()
        ensure(type(at) is int and at >= head["at"], 409, "clock_reversed")
        epoch = store.append_publication(db, "withdraw", source, expected, at)
        return dict(
            epoch=epoch,
            previous=previous,
            dispatch=False,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--scene", choices=SCENES, required=True)
    parser.add_argument("--expected", type=int, required=True)
    parser.add_argument("--withdraw", action="store_true")
    parser.add_argument("--initialize", action="store_true")
    args = parser.parse_args()
    store = Ledger(args.database)
    if args.initialize:
        store.initialize()
    model = replay()
    marks = checkpoints(model, args.scene)
    document = manifest(model, args.scene, marks)
    start = perf_counter()

    def now():
        # Rehearsal clock, anchored to the synthetic shift, not the host date.
        return document["cut"] + int((perf_counter() - start) // 60)

    if args.withdraw:
        print(withdraw(store, model, args.expected, now))
    else:
        print(promote(store, model, args.scene, marks, args.expected, now))
        # Optional enrichment can be unavailable without blocking the checked board.
        print("Independent study trials", len(study(model, args.scene)["trials"]))


if __name__ == "__main__":
    main()
