"""Triage live observations without amending any accepted assignment or score.

The public replay has delayed postings. The small set of additional support
signals below is an explicitly synthetic input stream for testing responses.
A request, a clearance and an actual completion have different authorities.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass

from etrac import minute, stamp
from fleet_claims import LABELS, ROUTES
from fleet_intake import require

ORDER = ("act", "watch", "check", "handoff", "monitor", "done")
SIGNALS = {
    "material": "Locate the kit and confirm delivery to the work area with Fulfillment.",
    "tool": "Confirm a serviceable tool or approved replacement with Tool support.",
    "inspection": "Confirm the inspection window with Quality. Keep the quality gate in force.",
    "missing": "Send the missing job link to Manufacturing and Industrial Engineering for review. Keep the current network in force.",
    "crew": "Check qualified coverage on this shift. Escalate a gap to the lead.",
    "pace": "Check remaining work with the assigned crew and protect the next handoff.",
    "posting": "Reconcile the reported finish with the completion feed before releasing work.",
    "clear": "Recheck work status. A resolved request does not complete an SOI.",
}
LABEL = {
    **LABELS,
    "crew": "Crew support requested",
    "pace": "Projected overrun",
    "posting": "Reported finish",
    "clear": "Request cleared",
}
OWNER = {
    **{k: " + ".join(v) for k, v in ROUTES.items()},
    "crew": "Shift lead",
    "pace": "Shift lead",
    "posting": "Shift lead",
    "clear": "Shift lead",
}


@dataclass(frozen=True)
class Policy:
    response_minutes: int = 20
    refresh_minutes: int = 90

    def __post_init__(self):
        require(
            all(
                type(x) is int and x > 0
                for x in (self.response_minutes, self.refresh_minutes)
            ),
            "Expected positive response and freshness thresholds",
        )


@dataclass(frozen=True)
class Signal:
    job: str
    kind: str
    effective: int
    recorded: int
    estimate: int | None = None


def samples(rows):
    """Only use opening fields. Selection stays fixed across time and filters."""
    windows = defaultdict(list)
    for r in rows:
        windows[minute(r["start"]), r["team"]].append(r)
    for (start, team), group in sorted(windows.items()):
        names = sorted(group, key=lambda r: (r["protected"], r["job"]))
        demos = (
            ("inspection", "pace")
            if team == "qa"
            else ("material", "tool", "crew", "missing", "pace", "posting")
        )
        for i, (kind, r) in enumerate(zip(demos, names)):
            due = minute(r["end"])
            when = start + 5 + i if kind != "posting" else due - 1
            yield Signal(
                r["job"], kind, when, when + 3, due + 25 if kind == "pace" else None
            )
            if kind == "tool":
                yield Signal(r["job"], "clear", start + 43, start + 55)
            if kind == "material":
                # A fresh status check is a new observation, not a backdate.
                yield Signal(r["job"], kind, start + 100, start + 105)


def visible_signals(events, at):
    """Use event time and recorded time. Detect conflicting latest revisions."""
    revisions = {}
    for obs in events:
        if obs.effective > at or obs.recorded > at:
            continue
        require(
            obs.kind in SIGNALS
            and obs.effective <= obs.recorded
            and (obs.estimate is None or obs.estimate >= obs.effective),
            "Bad support observation",
        )
        tag = (obs.job, obs.effective, obs.recorded)
        require(
            tag not in revisions or revisions[tag] == obs, "Conflicting observations"
        )
        revisions[tag] = obs
    return {key[0]: revisions[key] for key in sorted(revisions)}


def reason(row, at, signal, policy, closed):
    """Return the strongest supported action. Never infer a miss from silence."""
    lead = "Shift lead"
    if row["state"] in ("Completed", "Confirmed"):
        return (
            "done",
            "Completion confirmed",
            lead,
            "No intervention. Retain the completion evidence.",
        )
    if closed:
        if row["state"] == "Still open":
            return (
                "handoff",
                "Still open at close",
                lead,
                "Check captured evidence and log any missing reason with the team.",
            )
        return (
            "check",
            "Unresolved closure",
            "Data steward",
            "Reconcile missing evidence with the closing source.",
        )
    if row["state"] == "Blocked" and row["etracs"]:
        return (
            "act",
            "Active part restriction",
            "Fulfillment",
            "Confirm the impacted line, part and arrival. Keep the restriction until cleared.",
        )
    if signal and signal.kind != "clear":
        k = signal.kind
        if at - signal.effective > policy.refresh_minutes:
            return (
                "check",
                "Stale support report",
                OWNER[k],
                "Request a current status before escalating. " + LABEL[k] + ".",
            )
        if k == "posting":
            return "check", "Posting pending", lead, SIGNALS[k]
        if k == "pace":
            if signal.estimate is not None and signal.estimate > minute(row["end"]):
                return "watch", LABEL[k], OWNER[k], SIGNALS[k]
        else:
            return "act", LABEL[k], OWNER[k], SIGNALS[k]
    if row["waiting_for"] and minute(row["start"]) <= at + policy.response_minutes:
        return (
            "check",
            "Predecessor unconfirmed",
            lead,
            "Check full predecessor completion. Missing evidence alone does not establish a delay.",
        )
    if row["due"]:
        return (
            "check",
            "Completion unconfirmed",
            lead,
            "Check with the assigned crew and reconcile the source posting. No miss has been inferred.",
        )
    if signal and signal.kind == "clear":
        return "monitor", LABEL["clear"], lead, SIGNALS["clear"]
    return (
        "monitor",
        "No open signal",
        lead,
        "Monitor the assigned work against its due time.",
    )


def prioritize(ledger, members, economics, *, events=None, policy=Policy()):
    at = minute(ledger["asof"])
    rows = ledger["items"]
    keys = {x["job"] for x in rows}
    require(
        len(keys) == len(rows) == ledger["planned"],
        "Duplicate or missing board commitments",
    )
    observed = visible_signals(samples(rows) if events is None else events, at)
    require(observed.keys() <= keys, "Signal on unknown commitment")
    downstream = defaultdict(set)
    for r in rows:
        for parent in r["waiting_for"]:
            downstream[parent].add(r["job"])
    paired = defaultdict(list)
    for t in economics:
        if t["parent"]:
            paired[t["parent"]].append(t)
    result = []
    for r in rows:
        if r["team"] not in members:
            continue
        k = r["job"]
        event = observed.get(k)
        tier, cause, owner, action = reason(r, at, event, policy, ledger["closed"])
        due = minute(r["end"])
        # A response target is deliberately separate from certified slack.
        respond = None
        suggestion = None
        if tier == "act":
            if r["state"] == "Blocked" and r["etracs"]:
                suggestion = "material"
            elif event and event.kind in ROUTES:
                suggestion = event.kind
        if tier in ("act", "watch"):
            since = event.recorded if event and not r["etracs"] else minute(r["start"])
            respond = min(due, since + policy.response_minutes)
        scenarios = paired.get(k, [])
        # Several child trials are separate alternatives. Do not sum them.
        quote = next((t for t in scenarios if t["verified"]), None)
        result.append(
            dict(
                job=k,
                soi=r["soi"],
                line=r["line_number"],
                aircraft=r["aircraft"],
                team=r["team"],
                bemsids=list(r["bemsids"]),
                start=r["start"],
                end=r["end"],
                protected=r["protected"],
                state=r["state"],
                due=r["due"],
                waiting_for=list(r["waiting_for"]),
                etracs=list(r["etracs"]),
                waiting_jobs=sorted(downstream.get(k, ())),
                slack=r["slack_minutes"],
                tier=tier,
                cause=cause,
                report_cause=suggestion,
                owner=owner,
                action=action,
                remaining=due - at,
                respond_by=stamp(respond) if respond is not None else None,
                response_minutes=respond - at if respond is not None else None,
                evidence=None
                if event is None
                else dict(
                    source="Synthetic support log",
                    label=LABEL[event.kind],
                    recorded=stamp(event.recorded),
                    effective=stamp(event.effective),
                    age=at - event.effective,
                    stale=at - event.effective > policy.refresh_minutes,
                    estimate=None if event.estimate is None else stamp(event.estimate),
                ),
                confirmed_at=r["observed"],
                finish=r["finished"],
                scenario=quote["case"] if quote else None,
                delta=quote["delta"] if quote else None,
                alternatives=len(scenarios),
            )
        )

    def order(r):
        return (
            ORDER.index(r["tier"]),
            not r["protected"],
            r["response_minutes"]
            if r["response_minutes"] is not None
            else r["remaining"],
            -len(r["waiting_jobs"]),
            r["slack"] != 0,
            r["delta"] is None,
            -(r["delta"] or 0),
            r["job"],
        )

    return sorted(result, key=order)


def group(items):
    """A non-overlapping census of SOIs, not a count of alleged causes."""
    counts = Counter(r["tier"] for r in items)
    causes = Counter((r["tier"], r["owner"], r["cause"]) for r in items)
    return dict(
        counts={t: counts[t] for t in ORDER},
        causes=[
            dict(tier=t, owner=owner, cause=cause, count=n)
            for (t, owner, cause), n in sorted(
                causes.items(), key=lambda p: (ORDER.index(p[0][0]), -p[1], p[0])
            )
        ],
    )
