# How much could a better plan save?

The table gives the maximum possible improvement over the **best verified plan found** in synthetic units for each separate cutoff. No additional improvement is guaranteed. A lower bound need not itself be schedulable.

Across 25 fully priced cases the selected plan costs at most **1.25% above the optimum** for the modeled discrete problem. On 10 incomplete cases only the same priced aircraft have a bound. Their costs and gaps exclude the unknown aircraft.

|Suite|Cut|Priced / eligible|Fleet total|Priced subtotal|Resource bound|Integer bound|Best seat order|With final slots|Checked bound|Possible improvement at most|Gap limit|
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|development|initial|28/28|5,621,108|5,621,108|5,249,794|5,486,895|5,525,196|5,552,256|5,552,256|68,852|1.25%|
|development|quiet|28/28|5,754,409|5,754,409|5,391,283|5,628,683|5,666,548|5,690,868|5,690,868|63,541|1.12%|
|development|busy|28/30|Unknown|5,852,409|5,487,696|5,725,563|5,760,408|5,778,102|Partial 5,778,102|Partial 74,307|Partial 1.29%|
|development|late|24/28|Unknown|4,417,272|4,177,234|4,328,515|4,351,748|4,369,748|Partial 4,369,748|Partial 47,524|Partial 1.09%|
|development|removal|30/30|7,250,824|7,250,824|6,742,744|7,105,174|7,145,117|7,166,274|7,166,274|84,550|1.18%|
|development|fallback|30/30|7,405,744|7,405,744|6,913,710|7,276,454|7,315,255|7,335,139|7,335,139|70,605|0.97%|
|development|recovery|29/29|7,519,054|7,519,054|7,015,231|7,380,896|7,401,079|7,435,795|7,435,795|83,259|1.12%|
|heldout|initial|28/28|6,563,720|6,563,720|5,979,054|6,467,189|6,516,050|6,525,095|6,525,095|38,625|0.60%|
|heldout|quiet|28/28|6,717,800|6,717,800|6,148,994|6,633,710|6,669,995|6,678,695|6,678,695|39,105|0.59%|
|heldout|busy|28/30|Unknown|7,104,947|6,490,932|7,019,299|7,050,767|7,059,574|Partial 7,059,574|Partial 45,373|Partial 0.65%|
|heldout|late|24/28|Unknown|5,284,438|4,831,562|5,209,491|5,244,667|5,253,487|Partial 5,253,487|Partial 30,951|Partial 0.59%|
|heldout|removal|30/30|8,361,345|8,361,345|7,718,300|8,266,409|8,290,955|8,302,445|8,302,445|58,900|0.71%|
|heldout|fallback|30/30|8,556,375|8,556,375|7,899,978|8,444,832|8,501,940|8,511,750|8,511,750|44,625|0.53%|
|heldout|recovery|29/29|8,644,875|8,644,875|8,026,092|8,562,325|8,599,215|8,608,575|8,608,575|36,300|0.43%|
|stress|initial|28/28|5,405,878|5,405,878|4,949,581|5,352,712|5,369,188|5,377,408|5,377,408|28,470|0.53%|
|stress|quiet|28/28|5,541,301|5,541,301|5,105,054|5,493,959|5,511,886|5,518,585|5,518,585|22,716|0.42%|
|stress|busy|28/30|Unknown|5,579,326|5,114,881|5,532,383|5,549,503|5,557,363|Partial 5,557,363|Partial 21,963|Partial 0.40%|
|stress|late|24/28|Unknown|4,221,292|3,873,825|4,182,580|4,194,166|4,202,506|Partial 4,202,506|Partial 18,786|Partial 0.45%|
|stress|removal|30/30|6,739,159|6,739,159|6,241,439|6,683,344|6,708,079|6,718,909|6,718,909|20,250|0.31%|
|stress|fallback|30/30|6,911,068|6,911,068|6,402,348|6,858,213|6,892,318|6,902,518|6,902,518|8,550|0.13%|
|stress|recovery|29/29|7,066,280|7,066,280|6,560,550|7,016,506|7,049,018|7,059,578|7,059,578|6,702|0.10%|
|challenge_a|initial|28/28|7,320,353|7,320,353|6,812,131|7,255,099|7,278,200|7,284,548|7,284,548|35,805|0.50%|
|challenge_a|quiet|28/28|7,445,010|7,445,010|6,955,297|7,385,480|7,408,110|7,414,560|7,414,560|30,450|0.42%|
|challenge_a|busy|28/30|Unknown|7,784,926|7,300,158|7,736,347|7,760,096|7,767,746|Partial 7,767,746|Partial 17,180|Partial 0.23%|
|challenge_a|late|24/28|Unknown|6,288,592|5,854,933|6,228,175|6,253,684|6,260,968|Partial 6,260,968|Partial 27,624|Partial 0.45%|
|challenge_a|removal|30/30|8,939,549|8,939,549|8,497,295|8,886,020|8,907,552|8,915,562|8,915,562|23,987|0.27%|
|challenge_a|fallback|30/30|9,084,727|9,084,727|8,652,567|9,029,284|9,061,072|9,069,742|9,069,742|14,985|0.17%|
|challenge_a|recovery|29/29|9,151,230|9,151,230|8,733,927|9,095,221|9,133,380|9,141,120|9,141,120|10,110|0.12%|
|challenge_b|initial|28/28|7,578,089|7,578,089|6,951,260|7,512,696|7,549,814|7,559,954|7,559,954|18,135|0.24%|
|challenge_b|quiet|28/28|7,736,528|7,736,528|7,110,576|7,674,230|7,703,439|7,713,938|7,713,938|22,590|0.30%|
|challenge_b|busy|28/30|Unknown|7,835,926|7,183,626|7,763,331|7,802,921|7,811,291|Partial 7,811,291|Partial 24,635|Partial 0.32%|
|challenge_b|late|24/28|Unknown|6,117,871|5,623,358|6,072,872|6,091,931|6,099,551|Partial 6,099,551|Partial 18,320|Partial 0.31%|
|challenge_b|removal|30/30|9,015,251|9,015,251|8,322,988|8,947,002|8,978,708|8,989,046|8,989,046|26,205|0.30%|
|challenge_b|fallback|30/30|9,186,391|9,186,391|8,500,715|9,112,799|9,147,292|9,157,072|9,157,072|29,319|0.33%|
|challenge_b|recovery|29/29|9,255,068|9,255,068|8,586,016|9,192,533|9,219,983|9,229,253|9,229,253|25,815|0.28%|

The last column divides the possible improvement by the checked bound and rounds upward to 0.01 percentage point. Whole-fleet columns stay unknown when a finish or tariff is missing. Repeated snapshots overlap. Do not add the differences.

The [proof and commands](FLEET_SEARCH.md#independent-offline-gap-check) describe a relaxation of the common trade. The checked bound takes the strongest of four necessary conditions. The original resource bound and integer price certificate are supplemented by backward proofs of the best common-trade order and an ordering bound that includes final-slot precedence and inspection limits. The buffered ranking estimate is excluded. An exact result in the relaxation does not imply a feasible assignment. This analysis runs after measurement and cannot change the selected schedule, first display, forecast times or acceptance decision.

Recheck all rows with `python fleet_quality.py | cmp - FLEET_QUALITY.md`. The saved price vectors for [development](evidence/fleet-prices-development.json), [replication A](evidence/fleet-prices-heldout.json), [replication B](evidence/fleet-prices-stress.json), [challenge A](evidence/fleet-prices-challenge_a.json) and [challenge B](evidence/fleet-prices-challenge_b.json) bind the priced names, source and forecast revisions, seat counts and lower bounds.
