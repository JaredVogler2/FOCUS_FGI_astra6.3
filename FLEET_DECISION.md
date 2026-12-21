# Fleet scheduling decision

Synthetic results only. Each row is a separate cutoff. Forecasts overlap, so averaging paired totals describes plan quality and does not estimate cumulative savings.

Selected **restart** as the **best verified plan found**.

Baseline freezes the incoming scheduler. Delay uses time-dependent cost and critical paths. Search adds a bounded set of alternative orders, resource priorities and a certified reservation exchange. Capacity starts from that verified result and searches the order of the whole fleet on a shared-trade model. Each proposed order must be scheduled under the original hard rules before comparison. Closeout then reschedules nearby operations around release bottlenecks. Restart repeats those passes from a different verified fleet order when it is available. Each change must pass full verification and beat the incumbent on the actual fleet objective.

Only challenges C and D were unseen for this six-method decision. Replications A and B first appeared in the [initial study](evidence/first-study/FLEET_DECISION.md). Challenges A and B were set aside for the [second study](evidence/second-study/FLEET_DECISION.md). All four are reused here.

|Method|Mean fully priced cost|Full wins / ties / losses|Partial wins / ties / losses|Worst full regression|Ordinary median / max board s|Max forecast s|Max fallback board s|
|---|---:|---:|---:|---:|---:|---:|---:|
|baseline|11,013,834.51|0 / 35 / 0|0 / 14 / 0|0|48.76 / 94.16|96.19|89.83|
|delay|8,616,792.94|35 / 0 / 0|14 / 0 / 0|0|55.95 / 96.30|98.66|67.54|
|search|8,074,201.80|35 / 0 / 0|14 / 0 / 0|0|68.73 / 112.66|115.96|82.32|
|capacity|7,913,281.51|35 / 0 / 0|14 / 0 / 0|0|88.20 / 198.33|201.79|198.33|
|closeout|7,904,209.77|35 / 0 / 0|14 / 0 / 0|0|114.77 / 179.25|181.99|163.82|
|restart|7,902,971.71|35 / 0 / 0|14 / 0 / 0|0|126.16 / 223.88|225.28|223.88|

The regression columns use the frozen scheduler as the common reference. A negative paired change costs fewer modeled units. Only like-for-like coverage can be paired.

|Method|Initial max board s|Exceptional max board s|Critical targets met|Development targets met|Projected jobs retained / changed / removed / added|
|---|---:|---:|---:|---:|---:|
|baseline|48.00|51.49|14,985/16,655|454/676|341 / 291 / 15,768 / 15,944|
|delay|73.87|65.70|14,113/16,617|445/678|337 / 337 / 15,056 / 15,871|
|search|70.96|82.64|14,406/16,615|454/681|337 / 311 / 15,259 / 15,903|
|capacity|117.43|138.92|14,488/16,647|441/675|336 / 260 / 15,028 / 15,944|
|closeout|123.81|150.04|14,489/16,646|441/675|336 / 261 / 15,027 / 15,943|
|restart|188.57|185.33|14,458/16,634|435/673|336 / 283 / 15,277 / 15,922|

## Development

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Closeout|Restart|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|8,470,709|6,235,792|5,628,968|5,621,108|5,599,268|5,599,268|5,249,794|138.04 / 139.65|
|quiet|28/28|0|8,645,120|6,370,881|5,755,693|5,754,409|5,735,263|5,731,537|5,391,283|132.42 / 133.23|
|busy|28/30|1,674|Partial 8,381,460|Partial 6,086,881|Partial 5,855,178|Partial 5,852,409|Partial 5,835,834|Partial 5,829,522|Partial 5,487,696|119.56 / 120.82|
|late|24/28|2,927|Partial 6,383,343|Partial 4,901,020|Partial 4,426,542|Partial 4,417,272|Partial 4,396,367|Partial 4,396,367|Partial 4,177,234|103.15 / 104.22|
|removal|30/30|0|10,423,556|7,583,875|7,257,418|7,250,824|7,225,924|7,225,924|6,742,744|124.96 / 126.71|
|fallback|30/30|0|10,596,506|7,725,789|7,426,474|7,405,744|7,379,779|7,379,779|6,913,710|139.38 / 140.62|
|recovery|29/29|0|10,716,791|7,854,459|7,533,235|7,519,054|7,474,714|7,474,714|7,015,231|185.33 / 186.42|

