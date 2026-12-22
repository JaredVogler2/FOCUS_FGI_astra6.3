"""Shared HTML for the static integration guide and stand-alone API reference."""

import ast
from html import escape as h
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fgi_scope import Event, evaluate
from forward_supply import ArrivalPolicy, estimate, local
from shift_calendar import credit

from .dictionary import catalog, ROOT

BASE = ROOT / "migration"
KIT = BASE / "kit"
PAGES = {
    "index": (
        "Start here",
        "From synthetic shifts to real data",
        "A practical guide to identifying sources in Kiro, preserving the meaning of each cutoff and proving the result before anyone dispatches real work.",
    ),
    "handoff": (
        "Codex to Kiro",
        "What to finish and where",
        "Keep repeatable engineering work local. Use the approved Kiro environment for decisions that depend on internal data, permissions or installed systems.",
    ),
    "catalog": (
        "Data dictionary",
        "Tables, records and field intent",
        "See which facts must come from a source, which records FGI builds and which fields only exist in the synthetic replay.",
    ),
    "discovery": (
        "Database discovery",
        "Find and prove a source",
        "Use a read-only metadata connection to narrow the search. Confirm row meaning, historical coverage, corrections and ownership before accepting a match.",
    ),
    "integration": (
        "Replace the replay",
        "Build the private data adapter",
        "Reconstruct what was knowable at the planning cutoff, preserve the real constraints and publish one verified assignment baseline.",
    ),
    "ask-focus": (
        "Ask FOCUS",
        "Give answers tied to evidence",
        "Design a read-only assistant that can explain a job, a decision or a delay from the exact plan and observations the viewer is authorized to see.",
    ),
    "connect": (
        "Posit Connect",
        "Host FGI on Posit Connect",
        "Start with static documentation and a read-only synthetic rehearsal. Keep acquisition, scheduling and verification in a separately controlled worker.",
    ),
    "cutover": (
        "Acceptance tests",
        "Prove each shift before release",
        "Reconcile independent evidence, test the 15-minute gate and rehearse recovery before replacing the existing process.",
    ),
    "api": (
        "API reference",
        "FOCUS FGI API",
        "Browse the synthetic HTTP contract, parameters, response shapes and agent interfaces. Download the OpenAPI document or publish this reference independently.",
    ),
}

LOGO = """<svg width="32" height="32" viewBox="0 0 34 34" aria-hidden="true"><path d="M1 6h32l-5 6H9z" fill="#f7fbff"/><path d="M5 15h21l-5 6H12z" fill="#74c7ff"/><path d="M9 24h10l-5 6z" fill="#408cff"/></svg>"""


def shell(key, body, *, standalone=False):
    label, title, subtitle = PAGES[key]
    items = list(PAGES)
    i = items.index(key)
    if standalone:
        ways = {
            "#first-request": "First request",
            "#rest": "REST endpoints",
            "#agents": "MCP and ACP",
            "#service-lab": "Private service",
            "#safety": "Service boundaries",
        }
        links = "".join(f'<a href="{url}">{x}</a>' for url, x in ways.items())
        book, crumb, action = "API reference", "Developer reference", "api-docs.zip"
        button = "Download docs"
        bottom = '<a href="#top">Back to top ↑</a>'
        intro = "Developer reference"
    else:
        links = ""
        for j, (slug, (name, _, _)) in enumerate(PAGES.items()):
            current = ' aria-current="page"' if key == slug else ""
            links += (
                f'<a href="{slug}.html"{current}><span>{j + 1:02}</span>{h(name)}</a>'
            )
        book, crumb, action = (
            "Integration guide",
            f"Chapter {i + 1:02} / {len(items):02}",
            "kiro-kit.zip",
        )
        button = "Download kit"
        intro = "Migration guide"
        previous = items[i - 1]
        following = items[(i + 1) % len(items)]
        bottom = (
            f'<a href="{previous}.html">← {PAGES[previous][0]}</a>'
            if i
            else '<a href="#top">Back to top ↑</a>'
        )
        bottom += f'<a href="{following}.html">{PAGES[following][0]} →</a>'
    group = '<p class="rail-note">Synthetic examples only. This guide runs offline and has no database connection.</p>'
    heading = f'<div class="eyebrow">{h(crumb)}</div><h1>{h(title)}</h1><p class="lede">{h(subtitle)}</p>'
    return f"""<!doctype html>
<html lang="en" id="top">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta name="referrer" content="no-referrer">
<title>{h(label)} · FOCUS FGI</title>
<link rel="stylesheet" href="guide.css">
<script defer src="guide.js"></script>
</head>
<body>
<a href="#main" class="skip">Skip to guide</a>
<header><div class="bar"><a href="index.html" class="brand">{LOGO}<b>FOCUS <span>FGI</span></b></a>
<span class="book">{h(book)}</span><a class="download" href="{action}" download>{h(button)} ↓</a>
</div></header>
<div class="wrap">
<nav class="rail" aria-label="Chapters"><div class="eyebrow">{intro}</div>{links}
{group}<button type="button" class="print" data-print>Print this page</button></nav>
<details class="mobile"><summary>Contents <span>{h(crumb)}</span></summary><nav aria-label="Mobile chapters">{links}</nav></details>
<main id="main">{heading}
{body}
<footer>{bottom}</footer><small>FOCUS FGI · Synthetic reference · No live data</small>
</main></div>
<div id="toast" role="status" aria-live="polite"></div>
</body></html>
"""


