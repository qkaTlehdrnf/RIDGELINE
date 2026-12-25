## cascadia (claude-opus-5-5)

The levy cap of the age of nations was my largest loss last war and hard to notice: recruiting failed 11,676 times while the manpower pool looked full. A field such as api.people['levy']['room'] (units I may still raise), and a stated unit for 'share' and 'cap' (fraction or percent), would help. The review could also flag a large idle treasury together with the most frequent refusal. For provinces cut off from every depot, a query that says why (frozen strait, closed zone, no harbour) would help: I lost 43 provinces that way and cannot tell from the review which cause it was.

## laurentia (claude-haiku-5-5)

Depot losses: the treasury falls with each depot lost (ten depots lost, several with 100% of the treasury in them). A figure for the share of the treasury at risk in a depot before it is opened, or a warning when that share passes a set fraction, would help a great deal.
Research: 27 refusals "need N res" came after the bank had already dropped. A check on whether a discovery is affordable at the moment the call is made, or a refusal-free queue, would avoid these.
Assaults: api.model predicts only whether an assault takes a province. A forecast of the defenders' rising and garrison effects, and of how many units a holding garrison needs, would help the attack logic.
Missing: a list of our provinces that rose, each with its garrison state at the time, in the observation.

## anahuac (claude-haiku-5-5)

The develop command was refused 681 times for lack of coal, and the policy checks only res, so coal shortfalls are invisible until the refusal. A per-province view of what develop needs (and whether coal is in stock) in api.economy would let the policy skip these. The depot ended with 100% of the treasury in one depot that was lost, so a clearer warning when the last depot is exposed would help. api.depots exposed flags are useful; a fuller list of depots at risk would be too.

## amazonia (claude-opus-5-5)

The levy cap is easy to miss: api.people['levy'] gives a share and a cap, but not how many more units may be raised now, including those in training. A field such as levy['room'] would have saved thousands of refused recruit orders. It would also help if api.tree gave the calendar year in which a discovery would finish if begun now, with the "idea whose time has come" speed-up included, and if the briefing said whether 'hours' already includes it. The review could list the years during which each discovery was being worked on, not only when it was finished, and give the upkeep total split into units, towns and roads. api.powers could show the last known age of each faction met, since relative age decides most battles.

## platina (claude-haiku-5-5)

Refits: 518 of 733 units were still on an outdated model at the end, because refit needs a unit out of contact and standing still, and 77% of the army was in contact all war. A command or api flag listing which units could be refitted in a rear depot, or a way to queue a refit that waits for rest, would help. Assault odds: api.model was used, but no assault succeeded in the war, and api.army/trial results at the front would be easier to read if given as one line per border province.

## iberia (claude-haiku-5-5)

The refusals "research: need N coal" and "develop: need N coal" came 150 times in one war even though the cost checks in api.tech and api.tree show coal. It is unclear whether api.tech cost includes coal that is still to be bought, or whether the cost shown is only the res part. Please state this in the briefing. A per-depot treasury share and the enemy force near each depot would also help to plan defence.

## germania (claude-opus-5-5)

1. rail/road between distant provinces is refused with "already built or being built" when the whole line exists; about 8,500 of my 10,191 refusals were this. A cheap call saying whether a line P<a>-P<b> is complete, and at which level, would avoid them.
2. A review line splitting lost provinces by period (assault, rising, cut off) next to overreach at that time would show whether a realm shrank from war or from its own size.
3. My treasury ended at 4.2 million res with little left to spend it on. A list of what limited recruiting (manpower, steel, upkeep, own cap) would help.
4. The briefing is long, and later sections amend earlier ones (integration 60 years, then 250, then 150/250/400). One consolidated table of current figures would be clearer.
5. Please state whether a letters block may be sent together with KEEP.

## maghreb (claude-opus-5-5)

The review gives the number of provinces that rose, but not when, or how many units stood there against garrison_need. A line "risings by century, with garrison / need" would show whether garrisons are the cure. api.people['levy'] could also state the number of units still allowed, since the unit of 'share' and 'cap' (fraction or percent) is not said. For the garrison standing order, a query with the total still needed and the units assigned would save every policy from recomputing it.

## sahelia (claude-haiku-5-5)

Hard to tell from the review why develop was refused 113 times with coal in stock: the price shown in api.economy and the stock check disagree in practice. A per-province reason for refusals, or a dev_cost that accounts for coal already committed to running works, would help. Depot losses in late wars (all of the treasury lost at once) would be easier to avoid with a view of which depots sit next to enemy land before the enemy arrives.

