"""Report the decision and independently reconcile the selected method across refresh paths."""

import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
from statistics import median

from audit_fleet import MODES, audit, check
from fleet_cycle import POLICY
from fleet_decision import decision, markdown
from fleet_source import SCENES, SUITES
from workload import encode


def distribution(values):
    values = sorted(values)
    return dict(low=values[0], median=round(median(values), 4), high=values[-1])


def counts(values):
    out = Counter()
    for d in values:
        out.update(d)
    return dict(out)


STAGES = (
    ("pull_s", "Pull, validate and reconstruct inputs"),
    ("solve_s", "Schedule and independently verify candidates"),
    ("crew_s", "Assign qualified crews and verify preferences"),
    ("witness_s", "Recheck full schedules at alternative starts"),
    ("staged_s", "Prepare and verify the frozen board"),
    ("desktop_s", "Read all desktop cells"),
    ("board_s", "Read all phone cells and publish"),
    ("forecast_s", "Publish and recheck the separate forecast"),
)


def stages(row):
    previous = 0
    values = []
    for key, name in STAGES:
        elapsed = row[key]
        check(elapsed >= previous, "Reversed readiness milestones")
        values.append(
            dict(name=name, seconds=round(elapsed - previous, 5), elapsed=elapsed)
        )
        previous = elapsed
    return values


def path(rows):
    normal = [r for r in rows if r["ordinary"]]
    check(
        all(r["within_900s"] and r["verified"] for r in normal),
        "Incomplete ordinary results",
    )
    check(all(r["status"] != "LIMIT" for r in rows), "Search ran out of time")
    slow = max(normal, key=lambda r: r["board_s"])
    details = [stages(r) for r in normal]
    return dict(
        cycles=len(normal),
        first_incumbent=distribution(r["incumbent_s"] for r in normal),
        slowest=dict(
            scene=slow["scene"],
            source=slow["inputs"]["normalized"],
            plan_id=slow["plan_id"],
            stages=stages(slow),
        ),
        durations=[
            dict(name=name, **distribution(values[i]["seconds"] for values in details))
            for i, (_, name) in enumerate(STAGES)
        ],
        board=distribution(r["board_s"] for r in normal),
        forecast=distribution(r["forecast_s"] for r in normal),
        pull=distribution(r["pull_s"] for r in normal),
        display=distribution(round(r["board_s"] - r["staged_s"], 5) for r in normal),
        initial=distribution(r["board_s"] for r in rows if r["scene"] == "initial"),
        recovery=distribution(r["board_s"] for r in rows if r["scene"] == "recovery"),
        fallback=distribution(r["board_s"] for r in normal if r["scene"] == "fallback"),
        fallbacks=sum(r["inputs"]["fallback"] for r in normal),
    )


def tradeoffs(group, method):
    base = group["baseline"]
    current = group[method]
    known = base["known_priced"]
    check(
        base["known_finished"] == current["known_finished"]
        and known == current["known_priced"],
        "Coverage difference",
    )
    delta = {a: current["prices"][a] - base["prices"][a] for a in known}
    decrease = [x for x in delta.values() if x < 0]
    increase = [x for x in delta.values() if x > 0]
    change = sum(delta.values())
    check(
        change == current["paired"]["economics"]["covered_change"],
        "Unreconciled tariff changes",
    )
    return dict(
        eligible=len(current["finishes"]),
        finished=len(current["known_finished"]),
        priced=len(known),
        no_finish=sorted(set(current["finishes"]) - set(current["known_finished"])),
        no_price=sorted(set(current["known_finished"]) - set(known)),
        lower=len(decrease),
        higher=len(increase),
        same=len(known) - len(increase) - len(decrease),
        decreases=sum(decrease),
        increases=sum(increase),
        covered_change=change,
        total_change=change if current["penalty"] is not None else None,
        bound_gap_pct=round(
            100 * (current["subtotal"] / current["bound"]["covered"] - 1), 3
        ),
        assigned=current["next_shift"],
        duties=current["appointments"],
        protected=current["protected"],
        churn=current["churn"],
        peak=current["peak_credited_day"],
    )


