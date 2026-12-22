"""Grounded, read-only answers about the ECD decision study and support signals."""

import re

from decision_service import get
from forward_explain import local

INTENT = re.compile(
    r"\b(?:command (?:center|centre)|interventions?|who needs help|where (?:should|can) (?:i|we) intervene|"
    r"job impact|soi impact|cost of delay|forecast (?:risk|confidence)|p50|p90)\b",
    re.I,
)
TICK = re.compile(r"\bminute\s+(\d+)\b", re.I)


def explain(model, scene, question, identifier):
    """An answer can cite only the selected opening and observation time."""
    q = question.casefold()
    at = TICK.findall(question)
    if len(at) > 1:
        raise ValueError("Choose one observation minute")
    elapsed = int(at[0]) if at else 480 if re.search(r"\bat close\b", q) else 360
    choices = {}
    if re.search(r"\b(?:p50|p90|forecast (?:risk|confidence))\b", q):
        panel = "risk"
    elif re.search(r"\b(?:job impact|soi impact|cost of delay)\b", q):
        panel = "impact"
    elif re.search(r"\bcommand (?:center|centre)\b", q):
        panel = "overview"
    else:
        panel = "interventions"
    name = identifier.group(1).upper() if identifier else ""
    key = identifier[0].upper() if identifier and identifier[2] else ""
    if name and panel != "overview":
        choices["aircraft"] = name
    if key and panel in ("impact", "interventions"):
        choices["q"] = key
    if panel == "impact" and not key:
        impact = re.search(r"\bSIM-[A-Z0-9-]+\b", question, re.I)
        if impact:
            choices["q"] = impact[0].upper()
    result = get(model, scene, panel=panel, elapsed=elapsed, **choices)
    c = result["selection"]["counts"]
    extra = dict(section="command", decision_panel=panel, observation_minute=elapsed)
    if result["study"]["revision"]:
        extra["decision_revision"] = result["study"]["revision"]
    jobs = []
    links = []
    asof = (
        result["asof"] if panel in ("overview", "interventions") else result["cutoff"]
    )
    if not result["study"]["available"] and panel in ("risk", "impact"):
        return (
            "The verified study is unavailable. No estimate can be quoted.",
            links,
            jobs,
            asof,
            extra,
        )
    if panel == "overview":
        score = result["scores"][-1] if result["scores"] else None
        total = result["fleet"]["history"][-1]["total"]
        amount = f"{total:,} synthetic units" if total is not None else "unknown"
        text = (
            f"All FGI at minute {elapsed}. {c['act']} current requests and {c['watch']} overrun signals. "
            f"Opening fleet cost is {amount}. "
        )
        text += (
            f"Latest original close for {score['credit_date']} shift {score['shift_number']} scored "
            f"{score['score']:.1f} of 100."
            if score and score["score"] is not None
            else "No closed score is available."
        )
    elif panel == "interventions":
        text = (
            f"All FGI at minute {elapsed}. {c['act']} act now, {c['watch']} at risk, "
            f"{c['check']} need verification, {c['handoff']} open handoffs. "
        )
        items = result["page"]["items"]
        if key:
            items = [r for r in items if r["job"] == key]
        if items and (key or items[0]["tier"] in ("act", "watch", "handoff")):
            r = items[0]
            text += (
                f"{r['job']} on {r['aircraft']} · {r['cause']} · {r['owner']}. "
                f"{r['action']} Planned end {local(r['end'])}. "
            )
            if r["respond_by"]:
                text += f"Follow-up target {local(r['respond_by'])}. "
            jobs = [r["job"]]
            links = [r["aircraft"]]
        elif key or name:
            text += "No matching active intervention in the frozen list. "
        text += (
            "A missing post alone does not establish a miss. Assignments remain fixed."
        )
    elif panel == "impact":
        rows = result["page"]["items"]
        if key:
            rows = [r for r in rows if key in (r["key"], r["parent"])]
        if not rows:
            text = "No matching tested SOI or handoff. An untested effect is unknown."
        else:
            r = rows[0]
            jobs = [r["key"]]
            links = [r["aircraft"]]
            text = f"{r['key']} · {r['label']}. "
            if not r["verified"]:
                text += "No verified comparison is available."
            elif r["delta"] is None:
                text += "Fleet change is unknown because price coverage is incomplete."
            else:
                text += (
                    f"Verified forecast change {r['delta']:+,} fleet units, alternative total {r['total']:,}. "
                    f"{r['changes']} booking changes."
                )
            text += " This is a bounded comparison. Keep cases separate and the current board frozen."
    else:
        fleet = result["risk"]["fleet"]

        def amount(x):
            return f"{x:,}" if x is not None else "unknown"

        text = (
            f"Illustrative scenario weights, without historical calibration. Fleet cost P50 "
            f"{amount(fleet['cost']['p50'])}, P90 {amount(fleet['cost']['p90'])} synthetic units. "
        )
        rows = result["risk"]["aircraft"]
        if rows:
            r = rows[0]
            text += (
                f"{r['aircraft']} holds its opening finish in {r['hold_pct']}% of scenario weight. "
                f"P50 {local(r['p50'])}, P90 {local(r['p90'])}."
            )
            if r["drivers"]:
                text += (
                    " Largest weighted slip driver · " + r["drivers"][0]["label"] + "."
                )
            links = [r["aircraft"]]
    return text, links, jobs, asof, extra
