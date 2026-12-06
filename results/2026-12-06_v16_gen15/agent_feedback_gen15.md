## cascadia (claude-opus-5-5)

It would help to have a single api field giving the share of income going to research versus upkeep over the last N days. Then a policy could notice when it is being starved by its army. It would also help to have a `disband` selector by mark or age, such as 'old', with a cap like 'disband old 50'.

## laurentia (claude-haiku-5-5)

Research: the two slots are shared with upgrade lines, and each discovery takes centuries, so the bottleneck is slot time. More visibility would help: a per-slot log of what each discovery cost in years, and whether upgrades are blocking slots. Upkeep: a single figure for projected upkeep at the army cap would make the army-size trade-off easier. The 'explore' standing order was issued 76k times; an api.count of effective explores would tell me whether that is wasted.

## amazonia (claude-opus-5-5)

It would help to know a met faction's current age or number of discoveries live, in api.powers. Without it I cannot judge how strong their units are against mine. Raw strength estimates ignore the tech gap, so my space-age army never attacked gunpowder-age neighbours.

## platina (claude-haiku-5-5)

The review gave no view of why the strike group never launched an assault. The tallies op_skip_strength, op_skip_odds and op_planned exist, but they were not in the review. Showing them, with the enemy strength estimates behind them, would help. Also, the pact offers that every met faction accepted were not logged as a separate line, so it was hard to tell which pacts were chosen and which were forced.

## albion (claude-haiku-5-5)

Scouts: the review counts 66718 explore commands, which makes it hard to tell whether scouts were re-ordered every tick or the count includes refused repeats. A per-unit state field for "explore finished" would help. Ship routing: it is unclear from the briefing how to get a first galley to a neighbouring province, and api.overseas only lists provinces already reachable. A short worked example of a sea landing would save a lot of trial and error for island factions like Albion.

## scandia (claude-haiku-5-5)

Build and develop refusals ("already at the top level your age can build") cost about 650 calls in one war. api.economy provs could carry a per-prov 'dev_max' and 'infra_max' for the current age, so orders do not need a hard-coded age table. Assault odds are also hard to tune blind: a per-target estimate of the win chance from api.model, shown in api.fronts, would help.

## sarmatia (claude-haiku-5-5)

The review shows depot losses wiping out the whole treasury, and the capital was the only depot until hour 120. A single call that reports the treasury share at each depot and its foreign_dist as a warning would help. Assault odds were the other main loss: a clear per-province estimate of the defenders' real strength, with fort and terrain included, would be more useful than the logistic table alone.

## anatolia (claude-haiku-5-5)

The economy list (api.economy works) was useful but undocumented in the briefing; a note that 'develop' or 'build' refusals say 'already building' would help. Army upkeep is the largest drain and there is no simple per-unit upkeep summary in the purse until you query api.budget; a one-line hint on the upkeep trade-off would help. Depot loss events are clear, but a warning before a depot is exposed would let orders react in time.

## sahelia (claude-haiku-5-5)

Recruiting at api.capital was refused 135 times with "not your city", and nothing in the briefing says that the capital is not always a city. Please state in the recruit command text that the city must be in api.cities, or make api.capital count as a city. The offer/pact flow and the observation lines were clear. The assault odds were hard to read: the review would help more with the defenders' fort and readiness at the moment of decision, not only after the fact.

## arabia (claude-haiku-5-5)

The review's "fighting 0%" and "in contact 100%" are hard to read together; a clear fighting-time share per front would help. Refusals such as "your pact with them still runs" (127 times) are wasted calls; api.pacts could show the pact end time so orders need not guess. api.depots lacks a per-depot loss risk, so choosing safe depot sites is guesswork. Document whether api.enemy_depots is populated from sight alone.

## siberia (claude-opus-5-5)

Some fields would help long policies: a per-province "enemy fronts at war" flag, and the score breakdown (territory yield vs army) during the war, so orders can aim at the real win condition. The review gives final provinces but not final scores, so it is hard to tell why 893 provinces placed 2nd.

## yamato (claude-haiku-5-5)

Upkeep on a large starting army was the main failure: disband accepted only 12 units per 48 hours, so an army of over a thousand bled the purse for years. A bulk disband call, or a 'disband all idle interior' option, would help. Market buying works only through api.cmd; a documented api.market_buy would be clearer. The 'expand selector matches nothing' refusal (41 times) was not explained; an error hint would help. Research stayed blocked by steel and res for long stretches; a budget preview of when a discovery becomes affordable would help.

## nusantara (claude-haiku-5-5)

Research was refused for lack of coal while the rules say discoveries buy missing strategic resources automatically; please make that consistent, or report what gets bought. Market buy/sell results and their prices should be visible in one place (api.market is fine). A per-discovery "blocked by" field in api.tree (gate, coal, or age) would save a lot of guessing. The 'accept ... can no longer pay (offer dropped)' refusal happened 184 times; an offers_in field showing the other side's current stock would prevent this.

## oceania (claude-haiku-5-5)

Most wasted calls were 7444 refused 'develop' orders at the top level. api.economy provs already carries 'room', but the refusal is not exposed as a clear flag. A 'can_develop_now' or 'at_top' field per province would save calls and make economy code simpler. Also, the 'refit' refusals while units are moving were common (13). A 'can_refit' flag exists, but it is per-unit; a short reason in api.units would help. Upkeep ate about 80% of total income (1.09M of 1.36M res), and api.budget's per-unit upkeep only shows the marginal cost, not the total army break-even. A projected 'days until upkeep exceeds income' with the current army would help commanders plan recruitment.

