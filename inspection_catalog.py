"""Bind configured baseline SOIs to exact source rows before any CI planning."""

from collections.abc import Callable, Iterable, Mapping

from inspection_events import Inspection, Link
from model import Job


def bind_baselines(
    operations: Iterable[tuple[str, Link]],
    allowances: Mapping[str, int],
    demand: Callable[[Link], tuple[Job, Job, Job]],
) -> tuple[Inspection, ...]:
    """Select exact SOIs only. The operation census can span many aircraft and lines.

    The caller supplies normalized job keys, unmodified source identities, and a
    per-baseline estimator for opening, one unissued finding, and revalidation.
    Keep the allowlist and resolved staffing policy at the source boundary.
    """
    for soi, expected in allowances.items():
        if (
            not isinstance(soi, str)
            or not soi.strip()
            or type(expected) is not int
            or expected < 0
        ):
            raise ValueError("Invalid inspection catalog entry")
    selected = []
    keys, links = set(), set()
    for key, link in operations:
        if not isinstance(link, Link) or not isinstance(key, str) or not key.strip():
            raise ValueError("Missing source operation identity")
        if key in keys or link in links:
            raise ValueError("Duplicate source operation")
        keys.add(key)
        links.add(link)
        if link.soi not in allowances:
            continue
        opening, estimate, validation = demand(link)
        selected.append(
            Inspection(link, key, allowances[link.soi], opening, estimate, validation)
        )
    return tuple(sorted(selected, key=lambda s: s.key))
