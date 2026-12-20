## cascadia (claude-opus-5-5)

A one-line market summary in the review would help: what you sold and at what average price, and the surplus left unsold because of your own price floor. I only noticed my 73k idle strategic stockpile from the final totals. It would also help to know why development works never started (room limits, people per level), so the economy can be tuned.

## persia (claude-haiku-5-5)

The war 23 record shows depots lost one after another (t14128 to t20173, about ten depots, several with 100% of the treasury) and the call_home 'only 1 depot(s) left' warning firing 18 times with no change in outcome. It would help to have: (1) a per-depot history of which faction took it and from which border province, (2) a warning before a depot is exposed (api.depots foreign_dist 1 is too late), and (3) a finer tally of why assaults stalled (the gate_* counts do not say whether the ratio, artillery or model gate was the cause in each case).

## hindustan (claude-haiku-5-5)

The review shows 195,096 res unspent at the end while the army was capped and 137 of 226 units were still on an outdated model. Refit was limited by REFIT_MAX and by the refit cost against REFIT_RES_FLOOR, which may be too conservative late in the war. Depot losses (12 depots lost, several with 25-43 percent of the treasury) were not visible in time: a per-depot warning when a depot's foreign_dist reaches 1 would help. The garrison rule does not show how many restless provinces are still short of their garrison_need in the industrial age; a line for that in api.people would help. Assault odds were 0 of 50 on defended provinces; the api.model estimate was not shown next to the real outcome, which made it hard to tell whether the model or the orders were at fault.

## turan (claude-haiku-5-5)

The last wars show 424 refusals of "recruit ...: PN is not your city". The city list in the policy comes from api.cities plus the capital, so the refused ids are probably not cities in the engine's view. An explicit line in api.cities (or the capital's city flag in api.provs) would make this easy to check. Also, the offer/access refusal "your pact with them still runs for more than N h" repeats 140 times; a field in api.pacts for the earliest time a new offer is accepted would help.

## haedong (claude-opus-5-5)

It would help to have a per-province 'risen' log with the integration and garrison count at the moment of rising. Then I could tell whether risings come from missing garrisons or from the age-of-nations rule. An api field with the summed garrison_need of the realm would also save a full province scan.

