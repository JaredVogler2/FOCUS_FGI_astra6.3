# Fleet scheduling decision

Synthetic results only. Each row is a separate cutoff. Forecasts overlap, so averaging paired totals describes plan quality and does not estimate cumulative savings.

Selected **capacity** as the **best verified plan found**.

Baseline freezes the incoming scheduler. Delay uses time-dependent cost and critical paths. Search adds a bounded set of alternative orders, resource priorities and a certified reservation exchange. Capacity starts from that verified result and searches the order of the whole fleet on a shared-trade model. Each proposed order must be scheduled under the original hard rules before comparison.

Only challenge A and B were unseen for this four-method decision. The studies named heldout and stress were unseen for the [first comparison](evidence/first-study/FLEET_DECISION.md). Their repeats here are replications.

|Method|Mean fully priced cost|Full wins / ties / losses|Partial wins / ties / losses|Worst full regression|Ordinary median / max board s|Max forecast s|Max fallback board s|
|---|---:|---:|---:|---:|---:|---:|---:|
|baseline|10,527,598.16|0 / 25 / 0|0 / 10 / 0|0|37.16 / 44.73|46.17|44.73|
|delay|8,310,655.32|25 / 0 / 0|10 / 0 / 0|0|41.58 / 50.60|51.90|50.60|
|search|7,745,773.12|25 / 0 / 0|10 / 0 / 0|0|51.12 / 68.69|69.97|68.69|
|capacity|7,550,845.44|25 / 0 / 0|10 / 0 / 0|0|69.13 / 102.07|103.55|102.07|

The regression columns use the frozen scheduler as the common reference. A negative paired change costs fewer modeled units. Only like-for-like coverage can be paired.

|Method|Initial max board s|Exceptional max board s|Critical targets met|Development targets met|Projected jobs retained / changed / removed / added|
|---|---:|---:|---:|---:|---:|
|baseline|34.88|44.93|10,739/11,924|320/488|245 / 197 / 11,243 / 11,375|
|delay|41.40|46.17|9,989/11,871|321/495|241 / 230 / 10,577 / 11,323|
|search|57.46|58.06|10,234/11,894|330/495|241 / 194 / 10,749 / 11,341|
|capacity|65.22|70.63|10,294/11,910|321/494|240 / 158 / 10,503 / 11,372|

## Development

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|8,470,709|6,235,792|5,628,968|5,621,108|5,249,794|62.90 / 63.89|
|quiet|28/28|0|8,645,120|6,370,881|5,755,693|5,754,409|5,391,283|62.18 / 63.18|
|busy|28/30|1,674|Partial 8,381,460|Partial 6,086,881|Partial 5,855,178|Partial 5,852,409|Partial 5,487,696|66.19 / 67.19|
|late|24/28|2,927|Partial 6,383,343|Partial 4,901,020|Partial 4,426,542|Partial 4,417,272|Partial 4,177,234|61.27 / 62.05|
|removal|30/30|0|10,423,556|7,583,875|7,257,418|7,250,824|6,742,744|69.13 / 70.09|
|fallback|30/30|0|10,596,506|7,725,789|7,426,474|7,405,744|6,913,710|70.44 / 71.48|
|recovery|29/29|0|10,716,791|7,854,459|7,533,235|7,519,054|7,015,231|60.89 / 61.87|

## Replication A

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|9,597,204|7,308,059|6,978,027|6,563,720|5,979,054|65.22 / 65.90|
|quiet|28/28|0|9,752,799|7,439,635|7,140,429|6,717,800|6,148,994|65.70 / 66.74|
|busy|28/30|1,673|Partial 10,426,559|Partial 7,919,845|Partial 7,599,075|Partial 7,104,947|Partial 6,490,932|61.08 / 62.01|
|late|24/28|2,926|Partial 7,909,444|Partial 5,877,237|Partial 5,590,581|Partial 5,284,438|Partial 4,831,562|79.37 / 80.13|
|removal|30/30|0|11,723,133|9,169,019|8,852,434|8,361,345|7,718,300|80.21 / 81.72|
|fallback|30/30|0|11,901,243|9,376,110|9,042,984|8,556,375|7,899,978|102.07 / 103.55|
|recovery|29/29|0|12,009,920|9,508,214|9,153,874|8,644,875|8,026,092|62.70 / 63.87|

