"""Read-only methods comparison for the synthetic fleet workspace.

Each study uses its own selected, verified release. Changing a cohort or
reference changes only the paired comparison, never the selected method.
"""

from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
from statistics import mean, median

from audit_fleet import METHODS, check
from fleet_decision import change, comparison
from fleet_evaluation import verified_results
from fleet_limits import join, summarize
from fleet_source import FRESH, SCENES, SUITES
from fleet_views import published_inputs
from workload import digest, encode

ROOT = Path(__file__).parent / "evidence"
COHORTS = ("all", "unseen", *SUITES)

# Use the same explanations in the browser, Ask FOCUS, HTTP and MCP.
APPROACHES = {
    "baseline": (
        "Frozen baseline",
        "Uses the original job ordering, penalty-rate priorities and crew packing as the reference.",
    ),
    "delay": (
        "Delay dispatch",
        "Estimates the cost of waiting from remaining work, critical paths and the next penalty tier. It also prioritizes work that other aircraft need.",
    ),
    "search": (
        "Bounded search",
        "Starts with the verified baseline and tests changes to aircraft order and qualified crew assignments around shared constraints.",
    ),
    "capacity": (
        "Capacity search",
        "Tests different orders for aircraft competing for the busiest trade. It checks the resulting assignments and recalculates every aircraft’s charge.",
    ),
    "closeout": (
        "Closeout search",
        "Reworks shared crew assignments around nearby aircraft finishes. It keeps a change only after checking the complete schedule and fleet cost.",
    ),
    "restart": (
        "Second start",
        "Tries improving the finish sequence from another verified crew and aircraft order when one is available. It keeps the better verified fleet result.",
    ),
}


def describe(s):
    return {
        "all": "All workloads",
        "unseen": "Unseen workloads",
        "development": "Development",
        "heldout": "Replication A",
        "stress": "Replication B",
    }.get(s, s.replace("_", " ").title())


@lru_cache(maxsize=2)
def study(*, published=False):
    """Only the API may reuse an identical, fully audited decision."""
    if published:
        data = published_inputs(ROOT, forward=False)
        if data is not None:
            return (
                [json.loads(data[s]) for s in SUITES],
                json.loads(data["decision"]),
                json.loads(data["evaluation"]),
            )

    def read(label):
        return json.loads((ROOT / f"fleet-{label}.json").read_bytes())

    docs = [read(s) for s in SUITES]
    verdict, summary = verified_results(docs, read("refresh"))
    check(verdict == read("decision"), "Selection does not match its source studies")
    check(summary == read("evaluation"), "Delivery does not match its source studies")
    return docs, verdict, summary


def checked_limits(docs, verdict, proofs, published, *, forward=False):
    """Bind displayed values to the published offline check.

    The expensive proof from raw calendars and integer prices runs separately
    in fleet_quality.py. Check the full set's fingerprint, all receipt joins,
    and the rendered table before using an individual row.
    """
    from fleet_quality import TRADE, table

    index = {}
    suites = [doc["suite"] for doc in docs]
    check(
        len(suites) == len(set(suites)) == len(proofs)
        and set(suites) == set(verdict["reports"]),
        "Incomplete offline certificate set",
    )
    method = verdict["selected"]
    for doc, proof in zip(docs, proofs, strict=True):
        suite = doc["suite"]
        check(
            proof["suite"] == suite
            and proof["method"] == method
            and proof["trade"] == TRADE
            and digest(encode(doc)) == proof["receipts"] == verdict["reports"][suite],
            "Offline certificate from a different study",
        )
        records = join(doc["rows"], method, proof["items"])
        index.update({(suite, k): v for k, v in records.items()})
    check(
        table(proofs, forward=forward) == published,
        "Offline certificate differs from the published check",
    )
    return index, digest(encode(proofs))


@lru_cache(maxsize=1)
def published_limits():
    docs, verdict, _ = study(published=True)
    return checked_limits(
        docs,
        verdict,
        [json.loads((ROOT / f"fleet-prices-{s}.json").read_bytes()) for s in SUITES],
        (ROOT.parent / "FLEET_QUALITY.md").read_bytes().decode("utf-8"),
    )


@lru_cache(maxsize=2)
def projected_study(*, published=False):
    """A forward comparison must have the complete registered study and proofs."""
    from forward_decision import ROOT as home, read, report

    data = published_inputs(home, forward=True) if published else None
    if data is None:
        docs, refresh = read(home)
        verdict = report(docs, refresh)
        check(
            verdict == json.loads((home / "decision.json").read_bytes()),
            "Changed ECD study",
        )
    else:
        docs = [json.loads(data[s]) for s in SUITES]
        verdict = json.loads(data["decision"])
    quality = checked_limits(
        docs,
        verdict,
        [json.loads((home / f"prices-{s}.json").read_bytes()) for s in SUITES],
        (home.parent.parent / "FORWARD_QUALITY.md").read_bytes().decode("utf-8"),
        forward=True,
    )
    return docs, verdict, quality


