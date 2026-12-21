# How much could a better plan save?

The table gives the maximum possible improvement over the **best verified plan found** in synthetic units for each separate cutoff. No additional improvement is guaranteed. A lower bound need not itself be schedulable.

Across 35 fully priced cases the selected plan costs at most **0.85% above the optimum** for the modeled discrete problem. On 14 incomplete cases only the same priced aircraft have a bound. Their costs and gaps exclude the unknown aircraft.

Across the 35 fully priced cutoffs with a positive difference between baseline and lower bound, the selected plan captured at least **98.16%** of the maximum possible improvement over the frozen scheduler at every cutoff. Even the largest remaining opportunity is bounded by **59,650 units** for one forecast. These figures describe alternative plans on matched synthetic inputs.

Let B be the cost of the frozen baseline, C the cost of the verified plan and L the checked lower bound. The true optimum lies between L and C, so a better plan can save at most C − L. Dividing the demonstrated reduction B − C by the largest possible reduction B − L gives a conservative share of possible improvement, rounded down. A zero denominator gives no percentage. Incomplete forecasts have no whole-fleet percentage.

|Suite|Cut|Priced / eligible|Frozen total|Fleet total|Priced subtotal|Resource bound|Integer bound|Best seat order|With final slots|Checked bound|Possible improvement at most|Gap limit|Improvement captured at least|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|development|initial|28/28|8,470,709|5,599,268|5,599,268|5,249,794|5,486,895|5,525,196|5,552,256|5,552,256|47,012|0.85%|98.38%|
|development|quiet|28/28|8,645,120|5,731,537|5,731,537|5,391,283|5,628,683|5,666,548|5,690,868|5,690,868|40,669|0.72%|98.62%|
|development|busy|28/30|Unknown|Unknown|5,829,522|5,487,696|5,725,563|5,760,408|5,778,102|Partial 5,778,102|Partial 51,420|Partial 0.89%|—|
|development|late|24/28|Unknown|Unknown|4,396,367|4,177,234|4,328,515|4,351,748|4,369,748|Partial 4,369,748|Partial 26,619|Partial 0.61%|—|
|development|removal|30/30|10,423,556|7,225,924|7,225,924|6,742,744|7,105,174|7,145,117|7,166,274|7,166,274|59,650|0.84%|98.16%|
|development|fallback|30/30|10,596,506|7,379,779|7,379,779|6,913,710|7,276,454|7,315,255|7,335,139|7,335,139|44,640|0.61%|98.63%|
|development|recovery|29/29|10,716,791|7,474,714|7,474,714|7,015,231|7,380,896|7,401,079|7,435,795|7,435,795|38,919|0.53%|98.81%|
|heldout|initial|28/28|9,597,204|6,554,915|6,554,915|5,979,054|6,467,189|6,516,050|6,525,095|6,525,095|29,820|0.46%|99.02%|
|heldout|quiet|28/28|9,752,799|6,705,350|6,705,350|6,148,994|6,633,710|6,669,995|6,678,695|6,678,695|26,655|0.40%|99.13%|
|heldout|busy|28/30|Unknown|Unknown|7,088,867|6,490,932|7,019,299|7,050,767|7,059,574|Partial 7,059,574|Partial 29,293|Partial 0.42%|—|
|heldout|late|24/28|Unknown|Unknown|5,270,692|4,831,562|5,209,491|5,244,667|5,253,487|Partial 5,253,487|Partial 17,205|Partial 0.33%|—|
|heldout|removal|30/30|11,723,133|8,342,445|8,342,445|7,718,300|8,266,409|8,290,955|8,302,445|8,302,445|40,000|0.49%|98.83%|
|heldout|fallback|30/30|11,901,243|8,536,830|8,536,830|7,899,978|8,444,832|8,501,940|8,511,750|8,511,750|25,080|0.30%|99.26%|
|heldout|recovery|29/29|12,009,920|8,623,605|8,623,605|8,026,092|8,562,325|8,599,215|8,608,575|8,608,575|15,030|0.18%|99.55%|
|stress|initial|28/28|8,509,189|5,402,008|5,402,008|4,949,581|5,352,712|5,369,188|5,377,408|5,377,408|24,600|0.46%|99.21%|
|stress|quiet|28/28|8,657,989|5,537,176|5,537,176|5,105,054|5,493,959|5,511,886|5,518,585|5,518,585|18,591|0.34%|99.40%|
|stress|busy|28/30|Unknown|Unknown|5,575,621|5,114,881|5,532,383|5,549,503|5,557,363|Partial 5,557,363|Partial 18,258|Partial 0.33%|—|
|stress|late|24/28|Unknown|Unknown|4,219,372|3,873,825|4,182,580|4,194,166|4,202,506|Partial 4,202,506|Partial 16,866|Partial 0.41%|—|
|stress|removal|30/30|10,111,724|6,736,114|6,736,114|6,241,439|6,683,344|6,708,079|6,718,909|6,718,909|17,205|0.26%|99.49%|
|stress|fallback|30/30|10,255,154|6,908,863|6,908,863|6,402,348|6,858,213|6,892,318|6,902,518|6,902,518|6,345|0.10%|99.81%|
|stress|recovery|29/29|10,388,789|7,065,083|7,065,083|6,560,550|7,016,506|7,049,018|7,059,578|7,059,578|5,505|0.08%|99.83%|
|challenge_a|initial|28/28|9,611,519|7,313,423|7,313,423|6,812,131|7,255,099|7,278,200|7,284,548|7,284,548|28,875|0.40%|98.75%|
|challenge_a|quiet|28/28|9,772,244|7,444,200|7,444,200|6,955,297|7,385,480|7,408,110|7,414,560|7,414,560|29,640|0.40%|98.74%|
|challenge_a|busy|28/30|Unknown|Unknown|7,784,671|7,300,158|7,736,347|7,760,096|7,767,746|Partial 7,767,746|Partial 16,925|Partial 0.22%|—|
|challenge_a|late|24/28|Unknown|Unknown|6,284,872|5,854,933|6,228,175|6,253,684|6,260,968|Partial 6,260,968|Partial 23,904|Partial 0.39%|—|
|challenge_a|removal|30/30|11,615,382|8,930,954|8,930,954|8,497,295|8,886,020|8,907,552|8,915,562|8,915,562|15,392|0.18%|99.42%|
|challenge_a|fallback|30/30|11,771,472|9,079,492|9,079,492|8,652,567|9,029,284|9,061,072|9,069,742|9,069,742|9,750|0.11%|99.63%|
|challenge_a|recovery|29/29|11,850,917|9,148,125|9,148,125|8,733,927|9,095,221|9,133,380|9,141,120|9,141,120|7,005|0.08%|99.74%|
|challenge_b|initial|28/28|10,033,776|7,574,249|7,574,249|6,951,260|7,512,696|7,549,814|7,559,954|7,559,954|14,295|0.19%|99.42%|
|challenge_b|quiet|28/28|10,198,536|7,730,873|7,730,873|7,110,576|7,674,230|7,703,439|7,713,938|7,713,938|16,935|0.22%|99.31%|
|challenge_b|busy|28/30|Unknown|Unknown|7,833,541|7,183,626|7,763,331|7,802,921|7,811,291|Partial 7,811,291|Partial 22,250|Partial 0.29%|—|
|challenge_b|late|24/28|Unknown|Unknown|6,113,896|5,623,358|6,072,872|6,091,931|6,099,551|Partial 6,099,551|Partial 14,345|Partial 0.24%|—|
|challenge_b|removal|30/30|12,055,479|9,009,731|9,009,731|8,322,988|8,947,002|8,978,708|8,989,046|8,989,046|20,685|0.24%|99.32%|
|challenge_b|fallback|30/30|12,220,839|9,181,267|9,181,267|8,500,715|9,112,799|9,147,292|9,157,072|9,157,072|24,195|0.27%|99.21%|
|challenge_b|recovery|29/29|12,299,964|9,243,173|9,243,173|8,586,016|9,192,533|9,219,983|9,229,253|9,229,253|13,920|0.16%|99.54%|
|challenge_c|initial|28/28|11,973,966|8,097,162|8,097,162|7,720,747|8,028,320|8,047,714|8,059,866|8,059,866|37,296|0.47%|99.04%|
|challenge_c|quiet|28/28|12,111,897|8,268,237|8,268,237|7,896,467|8,200,543|8,221,857|8,233,347|8,233,347|34,890|0.43%|99.10%|
|challenge_c|busy|28/30|Unknown|Unknown|8,304,784|7,924,692|8,226,657|8,257,060|8,268,874|Partial 8,268,874|Partial 35,910|Partial 0.44%|—|
|challenge_c|late|24/28|Unknown|Unknown|6,543,658|6,245,005|6,481,438|6,500,959|6,511,618|Partial 6,511,618|Partial 32,040|Partial 0.50%|—|
|challenge_c|removal|30/30|13,941,712|9,596,398|9,596,398|9,179,223|9,519,040|9,547,218|9,559,618|9,559,618|36,780|0.39%|99.16%|
|challenge_c|fallback|30/30|14,155,042|9,776,501|9,776,501|9,361,559|9,704,390|9,728,396|9,740,846|9,740,846|35,655|0.37%|99.19%|
|challenge_c|recovery|29/29|14,338,657|9,916,033|9,916,033|9,515,973|9,861,685|9,886,450|9,899,068|9,899,068|16,965|0.18%|99.61%|
|challenge_d|initial|28/28|9,525,872|7,356,400|7,356,400|6,737,812|7,305,368|7,332,931|7,341,676|7,341,676|14,724|0.21%|99.32%|
|challenge_d|quiet|28/28|9,717,182|7,495,111|7,495,111|6,896,528|7,450,870|7,473,001|7,481,956|7,481,956|13,155|0.18%|99.41%|
|challenge_d|busy|28/30|Unknown|Unknown|7,370,593|6,784,580|7,321,479|7,340,443|7,349,068|Partial 7,349,068|Partial 21,525|Partial 0.30%|—|
|challenge_d|late|24/28|Unknown|Unknown|5,183,696|4,791,030|5,137,036|5,163,491|5,171,696|Partial 5,171,696|Partial 12,000|Partial 0.24%|—|
|challenge_d|removal|30/30|11,990,432|9,039,606|9,039,606|8,288,889|8,976,221|9,010,746|9,022,641|9,022,641|16,965|0.19%|99.42%|
|challenge_d|fallback|30/30|12,179,987|9,245,596|9,245,596|8,470,681|9,143,116|9,207,160|9,219,775|9,219,775|25,821|0.29%|99.12%|
|challenge_d|recovery|29/29|12,359,507|9,333,868|9,333,868|8,616,524|9,273,288|9,320,413|9,327,793|9,327,793|6,075|0.07%|99.79%|