## Replication B

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|8,509,189|6,025,925|5,610,780|5,405,878|4,949,581|62.30 / 63.03|
|quiet|28/28|0|8,657,989|6,216,195|5,541,301|5,541,301|5,105,054|52.97 / 54.18|
|busy|28/30|1,674|Partial 9,067,609|Partial 6,362,292|Partial 5,584,975|Partial 5,579,326|Partial 5,114,881|74.61 / 75.89|
|late|24/28|2,927|Partial 7,476,625|Partial 4,760,544|Partial 4,485,624|Partial 4,221,292|Partial 3,873,825|60.40 / 61.46|
|removal|30/30|0|10,111,724|7,198,951|6,769,693|6,739,159|6,241,439|69.87 / 71.30|
|fallback|30/30|0|10,255,154|7,395,198|6,929,557|6,911,068|6,402,348|74.77 / 75.83|
|recovery|29/29|0|10,388,789|7,568,554|7,069,745|7,066,280|6,560,550|68.92 / 69.76|

## Challenge A

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|9,611,519|8,322,368|7,484,457|7,320,353|6,812,131|58.29 / 59.00|
|quiet|28/28|0|9,772,244|8,278,870|7,520,715|7,445,010|6,955,297|69.43 / 70.24|
|busy|28/30|1,674|Partial 10,431,914|Partial 8,651,627|Partial 7,821,741|Partial 7,784,926|Partial 7,300,158|65.90 / 67.00|
|late|24/28|2,927|Partial 8,530,527|Partial 6,939,581|Partial 6,396,354|Partial 6,288,592|Partial 5,854,933|63.15 / 64.01|
|removal|30/30|0|11,615,382|9,751,756|9,069,384|8,939,549|8,497,295|68.06 / 69.70|
|fallback|30/30|0|11,771,472|9,946,285|9,227,149|9,084,727|8,652,567|82.30 / 83.39|
|recovery|29/29|0|11,850,917|10,212,041|9,428,701|9,151,230|8,733,927|70.63 / 72.02|

## Challenge B

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|10,033,776|8,788,879|7,775,446|7,578,089|6,951,260|64.77 / 65.74|
|quiet|28/28|0|10,198,536|8,979,155|7,829,050|7,736,528|7,110,576|69.89 / 70.99|
|busy|28/30|1,671|Partial 10,462,569|Partial 8,753,754|Partial 8,092,257|Partial 7,835,926|Partial 7,183,626|63.33 / 64.16|
|late|24/28|2,924|Partial 8,124,123|Partial 6,918,742|Partial 6,359,276|Partial 6,117,871|Partial 5,623,358|66.68 / 67.99|
|removal|30/30|0|12,055,479|9,987,956|9,443,181|9,015,251|8,322,988|74.63 / 76.10|
|fallback|30/30|0|12,220,839|10,196,831|9,617,026|9,186,391|8,500,715|75.18 / 76.34|
|recovery|29/29|0|12,299,964|10,325,586|9,558,607|9,255,068|8,586,016|69.77 / 70.97|

## Promotion decision

A challenger needs a full-cost win on development and on unseen work, no full or comparable partial regression, identical coverage, no timeout, independently verified constraints and a complete ordinary display in 900 seconds. The two unseen workloads each have five fully priced and two partial cutoffs.

|Challenger vs incumbent|Mean full change|Unseen full wins / cases|Unseen partial wins / cases|Worst regression full / partial|Verified / attempted|Timeouts|Decision|
|---|---:|---:|---:|---:|---:|---:|---|
|delay vs baseline|-2,216,942.84|10 / 10|4 / 4|0 / 0|35 / 35|0|Advance|
|search vs delay|-564,882.20|10 / 10|4 / 4|0 / 0|35 / 35|0|Advance|
|capacity vs search|-194,927.68|10 / 10|4 / 4|0 / 0|35 / 35|0|Advance|

