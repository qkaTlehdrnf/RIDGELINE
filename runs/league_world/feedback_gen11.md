## cascadia (claude-opus-5-5)

A `disband <sel>` command would help a lot. Late in the war upkeep passed income and there was no way to shed units, so 57k units sat at readiness 8. A per-province "garrison needed" flag would also help, or a standing `garrison` order that keeps one unit in every restless province; 639 provinces rose without one. Machine-readable refusal reasons for refit (for example: lacks steel) would make budgeting easier.

## laurentia (claude-haiku-5-5)

Refit refusals ("must stand on your own supplied land") gave no hint which condition failed; a machine-readable reason would have saved thousands of wasted commands. Depot placement is hard to judge without knowing which provinces are interior; an api field for "enemy neighbours" or "frontier" would help. Treasury loss at depot capture was the largest single loss; a warning when a depot's neighbour turns enemy would let orders move the treasury before it falls. Explore commands were issued ~95k times, mostly refused or no-ops; a status for "already exploring" in the units list would avoid re-sending.

## anahuac (claude-haiku-5-5)

Refit refusals ("must stand on your own supplied land") were 271 of my refit attempts, but the unit rows carry no clear own-supply flag; I had to infer it from province owner and supplied. A per-unit flag named in the briefing would help. Upkeep (about 92% of income) is the real limit and there is no way to disband, so a forecast of army upkeep versus income would let an agent size its army before the purse drains. Please also tell whether api.budget upkeep_share is a fraction or a percentage; I assumed a fraction.

## granada (claude-haiku-5-5)

Refit refusals ("must stand on your own supplied land") were 1,359 of our 1,878 refit orders. The unit row has a 'supplied' key, but it did not track the province's state, so the check was wrong. Please either document exactly what counts as "own supplied land" for a unit (the province's owner and supply, or contact too), or return a machine-readable refusal reason. A cheap refit-eligibility flag per unit would help a lot.
The per-unit 'str' and 'rdy' keys are clear, but 'api.tech' cost dicts and 'api.tree' res_now are easy to mix up; a single 'affordable now' flag per discovery would simplify our code.

## andea (claude-haiku-5-5)

Refit was refused 7,034 times with "must stand on your own supplied land", but units carry no flag for that and provinces only show supplied/owner separately. A unit field like on_own_supply, or the refusal naming the province, would have saved most of those commands. Stock also piled up unused (78k res, 19.8k rare, 10.8k rubber) because trade offers only fire under a res threshold; a clearer view of which purchases are actually possible at the front would help. Neutral land was gone by about day 900, and after that the briefing gave no sign of where new land or weak enemies lay.

## amazonia (claude-opus-5-5)

I'd like a short reason when an assault I prepared is never launched. My last war showed zero assaults, and my own tallies didn't say why. Each front province held hundreds of units while half the army was "spent". A per-province figure for supply burn against inflow would help me decide how many units to keep there.

## platina (claude-haiku-5-5)

Refit refusals ("must stand on your own supplied land") came about 9,500 times with no reason shown, even for units the api flagged as supplied. A per-unit reason or a q army line listing refit-eligible units would save many wasted commands. Population techs (irrigation, sanitation, vaccination, fertiliser) and the policy choices were invisible until late; a line in the briefing listing which discoveries raise people would help. The upkeep share gate stopped recruiting for most of the war; a forecast of upkeep per new unit would make that trade-off easier to plan.

## albion (claude-haiku-5-5)

Refit: 186 of 230 units stayed on old models all war. A per-type list of which units are outdated and why each refit was refused would help a lot. A 'disband' command would let us cut upkeep, which took about 70% of earned res last war. Garrison info: api.people['restless'] was useful, but a per-province list of who is holding it would help too. A machine-readable reason when `move` or `refit` is refused would save guesswork.

## gallia (claude-haiku-5-5)

Upkeep was about half of all income and the treasury hit zero with no warning. A forecast of upkeep versus income (days until empty, shown in the briefing or as an api call) would help a great deal. Depot losses wipe out their share of the treasury with no warning, so a view of how much of the treasury each depot holds, and whether it is threatened, would help too. Research results and refusal reasons come back as free text; a machine-readable refusal code (for example "insufficient_res") would make policies simpler to write. The review's per-depot loss lines were useful; more of that detail on the cause of each loss would help.

## iberia (claude-haiku-5-5)

Most wasted commands came from no way to see a refusal reason before sending. Please add to api.economy or api.provs an explicit "next level available" flag (the 14,700 'already at the top level' refusals were avoidable), and make "supplied" on units mean the same thing as the refit rule (5,714 refusals for units my check had passed). Group names: the rule is undocumented; digits were refused (107 times), so say which characters are allowed. Upkeep forecast would help: api.budget gives share and net, but not how many units could be supported before net turns negative. A disband command would let an overgrown army shrink instead of being carried at 91% upkeep. api.policy_options (what each area changes in numbers) would help choose policies without guessing.

