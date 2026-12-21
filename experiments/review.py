"""Reconcile development trials against the four-arm capacity study.

Read saved evidence only. Original wall time is descriptive. No solver, new
fixtures or generated calendars are needed to reproduce these tables.
"""

import argparse
from collections import defaultdict
import json
from math import isfinite
from pathlib import Path
from statistics import median

from experiments.solver_comparison import SAMPLES
from workload import SCENES

ROOT = Path(__file__).resolve().parent.parent / "evidence"
CONTROLS = ROOT / "second-study" / "fleet-development.json"
MODELS = (("windows", "cp-sat"), ("windows-lp", "cp-sat-lp"))
VARIANTS = {
    "base3": ("Three passes", 30, 2, 1, 3),
    "tight3": ("Propagate full intervals", 30, 2, 1, 3),
    "balanced3": ("Add balance equations", 30, 2, 1, 3),
    "domain3": ("Prune complete domains", 30, 2, 1, 3),
    "long3": ("Longer windows", 36, 2, 1, 3),
    "advance": ("Advance selected chains", 30, 2, 1, 3),
    "r2-16": ("One release, larger moves", 16, 1, 2, 2),
    "r2-24": ("Two releases, larger moves", 24, 2, 2, 2),
    "domain-r2": ("Larger moves with domain cuts", 24, 2, 2, 2),
}


def read(label):
    return [
        json.loads(line)
        for line in (ROOT / f"fleet-{label}.jsonl").read_bytes().splitlines()
    ]


def require(condition):
    if not condition:
        raise ValueError("Inconsistent or unmatched development experiment")


def controls(path):
    doc = json.loads(path.read_bytes())
    require(doc["suite"] == "development" and doc["size"] == 50000)
    base = {r["scene"]: r for r in doc["rows"] if r["method"] == "capacity"}
    require(set(base) == set(SCENES))
    return base


def matched(delta, difference, full):
    return (
        delta["comparable"] is True
        and delta["covered_change"] == difference
        and delta["total_change"] == (difference if full else None)
        and not any(
            delta[k]
            for k in (
                "gained_price",
                "lost_price",
                "gained_finish",
                "lost_finish",
                "newly_blocked",
            )
        )
    )


