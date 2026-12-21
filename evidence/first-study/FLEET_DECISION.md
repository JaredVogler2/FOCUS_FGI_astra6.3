> Historical three-method study at [4a54e92](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/README.md). Use that revision for all commands. The [current decision](../../FLEET_DECISION.md) is separate.

# Fleet scheduling decision

Synthetic results only. Each row is a separate cutoff. Forecasts overlap, so averaging paired totals describes plan quality and does not estimate cumulative savings.

Selected **search** as the **best verified plan found**.

|Method|Mean fully priced cost|Full wins / ties / losses|Partial wins / ties / losses|Worst full regression|Ordinary median / max board s|Max forecast s|Max fallback board s|
|---|---:|---:|---:|---:|---:|---:|---:|
|baseline|10,117,321.73|0 / 15 / 0|0 / 6 / 0|0|34.43 / 40.15|41.20|38.96|
|delay|7,531,777.07|15 / 0 / 0|6 / 0 / 0|0|36.74 / 41.50|42.76|41.50|
|search|7,112,707.47|15 / 0 / 0|6 / 0 / 0|0|48.31 / 55.61|56.98|52.63|

The regression columns use the frozen scheduler as the common reference. A negative paired change costs fewer modeled units. Only like-for-like coverage can be paired.

|Method|Initial max board s|Exceptional max board s|Critical targets met|Development targets met|Projected jobs retained / changed / removed / added|
|---|---:|---:|---:|---:|---:|
|baseline|31.06|36.58|6,353/7,161|200/297|147 / 114 / 6,680 / 6,771|
|delay|34.79|40.08|5,750/7,085|190/298|145 / 126 / 6,077 / 6,746|
|search|41.41|49.06|5,992/7,118|190/295|144 / 129 / 6,171 / 6,753|

## Development

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|8,470,709|6,235,792|5,628,968|5,249,794|36.64 / 37.46|
|quiet|28/28|0|8,645,120|6,370,881|5,755,693|5,391,283|42.28 / 42.97|
|busy|28/30|1,674|Partial 8,381,460|Partial 6,086,881|Partial 5,855,178|Partial 5,487,696|44.13 / 45.22|
|late|24/28|2,927|Partial 6,383,343|Partial 4,901,020|Partial 4,426,542|Partial 4,177,234|40.40 / 41.04|
|removal|30/30|0|10,423,556|7,583,875|7,257,418|6,742,744|48.44 / 49.44|
|fallback|30/30|0|10,596,506|7,725,789|7,426,474|6,913,710|50.21 / 51.07|
|recovery|29/29|0|10,716,791|7,854,459|7,533,235|7,015,231|47.73 / 48.66|

## Heldout

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|9,597,204|7,308,059|6,978,027|5,979,054|41.41 / 42.36|
|quiet|28/28|0|9,752,799|7,439,635|7,140,429|6,148,994|43.74 / 44.94|
|busy|28/30|1,673|Partial 10,426,559|Partial 7,919,845|Partial 7,599,075|Partial 6,490,932|48.31 / 48.96|
|late|24/28|2,926|Partial 7,909,444|Partial 5,877,237|Partial 5,590,581|Partial 4,831,562|43.89 / 45.05|
|removal|30/30|0|11,723,133|9,169,019|8,852,434|7,718,300|49.29 / 50.38|
|fallback|30/30|0|11,901,243|9,376,110|9,042,984|7,899,978|49.77 / 50.75|
|recovery|29/29|0|12,009,920|9,508,214|9,153,874|8,026,092|49.06 / 50.11|

## Stress

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|8,509,189|6,025,925|5,610,780|4,949,581|40.53 / 41.78|
|quiet|28/28|0|8,657,989|6,216,195|5,541,301|5,105,054|43.56 / 44.44|
|busy|28/30|1,674|Partial 9,067,609|Partial 6,362,292|Partial 5,584,975|Partial 5,114,881|55.61 / 56.98|
|late|24/28|2,927|Partial 7,476,625|Partial 4,760,544|Partial 4,485,624|Partial 3,873,825|54.37 / 55.86|
|removal|30/30|0|10,111,724|7,198,951|6,769,693|6,241,439|48.28 / 49.31|
|fallback|30/30|0|10,255,154|7,395,198|6,929,557|6,402,348|52.63 / 53.64|
|recovery|29/29|0|10,388,789|7,568,554|7,069,745|6,560,550|47.13 / 48.37|