## What changed the plan

These are successive proposals inside the selected method. A cheaper proposal can be replaced again in the same cycle. The mean decrease counts only accepted moves with a full price. A tie keeps the incumbent. The initial control establishes the incumbent and makes no move.

|Step|Runs|Accepted|Ties|Higher cost|Final choice|Full improvements|Mean decrease on full improvements|Median seconds|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|baseline|35|0|0|0|0|0|—|10.568|
|delay|35|35|0|0|0|25|2,216,942.84|3.579|
|rank-dp|35|32|1|2|0|23|323,057.83|3.427|
|scarce|35|35|0|0|1|25|259,549.20|3.762|
|scarce-roster|35|23|1|11|0|17|11,940.88|3.383|
|assignment|35|0|35|0|0|0|—|0.034|
|order-0|35|0|0|0|0|0|—|1.402|
|capacity-0|35|28|0|6|7|20|237,515.50|3.718|
|capacity-0-roster|35|17|0|17|11|11|8,050.82|3.537|
|order-2|35|0|0|0|0|0|—|0.553|
|capacity-2|35|6|0|25|6|4|2,563.50|3.622|
|capacity-2-roster|35|10|1|20|10|6|4,011.50|3.529|

The rank step solves small ordering problems on estimated service times. Both scarce variants use those ranks and plan backward for constrained resources. The first preserves multi-qualified workers for restricted jobs. The second tries the ordinary roster order. The assignment step exactly rematches compatible reservation bundles. Its small-case benefits did not translate into an improvement on the published large runs.

## Selection and limits

The selected policy changed mean modeled cost by -28.28% versus baseline on 25 fully priced cuts. The original resource relaxation put the maximum full gap at about 9.78%. See the [separate integer certificates](FLEET_QUALITY.md) for tighter limits on the published results. Optimality at scale remains unproved.

Across the 35 cuts there were 1015 eligible aircraft observations, 990 known finishes and 985 prices. The other 10 cuts have no fleet total. A hold and an open part impact withhold two finishes on busy cuts. A later stop removes a third finish on correction cuts and a separate price clock is unconfirmed.

Of 13,757 frozen SOI assignments, 280 were protected. There were 194 additional unscored inspection duties. Across plans, scheduled real SOIs per active credited day averaged between 1,103.5 and 1,138.0, counting partial days. Peak daily placements ranged from 1,176 to 1,214 SOIs. The 600–1,200 reference band does not restrict the solver.

## Paired economic changes

The counts and amounts below include only the same priced aircraft on each side. Increases and decreases sum to the net priced change. An unknown fleet change stays unknown.

