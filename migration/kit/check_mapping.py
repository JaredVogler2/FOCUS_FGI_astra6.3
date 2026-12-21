"""Check a private copy of the FGI mapping worksheet without sending data anywhere.

Evidence presence only. The output contains public field names, counts and
fixed issue descriptions. It never includes private bindings or approval text.
Use the catalog.csv shipped with the same release. No database or agent calls.
"""

import argparse
from collections import Counter, defaultdict, deque
import csv
from datetime import date
import json
from pathlib import Path
import sys


CATALOG = Path(__file__).with_name("catalog.csv")
COLUMNS = """mapping_id engine catalog schema_name object_name source_columns
source_grain business_key join_rule units_timezone null_rule effective_at
recorded_at correction_policy transform_version query_reference freshness_limit
security_class owner profile_evidence test_reference decision approved_by
approval_date exception""".split()
BASIC = """contract field suggested_table_name layer domain type intent
grain join check search source""".split()
COMMON = """mapping_id source_grain business_key units_timezone null_rule effective_at
recorded_at correction_policy transform_version query_reference freshness_limit
security_class owner profile_evidence test_reference approved_by approval_date""".split()
EXTRA = {
    "APPROVED_SOURCE": "engine schema_name object_name source_columns join_rule".split(),
    "APPROVED_CALCULATION": ["source_columns", "join_rule"],
    "APPROVED_POLICY": [],
}
MISSING = {
    "",
    "?",
    "unknown",
    "tbd",
    "todo",
    "unreviewed",
    "pending",
    "missing",
    "none",
    "n/a",
    "na",
    "null",
    "-",
}


def read(path, columns):
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != columns:
            raise ValueError("Wrong worksheet header")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Broken field count")
            yield row


def target(r):
    return (r["contract"], r["field"])


def inspect(catalog, worksheet, contracts=(), everything=False):
    """All bindings on a selected field must have complete evidence chains."""
    known = {target(r): r for r in catalog}
    if not known or set(contracts) - {k[0] for k in known}:
        raise ValueError("Unknown selection")
    scope = {
        key
        for key, r in known.items()
        if everything
        or (key[0] in contracts if contracts else r["layer"] in {"Input", "Policy"})
    }
    if not scope:
        raise ValueError("Empty selection")
    rows = []
    by_field = defaultdict(list)
    by_id = defaultdict(list)
    problems = defaultdict(set)
    for i, source in enumerate(worksheet):
        key = target(source)
        if key not in known or any(source[k] != v for k, v in known[key].items()):
            raise ValueError("Worksheet differs from this release")
        row = {k: source[k].strip() for k in COLUMNS}
        rows.append(row)
        by_field[key].append(i)
        ident = row["mapping_id"]
        if ident:
            by_id[ident].append(i)
        kind = row["decision"].upper()
        row["decision"] = kind
        if kind not in EXTRA:
            problems[i].add(
                "needs decision"
                if kind in ("", "UNREVIEWED")
                else "unresolved decision"
            )
            continue
        if kind == "APPROVED_POLICY" and known[key]["layer"] != "Policy":
            problems[i].add("policy cannot supply an operational fact")
        if "|" in ident:
            problems[i].add("reserved separator in mapping ID")
        if row["exception"]:
            problems[i].add("open exception")
        for name in COMMON + EXTRA[kind]:
            if row[name].lower() in MISSING:
                problems[i].add("missing " + name)
        try:
            if (
                date.fromisoformat(row["approval_date"]).isoformat()
                != row["approval_date"]
            ):
                raise ValueError
        except ValueError:
            problems[i].add("approval date needs YYYY-MM-DD")
        if any(s.startswith(("=", "+", "-", "@")) for s in row.values()):
            problems[i].add("review formula-like cell")

    # Approve no calculations here. Only check that the cited upstream
    # bindings are present, unambiguous and documented, including transitive links.
    children = defaultdict(list)
    indegree = [0] * len(rows)
    for indices in by_id.values():
        if len(indices) > 1:
            for i in indices:
                problems[i].add("duplicate mapping ID")
    for i, row in enumerate(rows):
        if row["decision"] != "APPROVED_CALCULATION":
            continue
        references = [v.strip() for v in row["source_columns"].split("|")]
        if len(references) != len(set(references)):
            problems[i].add("duplicate dependency")
        for ref in set(references):
            if not ref or len(by_id.get(ref, ())) != 1:
                problems[i].add("missing or ambiguous dependency")
                continue
            children[by_id[ref][0]].append(i)
            indegree[i] += 1
    queue = deque(i for i, n in enumerate(indegree) if not n)
    while queue:
        i = queue.popleft()
        for child in children[i]:
            if problems[i]:
                problems[child].add("incomplete upstream evidence")
            indegree[child] -= 1
            if not indegree[child]:
                queue.append(child)
    for i, n in enumerate(indegree):
        if n:
            problems[i].add("dependency cycle or downstream of cycle")

    pending = []
    reasons = Counter()
    for key in sorted(scope):
        issues = {"missing target"} if not by_field[key] else set()
        for i in by_field[key]:
            issues.update(problems[i])
        if issues:
            reasons.update(issues)
            pending.append(dict(target=".".join(key), issues=sorted(issues)))
    return dict(
        purpose="Evidence completeness only. No data, authority or approval was verified.",
        checked_fields=len(scope),
        other_fields=len(known) - len(scope),
        documented_fields=len(scope) - len(pending),
        blocked_fields=len(pending),
        reason_counts=dict(sorted(reasons.items())),
        follow_up=pending,
    )


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("worksheet", type=Path)
    args.add_argument("--catalog", type=Path, default=CATALOG)
    mode = args.add_mutually_exclusive_group()
    mode.add_argument("--contract", action="append", default=[])
    mode.add_argument(
        "--all",
        action="store_true",
        help="Also review derived outputs, proposals and exercise-only fields",
    )
    args.add_argument(
        "--limit",
        type=int,
        default=12,
        help="Number of field issues to list. Use 0 for all.",
    )
    opts = args.parse_args()
    if opts.limit < 0:
        args.error("Limit must be nonnegative")
    try:
        report = inspect(
            read(opts.catalog, BASIC),
            read(opts.worksheet, BASIC + COLUMNS),
            opts.contract,
            opts.all,
        )
    except (ValueError, OSError, csv.Error):
        print(
            "Check the worksheet format, target names, contract selection and catalog version. No private values printed.",
            file=sys.stderr,
        )
        return 2
    if opts.limit:
        report["follow_up"] = report["follow_up"][: opts.limit]
    print(json.dumps(report, indent=2))
    return int(bool(report["blocked_fields"]))


if __name__ == "__main__":
    raise SystemExit(main())