def aggregate(items, reference, method):
    rows = [g[method] for g in items]
    ordinary = [r for r in rows if r["ordinary"]]
    full = [r["penalty"] for r in rows if r["penalty"] is not None]
    check(
        ordinary and full and all(r["verified"] for r in rows),
        "Incomplete method results",
    )
    rates = {}
    for key in ("critical", "development"):
        total = Counter()
        for r in rows:
            total.update(r["crew"][key])
        rates[key] = {
            k: total[k] for k in ("opportunities", "before", "satisfied", "changed")
        }
    churn = Counter()
    for r in rows:
        if r["churn"] is not None:
            churn.update(r["churn"])
    return dict(
        method=method,
        name=APPROACHES[method][0],
        approach=APPROACHES[method][1],
        mean=round(mean(full), 2),
        **comparison(reference, method, items),
        verified=len(rows),
        limited=sum(r["status"] == "LIMIT" for r in rows),
        ordinary=len(ordinary),
        passed=sum(r["within_900s"] is True for r in ordinary),
        board_median=round(median(r["board_s"] for r in ordinary), 5),
        board_max=max(r["board_s"] for r in ordinary),
        forecast_max=max(r["forecast_s"] for r in ordinary),
        # Most ECD workloads exercise only the heavy and correction cuts.
        # A missing timing is distinct from either a pass or a zero.
        fallback_max=max(
            (r["board_s"] for r in ordinary if r["inputs"]["fallback"]), default=None
        ),
        initial_max=max(
            (r["board_s"] for r in rows if r["scene"] == "initial"), default=None
        ),
        recovery_max=max(
            (r["board_s"] for r in rows if r["scene"] == "recovery"), default=None
        ),
        churn={k: churn[k] for k in ("kept", "changed", "removed", "added")},
        **rates,
    )


def contributors(before, after, priced):
    """Largest increase, largest decrease and the exact remaining change."""
    by_name = {a: after["prices"][a] - before["prices"][a] for a in priced}
    picks = []
    for direction in (1, -1):
        names = (a for a, delta in by_name.items() if direction * delta > 0)
        key = min(names, key=lambda a: (-abs(by_name[a]), a), default=None)
        if key is None:
            continue
        delta = by_name.pop(key)
        minutes = after["finishes"][key] - before["finishes"][key]
        # Prices from a shared nondecreasing curve at a fixed cutoff.
        check(delta * minutes > 0, "Finish movement inconsistent with tariff")
        picks.append(
            dict(
                aircraft=key,
                minutes=minutes,
                before=before["prices"][key],
                after=after["prices"][key],
                change=delta,
            )
        )
    return dict(
        largest=picks, other_priced=len(by_name), other_change=sum(by_name.values())
    )


def pair(suite, g, selected, reference):
    before, after = g[reference], g[selected]
    total, partial = change(before, after)
    priced = after["known_priced"]
    individual = [after["prices"][a] - before["prices"][a] for a in priced]
    check(
        sum(individual) == (total if total is not None else partial),
        "Paired aircraft prices do not reconcile",
    )
    return dict(
        suite=suite,
        scene=after["scene"],
        cutoff=after["cutoff"],
        eligible=len(after["finishes"]),
        finished=len(after["known_finished"]),
        priced=len(priced),
        unknown_finish=sorted(set(after["finishes"]) - set(after["known_finished"])),
        unknown_price=sorted(set(after["known_finished"]) - set(priced)),
        lower=sum(x < 0 for x in individual),
        higher=sum(x > 0 for x in individual),
        decreases=sum(x for x in individual if x < 0),
        increases=sum(x for x in individual if x > 0),
        contributors=contributors(before, after, priced),
        reference=before["penalty"],
        selected=after["penalty"],
        total_change=total,
        reference_subtotal=before["subtotal"],
        selected_subtotal=after["subtotal"],
        partial_change=partial,
        blocked=sum(after["blocked"].values()),
        protected=after["protected"],
        ordinary=after["ordinary"],
        fallback=after["inputs"]["fallback"],
        board_s=after["board_s"],
        forecast_s=after["forecast_s"],
        plan_id=after["plan_id"],
        revision=after["inputs"]["normalized"],
    )


def compare(docs, selected, cohort, against, *, forward=False):
    if cohort not in COHORTS or against not in METHODS:
        raise ValueError("Unknown study cohort or reference method")
    selected_docs = [
        d
        for d in docs
        if cohort == "all"
        or d["suite"] == cohort
        or cohort == "unseen"
        and d["suite"] in FRESH
    ]
    check(selected_docs, "No measurements for this cohort")
    pairs = []
    groups = []
    for doc in selected_docs:
        cuts = SCENES if not forward or doc["suite"] == "heldout" else ("busy", "late")
        check(
            (doc.get("scenario") == "synthetic-arrival-outlook") == forward,
            "Mismatched study timeline",
        )
        if forward:
            check(list(cuts) == doc["scenes"], "Mismatched ECD calendar")
        check(
            len(doc["rows"]) == len(cuts) * len(METHODS),
            "Incomplete or duplicate measurements",
        )
        for cut in cuts:
            g = {r["method"]: r for r in doc["rows"] if r["scene"] == cut}
            check(set(g) == set(METHODS), "Missing method")
            result = pair(doc["suite"], g, selected, against)
            if forward:
                row = g[selected]
                a = row["availability"]
                result.update(
                    availability_revision=row["availability_id"],
                    open=row["inputs"]["open"],
                    placed=row["placed"],
                    conditional=a["conditional_sois"],
                    frozen=row["next_shift"],
                    capped=sum(p["capped"] for p in a["parts"]),
                    overdue=sum(p["overdue"] for p in a["parts"]),
                )
            pairs.append(result)
            groups.append(g)
    return dict(
        cohort=cohort,
        against=against,
        cases=pairs,
        methods=[aggregate(groups, against, m) for m in METHODS],
    )