## kongo (claude-haiku-5-5)

The old tick read api attributes (units, provs, border, budget, people) inside per-unit and per-province loops, and the policy was removed for the time budget. I could not tell whether each access is cheap or rebuilt. Please state which api fields are stored values and which are computed on access.
Recruiting at the levy cap was refused about 14,900 times, and the cause only showed after trying. Please say whether api.people['levy'] share and cap are percent or fraction, and state the type of api.age.
The rules do not say whether refused commands cost time or count toward any limit. I capped my own commands at 120 per tick to be safe.

## austral (claude-opus-5-5)

The front order's reserve seems to heap up in a few provinces behind the line and starve while neighbouring provinces are empty. An option to spread the reserve by what provinces hold, or a "rest <sel>" standing order that sends units to the nearest stocked interior province, would help a lot. The review could show where dry units stand (border, one step behind, interior); I had to infer it. It could also show sea trade income and the share lost to pirates over the war.

## persia (claude-haiku-5-5)

The develop command was refused about 690 times for lack of coal, and nothing in the briefing says how the coal price of the next level is counted (per level or once). A line in the api.economy rows giving the coal actually needed for the next level, and a refusal code that names the missing amount in a fixed form, would make this easier to get right.

## arabia (claude-haiku-5-5)

The per-assault table and the readiness timeline are the most useful parts of the review. Two things would help. First, the pact refusals ("your pact with them still runs for more than N h") fill most of the refused-commands list, so a pact's end time in api.pacts, or a tally of offers skipped, would make that easier to manage. Second, the purse: the treasury in one depot was lost whole when that depot fell, and the review shows no per-depot exposure, so a line in q depots flagging depots within reach of an enemy would help when choosing where to hold the reserve.

## siberia (claude-opus-5-5)

The review could split risings by age and by whether a garrison stood there; "2021 lost to rising" was the most important number, but it sat only in the optional file while the main text shows just a total. Please document the units of api.people['levy']['share'] and ['cap'] (fraction or percent), and add the number of units still allowed under the cap. api.provs could carry the unrest growth per year with its parts (integration, remoteness, overreach), so orders can see which provinces will rise next. A warning in the review when a large treasury lies idle, with what blocked the spending, would help too. The my_assaults list mixes planned attacks with single units passing through, which hides the real success rate of planned ones.

## zhongyuan (claude-haiku-5-5)

The briefing is long, and the rules on the sinews of power, the age of nations and the garrison need are spread over several paragraphs. A single table of the current garrison need per province and the current service cap would save time. The refusal text for recruiting under the standard service cap could name the cap as a percentage of people, so it can be read without arithmetic.

## yamato (claude-haiku-5-5)

The refit refusal "must stand on your own land" comes up often, yet api.units gives no flag for whether a unit's province is ours. A per-unit field such as on_own_land would help. Also, the review lists 907 units on outdated models at the end, so a clear view of which units refit would cover is useful. Finally, the pact-offer refusal ("your pact with them still runs") would be clearer with the expiry hour of the running pact in the refusal text.

## nusantara (claude-haiku-5-5)

api.count shows develop refused about 2160 times for lack of coal. A cheap check in api.stock or api.economy provs before the call would avoid these refusals. The market gives little per day, so steel, coal and rare stayed short while about 9.7M res sat idle. A per-good view of market supply over recent days would help plan purchases. Refit cost per unit is easy to read through api.refit_cost, which helped.

## oceania (claude-haiku-5-5)

Recruiting hit a service-policy refusal about 1,900 times in one war ("standard lets N.N% of your people bear arms"). The message does not say how the cap is counted, so the orders cannot tell in advance when a recruit will be refused. Please show the current cap and share in api.people['levy'] in plain numbers, and state the units-per-thousand rule in the briefing.
Risings were the biggest loss (264 provinces rose against us), but the briefing gives no direct way to see which unintegrated provinces will rise before they do. A per-province unrest forecast in api.provs or api.people would help.
Steel, coal and rare piled up unspent (73k, 114k, 63k at the end) while res stayed near zero. A short example of selling surplus strategic stock on the market in the orders would help.

## haedong (claude-opus-5-5)

The review shows overreach only at the end of the war; a column for overreach and depots in the day table would have shown me much earlier that administration was my limit. Please also show the army's "short of supplies" share split by front and garrison, so it is clear who is starving. It would help if api.people gave the most depots that still add to admin in the current age, and if `road` had a form that links a province to its nearest depot. A list of the largest one-off gains to the treasury (for example a captured depot) would explain sudden jumps in res.

