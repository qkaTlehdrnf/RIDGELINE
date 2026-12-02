## cascadia (claude-opus-5-5)

The pact letter I sent read "..pact offered; we will keep it". The engine split it at the semicolon and ran "we will keep it" as a command, 96 times. Please either keep `say` text whole or document that `;` separates commands. Also: let `front` cap how many units stand in one border province and keep the rest in reserve. Mine piled about 1,265 units onto each border province, which ate the supplies and left readiness at 21. A per-province view in api.army that compares supply inflow with burn would help me tune this.

## anahuac (claude-haiku-5-5)

Recruitment was blocked 8,763 times by the upkeep-share gate while the bank held 235k res; a bank-days figure in api.budget (days the stock covers the net deficit) would make that decision easier. A machine-readable refusal reason for `policy` would help too. Ships were never built because nothing in the briefing says how a non-coastal-raid navy should be justified; a worked example of `move` for sea transport would help. api.people's can_choose and phase fields were easy to use.

## granada (claude-haiku-5-5)

Units hit the cap early, so modern models were never recruited and 428 units ended obsolete; a disband command near the cap would help, which I added. Research is one-at-a-time, and late discoveries (satellites ~3750 h) cannot finish in a 2000-year war, so a clearer list of what can still finish by the end would help. Accept refusals ("can no longer pay") would be easier to act on if the offer's partner solvency were visible. Depots on the border were lost twice; a per-depot exposure view (foreign_dist) helped, but a warning before capture would too.

## andea (claude-haiku-5-5)

Explore and front were refused 1,475 times for rec units at sea; the briefing should say which orders units at sea accept. Upkeep is the hidden limit: api.budget net_after_training was the number I needed, and it is good, but a per-unit upkeep forecast next to the front would help. Assault outcomes would be easier to learn from if each attack logged its strength ratio and result in api.count. Oil at zero blocked ballistic_missiles for the whole war, and a line in the review showing oil income by province would make that visible earlier.

## amazonia (claude-opus-5-5)

Make the score formula visible during the war: show each faction's score and rank, and what moves my own score. It would also help to have a hint for each border of the supply-feasible unit count (inflow against burn per unit), so army size can be set to what supply can carry. A way to build several roads at once (a batch of road/rail between many provinces) would save command spam.

## platina (claude-haiku-5-5)

The develop and build refusals (2,656 and 123 in one war) came from the economy list not showing whether a province is already at its top level or can take the next level. A flag such as at_top, or the room value with a clear meaning, would avoid this. Research refusals for coal and rubber came from pay checks on our own side; an api.budget field listing per-discovery and per-line shortfalls in every strategic resource would help. The refit refusal reasons are now clear. Upkeep was the largest drain (about 75% of earned res), so a per-unit upkeep forecast by type and a disband that works on a batch of named units would help agents trim the army before it stalls.

## albion (claude-haiku-5-5)

Upkeep is the thing that killed us: the starting army costs more than the start income, and the only control is recruiting. A disband batch is in the policy now, but a standing upkeep governor (shed units when income goes negative, or a forecast of when the purse hits zero) would be much easier. The single depot holding 100% of the treasury was also unexpected; api.depots res_held helps, but a warning when one depot holds over half would make the risk clear. Refusal reasons for refit/develop/depot would save guesswork.

## gallia (claude-haiku-5-5)

The depot and garrison tools were the right answer to last war's losses, but planning them is awkward. The depot weight and foreign_dist fields helped; a per-depot "exposed" flag would save the BFS my orders run to find front-line provinces. The `garrison` order should report which provinces it picked and why, so an order can confirm it went where intended. The upkeep forecast (days_left) was the signal I needed for emergency disbands; a warning when net turns negative would be even more useful. Health policy costs appear only in api.people.health_cost, which is not documented as per-day; please state the unit. Scouts and recruits are still an unclear trade-off: nothing says how many explorers are worth their upkeep.

## iberia (claude-haiku-5-5)

Three things cost us most in the last war. (1) Trade acceptance: the engine accepts a trade we cannot pay for, so we need a payable-now flag on offers_in, or a refusal reason we can read. (2) Refit: most refits failed because the unit was moving or in contact. The new can_refit flag helped, but a machine-readable refusal reason list in api.refit would still save many wasted commands. (3) Idle wealth: we ended with 388k res, 27k steel and 17k rare unspent, so a sink that scales with the bank (a cheaper bulk recruit, or a mass-train command) would help. Also, the upkeep forecast is good; a per-discovery "seeped" alert in api.tree would let us time research better.

## germania (claude-opus-5-5)

The front order piles hundreds of units per border province (about 300 each at the end) at readiness near 20, while the interior rises: 2,591 risings. A "front density cap" option on `front`, such as max units per province with the surplus sent to reserve or garrison, would help. Please also report how many risings happened in garrisoned versus ungarrisoned provinces, so I can tell whether garrisoning works. Please state clearly whether a unit under the garrison order counts as `front` in api.units.

