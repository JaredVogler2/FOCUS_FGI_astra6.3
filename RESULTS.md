# Reference measurements

See [the fleet scheduling decision](FLEET_DECISION.md) for the current comparison of fleet economics, costs, coverage, complete board times, forecast times, churn and staffing. The historical results below retain their own workloads, clocks and crew assumptions. They are separate from the newer economic benchmark.

## Historical 15-minute readiness check

**75 of 75 ordinary cycles delivered a complete verified board within 15 minutes on local synthetic data.** Each cycle included the input pull, scheduling, independent verification, full readback and browser checks of all 365 assignments on desktop and phone. The slowest cycle took **33.10 seconds**. Ten cycles included a failed cache check and full rebuild under the original clock.

|All five runs, ordinary paths|Median seconds|Slowest seconds|
|---|---:|---:|
|Input pull and normalization|1.6322|6.2343|
|Solve, independent checks and verified lead file ready|13.6688|29.9308|
|Desktop display checked|14.7666|31.6325|
|Phone checked after desktop|**15.7974**|**33.0954**|
|Verified forecast ready|16.6047|38.0350|

The times are cumulative from the earlier of the simulated cutoff and first pull. Different rows can have different slowest cycles. Three order-rotated tests supply 45 observations. Two full application batches supply another 30. These are repeated synthetic inputs. Scheduling decisions, source and result hashes and displayed cells matched for every corresponding case. Only the balanced subset below is used for comparisons by refresh order. Across all five runs, the 15 initial builds and 15 exceptional recoveries were measured separately. The slowest boards in those groups took 18.6406 s and 20.3516 s respectively.