## Promotion decision

A challenger needs a full-cost win on development and on unseen work, no full or comparable partial regression, identical coverage, no timeout, independently verified constraints and a complete ordinary display in 900 seconds. The two unseen workloads each have five fully priced and two partial cutoffs.

|Challenger vs incumbent|Mean full change|Unseen full wins / cases|Unseen partial wins / cases|Worst regression full / partial|Verified / attempted|Timeouts|Decision|
|---|---:|---:|---:|---:|---:|---:|---|
|delay vs baseline|-2,585,544.67|10 / 10|4 / 4|0 / 0|21 / 21|0|Advance|
|search vs delay|-419,069.60|10 / 10|4 / 4|0 / 0|21 / 21|0|Advance|

## What changed the plan

These are successive proposals inside the selected method. A cheaper proposal can be replaced again in the same cycle. The mean decrease counts only accepted moves with a full price. A tie keeps the incumbent. The initial control establishes the incumbent and makes no move.

|Step|Runs|Accepted|Ties|Higher cost|Final choice|Full improvements|Mean decrease on full improvements|Median seconds|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|baseline|21|0|0|0|0|0|—|9.859|
|delay|21|21|0|0|0|15|2,585,544.67|3.148|
|rank-dp|21|18|1|2|0|13|166,593.69|3.079|
|scarce|21|21|0|0|12|15|268,210.40|3.367|
|scarce-roster|21|9|1|11|9|7|13,881.43|3.143|
|assignment|21|0|21|0|0|0|—|0.031|

The rank step solves small ordering problems on estimated service times. Both scarce variants use those ranks and plan backward for constrained resources. The first preserves multi-qualified workers for restricted jobs. The second tries the ordinary roster order. The assignment step exactly rematches compatible reservation bundles. Its small-case benefits did not translate into an improvement on the published large runs.

## Selection and limits

The selected policy changed mean modeled cost by -29.70% versus baseline on 15 fully priced cuts. The original resource relaxation put the maximum full gap at about 16.71%. See the [separate integer certificates](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/FLEET_QUALITY.md) for tighter limits on the published results. Optimality at scale remains unproved.

Across the 21 cuts there were 609 eligible aircraft observations, 594 known finishes and 591 prices. The other 6 cuts have no fleet total. A hold and an open part impact withhold two finishes on busy cuts. A later stop removes a third finish on correction cuts and a separate price clock is unconfirmed.

Of 8,210 frozen SOI assignments, 168 were protected. There were 145 additional unscored inspection duties. Across plans, scheduled real SOIs per active credited day averaged between 1,103.5 and 1,138.0, counting partial days. Peak daily placements ranged from 1,179 to 1,214 SOIs. The 600–1,200 reference band does not restrict the solver.

## Paired economic changes

The counts and amounts below include only the same priced aircraft on each side. Increases and decreases sum to the net priced change. An unknown fleet change stays unknown.