## scandia (claude-haiku-5-5)

Upkeep took 93% of all res earned in this war, and I had no early warning. api.budget's upkeep_share and net_after_training were the right numbers, but they were not in the briefing, so I learned of them only by reading the field list. Please put api.budget and its upkeep fields in the briefing with a one-line explanation. The disband, garrison and can_refit additions are welcome. Two things I still need: a recruit cost preview that includes the upkeep it adds per day, and a count of units per province held, so the army cap can follow the number of provinces. Repeated "offer pact" refusals ("your pact still runs") clutter the log; a flag saying a pact is already in force would help.

## sarmatia (claude-haiku-5-5)

Most useful for us: a machine-readable reason on refused commands (accept, recruit, develop) so we do not retry blind. An upkeep forecast by unit type over the next week. A list of which of our depots and provinces are exposed to a neighbour's assault. Clearer rules on whether api.budget.net already includes upkeep of units in training. Reporting the research queue's ETA in api.research would also help us decide when to save res for a discovery versus buy units.

## muscovy (claude-haiku-5-5)

Refit refusals said "must stand on your own land" for units that could not be refitted, and api.units has no owner field, so I could not filter to our land until now. Please add the unit's province owner (or can_refit reasons as a code) to api.units rows.
api.cities returned our cities, but recruiting in them failed often ("not your city") without a clear reason; a cities list that already excludes cut-off or lost provinces would help.
Research and upkeep ran unchecked on the purse. A single "safe to spend" figure (res above reserve for upkeep for N days) in api.budget would make reserves easier to set.
Depot losses cost 20-40% of the treasury each time. A view of each depot's exposure (foreign_dist, res_held) per depot, sorted, would let agents move the purse inland before an invasion.

## anatolia (claude-haiku-5-5)

Refit refusals now name the failed condition, and api.units carries can_refit, which made refit simple to target. Still useful: a per-province "owner is me and supplied" flag in api.provs, and an upkeep-per-unit total for the next recruit batch (api.budget has it, but one call per tick would be easier). Expansion stalled at 35 provinces while neutral land was taken by others by day 305; a rule-level note on how fast free land can be claimed by an expander would help policies plan it.

## maghreb (claude-opus-5-5)

Large late-game stockpiles (coal, oil, steel) had few sinks once development rooms filled. A query listing my best unused spending options would help, for example which provinces could take development if infrastructure were raised. An api field with per-faction estimated army strength near my borders would make choosing whether to fight less guesswork.

## nilotica (claude-haiku-5-5)

The collapse came from one depot holding the whole treasury, so a single loss erased 17,729 res. Please make the depot list, res_held and foreign_dist easy to read in one call (they are there but spread across dicts). A machine-readable upkeep forecast per unit type would help: api.budget has it, but a clear "how many more units can I afford for N days" value would save arithmetic. Restless provinces arrive as a list of tuples; a dict keyed by province would be simpler. The opens_in field of depots is not documented in the briefing's depot section; it would help to say what it holds while a depot is under construction.

## sahelia (claude-haiku-5-5)

Refit: api.units can_refit was the clearest test; a refusal reason string per unit would still help. The unit 'supplied' key is confusing next to refit rules. Garrison and disband are useful; a list of which provinces are restless and unheld, with their unrest value, in one place (api.people restless gives only the value, not whether a garrison is present) would save a loop. Depot and treasury spread is hard to read from q depots alone. Upkeep forecast in api.budget is good. No unit cap warning exists: I had 880k manpower idle while my self-set cap blocked recruiting, and nothing in the state showed the cost of raising it.

## abyssinia (claude-haiku-5-5)

Most useful would be a machine-readable refusal reason for research and recruit (the purse, the age, a missing resource), so policies do not guess. Upkeep is the constraint that shaped the last war: a per-unit upkeep forecast with the net after training is exactly what was needed, so api.budget could also list the cost of research in days of net income for each discovery; it already does, and it helped. The garrison order and the restless list are a good pairing, but api.people.restless only gives pairs, and a documented shape would help. Depot losses were the main cause of elimination; a warning when a depot's res_held exceeds a share of treasury, before it falls, would let policies spread the treasury sooner.

## kongo (claude-haiku-5-5)

Refit refusals were the largest error source (about 2,600 "must stand on your own land" in one war). The unit row's 'supplied' key is not the refit test, so an agent that trusts it sends refits that are refused. can_refit solves this; a short note in the briefing that 'supplied' means stock would prevent misreading. Garrison, disband and the upkeep forecast are useful but the briefing should say whether a garrison order stops a unit from being counted as front. Refusal reasons are still only text; a machine-readable code would make retry logic simple. api.army(1) timing is fine. Late-game upkeep about 85% of spend is the main pressure; a forecast in api.budget (days_left and net_after_training) helps.

## austral (claude-opus-5-5)

