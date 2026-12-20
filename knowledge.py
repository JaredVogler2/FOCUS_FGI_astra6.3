"""Deterministic read-only traversal with explicit evidence references."""

import re


class Network:
    def __init__(self, data):
        self.data = data
        self.jobs = {r["id"]: r for r in data["jobs"]}
        self.parts = {r["id"]: r for r in data["parts"]}
        self.fleet = {r["id"]: r for r in data["fleet"]}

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
                        paths.append(dict(path=path + [part], reason="Missing receipt"))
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
        q = question.lower()
        match = re.search(r"\b(?:wo|ac|pk|pn)-\d+\b", question, re.I)
        line = re.search(r"\bline(?: number)?[ #:-]*(\d+)\b", q)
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
            for team in self.data["teams"]:
                if team["name"].lower() in q:
                    r = next(
                        r
                        for r in reversed(self.data["history"])
                        if r["team"] == team["name"]
                    )
                    if team["score"] is None:
                        return answer(
                            "Score withheld. Review evidence for " + team["name"] + ".",
                            [],
                            "performance",
                        )
                    ids = [
                        j["id"]
                        for j in self.jobs.values()
                        if j["team"] == team["name"] and j["status"] == "This shift"
                    ]
                    return answer(
                        f"{team['name']} scored {team['score']}/100 last shift. {r['B'] - r['E'] - r['P']} planned minutes remained unearned. Linked current priorities are separate from the prior grade.",
                        ids,
                        "performance",
                    )
            if self.data["trend"][-1]["score"] is None:
                return answer(
                    "Score withheld. Review the closed shift and source evidence.",
                    [],
                    "performance",
                )
            return answer(
                f"Last closed shift: {self.data['trend'][-1]['score']}/100. Throughput carries 60 points and plan adherence 40, less the sequence deduction. See Performance for the minutes.",
                [],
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
                        + "This impact arrived after cutoff. No receipt scenario is available on the frozen plan.",
                        [p["soi"]],
                        "materials",
                    )
                sim = self.parts[key]["scenario"]
                other = ", ".join(sim["moved_later"]) or "none"
                return answer(
                    f"Verified simulation only. With {key} received at cutoff, {j['aircraft']} would release at {sim['release'] or 'unknown'}. Other releases delayed or lost include {other}. No real receipt recorded.",
                    [key, j["aircraft"], *sim["moved_later"]],
                    "forecast",
                )
            affected = j["downstream"] if j else []
            late = f"{p['late']} hours past need. " if p["late"] else ""
            return answer(
                details
                + late
                + f"Receipt remains unconfirmed. {len(affected)} downstream jobs on this path.",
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
