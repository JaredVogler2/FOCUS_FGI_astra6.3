"""Standalone verified lead view. All assignments are present before interaction."""

from datetime import datetime
from html import escape
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from benchmark import board
from workload import Calendar

ASSETS = Path(__file__).parent / "web"


def render(c, p, frozen):
    """Use the independently checked appointment and SOI cells from the control."""
    original = board(c, p, Calendar.THREE_SHIFT).decode()
    table = (
        "<table>" + original.split("<table>", 1)[1].split("</table>", 1)[0] + "</table>"
    )
    table = table.replace("<th>Operation", "<th>SOI")
    window = "".join(x for x in original.splitlines() if x.startswith("<p>"))
    local = ZoneInfo(c.zone)
    opening = datetime.fromtimestamp(c.cutoff * 60, local)
    until = datetime.fromtimestamp(frozen.until * 60, local)
    label = f"{opening:%a, %b %d · %H:%M} – {until:%H:%M %Z}"
    roster = c.slots[0].roster
    shifts = {s.start for s in c.slots if s.shift == c.slots[0].shift}
    assignments = sorted(
        (b for b in p.work if b.start in shifts), key=lambda b: (b.start, b.key)
    )
    details = []
    for b in assignments:
        j = c.jobs[b.key]
        local_start = datetime.fromtimestamp(b.start * 60, local)
        local_end = datetime.fromtimestamp((b.start + j.minutes) * 60, local)
        assignment = p.crew_choices.get(b.key, {})
        details.append(
            dict(
                team=j.team or j.roles[0],
                people=[roster[n].bemsid or n for n in b.crew],
                margin=assignment.get("slack_minutes"),
                local=f"{local_start:%a %H:%M} – {local_end:%H:%M %Z}",
                parents=[
                    edge.parent for edge in j.parents if c.is_operation(edge.parent)
                ],
                starts=local_start.strftime("%b %d · %H:%M %Z"),
                ends=local_end.strftime("%b %d · %H:%M %Z"),
            )
        )
    if len(assignments) != len(frozen.assignments) + len(frozen.appointments):
        raise ValueError("Assignment count differs from frozen dispatch")
    protected = sum(x.protected for x in frozen.assignments)
    js = (ASSETS / "fleet-board.js").read_text()
    css = (ASSETS / "fleet-board.css").read_text()
    metadata = json.dumps(details, separators=(",", ":")).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Shift dispatch · FOCUS FGI</title>
<style>{css}</style></head>
<body><header><div class="wrap identity">
<div class="brand"><svg aria-hidden="true" width="32" height="32" viewBox="0 0 32 32"><path fill="#76e4ce" d="M2 6h27l-4 6H5zm4 9h17l-4 6H9zm4 9h7l-4 6z"/></svg> FOCUS <small>FGI</small></div>
<span class="environment">Synthetic replay</span>
<button id="help" aria-label="Shift guide">Shift guide <strong>?</strong></button>
</div></header>
<main class="wrap">
<section class="top">
<div><div class="eyebrow">{escape(label)}</div><h1>Shift dispatch</h1>
<div class="intro">Select a job for local times, crew IDs and predecessors.</div></div>
<div class="lock" title="{frozen.id}">Frozen plan <b>{frozen.id[:12]}</b></div>
</section>
<div class="stats">
<div><strong>{len(frozen.assignments):,}</strong> Assigned SOIs</div>
<div><strong>{len(frozen.appointments):,}</strong> Inspection duties</div>
<div><strong>{protected:,}</strong> Protected {"job" if protected == 1 else "jobs"}</div>
</div>
<div class="context">{window}
<p>Research exercise only. This board has no dispatch authority.</p></div>
<div class="tools">
<label class="find">Search<input type="search" id="search" placeholder="SOI, mechanic or BEMSID" autocomplete="off"></label>
<label>Aircraft<select id="aircraft"><option value="">All aircraft</option></select></label>
<label>Show<select id="scope"><option value="">All assignments</option><option>Protected</option><option>Inspection duties</option><option>Rework</option></select></label>
<button id="reset">Clear</button><button class="save" id="save">Export CSV</button>
</div>
<div class="summary"><div class="count" aria-live="polite" id="count"></div>
<button id="clock" aria-pressed="false">Show site times</button></div>
<div class="sheet">{table}</div>
<p class="end">CSV exports include UTC and site time. The through-completion forecast is separate.</p>
</main>
<dialog id="details" aria-labelledby="title"><form method="dialog"><button aria-label="Close details">Close</button></form>
<h2 id="title"></h2><dl id="facts"></dl></dialog>
<script type="application/json" id="metadata">{metadata}</script><script>{js}</script>
</body></html>""".encode()
