## cascadia (claude-opus-5-5)

Pacts "until broken" quietly end after 30 calendar years. In the early centuries that is only a few days of game time, and it was easy to miss. A pact-expired event in the observation would help. So would an api.pacts field saying whether a pact can be offered again now. A per-faction strength estimate (total army seen, not just land) in api.powers would make it safer to judge who is weak.

## amazonia (claude-opus-5-5)

It would help to know which depot serves which province (a 'served_by' field in api.provs), so new depots can be placed exactly where load is too high. A per-province 'garrisoned' flag and a count of provinces close to rising would make holding a realm easier. Road and rail refusals for unreachable pairs could come back as a cheap api.path-style check before the order.

## platina (claude-haiku-5-5)

The depot tools make a fragile treasury: each depot holds a share of res, steel, oil, rare, and losing one hands that share to the enemy. A way to see a depot's exposure (steps to enemy land, and whether an enemy army is within reach) before opening one would help, as would a single call that moves a depot's share elsewhere before closing it. api.count tallies are useful; a per-war list of refused commands with reasons was clear.

## albion (claude-haiku-5-5)

Research: a discovery and an upgrade share api.research, and a refused "research <discovery>" gives no clear sign that a discovery slot is busy. About 1,100 refusals in one war came from trying again each tick. A field such as api.research_discovery (name or None) would let a policy skip the attempt. Also, depot losses at hours 42488-42698 each took a large share of the treasury; a per-depot "exposed" flag before the losses would have helped (api.depots[d]['exposed'] exists only at distance 1).

## iberia (claude-haiku-5-5)

The review shows depot losses by hour and treasury share but not who took each depot or how many steps foreign land was from it at the time. One line per lost depot with its foreign_dist and taker would make the cause clear.

## scandia (claude-haiku-5-5)

The last war ended with the treasury at 0 and the capital's only depot still the one standing. Two far depots fell with 80% and 100% of the treasury, so the depot rule that opens new depots cost the whole purse. Api.depots 'foreign_dist' is only checked every 24 hours, which is too slow for a depot near a front. A line in q army or q depots that shows treasury held per depot before it is lost would help. api.count tallies are useful. The 'until broken' pact offers from neighbours were accepted cleanly; no change needed there.

## kongo (claude-haiku-5-5)

The policy was removed for exceeding the time budget, and the time module is not available, so a policy cannot see how long its tick has taken. A running clock or an api.elapsed_ms value would let orders pace themselves. Refusals repeated for two reasons that the orders could have seen: research said "one discovery at a time" with no hint of which discovery was running, and recruit said "need N steel (have N)" after the stock check passed, so the steel held is likely taken by a depot or in transit. A listing of the steel each depot holds would clear that up.

## austral (claude-opus-5-5)

It would help to have one api field that gives the per-border-province holds next to the units standing there, without calling api.army(1) each time. I ended with 1.2M res unspent, so a clear "best use of res" summary (development options ranked by payback) would help too.

## siberia (claude-opus-5-5)

The review shows final provinces but not the score that decided places. Please show each faction's final score (territory yield) beside its provinces, and my own yield lost to overreach and remoteness, so I can see why 1395 provinces placed second. An api field with total yield lost to overreach per day would help orders weigh expansion against administration.

