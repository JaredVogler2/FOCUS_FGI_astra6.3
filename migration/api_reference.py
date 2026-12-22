"""Serve documentation from the shipped contract. No request is sent by the docs."""

from html import escape as h
import json
import re

from .site import block, selects

USES = {
    "economics": "Read the arrivals-only control with its own pricing, revision and coverage.",
    "economics/study": "Compare measured methods on matched cases. Keep differently priced aircraft sets separate.",
    "outlook": "Read the ECD-based fleet outlook. Keep the forecast and accepted board distinct.",
    "outlook/decisions": "Read the ECD command center. Choose overview, interventions, impact or risk. Match the plan, forecast and study revisions. The elapsed minute affects observations only. An organization filter cannot reprice the fleet. Follow page.next_offset. Never add separate job effects.",
    "outlook/study": "Compare six ECD scheduling methods at matched fleet cutoffs. Only fully priced forecasts enter the mean. Partial rows show same-aircraft subtotals. A null timing means the selected workloads did not include that kind of run. The refresh experiment always uses Replication A.",
    "outlook/parts": "Inspect original ECDs, used dates, actual arrivals and projected effects. Supply an impact ID for the affected network. Level and unit filter linked SOIs after tracing dependencies. Availability retains the full material history. An impact without matching SOIs has a null effect.",
    "reference": "Browse the older synthetic reference replay. Optional evidence must be attached for some samples.",
    "reference/board": "Render the reference lead board from the selected evidence bundle.",
    "reference/closure": "Retrieve a reference shift closure when the selected sample has an adjacent cut.",
    "snapshot": "Read the small workspace snapshot, role data, routes and allowed review transitions.",
    "calendar": "Map an offset-aware instant to local shift boundaries and the credited day. Encode a plus sign as %2B.",
    "etracs": "Find line and SOI part impacts in the small shift. Pass elapsed for a provisional observation.",
    "inspections": "Inspect the synthetic CI ledger, estimates and actual findings at an observation minute.",
    "inspections/customer": "Read the separate inspection outlook as published at cutoff.",
    "baseline": "Read the accepted small-shift plan, appointment window and immutable plan ID.",
    "tracker": "Read provisional progress against the opening plan within the shift.",
    "closure": "Read a closed small shift. Use the opening plan ID for an exact lookup.",
    "jobs": "Filter operation records by assignment, locator or status.",
    "jobs/{id}": "Trace one operation to the owning aircraft and blocking predecessors.",
    "dispatch": "List this shift’s small-replay assigned jobs. Match the plan ID before combining records.",
    "fleet": "Review aircraft and risk in the small synthetic workspace.",
    "customer": "Read the customer-facing projection. The demo has no entitlement enforcement.",
    "shortages": "Read the small workspace material shortage summary.",
    "performance": "Read demonstration trends, team data and the last closed shift.",
    "rollup": "Pool performance across credited dates, shifts and reporting units.",
    "mechanics": "Read synthetic mechanic evidence by SOI and crew. Employee records require a restricted role in production.",
    "labor": "Inspect posted labor clock history for an exact employee and SOI. A touch is one live transaction.",
    "priorities": "Read support priorities with optional team hierarchy and provisional observation time.",
    "miss-impact": "Explain the modeled consequence of missing a selected operation under the demonstration assumptions.",
    "sources": "List the synthetic source-of-truth manifest, revisions and routes.",
    "blocker-review": "Read period scores and reason coverage against the selected plan. This GET accepts filters only. It cannot submit evidence, initialize a journal or return any team notes.",
    "reviews": "Read one shared precedence thread in both engineering queues. Use recipients for routing and owner for the legacy primary desk.",
    "events": "Read appended feedback events after a numeric event cursor.",
    "handoffs": "Read crew acknowledgments and provisional completion reports.",
    "ask": "Ask one evidence question. Supply the timeline and cutoff in context to avoid ambiguous scope.",
}
for group in ("economics", "outlook"):
    for path, text in {
        "performance": "Review closed shifts by credited day, opening, organization or date range.",
        "runtime": "Read per-shift timing evidence through scene, with fallback and the ordinary gate.",
        "board": "Retrieve the complete HTML lead board. Treat it as a document, never as input to a new solve.",
        "dispatch": "Read the verified next-shift assignments and inspection appointments.",
        "job": "Follow one exact normalized job key to its timing, evidence and dependencies.",
        "inspections": "Reconcile inspection openings, reserve, issued rework, explicit write-up completion and revalidation with the frozen appointments and forecast.",
        "visits": "Return only a synthetic aircraft, inspection sequence and appointment windows for the separate customer lookahead. No job keys, roster, findings or internal charges.",
        "training": "Rank certification needs by package, physical coverage and modeled delay exposure. Each candidate is a hypothetical post-certification option. Never use this read model as authorization.",
        "tracker": "Inspect provisional progress against frozen assignments at an elapsed minute.",
        "forecast": "Filter the full forecast by opening team, MBU or position before paging. Scope counts cover all matching work before the aircraft, text, status and focus filters. Use level=team and unit=qa for synthetic Quality.",
    }.items():
        USES[f"{group}/{path}"] = text