|Suite|Cut|Lower / higher / same|Decreases|Increases|Net priced change|Fleet change|Unknown finish|Unknown clock|
|---|---|---:|---:|---:|---:|---:|---|---|
|development|initial|19 / 8 / 1|-3,553,805|+704,204|-2,849,601|-2,849,601|—|—|
|development|quiet|20 / 7 / 1|-3,642,741|+752,030|-2,890,711|-2,890,711|—|—|
|development|busy|14 / 14 / 0|-3,467,191|+938,140|-2,529,051|Unknown|A13, A29|—|
|development|late|13 / 10 / 1|-2,480,301|+514,230|-1,966,071|Unknown|A01, A13, A29|A26|
|development|removal|14 / 15 / 1|-4,822,558|+1,649,826|-3,172,732|-3,172,732|—|—|
|development|fallback|14 / 15 / 1|-4,833,823|+1,643,061|-3,190,762|-3,190,762|—|—|
|development|recovery|14 / 15 / 0|-4,872,729|+1,674,992|-3,197,737|-3,197,737|—|—|
|heldout|initial|17 / 10 / 1|-4,239,953|+1,206,469|-3,033,484|-3,033,484|—|—|
|heldout|quiet|18 / 9 / 1|-4,259,633|+1,224,634|-3,034,999|-3,034,999|—|—|
|heldout|busy|18 / 9 / 1|-4,674,998|+1,353,386|-3,321,612|Unknown|A13, A29|—|
|heldout|late|14 / 9 / 1|-3,738,368|+1,113,362|-2,625,006|Unknown|A01, A13, A29|A26|
|heldout|removal|18 / 11 / 1|-4,754,159|+1,392,371|-3,361,788|-3,361,788|—|—|
|heldout|fallback|17 / 12 / 1|-4,638,641|+1,293,773|-3,344,868|-3,344,868|—|—|
|heldout|recovery|18 / 11 / 0|-4,666,759|+1,301,714|-3,365,045|-3,365,045|—|—|
|stress|initial|13 / 14 / 1|-4,208,992|+1,105,681|-3,103,311|-3,103,311|—|—|
|stress|quiet|13 / 14 / 1|-4,340,773|+1,224,085|-3,116,688|-3,116,688|—|—|
|stress|busy|15 / 12 / 1|-4,673,248|+1,184,965|-3,488,283|Unknown|A13, A29|—|
|stress|late|14 / 9 / 1|-4,128,424|+873,091|-3,255,333|Unknown|A01, A13, A29|A26|
|stress|removal|14 / 15 / 1|-4,842,371|+1,469,806|-3,372,565|-3,372,565|—|—|
|stress|fallback|14 / 15 / 1|-4,769,576|+1,425,490|-3,344,086|-3,344,086|—|—|
|stress|recovery|14 / 15 / 0|-4,876,583|+1,554,074|-3,322,509|-3,322,509|—|—|
|challenge_a|initial|15 / 12 / 1|-3,395,268|+1,104,102|-2,291,166|-2,291,166|—|—|
|challenge_a|quiet|16 / 11 / 1|-3,368,396|+1,041,162|-2,327,234|-2,327,234|—|—|
|challenge_a|busy|15 / 12 / 1|-3,579,807|+932,819|-2,646,988|Unknown|A13, A29|—|
|challenge_a|late|14 / 9 / 1|-2,919,925|+677,990|-2,241,935|Unknown|A01, A13, A29|A26|
|challenge_a|removal|16 / 13 / 1|-3,794,721|+1,118,888|-2,675,833|-2,675,833|—|—|
|challenge_a|fallback|15 / 14 / 1|-3,865,942|+1,179,197|-2,686,745|-2,686,745|—|—|
|challenge_a|recovery|17 / 12 / 0|-3,768,761|+1,069,074|-2,699,687|-2,699,687|—|—|
|challenge_b|initial|15 / 12 / 1|-3,719,859|+1,264,172|-2,455,687|-2,455,687|—|—|
|challenge_b|quiet|16 / 11 / 1|-3,742,605|+1,280,597|-2,462,008|-2,462,008|—|—|
|challenge_b|busy|12 / 15 / 1|-4,051,092|+1,424,449|-2,626,643|Unknown|A13, A29|—|
|challenge_b|late|12 / 11 / 1|-3,097,840|+1,091,588|-2,006,252|Unknown|A01, A13, A29|A26|
|challenge_b|removal|16 / 13 / 1|-4,448,380|+1,408,152|-3,040,228|-3,040,228|—|—|
|challenge_b|fallback|16 / 13 / 1|-4,450,881|+1,416,433|-3,034,448|-3,034,448|—|—|
|challenge_b|recovery|16 / 13 / 0|-4,386,311|+1,341,415|-3,044,896|-3,044,896|—|—|

## Dispatch stability and previous shift

Each four-number cell counts SOIs **retained / changed / removed / added**. Changed means a different time or crew on the same SOI. Compare the selected plan with the control at the same cutoff, then with the prior forecast for the same window. Most projected SOIs changed between windows. Only the protected subset was guaranteed to carry forward. The final column credits the previous frozen list using exogenous completions at the new cutoff. These observations are fixed for every method and cannot measure how people would have executed alternative assignments.

