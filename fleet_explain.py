"""Read-only explanations grounded in the selected economic replay."""

import re

from fleet_release import replay
from fleet_source import SCENES

INTENT = re.compile(r"\bfleet (?:replay|economics|decision[s]?)\b", re.I)
CUT = re.compile(
    r"\b(?:replay|economics|decisions?|cut|cutoff|scene)\s+("
    + "|".join(SCENES)
    + r")\b",
    re.I,
)
ID = re.compile(r"\b(A[0-9]{2})(-(?:(?:CI|added)-)?[0-9]+)?\b", re.I)


def amount(n):
    return f"{n:,} units" if n is not None else "unknown"


def aircraft_text(a):
    name = a["aircraft"]
    if a["status"] != "in_scope":
        reason = dict(
            pre_gate="before its scheduled 744",
            unknown_date="missing a scheduled 744",
            no_open_work="no remaining work",
        )
        return f"{name} is outside this cutoff. Reason for exclusion is {reason[a['status']]}. Only eligible aircraft contribute to the fleet forecast."
    anchor = (
        "The price clock is unconfirmed."
        if a["clock"] == "unconfirmed"
        else f"The price clock uses the original {a['original']} date with a {a['day_offset']}-day offset and starts {a['clock_minute']} minutes after local midnight."
    )
    change = (
        ""
        if a["change"] is None
        else f" The change from the frozen control is {a['change']:+,} units."
    )
    return (
        f"{name} has scheduled 744 on {a['scheduled']}. {anchor} Forecast {a['milestone']} is {a['finish'] or 'unknown'}. "
        f"Its modeled penalty is {amount(a['penalty'])}.{change}"
        f" With the other finishes fixed, its additional cost for an 8-hour slip is {amount(a['delay_480'])}."
    )


def query(question, context):
    """An explicit request enters a separate synthetic timeline."""
    if not (INTENT.search(question) or context.startswith("economics:")):
        return None
    requested = set(x.lower() for x in CUT.findall(question))
    if len(requested) > 1:
        raise ValueError("Choose one economic replay cutoff at a time")
    scene = next(
        iter(requested),
        context.split(":", 1)[1] if context.startswith("economics:") else "removal",
    )
    model = replay()
    view = model.summary(scene)
    links = []
    impact = view["impact"]

    def parts():
        if not impact:
            return "No ETRAC is recorded at this cutoff."
        ecd = impact["ecd"] or "unknown"
        reason = (
            "A receipt is still required, even after the ECD."
            if impact["active"]
            else "This shortage has cleared."
        )
        return (
            f"ETRAC {impact['etrac_id']} links {impact['part_number']} to "
            f"SOI {impact['soi']} on line {impact['line_number']}. "
            f"ECD {ecd}. Status {impact['ecd_state']}. {reason}"
        )

    match = ID.search(question)
    plane = {a["aircraft"]: a for a in view["aircraft"]}
    if match:
        name = match.group(1).upper()
        if name not in plane:
            raise ValueError("Unknown economic replay aircraft")
        links.append(name)
        text = aircraft_text(plane[name])
        if match.group(2) and plane[name]["status"] == "in_scope":
            job = match[0].upper()
            page = model.page(scene, aircraft=name, q=job)
            item = next((x for x in page["items"] if x["job"].upper() == job), None)
            if not item:
                text += f" {job} is absent from this open work list."
            else:
                why = (
                    item["reason"] or f"{item['start']} with {', '.join(item['crew'])}"
                )
                text += f" SOI {item['soi']} is {item['status'].lower()} ({why})."
        if (
            impact
            and name == impact["aircraft"]
            and (not match.group(2) or match[0].upper() == impact["soi"])
        ):
            text += " " + parts()
    elif re.search(r"\b(slip|delay|exposure|risk|costliest)\b", question, re.I):
        known = sorted(
            (a for a in plane.values() if a["delay_480"] is not None),
            key=lambda a: (-a["delay_480"], a["aircraft"]),
        )
        links = [a["aircraft"] for a in known[:3]]
        text = (
            "Additional modeled cost if one aircraft finishes 8 hours later, holding the others fixed. "
            + " ".join(
                f"{a['aircraft']} adds {amount(a['delay_480'])}." for a in known[:3]
            )
            + f" {view['eligible'] - len(known)} eligible aircraft have unknown exposure. Separate scenarios cannot be added or assigned to individual jobs."
        )
    elif re.search(r"\b(etracs?|parts?|ecd|receipt|shortage[s]?)\b", question, re.I):
        text = parts()
        if impact:
            links.append(impact["aircraft"])
    elif re.search(
        r"\b(crew|training|skill|experience|preference[s]?)\b", question, re.I
    ):
        c = view["crew"]
        text = (
            f"Critical assignments met {c['critical']['satisfied']} of {c['critical']['opportunities']} experience targets. "
            f"Development assignments met {c['development']['satisfied']} of {c['development']['opportunities']}. "
            f"The synthetic threshold is {view['training_minutes']} verified minutes. Qualification comes first. "
            "Only approved task assessments break ties."
        )
    elif re.search(
        r"\b(ready|time|clock|minutes|speed|seconds|fallback)\b", question, re.I
    ) and not re.search(r"\b(penalty|cost|total)\b", question, re.I):
        text = (
            f"The complete verified board took {view['board_s']:.2f} seconds. The verified forecast took {view['forecast_s']:.2f} seconds from the same origin. "
            f"This was {'an ordinary cycle' if view['ordinary'] else 'a separate cold or recovery cycle'}. Timing covers a synthetic local replay."
        )
    elif re.search(
        r"\b(blocked|unknown|scope|eligibility|missing|coverage)\b", question, re.I
    ):
        links = [a["aircraft"] for a in plane.values() if a["penalty"] is None]
        text = (
            f"{view['eligible']} aircraft eligible on the physical Eastern cutoff date. "
            f"{view['finished']} have a finish, {view['priced']} have prices and {sum(view['blocked'].values()):,} SOIs are blocked. "
            + " ".join(aircraft_text(plane[k]) for k in links)
        )
    else:
        summary = (
            f"Fleet cost is unknown. The same {view['priced']} priced aircraft have a subtotal of {amount(view['subtotal'])}. "
            f"Their subtotal changed by {view['known_change']:+,} units. No total savings can be inferred."
            if view["penalty"] is None
            else f"The best verified plan found costs {amount(view['penalty'])} for {view['eligible']} aircraft. "
            f"The change from the frozen control is {view['change']:+,} units."
        )
        changed = sorted(
            (a for a in plane.values() if a["change"] is not None),
            key=lambda a: a["change"],
        )
        extremes = [changed[0], changed[-1]] if changed else []
        links = [a["aircraft"] for a in extremes]
        text = (
            summary
            + " "
            + " ".join(
                f"{a['aircraft']} changed by {a['change']:+,}." for a in extremes
            )
        )
    return dict(
        answer=f"Synthetic fleet replay · {scene} · {view['cutoff']}. {text}",
        links=links,
        context=f"economics:{scene}",
        source="economics",
        revision=view["revision"],
        asof=view["cutoff"],
        plan_id=view["plan_id"],
        forecast_revision=view["forecast_revision"],
    )
