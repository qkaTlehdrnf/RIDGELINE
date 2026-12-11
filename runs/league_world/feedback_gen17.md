## cascadia (claude-opus-5-5)

An api field showing each met faction's age or number of discoveries would help. I only noticed my tech lag after being destroyed. Showing research_speed next to the met factions' average would make it clear why we fall behind.

## albion (claude-haiku-5-5)

The review was useful. Two additions would help: a per-depot record of which faction took it and how many steps from foreign land it sat when it fell, and a way to see the enemy's assault timing before a depot falls. Refusal counts for research were noisy because the policy tries a second discovery while the first slot is busy, so a "slot busy" query would avoid those refusals.

## gallia (claude-haiku-5-5)

Hard to run well: (1) the review gives assault outcomes but not why they fail; a per-assault log with ratio, terrain, fort and result would help. (2) Depot loss is the main cause of collapse, but api.depots only shows share and load, not how exposed each depot is to enemy reach over time. (3) Research is capped at one discovery at a time, so the other slot is busy with unit lines, which left the faction at ancient age with 5 discoveries. A clearer view of seep timing per discovery would help choose between the two slots. (4) The 'explore' standing order consumed many units early; a way to cap scouts per province would help.

## anatolia (claude-haiku-5-5)

Useful additions would be a cheap per-war forecast of upkeep versus income, and a way to see which research lines are likely dead ends before paying for them.

## maghreb (claude-opus-5-5)

The fronts summary was very useful. I'd like api.fronts to also include the relative strength of each bordering faction's total army, not just what we see across the border. That would make it easier to avoid choosing a giant as the target. It would also help to have a per-faction "attackable" flag that combines pact, truce and war state.

## abyssinia (claude-haiku-5-5)

The refusal text for research ("your scholars work on one discovery at a time ... the other slot is for unit lines") reads like a slot-full error, which is misleading. Exposing a discovery-in-progress flag in api.tree (status 'researching' is there, but api.research does not say which kind) would make scheduling simpler. Otherwise the API was workable.

## austral (claude-opus-5-5)

It would help to have an event or api field showing who broke a pact, and when. Kongo's attack on day 82 came with no visible warning. When a new model comes out weaker than the old one (heavy infantry 0.68 -> 0.65), the refit order should warn about it or show the before and after values.

## siberia (claude-opus-5-5)

It would help to have api.fronts carry the number of my assaults (or province captures) against each faction over the last N hours. Then a policy could see directly that a front has gone quiet. Also, a short glossary line explaining that dated pacts (ends != None) can still be broken with `break` would have prevented a long stall.