|Suite|Cut|Frozen / protected|vs control at same cutoff|vs earlier projection|Next window projection|Confirmed / previous frozen|
|---|---|---:|---:|---:|---:|---:|
|development|initial|379 / 8|11 / 21 / 347 / 347|—|376|—|
|development|quiet|379 / 8|14 / 18 / 347 / 347|8 / 0 / 368 / 371|376|8 / 379|
|development|busy|379 / 8|11 / 18 / 351 / 350|8 / 25 / 343 / 346|376|24 / 379|
|development|late|379 / 8|38 / 319 / 22 / 22|8 / 3 / 365 / 368|373|8 / 379|
|development|removal|379 / 8|11 / 18 / 350 / 350|8 / 1 / 364 / 370|377|8 / 379|
|development|fallback|379 / 8|10 / 19 / 350 / 350|8 / 0 / 369 / 371|377|8 / 379|
|development|recovery|380 / 8|9 / 8 / 363 / 363|8 / 13 / 356 / 359|377|20 / 379|
|heldout|initial|401 / 8|13 / 21 / 370 / 367|—|131|—|
|heldout|quiet|401 / 8|13 / 21 / 370 / 367|8 / 0 / 123 / 393|131|8 / 401|
|heldout|busy|390 / 8|14 / 18 / 357 / 358|8 / 1 / 122 / 381|382|19 / 401|
|heldout|late|380 / 8|11 / 22 / 356 / 347|8 / 3 / 371 / 369|109|8 / 390|
|heldout|removal|411 / 8|11 / 24 / 373 / 376|8 / 0 / 101 / 403|404|8 / 380|
|heldout|fallback|389 / 8|10 / 22 / 357 / 357|8 / 0 / 396 / 381|384|8 / 411|
|heldout|recovery|411 / 8|9 / 16 / 384 / 386|8 / 15 / 361 / 388|405|20 / 389|
|stress|initial|399 / 8|15 / 20 / 365 / 364|—|405|—|
|stress|quiet|400 / 8|14 / 18 / 369 / 368|8 / 4 / 393 / 388|405|8 / 399|
|stress|busy|387 / 8|14 / 15 / 359 / 358|8 / 30 / 367 / 349|384|19 / 400|
|stress|late|387 / 8|13 / 18 / 357 / 356|8 / 12 / 364 / 367|381|8 / 387|
|stress|removal|400 / 8|14 / 18 / 369 / 368|8 / 3 / 370 / 389|406|8 / 387|
|stress|fallback|387 / 8|13 / 16 / 359 / 358|8 / 3 / 395 / 376|385|8 / 400|
|stress|recovery|401 / 8|8 / 10 / 384 / 383|8 / 17 / 360 / 376|406|20 / 387|
|challenge_a|initial|399 / 8|15 / 23 / 371 / 361|—|406|—|
|challenge_a|quiet|400 / 8|12 / 27 / 370 / 361|8 / 2 / 396 / 390|405|8 / 399|
|challenge_a|busy|388 / 8|13 / 19 / 356 / 356|8 / 0 / 397 / 380|384|19 / 400|
|challenge_a|late|388 / 8|12 / 22 / 354 / 354|8 / 1 / 375 / 379|381|8 / 388|
|challenge_a|removal|400 / 8|13 / 26 / 370 / 361|8 / 1 / 372 / 391|405|8 / 388|
|challenge_a|fallback|387 / 8|14 / 16 / 358 / 357|8 / 1 / 396 / 378|384|8 / 400|
|challenge_a|recovery|401 / 8|10 / 15 / 385 / 376|8 / 0 / 376 / 393|404|20 / 387|
|challenge_b|initial|409 / 8|10 / 26 / 373 / 373|—|405|—|
|challenge_b|quiet|409 / 8|14 / 22 / 373 / 373|8 / 0 / 397 / 401|405|8 / 409|
|challenge_b|busy|387 / 8|12 / 22 / 355 / 353|8 / 1 / 396 / 378|386|21 / 409|
|challenge_b|late|387 / 8|11 / 22 / 355 / 354|8 / 5 / 373 / 374|383|8 / 387|
|challenge_b|removal|408 / 8|13 / 26 / 370 / 369|8 / 1 / 374 / 399|408|8 / 387|
|challenge_b|fallback|387 / 8|10 / 21 / 357 / 356|8 / 0 / 400 / 379|387|8 / 408|
|challenge_b|recovery|409 / 8|11 / 15 / 384 / 383|8 / 16 / 363 / 385|408|20 / 387|

