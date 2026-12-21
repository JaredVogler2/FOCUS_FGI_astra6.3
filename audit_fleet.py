"""Independently audit matched economics, coverage, commitments and timing.

Use --files for a fresh full pull and re-verification of each serialized plan,
credential choice, source closure, board and forecast. The summary by itself
cannot prove an operational service level or reproduce a historical wall clock.
"""

import argparse
from collections import Counter
from dataclasses import asdict, replace
from datetime import date, datetime, timedelta
import json
from math import isfinite
from pathlib import Path
from statistics import median
from zoneinfo import ZoneInfo

from fleet_baseline import assert_baseline
from fleet_closeout_audit import movements, receipt, restart_path
from fleet_benchmark import implementation
from fleet_source import CAL, SUITES, ZONE, supplements
from workload import SCENES, encode, digest

METHODS = ("baseline", "delay", "search", "capacity", "closeout", "restart")
MODES = ("full", "delta", "reuse")
NAMES = {f"A{i:02}" for i in range(30)}
TIMES = (
    "pre_pull_s",
    "pull_s",
    "incumbent_s",
    "solve_s",
    "crew_s",
    "witness_s",
    "staged_s",
    "desktop_s",
    "board_s",
    "forecast_s",
)


def check(flag, message):
    if not flag:
        raise ValueError(message)


def key_ok(x):
    return (
        isinstance(x, str) and len(x) == 64 and all(c in "0123456789abcdef" for c in x)
    )


def natural(x):
    return type(x) is int and x >= 0


def same(a, b):
    return encode(a) == encode(b)


def scope(i):
    # Deliberately independent of the data producer, refresh cache and scheduler.
    status = {a: "in_scope" for a in NAMES}
    if i < 2:
        status.update(A28="pre_gate", A29="pre_gate")
    if i == 3:
        status.update(A02="pre_gate", A23="unknown_date")
    if i == 6:
        status["A27"] = "no_open_work"
    return status


def clock(row, i):
    local = datetime(2031, 1, 1, 14, tzinfo=ZoneInfo("America/New_York")) + timedelta(
        hours=8 * i
    )
    day = local.date() + timedelta(days=int(local.hour == 22))
    check(
        row["cutoff"] == local.isoformat(timespec="minutes")
        and row["credit"]
        == {"credit_date": str(day), "shift_number": (2, 3, 1)[i % 3]},
        "wrong physical or reporting day",
    )
    numbers = [row[k] for k in TIMES]
    check(
        all(type(x) in (float, int) and isfinite(x) and x >= 0 for x in numbers)
        and all(a < b for a, b in zip(numbers, numbers[1:])),
        "nonmonotone or missing clock",
    )
    ordinary = 0 < i < 6
    check(
        row["ordinary"] is ordinary
        and row["within_900s"] is ((row["board_s"] <= 900) if ordinary else None),
        "incorrect readiness gate",
    )
    if ordinary:
        check(
            row["board_s"] <= 900 and row["incumbent_s"] <= 735,
            "ordinary readiness failed",
        )
    check(
        row["verified"] is True and row["preferences_preserved"] is True,
        "unverified schedule",
    )
    return int(local.timestamp() / 60)


