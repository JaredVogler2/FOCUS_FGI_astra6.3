"""Deterministic read-only traversal with explicit evidence references."""

import re
import inspection_view
import fleet_explain
from functools import cached_property

from management import mechanic_records, rollup, scope
from sensitivity import evaluate_misses


class Network:
    def __init__(self, data, clocks=None):
        self.data = data
        self.clocks = clocks
        self.jobs = {r["id"]: r for r in data["jobs"]}
        self.parts = {r["id"]: r for r in data["parts"]}
        self.fleet = {r["id"]: r for r in data["fleet"]}

    @cached_property
    def _misses(self):
        from demo_shifts import bundle

        c, _, _, plan, sequence = bundle(self.data["shift"], self.clocks)
        if sequence[-1].id != self.data["frozen"]["id"]:
            raise ValueError(
                "Sensitivity inputs changed. Reload the original exercise."
            )
        return evaluate_misses(c, plan, sequence[-1])

    def misses(self, query):
        """Verified scenarios use only facts known at the opening."""
        include = scope(self.data["organization"], query)
        f = self.data["frozen"]
        rows = [
            self._misses[a["soi"]]
            for a in f["assignments"]
            if include(a) and ("soi" not in query or query["soi"] == a["soi"])
        ]
        if "soi" in query and not rows:
            raise ValueError("Select an assigned SOI in this scope.")
        rows.sort(
            key=lambda r: (
                {
                    "Protected commitment": 0,
                    "No verified recovery": 1,
                    "Release at risk": 2,
                    "Later release": 3,
                    "Unpriced": 4,
                    "No modeled delay": 5,
                }[r["outcome"]],
                r["largest_increase"] is None,
                -r["largest_increase"]["delta"] if r["largest_increase"] else None,
                self.jobs[r["soi"]]["rank"],
            )
        )
        return dict(
            cutoff=self.data["cutoff"],
            plan_id=f["id"],
            revision=self.data["revision"],
            shift_number=f["shift_number"],
            credit_date=f["credit_date"],
            assumption="Miss one SOI and defer its current-shift dependents until the next cutoff. Preserve every independent current booking.",
            items=rows,
        )

    def trace(self, key):
        if key not in self.jobs:
            raise ValueError("Unknown operation")
        paths = []
        stack = [(key, [key])]
        visited = set()
        while stack:
            k, path = stack.pop()
            if k in visited:
                continue
            visited.add(k)
            j = self.jobs.get(k)
            if not j:
                if k in self.data["completed"]:
                    continue
                paths.append(dict(path=path, reason="External endpoint"))
                continue
            if j["reason"] == "parts":
                for part in j["parts"]:
                    if part in self.parts:
                        paths.append(
                            dict(path=path + [part], reason="Awaiting arrival")
                        )
            elif j["reason"] in ("hold", "external or missing predecessor"):
                paths.append(dict(path=path, reason=j["reason"]))
            for parent in j["parents"]:
                if parent in path:
                    paths.append(dict(path=path + [parent], reason="Cycle"))
                else:
                    stack.append((parent, path + [parent]))
        j = self.jobs[key]
        return dict(
            operation=j,
            causes=paths,
            aircraft=self.fleet[j["aircraft"]],
            revision=self.data["revision"],
        )

    def ask(self, question, context="", *, progress=None):
        if (
            not isinstance(question, str)
            or not 0 < len(question.strip()) <= 500
            or not isinstance(context, str)
        ):
            raise ValueError("Enter a question up to 500 characters")
        study = fleet_explain.query(question, context)
        if study is not None:
            return study
        q = question.lower()
        match = re.search(r"\b(?:wo|ac|pk|pn)-\d+\b", question, re.I)
        line = re.search(r"\bline(?: number)?[ #:-]*(\d+)\b", q)
        if not match:
            result = inspection_view.query(
                question, context, self.data["shift"], progress
            )
            if result is not None:
                return result
        key = match[0].upper() if match else "" if line else context
        materials = progress["materials"] if progress else self.data["etracs"]
        asof = progress["asof"] if progress else self.data["cutoff"]
        observations = {r["soi"]: r for r in progress["rows"]} if progress else {}
        evidence = {p["id"]: p for p in materials}

        def answer(text, ids, source):
            return dict(
                answer=text,
                links=list(dict.fromkeys(ids))[:12],
                context=key,
                source=source,
                revision=self.data["revision"],
                asof=asof
                if source in ("materials", "intrashift")
                else self.data["cutoff"],
            )

        if key in self.jobs and re.search(
            r"\b(miss(?:ed|es)?|slips?|slipped|defer(?:red)?)\b", q
        ):
            if self.jobs[key]["status"] != "This shift":
                return answer(
                    f"{key} is outside this shift's frozen assignments.", [key], "plan"
                )
            impact = self._misses[key]
            text = f"At cutoff, missing {key} affects {len(impact['deferred'])} shift jobs. "
            if not impact["verified"]:
                return answer(
                    text
                    + impact["outcome"]
                    + ". The frozen plan stands. Escalate to the lead.",
                    impact["deferred"],
                    "plan",
                )
            text += f"{impact['unaffected']} other assignments stay fixed. "
            hit = impact["largest_increase"]
            if hit:
                text += f"The largest modeled increase is {hit['aircraft']} at +{hit['delta']:,} units and {hit['delay_minutes']} minutes later. "
            else:
                text += impact["outcome"] + ". "
            if impact["fleet_delta"] is None:
                text += "Fleet change unknown. "
            else:
                text += f"Fleet change {impact['fleet_delta']:+,} units. "
            return answer(
                text + "Isolated scenario only. Dispatch stays frozen.",
                impact["deferred"] + [r["aircraft"] for r in impact["effects"]],
                "plan",
            )

        employee = re.search(r"\bsim-m\d+\b", q)
        if employee:
            eid = employee[0].upper()
            query = {"bemsid": eid}
            if key.startswith("WO-"):
                query["soi"] = key
            staff = mechanic_records(self.data, query)["items"]
            if not staff:
                return answer(
                    "No matching synthetic BEMSID at this cutoff.", [], "labor"
                )
            person = staff[0]
            duty = "on shift" if person["on_shift"] else "off shift"
            prefix = f"{eid} · {person['name']} · {person['team']} · {duty}. "
            if "soi" in query:
                touches = person["soi_touches"]
                count = (
                    "History unknown"
                    if touches is None
                    else f"{touches} posted touches"
                )
                assigned = key in person["assignments"]
                return answer(
                    prefix
                    + f"{count} on SOI {key}. "
                    + (
                        "On this frozen assignment."
                        if assigned
                        else "No frozen assignment on this SOI."
                    )
                    + " Touches measure exposure only.",
                    [key] if touches is not None else [],
                    "labor",
                )
            return answer(
                prefix
                + f"{len(person['assignments'])} frozen assignments and {len(person['history'])} SOIs with posted time.",
                person["assignments"] or [h["soi"] for h in person["history"]],
                "labor",
            )
        if key in self.jobs and any(
            term in q
            for term in (
                "touch",
                "slack",
                "crew selection",
                "experience",
                "why assigned",
            )
        ):
            j = self.jobs[key]
            pick = j["choice"]
            if not pick:
                return answer(
                    f"No frozen crew choice on SOI {key}. {j['status']}.", [key], "plan"
                )
            margin = pick["slack_minutes"]
            counts = ", ".join(
                f"{b} · {n} touches" if n is not None else f"{b} · history unknown"
                for b, n in zip(pick["bemsids"], pick["touches"], strict=True)
            )
            return answer(
                f"SOI {key} · {pick['mode']}. "
                + ("Slack unknown. " if margin is None else f"{margin} min slack. ")
                + f"{counts}. Team, shift, task credentials and verified times take precedence.",
                [key],
                "labor",
            )
        if (
            not match
            and any(
                term in q
                for term in (
                    "credit date",
                    "22:00",
                    "10pm",
                    "10 pm",
                    "third shift",
                    "3rd shift",
                )
            )
            and not any(term in q for term in ("score", "performance"))
        ):
            f = self.data["frozen"]
            return answer(
                "Third shift starts at 22:00 site time the prior evening. Sunday at 22:00 counts for Monday and Wednesday at 22:00 counts for Thursday. "
                + f"This snapshot opens {f['start']} and credits shift {f['shift_number']} on {f['credit_date']}. The physical cutoff governs 744 eligibility.",
                [],
                "calendar",
            )
        if (
            progress
            and not match
            and not line
            and any(
                term in q
                for term in (
                    "progress",
                    "intrashift",
                    "tracker",
                    "past due",
                    "behind",
                    "doing",
                    "interven",
                )
            )
        ):
            summary = progress["summary"]
            affected = [
                j
                for j in self.jobs
                if j in observations
                and observations[j]["state"] in ("Overdue", "Blocked")
            ]
            return answer(
                f"Provisional at {asof}. {summary['confirmed']} confirmed, {summary['due']} due, {summary['late']} past due and {summary['blocked']} blocked. "
                f"{summary['gap_minutes']} due person-minutes remain unconfirmed. The plan is frozen.",
                affected,
                "intrashift",
            )

        if line:
            selected = [
                p
                for p in materials
                if p["line_number"] == line[1]
                and (not key or key in (p["id"], p["soi"], p["part_number"]))
            ]
            if not selected and (
                key not in self.jobs or self.jobs[key]["line_number"] != line[1]
            ):
                return answer(
                    f"No matching ETRAC evidence for line {line[1]} at {asof}.",
                    [],
                    "materials",
                )
        else:
            selected = [
                p for p in materials if key in (p["id"], p["soi"], p["part_number"])
            ]
        wants_material = any(
            w in q
            for w in (
                "part",
                "receipt",
                "ecd",
                "etrac",
                "supply",
                "shortage",
                "arrival",
            )
        )
        if selected and (line or key.startswith(("PK-", "PN-")) or wants_material):
            if len(selected) > 1:
                return answer(
                    "Matching ETRAC impacts at "
                    + asof
                    + ". "
                    + ", ".join(p["id"] + " → SOI " + p["soi"] for p in selected),
                    [p["soi"] for p in selected],
                    "materials",
                )
            key = selected[0]["id"]

        if not match and key in self.jobs:
            current = self.jobs[key]
            if wants_material:
                paths = self.trace(key)["causes"]
                found = [p["path"][-1] for p in paths if p["path"][-1] in self.parts]
                if found:
                    key = found[0]
                else:
                    return answer(
                        "No unresolved part found on this path.", [key], "materials"
                    )
            elif "aircraft" in q or "goal" in q:
                key = current["aircraft"]
        if "score" in q or "performance" in q:
            criteria = {}
            chosen = ""
            for dimension in ("team", "superintendent", "mbu"):
                for unit in sorted({r[dimension] for r in self.data["organization"]}):
                    if re.search(r"\b" + re.escape(unit.lower()) + r"\b", q):
                        criteria.update(level=dimension, unit=unit)
                        chosen = unit
                        break
                if chosen:
                    break
            dates = re.findall(r"\b\d{4}-\d{2}-\d{2}\b", q)
            if len(dates) > 2:
                return answer(
                    "Use one credit date or an inclusive pair of dates.",
                    [],
                    "performance",
                )
            duty = re.search(r"\b(first|second|third|1st|2nd|3rd) shift\b", q)
            if duty:
                criteria["duty"] = {
                    "first": "1",
                    "second": "2",
                    "third": "3",
                    "1st": "1",
                    "2nd": "2",
                    "3rd": "3",
                }[duty[1]]
            if len(dates) == 2:
                criteria.update(period="range", start=dates[0], end=dates[1])
            elif dates or duty:
                criteria.update(
                    period="day",
                    date=dates[0] if dates else self.data["trend"][-1]["credit_date"],
                )
            try:
                result = rollup(self.data, criteria)
            except ValueError:
                return answer(
                    "Use valid, ascending YYYY-MM-DD credit dates.", [], "performance"
                )
            r = result["summary"]
            name = chosen or "All FGI"
            if r["score"] is None:
                return answer(
                    f"Score withheld for {name}. Check the selected credit dates and closed evidence.",
                    [],
                    "performance",
                )
            ids = [
                j["id"]
                for j in self.jobs.values()
                if j["status"] == "This shift"
                and (not chosen or j[criteria["level"]] == chosen)
            ]
            coverage = result["coverage"]
            period = (
                "last shift"
                if result["period"] == "shift"
                else f"across {coverage['closed']} of {coverage['expected']} closed shifts"
            )
            return answer(
                f"{name} scored {r['score']}/100 {period}. {r['P']} of {r['B']} planned person-minutes earned, {r['gap']} unearned. Linked current priorities are separate from the grade.",
                ids,
                "performance",
            )
        if key in evidence:
            p = evidence[key]
            j = self.jobs.get(p["soi"])
            details = (
                f"ETRAC {key} · {p['part_number']} {p['name']} · Line {p['line_number']} · SOI {p['soi']}. "
                f"ECD {p['ecd'] or 'unknown'}. {p['ecd_state']} as of {asof}. "
            )
            if not p["active"]:
                return answer(
                    details
                    + f"Status {p['status']} recorded at {p['recorded_at']}. The opening plan stays fixed.",
                    [p["soi"]],
                    "materials",
                )
            if any(word in q for word in ("what if", "simulate", "hypothetical")):
                if key not in self.parts:
                    return answer(
                        details
                        + "This impact arrived after cutoff. No arrival scenario is available on the frozen plan.",
                        [p["soi"]],
                        "materials",
                    )
                sim = self.parts[key]["scenario"]
                other = ", ".join(sim["moved_later"]) or "none"
                return answer(
                    f"Verified simulation only. With {key} received at cutoff, {j['aircraft']} would release at {sim['release'] or 'unknown'}. Other releases delayed or lost include {other}. No actual arrival recorded.",
                    [key, j["aircraft"], *sim["moved_later"]],
                    "forecast",
                )
            affected = j["downstream"] if j else []
            late = f"{p['late']} hours past need. " if p["late"] else ""
            return answer(
                details
                + late
                + f"Actual arrival is unconfirmed. {len(affected)} downstream jobs on this path.",
                [p["soi"], *affected],
                "materials",
            )
        if key in observations and (
            wants_material
            or any(
                w in q
                for w in ("progress", "status", "blocked", "confirmed", "late", "trace")
            )
        ):
            r = observations[key]
            return answer(
                f"SOI {key} on line {r['line_number']} at {asof} · {r['state']}. "
                + (
                    r["reason"]
                    or (
                        "Confirmed at " + r["observed"]
                        if r["observed"]
                        else "No confirmed completion yet."
                    )
                )
                + f" Frozen crew · {', '.join(r['crew'])}.",
                [key, *r["waiting_for"]],
                "intrashift",
            )
        if key in self.data["completed"]:
            return answer(
                f"SOI {key} completed at {self.data['completed'][key]} and is closed at this cutoff.",
                [key],
                "scope",
            )
        if key in self.fleet:
            r = self.fleet[key]
            jobs = [j for j in self.jobs.values() if j["aircraft"] == key]
            roots = [j["id"] for j in jobs if j["reason"] in ("hold", "parts")]
            return answer(
                f"{key} · Goal {r['goal']}. Release: {r['finish'] or 'unknown'}. {r['blocked']} blocked. {r['shift']} assigned this shift. "
                + (
                    "Check " + ", ".join(roots) + "."
                    if roots
                    else "All open jobs placed."
                ),
                roots + [j["id"] for j in jobs],
                "forecast",
            )
        if key in self.jobs:
            result = self.trace(key)
            j = self.jobs[key]
            causes = result["causes"]
            text = f"{key} · {j['title']} on {j['aircraft']}. {j['status']}. "
            text += (
                "; ".join(
                    " → ".join(r["path"]) + " (" + r["reason"] + ")" for r in causes
                )
                if causes
                else f"{', '.join(j['crew']) or 'Unassigned'} · {j['start'] or j['reason']}."
            )
            text += f" {len(j['downstream'])} downstream jobs. Aircraft rate: {j['rate']} units per late hour."
            return answer(
                text,
                [
                    key,
                    *[x for r in causes for x in r["path"]],
                    *j["parents"],
                    *j["children"],
                    j["aircraft"],
                ],
                "plan",
            )
        if key:
            return answer(
                "No matching ID in this revision. Try a job, part or aircraft ID.",
                [],
                "scope",
            )
        if wants_material or "material" in q:
            return answer(
                "Open ETRAC impacts as of "
                + asof
                + ". Choose a SOI to trace its impact.",
                [
                    j
                    for j in self.jobs
                    if any(p["active"] and p["soi"] == j for p in materials)
                ],
                "materials",
            )
        if any(w in q for w in ("block", "risk", "priority", "penalty", "late")):
            roots = [
                j["id"] for j in self.jobs.values() if j["reason"] in ("parts", "hold")
            ]
            return answer(
                f"{len(roots)} direct blockers. Fleet cost is unknown while finishes are unresolved. Inspect these roots in rate order.",
                roots,
                "plan",
            )
        words = [w for w in re.findall(r"\w+", q) if len(w) > 3]
        hits = [
            j["id"]
            for j in self.jobs.values()
            if any(w in (j["title"] + " " + " ".join(j["crew"])).lower() for w in words)
        ]
        return answer(
            "Matching operations"
            if hits
            else "Ask about blockers, late parts, the score, a crew name or an ID such as AC-201.",
            hits,
            "plan",
        )