Recheck [the overall result](evidence/all-displays.json), both delivery receipts and the three rotated runs on a fresh checkout with Python 3.12. This checks the reported evidence. Measuring latency on another machine requires [a new run](README.md#reproduce-the-scale-runs).

```sh
python audit_series.py --published | cmp - evidence/all-displays.json
```

### Three rotated trials

**45 of 45 ordinary cycles passed on local synthetic inputs.** Three independent trials used the same 30 aircraft, 50,000 initial jobs, 71,265 posted clock transactions, protected assignments and three-shift calendar. Each refresh method ran in each position exactly once per scenario. All 63 paths agreed on the corresponding source and result evidence across trials. Every cut rendered all 365 lead assignments in both browser contexts.

|From cutoff or first pull, whichever comes first|Median seconds|Slowest seconds|
|---|---:|---:|
|Input read, normalization and cache validation|1.548|5.277|
|Verified file after planning, independent verification and readback|13.296|29.931|
|Desktop HTML, paint and complete cell check|14.061|31.633|
|Phone HTML, paint and complete cell check following desktop|**15.242**|**32.960**|
|Separately verified forecast publication|16.161|35.457|

Times are cumulative, so do not add the rows. Both the slowest board and forecast occurred during an ordinary incremental refresh that detected invalid cache evidence. The failed attempt and complete rebuild used the original clock. Six ordinary cycles required this fallback. The other 18 runs were initial builds and exceptional cold recoveries, measured separately.

|Path or class|Samples|Median board|Maximum board|Median forecast|Maximum forecast|
|---|---:|---:|---:|---:|---:|
|Full, ordinary|15|15.242|20.844|16.293|23.276|
|Incremental, ordinary|15|15.354|32.960|16.161|35.457|
|Verified reuse, ordinary|15|14.895|18.242|16.045|19.739|
|Forced fallback, included above|6|16.888|32.960|18.168|35.457|
|Initial build, separate|9|16.532|18.641|17.717|20.156|
|Cold recovery, separate|9|16.286|20.352|17.635|22.376|

The measured inputs are local files. Browser checks use Chromium over loopback with a clean desktop and phone context for each board. No live source, authentication, external network, physical device or release-approval latency is included. Other local testing overlapped parts of the trials. The samples do not establish which path would be faster in production or guarantee live readiness.

Check [all distributions by cut, mode and position](evidence/render-series.json) against the three raw runs using

```sh
python audit_series.py evidence/render-verified.json evidence/render-1.json evidence/render-2.json | cmp - evidence/render-series.json
```

## From generation to the application

**Two fresh batches finished in 7 min 57 s and 8 min 49 s including shutdown.** Each was an extra test of delivery through the actual application. The clock began before generating the synthetic inputs and ran across all 21 paths, including initial builds and cold recoveries, before the application opened. Each ordinary path still had its own 900-second limit. The second run additionally matched 210 displayed stage values against the measured records. Other local checks overlapped parts of both runs.

|Milestone from the same start|First batch (s)|Updated dashboard (s)|
|---|---:|---:|
|All 21 solves, both browser layouts for each path, forecast publication and file audit|360.3714|404.1234|
|Desktop role checks, including all 52 dispatch SOIs and CSV|366.7359|411.2847|
|Desktop opened all seven complete lead boards|419.7669|468.8349|
|Phone role checks and CSV|422.4804|472.0823|
|Phone opened all seven complete lead boards|476.1829|529.0007|
|Final checks on both clients|476.2084|529.0513|
|Local service shut down|476.5547|529.3499|

An empty database and a fresh browser start after the benchmark. Both clients use the application itself to navigate from the overview to dispatch, tracker, supply, prioritized interventions, performance and scale replay. The 52 named role assignments are a separate scenario from the 365 assignments in each scale board. The two clients checked **5,110 scale rows and 45,990 cells** through the workspace in each batch. Every lead board matched its browser-verified receipt. The role exports matched an independent reconstruction of all 52 jobs and crews. The worst single ordinary path in the first batch took 17.9627 s through desktop and phone. The slowest forecast was ready at 19.0716 s. In the second batch the full rebuild on the removal cut was slowest for both, at 33.0954 s and 38.0350 s.

Recheck the [raw run](evidence/complete-run.json) and [client receipt](evidence/complete-delivery.json) with `python audit_delivery.py evidence/complete-run.json evidence/complete-delivery.json`. Recheck the [updated dashboard run](evidence/dashboard-run.json) and [receipt](evidence/dashboard-delivery.json) with `python audit_delivery.py evidence/dashboard-run.json evidence/dashboard-delivery.json`. See [the guide](WORKSPACE.md) for the fresh-run command and on-disk file checks. The reports are local observations and the digests are consistency checks. They do not certify production performance.

### How to read the dashboard

The [mobile timing panel](evidence/mobile-ready.png) and desktop view summarize the one selected trial, followed by the current cut. The default three-shift sample is the first of the three order rotations. The count covers five ordinary cuts times three methods. Initial builds and exceptional recovery appear in the cut table with a separate timing label. The file control says **Display unmeasured**.

![Timing panel showing 15 of 15 ordinary paths in the selected trial and separate initial-build times](evidence/ready.png)

## Independent source audit

[Source reconciliation](evidence/source-pulls.json) rebuilds the open census and active holds directly from the raw event files. It verifies content addresses and compares visible events, aircraft eligibility, baseline and rework counts, changed inputs, reuse, final successful pull size and fallback status against each of the three paths.

|Cut|Changed aircraft files|Eligible for reuse if warm|Fetched by the successful reuse path|Actually reused|
|---|---:|---:|---:|---:|
|Initial|30|0|30|0|
|Quiet|2|28|2|28|
|Busy|29|0|29|0|
|Late correction|3|27|3|27|
|Removal|3|27|3|27|
|Forced rebuild|2|0|30|0|
|Cold recovery|1|29|30|0|

Crossing a physical site day requires reevaluating eligibility, including the single unchanged aircraft on the busy cut. Late corrections invalidate changed files regardless of the event date. Recovery discards the cache. File counts refer to the successful pull. The timed fallback includes all work in the failed attempt. The labor file is checked separately and the scheduler still rebuilds the shared resource problem on every path.

Reproduce the source audit with `python audit_pulls.py results/render-verified | cmp - evidence/source-pulls.json`. The unit test generates fresh shards and compares the same receipts with `python -m unittest test_pulls -q`.

## Three-shift exercise

All measurements use synthetic local sources with Python 3.12.14. [Browser receipts](evidence/render-verified.json) contain four-decimal timings, counts, source hashes, output hashes and fallback records. [Progress](PROGRESS.md) pins each tested commit. Use `python audit_report.py evidence/render-verified.json` to check the receipts. Regenerate the run and add `--files` to verify the actual files, including the complete cell digest.

All 30 aircraft were eligible at each cut. The opening snapshot had 30,000 baseline and 20,000 rework SOIs. All 50,000 jobs had verified placements and all 30 aircraft had modeled releases. The chosen order cost **4,828,185** synthetic units, versus **6,130,275** for job count first. The difference was **1,302,090 units (21.2%)** under the illustrative rules. This compares two feasible schedules. The search does not certify optimality.

The opening forecast spanned 44 consecutive 24-hour periods measured from the cutoff and peaked at **1,157** jobs per credited day. The 600–1,200 range is a calibration check only. Three disjoint rosters each contain 146 mechanics and 12 inspectors. The first test opening is Jan 1, 2031 at 14:00 UTC. The next is 22:00 that evening, credited as third shift for Jan 2. Physical times determine visibility and 744 eligibility throughout.

|Cut|Local opening|Credit / shift|Open|Placed|On hold|Finishes|Fleet penalty|Known subtotal|
|---|---|---|---:|---:|---:|---:|---:|---:|
|Initial|Jan 1 14:00|Jan 1 / 2|50,000|50,000|0|30/30|4,828,185|4,828,185|
|Quiet|Jan 1 22:00|Jan 2 / 3|49,992|48,326|1,666|29/30|Unknown|4,661,505|
|Busy|Jan 2 06:00|Jan 2 / 1|49,520|47,854|1,666|29/30|Unknown|4,693,680|
|Late|Jan 2 14:00|Jan 2 / 2|49,512|46,195|3,317|28/30|Unknown|4,615,110|
|Removal|Jan 2 22:00|Jan 3 / 3|49,504|49,504|0|30/30|5,133,330|5,133,330|
|Fallback|Jan 3 06:00|Jan 3 / 1|49,496|47,845|1,651|29/30|Unknown|4,847,235|
|Recovery|Jan 3 14:00|Jan 3 / 2|49,488|47,837|1,651|29/30|Unknown|4,922,805|

A verified partial placement can be feasible for dispatch and still leave the fleet completion cost unknown. Quiet adds a hold, busy carries it forward with a batch of completions, late adds a backdated stop and corrects a goal, and removal withdraws both holds. Fallback adds a material review. The removal schedule cost 5,133,330 versus 6,425,430 units for job count first.

### Staffing and stability

[Comparison against the same schedule without the touch preference](evidence/rotation-comparison.json) checked every assignment, release and cost. On 71,265 synthetic clock transactions the preference changed 76 lead crews in each of the first two cuts and 81 in each later cut. Initially, 74 changes were critical and two were development assignments. No task, start, forecast crew, blocked set, protected booking, release or penalty changed. All three refresh paths produced identical choices.

There were 365 assignments on every lead board. Comparing the previous forecast for that same absolute window to the new board, all eight exact protected assignments survived unchanged. For the busy shift nine assignments stayed identical, 16 changed start or crew, 340 were removed and 340 added. For each of the other five transitions eight remained identical, none changed and 357 were replaced. This high tentative churn matters. The sparse source exercise confirms few prior assignments and the solver only pins explicit commitments.

[Six adjacent closeouts](evidence/rotation-closures.json) separately reconcile the previous **frozen** 365 assignments and 33,210 person-minutes against the next source cutoff. Credit follows the original shift. Sparse exercise completions are unsuitable for personnel assessment. The role exercise in [WORKSPACE.md](WORKSPACE.md) illustrates intrashift intervention and the performance calculation.

### First browser trial in detail

For each path the elapsed seconds below are **file / desktop / phone / forecast**, all cumulative from the earlier of first pull and cutoff. A fresh browser context received the complete board on local HTTP, waited for fonts and paint and checked every cell, clipping, width and reachability of the final SOI and crew. Desktop was checked first at 1440 × 920, then phone at 390 × 844. The board timer stopped only after both. Forecast publication and readback followed. The source fixture, browser engine and empty delivery service were prepared before timing.

|Cycle|Full rebuild|Incremental|Verified reuse|Aircraft reused|
|---|---:|---:|---:|---:|
|Quiet|15.291 / 15.992 / 17.049 / 18.815|16.528 / 18.332 / 19.730 / 21.529|15.882 / 16.989 / 18.239 / 19.223|28|
|Busy|17.091 / 18.994 / 20.131 / 21.646|18.226 / 19.430 / 20.492 / 21.944|16.261 / 17.259 / 18.021 / 19.349|0|
|Late|13.669 / 14.389 / 15.317 / 16.283|11.970 / 12.808 / 13.559 / 14.643|12.431 / 13.365 / 14.352 / 15.290|27|
|Removal|13.296 / 13.967 / 14.985 / 16.293|12.345 / 13.371 / 14.078 / 15.027|11.300 / 12.335 / 13.357 / 14.713|27|
|Fallback|12.599 / 13.436 / 14.330 / 15.504|13.663 / 14.639 / 15.534 / 16.596|12.982 / 13.650 / 14.625 / 15.925|0|

All **15 ordinary cycles** passed the local 900-second gate. The slowest board took **20.4922 s** and forecast **21.9438 s**. During fallback both incremental paths detected an invalid cache, pulled all 30 aircraft and verified the full rebuild on the original timer.

|Separate cycles|Full rebuild|Incremental|Verified reuse|
|---|---:|---:|---:|
|Initial build|16.512 / 17.933 / 18.641 / 20.156|15.071 / 16.327 / 17.360 / 18.822|15.735 / 17.475 / 18.450 / 19.580|
|Cold recovery|14.201 / 15.182 / 16.277 / 17.635|13.306 / 14.305 / 14.933 / 15.586|13.134 / 14.076 / 15.029 / 15.840|

Each cell in the two tables above is one observation from the first trial. File-only runs with [no preference](evidence/rotation-control.json) and [with preference](evidence/rotation-crew.json) recorded worst ordinary file / forecast times of 15.3267 / 16.7651 and 22.6768 / 26.6640 s, respectively. Other local tests overlapped portions of those trials. Times from different trials cannot isolate the cost of one feature. There is no evidence here of a consistent speed advantage across scenarios. Production transport, source consistency, device performance and release approval remain unmeasured.

## Original 12-hour control

The earlier exercise below uses a different calendar and roster. It remains available for regression tests. A [staffed run](evidence/crew-reference.json) with 23,755 postings also preserved the [control schedule](evidence/crew-comparison.json) and [closeout evidence](evidence/crew-closures.json). Its worst file / forecast times were 14.2893 / 15.4212 seconds.

One matched run per mode and scenario on the local cloud workspace with Python 3.12.14. [Raw receipts](evidence/reference.json) contain full precision to four decimal places, hashes, counts, fallback flags and churn. See [PROGRESS](PROGRESS.md) for the exact tested revision. Recheck the published evidence with `python audit_report.py evidence/reference.json`.

### Fleet outcome

All 30 aircraft are eligible on every cut. The initial case contains 30,000 baseline and 20,000 rework operations. All 50,000 received verified placements. The forecast spans 57 days with a peak of 915 placements per day. This reflects the configured synthetic roster, slot windows and demand. The calibration range of 600–1,200 jobs per day is never a scheduling limit.

The two verified initial orders cost 7,721,130 units for job count and **6,040,740** for the selected order, a reduction of 1,680,390 units (21.8%). At removal the corresponding totals were 8,164,065 and 6,500,160. This comparison covers these candidates only.

|Cut|Open|Placed|Blocked by hold|Finishes known|Fleet penalty|Known subtotal|Lead jobs|
|---|---:|---:|---:|---:|---:|---:|---:|
|initial|50,000|50,000|0|30/30|6,040,740|6,040,740|425|
|quiet|49,992|48,326|1,666|29/30|unknown|5,847,510|425|
|busy|49,520|47,854|1,666|29/30|unknown|5,910,360|425|
|late|49,512|46,195|3,317|28/30|unknown|5,817,390|425|
|removal|49,504|49,504|0|30/30|6,500,160|6,500,160|425|
|fallback|49,496|47,845|1,651|29/30|unknown|6,149,835|425|
|recovery|49,488|47,837|1,651|29/30|unknown|6,267,315|425|

A verified partial forecast remains incomplete. A late stop and a backdated goal correction are introduced together. Removing the two stops restores full coverage. The fallback scene adds another stop. Unknown totals cannot be compared by substituting the subtotal.

### Shift changes

Eight exact, protected bookings were kept in every lead shift. Zero protected bookings moved, changed crew or disappeared. The table compares the previous forecast for the same absolute shift with the new lead board. Changed means the same operation with different start or people. Removed and added count membership changes. Most tentative work changes because few prior completions are observed and the scheduler only protects explicit locks. No forecast is promoted to observed history.

|Cut|Identical|Changed|Removed|Added|
|---|---:|---:|---:|---:|
|quiet|8|0|415|417|
|busy|8|16|399|401|
|late|8|0|415|417|
|removal|8|0|415|417|
|fallback|8|0|415|417|
|recovery|8|0|415|417|

### Readiness in elapsed seconds

Each cell gives **verified board / verified forecast** from the same origin. Initial and cold recovery are reported separately from the five ordinary cuts. Delta and reuse both encounter deliberate cache corruption during fallback. Their times include the failed attempt and verified full rebuild. The full path is the control. All three paths agree on inputs, candidate economics and complete output hashes per cut.

|Cut|Full|Delta|Verified reuse|Reused aircraft|
|---|---:|---:|---:|---:|
|initial|8.562 / 9.430|8.219 / 9.228|10.578 / 11.818|0|
|quiet|6.899 / 7.735|10.857 / 11.854|7.767 / 8.585|28|
|busy|6.609 / 7.194|5.181 / 5.773|8.280 / 9.190|0|
|late|5.188 / 5.740|6.467 / 7.361|5.630 / 6.481|27|
|removal|7.293 / 8.028|8.972 / 9.848|7.978 / 8.782|0|
|fallback|8.054 / 8.921|8.529 / 9.478|7.247 / 8.186|0|
|recovery|7.158 / 7.767|6.104 / 6.967|8.354 / 9.428|0|

All 15 ordinary measurements passed the local 900-second test. The slowest board took 10.8570 seconds and the slowest forecast took 11.8535 seconds. A single trial per cell cannot establish a speed advantage or a service-level guarantee. Reuse avoids some history replay. All paths still rebuild the resource model, optimize and independently verify the plan. Source generation, remote transport, browser paint and live acceptance are outside this offline benchmark.

## Customer inspection delivery

[Each measured path](evidence/inspection-scale.json) and [both application receipts](evidence/inspection-delivery.json) were checked against original full-board cells, real work, unscored appointments, exported dispatch and protected assignments. The matched exercise started with 50,000 SOIs plus 8,100 conditional estimates on 270 baseline inspections. Issuing 312 real tags consumed 312 estimates. Explicit write-up completion released 468 unused estimates. Resolving a tag alone released none.

|Cut|Real open|Reserve|Priced / eligible|Fleet penalty|Priced subtotal|Max board s|Max forecast s|
|---|---:|---:|---:|---:|---:|---:|---:|
|Initial|50,000|8,100|30/30|5,661,645|5,661,645|31.63|33.51|
|Quiet|49,992|8,100|29/30|Unknown|5,456,160|26.53|27.56|
|Heavy|49,832|7,788|29/30|Unknown|5,490,690|28.43|30.20|
|Late|49,694|7,788|28/30|Unknown|5,367,300|24.55|25.51|
|Release|49,686|7,320|30/30|5,913,465|5,913,465|27.54|28.35|
|Ordinary fallback|49,496|7,320|29/30|Unknown|5,554,785|24.73|26.10|
|Cold recovery|49,488|7,320|29/30|Unknown|5,633,505|26.17|27.78|

The slowest of 15 ordinary paths reached both displays in 28.4321 seconds and the slowest forecast took 30.2021 seconds. The entire additional application exercise took 759.0972 seconds including the 21 serial paths, two sets of exports and 14 dashboard loads. This last number measures a batch of experiments. Each lead board contained 365 SOIs and 30 appointments. Eight protected assignments held on every cut. Of the prior look-ahead SOIs, only 8–10 stayed identical per adjacent shift. Review this high forecast churn before using such a policy for staffing. All elapsed times are local synthetic measurements. No live integration or operating guarantee is implied.
