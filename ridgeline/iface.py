"""Agent-facing interface for Ridgeline v2: one Session per player.

  brief()          rules + province table + command grammar; send once (cacheable prefix).
  obs("full")      compact text of everything the player knows.
  obs("delta")     only lines that changed since the last obs() call, plus new events.
  act(text)        command lines -> terse result.
  query(text)      on-demand detail.
  set_policy(...)  install/replace a standing-order program (python, tick(api)) that runs inside the engine.
  obs_json()       verbose structured state (baseline for token comparison / tooling).

Two ways to drive units, usable together:
  1. policy: a program written before the game (or rewritten during it) that issues orders every few hours.
  2. live commands: an agent that looks at the delta every few seconds and overrides or redirects.
"""
import heapq
import math
import re
import time

from . import data as D
from . import society as SOC
from . import ages as A
from .mapgen import ascii_map


class _Hung(BaseException): pass


def _guard(seconds, old=None):
    """Wall-clock limit for one call into a policy file (main thread, where the system has alarm signals; elsewhere no guard). _guard(0, old) clears it."""
    import signal, threading
    if not hasattr(signal, "setitimer") or threading.current_thread() is not threading.main_thread(): return None
    if seconds <= 0:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if old is not None: signal.signal(signal.SIGALRM, old)
        return None
    def hit(sig, frm): raise _Hung()
    prev = signal.signal(signal.SIGALRM, hit); signal.setitimer(signal.ITIMER_REAL, seconds); return prev

CODES = tuple(D.UNITS)


def _need(d):
    return "%s + %s" % (_cost(d["cost"]), " > ".join("%s %d" % kv for kv in d["needs"]))

def _cost(c): return "+".join("%d %s" % (v, k) for k, v in c.items())


def _ids(ids):
    ids = sorted(ids); out = []; i = 0
    while i < len(ids):
        j = i
        while j + 1 < len(ids) and ids[j + 1] == ids[j] + 1: j += 1
        out.append(str(ids[i]) if i == j else "%d-%d" % (ids[i], ids[j]))
        i = j + 1
    return ",".join(out)


def _counts(c):
    return " ".join("%s×%d" % (k, c[k]) for k in CODES if k in c)


class CmdError(Exception):
    pass


