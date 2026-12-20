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

    def ask(self, question, context=""):
        if (
            not isinstance(question, str)
            or not 0 < len(question.strip()) <= 500
            or not isinstance(context, str)
        ):
            raise ValueError("Enter a question up to 500 characters")
        q = question.lower()
        match = re.search(r"\b(?:wo|ac|pk)-\d+\b", question, re.I)
        key = match[0].upper() if match else context

        def answer(text, ids, source):
            return dict(
                answer=text,
                links=list(dict.fromkeys(ids))[:12],
                context=key,
                source=source,
                revision=self.data["revision"],
            )

        if not match and key in self.jobs:
            current = self.jobs[key]
            if "part" in q or "receipt" in q:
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
            return answer(
                f"Last closed shift: {self.data['trend'][-1]['score']}/100. Throughput carries 60 points and plan adherence 40, less the sequence deduction. See Performance for the minutes.",
                [],
                "performance",
            )
        if key in self.parts:
            p = self.parts[key]
            j = self.jobs[p["job"]]
            if any(word in q for word in ("what if", "now", "arrived", "simulate")):
                sim = p["scenario"]
                other = ", ".join(sim["moved_later"]) or "none"
                return answer(
                    f"Verified simulation only. With {key} received at cutoff, {j['aircraft']} would release at {sim['release'] or 'unknown'}. Other releases delayed or lost: {other}. No real receipt recorded.",
                    [key, j["aircraft"], *sim["moved_later"]],
                    "forecast",
                )
            return answer(
                f"{key} · {p['name']} is {p['late']} hours late. It gates SOI {j['id']} and {len(j['downstream'])} downstream jobs on {j['aircraft']}. Line {p['line_number']} · {p['part_number']} · ECD: {p['ecd'] or 'unknown'}. Receipt remains unconfirmed.",
                [j["id"], *j["downstream"]],
                "materials",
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
        if "part" in q or "material" in q:
            return answer(
                "Open shortages ranked by affected aircraft rate. Choose a part to trace its impact.",
                list(self.parts),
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
