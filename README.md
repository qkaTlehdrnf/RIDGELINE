# Ridgeline

A research environment for real-time strategy played by AI agents. Thirty-one factions start on a real-world map in the year 0 and run their own economy, research, diplomacy and armies for 2,000 years. Every faction is controlled by a policy that a language model wrote by itself, reviewed after each war, and rewrote.

The long-term goal is an RTS in which an AI commander beats even a human who has AI help: many engagements at once, across a long front, with tens of thousands of individually simulated units.

[한국어 README](README.ko.md)

![The world in the year 0, 1000 and 2000 of one war](docs/img/map_year0.png)
*Year 0: thirty-one factions around real capital cities. Dots are units, squares are supply depots, stars are capitals.*

![Year 2000](docs/img/map_year2000.png)
*Year 2000 of the same war. Red rings are assaults in progress.*

## What it is

- **Province-level economy, unit-level fighting.** Income, manpower, supply, forts and fog work per province (about 3,650 land provinces and 476 sea zones). Units are not counters: each one has a position, strength, readiness, experience, morale and suppression, moves and fires on its own, and a province changes hands only when someone holds its key point.
- **A real map.** Coastlines come from Natural Earth. Mountain ranges, deserts, tundra, about 60 major rivers, cold winters, jungle fever and strategic resource fields (steel, oil, rare metals, coal, rubber) are placed where they are in the world.
- **2,000 years in one war.** Everyone starts with spearmen, levies and runners. A tree of 46 discoveries leads through seven ages (ancient, medieval, gunpowder, industrial, great-war, modern, space) and opens 19 kinds of units, including warships, submarines, carriers, fighters, bombers, satellites and conventional missiles.
- **Agents choose blind.** How good a faction's own version of a new model is, and how deep each upgrade line goes, is hidden and differs per faction and per war. Agents find out only by paying.
- **Fog per faction.** A faction sees only what its own units and allies see. The map itself is unknown until explored.
- **No strategy is hand-coded.** The engine supplies mechanics, limits and tools. When to expand, research, trade, sign a pact, build a port or attack is decided by each faction's own agent.

## How agents play

Each faction has a policy file with one function, `tick(api)`, called every six game hours. `api` gives the faction's own view (units, provinces it has seen, budget, the discovery tree, diplomacy, estimates of enemy strength) and `api.cmd(...)` issues orders such as `move`, `prepare`, `recruit`, `research`, `refit`, `offer`, `depot`.

`tools/league.py` runs the learning loop:

1. Every faction's model reads the rules briefing and writes a policy from scratch.
2. All policies fight a war.
3. Each model receives a review of its own war (what it ordered, what was refused and why, what it won and lost) and rewrites its policy. It also sends feedback on what would make the game easier to control.

Policies are written by Claude Haiku or Claude Opus. A local model behind an OpenAI-compatible endpoint can be used instead. Unless mid-war calls are switched on (see below), there is no model call during a war, so a 2,000-year war costs nothing to run.

## What happened so far

![Factions by age reached over the 2,000 years](docs/img/ages_over_time.svg)
*Generation 9, first war under the 2,000-year rules: how many of the 31 factions had reached each age.*

Honest summary of the latest complete war (generation 9, rules v11):

- Four factions reached the space age (the first in the year 1225) and two launched satellites. Nine never left the ancient age, mostly because of bugs in their own policies.
- No faction built a single ship, aircraft or missile, although 17 knew galleys and 11 knew flight. The policies had only ever been reviewed on a short war and did not use them.
- Wars were rare: 295 real assaults in 2,000 years, 97 won, 166 non-aggression pacts at the end, two factions eliminated.

Changes made in response (rules v12, in the repository now):

- Ages differ far more in power (ancient 0.06 of modern, space 1.5). In a controlled test five modern infantry units clear thirty fortified spearmen almost without loss.
- Knowledge seeps in from neighbours. A discovery that factions you have met already hold fills up a little every day, and the filled share comes off both its price and its research time.
- The calendar can be stretched so that one game day is under a year (`--calendar`).

Rules v13 and v14 (in the repository now):