## Replication A

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Closeout|Restart|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|9,597,204|7,308,059|6,978,027|6,563,720|6,555,800|6,554,915|5,979,054|158.51 / 160.12|
|quiet|28/28|0|9,752,799|7,439,635|7,140,429|6,717,800|6,709,700|6,705,350|6,148,994|136.04 / 138.84|
|busy|28/30|1,673|Partial 10,426,559|Partial 7,919,845|Partial 7,599,075|Partial 7,104,947|Partial 7,088,867|Partial 7,088,867|Partial 6,490,932|92.74 / 94.48|
|late|24/28|2,926|Partial 7,909,444|Partial 5,877,237|Partial 5,590,581|Partial 5,284,438|Partial 5,281,198|Partial 5,270,692|Partial 4,831,562|134.77 / 136.56|
|removal|30/30|0|11,723,133|9,169,019|8,852,434|8,361,345|8,347,125|8,342,445|7,718,300|161.63 / 164.37|
|fallback|30/30|0|11,901,243|9,376,110|9,042,984|8,556,375|8,541,060|8,536,830|7,899,978|139.86 / 141.47|
|recovery|29/29|0|12,009,920|9,508,214|9,153,874|8,644,875|8,632,305|8,623,605|8,026,092|155.23 / 156.88|

## Replication B

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Closeout|Restart|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|8,509,189|6,025,925|5,610,780|5,405,878|5,404,123|5,402,008|4,949,581|183.12 / 184.10|
|quiet|28/28|0|8,657,989|6,216,195|5,541,301|5,541,301|5,537,176|5,537,176|5,105,054|102.34 / 105.14|
|busy|28/30|1,674|Partial 9,067,609|Partial 6,362,292|Partial 5,584,975|Partial 5,579,326|Partial 5,576,686|Partial 5,575,621|Partial 5,114,881|106.05 / 107.13|
|late|24/28|2,927|Partial 7,476,625|Partial 4,760,544|Partial 4,485,624|Partial 4,221,292|Partial 4,219,372|Partial 4,219,372|Partial 3,873,825|151.07 / 153.10|
|removal|30/30|0|10,111,724|7,198,951|6,769,693|6,739,159|6,736,429|6,736,114|6,241,439|126.85 / 128.34|
|fallback|30/30|0|10,255,154|7,395,198|6,929,557|6,911,068|6,908,863|6,908,863|6,402,348|129.33 / 130.83|
|recovery|29/29|0|10,388,789|7,568,554|7,069,745|7,066,280|7,066,280|7,065,083|6,560,550|118.94 / 120.95|

## Challenge A

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Closeout|Restart|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|9,611,519|8,322,368|7,484,457|7,320,353|7,313,423|7,313,423|6,812,131|95.68 / 97.05|
|quiet|28/28|0|9,772,244|8,278,870|7,520,715|7,445,010|7,444,200|7,444,200|6,955,297|106.55 / 107.84|
|busy|28/30|1,674|Partial 10,431,914|Partial 8,651,627|Partial 7,821,741|Partial 7,784,926|Partial 7,784,671|Partial 7,784,671|Partial 7,300,158|118.25 / 119.47|
|late|24/28|2,927|Partial 8,530,527|Partial 6,939,581|Partial 6,396,354|Partial 6,288,592|Partial 6,284,872|Partial 6,284,872|Partial 5,854,933|97.05 / 98.75|
|removal|30/30|0|11,615,382|9,751,756|9,069,384|8,939,549|8,930,954|8,930,954|8,497,295|150.08 / 152.32|
|fallback|30/30|0|11,771,472|9,946,285|9,227,149|9,084,727|9,080,257|9,079,492|8,652,567|223.88 / 225.28|
|recovery|29/29|0|11,850,917|10,212,041|9,428,701|9,151,230|9,148,125|9,148,125|8,733,927|174.04 / 175.18|

## Challenge B

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Closeout|Restart|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|10,033,776|8,788,879|7,775,446|7,578,089|7,574,249|7,574,249|6,951,260|85.00 / 86.44|
|quiet|28/28|0|10,198,536|8,979,155|7,829,050|7,736,528|7,730,873|7,730,873|7,110,576|103.08 / 105.67|
|busy|28/30|1,671|Partial 10,462,569|Partial 8,753,754|Partial 8,092,257|Partial 7,835,926|Partial 7,833,541|Partial 7,833,541|Partial 7,183,626|123.66 / 127.53|
|late|24/28|2,924|Partial 8,124,123|Partial 6,918,742|Partial 6,359,276|Partial 6,117,871|Partial 6,113,896|Partial 6,113,896|Partial 5,623,358|112.34 / 113.68|
|removal|30/30|0|12,055,479|9,987,956|9,443,181|9,015,251|9,009,731|9,009,731|8,322,988|110.82 / 113.99|
|fallback|30/30|0|12,220,839|10,196,831|9,617,026|9,186,391|9,182,701|9,181,267|8,500,715|163.81 / 165.74|
|recovery|29/29|0|12,299,964|10,325,586|9,558,607|9,255,068|9,243,173|9,243,173|8,586,016|99.26 / 100.17|

