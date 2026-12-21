"""Read-only, cutoff-specific material dependency trace for a verified plan."""

from collections import Counter, defaultdict, deque

from etrac import stamp
from fleet_intake import require


PAGE = 50


def upstream(ctx, key, info):
    """Collect all still-conditional parents, including required paired work."""
    sources = set()
    materials = set()
    queue = [key]
    paired = defaultdict(list)
    for parent, child in ctx.case.required_pairs:
        paired[parent].append(child)
    while queue:
        job = queue.pop()
        if job in sources or job not in ctx.conditional:
            continue
        sources.add(job)
        item = ctx.case.jobs[job]
        materials.update(item.parts)
        queue.extend(edge.parent for edge in item.parents)
        queue.extend(paired[job])
    planes = {ctx.case.jobs[k].aircraft for k in sources}
    return dict(
        conditional=key in ctx.conditional,
        parts=[
            p
            for p in info["parts"]
            if p["soi"] == key or p["soi"] in sources or p["impact"] in materials
        ],
        holds=[h for h in info["holds"] if h["aircraft"] in planes],
    )


def routes(ctx, root):
    """Shortest directed relationship to each job, counting any shared child once.

    A mandatory observer can be a dependency of its parent even when the
    forward network expresses the relation in the opposite direction.
    Traverse inspection duties too, counting real SOIs only when rendering.
    """
    reverse = defaultdict(list)
    for parent, observer in ctx.case.required_pairs:
        reverse[observer].append(parent)
    found = {root: (0, None, "direct")}
    todo = deque([root])
    while todo:
        key = todo.popleft()
        steps = found[key][0] + 1
        arcs = [(k, edge.kind) for k, edge in ctx.children.get(key, ())]
        arcs.extend((k, "paired") for k in reverse.get(key, ()))
        for child, kind in sorted(arcs):
            if child not in found:
                found[child] = (steps, key, kind)
                todo.append(child)
    return found


def page_number(value):
    if (
        isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
        and len(value) <= 9
    ):
        value = int(value)
    require(type(value) is int and 0 <= value < 10**9, "Invalid impact offset")
    return value


def affected(ctx, info, impact, offset=0, *, selected=None):
    """Describe structural links and outstanding assumptions without repricing."""
    offset = page_number(offset)
    matches = [p for p in info["parts"] if p["impact"] == impact]
    require(len(matches) == 1, "Unknown part impact at this cutoff")
    part = matches[0]
    root = part["soi"]
    require(
        root in ctx.bookings
        and ctx.case.is_operation(root)
        and impact in ctx.case.jobs[root].parts
        and (impact not in ctx.case.receipts) == part["restricted"]
        and part["scheduled"] == stamp(ctx.bookings[root].start),
        "Part impact and verified source differ",
    )
    paths = routes(ctx, root)
    jobs = [k for k in paths if ctx.case.is_operation(k)]
    contingent = sum(k in ctx.conditional for k in jobs)
    require(
        len(jobs) == part["successors"] + 1
        and contingent == part["contingent"] + int(root in ctx.conditional)
        and (not part["restricted"] or contingent == len(jobs))
        and all(k in ctx.bookings for k in jobs),
        "Impact census differs from verified forecast",
    )
    if selected is not None:
        # Retain paths through jobs outside the filter. Only the returned job
        # census is scoped. An empty intersection has no first or last date.
        jobs = [k for k in jobs if k in selected]
        if not jobs:
            return None
        contingent = sum(k in ctx.conditional for k in jobs)
    jobs.sort(key=lambda k: (k != root, ctx.bookings[k].start, paths[k][0], k))

    def row(key):
        item = ctx.case.jobs[key]
        n, predecessor, kind = paths[key]
        pending = upstream(ctx, key, info)
        start = ctx.bookings[key].start
        ids = sorted(
            p["impact"]
            for p in pending["parts"]
            if p["restricted"] and p["impact"] != impact
        )
        holds = sorted({h["aircraft"] + " · " + h["hold"] for h in pending["holds"]})
        return dict(
            key=key,
            aircraft=item.aircraft,
            start=stamp(start),
            end=stamp(start + item.minutes),
            via=predecessor,
            relation=kind,
            steps=n,
            conditional=pending["conditional"],
            committed=key in ctx.commitments,
            other_impacts=ids,
            holds=holds,
        )

    return dict(
        impact=impact,
        root=root,
        active=part["restricted"],
        total=len(jobs),
        waiting_on_part=len(jobs) if part["restricted"] else 0,
        conditional=contingent,
        by_aircraft=dict(Counter(ctx.case.jobs[k].aircraft for k in jobs)),
        first=stamp(min(ctx.bookings[k].start for k in jobs)),
        last=stamp(max(ctx.bookings[k].start + ctx.case.jobs[k].minutes for k in jobs)),
        items=[row(k) for k in jobs[offset : offset + PAGE]],
        offset=offset,
        next_offset=offset + PAGE if offset + PAGE < len(jobs) else None,
    )
