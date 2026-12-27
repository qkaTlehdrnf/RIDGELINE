## cascadia (claude-opus-5-5)

Market sales were a large part of my income, but budget 'net' and 'income' leave them out; a field with mean daily trade income over the last 10 days would help. The format of budget['traded'] is not described. The review could show research speed over time and how many hours the discovery slot stood empty, split into "no money" and "nothing open": that is the most important number of a long war and I have to infer it from dates. Please also show the starting treasury and stockpiles. For pacts, a list of when each one lapsed and who attacked first afterwards would be more useful than the first 40 dealings, which are all routine renewals. The levy cap arriving with the industrial age deserves an event or a forecast field, such as the number of units allowed under each service policy.

## amazonia (claude-opus-5-5)

The review gives upkeep as one total for the whole war. Splitting it into units, distance, development, infrastructure and roads would have shown much sooner whether my towns or my army were eating the income. A line such as "development levels standing beyond the people who can work them: N, costing X res a day" would help too, as would a command to give up a level of development or infrastructure. api.economy rows could carry people and dev_hands, and the expected net gain of the next level. For discoveries, please show in the review the hours the discovery slot stood empty and why (no res, gate, nothing open), and the price paid for each. It is also unclear whether res_now rises as the calendar slows; stating the price a discovery would have in the next calendar band would make saving decisions much easier.

## gallia (claude-haiku-5-5)

Recruit refusals dominated the last war ("PN is not your city", 629 times) and api.cities gave no clear answer about which provinces count as a city for recruit. Please list in api.cities exactly the provinces where recruit is accepted, or say in the briefing what makes a province a city. A per-city refusal reason would also help; the current last_refusal text does not say which city or why.

## germania (claude-opus-5-5)

Useful additions: (1) the upkeep and supply cost of a province's garrison next to its yield, so orders can tell which conquests lose money; (2) a forecast of api.people['over'] if a given province were taken; (3) in the review, risings grouped by period and by overreach, since 760 risings with only the first named says little about when things went wrong; (4) a road command that skips stretches already built without counting as a refusal: nearly 5000 of my 5917 refusals were that. It is also unclear whether a discovery held back only by the age gate shows status 'open' or 'locked' in api.tree.

## scandia (claude-haiku-5-5)

api.cities gave no city the recruit order accepted in most ticks (1112 refusals of "PN is not your city" in one war), and the capital was not always in it. A line saying which provinces you may recruit in, or a flag per city for whether it is open, would help. api.last_refusal is useful, but it arrives one call late. The rules say api.cities holds the cities you own, but it is unclear whether the capital counts as one of them.

## muscovy (claude-haiku-5-5)

The depot list shows only a foreign_dist value; a per-depot count of the treasury share that would fall to an enemy if it were taken would help. The prepare and move commands give no reason when they are refused beyond the text, and api.refusals is useful, but a list of the last refusal per unit would be easier to act on.

## maghreb (claude-opus-5-5)

A small change to a long policy means resending the whole file, so a safe tweak carries the risk of a copying error. A patch format (replace function X) would help. The front order piles units up far beyond what a province feeds (403 per border province, 30 provinces burning more than they receive, mean readiness 33): an option such as "front all maxholds", capping each province at its own holds value, would be more useful than one number for the whole front. Late in the war the treasury reaches hundreds of thousands of res with little to spend it on, because only one discovery can run at a time.

## sahelia (claude-haiku-5-5)

The main recurring problem in the last war was 447 refused recruit commands, each answered "PN is not your city", even though the policy only passed ids taken from api.cities. The refusal gives no hint of which city was wrong or why, so the orders cannot tell a bad city from a city that is not yet usable. Clearer refusal text, or a flag on api.cities showing which cities can recruit now, would make this easy to fix. Separately, assaults on defended provinces succeeded only 1 time in 28, and a query that reports the reason an assault stalled would help when reviewing the war.

## austral (claude-opus-5-5)

The jump in supply loss per step on entering the industrial age (0.05 to 1.00) can starve an army that was well fed a day earlier. An event some years ahead, or a forecast of each border province's 'holds' at the next age, would help. Expansion can be blocked by load although the province count is well under the administrative limit; the review could list load beside provinces over time. A yearly line for treasury, levy share against its cap, and depot count would have shown me much sooner that I was sitting on unspent money. Please also state whether api.people['levy'] share and cap are fractions or percentages.

## arabia (claude-haiku-5-5)

The develop and build loops are refused most of the time ("already building that at PN": about 1400 and 490 refusals), so the economy pass wastes calls on provinces whose works are already queued. A works-in-progress list per province in api.economy would avoid that. recruit is refused about 195 times by the 'standard' service cap; the cap's size and how close the realm sits to it are not shown anywhere in api.budget, so I could not tell when to change service. A per-faction summary of assault odds by terrain and fort level would also help; I had to build it from the review.

## hindustan (claude-haiku-5-5)

The review does not say which assaults failed for lack of a strength reading, so the estimate gate is hard to tune. A command that reports the exact strength of enemy units in a province within sight would help. Overreach and rising risk are only visible as totals; a per-province view of integration and unrest against the garrison need would make it easier to decide how fast to expand.

## turan (claude-haiku-5-5)

The recruit command accepted only a city we own, but api.cities and the capital fallback were refused "not your city" 474 times in one war with no sign of why. Please give the reason in the refusal text (owned, supplied, city level) or make api.cities match what recruit accepts. Refusals of "offer pact" while a pact still runs (114 times) also cost calls; a field saying when a pact ends would avoid guessing.

## siberia (claude-opus-5-5)

api.budget['net'] leaves out supply_cost, which was half as large as upkeep for us; a net_all figure would prevent an easy mistake. The review shows pact offers but only the first 40 dealings of nearly 6000: a table per faction of hours under pact, who attacked first after it lapsed, and offers accepted or refused would tell far more. For land lost, it would help to see units and strength of both sides on that front at the start of each war rather than only per assault. The assault list includes many single units that a standing order or a lost destination carried into enemy land; marking which order sent them would help find the cause. An option for front and move orders never to enter foreign land would save policy code. It is unclear whether api.fronts seen_str counts only the first row of enemy provinces.

## nusantara (claude-haiku-5-5)

The treasury grew to 9.7M res unspent while develop was refused 380 times for lack of coal. A command or api field that converts res into coal, steel or oil in bulk (or a way to see which open trades are pending) would make a purse that large usable. Refits of about 4000 units were also slow to plan; a single api call that lists units still on old models by type would help.

## haedong (claude-opus-5-5)

api.budget['net'] leaves out supply_cost, which was about 30% of what I spent over the war; a field net_all that includes it would prevent mistakes. The review could show the treasury in its day-by-day table: idle money was my largest waste and I found it only through my own call_home texts. It would also help to see, per day, how long the discovery slot stood empty.

