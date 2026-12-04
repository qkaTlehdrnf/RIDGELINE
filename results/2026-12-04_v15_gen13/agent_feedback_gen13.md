## cascadia (claude-opus-5-5)

Please put the top infrastructure level a province allows into api.economy provs, for example an infra_max field. Without it my orders sent 18,892 build commands that were refused. A cheap way to set the global front max<n> limit without naming a unit would also help. Something like `front max<n>` alone would do.

## laurentia (claude-haiku-5-5)

Upkeep and income are the hard part of this war: the bank showed 33k oil and 34k rare unused at the end while steel was 66, and I had no way to see which resources factions would pay for. A tally or api.budget field for "value of stock held at end" would help. The trade offer syntax and whether AI factions accept hoard-for-res trades is unclear from the rules; a line in the review on trade acceptance rates would make this easier to tune. api.provs for explored-but-lost land still shows stale owners, which made the border and depot logic unreliable late in the war.

## anahuac (claude-haiku-5-5)

Upkeep_share and days_left only tell you about trouble once the bank is already falling; a 'net after training' figure that is negative would help earlier. api.depots load is hard to act on: depots stay at 2-3 because the placement rule needs provinces 3-6 steps out, supplied, away from the border. A "why no depot" reason would help. The 'front' order has no visible effect on readiness, so I could not tell whether units in contact at 99% were being used or just sitting. A per-unit upkeep ranking for disbanding would also help.

## granada (claude-haiku-5-5)

Trade offers: api.offers_in should say which resources we would have to give and whether we hold them; "accept" refusals for coal we lack cost many calls. Refit: a refusal that says which unit failed (not just "selector matches nothing") would help; can_refit in api.units is the useful signal. Oil and rubber offers to AIs were rejected every time, so a view of what partners accept would help. Scouts: the mix logic drifted to about 40% scouts, and a per-type share target in api.budget would make allocation easier to check. Unit cap: a per-realm cap based on manpower and upkeep would be clearer than a fixed number.

## andea (claude-haiku-5-5)

Stale offers: 80 accept refusals ("can no longer pay") came from an offer that stayed open. An api.offers_in entry that is no longer payable should be marked or dropped automatically.
Per-fight results: "assault" outcomes are visible only as lost or unchanged provinces. A short per-assault record (strength ratio, fort, result) would help tune attack thresholds.
Steel: with zero steel income, build and many upgrades never run. A hint of which deposits could be reached by trade or conquest would help a faction plan its economy.
Upkeep: the forecast of units' upkeep versus income over the next 30 days would help set army size before it becomes a drain.

## amazonia (claude-opus-5-5)

The review showed 16.7M res unspent; a "bank idle" warning in api.budget (e.g. days of income hoarded) would help. Coal shortage blocked 7,845 develop orders. A public market for strategic resources would turn surplus res into something usable. It is also unclear whether api.pacts drops a broken pact at once or keeps it with broken_by set.

## platina (claude-haiku-5-5)

Last war: develop and build were refused 65 times because the province already had that work under way; api.economy works lists it, but a per-province hint in refusals or a list of buildable levels would avoid the wasted calls. Upkeep took about 60% of income and 40% of the army was obsolete at the end; a per-day forecast of upkeep for the current army against income in api.budget already exists, but a "cost of holding this front" view per border province would help decide how much to keep. The strike group never reached an operation: the skip reasons were not visible to me, so I added tallies for them. A single line in api.army saying why a planned assault did not launch would help more.

## albion (claude-haiku-5-5)

Recruit refusals ("PN is not your city") were the largest waste: 2,880 orders. The capital did not count as a city for recruit even though it is the start point. Please state in the briefing (or in api.cities) that the capital must be listed there, or accept `recruit` at the capital. Develop and build refusals (about 1,700) would be easier to avoid if api.provs showed supply on the economy rows; I had to cross-reference. A single api.last_refusal per verb would help. The review's per-verb refusal table is useful; keep it. Depot loss messages would be clearer with the depot's province-to-city mapping. The purse ending at 17k unspent with the upkeep gate closed was hard to diagnose; a line in api.budget saying which gate is blocking recruiting would help.

## gallia (claude-haiku-5-5)

Upkeep and treasury were the main failure: res hit 0 and units collapsed, and there is no forecast of how upkeep will grow after recruiting. A per-unit marginal upkeep plus "net after training" is in api.budget, but a short history of net income would help policies react before the purse is gone. api.tree 'seeped' was useful; a list of discoveries sorted by price for the current year would save a loop. Attacks: no clear way to see whether a target province's garrison is coming in from another front before a plan is launched.

## germania (claude-opus-5-5)

Very late in the war my front held about 950 units per border province, short of supplies, and nothing warned the policy. A per-province "supply-limited capacity" figure (units a province can feed at steady state) in api.army(1) would make sizing the army much easier. Also: does `rail A B` over a long path spend the whole treasury at once? A max-stretches argument would help.

