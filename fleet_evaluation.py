"""Report the decision and independently reconcile the selected method across refresh paths."""

import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
from statistics import median

from audit_fleet import MODES, audit, check, search_path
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
        compared_with_control=current["paired"]["dispatch"],
        previous=current["closure"],
        projected=current["projection"],
        peak=current["peak_credited_day"],
    )


def pass_effects(rows):
    """Separate time-window passes and partial coverage. No sums over cutoffs."""
    effects = {}
    for row in rows:
        trial = next((t for t in row["trials"] if t["name"] == "closeout"), None)
        if not trial or trial["decision"] not in ("accepted", "tie"):
            continue
        details = trial["details"]
        subtotal = trial["subtotal"] - trial["delta"]["covered_change"]
        for index, stage in enumerate(details.get("passes", [trial]), start=1):
            category = "full" if row["penalty"] is not None else "partial"
            values = effects.setdefault(index, dict(full=[], partial=[]))
            gain = subtotal - stage["subtotal"]
            check(gain >= 0, "Pass increased fleet cost")
            values[category].append(gain)
            subtotal = stage["subtotal"]
    return [
        dict(
            step=step,
            scope=name,
            cases=len(gains),
            lower=sum(v > 0 for v in gains),
            mean_decrease=round(sum(gains) / len(gains), 2),
            max_decrease=max(gains),
        )
        for step, group in sorted(effects.items())
        for name, gains in group.items()
        if gains
    ]


def closeout_summary(docs):
    """Report all attempted closeouts. Give no credit for an unfinished batch."""
    rows = [r for d in docs for r in d["rows"] if r["method"] == "closeout"]
    attempts = [t for r in rows for t in r["trials"] if t["name"] == "closeout"]
    finished = [t["details"] for t in attempts if t["decision"] in ("accepted", "tie")]
    ranges = [s for t in attempts for s in t["details"].get("slices", [])]
    controls = [r for d in docs for r in d["rows"] if r["method"] == "capacity"]
    base = {(r["scene"], r["inputs"]["normalized"]): r for r in controls}
    extra = []
    for row in rows:
        if not row["ordinary"]:
            continue
        key = row["scene"], row["inputs"]["normalized"]
        extra.append(round(row["board_s"] - base[key]["board_s"], 5))
    return dict(
        attempts=len(rows),
        completed=len(finished),
        changes=sum(t["decision"] == "accepted" for t in attempts),
        decisions=dict(Counter(t["decision"] for t in attempts)),
        batch_s=distribution(t["seconds"] for t in attempts) if attempts else None,
        board_increment=distribution(extra),
        passes=pass_effects(rows),
        slots=len(ranges),
        price_vectors=sum(s["profiles"] for s in ranges),
        impossible=sum(s["excluded"] for s in ranges),
        dispositions=dict(Counter(s["status"] for s in ranges)),
        peak_nodes=max((s["nodes"] for s in ranges), default=None),
        window_s=distribution(s["seconds"] for s in ranges) if ranges else None,
        moved=sum(t["moved"] for t in finished),
        reassigned=sum(t["same_time_reassigned"] for t in finished),
        dispatch=counts(t["dispatch"] for t in finished),
    )


def restart_summary(docs):
    """Separate the cost of a second search from its effect on the final fleet."""
    comparisons = []
    for d in docs:
        for scene in SCENES:
            group = {r["method"]: r for r in d["rows"] if r["scene"] == scene}
            old, new = group["closeout"], group["restart"]
            trial = next((t for t in new["trials"] if t["name"] == "restart"), None)
            decision = trial["decision"] if trial else "not reached"
            finished = decision in ("accepted", "tie", "more expensive")
            origin = next(
                (t for t in new["trials"] if t["name"] == "capacity-0-roster"), None
            )
            comparisons.append(
                dict(
                    suite=d["suite"],
                    scene=scene,
                    ordinary=new["ordinary"],
                    decision=decision,
                    full=new["penalty"] is not None,
                    common=len(new["known_priced"]),
                    initial_difference=origin["subtotal"]
                    - group["capacity"]["subtotal"]
                    if finished
                    else None,
                    proposed_difference=trial["subtotal"] - old["subtotal"]
                    if finished
                    else None,
                    accepted_difference=new["subtotal"] - old["subtotal"],
                    board_increment=round(new["board_s"] - old["board_s"], 5),
                    trial_s=trial["seconds"] if trial else None,
                    windows=len(trial["details"].get("slices", ())) if trial else 0,
                )
            )
    accepted = [r for r in comparisons if r["decision"] == "accepted"]
    return dict(
        attempts=len(comparisons),
        decisions=dict(Counter(r["decision"] for r in comparisons)),
        costlier_winners=sum(r["initial_difference"] > 0 for r in accepted),
        slots=sum(r["windows"] for r in comparisons),
        board_increment=distribution(
            r["board_increment"] for r in comparisons if r["ordinary"]
        ),
        pairs=comparisons,
    )


