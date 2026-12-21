"""Read-only methods comparison for the synthetic fleet workspace.

The active schedule comes exclusively from fleet_release. Changing a cohort
or reference changes only the paired comparison, never the selected method.
"""

from collections import Counter
from functools import lru_cache
import json
from pathlib import Path
from statistics import mean, median

from audit_fleet import METHODS, check
from fleet_decision import change, comparison, decision
from fleet_evaluation import evaluate
from fleet_limits import join, summarize
from fleet_source import FRESH, SCENES, SUITES
from workload import digest, encode

ROOT = Path(__file__).parent / "evidence"
COHORTS = ("all", "unseen", *SUITES)


def describe(s):
    return {
        "all": "All workloads",
        "unseen": "Unseen workloads",
        "development": "Development",
        "heldout": "Replication A",
        "stress": "Replication B",
    }.get(s, s.replace("_", " ").title())


@lru_cache(maxsize=1)
def study():
    """Recompute the gate and reconcile refresh receipts before showing results."""

    def read(label):
        return json.loads((ROOT / f"fleet-{label}.json").read_bytes())

    docs = [read(s) for s in SUITES]
    verdict = decision(docs)
    check(verdict == read("decision"), "Selection does not match its source studies")
    summary = evaluate(docs, read("refresh"))
    check(summary == read("evaluation"), "Delivery does not match its source studies")
    return docs, verdict, summary


def checked_limits(docs, verdict, proofs, published):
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
        table(proofs) == published,
        "Offline certificate differs from the published check",
    )
    return index, digest(encode(proofs))


@lru_cache(maxsize=1)
def published_limits():
    docs, verdict, _ = study()
    return checked_limits(
        docs,
        verdict,
        [json.loads((ROOT / f"fleet-prices-{s}.json").read_bytes()) for s in SUITES],
        (ROOT.parent / "FLEET_QUALITY.md").read_bytes().decode("utf-8"),
    )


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
        mean=round(mean(full), 2),
        **comparison(reference, method, items),
        verified=len(rows),
        limited=sum(r["status"] == "LIMIT" for r in rows),
        ordinary=len(ordinary),
        passed=sum(r["within_900s"] is True for r in ordinary),
        board_median=round(median(r["board_s"] for r in ordinary), 5),
        board_max=max(r["board_s"] for r in ordinary),
        forecast_max=max(r["forecast_s"] for r in ordinary),
        fallback_max=max(r["board_s"] for r in ordinary if r["inputs"]["fallback"]),
        initial_max=max(r["board_s"] for r in rows if r["scene"] == "initial"),
        recovery_max=max(r["board_s"] for r in rows if r["scene"] == "recovery"),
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


def compare(docs, selected, cohort, against):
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
        for cut in SCENES:
            g = {r["method"]: r for r in doc["rows"] if r["scene"] == cut}
            check(set(g) == set(METHODS), "Missing method")
            pairs.append(pair(doc["suite"], g, selected, against))
            groups.append(g)
    return dict(
        cohort=cohort,
        against=against,
        cases=pairs,
        methods=[aggregate(groups, against, m) for m in METHODS],
    )


def results(*, cohort="all", against="baseline"):
    if cohort not in COHORTS or against not in METHODS:
        raise ValueError("Unknown study cohort or reference method")
    docs, verdict, summary = study()
    method = verdict["selected"]
    refresh = summary["controlled_refresh"]
    index, revision = published_limits()
    comparison = compare(docs, method, cohort, against)
    for case in comparison["cases"]:
        case["quality"] = index[case["suite"], case["scene"]].copy()
    bounds = summarize([row["quality"] for row in comparison["cases"]])
    return dict(
        synthetic=True,
        method=method,
        label=verdict["label"],
        revision=digest(encode(verdict)),
        implementation=verdict["implementation"],
        commit=docs[0]["git"],
        limit=docs[0]["budget"]["limit_s"],
        options=[dict(key=k, title=describe(k), unseen=k in FRESH) for k in COHORTS],
        **comparison,
        bounds=dict(**bounds, revision=revision),
        refresh_suite="heldout",
        refresh_choice=summary["refresh_choice"],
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
