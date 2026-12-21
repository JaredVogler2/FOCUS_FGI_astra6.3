"""Reconstruct the decision from separately audited paired development and hold-outs."""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from audit_fleet import METHODS, audit, check
from fleet_source import FRESH, SUITES
from workload import SCENES, digest, encode


def change(a, b):
    """Return total delta or a separate same-coverage subtotal delta for two methods."""
    if (
        a["inputs"]["normalized"] != b["inputs"]["normalized"]
        or a["known_finished"] != b["known_finished"]
        or a["known_priced"] != b["known_priced"]
        or not a["known_priced"]
        or a["blocked_keys"] != b["blocked_keys"]
    ):
        raise ValueError("Not a matched economic comparison")
    if a["penalty"] is None or b["penalty"] is None:
        if a["penalty"] != b["penalty"]:
            raise ValueError("Full and partial totals cannot be compared")
        return None, b["subtotal"] - a["subtotal"]
    return b["penalty"] - a["penalty"], None


def comparison(base, chosen, groups):
    full, partial = [], []
    for group in groups:
        x, y = change(group[base], group[chosen])
        if x is None:
            partial.append(y)
        else:
            full.append(x)

    def summary(values):
        return dict(
            cases=len(values),
            wins=sum(x < 0 for x in values),
            ties=values.count(0),
            losses=sum(x > 0 for x in values),
            worst_delta=max(values, default=None),
            worst_regression=max([0, *values]),
            mean_delta=round(sum(values) / len(values), 2) if values else None,
        )

    return dict(full=summary(full), partial=summary(partial))


def decision(docs):
    groups = {}
    unique_sources = set()
    check(
        len(docs) >= 2 and docs[0]["suite"] == "development",
        "Need development followed by unseen cases",
    )
    for doc in docs:
        audit(doc)
        suite = doc["suite"]
        check(
            suite not in groups and doc["source"] not in unique_sources,
            "Duplicate fixtures",
        )
        check(
            doc["matrix"] == "methods" and doc["size"] == 50000,
            "Decision needs matched 50k methods",
        )
        check(
            all(
                docs[0][k] == doc[k]
                for k in (
                    "implementation",
                    "policy",
                    "budget",
                    "preference",
                    "display",
                    "runtime",
                    "git",
                )
            ),
            "Conditions changed after development",
        )
        unique_sources.add(doc["source"])
        groups[suite] = [
            {r["method"]: r for r in doc["rows"] if r["scene"] == s} for s in SCENES
        ]
    check(
        set(groups) == set(SUITES) and set(FRESH) <= set(groups),
        "Incomplete held-out study",
    )
    return rank_verified(docs, groups)


def rank_verified(docs, groups):
    """Use the same economic and delivery gates for already audited case groups."""
    all_cuts = [g for test in groups.values() for g in test]
    held = [g for suite, tests in groups.items() if suite in FRESH for g in tests]
    table = {}
    for method in METHODS:
        trials = [x[method] for x in all_cuts]
        full = [r for r in trials if r["penalty"] is not None]
        ordinary = [r for r in trials if r["ordinary"]]
        high = max(ordinary, key=lambda r: r["board_s"])
        critical, development = Counter(), Counter()
        for r in trials:
            critical.update(r["crew"]["critical"])
            development.update(r["crew"]["development"])
        table[method] = dict(
            cuts=len(trials),
            verified=sum(r["verified"] for r in trials),
            priced_aircraft=sum(len(r["known_priced"]) for r in trials),
            eligible_aircraft=sum(len(r["inputs"]["expected"]) for r in trials),
            full_mean=round(sum(r["penalty"] for r in full) / len(full), 2),
            comparisons={
                label: comparison("baseline", method, items)
                for label, items in groups.items()
            },
            all_cases=comparison("baseline", method, all_cuts),
            held_out=comparison("baseline", method, held),
            median_board_s=round(median(r["board_s"] for r in ordinary), 4),
            max_board_s=high["board_s"],
            max_forecast_s=max(r["forecast_s"] for r in ordinary),
            fallback_s=max(r["board_s"] for r in ordinary if r["inputs"]["fallback"]),
            initial_s=max(r["board_s"] for r in trials if r["scene"] == "initial"),
            recovery_s=max(r["board_s"] for r in trials if r["scene"] == "recovery"),
            timed_out=sum(r["status"] == "LIMIT" for r in trials),
            churn=dict(
                sum((Counter(r["churn"]) for r in trials if r["churn"]), Counter())
            ),
            paired_churn=dict(
                sum((Counter(r["paired"]["dispatch"]) for r in trials), Counter())
            ),
            crew=dict(critical=dict(critical), development=dict(development)),
            selected=dict(Counter(r["selected"] for r in trials)),
        )
    # Only upgrade on independently priced fleet improvement, zero regressions
    # on either census, a strict held-out win and a passed full display gate.
    selected = "baseline"
    for method in METHODS[1:]:
        verdict = comparison(selected, method, all_cuts)
        holdout = comparison(selected, method, held)
        development = comparison(selected, method, groups["development"])
        accept = (
            all(verdict[k]["losses"] == 0 for k in ("full", "partial"))
            and holdout["full"]["wins"] > 0
            and development["full"]["wins"] > 0
            and table[method]["max_board_s"] <= 900
            and table[method]["timed_out"] == 0
        )
        table[method]["challenge"] = dict(
            incumbent=selected, upgrade=accept, all_cases=verdict, held_out=holdout
        )
        if accept:
            selected = method
    return dict(
        selected=selected,
        label="best verified plan found",
        synthetic=True,
        fresh=list(FRESH),
        implementation=docs[0]["implementation"],
        reports={d["suite"]: digest(encode(d)) for d in docs},
        table=table,
    )


