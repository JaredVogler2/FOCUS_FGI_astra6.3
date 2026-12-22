"""Read-only explanations grounded in the selected economic replay."""

import re

import decision_explain
import forward_explain as arrivals
from fleet_release import replay
from fleet_source import SCENES

INTENT = re.compile(r"\bfleet (?:replay|economics|decision[s]?)\b", re.I)
CUT = re.compile(
    r"\b(?:replay|economics|decisions?|plan|outlook|cut|cutoff|scene)\s+("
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


TRACE = re.compile(
    r"\b(?:trace|links?|dependencies|predecessors?|successors?|upstream|downstream|requires?|blocked|blocking|holding|tools?|certifications?)\b",
    re.I,
)
MONITOR = re.compile(
    r"\b(?:tracker|intrashift|progress|shift close|shift score)\b", re.I
)


CLOSED_REQUEST = re.compile(
    r"\b(?:closed results|performance|daily score|score(?= (?:for )?\d{4}-))\b", re.I
)
CLOSED_FILTERS = re.compile(
    r"(?:(?P<day>\d{4}-\d{2}-\d{2})"
    r"(?: (?:through|to) (?P<end>\d{4}-\d{2}-\d{2}))?"
    r"(?: shift (?P<shift>[123]))?)?"
    r" ?(?:for )?(?P<unit>position [123]|team (?:work|qa)|mbu (?:assembly|inspection))?",
    re.I,
)
GAP = re.compile(
    r"\b(?:optimality gap|lower bound|how much better|remaining improvement)\b", re.I
)


def closed_results(model, scene, question, request):
    """Only completed earlier shifts, using the same ledger as Results."""
    from fleet_results import performance

    if scene == SCENES[0]:
        return "There are no closed shifts yet. A score needs the following source snapshot."
    query = " ".join(
        question[request.end() :].lower().strip(" ?.").split()
    ).removeprefix("for ")
    match = CLOSED_FILTERS.fullmatch(query)
    # Never answer a narrower request with the whole site or latest shift.
    if (
        not match
        or (request[0].lower() == "daily score" and not match["day"])
        or re.search(
            r"\b(?:team|position|mbu|shift|20\d\d)\b", question[: request.start()], re.I
        )
    ):
        return (
            "Choose one closed period. Try performance 2031-01-02 shift 3 or "
            "performance 2031-01-02 to 2031-01-03 for MBU Assembly."
        )
    filters = {}
    title = "Latest closed shift"
    day, end = match["day"], match["end"]
    if day:
        filters = (
            dict(period="range", start=day, end=end)
            if end
            else dict(period="day", date=day)
        )
        title = f"Credit dates {day} through {end}" if end else f"Credit date {day}"
        if match["shift"]:
            filters["duty"] = match["shift"]
            title += f" · shift {match['shift']}"
    if match["unit"]:
        group, _, name = match["unit"].partition(" ")
        level, unit = {
            "position": ("superintendent", f"Position {name}"),
            "team": ("team", name),
            "mbu": ("mbu", name.title()),
        }[group]
        filters.update(level=level, unit=unit)
        title += f" · {match['unit']}"
    result = performance(model, scene, **filters)["results"]
    if not day:
        (selected,) = (r for r in result["trend"] if r["selected"])
        title += f" · {selected['credit_date']} shift {selected['shift_number']}"
    coverage = result["coverage"]
    text = f"{title}. {coverage['closed']} of {coverage['expected']} shifts closed. "
    if result["score"] is None:
        return text + "Score withheld. Check missing shifts, evidence or eligible work."
    pool = result["summary"]
    return (
        text + f"Score {result['score']:.1f} of 100. "
        f"{pool['P']:,} of {pool['B']:,} planned standard person-minutes were confirmed. "
        "Synthetic teams and positions. Only postings against the original commitments earn credit."
    )


METHOD_REQUEST = re.compile(
    r"\b(?:why (?:this|that|the chosen|the selected) (?:method|algorithm|scheduler)"
    r"|(?:which|what) (?:scheduling )?(?:method|algorithm|scheduler)"
    r"|(?:method|algorithm|scheduler) (?:chosen|selected|comparison|decision)"
    r"|scheduling study|compare (?:the )?(?:methods|algorithms|schedulers))\b",
    re.I,
)


def explain_method(view, scene, timeline):
    """Only explain a global method decision tied to the inspected release."""
    from fleet_study_view import results

    doc = results(timeline=timeline)
    case = next(
        c for c in doc["cases"] if c["suite"] == "heldout" and c["scene"] == scene
    )
    if (
        doc["method"] != view["method"]
        or doc["timeline"] != timeline
        or case["selected_subtotal"] != view["subtotal"]
        or case["plan_id"] != view["plan_id"]
        or case["revision"] != view["revision"]
        or case.get("availability_revision") != view.get("availability_revision")
    ):
        raise ValueError("Study and inspected cutoff differ")
    choice = next(m for m in doc["methods"] if m["method"] == doc["method"])
    costs = choice["full"]
    rule = (
        "The frozen baseline stayed in place."
        if doc["method"] == "baseline"
        else "Selection required improvements on development and unseen cases, no matched cost increases and verified delivery within the ordinary time limit."
    )
    text = (
        f"{choice['name']} was selected across the study. {choice['approach']} "
        f"Against the frozen baseline on {costs['cases']} fully priced cutoffs, "
        f"it had {costs['wins']} wins, {costs['ties']} ties and {costs['losses']} losses. "
        f"The mean excludes {choice['partial']['cases']} partial cutoffs. "
        f"{choice['passed']} of {choice['ordinary']} ordinary boards passed. {rule} "
        f"{doc['selection_reason']} "
        "This is the best verified plan found. Optimality is unproved."
    )
    return text, doc["revision"]


def improvement(view, scene):
    """Report the independently checked bound on this measured cutoff."""
    from fleet_study_view import results

    report = results(cohort="heldout")
    row = next(x for x in report["cases"] if x["scene"] == scene)
    if (row["plan_id"], row["revision"], row["selected_subtotal"]) != (
        view["plan_id"],
        view["revision"],
        view["subtotal"],
    ):
        raise ValueError("Study and inspected cutoff differ")
    q = row["quality"]
    head = (
        "Fully priced fleet."
        if q["full"]
        else f"Fleet total unknown. Only the same {row['priced']} priced aircraft are compared."
    )
    share = q["captured_bp"]
    return (
        f"{head} Selected cost {amount(row['selected_subtotal'])}. "
        f"Independent lower bound {amount(q['lower'])}. Any better schedule could save at most "
        f"{amount(q['remaining'])}. The bound may be unattainable."
        + (
            f" At least {share / 100:.2f}% of possible improvement from the frozen baseline was captured."
            if share is not None
            else ""
        )
    )


def network(model, scene, key):
    """Ground an explanation in the exact SOI and the adjacent graph edges."""
    from fleet_follow import job

    record = job(model, scene, key)
    links = [key]
    text = []
    for title, name in [
        ("Predecessors", "predecessors"),
        ("Successors in scope", "successors"),
    ]:
        rows = record[name]
        if not rows:
            text.append(f"{title} · none here.")
            continue
        sample = rows[:4]
        links.extend(x["job"] for x in sample if x["traversable"])
        detail = ", ".join(
            f"{x['job']} ({x['relation']}, {x['lag_minutes']:+d} min, {x['state']})"
            for x in sample
        )
        text.append(
            f"{title} · {detail}"
            + (
                f" and {len(rows) - len(sample)} more."
                if len(rows) > len(sample)
                else "."
            )
        )
    requirements = record["requirements"]
    cert = (
        "unknown"
        if requirements is None
        else " and ".join(" or ".join(g) for g in requirements) or "none specified"
    )
    text.append(
        f"Required roles · {', '.join(record['roles'])}. Certifications for each worker · {cert}. Tool · {record['tool'] or 'none specified'}."
    )
    return " ".join(text), list(dict.fromkeys(links))


def observations(model, scene, question):
    """Require an explicit choice to expose the following snapshot."""
    from fleet_follow import tracker

    requested = re.search(r"\bminute\s+(\d+)\b", question, re.I)
    minute = (
        int(requested[1])
        if requested
        else 480
        if re.search(r"\b(close|closed|final)\b", question, re.I)
        else 360
    )
    if minute == 480 and scene == SCENES[-1]:
        return "There is no next snapshot. The shift cannot be scored.", model.row(
            scene
        )["cutoff"]
    row = tracker(model, scene, minute)
    label = "Shift close" if row["closed"] else "Provisional"
    score = (
        "Shift score is withheld."
        if row["score"] is None
        else f"Shift score is {row['score']:.1f}."
    )
    return (
        f"{label} at minute {minute}. {row['confirmed']} confirmed of {row['planned']} frozen SOIs. "
        f"{row['due_unconfirmed']} due without confirmation. {score} "
        "Standard confirmations post at the next cutoff. These synthetic observations are independent of the plan."
    ), row["asof"]


def query(question, context):
    """An explicit request enters a separate synthetic timeline."""
    command = decision_explain.INTENT.search(question)
    forward = (
        bool(arrivals.INTENT.search(question))
        or (context.startswith("outlook:") and not INTENT.search(question))
        or bool(
            command
            and not INTENT.search(question)
            and not context.startswith("economics:")
        )
    )
    if not (forward or INTENT.search(question) or context.startswith("economics:")):
        return None
    requested = set(x.lower() for x in CUT.findall(question))
    if len(requested) > 1:
        raise ValueError("Choose one economic replay cutoff at a time")
    channel = "outlook" if forward else "economics"
    default = "busy" if forward else "removal"
    scene = next(
        iter(requested),
        context.split(":", 1)[1] if context.startswith(channel + ":") else default,
    )
    if forward:
        import forward_release

        model = forward_release.replay()
    else:
        model = replay()
    view = model.summary(scene)
    links = []
    jobs = []
    asof = view["cutoff"]
    impact = view["impact"]
    extra = {}

    def parts():
        if not impact:
            return "No ETRAC is recorded at this cutoff."
        ecd = impact["ecd"] or "unknown"
        reason = (
            "An actual arrival is still required for firm dispatch."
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
    if forward and command:
        text, links, jobs, asof, extra = decision_explain.explain(
            model, scene, question, match
        )
    elif re.search(
        r"\b(customer inspections?|inspection visits?|ci (?:rework|tags?|findings?|checks?)|write[- ]?up|revalidat(?:e|ion)|check-\d+)\b",
        question,
        re.I,
    ):
        from fleet_inspection import explain

        text, links, jobs = explain(model, scene, question)
        extra["section"] = "inspections"
    elif match:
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
                status = (
                    "conditional forecast"
                    if item.get("conditional")
                    else item["status"].lower()
                )
                text += f" SOI {item['soi']} is {status} ({why})."
                jobs.append(item["job"])
                if TRACE.search(question):
                    details, jobs = network(model, scene, item["job"])
                    text += " " + details
        if forward and plane[name]["status"] == "in_scope":
            if match.group(2) and jobs:
                from fleet_follow import job as get_job

                conditions = get_job(model, scene, jobs[0])["conditions"]
            elif not match.group(2):
                conditions = dict(
                    parts=[
                        p
                        for p in view["availability"]["parts"]
                        if p["aircraft"] == name
                    ],
                    holds=[
                        h
                        for h in view["availability"]["holds"]
                        if h["aircraft"] == name
                    ],
                )
            else:
                conditions = None
            if conditions and (conditions["parts"] or conditions["holds"]):
                reason, _, sources = arrivals.explain(conditions, "conditional")
                text += " " + reason
                jobs = list(dict.fromkeys(jobs + sources))
        elif (
            impact
            and name == impact["aircraft"]
            and (not match.group(2) or match[0].upper() == impact["soi"])
        ):
            text += " " + parts()
    elif re.search(
        r"\b(excuses?|excused|relief|reason log|missing predecessors?|missing precedence|partial release|searching for (?:a )?part)\b",
        question,
        re.I,
    ):
        text = (
            "Every SOI still open at close is logged. Missing links go to Manufacturing engineering and Industrial engineering. "
            "Missing parts and search time go to Fulfillment. These reports never reduce the target. "
            "A partial release stays in the log. Finish prerequisites require full SOI completion. "
            "Signals alone grant no relief. A recorded delay needs both engineering desks to verify unavailability throughout the assignment. "
            "Only a verified whole miss with technical confirmation and independent approval can adjust the target. "
            "Use the team reason log to see the reports available in your session."
        )
        extra["section"] = "blockers"
    elif re.search(
        r"\b(certifications?|scarce certs?|training (?:priorities|needs|opportunities)|courses?|skill gaps?)\b",
        question,
        re.I,
    ):
        from fleet_training import explain_training

        text, jobs = explain_training(model, scene)
        extra["section"] = "training"
    elif request := CLOSED_REQUEST.search(question):
        text = closed_results(model, scene, question, request)
    elif METHOD_REQUEST.search(question):
        text, extra["study_revision"] = explain_method(
            view, scene, "outlook" if forward else "control"
        )
    elif GAP.search(question):
        text = arrivals.bound(view) if forward else improvement(view, scene)
    elif MONITOR.search(question):
        text, asof = observations(model, scene, question)
    elif forward and arrivals.MATERIAL.search(question):
        text, links, jobs = arrivals.explain(view["availability"], question)
        if jobs and arrivals.LINKED.search(question):
            details, planes, linked = arrivals.linked(model, view, jobs)
            text += " " + details
            links = list(dict.fromkeys(links + planes))
            jobs = list(dict.fromkeys(jobs + linked))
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
            jobs.append(impact["soi"])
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
        r"\b(ready|time|clock|minutes|speed|seconds|fallback|run times?|runtime|timing|how long|rendering|solver time)\b",
        question,
        re.I,
    ) and not re.search(r"\b(penalty|cost|total cost)\b", question, re.I):
        from run_times import explain

        text = explain(model, scene)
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
    if forward and re.search(r"\b(coverage|conditional|blocked)\b", question, re.I):
        text += f" All {view['placed']:,} SOIs have a booking. {view['availability']['conditional_sois']:,} depend on future availability."
    return dict(
        answer=f"Synthetic fleet {'plan' if forward else 'replay'} · {scene} · {view['cutoff']}. {text}",
        links=links,
        jobs=jobs,
        context=f"{channel}:{scene}",
        source=channel,
        revision=view["revision"],
        asof=asof,
        plan_id=view["plan_id"],
        forecast_revision=view["forecast_revision"],
        **extra,
        **(
            dict(availability_revision=view["availability_revision"]) if forward else {}
        ),
    )
