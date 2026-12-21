"""Test the same hard observation rules on development facts before validation.

This script never pulls a held-out fixture. Both variants run only on the
development seed. All times are diagnostic. There is no display measurement.
"""

from dataclasses import asdict
import json
from time import perf_counter

from audit_fleet import check_observations
from fleet_cycle import CREW, POLICY, paired_observations, verify_development
from fleet_crew import prefer
from fleet_search import optimize
from fleet_closeout_audit import receipt, movements, restart_path
from fleet_cost import known_subtotal
from test_fleet_closeout import record
from test_fleet_observation import development
from verify import verify
from workload import digest, encode


def check(restricted):
    data = development(restricted)
    case = data.case
    tick = perf_counter()
    methods = {}
    proposals = []
    for method in ("capacity", "closeout", "restart"):
        result = optimize(case, method, policy=POLICY)
        if result.status != "VERIFIED":
            raise ValueError("Unfinished station variant")
        verify(case, result.plan)
        staffed = prefer(case, result.plan, data.evidence, CREW)
        verify(case, staffed)
        observations = paired_observations(case, staffed)
        row = dict(inputs=data.report, observations=observations)
        check_observations(
            "challenge_d" if restricted else "challenge_c", row, 2, case, staffed
        )
        if (staffed.penalties, staffed.finish) != (
            result.plan.penalties,
            result.plan.finish,
        ):
            raise ValueError("Crew assignment affected the economic decision")
        proposals.append(result)
        methods[method] = dict(
            status=result.status,
            choice=result.selected,
            witnesses=verify_development(case, staffed),
            observation_id=digest(encode(observations)),
            protected=sum(b in case.locks for b in staffed.work),
            observations=len(observations),
            subtotal=known_subtotal(staffed),
            covered=sorted(a for a, x in staffed.penalties.items() if x is not None),
            total=staffed.total,
        )
    first, second, third = proposals
    prior = record(case, second.plan, third) | dict(method="restart")
    policy = asdict(POLICY)
    main = record(case, first.plan, second)
    receipt(main, policy)
    movements(case, first.plan, second.plan, main, policy)
    receipt(prior, policy)
    restart_path(case, first.plan, second.plan, third.plan, prior, policy)
    if any(
        m["covered"] != methods["capacity"]["covered"] or m["total"] is not None
        for m in methods.values()
    ):
        raise ValueError("Unequal coverage or incorrect total")
    return dict(
        seed=107,
        scene="busy",
        size=9000,
        normalized=data.report["normalized"],
        restricted=restricted,
        results=methods,
        seconds=round(perf_counter() - tick, 5),
    )


if __name__ == "__main__":
    for mode in (False, True):
        print(json.dumps(check(mode), sort_keys=True), flush=True)