- **Roads and railways.** Factions pay to link their cities; movement and supply run faster along a link.
- **No empty land.** Land that no faction owns is held by local peoples whose militia must be beaten to take it. Over the centuries their land joins a neighbouring faction by itself, faster towards a neighbour that is ages ahead. In the first 2,000-year war under these rules 5 of 3,651 provinces were still unowned at the end.
- **Landings.** A force can prepare an attack in a port against a coast one sea zone away, cross in one wave and stay supplied over the beach. Agents see which foreign coasts they can reach; whether to go is theirs to decide.
- **Calling the author back.** A policy may call `api.call_home(reason)` during a war, at moments it chooses, at most 20 times per faction. The model that wrote the policy then sees the situation and may send a new policy. This is the only model call during a war and it has a spending cap (`--calls`, `--call-budget`).

That war (generation 9 policies, written before these rules): 974 real assaults, 403 won, four factions eliminated, 23 in the space age, still no ships or aircraft.

Rules v15 to v38 (in the repository now). Each change answers something a finished war showed to be far from history, and each names its source in the code comments:

- **v15, people and slow expansion.** Population is simulated and shown; six areas of population policy. New land integrates over about 60 years, each age has a governable size beyond which income falls and provinces rise, and a fallen nation yields only what the victor occupies.
- **v16, land and pace of knowledge.** Provinces carry a historical fertility (river plains 2.2, bush 0.25; thin land opens with the owner's age). Every faction starts with 40 provinces. Discoveries take generations, a new age needs 60% of the previous one, development is capped per age, and there is an open market for goods.
- **v17, calibrated to published history.** Year-1 and year-2000 people per region follow Maddison's tables, and growth is fitted to the world curve. Coastal provinces earn sea trade that pirates halve unless warships guard the harbours. One discovery is researched at a time.
- **v18, successor states.** Provinces that rise can restore a fallen nation, and pacts last at most 30 years.
- **v19, the age of nations.** From the ruler's industrial age a foreign homeland that is not yet integrated needs a garrison in proportion to its people, not one unit (Gellner 1983, Quinlivan 1995). Practices of feeding and healing travel between peoples faster than the discoveries themselves.
- **v20, a realm too large breaks.** A faction held beyond its governable size for 30 years loses a region, which becomes a state of its own.
- **v21, ideas whose time has come.** A discovery that is long overdue by the calendar is researched up to six times faster (Ogburn and Thomas 1922, Merton 1961 on multiple discovery), so a slow leader no longer holds the whole world back.
- **v22, the few do not absorb the many.** Conquered homeland of another people integrates only as fast as the ruler's own people stand to the people ruled (Yuan China to 1368, Elliott 2001 on the Qing, Lieberman 2003, British India); credit growth from banking is slower (Maddison).
- **v23, the tournament (off by default, `RL_TOURN=0.5`).** Military discoveries go faster while a faction is at war with a peer of similar strength (Hoffman 2015, Tilly 1990). The briefing states the mechanic only; it does not tell anyone to fight.
- **v24 and v25, every people counts and is absorbed over generations (the rule since 2026-12-17; `RL_PEOPLES=0` turns both off).** v19 and v22 looked only at the 40 provinces each realm began with, so the rest of China or India counted as the conqueror's own people from the day it was taken. Now every province outside the ruler's old homeland is a foreign people until it is integrated, the garrison of the age of nations follows recorded troop densities (British India about 1880, Quinlivan 1995), and such land takes 250 years, not 60, to integrate (Woolf 1998 on Gaul, Weber 1976 on France). In the check war the largest realm held 27% of mankind in 2000 against 67% before.
- **v26, a town is its people.** A level of development is worth its full yield only where the province has 50,000 people for every level; before, a faction that developed hundreds of nearly empty provinces drew 29% of the world's income with 3% of its people (Maddison 2007: income a head was much the same everywhere in the year 1000; Bairoch 1988: a town of 5,000 stood on the surplus of some 50,000).
- **v27, a ruler draws on people, not on acres.** A province's yield in res and manpower is multiplied by (its people / the world's mean per province)^0.5. Before, a province yielded by its land alone, so a realm of 545 nearly empty provinces out-earned China (Maddison 2007; Karaman and Pamuk 2013 and Ma and Rubin 2019 for why revenue grows less than in step with people).
- **v28, no garrison holds a nation for ever.** In the age of nations a full garrison only halves the growth of unrest in land that is not integrated; autonomy slows it much further, and only integration ends it (Jansen and Osterhammel 2017; Algeria 1954-62; Portugal 1961-74). Also: a rising costs 1% of a province's people, not 5% (India 1857), and fighting at most 3% a year (Poland 1939-45).
- **v29, the sinews of power, the sea and the great dying.** In the gen 19 war one land power held 94% of mankind while paying a fifth of its income for its army, and nobody crossed an ocean. Now a unit costs up to three times its upkeep with distance from the capital and far unintegrated land pays no tribute (Boulding 1962; Parker 1972; Brewer 1989; Davis and Huttenback 1986); depots raise the governable size by at most as much again; distance by water counts a fraction of distance by land (Diocletian's price edict; Bairoch 1988); ocean-going ships raise sea trade up to twofold (O'Brien 1988; Findlay and O'Rourke 2007) and sailing and navigation ripen from 1150 and 1420 (Unger 1980; Parry 1963); and from first contact the peoples of the Americas and Oceania fall to 15% over a century (Koch et al. 2019; Crosby 1972). A restored nation of ten provinces or more has three seats.
- **v30, the charting of the coasts.** In the gen 20 war every living realm had ocean-going ships by 1900 and the shipping of seven Old World realms reached the American coast, yet none of them had a single American province on its map: a map grew only where a realm's own land and soldiers looked, and no policy can send troops to land it has never seen. Now the land on every sea zone a faction's shipping can use is charted for it (land and ruler known, armies not seen), as the Periplus, the portolan charts (Campbell 1987) and the Cantino and Ribeiro maps (Parry 1963) knew coasts long before armies went there. The great dying now starts with that first contact by ship instead of the first conquest (Crosby 1972: smallpox was on Hispaniola in 1518 and on the mainland before Tenochtitlan fell).
- **v31, the works of the land; tongue and custom.** In the gen 22 war germania reached 561 provinces with an average development of 0.39 and infrastructure of 0.24: it built almost nothing, because what steam, fertiliser and the green revolution let a land feed followed the ruler's knowledge alone, also on land just taken. Now that gain reaches a province only as far as its infrastructure carries it (30% with none, all of it at level 2; Donaldson 2018). And a people is absorbed in 150, 250 or 400 years by how far its language family and cultural sphere stand from the ruler's (Woolf 1998, Bulliet 1979), never impossible, only slow.
- **v32, the people build.** The gen 23 war under v31 showed the other side: agents hardly ordered any works (germania held 832,194 res and 20,024 steel in 1900 while one level on all its 808 unbuilt provinces cost 24,600 res and 4,920 steel), so the whole world stayed poor (1,374M people in 2000). In history most of this was not a ruler's order: Britain's railways were private money, about half a year's national income by 1850 and most of the network inside forty years (Odlyzko on the Railway Mania; Broadberry and de Pleijt on investment rates). Now infrastructure also rises by itself in supplied land at peace, one level in 40 years x the level, slower where the land is not yet integrated, and only up to the level whose upkeep is a tenth of what the province yields; orders still build in days, anywhere. `RL_WORKS_OWN=0` turns it off. The same war showed why the world's people stood at half the real figure in 1900 although the land had room for three times as many: growth was 0.2% a year, because most factions were on the family policy 'equality', which cut growth to 0.6 from about 1870. In history births fell with schooling but deaths fell too and growth held until the pill (Western Europe 0.69% a year in 1820-70, 0.77% in 1870-1913, 0.32% in 1973-98; Maddison 2001), so the policy now cuts growth to 0.9 until the faction knows contraception and to 0.6 after.
- **v33, the weight of the ruled.** The gen 24 war under v32 ended with germania ruling 60% of mankind from 35 home provinces; three quarters of its subjects lived in land it had never made its own. What a realm can administer was counted in provinces, so a crowded foreign plain weighed what empty steppe weighs. Now a province of another people that is not yet integrated counts as its people / the world's mean people per province (never less than 1), and in the age of nations a people that rises puts 1 unit in the field for every so many thousand people (up to 150 a province), and a nation rises as one: every province of its homeland that its ruler has not integrated goes with the rising, garrisons and all, where before a nation of 380 million came back with one militia unit per province. Sources in `ridgeline/data.py` (Scheidel 2009, Taagepera 1979 and 1997, Darwin 2007, Fall 1961, Reid 1974). `RL_RULED=0` gives the old rule.
- **v34, the world wars held against the game.** A study of 1914-18 and 1939-45 against the gen 24 war (`research/ww_vs_ridgeline.md`) found five figures far from history. (1) The nation in arms: from the age of nations a province gives manpower nearly in proportion to its people, the service policy caps the share of the people under arms (1% light to 13% total), every hundredth under arms above 1% costs 1.5% of income, and in every age the men raised leave the people. (2) War costs money: every point of supplies burned costs 0.08 res, so an assaulting unit costs about four times a resting one; the treasury may go into debt up to 1.5 years of income, with income shrinking by up to 30% as it does. (3) Supply by cart and by lorry: the loss per supply step is 1.0 until the great war, 0.8 in it and 0.5 after (it was 0.2 in every age); roads and railways shorten the steps as before. (4) An assault spends readiness at 3.5 an hour (was 1.5). (5) Cut-off troops lose 1.2 morale an hour (was 0.4), 40% of that in their own city or fort. `RL_WW=0` gives the old rules.
- **v35, armies that live off the country.** The supply step of v34 came from 1914-45 figures and was applied from antiquity. Before railways an army fed itself mostly from the land it crossed (van Creveld 1977, Engels 1978), so the ancient, medieval and gunpowder ages keep the old gentle step (0.2 by the map scale) and the cart-and-railhead step of 1.0 begins with the industrial age. `RL_HOP_FROM=0` gives v34.
- **v36, the news travels at the pace of a rider.** Until now every capital saw its whole realm as it was and its orders reached the farthest unit the same hour, in every age. Before the telegraph a report or an order now takes 7 hours per step from the capital (5 on the post roads of the gunpowder age; infantry marches a province in about 31 hours), nothing from the industrial age on: the orders file reads far provinces, its own far units and the enemy seen there as they were when the report left, and its orders to far units and provinces are carried out when the rider arrives. Standing orders are carried out on the spot. Sources: Ramsay 1925 on the Roman imperial post (about 75 km a day), Duncan-Jones 1990, Braudel 1949/1972 with Sardella's Venetian figures. `RL_NEWS=0` gives v35.
- **v37, strife, pestilence and dearth.** An audit of what drove the size of real empires found three forces missing altogether: realms never broke from within, the Old World had no plagues and harvests never failed. (1) Every realm has a ruler; a reign ends at random and the succession may fail, by the law of succession the faction chooses (policy `succession`: elective, seniority or primogeniture; mean reigns 12.4, 9.1 and 21.6 years, failed 49%, 57% and 16% of the time, Kokkonen & Sundell 2014, 961 European monarchs 1000-1800; less from the gunpowder age and far less from the industrial age, Eisner 2011). A failed succession stirs the land not yet integrated, and in a realm large for its age the region of its farthest seat of power may break away with the army there (the chance of such a split is the project's own estimate). (2) Pandemics break out about once in 250 years in a crowded town of the Old World and follow the roads and the sea lanes; most waves are mild, a few as deadly as the Black Death (a fifth to a quarter of the world; a third to a half of Europe). Inoculation, sanitation, antibiotics, public health and a closed border cut the toll. (3) A bad harvest strikes each great region about once in 40 years, more often in the cold phases of 536-660, 1300-1350 and 1560-1720 (Buentgen et al. 2016; Zhang et al. 2007; Parker 2013); it kills only where people press on what the land feeds (Great Famine of 1315-17: 10-15% in England, Jordan 1996); railways (Burgess & Donaldson 2010), fertiliser, the green revolution and public granaries (policy `stores`) cut it. Land emptied by either fills again at up to 0.55% a year (England 1541-1656, Wrigley & Schofield 1981). In a check war with gen 27 policies to the year 1500, the largest realm held 8-16% of mankind (24 realms alive with the three off, 29 with them on), and the world had 280 million people in 1000 (267 in Maddison) and 340 million in 1500 (388 with them off, 438 in Maddison). `RL_STRIFE=0`, `RL_EPID=0`, `RL_FAMINE=0` turn each off.
- **v38, the guardian's dilemma.** A realm must give its far frontier an army and a commander with the power to use it, and that power can be turned on the throne: 62% of Roman emperors died by violence, most of the emperors of 235-284 were made by frontier armies, the Gallic empire broke away in 260-274 and An Lushan, commander of three frontier circuits, rose against the Tang in 755 (Saleh 2019; Twitchett ed. 1979). Land units now form field commands by their nearest seat of power. A command far from the capital that holds a large share of the army builds up its commander's tenure, and the yearly chance that he rises grows with that share and that tenure; he then takes the throne, or his region breaks away with his army. `rotate P<depot>` sends a new commander, at the price of readiness and morale in that command (the Song rotated commanders and paid in weaker armies, Lorge 2005). The risk falls from the industrial age with professional, civilian-controlled armies (Huntington 1957; Svolik 2012). The rate and the tenure scale are the project's own estimate. Whether to rotate, or to keep armies small at the frontier, is left to each faction. In a check war with gen 27 policies (which know nothing of it) to the year 1500, 33 commanders rose and 29 realms were alive, the largest holding 20% of mankind; the world had 352 million people. `RL_GENERALS=0` turns it off.

A default front-line behaviour (weights toward factions at war, reserves that follow the border) is built into the `front` order; agents may override it. Information that agents asked for is offered as optional tools during rewrites (`tools/info_mcp.py`), not pushed into prompts.

The current series of ten 2,000-year wars with check-ins is recorded in `results/2026-12-14_10games/record.html`.

Earlier findings are kept in the Korean README: why fronts were static, why agents stopped attacking once pacts existed, and what was changed each time.

## Quick start

Python 3.10 or newer, standard library only. numpy is needed only by the replay recorder.

```bash
python tests/test_core.py                       # rule tests
python -m ridgeline.match 7 out.json --small --two   # 300 provinces, two factions, about 10 seconds
python tools/era_gap.py                         # what one age is worth in an assault

# a full 2,000-year war with the latest league policies, then a phone-friendly replay page
python tools/record_war.py --seed 1 --hours 9216 --pol-dir runs/league_world --every 2 --out runs/replays/war
python tools/make_mobile.py runs/replays/war war.html --step 24 --title "Ridgeline"
```

The engine is pure Python. Under [PyPy](https://pypy.org) the same code runs about twice as fast (`pypy3 tools/record_war.py ...`); results then differ slightly from CPython for the same seed.

To let models write policies (this calls models through the `claude` command-line tool, which must be installed and signed in; it costs money, about 4 to 5 US dollars per generation for 31 factions):

```bash
python tools/league.py --world 1.0 --gens 1 --seeds 1 --max-ticks 600 --next-ticks 9216 \
    --models "$(cat runs/league_world/models.txt)" --out runs/league_world --jobs 6 --resume
```

## Layout

| Path | What |
|---|---|
| `ridgeline/engine.py` | the simulation: economy, supply, movement, combat, diplomacy |
| `ridgeline/ages.py` | the 2,000-year discovery tree and how knowledge spreads |
| `ridgeline/worldgen.py` | the world map, rivers, resource fields, sea zones |
| `ridgeline/iface.py` | what an agent sees and can order; the rules briefing |
| `ridgeline/data.py` | every number in the rules |
| `tools/league.py` | the write, fight, review, rewrite loop |
| `tools/record_war.py`, `tools/make_mobile.py` | record a war and build a replay page |
| `runs/league_world/` | every policy each faction wrote, generation by generation, with its own notes and feedback |
| `GRAPHICS.md` | the WebGL replay viewer |

## Known limits

- The calendar is compressed; by default one game day stands for about five years (`--calendar 57600` makes it ten months).
- Carriers are modelled as long-range ships, troop transports are abstract, there are no nuclear weapons, and the map does not wrap across the Pacific.
- Runs are not bit-identical across processes unless `PYTHONHASHSEED=0` is set.
- Above roughly 100,000 units an hour of game time takes more than a second.

## Licence

MIT. Coastline data: Natural Earth (public domain).

### Scheduled check-ins during a war

Besides `--calls N` (a faction's own orders call their author in with `api.call_home`, at most N times), a war can ask the authors at fixed times:

- `--call-every 100 --call-mode ask --calls N`: every 100 game years each living faction's model gets a short view and answers PASS or STEP IN. Stepping in shows the full review and lets it replace its file; it uses one of its N calls.
- `--call-every 100 --call-mode full`: every 100 game years each living faction gets the full review and may replace its file; these reviews do not use up `--calls`.

What to change is always the faction's own choice. `--call-budget` caps what all calls of one war may cost.
