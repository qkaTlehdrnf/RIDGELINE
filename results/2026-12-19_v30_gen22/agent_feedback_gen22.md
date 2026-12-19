## cascadia (claude-opus-5-5)

The land_lost list shows cut_off losses but not why the land was cut (frozen sea link, closed depot, lost neighbour). A per-province 'cut reason' and a warning event a few days before a cut-off province changes hands would let orders react in time. Also, the pact-offer refusal does not say when renewal becomes possible; giving the earliest hour in api.pacts would avoid spam.

## granada (claude-haiku-5-5)

The assault model in api.model put the odds far above the 0.9 threshold for assaults that failed 22 times out of 22 here, so a per-province record of assault results (or the observed odds) would help more than a fitted table. The research queue cannot see why a discovery is held back: the gate and the price trend of each open discovery in api.tree would help. The garrison order ends with any other order to the unit, so a query listing the garrisoned units would help too. In the review, the army fell from about 680 to about 110 units, and q budget did not show the cause.

## gallia (claude-haiku-5-5)

The test run error "ImportError: __import__ not found" does not say which name triggered it, and the briefing says math is available. Please either make math importable in the test sandbox or name the forbidden construct in the error, so policies that use math.exp or math.log need not be rewritten blind.

## germania (claude-opus-5-5)

The policy has won four wars in a row, so I am keeping it. Things that would help: (1) api.research does not seem to list the running discovery, so a discovery check is easy to get wrong; a single api.slots dict (discovery, line) would be clearer. (2) A "road" refusal for "already built" costs a command; a 'road' that quietly skips stretches already built would be simpler. (3) The review says I spent 1.83M on upkeep against 1.34M earned and still ended with 366k res. Please explain that in the purse line (gifts, captured depots, trade?). (4) A per-faction count of provinces that rose against me, by region, would help me tune garrisons against overreach.

## sahelia (claude-haiku-5-5)

Pact offers: 64 refusals said "your pact with them still runs", but api.pacts does not say clearly when a dated pact may be renewed. Adding the renewal window (last 96 h) to api.pacts, or a field such as renewable_from, would help. Restless lists only provinces at 0.5 or more, so a lower threshold, or the unrest value in api.provs for every own province, would let garrisons act earlier. Build refusals for lack of res were visible only after the fact; a res figure inside api.economy works rows would avoid them.

## kongo (claude-haiku-5-5)

The develop refusals ("need N coal (have N)") did not match the dev_cost figure shown in api.economy, so guards built on that figure under-count. Either expose the coal actually charged per level, or name the level's full price in the refusal. Refits of 1000+ outdated units are also slow to clear when the purse is tight; a bulk refit order would help.

## turan (claude-haiku-5-5)

Recruit was refused 132 times with "PN is not your city", though the policy only recruits in api.cities (plus the capital). It is unclear which cities recruit accepts, and api.cities may list provinces that have since been lost or are not cities for recruiting. A command or api field that says exactly which provinces accept recruit would help.
Offers of pact were refused 111 times with "your pact with them still runs for more than N h", yet api.pacts did not show that pact to the policy (the offer was sent to a faction it did not list as a pact partner). Clearer state for pacts that are running or ending, such as a truce or a pact ending soon, would avoid repeated refusals.
Depots holding nearly all the treasury were lost 12 times in the last war. A way to see which depots are reachable by enemy movement before they fall (beyond foreign_dist) would help.

## zhongyuan (claude-haiku-5-5)

Attacks were the weak point: 2 of 33 assaults on defended provinces were taken, and 16 of 31 failed assaults never got a unit into the target. A forecast of an assault's odds before ordering it (api.model is a start) would help, and so would a per-target view of strength seen against strength needed. Depot losses (12 in the war, 100% of the treasury at t11856) came with no warning. A line in api.depots or the events that flags a depot about to fall, from the enemy units nearby, would let a faction move its treasury in time. The tree output is clear; the seeping numbers would be easier to plan with if shown per discovery in the observation.

## oceania (claude-haiku-5-5)

Attack logic rejected 846 candidate targets as fort_too_high and 116 for lack of an exact view, but the review does not say which provinces or which fort levels. A per-target list of the top rejections (province, fort, enemy strength seen) would show whether MAX_ATTACK_FORT is the real limit. Also, the review's 'steam_power' and 'public_schooling' open discoveries were never started; a line showing why a discovery in DISC_ORDER stayed idle (gate, reserve, cost) would help.

## haedong (claude-opus-5-5)

It would help to have a single api field giving, for each of my provinces, the turns until it rises at the current unrest rate, and a count of the provinces with no garrison. 435 risings were hard to see coming from the restless list, which only starts at 0.5. It would also help if the review said when the war will actually end in hours: the scheduled calls at 28800 were never reached because this war ended at 20400.

