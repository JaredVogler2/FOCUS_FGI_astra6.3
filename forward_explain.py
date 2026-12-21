"""Source-bound explanations of as-known material and hold dates."""

from datetime import datetime
import re
from zoneinfo import ZoneInfo

from fleet_source import ZONE


INTENT = re.compile(
    r"\b(?:fleet (?:plan|outlook)|arrival outlook|outlook|ecd cap|capped ecd|3[- ]week cap|three[- ]week cap)\b",
    re.I,
)
MATERIAL = re.compile(
    r"\b(?:etracs?|parts?|ecds?|cap(?:ped)?|arrival[s]?|shortages?|holds?|conditional|valve|sim-long|sim-impact|0013|0029)\b",
    re.I,
)


def local(t):
    if not t:
        return "unknown"
    if len(t) == 10:
        return t
    return (
        datetime.fromisoformat(t)
        .astimezone(ZoneInfo(ZONE))
        .strftime("%Y-%m-%d %H:%M ET")
    )


def part_text(p):
    head = f"{p['part']} · {p['impact']} · line {p['line']} · SOI {p['soi']}. Original ECD {local(p['ecd'])}. "
    if p["actual_arrival"]:
        body = f"Actual arrival {local(p['actual_arrival'])} cleared this part restriction."
    elif p["capped"]:
        body = f"The 3-week cap used {local(p['used_at'])} for scheduling. The original ECD is unchanged."
    elif p["overdue"]:
        body = f"Overdue with no actual arrival. The forecast provisionally used {local(p['used_at'])}. Request a new ECD."
    else:
        body = f"Scheduled from {local(p['used_at'])} using the supplier estimate."
    risk = p.get("risk")
    if risk and risk["booking_gap_minutes"]:
        body += f" Delivery is needed {risk['booking_gap_minutes']:,} minutes before the supplier date to meet the booked start."
        amount = risk["minimum_aircraft_penalty_increase"]
        if amount:
            body += f" If the supplier date holds, the added charge for {p['aircraft']} alone is at least {amount:,} synthetic units. Fleet impact is unknown."
        elif amount is None:
            body += " Added charge unknown."
    prior = next((h for h in reversed(p["history"][:-1]) if h["capped"]), None)
    if prior and not p["capped"]:
        body += f" An earlier plan capped the {local(prior['ecd'])} ECD at {local(prior['used_at'])}."
    return (
        head
        + body
        + f" Forecast SOI start {local(p['scheduled'])}. {p['successors']} downstream SOIs."
    )


def hold_text(h):
    return (
        f"{h['aircraft']} · {h['hold']}. Estimated clearance {local(h['estimate'])} for {h['affected']:,} jobs. "
        "This separate synthetic estimate does not release the hold."
    )


def explain(info, question="", *, aircraft=None, job=None):
    parts = info["parts"]
    holds = info["holds"]
    if aircraft:
        parts = [
            p
            for p in parts
            if p["aircraft"] == aircraft and (not job or job == p["soi"])
        ]
        holds = [h for h in holds if h["aircraft"] == aircraft]
    matches = [
        p
        for p in parts
        if any(
            k.lower() in question.lower()
            for k in (
                p["line"],
                p["part"],
                p["impact"],
                p["soi"],
                p["name"].split()[-1],
            )
        )
    ]
    if matches:
        parts = matches
        holds = []
    elif re.search(r"\bcap(?:ped)?\b", question, re.I):
        parts = [p for p in parts if any(x["capped"] for x in p["history"])]
        holds = []
        if not parts:
            return (
                "No part was capped by this cutoff. The forecast limits ECDs to three local calendar weeks from the cutoff.",
                [],
                [],
            )
    elif re.search(r"\bholds?\b", question, re.I):
        parts = []
    elif not aircraft and not re.search(r"\bconditional\b", question, re.I):
        holds = []
    if not parts and not holds:
        return "No matching part or hold has been recorded at this cutoff.", [], []
    words = [part_text(p) for p in parts] + [hold_text(h) for h in holds]
    if holds or any(p["restricted"] for p in parts):
        words.append(
            "Affected SOIs and successors stay off firm dispatch until availability is confirmed."
        )
    return (
        " ".join(words),
        list(dict.fromkeys(x["aircraft"] for x in parts + holds)),
        [p["soi"] for p in parts],
    )


def bound(view):
    label = (
        "Fully priced fleet"
        if view["penalty"] is not None
        else f"Fleet total unknown. Same {view['priced']} priced aircraft"
    )
    proof = view["quality"]
    share = proof["captured_bp"] if proof else None
    source = "independent integer lower bound" if proof else "resource lower bound"
    return (
        f"{label}. Selected cost {view['subtotal']:,} units. "
        f"The {source} is {view['covered_bound']:,} units. "
        f"The maximum remaining improvement on that set is {view['subtotal'] - view['covered_bound']:,} units. Optimality is unproved."
        + (
            f" The chosen plan captured at least {share / 100:.2f}% of the possible improvement."
            if share is not None
            else ""
        )
    )