class Session:
    def __init__(self, game, pid):
        self.g = game; self.pid = pid; self.p = game.players[pid]
        self._last = {}; self._ev = 0
        self.policies = {}
        self.model = {}             # learned parameters (plain JSON data) handed to policies as api.model
        self.front = set()          # unit ids under the automatic front-line order
        self.garrison = set()       # unit ids under the standing order to hold your own land, one to a province, the most restless first
        self.resting = set()        # front units pulled back to recover
        self.front_cap = 0          # 0 = no limit; else the most front-order units that stand in one border province (the rest wait one step behind)
        self.counters = {}          # the policy's own tallies (api.count): shown back to the faction in its review
        self.calls_left = Session.CALLS; self.call_req = None; self.call_log = []      # the policy may call its author back in during the war (api.call_home); served by whoever runs the war
        self.expand = set()         # unit ids under the standing order to keep taking neutral land
        self.expand_x = 3.0         # a party sent against a free province is this many times the strength of the people seen there
        self.expand_to = {}         # unit id -> province the commander picked as the area to expand around
        self.explore = set()        # unit ids under the standing order to go and look at unexplored land
        self.no_go = set()          # unexplored provinces that turned out unreachable (water)
        self.neutral_border = []
        self.policy_budget_ms = 25.0; self.policy_hang_s = 120; self.hung = None      # wall-clock limit for one call of tick(api)
        self.stats = dict(cmds=0, errors=0); self.rejects = {}; self.verbs = {}; self.last_refusal = None
        self.multi = len(game.players) > 2
        self.sources = {}           # installed policy name -> (code, every)
        self.candidates = {}        # strategies a commander has drafted for trials: name -> (code, every)
        self.news = {}              # v36: (kind, key) -> [what the capital knows, hour it was true, report on the road, hour it was sent]
        self.road = []              # v36: orders on the road to far units and provinces: heap of (hour due, n, line)
        self.road_set = set(); self.road_n = 0; self.road_sent = 0

    # ============================================================ brief
    CALLS = 0                   # how often a faction's orders may call their author back in during one war (0 = nobody is there to answer)
    CALL_EVERY = 0; CALL_MODE = "ask"      # scheduled check-ins every so many years ("ask": the author is asked whether to step in; "full": a full review each time)

    def brief(self):
        g, p = self.g, self.p; eps = [e for e in g.players if e.id != self.pid]; L = []
        L.append("RIDGELINE. You are P%d (%s) against %s. Every faction fights every other; there are no alliances." % (
            self.pid, p.faction, (" and " if len(eps) < 4 else ", ").join("P%d (%s)" % (e.id, e.faction) for e in eps)))
        if len(eps) < 4: L.append(" ".join(D.FACTIONS[e.faction]["blurb"] for e in [p] + eps))
        else:
            L.append("You: " + D.FACTIONS[p.faction]["blurb"] + " Doctrines of the others: " + "; ".join(
                "%s = %s (%s)" % (d, D.DOCTRINES[d], " ".join("P%d" % e.id for e in eps if D.FACTIONS[e.faction]["doctrine"] == d))
                for d in D.DOCTRINES if any(D.FACTIONS[e.faction]["doctrine"] == d for e in eps)) + ".")
        if g.map.world:
            L.append("THE MAP IS THE REAL WORLD (coastlines, great mountain ranges, deserts, tundra). Land masses are joined by SEA LINKS "
                     "(straits and sea lanes, marked ~ in a province's neighbour list): units cross them like any border, only slower "
                     "over long water, supply and sight pass over them, and fire across a sea link is x%.1f (a landing). Desert and "
                     "tundra (d, t after the terrain letter) are harsh: +%d move-hours, almost no yield, no manpower, supplies arrive at half speed."
                     % (D.AMPHIB, D.HARSH_COST))
            L.append("GREAT RIVERS run where they really do (Rhine, Danube, Dnieper, Volga, Nile, Yangtze, Yalu, Mississippi, Amazon and some fifty more). A border a river runs through is a "
                     "RIVER BORDER (marked = in a province's neighbour list; api.provs[id]['river'] lists the neighbours on the far bank). A unit on its way across moves at x%.2f speed until it is over, "
                     "and an advancing unit fires at x%.2f at targets on the far bank; units holding their own bank fire normally, and a unit falling back across a river is as slow as one attacking across it. "
                     "A river is no obstacle while both banks are frozen (winter in the cold latitudes), and your own units cross at normal speed where both banks are yours and both have infrastructure %d or more (bridges)."
                     % (D.RIVER_MOVE, D.RIVER_ATK, D.RIVER_BRIDGE))
        L.append("TIME 1 tick = 1 hour, 24 = 1 day. The game runs in real time and does not wait for you.")
        if g.ages: L += self._brief_ages()
        L.append("MAP is a graph of provinces. Owning a province that connects to one of your depots through your own provinces "
                 "(a supply line) pays its yield every day. Cut-off provinces pay nothing.")
        L.append("ECONOMY: every province has a development level (0-%g; cities start at %g, capitals at %g) and an infrastructure level (roads and rail, 0-%g). "
                 "A province yields (base x (1 + %.2f x d) + %.1f x d) x agglomeration res a day and base x (1 + %.2f x d) manpower, where d is its development. "
                 "Agglomeration = 1 + %.2f x ln(1 + market); a province's market is its own development plus its neighbours' and their neighbours', each step counted at "
                 "%.2f + %.2f x (the lower infrastructure level of the two provinces), and only across land of one owner or of owners who have opened their roads to each other. "
                 "A province can carry only so much development: %g + %.1f x infrastructure (%g less outside a city); each level beyond that counts %.1f. "
                 "`develop P<id>` adds one development level (%d res and %d %s, times the level being built, %d h); `build P<id>` adds one infrastructure level (%d res and %d %s, times the level, %d h). "
                 "Upkeep every day: %.2f x d^2 res per province and %.2f res per infrastructure level; if your treasury is empty and you cannot pay, both decay. "
                 "Developed provinces with room also grow on their own, faster where agglomeration is higher (%.3f x (agglomeration - 1) x free room share a day). "
                 "Infrastructure also speeds everybody's movement through the province (cost / (1 + %.1f x level)), whoever they are, shortens supply distance (a step into it counts 1/(1 + %.1f x level)) "
                 "and lets a depot standing on it push out more (x (1 + %.2f x level)). A battle in a province wears its development down (%.3f an hour), a province taken by force keeps %d%% of its development "
                 "and %d%% of its infrastructure, and land handed over by agreement or gained when a faction falls is undamaged. "
                 "`offer <faction> access` proposes that the two of you open your roads to each other: supply may then pass through the partner's provinces that have infrastructure 1 or more, "
                 "and the markets on both sides of the border count for each other. Either side ends it with `revoke <faction>` (everyone who knows you hears of it); it also ends when one takes land from the other. "
                 "`q economy` lists your developed provinces, what is being built, upkeep, and the price of the next level; api.provs carries dev, infra, agg, yield_now, room and links ({neighbour: 1 road | 2 railway} as last seen) for every province (others' as last seen)."
                 % (D.DEV_MAX, D.DEV_START_CITY, D.DEV_START_CAPITAL, D.INFRA_MAX, D.DEV_Y, D.DEV_FLAT, D.DEV_MP, D.AGG, D.LINK, D.LINK_INFRA, D.DEV_ROOM, D.DEV_ROOM_INFRA, -D.DEV_ROOM_RURAL, D.DEV_CHOKE,
                    D.DEV_COST, D.DEV_NEED[1], D.DEV_NEED[0], D.DEV_HOURS, D.INFRA_COST, D.INFRA_NEED[1], D.INFRA_NEED[0], D.INFRA_HOURS, D.DEV_KEEP, D.INFRA_KEEP, D.DEV_GROW,
                    D.INFRA_MOVE, D.INFRA_HOP, D.INFRA_HUB, D.DEV_BATTLE, round(D.DEV_SACK * 100), round(D.INFRA_SACK * 100)))
        L.append("DEPOTS: a depot is where your supply starts and where your treasury (res, steel, oil, rare) is kept. You begin with one, in your capital, holding everything. "
                 "`depot P<id> [weight]` opens another in any supplied province of yours (%d res, works after %d h) or changes the weight of one you have; the treasury is "
                 "spread over your working depots in proportion to the weights, carried at %g%% of the whole per hour and only between depots joined by your own land. "
                 "`depot P<id> 0` empties one and closes it (you always keep at least one). Every province draws supply from its nearest depot. One depot can push out "
                 "only so much: its load is the sum over the provinces it serves of 1/(1+%.2f x steps) (harsh land counts half); above %g (in a city %g) everything it serves "
                 "arrives proportionally slower. Whoever takes a depot takes the share of your treasury kept there. `q depots` shows share, weight, load and output of each."
                 % (D.DEPOT_COST, D.DEPOT_HOURS, D.DEPOT_SHIFT * 100, g.hop_of(self.pid), D.HUB_LOAD, D.HUB_LOAD_CITY))
        L.append("UNITS MOVE AND FIGHT INDIVIDUALLY. Every province has one key point. Orders name provinces; a unit walks in a "
                 "straight line from key point to key point and forms up around the one it is sent to (groups take up real room, "
                 "about %.2f cells per unit, so the front ranks of a big group reach the enemy first)." % D.SLOT)
        L.append("CAPTURE: a province is yours once one of your units stands at its key point and no fighting unit of any other "
                 "side is left in the province. Holding the key point is what counts, not the land around it.")
        L.append("FIRE: each hour a unit fires at up to %d nearest enemies within its range (cells: %s; neighbouring key points are "
                 "about %.1f cells apart). A unit under move orders is ADVANCING: it halts while it has a target, fires with atk, and "
                 "has no cover. A unit standing its ground fires with max(atk, %.1f x dfn), and incoming fire is divided by the terrain "
                 "defence and, on its own soil, by the fort. Artillery outranges everything: it can hit a key point from the next "
                 "province, and only other artillery or an advance can answer it. Units below strength %d fall back and do not fire."
                 % (D.TARGETS, " ".join("%s %g" % kv for kv in D.RANGE.items()), D.SPAN, D.HOLD_FIRE, D.RETREAT_AT))
        L.append("Units near the enemy (roughly within two provinces) do not recover strength; pull them back to refit.")
        L.append("TERRAIN move-hours(speed 1)/defence-mult/elevation: " + ", ".join(
            "%s %d/%.2f/%d" % (k, v["cost"], v["dfn"], v["elev"]) for k, v in D.TERRAIN.items() if k != "water") +
            ". Plain and forest lie at height 0 or 1 (lowland or upland), so there are four height levels 0-3. city +0.25 defence. "
            "Attack power is x%.2f per level when attacking downhill and x%.2f per level uphill. arm is slow and weak (x0.6) in forest/hill/mountain." % (D.DOWNHILL, D.UPHILL))
        L.append("SUPPLY: units in your supplied territory regain strength; units with no supplied friendly province "
                 "next to them lose strength and fight at 70%. Upkeep is paid from income.")
        L.append("EXPLORATION: the map itself is hidden. You know a province (terrain, height, yield, manpower, neighbours) only "
                 "after one of your units or provinces has seen it once; orders and routes can only use explored land plus one step beyond it.")
        L.append("FOG: you see your provinces, their neighbours, and what your units see (sight + elevation of the province "
                 "they stand on; higher ground blocks the view beyond it). Enemy strength is exact only next to your units "
                 "or under a rec's eyes; otherwise it is a rough estimate marked ~. Enemy capitals and depots are unknown until seen.")
        L.append("FRONTS: units holding their own land do not open fire on enemy units that merely stand on theirs: a front where nobody advances is quiet "
                 "(no losses, readiness recovers at the contact rate). Fire starts when units advance (have a route) or stand on land that is not theirs; units that "
                 "`prepare` an attack on a province also shell it if it is in their range (and can be shelled back by whoever reaches them); and "
                 "everyone in range joins a battle once it is on, including artillery standing behind either side. When a province falls, the loser's units in "
                 "A province assaulted from two directions keeps only %d%% of its terrain and fort cover, from three or more %d%%. "
                 "the neighbouring provinces lose %g morale (their flank is open); units cut off from supply lose %g strength per hour and surrender when "
                 "their morale is gone. Whoever takes a faction's last depot also takes %d%% of its manpower pool."
                 % (round(D.FLANK_COVER[0] * 100), round(D.FLANK_COVER[1] * 100), D.MOR_FLANK, D.ATTRITION, round(D.LOOT_MP * 100)))
        L.append("WIN: a faction that has lost its last depot is out; all its land passes to whoever took that depot and its units disband. "
                 "The last faction standing wins. At tick %d the highest score (territory yield, then army) wins." % g.max_ticks)
        L.append("MANPOWER: provinces also yield manpower (cities most). Raising a unit and replacing its losses both draw "
                 "on the manpower pool; with no manpower units do not recover.")
        L.append("FORTS: units told to `fortify` dig in where they stand (own province). Levels 1 trench, 2 bunkers, 3 fortress: "
                 "each level divides damage taken there by a further +25%% and adds 10%% return fire. Level L takes L x %d unit-hours "
                 "(eng digs 4x faster). art ignores 60%% of a fort, eng 40%%, arm 25%%. A captured fort loses half its levels. Works need men: in a province where none of your units stands, the fort loses %.2f of a level a day. MARCHING: a unit loses %.1f readiness an hour on the move, but only %.2f an hour while it marches through your own supplied land out of contact, and %s where that province has infrastructure 1 or more (rail)." % (D.FORT_HOURS, D.FORT_DECAY, -D.RDY_MOVE, -D.RDY_MARCH, "none" if D.RDY_RAIL == 0 else "%.2f" % -D.RDY_RAIL))
        L.append("SUPPLIES: every supplied province stores supplies (cap %d, city %d). Inflow per hour is %.0f/(1+%.2f x provinces "
                 "from the nearest depot of yours, times that depot's output), so fronts far from any depot fill slowly. A unit burns %.2f/h idle, %.2f in contact, %.2f defending an "
                 "assault and %.2f assaulting, from the province it stands in (or an adjacent own province when on foreign soil). "
                 "With the stock empty it attacks at half power and loses readiness. Captured provinces keep 25%% of their stock."
                 % (D.STOCK_CAP, D.STOCK_CAP_CITY, D.STOCK_FLOW, g.hop_of(self.pid), D.USE_IDLE, D.USE_CONTACT, D.USE_DEFEND, D.USE_ASSAULT))
        if D.WW and g.ages:
            L.append("SUPPLY BY CART AND BY LORRY: the %.2f in that formula is your own age's figure. Per step from the depot (a province, about 190 km) the ages lose %s: pack animals and carts until the great war, lorries after. "
                     "A road or a railway along the way and infrastructure in the province shorten the steps as before, so in the early ages an army lives near its depots, its roads and its railways. api.budget['supply_step'] is your figure now."
                     % (g.hop_of(self.pid), ", ".join("%s %.2f" % (A.ERAS[e], g.stock_hop if v is None else v) for e, v in enumerate(D.STOCK_HOP_AGE))))
            L.append("WAR COSTS MONEY: every point of supplies a unit burns costs %g res, taken from the treasury each hour. A unit at rest costs %.2f res a day for it, in contact %.2f, defending an assault %.2f, assaulting %.2f, on top of its upkeep: "
                     "an army that fights costs several times what it costs standing. api.budget['supply_cost'] is what your units burned in the last day, api.budget['net'] does not include it. "
                     "DEBT: the treasury may fall below zero, as far as %g years of your income (api.budget['debt_limit'], in res). Below zero nothing new can be bought (units, works, research, depots), upkeep and supplies go on being paid, "
                     "and your income shrinks by up to %d%% as the debt nears the limit (prices rise). At the limit what cannot be paid decays as before."
                     % (D.SUPPLY_RES, D.USE_IDLE * 24 * D.SUPPLY_RES, D.USE_CONTACT * 24 * D.SUPPLY_RES, D.USE_DEFEND * 24 * D.SUPPLY_RES, D.USE_ASSAULT * 24 * D.SUPPLY_RES, D.DEBT_YEARS, round(D.DEBT_INFL * 100)))
            if D.NEWS:
                L.append("THE NEWS TRAVELS AT THE PACE OF A RIDER: until the industrial age (the telegraph) your capital does not see far places as they are, and its orders do not reach them at once. A report or an order takes %s hours per step "
                         "from your capital (a province is one step; by sea a zone is half a step; infantry marches a province in about 31 hours), nothing from the industrial age on. Places less than 6 hours away are seen and commanded at once. "
                         "What is late for your orders file: the rows of far provinces in api.provs (their stock, owner, fort, people, unrest and so on are news_age hours old; news_delay is the distance in hours), the rows of your own far units in api.units, and "
                         "the enemy seen in far provinces (api.enemy). An order your file gives to far units (move, attack, hold, prepare, fortify, disband, refit, front, expand, explore, garrison) or for a far province (develop, build, road, rail, depot, recruit) "
                         "leaves by rider and is carried out when it arrives, on the units and the land as they are then; api.cmd returns ok when it leaves, and a refusal on arrival shows in api.last_refusal and api.refusals. The same order is not sent twice while it is on the road. "
                         "Orders for units at different distances arrive at different hours. Units that stand under a standing order (front, expand, explore, garrison) act on the spot without waiting for the capital, as a general acts on his instructions. "
                         "Research, policies, diplomacy, trade and the market are decided at the capital and are not delayed. api.news has the figures; api.provs[id]['cap_dist'] is the distance in steps."
                         % ", ".join("%s %g" % (A.ERAS[e], v) for e, v in enumerate(D.NEWS_STEP) if v > 0))
            L.append("THE POCKET: troops cut off from supply lose %g morale an hour and lay down their arms at 0; in their own city or fort (level 1 or more) only %d%% of that, for they eat its stores." % (D.MOR_CUT, round(D.MOR_CUT_HELD * 100)))
            L.append("THE NATION IN ARMS: every unit is a hundred men taken from your people. Raising a unit and replacing its losses take those men out of your provinces' people (api.people['people']); a unit you disband sends its men home, the dead do not return. "
                     "From the age of nations (%s on) three things change. Manpower: a province gives manpower nearly in proportion to its people, (people / %d thousand) ^ %g x its integration and distance factors, no longer measured against the world's mean. "
                     "The share under arms: units x 100 / people (api.people['levy']['share']) may not pass the cap of your service policy (%s); above it no unit can be raised, the ones you have stay. "
                     "The cost: every hundredth of your people under arms above %d%% takes %g%% from your income (api.people['levy']['output'] is the factor now). In the age of nations the service policy can be changed again after %d years and works fully within %d."
                     % (next(A.ERAS[e] for e, v in enumerate(D.NATION_POP24) if v), D.LEVY_REF, D.LEVY_EXP, ", ".join("%s %g%%" % (k, v * 100) for k, v in D.LEVY_CAP.items()), round(D.LEVY_FREE * 100), D.LEVY_OUT, D.LEVY_LOCK, D.LEVY_PHASE))
        L.append("HOW MANY UNITS A PROVINCE FEEDS: inflow divided by burn. api.provs[i]['holds'] is that number for units standing in contact (inflow/%.2f); "
                 "idle units count half, defenders of an assault %g times, assaulting units %g times as much. At a depot working at full output that is %d units in contact, "
                 "at 10 supply steps %d, at 30 steps %d; a harsh or frozen province gets less, roads, rails and infrastructure shorten the steps, and an overloaded depot cuts everything it serves. "
                 "More units than that can stand there only while the stored stock lasts. `army 2` lists holds beside the units in each province, and the front line of `army 1` gives holds (sum) and over (border provinces holding more units than they feed)."
                 % (D.USE_CONTACT, D.USE_DEFEND / D.USE_CONTACT, D.USE_ASSAULT / D.USE_CONTACT, int(D.STOCK_FLOW / D.USE_CONTACT), int(D.STOCK_FLOW / (1 + g.hop_of(self.pid) * 10) / D.USE_CONTACT), int(D.STOCK_FLOW / (1 + g.hop_of(self.pid) * 30) / D.USE_CONTACT)))
        L.append("READINESS 0-100 per unit: +1/h resting, +%g/h in contact, -0.5/h marching, %g/h assaulting (an assault that began rested is spent after about %d hours and must stop to rest), -0.6/h defending. "
                 "Attack power is x(0.4+0.6*r/100), defence x(0.7+0.3*r/100). New units start at %d." % (D.RDY_CONTACT, D.RDY_ASSAULT, round(100 / -D.RDY_ASSAULT), D.RDY_NEW))
        L.append("PREPARED ATTACK: `prepare <sel> P<target>` makes units next to the target plan the attack: +1%% attack per hour "
                 "of waiting up to +%d%% (+%d%% if a rec of yours is next to the target). The bonus applies when they `move` into "
                 "that target, shrinks 1%%/h while assaulting, and is lost if they are sent anywhere else. "
                 "ACROSS THE WATER: once your troops can go by sea, units standing in a coastal province can also prepare against a province on the far shore of a sea zone both provinces touch "
                 "(a zone in your shipping's reach and not closed to you); `move` then takes them straight over, together, and the bonus lands with them. "
                 "api.overseas = {province id: sea zones from your coast} lists every coastal province you have seen that is not yours and that your shipping can reach now." % (D.PLAN_MAX, D.PLAN_MAX_EXACT))
        L.append("EVERY UNIT HAS ITS OWN STATE. EXPERIENCE 0-100 (%s, 20 points each): fire power x(%.2f+%.2f*xp/100) and damage taken "
                 "/(%.2f+%.2f*xp/100). Gained by fighting (+%.2f/h assaulting, +%.2f/h defending, slower near the top, +%g for destroying a unit) "
                 "and slowly by drill at home (up to %d). Replacements arrive green (xp %d), so rebuilding a mauled veteran unit dilutes it. "
                 "New units start at %d (mil %d)." % ("/".join(D.XP_LEVELS), D.XP_ATK0, D.XP_ATK, D.XP_DFN0, D.XP_DFN, D.XP_ASSAULT, D.XP_DEFEND,
                                                     D.XP_KILL, D.XP_TRAIN_CAP, D.XP_REPL, p.stats["inf"]["xp0"], p.stats["mil"]["xp0"]))
        L.append("MORALE 0-100 (new units %d): falls with losses (%.1f per strength point, up to 40%% less for veterans), -%g when a friendly unit "
                 "is destroyed in the same province, -%.1f/h cut off from supply, -%.1f/h with an empty depot; rises +%.1f/h resting, +%g for "
                 "destroying a unit, +%g for taking an enemy province. Fire power x(0.75+0.25*morale/100). Below %d a unit breaks and "
                 "runs even at high strength (it rallies in the rear at %d); surrounded, unsupplied and below %d it surrenders."
                 % (D.MOR_NEW, D.MOR_DMG, D.MOR_SHOCK, D.MOR_CUT, D.MOR_DRY, D.MOR_REST, D.MOR_KILL, D.MOR_WIN, D.MOR_BREAK, D.MOR_RALLY, D.MOR_SURRENDER))
        L.append("SUPPRESSION 0-100: incoming fire pins a unit (+%g per strength point lost, artillery x%.1f), halving each hour; "
                 "fire power x(1-0.5*suppression/100)." % (D.SUP_K, D.SUP_ART))
        L.append("FORMATIONS: units you put in a named group (`group <name> <sel>`) build FORMATION EXPERIENCE 0-100 while at least %d of them "
                 "fight in the same province (+%.2f per hour of combat at full rate). It gives the group's units fire power x(1+%.2f*fxp/100) "
                 "and %d%% less morale loss at 100. Adding units that were not in the group dilutes it in proportion; scattering the group "
                 "earns nothing." % (D.FORM_MIN, D.FORM_GAIN, D.FORM_ATK, int(D.FORM_MOR * 100)))
        L.append("RESOURCES: six kinds. res (general supplies and money) comes from every supplied province and pays upkeep. The five strategic "
                 "resources steel, oil, rare, coal and rubber come only from supplied provinces with a deposit (shown on the province: s<n> steel, o<n> oil, "
                 "r<n> rare, k<n> coal, u<n> rubber per day). Deposits are not spread evenly: they lie in fields, thick in some regions and almost absent "
                 "in others, so most factions start without some kinds. Units cost res + manpower and, depending on the kind, steel, oil and rare. "
                 "Engines burn oil every day (%s per unit); with your oil stock at zero those units fire at %d%% and do not regain readiness. "
                 "Upgrades need strategic resources too, more kinds the higher the level (see UPGRADES). What you lack you can only get by "
                 "trade (`offer .. trade`, `offer .. supply`), as a gift, or by holding land that has it."
                 % (", ".join("%s %g" % kv for kv in D.FUEL.items()), round(D.FUEL_OUT * 100)))
        L.append("SEASONS AND CLIMATE: a year is %d days (spring, summer, autumn, winter, %d days each; the war starts in spring; south of the equator the "
                 "seasons are reversed). In winter the land beyond latitude %g freezes, and so do the highest mountains beyond 25; tundra is frozen in every season but summer. "
                 "On frozen ground moving takes x%.1f hours, supplies arrive at x%.1f, no supply crosses a sea link into or out of it, and a unit that is not on "
                 "its own supplied land loses %.2f strength per hour (x%.2f for factions whose capital lies beyond latitude %g: they know winter). Forest within "
                 "latitude %g is jungle: units of factions from outside the tropics (capital beyond %g) lose %.2f strength per hour there when off their own "
                 "supplied land (less with medicine upgrades). A sea link counts as %d steps for supply. `q env` shows the season, what is frozen in your land now and what will freeze."
                 % (4 * D.SEASON_DAYS, D.SEASON_DAYS, D.COLD_LAT, D.COLD_MOVE, D.COLD_FLOW, D.FROST, D.HARDY, D.HARDY_LAT, D.JUNGLE_LAT, D.TROPIC_LAT, D.FEVER, D.SEA_HOPS))
        L.append("ARMOUR: some units are armoured (hard 0-1). Fire at a target is x(1 + hard x (ap - 1)), ap being the firing unit's "
                 "anti-armour value: soft weapons (ap 0.4-0.8) do little to tanks, anti-tank guns (ap 2.5) tear them open.")
        L.append("UPGRADES: `research <line>` starts the next level of a line (up to %d levels per line, %d projects at once, level L takes "
                 "L x %d h and costs L x the amounts below: res always, plus the first of the listed strategic resources at level 1, the first two at level 2 and all three at level 3). Lines: for every unit type <type>.weapons (attack; %s), <type>.protection "
                 "(defence; %s), <type>.mobility (speed; %s); and general lines %s. NOBODY KNOWS IN ADVANCE WHETHER A LINE LEADS ANYWHERE. "
                 "For your faction, in this war, each line secretly goes 0 to %d levels deep, and each level that exists is worth a "
                 "different, unknown amount (roughly +%d%% to +%d%% of the thing improved). When a project finishes you are told the "
                 "result: a BREAKTHROUGH with its exact effect, or a DEAD END (the resources are gone and that line is closed for good). "
                 "A breakthrough on one level says nothing certain about the next. Other factions' results are different from yours and you cannot see them. "
                 "A unit-type breakthrough creates a new model (mark) of that type: units recruited from then on are the new model, but units "
                 "already in the field KEEP THEIR OLD VALUES until you pay to re-equip them: `refit <sel>` costs %d%% of the type's price per unit "
                 "(res and special resources, no manpower), needs the unit out of combat, standing still (no move order under way) in a province that is yours and supplied from a depot, and takes %d readiness off it. The refusal says which of these failed; api.units rows carry can_refit."
                 % (D.TECH_LEVELS, D.TECH_SLOTS, D.TECH_HOURS, _need(D.TECH_UNIT["weapons"]), _need(D.TECH_UNIT["protection"]),
                    _need(D.TECH_UNIT["mobility"]), "; ".join("%s (%s; %s)" % (k, v["what"], _need(v)) for k, v in D.TECH_GENERAL.items()),
                    D.TECH_LEVELS, round(D.TECH_SIZE[0] * 100), round(D.TECH_SIZE[1] * 100), round(D.REFIT_COST * 100), D.REFIT_RDY))
        L.append("DIPLOMACY: you can deal with any faction you have come across (seen its land or units, or received something from it). "
                 "`say <faction> <text>` sends a letter (max %d characters, %d a day per faction). `give <faction> <n> <res|mp|steel|oil|rare|coal|rubber>` hands over resources, no strings attached. `offer <faction> supply <n> <what> .. for <n> <what> .. [hours]` proposes a STANDING delivery carried out every day until it runs out, one side cannot pay, or either side stops it with `cancel <id>` (everyone who knows the one who cut it off hears of it). A trade may also name provinces (`P<id>`) on either side: land can be sold, bought, or handed over as the price of peace; a province with a depot cannot be handed over, and when land changes hands the two sides get a %d h truce unless they already have a pact. `offer <faction> alliance [hours]` is a pact in which the two sides also see everything the other sees. Nothing obliges an ally to fight for you. "
                 "`offer <faction> trade <n> <what> .. for <n> <what> ..` proposes a one-off swap; `offer <faction> pact [hours]` proposes a pact for that many hours, or with no hours one that lasts until somebody breaks it; a dated pact can be offered again in its last %d h. No pact or alliance runs longer than 30 years of the calendar: one offered without hours, or for longer, ends then and must be made again if both still want it. "
                 "The other side answers with `accept <offer id>` or `reject <offer id>`; an unanswered offer lapses after %d h. "
                 "While a pact holds, the two sides' units do not fire at each other, cannot take each other's provinces and cannot prepare attacks on them (they may walk through). "
                 "`break <faction>` ends a pact: fighting can resume %d h later, the partner is told at once, and every faction that knows you hears that you broke it. "
                 "Nothing forces anyone to keep a promise made in a letter. You see only your own dealings."
                 % (D.MAIL_LEN, D.MAIL_PER_DAY, D.TRUCE_HOURS, D.PACT_RENEW, D.OFFER_HOURS, D.PACT_NOTICE))
        L.append("UNITS code atk/dfn speed sight range cost-res/manpower/hours [+steel/oil/rare] upkeep-per-day [hard] ap  notes")
        for c in CODES:
            if c not in p.stats: L.append(" %s  NOT DISCOVERED YET (discovery: %s)  %s" % (c, A.OPENED_BY.get(c), D.NOTES[c])); continue
            s = p.stats[c]
            L.append(" %s %g/%g v%g s%d r%g %d/%d/%d%s u%g%s ap%g  %s" % (
                c, s["atk"], s["dfn"], s["spd"], s["sight"], s["range"], s["cost"], s["mp"], s["time"],
                " +%d/%d/%d" % (s["steel"], s["oil"], s["rare"]) if s["steel"] or s["oil"] or s["rare"] else "", s["upkeep"],
                " hard%g" % s["hard"] if s["hard"] else "", s["ap"], D.NOTES[c]))
        L.append("Strength 0-100 scales both attack and defence. Below %d a unit breaks off or retreats." % D.RETREAT_AT)
        L.append("PROVINCES id terrain(p plain f forest h hill m mountain)+height yield/manpower [c = city] [s<n> o<n> r<n> = steel, oil, rare deposit per day] : neighbours. Water is impassable and not listed.")
        L.append("(you only know the land you have seen. Listed here: what you can see at the start. Everything else is unexplored until a unit "
                 "of yours sees it; 'q near P<id> [steps]' lists explored land around a province in this format. Scouts (rec) are the cheap, fast way to look.)")
        for i in sorted(p.explored):
            if g.provs[i].terrain != "water": L.append(self._prov_row(i))
        L.append("Your capital: P%d (your only depot at the start)." % p.capital)
        L.append("OBSERVATION LINES")
        L.append(" t<tick> res<bank>+<net per day> mp<manpower>+<per day> steel<bank>+<per day> oil<..>+<..> rare<..>+<..> own<provinces> units<n>")
        L.append(" O <your province ids>          K p<player> <province ids last known to be theirs> [cap P<id>] | ...   (full observation only;")
        L.append("                                  afterwards changes arrive as 'took' / 'lost province' events)")
        L.append(" F front order: <n> units         units currently under the automatic front order")
        L.append(" U P<prov> <n>u <avg strength>% r<avg readiness> x<avg experience> m<avg morale> st<supplies here> [prep>P<target> <n>u +<pct>] [atk>P<target> <n>u] [dry] [nosup] [f<fort>]   your units in a border or active province")
        L.append(" U rear <n>u in <k> provinces     everything else (ask 'q prov <id>' for composition)")
        L.append(" E P<prov> [p<owner>] <n>u s<total strength>  or  E P<prov> [p<owner>] ~<n>u s~<estimate>   enemy units you can see (f = their fort level)")
        L.append(" R training <type×n..>            units being recruited")
        L.append(" T research <line> L<level> <hours left>h | ...      projects under way (results arrive as events: BREAKTHROUGH / DEAD END);")
        L.append("   'old models: inf 40 ..' = units of yours still on an earlier model of their type (see refit)")
        L.append(" D pacts: <faction>[(ends t<hour>)] .. | offers to you: #<id> <faction>: <terms>; .. | your offers: .. | letters: the last three received")
        L.append(" X <tick> <event> | ...             took lostprov battle retreat broke lost kill ready cut nosupply intel fort tech surrender")
        L.append(" Delta updates repeat only changed lines; '-U P<id> P<id>' / '-E P<id>' lists lines that are gone.")
        L.append("COMMANDS (one per line)")
        L.append(" move <sel> P<id>        advance to that province's key point by the fastest route, fighting whatever comes within range")
        L.append(" hold <sel>              stop and defend")
        L.append(" prepare <sel> P<id>     plan an attack on an adjacent province (see PREPARED ATTACK); then 'move <sel> P<id>' to launch")
        L.append(" fortify <sel>           dig in where they stand (own province); a later move/hold stops the digging")
        L.append(" front <sel>             standing order: spread along your border, heavier where more enemy is seen, dig in, and keep")
        L.append("                         re-spreading as the border moves; units under 40 strength rotate to the rear until 85. A later move/hold takes a unit off the front.")
        L.append("                         'front <sel> max<n>' also sets a limit of n front-order units per border province for your whole front order (max0 = no limit, the start value);")
        L.append("                         units over the limit wait in your own supplied land behind the border (if you have any) and fill gaps as they open.")
        L.append("                         (how it shares units out: a border province weighs 1, +1 for a city, + enemy strength seen across / 100; x%g where the land across is at war with you, x%g where it is a pact partner's." % (D.FRONT_WAR, D.FRONT_PACT))
        L.append("                         'frontweights <war> <pact>' sets your own two factors. 'front <sel> vs <faction>' keeps those units on that faction's border only; plain 'front <sel>' gives them back to the whole front.")
        L.append("                         With max<n> the surplus is your reserve: it waits one step behind the line, shared out by the same weights, and follows the line as the border moves. api.fronts shows each border.)")
        L.append(" expand <sel> [P<id>] [x<r>]  standing order: keep taking free neutral provinces you have explored, one after another, away from")
        L.append("                         enemy units: the nearest one, or with P<id> the reachable one closest to the province you picked.")
        L.append("                         When no neutral land is in reach the unit joins the front order. Scouts (rec) cannot take land.")
        L.append("                         Units go in parties: a province counts as dealt with once the strength sent there is x<r> times the local people's as last seen (r stays as set, 3 at first; see LOCAL PEOPLES).")
        L.append(" garrison <sel>          standing order: those units spread over your OWN land, one to a province that none of your troops hold, the most restless and least integrated first,")
        L.append("                         and move on when their province is calm and fully yours (see RULING A REALM: only troops standing in a province stop it from rising). Any other order to a unit ends it.")
        L.append(" explore <sel>           standing order: go to the nearest province you have never seen, look, go on to the next; turns away")
        L.append("                         from enemy units; ends when nothing unexplored is in reach. Any unit can do it; rec is the fast one.")
        L.append(" recruit <type> [n] [P<city>]     default city: capital")
        L.append(" depot P<id> [weight]    open a depot there, or set the weight of one you have (0 = empty and close it); see DEPOTS")
        L.append(" road P<a> P<b> | rail P<a> P<b>   build a road / a railway between two provinces of yours (see ROADS AND RAILWAYS); 'q roads'")
        L.append(" develop P<id> | build P<id>     raise a province's development / its infrastructure by one level (see ECONOMY); 'q economy'")
        L.append(" offer <faction> access | revoke <faction>     open your roads to each other / close them again (see ECONOMY)")
        L.append(" policy <area> <choice>  change a standing policy of your realm (see PEOPLE AND POLICIES); api.people shows what you may choose now")
        if D.GENERALS: L.append(" rotate P<depot>         send a new commander to the field command of that seat of power (see THE GUARDIAN'S DILEMMA)")
        L.append(" sell <good> <n> | buy <good> <n>     trade a strategic resource on the open market for res (see OPEN MARKET); api.market shows stock and prices")
        L.append(" research <line>         start the next level of an upgrade line (see UPGRADES); 'q tech' lists every line with what you know about it")
        L.append(" research <discovery>    start a discovery of the tree (see AGES); 'q tree' lists the tree with what is open to you and what it costs you now")
        L.append(" declare <faction>       be at war with that faction for the next %d days (see WAR)      strike P<id>   fire a missile at a province you can see (needs ballistic_missiles)" % (D.WAR_HOURS // 24))
        L.append(" q budget                where your res comes from and goes (see CAPITAL)      q sea [P<id>]   the sea zones you know (around a province), which your shipping can use, which are closed to you")
        L.append(" say <faction> <text> | give <faction> <n> <what> | offer <faction> pact|alliance [hours] | offer <faction> trade <n> <what>|P<id> .. for ..")
        L.append(" offer <faction> supply <n> <what> .. for <n> <what> .. [hours] | cancel <delivery id>      'q powers': what you know of every faction you met; 'q env': season and climate")
        L.append(" accept <offer id> | reject <offer id> | break <faction>        see DIPLOMACY; 'q dip' shows your dealings")
        L.append(" refit <sel>             re-equip those units to their type's current model (see UPGRADES); units already current are skipped")
        L.append(" disband <sel>           send those units home for good: their upkeep ends and %d%% of their manpower (scaled by strength) returns to your pool; no res comes back; not while they fight" % round(D.DISBAND_MP * 100))
        L.append(" group <name> <sel>      name a formation; 'group a + <sel>' adds. A name is letters only (no digits, no underscore) and not a unit type or 'all'")
        L.append(" trial <hours> <name> [<name>..]   staff wargame: play up to 4 strategies forward (6-240 h) in a private copy built only from")
        L.append("                         what you currently know, and compare the forecasts. Names: 'current' (your running policy), a candidate you")
        L.append("                         drafted, or a ready-made one: %s. The real game keeps running meanwhile." % " ".join(sorted(f[:-3] for f in __import__("os").listdir(__import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", "policies")) if f.endswith(".py"))))
        L.append(" adopt <name>            make that strategy your standing policy from now on")
        L.append(" q front | q prov <id> | q path <from> <to> | q unit <id> | q near P<id> [steps] | q map | q enemy | q tech [prefix] | q dip | q army [0|1|2]")
        L.append("   q army: the condition of your own army and its supply, as much or as little as you ask for. 0 = totals (mean readiness, share ready (>= 60), spent (< 20),")
        L.append("   dry, moving, in contact, fighting, unsupplied). 1 = also by unit type, by standing order (front/expand/explore/direct), and the front as a whole")
        L.append("   (units per border province, stock, inflow against burn per hour, provinces running short). 2 = also one row for every province holding your units.")
        L.append("   (<sel> 'land' = all your ground units, 'sea' = all your ships, 'air' = all your aircraft; ships and aircraft take move / hold / prepare (ships) / refit / group, not the standing orders front / expand / explore)")
        L.append(" <sel> = unit ids '3,5-8' | group name | unit type | all | @P<id> (your units in that province); join with ','; 'old' = all your units on an outdated model, 'old:<type>' = those of one type")
        return "\n".join(L)

    def _brief_ages(self):
        g, p = self.g, self.p; L = []
        L.append("THE CALENDAR IS COMPRESSED: this one war stands for the years 0 to %d (%d game hours; a game day is about %.1f years). The year shows in every observation." % (A.CAL_YEARS, A.CAL_HOURS, A.CAL_YEARS / (A.CAL_HOURS / 24.0)))
        if A.CURVE:
            y0 = 0; rows = []
            for y1, w in A.CURVE: rows.append("years %d-%d: hours %d-%d, %.2f years a day" % (y0, y1, A.tick_of(y0), A.tick_of(y1), 24.0 * (y1 - y0) / max(1, A.tick_of(y1) - A.tick_of(y0)))); y0 = y1
            L.append("THE YEARS DO NOT PASS EVENLY: the early centuries go by in big steps, the last ones in detail (%s). Marching, fighting, supply, building, income and upkeep go by the HOUR as always. "
                     "What is counted in years goes by the YEAR: people, integration, unrest, the locals, policy locks, seeping knowledge, and discoveries (a discovery takes the same years whenever you begin it, "
                     "so fewer hours and a proportionally lower price in the early centuries; the hours and prices quoted below are for an even calendar, api.tree shows yours now). "
                     "So an early century gives you few hours to march and fight in, a late one many. api.year is the year now." % "; ".join(rows))
        L.append("AN AGE RESTS ON THE ONE BEFORE: a discovery can only be begun once you hold %d%% of the discoveries of the age before it (api.tree[name]['gate'] says how many are still missing); to seep in from abroad it needs only 40%% of them. "
                 "Towns grow with the age: the highest development a faction can build is %s and the highest infrastructure %s, by age (%s); what already stands is kept." % (
                     int(A.GATE * 100), "/".join("%g" % v for v in D.DEV_AGE), "/".join("%g" % v for v in D.INFRA_AGE), ", ".join(A.ERAS)))
        L.append("DISCOVERIES TAKE GENERATIONS: a discovery of the %s takes about %s years of work at ordinary speed, so a faction that keeps both slots busy comes to each age about when our own history did. "
                 "Your speed is between %g and %g: it follows your people and your income against the average of yourself and the factions you have met (api.budget['research_speed'], worked out once a day; 1.0 if you have met nobody). "
                 "The hours left that you see for a running discovery are at speed 1.0; api.tree gives the hours at your speed now." % (" / ".join(A.ERAS), " / ".join("%g" % y for y in A.YEARS), A.SPEED_MIN, A.SPEED_MAX))
        L.append("OPEN MARKET: once you have met another faction, merchants reach you. `sell <good> <n>` puts n of %s on the world market for res; `buy <good> <n>` takes n of what the market holds "
                 "(it holds only what factions have sold: nothing is made from nothing). The price per unit is %g res x 2 x %d / (stock + %d), so %g when the market is empty and falling as it fills, never below %g; "
                 "a sale or purchase is priced along the way the stock moves. The merchants keep %d%%: a seller gets the price less that, a buyer pays it more that. "
                 "api.market = {good: dict(stock, price, sell_price, buy_price)}; api.budget['traded'] = res you earned and spent there." % (", ".join(D.STRAT), D.MARKET_BASE, D.MARKET_DEPTH, D.MARKET_DEPTH, 2 * D.MARKET_BASE, D.MARKET_BASE * D.MARKET_MIN, D.MARKET_CUT * 100))
        L.append("LAND IS NOT EQUAL: every province has a fertility ('fert' in api.provs; 1.0 = ordinary farmland, up to about 2.2 in the great river plains, down to about 0.1 in cold forest, 0.25-0.5 in steppe, prairie and bush). "
                 "Its people in the year 0, the people it can feed, its res yield (x fert^%g), its manpower (x fert^%g) and the militia of the locals living there (x fert^%g) all follow it. "
                 "Thin land (fert below 1) opens up with its owner's age: by the %s age it has closed %d%% of the gap to the best it can become ('fert_top' in api.provs), by the %s age all of it. Steppe and prairie can become ordinary farmland (fert_top 1.0); cold forest, frozen ground and desert bush never do (0.3-0.8)." % (D.FERT_Y, D.FERT_MP, D.FERT_LOCAL, A.ERAS[3], D.FERT_OPEN[3] * 100, A.ERAS[5]))
        L.append("AGES: everyone starts in the ancient world. You can raise only %s. Every other kind of unit, bigger forts, ships, aircraft, missiles and satellites must be DISCOVERED, "
                 "in the order the tree below allows: `research <discovery>` (uses one of your %d research slots, and only ONE discovery can be worked on at a time: the other slot is for unit lines; res cost and hours by age: %s; from the %s age on also strategic resources: %s). "
                 "Strategic resources a discovery needs and you do not have are bought abroad at %d res each, automatically (for discoveries only, not for units or upgrades). "
                 "A discovery that a faction you have met already has is %d%% cheaper for you for each such faction (up to %d%%); 'q tree' and api.tree show your price now. Knowledge also SEEPS in by itself: every day, each discovery whose prerequisites you have fills by %.1f%% for every met faction that has it (a faction counts in full once it has had it %d hours, less before; at most %g factions count). Newer knowledge travels faster: against an ancient discovery, a medieval one seeps 1.5 times as fast, gunpowder 3, industrial 8, great-war 16, modern and space 30. What feeds and heals people (antibiotics, banking, crop_rotation, fertiliser, green_revolution, irrigation, navigation, sanitation, steam_power, vaccination) also travels as PRACTICE, 3 times as fast, with no prerequisites and whatever your own age: once it has come it counts for your people (what the land feeds, births, deaths) though the discovery is not yours (a 'people' event; api.practice lists them). Your own people also take some of these up by themselves, without your scholars, a set number of years after you enter the discovery's age: navigation's crops 200 years, steam_power 30, vaccination 40, sanitation 100, fertiliser 15, antibiotics 5, green_revolution 20 (again for your people only). The filled share ('seeped' in api.tree, 0..1) comes off both the price and the hours, so a discovery your neighbours have long had grows cheaper and quicker day by day, and at 100%% it is yours unpaid (a 'tech' event; your units still need `refit`). The nominal power below means that a model two or three ages ahead destroys older ones at almost no loss. "
                 "A discovery OPENS a kind of unit, or gives a kind a NEW MODEL, or changes what you can do. A model's attack and defence are the unit table's values (which describe the newest "
                 "model of all) times the nominal power of its age (%s; a second model inside one age x1.12), its range times %s (never under 1.5), and it needs steel only from the medieval age, oil only from the great-war age. "
                 "WHAT NOBODY KNOWS BEFOREHAND: your own version of a model is its nominal power times a hidden factor between %.2f and %.2f, drawn separately for you, for every kind and model, in this war. "
                 "So a new model is usually better than what you have, sometimes far better, sometimes hardly at all; you learn its real values only when the discovery is made (they are in the result and in api.stats). "
                 "As with all new models, units in the field keep the old one until you pay for `refit`. The UPGRADE lines of a kind (see UPGRADES) exist only for kinds you can raise, and what they gave carries over to later models."
                 % ((", ".join("%s (%s)" % (c, n) for c, n in A.START.items()), D.TECH_SLOTS,
                    "; ".join("%s %d res %d h" % (A.ERAS[e], A.COST[e], A.HOURS[e]) for e in range(len(A.ERAS))), A.ERAS[1],
                    "; ".join("%s %s" % (A.ERAS[e], "+".join("%d %s" % (v, k) for k, v in A.NEEDS[e])) for e in range(1, len(A.ERAS))), A.MARKET,
                    round(A.DIFFUSE * 100), round(A.DIFFUSE_MAX * 100), A.SEEP * 100, A.SEEP_FULL, A.SEEP_CAP, " ".join("%s %.2f" % (A.ERAS[e], A.POW[e]) for e in range(len(A.ERAS))),
                    "/".join("%g" % x for x in A.RNG), A.QUALITY[0], A.QUALITY[1])))
        L.append("THE TREE  discovery [age] <- what it needs first : what it brings")
        for t, (e, req, un, fx, word) in A.TREE.items():
            L.append(" %s [%s]%s : %s%s" % (t, A.ERAS[e], " <- " + ", ".join(req) if req else "", "; ".join("%s %s '%s'" % ("opens" if A.OPENED_BY[c] == t else "new model of", c, n) for c, n in un) or word,
                                         (" (+ " + word + ")") if un and fx else ""))
        L.append("FORTS AND THE TREE: without masonry your forts stop at level 1, with it at 2, with castles at 3.")
        L.append("THE SEA is divided into SEA ZONES (province ids from %d up; api.sea, 'q sea'). A coastal province lists the zones it touches (api.provs[id]['coast']). "
                 "SHIPS (shp, later sub and cvn) are built in a coastal city, appear in the zone off it, and move only from zone to zone (`move <ships> P<zone>`); they need the discovery galleys or later. "
                 "TROOPS GO BY SEA on their own once you have galleys: `move` to a land province routes them over water when that is the faster or the only way (loading and landing cost about %d h each; "
                 "at sea they move at your transport speed, cannot fire, and are sunk easily: x%g of their defence). Deep water (zones touching no land) and the long sea lanes need the discovery navigation. "
                 "Your shipping reaches only so many zones from a coast you own (galleys %d, sailing %d, ships_of_the_line %d, ironclads %d, dreadnoughts %d): troops and ships beyond that reach, "
                 "or inside a zone closed to you, are out of supply and waste away. SUPPLY ALSO GOES BY SEA: your coastal provinces supply each other through the zones your shipping can use "
                 "(a zone counts %g supply steps), so a landing can be fed from home, and can be starved by closing the sea behind it. "
                 "A ZONE IS CLOSED TO YOU while a warship of a faction at war with you lies in it and none of yours does. Ships regain strength and readiness only in a zone that touches your own supplied coast. "
                 "TRADE GOES BY SEA: a coastal province of yours that looks on a zone your shipping can use earns up to +%d%% res in your age (%s by age), in full when your shipping reaches %d harbour cities "
                 "(your own and those of factions you have met and are not at war with; fewer reach less, by the square root) and no pirate takes a share. With no warship pirates take %d%%; every warship keeps %g of your harbour cities safe. "
                 "A zone closed by an enemy warship carries no trade: a coast that looks only on closed zones earns nothing from the sea. api.budget['sea_trade'] = dict(income res a day, rate, ports, partners, kept, closed). "
                 "Troops on transports in a sea zone that does not touch your own supplied coast lose 0.15 strength an hour (of 100) unless a warship of yours is in the same zone with them (an escort). "
                 "Troops left lying at sea with no destination eat their stores in about three weeks and then die off. "
                 "Ships fire at ships and at troops at sea; they fire at ground units (x their vg value) only in a province your side is assaulting, or one they `prepare` against (a zone next to it). "
                 "Ground units answer ships with x their vs value (artillery 0.6, others 0.2). Unit table columns for these: dom (0 land, 1 sea, 2 air), vg/vs/va = fire multiplier against ground units / ships / aircraft."
                 % (g.sea0, D.EMBARK, D.AT_SEA_DFN, A.SAIL["sail1"][1], A.SAIL["sail2"][1], A.SAIL["sail3"][1], A.SAIL["sail4"][1], A.SAIL["sail5"][1], D.SEA_SUPPLY_HOP, round(D.SEA_TRADE[min(len(D.SEA_TRADE) - 1, A.era_of(p))] * 100), "/".join("%d%%" % round(v * 100) for v in D.SEA_TRADE), D.SEA_TRADE_PORTS, round((1 - D.SEA_PIRACY) * 100), D.SEA_GUARD))
        L.append("THE AIR (discoveries flight, bombers, jet_engines): an aircraft has a BASE, the province it was raised in. `move <aircraft> P<id>` to a province that is not yours is a SORTIE: it flies there over anything, "
                 "fights within its range while it stays, and turns for home by itself when its readiness falls under %d (it burns %g readiness an hour away from base and regains %g an hour on the ground; "
                 "with readiness 0 in the air it goes down). `move` to a supplied province of your own makes that its new base. Fighters (ftr) shoot at aircraft; bombers (bmr) hit ground units and ships in the "
                 "province they were sent against, and troops at sea. Aircraft on the ground cannot be shot at, but are lost if their base province is taken. Aircraft never take or hold land. "
                 "Ground units can hit aircraft only after assault_rifles (va 0.15); ships from the great-war age (va 0.3); carriers (cvn) reach 10 cells against everything."
                 % (D.AIR_HOME, D.AIR_BURN, D.AIR_REST))
        L.append("SPACE: satellites let you see every province in the world (strengths stay estimates where you have no unit near). ballistic_missiles gives `strike P<id>` on any province in your sight: %s, lands after %d h, "
                 "every unit in the province that is not yours or a pact partner's loses about %g strength (halved per fort level x0.5) and is pinned, the stock there halves, roads and development are damaged."
                 % (", ".join("%d %s" % (v, k) for k, v in D.STRIKE.items()), D.STRIKE_HOURS, D.STRIKE_DMG))
        L.append("WAR: at sea and in the air units fire only at factions you are AT WAR with. You are at war with a faction for %d days after the last real assault on land between you (either way), "
                 "a missile strike, an air or naval attack on ground units, or `declare <faction>`; the other side is told. A pact ends it. On land nothing changes: see FRONTS. api.wars lists whom you are at war with."
                 % (D.WAR_HOURS // 24))
        if g.ages:
            L.append("LOCAL PEOPLES: land that no faction owns is not empty. Each such province has a militia of the people who live there (%g to %g units' worth of strength, about %g more around a city, x%g in desert, tundra and jungle; "
                     "api.provs[id]['locals'] and the province lists show the strength as you last saw it). They never leave their province and attack nobody. Units that enter it (scouts excepted) fight them every hour: "
                     "per 100 strength the locals have attack %g and defence %g, times the nominal power of THEIR age, defence also times the terrain's cover; their age is %d ages behind the median faction's (never before ancient). "
                     "Your units' fire is their atk x strength x readiness as in any fight; the locals' fire is spread evenly over your units there. The province can be taken as usual once the militia is at 0. "
                     "A militia nobody is pressing regains %d%% of its full strength a day, and land that loses its owner fills up again the same way. "
                     "Free land also joins a neighbour by itself, without a fight: a faction of the locals' own age that borders a free province draws it in over about %d years (now %d days) if it owns all the land around it, "
                     "twice as long if it owns almost none; a faction 1, 2, 3 ages ahead of the locals takes a 4th, a 9th, a 16th of that. Several neighbours each fill their own share and the first to be full gets the province, "
                     "with its militia gone and nothing wrecked; it waits while another faction's troops stand there. "
                     "The same holds for your own land: a province cut off from every one of your depots (the 'supply cut' event; no way by land, by your shipping or over a partner's roads) stays yours for %d years (now %d days) "
                     "as long as none of your units other than scouts stands in it; then it goes over to the faction that owns most of the land around it, or to its own people if no faction borders it. Reconnecting it resets the count."
                     % (D.LOCAL_BASE * D.LOCAL_SPREAD[0], D.LOCAL_BASE * D.LOCAL_SPREAD[1], D.LOCAL_CITY, D.LOCAL_HARSH, D.LOCAL_ATK, D.LOCAL_DFN, D.LOCAL_LAG, round(D.LOCAL_HEAL * 100), D.LOCAL_JOIN, round(D.LOCAL_JOIN * A.CAL_HOURS / A.CAL_YEARS / 24.0), D.LOCAL_CUT, round(D.LOCAL_CUT * A.CAL_HOURS / A.CAL_YEARS / 24.0)))
        if g.ages:
            yr = lambda y: round(y * A.CAL_HOURS / A.CAL_YEARS / 24.0)
            L.append("PEOPLE AND POLICIES: every land province has people (api.provs[id]['people'], in thousands, for land you see; api.people for your realm). About %d million live in the world in the year 0, spread as the historians reckon they were (most in the great river plains of Asia, few in the forests and grasslands of the north and of the far continents). "
                     "Every province has a land room ('land_room' in api.provs, thousands): what it feeds with the knowledge of the year 0 once its land is fully opened (%g x; never less than 1.1 x its people of the year 0). "
                     "People grow towards land room x your discoveries (%s; +%d%% per level of development) at %.2f%% a year when there is room (more with: %s), "
                     "less in developed provinces (rate / (1 + %g x level)). A day of fighting in a province kills %.1f%% of its people (never more than 3%% for a year of fighting), a storming %d%%. A province's res yield follows "
                     "(people now / land room)^%g and its manpower yield the same ^%g, so empty land yields little until it fills. "
                     "You hold one choice in each of these areas and may change it with 'policy <area> <choice>'; a new choice takes effect gradually over %d years (%d days) and the area cannot be changed again for %d years (%d days):"
                     % (D.POP_WORLD0 / 1000, D.POP_ROOM0, ", ".join("%s x%g" % kv for kv in D.POP_CAP_TECH.items()), round(D.POP_DEV_CAP * 100), D.POP_R * 100, ", ".join("%s +%.2g%%" % (k, v * 100) for k, v in D.POP_R_TECH.items()),
                        D.POP_DEV_DROP, D.POP_BATTLE * 100, round(D.POP_SACK * 100), D.POP_EXP_Y, D.POP_EXP_MP, D.POLICY_PHASE, yr(D.POLICY_PHASE), D.POLICY_LOCK, yr(D.POLICY_LOCK)))
            if D.WORKS:
                L.append("THE WORKS OF THE LAND: what %s add to the people a land feeds reaches a province only as far as roads and railways carry it there. A province with no infrastructure gets %d%% of that gain, "
                         "one with infrastructure %g or more all of it, in between in proportion (api.provs[id]['works'] is the share a province of yours gets now). The older discoveries work everywhere. "
                         "This holds for land you take as well: it feeds what its own infrastructure allows, whatever you know." % (", ".join(D.WORKS_TECH), round(D.WORKS_MIN * 100), D.WORKS_FULL))
            if D.WORKS_OWN:
                L.append("THE PEOPLE BUILD: in a province of yours that is supplied, not fought over and below the level your age can build, infrastructure also rises with no order: one level in %g years x that level "
                         "where the land is one with your realm (integration), slower in proportion where it is not, and only up to the level whose upkeep is %d%% of what the province yields a day. "
                         "Its upkeep is yours as for any infrastructure. `build` raises a level in %d hours for its price, on any land of yours." % (D.WORKS_OWN_YEARS, round(D.WORKS_OWN_SHARE * 100), D.INFRA_HOURS))
            names = dict(births="births", res="res yield", mp="manpower yield", cap="people the land feeds", dev_grow="town growth", cap_dev="people a developed province feeds", cap_rural="people an undeveloped province feeds",
                         births_then="births once you have %s" % D.BIRTHS_THEN, city_births="births in developed provinces before sanitation", city_births_clean="births in developed provinces once you have sanitation", integ="speed of integration", unrest="unrest")
            for ax, rows in D.POLICIES.items():
                L.append(" %s: " % ax + " | ".join("%s%s (%s%s)" % (o, " [needs %s]" % need if need else "", word, "; " + ", ".join("%s x%g" % (names[k], v) for k, v in fx.items()) if fx else "") for o, need, fx, word in rows))
            L.append(" health public adds %.1f%% a year to growth and costs %g res a day per million people. borders open: each year %.1f%% of the people of a foreign or free neighbour province x the room you have left moves in. "
                     "rule autonomy also multiplies the yield of land not yet integrated by %g. The first choice in each line is what you start with. Nothing here is required; these are trades and they are yours to make."
                     % (D.HEALTH_R * 100, D.HEALTH_COST, D.MIGRATE * 100, D.AUTONOMY_YIELD))
            L.append("RULING A REALM: land you gain is not at once part of you. Every province has an integration share (api.provs[id]['integ'], 0-1): %g when taken from another faction, %g when it came from free people, "
                     "%g if it was fully yours once before, 1 for your land of the year 0. It rises to 1 over about %d years (%d days) and stops while there is fighting there. A province yields %d%% at integration 0 and 100%% at 1. "
                     "Your age can administer a certain number of provinces (%s for %s; +%d for every working depot, see THE SINEWS OF POWER for the limit; api.people['admin']). overreach = load / that number - 1, never below 0 (the load is your provinces, weighed as told under THE WEIGHT OF THE RULED). "
                     "remoteness = a province's supply distance from your nearest depot / %s (by age), at most 1; roads and railways shorten the distance; a province cut off counts as 1; "
                     "desert, tundra and jungle provinces count x %s as remote (by age). Jungle land feeds only %d%% as many people for an owner without %s. "
                     "Every province loses %d%% x remoteness + %d%% x overreach of its yield (at most %d%%), and integration goes slower: x 1/(1 + overreach) x (1 - remoteness/2). "
                     "UNREST (api.provs[id]['unrest'], 0-1; api.people['restless']): in a province without a garrison (any unit of yours other than scouts) unrest grows each year by "
                     "((1 - integration) x (0.3 + remoteness + 2 x overreach) + overreach x remoteness) / %d; a fully integrated province in a realm without overreach sheds %g/%d a year instead. A garrison stops the growth and empties it in %d years. "
                     "At 1 the province rises: it is free land again with %d%% of its militia, %d%% of its people are dead, and its unintegrated neighbours of yours gain %g unrest. Your capital never rises. "
                     "A FALLEN REALM BREAKS UP: when a faction loses its last depot, the victor gets only the provinces its troops stand in or that border its own land; the rest becomes free land with %d%% of its militia. "
                     "A FALLEN REALM CAN COME BACK: every province remembers whose homeland it was in the year 0. If such a province rises against a ruler that is not its home realm, it does not become free land: "
                     "if the home realm has fallen it lives again there (seat at that province, with the joined homeland provinces that are free or stand without the ruler's troops, militia in each, what it knew before plus what its ruler knew, and at war with that ruler); "
                     "if the home realm is alive and borders the province, the province goes back to it. The same happens to homeland set free when the realm ruling it falls."
                     % (D.INTEG_TAKEN, D.INTEG_FREE, D.INTEG_BACK, D.INTEG_YEARS, yr(D.INTEG_YEARS), round(D.INTEG_MIN * 100), "/".join(str(v) for v in D.ADMIN), "/".join(A.ERAS), D.ADMIN_DEPOT, "/".join("%g" % v for v in D.REACH), "/".join("%g" % v for v in D.WILD_REMOTE), round(D.FEVER_CAP * 100), D.FEVER_CURE,
                        round(D.CORR_DIST * 100), round(D.CORR_OVER * 100), round(D.CORR_MAX * 100), D.UNREST_YEARS, D.UNREST_REST, D.UNREST_YEARS, D.UNREST_CALM, round(D.REVOLT_MILITIA * 100), round(D.POP_REVOLT * 100), D.REVOLT_SPREAD, round(D.REVOLT_MILITIA * 100)))
            L.append("A RULER DRAWS ON PEOPLE, NOT ON ACRES: what a province of yours yields in res and in manpower is multiplied by (its people / the mean people of a land province in the world now) ^ %g, never below %g. "
                     "A province with four times the world's mean yields twice what its land alone would, one with a quarter of the mean half; api.people['world_mean'] is that mean in thousands, api.provs[id]['people'] the province's." % (D.POP_ABS, D.POP_ABS_MIN))
            L.append("A TOWN IS ITS PEOPLE: a level of development is worth its full yield only where the province has %g thousand people for every level (api.provs[id]['people'] is in thousands; "
                     "api.provs[id]['dev_hands'] is the development its people can work); each level beyond that is worth %g of a level, costs its full upkeep, and development does not grow by itself past it." % (D.DEV_PEOPLE, D.DEV_CHOKE_PEOPLE))
            L.append("AN IDEA WHOSE TIME HAS COME: a discovery is worked out faster once its age is long past in the calendar of the world: from the year its age ended, %d%% faster for every year since, up to %d times. A late start can be made up." % (round(100.0 / A.RIPE_YEARS), A.RIPE_MAX))
            L.append("A REALM TOO LARGE BREAKS: while your overreach (api.people['over']) is %g or more, that is while your load is at least %g times what your age can administer, once every %d years the fallen realm "
                     "whose old homeland lies farthest from your depots comes back in that homeland (as under A FALLEN REALM CAN COME BACK), at war with you: its governors make themselves kings. Homeland provinces where %d or more of your units stand stay with you; "
                     "thinner garrisons go over and are lost. Depots raise what you can administer, a later age raises it more, and land you give up or never take does not count." % (D.SPLIT_OVER, D.SPLIT_OVER + 1, D.SPLIT_YEARS, D.SPLIT_HOLD))
            if D.RULED and D.PEOPLES:
                L.append("THE WEIGHT OF THE RULED: the load (api.people['load']) counts 1 for each province of your old homeland and each fully integrated province, and for a province of another people that is not yet integrated "
                         "its people / the world's mean people per province (api.people['world_mean']), never less than 1: a crowded foreign plain weighs many times a stretch of empty land.")
                L.append("A PEOPLE IN ARMS: where garrisons are counted by the people (the age of nations, see above), a province that rises against you puts 1 unit's worth of men in the field for every such number of thousand people, "
                         "up to %d a province, and a fallen realm that comes back in its old homeland comes back with that many units of infantry in each province, not with a single militia. A nation rises as one: when it comes back by a rising, every province of its old homeland joined to the seat that the ruler has not fully integrated goes with it, and the ruler's garrisons there are lost; it has a seat of government (a depot) for every %d provinces, and it falls only when all are taken. A province taken from its own people in their old homeland starts with unrest %g, not 0. This holds for you too when your own people rise against a ruler." % (D.RISE_MAX, D.RISE_SEATS, D.RETAKE_UNREST))
            if D.SINEWS:
                L.append("THE SINEWS OF POWER (rules of this version): distance from your CAPITAL costs. A province's capital distance (api.provs[id]['cap_dist']) is the land steps from your capital; "
                         "once you have ships a sea zone counts %g and going through a harbour %g, so land reached by water is near (deep water and the long lanes only with navigation). Your age reaches %s such steps (%s). "
                         "A unit standing at capital distance d costs its upkeep x (1 + %g x d / that reach, d / reach at most 1); api.budget['far_upkeep'] is what distance adds each day now. "
                         "Land that was another people's homeland and is not yet integrated yields %d%% x (1 - d / reach) at integration 0 instead of %d%%: tribute from the far end of a realm does not arrive. "
                         "Depots add at most %d%% of your age's own number to what you can administer. A realm that comes back with ten or more provinces has %d seats, not one."
                         % (D.SEA_STEP_DIST, D.SEA_PORT_DIST, "/".join("%g" % v for v in D.CAP_REACH), "/".join(A.ERAS), D.FAR_UPKEEP, round(D.INTEG_MIN * 100), round(D.INTEG_MIN * 100), round(D.ADMIN_DEPOT_MAX * 100), D.RESTORE_SEATS))
                if D.CHART: L.append("THE CHARTING OF THE COASTS: once your troops can go by sea, the land on every sea zone your shipping can use is put on your map, as pilots and traders report it: you know that land is there and who rules it (api.provs, api.overseas), and you can deal with its rulers, but you do not see armies there. With ocean-going ships that reaches across the deep water.")
                L.append("THE TRADE OF THE OCEANS: with navigation the sea-trade rate of your open coast is up to %g times the figure of your age, following the square root of (harbour cities you reach / %d) instead of / %d. "
                         "sailing is worked out faster for every year after %d and navigation for every year after %d (as under AN IDEA WHOSE TIME HAS COME)." % (D.OCEAN_TRADE, D.OCEAN_TRADE_PORTS, D.SEA_TRADE_PORTS, A.RIPE_AT["sailing"], A.RIPE_AT["navigation"]))
            if D.PLAGUE:
                L.append("THE GREAT DYING: %s were apart from the rest of the world for ten thousand years and have not met its crowd diseases. From the day a faction seated outside one of them holds land inside it, or its shipping reaches that coast, "
                         "(or one seated inside holds land outside), below %g degrees of latitude, the people of every province of that zone fall to %d%% of their number over %d years, whoever rules them; "
                         "yields and manpower follow the people. api.people['plague'] = {zone: year it began}." % (" and ".join(z[0] for z in D.PLAGUE_ZONES), D.PLAGUE_LAT, round(D.PLAGUE_LEFT * 100), D.PLAGUE_YEARS))
            if D.STRIFE:
                L.append("THE SUCCESSION: your realm has a ruler. A reign ends at random, on average after %s years by your law of succession (policy 'succession'), and the succession fails in %s of reigns "
                         "(Kokkonen & Sundell 2014, 961 European monarchs 1000-1800); from the gunpowder age x%g, from the industrial age x%g. A failed succession adds %g unrest in every province of yours that is not yet integrated, "
                         "and when your load is more than %g x what you can administer, the region of your seat of power (depot) farthest from the capital may break away with the army standing there, "
                         "with chance %g x (load/admin - %g) (at most 90%%): its provinces (at least %d, at most %d%% of your land, those nearest that depot) become free land held by that army, or restore the fallen realm whose homeland it is. "
                         "api.people['ruler'] = {since, reigns, failed, last_failed, law}."
                         % (", ".join("%s %g" % kv for kv in D.REIGN.items()), ", ".join("%s %d%%" % (k, round(v * 100)) for k, v in D.DEPOSED.items()), D.STRIFE_AGE[2], D.STRIFE_AGE[3], D.STRIFE_UNREST, D.STRIFE_FROM,
                            D.STRIFE_SPLIT, D.STRIFE_FROM, D.STRIFE_MIN, round(D.STRIFE_SHARE * 100)))
            if D.EPID:
                L.append("PESTILENCE: great pandemics break out at random, on average once in %d years, in a crowded town of the Old World, and spread along the land (about %g provinces a year) and by ship between coasts up to %d sea zones apart. "
                         "Each province a wave reaches loses %d-%d%% of its people (the figure is the wave's own; most waves are mild, few as deadly as the Black Death), more where it is crowded (x (people / world mean)^%g, within x%g-%g); a province it has passed is spared for %d years. "
                         "%s and the health policy 'public' (x%g) cut your toll; a closed border halves its passage into your land. api.people['pestilence'] = {active: [{year, at, provinces, here}], past}."
                         % (round(1.0 / D.EPID_RATE), D.EPID_LAND, D.EPID_HOPS, round(D.EPID_KILL[0] * 100), round(D.EPID_KILL[1] * 100), D.EPID_CROWD, D.EPID_CROWD_LIM[0], D.EPID_CROWD_LIM[1], D.EPID_IMMUNE,
                            ", ".join("%s x%g" % kv for kv in D.EPID_CURE.items()), D.EPID_HEALTH))
            if D.FAMINE:
                L.append("DEARTH: a bad harvest strikes each of the world's %d great regions on average once in %d years (%s). It kills only where people press on what the land feeds: from %d%% of a province's room up, "
                         "up to %d%% of its people where it is full, and adds unrest in proportion. %s (railways only where infrastructure is %g or more) and the stores policy 'granaries' (x%g, costs %d%% of yields) cut the toll. "
                         "api.people['famines'] lists the latest."
                         % (len(D.POP_REGIONS), round(1.0 / D.FAMINE_RATE), "; ".join("x%g in %d-%d" % (x, a_, b_) for a_, b_, x in D.FAMINE_COLD), round(D.FAMINE_FROM * 100), round(D.FAMINE_KILL * 100),
                            ", ".join("%s x%g" % kv for kv in D.FAMINE_CURE.items()), D.FAMINE_RAIL, D.FAMINE_STORES, round((1 - D.POLICIES["stores"][1][2]["res"]) * 100)))
            if D.GENERALS:
                L.append("THE GUARDIAN'S DILEMMA: your land army is grouped into field commands by the nearest seat of power (depot); the command of your capital is your own. "
                         "A command whose depot lies %g or more steps from your capital and which holds %d%% or more of your land units builds up its commander's tenure (it starts again when it falls below). "
                         "Its commander rises in a year with chance %g x (its share of your land units / %g) x min(1, tenure / %g years), x%g from the industrial age and x%g from the great-war age. "
                         "Half the time he marches on the capital and takes the throne (as a failed succession); otherwise his region breaks away with his army (as under THE SUCCESSION), or if it cannot, his revolt is put down at the cost of part of his troops. "
                         "'rotate P<depot>' sends a new commander: tenure starts again, and the units of that command lose %g readiness and %g morale. api.people['commands'] = {depot: {units, share, steps, tenure, risk}} (risk a year)."
                         % (D.GEN_FAR, round(D.GEN_MIN * 100), D.GEN_RATE, D.GEN_REF, D.GEN_TENURE, D.GEN_AGE[3], D.GEN_AGE[4], D.GEN_ROTATE_RDY, D.GEN_ROTATE_MOR))
            if A.TOURN > 0:
                L.append("THE TOURNAMENT: on any day your units fight those of another faction whose income is at least %d%% of yours, your ARMS stand at 1; in peace they fall back to 0 over %d years "
                         "(fighting free peoples, rebels or a far poorer faction does not count). A discovery that opens a model of unit is worked out (1 + %g x arms) times as fast; other discoveries are not affected. "
                         "api.budget['arms'] is the value now." % (round(A.TOURN_PEER * 100), A.TOURN_YEARS, A.TOURN))
            L.append("THE FEW DO NOT ABSORB THE MANY: land that was another realm's homeland in the year 0 becomes yours (integrates) at full speed only while your own people, "
                     "those of your homeland and of land already integrated, number at least %g times the homeland people you rule that are not yet integrated. With fewer, integration there slows in proportion "
                     "(own people / (%g x those people)); api.people['assim'] is the factor now (1 = full speed). %s" % (D.ASSIM, D.ASSIM, "Land taken from free peoples counts in the same way: its people are not yours until it is integrated." + (" A PEOPLE IS ABSORBED OVER GENERATIONS: land outside your old homeland takes %d years, not %d, from 0 to full integration (the other factors as above); api.provs[id]['integ'] shows where each province stands." % (D.INTEG_YEARS_PEOPLE, D.INTEG_YEARS) if D.PEOPLES_GEN else "") if D.PEOPLES else "Land of free peoples and land won a piece at a time by a larger people is not slowed."))
            if D.CULTURE_ON and D.PEOPLES_GEN:
                L.append("TONGUE AND CUSTOM: how long a people takes to be absorbed depends on how far it stands from its ruler: %d years for a people of your own language family, %d for another people of your cultural sphere "
                         "and for free peoples, %d for strangers (in place of one figure for all). No people is beyond absorbing; it only takes longer. The families and spheres: %s."
                         % (D.CULTURE_YEARS[0], D.CULTURE_YEARS[1], D.CULTURE_YEARS[2], "; ".join("%s %s/%s" % (k, v[0], v[1]) for k, v in D.CULTURE.items())))
            L.append("THE AGE OF NATIONS: once YOU are in the industrial age or later, a province that was another realm's homeland in the year 0 and is not yet fully integrated is no longer held down by one unit: "
                     "it takes 1 unit + 1 for every %s thousand people there (industrial / great-war / modern and space); api.provs[id]['garrison_need'] gives the number, and the garrison standing order sends that many. "
                     "With fewer the unrest grows as if there were no garrison, and at 1 the province rises with your troops still in it. Integrated land and your own old homeland need 1 as before.%s" % (" / ".join("%d" % x for x in (D.NATION_POP24 if D.PEOPLES else D.NATION_POP)[3:6]), (" This holds for every province outside your old homeland that is not yet integrated, land taken from free peoples included." + (" NO GARRISON HOLDS A NATION FOR EVER: where more than 1 unit is needed, the full garrison no longer empties the unrest; it grows at %g of the pace it would have with no garrison (your rule policy's unrest factor applies, so autonomy slows it much further), and at 1 the province rises. Only integration ends it." % D.NATION_HELD if D.PEOPLES_GEN else "")) if D.PEOPLES else ""))
        if Session.CALL_EVERY:
            L.append(("SCHEDULED CHECK-INS: every %d years of the war you are asked, with a short view of your faction, whether you want to step in. If you do, you are shown the review of the war so far and your current file and may send a new one; "
                      "each step-in uses one of your %d calls for this war. Passing uses nothing." % (Session.CALL_EVERY, Session.CALLS)) if Session.CALL_MODE == "ask" else
                     ("SCHEDULED REVIEWS: every %d years of the war you are shown the review of the war so far and your current file and may send a new one, whatever your orders do. These reviews do not use up your calls." % Session.CALL_EVERY))
        if Session.CALLS:
            L.append("CALLING YOUR AUTHOR: a war is long and your standing orders are written before it. Up to %d times in one war your orders can call you back in with api.call_home('why'). "
                     "The war stops at that hour; you are shown your reason, where your faction stands, a review of the war so far and your current file, and you may send a new file, which takes over from that hour (api.mem is kept). "
                     "When to call, how often, and whether at all is for your orders to decide. api.calls_left shows what is left; calls that are not used are simply lost." % Session.CALLS)
        L.append("ROADS AND RAILWAYS join two neighbouring provinces (the infrastructure level above is what stands INSIDE one province: streets, yards, stores). "
                 "`road P<a> P<b>` builds a road, `rail P<a> P<b>` a railway (it replaces the road). Neighbours: that one stretch. Provinces further apart: the shortest way between them through your own supplied land, "
                 "as many stretches from P<a>'s end as you can pay for now (the reply says how many were started). Both ends of a stretch must be yours%s. "
                 "One stretch of road costs %d res and %d h, of railway %d res + %d %s and %d h, on open plain; other ground costs in proportion to its movement cost (forest about x1.5, hill x1.75, mountain x2.75), and x%g across a river (it is then a bridge: the river no longer slows or weakens those who hold both banks). "
                 "Upkeep a day: road %.2f, railway %.2f res per stretch. "
                 "What they do: land units move x%g along a road and x%g along a railway (the railway only carries its owner's units and those of factions with an access agreement, and not units in contact with the enemy or routed; everyone else uses it as a road); "
                 "a march along either in your own supplied land costs no readiness; a supply step along a road counts %.1f and along a railway %.1f (so depots reach much further and fronts at the end of a line are fed); "
                 "and a neighbour joined by road counts +%.2f, by railway +%.2f more towards your market (see ECONOMY). "
                 "A province taken by force keeps its roads; its railways become roads. Routes (`move`, api.path) take roads and railways into account by themselves. `q roads` lists yours; api.links lists all you have seen."
                 % ((" and you need the discovery %s for roads and %s for railways" % (D.LINK_NEED["road"], D.LINK_NEED["rail"])) if g.ages else "",
                    D.ROAD_COST, D.ROAD_HOURS, D.RAIL_COST, D.RAIL_NEED[1], D.RAIL_NEED[0], D.RAIL_HOURS, D.LINK_RIVER, D.ROAD_KEEP, D.RAIL_KEEP, D.ROAD_MOVE, D.RAIL_MOVE, D.ROAD_HOP, D.RAIL_HOP, D.LINK_ROAD, D.LINK_RAIL))
        L.append("CAPITAL: your res is finite and everything draws on the same purse: raising units, their upkeep every day, discoveries and upgrades, refits, development and roads and their upkeep, depots, missiles. "
                 "`q budget` / api.budget show: res in hand, income per day, upkeep per day (units, cities and roads), net per day, how many days the purse lasts at the present rate if net is negative, "
                 "what you have taken in and paid out so far by purpose, upkeep by unit kind, the res tied up in recruitment and research under way, and for every discovery open to you how many days of net income it costs. "
                 "Nothing in the rules tells you how to divide it.")
        return L

    def tree_view(self):
        """The tree as this faction knows it: status, its price now, what it needs and brings. No hidden data."""
        g, p = self.g, self.p; out = {}
        for t, (e, req, un, fx, word) in A.TREE.items():
            st = A.status(g, p.id, t)
            out[t] = dict(status=st, age=A.ERAS[e], needs=list(req), missing=[r for r in req if r not in p.known], opens=[c for c, n in un if A.OPENED_BY[c] == t], gate=A.gate(p, t),
                          new_models=[c for c, n in un if A.OPENED_BY[c] != t], effect=word, cost=A.cost(g, p.id, t) if st != "known" else None, res_now=A.price(g, p.id, t)[1] if st != "known" else None, hours=int(round(A.hours(p, t, g.tick) / getattr(p, "rspeed", 1.0))) if st != "known" else 0, seeped=round(A.seeped(p, t), 2),
                          known_to_met=sum(1 for o in p.met if t in g.players[o].known))
        return out

    def budget_view(self):
        g, p = self.g, self.p; net = p.income - p.upkeep - p.maint; kinds = {}
        for u in g.punits[p.id].values(): kinds[u.type] = kinds.get(u.type, 0.0) + u.st["upkeep"]
        tied = sum(p.stats[q[0]]["cost"] for q in p.queue if q[0] in p.stats); upq = sum(p.stats[q[0]]["upkeep"] for q in p.queue if q[0] in p.stats)
        tree = {}
        for t in A.TREE:
            if g.ages and A.status(g, p.id, t) == "open":
                c = A.cost(g, p.id, t); pay, res, extra = A.price(g, p.id, t); lack = sorted(k for k, v in c.items() if k != "res" and p.bank[k] < v)
                tree[t] = dict(cost=c, res_now=res, bought=extra, can_pay_now=p.res >= res, lacking=lack, days_of_net_income=round(res / net, 1) if net > 0 else None)
        return dict(res=round(p.res, 1), income=round(p.income, 1), upkeep_units=round(p.upkeep, 1), upkeep_works=round(p.maint, 1), far_upkeep=round(p.__dict__.get('far_upkeep', 0.0), 1), net=round(net, 1), supply_cost=round(p.supply_day, 1), debt_limit=round(p.debt_limit), supply_step=round(g.hop_of(p.id), 3),
                    days_left=round(p.res / -net, 1) if net < 0 else None, upkeep_share=round((p.upkeep + p.maint) / p.income, 3) if p.income > 0 else None,
                    earned=round(p.earned), spent={k: round(v) for k, v in p.spent.items()}, upkeep_by_kind={k: round(v, 1) for k, v in sorted(kinds.items())},
                    units=len(g.punits[p.id]), in_training=len(p.queue), res_in_training=tied,
                    upkeep_in_training=round(upq, 1), net_after_training=round(net - upq, 1), upkeep_per_unit={c: round(st["upkeep"], 3) for c, st in sorted(p.stats.items())}, research=[r[0] for r in p.research],
                    research_speed=round(getattr(p, "rspeed", 1.0), 2), arms=round(getattr(p, "arms", 0.0), 2), traded={k: round(v) for k, v in p.trade.items()}, sea_trade={k: (round(v, 3) if isinstance(v, float) else v) for k, v in p.__dict__.get("sea_trade", {}).items() if k != "open"}, stock=dict(p.bank), income_by=dict(p.inc), fuel_per_day=round(p.fuel, 2), open_discoveries=tree)

    def sea_view(self, around=None, steps=3):
        g, p = self.g, self.p; rz = g.searange[p.id]; blk = g.blockade[p.id]; out = {}
        zs = [i for i in p.explored if i >= g.sea0]
        if around is not None:
            near = set(g.provs[around].coast) if around < g.sea0 else {around}; fr = list(near)
            for _ in range(steps):
                fr = [b for a in fr for b in g.provs[a].nbrs if b not in near]; near.update(fr)
            zs = [i for i in zs if i in near]
        for i in sorted(zs):
            pr = g.provs[i]
            out[i] = dict(nbrs=list(pr.nbrs), coast=list(pr.coast), deep=pr.deep, x=pr.cx, y0=pr.cy, visible=i in p.visible, reach=rz.get(i), closed=i in blk,
                          mine=sum(1 for u in g.pos[i] if u.owner == p.id))
        return out

    def known_path(self, a, b):
        """Route using only land this player has explored (the destination may be the first unexplored step)."""
        g = self.g; ex = self.p.explored
        if a not in ex or (b not in ex and not any(c in ex for c in g.provs[b].nbrs)): return None
        r = g.path(a, b)
        if r and any(i not in ex for i in r[:-1]): r = g._path(a, b, None, None, ex)
        return r

    def region(self, start, steps):
        seen = {i: 0 for i in start}; q = list(start); k = 0; provs = self.g.provs
        while k < len(q):
            a = q[k]; k += 1
            if seen[a] >= steps: continue
            for b in provs[a].nbrs:
                if b not in seen: seen[b] = seen[a] + 1; q.append(b)
        return seen

    def tech_view(self):
        """Every upgrade line as this faction knows it: levels done, status, cost and time of the next level. No hidden data."""
        g = self.g; out = {}
        for line in g.tech_lines():
            if "." in line and line.split(".")[0] not in self.p.stats: continue
            lv, st = g.tech_status(self.pid, line)
            out[line] = dict(level=lv, status=st, cost=g.tech_cost(line, lv + 1) if st == "open" else None, hours=D.TECH_HOURS * (lv + 1) if st == "open" else 0)
        return out

    def _prov_row(self, i):
        pr = self.g.provs[i]
        return "%d %s%s%d %d/%d%s%s:%s" % (pr.id, pr.terrain[0], pr.biome[:1], pr.elev, pr.y, pr.mp, "c" if pr.city else "",
                                         "".join(" %s%d" % (D.DEP_CODE[k], getattr(pr, k)) for k in D.STRAT if getattr(pr, k)),
                                         ",".join(("~%d" % b if b in pr.sea else "=%d" % b if b in pr.river else str(b)) for b in pr.nbrs))

    def _near_cap(self):
        kc = self.p.known_caps
        if not kc: return None
        if len(kc) == 1: return next(iter(kc.values()))
        pc = self.g.provs[self.p.capital]
        return min(kc.values(), key=lambda c: (self.g.provs[c].cx - pc.cx) ** 2 + (self.g.provs[c].cy - pc.cy) ** 2)

    # ============================================================ observation
    def _lines(self):
        g, p, pid = self.g, self.p, self.pid; L = {}
        mine = [u for u in g.punits[pid].values()]
        own = [i for i in range(g.n) if g.owner[i] == pid]
        L["H"] = ("y%d %s " % (A.year(g.tick), A.ERAS[A.era_of(p)]) if g.ages else "") + "t%d res%d%+d mp%d%+d steel%d%+d oil%d%+d rare%d%+d coal%d%+d rubber%d%+d own%d units%d %s%s" % (
            g.tick, p.res, round(p.income - p.upkeep), p.mp, round(p.mp_income), p.bank["steel"], round(p.inc["steel"]), p.bank["oil"], round(p.inc["oil"] - p.fuel),
            p.bank["rare"], round(p.inc["rare"]), p.bank["coal"], round(p.inc["coal"]), p.bank["rubber"], round(p.inc["rubber"]), len(own), len(mine),
            D.SEASONS[g.season_at(g.tick, g.provs[p.capital].lat)], " NO-FUEL" if p.nofuel else "")
        old = {}
        for u in g.punits[self.pid].values():
            if u.st is not p.stats[u.type]: old[u.type] = old.get(u.type, 0) + 1
        if p.research or old:
            L["T"] = "T research " + (" | ".join("%s L%d %dh" % (r[0], r[1], r[2]) for r in p.research) or "none") + \
                     ("  old models: " + " ".join("%s %d" % kv for kv in sorted(old.items())) if old else "")
        dv = self.dip_view()
        if dv["pacts"] or dv["offers_in"] or dv["offers_out"] or dv["inbox"] or dv["deals"]:
            am = lambda d: " ".join((k if k.startswith("P") else "%d %s" % (v, k)) for k, v in sorted(d.items())) or "nothing"
            ot = lambda o: ("%s %s" % (o["kind"], "%dh" % o["hours"] if o["hours"] else "open-ended")) if o["kind"] in ("pact", "alliance") else "%s they give %s you give %s" % (
                "daily supply" if o["kind"] == "supply" else "trade", am(o["they_give"]), am(o["you_give"]))
            L["D"] = "D pacts: %s | offers to you: %s | your offers: %s | letters: %s" % (
                (" ".join("%s%s%s" % (k, "" if v["kind"] == "pact" else "[%s]" % v["kind"], "(ends t%d)" % v["ends"] if v["ends"] is not None else "") for k, v in sorted(dv["pacts"].items())) or "none") +
                ("  deliveries: " + "; ".join("#%d %s you give %s get %s" % (d["id"], d["with"], am(d["you_give"]), am(d["they_give"])) for d in dv["deals"]) if dv["deals"] else ""),
                "; ".join("#%d %s: %s" % (o["id"], o["frm"], ot(o)) for o in dv["offers_in"]) or "none",
                "; ".join("#%d to %s: %s" % (o["id"], o["to"], ot(o)) for o in dv["offers_out"]) or "none",
                " / ".join("t%d %s: %s" % (m["t"], m["frm"], m["text"]) for m in dv["inbox"][-3:]) or "none")
        L["O"] = "O " + _ids(own)
        fr = [i for i in self.front if i in g.units]
        ex = sum(1 for i in self.expand if i in g.units)
        if fr or ex: L["F"] = "F front order: %d units" % len(fr) + (", expand order: %d" % ex if ex else "")
        ek = {}
        for i, o in p.known_owner.items():
            if o >= 0 and o != pid: ek.setdefault(o, []).append(i)
        if ek: L["K"] = "K " + " | ".join("p%d %s%s" % (o, _ids(ek[o]), " cap P%d" % p.known_caps[o] if o in p.known_caps else "") for o in sorted(ek))
        # Units are reported per province, and only where it matters: border provinces, battles and marches you
        # ordered yourself. Everything else collapses into one 'rear' line, so the text stays small with 200 units.
        bd = self.border(); byp = {}
        for u in mine: byp.setdefault(u.prov, []).append(u)
        rear_n = rear_p = 0
        for prov in sorted(byp):
            us = byp[prov]
            hot = prov in bd or any(u.fighting or not u.supplied for u in us)
            if not hot: rear_n += len(us); rear_p += 1; continue
            t = "U P%d %du %d%% r%d x%d m%d st%d" % (prov, len(us), math.ceil(sum(u.str for u in us) / len(us) / 20) * 20,
                                              int(sum(u.rdy for u in us) / len(us) / 25) * 25, int(sum(u.xp for u in us) / len(us) / 20) * 20,
                                              int(sum(u.mor for u in us) / len(us) / 20) * 20, int(g.stock[prov] / 50) * 50)
            pl = {}
            for u in us:
                if u.plan_t >= 0 and u.fighting != 1: pl.setdefault(u.plan_t, []).append(u.plan_b)
            for k in sorted(pl): t += " prep>P%d %du +%d" % (k, len(pl[k]), int(sum(pl[k]) / len(pl[k]) / 10) * 10)
            mv = {}
            for u in us:
                if u.path and u.fighting == 1:
                    k = "atk>P%d" % u.path[0]; mv[k] = mv.get(k, 0) + 1
            for k in sorted(mv): t += " %s %du" % (k, mv[k])
            if any(u.dry for u in us): t += " dry"
            if any(not u.supplied for u in us): t += " nosup"
            if g.fort_level(prov): t += " f%d" % g.fort_level(prov)
            L["U%d" % prov] = t
        if rear_n: L["Ur"] = "U rear %du in %d provinces" % (rear_n, rear_p)
        for i in sorted(p.visible):
            if not g.pos[i]: continue
            est = g.estimate(pid, i)
            if not est or not est[3]: continue
            lvl, c, st, n = est
            sb = 50 if st <= 50 else int(round(st / 100.0)) * 100
            who = "p%d " % next(u.owner for u in g.pos[i] if u.owner != pid) if self.multi else ""
            L["E%d" % i] = (("E P%d %s%du s%d" % (i, who, n, sb)) if lvl == 2 else ("E P%d %s~%du s~%d" % (i, who, n, sb))) + \
                (" f%d" % g.fort_level(i) if g.fort_level(i) else "")
        if p.queue:
            c = {}
            for q in p.queue: c[q[0]] = c.get(q[0], 0) + 1
            L["R"] = "R training " + _counts(c)
        return L

    def _events(self):
        ev = self.p.events[self._ev:]; self._ev = len(self.p.events)
        if not ev: return None
        parts = []; took = []; lostp = []; agg = {}
        for (t, kind, text) in ev:
            if kind == "took": took.append(text)
            elif kind == "lostprov": lostp.append(text)
            elif kind in ("retreat", "broke", "nosupply", "fort"): agg.setdefault("n", {}); agg["n"][kind] = agg["n"].get(kind, 0) + 1
            elif kind in ("kill", "lost", "ready"):
                a = agg.setdefault(kind, {}); k = text.split("#")[0].split(" ")[0]; a[k] = a.get(k, 0) + 1
            else: parts.append("%d %s" % (t, text))
        if took: parts.append("took " + ",".join(took))
        if lostp: parts.append("lost province " + ",".join(lostp))
        if "n" in agg: parts.append(" ".join("%s×%d" % kv for kv in agg["n"].items()))
        for kind in ("ready", "lost", "kill"):
            if kind in agg: parts.append("%s %s" % ({"lost": "lost unit"}.get(kind, kind), " ".join("%s×%d" % kv for kv in agg[kind].items())))
        return "X " + " | ".join(parts)

    def pending_events(self, kinds=("battle", "lostprov", "cut", "retreat", "lost", "intel", "nosupply", "tech", "mail", "gift", "offer", "pact", "news")):
        return sum(1 for (t, k, x) in self.p.events[self._ev:] if k in kinds)

    def obs(self, mode="delta"):
        L = self._lines(); last = self._last; out = [L["H"]]
        if mode == "full" or not last:
            out += [v for k, v in L.items() if k != "H"]
        else:
            out += [v for k, v in L.items() if k not in ("H", "O", "K") and last.get(k) != v]   # O/K changes arrive as events
            gone = {"U": [], "E": []}
            for k in last:
                if k not in L and k[0] in "UE" and k != "Ur": gone[k[0]].append(k[1:])
            out += ["-%s %s" % (c, " ".join("P" + x for x in v)) for c, v in gone.items() if v]
            if "R" in last and "R" not in L: out.append("R none")
        ev = self._events()
        if ev: out.append(ev)
        if self.g.over:
            out.append("GAME OVER: " + ("draw" if self.g.winner is None else ("you win" if self.g.winner == self.pid else "you lose")))
        self._last = L
        return "\n".join(out)

    def obs_json(self):
        g, p, pid = self.g, self.p, self.pid
        return dict(tick=g.tick, manpower=round(p.mp, 1), manpower_per_day=p.mp_income, resources=round(p.res, 1), steel=round(p.bank["steel"]), oil=round(p.bank["oil"]), rare=round(p.bank["rare"]),
                    research=[list(r) for r in p.research], tech=dict(p.tech), dead_ends=sorted(p.dead), diplomacy=self.dip_view(), income_per_day=p.income, upkeep_per_day=p.upkeep, capital=p.capital,
                    provinces=[dict(id=i, owner=("me" if p.known_owner.get(i) == pid else "neutral" if p.known_owner.get(i, -1) < 0 else "enemy"), visible=i in p.visible, supplied=i in p.supplied,
                                    terrain=g.provs[i].terrain, city=g.provs[i].city, manpower=g.provs[i].mp,
                                    fort=p.known_fort.get(i, 0), **{"yield": g.provs[i].y})
                               for i in sorted(p.explored) if g.provs[i].terrain != "water"],
                    units=[dict(id=u.id, type=u.type, province=u.prov, strength=round(u.str, 1), path=list(u.path),
                                progress=round(u.prog, 2), fighting=bool(u.fighting), supplied=u.supplied, group=u.group)
                           for u in g.punits[pid].values()],
                    enemy=[dict(province=i, exact=e[0] == 2, types=e[1], strength=e[2], count=e[3])
                           for i in sorted(p.visible) if g.pos[i] for e in [g.estimate(pid, i)] if e and e[3]],
                    recruiting=[dict(type=q[0], province=q[1], hours_left=q[2]) for q in p.queue])

    # ============================================================ commands
    def _fac(self, tok):
        t = tok.lower().rstrip(":,")
        for q in self.g.players:
            if q.faction == t or t == "f%d" % q.id: return q.id
        raise CmdError("unknown faction '%s'" % tok)

    def _amounts(self, toks):
        d = {}
        while toks:
            if len(toks) >= 2 and toks[0].isdigit() and toks[1].lower() in D.GIVE: d[toks[1].lower()] = d.get(toks[1].lower(), 0) + int(toks[0]); del toks[:2]
            elif toks[0][:1] in "Pp" and toks[0][1:].isdigit(): d["P" + toks[0][1:]] = 1; del toks[:1]
            else: break
        return d

    def dip_view(self):
        """Everything this faction knows about its dealings: who it has met, pacts, open offers both ways, letters."""
        g, pid = self.g, self.pid; name = lambda i: g.players[i].faction
        pacts = {}
        for (a, b), pc in g.pacts.items():
            if pid in (a, b):
                end = [x for x in (pc["ends"], pc["until"]) if x is not None]
                pacts[name(b if a == pid else a)] = dict(since=pc["since"], ends=min(end) if end else None, broken_by=name(pc["by"]) if pc["by"] is not None else None,
                                                         kind="alliance" if pc.get("ally") else "truce" if pc.get("truce") else "pact")
        f = lambda o, mine: dict(id=o["id"], kind=o["kind"], hours=o["hours"], lapses=o["t"] + D.OFFER_HOURS,
                                 they_give=dict(o["want"] if mine else o["give"]), you_give=dict(o["give"] if mine else o["want"]), **({"to": name(o["to"])} if mine else {"frm": name(o["frm"])}))
        deals = [dict(id=d["id"], **{"with": name(d["b"] if d["a"] == pid else d["a"])}, you_give=dict(d["give"] if d["a"] == pid else d["want"]),
                      they_give=dict(d["want"] if d["a"] == pid else d["give"]), since=d["since"], until=d["until"]) for d in g.deals.values() if pid in (d["a"], d["b"])]
        return dict(met=sorted(name(i) for i in g.met(pid)), pacts=pacts, deals=deals,
                    offers_in=[f(o, False) for o in g.offers.values() if o["to"] == pid], offers_out=[f(o, True) for o in g.offers.values() if o["frm"] == pid],
                    inbox=[dict(t=m["t"], frm=name(m["frm"]), text=m["text"]) for m in self.p.mail[-20:]])

    def powers_view(self):
        """What this faction can tell about every faction it has met (and itself) from the land it has explored: how much land and how many
        cities it knows to be theirs and what the deposits on that land yield per day. Nothing here is beyond the fog."""
        g, p = self.g, self.p; out = {}; acc = {}
        for i, o in p.known_owner.items():
            if o < 0 or i not in p.explored: continue
            pr = g.provs[i]; a = acc.setdefault(o, dict(land=0, cities=0, deposits=dict.fromkeys(D.STRAT, 0)))
            a["land"] += 1; a["cities"] += 1 if pr.city else 0
            for k in D.STRAT: a["deposits"][k] += getattr(pr, k)
        for o in [p.id] + sorted(g.met(p.id)):
            a = acc.get(o, dict(land=0, cities=0, deposits=dict.fromkeys(D.STRAT, 0))); pc = g.pacts.get((min(o, p.id), max(o, p.id)))
            a["relation"] = "self" if o == p.id else "none" if pc is None else "alliance" if pc.get("ally") else "truce" if pc.get("truce") else "pact"
            a["deliveries"] = sum(1 for d in g.deals.values() if {d["a"], d["b"]} == {o, p.id})
            if o == p.id: a["me"] = True
            out[g.players[o].faction] = a
        return out

    def economy_view(self):
        """Your developed or road-built provinces (richest first), what is being built, upkeep, and who shares roads with you."""
        g, p = self.g, self.p; rows = []
        ct = lambda c: "%d res + %d %s" % (c[0], c[2], c[1]); cd = lambda c: {"res": c[0], c[1]: c[2]}
        can = lambda c: p.res >= c[0] and p.bank[c[1]] >= c[2]; dt = g.dev_top(p.id); it = g.dev_top(p.id, "infra")
        for i in g.owned[p.id]:
            if g.dev[i] > 0 or g.infra[i] > 0:
                rows.append(dict(prov=i, dev=round(g.dev[i], 2), room=g.room(i), infra=round(g.infra[i], 2), agg=round(g.agg[i], 3), yield_now=round(g.prod[i], 2), base=g.provs[i].y, city=g.provs[i].city,
                                 dev_cost=cd(g.dev_cost(i)) if g.dev[i] + 1 <= dt else None, infra_cost=cd(g.infra_cost(i)) if g.infra[i] + 1 <= it else None,
                                 dev_text=ct(g.dev_cost(i)) if g.dev[i] + 1 <= dt else "top", infra_text=ct(g.infra_cost(i)) if g.infra[i] + 1 <= it else "top",
                                 can_dev=g.dev[i] + 1 <= dt and can(g.dev_cost(i)), can_infra=g.infra[i] + 1 <= it and can(g.infra_cost(i))))
        rows.sort(key=lambda r: (-r["yield_now"], r["prov"]))
        return dict(income=round(p.income, 1), upkeep=round(p.upkeep, 1), maint=round(p.maint, 1), works=[list(w) for w in p.works],
                    roads=sum(1 for i in g.owned[p.id] for b, l in g.lk[i].items() if l == 1 and (b > i or g.owner[b] != p.id)), rails=sum(1 for i in g.owned[p.id] for b, l in g.lk[i].items() if l == 2 and (b > i or g.owner[b] != p.id)),
                    access=sorted(g.players[b].faction for a, b in g.access if a == p.id), provs=rows)

    def depot_view(self):
        """Your depots: share of the treasury held, wanted weight, hours until open, provinces served, load / capacity and output factor."""
        g, p = self.g, self.p; out = {}; served = {}
        for b, d in g.hub[p.id].items(): served[d] = served.get(d, 0) + 1
        for d in sorted(p.depots):
            cap = D.HUB_LOAD_CITY if g.provs[d].city else D.HUB_LOAD
            dist = self.foreign_dist(d)
            out[d] = dict(share=round(p.depots[d], 3), weight=p.depot_want.get(d, 0.0), opens_in=p.depot_build.get(d, 0), serves=served.get(d, 0),
                          load=round(g.load[p.id].get(d, 0.0), 1), capacity=cap, output=round(g.throttle[p.id].get(d, 1.0), 2), city=bool(g.provs[d].city),
                          res_held=int(p.res * p.depots[d]), foreign_dist=dist, exposed=dist == 1)
        return out

    def foreign_dist(self, d):
        """Steps from province d to the nearest land you know to be another faction's (1 = next door), looked for up to 3 steps; None = further."""
        g, p = self.g, self.p; ko = p.known_owner; seen = {d}; ring = [d]
        for k in (1, 2, 3):
            nxt = []
            for a_ in ring:
                for b_ in g.provs[a_].nbrs:
                    if b_ in seen or b_ >= g.sea0: continue
                    seen.add(b_); nxt.append(b_)
                    if ko.get(b_, -1) >= 0 and ko[b_] != p.id: return k
            ring = nxt
        return None

    def army_view(self, level=0):
        """The state of this faction's own army and supply, at the detail asked for.
        0: one line of totals. 1: also by unit type, by standing order, and the front as a whole. 2: also every province that holds units."""
        g, p, pid = self.g, self.p, self.pid; us = list(g.punits[pid].values()); n = max(1, len(us)); own = g.owner
        sh = lambda k: round(k / n, 3)
        def cond(rows):
            m = max(1, len(rows))
            return dict(n=len(rows), rdy=round(sum(u.rdy for u in rows) / m, 1), mor=round(sum(u.mor for u in rows) / m, 1), str=round(sum(u.str for u in rows) / m, 1),
                        ready=round(sum(1 for u in rows if u.rdy >= 60) / m, 3), dry=round(sum(1 for u in rows if u.dry) / m, 3), moving=round(sum(1 for u in rows if u.path) / m, 3))
        out = cond(us); out.update(t=g.tick, spent=sh(sum(1 for u in us if u.rdy < 20)), contact=sh(sum(1 for u in us if u.contact)), fighting=sh(sum(1 for u in us if u.fighting)),
                                   unsupplied=sh(sum(1 for u in us if not u.supplied)), old_models=sum(1 for u in us if u.st is not p.stats[u.type]))
        if level < 1: return out
        use = lambda u: D.USE_ASSAULT if u.fighting == 1 else D.USE_DEFEND if u.fighting == 2 else D.USE_CONTACT if u.contact and not u.path else D.USE_IDLE
        order = lambda u: "front" if u.id in self.front else "expand" if u.id in self.expand else "explore" if u.id in self.explore else "garrison" if u.id in self.garrison else "direct"
        bt = {}; bo = {}; bp = {}
        for u in us: bt.setdefault(u.type, []).append(u); bo.setdefault(order(u), []).append(u); bp.setdefault(u.prov, []).append(u)
        out["by_type"] = {k: cond(v) for k, v in sorted(bt.items())}; out["by_order"] = {k: cond(v) for k, v in sorted(bo.items())}
        hops = g.hops[pid]; rows = []
        for i, v in sorted(bp.items()):
            mine = own[i] == pid; border = mine and any(own[b] >= 0 and own[b] != pid for b in g.provs[i].nbrs)
            inflow = g.stock_flow(pid, i) if mine else 0.0
            c = cond(v); c.update(prov=i, own=mine, border=border, stock=round(g.stock[i], 1) if mine else None, inflow=round(inflow, 2), burn=round(sum(use(u) for u in v), 2), holds=int(inflow / D.USE_CONTACT),
                                  hops=hops.get(i) if mine else None, fort=g.fort_level(i) if mine else None)
            rows.append(c)
        fr = [r for r in rows if r["border"]]; k = max(1, len(fr))
        out["front"] = dict(provinces=len(fr), units=sum(r["n"] for r in fr), units_per_province=round(sum(r["n"] for r in fr) / k, 1), rdy=round(sum(r["rdy"] * r["n"] for r in fr) / max(1, sum(r["n"] for r in fr)), 1),
                            stock_mean=round(sum(r["stock"] for r in fr) / k, 1), stock_empty=sum(1 for r in fr if r["stock"] < 1), inflow_per_h=round(sum(r["inflow"] for r in fr) / k, 2),
                            burn_per_h=round(sum(r["burn"] for r in fr) / k, 2), short=sum(1 for r in fr if r["burn"] > r["inflow"]),
                            holds=sum(r["holds"] for r in fr), over=sum(1 for r in fr if r["n"] > r["holds"]))
        if level >= 2: out["provinces"] = rows
        return out

    def _prov(self, tok):
        t = tok.lstrip("Pp")
        if tok == "capital": return self.p.capital
        if tok == "enemy":
            if not self.p.known_caps: raise CmdError("enemy capital not found yet")
            return self._near_cap()
        if not t.isdigit() or int(t) >= self.g.n: raise CmdError("bad province '%s'" % tok)
        i = int(t); ex = self.p.explored
        if i not in ex and not any(b in ex for b in self.g.nb2[i]): raise CmdError("P%d is unexplored" % i)
        return i

    def _sel(self, tok):
        g, pid = self.g, self.pid; ids = []
        mine = [u for u in g.punits[pid].values()]
        for part in tok.split(","):
            part = part.strip().lstrip("#")
            if not part: continue
            if part.isdigit(): ids.append(int(part))
            elif "-" in part and all(x.isdigit() for x in part.split("-", 1)):
                a, b = part.split("-", 1); ids += list(range(int(a), int(b) + 1))
            elif part in CODES: ids += [u.id for u in mine if u.type == part]
            elif part == "all": ids += [u.id for u in mine]
            elif part in ("land", "sea", "air"): ids += [u.id for u in mine if u.st["dom"] == ("land", "sea", "air").index(part)]
            elif part == "old": ids += [u.id for u in mine if u.st is not self.p.stats[u.type]]
            elif part[:4] == "old:" and part[4:] in CODES: ids += [u.id for u in mine if u.type == part[4:] and u.st is not self.p.stats[u.type]]
            elif part[0] == "@": pv = self._prov(part[1:]); ids += [u.id for u in mine if u.prov == pv]
            elif part in self.p.groups: ids += list(self.p.groups[part])
            else: raise CmdError("bad selector '%s'" % part)
        ids = [i for i in dict.fromkeys(ids) if i in g.units and g.units[i].owner == pid]
        if not ids: raise CmdError("selector '%s' matches nothing" % tok)
        return ids

    def act(self, text):
        ok = 0; out = []; n = 0
        rows = []
        for ln in text.split("\n"):          # ';' separates commands, except inside the free text of `say`
            if ln.strip().strip("`").strip().lower().startswith("say "): rows.append(ln)
            else: rows.extend(ln.split(";"))
        for raw in rows:
            line = raw.strip().strip("`").strip()
            if not line or line.startswith(("#", "//")): continue
            n += 1; self.stats["cmds"] += 1; vb = line.split()[0].lower()
            if vb != "q": self.verbs[vb] = self.verbs.get(vb, 0) + 1
            try:
                r = self._send(line) if D.NEWS else self._one(line)
                if r: out.append(r)
                else: ok += 1
            except CmdError as ex:
                self.stats["errors"] += 1; out.append("E%d %s: %s" % (n, line.split()[0], ex))
                key = "%s: %s" % (vb, re.sub(r"\d+", "N", str(ex)))[:90]
                self.last_refusal = dict(verb=vb, code=re.sub(r"[^a-z]+", "_", re.sub(r"\d+", "", str(ex).lower())).strip("_")[:48], text=str(ex)[:160])
                if key in self.rejects or len(self.rejects) < 200: self.rejects[key] = self.rejects.get(key, 0) + 1
            except Exception as ex:
                self.stats["errors"] += 1; out.append("E%d %s: bad syntax (%s)" % (n, line.split()[0], type(ex).__name__))
        return "\n".join((["ok %d" % ok] if ok else []) + out) or "no commands"

    # ------------------------------------------------------------ v36: news and orders travel at the pace of a rider
    UNIT_VERBS = ("move", "attack", "atk", "hold", "stop", "prepare", "prep", "fortify", "dig", "expand", "explore", "front", "garrison", "disband", "refit")
    PROV_VERBS = ("develop", "build", "road", "rail", "depot", "recruit")

    def news_step(self):
        """Hours a report or an order takes per step from the capital (0: at once)."""
        if not D.NEWS or not self.g.ages: return 0.0
        return D.NEWS_STEP[min(A.era_of(self.p), len(D.NEWS_STEP) - 1)]

    def news_delay(self, prov, cd=None, st=None):
        """Hours it takes news of `prov` to reach the capital, and an order to reach it from there."""
        st = self.news_step() if st is None else st
        if st <= 0: return 0
        cd = self.g.cap_dist(self.pid) if cd is None else cd
        if cd is None: return 0
        d = cd[prov]
        h = int(min(d, D.NEWS_FAR) * st + 0.5)
        return h if h >= 6 else 0                                   # within a day's ride of the court: at once

    def _late(self, kind, key, d, fresh):
        """What the capital knows of one thing now: the report that left `d` hours ago or more. Returns (value, its age in hours)."""
        nw = self.__dict__.setdefault("news", {}); k = (kind, key); e = nw.get(k); now = self.g.tick
        if d <= 0:
            if e is not None: del nw[k]
            return fresh, 0
        if e is None: nw[k] = [fresh, now, None, 0]; return fresh, 0      # first sight: the report that told you of it
        if e[2] is not None and now >= e[3] + d: e[0] = e[2]; e[1] = e[3]; e[2] = None
        if e[2] is None: e[2] = fresh; e[3] = now
        return e[0], now - e[1]

    def _send(self, line):
        """An order to far units or a far province goes by rider: it is carried out when it arrives. Everything else is done at once."""
        st = self.news_step()
        if st <= 0: return self._one(line)
        toks = line.split(); verb = toks[0].lower(); g = self.g
        if verb in self.UNIT_VERBS and len(toks) > 1:
            try: ids = self._sel(toks[1])
            except CmdError: return self._one(line)
            cd = g.cap_dist(self.pid); by = {}
            for i in ids: by.setdefault(self.news_delay(g.units[i].prov, cd, st), []).append(i)
            if list(by) == [0]: return self._one(line)
            out = None
            for d in sorted(by):
                ln = " ".join([toks[0], ",".join(str(i) for i in by[d])] + toks[2:])
                if d == 0:
                    r = self._one(ln)
                    if r: out = r
                else: self._post(d, ln)
            return out
        if verb in self.PROV_VERBS:
            for t in toks[1:]:
                tt = t.lstrip("Pp")
                if (t[:1] in "Pp" and tt.isdigit() and int(tt) < g.n) or t == "capital":
                    d = self.news_delay(self.p.capital if t == "capital" else int(tt), None, st)
                    if d > 0: self._post(d, line); return None
                    break
        return self._one(line)

    def _post(self, d, line):
        rd = self.__dict__.setdefault("road", []); rs = self.__dict__.setdefault("road_set", set())
        if line in rs: return                                          # the same order is already on the road
        if len(rd) >= D.NEWS_QUEUE: raise CmdError("too many orders on the road (%d)" % len(rd))
        import heapq
        self.road_n = getattr(self, "road_n", 0) + 1; self.road_sent = getattr(self, "road_sent", 0) + 1
        heapq.heappush(rd, (self.g.tick + d, self.road_n, line)); rs.add(line)

    def _arrive(self):
        """Orders that have reached their units and provinces are carried out (a refusal is recorded as for any order)."""
        rd = getattr(self, "road", None)
        if not rd: return
        import heapq
        now = self.g.tick
        while rd and rd[0][0] <= now:
            _, _, line = heapq.heappop(rd); self.road_set.discard(line); vb = line.split()[0].lower()
            try: self._one(line)
            except CmdError as ex:
                self.stats["errors"] += 1
                key = "%s: %s" % (vb, re.sub(r"\d+", "N", str(ex)))[:90]
                self.last_refusal = dict(verb=vb, code=re.sub(r"[^a-z]+", "_", re.sub(r"\d+", "", str(ex).lower())).strip("_")[:48], text=str(ex)[:160])
                if key in self.rejects or len(self.rejects) < 200: self.rejects[key] = self.rejects.get(key, 0) + 1
            except Exception: self.stats["errors"] += 1

    def _one(self, line):
        g, pid = self.g, self.pid
        toks = line.split(); verb = toks.pop(0).lower()
        if verb == "q": return self.query(" ".join(toks))
        if verb in ("expand", "explore", "front", "garrison") and toks:
            ids = [i for i in self._sel(toks[0]) if not g.units[i].st["dom"] and g.units[i].prov < g.sea0]
            if not ids: raise CmdError("ships, aircraft and troops at sea take no standing orders")
            toks[0] = ",".join(str(i) for i in ids)
        if verb in ("move", "attack", "atk", "hold", "stop", "prepare", "prep", "expand", "explore", "front", "disband") and toks and self.garrison:
            try: self.garrison.difference_update(self._sel(toks[0]))
            except CmdError: pass
        if verb == "declare": return g.order_declare(pid, self._fac(toks.pop(0)))
        if verb == "strike": return g.order_strike(pid, self._prov(toks.pop(0)))
        if verb in ("move", "attack", "atk"):
            ids = self._sel(toks.pop(0)); err = g.order_move(pid, ids, self._prov(toks.pop(0)), known=self.p.explored)
            self.front.difference_update(ids); self.expand.difference_update(ids); self.explore.difference_update(ids)
        elif verb in ("hold", "stop"):
            ids = self._sel(toks.pop(0)); err = g.order_hold(pid, ids); self.front.difference_update(ids); self.expand.difference_update(ids); self.explore.difference_update(ids)
        elif verb in ("prepare", "prep"):
            ids = self._sel(toks.pop(0)); err = g.order_prepare(pid, ids, self._prov(toks.pop(0))); self.front.difference_update(ids); self.expand.difference_update(ids); self.explore.difference_update(ids)
        elif verb in ("fortify", "dig"):
            ids = self._sel(toks.pop(0)); err = g.order_fortify(pid, ids)
        elif verb == "expand":
            ids = self._sel(toks.pop(0)); to = self._prov(toks.pop(0)) if toks and not toks[0].startswith("x") else None
            if toks and toks[0].startswith("x"): self.expand_x = max(0.5, min(20.0, float(toks.pop(0)[1:])))
            g.order_hold(pid, ids); self.front.difference_update(ids); self.explore.difference_update(ids)
            sc = [i for i in ids if g.units[i].type == "rec"]; ids = [i for i in ids if g.units[i].type != "rec"]
            self.expand.update(ids)
            for i in ids:
                if to is None: self.expand_to.pop(i, None)
                else: self.expand_to[i] = to
            self._run_expand(); err = None
            if sc:
                self.explore.update(sc); self._run_explore()
                if not ids: return "ok (scouts cannot take land: %d rec sent to explore instead)" % len(sc)
        elif verb == "explore":
            ids = self._sel(toks.pop(0)); g.order_hold(pid, ids); self.front.difference_update(ids); self.expand.difference_update(ids)
            self.explore.update(ids); self._run_explore(); err = None
        elif verb == "garrison":
            ids = [i for i in self._sel(toks.pop(0)) if g.units[i].type != "rec"]
            if not ids: raise CmdError("scouts cannot hold a province")
            self.front.difference_update(ids); self.expand.difference_update(ids); self.explore.difference_update(ids); self.garrison.update(ids); self._run_garrison(); err = None
        elif verb == "front":
            ids = self._sel(toks.pop(0))
            if toks and toks[0].lower().startswith("max"):
                try: cap = int(toks.pop(0)[3:])
                except ValueError: raise CmdError("write the limit as max<n>, for example max40")
                if cap < 0: raise CmdError("the limit cannot be negative")
                self.front_cap = cap
            fv = getattr(self, "front_vs", None)
            if fv is None: fv = self.front_vs = {}
            if toks and toks[0].lower() == "vs":
                toks.pop(0); f = self._fac(toks.pop(0))
                if f == pid: raise CmdError("that is you")
                for i in ids: fv[i] = f
            else:
                for i in ids: fv.pop(i, None)
            self.expand.difference_update(ids); self.explore.difference_update(ids); self.front.update(ids); self._run_front(); err = None
        elif verb == "frontweights":
            try: a_, b_ = float(toks.pop(0)), float(toks.pop(0))
            except (ValueError, IndexError): raise CmdError("write it as: frontweights <war> <pact>, for example frontweights 3 0.3")
            if not (0.05 <= a_ <= 20 and 0.05 <= b_ <= 20): raise CmdError("each weight must be between 0.05 and 20")
            self.front_w = (a_, b_); self._run_front(); err = None
        elif verb == "research":
            err = g.order_research(pid, toks.pop(0))
        elif verb == "policy":
            err = g.order_policy(pid, toks.pop(0).lower(), toks.pop(0).lower())
        elif verb == "rotate":
            from . import society as _SOC
            err = _SOC.rotate(g, pid, self._prov(toks.pop(0))) if D.GENERALS else "there are no field commands to rotate"
        elif verb == "say":
            to = self._fac(toks.pop(0)); err = g.order_say(pid, to, line.split(None, 2)[2] if len(line.split(None, 2)) > 2 else "")
        elif verb == "give":
            to = self._fac(toks.pop(0)); n = int(toks.pop(0)); err = g.order_give(pid, to, toks.pop(0).lower(), n)
        elif verb == "offer":
            to = self._fac(toks.pop(0)); kind = toks.pop(0).lower()
            if kind in ("pact", "alliance"): err, oid = g.order_offer(pid, to, kind, hours=int(toks[0]) if toks and toks[0].isdigit() else 0)
            elif kind == "access": err, oid = g.order_offer(pid, to, kind)
            elif kind in ("trade", "supply"):
                give = self._amounts(toks)
                if toks and toks[0].lower() == "for": toks.pop(0)
                want = self._amounts(toks)
                err, oid = g.order_offer(pid, to, kind, give=give, want=want, hours=int(toks[0]) if kind == "supply" and toks and toks[0].isdigit() else 0)
            else: raise CmdError("offer <faction> pact|alliance [hours] | offer <faction> trade <n> <what>|P<id> .. for <n> <what>|P<id> .. | offer <faction> supply <n> <what> .. for <n> <what> .. [hours]")
            if not err: return "ok (offer %d sent)" % oid
        elif verb in ("accept", "reject"):
            err = g.order_answer(pid, int(toks.pop(0).lstrip("#")), verb == "accept")
        elif verb == "break":
            err = g.order_break(pid, self._fac(toks.pop(0)))
        elif verb == "cancel":
            err = g.order_cancel(pid, int(toks.pop(0).lstrip("#")))
        elif verb in ("develop", "build"):
            err = g.order_develop(pid, self._prov(toks.pop(0)), "dev" if verb == "develop" else "infra")
        elif verb in ("road", "rail"):
            a_ = self._prov(toks.pop(0)); b_ = self._prov(toks.pop(0)); err = g.order_link(pid, a_, b_, verb)
            if not err: return "ok (%s)" % g._note
        elif verb == "revoke":
            err = g.order_revoke(pid, self._fac(toks.pop(0)))
        elif verb == "depot":
            pv = self._prov(toks.pop(0)); err = g.order_depot(pid, pv, float(toks.pop(0)) if toks else 1.0)
        elif verb in ("sell", "buy"):
            k = toks.pop(0).lower() if toks else ""; n = toks.pop(0) if toks else "0"
            if not n.lstrip("-").isdigit(): raise CmdError("usage: %s <good> <amount>" % verb)
            err, pay = g.order_trade(pid, verb, k, int(n))
            if err is None: return "ok %s %d %s for %d res (price now %.2f)" % ("sold" if verb == "sell" else "bought", int(n), k, int(pay), g.market_price(k))
        elif verb == "disband":
            ids = self._sel(toks.pop(0)); done = 0; err = None
            for i in sorted(ids):
                e = g.order_disband(pid, i)
                if e is None: done += 1
                else: err = err or e
            if done: return "ok (%d disbanded%s)" % (done, "; stopped: " + err if err else "")
        elif verb == "refit":
            ids = self._sel(toks.pop(0)); done = 0; err = None; skip = 0
            for i in sorted(ids):
                e = g.order_refit(pid, i)
                if e is None: done += 1
                elif "already" in e: skip += 1
                else: err = err or e
            if done or (skip and not err): return "ok (%d refitted%s%s)" % (done, ", %d already current" % skip if skip else "", "; stopped: " + err if err else "")
        elif verb == "recruit":
            code = toks.pop(0); n = 1; prov = None
            for t in toks:
                if t.isdigit(): n = int(t)
                else: prov = self._prov(t)
            err = None; done = 0
            for _ in range(n):
                err = g.order_recruit(pid, code, prov)
                if err: break
                done += 1
            if err and done: err = "%d/%d ordered, then: %s" % (done, n, err)
        elif verb == "group":
            name = toks.pop(0); add = False
            if toks and toks[0] in ("+", "="): add = toks.pop(0) == "+"
            if not name.isalpha() or name in CODES + ("all",): raise CmdError("bad group name '%s': letters only, and not a unit type or 'all'" % name[:20])
            ids = self._sel(",".join(toks))
            for s in self.p.groups.values(): s.difference_update(ids)
            cur = self.p.groups.setdefault(name, set()); old = set(i for i in cur if i in g.units)
            if not add:
                for i in cur:
                    if i in g.units: g.units[i].group = ""
                cur.clear()
            cur.intersection_update(g.units.keys()); cur.update(ids)
            for i in ids: g.units[i].group = name
            fx = self.p.fxp                                     # newcomers have not fought with this formation: its experience is diluted
            if name in fx: fx[name] = fx[name] * len(old & cur) / max(1, len(cur))
            err = None
        elif verb == "trial":
            from .wargame import trial
            hours = int(toks.pop(0)) if toks and toks[0].isdigit() else 48
            if not toks: raise CmdError("usage: trial <hours> <name> [<name>...]")
            return trial(self, toks, hours)
        elif verb == "adopt":
            src = self.source(toks[0])
            if src is None: raise CmdError("no such candidate or library policy")
            r = self.set_policy("main", src[0], src[1])
            return "adopted %s: %s" % (toks[0], r)
        else:
            raise CmdError("unknown command")
        if err: raise CmdError(err)
        return None

    # ============================================================ queries
    def query(self, text):
        g, p, pid = self.g, self.p, self.pid
        toks = text.split()
        if not toks: return "q front|prov|path|unit|map|enemy"
        k = toks.pop(0)
        try:
            if k == "front":
                out = []
                for i in range(g.n):
                    if g.owner[i] != pid: continue
                    en = [b for b in g.provs[i].nbrs if p.known_owner.get(b, -1) not in (-1, pid)]
                    ne = [b for b in g.provs[i].nbrs if p.known_owner.get(b, -1) == -1]
                    if not en and not ne: continue
                    my = sum(u.str for u in g.pos[i] if u.owner == pid)
                    s = "P%d(%s y%d) mine s%d" % (i, g.provs[i].terrain, g.provs[i].y, my)
                    if en:
                        s += " | enemy " + " ".join("P%d%s" % (b, self._est_str(b)) for b in en)
                    if ne: s += " | neutral " + " ".join("P%d(y%d)" % (b, g.provs[b].y) for b in ne)
                    out.append(s)
                return "front:\n" + "\n".join(out) if out else "front: none"
            if k == "prov":
                i = self._prov(toks[0]); pr = g.provs[i]; ko = p.known_owner.get(i)
                if i not in p.explored: return "P%d: unexplored (send a unit to look)" % i
                s = "P%d %s elev%d y%d mp%d fort%d%s%s owner=%s %s" % (i, pr.terrain, pr.elev, pr.y, pr.mp, p.known_fort.get(i, 0),
                                                        " stock%d +%.1f/h" % (g.stock[i], g.stock_flow(pid, i)) if g.owner[i] == pid else "", " city" if pr.city else "",
                                                        "you" if ko == pid else "neutral" if ko is None or ko < 0 else "enemy P%d" % ko,
                                                        "visible" if i in p.visible else "not visible")
                if g.owner[i] == pid: s += " supplied" if i in p.supplied else " CUT OFF"
                us = [u for u in g.pos[i] if u.owner == pid]; c = {}
                for u in us: c[u.type] = c.get(u.type, 0) + 1
                if pr.biome: s += " " + pr.biome
                if pr.sea: s += " sea links to " + ",".join("P%d" % b for b in pr.sea)
                if us: s += " | yours: %s s%d xp%d morale%d" % (_counts(c), sum(u.str for u in us), sum(u.xp for u in us) / len(us), sum(u.mor for u in us) / len(us))
                return s + (" | enemy:" + self._est_str(i) if self._est_str(i) else "")
            if k == "path":
                a, b = self._prov(toks[0]), self._prov(toks[1]); path = self.known_path(a, b)
                if path is None: return "path: no land route"
                return "path P%d>%s  hours: %s" % (a, ">".join("P%d" % i for i in path), " ".join(
                    "%s %d" % (c, sum(g.provs[i].cost / p.stats[c]["spd"] * (p.stats[c]["climb"] if g.provs[i].terrain in D.HIGH else 1)
                                      for i in path)) for c in ("inf", "mot", "art")))
            if k == "unit":
                u = g.units.get(int(toks[0].lstrip("#")))
                if u is None or u.owner != pid: return "unit: not yours"
                return "%s#%d P%d s%d %s%s%s | %s, xp %d (%s), morale %d, suppression %d, readiness %d, %d h in combat%s%s" % (
                    u.type, u.id, u.prov, u.str, "path " + ">".join(map(str, u.path)) if u.path else "hold",
                    " fighting" if u.fighting else "", "" if u.supplied else " nosup", g.state(u), u.xp, D.XP_LEVELS[min(4, int(u.xp // 20))],
                    u.mor, u.sup, u.rdy, u.hours, ", mark %d of %d" % (u.st["mark"], p.stats[u.type]["mark"]), ", formation %s fxp %d" % (u.group, p.fxp.get(u.group, 0)) if u.group else "")
            if k == "near":
                rows = [self._prov_row(i) for i in sorted(self.region([self._prov(toks[0])], int(toks[1]) if len(toks) > 1 else 2)) if i in p.explored and g.provs[i].terrain != "water"]
                return "\n".join(rows) if rows else "near: nothing explored there"
            if k == "map":
                return "map (one char per cell = province id in base 36, ~ water; ids above 35 wrap)\n" + ascii_map(g.map, {i: "?" for i in range(g.n) if i not in p.explored})
            if k == "army":
                import json as _j
                return _j.dumps(self.army_view(int(toks[0]) if toks and toks[0].isdigit() else 0), ensure_ascii=False)
            if k in ("roads", "rails", "links"):
                mine = sorted((a_, b_, l_) for (a_, b_), l_ in self.p.known_link.items() if g.owner[a_] == pid or g.owner[b_] == pid)
                wk = [w for w in self.p.works if w[0] in ("road", "rail")]
                return "\n".join(["ROADS AND RAILWAYS of yours: %d road, %d rail stretches; being built: %s" % (sum(1 for x in mine if x[2] == 1), sum(1 for x in mine if x[2] == 2), ", ".join("%s P%d-P%d %dh" % (w[0], w[1], w[3], w[2]) for w in wk) or "nothing")] +
                                 ["%s P%d-P%d" % ("rail" if l_ == 2 else "road", a_, b_) for a_, b_, l_ in mine[:200]])
            if k in ("economy", "eco"):
                v = self.economy_view()
                return "\n".join(["ECONOMY income %.1f/day, unit upkeep %.1f, city and road upkeep %.1f; roads open with: %s" % (v["income"], v["upkeep"], v["maint"], " ".join(v["access"]) or "nobody"),
                                  "building: " + (" ".join("%s P%d (%d h)" % (w[0], w[1], w[2]) for w in v["works"]) or "nothing"),
                                  "prov dev/room infra agg yield/day  next dev cost | next infra cost"] +
                                 ["P%d %.1f/%.1f %.1f x%.2f %.1f  %s | %s" % (r["prov"], r["dev"], r["room"], r["infra"], r["agg"], r["yield_now"], r["dev_text"], r["infra_text"]) for r in v["provs"][:40]])
            if k in ("depots", "depot"):
                return "\n".join(["DEPOTS prov share weight serves load/capacity output  (new one: %d res, %d h)" % (D.DEPOT_COST, D.DEPOT_HOURS)] +
                                 ["P%d %d%% w%g serves %d load %.1f/%g output x%.2f%s" % (d, round(v["share"] * 100), v["weight"], v["serves"], v["load"], v["capacity"], v["output"], " (opens in %d h)" % v["opens_in"] if v["opens_in"] else "") for d, v in self.depot_view().items()] +
                                 ["enemy depots seen: " + (" ".join("P%d(%s)" % (d, self.g.players[o].faction) for d, o in sorted(self.p.known_depots.items())) or "none")])
            if k == "env":
                la = g.provs[p.capital].lat; t = g.tick; sd = 24 * D.SEASON_DAYS; own_ = g.owned[self.pid]
                return "season %s (day %d of %d), next season in %d h; your faction: %s, %s\nfrozen now in your land: %s\nfreezes in winter: %s\njungle you know: %s" % (
                    D.SEASONS[g.season_at(t, la)], (t % sd) // 24 + 1, D.SEASON_DAYS, sd - t % sd, "winter-hardened" if p.hardy else "not winter-hardened", "tropical" if p.tropic else "not tropical",
                    _ids(sorted(i for i in own_ if i in g.cold)) or "none", _ids(sorted(i for i in own_ if g.freezes(i, 3))) or "none", _ids(sorted(i for i in p.explored if i in g.jungle)) or "none")
            if k in ("powers", "power"):
                rows = ["POWERS as far as you have seen: faction relation land cities deposits/day(steel oil rare coal rubber) on the land you know to be theirs"]
                for n_, v in self.powers_view().items():
                    rows.append("%s %s land %d cities %d deposits %s%s" % (n_, v["relation"], v["land"], v["cities"], " ".join("%s %d" % (k_, v["deposits"][k_]) for k_ in D.STRAT), " (you)" if v.get("me") else ""))
                return "\n".join(rows)
            if k in ("dip", "diplomacy"):
                import json as _j
                return _j.dumps(self.dip_view(), ensure_ascii=False)
            if k == "tech":
                rows = []
                for line, t in self.tech_view().items():
                    if toks and not line.startswith(toks[0]): continue
                    rows.append("%s L%d %s%s" % (line, t["level"], t["status"], " next: " + _cost(t["cost"]) + " %dh" % t["hours"] if t["cost"] else ""))
                return "\n".join(rows + ["results so far: " + ("; ".join(x["text"] for x in p.tech_log) or "none")])
            if k == "budget":
                import json as _j
                return _j.dumps(self.budget_view(), ensure_ascii=False)
            if k == "tree":
                rows = ["year %d, your age: %s. discovery [age] status, your price now, hours; (n) = factions you have met that have it" % (A.year(g.tick), A.ERAS[A.era_of(p)])]
                for t, v in self.tree_view().items():
                    if toks and toks[0] not in (v["status"], v["age"]) and not t.startswith(toks[0]): continue
                    rows.append("%s [%s] %s%s%s (%d)" % (t, v["age"], v["status"], " needs " + ",".join(v["missing"]) if v["missing"] else "", " %s (now %d res) %dh" % (_cost(v["cost"]), v["res_now"], v["hours"]) if v["cost"] and v["status"] != "researching" else "", v["known_to_met"]))
                return "\n".join(rows)
            if k == "sea":
                v = self.sea_view(self._prov(toks[0]) if toks else None)
                return "\n".join(["SEA ZONES you know: id deep? reach(zones from your coast, - = out of reach) closed? : neighbouring zones | shore provinces"] +
                                 ["%d%s reach %s%s%s : %s | %s" % (i, " deep" if z["deep"] else "", z["reach"] if z["reach"] else "-", " CLOSED" if z["closed"] else "", " yours %d" % z["mine"] if z["mine"] else "",
                                                               ",".join(map(str, z["nbrs"])), ",".join(map(str, z["coast"][:12]))) for i, z in list(v.items())[:120]])
            if k == "enemy":
                out = ["P%d%s" % (i, self._est_str(i)) for i in sorted(p.visible) if self._est_str(i)]
                return "enemy seen: " + (" ".join(out) if out else "none")
        except CmdError as ex: return "q %s: %s" % (k, ex)
        except (IndexError, ValueError, KeyError): return "q %s: bad arguments" % k
        return "q: unknown query '%s'" % k

    def _est_str(self, prov):
        e = self.g.estimate(self.pid, prov)
        if not e or not e[3]: return ""
        return "[%s s%d]" % (_counts(e[1]), e[2]) if e[0] == 2 else "[?×%d s~%d]" % (e[3], e[2])

    # ============================================================ policies (standing-order programs)
    def set_policy(self, name, code, every=6):
        """Install python source defining tick(api); it runs inside the engine every `every` hours.
        Empty code removes it. See PolicyApi for what it can see and do."""
        if not code or not code.strip():
            self.policies.pop(name, None); self.sources.pop(name, None); return "policy %s removed" % name
        bi = __builtins__ if isinstance(__builtins__, dict) else vars(__builtins__)
        safe = {k: bi[k] for k in ("abs", "all", "any", "bool", "dict", "enumerate", "filter", "float", "int", "len", "list",
                                   "map", "max", "min", "range", "reversed", "round", "set", "sorted", "str", "sum", "tuple",
                                   "zip", "isinstance", "print", "next", "iter", "Exception", "ValueError", "KeyError",
                                   "IndexError", "TypeError", "ZeroDivisionError", "AttributeError", "frozenset", "divmod", "pow")}
        env = {"__builtins__": safe, "math": math}
        try:
            import ast
            if any(isinstance(x, (ast.Import, ast.ImportFrom)) for x in ast.walk(ast.parse(code))): return "policy error: ImportError: __import__ not found"      # the same on every interpreter
            exec(compile(code, "<policy %s>" % name, "exec"), env)
        except Exception as ex: return "policy error: %s: %s" % (type(ex).__name__, ex)
        if not callable(env.get("tick")): return "policy error: define tick(api)"
        self.sources[name] = (code, max(1, int(every)))
        self.policies[name] = dict(fn=env["tick"], every=max(1, int(every)), mem={}, ms=0.0, calls=0, err=None)
        return "policy %s installed (every %d h)" % (name, every)

    def set_candidate(self, name, code, every=6):
        """Store a strategy for trials without running it. `trial` compares candidates; `adopt` installs one."""
        if not name.replace("_", "").isalnum() or name == "current": return "candidate error: bad name"
        try: compile(code, "<candidate %s>" % name, "exec")
        except SyntaxError as ex: return "candidate error: %s" % ex
        if len(self.candidates) >= 8 and name not in self.candidates: self.candidates.pop(next(iter(self.candidates)))
        self.candidates[name] = (code, max(1, int(every)))
        return "candidate %s stored" % name

    def source(self, name):
        from .wargame import library
        if name == "current": return self.sources.get("main")
        if name in self.candidates: return self.candidates[name]
        code = library(name)
        return (code, 6) if code else None

    def border(self, by=False):
        """Your provinces that touch another faction's land (or, before contact, neutral land) -> weight.
        v16 baseline: a border province weighs 1 (+1 for a city or the capital) plus the enemy strength seen across it / 100, and all of it
        x FRONT_WAR where the land across belongs to a faction you are at war with, x FRONT_PACT where it belongs to a pact partner
        (the commander can change both: 'frontweights <war> <pact>'). With by=True also {province: set of factions across}."""
        g, p, pid = self.g, self.p, self.pid; en = {}; ne = {}; who = {}
        fw = getattr(self, "front_w", None) or (D.FRONT_WAR, D.FRONT_PACT); rel = {}
        for i in range(g.n):
            if g.owner[i] != pid: continue
            w = 0.0; hit = False; neu = False; top = 0.0
            for b in g.provs[i].nbrs:
                ko = p.known_owner.get(b, -1)
                if ko >= 0 and ko != pid:
                    r = rel.get(ko)
                    if r is None: r = rel[ko] = fw[1] if (pid, ko) in g.peace else fw[0] if g.war(pid, ko) else 1.0
                    hit = True; e = g.estimate(pid, b); top = max(top, r)
                    if e and e[3]: w += e[2] / 100.0 * r
                    if by: who.setdefault(i, set()).add(ko)
                elif ko == -1 and g.owner[b] != pid: neu = True
            if hit: en[i] = (1.0 + (1.0 if i == p.capital or g.provs[i].city else 0.0)) * top + w
            if neu: ne[i] = 1.0
        self.neutral_border = sorted(ne)
        return (en or ne, who) if by else (en or ne)

    def fronts_view(self):
        """One row per faction you border: how you stand with it, where, what you have there and what you see across. Seen data only."""
        g, p, pid = self.g, self.p, self.pid; bd, who = self.border(by=True); out = {}
        here = {}
        for u in g.punits[pid].values():
            if u.prov in who: here.setdefault(u.prov, []).append(u)
        for i, fs in who.items():
            mine = here.get(i, ())
            for f in fs:
                r = out.setdefault(g.players[f].faction, dict(relation="pact" if (pid, f) in g.peace else "war" if g.war(pid, f) else "none", provs=[], units=0, str=0, seen_str=0, weight=0.0, assigned=0))
                r["provs"].append(i); r["units"] += len(mine); r["str"] += int(sum(u.str for u in mine)); r["weight"] = round(r["weight"] + bd.get(i, 0.0) / len(fs), 1)
        seen = {}
        for i, fs in who.items():
            for b in g.provs[i].nbrs:
                ko = p.known_owner.get(b, -1)
                if ko >= 0 and ko != pid and (ko, b) not in seen:
                    e = g.estimate(pid, b); seen[(ko, b)] = int(e[2]) if e and e[3] else 0
        for (ko, b), v in seen.items():
            if g.players[ko].faction in out: out[g.players[ko].faction]["seen_str"] += v
        fv = getattr(self, "front_vs", {})
        for i, f in fv.items():
            if i in g.units and g.players[f].faction in out: out[g.players[f].faction]["assigned"] += 1
        tot = sum(r["weight"] for r in out.values()) or 1.0
        for r in out.values(): r["provs"].sort(); r["share"] = round(r["weight"] / tot, 3)
        return out

    def _run_expand(self):
        """Standing order 'expand': each unit walks to a neutral province nobody else is heading for, takes its key
        point, and goes on to the next. Without a target it is the nearest one; with 'expand <sel> P<id>' it is the
        reachable one closest to the province the commander picked. It keeps away from provinces where enemy units
        are seen. When no neutral land is left within reach the unit joins the front order."""
        g = self.g; pid = self.pid; ko = self.p.known_owner; provs = g.provs; ex = self.p.explored; vis = self.p.visible
        self.expand = set(i for i in self.expand if i in g.units)
        if not self.expand: return
        com = {}; kloc = self.p.known_local; X = self.expand_x          # strength already committed to each free province
        for i in self.expand:
            u = g.units[i]; t_ = u.path[-1] if u.path else (u.prov if g.owner[u.prov] < 0 else None)
            if t_ is not None: com[t_] = com.get(t_, 0.0) + u.str
        taken = set(t_ for t_, v_ in com.items() if v_ >= max(1.0, X * kloc.get(t_, 0.0)))
        for i in sorted(self.expand):
            u = g.units[i]
            if u.path or u.fighting or u.rout: continue
            if g.owner[u.prov] < 0 and g.local[u.prov] > 0 and u.str >= 40: continue      # still facing the locals here
            if u.str < 40:
                if g.owner[u.prov] != pid: g._retreat(u)
                continue
            to = self.expand_to.get(i); tp = provs[to] if to is not None else None
            seen = {u.prov}; q = [u.prov]; k = 0; goal = -1; best = None
            while k < len(q) and k < 400:
                a = q[k]; k += 1
                for b in provs[a].nbrs:
                    if b in seen: continue
                    seen.add(b); o = ko.get(b, -1) if g.owner[b] != pid else pid
                    if o == pid: q.append(b)
                    elif o == -1 and b in ex and provs[b].terrain != "water" and b not in taken and not (b in vis and g.enemy_at(b, pid)) and not any(
                            ko.get(c, -1) not in (-1, pid) for c in provs[b].nbrs):
                        if tp is None: goal = b; break
                        d = (provs[b].cx - tp.cx) ** 2 + (provs[b].cy - tp.cy) ** 2
                        if best is None or d < best: best = d; goal = b
                if goal >= 0 and tp is None: break
            if goal >= 0:
                com[goal] = com.get(goal, 0.0) + u.str
                if com[goal] >= max(1.0, X * kloc.get(goal, 0.0)): taken.add(goal)
                g.order_move(pid, [i], goal, known=ex)
            else: self.expand.discard(i); self.expand_to.pop(i, None); self.front.add(i)

    def _run_explore(self):
        """Standing order 'explore': each unit walks to the nearest province its side has never seen (through land
        it knows), looks, and goes on. It turns away from provinces where enemy units are seen. When nothing
        unexplored is in reach the order ends and the unit holds."""
        g = self.g; pid = self.pid; provs = g.provs; ex = self.p.explored; vis = self.p.visible
        self.explore = set(i for i in self.explore if i in g.units)
        if not self.explore: return
        taken = set(g.units[i].path[-1] for i in self.explore if g.units[i].path)
        fail = self.__dict__.setdefault("_ex_fail", {}); foe = {}; nex = len(ex); tick = g.tick
        for i in sorted(self.explore):
            u = g.units[i]
            if u.rout: continue
            if u.path:
                if u.path[-1] in ex or (u.path[0] in vis and g.enemy_at(u.path[0], pid)): g.order_hold(pid, [i])     # already seen from afar, or enemy ahead
                else: continue
            fk = fail.get(u.prov)
            if fk is not None and fk[0] == nex and tick - fk[1] < 12: self.explore.discard(i); continue      # just searched from here: nothing in reach
            seen = {u.prov}; q = [u.prov]; k = 0; goal = -1
            while k < len(q) and k < 1500 and goal < 0:
                a = q[k]; k += 1
                for b in provs[a].nbrs:
                    if b in seen: continue
                    seen.add(b)
                    if b not in ex:
                        if b not in taken and b not in self.no_go: goal = b; break
                    elif provs[b].terrain != "water":
                        e = foe.get(b)
                        if e is None: e = foe[b] = b in vis and g.enemy_at(b, pid)
                        if not e: q.append(b)
            if goal < 0: fail[u.prov] = (nex, tick); self.explore.discard(i); continue
            if g.order_move(pid, [i], goal, known=ex): self.no_go.add(goal)        # water or no way in
            else: taken.add(goal)

    def _run_garrison(self):
        """One garrison-order unit to each of your own land provinces that no troops of yours hold, the most restless first. A unit whose province is calm and fully yours moves on to one that is not."""
        g = self.g; pid = self.pid; sea0 = g.sea0; own = g.owner; P = g.provs; pos = g.pos
        self.garrison = set(i for i in self.garrison if i in g.units)
        if not self.garrison: return
        unrest = getattr(g, "unrest", None); integ = getattr(g, "integ", None)
        risk = (lambda i: unrest[i] + (1.0 - integ[i])) if unrest else (lambda i: 0.0)
        gar = self.garrison; taken = set(); spare = []; have = {}
        want = (lambda i: SOC.need(g, i, self.p)) if unrest else (lambda i: 1)      # v19: as many as it takes to hold the province down (the age of nations)
        for i in sorted(gar):
            u = g.units[i]
            if u.fighting or u.rout or u.prov >= sea0: continue
            d = u.path[-1] if u.path else u.prov
            if own[d] == pid and risk(d) > 0 and have.get(d, 0) < want(d): have[d] = have.get(d, 0) + 1; taken.add(d)
            else: spare.append(u)
        if not spare: return
        cap = self.p.capital
        need = []
        for i in g.owned[pid]:
            if i >= sea0 or i == cap or risk(i) <= 0: continue
            lack = want(i) - have.get(i, 0) - sum(1 for u in pos[i] if u.owner == pid and u.type != "rec" and u.id not in gar)
            if lack > 0: need.extend([(-risk(i), i)] * lack)
        need = sorted(need)[:len(spare)]
        for r, b in need:
            if not spare: break
            bx, by = P[b].cx, P[b].cy
            u = min(spare, key=lambda x: ((P[x.prov].cx - bx) ** 2 + (P[x.prov].cy - by) ** 2, x.id)); spare.remove(u)
            if u.prov != b: g.order_move(pid, [u.id], b, own_only=True)

    def _run_front(self):
        """Spread the front-order units along the border by weight (see border). Units in battle stay. Worn units rest behind the line.
        Units given to one faction's border ('front <sel> vs <faction>') are spread along that border only, while it exists."""
        g = self.g
        self.front = set(i for i in self.front if i in g.units)
        if not self.front: return
        bd, who = self.border(by=True)
        if not bd: return
        fv = getattr(self, "front_vs", None)
        if fv is None: fv = self.front_vs = {}
        for i in [i for i in fv if i not in self.front]: del fv[i]
        groups = {}
        for i in sorted(self.front):                          # rotation: worn units rest behind the line, then return
            u = g.units[i]
            if u.str < 40 and not u.fighting: self.resting.add(i)
            elif u.str >= 85: self.resting.discard(i)
            if u.plan_t >= 0: continue
            if i in self.resting:
                if u.contact or u.prov in bd:
                    rear = [b for b in g.provs[u.prov].nbrs if g.owner[b] == self.pid and b not in bd and b in self.p.supplied]
                    if rear and not u.path: g.order_move(self.pid, [u.id], rear[0], own_only=True)
                continue
            groups.setdefault(fv.get(i), []).append(u)
        self._inner = None
        for f in sorted(groups, key=lambda f: (f is None, f)):
            sub = bd
            if f is not None:
                sub = {b: w for b, w in bd.items() if f in who.get(b, ())}
                if not sub:                                    # that border is gone: back to the whole front
                    for u in groups[f]: fv.pop(u.id, None)
                    sub = bd
            self._spread(groups[f], sub, bd)

    def _spread(self, us, bd, allbd):
        g = self.g; P = g.provs
        if not us or not bd: return
        tot = sum(bd.values()); n = len(us)
        want = {b: max(1 if n >= len(bd) else 0, int(n * w / tot)) for b, w in bd.items()}
        cap = self.front_cap
        if cap: want = {b: min(w, cap) for b, w in want.items()}
        have = {b: [] for b in bd}; spare = []
        for u in us:
            d = u.path[-1] if u.path else u.prov
            if d in have and (len(have[d]) < (min(want[d] * 1.5 + 2, cap) if cap else want[d] * 1.5 + 2) or u.fighting):     # a unit in the line stays there: only a clear surplus is moved on
                have[d].append(u)
                if not u.path and not u.dig and g.fort_level(d) < D.FORT_MAX and g.owner[d] == self.pid: u.dig = True
            elif not u.fighting: spare.append(u)
        need = sorted(((want[b] - len(have[b])) / max(1.0, want[b]), b) for b in bd if len(have[b]) < 0.75 * want[b] or not have[b])
        need.reverse()
        for frac, b in need:
            bx, by = P[b].cx, P[b].cy
            k = want[b] - len(have[b])
            if k <= 0 or not spare: continue
            took = heapq.nsmallest(k, spare, key=lambda x: ((P[x.prov].cx - bx) ** 2 + (P[x.prov].cy - by) ** 2, x.id))     # the k nearest, nearest first (one pass, not one search per unit)
            ids = set(u.id for u in took); spare = [u for u in spare if u.id not in ids]
            for u in took:
                if u.prov != b: g.order_move(self.pid, [u.id], b, own_only=True)
                else: g.order_hold(self.pid, [u.id])
        if not spare: return
        if not cap:                           # no limit: leftovers stop wandering once they are on any border province of this front
            for u in spare:
                d = u.path[-1] if u.path else u.prov
                if d not in bd:
                    ux, uy = P[u.prov].cx, P[u.prov].cy
                    b = min(bd, key=lambda b: ((P[b].cx - ux) ** 2 + (P[b].cy - uy) ** 2, b)); g.order_move(self.pid, [u.id], b, own_only=True)
            return
        # with a limit the surplus is the reserve: it waits in own supplied land one step behind the line, shared out along the front by weight,
        # and follows the line when the border moves (before v16 it stayed where the border had once been)
        sup = self.p.supplied; rear = {}
        for b in bd:
            r = sorted(x for x in P[b].nbrs if x < g.sea0 and g.owner[x] == self.pid and x not in allbd and x in sup)
            if r: rear[b] = r
        if not rear:                          # the border is two provinces deep everywhere: the nearest own supplied land that is not border
            if self._inner is None: self._inner = [b for b in g.owned[self.pid] if b < g.sea0 and b not in allbd and b in sup]
            inner = self._inner
            for u in spare:
                d = u.path[-1] if u.path else u.prov
                if d in allbd and inner:
                    ux, uy = P[d].cx, P[d].cy; g.order_move(self.pid, [u.id], min(inner, key=lambda b: ((P[b].cx - ux) ** 2 + (P[b].cy - uy) ** 2, b)), own_only=True)
            return
        spots = {}                            # rear province -> the weight of the line it stands behind
        for b, r in rear.items():
            for x in r: spots[x] = spots.get(x, 0.0) + bd[b] / len(r)
        tw = sum(spots.values()); m = len(spare); quota = {x: m * w / tw for x, w in spots.items()}; there = {x: 0 for x in spots}; loose = []
        for u in spare:
            d = u.path[-1] if u.path else u.prov
            if d in spots and there[d] < quota[d] * 1.5 + 2: there[d] += 1
            else: loose.append(u)
        if not loose: return
        short = sorted(spots, key=lambda x: (-(quota[x] - there[x]), x))
        for x in short:
            k = int(round(quota[x] - there[x]))
            if k <= 0 or not loose: continue
            px, py = P[x].cx, P[x].cy; loose.sort(key=lambda u: ((P[u.prov].cx - px) ** 2 + (P[u.prov].cy - py) ** 2, u.id))
            take, loose = loose[:k], loose[k:]
            g.order_move(self.pid, [u.id for u in take], x, own_only=True)
        for u in loose:                       # rounding leftovers: the nearest waiting place
            d = u.path[-1] if u.path else u.prov
            if d not in spots:
                ux, uy = P[u.prov].cx, P[u.prov].cy; g.order_move(self.pid, [u.id], min(spots, key=lambda b: ((P[b].cx - ux) ** 2 + (P[b].cy - uy) ** 2, b)), own_only=True)

    def pre_tick(self):
        g = self.g
        if g.over or not self.p.alive: return
        if D.NEWS: self._arrive()
        if g.tick % 6 == 3: self._run_front(); self._run_expand()
        if g.tick % 24 == 9 and self.garrison: self._run_garrison()
        if g.tick % 2 == 1: self._run_explore()
        for name, sc in list(self.policies.items()):
            if g.tick % sc["every"]: continue
            api = PolicyApi(self, sc["mem"]); t0 = time.perf_counter(); guard = _guard(self.policy_hang_s)
            try: sc["fn"](api)
            except _Hung:                                              # tick(api) never came back (an endless loop): the file is taken out, the war goes on
                _guard(0, guard); sc["err"] = "tick(api) did not return within %d seconds (an endless loop?)" % self.policy_hang_s
                del self.policies[name]; g.event(self.pid, "warn", "policy %s removed: %s" % (name, sc["err"])); self.hung = sc["err"]; continue
            except Exception as ex:
                _guard(0, guard)
                sc["err"] = "%s: %s" % (type(ex).__name__, ex)
                g.event(self.pid, "warn", "policy %s crashed: %s" % (name, sc["err"]), key=("pol", name), gap=240)
            _guard(0, guard); sc["ms"] += (time.perf_counter() - t0) * 1000; sc["calls"] += 1
            if sc["calls"] > 20 and sc["ms"] / sc["calls"] > self.policy_budget_ms + 0.2 * self.p.n_units:    # budget grows with the army
                del self.policies[name]
                g.event(self.pid, "warn", "policy %s removed: over time budget" % name)


class PolicyApi:
    """Snapshot handed to a policy's tick(api). Plain data only; orders go through api.cmd().

    (tick(api) is called only when the hour is a multiple of 6, so api.t is always 0, 6, 12, ...; a test like api.t % 24 == 3 never fires)
    api.t                 tick (hours)              api.res      bank       api.mp  manpower pool
    api.costs             {type: (res cost, manpower cost)}       api.unit_costs  {type: dict(res, mp, steel, oil, rare, hours)}
    api.stock             dict(res, steel, oil, rare, coal, rubber): your stockpiles      api.income_by  dict(res (net of upkeep), steel, oil (net of fuel), rare, coal, rubber, mp) per day
    api.stats             {type: dict(atk, dfn, spd, range, hard, ap, ...)}  your CURRENT unit values, upgrades included
    api.tech              {line: dict(level (levels done), status 'open'|'researching'|'dead end'|'complete', cost (dict for the next level, or None), hours)}
    api.tech_log          [dict(t, line, level, ok, gain, text)]  every result so far; whether a line goes further is unknown until tried
    api.research          [[line, level, hours left]]  projects under way (at most 2)
    api.discovery         name of the discovery your scholars work on now, or None (one discovery at a time; the other slot is for unit lines)
    api.army(level=0)     dict: condition of your own army and supply, at the detail you choose (same as `q army`): 0 totals {n, rdy, mor, str, ready, spent,
                          dry, moving, contact, fighting, unsupplied}; 1 adds by_type, by_order, front {units_per_province, stock_mean, stock_empty, inflow_per_h,
                          burn_per_h, short, holds, over}; 2 adds provinces [{prov, n, rdy, mor, dry, moving, stock, inflow, burn, holds, hops, fort, border}]
    api.call_home(why)    call your author (the one who wrote these orders) back in, now. Returns True if the call is placed, False if none are left (api.calls_left) or one is already waiting.
                          The war stops; the author is shown `why` (up to 400 characters), the state of the faction, the review of the war so far and this file, and may replace the file.
                          api.mem is kept. api.calls_left = calls you still have in this war; api.calls = [(hour, why), ...] the calls made so far.
    api.count(name, n=1)  add to a tally of your own (up to 60 names). It changes nothing in the war; your tallies are shown to you in the review afterwards,
                          e.g. to see how often a condition in your orders was met or not
    api.me                your faction's name
    api.met               [names of factions you have come across]   the only ones you can deal with
    api.pacts             {faction: dict(since, ends (hour or None), broken_by, kind 'pact'|'alliance'|'truce')}
    api.deals             [dict(id, with, you_give {what: n}, they_give {what: n}, since, until)]   standing daily deliveries; stop one with `cancel <id>`
    api.powers            {faction (you and everyone you met): dict(relation, land, cities, deposits {kind: per day}, deliveries)}   only from land you have explored
    api.season            dict(name, day, days, next_in_hours, hardy, tropic)     api.no_fuel  True while your oil stock is empty; api.fuel_per_day
                          api.provs[id] also has lat, cold (frozen now), freezes (in winter), jungle, coal, rubber
    api.offers_in         [dict(id, frm, kind 'pact'|'alliance'|'trade'|'supply', hours, they_give {what: n}, you_give {what: n}, lapses)]   answer with accept/reject <id>
                          they_give / you_give are always seen from YOUR side, in offers_in, offers_out and deals alike: you_give is what leaves your bank.
                          `offer <f> trade <A> for <B>` means YOU give A and get B.
    api.offers_out        [the same with `to`]         api.inbox  [dict(t, frm, text)] the last 20 letters you received
    api.owner_name        {province you know to be someone's: faction name}   whose land is where, as far as you have seen
    api.marks             {type: current model number}; a unit with u.old True is an older model (u.mark) and fights with its old values
    api.links             [[a, b, level]] every road (level 1) and railway (2) between two provinces that you have seen (your own always current); api.link_rules = the numbers; api.link_cost(a, b, 'road'|'rail') = dict(res[, steel], hours) for that one stretch
                          works of roads and railways are 4-item lists [kind 'road'|'rail', province, hours left, other province]; economy also has roads, rails (stretches you hold)
    api.people            dict(people (heads), levy dict(share of your people under arms, cap (None before the age of nations), output (income factor)), growth_per_year, policies {area: choice}, phase {area: 0-1 for choices still taking effect}, can_choose {area: [choices open to you now]},
                          health_cost, provinces, load, admin, over (overreach), integrated (count), restless [(unrest, province)] at 0.5 or more, worst first)   see PEOPLE AND POLICIES, RULING A REALM
                          api.provs[id] also has people (thousands; None if you do not see the province), and for your own land integ and unrest (0-1) and garrison_need (units it takes to hold it down, see THE AGE OF NATIONS).
    api.economy           dict(income, upkeep, maint, works [[kind 'dev'|'infra', province, hours left]], access [factions sharing roads with you],
                          provs [dict(prov, dev, room, infra, agg, yield_now, base, city, dev_cost, infra_cost, can_dev, can_infra)] richest first)   see ECONOMY
                          provs is a LIST of dicts and holds only your provinces with dev > 0 or infra > 0 (others: api.provs[id]). prov = province id; room = the
                          development level up to which levels count in full (a number of levels, not a share); dev_cost / infra_cost = price of the NEXT level as a
                          dict, e.g. {"res": 150, "coal": 24} / {"res": 60, "steel": 12}, or None at the top level; can_dev / can_infra = True if you can pay it now.
                          works is a list of 3-item lists, e.g. [["dev", 1458, 40], ["infra", 1460, 12]]. Example: for r in api.economy["provs"]:
                          if r["can_dev"] and r["dev"] + 1 <= r["room"]: api.cmd("develop P%d" % r["prov"])
    api.depots            {province: dict(share, weight, opens_in, serves, load, capacity, output, city, res_held (res that falls to whoever takes this depot now), foreign_dist (steps to the nearest land you know to be another faction's: 1 next door, 2, 3, None = further))}  your depots (see DEPOTS); api.depot_cost; api.enemy_depots {province: faction} seen so far
    api.market            {good: dict(stock, price, sell_price, buy_price)} the open market now: `sell <good> <n>` and `buy <good> <n>` (only once you have met a faction)
    api.cities            [province id, ...] the cities you own: `recruit <type> P<id>` works only in these (api.provs[id]['supplied'] says whether it is supplied)
    api.refit_cost        {type: dict(res, steel, oil, rare)}  price of `refit` per unit of that type; api.old_units = number of your units not on the current model
    api.income            net income per day        api.capital  your capital province id
    api.provs             {id: dict(terrain, elev (0-3), y, mp, fort (last seen), stock, flow (supplies/h), holds (units in contact that flow feeds for good), city, nbrs, owner 'me'|'enemy'|'neutral' (last known),
                          who (owner's player id or -1), visible, supplied, steel, oil, rare (deposit yield per day, 0 if none), harsh (desert/tundra), sea (neighbours across water), river (neighbours on the far bank of a great river), x, y0 (key point, map cells))}   ONLY provinces you have explored (seen at least once); use .get() for anything else
    api.me, api.players   your player id, number of factions (all others are enemies)
    api.units             [dict(id, type, prov, str, rdy, plan (target or -1), bonus, dry, path, fighting, supplied, group, front (under the front
                          or the expand standing order), expand, explore, garrison (under the garrison standing order), xp (experience 0-100), mor (morale 0-100), sup (suppression 0-100), mark (model number), old (True: outdated model, see api.marks), can_refit (True: `refit` would be accepted here and now if you can pay; the 'supplied' key is about the unit's own stock and is NOT this test),
                          state ('ready' 'moving' 'assault' 'defending' 'pinned' 'routing' 'shaken' 'preparing' 'digging' 'refitting'))]
    api.formations        {group name: formation experience 0-100}
    api.border            {your province touching enemy land: weight}  (before any contact: provinces touching neutral land)
    api.fronts            {faction you border: dict(relation 'war'|'pact'|'none', provs [your provinces touching it], units, str (yours standing there), seen_str (theirs you see across),
                          weight, share (of the whole front's weight: about the share of your front-order units the plain 'front' order sends there), assigned (units you gave to it with 'front <sel> vs'))}
    api.neutral_border    [your provinces touching neutral land]   free land to take lies next to these
    api.unexplored        [explored provinces with a neighbour you have never seen]   the edge of your map knowledge
    api.enemy             {prov: dict(n, str, exact, types, who)}   enemy units you can currently see
    api.enemy_capital     nearest known enemy capital (province id or None)      api.enemy_capitals  {player id: province}
    api.year, api.age     the calendar year (0-2000) and the age of your latest discovery      api.can_raise  [unit kinds you can raise now]; api.stats / api.costs / api.unit_costs hold only those
    api.practice          [discovery, ..] practices of feeding and healing that came from abroad: they count for your people though the discovery is not yours
    api.tree              {discovery: dict(status 'known'|'researching'|'open'|'locked', age, needs [..], missing [..], gate (how many more discoveries of the age before it you still need; 0 = none), opens [kinds], new_models [kinds], effect, cost (dict, your price now), res_now (res it takes in all if started now, buying what you lack), hours (still needed), seeped (0..1 share already come in from abroad), known_to_met)}
                          api.known = [discoveries you have]; start one with api.cmd("research <discovery>"). api.fort_cap = highest fort level you can build.
    api.budget            dict(res (below zero = debt), income, upkeep_units, upkeep_works, net (per day, before supply_cost), supply_cost (res your units' supplies cost in the last day), debt_limit, supply_step, days_left (None unless net < 0), upkeep_share (upkeep / income), earned, spent {units, research, works, refit, depots, missiles},
                          upkeep_by_kind {kind: res per day}, units, in_training, res_in_training, upkeep_in_training (res per day the units now in training will cost once they stand),
                          net_after_training (net per day once they do), upkeep_per_unit {type: res per day for one more unit of that type}, research, stock, income_by, fuel_per_day,
                          open_discoveries {discovery: dict(cost, res_now, bought (res of it that buys lacking resources), can_pay_now, lacking [resources], days_of_net_income)})      see CAPITAL
    api.sea               {sea zone id: dict(nbrs [zones], coast [land provinces on its shore], deep, x, y0, visible, reach (zones from your coast, None = beyond your shipping), closed (an enemy fleet shuts it to you), mine (your units there))}
                          only zones you have seen. api.provs[id]['coast'] = the zones a land province touches. api.transport_speed (0 = your troops cannot go by sea), api.overseas = {id: zones away} coastal provinces not yours that your shipping reaches (see PREPARED ATTACK), api.sea_reach, api.ocean
    api.wars              [factions you are at war with now]      api.missiles, api.satellites (True/False), api.strike_cost
                          api.units rows also have dom (0 land, 1 sea, 2 air), base (aircraft: its base province), at_sea (True for ships and for troops on transports; their prov is then a sea zone id, which is in api.sea, not in api.provs)
    api.mem               dict kept between calls
    api.model             learned parameters loaded from a JSON file for this side ({} if none); see tools/fit_battle_model.py
    api.cmd(line)         run a command line, returns the result text ("ok N" or lines "E<n> <verb>: <reason>")
    api.last_refusal      None, or dict(verb, code, text) for the last command of yours that was refused: code is the reason with numbers removed and
                          words joined by _ (the same refusal always gives the same code), text is the full reason.
    api.refusals          {"<verb>: <reason with numbers as N>": times refused so far in this war}
    api.losses            dict(by_cause {assault, rising, cut_off, handed_over: provinces}, by_taker {faction: provinces}, recent [dict(tick, prov, cause, to)] last 40)
                          your own record of land lost: a rising is the province's people throwing off your rule (see UNREST), cut_off is land cut from all your depots.
    api.city_dist         {city of yours: steps to the nearest land you know to be another faction's (1, 2, 3, None = further)}, the same measure as api.depots foreign_dist;
                          api.depots[d]['exposed'] is True when that distance is 1.
    api.news              dict(step_hours (hours a report or an order takes per step from your capital in your age; 0 = at once), orders_on_road, orders_sent_by_rider)   see THE NEWS TRAVELS AT THE PACE OF A RIDER
                          while step_hours > 0: api.provs[id] has news_delay (hours between that province and your capital, 0 = at once) and news_age (how many hours old its row is: fort, stock, flow, holds,
                          owner, who, visible, supplied, dev, infra, people, integ, unrest, garrison_need and the like are as they were then); api.units rows have news_age (prov, str, rdy, mor, state, path,
                          fighting and the like are as they were then); api.enemy rows have news_age. api.cmd() on far units or a far province returns "ok" when the rider leaves; the order is carried out when he arrives.
    api.q(text)           run a query            api.path(a, b)  list of provinces or None
    """

    NEWS_PROV = ("fort", "stock", "flow", "holds", "owner", "who", "visible", "supplied", "dev", "infra", "agg", "yield_now", "dev_hands", "room", "locals", "people", "integ", "garrison_need", "unrest")
    NEWS_UNIT = ("prov", "str", "path", "fighting", "supplied", "rdy", "plan", "at_sea", "xp", "mor", "sup", "state", "can_refit", "bonus", "dry")

    def __init__(self, sess, mem):
        g = sess.g; p = sess.p; pid = sess.pid; self._s = sess; self.mem = mem
        self.t = g.tick; self.res = p.res; self.income = p.income - p.upkeep; self.capital = p.capital
        self.model = sess.model
        self.mp = p.mp; self.mp_income = p.mp_income; self.costs = {c: (s["cost"], s["mp"]) for c, s in p.stats.items()}
        self.unit_costs = {c: dict(res=s["cost"], mp=s["mp"], steel=s["steel"], oil=s["oil"], rare=s["rare"], hours=s["time"]) for c, s in p.stats.items()}
        self.stock = dict(res=p.res, **p.bank)
        self.income_by = dict(res=p.income - p.upkeep, mp=p.mp_income, **p.inc); self.income_by["oil"] -= p.fuel
        self.stats = {c: dict(s) for c, s in p.stats.items()}
        self.deals = sess.dip_view()["deals"]; self.powers = sess.powers_view(); self.no_fuel = p.nofuel; self.fuel_per_day = p.fuel
        _sd = 24 * D.SEASON_DAYS; self.season = dict(name=D.SEASONS[g.season_at(g.tick, g.provs[p.capital].lat)], day=(g.tick % _sd) // 24 + 1, days=D.SEASON_DAYS, next_in_hours=_sd - g.tick % _sd, hardy=p.hardy, tropic=p.tropic)
        dv = sess.dip_view(); self.me = p.faction; self.met = dv["met"]; self.pacts = dv["pacts"]; self.offers_in = dv["offers_in"]; self.offers_out = dv["offers_out"]; self.inbox = dv["inbox"]
        self.owner_name = {i: g.players[o].faction for i, o in p.known_owner.items() if o >= 0 and o != p.id}
        self.marks = {c: s["mark"] for c, s in p.stats.items()}; self.refit_cost = {c: g.refit_cost(p.id, c) for c in p.stats}
        self.cities = sorted(i for i in g.owned[p.id] if i < g.sea0 and g.provs[i].city)
        self.city_dist = {i: sess.foreign_dist(i) for i in self.cities}
        ll = getattr(p, "lost_land", {}); by_c = {}; by_t = {}
        for (c, t), n in ll.items():
            by_c[c] = by_c.get(c, 0) + n
            if t: by_t[t] = by_t.get(t, 0) + n
        self.losses = dict(by_cause=by_c, by_taker=by_t, recent=[dict(tick=t, prov=q, cause=c, to=to or None) for t, q, c, to in getattr(p, "lost_recent", [])])
        self.old_units = sum(1 for u in g.punits[p.id].values() if u.st is not p.stats[u.type])
        self.economy = sess.economy_view(); kd = p.known_dev; self.people = SOC.view(g, pid)
        self.links = [[a_, b_, l_] for (a_, b_), l_ in sorted(p.known_link.items())]; self.link_rules = dict(road=dict(res=D.ROAD_COST, hours=D.ROAD_HOURS, speed=D.ROAD_MOVE, supply_step=D.ROAD_HOP, keep=D.ROAD_KEEP, needs=D.LINK_NEED["road"]), rail=dict(res=D.RAIL_COST, steel=D.RAIL_NEED[1], hours=D.RAIL_HOURS, speed=D.RAIL_MOVE, supply_step=D.RAIL_HOP, keep=D.RAIL_KEEP, needs=D.LINK_NEED["rail"]), river_factor=D.LINK_RIVER)
        self.depots = sess.depot_view(); self.depot_cost = D.DEPOT_COST; self.enemy_depots = {d: g.players[o].faction for d, o in p.known_depots.items()}
        self.tree = sess.tree_view(); self.known = sorted(p.known); self.practice = sorted(getattr(p, "practice", ())); self.year = A.year(g.tick); self.age = A.ERAS[A.era_of(p)]; self.can_raise = sorted(p.stats)
        self.budget = sess.budget_view(); self.sea = sess.sea_view(); self.wars = sorted(e.faction for e in g.players if e.id != pid and e.alive and g.war(pid, e.id))
        self.calls_left = sess.calls_left; self.calls = list(sess.call_log)
        self.overseas = {}
        if p.sail > 0:
            rz = g.searange[pid]; blk = g.blockade[pid]; ex = p.explored; ow = g.owner
            for z, d in rz.items():
                if z in blk: continue
                for i in g.provs[z].coast:
                    if ow[i] != pid and i in ex and d < self.overseas.get(i, 99): self.overseas[i] = d
        self.fort_cap = p.fort_cap; self.transport_speed = p.sail; self.sea_reach = p.sea_reach; self.ocean = p.ocean; self.missiles = p.missile; self.satellites = p.sat; self.strike_cost = dict(D.STRIKE)
        self.market = {k: dict(stock=int(g.mkt.get(k, 0)), price=round(g.market_price(k), 2), sell_price=round(g.market_price(k) * (1 - D.MARKET_CUT), 2), buy_price=round(g.market_price(k) * (1 + D.MARKET_CUT), 2)) for k in D.STRAT}
        self.tech = sess.tech_view(); self.tech_log = [dict(x) for x in p.tech_log]; self.research = [list(r) for r in p.research]; self.discovery = next((r[0] for r in p.research if r[0] in A.TREE), None)
        self.enemy_capitals = dict(p.known_caps); self.enemy_capital = sess._near_cap()
        ko = p.known_owner; rel = p.explored; _cd = g.cap_dist(pid) if D.SINEWS else None
        self.players = len(g.players); self.me = pid
        self.provs = {pr.id: dict(terrain=pr.terrain, elev=pr.elev, y=pr.y, mp=pr.mp, fert=getattr(pr, "fert", 1.0), fert_top=getattr(pr, "ftop", 1.0), city=pr.city, nbrs=pr.nbrs,
                                  fort=p.known_fort.get(pr.id, 0), stock=g.stock[pr.id] if g.owner[pr.id] == pid else 0,
                                  flow=g.stock_flow(pid, pr.id), holds=g.holds(pid, pr.id),
                                  owner="me" if ko.get(pr.id, -1) == pid else "neutral" if ko.get(pr.id, -1) < 0 else "enemy",
                                  who=ko.get(pr.id, -1), visible=pr.id in p.visible, harsh=bool(pr.biome), sea=pr.sea, river=sorted(pr.river), coast=list(pr.coast), x=pr.cx, y0=pr.cy, steel=pr.steel, oil=pr.oil, rare=pr.rare, coal=pr.coal, rubber=pr.rubber, lat=pr.lat, cap_dist=(round(_cd[pr.id], 1) if _cd is not None else None), works=(round(min(1.0, D.WORKS_MIN + (1.0 - D.WORKS_MIN) * g.infra[pr.id] / D.WORKS_FULL), 2) if D.WORKS and g.owner[pr.id] == pid else None), cold=pr.id in g.cold, freezes=g.freezes(pr.id, 3), jungle=pr.id in g.jungle,
                                  dev=g.dev[pr.id] if g.owner[pr.id] == pid else kd.get(pr.id, (0.0, 0.0))[0], infra=g.infra[pr.id] if g.owner[pr.id] == pid else kd.get(pr.id, (0.0, 0.0))[1],
                                  agg=g.agg[pr.id] if g.owner[pr.id] == pid else None, yield_now=g.prod[pr.id] if g.owner[pr.id] == pid else None, dev_hands=round(g.hands(pr.id), 2) if g.owner[pr.id] == pid else None, room=g.room(pr.id) if g.owner[pr.id] == pid else None,
                                  locals=p.known_local.get(pr.id, 0),
                                  people=round(g.pop[pr.id], 1) if (pr.id in p.visible or g.owner[pr.id] == pid) else None, land_room=round(g.pop0[pr.id], 1) if pr.id < g.sea0 else 0, integ=round(g.integ[pr.id], 3), garrison_need=(SOC.need(g, pr.id, p) if g.owner[pr.id] == pid and pr.id < g.sea0 else None) if g.owner[pr.id] == pid else None, unrest=round(g.unrest[pr.id], 3) if g.owner[pr.id] == pid else None,
                                  links={b_: p.known_link.get((pr.id, b_) if pr.id < b_ else (b_, pr.id), 0) for b_ in g.lk[pr.id]} if g.lk[pr.id] else {},
                                  supplied=pr.id in p.supplied) for pr in (g.provs[i] for i in sorted(rel)) if pr.terrain != "water"}
        self.units = [dict(id=u.id, type=u.type, prov=u.prov, str=u.str, path=list(u.path), fighting=bool(u.fighting),
                           supplied=u.supplied, group=u.group, front=u.id in sess.front or u.id in sess.expand, garrison=u.id in sess.garrison, expand=u.id in sess.expand, explore=u.id in sess.explore, rdy=u.rdy, plan=u.plan_t, dom=u.st["dom"], base=u.base, at_sea=u.prov >= g.sea0, xp=u.xp, mor=u.mor, sup=u.sup, state=g.state(u), mark=u.st["mark"], old=u.st is not p.stats[u.type], can_refit=g.refit_block(p.id, u) is None,
                           bonus=u.plan_b, dry=u.dry)
                      for u in g.punits[pid].values()]
        st = sess.news_step(); self.news = dict(step_hours=st, orders_on_road=len(getattr(sess, "road", ())), orders_sent_by_rider=getattr(sess, "road_sent", 0))
        if st > 0:
            cd = g.cap_dist(pid); late = sess._late; dl = sess.news_delay; PV = PolicyApi.NEWS_PROV; UV = PolicyApi.NEWS_UNIT
            for i, row in self.provs.items():
                d = dl(i, cd, st)
                if d <= 0 and ("p", i) not in sess.news: row["news_delay"] = 0; row["news_age"] = 0; continue
                old_, age = late("p", i, d, None if d <= 0 else {k: row[k] for k in PV})
                if old_ is not None and age: row.update(old_)
                row["news_delay"] = d; row["news_age"] = age
            alive = set()
            for row in self.units:
                i = row["id"]; d = dl(row["prov"], cd, st); alive.add(i)
                if d <= 0 and ("u", i) not in sess.news: row["news_age"] = 0; continue
                old_, age = late("u", i, d, None if d <= 0 else {k: row[k] for k in UV})
                if old_ is not None and age: row.update(old_)
                row["news_age"] = age
            if g.tick % 240 == 0:
                for k in [k for k in sess.news if k[0] == "u" and k[1] not in alive]: del sess.news[k]
        else:
            if getattr(sess, "news", None): sess.news.clear()
        self.formations = dict(p.fxp)
        self.border = sess.border(); self.neutral_border = list(sess.neutral_border); self.fronts = sess.fronts_view()
        self.unexplored = [i for i in sorted(rel) if g.provs[i].terrain != "water" and any(b not in rel for b in g.provs[i].nbrs)]
        self.enemy = {}
        for i in p.visible:
            row = None
            if g.pos[i]:
                e = g.estimate(pid, i)
                if e and e[3]: row = dict(n=e[3], str=e[2], exact=e[0] == 2, types=e[1], who=next(u.owner for u in g.pos[i] if u.owner != pid))
            if st > 0:
                d = dl(i, cd, st)
                if d > 0 or ("e", i) in sess.news:
                    if row is None and ("e", i) not in sess.news: continue
                    row, age = late("e", i, d, row)
                    if row is not None: row = dict(row, news_age=age)
            if row is not None: self.enemy[i] = row

    def army(self, level=0): return self._s.army_view(level)
    def count(self, name, n=1):
        c = self._s.counters; name = str(name)[:40]
        if name in c or len(c) < 60: c[name] = c.get(name, 0) + n
    def call_home(self, why=""):
        """Ask your author to step in now. True if the call is placed (it is answered before the next hour is played)."""
        s = self._s
        if s.calls_left <= 0 or s.call_req is not None: return False
        s.call_req = str(why)[:400]; return True
    def cmd(self, line): return self._s.act(line)
    @property
    def last_refusal(self): return self._s.last_refusal
    @property
    def refusals(self): return dict(self._s.rejects)
    def q(self, text): return self._s.query(text)
    def path(self, a, b): return self._s.known_path(a, b)

    def link_cost(self, a, b, kind="road"):
        """Price of one stretch of road or railway between two neighbouring provinces."""
        res, k, n, h = self._s.g.link_cost(int(a), int(b), kind); out = dict(res=res, hours=h)
        if k: out[k] = n
        return out