## Challenge C

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Closeout|Restart|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|11,973,966|8,614,604|8,098,002|8,098,002|8,097,162|8,097,162|7,720,747|132.91 / 133.70|
|quiet|28/28|0|12,111,897|8,809,530|8,293,017|8,269,287|8,268,237|8,268,237|7,896,467|91.05 / 92.57|
|busy|28/30|1,674|Partial 11,955,960|Partial 8,823,135|Partial 8,335,139|Partial 8,306,284|Partial 8,304,784|Partial 8,304,784|Partial 7,924,692|126.16 / 129.54|
|late|24/28|2,927|Partial 9,528,641|Partial 6,976,991|Partial 6,546,853|Partial 6,546,298|Partial 6,543,658|Partial 6,543,658|Partial 6,245,005|94.79 / 95.89|
|removal|30/30|0|13,941,712|10,152,463|9,615,710|9,599,668|9,596,398|9,596,398|9,179,223|103.71 / 105.25|
|fallback|30/30|0|14,155,042|10,342,884|9,797,932|9,788,606|9,776,501|9,776,501|9,361,559|166.72 / 168.23|
|recovery|29/29|0|14,338,657|10,515,188|9,925,038|9,921,883|9,916,033|9,916,033|9,515,973|116.79 / 119.04|

## Challenge D

Rows labeled “Partial” compare only the same priced aircraft. The total remains unknown on those rows. The bound also covers only the priced aircraft. Board and forecast times are in seconds for the selected method.

|Shift|Priced / eligible|Blocked SOIs|Baseline|Delay|Search|Capacity|Closeout|Restart|Bound|Selected board / forecast|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|initial|28/28|0|9,525,872|7,959,450|7,597,655|7,361,755|7,356,400|7,356,400|6,737,812|188.57 / 191.72|
|quiet|28/28|0|9,717,182|8,071,728|7,534,045|7,504,426|7,495,111|7,495,111|6,896,528|178.27 / 180.88|
|busy|28/30|1,674|Partial 10,025,460|Partial 8,108,154|Partial 7,460,396|Partial 7,383,958|Partial 7,381,183|Partial 7,370,593|Partial 6,784,580|136.74 / 138.37|
|late|24/28|2,927|Partial 7,288,674|Partial 5,670,395|Partial 5,225,782|Partial 5,194,001|Partial 5,183,696|Partial 5,183,696|Partial 4,791,030|108.12 / 109.85|
|removal|30/30|0|11,990,432|9,640,238|9,211,034|9,049,971|9,044,166|9,039,606|8,288,889|142.21 / 144.33|
|fallback|30/30|0|12,179,987|9,827,051|9,400,778|9,255,946|9,245,596|9,245,596|8,470,681|129.53 / 131.52|
|recovery|29/29|0|12,359,507|9,888,234|9,479,524|9,344,173|9,340,243|9,333,868|8,616,524|140.26 / 142.26|

## Promotion decision

Matched environment for the timed paths — Linux x86_64, Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0, Playwright 1.62.0 and Chromium 156.0.8078.79. Reported CPU quota 4 cores and memory ceiling 16 GiB. HiGHS used one worker. The timing includes local delivery to both screen sizes. It does not measure upstream factory systems or remote phones.

A challenger needs a full-cost win on development and on unseen work, no full or comparable partial regression, identical coverage, no timeout, independently verified constraints and a complete ordinary display in 900 seconds. The two unseen workloads each have five fully priced and two partial cutoffs.

|Challenger vs incumbent|Mean full change|Unseen full wins / cases|Unseen partial wins / cases|Worst regression full / partial|Verified / attempted|Timeouts|Decision|
|---|---:|---:|---:|---:|---:|---:|---|
|delay vs baseline|-2,397,041.57|10 / 10|4 / 4|0 / 0|49 / 49|0|Advance|
|search vs delay|-542,591.14|10 / 10|4 / 4|0 / 0|49 / 49|0|Advance|
|capacity vs search|-160,920.29|9 / 10|4 / 4|0 / 0|49 / 49|0|Advance|
|closeout vs capacity|-9,071.74|10 / 10|4 / 4|0 / 0|49 / 49|0|Advance|
|restart vs closeout|-1,238.06|2 / 10|1 / 4|0 / 0|49 / 49|0|Advance|

