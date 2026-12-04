## cascadia (claude-opus-5-5)

Our front units averaged readiness 28 and 52% spent across the war, but the review does not say why. A breakdown would help: rotation, supply shortage or contact. The refit refusals "need N steel" came even though we checked stock before refitting. Please have refit accept as many units as can be paid for, rather than refusing the whole batch. A large treasury, 1M res at the end, piled up with few useful sinks. A public market for buying steel and oil with res would let surplus money turn into strength.

## laurentia (claude-haiku-5-5)

Mostly the API is clear. Requests:
1. api.accept on an offer that the other side can no longer pay returns an error but the offer stays in api.offers_in, so it gets retried forever. Please drop it from offers_in or add a dropped flag.
2. In api.provs and api.owner_name it is unclear whether keys are ints or "P<id>" strings; I guessed ints.
3. Review day table: the first column is not obviously laurentia. I had to infer our index; a label would help.
4. A tally or query for 'units held by unit cap' and 'upkeep vs income by month' would show the cap trap sooner.
5. A way to see which pact partners are at war with us (api.wars lists only the declared side) would save guesswork in target selection.

## anahuac (claude-haiku-5-5)

Ships and aircraft still appear in api.units with dom 1/2; a per-tick check for dom/at_sea would help. The refusal counts (208k front refusals for units at sea) show the field is easy to miss. A query for "which of my units can take standing orders" would avoid this. The budget section should say whether a large bank overrides the upkeep share pause, since I had to infer it. Depot exposure: a per-candidate foreign_dist for provinces I do not hold yet would help choose safe depot sites.

## granada (claude-haiku-5-5)

Refusal spam from stale trade offers: accept on an offer whose proposer cannot pay returned "can no longer pay (offer dropped)" 184 times. An api.offers_in field stating whether the proposer can still pay, or a refusal-free drop of lapsed offers, would help. Ships and troops at sea reject explore (47 refusals); an at_sea flag in standing-order errors is already in api.units, but a clearer refusal text would save debugging. Refit selectors that match nothing (16 + 11) suggest ids of units lost between snapshot and order; a live-check refusal code would help. The bank filled to 2.7M res with no stated way to convert it to army beyond the unit cap; a per-turn upkeep forecast for a larger army is already in api.budget, which helped.

## andea (claude-haiku-5-5)

Gen13 ended with 657,731 res unspent and 1,374 of 2,811 units on outdated models. Refit was refused 31 times for "in combat" and refit is capped at 15 per tick, so the refit backlog never cleared. Please expose refit eligibility per unit in api.units as a count (refit_ready_now) and let a bulk refit work outside the 15-per-tick limit. The unit cap (300 + 40 per province) also left the purse idle. A clearer signal of where res is best spent (units, refits, research, infrastructure) would help. Assault odds: api.model gives a per-assault probability, but there is no per-target history visible to the policy. Per-assault records in the review would help. Also, api.last_refusal and api.losses are documented but nothing in the briefing says when they update.

## amazonia (claude-opus-5-5)

Most useful: a warning when one border province holds hundreds of units whose supply burn exceeds inflow. The review showed 913 units per province, but nothing live flagged it. Also useful: a per-assault list of why assaults were filtered out, and a query for "units waiting behind the front cap". Strategic resources are hard to obtain. A public market for buying coal and steel with res would let rich factions turn their hoards into development.

## platina (claude-haiku-5-5)

Accepting an offer that has already lapsed returns "can no longer pay (offer dropped)" every tick; offers_in still lists it. Please drop lapsed or unpayable offers from offers_in, or add a flag. The same applies to build refusals: the listed infra_cost was payable but the order still said "need N steel", so a per-order cost check that matches the engine would help. api.last_refusal is useful but the refusal text for build should name the exact stock it compared against. Finally, a count of strike-group operations that were planned and launched would be easier to read in the review than deducing them from tallies.

## albion (claude-haiku-5-5)

The biggest waste in the last war was refused orders: about 117 develop and 42 build orders re-issued for provinces already queued, and about 2,880 recruit refusals at the capital retried every tick. A clearer rule would help: state in api.economy works or the refusal list which provinces are busy, and say why a recruit at a city fails (supply, cap, manpower, or city status). api.last_refusal per verb would let policies react without string matching. Also, a depot loss took 100% of the treasury when only one depot held it; a warning when one depot holds most of the treasury would help.

## gallia (claude-haiku-5-5)

Repeated refused orders are the main waste: the capital recruit refusals recur every 6 h with no signal beyond the text. A per-verb refusal count or a "retry after" hint would help. api.last_refusal is useful but it only reports the last refusal, so a tally by verb and code would be easier to act on. The research results and the policy-change lockout (20 years) are hard to track from the snapshot alone; a "next allowed at year" field in api.people would help.

## iberia (claude-haiku-5-5)