def evaluate(docs, refresh):
    verdict = decision(docs)
    selected = verdict["selected"]
    check(
        set(r["suite"] for r in docs) == set(SUITES), "Incomplete independent holdouts"
    )
    check(
        docs[0]["policy"] == json.loads(encode(asdict(POLICY))),
        "Unrecognized search policy",
    )
    controlled = next(doc for doc in docs if doc["suite"] == "heldout")
    audit(refresh)
    check(
        refresh["matrix"] == "refresh"
        and all(
            refresh[k] == controlled[k]
            for k in (
                "size",
                "suite",
                "budget",
                "preference",
                "implementation",
                "source",
                "policy",
                "display",
                "zone",
            )
        ),
        "Unmatched refresh experiment",
    )
    master = {r["scene"]: r for r in controlled["rows"] if r["method"] == selected}
    for row in refresh["rows"]:
        ref = master[row["scene"]]
        check(
            all(
                row[k] == ref[k]
                for k in (
                    "method",
                    "selected",
                    "board",
                    "cells",
                    "forecast",
                    "plan_id",
                    "crew_id",
                    "prices",
                    "finishes",
                    "schedule",
                    "penalty",
                    "subtotal",
                    "blocked_keys",
                    "churn",
                    "closure",
                    "crew",
                    "bound",
                )
            )
            and row["inputs"]["normalized"] == ref["inputs"]["normalized"],
            "Refresh changed verified results",
        )

    trade = {}
    for d in docs:
        trade[d["suite"]] = {
            scene: tradeoffs(
                {r["method"]: r for r in d["rows"] if r["scene"] == scene}, selected
            )
            for scene in SCENES
        }
    selected_rows = [r for d in docs for r in d["rows"] if r["method"] == selected]
    controlled_refresh = {
        m: path([r for r in refresh["rows"] if r["label_key"] == m]) for m in MODES
    }
    fully = [
        n for d in trade.values() for n in d.values() if n["total_change"] is not None
    ]
    coverage = counts(
        {
            k: n[k]
            for k in (
                "eligible",
                "finished",
                "priced",
                "assigned",
                "protected",
                "duties",
            )
        }
        for d in trade.values()
        for n in d.values()
    )
    hit = verdict["table"][selected]
    full_average = hit["full_mean"]
    control_average = verdict["table"]["baseline"]["full_mean"]
    return dict(
        selected=selected,
        matched_shifts=len(selected_rows),
        coverage=coverage,
        paired_fully_priced=len(fully),
        full_change_pct=round(100 * (full_average / control_average - 1), 3),
        max_gap_pct=max(x["bound_gap_pct"] for x in fully),
        preferred_path=path(selected_rows),
        controlled_refresh=controlled_refresh,
        skipped=counts(r["crew"]["skipped"] for r in selected_rows),
        unmet=counts(r["crew"]["unmet"] for r in selected_rows),
        training_witnesses=sum(r["training_witnesses"] for r in selected_rows),
        peak_credited_jobs=distribution(r["peak_credited_day"] for r in selected_rows),
        unmet_by_shift=distribution(
            sum(r["crew"]["unmet"].values()) for r in selected_rows
        ),
        choices=dict(Counter(r["selected"] for r in selected_rows)),
        views=trade,
    )


