"""Read checked alternatives for exactly one synthetic opening.

These are stress tests. They are neither orders to dispatch nor observations
made after the cutoff. The offline builder retains the booking witnesses.
"""

from collections import Counter
from functools import lru_cache
from io import BytesIO
import gzip
import json
import zlib

from etrac import stamp
from fleet_intake import require
from fleet_source import SCENES
from workload import digest, encode

# Pinned after independent reconstruction with decision_study.py --verify.
DIGESTS = {
    "busy": "27998849d14f5615f9d582a02714790fbcd3196dc615893e3e6e645cc13fe67f",
    "fallback": "543010f53dedfe6362e7602c0f780cbe281b3750a3c62d9bcf6e1a13ea8861f3",
    "initial": "a067acd9583d6530ef799f0984fbe8d32f7bcaffbeab84aef190acdbb1f466c9",
    "late": "17137116be426505f0e613bdaa0915ea589d6f8b9d0c27537584645f2fb1d278",
    "quiet": "6ff03d4d0daa4b78fdad81fc3d6a818f85e749bb99096474cac823fa79fae581",
    "recovery": "452464cfe22bef5c57cc0e00c08d9d10eaa78915830f2f0c0a91cb55f95adbe6",
    "removal": "37def92a0f9351d4bfeea2653de66a34d99476eeb1696dfa6a9d01200c613784",
}
MAX_UNPACKED = 4_000_000
STUDY = "synthetic-readiness-v2"
IMPACTS = ("job", "assembly", "quality", "expedite", "part", "supplier", "handoff")


class Unavailable(ValueError):
    """Never silently substitute another revision or incomplete simulation."""


def known_sum(prices):
    return None if not prices or None in prices.values() else sum(prices.values())


def path_check(rows):
    require(
        rows
        and len({r["name"] for r in rows}) == len(rows)
        and all(
            type(r["weight"]) is int
            and 0 < r["weight"] <= 100
            and r["verified"] is True
            for r in rows
        )
        and sum(r["weight"] for r in rows) == 100,
        "Incomplete or invalid weighted scenarios",
    )


def validate(data, model, scene):
    opening = model.row(scene)
    f, p = data["finish"], data["price"]
    require(
        data["format"] == 2
        and data["identity"] == model.identity(scene)
        and data["inputs"] == digest(encode(opening))
        and f == opening["finishes"]
        and p == opening["prices"]
        and f.keys() == p.keys() == data["target"].keys()
        and known_sum(p) == opening["penalty"],
        "Different decision evidence",
    )
    require(
        sum(sum(v.values()) for v in data["teams"].values()) == opening["placed"]
        and set().union(*data["teams"].values()) == p.keys(),
        "Missing open work",
    )
    trials = data["trials"]
    paths = [r for r in trials if r["kind"] == "path"]
    path_check(paths)
    require(
        len({r["name"] for r in trials}) == len(trials)
        and any(
            r["name"] == "plan"
            and r["finishes"] == f
            and r["prices"] == p
            and not r["changes"]
            for r in paths
        ),
        "Missing reference path",
    )
    for r in trials:
        require(
            r["gates"].keys() <= data["jobs"].keys()
            and (
                r["kind"] == "path"
                or (r["weight"] == 0 and r["kind"] in IMPACTS and len(r["gates"]) == 1)
            ),
            "Unknown trial",
        )
        if not r["verified"]:
            require(r["cost"] is None and r["reason"], "Unverified quote")
            continue
        cost = r["cost"]
        total = known_sum(r["prices"])
        change = (
            total - opening["penalty"]
            if total is not None and opening["penalty"] is not None
            else None
        )
        require(
            r["finishes"].keys() == r["prices"].keys() == p.keys()
            and None not in r["finishes"].values()
            and total == cost["forecast_total"]
            and change == cost["fleet_delta"],
            "Mismatched forecast or price",
        )
    return data


@lru_cache(maxsize=len(SCENES))
def decode(payload, sha):
    if not sha or digest(payload) != sha:
        raise Unavailable("Unrecognized decision evidence")
    with gzip.GzipFile(fileobj=BytesIO(payload)) as stream:
        raw = stream.read(MAX_UNPACKED + 1)
    require(len(raw) <= MAX_UNPACKED, "Oversized decision evidence")
    return json.loads(raw)


def read(model, scene):
    model.row(scene)
    require(scene in SCENES, "Unknown cutoff")
    try:
        path = model.home.parent.parent / "decisions" / (scene + ".json.gz")
        require(path.stat().st_size <= MAX_UNPACKED, "Oversized decision archive")
        return validate(decode(path.read_bytes(), DIGESTS.get(scene)), model, scene)
    except (KeyError, OSError, EOFError, zlib.error, TypeError, ValueError) as exc:
        raise Unavailable(
            "No matching verified decision study for this cutoff"
        ) from exc