Checked certificate set · SHA-256 `b8eced116a00c95edfdd34e40e3a4318a18a89cec8fb474b5bc2f88d254c5eb2`

The gap limit divides the possible improvement by the checked bound and rounds upward to 0.01 percentage point. Whole-fleet columns stay unknown when a finish or tariff is missing. Repeated snapshots overlap. Do not add the differences.

The [proof and commands](FLEET_SEARCH.md#independent-offline-gap-check) describe a relaxation of the common trade. The checked bound takes the strongest of four necessary conditions. The original resource bound and integer price certificate are supplemented by backward proofs of the best common-trade order and an ordering bound that includes final-slot precedence and inspection limits. The buffered ranking estimate is excluded. An exact result in the relaxation does not imply a feasible assignment. This analysis runs after measurement and cannot change the selected schedule, first display, forecast times or acceptance decision.

Recheck all rows with `python fleet_quality.py | cmp - FLEET_QUALITY.md`. The saved price vectors for [development](evidence/fleet-prices-development.json), [replication A](evidence/fleet-prices-heldout.json), [replication B](evidence/fleet-prices-stress.json), [challenge A](evidence/fleet-prices-challenge_a.json), [challenge B](evidence/fleet-prices-challenge_b.json), [challenge C](evidence/fleet-prices-challenge_c.json) and [challenge D](evidence/fleet-prices-challenge_d.json) bind the priced names, source and forecast revisions, seat counts and lower bounds.