## What changed the plan

These are successive proposals inside the selected method. A cheaper proposal can be replaced again in the same cycle. The mean decrease counts only accepted moves with a full price. A tie keeps the incumbent. The initial control establishes the incumbent and makes no move.

|Step|Runs|Accepted|Ties|Higher cost|Final choice|Full improvements|Mean decrease on full improvements|Median seconds|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|baseline|49|0|0|0|0|0|—|13.918|
|delay|49|49|0|0|0|35|2,397,041.57|4.350|
|rank-dp|49|46|1|2|0|33|284,243.03|4.039|
|scarce|49|49|0|0|0|35|266,391.80|4.400|
|scarce-roster|49|34|1|14|0|26|11,036.81|4.280|
|assignment|49|0|49|0|0|0|—|0.051|
|order-0|49|0|0|0|0|0|—|1.982|
|capacity-0|49|39|0|9|0|28|194,659.04|4.170|
|capacity-0-roster|49|26|0|22|0|18|7,932.94|4.197|
|order-2|49|0|0|0|0|0|—|0.646|
|capacity-2|49|7|0|35|0|4|2,563.50|4.381|
|capacity-2-roster|49|12|1|29|0|7|4,101.43|3.959|
|closeout|49|48|1|0|32|34|9,338.56|21.803|
|restart|49|17|1|11|17|13|3,333.23|19.252|

The rank step solves small ordering problems on estimated service times. Both scarce variants use those ranks and plan backward for constrained resources. The first preserves multi-qualified workers for restricted jobs. The second tries the ordinary roster order. The assignment step exactly rematches compatible reservation bundles. Its small-case benefits did not translate into an improvement on the published large runs.

## Closeout search

The fifth method completed 49 of 49 batches and accepted 48. It starts from the fourth method’s verified schedule. A change that leaves the total or matched subtotal unchanged is discarded. The paired difference in ordinary board time versus capacity search was +22.20 seconds at the median and +82.09 at the maximum, including board delivery.

The solver considered 2,121 windows. The groups were disjoint within each pass. Changing the grouping between passes allows adjacent releases to exchange slots. A restricted optimum covers only the allowed moves within one window. No better vector means the solver excluded every strict cost decrease under the restrictions. In some windows the minimum possible release times already cost as much as the incumbent. A limit discards the entire batch. Where there were few possible release prices, the solver considered 18,805 cheaper joint price vectors. Precedence and interval capacity alone ruled out 17,647 of these.

Each decrease below measures the incremental effect of one pass versus the preceding verified plan. Complete totals and matched partial subtotals stay separate. Only completed batches are included.

|Pass|Price coverage|Lower / compared|Mean decrease|Largest decrease|
|---:|---|---:|---:|---:|
|1|full|29/35|4,480.71|21,405|
|1|partial|13/14|3,425.00|14,050|
|2|full|32/35|4,205.31|22,935|
|2|partial|10/14|2,872.50|12,570|
|3|full|10/35|385.71|2,760|
|3|partial|2/14|53.57|615|

|Window result|Count|
|---|---:|
|NO_BETTER_VECTOR|1,752|
|NO_IMPROVEMENT_POSSIBLE|64|
|RESTRICTED_OPTIMUM|305|

Across completed batches, 30,997 bookings moved in time and 1,316 changed crew at the same time. Before applying experience tie-breaks, the closeout step retained 19,337 next-shift SOIs, changed 4, removed 1 and added 1 compared with capacity search. The final dispatch comparison below includes staffing.

## Second starting order

The sixth method keeps the verified closeout plan while trying the unbuffered fleet order with the ordinary roster. It attempted 49 comparisons across 1,252 additional windows. It accepted 17, including 17 from initially costlier schedules. It discarded 1 ties and 11 higher prices, skipped 20 duplicate or unavailable starts and reached 0 limits. Its ordinary board time changed by +7.03 seconds at the median and +110.03 at the maximum against the first closeout method. Each path includes its own pull and display.

The table lists every accepted second start. Start change compares the original proposal to the capacity winner. Final change compares the refined proposal to the fully verified first closeout plan. A partial row compares the same priced identities only. All proposals including losses and ties are in the paired evidence.