def quantile(values, q):
    """Inverse CDF, integer percent weights. No interpolation or rescaling."""
    require(
        type(q) is int
        and 1 <= q <= 100
        and all(type(w) is int and w > 0 for _, w in values)
        and sum(w for _, w in values) == 100,
        "Incomplete distribution",
    )
    if any(v is None for v, _ in values):
        return None
    cumulative = 0
    for value, weight in sorted(values):
        cumulative += weight
        if cumulative >= q:
            return value


def probability(values, target):
    if target is None or any(v is None for v, _ in values):
        return None
    return sum(w for v, w in values if v <= target)


def distribution(values, base, target=None):
    mid, high = quantile(values, 50), quantile(values, 90)
    return dict(
        p50=mid,
        p90=high,
        hold_pct=probability(values, base),
        on_time_pct=probability(values, target),
    )


def dates(d):
    return d | {k: stamp(d[k]) if d[k] is not None else None for k in ("p50", "p90")}


def exposure(data, visible):
    """Whole-fleet outcomes use a common path, never sums of percentiles."""
    paths = [t for t in data["trials"] if t["kind"] == "path"]
    path_check(paths)
    finish = data["finish"]
    contexts = []
    for row in paths:
        end = row["finishes"]
        later = sum(end[a] > base for a, base in finish.items())
        contexts.append(
            dict(
                name=row["name"],
                label=row["label"],
                weight=row["weight"],
                assumptions=len(row["gates"]),
                changed=len(row["changes"]),
                exchanges=row["exchanges"],
                later=later,
                last=stamp(max(end.values())),
                total=row["cost"]["forecast_total"],
                delta=row["cost"]["fleet_delta"],
            )
        )
    totals = [(c["total"], c["weight"]) for c in contexts]
    weighted = distribution(totals, known_sum(data["price"]))
    last = [(max(r["finishes"].values()), r["weight"]) for r in paths]
    fleet = dict(
        cost=weighted,
        last=dates(distribution(last, max(finish.values()))),
        all_hold_pct=sum(c["weight"] for c in contexts if c["later"] == 0),
        paths=contexts,
    )
    rows = []
    for a in visible:
        target = data["target"][a]
        ref = finish[a]
        observations = [(r["finishes"][a], r["weight"]) for r in paths]
        info = distribution(observations, ref, target)
        risks = [
            dict(
                name=r["name"],
                weight=r["weight"],
                label=r["label"],
                slip=r["finishes"][a] - ref,
                finish=stamp(r["finishes"][a]),
                penalty=r["prices"][a],
            )
            for r in paths
            if r["finishes"][a] > ref
        ]
        risks.sort(key=lambda x: (-x["slip"] * x["weight"], x["name"]))
        rows.append(
            dates(info)
            | dict(
                aircraft=a,
                finish=stamp(ref),
                price=data["price"][a],
                target=stamp(target) if target is not None else None,
                p90_slip=info["p90"] - ref if info["p90"] is not None else None,
                drivers=risks,
            )
        )
    rows.sort(key=lambda r: (r["hold_pct"], -r["p90_slip"], r["aircraft"]))
    return dict(fleet=fleet, aircraft=rows)


def impacts(data, members):
    """Only the named SOI or handoff was shocked. All prices remain fleet-wide."""
    rows = []
    for t in data["trials"]:
        if t["kind"] == "path":
            continue
        ((key, when),) = t["gates"].items()
        j = data["jobs"][key]
        if j["team"] not in members:
            continue
        a = j["aircraft"]
        before = data["finish"]
        change = next((time for job, time, _ in t["changes"] if job == key), j["start"])
        full = t["cost"] if t["verified"] else None
        differences = []
        if full:
            for aircraft, after in t["finishes"].items():
                prior = before[aircraft]
                if after == prior:
                    continue
                was, now = data["price"][aircraft], t["prices"][aircraft]
                differences.append(
                    dict(
                        aircraft=aircraft,
                        before=stamp(prior),
                        after=stamp(after),
                        minutes=after - prior,
                        delta=now - was
                        if was is not None and now is not None
                        else None,
                    )
                )
        part = data["parts"].get(t["impact"])
        details = (
            None
            if not part
            else dict(
                impact=part["impact"],
                part=part["part"],
                line=part["line"],
                ecd=part["ecd"],
                used=stamp(part["used"]),
                capped=part["capped"],
            )
        )
        rows.append(
            j
            | dict(
                key=key,
                case=t["name"],
                label=t["label"],
                kind=t["kind"],
                parent=t["parent"] or None,
                material=details,
                start=stamp(j["start"]),
                ready=stamp(when),
                alternative_start=stamp(change) if full else None,
                before=stamp(before[a]),
                after=stamp(t["finishes"][a]) if full else None,
                verified=t["verified"],
                reason=t["reason"],
                changes=len(t["changes"]) if full else None,
                exchanges=t.get("exchanges"),
                delta=full["fleet_delta"] if full else None,
                total=full["forecast_total"] if full else None,
                differences=differences,
            )
        )
    return sorted(
        rows,
        key=lambda r: (
            r["delta"] is None,
            -abs(r["delta"] or 0),
            r["start"],
            r["case"],
        ),
    )


def scope_counts(data, members):
    return sum((Counter(data["teams"][name]) for name in members), Counter())