def check_observations(suite, row, i, c=None, plan=None):
    """Reference contract independent of supplement, network and verifier code."""
    pairs = {}
    if suite in ("challenge_c", "challenge_d"):
        pairs = {"A07-0182": ("A07-0181", "SAME"), "A16-0182": ("A16-0181", "OVERLAP")}
    restricted = suite == "challenge_d"
    facts = row["inputs"]
    check(
        (
            facts.get("restricted_slots") == (max(0, 3 - i) * 3 if restricted else 0)
            and natural(facts.get("mixed"))
            and (facts["mixed"] >= 50 if restricted else facts["mixed"] == 0)
        )
        if pairs
        else not ({"mixed", "restricted_slots"} & facts.keys()),
        "staffing or station scenario",
    )
    check(set(row["observations"]) == set(pairs), "observation census")
    seen = set()
    for key, (parent, mode) in pairs.items():
        r = row["observations"][key]
        t, w, who = r["observed_at"], r["witnessed_at"], r["observer"]
        slot, offset = divmod(w - CAL.cutoff(i), 480)
        check(
            r["mode"] == mode
            and r["parent"] == parent
            and r["until"] == t + 90
            and 0 <= slot < 160
            and offset in (15, 165, 330)
            and t == w
            and who in {CAL.person(i + slot, n) for n in range(168, 171)}
            and (w, who) not in seen,
            "missing or inconsistent observation",
        )
        seen.add((w, who))
    if c is None:
        return
    check(
        set(c.required_pairs) == {(p, k) for k, (p, _) in pairs.items()},
        "changed mandatory pairs",
    )
    if not pairs:
        return
    check(
        all(
            ("A15" in s.allowed) == (not restricted or s.start >= CAL.cutoff(3))
            and s.tools["gauge"] == 2
            for s in c.slots
        ),
        "wrong observation calendar",
    )
    active = {
        k
        for r in c.rows
        if r.status == "in_scope"
        for k in r.open_jobs
        if c.is_operation(k)
    }
    expected = {
        k
        for k in active
        if restricted
        and "added" not in k
        and k.endswith("45")
        and int(k[-4:]) % 97 != 4
    }
    check(
        {k for k in active if c.jobs[k].roles == ("work", "specialist")} == expected
        and len(expected) == facts["mixed"],
        "different mixed-role duties",
    )
    work = {b.key: b for b in plan.work}
    for key, (parent, mode) in pairs.items():
        record = row["observations"][key]
        task = c.jobs[key]
        check(
            task.roles == ("observer",)
            and task.requirements == (("observe",),)
            and task.team == "observation"
            and task.tool == "gauge"
            and [(e.parent, e.kind) for e in task.parents] == [(parent, mode)]
            and key in work
            and parent in work
            and work[parent].start == record["observed_at"]
            and work[key].start == record["witnessed_at"]
            and work[key].crew == (record["observer"],),
            "forecast differs from mandatory observations",
        )


