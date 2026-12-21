> Historical three-method study at [4a54e92](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/README.md). Use that revision for all commands. The [current decision](../../FLEET_DECISION.md) is separate.

# How much could a better plan save?

The table gives the maximum possible improvement over the **best verified plan found** in synthetic units for each separate cutoff. No additional improvement is guaranteed. A lower bound need not itself be schedulable.

Across 15 fully priced cases the selected plan costs at most **7.90% above the optimum** for the modeled discrete problem. On 6 incomplete cases only the same priced aircraft have a bound. Their costs and gaps exclude the unknown aircraft.

|Suite|Cut|Priced / eligible|Fleet total|Priced subtotal|Original bound|Checked bound|Possible improvement at most|Gap limit|
|---|---|---:|---:|---:|---:|---:|---:|---:|
|development|initial|28/28|5,628,968|5,628,968|5,249,794|5,486,895|142,073|2.59%|
|development|quiet|28/28|5,755,693|5,755,693|5,391,283|5,628,683|127,010|2.26%|
|development|busy|28/30|Unknown|5,855,178|5,487,696|Partial 5,725,563|Partial 129,615|Partial 2.27%|
|development|late|24/28|Unknown|4,426,542|4,177,234|Partial 4,328,515|Partial 98,027|Partial 2.27%|
|development|removal|30/30|7,257,418|7,257,418|6,742,744|7,105,174|152,244|2.15%|
|development|fallback|30/30|7,426,474|7,426,474|6,913,710|7,276,454|150,020|2.07%|
|development|recovery|29/29|7,533,235|7,533,235|7,015,231|7,380,896|152,339|2.07%|
|heldout|initial|28/28|6,978,027|6,978,027|5,979,054|6,467,189|510,838|7.90%|
|heldout|quiet|28/28|7,140,429|7,140,429|6,148,994|6,633,710|506,719|7.64%|
|heldout|busy|28/30|Unknown|7,599,075|6,490,932|Partial 7,019,299|Partial 579,776|Partial 8.26%|
|heldout|late|24/28|Unknown|5,590,581|4,831,562|Partial 5,209,491|Partial 381,090|Partial 7.32%|
|heldout|removal|30/30|8,852,434|8,852,434|7,718,300|8,266,409|586,025|7.09%|
|heldout|fallback|30/30|9,042,984|9,042,984|7,899,978|8,444,832|598,152|7.09%|
|heldout|recovery|29/29|9,153,874|9,153,874|8,026,092|8,562,325|591,549|6.91%|
|stress|initial|28/28|5,610,780|5,610,780|4,949,581|5,352,712|258,068|4.83%|
|stress|quiet|28/28|5,541,301|5,541,301|5,105,054|5,493,959|47,342|0.87%|
|stress|busy|28/30|Unknown|5,584,975|5,114,881|Partial 5,532,383|Partial 52,592|Partial 0.96%|
|stress|late|24/28|Unknown|4,485,624|3,873,825|Partial 4,182,580|Partial 303,044|Partial 7.25%|
|stress|removal|30/30|6,769,693|6,769,693|6,241,439|6,683,344|86,349|1.30%|
|stress|fallback|30/30|6,929,557|6,929,557|6,402,348|6,858,213|71,344|1.05%|
|stress|recovery|29/29|7,069,745|7,069,745|6,560,550|7,016,506|53,239|0.76%|

The last column divides the possible improvement by the checked bound and rounds upward to 0.01 percentage point. Whole-fleet columns stay unknown when a finish or tariff is missing. Repeated snapshots overlap. Do not add the differences.

The [proof and commands](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/FLEET_SEARCH.md#independent-offline-gap-check) describe a relaxation of the common trade. The checked bound takes the stronger of the original cycle bound and a second certificate with exact integer arithmetic. This analysis runs after measurement and cannot change the selected schedule, first display, forecast times or acceptance decision.

Recheck all rows with `python fleet_quality.py | cmp - FLEET_QUALITY.md`. The saved price vectors for [development](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/evidence/fleet-prices-development.json), [held-out A](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/evidence/fleet-prices-heldout.json) and [held-out B](https://github.com/JaredVogler2/FOCUS_FGI_astra6.3/blob/4a54e92ab1c9639cca416777ac4fea8dc2eae9a7/evidence/fleet-prices-stress.json) bind the priced names, source and forecast revisions, seat counts and lower bounds.