|Suite|Cut|Lower / higher / same|Decreases|Increases|Net priced change|Fleet change|Unknown finish|Unknown clock|
|---|---|---:|---:|---:|---:|---:|---|---|
|development|initial|18 / 9 / 1|-3,538,910|+697,169|-2,841,741|-2,841,741|—|—|
|development|quiet|19 / 8 / 1|-3,637,341|+747,914|-2,889,427|-2,889,427|—|—|
|development|busy|14 / 14 / 0|-3,471,172|+944,890|-2,526,282|Unknown|A13, A29|—|
|development|late|13 / 10 / 1|-2,494,341|+537,540|-1,956,801|Unknown|A01, A13, A29|A26|
|development|removal|14 / 15 / 1|-4,745,779|+1,579,641|-3,166,138|-3,166,138|—|—|
|development|fallback|14 / 15 / 1|-4,807,423|+1,637,391|-3,170,032|-3,170,032|—|—|
|development|recovery|14 / 15 / 0|-4,846,338|+1,662,782|-3,183,556|-3,183,556|—|—|
|heldout|initial|17 / 10 / 1|-4,002,065|+1,382,888|-2,619,177|-2,619,177|—|—|
|heldout|quiet|17 / 10 / 1|-4,032,869|+1,420,499|-2,612,370|-2,612,370|—|—|
|heldout|busy|18 / 9 / 1|-4,306,312|+1,478,828|-2,827,484|Unknown|A13, A29|—|
|heldout|late|15 / 8 / 1|-3,481,890|+1,163,027|-2,318,863|Unknown|A01, A13, A29|A26|
|heldout|removal|17 / 12 / 1|-4,303,546|+1,432,847|-2,870,699|-2,870,699|—|—|
|heldout|fallback|18 / 11 / 1|-4,163,336|+1,305,077|-2,858,259|-2,858,259|—|—|
|heldout|recovery|17 / 12 / 0|-4,319,535|+1,463,489|-2,856,046|-2,856,046|—|—|
|stress|initial|13 / 15 / 0|-4,400,363|+1,501,954|-2,898,409|-2,898,409|—|—|
|stress|quiet|13 / 14 / 1|-4,340,773|+1,224,085|-3,116,688|-3,116,688|—|—|
|stress|busy|15 / 13 / 0|-4,780,468|+1,297,834|-3,482,634|Unknown|A13, A29|—|
|stress|late|13 / 11 / 0|-4,091,681|+1,100,680|-2,991,001|Unknown|A01, A13, A29|A26|
|stress|removal|14 / 16 / 0|-4,886,120|+1,544,089|-3,342,031|-3,342,031|—|—|
|stress|fallback|14 / 16 / 0|-4,914,791|+1,589,194|-3,325,597|-3,325,597|—|—|
|stress|recovery|14 / 15 / 0|-4,910,243|+1,591,199|-3,319,044|-3,319,044|—|—|

## Dispatch stability and previous shift

Each four-number cell counts SOIs **retained / changed / removed / added**. Changed means a different time or crew on the same SOI. Compare the selected plan with the control at the same cutoff, then with the prior forecast for the same window. Most projected SOIs changed between windows. Only the protected subset was guaranteed to carry forward. The final column credits the previous frozen list using exogenous completions at the new cutoff. These observations are fixed for every method and cannot measure how people would have executed alternative assignments.

|Suite|Cut|Frozen / protected|vs control at same cutoff|vs earlier projection|Next window projection|Confirmed / previous frozen|
|---|---|---:|---:|---:|---:|---:|
|development|initial|379 / 8|11 / 21 / 347 / 347|—|376|—|
|development|quiet|379 / 8|14 / 18 / 347 / 347|8 / 0 / 368 / 371|376|8 / 379|
|development|busy|379 / 8|11 / 18 / 351 / 350|8 / 25 / 343 / 346|376|24 / 379|
|development|late|379 / 8|38 / 319 / 22 / 22|8 / 3 / 365 / 368|373|8 / 379|
|development|removal|379 / 8|11 / 19 / 349 / 349|8 / 1 / 364 / 370|377|8 / 379|
|development|fallback|379 / 8|10 / 19 / 350 / 350|8 / 1 / 368 / 370|377|8 / 379|
|development|recovery|380 / 8|9 / 8 / 363 / 363|8 / 13 / 356 / 359|377|20 / 379|
|heldout|initial|401 / 8|14 / 20 / 370 / 367|—|132|—|
|heldout|quiet|401 / 8|12 / 22 / 370 / 367|8 / 1 / 123 / 392|132|8 / 401|
|heldout|busy|390 / 8|11 / 20 / 358 / 359|8 / 0 / 124 / 382|383|19 / 401|
|heldout|late|386 / 8|10 / 22 / 357 / 354|8 / 3 / 372 / 375|383|8 / 390|
|heldout|removal|409 / 8|11 / 26 / 371 / 372|8 / 1 / 374 / 400|408|8 / 386|
|heldout|fallback|388 / 8|16 / 16 / 357 / 356|8 / 5 / 395 / 375|387|8 / 409|
|heldout|recovery|411 / 8|8 / 18 / 383 / 385|8 / 0 / 379 / 403|406|20 / 388|
|stress|initial|404 / 8|9 / 8 / 383 / 387|—|402|—|
|stress|quiet|400 / 8|14 / 18 / 369 / 368|8 / 8 / 386 / 384|405|8 / 404|
|stress|busy|388 / 8|10 / 7 / 371 / 371|8 / 41 / 356 / 339|384|19 / 400|
|stress|late|388 / 8|9 / 9 / 370 / 370|8 / 10 / 366 / 370|382|8 / 388|
|stress|removal|401 / 8|9 / 9 / 383 / 383|8 / 7 / 367 / 386|406|8 / 388|
|stress|fallback|388 / 8|9 / 8 / 371 / 371|8 / 3 / 395 / 377|385|8 / 401|
|stress|recovery|401 / 8|8 / 10 / 384 / 383|8 / 7 / 370 / 386|406|8 / 388|

