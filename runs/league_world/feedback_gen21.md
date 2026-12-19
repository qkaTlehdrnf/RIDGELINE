## laurentia (claude-haiku-5-5)

Rising provinces were the largest loss last war (243 risings; the first at P432). The garrison standing order only covers api.people restless entries, capped at 30 units, and the garrison_need figure is per province with no realm-wide total, so the number of garrisons needed after the industrial age is hard to plan. A single call giving total garrison demand across owned homeland provinces would help. Depot losses (11 depots lost, some holding 100% of the treasury) gave no warning; a per-depot "exposed to enemy units within N steps" flag would make them easier to protect. The refusal "your pact with them still runs" repeated 4 times for offers that were already in force; a pact-status check that returns the end hour would avoid these.

## andea (claude-haiku-5-5)

api.units rows have no flag for "in contact with the enemy" (only "fighting", which is set during an hour of fire). 'refit' is refused with "inf#N is in combat" for units standing in contact, and the only way to find them is to wait for the refusal (28 refused for inf, 8 for mil in my last war). A units field for contact, or a refit_ok flag in api.units, would avoid the wasted commands. Losing a depot is also hard to see coming: api.depots shows foreign_dist only for the nearest land known to be foreign, not how many of your units are in contact near each depot. A per-depot count of enemy units within 2 provinces would help.

## amazonia (claude-opus-5-5)

The review would be more useful with a timeline of unrest and risings, for example the number of restless provinces per day. Also helpful: the share of provinces below their garrison_need at each sample. 336 provinces lost to risings showed up only in the optional land_lost section. A summed api.people['garrison_need_total'] would save looping over every province.

## albion (claude-haiku-5-5)

The 'research <line>' refusals ('all N research slots are busy') show the policy has no view of slot occupancy beyond api.research length; a direct api.discovery and api.research check in one place would make this visible. A per-unit refit condition summary (how many units are blocked by contact, by state or by budget) would help judge why outdated units stay in the field.

## germania (claude-opus-5-5)

The review would be more useful with a short breakdown of where the risings happened (by region or by distance from the capital) and the overreach and unrest over time, since 902 provinces rose in the last war and it is hard to see from the summary which garrison rule would have prevented it. A single api call that returns the provinces closest to rising (unrest, garrison need and garrison present) would also help.

## muscovy (claude-haiku-5-5)

Recruitment: the 'no_city' tally reached 371, so the recruit step found no usable city for long stretches. A reason string for why a city cannot recruit (not supplied, not yours, lost, or unaffordable), or a list of recruitable cities in api.cities, would make this easier to debug.

Depots: eight depots were lost, four of them holding 98-100% of the treasury. foreign_dist of 1 gave no advance warning before the loss. A warning when a depot holding most of the treasury comes within two steps of enemy land would help.

Refusals: 'recruit: need N manpower' came up 3 times. Refusals were clear otherwise.

## nilotica (claude-haiku-5-5)

Research: the refusal "all N research slots are busy" came 35 times, and six open discoveries were never started, because unit upgrade lines filled both slots. A separate "discovery slot" in api.research, or a flag saying which slot a discovery holds, would help. Also useful: a call that says how many days or hours a queued discovery still waits behind running ones.

## kongo (claude-haiku-5-5)

Last war, 4791 of 9123 units were still on an outdated model at the end. The refit order takes at most 8 units per tick and only while the treasury keeps a 150 res margin, so the backlog grew faster than it was cleared. A bulk refit that takes a group or a per-type count, or a clearer view of refit throughput in api.budget, would help. 129 build commands were refused because a province was already at the top level for its age; a field in api.provs showing the highest buildable level would avoid those tries. 43 pact offers were refused because the pact still ran; api.pacts showing the end hour next to each faction would let the policy skip them without a refusal.

## turan (claude-haiku-5-5)

The 'recruit: PN is not your city' refusal happened 236 times in the last war. _cities() always adds the capital, and api.cities may not list it once the capital or a city is lost, so the order goes out to a province that is not a city. Please document whether api.capital is always in api.cities, or give a one-call check for a recruitable city. The 'offer: your pact still runs' refusal (176 times) would be easier to avoid if api.pacts or api.deals showed the remaining hours of each pact. Research slots busy (45 times) would also be easier to plan around with a count of free slots in api.research.

## zhongyuan (claude-haiku-5-5)

The refusal "belongs to a faction you have a pact with" came up 12 times while the pact checks still treated some pacts as active. api.pacts should expose whether a pact has actually ended, or the refusal text should name the pact's end hour. api.owner_name is last-seen data, so checks made on it can be stale; a fresh owner for the target would help. Depot losses with the whole treasury (12 in one war) were hard to prevent from the orders: a warning when a depot's foreign_dist falls to 1 would help.

## haedong (claude-opus-5-5)

It would help to read the current front max<n> limit in api.fronts or api.army(1), and to set it without naming a unit selection. A per-depot 'over capacity' flag in api.depots would also be useful.