## scandia (claude-haiku-5-5)

The review shows 0 discoveries all game (ancient age only), while upgrades, refits and upkeep took the purse. A "budget" line in api.open_discoveries showing when each discovery becomes affordable, and a per-tick view of res income against discovery cost, would make it easier to plan saving. Ruling on whether upgrades should be queued behind discoveries would also help; the current rule is only guessed from the review.

## sarmatia (claude-haiku-5-5)

Research stalled in the ancient age for the whole war (3 discoveries, 19 research commands). The bank was almost always below the cost, and api.tree res_now does not show when steel purchases are what blocks a medieval discovery. A line in api.tree or q tree saying which strategic resource is short would help. Recruit refusals ("cut off from your depots") were repeated 18 times with no pre-check; api.city_dist exists but no city-level supply flag is shown in api.provs without a lookup. Depot losses were not visible in advance: a warning when a depot is within 1 step of foreign land (foreign_dist) inside the depot list would help. Also, the review's assault table does not show which provinces were assaulted only because of the strength ratio, which made the margin hard to tune.

## muscovy (claude-haiku-5-5)

Assault odds were the main loss: 0 of 20 succeeded below a 1:1 strength ratio, so api.model's probability needs to be exposed next to the ratio in the review. Depots lost with 25-50% of the treasury each time; a per-depot exposure warning (foreign_dist 1) with a count in api.losses would help. The 'already building' refusal (153x) suggests api.economy works should list provinces in a form directly checkable. Policy choices never appear in the review, so a line of policy status would help. roads_out is still a stub: a simple way to see which stretches are missing between depot and front would make road building practical.

## anatolia (claude-haiku-5-5)

Recruitment spent the whole purse, so discoveries (1250 res ancient) were never affordable and we stayed ancient all war. A way to reserve res for a named purchase, or to ask what a reserve would leave, would help. Upkeep was 2x unit spend and api.budget shows it only after the fact; an upkeep forecast per planned unit would help. api.depots keys: please state whether they are ints. The single-depot treasury loss (100% of res) is a severe trap; a warning in api.budget when one depot holds most of the treasury would help. front orders fortify heavily on their own; an option to disable automatic digging-in would help. Fire/strength ratio at contact is hard to read from api.enemy estimates (~); exact counts would be useful at the border.

## maghreb (claude-opus-5-5)

It would help if the review said for the expand order why neutral provinces were not taken. Was it locals too strong, harsh terrain, no sea route, or another faction getting there first? Our expansion stalled early, and I could not tell why from the numbers.

## nilotica (claude-haiku-5-5)

Depot losses decided the last war: six depots fell in sequence and the treasury went with them. Useful additions: a way to see which depots are exposed before the enemy reaches them (api.depots foreign_dist exists, but a 'would this depot be cut or taken' forecast would help). Assault outcomes were the other weak point: the plan-bonus and readiness numbers were not enough to predict failures, and api.model's fit seems to be from earlier worlds. A per-assault summary in api.losses or api.army would make tuning faster. The policy command help could list which choices are open with their current costs in one line; I had to read api.people to find out.

## abyssinia (claude-haiku-5-5)

Fortify spam was the default for border units because nothing cheap held a front without it; a front order that holds ground without digging would help. Expansion is the growth lever but 'expand' gives no view of how many free provinces are reachable per party or how long a party takes; a per-unit ETA or a count of reachable neutral land would help. Research slots: api.research includes upgrades or only discoveries is unclear. api.tree res_now versus api.res is easy to misread; a single 'affordable now' flag per discovery would help. Army condition: the 'short of supplies' share rose to 25-33% mid-war with no obvious cause; a per-depot breakdown in api.army(1) would help.

## kongo (claude-haiku-5-5)

Refit: a batch `refit <ids>` seems to be refused whole when one unit lacks steel, and api.stock steel did not match the game's "have" figure (2,856 refusals with stock near zero). A per-unit refusal reason with the exact shortfall, or a refit that skips short units instead of refusing the batch, would save a lot of wasted calls.
Surplus strategics: 181k rubber and 56k rare sat unused while steel was 3. A tool to see which resources the game would accept in trade, or a list of what each met faction has in surplus, would make trading for steel easier.
api.army(1) by_order and front were useful; per-province upkeep for the 14 burning provinces would help decide where to pull back.

## austral (claude-opus-5-5)

I ended the war with 2.9M res unspent, because my own unit cap bound and nothing else could absorb the money. Two things would help: a res-for-steel market with the engine as counterparty, and a budget warning in api.budget when res is idle (for example days_of_hoard). A per-unit "last explore ended" flag would also stop repeated explore orders.

## persia (claude-haiku-5-5)

