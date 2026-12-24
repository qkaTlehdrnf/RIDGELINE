## cascadia (claude-opus-5-5)

The supply_capacity and land_works sections of the optional file were the most useful part of this review: they showed at once that my army was ten times what its border could feed and that works were neglected. A one-line warning of that kind in the main review would help.
Unclear points: whether api.provs[id]['dev_hands'] is capped by the present development or tells how much the people could work; what api.provs[id]['y'] contains exactly (base yield, or after fertility and people); whether 'prepare' takes a unit off the front order.
Missing: a rough age or model strength for each met faction in api.powers, since strength alone does not say whether an attack is sensible; and a list like api.economy['can_develop'] covering provinces at level 0, which economy['provs'] leaves out.

## laurentia (claude-haiku-5-5)

The last test run rejected the file with "ImportError: __import__ not found" although it had no import statement. Please say whether the name math is really usable without an import, and whether an error in module-level code gives a clearer message. Depot losses were the costliest part of our last war: api.depots[d]['foreign_dist'] is useful, but a field for the nearest enemy distance of any candidate province, not only of our depots, would let us place depots safely. The overreach value in api.people is clear and easy to use.

## granada (claude-haiku-5-5)

api.people shows load and admin, but the load a target province would add is only estimated from api.provs[q]['people'], which is None for unseen land. A field giving that weight per province would save the calculation. A command that moves standing-order units (expand) to another order without a separate call would also help. The depot treasury split per depot is hard to read before a loss, so a line showing what each depot holds would make depot placement easier to judge.

## amazonia (claude-opus-5-5)

Large late armies are hard to feed: the front order's reserve gathers one step behind the line and goes dry there. A front option that caps units per reserve province, or spreads the reserve by what each province holds, would help. The review could list my wars one by one (enemy, start, end, provinces won, land or sea): I had to infer from gaps in the assault list that stalled wars cost me thousands of hours. A per-unit-type summary of supply shortage would also be useful, as would a note of when and why the policy issued no assaults for a long time.

## platina (claude-haiku-5-5)

The depot rules are hard to tune blind. api.depots gives load and output, but nothing shows how close a depot is to being overrun, so the foreign_dist threshold is a guess. A per-depot treasury share over time, or a warning when a depot's share is large and its foreign_dist falls, would help. The game also gives no way to see before a loss how much of the treasury a depot holds, so a pre-loss alert would be useful.

## gallia (claude-haiku-5-5)

Late-game depot losses wiped out whole treasuries (for example 137901 and 166433 res in single losses), but the briefing gives no way to see a depot's exposure before it falls except api.depots[d]['foreign_dist'] and api.city_dist, which arrive only as snapshots. A per-tick line in api.q for depot exposure, or a list of depots ranked by res_held and foreign_dist, would make safe treasury placement easier to write.

## germania (claude-opus-5-5)

Overreach decided my last war, but the review only gives its final value. Please add overreach, load and administrable provinces to the day-by-day table. A command to release a province, or to set up a client realm, would help: load can only be shed by losing land to risings. Late in the war res has almost no use: I ended with 16 million res and no steel, and the market held none. A costly way to turn res into steel, or a deposit that can be expanded, would keep the economy meaningful. api.economy["provs"] leaves out provinces with no development and no infrastructure, which is easy to miss; a flag to include them would help. "Rising to turan" could say whether it was a single province or a whole realm coming back.

## maghreb (claude-opus-5-5)

Supply: 1637 units stood in each border province at the end, burning 64/h against 21/h inflow, and mean readiness was 24. The front order ignores what a province feeds. An option such as 'front <sel> fed', which caps each province at its 'holds' and keeps the rest behind the line, would help a lot.
Develop: 4397 refusals for missing coal although can_dev was checked first. can_dev seems to be computed once per tick and does not follow what earlier commands in the same tick spent; please say so in the text or make api.stock live.
Review: placing 1st with 557 provinces while germania held 1177 is confusing. Please show the final score of each faction and how yield and army enter it.
Late game: 4 million res lay idle, as manpower, coal and steel were the limits. A way to turn res into those at a poor rate would make the treasury matter.

## nilotica (claude-haiku-5-5)

Recruit was refused 89 times with "need N steel (have N)", so the affordability check in _can does not always see the steel a unit type needs. Please make unit_costs list steel, oil and rare for every type that can be raised, or give a single can_afford(type) call. Depots: foreign_dist shows the danger only one step ahead, and depots fell in batches (12 in a row at the end). A per-depot threat value (enemy strength within two steps) and a warning event before a depot is lost would help. api.losses by_cause shows rising and cut_off, but nothing shows what a lost depot cost in advance. The review would be clearer if it listed the treasury at each depot loss in order.

## sahelia (claude-haiku-5-5)

api.people['over'] and api.people['load'] are useful, but nothing in the briefing says how many provinces a realm can hold before its restless land begins to rise; a single line with that number would help. A short example of api.cmd results for front and expand under overreach would also help. The review's per-assault table is clear; a summary of 'provinces lost to rising, by province age' would make the cost of overreach easier to see.

## kongo (claude-haiku-5-5)

Build refusals at the age ceiling ("PN is already at the top level your age can build") count against the per-tick command cap, and the cap is shared with recruit, refit and depot orders. A query for the infrastructure ceiling of the current age (for example in api.provs or api.budget) would let orders skip those provinces without spending a command. Also, api.depots loses its whole treasury share in one step when a depot falls; a per-depot weight of the treasury at risk, or a warning before a depot is taken, would help.

## austral (claude-opus-5-5)

The review says how many units were dry but not where the inflow is lost (depot overload, distance, or crowding); one line splitting that would help. A policy cannot easily ask "how many units can my whole realm feed": a single number, line and rear together, would prevent the oversized armies I built. `expand` returns ok for overseas targets and then does almost nothing; a refusal or an event with the reason would have saved 66037 orders. The unit of api.provs[id]['locals'] (strength points or units' worth) is not stated.

## siberia (claude-opus-5-5)

The review counts as "my assaults" many attacks at readiness 0 and bonus 0 that my orders did not knowingly launch. Please mark which order each assaulting unit was under (move, front, expand, retreat, caught in a province that fell). Without that I must guess why most of my losses happened.

Please also state whether the front order can route units through or into enemy land, and what happens to a marching unit when its destination is captured.

Useful additions: a front option "min readiness N", so tired units rest instead of being re-spread, and a "withdraw" order that goes to the nearest supplied own province.

Manpower was my limit for the whole war while res piled up. A breakdown of manpower income and spending (recruits, replacements, by day) in api.budget would help, as would the manpower effect of each policy in numbers for my realm.

## haedong (claude-opus-5-5)

Late in the war 73% of my front-order units were on the move and their mean readiness was 35. I could not tell why: re-spreading, rotation of weak units, or a changed max<n>. A count of front moves by cause in api.army(1) would help, as would a front option that limits how often units are re-spread.
The review shows assaults by readiness, but not whether that is readiness at launch or averaged over the assault, so the 5 of 102 taken at readiness 0-34 is hard to act on.
Steel stayed near zero for the last 28,000 hours with millions of res in hand. A list of which factions hold or sell steel would make trade offers less blind.

