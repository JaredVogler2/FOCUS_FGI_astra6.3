# FOCUS FGI

Synthetic-only scheduling research. No operational data, connectors, runner configuration, or dispatch authorization belongs in this public repository.

## Scope contract

At the site-local planning cutoff, include every aircraft with open work whose **scheduled unload goal date is today or earlier**. Actual unload is not an eligibility requirement. Before that date, preserve and replay job completions and constraint additions/removals; do not schedule that aircraft in FGI. At entry, inherit its work and constraints as of the cutoff. Exclude aircraft with no open work. Flag missing dates as unknown instead of silently admitting them or reporting them as on time. Capacity assumptions for fixtures are not limits on eligibility.

## Optimization and timing

Carry forward the existing hard constraints and independent verification. Do not drop external dependency or shared-capacity facts just because a job is out of FGI scope. Minimize modeled fleet-wide penalties after the scheduled goal, under approved penalty rules. Unknown completion dates or missing penalty rules are not zero cost. Keep next-shift executable work separate from the through-completion forecast.

Normal pre-shift target: 15 minutes from the earlier of cutoff or first pull through the first verified lead board. Record initial snapshot build, exceptional recovery, and forecast readiness separately. Compare full rebuild, changes-only refresh and verified reuse, with workload and correctness held constant.

## Starter

`fgi_scope.py` implements synthetic, time-zoned eligibility and history replay only. `python -m unittest -v` exercises the entry boundary. Implement approved source adapters and penalty values only in an authorized environment. Next milestone: unchanged-constraint solver adapter and independently verified synthetic replay; no runtime or schedule-quality claims yet.