|Source|Shift|Coverage|Start change|Final change|Second search s|Board change s|
|---|---|---|---:|---:|---:|---:|
|development|quiet|Full (28)|+9,754|-3,726|28.54|+37.30|
|development|busy|Partial (28)|+4,723|-6,312|22.81|+28.20|
|heldout|initial|Full (28)|+8,430|-885|32.16|+34.70|
|heldout|quiet|Full (28)|+3,315|-4,350|19.25|+11.07|
|heldout|late|Partial (24)|+7,224|-10,506|19.76|+38.33|
|heldout|removal|Full (30)|+6,780|-4,680|38.78|+61.29|
|heldout|fallback|Full (30)|+285|-4,230|23.66|-7.57|
|heldout|recovery|Full (29)|+2,625|-8,700|45.69|+56.28|
|stress|initial|Full (28)|+9,072|-2,115|44.10|+79.78|
|stress|busy|Partial (28)|+7,335|-1,065|18.77|+14.25|
|stress|removal|Full (30)|+9,720|-315|21.81|+11.29|
|stress|recovery|Full (29)|+5,673|-1,197|21.70|+26.65|
|challenge_a|fallback|Full (30)|+4,680|-765|39.32|+110.03|
|challenge_b|fallback|Full (30)|+4,311|-1,434|29.53|-0.01|
|challenge_d|busy|Partial (28)|+2,070|-10,590|24.32|+28.80|
|challenge_d|removal|Full (30)|+5,760|-4,560|26.03|+19.50|
|challenge_d|recovery|Full (29)|+8,910|-6,375|26.99|+31.22|

## Selection and limits

The selected policy changed mean modeled cost by -28.25% versus baseline on 35 fully priced cuts. The original resource relaxation put the maximum full gap at about 9.63%. See the [separate integer certificates](FLEET_QUALITY.md) for tighter limits on the published results. Optimality at scale remains unproved.

Across the 49 cuts there were 1421 eligible aircraft observations, 1386 known finishes and 1379 prices. The other 14 cuts have no fleet total. A hold and an open part impact withhold two finishes on busy cuts. A later stop removes a third finish on correction cuts and a separate price clock is unconfirmed.

Of 19,343 frozen SOI assignments, 392 were protected. There were 194 additional unscored inspection duties. Across plans, scheduled real SOIs per active credited day averaged between 1,103.5 and 1,138.0, counting partial days. Peak daily placements ranged from 1,177 to 1,214 SOIs. The 600–1,200 reference band does not restrict the solver.

Across all six methods the two new sources exercised 84 required same starts and 84 required overlaps. The joint staffing variant contributed 42 runs with mixed mechanic and specialist demands. Its station calendar restricted 18 of those runs. Each observation needs both tasks staffed. The available start grid puts both at the same time even for overlap.

## Paired economic changes

The counts and amounts below include only the same priced aircraft on each side. Increases and decreases sum to the net priced change. An unknown fleet change stays unknown.