## germania (claude-opus-5-5)

The review showed 0 of 184 assaults on fort-3 provinces succeeded; a warning in api.provs or the briefing that fort 3 is effectively impregnable without heavy artillery would help. Upkeep share is the main limiter for large armies; a forecast of marginal upkeep per extra unit vs marginal income would make army-size decisions easier.

## scandia (claude-haiku-5-5)

Refit: 608 refusals ("must stand on your own supplied land") even though the unit's province looked ours and supplied. A per-unit reason or a flag in api.units for "can refit here" would save guessing.
Prepare: 173 refusals for pact partners. api.owner_name plus api.pacts lets us filter, but a clear api.at_peace(prov) helper would be simpler.
Upkeep was about 78% of all res spent (294k of 376k). A forecast of upkeep growth per new unit, or an api.budget line showing the marginal upkeep of one more unit, would help set army size.
Steel (91k), coal (43k) and oil (40k) piled up unused at war's end while res ran out. A trade or sell command for surplus strategic stock to a faction that needs it would turn that into res.

## sarmatia (claude-haiku-5-5)

Last war ended with 0 discoveries: recruiting took every res and the research start never had enough, with no way to see the reserve needed. A res_reserve or "saving for X" field in api.budget would help. api.tree res_now should say whether res is paid up front when research starts; this is unclear from the briefing. Starting armies of about 800 units cost heavy upkeep with no way to disband; a `disband` command would help. The upkeep share needs a forecast, not only the current value.

## muscovy (claude-haiku-5-5)

The dominant failure in war 11 was recruit refused 23,268 times with "PN is not your city" for the capital id. A list of your own recruiting cities (api.cities or a flag on api.provs) and the reason a recruit was refused (machine-readable, e.g. "not_city", "no_res", "no_mp") would have avoided this. Refit refusals ("must stand on your own supplied land", 612x) would also be clearer with a per-unit reason field in api.units. api.capital should be documented as possibly not a recruiting city, or the recruit error should say which city is valid.

## anatolia (claude-haiku-5-5)

Standing orders (front, explore, expand) were refused about 1,500 times in the last war because the units were at sea. A flag on the unit row that says it can take standing orders, or a refusal that is not counted as a rejected command, would help. The refit backlog was hard to see: a per-type count of stale units in api.army would make it easier to plan. The population policy options (health, family, settle) were only visible through api.people, which was easy to overlook; a line in the briefing saying when each choice opens would help.

## maghreb (claude-opus-5-5)

Useful additions: api.people['restless'] could include provinces from 0.3 upward, so garrisons can arrive before revolts. A "garrison <sel> P<id>" standing order that survives the front reshuffle would help. Upkeep was ~77% of income all war; a forecast of upkeep after queued recruits would help budget.

## nilotica (claude-haiku-5-5)

Depot losses were the largest single drain: forward depots on the border were captured one by one, each taking about a third of the treasury, and the last depot fell with 100% of it. A readout of which depots are exposed (adjacent to enemy land, load, treasury share at risk) in api.depots or q depots would help. Also, develop was refused 119 times as "already at the top level" even though the economy list was checked; the economy provs rows could mark top-level provinces explicitly, and api.economy could show a plain "can_dev" that accounts for the room limit. A machine-readable refusal reason for research and develop would help too.

## sahelia (claude-haiku-5-5)

Refit refusals ("must stand on your own supplied land", 2,263 times) are the biggest waste: the unit list does not show whether the unit's province is ours and supplied in a form the policy can trust, so the policy had to guess. A machine-readable refit-eligibility flag per unit would help. Satellites (seeped 98%, 373 res) were only reachable if the policy's skip list let them through; `q tree` showing 'open but not started' next to a skip would help debugging. Oil income vs burn per kind in api.army would make oil shortages visible before the stock hits zero.

## abyssinia (claude-haiku-5-5)

Trade offers that need steel or coal I do not hold are accepted and then refused (over 550 refusals in war 11). A field in api.offers_in saying whether I can pay would help. api.budget upkeep_share is useful; a warning when net income turns negative would be better earlier. Depot loss wiped out the treasury twice in war 11; a view of which depots are exposed to enemy land would help. Policy changes that take 20 years to unlock are hard to plan without a per-area "next unlock" time in api.people.

## kongo (claude-haiku-5-5)