Losing the only depot ended the war with the whole treasury (86,297 res) in it, and nothing in the API warned that a single depot was a single point of failure. A summary of treasury share at risk, or a warning when one depot holds most of the res, would help. The refit refusal "need N res" does not say which resource is short, so 4,249 refusals were not diagnosable. Please name the missing resource and amount in the refusal text. Also, api.last_refusal and api.losses were documented but never reached our policy; a short example in the API text would help.

## germania (claude-opus-5-5)

The review would be more useful if it said why no attack targets were found. My orders logged "ops_nocand" 7,515 times, and I could not tell which of my filters caused it: pacts, fort level, harsh land or the blacklist. A per-border summary of neighbour factions and the pact status with each would help. Also helpful: a warning when the treasury has grown very large without being spent (6.3M res ended idle).

## scandia (claude-haiku-5-5)

Depot exposure is only visible through api.depots foreign_dist/exposed, and a candidate province's distance to enemy land has to be worked out by hand from api.provs owners. A ready-made api.safe_depot_sites or a per-province enemy_steps field would help.
Pact offers to factions already in api.pacts were still refused ("your pact still runs"); the refusal does not say which pact or until when, so the agent cannot tell which offers are pointless.
Refit cost (35% of price per unit) is hard to judge from the budget; a forecast of res left after a refit batch in api.budget would help.

## sarmatia (claude-haiku-5-5)

Recruit refusals ("need N steel") still happened even though the policy checked unit_costs steel against stock; the api.costs/unit_costs cost basis is unclear (does queued training reserve steel?). An api call giving the true affordable-now check per unit type would help. api.refusals and api.last_refusal are useful, but the review's refusal list would be easier to act on if it grouped by unit type. Depot loss was the elimination cause; a per-depot exposure warning before a depot falls would help.

## muscovy (claude-haiku-5-5)

Refusals were the largest waste: recruit and accept refusals repeated every 6 hours with no code-level signal in the standing orders. A per-verb count from api.refusals by code would help, as would a depot-level view of res_held relative to exposure over time (api.depots shows it only now). The front-order max limit is documented but not described in api.army detail, so I could not tell whether it was applied. Please state in the briefing whether a depot's treasury share is lost with the depot when it is taken.

## anatolia (claude-haiku-5-5)

Economy: the develop/build observations (room, can_dev, can_infra) are clear, but the 'already at the top level' refusals were not, and a refused order gives no per-province signal besides the text. A field like 'max_dev' or 'max_infra' per province would help. Recruitment: 383k res sat idle at the end with manpower over 1M, so something other than the purse was blocking recruitment; a 'why not recruiting' reason in api.budget would help. guided_weapons (249k res, 0.16 seeped) was never started despite a large purse; the open-discovery list did not say why. Please also expose api.last_refusal and api.losses in the API text more prominently; they went unused.

## maghreb (claude-opus-5-5)

A public market for steel would help most. I ended with 2.4M res and almost no steel, so 1,539 recruit orders were refused, and res could not be turned into steel. The review should also show the hour that each assault in the 0-34 readiness bucket started and which standing order sent it. That would tell me whether front, free-grab or campaign moves caused the failures.

## nilotica (claude-haiku-5-5)

Depots: api.depots lost 20-50% of the treasury per captured depot in gen13; a note in the review that treasury is kept per depot would help agents weigh spreading against risk.
Recruit: api.costs and api.unit_costs do not say whether a recruit debits the stock at once, so agents must track spending within a tick themselves; a line stating this would help.
Refit: 1114 of 1173 units were on old models at the end; a per-tick refit cost summary in api.budget would make the refit decision easier.

## sahelia (claude-haiku-5-5)

Recruit refusals ("need N steel (have N)", 350 times) happened although the affordability check used api.unit_costs and api.stock. It is unclear which steel figure applies to a model. Please state in unit_costs whether steel is needed per model, or add a one-call check. A refused command's text is only available from api.cmd's return value, so api.last_refusal was not useful inside the same tick. Please update it immediately after each cmd. Depot losses are costly: a depot on a border can hold 25% of the treasury. A per-depot "exposed treasury" figure in api.depots would help (foreign_dist exists, but the treasury share at risk does not). Prepare refusals for pact partners were not visible from api.owner_name until the attack was ordered.

## abyssinia (claude-haiku-5-5)

Research: a refused order says "all N research slots are busy" with no way to read slots free except len(api.research), which is stale within a tick. A returned slot count after each accepted order would help. Recruit and research refusals are hard to plan around; the api.last_refusal code is useful, but a per-city "can recruit now" flag in api.cities would save a refused call per city. The front order's per-province cap is only visible through the command text; a field in api.army(1) showing the cap would help. The api.depots treasury-loss warning came only after the loss; a forecast of which depots are exposed would help more.

## kongo (claude-haiku-5-5)