|Suite|Cut|Lower / higher / same|Decreases|Increases|Net priced change|Fleet change|Unknown finish|Unknown clock|
|---|---|---:|---:|---:|---:|---:|---|---|
|development|initial|19 / 8 / 1|-3,569,915|+698,474|-2,871,441|-2,871,441|—|—|
|development|quiet|19 / 8 / 1|-3,616,287|+702,704|-2,913,583|-2,913,583|—|—|
|development|busy|16 / 11 / 1|-3,411,508|+859,570|-2,551,938|Unknown|A13, A29|—|
|development|late|13 / 8 / 3|-2,496,316|+509,340|-1,986,976|Unknown|A01, A13, A29|A26|
|development|removal|14 / 15 / 1|-4,833,238|+1,635,606|-3,197,632|-3,197,632|—|—|
|development|fallback|14 / 15 / 1|-4,846,573|+1,629,846|-3,216,727|-3,216,727|—|—|
|development|recovery|14 / 15 / 0|-4,891,824|+1,649,747|-3,242,077|-3,242,077|—|—|
|heldout|initial|17 / 10 / 1|-4,244,603|+1,202,314|-3,042,289|-3,042,289|—|—|
|heldout|quiet|18 / 9 / 1|-4,268,108|+1,220,659|-3,047,449|-3,047,449|—|—|
|heldout|busy|18 / 9 / 1|-4,687,028|+1,349,336|-3,337,692|Unknown|A13, A29|—|
|heldout|late|14 / 9 / 1|-3,862,160|+1,223,408|-2,638,752|Unknown|A01, A13, A29|A26|
|heldout|removal|18 / 11 / 1|-4,764,599|+1,383,911|-3,380,688|-3,380,688|—|—|
|heldout|fallback|18 / 11 / 1|-4,578,806|+1,214,393|-3,364,413|-3,364,413|—|—|
|heldout|recovery|18 / 11 / 0|-4,682,689|+1,296,374|-3,386,315|-3,386,315|—|—|
|stress|initial|13 / 14 / 1|-4,209,592|+1,102,411|-3,107,181|-3,107,181|—|—|
|stress|quiet|13 / 14 / 1|-4,344,898|+1,224,085|-3,120,813|-3,120,813|—|—|
|stress|busy|15 / 12 / 1|-4,675,918|+1,183,930|-3,491,988|Unknown|A13, A29|—|
|stress|late|14 / 9 / 1|-4,130,344|+873,091|-3,257,253|Unknown|A01, A13, A29|A26|
|stress|removal|14 / 15 / 1|-4,845,281|+1,469,671|-3,375,610|-3,375,610|—|—|
|stress|fallback|14 / 15 / 1|-4,769,576|+1,423,285|-3,346,291|-3,346,291|—|—|
|stress|recovery|14 / 15 / 0|-4,807,325|+1,483,619|-3,323,706|-3,323,706|—|—|
|challenge_a|initial|15 / 12 / 1|-3,399,888|+1,101,792|-2,298,096|-2,298,096|—|—|
|challenge_a|quiet|16 / 11 / 1|-3,368,396|+1,040,352|-2,328,044|-2,328,044|—|—|
|challenge_a|busy|15 / 12 / 1|-3,578,982|+931,739|-2,647,243|Unknown|A13, A29|—|
|challenge_a|late|14 / 9 / 1|-2,922,400|+676,745|-2,245,655|Unknown|A01, A13, A29|A26|
|challenge_a|removal|16 / 13 / 1|-3,802,836|+1,118,408|-2,684,428|-2,684,428|—|—|
|challenge_a|fallback|15 / 14 / 1|-3,867,337|+1,175,357|-2,691,980|-2,691,980|—|—|
|challenge_a|recovery|17 / 12 / 0|-3,771,866|+1,069,074|-2,702,792|-2,702,792|—|—|
|challenge_b|initial|15 / 12 / 1|-3,721,539|+1,262,012|-2,459,527|-2,459,527|—|—|
|challenge_b|quiet|16 / 11 / 1|-3,746,100|+1,278,437|-2,467,663|-2,467,663|—|—|
|challenge_b|busy|12 / 15 / 1|-4,051,092|+1,422,064|-2,629,028|Unknown|A13, A29|—|
|challenge_b|late|12 / 11 / 1|-3,099,655|+1,089,428|-2,010,227|Unknown|A01, A13, A29|A26|
|challenge_b|removal|16 / 13 / 1|-4,450,360|+1,404,612|-3,045,748|-3,045,748|—|—|
|challenge_b|fallback|16 / 13 / 1|-4,506,989|+1,467,417|-3,039,572|-3,039,572|—|—|
|challenge_b|recovery|16 / 13 / 0|-4,393,736|+1,336,945|-3,056,791|-3,056,791|—|—|
|challenge_c|initial|13 / 14 / 1|-5,371,465|+1,494,661|-3,876,804|-3,876,804|—|—|
|challenge_c|quiet|13 / 14 / 1|-5,394,734|+1,551,074|-3,843,660|-3,843,660|—|—|
|challenge_c|busy|15 / 12 / 1|-5,256,164|+1,604,988|-3,651,176|Unknown|A13, A29|—|
|challenge_c|late|13 / 9 / 2|-4,108,422|+1,123,439|-2,984,983|Unknown|A01, A13, A29|A26|
|challenge_c|removal|16 / 13 / 1|-6,238,077|+1,892,763|-4,345,314|-4,345,314|—|—|
|challenge_c|fallback|16 / 13 / 1|-6,249,055|+1,870,514|-4,378,541|-4,378,541|—|—|
|challenge_c|recovery|16 / 13 / 0|-6,394,133|+1,971,509|-4,422,624|-4,422,624|—|—|
|challenge_d|initial|13 / 14 / 1|-3,997,444|+1,827,972|-2,169,472|-2,169,472|—|—|
|challenge_d|quiet|13 / 14 / 1|-4,044,199|+1,822,128|-2,222,071|-2,222,071|—|—|
|challenge_d|busy|13 / 14 / 1|-4,186,114|+1,531,247|-2,654,867|Unknown|A13, A29|—|
|challenge_d|late|11 / 12 / 1|-3,204,375|+1,099,397|-2,104,978|Unknown|A01, A13, A29|A26|
|challenge_d|removal|15 / 14 / 1|-4,785,081|+1,834,255|-2,950,826|-2,950,826|—|—|
|challenge_d|fallback|15 / 14 / 1|-4,717,172|+1,782,781|-2,934,391|-2,934,391|—|—|
|challenge_d|recovery|16 / 13 / 0|-5,082,960|+2,057,321|-3,025,639|-3,025,639|—|—|