def block(code, title):
    return f"""<div class="example"><div><span>{h(title)}</span><button type="button" data-copy>Copy</button></div>
<pre tabindex="0"><code>{h(code.strip())}</code></pre></div>"""


def selects(groups, hint):
    opts = ""
    for name, label, choices in groups:
        values = "".join(f"<option>{h(v)}</option>" for v in choices)
        opts += f'<label>{h(label)}<select data-filter="{name}"><option value="">All</option>{values}</select></label>'
    return f"""<div class="filters" role="search" aria-label="Filter records">
<label class="find">Search<input type="search" id="find" autocomplete="off" placeholder="{h(hint)}"></label>
{opts}<button type="button" id="clear">Reset</button>
</div><div class="countrow"><span id="count" role="status" aria-live="polite"></span>
<button type="button" id="expand">Expand results</button></div>
<p id="empty" class="note" hidden>No matches. Try a shorter term or reset the filters.</p>"""


def overview():
    rows = []
    tz = ZoneInfo("America/New_York")
    night = datetime(2031, 1, 5, 22, tzinfo=tz)
    goal = (night.date() + timedelta(days=1)).isoformat()
    earlier = night - timedelta(days=1)
    events = [
        Event(earlier, i, "Demo", kind, key)
        for i, (kind, key) in enumerate(
            [
                ("scheduled_date", goal),
                ("open_job", "J1"),
                ("open_job", "J2"),
                ("complete_job", "J1"),
                ("add_constraint", "review"),
            ]
        )
    ]
    events.append(
        Event(night + timedelta(hours=11), 6, "Demo", "remove_constraint", "review")
    )
    cases = [
        (
            "Sun 22:00",
            "Feb 14",
            "The reporting day is Monday. The site date is still Sunday, so the aircraft stays out. J1 was already completed.",
        ),
        (
            "Mon 06:00",
            "Feb 14",
            "The aircraft enters with J2 open and the review hold intact. The part date is capped at three site weeks. The hold still needs an owner.",
        ),
        (
            "Mon 14:00",
            "Jan 09",
            "The review was removed at 09:00. A new estimate replaces the original for this cut. J2 remains conditional until the part is in hand.",
        ),
        (
            "Mon 22:00",
            "In hand",
            "An actual arrival was recorded before this cutoff. J2 can compete for a qualified crew. It still needs a verified booking.",
        ),
    ]
    for i, (title, original, why) in enumerate(cases):
        now = night + timedelta(hours=i * 8)
        (state,) = evaluate(events, now, tz.key)
        label = credit(now, tz.key)
        used, capped, _ = estimate(
            "2031-02-14" if i < 2 else "2031-01-09" if i == 2 else None,
            int(now.timestamp() // 60),
            tz.key,
            ArrivalPolicy(),
        )
        instant = local(used, tz.key) if used is not None else None
        months = (
            "Jan",
            "Feb",
            "Mar",
            "Apr",
            "May",
            "Jun",
            "Jul",
            "Aug",
            "Sep",
            "Oct",
            "Nov",
            "Dec",
        )
        display = (
            "Cleared"
            if instant is None
            else f"{months[instant.month - 1]} {instant:%d · %H:%M}"
            + (" (cap)" if capped else "")
        )
        rows.append(f"""<article class="step"><h3>{title}</h3>
<p>{why}</p><dl class="facts"><div><dt>Reporting day</dt><dd>{label["credit_date"]} · S{label["shift_number"]}</dd></div>
<div><dt>Aircraft status</dt><dd>{"In scope" if state.status == "in_scope" else "Pre-gate"}</dd></div>
<div><dt>Jobs still open</dt><dd>{", ".join(state.open_jobs)}</dd></div>
<div><dt>Aircraft hold</dt><dd>{"Active" if state.active_constraints else "Removed"}</dd></div>
<div><dt>Part source</dt><dd>{original}</dd></div>
<div><dt>Part date used</dt><dd>{display}</dd></div></dl></article>""")
    return (
        '<div class="walk"><div id="steps" aria-label="Example cutoff" role="group"></div>'
        + "".join(rows)
        + "</div>"
    )


def dictionary():
    content = selects(
        [
            ("domain", "Topic", sorted({d["domain"] for d in catalog})),
            ("layer", "Record type", sorted({d["layer"] for d in catalog})),
        ],
        "SOI, BEMSID, part, cutoff…",
    )
    cards = []
    for d in catalog:
        fields = ""
        for c in d["columns"]:
            extra = (
                f"<small>Search words · {h(c['search'])}</small>" if c["search"] else ""
            )
            fields += f'<tr><th scope="row"><code>{h(c["name"])}</code><small>{h(c["type"])}</small></th><td>{h(c["intent"])}{extra}</td></tr>\n'
        cards.append(f"""<details class="record" id="{d["id"]}" data-domain="{h(d["domain"])}" data-layer="{h(d["layer"])}">
<summary><span class="badge {d["layer"].lower()}">{d["layer"]}</span>
<span class="name">{h(d["title"])}<small>{h(d["contract"])}</small></span>
<span class="number">{len(d["columns"])} fields</span></summary>
<div class="inside"><div class="src"><span>{h(d["domain"])} · {h(d["source"])}</span><a href="#{d["id"]}">Link to record</a></div>
<dl class="info"><dt>Suggested table</dt><dd><code>{h(d["suggested_table_name"])}</code></dd>
<dt>One row</dt><dd>{h(d["grain"])}</dd><dt>How to link</dt><dd>{h(d["join"])}</dd>
<dt>Validate</dt><dd>{h(d["check"])}</dd></dl>
<table class="fields"><thead><tr><th>Field and type</th><th>Meaning and discovery terms</th></tr></thead><tbody>{fields}</tbody></table></div>
</details>""")
    return content + '<div class="records">' + "\n".join(cards) + "</div>"


def discovery():
    parts = []
    for name, engine in [
        ("oracle", "Oracle"),
        ("teradata", "Teradata"),
        ("sqlserver", "SQL Server"),
    ]:
        for kind, label in [
            ("columns", "Find columns"),
            ("keys", "Inspect keys"),
            ("lineage", "Trace existing views"),
        ]:
            file = f"{name}-{kind}.sql"
            parts.append(
                f'<details class="query" id="{name}-{kind}"><summary>{engine} · {label}</summary>'
                + block((KIT / "sql" / file).read_text(), file)
                + "</details>"
            )
    return "\n".join(parts)


def protocol():
    tools = []
    resources = []
    for node in ast.parse((ROOT / "agent_stdio.py").read_text()).body:
        if not isinstance(node, ast.FunctionDef):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call):
                continue
            name = ast.unparse(decorator.func)
            if name == "mcp.tool":
                args = ", ".join(a.arg for a in node.args.args)
                tools.append(f"<li><code>{node.name}({args})</code></li>")
            elif name == "mcp.resource":
                resources.append(
                    f"<li><code>{h(ast.literal_eval(decorator.args[0]))}</code></li>"
                )
    return f"""<details class="query"><summary>{len(tools)} MCP tools and {len(resources)} resource paths</summary>
    <p>Names and arguments come from <code>agent_stdio.py</code>. Use MCP tool discovery for defaults and accepted values.</p>
    <ul class="methods">{"".join(tools)}</ul><h3>Resources and templates</h3><ul class="methods">{"".join(resources)}</ul></details>"""


def constraints():
    rows = []
    for line in (ROOT / "CONSTRAINTS.md").read_text().splitlines():
        if not (line.startswith("|G") and line[2:4].isdigit() and line[4:5] == " "):
            continue
        key, code, tests, caveats = line.strip("|").split("|")
        rows.append(
            f'<details class="query" id="rule-{h(key[:3])}"><summary>{h(key)}</summary>'
            f"<p>{h(caveats)}</p><p><strong>Implementation</strong> · {h(code)}</p>"
            f"<p><strong>Tests</strong> · {h(tests)}</p></details>"
        )
    if len(rows) != 33:
        raise ValueError("Reconcile inherited constraint inventory")
    return "\n".join(rows)