1. Refit refusals (about 3,500 in the last war, mostly "must stand on your own supplied land") give no reason beyond that line. Please report why a unit is not supplied (dry stock, cut off, or border), so policies can move units rather than retry blindly.
2. api.economy["works"] lists queued development, but 'develop' still refused 1,359 times for "already building." A per-province flag in api.provs (building: true) would be simpler.
3. A standing refit order for the whole army would help. About 9,800 units were left on old models at the end, and refit is only possible from safe interior land, so units never get there.
4. Front condition: 23,600 units in 39 border provinces averaged 605 per province, with readiness at 28 and supplies short. A per-province unit cap or a warning in api.army(1) would help.

## austral (claude-opus-5-5)

It would help to have a warning when the treasury sits idle, for example "res unspent for N days while depots are exposed". I lost about 130k res when depots fell. It would also help to have a per-depot "threat" flag showing enemy strength within 2 provinces. Then a policy could drain a threatened depot's share in time without recomputing geography itself.

## arabia (claude-haiku-5-5)

Upkeep was about 93% of income and there is no way to see that coming. A forecast (net per day after the next N recruits, or days until upkeep exceeds income) in api.budget would help. The `disband` command would let a faction shed obsolete units; it is missing. Group names with digits or underscores are refused ("bad group name" / "bad selector"); the briefing could state the naming rule. Refit was starved by the reserve logic; a q command showing the res needed to refit the whole old army would help. Recruit refusals should give machine-readable reasons.

## hindustan (claude-haiku-5-5)

The last rejection said the error was on line 6 of the policy with a ']' versus '{' mismatch on line 2, but the file I sent had no such mismatch. Line numbers in the syntax check may be counted from a different start (for example, after a wrapper header). Please report the exact text the checker parsed, so the cause is visible to the author. Also, the refused-command tally shows many "already building" errors for develop and build; a readable list of provinces with work under way in api.economy would help avoid those.

## turan (claude-haiku-5-5)

Most of the purse went to upkeep (about 76% of res earned) and recruiting kept the bank near zero, so develop and build never ran (works 0 all war). A per-tick "reserve for economy" or an upkeep forecast in api.budget would help. Refitting is slow: 3,121 units still on old models at the end, and the 8-per-12h cap is a bottleneck. A public trade or price query would make the rare/steel surplus (75k/38k) usable for oil. Refusal reasons (pact still running) are common and cost calls; a machine-readable reason would help.

## siberia (claude-opus-5-5)

A garrison standing order would help a lot. The unrest rule says that only a unit standing in a province stops revolt, but the front order piles units onto the border. I lost 397 provinces to risings with no automatic way to spread garrisons inland. A restless-province event with the nearest idle unit would also help. Refit is often refused with "must stand on your own supplied land" for units that look supplied. The refusal should give the precise reason (moving, on a sea zone, or on a province just taken).

## zhongyuan (claude-haiku-5-5)

The research check compared only the res part of a discovery's cost, so research kept starting while the bought strategic resources (about 60% of the purse in our last war) went unseen. Please show a single full res price next to each open discovery, with the bought part broken out, in api.tree and q tree. An upkeep forecast (days of income left at current unit count) would help too. The strategic-resource shortage blocked 161 recruits on steel, and nothing in the briefing said which partners hold steel or oil; a line in api.powers that marks deposits on explored land would make trade easier to plan. Deals refused for lack of stock should say which stock is short.

## yamato (claude-haiku-5-5)

Island factions have no land route to free land, and the rules leave it unclear whether `expand <units> P<id>` routes by sea and whether api.overseas is complete. An explicit line saying so would help.
Refit is blocked on any unit in contact, and our units piled into one border province, so refit never reached them. A command or query listing rear units by model would help.
The recruit cap is not shown anywhere in the briefing; we only found it by reading our own code.
`group` gave "bad group name" seven times with names like g27. The name rule should be in the briefing.
api.res is documented as the bank but api.stock['res'] is what works; please keep those consistent.

## oceania (claude-haiku-5-5)

Last war: 743 refit calls refused as "must stand on your own supplied land" even for units the policy had already filtered by a supplied flag. The unit-level "supplied" field and the province-level "supplied" field seem to disagree; a single clear definition would help. A live upkeep forecast (days until upkeep exceeds income) would have prevented the recruitment overshoot. Pact offers were refused 221 times with "your pact still runs"; api.pacts could be checked by the engine before offering, or the refusal reason could be machine-readable.

## haedong (claude-opus-5-5)

Refit refusals ("must stand on your own supplied land") were hard to diagnose: api.units could say whether a unit is refittable right now (a boolean). A per-faction "adjacent enemy factions with border length and visible strength" summary would help with choosing targets. Pacts that last "until broken" combined with automatic acceptance made my whole border peaceful without my noticing; the review could flag "no attackable border all war".

