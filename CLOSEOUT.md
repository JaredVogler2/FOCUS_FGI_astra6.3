# Searching around fleet completion times

A crew slot can sit on the critical path of several aircraft. Finishing one of them earlier may require pushing back another. The decision needs the **net change on the entire eligible fleet**. Saving 40 minutes at one late tier can be worth less than a 15-minute slip at another.

## How a move is valued

For a fully known forecast the only price comparison is

```text
change = sum over all aircraft a of
         (penalty_a(new finish_a) − penalty_a(old finish_a))
```

For example, try `python fleet_oracle.py`. In the six-aircraft reconstruction, swapping A and B makes A 75 units more expensive and B 750 cheaper. The other four charges stay fixed. The fleet goes from 3,600 to 2,925. The independent enumeration checks 720 feasible orders. In the paired two-aircraft fixtures only the second tier changes, and the preferred order reverses.

A missing forecast or missing price withholds the fleet total. An alternative must preserve both sets of identified aircraft with known finishes and known prices. Added unplaced operations also prevent adoption. On an incomplete forecast, an improvement applies only to the identical priced set. This search fixes the unpriced aircraft's work. An aircraft from another planning day can still constrain the current schedule through prior completion or reserved workers. A completion with only a time anchor remains visible in the source. It earns no shift credit without an aircraft identity.

## From a verified forecast to a small integer problem

`fleet_search.optimize` retains a verified incumbent through every step. The closeout method starts from the whole capacity search. Each candidate search considers windows near one or more forecast releases. The policy configures their width, grouping, look-ahead, move radius, solver time and node allowance. On a small calendar there is room to use every slot.

1. **Freeze sensitive work.** Keep named appointments, real and provisional customer inspection sequences, protected bookings, mixed roles, mandatory leads or mentors, unpriced work and both endpoints of timing relations other than ordinary zero-lag finish-to-start or directed after-completion. Keep people with outside work or insufficient travel or shift-budget headroom fixed. Maintain a roster per shift within each activation ceiling. These restrictions can forego improvements.
2. **Build possible placements.** Each remaining SOI must stay inside its window and legal calendar, after its fixed predecessors and before its fixed successors. Require the right team, pool, task credentials valid for the entire duty, actual availability and transfer allowance. Equipment counts subtract fixed uses. Mandatory receipts and holds are unchanged. No condition is cleared by this step.
3. **Compress only interchangeable paths.** Disconnected blocks may share variables when they have identical resource needs, feasible starts, aircraft, initial times and internal edges. Each integer variable counts how many copies run in one slot. Require the total number of copies at every step. For each internal edge, the number of children through time t can be no larger than the number of parents strictly before t. Consequently the i-th earliest child follows the i-th earliest parent. The same ordering restores named operations across all arcs, including joins.
4. **Count qualified workers without guessing names.** For each crew set that can be formed by the union of task eligibility lists in a slot, total the required seats whose eligible names lie wholly inside this set. Demand cannot exceed the size of the set. Any failed matching would violate such an inequality by Hall's theorem. A multi-person operation counts once per seat. After solving, construct a distinct-name matching by augmenting paths. An unsupported number of credential combinations withholds that window. The experimental acceptance check rejects unsupported windows.
5. **Use actual contract prices.** For small products, enumerate the strictly cheaper joint price vectors of the aircraft that can finish in the window. A flat price tier uses its last possible end as the latest permissible release. Propagate each candidate's deadlines upstream. If all work forced into any interval exceeds even the optimistic available crew or tool seats, that vector is impossible. The remaining vectors are embedded in the integer model. For a large product of prices, use binary variables that charge a tier if any required end crosses it. Handoff lag enters the price in either formulation. A final tie-break minimizes how many tasks have to change time.
6. **Recover and independently verify the entire fleet.** A solver success needs integral, in-bounds quantities, every original inequality, an objective that agrees after rounding and a closing integer bound. The actual value comes from independently verified physical operations. Reprice every aircraft and check each contribution. A partial solve or a missed deadline earns no economic credit. A numerical fault returns the earlier verified proposal with an explicit failure status and disqualifies the experiment. An unchanged incumbent can still supply a verified board. Absolute timeouts must be counted even when using fallback.

The first pass considers successive groups of forecast releases. The next starts with a shorter group, bringing a previous boundary inside a window. Each pass recomputes those releases and the legal windows from the verified fleet it receives. A tie in one pass cannot end the search early because the next grouping can still improve. For a small calendar the single whole-calendar solve takes precedence over repeated grouping.

All slot windows are disjoint within a pass. A movement across their boundaries is forbidden. Compatible finish-to-start chains remain ordered and any job outside a release window cannot become that aircraft's last operation merely by moving inside an earlier window. The final audit compares actual pre-preference assignments, verifies the claimed scope of each window, and reconciles price changes, time changes, same-time reassignments and the next-shift dispatch difference. A compact list of the changed bookings reconstructs each intermediate schedule from its predecessor. The auditor independently checks these schedules and distinguishes bookings visited again from those restored to the original state. It compares the net result with the full saved forecast. A failure on any pass discards the batch and leaves the original verified plan in place. The refresh comparison requires an identical search path apart from elapsed times. Experience preferences then act only on ties with every start and finish fixed.