def engines(rows, other, base, fingerprints, proofs):
    require(len(rows) == 4 * len(SAMPLES))
    buckets = {"highs": [], other: []}
    for i, r in enumerate(rows):
        scene, lo, hi, radius = SAMPLES[i // 4]
        repeat = (i // 2) % 2
        window = r["window"]
        known = base[scene]
        full = known["penalty"] is not None
        name = other if (i // 4 + repeat + i % 2) % 2 else "highs"
        require(
            r["engine"] == name
            and r["case"] == i // 4
            and r["repeat"] == repeat
            and r["verified"] is True
            and r["source"] == known["forecast"]
            and r["undo"] == known["crew_id"]
            and r["scene"] == scene
            and (window["lo"], window["hi"], r["radius"]) == (lo, hi, radius)
            and r["setup"]
            == dict(
                workers=1,
                seconds_limit=20,
                work_limit=5000,
                scipy="1.17.0",
                ortools="9.15.6755",
            )
            and r["status"] == window["status"]
            and r["status"] in ("LIMIT", "RESTRICTED_OPTIMUM")
            and len(r["fingerprint"]) == 1
            and len(r["fingerprint"][0]) == 64
            and fingerprints.setdefault(i // 4, r["fingerprint"]) == r["fingerprint"]
            and isfinite(r["seconds"])
            and 0 <= window["seconds"] <= r["seconds"] + 0.00001
            and 0 <= window["nodes"] <= 5000
            and r["changed"] == window["changed"] >= r["moved"] >= 0
            and r["covered_decrease"]
            == window["improvement"]
            == known["subtotal"] - r["subtotal"]
            and r["full_decrease"] == (r["covered_decrease"] if full else None)
            and r["total"] == (r["subtotal"] if full else None)
        )
        if r["status"] == "LIMIT":
            require(r["changed"] == r["covered_decrease"] == 0)
        else:
            value = (r["covered_decrease"], r["moved"])
            require(min(value) > 0 and proofs.setdefault(i // 4, value) == value)
        buckets[name].append(r)
    return buckets


def settings(key, rows, base):
    title, width, group, radius, steps = VARIANTS[key]
    result = []
    worst = max(s["seconds"] for r in rows for s in r["slices"])
    for scene in ("initial", "busy", "removal"):
        known = base[scene]
        current = known["subtotal"]
        part = [r for r in rows if r["scene"] == scene]
        require(1 <= len(part) <= steps)
        for i, r in enumerate(part):
            require(
                (r["width"], r["group"], r["radius"], r["pass_number"], r["offset"])
                == (width, group, radius, i + 1, i % group)
                and r["tight"]
                == (key in ("tight3", "balanced3", "long3", "advance", "r2-24"))
                and r["balanced"] == (key == "balanced3")
                and bool(r.get("domains")) == (key in ("domain3", "domain-r2"))
                and bool(r.get("advance")) == (key == "advance")
                and r["starting_forecast"] == known["forecast"]
                and r["undo_preference"] == known["crew_id"]
                and r["seconds_cap"] == 20
                and r["before"] == current >= r["after_subtotal"]
                and matched(
                    r["delta"],
                    r["after_subtotal"] - current,
                    known["penalty"] is not None,
                )
                and r["total"]
                == (r["after_subtotal"] if known["penalty"] is not None else None)
            )
            if r["status"] == "LIMIT":
                require(
                    i + 1 == len(part)
                    and r["after_subtotal"] == current
                    and r["slices"][-1]["status"] == "LIMIT"
                )
            else:
                require(
                    r["status"] == "COMPLETE"
                    and current - r["after_subtotal"]
                    == sum(s["improvement"] for s in r["slices"])
                )
            current = r["after_subtotal"]
        if part[-1]["status"] == "LIMIT":
            result.append("Limit")
        else:
            require(len(part) == steps)
            result.append(f"{known['subtotal'] - current:,}")
    require(all(r["scene"] in ("initial", "busy", "removal") for r in rows))
    return f"|[{title}](evidence/fleet-closeout-{key}.jsonl)|{width} / {group} / {radius}|{steps}|{'|'.join(result)}|{worst:.2f}|"


def restarts(rows, base):
    grouped = defaultdict(dict)
    require(len(rows) == 20)
    for r in rows:
        control = base[r["scene"]]
        trial = next(t for t in control["trials"] if t["name"] == r["starting"])
        full = control["penalty"] is not None
        candidates = grouped[r["scene"]]
        require(
            r["status"] == "COMPLETE"
            and r["source"] == control["forecast"]
            and r["starting"] not in candidates
            and r["control"] == control["subtotal"]
            and r["prior"] == trial["subtotal"]
            and r["total"] == (r["final"] if full else None)
            and matched(r["delta"], r["final"] - r["control"], full)
            and len(r["passes"]) == 3
            and r["index"] == len(candidates)
            and all(p["before"] == p["best"] for p in r["permutations"])
        )
        current = r["prior"]
        for p in r["passes"]:
            require(
                current >= p["subtotal"]
                and p["total"] == (p["subtotal"] if full else None)
            )
            current = p["subtotal"]
        require(current == r["final"])
        candidates[r["starting"]] = r
    lines = []
    for scene in SCENES:
        candidates = grouped[scene]
        source = base[scene]["selected"]
        require(set(candidates) == {source, "scarce-roster", "capacity-0-roster"})
        winner = candidates[source]
        require(winner["index"] == 0)
        extra = candidates["capacity-0-roster"]
        first = winner["final"]
        start = (
            f"{extra['prior'] - winner['prior']:+,}"
            if source != extra["starting"]
            else "Same"
        )
        difference = (
            f"{extra['final'] - first:+,}" if source != extra["starting"] else "Same"
        )
        scope = "Partial" if winner["total"] is None else "Full"
        lines.append(
            f"|{scene}|{scope} ({len(base[scene]['known_priced'])})|{first:,}|{start}|{difference}|{candidates['scarce-roster']['final'] - first:+,}|"
        )
    return lines


def report(path=CONTROLS):
    base = controls(path)
    models, proofs = {}, {}
    lines = [
        "# Choosing the search method on development data",
        "",
        "All costs use the same synthetic fleet at the same cutoff. Each screen starts from [the verified four-method study](evidence/second-study/README.md) before its crew preference pass. It cannot establish a delivery time or promote a method. See the [end-to-end decision](FLEET_DECISION.md) for those checks.",
        "",
        "## Integer engine",
        "",
        "Eight fixed bottleneck windows ran twice per setting. Within each pair the engines received the identical integer matrix with the same bounds and objective. They ran in opposite orders on the two repetitions. Each received one worker and a 20-second solver allowance. A secondary cap of 5,000 applies to MIP nodes or conflicts. These units differ. Elapsed time includes setup and verification. An unproved result keeps the prior plan.",
        "",
        "|Run|Engine|Restricted optima|Limits|Radius one proved|Radius two proved|Median elapsed s|Maximum elapsed s|",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, other in MODELS:
        buckets = engines(read("solver-" + name), other, base, models, proofs)
        run = "Default" if name == "windows" else "Full CP linearization"
        for engine, items in buckets.items():
            hit = [x for x in items if x["status"] == "RESTRICTED_OPTIMUM"]
            elapsed = [x["seconds"] for x in items]
            lines.append(
                f"|[{run}](evidence/fleet-solver-{name}.jsonl)|{engine}|{len(hit)} / {len(items)}|{len(items) - len(hit)}|{sum(x['radius'] == 1 for x in hit)} / 12|{sum(x['radius'] == 2 for x in hit)} / 4|{median(elapsed):.3f}|{max(elapsed):.3f}|"
            )
    require(len(proofs) == len(models) == len(SAMPLES))
    lines += [
        "",
        "HiGHS through SciPy 1.17.0 completed every radius-one window and had the lower median in both comparisons. Increasing linearization in OR-Tools 9.15.6755 improved CP-SAT completion rates. Whenever two runs proved a restricted optimum, they agreed on fleet price and count of changes in time. This conclusion applies to these models on this host.",
        "",
        "## Window design",
        "",
        "Positive values below are decreases from the capacity schedule. Busy covers the identical priced subset and has an unknown total. Sizes are in grid positions, distinct release times per group and maximum displacement in positions. The last column includes setup. The larger radius reached a limit twice. Wider windows and the extra equations did not improve the three primary cutoffs. The full-interval filter kept the same cost with shorter worst-window time than the initial three-pass model.",
        "",
        "|Setting|Width / group / radius|Passes|Initial decrease|Busy subtotal decrease|Removal decrease|Longest window s|",
        "|---|---:|---:|---:|---:|---:|---:|",
        *(settings(key, read("closeout-" + key), base) for key in VARIANTS),
        "",
        "## Second starting order",
        "",
        "Each start went through three passes. Start change compares the unbuffered roster to the original capacity winner. The last two columns compare each refined alternative against the refined capacity winner. Negative changes are lower costs. The unbuffered start won once on a complete forecast and once on a matched subtotal. It qualified for a separate timed challenge. The other roster lost on every cutoff. [All 20 proposals](evidence/fleet-closeout-restart.jsonl) include their prices and coverage.",
        "",
        "|Cutoff|Scope|First refined cost|Unbuffered start change|Unbuffered final change|Other roster final change|",
        "|---|---|---:|---:|---:|---:|",
        *restarts(read("closeout-restart"), base),
        "",
        "Reconcile all tables with `PYTHONPATH=. python experiments/review.py | cmp - ENGINE_DECISION.md`. [Experiment commands and restrictions](CLOSEOUT.md#reproduce-the-development-checks).",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--controls", default=CONTROLS, type=Path)
    print(report(cli.parse_args().controls), end="")
