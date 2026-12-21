"""Local metadata triage. Python 3.10+, no network, drivers, credentials or row data.

Run from the unpacked kit. Write results ONLY to a private working directory.
Each suggestion is a lexical clue. No output means no candidate worth listing.
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

DEFAULT_CATALOG = Path(__file__).with_name("catalog.json")
BASE = ("engine", "schema_name", "table_name", "column_name", "data_type")
OPTIONAL = (
    "is_nullable",
    "ordinal_position",
    "byte_length",
    "numeric_precision",
    "numeric_scale",
)
HEADERS = (
    "target",
    "order",
    "rank_points",
    "matched_words",
    *BASE,
    "is_nullable",
    "decision",
)
WORDS = {
    "soi": "shop order",
    "bemsid": "employee",
    "ecd": "estimated completion date",
    "nbr": "number",
    "num": "number",
    "no": "number",
    "id": "identifier",
    "ident": "identifier",
    "qty": "quantity",
    "org": "organization",
    "emp": "employee",
    "cert": "certification",
    "mfg": "manufacturing",
    "ord": "order",
    "sch": "scheduled",
    "sched": "scheduled",
    "dt": "date",
    "ts": "timestamp",
    "tm": "time",
    "min": "minutes",
    "mins": "minutes",
    "ln": "line",
    "arr": "arrival",
    "est": "estimated",
    "act": "actual",
    "dur": "duration",
    "pn": "part number",
}
WEAK = set(
    "id identifier key date time number status at on is by and or with in to from type as the code of timestamp".split()
)


def tokens(text):
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)
    words = set(re.findall("[a-z0-9]+", text.lower()))
    return words | {x for word in words for x in WORDS.get(word, "").split()}


def meta(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        headers = [h.strip().lower() for h in reader.fieldnames or []]
        if (
            not set(BASE) <= set(headers)
            or set(headers) - set(BASE + OPTIONAL)
            or len(headers) != len(set(headers))
        ):
            raise ValueError("Only the documented metadata header is accepted")
        reader.fieldnames = headers
        seen = set()
        for i, row in enumerate(reader, 2):
            if i > 5001:
                raise ValueError(
                    "Split by authorized domain, maximum 5000 metadata rows per pass"
                )
            if None in row or any(v is None or len(v) > 256 for v in row.values()):
                raise ValueError(f"Malformed metadata row {i}")
            if any(not row[k].strip() for k in BASE):
                raise ValueError(f"Incomplete metadata row {i}")
            identity = tuple(row[k] for k in BASE[:4])
            if identity in seen:
                raise ValueError(
                    f"Duplicate column at row {i}. Use a separate export per database"
                )
            seen.add(identity)
            yield row, tokens(row["column_name"]), tokens(row["table_name"])


def rank(field, column, table):
    exact = tokens(field["name"])
    hints = tokens(field["search"])
    direct = exact & column
    aliases = (hints - exact) & column
    evidence = (direct | aliases) - WEAK
    if not evidence:
        return 0, ""
    pts = 5 * len(direct - WEAK) + 2 * len(aliases - WEAK)
    pts += len(direct & WEAK) + int(bool((hints - WEAK) & table))
    if exact == column:
        pts += 6
    return pts, " ".join(sorted(evidence))


def suggest(catalog, rows, selected=(), limit=3):
    groups = [d for d in catalog if d["layer"] in {"Input", "Proposed", "Policy"}]
    unknown = set(selected) - {d["contract"] for d in groups}
    if unknown:
        raise ValueError(
            "Choose an Input, Proposed or Policy contract by its exact name"
        )
    for d in groups:
        if selected and d["contract"] not in selected:
            continue
        for field in d["columns"]:
            candidates = []
            for row, column, table in rows:
                points, words = rank(field, column, table)
                if points:
                    candidates.append(
                        (
                            -points,
                            tuple(row[k] for k in BASE),
                            words,
                            row.get("is_nullable", ""),
                        )
                    )
            for number, (score, values, why, nullable) in enumerate(
                sorted(candidates)[:limit], 1
            ):
                yield (
                    d["contract"] + "." + field["name"],
                    number,
                    -score,
                    why,
                    *values,
                    nullable,
                    "UNREVIEWED",
                )


def literal(value):
    # Avoid spreadsheet formulas and hidden line breaks in exported metadata.
    value = " ".join(str(value).splitlines())
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--contract", action="append", default=[])
    parser.add_argument("--limit", type=int, default=3, choices=range(1, 6))
    args = parser.parse_args()
    rows = list(meta(args.metadata))
    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))["records"]
    results = list(suggest(catalog, rows, args.contract, args.limit))
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(HEADERS)
    out.writerows([literal(v) for v in row] for row in results)


if __name__ == "__main__":
    main()
