"""Offline upper limits on suboptimality, checked independently of the price LP.

Use --build SUITE to emit proposed block prices. Without --build, reconstruct
the matched sources and check every stored price vector with integer arithmetic.
This code is never imported by the timed scheduler or its acceptance gate.
"""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from audit_fleet import audit
from fleet_certificate import certify, packing
from fleet_decision import decision
from fleet_intake import require, read
from fleet_order_check import prove
from fleet_source import CAL, SCENES, SUITES, ZONE, capture
from refresh import Store
from workload import digest, encode

HOME = Path(__file__).parent / "evidence"
TRADE = "work"


def load(path):
    return json.loads(path.read_bytes())


def studies(home):
    sources = [load(home / f"fleet-{suite}.json") for suite in SUITES]
    selected = decision(sources)
    require(selected == load(home / "fleet-decision.json"), "Different decision")
    return sources, selected["selected"]


def record(row, model, proposal, *, ordering=None):
    """All valuation data comes from the physical case and paired receipt."""
    lower = certify(model, proposal["scale"], proposal["slopes"])
    require(lower == proposal["lower"], "Invalid integer certificate")
    subtotal = row["subtotal"]
    reverse = None
    if ordering is not None:
        require(
            ordering["covered_names"] == row["known_priced"]
            and ordering["offset"] == 0
            and ordering["trade"] == TRADE
            and ordering["model_status"] == "RELAXATION_OPTIMAL"
            and ordering["objective"] == ordering["covered_bound"],
            "Cannot certify this ordering",
        )
        order = [a for a in ordering["order"] if a in model.names]
        target = ordering["objective"]
        states = prove(model, order, target, proposal["scale"], proposal["slopes"])
        require(target >= lower, "Order value below integer certificate")
        reverse = dict(order=order, states=states, lower=target)
    best = max(row["bound"]["covered"], lower if reverse is None else reverse["lower"])
    require(0 < best <= subtotal, "Impossible lower bound")
    # The displayed upper limit rounds outward, including the last basis point.
    upper_bp = (10000 * (subtotal - best) + best - 1) // best
    return dict(
        scene=row["scene"],
        normalized=row["inputs"]["normalized"],
        priced=row["known_priced"],
        eligible=len(row["finishes"]),
        forecast=row["forecast"],
        penalty=row["penalty"],
        subtotal=subtotal,
        units=sum(model.demand),
        signature=digest(
            encode(
                [model.names, model.demand, model.capacity, model.cost, model.constant]
            )
        ),
        cycle_bound=row["bound"]["covered"],
        certificate=proposal,
        reverse=reverse,
        covered_bound=best,
        full_bound=best if row["penalty"] is not None else None,
        upper_bp=upper_bp,
    )


def reconstruct(doc, method, *, stored=None):
    audit(doc)
    suite = doc["suite"]
    rows = {r["scene"]: r for r in doc["rows"] if r["method"] == method}
    rankings = {
        r["scene"]: t["details"]
        for r in doc["rows"]
        if r["method"] == "capacity"
        for t in r["trials"]
        if t["name"] == "order-0"
    }
    output = dict(
        suite=suite, method=method, receipts=digest(encode(doc)), trade=TRADE, items=[]
    )
    if stored is not None:
        require(len(stored["items"]) == len(SCENES), "Incomplete certificates")
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "source"
        require(
            capture(root, doc["size"], suite) == doc["source"], "Wrong synthetic source"
        )
        for i, scene in enumerate(SCENES):
            row = rows[scene]
            observed = read(root, Store(CAL, zone=ZONE), scene, doc["source"], "full")
            require(
                observed.report["normalized"] == row["inputs"]["normalized"],
                "Unmatched case",
            )
            model = packing(observed.case, row["known_priced"], TRADE)
            if stored is None:
                from fleet_price_lp import propose

                candidate = propose(model)
            else:
                candidate = stored["items"][i]["certificate"]
            receipt = record(row, model, candidate, ordering=rankings[scene])
            output["items"].append(receipt)
    if stored is not None:
        require(encode(output) == encode(stored), "Unreconciled certificate study")
    return output


def table(items):
    """Only render already checked studies."""
    whole = [r for d in items for r in d["items"] if r["penalty"] is not None]
    part = [r for d in items for r in d["items"] if r["penalty"] is None]
    lines = [
        "# How much could a better plan save?",
        "",
        "The table gives the maximum possible improvement over the **best verified plan found** in synthetic units for each separate cutoff. No additional improvement is guaranteed. A lower bound need not itself be schedulable.",
        "",
        f"Across {len(whole)} fully priced cases the selected plan costs at most **{max(r['upper_bp'] for r in whole) / 100:.2f}% above the optimum** for the modeled discrete problem. On {len(part)} incomplete cases only the same priced aircraft have a bound. Their costs and gaps exclude the unknown aircraft.",
        "",
        "|Suite|Cut|Priced / eligible|Fleet total|Priced subtotal|Resource bound|Integer bound|Checked bound|Possible improvement at most|Gap limit|",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for doc in items:
        for r in doc["items"]:
            partial = r["penalty"] is None
            mark = "Partial " if partial else ""
            full = "Unknown" if partial else f"{r['penalty']:,}"
            bound = r["covered_bound"]
            lines.append(
                f"|{doc['suite']}|{r['scene']}|{len(r['priced'])}/{r['eligible']}|{full}|{r['subtotal']:,}|{r['cycle_bound']:,}|{r['certificate']['lower']:,}|{mark}{bound:,}|{mark}{r['subtotal'] - bound:,}|{mark}{r['upper_bp'] / 100:.2f}%|"
            )
    lines += [
        "",
        "The last column divides the possible improvement by the checked bound and rounds upward to 0.01 percentage point. Whole-fleet columns stay unknown when a finish or tariff is missing. Repeated snapshots overlap. Do not add the differences.",
        "",
        "The [proof and commands](FLEET_SEARCH.md#independent-offline-gap-check) describe a relaxation of the common trade. The checked bound takes the strongest of three necessary conditions. The original resource bound and integer price certificate are supplemented by a backward proof of the best possible common-trade order. Only the unbuffered ordering can give a bound. An exact result in the relaxation does not imply a feasible assignment. This analysis runs after measurement and cannot change the selected schedule, first display, forecast times or acceptance decision.",
        "",
        "Recheck all rows with `python fleet_quality.py | cmp - FLEET_QUALITY.md`. The saved price vectors for [development](evidence/fleet-prices-development.json), [replication A](evidence/fleet-prices-heldout.json), [replication B](evidence/fleet-prices-stress.json), [challenge A](evidence/fleet-prices-challenge_a.json) and [challenge B](evidence/fleet-prices-challenge_b.json) bind the priced names, source and forecast revisions, seat counts and lower bounds.",
    ]
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--build", choices=tuple(SUITES))
    p.add_argument("--evidence", default=HOME, type=Path)
    args = p.parse_args()
    docs, method = studies(args.evidence)
    if args.build:
        doc = next(x for x in docs if x["suite"] == args.build)
        print(json.dumps(reconstruct(doc, method), indent=2, sort_keys=True))
    else:
        checked = [
            reconstruct(
                doc,
                method,
                stored=load(args.evidence / f"fleet-prices-{doc['suite']}.json"),
            )
            for doc in docs
        ]
        print(table(checked), end="")


if __name__ == "__main__":
    main()