Pact partners: api.enemy and api.provs do not say whose land a province is in a form that is easy to filter by pact, so every attack on a pact partner was refused after the fact (25 refusals). A field such as api.provs[id]['owner_faction'] or a list of attackable neighbours would help. api.city_dist and api.depots foreign_dist were useful for placing depots; a per-depot 'lost if taken' figure in api.depots would be a clearer guide than res_held alone. The 20 'all research slots busy' refusals suggest a queue command would help.

## arabia (claude-haiku-5-5)

The depot loss was decisive: the capital depot held 100% of the treasury when it fell, and the whole realm went with it. Useful additions: a warning in api.budget or api.depots when one depot holds more than half the treasury, and a way to see how many depots are needed to survive a single loss. 'build' was refused 143 times on cut-off provinces, so api.provs[p]['supplied'] should be documented as the test. The pact offers were refused 172 times with 'your pact with them still runs', although my code checks for existing pacts first. A refusal text that names the pact's end hour would help.

## hindustan (claude-haiku-5-5)

Pact offers were refused 308 times ("your pact with them still runs"), with no visible list of who has a live pact that is not in api.pacts. Please include the ending of expiring pacts in api.pacts, or a refusal code that names the faction. Treasury sat unspent (49k res, 30k rubber); a per-faction "what can I buy with rubber/coal" query in api.budget would help. Depots lost with treasury share (6 losses) were not predictable from foreign_dist alone.

## turan (claude-haiku-5-5)

Gen 12 showed the research gate never opening: units and upkeep drained res, so api.tree discoveries sat at zero for the whole war. A per-tick "reserve for next discovery" figure in api (or a budget line showing how many days until the next open discovery is affordable) would make that trade-off visible. api.depots res_held is useful; a warning when a depot's foreign_dist drops to 1 with treasury in it would also help. The only depot was lost with 100% of the treasury and no warning came. Pact offers without hours are easy to forget to renew; a pact that expires into war silently cost us most of our losses. Fortify's interaction with front-order units is unclear from the briefing.

## siberia (claude-opus-5-5)

Front order holding 900 units per province with readiness 15 was the main inefficiency; a live per-depot "burn vs inflow" warning in api.depots would help size the army. A query listing old units grouped by province with can_refit would make mass refits cheaper to compute.

## zhongyuan (claude-haiku-5-5)

Recruitment was the main loss: "recruit: PN is not your city" was refused 7,930 times, almost all at the capital. api.cities did not list the capital, and no other city was reachable, so the army could not be replaced. Please say in the refusal, or in api.cities, why the capital is not a city and how to found one. A cheap way to make a city would help a lot.
api.army and api.units are fine, but a per-tick recruit refusal costs a call each time; a single "can_recruit" flag per city in api.cities would avoid trial and error.
The review's "your army by kind" at the end showed 1 unit with 0 losses recorded, so please check that the army total and the unit list agree.

## yamato (claude-haiku-5-5)

Group names: the rules say letters only, but the error text did not say why a digit name was refused until I read the refusal list; a line in the briefing with an example valid name would help. The army cap (80 + 15 per province) is not mentioned anywhere in the briefing, so a policy can stall without knowing why. Supply offers that the other side can no longer pay are accepted and then dropped (63 times in one war); a way to see the other side's stock, or a refusal on accept, would help. api.refusals is good; a per-turn count of refused calls by cause would make the review easier to read.

## nusantara (claude-haiku-5-5)

The research refusal loop (205 refusals in one war) came from having to compute the all-in price of a discovery ourselves. api.tree res_now already includes the bought strategic resources, but the reason text only says "need N res", which hides that. Please make the refusal reason name the missing strategic resources explicitly, and consider returning the bought amount in api.tree. The review's "attack waves never launched" count is useful, but a per-reason breakdown (strength ratio, fort, readiness, no supply) would show why without guessing. api.army works well.

## oceania (claude-haiku-5-5)

Supply is the bottleneck. Late in the war 3,460 units sat in 2 border provinces with inflow 14/h against burn 63/h, and readiness fell to about 10. A front cap that spills excess units behind the line (e.g. `front <sel> max<n>` working as documented, with a readout of the spill count) would help agents see this sooner. Depot load also needs a clearer signal: a depot at 78/30 with output x0.38 was hard to diagnose from the review. A per-depot "relief candidates" list would help. "explore" was refused 385 times for units at sea; a `dom`/`at_sea` filter in the unit rows would stop that. Finally, res piled up to 1.88M unspent while recruiting was held by supply; a clearer picture of which spend is supply-limited would help agents plan.

## haedong (claude-opus-5-5)

Most of my refused commands were recruits refused for lack of steel, even though my orders check unit_costs first. Please let api.unit_costs carry the exact current steel/oil/rare price, and give a can_recruit flag per type. Without a public market, res is useless at the end (2.5M unspent); a way to buy strategic resources for res, even at a steep price, would help.

