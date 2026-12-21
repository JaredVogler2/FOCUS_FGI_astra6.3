"""Build or independently regenerate every read-only shift projection."""

import argparse
import gzip
from pathlib import Path
from time import perf_counter

import fleet_release
import forward_release
from fleet_follow import context, job
from fleet_intake import require
from fleet_organization import _group
from fleet_results import UNITS
from fleet_source import SCENES
from fleet_views import INVENTORY, STUDIES, inputs, location, publication, unpack
from forward_impact import affected
from workload import digest, encode


def projection(model, scene):
    """Only use the original checked path, even if an older index is present."""
    ctx = context(model, scene)
    records = model._items(scene)
    teams = {key: [] for key in UNITS}
    for row in records:
        teams[ctx.case.jobs[row["job"]].team].append(row["job"])
    groups = []
    # A lead may drill into any frozen assignment while watching the live
    # tracker. The job relationships are fixed, progress is calculated later.
    links = {key: job(model, scene, key) for key in sorted(ctx.commitments)}
    availability = (
        model.parts(scene)["availability"] if hasattr(model, "pending") else {}
    )
    for members in [frozenset(teams), *(frozenset([k]) for k in sorted(teams))]:
        selected, report = _group(model, scene, members)
        require(
            selected == frozenset().union(*(teams[t] for t in members)),
            "Scope membership disagrees with full replay",
        )
        effects = {}
        for part in availability.get("parts", []):
            key = part["impact"]
            effect = affected(ctx, availability, key, selected=selected)
            effects[key] = effect
            if len(members) == len(teams):
                require(
                    effect == affected(ctx, availability, key),
                    "Unfiltered part result differs from fleet",
                )
                for row in effect["items"]:
                    k = row["key"]
                    links[k] = job(model, scene, k)
        groups.append(dict(members=sorted(members), report=report, effects=effects))
    return dict(
        source=inputs(model, scene),
        teams=teams,
        groups=groups,
        links=links,
        blockers=ctx.blockers,
        items=records,
    )


def audit_selections(*, verify):
    """Recompute all 450 method and refresh receipts with the original gates."""
    import json
    from fleet_evaluation import verified_results
    from forward_decision import report
    from fleet_source import SUITES

    for name, root in [
        ("outlook", forward_release.ROOT),
        ("economics", fleet_release.ROOT),
    ]:
        raw, seal = publication(root, forward=name == "outlook")
        docs = [json.loads(raw[s]) for s in SUITES]
        refresh = json.loads(raw["refresh"])
        if name == "outlook":
            result = report(docs, refresh)
        else:
            result, tables = verified_results(docs, refresh)
            require(
                tables == json.loads(raw["evaluation"]), "Different control evaluation"
            )
        require(result == json.loads(raw["decision"]), "Different selected method")
        print("PASS full decision", name, seal, flush=True)
        if verify:
            require(
                STUDIES[name] == seal, "Release inputs or verification code changed"
            )


def run(root, *, write):
    audit_selections(verify=not write)
    if write:
        root.mkdir(parents=True, exist_ok=False)
    signatures = {}
    for model in (forward_release.replay(), fleet_release.replay()):
        for scene in SCENES:
            start = perf_counter()
            home, name = location(model, scene)
            expected = projection(model, scene)
            payload = encode(expected)
            path = root / (name + ".json.gz")
            if write:
                with path.open("xb") as f:
                    f.write(gzip.compress(payload, compresslevel=6, mtime=0))
            signatures[name] = digest(payload)
            data = path.read_bytes()
            # Re-read all stored jobs, group counts, part paths and SOI links.
            tick = perf_counter()
            saved = unpack(data, signatures[name], encode(inputs(model, scene)))
            elapsed = perf_counter() - tick
            require(
                len(saved.items) == model.row(scene)["inputs"]["open"]
                and encode(saved.items) == encode(expected["items"]),
                "Different opening records",
            )
            print(
                name,
                len(saved.items),
                len(saved.links),
                "rebuild_s",
                round(tick - start, 3),
                "read_s",
                round(elapsed, 3),
                "bytes",
                len(data),
                flush=True,
            )
    contents = encode(signatures)
    fingerprint = digest(contents)
    target = root / "inventory.json"
    if write:
        with target.open("xb") as stream:
            stream.write(contents)
    else:
        require(fingerprint == INVENTORY, "Wrong opening inventory revision")
    require(target.read_bytes() == contents, "Stale opening index")
    require(
        {p.name for p in root.iterdir()}
        == {"inventory.json", *(n + ".json.gz" for n in signatures)},
        "Unexpected view file",
    )
    print("PASS full opening views", len(signatures), fingerprint, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", type=Path, metavar="NEW_DIRECTORY")
    mode.add_argument("--verify", action="store_true")
    mode.add_argument(
        "--decisions", action="store_true", help="Run only the full decision audits"
    )
    args = parser.parse_args()
    if args.decisions:
        audit_selections(verify=False)
    else:
        run(args.build or fleet_release.ROOT / "shift-views", write=bool(args.build))