## Dispatch stability and previous shift

Each four-number cell counts SOIs **retained / changed / removed / added**. Changed means a different time or crew on the same SOI. Compare the selected plan with the control at the same cutoff, then with the prior forecast for the same window. Most projected SOIs changed between windows. Only the protected subset was guaranteed to carry forward. The final column credits the previous frozen list using exogenous completions at the new cutoff. These observations are fixed for every method and cannot measure how people would have executed alternative assignments.

|Suite|Cut|Frozen / protected|vs control at same cutoff|vs earlier projection|Next window projection|Confirmed / previous frozen|
|---|---|---:|---:|---:|---:|---:|
|development|initial|379 / 8|11 / 21 / 347 / 347|—|376|—|
|development|quiet|379 / 8|14 / 18 / 347 / 347|8 / 0 / 368 / 371|376|8 / 379|
|development|busy|379 / 8|12 / 17 / 351 / 350|8 / 26 / 342 / 345|376|24 / 379|
|development|late|379 / 8|38 / 319 / 22 / 22|8 / 3 / 365 / 368|373|8 / 379|
|development|removal|379 / 8|11 / 18 / 350 / 350|8 / 1 / 364 / 370|377|8 / 379|
|development|fallback|379 / 8|10 / 19 / 350 / 350|8 / 0 / 369 / 371|377|8 / 379|
|development|recovery|380 / 8|9 / 8 / 363 / 363|8 / 13 / 356 / 359|377|20 / 379|
|heldout|initial|401 / 8|13 / 21 / 370 / 367|—|131|—|
|heldout|quiet|402 / 8|12 / 22 / 370 / 368|8 / 0 / 123 / 394|403|8 / 401|
|heldout|busy|390 / 8|14 / 18 / 357 / 358|8 / 24 / 371 / 358|382|19 / 402|
|heldout|late|380 / 8|11 / 22 / 356 / 347|8 / 3 / 371 / 369|109|8 / 390|
|heldout|removal|411 / 8|11 / 24 / 373 / 376|8 / 0 / 101 / 403|404|8 / 380|
|heldout|fallback|389 / 8|11 / 21 / 357 / 357|8 / 1 / 395 / 380|384|8 / 411|
|heldout|recovery|411 / 8|9 / 16 / 384 / 386|8 / 16 / 360 / 387|405|20 / 389|
|stress|initial|399 / 8|14 / 21 / 365 / 364|—|405|—|
|stress|quiet|400 / 8|14 / 18 / 369 / 368|8 / 4 / 393 / 388|405|8 / 399|
|stress|busy|387 / 8|12 / 17 / 359 / 358|8 / 27 / 370 / 352|384|19 / 400|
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
|challenge_c|initial|409 / 8|8 / 31 / 369 / 370|—|405|—|
|challenge_c|quiet|409 / 8|11 / 28 / 369 / 370|8 / 0 / 397 / 401|405|8 / 409|
|challenge_c|busy|388 / 8|10 / 19 / 358 / 359|8 / 24 / 373 / 356|384|20 / 409|
|challenge_c|late|388 / 8|30 / 254 / 103 / 104|8 / 13 / 363 / 367|381|8 / 388|
|challenge_c|removal|409 / 8|11 / 24 / 370 / 374|8 / 2 / 371 / 399|406|8 / 388|
|challenge_c|fallback|388 / 8|9 / 21 / 357 / 358|8 / 0 / 398 / 380|385|8 / 409|
|challenge_c|recovery|410 / 8|8 / 12 / 383 / 390|8 / 16 / 361 / 386|406|20 / 388|
|challenge_d|initial|406 / 8|10 / 37 / 362 / 359|—|404|—|
|challenge_d|quiet|406 / 8|11 / 37 / 361 / 358|8 / 0 / 396 / 398|404|8 / 406|
|challenge_d|busy|385 / 8|11 / 17 / 360 / 357|8 / 28 / 368 / 349|382|21 / 406|
|challenge_d|late|385 / 8|27 / 258 / 101 / 100|8 / 11 / 363 / 366|382|8 / 385|
|challenge_d|removal|406 / 8|12 / 30 / 365 / 364|8 / 3 / 371 / 395|403|8 / 385|
|challenge_d|fallback|385 / 8|10 / 18 / 360 / 357|8 / 3 / 392 / 374|382|8 / 406|
|challenge_d|recovery|411 / 8|10 / 19 / 375 / 382|8 / 2 / 372 / 401|404|20 / 385|

