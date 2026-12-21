"""Rebuild all independent suites off the clock, using the registered auditors.

A complete family is the smallest independent unit. Inside one family, replay
every original shift in order with its full history, staffing witnesses and
matched alternatives. No timer or search is run by this command.
"""

from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import file_digest
import json
from pathlib import Path
from time import perf_counter

from audit_fleet import check
from fleet_benchmark import revision
from fleet_source import SUITES
from workload import digest, encode


def fingerprint(folder):
    items = []
    for path in sorted(folder.rglob("*")):
        check(not path.is_symlink(), "Unexpected study link")
        if path.is_dir():
            continue
        with path.open("rb") as stream:
            items.append(
                (
                    path.relative_to(folder).as_posix(),
                    file_digest(stream, "sha256").hexdigest(),
                )
            )
    check(items, "Empty study folder")
    return digest(encode(items))


def recheck(item):
    folder, forward, commit, expected = item
    name = folder.name
    key = "heldout" if name == "refresh" else name
    data = json.loads((folder / "report.json").read_bytes())
    check(
        data["suite"] == key
        and data["matrix"] == ("refresh" if name == "refresh" else "methods")
        and data["git"] == commit
        and data["size"] == 50000
        and not (folder / "failure.json").exists(),
        "Different measurement family or revision",
    )
    if forward:
        from forward_audit import audit

        print("Rechecking all files", folder, flush=True)
        audit(data, folder, witnesses=True)
    else:
        from fleet_study import inputs

        check(
            inputs(folder, key, verify_files=True) == data, "Study changed during audit"
        )
    check(fingerprint(folder) == expected, "Files changed while replaying the family")
    print("PASS physical", name, len(data["rows"]), expected, flush=True)
    return name, data


def formatted(data):
    return json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n"


def outputs(docs, refresh, forward):
    if forward:
        from forward_decision import markdown, report

        choice = report(docs, refresh)
        held = next(d for d in docs if d["suite"] == "heldout")
        return {
            "decision.json": formatted(choice),
            "FORWARD_DECISION.md": markdown(choice, held),
        }
    from fleet_decision import decision
    from fleet_evaluation import evaluate, tables

    choice = decision(docs)
    evaluation = evaluate(docs, refresh)
    return {
        "fleet-decision.json": formatted(choice),
        "fleet-evaluation.json": formatted(evaluation),
        "FLEET_DECISION.md": tables(docs, choice, evaluation),
    }


def replay(root, *, forward, workers):
    start = perf_counter()
    commit = revision()
    check(len(commit) == 40, "Run from the registered measurement checkout")
    keys = [*SUITES, "refresh"]
    seals = {k: fingerprint(root / k) for k in keys}
    # Start the largest forward work first. The order consumed by the registered
    # decision rules below is always the original order.
    order = ["heldout", "refresh", *(k for k in SUITES if k != "heldout")]
    tasks = [(root / k, forward, commit, seals[k]) for k in order]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        verified = dict(pool.map(recheck, tasks))
    check(set(verified) == set(keys), "Missing physical replay")
    check(revision() == commit, "Changed checkout")
    check(all(fingerprint(root / k) == seals[k] for k in keys), "Changed study")
    docs = [verified[k] for k in SUITES]
    total = sum(len(v["rows"]) for v in verified.values())
    check(total == (135 if forward else 315), "Incomplete timing matrix")
    results = outputs(docs, verified["refresh"], forward)
    for name, body in results.items():
        path = root / name
        if path.exists():
            check(path.read_text(encoding="utf-8") == body, "Saved decision differs")
    for name, body in results.items():
        path = root / name
        if not path.exists():
            with path.open("x", encoding="utf-8") as stream:
                stream.write(body)
    print(
        "PASS full physical audit",
        commit,
        total,
        round(perf_counter() - start, 2),
        flush=True,
    )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("--forward", action="store_true")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=2)
    args = parser.parse_args()
    replay(args.study, forward=args.forward, workers=args.workers)
