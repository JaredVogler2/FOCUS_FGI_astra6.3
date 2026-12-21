"""Development-only comparison using complete domain restrictions."""

from fleet_deadlines import Limits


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


class Envelope(Limits):
    """Enforce the entire set of surviving positions for each price choice.

    If the selected price allows this operation only in slots in S, the
    whole cohort must be there. The sum over all such price selectors is
    either zero or one. For wide domains omit redundant union cuts.
    """

    latest = Limits.reduce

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
