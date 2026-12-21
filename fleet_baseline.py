"""Frozen ordering, packing, commitment and selection algorithms for matched experiments."""

from hashlib import sha256
import inspect

import planner
from verify import verify

REVISION = "96ecfd6a26b09792db259154fc0093c2ff654c1f"
LOGIC = "7af4b7c5e7fce88fb297534299bd694fef1eabda4c8a93b5ff0c5ed7b0e636a7"


def assert_baseline():
    # The selected penalty clock and hard input contract are shared across methods.
    components = (
        planner.price,
        planner.respects,
        planner.Ledger,
        planner.decode,
        planner.solve,
    )
    source = "\n".join(inspect.getsource(x) for x in components)
    if sha256(source.encode()).hexdigest() != LOGIC:
        raise ValueError("Frozen scheduling policy changed")


def baseline(case, *, observe=None):
    assert_baseline()
    plan = planner.solve(case, observe=observe)
    verify(case, plan)
    return plan
