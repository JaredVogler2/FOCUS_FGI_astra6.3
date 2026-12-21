"""Comparable fleet outcomes. A missing outcome never contributes an implicit zero."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Comparison:
    comparable: bool
    total_change: int | None
    covered_change: int | None
    gained_finish: tuple[str, ...]
    lost_finish: tuple[str, ...]
    gained_price: tuple[str, ...]
    lost_price: tuple[str, ...]
    newly_blocked: tuple[str, ...]


def priced(plan):
    return frozenset(a for a, p in plan.penalties.items() if p is not None)


def known_subtotal(plan):
    values = [x for x in plan.penalties.values() if x is not None]
    return sum(values) if values else None


def compare(before, after):
    if (
        before.finish.keys() != after.finish.keys()
        or before.penalties.keys() != after.penalties.keys()
    ):
        raise ValueError("Different eligible fleet")
    a, b = ({k for k, v in p.finish.items() if v is not None} for p in (before, after))
    x, y = priced(before), priced(after)
    comparable = a == b and x == y and bool(x)
    return Comparison(
        comparable,
        after.total - before.total
        if comparable and before.total is not None and after.total is not None
        else None,
        sum(after.penalties[k] - before.penalties[k] for k in x)
        if comparable
        else None,
        tuple(sorted(b - a)),
        tuple(sorted(a - b)),
        tuple(sorted(y - x)),
        tuple(sorted(x - y)),
        tuple(sorted(after.blocked.keys() - before.blocked.keys())),
    )


def better(before, after):
    result = compare(before, after)
    return result.comparable and not result.newly_blocked and result.covered_change < 0