WRITE = {
    "blocker-review": "Read the synthetic queue with a current plan ID. Supply version and one event to append. Approvals require a closed miss, group confirmations and an independent decision. Hosted examples use a separate tab journal.",
    "reviews": "Local journal only. Create an issue with job and kind, or transition a ticket with ticket, version and state. Approval does not update routing.",
    "handoffs": "Local journal only. The actor must be assigned. Start with Acknowledged and version 0, then use the latest version for Completion reported.",
}

EXAMPLES = {
    "blocker-review": {
        "timeline": "outlook",
        "scene": "busy",
        "plan_id": "<busy plan ID>",
        "opening": "quiet",
    },
    "ask": {"question": "Run times for this shift", "context": "outlook:busy"},
    "reviews": {
        "revision": "<current revision>",
        "job": "<assigned job>",
        "kind": "Duration",
        "observed": 105,
        "actor": "<authorized reporter>",
        "note": "Check standard duration.",
    },
    "handoffs": {
        "revision": "<current revision>",
        "job": "<assigned job>",
        "actor": "<assigned crew member>",
        "state": "Acknowledged",
        "version": 0,
        "elapsed": 30,
    },
}
SAMPLES = {
    "blocker-review": "/api/v1/blocker-review?timeline=outlook&scene=busy&plan_id=<busy plan ID>&period=shift&opening=quiet",
    "jobs/{id}": "/api/v1/jobs/WO-4111?shift=day",
    "calendar": "/api/v1/calendar?at=2031-01-05T22%3A00%3A00-05%3A00",
    "priorities": "/api/v1/priorities?shift=day&view=attention&elapsed=360",
    "rollup": "/api/v1/rollup?period=day&date=2031-03-13&duty=3",
    "labor": "/api/v1/labor?bemsid=<employee>&soi=<job>",
    "economics/study": "/api/v1/economics/study?cohort=all&against=baseline",
    "outlook/study": "/api/v1/outlook/study?cohort=unseen&against=baseline",
}


def sample(path):
    if path in SAMPLES:
        return SAMPLES[path]
    base = "/api/v1/" + path
    if path.split("/")[0] in ("outlook", "economics"):
        extra = {
            "job": "&key=A13-0141",
            "training": "&window=day&level=team&unit=work",
            "inspections": "&level=team&unit=qa",
            "tracker": "&elapsed=360&level=mbu&unit=Assembly",
            "runtime": "",
        }
        return base + "?scene=busy" + extra.get(path.split("/")[-1], "")
    return base + "?shift=day"


def domain(path):
    group = path.split("/")[0]
    return {
        "economics": "Economic control",
        "outlook": "Forward plan",
        "reference": "Reference replay",
        "ask": "Feedback & help",
        "reviews": "Feedback & help",
        "blocker-review": "Feedback & help",
        "handoffs": "Feedback & help",
        "events": "Feedback & help",
    }.get(group, "Shift workspace")


def typename(shape):
    if "$ref" in shape:
        return shape["$ref"].split("/")[-1]
    if "enum" in shape:
        return " / ".join(str(v) for v in shape["enum"])
    if "const" in shape:
        return str(shape["const"])
    for choice in ("oneOf", "anyOf", "allOf"):
        if choice in shape:
            return " or ".join(typename(item) for item in shape[choice])
    typ = shape.get("type", "object")
    if isinstance(typ, list):
        return " or ".join(typ)
    if typ == "array":
        return "list of " + typename(shape.get("items", {}))
    value = shape.get("format", typ)
    if "minimum" in shape:
        value += " ≥ " + str(shape["minimum"])
    if "maximum" in shape:
        value += " ≤ " + str(shape["maximum"])
    return value


