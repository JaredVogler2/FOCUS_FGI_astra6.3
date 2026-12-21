"""Report gaps to independently enumerated optima without mixing coverage."""

import json
from pathlib import Path
from statistics import mean

from fleet_cases import reversal, six_aircraft
from fleet_search import METHODS
from planner import decode
from verify import verify


HOME = Path(__file__).with_name("evidence")
TIER = (
    "baseline",
    "delay_raw",
    "bounded_without_oracle",
    "capacity_without_oracle",
    "closeout_without_oracle",
    "restart_without_oracle",
)
COUPLED = (
    "baseline",
    "delay",
    "without_enumeration",
    "capacity_without_enumeration",
    "closeout_without_enumeration",
    "restart_without_enumeration",
)
PANELS = (
    (
        "Tiered",
        "small",
        TIER,
        (
            ("dev", 0, 10),
            ("heldout", 210, 20),
            ("challenge", 231, 20),
            ("validation", 451, 20),
        ),
    ),
    (
        "Coupled",
        "coupled",
        COUPLED,
        (
            ("dev", 91, 8),
            ("held", 1101, 24),
            ("challenge", 3001, 24),
            ("validation", 4001, 24),
        ),
    ),
    ("Shared turns", "turns", METHODS, (("dev", 711, 12), ("validation", 5301, 40))),
)


def require(condition):
    if not condition:
        raise ValueError("Unreconciled small-instance evidence")


def read(label):
    return json.loads((HOME / f"fleet-{label}.json").read_bytes())


def inputs(tag, arm_names, run, first, size):
    saved = read(f"{tag}-{run}")
    seeds = list(range(first, first + size))
    if tag == "small":
        require(saved[:5] == read("small-dev")[:5])
        data = saved[5:]
        require([r["case"] for r in data] == [f"tiered-{i}" for i in seeds])
    else:
        data = saved["rows"]
        require([r["seed"] for r in data] == seeds)
    return values(data, arm_names, tag == "small")


def values(data, names, tier):
    """Each paired gap uses the same names as its own oracle."""
    output = {}
    for r in data:
        full = r["optimum"] is not None
        require(full if tier else full == (r["seed"] % 4 != 0))
        require(
            r["status"] == ("OPTIMAL" if full else "EXHAUSTED_WITH_UNKNOWNS")
            and (r["leaves"] == 720 if tier else r["feasible"] > 0)
            and (not full or r["optimum"] == r["covered_optimum"])
        )
        if not tier:
            require(0 <= r["resource_bound"] <= r["covered_optimum"])
        group = output.setdefault("full" if full else "same priced names", [])
        gaps = []
        for method in names:
            item = r["results"][method]
            if not tier:
                require(
                    item["comparable"] is True
                    and item["verified"] is True
                    and item["status"] in ("VERIFIED", "OPTIMAL")
                    and not any(
                        item[k]
                        for k in (
                            "lost_price",
                            "lost_finish",
                            "gained_finish",
                            "gained_price",
                        )
                    )
                )
            difference = item["subtotal"] - r["covered_optimum"]
            require(
                type(difference) is int
                and difference >= 0
                and item["total"] == (item["subtotal"] if full else None)
                and item["gap" if tier else "full_gap"]
                == (difference if full else None)
                and (tier or item["covered_gap"] == difference)
            )
            gaps.append(difference)
        group.append(gaps)
    return output


def economics():
    rows = []
    for label, case, suffix in [
        ("Six aircraft", six_aircraft(), "CDEF"),
        ("B becomes expensive sooner", reversal(), ""),
        ("A becomes expensive sooner", reversal(True), ""),
    ]:
        both = []
        for head in ("AB", "BA"):
            p = decode(case, head + suffix)
            verify(case, p)
            both.append(p)
        a, b = both
        delta = {k: b.penalties[k] - a.penalties[k] for k in a.penalties}
        require(all(v == 0 for k, v in delta.items() if k not in ("A", "B")))
        rows.append(
            f"|{label}|{a.total:,}|{b.total:,}|{delta['A']:+,}|{delta['B']:+,}|{b.total - a.total:+,}|{'A' if a.total < b.total else 'B'}|"
        )
    return rows