def evaluate(docs, refresh):
    return verified_results(docs, refresh)[1]


def verified_results(docs, refresh):
    """Verify the full selection once and return it with its delivery evidence."""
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
        and refresh["refresh_method"] == selected
        and all(
            refresh[k] == controlled[k]
            for k in (
                "size",
                "suite",
                "budget",
                "preference",
                "implementation",
                "runtime",
                "git",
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
                    "observations",
                    "crew",
                    "bound",
                )
            )
            and search_path(row) == search_path(ref)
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
    steps = {}
    for label in dict.fromkeys(p["name"] for r in selected_rows for p in r["trials"]):
        trials = [p for r in selected_rows for p in r["trials"] if p["name"] == label]
        improvements = [
            t["delta"]["total_change"]
            for t in trials
            if t["decision"] == "accepted" and t["delta"]["total_change"] is not None
        ]
        steps[label] = dict(
            attempted=len(trials),
            decisions=dict(Counter(t["decision"] for t in trials)),
            retained=sum(r["selected"] == label for r in selected_rows),
            median_seconds=round(median(t["seconds"] for t in trials), 4),
            full_improvements=len(improvements),
            mean_full_improvement=round(-sum(improvements) / len(improvements), 2)
            if improvements
            else None,
        )
    hit = verdict["table"][selected]
    full_average = hit["full_mean"]
    control_average = verdict["table"]["baseline"]["full_mean"]
    return verdict, dict(
        selected=selected,
        matched_shifts=len(selected_rows),
        closeout=closeout_summary(docs),
        restart=restart_summary(docs),
        joint_duties={
            "witnessed": dict(
                Counter(
                    x["mode"]
                    for d in docs
                    for r in d["rows"]
                    for x in r["observations"].values()
                )
            ),
            "restricted_runs": sum(
                r["inputs"].get("restricted_slots", 0) > 0
                for d in docs
                for r in d["rows"]
            ),
            "mixed_runs": sum(
                r["inputs"].get("mixed", 0) > 0 for d in docs for r in d["rows"]
            ),
        },
        coverage=coverage,
        paired_fully_priced=len(fully),
        full_change_pct=round(100 * (full_average / control_average - 1), 3),
        max_gap_pct=max(x["bound_gap_pct"] for x in fully),
        preferred_path=path(selected_rows),
        controlled_refresh=controlled_refresh,
        refresh_choice=min(
            controlled_refresh,
            key=lambda mode: (
                controlled_refresh[mode]["board"]["median"],
                controlled_refresh[mode]["board"]["high"],
                controlled_refresh[mode]["forecast"]["high"],
                mode,
            ),
        ),
        delivery_summary=dict(
            paths=sum(len(doc["rows"]) for doc in [*docs, refresh]),
            ordinary=sum(
                r["ordinary"] for doc in [*docs, refresh] for r in doc["rows"]
            ),
            fallbacks=sum(
                r["inputs"]["fallback"] for doc in [*docs, refresh] for r in doc["rows"]
            ),
            max_ordinary_s=max(
                r["board_s"]
                for doc in [*docs, refresh]
                for r in doc["rows"]
                if r["ordinary"]
            ),
            max_forecast_s=max(
                r["forecast_s"]
                for doc in [*docs, refresh]
                for r in doc["rows"]
                if r["ordinary"]
            ),
        ),
        skipped=counts(r["crew"]["skipped"] for r in selected_rows),
        unmet=counts(r["crew"]["unmet"] for r in selected_rows),
        training_witnesses=sum(r["training_witnesses"] for r in selected_rows),
        peak_credited_jobs=distribution(r["peak_credited_day"] for r in selected_rows),
        per_active_day=distribution(
            round(r["placed"] / r["days"], 1) for r in selected_rows
        ),
        unmet_by_shift=distribution(
            sum(r["crew"]["unmet"].values()) for r in selected_rows
        ),
        choices=dict(Counter(r["selected"] for r in selected_rows)),
        steps=steps,
        views=trade,
    )