def params(rows):
    result = ""
    for field in rows:
        shape = field["schema"]
        typ = typename(shape)
        if "default" in shape:
            typ += " · default " + str(shape["default"])
        result += f'<tr><th scope="row"><code>{h(field["name"])}</code><small>{h(field["in"])} · {"required" if field.get("required") else "optional"}</small></th><td>{h(typ)}</td></tr>'
    return (
        '<table class="fields"><tbody>' + result + "</tbody></table>"
        if result
        else "<p>No parameters.</p>"
    )


def response(schema, op):
    c = op["responses"]["200"].get("content", {})
    if not c:
        return "<p>See OpenAPI for the response contract.</p>"
    mime, detail = next(iter(c.items()))
    shape = detail["schema"]
    fields = shape
    if "$ref" in fields:
        fields = schema["components"]["schemas"][fields["$ref"].split("/")[-1]]
    # Include both variants of review responses. Surface the nested training
    # fields used for integration, including when the bundle is read offline.
    members = dict(fields.get("properties", {}))
    for branch in fields.get("oneOf", []):
        members.update(branch.get("properties", {}))
    if "packages" in members and "summary" in members:
        members.update(
            ("summary." + k, v) for k, v in members["summary"]["properties"].items()
        )
        packages = members["packages"]["items"]["properties"]
        members.update(("packages[]." + k, v) for k, v in packages.items())
        members.update(
            ("people[]." + k, v)
            for k, v in packages["people"]["items"]["properties"].items()
        )
    names = [
        f"<li><code>{h(key)}</code> <small>{h(typename(t))}</small></li>"
        for key, t in members.items()
    ]
    more = '<ul class="return">' + "".join(names) + "</ul>" if names else ""
    return f"<p>200 · {h(mime)} · {h(typename(shape))}</p>" + more


def operations(schema):
    routes = schema["paths"]
    if {p.removeprefix("/api/v1/") for p in routes} != set(USES):
        raise ValueError(
            "Explain every added or removed endpoint in migration/api_reference.py"
        )
    html = selects(
        [
            ("domain", "Area", sorted({domain(p) for p in USES})),
            ("layer", "Method", ["GET", "POST"]),
        ],
        "Search by path, field or purpose",
    )
    cards = []
    for url, item in routes.items():
        path = url.removeprefix("/api/v1/")
        for method in ("get", "post"):
            if method not in item:
                continue
            op = item[method]
            name = method.upper()
            key = method + "-" + re.sub("[^a-z0-9-]+", "-", path).strip("-")
            label = WRITE.get(path, USES[path]) if method == "post" else USES[path]
            groups = item.get("parameters", []) + op.get("parameters", [])
            example = "GET " + sample(path)
            if method == "post":
                body = op["requestBody"]["content"]["application/json"]["schema"]
                groups = groups + [
                    dict(
                        name=k,
                        schema=s,
                        required=k in body["required"],
                        **{"in": "body"},
                    )
                    for k, s in body["properties"].items()
                ]
                example = (
                    "POST "
                    + url
                    + "\nContent-Type: application/json\n\n"
                    + json.dumps(EXAMPLES[path], indent=2)
                )
            cards.append(f"""<details class="record" data-domain="{domain(path)}" data-layer="{name}" id="{key}">
<summary><span class="badge {method}">{name}</span><span class="name"><code>{h(url)}</code><small>{h(label)}</small></span></summary>
<div class="inside"><div class="src"><span>{domain(path)}</span><a href="#{key}">Link to endpoint</a></div>
{block(example, "Request example" if "<" not in example else "Request template · replace placeholders")}
<h3>Inputs</h3>{params(groups)}<h3>Response</h3>{response(schema, op)}
<p><small>Declared HTTP codes · {", ".join(op["responses"])}</small></p></div></details>""")
    return (
        f"<p>{len(routes)} paths · {len(cards)} operations · OpenAPI {schema['openapi']} · Contract {schema['info']['version']}</p>"
        + html
        + '<div class="records">'
        + "\n".join(cards)
        + "</div>"
    )
