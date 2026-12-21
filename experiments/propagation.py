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

    def reduce(self, deadline):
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
        return d

    def latest(self, deadline):
        d = self.reduce(deadline)
        if d is None:
            return None
        return {k: v.bit_length() - 1 + self.lo for k, v in d.items()}


def unions(items, cap):
    """All possible unions or the generating set for a large domain.

    Each individual domain is included even if the cut budget is reached.
    This is sufficient for an integral selector. Extra unions are valid
    fractional cuts only and can never rule out an integer placement.
    """
    groups = sorted(set(items))
    masks = set()
    for mask in groups:
        masks.update([mask | x for x in masks])
        masks.add(mask)
        if len(masks) > cap:
            return groups
    return sorted(masks)


class Envelope(Tight):
    """Enforce the entire set of surviving positions for each price choice.

    If the selected price allows this operation only in slots in S, the
    whole cohort must be there. The sum over all such price selectors is
    either zero or one. For wide domains omit redundant union cuts.
    """

    latest = Tight.reduce

    def embed(self, x, picks, m):
        for k, times in x.items():
            bound = len(m.cohorts[k])
            masks = [(i, d[k]) for i, d in picks]
            all_slots = 0
            for _, mask in masks:
                all_slots |= mask
            for t, v in times.items():
                if not (all_slots & (1 << (t - self.lo))):
                    m.bounds[v] = 0
            for subset in unions((d for _, d in masks), cap=32):
                if subset == all_slots:
                    continue
                m.constrain(
                    [
                        (v, 1)
                        for t, v in times.items()
                        if (all_slots & ~subset) & (1 << (t - self.lo))
                    ]
                    + [(i, bound) for i, mask in masks if mask & ~subset == 0],
                    bound,
                )
