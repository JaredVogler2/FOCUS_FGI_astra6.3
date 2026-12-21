"""Exercise the interface on a complete nine-thousand-job rehearsal.

This standalone test loads an explicit experimental arm. It cannot write
release evidence or choose a production policy. The application itself
always requires the complete matched study and its selection.
"""

import argparse
from pathlib import Path
from unittest.mock import patch

from audit_fleet import check
from fleet_release import ARCHIVE
from forward_archive import pack, load
import forward_release


def archive(run, home):
    home.mkdir(parents=True, exist_ok=False)
    (home / "heldout.json").write_bytes((run / "report.json").read_bytes())
    doc = load(home)
    check(doc["size"] == 9000, "Pilot only")
    pack(home, run, home / ARCHIVE)


def pilot(home):
    doc = load(home)
    check(doc["size"] == 9000, "Pilot only")
    rows = [x for x in doc["rows"] if x["method"] == "restart"]
    high = max(r["board_s"] for r in rows if r["ordinary"])
    arm = dict(selected="restart", table={"restart": dict(max_board_s=high)})
    with patch.object(forward_release, "summary", return_value=(arm, doc)):
        return forward_release.ForwardReplay(home)


def contract_check():
    import json
    from unittest import TestSuite, TextTestRunner
    from jsonschema import Draft202012Validator, FormatChecker
    from workspace import schema
    from test_forward_release import ArrivalOutlook
    from test_fleet_organization import FleetOrganizations

    api = schema()
    suite = TestSuite(
        ArrivalOutlook("test_" + name)
        for name in (
            "intra_shift_arrival_correction_does_not_rewrite_plan",
            "tracker_uses_the_same_reporting_units_as_closed_performance",
            "dates_revision_actual_and_unknown_price",
            "dependencies_filter_and_question_context",
            "linked_work_is_scoped_to_the_correct_plan_and_part",
        )
    )
    suite.addTest(FleetOrganizations("test_arrival_reporting"))
    result = TextTestRunner(verbosity=2).run(suite)
    assert result.wasSuccessful()
    for key in (
        "",
        "/parts",
        "/dispatch",
        "/forecast",
        "/tracker",
        "/job",
        "/performance",
        "/runtime",
    ):
        name = "outlook" + key
        shape = api["paths"]["/api/v1/" + name]["get"]["responses"]["200"]["content"][
            "application/json"
        ]["schema"]
        data = {"components": api["components"], **shape}
        Draft202012Validator.check_schema(data)
        validator = Draft202012Validator(data, format_checker=FormatChecker())
        for scene in (
            ["busy", "late", "removal"]
            if key in ("/tracker", "/job")
            else ("initial", "quiet", "busy", "late", "removal", "fallback", "recovery")
        ):
            params = {"scene": scene}
            if key == "/job":
                params["key"] = "A29-0141"
            if key == "/parts" and scene in ("busy", "late", "removal"):
                params["impact"] = "SIM-LONG"
            if key in ("/forecast", "/parts") and scene in ("busy", "late", "removal"):
                params.update(level="team", unit="work" if scene != "late" else "qa")
            body = forward_release.get(name, params)
            err = next(validator.iter_errors(json.loads(json.dumps(body))), None)
            assert not err, (
                (name, scene, err.json_path, err.message[:185]) if err else ""
            )
        print(name, "verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--api", action="store_true")
    args = parser.parse_args()
    if args.pack:
        archive(args.pack, args.evidence)
    else:
        from check_outlook import check as browser

        model = pilot(args.evidence)
        print(
            "UI pilot only",
            model.size,
            "jobs",
            model.selected,
            "tested arm",
            flush=True,
        )
        with patch.object(forward_release, "replay", return_value=model):
            if args.api:
                contract_check()
            else:
                browser()
