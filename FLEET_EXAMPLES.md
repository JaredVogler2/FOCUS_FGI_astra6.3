# Checking the fleet objective against exact solutions

The [small oracle](fleet_oracle.py) enumerates admissible starts and qualified crew assignments. It independently verifies each complete physical candidate. This study uses the minimum cost after exhaustive search. When an aircraft is blocked, the total and its gap remain unknown. A covered minimum applies only to the same aircraft with known finishes and prices.

## Which aircraft should go first?

Move B ahead of A while holding the other jobs fixed. The signed change is the sum of the changes on all aircraft. Below, a negative number favors B first. The two paired cases have identical resources, precedence and available times. Only their second penalty tiers change.

|Synthetic case|A then B|B then A|Change on A|Change on B|Fleet change|Best first|
|---|---:|---:|---:|---:|---:|---|
|Six aircraft|3,600|2,925|+75|-750|-675|B|
|B becomes expensive sooner|1,050|375|+75|-750|-675|B|
|A becomes expensive sooner|375|1,050|+750|-75|+675|A|

The [five fixed controls](evidence/oracle.json) include the reconstructed six-aircraft counterexample with 720 feasible orders. Both shared-resource controls have two legal complete assignments of the placeable work. Adding one aircraft with no part receipt leaves 2,385 on the priced subset and withholds the total.

## Gaps to exhaustive search

Each cell gives **matches / largest gap** in synthetic units. The number of cases is the denominator for every method on that row. Lower gaps are better. Missing outcomes, unequal identities and unfinished enumeration are rejected before a gap is computed. Repeated fixed controls are excluded.

|Family|Draw|Coverage|Cases|Baseline|Delay|Bounded|Capacity|Closeout|Second start|
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
|Tiered|[dev](evidence/fleet-small-dev.json)|full|10|0 / 2,430|7 / 450|10 / 0|10 / 0|10 / 0|10 / 0|
|Tiered|[heldout](evidence/fleet-small-heldout.json)|full|20|0 / 2,550|8 / 1,470|20 / 0|20 / 0|20 / 0|20 / 0|
|Tiered|[challenge](evidence/fleet-small-challenge.json)|full|20|0 / 2,400|12 / 765|20 / 0|20 / 0|20 / 0|20 / 0|
|Tiered|[validation](evidence/fleet-small-validation.json)|full|20|0 / 3,435|5 / 1,965|20 / 0|20 / 0|20 / 0|20 / 0|
|Coupled|[dev](evidence/fleet-coupled-dev.json)|full|6|6 / 0|6 / 0|6 / 0|6 / 0|6 / 0|6 / 0|
|Coupled|[dev](evidence/fleet-coupled-dev.json)|same priced names|2|2 / 0|2 / 0|2 / 0|2 / 0|2 / 0|2 / 0|
|Coupled|[held](evidence/fleet-coupled-held.json)|full|18|18 / 0|18 / 0|18 / 0|18 / 0|18 / 0|18 / 0|
|Coupled|[held](evidence/fleet-coupled-held.json)|same priced names|6|5 / 245|6 / 0|6 / 0|6 / 0|6 / 0|6 / 0|
|Coupled|[challenge](evidence/fleet-coupled-challenge.json)|full|18|18 / 0|18 / 0|18 / 0|18 / 0|18 / 0|18 / 0|
|Coupled|[challenge](evidence/fleet-coupled-challenge.json)|same priced names|6|6 / 0|6 / 0|6 / 0|6 / 0|6 / 0|6 / 0|
|Coupled|[validation](evidence/fleet-coupled-validation.json)|full|18|18 / 0|18 / 0|18 / 0|18 / 0|18 / 0|18 / 0|
|Coupled|[validation](evidence/fleet-coupled-validation.json)|same priced names|6|6 / 0|6 / 0|6 / 0|6 / 0|6 / 0|6 / 0|
|Shared turns|[dev](evidence/fleet-turns-dev.json)|full|9|0 / 4,605|0 / 1,768|0 / 1,247|0 / 1,247|9 / 0|9 / 0|
|Shared turns|[dev](evidence/fleet-turns-dev.json)|same priced names|3|0 / 492|0 / 492|0 / 492|0 / 492|3 / 0|3 / 0|
|Shared turns|[validation](evidence/fleet-turns-validation.json)|full|30|2 / 4,923|6 / 3,395|9 / 3,395|11 / 2,456|30 / 0|30 / 0|
|Shared turns|[validation](evidence/fleet-turns-validation.json)|same priced names|10|1 / 2,925|1 / 1,650|4 / 1,650|4 / 1,125|10 / 0|10 / 0|

The delay column for tiered draws uses the raw dispatch order before the incumbent comparison. The bounded, capacity and two closeout searches have the enumeration shortcut disabled for tiered and coupled fixtures. Shared turns always exceed the built-in enumeration limits. Each row compares a fixed set of draws. Validation was set aside for the six-method study. The earlier draws are development or replication cases.

## Mean gap on the new validation draws

|Family|Coverage|Cases|Baseline|Delay|Bounded|Capacity|Closeout|Second start|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|Tiered|full|20|1,202.2|360.0|0.0|0.0|0.0|0.0|
|Coupled|full|18|0.0|0.0|0.0|0.0|0.0|0.0|
|Coupled|same priced names|6|0.0|0.0|0.0|0.0|0.0|0.0|
|Shared turns|full|30|1,450.6|811.1|680.1|570.6|0.0|0.0|
|Shared turns|same priced names|10|1,202.2|660.6|499.2|330.9|0.0|0.0|

Tiered draws vary marginal prices and handoff lags on a common certified resource. Coupled draws include a protected last turn, cross-aircraft work, an outside booking, task credentials, a shared fixture and a quality check. The small coupled control can itself try all aircraft permutations.

The shared-turn draws have six work slots, two inspections using a common gauge and a named protected booking. Each inspection depends on work on two aircraft. Every fourth draw adds a seventh aircraft without parts. In the [initial one-pass test](evidence/fleet-turns-local.json) the limited neighborhood missed every development minimum. Allowing all placements on these compact calendars closed the gap. This does not establish optimality for a 50,000-job schedule.

Recreate these tables with `python fleet_examples.py | cmp - FLEET_EXAMPLES.md`. [Run the experiments](FLEET_SEARCH.md#reproduce-the-experiment) or [compare the full-size methods](FLEET_DECISION.md).
