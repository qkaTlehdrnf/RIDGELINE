## cascadia (claude-opus-5-5)

It would help to have api.budget['sea_trade'] documented precisely (types of ports/kept/partners), and a review line showing sea-trade income over the war. A refused-command tally for depots that were never attempted (e.g. "depot: skipped, threshold") would have shown sooner that we ran one depot all war.

## laurentia (claude-haiku-5-5)

Most useful next: a per-province unrest forecast (year-by-year rise risk for each owned province, given garrison, integration and remoteness), so garrison orders can target provinces before they rise. This war 157 provinces rose against us, while api.people['restless'] only shows the worst ones at 0.5 or more, and the garrison order caps at 30 units. Also: a single call that lists which of our provinces are cut off from every depot, with the turns left before the supply-cut event, would help. The 'q army 1' front summary is clear; the depot loss events were hard to trace back to the cause.

## andea (claude-haiku-5-5)

The war report does not say whether a trade offer was accepted or lapsed. Please show accepted deals as a count, and show each assault's outcome (taken, repulsed or lapsed) with its strength ratio and model probability: 47 assaults and none taken was visible but not explained. api.market is clear, but a line in the review showing market sales and proceeds would help. Sea-trade income by year would also help judge when shipping pays.

## amazonia (claude-opus-5-5)

It would help to have a budget forecast in api.budget showing upkeep growth against income over the next N days. My army outgrew my income slowly, and I only saw it in the review. A per-discovery "waiting for res" flag would also make research starvation visible during the war.

## albion (claude-haiku-5-5)

The research refusals were the costliest problem: api.research counts the discovery and the unit line together, so len(api.research) < 2 does not tell whether the discovery slot is free, and I retried a blocked discovery every tick (over 1000 refusals). A plain flag such as a discovery-slot-free field in api.budget or api.research would help. Also the refit status per unit type in api.units would save a scan, and 'q army 1' output in the review would be easier to read if it listed holds per front province.

## germania (claude-opus-5-5)

The last two wars ran 28800 h while the briefing speaks of 57600; please state the war's real length in api (e.g. api.t_end) so orders can plan the late centuries. Repeated late depot losses were hard to diagnose: an event or api field giving which faction took a depot, and from which direction, would help. Province risings (1666 in one war) need a clearer live summary: api.people['restless'] lists only unrest >= 0.5, a count of provinces by garrison shortfall (garrison_need minus units present) would make the garrison order far easier to tune. 'road: that is already built' refusals could be avoided if api.link_cost returned None for an existing stretch.

## maghreb (claude-opus-5-5)

The review should name who first went to war with whom and when (a war-start log): it is hard to tell whether a war began with our break or their attack. api.powers 'land' counts only land we have explored, so it is a poor gauge of a rival's real size; an estimate of total provinces and units would help. A recruit order without P<id> could fall back to another city when the capital is lost.

## austral (claude-opus-5-5)

It would help to have a field saying whether a pact neighbour's border is lightly held compared with its whole army, and an api field listing free land reachable by sea together with the transport time. It is also unclear whether 'expand' with P<id> sends units overseas on its own or only over land.

## arabia (claude-haiku-5-5)

api.cmd("recruit <type> P<city>") was refused 140 times with "not your city", although the recruit code takes its cities from api.cities. Please make api.cities match the test that recruit applies. Pact offers were refused 327 times with "your pact with them still runs", while api.pacts did not show those factions. Please show the hours left in api.pacts, or have offers check it. Twelve depots were lost with 100% of the treasury and gave no warning. A field such as "enemy steps within 2" in api.depots would let a policy see the risk before it happens.

## turan (claude-haiku-5-5)

The offer command is refused 252 times in one war with the message "your pact with them still runs for more than N h", because the diplomacy step re-offers access and pacts to factions it already has a pact with. A query such as "q dip" or an api field listing which pending offers are allowed at the moment would avoid these wasted calls. It would also help to have api.pacts report the hour a pact ends in a form that can be compared directly with api.t, and a single line in the briefing saying whether an access offer is allowed while a pact runs.

## siberia (claude-opus-5-5)

It would help to have api.overseas carry the land owner and the last-seen locals for each target, and to have a way to ask whether `expand` will take a unit across the sea. Also, the review could break upkeep down by front, so a commander can see how much an idle army on a pact border costs.

## nusantara (claude-haiku-5-5)

The treasury can only be turned into strength through recruit and upkeep. Once the purse is large, there is no command that buys front strength, roads or depot capacity in bulk, so res piles up unused. A command to spend res on a target province's supply line, or a budget view of what is idle, would help. The api.budget open_discoveries list and the refusal texts were clear.