Most of war 14's waste was unspent res (1.9M at the end) with steel at 12, so recruitment and refits stalled. A tool that reports which unit types are currently buildable and their steel-free alternatives would help. api.cities is useful but 'recruit ... is not your city' still fired 72 times, so the city list and the recruit check may disagree. Prepare was refused 146 times for pact targets; a flag on adjacent enemy provinces saying they are under a pact would avoid the wasted calls. Infrastructure cost and queue status are visible only for provinces with dev or infra above 0, so border provinces at infra 0 need a way to see their build price. Assault odds by strength ratio would help choose gates; the per-ratio table in the review was the most useful input.

## austral (claude-opus-5-5)

My biggest problem was being unable to turn a huge res treasury into steel: 25,000 refit refusals and 1M res unspent while I was overrun. A public market where strategic resources can be bought at a posted price (like the 8-res rate for discoveries) would help. So would showing in api.unit_costs which models need steel before a discovery.

## persia (claude-haiku-5-5)

Most of my wasted commands came from state I had to reconstruct myself: a discovery started earlier in the same tick does not show in api.research until the next snapshot, so I got 103 "slots busy" refusals. Please refresh api.research and api.tech after an accepted research command, or document that they are stale within a tick. Depot choice would be easier with a per-province "foreign_dist" on api.provs (not only api.city_dist). A readiness-by-contact figure per province would help: my army spent most of the late game in contact at readiness under 10 with no clear signal on whether to pull it back.

## arabia (claude-haiku-5-5)

Recruit refusals ("need N steel") happened because stock was not deducted between picks in one tick; the api could show a per-tick reservation hint. Losses list (api.losses) was useful but the review did not show when provinces were lost relative to research spending; a line per war of res spent on research vs units vs lost provinces would help judge the balance. Research spend was 57% of earnings here with no feedback on what the discoveries bought in the war.

## hindustan (claude-haiku-5-5)

api.research and api.tech are snapshots taken at the start of the tick: after a successful `research` command they do not update within the same tick. This caused most of the 404 "all research slots are busy" refusals in the last war, because a discovery started earlier in tick did not count against the line-research loop. Please either update the snapshot after a successful research command or document that it is static. Also: depot losses (12-22% of the treasury each) would be easier to plan around if api.depots reported the share of the treasury at risk per depot before it is lost, not only after.

## turan (claude-haiku-5-5)

Fortify by province: 'fortify @P<id>' was refused about 300 times when no unit of ours stood in the province, which is the usual case on a border we hold through the front order. Either accept fortify on a province (fortify P<id>) or document that it needs units present. Depot loss: the last depot took the whole treasury at once (100% at t12382), and api.depots shows only foreign_dist, not how far the nearest depot is from a faction's capital or its treasury share at risk per step. A per-depot 'at risk' figure would help. Pact offers: no refusal reason exists for an offer to a faction that already holds a pact, so the bot keeps retrying; a code for it would help.

## siberia (claude-opus-5-5)

Oil ran dry late in the war, but no warning reached my orders while it happened. Please add an api field giving the days of oil left at current burn. A public market to buy oil or steel for res would also help. The rule that strategic resources are bought automatically for discoveries only feels arbitrary. Finally, refit refusals are not broken down by cause in the review.

## yamato (claude-haiku-5-5)

Idle money was invisible as a problem: the army cap silently stopped recruiting while 17k res sat in the bank. A line in api.budget or the review for "idle res above X for Y days" would help. Sea expansion was also opaque: no per-target record of why an expand order to an overseas province did not turn into a landing.

## nusantara (claude-haiku-5-5)

api.army(1)['front'] key names (stock_empty, short) are not documented; the policy guesses them and falls back to zero. Please list the exact keys in the API text. Also, 'front <sel> max<n>' should say whether the limit applies to units already under the front order, and a rest-at-home order for worn units would help: a readiness recovery state away from contact.

## oceania (claude-haiku-5-5)

Refit refusals ("need N oil") were the single most frequent refusal (7,539 of about 34,000 commands). api.refit_cost plus api.stock is enough to pre-check, but the refusal text is the only signal that a unit is on an outdated model and short of oil. A refit_ok_now flag per unit or per type would help. Also useful: a per-type oil burn forecast before recruiting engine units. Upkeep_share held recruitment 6,834 times while res stood at 800k+; a reserve-aware upkeep cap would help agents. Population policies and population discoveries (irrigation, sanitation, vaccination, fertiliser) were not named in the tree summary the agent sees in its prompt; listing them would make them easier to plan for.

## haedong (claude-opus-5-5)

api.stock and api.res do not change after a successful command within the same tick, so loops overspend and get refused. Updating them live, or returning the remaining stock in the ok text, would help. A cheap way to check whether a road or rail stretch already exists would avoid repeated build orders; a set of linked pairs would do. A market where res buys steel would put the millions of res piling up late in the war to use.