def report():
    header = [
        "# Checking the fleet objective against exact solutions",
        "",
        "The [small oracle](fleet_oracle.py) enumerates admissible starts and qualified crew assignments. It independently verifies each complete physical candidate. This study uses the minimum cost after exhaustive search. When an aircraft is blocked, the total and its gap remain unknown. A covered minimum applies only to the same aircraft with known finishes and prices.",
        "",
        "## Which aircraft should go first?",
        "",
        "Move B ahead of A while holding the other jobs fixed. The signed change is the sum of the changes on all aircraft. Below, a negative number favors B first. The two paired cases have identical resources, precedence and available times. Only their second penalty tiers change.",
        "",
        "|Synthetic case|A then B|B then A|Change on A|Change on B|Fleet change|Best first|",
        "|---|---:|---:|---:|---:|---:|---|",
        *economics(),
        "",
        "The [five fixed controls](evidence/oracle.json) include the reconstructed six-aircraft counterexample with 720 feasible orders. Both shared-resource controls have two legal complete assignments of the placeable work. Adding one aircraft with no part receipt leaves 2,385 on the priced subset and withholds the total.",
        "",
        "## Gaps to exhaustive search",
        "",
        "Each cell gives **matches / largest gap** in synthetic units. The number of cases is the denominator for every method on that row. Lower gaps are better. Missing outcomes, unequal identities and unfinished enumeration are rejected before a gap is computed. Repeated fixed controls are excluded.",
        "",
        "|Family|Draw|Coverage|Cases|Baseline|Delay|Bounded|Capacity|Closeout|Second start|",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    detail = []
    for label, tag, arms, panels in PANELS:
        for run, start, size in panels:
            for coverage, gaps in inputs(tag, arms, run, start, size).items():
                link = f"[{run}](evidence/fleet-{tag}-{run}.json)"
                scores = [
                    "%d / %s" % (a.count(0), f"{max(a):,}")
                    for a in zip(*gaps, strict=True)
                ]
                header.append(
                    f"|{label}|{link}|{coverage}|{len(gaps)}|{'|'.join(scores)}|"
                )
                if run == "validation":
                    avg = "|".join(f"{mean(g):,.1f}" for g in zip(*gaps, strict=True))
                    detail.append(f"|{label}|{coverage}|{len(gaps)}|{avg}|")
    return (
        "\n".join(
            [
                *header,
                "",
                "The delay column for tiered draws uses the raw dispatch order before the incumbent comparison. The bounded, capacity and two closeout searches have the enumeration shortcut disabled for tiered and coupled fixtures. Shared turns always exceed the built-in enumeration limits. Each row compares a fixed set of draws. Validation was set aside for the six-method study. The earlier draws are development or replication cases.",
                "",
                "## Mean gap on the new validation draws",
                "",
                "|Family|Coverage|Cases|Baseline|Delay|Bounded|Capacity|Closeout|Second start|",
                "|---|---|---:|---:|---:|---:|---:|---:|---:|",
                *detail,
                "",
                "Tiered draws vary marginal prices and handoff lags on a common certified resource. Coupled draws include a protected last turn, cross-aircraft work, an outside booking, task credentials, a shared fixture and a quality check. The small coupled control can itself try all aircraft permutations.",
                "",
                "The shared-turn draws have six work slots, two inspections using a common gauge and a named protected booking. Each inspection depends on work on two aircraft. Every fourth draw adds a seventh aircraft without parts. In the [initial one-pass test](evidence/fleet-turns-local.json) the limited neighborhood missed every development minimum. Allowing all placements on these compact calendars closed the gap. This does not establish optimality for a 50,000-job schedule.",
                "",
                "Recreate these tables with `python fleet_examples.py | cmp - FLEET_EXAMPLES.md`. [Run the experiments](FLEET_SEARCH.md#reproduce-the-experiment) or [compare the full-size methods](FLEET_DECISION.md).",
            ]
        )
        + "\n"
    )


if __name__ == "__main__":
    print(report(), end="")
