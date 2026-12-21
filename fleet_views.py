"""Read full, verified organization and part projections for a published shift.

The browser gets the same filtered records as a fresh reconstruction. This
shortcut is confined to immutable synthetic evidence. It provides no plan,
board, clearance, review decision or completion.
"""

from dataclasses import dataclass
from functools import lru_cache
import gzip
from io import BytesIO
import json
import logging
import zlib

from fleet_intake import require
from workload import SCENES, digest, encode


# Keep one timeline's worth of verified openings per worker. Both timelines
# share this LRU budget. It has no bearing on the scheduling horizon.
RECENT_CUTS = len(SCENES)

# Updated only after building and checking the release from the source replay.
INVENTORY = "48d2b09aea399030b2747b3881c70047ab454fef09b3745420f3fa6c8b7405b1"
MAX_VIEW = 24_000_000


def location(replay, scene):
    replay.row(scene)  # Reject unknown scene names before any file access.
    if hasattr(replay, "pending"):
        return replay.home.parent.parent, "outlook-" + scene
    return replay.home.parent, "economics-" + scene


def inputs(replay, scene):
    """Bind the read to the exact method, archive, network and evidence row."""
    from fleet_organization import directory

    home, name = location(replay, scene)
    identity = replay.identity(scene)
    return dict(
        name=name,
        revision=1,
        identity=identity,
        organization=directory(identity),
        row=digest(encode(replay.row(scene))),
        archive=digest((replay.home / (scene + ".zip")).read_bytes()),
        graph=digest((home / "job-network" / (scene + ".jsonl.gz")).read_bytes()),
    )


@dataclass(frozen=True)
class Opening:
    items: tuple
    groups: dict
    effects: dict
    links: dict
    blockers: dict
    preferences: dict
    committed: tuple


def _compact(items):
    """Share repeated immutable values within a single verified snapshot."""
    rosters = {}
    labels = {}
    for item in items:
        # Most of the 50,000 rows repeat the same few hundred rosters. Keep
        # these immutable in the cache. Pages restore private lists on output.
        for field in ("crew", "bemsids"):
            group = tuple(item[field])
            item[field] = rosters.setdefault(group, group)
        if item["job"] == item["soi"]:
            item["soi"] = item["job"]
        for field in ("aircraft", "start", "status"):
            value = item[field]
            item[field] = labels.setdefault(value, value)


@lru_cache(maxsize=RECENT_CUTS)
def unpack(compressed, expected, source):
    """Validate the entire projection, including facts outside the query."""
    with gzip.GzipFile(fileobj=BytesIO(compressed)) as stream:
        raw = stream.read(MAX_VIEW + 1)
    require(len(raw) <= MAX_VIEW and digest(raw) == expected, "Unverified shift views")
    data = json.loads(raw)
    require(encode(data["source"]) == source, "View belongs to another shift")
    groups = {}
    effects = {}
    teams = {k: frozenset(v) for k, v in data["teams"].items()}
    for group in data["groups"]:
        members = frozenset(group["members"])
        selected = frozenset().union(*(teams[m] for m in members))
        require(len(selected) == group["report"]["open"], "Incomplete group")
        groups[members] = selected, group["report"]
        effects[selected] = group["effects"]
    all_jobs = groups[frozenset(teams)][0]
    require(
        len(all_jobs) == len(data["items"]) == sum(map(len, teams.values()))
        and {x["job"] for x in data["items"]} == all_jobs,
        "Different opening jobs",
    )
    effects[None] = effects[all_jobs]
    items = tuple(data["items"])
    require(
        all(
            (r["preference"] is not None) == (r["status"] == "Committed")
            for r in items
        ),
        "Crew preferences differ from committed work",
    )
    _compact(items)
    committed = tuple(r for r in items if r["status"] == "Committed")
    preferences = {r["job"]: r["preference"] for r in committed}
    blockers = data["blockers"]
    require(
        preferences.keys() <= data["links"].keys()
        and blockers.keys() <= preferences.keys()
        and all(key in preferences for parents in blockers.values() for key in parents),
        "Tracker links differ from the frozen assignments",
    )
    return Opening(
        items, groups, effects, data["links"], blockers, preferences, committed
    )


def read(replay, scene):
    if getattr(replay, "size", None) != 50000 or replay.suite != "heldout":
        return None
    home, name = location(replay, scene)
    root = home / "shift-views"
    if not root.is_dir():
        return None
    try:
        manifest = (root / "inventory.json").read_bytes()
        require(digest(manifest) == INVENTORY, "Wrong view inventory")
        expected = json.loads(manifest)[name]
        return unpack(
            (root / (name + ".json.gz")).read_bytes(),
            expected,
            encode(inputs(replay, scene)),
        )
    except (OSError, ValueError, KeyError, TypeError, EOFError, zlib.error):
        # No fields or counts from the rejected file may reach a caller.
        logging.getLogger(__name__).warning("Rebuilding opening view for %s", name)
        return None


# These seals cover the complete studies and the code that evaluated them.
# They are distinct from the per-cutoff projections. Any change requires a
# new full audit. The solver and offline study commands always audit directly.
STUDIES = {
    "economics": "9982c154255caa2655ab7cd55964ec5b818a997bcc5dcc1dd0b01f9c7eac284c",
    "outlook": "11e99921b996f08bd708258ef965f3812c66452d755e71418a871e1096fd395e",
}


def publication(home, *, forward):
    """Return all inputs as read, plus a digest of verification dependencies."""
    from pathlib import Path
    import fleet_benchmark
    import forward_benchmark
    from fleet_source import SUITES

    policy = "outlook" if forward else "economics"
    prefix = "" if forward else "fleet-"
    names = [*SUITES, "refresh", "decision"]
    if not forward:
        names.append("evaluation")
    data = {k: (home / f"{prefix}{k}.json").read_bytes() for k in names}
    source = Path(__file__).parent
    modules = [
        "audit_fleet",
        "fleet_closeout_audit",
        "fleet_order_check",
        "fleet_decision",
        "fleet_evaluation",
        "fleet_source",
        "forward_audit",
        "forward_decision",
    ]
    engine = forward_benchmark if forward else fleet_benchmark
    identity = dict(
        policy=policy,
        implementation=engine.implementation(),
        checks={k: digest((source / f"{k}.py").read_bytes()) for k in modules},
        reports={k: digest(v) for k, v in data.items()},
    )
    return data, digest(encode(identity))


def published_inputs(home, *, forward):
    """Return exactly the bytes witnessed by the offline decision audit."""
    policy = "outlook" if forward else "economics"
    data, fingerprint = publication(home, forward=forward)
    return data if fingerprint == STUDIES[policy] else None


def published_choice(home, *, forward):
    """Load an exact copy of a checked release, or request a new audit."""
    data = published_inputs(home, forward=forward)
    if data is None:
        return None
    return json.loads(data["decision"]), json.loads(data["heldout"])