def markdown(docs, verdict):
    lines = [
        "# Fleet scheduling decision",
        "",
        "Synthetic results only. Each row is a separate cutoff. Forecasts overlap, so averaging paired totals describes plan quality and does not estimate cumulative savings.",
        "",
        f"Selected **{verdict['selected']}** as the **{verdict['label']}**.",
        "",
        "Baseline freezes the incoming scheduler. Delay uses time-dependent cost and critical paths. Search adds a bounded set of alternative orders, resource priorities and a certified reservation exchange. Capacity starts from that verified result and searches the order of the whole fleet on a shared-trade model. Each proposed order must be scheduled under the original hard rules before comparison. Closeout then reschedules nearby operations around release bottlenecks. Restart repeats those passes from a different verified fleet order when it is available. Each change must pass full verification and beat the incumbent on the actual fleet objective.",
        "",
        "Only challenges C and D were unseen for this six-method decision. Replications A and B first appeared in the [initial study](evidence/first-study/FLEET_DECISION.md). Challenges A and B were set aside for the [second study](evidence/second-study/FLEET_DECISION.md). All four are reused here.",
        "",
        "|Method|Mean fully priced cost|Full wins / ties / losses|Partial wins / ties / losses|Worst full regression|Ordinary median / max board s|Max forecast s|Max fallback board s|",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for method, t in verdict["table"].items():
        ratios = [
            " / ".join(str(t["all_cases"][kind][k]) for k in ("wins", "ties", "losses"))
            for kind in ("full", "partial")
        ]
        worst = t["all_cases"]["full"]["worst_regression"]
        lines.append(
            f"|{method}|{t['full_mean']:,.2f}|{ratios[0]}|{ratios[1]}|{worst:,}|{t['median_board_s']:.2f} / {t['max_board_s']:.2f}|{t['max_forecast_s']:.2f}|{t['fallback_s']:.2f}|"
        )
    lines += [
        "",
        "The regression columns use the frozen scheduler as the common reference. A negative paired change costs fewer modeled units. Only like-for-like coverage can be paired.",
        "",
        "|Method|Initial max board s|Exceptional max board s|Critical targets met|Development targets met|Projected jobs retained / changed / removed / added|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for method, t in verdict["table"].items():
        ratios = [
            f"{n['satisfied']:,}/{n['opportunities']:,}" for n in t["crew"].values()
        ]
        churn = " / ".join(
            f"{t['churn'].get(k, 0):,}" for k in ("kept", "changed", "removed", "added")
        )
        lines.append(
            f"|{method}|{t['initial_s']:.2f}|{t['recovery_s']:.2f}|{ratios[0]}|{ratios[1]}|{churn}|"
        )
    for doc in docs:
        lines += [
            "",
            f"## {dict(development='Development', heldout='Replication A', stress='Replication B', challenge_a='Challenge A', challenge_b='Challenge B', challenge_c='Challenge C', challenge_d='Challenge D')[doc['suite']]}",
            "",
            "Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.",
            "",
            "|Shift|Priced / eligible|Blocked SOIs|"
            + "|".join(m.title() for m in METHODS)
            + "|Bound|Selected board / forecast|",
            "|---|" + "---:|" * (len(METHODS) + 4),
        ]
        for scene in SCENES:
            group = {r["method"]: r for r in doc["rows"] if r["scene"] == scene}
            selection = group[verdict["selected"]]
            mark = "Partial " if selection["penalty"] is None else ""
            values = "|".join(f"{mark}{group[m]['subtotal']:,}" for m in METHODS)
            lines.append(
                f"|{scene}|{len(selection['known_priced'])}/{len(selection['inputs']['expected'])}|{sum(selection['blocked'].values()):,}|{values}|{mark}{selection['bound']['covered']:,}|{selection['board_s']:.2f} / {selection['forecast_s']:.2f}|"
            )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("reports", nargs="+", type=Path)
    cli.add_argument("--markdown", action="store_true")
    args = cli.parse_args()
    docs = [json.loads(f.read_bytes()) for f in args.reports]
    verdict = decision(docs)
    print(
        markdown(docs, verdict)
        if args.markdown
        else json.dumps(verdict, indent=2, sort_keys=True),
        end="" if args.markdown else "\n",
    )
