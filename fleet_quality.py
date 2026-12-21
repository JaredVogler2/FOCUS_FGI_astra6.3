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
from fleet_limits import limits, summarize
from fleet_order_check import prove
from fleet_source import CAL, SCENES, SUITES, ZONE, capture
from fleet_suffix import regrid, tighten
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


def final_slots(case, names, model, proposal, first, stored=None):
    """Propose an order once. Recheck only by independent reverse enumeration."""
    stronger = tighten(case, names, TRADE)
    scale = proposal["scale"]
    slopes = regrid(model, stronger, proposal["slopes"])
    if stored is None:
        from fleet_global import global_order

        result = global_order(stronger, first["order"], scale, slopes)
        require(result.status == "RELAXATION_OPTIMAL", "Incomplete final-slot search")
        order, lower = list(result.order), result.value
    else:
        order, lower = stored["order"], stored["lower"]
    seen = prove(stronger, order, lower, scale, slopes)
    require(lower >= first["lower"], "Weakened unbuffered bound")
    return dict(
        order=order,
        lower=lower,
        states=seen,
        signature=digest(
            encode(
                [
                    stronger.names,
                    stronger.demand,
                    stronger.capacity,
                    stronger.cost,
                    stronger.constant,
                ]
            )
        ),
    )


def record(row, model, proposal, *, ordering=None, case=None, saved=None):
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
    suffix = None
    if case is not None and reverse is not None:
        suffix = final_slots(case, row["known_priced"], model, proposal, reverse, saved)
        best = max(best, suffix["lower"])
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
        suffix=suffix,
        covered_bound=best,
        full_bound=best if row["penalty"] is not None else None,
        upper_bp=upper_bp,
    )


def reconstruct(doc, method, *, stored=None):
    audit(doc)

    def case_at(root, scene, row):
        observed = read(root, Store(CAL, zone=ZONE), scene, doc["source"], "full")
        require(
            observed.report["normalized"] == row["inputs"]["normalized"],
            "Unmatched case",
        )
        return observed.case

    return reconstruct_cases(doc, method, SCENES, capture, case_at, stored=stored)


def reconstruct_cases(doc, method, sequence, build, case_at, *, stored=None):
    """Price exactly the verified case for each measured planning cutoff."""
    suite = doc["suite"]
    rows = {r["scene"]: r for r in doc["rows"] if r["method"] == method}
    controls = {r["scene"]: r for r in doc["rows"] if r["method"] == "baseline"}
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
        require(len(stored["items"]) == len(sequence), "Incomplete certificates")
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "source"
        require(
            build(root, doc["size"], suite) == doc["source"], "Wrong synthetic source"
        )
        for i, scene in enumerate(sequence):
            row = rows[scene]
            case = case_at(root, scene, row)
            model = packing(case, row["known_priced"], TRADE)
            if stored is None:
                from fleet_price_lp import propose

                candidate = propose(model)
            else:
                candidate = stored["items"][i]["certificate"]
            receipt = record(
                row,
                model,
                candidate,
                ordering=rankings[scene],
                case=case,
                saved=stored["items"][i]["suffix"] if stored is not None else None,
            )
            receipt["limits"] = limits(controls[scene], row, receipt["covered_bound"])
            output["items"].append(receipt)
    if stored is not None:
        require(encode(output) == encode(stored), "Unreconciled certificate study")
    return output


