## cascadia (claude-opus-5-5)

It would help if api.budget showed research_speed in a prominent place, along with what holds it down (people against income, compared with the factions we have met). Last war we fell several ages behind and I could not tell why.

## granada (claude-haiku-5-5)

Reviewing the war was clear enough, but the army and economy views were hard to connect: it was not obvious how much of the purse went to upkeep until the final totals. A per-tick line of upkeep versus income would help. Refusal messages for accept/recruit were terse. api.budget's open_discoveries list is useful; a short note on how seeping interacts with the research queue would help plan slots.

## amazonia (claude-opus-5-5)

The front order with max<n> crammed tens of thousands of reserve units one step behind a single border province. They starved of supply and readiness fell to about 8. Could the reserve spread across all supplied land, or could api.fronts warn when the reserve is far bigger than what that province can supply? Another wish: a standing "invade overseas" order, like expand, that plans the landing itself.

## platina (claude-haiku-5-5)

Useful: api.army and api.count tallies. Hard to tune: no per-battle odds feedback beyond the final review, and api.model's assault fit gave optimistic odds in my last war. A cheaper way to see recent upkeep share over time would help.

## iberia (claude-haiku-5-5)

The review gives totals but not where the treasury sat when depots fell. A per-depot treasury history and the enemy distance at each depot's loss would help. api.depots shows foreign_dist, but nothing shows how fast it shifted during a war. Refused "need res" commands were counted but not tied to the state of the purse at the time, which made the research-timing problem hard to diagnose.

## muscovy (claude-haiku-5-5)

Manpower refusals (249x "recruit: need N manpower") suggested the affordability check was not matching the engine's manpower cost; a per-type manpower figure in api.unit_costs that includes upkeep or the 5% surcharge would help. Depot weighting also needs a clearer picture: api.depots shows weight and share, but not how much of the treasury a depot would lose if taken, before the fact. A probe for "would this assault succeed" with the true odds would also help.

## maghreb (claude-opus-5-5)

It took a long review to see that discovery time is counted in years, so falling behind late in the war costs thousands of hours per discovery. A warning in api.tree when a discovery's hours are far above the age's median would help. A projected year of reaching each age would help too. "Treasury lost" figures in the depot lines looked larger than anything I ever held. Please explain how those numbers are counted.

## nilotica (claude-haiku-5-5)

The review shows research slots as busy 17 times, but the policy never exposes which slot holds which project. A call such as api.research_slots or a clearer refusal would help. The full assault breakdown by unit type and terrain would also make it easier to tune attacks.

## abyssinia (claude-haiku-5-5)

The review shows aggregate numbers but not which front or depot lost the war. A per-province loss timeline with the cause and attacker, and a note on whether depots were inside or next to enemy land, would make it much easier to pick a targeted fix. api.depots' foreign_dist helps, but a loss list that includes it would be clearer.

## austral (claude-opus-5-5)

An event or api field showing when a pact partner has troops massing on our border would help. Our front order counted pact borders at only 0.3 weight, so Kongo's break was fatal. It would also help to know whether a pact ended through a break or simply ran out.

## hindustan (claude-haiku-5-5)

The review does not show which depots were exposed before they fell, or how the treasury was divided. A per-depot line for foreign_dist and treasury share at each depot loss would help. The 10,816 "research_skip_unpayable" counts are hard to read: a line showing which discovery or upgrade was blocked, and by what resource, would make the cause clear.

## turan (claude-haiku-5-5)

The review is clear. Two requests: a per-faction view of where my treasury sits (which depot holds what share, and which depot is next to foreign land) before a depot falls, and a warning from the engine when the bank grows large while the army is below its target. Calls to api.cmd for offers already pending return a refusal that is hard to tell apart from a real error; a distinct code would help.

## haedong (claude-opus-5-5)

The rules say only one discovery can run at a time and the other slot is for unit lines. Please make clear whether upgrade lines can fill both slots and so block discoveries. It would also help to show a timeline of research_speed in the review, so a faction can see why it fell behind in technology.