def tables(docs, verdict, summary):
    selected = verdict["selected"]
    result = verdict["table"][selected]
    share = summary["coverage"]
    cost = result["all_cases"]["full"]
    partial = result["all_cases"]["partial"]
    close = summary["closeout"]
    retry = summary["restart"]
    decisions = retry["decisions"]
    env = docs[0]["runtime"]
    evidence = [
        "## Promotion decision",
        "",
        f"Matched environment for the timed paths — {env['os']} {env['arch']}, Python {env['python']}, NumPy {env['numpy']}, SciPy {env['scipy']}, Playwright {env['playwright']} and Chromium {env['chromium']}. Reported CPU quota {env['cpu_quota']} cores and memory ceiling {env['memory_gib']} GiB. HiGHS used one worker. The timing includes local delivery to both screen sizes. It does not measure upstream factory systems or remote phones.",
        "",
        "A challenger needs a full-cost win on development and on unseen work, no full or comparable partial regression, identical coverage, no timeout, independently verified constraints and a complete ordinary display in 900 seconds. The two unseen workloads each have five fully priced and two partial cutoffs.",
        "",
        "|Challenger vs incumbent|Mean full change|Unseen full wins / cases|Unseen partial wins / cases|Worst regression full / partial|Verified / attempted|Timeouts|Decision|",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for name, stats in verdict["table"].items():
        challenge = stats.get("challenge")
        if challenge is None:
            continue
        h = challenge["held_out"]
        f, p = challenge["all_cases"]["full"], challenge["all_cases"]["partial"]
        verdict_text = "Advance" if challenge["upgrade"] else "Retain incumbent"
        evidence.append(
            f"|{name} vs {challenge['incumbent']}|{f['mean_delta']:+,.2f}|{h['full']['wins']} / {h['full']['cases']}|{h['partial']['wins']} / {h['partial']['cases']}|{f['worst_regression']:,} / {p['worst_regression']:,}|{stats['verified']} / {stats['cuts']}|{stats['timed_out']}|{verdict_text}|"
        )
    evidence += [
        "",
        "## What changed the plan",
        "",
        "These are successive proposals inside the selected method. A cheaper proposal can be replaced again in the same cycle. The mean decrease counts only accepted moves with a full price. A tie keeps the incumbent. The initial control establishes the incumbent and makes no move.",
        "",
        "|Step|Runs|Accepted|Ties|Higher cost|Final choice|Full improvements|Mean decrease on full improvements|Median seconds|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for label, step in summary["steps"].items():
        tally = step["decisions"]
        reduction = step["mean_full_improvement"]
        mean = f"{reduction:,.2f}" if reduction is not None else "—"
        evidence.append(
            f"|{label}|{step['attempted']}|{tally.get('accepted', 0)}|{tally.get('tie', 0)}|{tally.get('more expensive', 0)}|{step['retained']}|{step['full_improvements']}|{mean}|{step['median_seconds']:.3f}|"
        )
    evidence += [
        "",
        "The rank step solves small ordering problems on estimated service times. Both scarce variants use those ranks and plan backward for constrained resources. The first preserves multi-qualified workers for restricted jobs. The second tries the ordinary roster order. The assignment step exactly rematches compatible reservation bundles. Its small-case benefits did not translate into an improvement on the published large runs.",
        "",
        "## Closeout search",
        "",
        f"The fifth method completed {close['completed']} of {close['attempts']} batches and accepted {close['changes']}. It starts from the fourth method’s verified schedule. A change that leaves the total or matched subtotal unchanged is discarded. The paired difference in ordinary board time versus capacity search was {close['board_increment']['median']:+.2f} seconds at the median and {close['board_increment']['high']:+.2f} at the maximum, including board delivery.",
        "",
        f"The solver considered {close['slots']:,} windows. The groups were disjoint within each pass. Changing the grouping between passes allows adjacent releases to exchange slots. A restricted optimum covers only the allowed moves within one window. No better vector means the solver excluded every strict cost decrease under the restrictions. In some windows the minimum possible release times already cost as much as the incumbent. A limit discards the entire batch. Where there were few possible release prices, the solver considered {close['price_vectors']:,} cheaper joint price vectors. Precedence and interval capacity alone ruled out {close['impossible']:,} of these.",
        "",
        "Each decrease below measures the incremental effect of one pass versus the preceding verified plan. Complete totals and matched partial subtotals stay separate. Only completed batches are included.",
        "",
        "|Pass|Price coverage|Lower / compared|Mean decrease|Largest decrease|",
        "|---:|---|---:|---:|---:|",
        *[
            f"|{p['step']}|{p['scope']}|{p['lower']}/{p['cases']}|{p['mean_decrease']:,.2f}|{p['max_decrease']:,}|"
            for p in close["passes"]
        ],
        "",
        "|Window result|Count|",
        "|---|---:|",
        *[f"|{k}|{v:,}|" for k, v in sorted(close["dispositions"].items())],
        "",
        f"Across completed batches, {close['moved']:,} bookings moved in time and {close['reassigned']:,} changed crew at the same time. Before applying experience tie-breaks, the closeout step retained {close['dispatch'].get('kept', 0):,} next-shift SOIs, changed {close['dispatch'].get('changed', 0):,}, removed {close['dispatch'].get('removed', 0):,} and added {close['dispatch'].get('added', 0):,} compared with capacity search. The final dispatch comparison below includes staffing.",
        "",
        "## Second starting order",
        "",
        f"The sixth method keeps the verified closeout plan while trying the unbuffered fleet order with the ordinary roster. It attempted {retry['attempts']} comparisons across {retry['slots']:,} additional windows. It accepted {decisions.get('accepted', 0)}, including {retry['costlier_winners']} from initially costlier schedules. It discarded {decisions.get('tie', 0)} ties and {decisions.get('more expensive', 0)} higher prices, skipped {decisions.get('duplicate', 0)} duplicate or unavailable starts and reached {decisions.get('search cutoff', 0) + decisions.get('not reached', 0)} limits. Its ordinary board time changed by {retry['board_increment']['median']:+.2f} seconds at the median and {retry['board_increment']['high']:+.2f} at the maximum against the first closeout method. Each path includes its own pull and display.",
        "",
        "The table lists every accepted second start. Start change compares the original proposal to the capacity winner. Final change compares the refined proposal to the fully verified first closeout plan. A partial row compares the same priced identities only. All proposals including losses and ties are in the paired evidence.",
        "",
        "|Source|Shift|Coverage|Start change|Final change|Second search s|Board change s|",
        "|---|---|---|---:|---:|---:|---:|",
        *(
            f"|{p['suite']}|{p['scene']}|{'Full' if p['full'] else 'Partial'} ({p['common']})|{p['initial_difference']:+,}|{p['accepted_difference']:+,}|{p['trial_s']:.2f}|{p['board_increment']:+.2f}|"
            for p in retry["pairs"]
            if p["decision"] == "accepted"
        ),
        "",
        "## Selection and limits",
        "",
        f"The selected policy changed mean modeled cost by {summary['full_change_pct']:+.2f}% versus baseline on {cost['cases']} fully priced cuts. The original resource relaxation put the maximum full gap at about {summary['max_gap_pct']:.2f}%. See the [separate integer certificates](FLEET_QUALITY.md) for tighter limits on the published results. Optimality at scale remains unproved.",
        "",
        f"Across the {summary['matched_shifts']} cuts there were {share['eligible']} eligible aircraft observations, {share['finished']} known finishes and {share['priced']} prices. The other {partial['cases']} cuts have no fleet total. A hold and an open part impact withhold two finishes on busy cuts. A later stop removes a third finish on correction cuts and a separate price clock is unconfirmed.",
        "",
        f"Of {share['assigned']:,} frozen SOI assignments, {share['protected']:,} were protected. There were {share['duties']:,} additional unscored inspection duties. Across plans, scheduled real SOIs per active credited day averaged between {summary['per_active_day']['low']:,.1f} and {summary['per_active_day']['high']:,.1f}, counting partial days. Peak daily placements ranged from {summary['peak_credited_jobs']['low']:,} to {summary['peak_credited_jobs']['high']:,} SOIs. The 600–1,200 reference band does not restrict the solver.",
        "",
        f"Across all six methods the two new sources exercised {summary['joint_duties']['witnessed']['SAME']} required same starts and {summary['joint_duties']['witnessed']['OVERLAP']} required overlaps. The joint staffing variant contributed {summary['joint_duties']['mixed_runs']} runs with mixed mechanic and specialist demands. Its station calendar restricted {summary['joint_duties']['restricted_runs']} of those runs. Each observation needs both tasks staffed. The available start grid puts both at the same time even for overlap.",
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

    def motion(t):
        return (
            " / ".join(
                str(t.get(k, 0)) for k in ("kept", "changed", "removed", "added")
            )
            if t is not None
            else "—"
        )

    evidence += [
        "",
        "## Dispatch stability and previous shift",
        "",
        "Each four-number cell counts SOIs **retained / changed / removed / added**. Changed means a different time or crew on the same SOI. Compare the selected plan with the control at the same cutoff, then with the prior forecast for the same window. Most projected SOIs changed between windows. Only the protected subset was guaranteed to carry forward. The final column credits the previous frozen list using exogenous completions at the new cutoff. These observations are fixed for every method and cannot measure how people would have executed alternative assignments.",
        "",
        "|Suite|Cut|Frozen / protected|vs control at same cutoff|vs earlier projection|Next window projection|Confirmed / previous frozen|",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for suite, values in summary["views"].items():
        for scene, x in values.items():
            past = x["previous"]
            earned = (
                f"{past['earned']} / {past['planned']}" if past is not None else "—"
            )
            evidence.append(
                f"|{suite}|{scene}|{x['assigned']} / {x['protected']}|{motion(x['compared_with_control'])}|{motion(x['churn'])}|{x['projected']}|{earned}|"
            )
    evidence += [
        "",
        "## Refresh and verified delivery",
        "",
        "The refresh replay on replication A matched the same selected method run on all seven source snapshots. Frozen plan, display, assignments, separate forecast, source identity, coverage, prices, crew outcomes and adjacent performance all matched. Times are elapsed seconds. In the failure scene the full mode performed its regular full pull. The incremental modes paid for the failed lookup, full rebuild and additional reconstruction.",
        "",
        "|Input mode|Median pull|Ordinary board median / max|Max forecast|Failure scene board|Initial board|Recovery board|",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mode, x in summary["controlled_refresh"].items():
        evidence.append(
            f"|{mode}|{x['pull']['median']:.2f}|{x['board']['median']:.2f} / {x['board']['high']:.2f}|{x['forecast']['high']:.2f}|{x['fallback']['high']:.2f}|{x['initial']['high']:.2f}|{x['recovery']['high']:.2f}|"
        )
    delivered = summary["delivery_summary"]
    evidence += [
        "",
        f"Use **{summary['refresh_choice']}** for this local workload. It had the lowest median time to a complete ordinary board among paths that reproduced all dispatch and forecast artifacts. The comparison above covers the selected method on replication A only. All six economic methods in the comparison used the same verified reuse pipeline.",
        "",
        f"In total, {delivered['ordinary']} ordinary paths out of {delivered['paths']} measured paths included {delivered['fallbacks']} forced in-cycle recoveries. The slowest ordinary board took {delivered['max_ordinary_s']:.2f} s and the slowest ordinary forecast took {delivered['max_forecast_s']:.2f} s. The remaining paths were cold starts and separate recovery cycles. Local timing gives no guarantee for live service or physical-device latency.",
        "",
        "Full reads every aircraft. Delta retrieves changed inputs and recomputes the derived data. Reuse checks cached derived data before using it. The same dispatch was required from all three. There are only five ordinary observations per path. Differences in elapsed time are descriptive.",
        "",
        "## Ordinary cycle timing",
        "",
        "Stage durations in seconds include the failed read and verified rebuild whenever the fallback was triggered. The final two columns follow a single slowest ordinary selected board across the seven workloads. Durations from different rows of the median or maximum column are not additive.",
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
        nargs=len(SUITES) + 1,
        metavar=tuple(s.upper() for s in SUITES) + ("REFRESH",),
        help="Read measured run directories in the order shown.",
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