def table(items, *, forward=False):
    """Only render already checked studies."""
    whole = [r for d in items for r in d["items"] if r["penalty"] is not None]
    part = [r for d in items for r in d["items"] if r["penalty"] is None]
    scope = summarize([r["limits"] for d in items for r in d["items"]])
    floor = scope["minimum_captured_bp"]
    share = (
        f"at least **{floor / 100:.2f}%**"
        if floor is not None
        else "an unknown fraction"
    )
    lines = [
        "# How much could a better ECD forecast save?"
        if forward
        else "# How much could a better plan save?",
        "",
        "The table gives the maximum possible improvement over the **best verified plan found** in synthetic units for each separate cutoff. No additional improvement is guaranteed. A lower bound need not itself be schedulable.",
        "",
        f"Across {len(whole)} fully priced cases the selected plan costs at most **{max(r['upper_bp'] for r in whole) / 100:.2f}% above the optimum** for the modeled discrete problem. On {len(part)} incomplete cases only the same priced aircraft have a bound. Their costs and gaps exclude the unknown aircraft.",
        "",
        f"Across the {scope['ratios']} fully priced cutoffs with a positive difference between baseline and lower bound, the selected plan captured {share} of the maximum possible improvement over the frozen scheduler at every cutoff. Even the largest remaining opportunity is bounded by **{scope['max_remaining']:,} units** for one forecast. These figures describe alternative plans on matched synthetic inputs.",
        "",
        "Let B be the cost of the frozen baseline, C the cost of the verified plan and L the checked lower bound. The true optimum lies between L and C, so a better plan can save at most C − L. Dividing the demonstrated reduction B − C by the largest possible reduction B − L gives a conservative share of possible improvement, rounded down. A zero denominator gives no percentage. Incomplete forecasts have no whole-fleet percentage.",
        "",
        "|Suite|Cut|Priced / eligible|Frozen total|Fleet total|Priced subtotal|Resource bound|Integer bound|Best seat order|With final slots|Checked bound|Possible improvement at most|Gap limit|Improvement captured at least|",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for doc in items:
        for r in doc["items"]:
            partial = r["penalty"] is None
            mark = "Partial " if partial else ""
            full = "Unknown" if partial else f"{r['penalty']:,}"
            bound = r["covered_bound"]
            baseline = "Unknown" if partial else f"{r['limits']['baseline_total']:,}"
            ratio = r["limits"]["captured_bp"]
            achieved = "—" if ratio is None else f"{ratio / 100:.2f}%"
            lines.append(
                f"|{doc['suite']}|{r['scene']}|{len(r['priced'])}/{r['eligible']}|{baseline}|{full}|{r['subtotal']:,}|{r['cycle_bound']:,}|{r['certificate']['lower']:,}|{r['reverse']['lower']:,}|{r['suffix']['lower']:,}|{mark}{bound:,}|{mark}{r['subtotal'] - bound:,}|{mark}{r['upper_bp'] / 100:.2f}%|{achieved}|"
            )
    lines += [
        "",
        f"Checked certificate set · SHA-256 `{digest(encode(items))}`",
        "",
        "The gap limit divides the possible improvement by the checked bound and rounds upward to 0.01 percentage point. Whole-fleet columns stay unknown when a finish or tariff is missing. Repeated snapshots overlap. Do not add the differences.",
        "",
        "The [proof and commands](FLEET_SEARCH.md#independent-offline-gap-check) describe a relaxation of the common trade. The checked bound takes the strongest of four necessary conditions. The original resource bound and integer price certificate are supplemented by backward proofs of the best common-trade order and an ordering bound that includes final-slot precedence and inspection limits. The buffered ranking estimate is excluded. An exact result in the relaxation does not imply a feasible assignment. This analysis runs after measurement and cannot change the selected schedule, first display, forecast times or acceptance decision.",
        "",
        "Recheck all rows with `python fleet_quality.py | cmp - FLEET_QUALITY.md`. The saved price vectors for [development](evidence/fleet-prices-development.json), [replication A](evidence/fleet-prices-heldout.json), [replication B](evidence/fleet-prices-stress.json), [challenge A](evidence/fleet-prices-challenge_a.json), [challenge B](evidence/fleet-prices-challenge_b.json), [challenge C](evidence/fleet-prices-challenge_c.json) and [challenge D](evidence/fleet-prices-challenge_d.json) bind the priced names, source and forecast revisions, seat counts and lower bounds.",
    ]
    if forward:
        lines.insert(
            2,
            "This table uses only the [matched forward forecasts](FORWARD_DECISION.md). The ECD cap and hold estimates are identical on both sides. A later actual availability date may change the forecast.\n",
        )
        lines[-1] = (
            "Recheck all rows with `python forward_quality.py | cmp - FORWARD_QUALITY.md`. Each `prices-*.json` in [the evidence folder](evidence/forward) binds the complete dates, priced names, source and forecast revisions to this particular experiment."
        )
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