def tables(docs, verdict, summary):
    selected = verdict["selected"]
    result = verdict["table"][selected]
    share = summary["coverage"]
    cost = result["all_cases"]["full"]
    partial = result["all_cases"]["partial"]
    evidence = [
        "## Selection and limits",
        "",
        f"The selected policy changed mean modeled cost by {summary['full_change_pct']:+.2f}% versus baseline on {cost['cases']} fully priced cuts. The largest observed upper limit on the full optimality gap was {summary['max_gap_pct']:.2f}% relative to the resource relaxation. Optimality at scale remains unproved.",
        "",
        f"Across the {summary['matched_shifts']} cuts there were {share['eligible']} eligible aircraft observations, {share['finished']} known finishes and {share['priced']} prices. The other {partial['cases']} cuts have no fleet total. A hold and an open part impact withhold two finishes on busy cuts. A later stop removes a third finish on correction cuts and a separate price clock is unconfirmed.",
        "",
        f"Of {share['assigned']:,} frozen SOI assignments, {share['protected']:,} were protected. There were {share['duties']:,} additional unscored inspection duties. Peak daily placements ranged from {summary['peak_credited_jobs']['low']:,} to {summary['peak_credited_jobs']['high']:,} SOIs. The 600–1,200 reference band does not restrict the solver.",
        "",
        "## Paired economic changes",
        "",
        "The counts and amounts below include only the same priced aircraft on each side. Increases and decreases sum to the net priced change. An unknown fleet change stays unknown.",
        "",
        "|Suite|Cut|Lower / higher / same|Decreases|Increases|Net priced change|Fleet change|Unknown finish|Unknown clock|",
        "|---|---|---:|---:|---:|---:|---:|---|---|",
    ]
    for suite, values in summary["views"].items():
        for scene, x in values.items():
            total = (
                "Unknown" if x["total_change"] is None else f"{x['total_change']:+,}"
            )
            evidence.append(
                f"|{suite}|{scene}|{x['lower']} / {x['higher']} / {x['same']}|{x['decreases']:+,}|{x['increases']:+,}|{x['covered_change']:+,}|{total}|{', '.join(x['no_finish']) or '—'}|{', '.join(x['no_price']) or '—'}|"
            )
    evidence += [
        "",
        "## Refresh and verified delivery",
        "",
        "The held-out refresh replay matched the same selected method run on all seven source snapshots. Frozen plan, display, assignments, separate forecast, source identity, coverage, prices, crew outcomes and adjacent performance all matched. Times are elapsed seconds. In the failure scene the full mode performed its regular full pull. The incremental modes paid for the failed lookup, full rebuild and additional reconstruction.",
        "",
        "|Input mode|Ordinary board median / max|Max forecast|Failure scene board|Initial board|Recovery board|",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for mode, x in summary["controlled_refresh"].items():
        evidence.append(
            f"|{mode}|{x['board']['median']:.2f} / {x['board']['high']:.2f}|{x['forecast']['high']:.2f}|{x['fallback']['high']:.2f}|{x['initial']['high']:.2f}|{x['recovery']['high']:.2f}|"
        )
    evidence += [
        "",
        "## Ordinary cycle timing",
        "",
        "Stage durations in seconds include the failed read and verified rebuild whenever the fallback was triggered. The final two columns follow a single slowest ordinary selected board in the three method experiments. Durations from different rows of the median or maximum column are not additive.",
        "",
        "|Stage|Median|Maximum|Slowest board cycle duration|Cumulative from first pull or cutoff|",
        "|---|---:|---:|---:|---:|",
    ]
    timing = summary["preferred_path"]
    slow = timing["slowest"]
    for item, observed in zip(timing["durations"], slow["stages"], strict=True):
        evidence.append(
            f"|{item['name']}|{item['median']:.2f}|{item['high']:.2f}|{observed['seconds']:.2f}|{observed['elapsed']:.2f}|"
        )
    evidence += [
        "",
        f"The slowest board cycle was {slow['scene']} with plan ID `{slow['plan_id']}`. The median first verified economic incumbent took {timing['first_incumbent']['median']:.2f} s. A solver incumbent still needs crew verification, staging and delivery before a lead can use it.",
        "",
        "## Assignment diagnostics",
        "",
        f"The selected method verified {summary['training_witnesses']:,} delayed-booking witnesses. The fixed opportunity threshold was 150 minutes. All counts are seats, except for the witness count, which counts distinct bookings within each plan. An unmet target is an eligible case in which the best approved level could not be assigned. A skipped seat does not enter the denominator.",
        "",
        "|Preference|Targets|Met before|Met after|Assignments changed|",
        "|---|---:|---:|---:|---:|",
    ]
    for name, stats in result["crew"].items():
        evidence.append(
            f"|{name}|{stats['opportunities']:,}|{stats['before']:,}|{stats['satisfied']:,}|{stats['changed']:,}|"
        )
    evidence.extend(["", "|Outcome|Reason|Seats|", "|---|---|---:|"])
    for key in ("unmet", "skipped"):
        for why, n in sorted(summary[key].items()):
            evidence.append(f"|{key}|{why}|{n:,}|")
    evidence.extend(
        [
            "",
            "See [method, bounds, definitions and reproduction](FLEET_SEARCH.md) and [failure log](PROGRESS.md). All measurements are local and synthetic.",
        ]
    )
    return markdown(docs, verdict) + "\n" + "\n".join(evidence) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    sources = cli.add_mutually_exclusive_group()
    sources.add_argument(
        "--evidence", type=Path, default=Path(__file__).parent / "evidence"
    )
    sources.add_argument(
        "--runs",
        type=Path,
        nargs=4,
        metavar=("DEVELOPMENT", "HELDOUT", "STRESS", "REFRESH"),
        help="Read four independent new run directories instead of saved reports.",
    )
    cli.add_argument("--markdown", action="store_true")
    args = cli.parse_args()

    def load(key):
        if args.runs:
            folder = args.runs[(*SUITES, "refresh").index(key)]
            return json.loads((folder / "report.json").read_bytes())
        return json.loads((args.evidence / f"fleet-{key}.json").read_bytes())

    docs = [load(s) for s in SUITES]
    result = evaluate(docs, load("refresh"))
    print(
        tables(docs, decision(docs), result)
        if args.markdown
        else json.dumps(result, indent=2, sort_keys=True) + "\n",
        end="",
    )
