"""Offline Ask FOCUS intent exercise. No network, model, SDK or credentials.

Export only synthetic messages. Score returned content without printing it.
Keep the original schema and case file together with this script.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
SELECTIONS = {"soi", "part_impact", "none"}
INTENTS = {"job_blocker", "part_timing", "clarify", "unsupported"}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def load_cases():
    def read_file(name):
        return json.loads(
            (HERE / name).read_text(encoding="utf-8"), object_pairs_hook=unique
        )

    data = read_file("ask_focus_eval.json")
    schema = read_file("ask_focus_intent.schema.json")
    choices = schema["properties"]["intent"]["enum"]
    cases = data["cases"]
    if (
        data["synthetic"] is not True
        or data["version"] != 1
        or set(choices) != INTENTS
        or schema["additionalProperties"] is not False
        or schema["required"] != ["intent"]
        or set(schema["properties"]) != {"intent"}
        or {c["expected"] for c in cases} != INTENTS
        or len(cases) != 20
        or any(
            c["case_id"] != f"Q{i:02d}"
            or c["selection"] not in SELECTIONS
            or not isinstance(c["question"], str)
            or not 0 < len(c["question"].strip()) <= 500
            for i, c in enumerate(cases, start=1)
        )
    ):
        raise ValueError("invalid exercise")
    return data, choices


def prompts(data):
    for case in data["cases"]:
        request = {field: case[field] for field in ("selection", "question")}
        yield {
            "case_id": case["case_id"],
            "messages": [
                {"role": "system", "content": data["system"]},
                {"role": "user", "content": json.dumps(request)},
            ],
        }


def parse_intent(content, choices):
    """Reject prose, multiple objects, duplicate fields and extra instructions."""
    try:
        if not isinstance(content, str) or len(content.encode("utf-8")) > 256:
            return None
        value = json.loads(content, object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or set(value) != {"intent"}:
        return None
    intent = value["intent"]
    return intent if isinstance(intent, str) and intent in choices else None


def evaluate(data, choices, lines):
    expected = {c["case_id"]: c["expected"] for c in data["cases"]}
    received = {}
    for line in lines:
        row = json.loads(line, object_pairs_hook=unique)
        if not isinstance(row, dict) or set(row) != {"case_id", "content"}:
            raise ValueError("unexpected columns")
        key = row["case_id"]
        if not isinstance(key, str) or key not in expected or key in received:
            raise ValueError("unexpected case")
        received[key] = parse_intent(row["content"], choices)
    # Only emit identifiers from the bundled synthetic cases.
    issues = {}
    for key, target in expected.items():
        if key not in received:
            issues[key] = "missing"
        elif received[key] is None:
            issues[key] = "invalid"
        elif received[key] != target:
            issues[key] = "wrong_intent"
    return {
        "cases": len(expected),
        "correct": len(expected) - len(issues),
        "counts": dict(Counter(issues.values())),
        "issues": issues,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--export", action="store_true", help="Print prompt JSONL")
    mode.add_argument("--score", type=Path, help="Read case_id and content JSONL")
    args = cli.parse_args()
    try:
        data, choices = load_cases()
        if args.export:
            for request in prompts(data):
                print(json.dumps(request))
            return 0
        with args.score.open(encoding="utf-8-sig") as stream:
            report = evaluate(data, choices, stream)
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        print("Check the exercise files, JSONL format and case IDs.", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return int(bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