## Refresh and verified delivery

The held-out refresh replay matched the same selected method run on all seven source snapshots. Frozen plan, display, assignments, separate forecast, source identity, coverage, prices, crew outcomes and adjacent performance all matched. Times are elapsed seconds. In the failure scene the full mode performed its regular full pull. The incremental modes paid for the failed lookup, full rebuild and additional reconstruction.

|Input mode|Median pull|Ordinary board median / max|Max forecast|Failure scene board|Initial board|Recovery board|
|---|---:|---:|---:|---:|---:|---:|
|full|2.36|64.97 / 69.66|70.41|69.66|60.94|72.52|
|delta|2.24|68.06 / 77.64|78.61|77.64|63.01|67.94|
|reuse|2.23|68.31 / 77.51|78.82|77.51|67.70|65.67|

Use **full** for this local workload. It had the lowest median time to a complete ordinary board among paths that reproduced all dispatch and forecast artifacts. The comparison above covers the selected method on replication A only. All four economic methods in the earlier comparison used the same verified reuse pipeline.

In total, 115 ordinary paths out of 161 measured paths included 22 forced in-cycle recoveries. The slowest ordinary board took 102.07 s and the slowest ordinary forecast took 103.55 s. The remaining paths were cold starts and separate recovery cycles. Local timing gives no guarantee for live service or physical-device latency.

Full reads every aircraft. Delta retrieves changed inputs and recomputes the derived data. Reuse checks cached derived data before using it. The same dispatch was required from all three. There are only five ordinary observations per path. Differences in elapsed time are descriptive.

## Ordinary cycle timing

Stage durations in seconds include the failed read and verified rebuild whenever the fallback was triggered. The final two columns follow a single slowest ordinary selected board in the five method experiments. Durations from different rows of the median or maximum column are not additive.

|Stage|Median|Maximum|Slowest board cycle duration|Cumulative from first pull or cutoff|
|---|---:|---:|---:|---:|
|Pull, validate and reconstruct inputs|2.50|7.18|5.83|5.83|
|Schedule and independently verify candidates|41.82|67.87|67.87|73.70|
|Assign qualified crews and verify preferences|3.47|5.62|5.62|79.31|
|Recheck full schedules at alternative starts|13.79|19.37|15.19|94.51|
|Prepare and verify the frozen board|4.50|6.47|4.72|99.23|
|Read all desktop cells|1.18|1.73|1.40|100.63|
|Read all phone cells and publish|1.26|1.64|1.44|102.07|
|Publish and recheck the separate forecast|1.06|1.65|1.49|103.55|

The slowest board cycle was fallback with plan ID `06fabdb9e94f06d35053aace8ac5aeec2c2b8c7b0ce42561c225150b4a7e49d4`. The median first verified economic incumbent took 7.49 s. A solver incumbent still needs crew verification, staging and delivery before a lead can use it.

## Assignment diagnostics

The selected method verified 494 delayed-booking witnesses. The fixed opportunity threshold was 150 minutes. All counts are seats, except for the witness count, which counts distinct bookings within each plan. An unmet target is an eligible case in which the best approved level could not be assigned. A skipped seat does not enter the denominator.

|Preference|Targets|Met before|Met after|Assignments changed|
|---|---:|---:|---:|---:|
|critical|11,910|2,333|10,294|9,379|
|development|494|135|321|286|

|Outcome|Reason|Seats|
|---|---|---:|
|unmet|competing assignments or activation limit|1,778|
|unmet|preferred crew unavailable, fixed or duty limited|11|
|skipped|missing approved assessment|740|
|skipped|no distinct assessed alternative|16|
|skipped|outside configured roles|684|
|skipped|protected|280|
|skipped|required lead or mentor|79|

See [method, bounds, definitions and reproduction](FLEET_SEARCH.md) and [failure log](PROGRESS.md). All measurements are local and synthetic.