## Refresh and verified delivery

The held-out refresh replay matched the same selected method run on all seven source snapshots. Frozen plan, display, assignments, separate forecast, source identity, coverage, prices, crew outcomes and adjacent performance all matched. Times are elapsed seconds. In the failure scene the full mode performed its regular full pull. The incremental modes paid for the failed lookup, full rebuild and additional reconstruction.

|Input mode|Median pull|Ordinary board median / max|Max forecast|Failure scene board|Initial board|Recovery board|
|---|---:|---:|---:|---:|---:|---:|
|full|2.08|50.28 / 54.47|55.27|50.28|32.65|50.02|
|delta|2.42|52.82 / 57.87|59.36|53.28|45.17|49.72|
|reuse|2.57|53.90 / 56.05|56.99|56.05|48.07|52.20|

Use **full** for this local workload. It had the lowest median time to a complete ordinary board among paths that reproduced all dispatch and forecast artifacts. The comparison above covers the selected method on held-out A only. All three economic methods in the earlier comparison used the same verified reuse pipeline.

In total, 60 ordinary paths out of 84 measured paths included 11 forced in-cycle recoveries. The slowest ordinary board took 57.87 s and the slowest ordinary forecast took 59.36 s. The remaining paths were cold starts and separate recovery cycles. Local timing gives no guarantee for live service or physical-device latency.

Full reads every aircraft. Delta retrieves changed inputs and recomputes the derived data. Reuse checks cached derived data before using it. The same dispatch was required from all three. There are only five ordinary observations per path. Differences in elapsed time are descriptive.

## Ordinary cycle timing

Stage durations in seconds include the failed read and verified rebuild whenever the fallback was triggered. The final two columns follow a single slowest ordinary selected board in the three method experiments. Durations from different rows of the median or maximum column are not additive.

|Stage|Median|Maximum|Slowest board cycle duration|Cumulative from first pull or cutoff|
|---|---:|---:|---:|---:|
|Pull, validate and reconstruct inputs|2.08|5.94|2.24|2.24|
|Schedule and independently verify candidates|23.74|25.41|24.73|26.98|
|Assign qualified crews and verify preferences|3.13|3.73|3.53|30.51|
|Recheck full schedules at alternative starts|12.13|16.30|16.30|46.80|
|Prepare and verify the frozen board|3.94|5.38|5.38|52.18|
|Read all desktop cells|1.14|1.69|1.69|53.88|
|Read all phone cells and publish|1.18|1.81|1.73|55.61|
|Publish and recheck the separate forecast|1.01|1.50|1.37|56.98|

The slowest board cycle was busy with plan ID `6141fcf23c9bc31698662bdef267c575d03952c0872b80cabddc72447249c064`. The median first verified economic incumbent took 6.91 s. A solver incumbent still needs crew verification, staging and delivery before a lead can use it.

## Assignment diagnostics

The selected method verified 295 delayed-booking witnesses. The fixed opportunity threshold was 150 minutes. All counts are seats, except for the witness count, which counts distinct bookings within each plan. An unmet target is an eligible case in which the best approved level could not be assigned. A skipped seat does not enter the denominator.

|Preference|Targets|Met before|Met after|Assignments changed|
|---|---:|---:|---:|---:|
|critical|7,118|1,424|5,992|5,513|
|development|295|90|190|161|

|Outcome|Reason|Seats|
|---|---|---:|
|unmet|competing assignments or activation limit|1,224|
|unmet|preferred crew unavailable, fixed or duty limited|7|
|skipped|missing approved assessment|476|
|skipped|no distinct assessed alternative|7|
|skipped|outside configured roles|390|
|skipped|protected|168|
|skipped|required lead or mentor|58|

See [method, bounds, definitions and reproduction](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/FLEET_SEARCH.md) and [failure log](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/PROGRESS.md). All measurements are local and synthetic.
