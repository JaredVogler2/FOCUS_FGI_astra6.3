"""Rebuild the README decision from already checked benchmark evidence.

This convenience summary does not rerun the physical or lower-bound audits.
Use fleet_release.py --verify and fleet_quality.py for those checks.
"""

import json

from audit_fleet import check
from fleet_limits import summarize
from fleet_study_view import ROOT, checked_limits, study


NAMES = {
    "baseline": "Frozen baseline",
    "delay": "Delay dispatch",
    "search": "Bounded search",
    "capacity": "Capacity search",
    "closeout": "Closeout search",
    "restart": "Second start",
}
REFRESH = {
    "full": "Full rebuild",
    "delta": "Incremental refresh",
    "reuse": "Incremental refresh with verified reuse",
}


def gap(doc, signature, method, saved):
    rows = [row for row in doc["rows"] if row["method"] == method]
    check(
        saved["method"] == method
        and saved["receipts"] == signature
        and saved["suite"] == doc["suite"]
        and len(saved["items"]) == len(rows),
        "Unmatched certificate set",
    )
    values = []
    for row, item in zip(rows, saved["items"], strict=True):
        charge = row["penalty"]
        bound = item["covered_bound"]
        difference = row["subtotal"] - bound
        check(
            item["forecast"] == row["forecast"]
            and item["scene"] == row["scene"]
            and item["priced"] == row["known_priced"]
            and item["penalty"] == charge
            and item["subtotal"] == row["subtotal"]
            and item["full_bound"] == (bound if charge is not None else None)
            and bound > 0
            and difference >= 0
            and item["upper_bp"] == (difference * 10000 + bound - 1) // bound,
            "Unmatched forecast or upper limit",
        )
        if charge is not None:
            values.append(item["upper_bp"])
    return max(values)


def staff(result):
    hits, opportunities = result["satisfied"], result["opportunities"]
    return (
        f"{hits:,} of {opportunities:,} ({hits / opportunities:.1%})"
        if opportunities
        else "no"
    )


def brief(docs, verdict, summary, root=ROOT):
    method = verdict["selected"]
    name = NAMES[method]
    check(method == summary["selected"], "Unmatched selection")
    table = verdict["table"]
    check(set(table) <= set(NAMES), "Unnamed method in decision")
    choice = table[method]
    held = choice["held_out"]["full"]
    incomplete = choice["all_cases"]["partial"]
    n = summary["paired_fully_priced"]
    proofs = [
        json.loads((root / f"fleet-prices-{doc['suite']}.json").read_bytes())
        for doc in docs
    ]
    gap_bp = max(
        gap(doc, verdict["reports"][doc["suite"]], method, proof)
        for doc, proof in zip(docs, proofs, strict=True)
    )
    headroom = ""
    if "closeout" in table:
        joined, _ = checked_limits(
            docs, verdict, proofs, (root.parent / "FLEET_QUALITY.md").read_text()
        )
        scope = summarize(list(joined.values()))
        check(
            scope["worst_bp"] == gap_bp
            and scope["full"] == n
            and scope["partial"] == incomplete["cases"],
            "Unmatched gap summary",
        )
        if scope["ratios"]:
            headroom = (
                f" Even at the cutoff with the most room left, a better plan could save at most "
                f"{scope['max_remaining']:,} more units. Across {scope['ratios']} fully priced "
                f"cutoffs with a positive gap from the frozen baseline to the lower bound, "
                f"the plan captured at least {scope['minimum_captured_bp'] / 100:.2f}% of "
                "all possible improvement at every cutoff."
            )
    difference = summary["full_change_pct"]
    relative = f"{-difference:.2f}% below" if difference < 0 else "equal to"
    output = [
        f"**{name} produced the {verdict['label']}.** On {n} fully priced synthetic cutoffs, the mean fleet penalty was {choice['full_mean']:,.2f} units, {relative} the frozen baseline. The selected plan improved on the baseline in {held['wins']} of {held['cases']} fully priced unseen cutoffs. The largest [verified upper bound on the optimality gap](FLEET_QUALITY.md) was {gap_bp / 100:.2f}% across fully priced cutoffs.{headroom} Global optimality remains unproved.",
        "",
        "|Method|Mean fleet penalty|Full wins / ties / losses vs baseline|Worst full increase|Median / max board (s)|Max forecast (s)|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for m in (item for item in NAMES if item in table):
        row = table[m]
        title = f"**{NAMES[m]}**" if m == method else NAMES[m]
        counts = row["all_cases"]["full"]
        comparison = (
            f"{counts['wins']} / {counts['ties']} / {counts['losses']}"
            if m != "baseline"
            else "Reference"
        )
        output.append(
            f"|{title}|{row['full_mean']:,.2f}|{comparison}|{counts['worst_regression']:,}|{row['median_board_s']:.2f} / {row['max_board_s']:.2f}|{row['max_forecast_s']:.2f}|"
        )
    stages = summary["preferred_path"]
    delivered = summary["delivery_summary"]
    cover = summary["coverage"]
    refresh = json.loads((root / "fleet-refresh.json").read_bytes())
    ordinary = [r for d in [*docs, refresh] for r in d["rows"] if r["ordinary"]]
    passed = sum(
        r["verified"] and r["within_900s"] and r["board_s"] <= 900 for r in ordinary
    )
    check(
        len(ordinary) == delivered["ordinary"] == passed
        and max(r["board_s"] for r in ordinary) == delivered["max_ordinary_s"]
        and max(r["forecast_s"] for r in ordinary) == delivered["max_forecast_s"],
        "Unreconciled readiness numbers",
    )
    edits = choice["churn"]
    crew = choice["crew"]
    return "\n".join(
        [
            *output,
            "",
            f"The other {incomplete['cases']} cutoffs have **unknown fleet totals**. The same aircraft were priced on both sides. Their subtotals showed {incomplete['wins']} decreases, {incomplete['ties']} ties and {incomplete['losses']} increases. Across all shifts, {cover['eligible']:,} eligible aircraft observations yielded {cover['finished']:,} finishes and {cover['priced']:,} prices. The forecasts overlap. Do not add their differences as realized savings.",
            "",
            f"**15-minute check** — {passed} of {delivered['ordinary']} ordinary runs passed, including {delivered['fallbacks']} in-cycle rebuilds. Across all methods and refresh modes the slowest board took {delivered['max_ordinary_s']:.2f} s and the slowest forecast took {delivered['max_forecast_s']:.2f} s. For {name.lower()} the longest ordinary fallback to a complete board was {choice['fallback_s']:.2f} s. Initial and exceptional recovery boards peaked separately at {stages['initial']['high']:.2f} and {stages['recovery']['high']:.2f} s. {REFRESH[summary['refresh_choice']]} had the lowest median in the matched [refresh runs](FLEET_DECISION.md#refresh-and-verified-delivery). The clock starts at the earlier of the cutoff or first pull and includes complete desktop and phone readback. It cannot establish production readiness.",
            "",
            f"**Shift stability** — All {cover['protected']:,} protected commitments stayed fixed. Compared with the previous projection for each shift, {edits.get('kept', 0):,} SOIs were unchanged, {edits.get('changed', 0):,} moved or changed crew, {edits.get('added', 0):,} were added and {edits.get('removed', 0):,} dropped out. The crew tie-break met the target on {staff(crew['critical'])} critical and {staff(crew['development'])} development opportunities. No start, finish or fleet price changed for experience.",
        ]
    )


if __name__ == "__main__":
    print(brief(*study()))
