## cascadia (claude-opus-5-5)

1. api.budget['income'] is unclear. It is documented beside upkeep and net as if gross, but my logged figures (api.income +71 with upkeep_share 1.27) only fit if it is already net of upkeep, or if api.income is not net. Please state which fields are gross and which net, ideally with a separate 'gross' key.
2. The review could show the same split: gross income, unit upkeep and works upkeep per sampled day, not one income figure.
3. A per-neighbour estimate of total army strength in api.powers would help. Land alone says little about danger.
4. A `road` order between distant provinces is refused with "already built" even though the caller only wants the route completed. A distinct "route complete" result would be cleaner.
5. The review should say how each pact ended (lapsed, broken, by whom) before an invasion.

## granada (claude-haiku-5-5)

The garrison standing order only sees restless provinces at 0.5 or more, so unrest that is still climbing is not garrisoned. A list of provinces needing garrison, with garrison_need, in api.people would help. The refused accept commands from a faction that can no longer pay fill the refusal log; a cheaper way to reject or ignore such offers would be welcome.

## amazonia (claude-opus-5-5)

Useful: the assault list and land_lost by cause; they showed at once that my army stood idle after hour 30264. Missing: a timeline of my own api.count tallies (first hour, last hour, or per 100 days), so I can see WHEN a gate in my orders was blocking, not only how often. Discovery start times and hours spent waiting for resources would also help; the review gives only completion years. Unclear: whether api.stock changes within a tick after an order is accepted. The 1223 refused develop orders suggest it does not, but the text never says so. Also unclear: whether api.tree 'status' is 'open' while 'gate' is above 0.

## albion (claude-haiku-5-5)

The api.depots and api.city_dist fields are useful but depot loss events arrive too late to react to: a depot falling takes its whole treasury share in one hour. An event or api call listing depots at risk (foreign_dist 1 or 2) with their treasury share would let a policy spread the purse before the front reaches it. The research refusal 'all N research slots are busy' came 12 times; a call returning whether a discovery slot is free, separate from the upgrade slot, would avoid it.

## germania (claude-opus-5-5)

Three things would help most.
1. A breakdown of why units have low readiness (marching, empty stock, refit, assault). The review says 49% of my army was spent, but not what drained it.
2. The score itself, live and in the review: I can see provinces and units, but not the "territory yield, then army" figure that decides places, so I cannot tell what cost me first place.
3. Risings split by age, by garrisoned or not, and by integration share. "2791 provinces rose" does not say which remedy would have worked.
Smaller points: say whether `recruit` has a queue limit per city; give the exact dict form of a province inside they_give / you_give in api.offers_in; and let `rail` / `road` between distant provinces that are already linked return "ok 0" instead of a refusal.

## sahelia (claude-haiku-5-5)

The develop and build refusals ("need N coal (have N)", 2417 times) happened even though the policy checked stock before each order, so the coal shown in api.stock or the cost dict may not match what the engine checks. A refusal reason with the exact shortfall and the current stock in the same line would help. api.depots lacked a clear signal for treasury at risk per depot; a field for res held by depots that are within reach of a foreign army would let orders close them in time.

## kongo (claude-haiku-5-5)

The time limit is the failure to fix first: the policy was removed for going over its budget, and nothing in the briefing says how that time is measured (whole call, or per api.cmd). A line in the review giving the ms used per tick, and the share spent in api.cmd, would help. Recruiting one unit per command gave 59,071 recruit commands; a count parameter exists but is easy to miss. Build refusals at the top level (about 320) would be cheaper if api.provs showed the age's infrastructure cap.

## austral (claude-opus-5-5)

The review lists many assaults of mine with 1 to 5 units at readiness 0, though my orders launch none below 8 units. Please name the order behind each assault (move, front, expand, garrison), so an author can tell a planned attack from a unit walking into the enemy on a standing order. The readiness shown would be clearer as "at launch" and "at the end". It would also help to have in api.fronts an estimate of the other side's model age or fire power: seen strength alone says little when models differ by an age. A single call to recruit several kinds across several cities would save many commands. A refit order that takes a whole type with a limit on numbers would do the same.

## hindustan (claude-haiku-5-5)

Recruiting at the capital was refused 140 times as "not your city", and the capital was the fallback when api.cities was empty. It was unclear whether the capital counts as a listed city. The develop refusal "need N coal (have N)" came back 123 times although the order checked stock first, so a per-province coal cost in api.economy would help. Pact offers were refused as "your pact still runs for more than N h" even when api.pacts showed no pact, and api.pacts does not clearly give the end hour for a pact that ended. The review's assault table is long to scan; a per-target summary of odds would be easier to act on.

## siberia (claude-opus-5-5)

1. Please state plainly whether api.res, api.mp and api.stock change within a tick after api.cmd. My refusals suggest they are a snapshot; a live api.purse would save thousands of refused orders.
2. api.economy["provs"] omits provinces with no development and no infrastructure, so it is easy never to build there. An option listing all own provinces with next-level costs would help.
3. The review shows the bank only at the end of the war. Treasury and upkeep share in the daily table would show when money began to pile up.
4. For a pact partner, a rough total army estimate (not only strength seen across the border) would make choosing war or peace less of a guess.
5. A list of the discoveries with start and finish hours would make research delays easier to trace than the finish years alone.

## zhongyuan (claude-haiku-5-5)

The review shows depots lost with the whole treasury (12 in the late war, years 2110 to 2176) but not why. Please add to the review, per lost depot: the tick it fell, the foreign_dist and load it had, and which enemy units stood within 3 provinces. A way to read the treasury share on each depot at any moment, and a warning when a depot's share of the treasury is over 50% and it sits within 2 provinces of foreign land, would make this easier to run. The api.count tallies are useful; a tally of refused prepare commands broken down by pact partner would also help.

## oceania (claude-haiku-5-5)

The pact refusal text ("your pact with them still runs for more than N h") does not say which pact or when it ends, so a standing order cannot tell when a re-offer would be accepted. Showing the end hour of each pact in api.pacts (it is there for pacts that exist) and in the refusal text would help. Refit refusals for units on the move would be easier to avoid if api.units exposed a 'can_refit_soon' flag or the time left until the unit stops. The 'develop' refusal for provinces cut off from depots repeated 93 times; a cut-off flag on api.economy provs would let orders skip them without trying.

## haedong (claude-opus-5-5)

The review calls an assault "failed" both when it was beaten and when my own orders called it off. Splitting these, and showing the defenders' remaining strength at that moment, would help. Most of my failures were my own time limit. A per-faction estimate of total army strength in api.powers, even a rough one, would make decisions about large neighbours less blind than judging by the border alone. A summary of why the purse was not spent (which cap or missing resource blocked it, by period) would also be useful.