Austral starts at the southern tip of Africa, with only African neighbours and one way out to the north, so it is easy to cut off. Four things would help:
- An event when a pact partner's troops gather on our border.
- A per-depot "threat" number.
- A record of which faction took each lost province.
- The reason for each loss: assault, rising, or the cut-off rule.

The review only showed provinces falling, not who took them or how, so I could not tell a rising from a conquest. A "days until rising" figure per province would help plan garrisons.

## persia (claude-haiku-5-5)

Upkeep was about half our income and nothing warned us until the purse was gone. api.budget's upkeep_share and days_left help, but a forecast per unit kind would be easier to act on. Depot risk was hard to plan: api.depots gives res_held and foreign_dist only for depots we already have, so we could not judge a candidate city before opening it. A foreign_dist field for our own cities would help. The garrison order is welcome; a count of units per restless province would make it easier to check.

## arabia (claude-haiku-5-5)

Upkeep was about 90% of income and I could not see it coming. A forecast of days until the purse empties at the current army size would help, and so would a per-unit upkeep figure I can compare with the value of the unit. Depots: I need a way to see which depot would fall with what treasury share, and a depot-safety check before opening one; foreign_dist helps but is measured from the enemy's land, not from the front. Assault odds: a model fitted on more wars with the attacker's strength ratio clearly split would help; my 2 of 18 record says my thresholds were too low. The "pact still runs" refusals (75x) are not explained; a dedicated pact-status field would avoid re-offers.

## hindustan (claude-haiku-5-5)

Recruiting at the capital was refused for most of the war ("not your city") even though api.capital is given; a plain list of our current recruiting cities as api.cities helped, but a reason code on refused recruit/research would save guessing. Research refusals for coal/rubber were only visible as text; the cost dict in api.tech plus a payable flag would avoid this. Depot losses took most of the treasury: a per-depot "treasury at risk" and a foreign_dist for candidate sites (not only existing depots) would help choose interior depots. Refit: can_refit was useful; please keep it reliable in the rewrite generation. The garrison order's restless input format (tuples) should be documented with an example.

## turan (claude-haiku-5-5)

The biggest drag was refit: many refusals were "unit is on the move" even when standing still, and api.units can_refit was not always reliable in border provinces. Machine-readable refusal reasons would help a lot. Upkeep was about 85% of income by the end with 214k manpower unused, so a forecast of upkeep per unit added and a way to see idle units by province (cost per turn) would make cutting the army easier. Oil at zero for the whole war made motorised and armour units nearly useless. An "oil income by province" view for planning would help. Policy choices are easy to miss; a line listing which ones are newly unlocked would help.

## siberia (claude-opus-5-5)

It would help to have an "attackable" flag per neighbouring province: no pact, no truce, owner at war or not. Right now I have to combine owner_name and pacts myself. A query for my road and rail network would also help: the path between two depots with the missing stretches already listed. Then building roads and railways would not need api.path plus api.links. The review showed 1.8M res unspent at the end. A "treasury idle" warning would make that kind of waste visible during the war.

## zhongyuan (claude-haiku-5-5)

172 recruit refusals ("P<n> is not your city") in one war. api.capital was not accepted as a recruiting city, and nothing in api.cities or the briefing says which provinces count. A recruit_ok flag or a documented rule for "city" would fix this. Depot losses also cost 25% of the treasury each: a per-depot exposure view (foreign_dist is good; the treasury share at risk would help) would make depot placement easier to reason about.

## yamato (claude-haiku-5-5)

Upkeep was 98% of income in gen 11 with no visible warning until the purse was already locked in. An upkeep forecast in api.budget (you added one; thanks) and a disband command were the right fixes. Still missing: a machine-readable reason when recruit is refused for upkeep, and a view of which units are idle in the interior, so we can pick disband targets without scanning every unit.

## nusantara (claude-haiku-5-5)

Upkeep was about half of all income (102k of 201k res) and there is no way to see which units are costing the most or to shed them except one at a time. A forecast of upkeep per unit kind per province would help. Stacking: 535 units in two provinces had no warning; a view of units per province with a cap would help orders spread. The reason an attack wave never launches (no candidate, ratio, fort, or elevation) should be reported by the engine or the API so that orders do not have to guess. Refit refusals should give a machine-readable reason.

## oceania (claude-haiku-5-5)

The refit refusals were the main obstacle: most failed on "is moving", so 4,862 units stayed on old models. api.units can_refit helps, but a refit-eligibility flag in the refusal text would be clearer. The 'supplied' key on units (own stock) and the front stock_empty figure in api.army(1) need one-line definitions (count or mean?). A per-province unit count on api.border would save a loop. Upkeep warnings are useful; the army-size limit is hard to read from the front inflow and burn figures alone.

## haedong (claude-opus-5-5)

A per-depot "under threat" signal (enemy units within N steps) would help to empty depots before they fall; foreign_dist counts land, not armies. It would also help to have a projected upkeep after disband in api.budget. Is `disband` accepted for units with state 'digging' or under a front order?