def selection_reason(docs, verdict):
    """Explain the fixed promotion decision even when the user filters cases."""
    selected = verdict["selected"]
    table = verdict["table"]

    def score(before, after, suites):
        groups = [
            {r["method"]: r for r in d["rows"] if r["scene"] == scene}
            for d in docs
            if d["suite"] in suites
            for scene in d.get("scenes", SCENES)
        ]
        return comparison(before, after, groups)["full"]

    def describe_wins(before, after):
        # The incumbent depends on the stage of the experiment. Use full totals
        # only for advancement and keep unknown prices outside these counts.
        dev = score(before, after, {"development"})
        fresh = score(before, after, FRESH)
        total = dev["cases"] + fresh["cases"]
        if total and dev["ties"] + fresh["ties"] == total:
            return (
                f"{APPROACHES[after][0]} tied {APPROACHES[before][0]} on all "
                f"{total} fully priced development and unseen cases."
            )

        def portion(summary, cohort):
            if summary["wins"] == summary["cases"] == 1:
                return "the " + cohort + " case"
            if summary["wins"] == summary["cases"] == 2:
                return "both " + cohort + " cases"
            return f"{summary['wins']} of {summary['cases']} {cohort} cases"

        return (
            f"{APPROACHES[after][0]} beat {APPROACHES[before][0]} in "
            f"{portion(dev, 'development')} and {portion(fresh, 'unseen')} "
            "with known fleet costs."
        )

    prior = table[selected].get("challenge")
    reason = (
        describe_wins(prior["incumbent"], selected)
        if prior
        else "No challenger cleared the requirements to replace the frozen baseline."
    )
    least = min(table, key=lambda k: table[k]["full_mean"])
    if table[least]["full_mean"] < table[selected]["full_mean"]:
        reduction = table[selected]["full_mean"] - table[least]["full_mean"]
        cases = table[selected]["all_cases"]["full"]["cases"]
        reason += (
            f" {APPROACHES[least][0]} averaged {reduction:,.2f} fewer units across "
            f"all {cases} fully priced cutoffs. {describe_wins(selected, least)} "
            "A switch requires a win in each group."
        )
    return reason


def results(*, cohort="all", against="baseline", timeline="control"):
    if cohort not in COHORTS or against not in METHODS:
        raise ValueError("Unknown study cohort or reference method")
    if timeline not in ("outlook", "control"):
        raise ValueError("Select one measured timeline")
    from fleet_release import verified_read

    return verified_read(_results_with_evidence, cohort, against, timeline)


def _results_with_evidence(cohort, against, timeline):
    identity = dict(timeline=timeline)
    if timeline == "outlook":
        docs, verdict, (index, revision) = projected_study(published=True)
        method = verdict["selected"]
        identity.update(
            scenario="synthetic-arrival-outlook",
            availability_revision=digest(
                encode(
                    [
                        (d["suite"], r["scene"], r["availability_id"])
                        for d in docs
                        for r in d["rows"]
                        if r["method"] == method
                    ]
                )
            ),
        )
        refresh = verdict["refresh"]
        refresh_choice = verdict["refresh_choice"]
    else:
        docs, verdict, summary = study(published=True)
        method = verdict["selected"]
        refresh = summary["controlled_refresh"]
        refresh_choice = summary["refresh_choice"]
        index, revision = published_limits()
    comparison = compare(docs, method, cohort, against, forward=timeline == "outlook")
    for case in comparison["cases"]:
        case["quality"] = index[case["suite"], case["scene"]].copy()
    bounds = summarize([row["quality"] for row in comparison["cases"]])
    return dict(
        synthetic=True,
        **identity,
        method=method,
        label=verdict["label"],
        selection_reason=selection_reason(docs, verdict),
        revision=digest(encode(verdict)),
        implementation=verdict["implementation"],
        commit=docs[0]["git"],
        limit=docs[0]["budget"]["limit_s"],
        options=[dict(key=k, title=describe(k), unseen=k in FRESH) for k in COHORTS],
        **comparison,
        bounds=dict(**bounds, revision=revision),
        refresh_suite="heldout",
        refresh_choice=refresh_choice,
        refresh=[
            dict(
                mode=k,
                ordinary=v["cycles"],
                fallbacks=v["fallbacks"],
                pull_median=v["pull"]["median"],
                board_median=v["board"]["median"],
                board_max=v["board"]["high"],
                forecast_max=v["forecast"]["high"],
                failure_board=v["fallback"]["high"],
            )
            for k, v in refresh.items()
        ],
    )