## Refresh and verified delivery

The refresh replay on replication A matched the same selected method run on all seven source snapshots. Frozen plan, display, assignments, separate forecast, source identity, coverage, prices, crew outcomes and adjacent performance all matched. Times are elapsed seconds. In the failure scene the full mode performed its regular full pull. The incremental modes paid for the failed lookup, full rebuild and additional reconstruction.

|Input mode|Median pull|Ordinary board median / max|Max forecast|Failure scene board|Initial board|Recovery board|
|---|---:|---:|---:|---:|---:|---:|
|full|4.65|132.13 / 205.00|206.11|135.56|129.37|152.25|
|delta|4.54|156.03 / 185.90|187.33|132.26|206.46|165.13|
|reuse|5.62|132.57 / 180.12|182.49|132.57|118.61|160.25|

Use **full** for this local workload. It had the lowest median time to a complete ordinary board among paths that reproduced all dispatch and forecast artifacts. The comparison above covers the selected method on replication A only. All six economic methods in the comparison used the same verified reuse pipeline.

In total, 225 ordinary paths out of 315 measured paths included 44 forced in-cycle recoveries. The slowest ordinary board took 223.88 s and the slowest ordinary forecast took 225.28 s. The remaining paths were cold starts and separate recovery cycles. Local timing gives no guarantee for live service or physical-device latency.

Full reads every aircraft. Delta retrieves changed inputs and recomputes the derived data. Reuse checks cached derived data before using it. The same dispatch was required from all three. There are only five ordinary observations per path. Differences in elapsed time are descriptive.

## Ordinary cycle timing

Stage durations in seconds include the failed read and verified rebuild whenever the fallback was triggered. The final two columns follow a single slowest ordinary selected board across the seven workloads. Durations from different rows of the median or maximum column are not additive.

|Stage|Median|Maximum|Slowest board cycle duration|Cumulative from first pull or cutoff|
|---|---:|---:|---:|---:|
|Pull, validate and reconstruct inputs|4.01|12.94|7.03|7.03|
|Schedule and independently verify candidates|88.15|155.84|155.84|162.87|
|Assign qualified crews and verify preferences|4.39|12.77|12.77|175.64|
|Recheck full schedules at alternative starts|17.78|35.85|35.85|211.49|
|Prepare and verify the frozen board|5.98|14.91|7.74|219.23|
|Read all desktop cells|1.45|2.76|2.25|221.48|
|Read all phone cells and publish|1.42|4.18|2.40|223.88|
|Publish and recheck the separate forecast|1.70|3.88|1.40|225.28|

The slowest board cycle was fallback with plan ID `abc5baf8a84c3ff7498f2a8692d88aabf3c03188892185076419c66845cad19b`. The median first verified economic incumbent took 10.18 s. A solver incumbent still needs crew verification, staging and delivery before a lead can use it.

## Assignment diagnostics

The selected method verified 673 delayed-booking witnesses. The fixed opportunity threshold was 150 minutes. All counts are seats, except for the witness count, which counts distinct bookings within each plan. An unmet target is an eligible case in which the best approved level could not be assigned. A skipped seat does not enter the denominator.

|Preference|Targets|Met before|Met after|Assignments changed|
|---|---:|---:|---:|---:|
|critical|16,634|3,245|14,458|13,185|
|development|673|182|435|403|

|Outcome|Reason|Seats|
|---|---|---:|
|unmet|competing assignments or activation limit|2,395|
|unmet|preferred crew unavailable, fixed or duty limited|19|
|skipped|missing approved assessment|1,091|
|skipped|no distinct assessed alternative|26|
|skipped|outside configured roles|978|
|skipped|protected|392|
|skipped|required lead or mentor|114|

See [method, bounds, definitions and reproduction](FLEET_SEARCH.md) and [failure log](PROGRESS.md). All measurements are local and synthetic.
