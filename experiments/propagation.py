"""Development screen for tighter resource propagation.

Only a necessary test. A fully loaded interval leaves no room for a
different job. Grouped copies with a common legal domain can be treated
as one demand for this purpose. The exact model still runs afterward.
"""

from fleet_deadlines import Limits


def exclusions(capacities, demands):
    """Intervals whose supply is used up by the work trapped inside them.

    Return a bit mask of tight intervals starting *after* each first
    turn and another of tight intervals ending *before* each last turn.
    A saturated interval cannot serve work lying partly outside it. The
    mandatory load counted to prove saturation excludes any such work.
    """
    n = len(capacities)
    ends = [[] for _ in range(n)]
    for first, last, seats in demands:
        ends[last].append((first, seats))
    suffix, prefix = [0] * n, [0] * n
    by_first = [0] * n
    for right, items in enumerate(ends):
        for first, load in items:
            by_first[first] += load
        free = 0
        for left in range(right, -1, -1):
            free += capacities[left] - by_first[left]
            if free < 0:
                return None
            if free == 0:
                interval = (2 << right) - (1 << left)
                if left:
                    suffix[left - 1] |= interval
                if right + 1 < n:
                    prefix[right + 1] |= interval
    for i in range(1, n):
        prefix[i] |= prefix[i - 1]
        suffix[n - 1 - i] |= suffix[n - i]
    return suffix, prefix


class Tight(Limits):
    """Propagate precedence and saturated periods to a bounded fixpoint."""

    def __init__(self, network, lo, hi, x, m):
        super().__init__(network, lo, hi, x, m)
        self.domains = {
            k: sum(1 << (s - lo) for s in domain) for k, domain in x.items()
        }
        self.parents = {
            k: tuple(e.parent for e in network.c.jobs[k].parents if e.parent in x)
            for k in x
        }

    def latest(self, deadline):
        d = self.domains.copy()
        for k, (a, turns) in self.end.items():
            if a in deadline and turns[0][1] > deadline[a]:
                d[k] = sum(1 << (t - self.lo) for t, end in turns if end <= deadline[a])
                if not d[k]:
                    return None
        for _ in range(5):
            changed = False
            for k in reversed(self.keys):
                for p in self.parents[k]:
                    v = d[p]
                    d[k] &= -(2 * (v & -v))
                if not d[k]:
                    return None
            for k in self.keys:
                for child in self.children[k]:
                    d[k] &= (1 << (d[child].bit_length() - 1)) - 1
                if not d[k]:
                    return None
            for group, demands in self.loads.items():
                load = [
                    ((d[k] & -d[k]).bit_length() - 1, d[k].bit_length() - 1, seats)
                    for k, seats in demands
                ]
                masks = exclusions(self.cap[group], load)
                if masks is None:
                    return None
                suffix, prefix = masks
                for (k, _), (first, last, _) in zip(demands, load, strict=True):
                    reduced = d[k] & ~(suffix[first] | prefix[last])
                    if not reduced:
                        return None
                    if reduced != d[k]:
                        changed = True
                        d[k] = reduced
            if not changed:
                break
        return {k: v.bit_length() - 1 + self.lo for k, v in d.items()}