## Second starting order

The sixth method finishes the first five steps and preserves their checked incumbent. It also holds the physical candidate from the unbuffered capacity order with the ordinary roster. That order can be a poor answer by itself and still expose a different release grouping. If it was already the incumbent or unavailable, record the skip. Otherwise require the same finishes and prices by **identity**, and the same blocked operation keys. The second order may be worse at the beginning. Only the final, fully verified difference from the first winner matters. A timeout, failed check, tie or increase leaves the first winner in place.

For a second start, the final proposal may be discarded. Keep the last booking changes even then. The audit regenerates the seed from the recorded order, checks the assignment checksum and full hard rules, reconstructs and reprices all subsequent bookings and compares the actually published schedule with the lower-cost verified option. This allows inspection of losing alternatives without rerunning any integer solve. When both proposals tie, the one obtained first remains selected.

**A restricted optimum does not prove a fleet optimum.** The pool of workers, slot grid, move radius, resource assumptions, locked operations and decomposed windows restrict the search. Report a verified plan and a separate lower bound. Only the exhaustive small oracle certifies the best feasible total for those cases.

## Reproduce the development checks

Run on Python 3.12 with SciPy 1.17.0 and NumPy 2.3.5. HiGHS runs in one thread. For the comparison commands in this section use only the four-method **development** outputs. The complete measurement must start from source again.

```sh
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest -q test_fleet_neighborhood test_fleet_deadlines test_fleet_intervals test_fleet_closeout test_fleet_passes test_fleet_restart test_engine_review test_fleet_observation
python experiments/turns.py --local-only | cmp - evidence/fleet-turns-local.json
python experiments/turns.py | cmp - evidence/fleet-turns-dev.json
python experiments/intervals.py --no-profiles
python experiments/intervals.py
python experiments/intervals.py --tight
python experiments/local_search.py --passes 3 initial busy removal
```

`--local-only` reproduces the narrow development search on six-aircraft calendars beyond both built-in enumeration shortcuts. On nine full and three incomplete examples it missed every optimum. The whole small calendar matched every proved full optimum and every minimum comparable subtotal. Those development results justify testing the idea on new fixtures. They confer no guarantee at 50,000 jobs.

`experiments/intervals.py` compares individual bottlenecks outside the readiness measurements. The `--tight` experiment propagates fully occupied intervals along the precedence graph. `experiments/local_search.py` first reconstructs and verifies the economic assignments before the crew preference pass. It supports the same extra filter and optional redundant balance equations for fully loaded roles. Each setting is a development experiment. Any gain must survive an end-to-end comparison with the same time budget and held-out workload rules.

## Engine, window and restart experiments

See the [development decision table](ENGINE_DECISION.md) for every matched engine result, the two wider-window failures and the alternate starts. To reconstruct the starting physical files, run the development benchmark in a clean copy of the [four-method version](evidence/second-study/README.md) with output in a new directory. From the current checkout each development diagnostic accepts `--home` with that directory, defaulting to `results/capacity-study/development`. The measurement command below assumes local Chromium is already available through Playwright.

```sh
export PYTHONPATH=. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
# Only this command runs in the four-method checkout.
python fleet_benchmark.py --suite development --out /tmp/fgi-prior-development
# Run the commands below in the current checkout.
home=/tmp/fgi-prior-development
python experiments/review.py | cmp - ENGINE_DECISION.md
python experiments/local_search.py --home "$home" --tight --passes 3 initial busy removal
python experiments/local_search.py --home "$home" --tight --passes 4 quiet late fallback recovery
python experiments/local_search.py --home "$home" --tight --balanced --passes 3 initial busy removal
python experiments/local_search.py --home "$home" --domains --passes 3 initial busy removal
python experiments/local_search.py --home "$home" --tight --passes 3 --width 36 initial busy removal
python experiments/local_search.py --home "$home" --tight --passes 3 --advance 0 initial busy removal
python experiments/local_search.py --home "$home" --radius 2 --passes 2 --width 16 --group 1 initial busy removal
python experiments/local_search.py --home "$home" --radius 2 --passes 2 --width 24 --tight initial busy removal
python experiments/local_search.py --home "$home" --radius 2 --passes 2 --width 24 --domains initial busy removal
python experiments/restart.py --home "$home" --count 2 initial busy removal quiet late fallback recovery
# Optional CP-SAT comparison with ortools==9.15.6755 installed.
python experiments/solver_comparison.py --home "$home" --repeats 2
python experiments/solver_comparison.py --home "$home" --full-lp --repeats 2
```

Record new timing and status separately. Local solver limits, shared host load and library versions can change completion rates. The final method uses neither OR-Tools nor a live factory integration. Just one SciPy worker is needed for the restricted search. Both the overnight branch and ordinary planning use the same 900-second limit starting at the earlier of the first pull and cutoff. The 20-second allowance is per integer solve, and the overall search must leave 120 seconds for verification and 45 for publication. An ordinary recovery during the cycle is charged to that same clock.