def inventory(row, i, size, mode):
    x = row["inputs"]
    state = scope(i)
    active = {a for a, s in state.items() if s == "in_scope"}
    check(
        x["scope"] == state and x["expected"] == sorted(active), "wrong eligible fleet"
    )
    check(
        x["mode"] == mode
        and x["open"] == x["baseline"] + x["rework"]
        and all(natural(x[k]) for k in ("open", "baseline", "rework")),
        "wrong workload",
    )
    if i == 2:
        check(x["open"] == size and x["baseline"] == size * 3 // 5, "wrong heavy cut")
    check(
        x["forecast_only"] == (540, 540, 528, 528, 510, 510, 510)[i],
        "inspection allowance",
    )
    check(
        x["inspectors"] == (3 if i in (2, 3, 5) else 12)
        and (x["special"] == 1 if i in (2, 3, 5) else x["special"] >= 2),
        "certification scenario",
    )
    check(
        x["part"] == (None, None, "open", "open", "received", "received", "received")[i]
        and (i != 3 or x["part_state"] == "Past ECD"),
        "material state",
    )
    check(
        x["holds"]
        == (
            {"open review": 1, "late stop": 1}
            if i == 3
            else {"open review": 1}
            if i < 4
            else {}
        ),
        "holds",
    )
    for a in NAMES:
        first = (
            "2031-01-02" if a in ("A28", "A29") else f"2030-12-{31 - int(a[1:]) % 4}"
        )
        scheduled = first
        if a == "A02" and i >= 3:
            scheduled = "2031-01-04" if i == 3 else "2031-01-02"
        if i == 3 and a == "A23":
            scheduled = "None"
        check(x["anchor"][a] == [first, scheduled], "changed liability date")
    fallback = mode != "full" and i == 5
    check(
        x["fallback"] is fallback
        and row["fallback_verified"] == (x["normalized"] if fallback else None),
        "unverified full rebuild",
    )
    if mode == "full" or i in (0, 5, 6):
        check(x["fetched"] == 30 and x["reused"] == 0, "cold or full reconstruction")
    else:
        check(
            x["fetched"] == (30, 1, 28, 4, 5, 30, 30)[i]
            and x["reused"] == ((0, 29, 0, 26, 25, 0, 0)[i] if mode == "reuse" else 0),
            "unexpected reuse",
        )
    check(
        x["locked"] == row["protected"] * (7 - i)
        and row["protected"] == (8 if size >= 18000 else 1),
        "protected commitment census",
    )
    check(
        row["display_rows"] == row["next_shift"] + row["appointments"]
        and row["next_shift"] >= row["protected"]
        and row["crew"]["seats"] >= row["display_rows"],
        "incomplete display census",
    )
    check(
        row["placed"] + sum(row["blocked"].values()) == x["open"]
        and all(natural(v) for v in row["blocked"].values())
        and row["next_shift"] <= row["peak_credited_day"] <= row["placed"]
        and row["days"] > 0,
        "unreconciled placements",
    )
    check(
        all(key_ok(x[k]) for k in ("source", "assumptions", "normalized"))
        and all(
            key_ok(row[k])
            for k in (
                "plan_id",
                "cells",
                "schedule",
                "board",
                "forecast",
                "crew_id",
                "blocked_keys",
            )
        ),
        "missing artifact digest",
    )
    return active


def reprice(row, i, active, cutoff, terms):
    # True blockers are independent of the optimizer and identical on every path.
    required = set(active)
    if i in (2, 3):
        required -= {"A13", "A29"}
    if i == 3:
        required.discard("A01")
    priced = required - ({"A26"} if i == 3 else set())
    check(
        row["known_finished"] == sorted(required)
        and row["known_priced"] == sorted(priced),
        "unexpected loss of finish or price coverage",
    )
    check(
        (
            set(row["blocked"]) == {"hold", "parts", "unresolved dependency or cycle"}
            and row["blocked"]["parts"] == 1
            and row["blocked"]["hold"] > 0
        )
        if i in (2, 3)
        else not row["blocked"],
        "unexplained blocked work",
    )
    verify_prices(row, active, cutoff, terms, required, priced)


def verify_prices(row, active, cutoff, terms, required, priced):
    """Reproduce each aircraft charge for an independently required census."""
    ends = row["finishes"]
    prices = row["prices"]
    check(set(ends) == set(prices) == active, "aircraft economics census")
    check(priced <= required <= active, "Inconsistent reference census")
    for a in active:
        end = ends[a]
        if a not in required:
            check(end is None, "imputed finish")
        else:
            check(type(end) is int and end > cutoff, "invalid modeled finish")
        if a not in priced:
            check(prices[a] is None, "unknown price counted")
            continue
        rule = terms[a]
        first = date.fromisoformat(row["inputs"]["anchor"][a][0])
        local = datetime(
            first.year, first.month, first.day, tzinfo=ZoneInfo("America/New_York")
        )
        due = local + timedelta(days=rule["day_offset"], minutes=rule["minute_of_day"])
        late = max(0, end - int(due.timestamp() / 60))
        # Integral in slope-change form. No scheduling or verifier price call.
        prev = 0
        total = 0
        for t, w in rule["curve"]:
            total += (w - prev) * max(late - t, 0)
            prev = w
        check(natural(prices[a]) and prices[a] == total, "incorrect aircraft penalty")
    subtotal = sum(prices[a] for a in priced) if priced else None
    check(
        row["subtotal"] == subtotal
        and row["penalty"] == (subtotal if priced == active else None),
        "unpriced aircraft included in total",
    )
    b = row["bound"]
    check(
        b["aircraft"] == sorted(priced)
        and 0 <= b["accrued"] <= b["earliest_only"] <= b["covered"] <= subtotal
        and b["total"] == (b["covered"] if priced == active else None),
        "invalid bound",
    )


def staff(row):
    info = row["crew"]
    offered = met = 0
    for k in ("critical", "development"):
        x = info[k]
        check(
            all(natural(v) for v in x.values())
            and 0 <= x["before"] <= x["satisfied"] <= x["opportunities"]
            and x["changed"] <= x["opportunities"],
            "invalid preference totals",
        )
        offered += x["opportunities"]
        met += x["satisfied"]
    check(
        sum(info["skipped"].values()) + offered == info["seats"]
        and sum(info["unmet"].values()) == offered - met
        and info["skipped"].get("protected", 0) == row["protected"],
        "incomplete preference reasons",
    )
    dev = info["development"]["opportunities"]
    check(
        0 <= row["training_witnesses"] <= dev
        and (dev == 0) == (row["training_witnesses"] == 0),
        "missing development witness",
    )


def churn(x, old, new):
    check(
        set(x) == {"kept", "changed", "added", "removed"}
        and all(natural(v) for v in x.values())
        and x["kept"] + x["changed"] + x["added"] == new
        and x["kept"] + x["changed"] + x["removed"] == old,
        "inconsistent churn",
    )


def consecutive(old, r):
    if old is None:
        check(
            all(r[k] is None for k in ("closure", "churn", "inspection_churn")),
            "unearned initial closure",
        )
        return
    churn(r["churn"], old["projection"], r["next_shift"])
    churn(r["inspection_churn"], old["projected_duties"], r["appointments"])
    check(r["churn"]["kept"] >= r["protected"], "protected forecast moved")
    close = r["closure"]
    check(
        close["plan_id"] == old["plan_id"] != r["plan_id"]
        and close["planned"]
        == old["next_shift"]
        == close["earned"] + close["unresolved"] + close["still_open"],
        "adjacent performance conflated with replacement plan",
    )


def trials(row, base):
    attempts = row["trials"]
    check(
        attempts
        and attempts[0]["name"] == "baseline"
        and attempts[0]["decision"] == "incumbent",
        "no verified incumbent",
    )
    check(
        all(
            type(t["seconds"]) in (float, int)
            and isfinite(t["seconds"])
            and t["seconds"] >= 0
            for t in attempts
        )
        and sum(t["seconds"] for t in attempts)
        <= row["solve_s"] - row["pull_s"] + 0.0002,
        "missing search time",
    )
    best = attempts[0]
    check(
        all(
            best[k] == base["trials"][0][k]
            for k in ("total", "subtotal", "covered", "blocked")
        ),
        "different control across methods",
    )
    check(
        row["status"] in ("VERIFIED", "LIMIT")
        and row["label"] == "best verified plan found",
        "unsupported optimality claim",
    )
    if row["method"] == "baseline":
        check(len(attempts) == 1, "control modified")
    else:
        check(any(t["name"] == "delay" for t in attempts), "missing challenger")
    if (
        row["method"] in ("search", "capacity", "closeout", "restart")
        and row["status"] != "LIMIT"
    ):
        check(
            {"rank-dp", "scarce", "scarce-roster", "assignment"}
            <= {t["name"] for t in attempts},
            "missing search step",
        )
    ranks = [t for t in attempts if t["decision"] == "ranking"]
    if (
        row["method"] in ("capacity", "closeout", "restart")
        and row["status"] != "LIMIT"
    ):
        check(
            [t["name"] for t in ranks] == ["order-0", "order-2"],
            "missing capacity ranking",
        )
        for t, offset in zip(ranks, (0, 2), strict=True):
            d = t["details"]
            check(
                d["trade"] == "work"
                and d["offset"] == offset
                and d["model_status"] == "RELAXATION_OPTIMAL"
                and natural(d["subset_states"])
                and d["subset_states"] <= 30000
                and natural(d["discovered"])
                and d["discovered"] >= d["subset_states"]
                and natural(d["objective"])
                and d["covered_names"] == row["known_priced"]
                and sorted(d["order"]) == sorted(row["finishes"])
                and t["delta"] is None
                and t["subtotal"] is None
                and t["total"] is None,
                "invalid capacity ordering",
            )
            if offset == 0:
                check(
                    d["covered_bound"] == d["objective"] <= row["subtotal"],
                    "inconsistent capacity bound",
                )
            else:
                check(d["covered_bound"] is None, "buffered proposal used as proof")
            z = attempts.index(t)
            checks = attempts[z + 1 : z + 3]
            check(
                [q["name"] for q in checks]
                == [f"capacity-{offset}", f"capacity-{offset}-roster"]
                and all(q["details"]["order"] == d["order"] for q in checks),
                "unverified capacity proposal",
            )
    elif row["method"] not in ("capacity", "closeout", "restart"):
        check(
            not ranks and not any(t["name"].startswith("capacity-") for t in attempts),
            "different algorithm used for control",
        )
    for t in attempts[1:]:
        decision = t["decision"]
        check(
            decision
            in {
                "accepted",
                "more expensive",
                "tie",
                "duplicate",
                "coverage differs",
                "no priced aircraft",
                "new unplaced work",
                "missed commitment",
                "search cutoff",
                "ranking",
            },
            "verification or trial failure",
        )
        change = t["delta"]
        if change is not None and change["comparable"]:
            check(
                t["covered"] == best["covered"]
                and t["subtotal"] - best["subtotal"] == change["covered_change"],
                "unmatched incumbent comparison",
            )
        if change is not None and not change["comparable"]:
            check(
                change["covered_change"] is None and change["total_change"] is None,
                "incomparable trial savings",
            )
        if decision == "accepted":
            check(
                change["comparable"]
                and change["covered_change"] < 0
                and not change["newly_blocked"]
                and not any(
                    change[k]
                    for k in (
                        "lost_finish",
                        "gained_finish",
                        "lost_price",
                        "gained_price",
                    )
                ),
                "accepted an unchecked or regressing proposal",
            )
            best = t
    check(
        best["name"] == row["selected"]
        and (best["total"], best["subtotal"], best["covered"], best["blocked"])
        == (
            row["penalty"],
            row["subtotal"],
            row["known_priced"],
            sum(row["blocked"].values()) + row["conditional_blocked"],
        ),
        "selected candidate differs from incumbent",
    )


def pair(base, row):
    check(
        base["inputs"]["normalized"] == row["inputs"]["normalized"]
        and base["inputs"]["source"] == row["inputs"]["source"]
        and base["bound"] == row["bound"],
        "different matched problem",
    )
    check(base["blocked_keys"] == row["blocked_keys"], "changed blocked work")
    x = row["paired"]["economics"]
    comparable = (
        bool(base["known_priced"])
        and base["known_priced"] == row["known_priced"]
        and base["known_finished"] == row["known_finished"]
    )
    check(
        x["comparable"] is comparable and not x["newly_blocked"],
        "hidden loss of coverage",
    )
    for field, key in (("finish", "known_finished"), ("price", "known_priced")):
        before, after = set(base[key]), set(row[key])
        check(
            x["lost_" + field] == sorted(before - after)
            and x["gained_" + field] == sorted(after - before),
            "wrong coverage difference",
        )
    check(
        x["covered_change"]
        == (row["subtotal"] - base["subtotal"] if comparable else None)
        and x["total_change"]
        == (
            row["penalty"] - base["penalty"]
            if comparable and base["penalty"] is not None
            else None
        ),
        "incorrect or incomparable savings",
    )
    churn(row["paired"]["dispatch"], base["next_shift"], row["next_shift"])
    check(row["paired"]["dispatch"]["kept"] >= row["protected"], "protected comparison")


def audit_seats(c, p, approval, r, *, witnesses=False):
    """Reconstruct pre-preference names and check rank targets from the credentials."""
    from experience import verify_schedule_priority
    from fleet_crew import metrics
    from fleet_slack import margins, verify_margin

    work = []
    lead = {b.key: b for b in p.work if b.start < c.cutoff + 480}
    check(set(lead) == p.crew_choices.keys(), "incomplete preference detail")
    actual = margins(c, p, lead)
    roster = c.slots[0].roster
    checked = 0
    for b in p.work:
        if b.key not in lead:
            work.append(b)
            continue
        row = p.crew_choices[b.key]
        j = c.jobs[b.key]
        check(
            row["training_minutes"] == 150 and len(row["seats"]) == len(b.crew),
            "staffing declaration",
        )
        slack = actual[b.key]
        check(
            slack.minutes == row["slack_minutes"]
            and same(asdict(slack.witness) if slack.witness else None, row["witness"]),
            "stale slack witness",
        )
        kind = (
            "unknown"
            if slack.minutes is None
            else "development"
            if slack.minutes >= 150
            else "critical"
        )
        before = []
        opportunity = False
        for i, d in enumerate(row["seats"]):
            worker = b.crew[i]
            role = j.roles[i]
            old = d["before"]
            before.append(old)
            check(
                (
                    d["soi"],
                    d["position"],
                    d["role"],
                    d["start"],
                    d["mode"],
                    d["after"],
                    d["bemsid"],
                )
                == (b.key, i, role, b.start, kind, worker, roster[worker].bemsid),
                "seat identity",
            )
            levels = {}
            if (
                b not in c.locks
                and c.is_operation(b.key)
                and role in ("work", "specialist")
                and kind != "unknown"
            ):
                for name, person in roster.items():
                    if (
                        person.pool != role
                        or person.team != j.team
                        or not person.bemsid
                    ):
                        continue
                    end = b.start + j.minutes
                    if person.valid_from > b.start or end > person.valid_until:
                        continue
                    credentials = {
                        x.name
                        for x in person.holdings
                        if x.active and x.start <= b.start and x.end >= end
                    }
                    if any(
                        not credentials.intersection(group) for group in j.requirements
                    ):
                        continue
                    family = approval.families.get(b.key, b.key)
                    rec = approval.latest.get((person.bemsid, family, role))
                    if rec and rec.approved and rec.expires >= end:
                        levels[name] = rec.level
            if old not in levels or len(set(levels.values())) < 2:
                check(
                    old == worker and d["satisfied"] is None and d["target"] is None,
                    "unapproved staff preference",
                )
            else:
                target = (max if kind == "critical" else min)(levels.values())
                check(
                    d["target"] == target
                    and d["assigned"] == levels[worker]
                    and d["original"] == levels[old]
                    and d["satisfied"] is (levels[worker] == target)
                    and abs(target - levels[worker]) <= abs(target - levels[old]),
                    "wrong experience target",
                )
                opportunity = True
        if kind == "development" and opportunity:
            checked += 1
            if witnesses:
                verify_margin(c, p, b.key, slack)
        work.append(replace(b, crew=tuple(before)))
    check(
        checked == r["training_witnesses"] and metrics(p) == r["crew"],
        "wrong worker summary",
    )
    from verify import verify

    original = replace(p, work=work, crew_choices={})
    verify(c, original)
    verify_schedule_priority(c, original, p)
    return original


def files(home, source, rows, history, labels, policy, *, suite, witnesses=False):
    """Fresh source reconstruction with every input and appointment still in scope."""
    from benchmark import restore, capture_reference, changes
    from fleet_board import render
    from fleet_bound import lower_bound
    from fleet_cycle import Previous, commitments, forecast_summary, transition
    from fleet_intake import read
    from refresh import Store
    from shift_cycle import restore as thaw
    from verify import verify, verify_board

    scene = rows[0]["scene"]
    sample = read(home / "source", Store(CAL, zone=ZONE), scene, source, "full")
    c = sample.case

    def common(x):
        return {
            k: v
            for k, v in x.items()
            if k not in ("fetched", "reused", "mode", "fallback")
        }

    current = {}
    economic = {}
    for row in rows:
        label = row["label_key"]
        directory = home / scene / label
        check(
            common(row["inputs"]) == common(sample.report),
            "source differs from full rebuild",
        )
        check(
            json.loads((directory / "cycle.json").read_bytes())
            == {k: v for k, v in row.items() if k != "paired"},
            "different timing receipt",
        )
        saved = (directory / "forecast.json").read_bytes()
        details = (directory / "crew.json").read_bytes()
        html = (directory / "lead.html").read_bytes()
        frozen = thaw((directory / "dispatch.json").read_bytes())
        check(
            row["forecast"] == digest(saved)
            and row["board"] == digest(html)
            and row["crew_id"] == digest(details)
            and row["plan_id"] == frozen.id,
            "different artifacts",
        )
        plan = replace(restore(saved), crew_choices=json.loads(details))
        verify(c, plan)
        check_observations(suite, row, SCENES.index(scene), c, plan)
        check(
            plan.finish == row["finishes"] and plan.penalties == row["prices"],
            "forecast outcome mismatch",
        )
        original = audit_seats(c, plan, sample.evidence, row, witnesses=witnesses)
        if label in ("capacity", "closeout", "restart"):
            economic[label] = original, row
        check(
            all(row[k] == v for k, v in forecast_summary(c, plan).items()),
            "different census or cost",
        )
        check(
            same(asdict(lower_bound(c, plan)), row["bound"]), "bound does not reproduce"
        )
        snapshot = capture_reference(
            c, plan, 480, sample.report["normalized"], sample.report["assumptions"]
        )
        check(
            snapshot == frozen and html == render(c, plan, frozen),
            "board does not match accepted plan",
        )
        cells = verify_board(c, plan, html, three_shift=True)
        check(
            row["cells"] == digest(encode(cells)) and len(cells) == row["display_rows"],
            "displayed work mismatch",
        )
        work, duties, following, visits = commitments(c, plan)
        check(
            (len(work), len(duties), len(following), len(visits))
            == (
                row["next_shift"],
                row["appointments"],
                row["projection"],
                row["projected_duties"],
            ),
            "separate commitments and forecast windows",
        )
        delta = transition(history.get(label), frozen, work, duties)
        check(
            all(row[k] == v for k, v in delta.items()),
            "closing credit or churn mismatch",
        )
        history[label] = Previous(frozen, following, visits)
        current[label] = work
    for row in rows:
        check(
            changes(current[labels[0]], current[row["label_key"]])
            == row["paired"]["dispatch"],
            "different dispatch comparison",
        )
    if economic and economic["capacity"][1]["status"] != "LIMIT":
        capacity = economic["capacity"][0]
        movements(c, capacity, *economic["closeout"], policy)
        if economic["closeout"][1]["status"] != "LIMIT":
            restart_path(
                c, capacity, economic["closeout"][0], *economic["restart"], policy
            )
    print("Reconstructed full inputs, artifacts and staffing", scene, flush=True)


def search_path(row):
    """The full economic path without runtime-dependent trial or window clocks."""
    steps = []
    for trial in row["trials"]:
        step = {k: v for k, v in trial.items() if k != "seconds"}
        if "slices" in step["details"]:
            step["details"] = step["details"] | {
                "slices": [
                    {k: v for k, v in s.items() if k != "seconds"}
                    for s in step["details"]["slices"]
                ]
            }
        steps.append(step)
    return steps


def audit(doc, home=None, *, witnesses=False):
    assert_baseline()
    size, suite = doc["size"], doc["suite"]
    check(
        size in (9000, 18000, 50000)
        and suite in SUITES
        and doc["scenario"] == "synthetic-economic-fleet"
        and doc["version"] == 3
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
        and doc["zone"] == "America/New_York"
        and doc["display"] == "complete-chromium-1440-390"
        and doc["matrix"] in ("methods", "refresh")
        and doc["offset"]
        in range(len(METHODS) if doc["matrix"] == "methods" else len(MODES))
        and (
            doc["refresh_method"] is None
            if doc["matrix"] == "methods"
            else doc["refresh_method"] in METHODS
        ),
        "wrong benchmark",
    )
    check(
        doc["budget"] == dict(limit_s=900, verify_s=120, publication_s=45)
        and doc["preference"]
        == dict(enabled=True, roles=["specialist", "work"], training_minutes=150),
        "unequal or relaxed budgets",
    )
    check(
        doc["implementation"] == implementation()
        and len(doc["git"]) == 40
        and key_ok(doc["source"]),
        "unmatched implementation",
    )
    labels = METHODS if doc["matrix"] == "methods" else MODES
    rows = doc["rows"]
    per_cut = len(labels)
    check(len(rows) == len(SCENES) * per_cut, "missing path")
    if home:
        settings = json.loads((home / "settings.json").read_bytes())
        check(
            settings == {k: v for k, v in doc.items() if k != "rows"},
            "changed benchmark settings",
        )
    previous = {}
    history = {}
    supplement = supplements(SUITES[suite])
    assumptions = digest(encode(supplement))
    for i, scene in enumerate(SCENES):
        group = rows[per_cut * i : per_cut * (i + 1)]
        ref = next((r for r in group if r["label_key"] == labels[0]), None)
        check(ref is not None, "missing control")
        for j, r in enumerate(group):
            label = labels[(i + j + doc["offset"]) % per_cut]
            method, mode = (
                (label, "reuse")
                if doc["matrix"] == "methods"
                else (doc["refresh_method"], label)
            )
            check(
                (r["label_key"], r["method"], r["scene"]) == (label, method, scene),
                "unmatched order",
            )
            cutoff = clock(r, i)
            active = inventory(r, i, size, mode)
            check_observations(suite, r, i)
            check(
                r["inputs"]["assumptions"] == assumptions,
                "different tariff and qualification sources",
            )
            reprice(r, i, active, cutoff, supplement["terms"])
            staff(r)
            consecutive(previous.get(label), r)
            previous[label] = r
            trials(r, ref)
            receipt(r, doc["policy"])
            pair(ref, r)
            if doc["matrix"] == "refresh":
                check(
                    all(
                        ref[k] == r[k]
                        for k in (
                            "plan_id",
                            "forecast",
                            "board",
                            "cells",
                            "crew_id",
                            "closure",
                            "churn",
                        )
                    )
                    and search_path(ref) == search_path(r),
                    "refresh paths disagree",
                )
        if doc["matrix"] == "methods":
            # Reproduce the prior verified incumbents exactly up to the new
            # step. A different prefix would invalidate the ablation.
            by_label = {r["method"]: r for r in group}
            for older, newer in zip(METHODS, METHODS[1:]):
                old = by_label[older]
                new = by_label[newer]
                if old["status"] != "LIMIT" and new["status"] != "LIMIT":
                    check(
                        search_path(old) == search_path(new)[: len(old["trials"])],
                        "changed incumbent before next method",
                    )
        if home:
            files(
                home,
                doc["source"],
                group,
                history,
                labels,
                doc["policy"],
                suite=suite,
                witnesses=witnesses,
            )
    return summary(doc)


def merged(rows, section):
    return dict(
        sum((Counter(r[section]) for r in rows if r[section] is not None), Counter())
    )


def summarize(group):
    ordinary = [r for r in group if r["ordinary"]]

    def timed(rows, key):
        return round(max(r[key] for r in rows), 4)

    priced = [r for r in group if r["paired"]["economics"]["total_change"] is not None]
    partial = [
        r
        for r in group
        if r["penalty"] is None and r["paired"]["economics"]["comparable"]
    ]
    full_changes = [r["paired"]["economics"]["total_change"] for r in priced]
    subtotal_changes = [r["paired"]["economics"]["covered_change"] for r in partial]
    full_mean = sum(r["penalty"] for r in priced) / len(priced)
    opportunities = {}
    for mode in ("critical", "development"):
        counts = Counter()
        for r in group:
            counts.update(r["crew"][mode])
        opportunities[mode] = dict(counts)
    return dict(
        known=len(priced),
        partial=len(partial),
        unmatched=len(group) - len(priced) - len(partial),
        full_mean=round(full_mean, 2),
        mean_change=round(sum(full_changes) / len(full_changes), 2),
        full_wins=sum(x < 0 for x in full_changes),
        partial_wins=sum(x < 0 for x in subtotal_changes),
        worst_total_change=max(full_changes),
        worst_regression=max(0, *full_changes),
        worst_partial_change=max(subtotal_changes),
        upper_gap_pct=round(
            100
            * max(
                (r["penalty"] - r["bound"]["total"]) / r["bound"]["total"]
                for r in priced
            ),
            3,
        ),
        median_board_s=round(median(r["board_s"] for r in ordinary), 4),
        max_board_s=timed(ordinary, "board_s"),
        max_forecast_s=timed(ordinary, "forecast_s"),
        initial_board_s=group[0]["board_s"],
        initial_forecast_s=group[0]["forecast_s"],
        recovery_board_s=group[-1]["board_s"],
        recovery_forecast_s=group[-1]["forecast_s"],
        fallback_board_s=group[5]["board_s"],
        churn=merged(group, "churn"),
        paired_churn=merged([r["paired"] for r in group], "dispatch"),
        crew=opportunities,
        verified=len(group),
        timeouts=sum(r["status"] == "LIMIT" for r in group),
    )


def summary(doc):
    labels = METHODS if doc["matrix"] == "methods" else MODES
    methods = {
        label: summarize([r for r in doc["rows"] if r["label_key"] == label])
        for label in labels
    }
    return dict(
        suite=doc["suite"], matrix=doc["matrix"], jobs=doc["size"], paths=methods
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("report", type=Path)
    cli.add_argument("--files", action="store_true")
    cli.add_argument(
        "--witnesses",
        action="store_true",
        help="also independently replay every development witness",
    )
    args = cli.parse_args()
    check(not args.witnesses or args.files, "--witnesses needs --files")
    result = audit(
        json.loads(args.report.read_bytes()),
        args.report.parent if args.files else None,
        witnesses=args.witnesses,
    )
    print(json.dumps(result, indent=2, sort_keys=True))
