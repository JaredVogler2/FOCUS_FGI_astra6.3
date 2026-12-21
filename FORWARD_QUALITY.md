# How much could a better ECD forecast save?

This table uses only the [matched forward forecasts](FORWARD_DECISION.md). The ECD cap and hold estimates are identical on both sides. A later actual availability date may change the forecast.

The table gives the maximum possible improvement over the **best verified plan found** in synthetic units for each separate cutoff. No additional improvement is guaranteed. A lower bound need not itself be schedulable.

Across 12 fully priced cases the selected plan costs at most **0.83% above the optimum** for the modeled discrete problem. On 7 incomplete cases only the same priced aircraft have a bound. Their costs and gaps exclude the unknown aircraft.

Across the 12 fully priced cutoffs with a positive difference between baseline and lower bound, the selected plan captured at least **98.34%** of the maximum possible improvement over the frozen scheduler at every cutoff. Even the largest remaining opportunity is bounded by **56,741 units** for one forecast. These figures describe alternative plans on matched synthetic inputs.

Let B be the cost of the frozen baseline, C the cost of the verified plan and L the checked lower bound. The true optimum lies between L and C, so a better plan can save at most C − L. Dividing the demonstrated reduction B − C by the largest possible reduction B − L gives a conservative share of possible improvement, rounded down. A zero denominator gives no percentage. Incomplete forecasts have no whole-fleet percentage.

|Suite|Cut|Priced / eligible|Frozen total|Fleet total|Priced subtotal|Resource bound|Integer bound|Best seat order|With final slots|Checked bound|Possible improvement at most|Gap limit|Improvement captured at least|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|development|busy|30/30|10,289,106|6,916,546|6,916,546|6,491,754|6,817,983|6,836,765|6,859,805|6,859,805|56,741|0.83%|98.34%|
|development|late|27/28|Unknown|Unknown|5,608,701|5,289,465|5,519,653|5,541,770|5,563,760|Partial 5,563,760|Partial 44,941|Partial 0.81%|—|
|heldout|initial|28/28|9,597,204|6,555,800|6,555,800|5,979,054|6,467,189|6,516,050|6,525,095|6,525,095|30,705|0.48%|99.00%|
|heldout|quiet|28/28|9,752,799|6,709,700|6,709,700|6,148,994|6,633,710|6,669,995|6,678,695|6,678,695|31,005|0.47%|98.99%|
|heldout|busy|30/30|11,364,423|7,983,336|7,983,336|7,354,966|7,910,792|7,943,196|7,952,483|7,952,483|30,853|0.39%|99.09%|
|heldout|late|27/28|Unknown|Unknown|6,547,822|6,075,120|6,488,900|6,508,897|6,517,327|Partial 6,517,327|Partial 30,495|Partial 0.47%|—|
|heldout|removal|30/30|11,723,133|8,347,125|8,347,125|7,718,300|8,266,409|8,290,955|8,302,445|8,302,445|44,680|0.54%|98.69%|
|heldout|fallback|30/30|11,901,243|8,541,060|8,541,060|7,899,978|8,444,832|8,501,940|8,511,750|8,511,750|29,310|0.35%|99.13%|
|heldout|recovery|29/29|12,009,920|8,632,305|8,632,305|8,026,092|8,562,325|8,599,215|8,608,575|8,608,575|23,730|0.28%|99.30%|
|stress|busy|30/30|9,784,537|6,418,909|6,418,909|5,920,459|6,370,643|6,388,351|6,396,691|6,396,691|22,218|0.35%|99.34%|
|stress|late|27/28|Unknown|Unknown|5,468,156|5,049,516|5,425,750|5,438,735|5,447,765|Partial 5,447,765|Partial 20,391|Partial 0.38%|—|
|challenge_a|busy|30/30|11,470,354|8,765,791|8,765,791|8,270,580|8,716,198|8,740,301|8,748,731|8,748,731|17,060|0.20%|99.37%|
|challenge_a|late|27/28|Unknown|Unknown|7,532,236|7,094,820|7,479,150|7,498,919|7,506,365|Partial 7,506,365|Partial 25,871|Partial 0.35%|—|
|challenge_b|busy|30/30|11,802,402|8,687,321|8,687,321|7,970,192|8,627,448|8,657,406|8,665,926|8,665,926|21,395|0.25%|99.31%|
|challenge_b|late|27/28|Unknown|Unknown|7,374,903|6,793,433|7,319,313|7,334,898|7,342,728|Partial 7,342,728|Partial 32,175|Partial 0.44%|—|
|challenge_c|busy|30/30|13,427,612|9,228,924|9,228,924|8,820,203|9,147,951|9,178,770|9,191,064|9,191,064|37,860|0.42%|99.10%|
|challenge_c|late|27/28|Unknown|Unknown|7,890,779|7,537,695|7,818,594|7,840,729|7,851,554|Partial 7,851,554|Partial 39,225|Partial 0.50%|—|
|challenge_d|busy|30/30|11,831,516|8,832,108|8,832,108|8,033,089|8,764,848|8,794,942|8,805,963|8,805,963|26,145|0.30%|99.13%|
|challenge_d|late|27/28|Unknown|Unknown|6,838,026|6,225,004|6,751,180|6,799,433|6,810,368|Partial 6,810,368|Partial 27,658|Partial 0.41%|—|

Checked certificate set · SHA-256 `04bc2c555bf2977596aeed402c3c1ba519aa58e764b9d9ed365a5c73bb4fd051`

The gap limit divides the possible improvement by the checked bound and rounds upward to 0.01 percentage point. Whole-fleet columns stay unknown when a finish or tariff is missing. Repeated snapshots overlap. Do not add the differences.

The [proof and commands](FLEET_SEARCH.md#independent-offline-gap-check) describe a relaxation of the common trade. The checked bound takes the strongest of four necessary conditions. The original resource bound and integer price certificate are supplemented by backward proofs of the best common-trade order and an ordering bound that includes final-slot precedence and inspection limits. The buffered ranking estimate is excluded. An exact result in the relaxation does not imply a feasible assignment. This analysis runs after measurement and cannot change the selected schedule, first display, forecast times or acceptance decision.

Recheck all rows with `python forward_quality.py | cmp - FORWARD_QUALITY.md`. Each `prices-*.json` in [the evidence folder](evidence/forward) binds the complete dates, priced names, source and forecast revisions to this particular experiment.
