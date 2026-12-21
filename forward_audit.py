"""Independent scope, date, artifact and economic checks for the ECD replay.

The reference dates below come from the experiment design, independent of
the transformation used by the planner. Every projected date is checked
against the original recorded history. Only firm assignments earn credit.
"""

from dataclasses import asdict, replace
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import audit_fleet as base
from audit_fleet import check, key_ok, natural, same, METHODS, MODES
from fleet_baseline import assert_baseline
from fleet_closeout_audit import movements, receipt, restart_path
from fleet_cycle import POLICY
from fleet_source import CAL, SCENES, SUITES, ZONE, supplements
from forward_benchmark import implementation
from forward_source import capture, supplement
from workload import digest, encode


def stamp(t):
    return (
        None
        if t is None
        else datetime.fromtimestamp(t * 60, timezone.utc).isoformat(timespec="minutes")
    )


def minute(iso):
    at = datetime.fromisoformat(iso)
    check(
        at.tzinfo is not None and at.second == at.microsecond == 0,
        "Missing exact minute",
    )
    return int(at.timestamp() // 60)


def expect_parts(i, cutoff):
    """Two specific time-stamped impacts in the registered synthetic stream."""
    if i < 2:
        return []
    actual = i >= 4
    before = minute("2031-01-02T06:00-05:00")
    removal = minute("2031-01-02T22:00-05:00")
    event = removal if actual else before
    revised = removal if actual else cutoff
    first = before + 60
    # Feb 12 is beyond the fixed three-week local window. The correction
    # contains a date without a time, effective from Eastern midnight.
    cap = minute("2031-01-23T06:00-05:00")
    correction = minute("2031-01-10T00:00-05:00")
    return [
        dict(
            impact="SIM-IMPACT",
            soi="A13-0141",
            part="SIM-PART",
            line="0013",
            ecd=stamp(first),
            actual_arrival=stamp(event - 45) if actual else None,
            effective_at=stamp(event - 45),
            recorded_at=stamp(event - 20),
            source_state="received" if actual else "open",
            capped=False,
            overdue=i == 3,
            used=None if actual else max(first, cutoff),
        ),
        dict(
            impact="SIM-LONG",
            soi="A29-0141",
            part="SIM-VALVE",
            line="0029",
            ecd="2031-02-12" if i == 2 else "2031-01-10",
            actual_arrival=stamp(removal - 30) if actual else None,
            effective_at=stamp(revised - 30),
            recorded_at=stamp(revised - 15),
            source_state="received" if actual else "open",
            capped=i == 2,
            overdue=False,
            used=None if actual else cap if i == 2 else correction,
        ),
    ]


def expect_holds(i):
    releases = []
    if i == 3:
        releases.append(
            dict(
                aircraft="A01",
                hold="late stop",
                recorded=minute("2031-01-02T13:55-05:00"),
                estimated=minute("2031-01-03T14:00-05:00"),
            )
        )
    if i in (2, 3):
        releases.append(
            dict(
                aircraft="A29",
                hold="open review",
                recorded=minute("2031-01-01T13:30-05:00"),
                estimated=minute("2031-01-03T06:00-05:00"),
            )
        )
    return releases


def dates(row, i, cutoff):
    x = row["inputs"]
    parts, holds = expect_parts(i, cutoff), expect_holds(i)
    info = row["availability"]
    check(
        same(x["arrivals"], parts)
        and same(x["releases"], holds)
        and x["arrival_policy"] == dict(date_minute=0, overdue_minutes=0)
        and key_ok(x["physical_normalized"]),
        "Incorrect as-of ECD, actual or independent hold estimate",
    )
    check(
        row["availability_id"] == digest(encode(info))
        and key_ok(info["conditional_id"]),
        "Missing availability evidence",
    )
    check(
        len(info["parts"]) == len(parts) and len(info["holds"]) == len(holds),
        "Missing as-of impact",
    )
    for p, n in zip(parts, info["parts"], strict=True):
        check(
            same({k: n[k] for k in p}, p)
            and n["aircraft"] == p["soi"][:3]
            and n["restricted"] is (p["actual_arrival"] is None)
            and n["used_at"] == stamp(p["used"])
            and natural(n["successors"])
            and n["contingent"] == (n["successors"] if n["restricted"] else 0)
            and minute(n["scheduled"]) >= max(cutoff, p["used"] or cutoff),
            "Wrong part, original ECD, cap, dependent work or booking",
        )
    for h, r in zip(holds, info["holds"], strict=True):
        check(
            r["aircraft"] == h["aircraft"]
            and r["hold"] == h["hold"]
            and r["estimate"] == stamp(h["estimated"])
            and r["recorded_at"] == stamp(h["recorded"])
            and minute(r["scheduled"]) >= h["estimated"]
            and r["affected"] > 0,
            "Wrong conditional hold booking",
        )
    standby = info["standby"]
    n = info["conditional_sois"]
    check(
        natural(n)
        and n <= x["open"]
        and natural(info["conditional_activities"])
        and n
        == sum(info["restricted_now"].values())
        == sum(info["conditional_by_aircraft"].values())
        and all(
            natural(k)
            for k in [
                *info["restricted_now"].values(),
                *info["conditional_by_aircraft"].values(),
            ]
        )
        and standby == sorted(set(standby))
        and len(standby) <= n
        and row["projected_in_window"] == row["next_shift"] + len(standby)
        and row["appointments"]
        <= row["projected_appointments"]
        <= row["appointments"] + info["conditional_activities"],
        "Firm assignments differ from availability census",
    )
    if holds:
        check(
            all(
                info["conditional_by_aircraft"][r["aircraft"]] == r["affected"]
                for r in info["holds"]
            )
            and info["conditional_by_aircraft"]["A13"]
            >= 1 + info["parts"][0]["successors"]
            and info["restricted_now"].get("parts", 0) >= 1,
            "Conditional aircraft missing",
        )
    else:
        check(
            n == info["conditional_activities"] == 0,
            "Unexpected estimated availability",
        )


def economy(row, i, cutoff, active, terms):
    priced = active - ({"A26"} if i == 3 else set())
    check(
        row["conclusion"] == "COMPLETE"
        and row["status"] == "VERIFIED"
        and row["attempts"]
        == [
            dict(
                last_end=cutoff + 160 * 480 - 30,
                slots=480,
                remaining=0,
                retryable=0,
                status="VERIFIED",
            )
        ]
        and row["known_finished"] == sorted(active)
        and row["known_priced"] == sorted(priced)
        and row["placed"] == row["inputs"]["open"]
        and row["blocked"] == {}
        and row["conditional_blocked"] == 0,
        "Expected a complete verified forecast on the issued roster with explicit pricing coverage",
    )
    base.verify_prices(row, active, cutoff, terms, active, priced)


def search_row(r):
    # The economic search sees tentative work too. Limit this substitution
    # to its internal movement audit. Dispatch and shifts use firm work.
    return r | dict(next_shift=r["projected_in_window"])


def header(doc):
    assert_baseline()
    suite = doc["suite"]
    check(
        suite in SUITES and doc["matrix"] in ("methods", "refresh"), "Unknown benchmark"
    )
    methods = doc["matrix"] == "methods"
    labels = METHODS if methods else MODES
    sequence = list(SCENES) if suite == "heldout" else ["busy", "late"]
    check(
        doc["scenario"] == "synthetic-arrival-outlook"
        and doc["version"] == 1
        and doc["size"] in (9000, 18000, 50000)
        and doc["scenes"] == sequence
        and set(doc["runtime"])
        == {
            "python",
            "os",
            "arch",
            "numpy",
            "scipy",
            "playwright",
            "chromium",
            "cpu_quota",
            "memory_gib",
        }
        and all(isinstance(s, str) and s for s in doc["runtime"].values())
        and doc["offset"]
        == (list(SUITES).index(suite) % len(METHODS) if methods else 0)
        and (
            doc["refresh_method"] is None
            if methods
            else suite == "heldout" and doc["refresh_method"] in METHODS
        )
        and doc["zone"] == "America/New_York"
        and doc["display"] == "complete-chromium-1440-390"
        and doc["budget"] == dict(limit_s=900, verify_s=120, publication_s=45)
        and doc["preference"]
        == dict(enabled=True, roles=["specialist", "work"], training_minutes=150)
        and same(doc["policy"], asdict(POLICY))
        and len(doc["rows"]) == len(sequence) * len(labels),
        "Changed study settings or missing comparisons",
    )
    spec = supplements(SUITES[suite])
    check(
        doc["implementation"] == implementation()
        and len(doc["git"]) == 40
        and key_ok(doc["git"] + "0" * 24)
        and set(doc["source"]) == {"physical", "forward"}
        and key_ok(doc["source"]["physical"])
        and doc["source"]["forward"] == digest(encode(supplement(spec["material"]))),
        "Changed measurement code or data",
    )
    return labels, sequence, spec


CONSISTENT = (
    "plan_id",
    "forecast",
    "board",
    "cells",
    "crew_id",
    "availability_id",
    "closure",
    "churn",
    "inspection_churn",
    "attempts",
    "selected",
)


def equivalent(a, b):
    check(
        a["inputs"]["normalized"] == b["inputs"]["normalized"]
        and all(a[k] == b[k] for k in CONSISTENT)
        and base.search_path(a) == base.search_path(b),
        "Refresh paths disagree",
    )


def audit(doc, home=None, *, witnesses=False):
    labels, sequence, spec = header(doc)
    suite = doc["suite"]
    methods = doc["matrix"] == "methods"
    if home is not None:
        check(
            json.loads((home / "settings.json").read_bytes())
            == {k: v for k, v in doc.items() if k != "rows"},
            "Different settings on disk",
        )
        with TemporaryDirectory() as path:
            check(
                capture(Path(path) / "source", doc["size"], suite) == doc["source"],
                "Cannot reproduce registered source",
            )
    history, previous, groups = {}, {}, []
    n = len(labels)
    for index, scene in enumerate(sequence):
        i = SCENES.index(scene)
        group = doc["rows"][index * n : (index + 1) * n]
        ref = next((r for r in group if r["label_key"] == labels[0]), None)
        check(ref is not None, "Missing comparison")
        for j, r in enumerate(group):
            label = labels[(i + j + doc["offset"]) % n]
            method = label if methods else doc["refresh_method"]
            mode = ("reuse" if suite == "heldout" else "full") if methods else label
            check(
                (r["label_key"], r["method"], r["scene"]) == (label, method, scene),
                "Unmatched path",
            )
            cutoff = base.clock(r, i)
            active = base.inventory(r, i, doc["size"], mode)
            base.check_observations(suite, r, i)
            check(
                r["inputs"]["assumptions"] == digest(encode(spec)),
                "Different penalty and crew inputs",
            )
            dates(r, i, cutoff)
            economy(r, i, cutoff, active, spec["terms"])
            base.staff(r)
            base.consecutive(previous.get(label), r)
            previous[label] = r
            base.trials(r, ref)
            receipt(search_row(r), doc["policy"])
            base.pair(ref, r)
            if not methods:
                equivalent(ref, r)
        by_label = {r["label_key"]: r for r in group}
        if methods:
            for a, b in zip(METHODS, METHODS[1:]):
                prefix = base.search_path(by_label[a])
                check(
                    prefix == base.search_path(by_label[b])[: len(prefix)],
                    "Search prefix changed",
                )
        if home is not None:
            files(home, doc, group, history, labels, witnesses=witnesses)
        groups.append(by_label)
    return groups


def common(features):
    return {
        k: v
        for k, v in features.items()
        if k not in {"fetched", "reused", "mode", "fallback"}
    }


def files(home, doc, rows, history, labels, *, witnesses):
    """Rebuild every source with an empty cache and replay saved assignments."""
    from benchmark import restore, capture_reference, changes
    from fleet_bound import lower_bound
    from fleet_cycle import Previous, commitments, forecast_summary, transition
    from fleet_release import FILES, check_artifact
    from forward_delivery import board, evidence
    from forward_projection import check as verify_projection
    from forward_source import read
    from refresh import Store
    from shift_cycle import restore as thaw
    from verify import verify_board

    scene = rows[0]["scene"]
    sample = read(home / "source", Store(CAL, zone=ZONE), scene, doc["source"], "full")
    view = sample.view
    physical, c = view.physical, view.expected
    economic, current = {}, {}
    for row in rows:
        label = row["label_key"]
        path = home / scene / label
        check(
            same(common(row["inputs"]), common(sample.report)),
            "Different full rebuild facts",
        )
        saved = {k: (path / k).read_bytes() for k in FILES}
        for k, v in saved.items():
            check_artifact(row, k, v)
        note = (path / "availability.json").read_bytes()
        plan = replace(
            restore(saved["forecast.json"]), crew_choices=json.loads(saved["crew.json"])
        )
        checked = verify_projection(view, plan)
        check(
            checked.complete
            and note == encode(evidence(checked)) == encode(row["availability"]),
            "Different availability record or dependent bookings",
        )
        base.check_observations(doc["suite"], row, SCENES.index(scene), c, plan)
        check(
            all(row[k] == v for k, v in forecast_summary(c, plan).items())
            and same(asdict(lower_bound(c, plan)), row["bound"]),
            "Different forecast outcome or bound",
        )
        original = base.audit_seats(c, plan, sample.evidence, row, witnesses=witnesses)
        if label in ("capacity", "closeout", "restart"):
            economic[label] = original, search_row(row)
        frozen = thaw(saved["dispatch.json"])
        html = saved["lead.html"]
        snapshot = capture_reference(
            physical,
            checked.firm,
            480,
            sample.report["normalized"],
            sample.report["assumptions"],
        )
        check(
            snapshot == frozen and html == board(checked, frozen),
            "Wrong conditional status or frozen board",
        )
        cells = verify_board(physical, checked.firm, html, three_shift=True)
        check(
            row["cells"] == digest(encode(cells)) and len(cells) == row["display_rows"],
            "Different rendered assignments",
        )
        work, duties, _, _ = commitments(physical, checked.firm)
        proposed, other, following, visits = commitments(c, plan)
        check(
            (
                len(work),
                len(duties),
                len(proposed),
                len(other),
                len(following),
                len(visits),
            )
            == (
                row["next_shift"],
                row["appointments"],
                row["projected_in_window"],
                row["projected_appointments"],
                row["projection"],
                row["projected_duties"],
            ),
            "Firm and conditional windows differ",
        )
        delta = transition(history.get(label), frozen, work, duties)
        check(
            all(row[k] == v for k, v in delta.items()),
            "Different performance against frozen plan",
        )
        history[label] = Previous(frozen, following, visits)
        current[label] = work
    for row in rows:
        check(
            changes(current[labels[0]], current[row["label_key"]])
            == row["paired"]["dispatch"],
            "Wrong paired commitment changes",
        )
    if economic:
        capacity = economic["capacity"][0]
        movements(c, capacity, *economic["closeout"], doc["policy"])
        restart_path(
            c, capacity, economic["closeout"][0], *economic["restart"], doc["policy"]
        )
    print(
        "Reconstructed original history, forecasts, conditional work and firm boards",
        doc["suite"],
        scene,
        flush=True,
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    doc = json.loads((args.run / "report.json").read_bytes())
    audit(doc, args.run, witnesses=True)
    print("Verified", len(doc["rows"]), "complete paths on", doc["size"], "SOIs")
