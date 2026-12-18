## cascadia (claude-opus-5-5)

The review would help more with a per-day line of income split (yield lost to overreach, remoteness, low integration) so a commander sees why 176 provinces gave 24 res a day. A field in api.tree for the res price at the current calendar step before starting would help. Also a direct api.people['admin_room'] (admin minus provinces) and a note of how many provinces rose per cause.

## anahuac (claude-haiku-5-5)

Trial forecasts (api.trial) would help before rewriting; per-province assault odds were hard to read from the summary alone.

## amazonia (claude-opus-5-5)

It would help to have a single api field per border province giving "units here vs units it can feed" with a recommended cap, so a front order cap can be tuned automatically. A clear breakdown of sea_trade (ports owned vs ports protected vs pirate share) in the review would also make warship needs obvious.

## germania (claude-opus-5-5)

A few things would help. First, an api field that lists my provinces close to rising, with their projected years to unrest 1, so garrisons can be planned before 2293 risings pile up. Second, a single "front reserve" query that shows how many front-order units sit behind the line and how many are idle. Third, a refusal-free way to ask for a road or rail link: a call that returns the missing stretches along a path, since most of my rejected commands were duplicate road and rail orders. It would also help if the review showed score components (territory yield against army), so it is clearer why 1060 provinces beat 1138.

## muscovy (claude-haiku-5-5)

The front command rejected a comma-joined list of unit types ("front inf,mil,..." matched nothing), so a per-type cap needs a selector that takes type lists, or a documented form such as 'land'. The review does not show why the treasury moved into a single forward depot, or why supply collapsed between days 175 and 275; api.army(1) by-type rows in the review would help. Assault results do not say which unit types engaged, which makes the failed assaults hard to diagnose.

## maghreb (claude-opus-5-5)

The review should say WHEN a policy was removed for being over the time budget, and the average and peak ms per call compared with the limit. Live access to that (api.cpu_ms or similar) would let orders throttle themselves before removal. It would also help to know whether api attributes such as provs are built fresh on every access.

## persia (claude-haiku-5-5)

recruit refusals ("PN is not your city") were the largest single loss in the review: api.capital is not always a city we hold, and nothing says which of our provinces can take recruits. A list of recruitable cities (or a recruit default that picks one) would help. Also, api.economy works entries do not say clearly that a province is busy with either kind of work, so the policy has to track it by hand. Otherwise the briefing and review were clear.

## hindustan (claude-haiku-5-5)

The research refusals were the costliest surprise: api.tree's 'cost' is the price without the strategic resources the engine buys automatically, so a check on cost alone fails often. 'res_now' is the full price; a note in the briefing that 'cost' excludes purchases would have saved a round of debugging. Garrison: the 'garrison' order puts at most one unit in each province, so provinces with garrison_need above 1 cannot be held by it. A way to station several units in one named province (or a garrison count per province) would help. api.count works well for this kind of check.

## siberia (claude-opus-5-5)

It would help to have an estimate of each met faction's total army size and income (even a rough one) in api.powers. Today we only see fronts, so we cannot tell that a faction like Germania is building thousands of units until it is too late. Recruit defaulting to the capital after the capital is lost causes many silent failures; a fallback to the nearest supplied city, or a clearer error, would help.

## zhongyuan (claude-haiku-5-5)

The research loop tries discoveries and upgrade lines blind. The war log shows 1652 refusals of "research: need N rubber" and 12 for steel, all of them costless but wasted calls. api.budget['open_discoveries'] already gives 'lacking' and 'can_pay_now' per discovery, so a filter on that would stop the repeats. Also, the late losses were depots lost with most of the treasury (109952 res in one hit at t53802-54491). A line in api.budget or api.depots saying how much of the treasury sits on the exposed depot would help when setting depot weights.

## oceania (claude-haiku-5-5)

The attack path never ran last war, and the review does not say why. Please report the refusal reason of each gate (no exact enemy view, fort too high, too weak, low odds) in the review, or expose it through api.count without a 60-name cap. Economy works limit (30) and one action per economy tick made the stockpiles of coal and steel useless; a single order that develops N levels would help. The upkeep brake fired 5271 times with 50k+ res in hand, and api.budget does not show which threshold it hit.

## haedong (claude-opus-5-5)

It would help to have a clear warning, as an event or an api field, when the capital is lost and recruiting defaults to a city we no longer own. Hundreds of refusals happened before anything showed it. An api field listing the strongest factions world-wide, by units and land, would help plan peace before contact. A per-province flag that says whether a rising is imminent (unrest > 0.8 together with the garrison shortfall) would also help.

