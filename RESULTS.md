# Reference measurements

One matched run per mode and scenario on the local cloud workspace with Python 3.12.14. [Raw receipts](evidence/reference.json) contain full precision to four decimal places, hashes, counts, fallback flags and churn. See [PROGRESS](PROGRESS.md) for the exact tested revision. Recheck the published evidence with `python audit_report.py evidence/reference.json`.

## Fleet outcome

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

## Shift changes

Eight exact, protected bookings were kept in every lead shift. Zero protected bookings moved, changed crew or disappeared. The table compares the previous forecast for the same absolute shift with the new lead board. Changed means the same operation with different start or people. Removed and added count membership changes. Most tentative work changes because few prior completions are observed and the scheduler only protects explicit locks. No forecast is promoted to observed history.

|Cut|Identical|Changed|Removed|Added|
|---|---:|---:|---:|---:|
|quiet|8|0|415|417|
|busy|8|16|399|401|
|late|8|0|415|417|
|removal|8|0|415|417|
|fallback|8|0|415|417|
|recovery|8|0|415|417|

## Readiness in elapsed seconds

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
