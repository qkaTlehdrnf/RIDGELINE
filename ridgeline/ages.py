"""v11: two thousand years in one war. Seven ages, a tree of discoveries, and what each one opens.

Every faction starts in the ancient world with spearmen, levies and runners. Everything else (horsemen, siege engines,
guns, rifles, engines, tanks, ships, aircraft, satellites) has to be discovered, in an order the tree allows. A
discovery either OPENS a kind of unit, or gives a kind a NEW MODEL (units already in the field keep the old one until
refitted), or changes what the faction can do (bigger forts, ocean sailing, missiles, satellites).

What nobody can know beforehand: how good a faction's own version of a new model turns out. Every model has a nominal
power for its age; the faction's real one is that times a hidden factor drawn per faction, kind and model (QUALITY).
A new model is usually better than the old one, sometimes much better, sometimes barely. It shows only when it is done.

The calendar is compressed: one war of CAL_HOURS game hours stands for the years 0 to 2000.
"""
from . import data as D

ERAS = ("ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space")
ERA_YEAR = (0, 600, 1400, 1780, 1900, 1940, 1960)          # roughly when each age began in our own history (for the reader only)
CAL_HOURS = 9216; CAL_YEARS = 2000
POW = (0.06, 0.09, 0.15, 0.30, 0.60, 1.00, 1.50)           # nominal attack and defence of a model of that age (x the table in data.py)
RNG = (0.30, 0.30, 0.45, 0.70, 1.00, 1.00, 1.15)           # range likewise (never below 1.5 cells)
STEEL = (0.0, 0.3, 0.5, 0.8, 1.0, 1.0, 1.2)                # share of the table's steel a model of that age needs
QUALITY = (0.85, 1.20)                                     # HIDDEN factor per faction, kind and model
# v16: a discovery takes YEARS, set so that a faction of ordinary weight among those it knows, working its two slots without a break, comes to each age
# about when our own history did (medieval ~600, gunpowder ~1400, industrial ~1780, great war ~1900, modern ~1940, space ~1960). Before, the whole tree took ~700 years.
YEARS = (69.0, 304.0, 145.0, 35.0, 11.0, 0.65, 10.4)   # (2026-12-14: with (84, 283, 123, 29, 7.3, 1.5) the gen 17 intervention war and game 1 of the ten-game run agreed: leader at medieval 612/605, gunpowder 1354/1355, industrial 1756/1732, great-war 1873/1845, modern 1903/1875, space 1937/1911, so each figure was scaled by aimed interval / interval seen) (check wars 5, 7, 8: the leader took 520 years, not 460, from gunpowder to industry and 25, not 15, from modern to space, so those two were shortened from 140 and 2.6) v17: one discovery at a time (D.DISC_SLOTS), and it is the leading faction (SPEED_MAX) that comes to each age when history did; the others follow by what seeps in. Dates aimed at: medieval 500, gunpowder 1300, industrial 1760, great-war 1900, modern 1945, space 1960 (the gen 16 war with the earlier figures had the first industrial age in 1372 and space in 1612; with (130, 208, 120, 30, 9.75, 3.3) the first medieval age came in 656, gunpowder 1356, industrial 1755, and nobody left the industrial age by 2000 because policies finish nearly every discovery of an age before the next, so the later ages are counted on about eight discoveries each, not six; with (100, 238, 120, 23, 7.3, 2.6) and the faster SEEP_AGE the leader came to medieval 597, gunpowder 1269, industrial 1665, great-war 1777, modern 1825, space 1851, so the middle ages were lengthened)
TOURN = float(__import__('os').environ.get('RL_TOURN', '0')); TOURN_YEARS = 20.0; TOURN_PEER = 0.5      # v23, the tournament (an experiment, off unless the environment variable RL_TOURN gives the bonus, 0.5 in game 9 of the ten-game series): on a day a faction's units fight those of another faction whose income is at least TOURN_PEER of its own, its ARMS are at 1; they fall back to 0 over TOURN_YEARS of peace. Discoveries that open a model of unit are worked out (1 + TOURN x arms) times as fast. Hoffman 2015 (Why Did Europe Conquer the World?): gunpowder weapons improved fastest where rulers of like size fought each other without pause and learned by doing (western Europe 1400-1800: productivity of arms +1-2% a year), not where one empire faced only nomads or rebels (Qing, Mughal, Ottoman after 1700); Tilly 1990 (Coercion, Capital and European States)
SPEED_MIN = 0.7; SPEED_MAX = 1.3                           # ... and faster or slower with your people and income against the factions you have met (see speed)
HOURS = tuple(int(round(y * CAL_HOURS / CAL_YEARS)) for y in YEARS)                # research time of a discovery of that age, in hours of an even calendar
COST = (200, 450, 800, 1400, 2100, 3000, 4500)             # its res cost ...
NEEDS = ((), (("steel", 20),), (("steel", 40),), (("steel", 60), ("coal", 60)), (("steel", 80), ("coal", 60), ("oil", 80)),
         (("steel", 100), ("oil", 120), ("rubber", 60), ("rare", 20)), (("steel", 120), ("oil", 140), ("rubber", 60), ("rare", 60)))   # ... and what else
MARKET = 8                             # res per unit of a strategic resource you lack when you start a discovery (bought abroad; discoveries only)
DIFFUSE = 0.10; DIFFUSE_MAX = 0.5      # a discovery is this much cheaper for every faction you have met that already has it
SEEP_AGE = (1.0, 1.5, 3.0, 8.0, 16.0, 30.0, 30.0)    # v17: newer knowledge travels faster (print, telegraph, schools). Comin & Hobijn 2010 (AER): adoption lags fell from over a century for the inventions of 1800 to about two decades for those of the late 1900s. With one holder met a discovery arrives in about 434 years / this number (290, 145, 54, 27, 14); the 2026-12-08 check war with (1,1,1.5,4,8,12,12) left 17 of 23 factions in the gunpowder age in 1820 because few holders are ever met
SEEP = 0.012; SEEP_FULL = 768; SEEP_CAP = 3.0     # share of a discovery that comes to you per day per met faction that has it (a holder counts fully once it has had it this many hours; at most this many holders count)
START = dict(inf="spearmen", mil="levy", rec="runners")     # what everyone has in the year 0

# name: (age, needs these first, [(kind, model name)], other effect or None, a word on what it is)
TREE = dict(
    iron_working=(0, (), [("inf", "heavy infantry")], None, "iron weapons and armour"),
    horse_riding=(0, (), [("cav", "horsemen"), ("rec", "mounted scouts")], None, "cavalry"),
    siege_engines=(0, (), [("art", "catapults"), ("eng", "sappers")], None, "stone throwers and men who dig"),
    galleys=(0, (), [("shp", "war galleys")], "sail1", "oared warships; troops can be carried along the coast"),
    roads=(0, (), [], "flow", "paved roads: supplies flow faster"),
    masonry=(0, (), [], "fort2", "stone walls: forts up to level 2"),
    stirrup=(1, ("horse_riding",), [("cav", "knights")], None, "shock cavalry"),
    pikes_crossbows=(1, ("iron_working",), [("inf", "pikemen and crossbows"), ("mil", "town militia")], None, "drilled foot"),
    hillmen=(1, ("iron_working",), [("mtn", "hill tribesmen")], None, "light troops for high ground"),
    trebuchet=(1, ("siege_engines",), [("art", "trebuchets")], None, "counterweight artillery"),
    castles=(1, ("masonry",), [], "fort3", "forts up to level 3"),
    sailing=(1, ("galleys",), [("shp", "cogs and carracks")], "sail2", "ships that sail further from home"),
    crop_rotation=(1, ("roads",), [], "farm", "better farming: more res from the land"),
    gunpowder=(2, ("pikes_crossbows", "trebuchet"), [("art", "cannon")], None, "guns that break walls"),
    matchlock=(2, ("gunpowder",), [("inf", "musketeers"), ("mil", "armed burghers")], None, "firearms for the foot"),
    grenadiers=(2, ("matchlock",), [("grn", "grenadiers")], None, "assault infantry"),
    dragoons=(2, ("stirrup", "matchlock"), [("cav", "dragoons"), ("rec", "light horse")], None, "cavalry with firearms"),
    navigation=(2, ("sailing",), [], "ocean", "open-ocean sailing: deep water and the long sea lanes"),
    ships_of_the_line=(2, ("navigation", "gunpowder"), [("shp", "ships of the line")], "sail3", "gunned sailing warships"),
    banking=(2, ("crop_rotation",), [], "bank", "credit: more res from cities"),
    steam_power=(3, ("gunpowder", "banking"), [], "steam", "steam engines: more res, more manpower"),
    railways=(3, ("steam_power",), [], "rail", "supplies flow much faster"),
    rifling=(3, ("matchlock",), [("inf", "riflemen"), ("mtn", "mountain rifles"), ("grn", "storm troops"), ("mil", "reservists")], None, "rifled firearms"),
    steel_guns=(3, ("rifling", "steam_power"), [("art", "field guns")], None, "breech-loading artillery"),
    field_engineering=(3, ("rifling",), [("eng", "pioneers")], None, "trenches, wire and demolition"),
    ironclads=(3, ("steam_power", "ships_of_the_line"), [("shp", "ironclads")], "sail4", "armoured steam warships"),
    combustion=(4, ("steam_power",), [("mot", "lorried infantry")], None, "the petrol engine"),
    machine_guns=(4, ("rifling",), [("inf", "infantry"), ("mil", "territorials"), ("cav", "last cavalry")], None, "automatic fire"),
    heavy_artillery=(4, ("steel_guns",), [("art", "howitzers")], None, "indirect fire"),
    tanks=(4, ("combustion", "steel_guns"), [("arm", "early tanks")], None, "armour"),
    anti_tank_guns=(4, ("heavy_artillery",), [("atg", "anti-tank guns")], None, "guns that kill armour"),
    dreadnoughts=(4, ("ironclads", "heavy_artillery"), [("shp", "battleships")], "sail5", "big-gun warships"),
    submarines=(4, ("ironclads", "combustion"), [("sub", "submarines")], None, "ships that hunt ships"),
    flight=(4, ("combustion",), [("ftr", "biplane fighters")], None, "aircraft"),
    bombers=(4, ("flight",), [("bmr", "bombers")], None, "aircraft that attack the ground and the sea"),
    mechanisation=(5, ("tanks",), [("mec", "mechanised infantry"), ("arm", "battle tanks")], None, "infantry that keeps up with tanks"),
    heavy_armour=(5, ("tanks", "heavy_artillery"), [("hvt", "heavy tanks")], None, "heavy armour"),
    rocket_artillery=(5, ("heavy_artillery",), [("rkt", "rocket launchers")], None, "massed rockets"),
    assault_rifles=(5, ("machine_guns",), [("inf", "modern infantry"), ("grn", "assault infantry"), ("mtn", "mountain troops")], "aa", "modern small arms; infantry can hit aircraft a little"),
    jet_engines=(5, ("flight",), [("ftr", "jet fighters"), ("bmr", "jet bombers")], None, "jets"),
    carriers=(5, ("dreadnoughts", "flight"), [("cvn", "aircraft carriers")], None, "airfields at sea"),
    rocketry=(6, ("jet_engines", "rocket_artillery"), [("rkt", "guided rockets")], None, "big rockets"),
    satellites=(6, ("rocketry",), [], "sat", "eyes in orbit: you see the whole world"),
    ballistic_missiles=(6, ("rocketry",), [], "missile", "the 'strike' command: a missile on any province you can see"),
    guided_weapons=(6, ("satellites",), [("atg", "guided missiles"), ("ftr", "multirole fighters"), ("shp", "missile destroyers")], None, "weapons that find their target"),
    composite_armour=(6, ("heavy_armour",), [("arm", "modern tanks"), ("hvt", "modern heavy tanks")], None, "better armour"),
    irrigation=(0, (), [], "irrig", "canals and dykes: the land feeds more people"),
    sanitation=(3, ("steam_power",), [], "sanit", "clean water and sewers: fewer die, above all in towns"),
    vaccination=(3, ("banking",), [], "vacc", "inoculation against the great plagues"),
    public_schooling=(3, ("banking",), [], "school", "schools for every child, girls too"),
    fertiliser=(4, ("steam_power",), [], "fert", "nitrogen from the air: far larger harvests"),
    antibiotics=(5, ("vaccination", "sanitation"), [], "antib", "infections can be cured"),
    green_revolution=(5, ("fertiliser",), [], "green", "bred crops, pumps and tractors: harvests grow again"),
    contraception=(5, ("public_schooling", "vaccination"), [], "contra", "families choose their size"),
)
SAIL = dict(sail1=(1.5, 3), sail2=(2.0, 6), sail3=(2.5, 10), sail4=(3.0, 14), sail5=(3.5, 20))      # transport speed, how many sea zones from a home coast ships and transports stay supplied
# models per kind, in the order they can appear: (discovery or None, name, age)
GENS = {c: [(None, n, 0)] for c, n in START.items()}
for _t, (_e, _req, _un, _fx, _w) in TREE.items():
    for _c, _n in _un: GENS.setdefault(_c, []).append((_t, _n, _e))
for _c in GENS: GENS[_c].sort(key=lambda g: (g[2], g[0] is not None))
OPENED_BY = {c: g[0][0] for c, g in GENS.items()}          # kind -> discovery that opens it (None: there from the start)


_BASE = None


def set_calendar(hours):
    """Stretch the same 2,000 years over `hours` game hours: discoveries cost and take proportionally more, knowledge seeps proportionally slower
    (income per hour is unchanged, so the pace in YEARS stays the same). Call before a Game is made."""
    global CAL_HOURS, HOURS, COST, NEEDS, SEEP, SEEP_FULL, _BASE
    if _BASE is None: _BASE = (CAL_HOURS, HOURS, COST, SEEP, SEEP_FULL, NEEDS)
    k = hours / float(_BASE[0]); CAL_HOURS = int(hours)
    HOURS = tuple(int(round(y * CAL_HOURS / float(CAL_YEARS))) for y in YEARS); COST = tuple(int(round(x * k)) for x in _BASE[2]); SEEP = _BASE[3] / k; SEEP_FULL = int(round(_BASE[4] * k))
    NEEDS = tuple(tuple((r, int(round(v * k))) for r, v in row) for row in _BASE[5])


CURVE = None; _CUM = None        # None: the years pass evenly. Else ((year_to, weight), ...): game hours per year in each stretch of years, in proportion to the weight
CIV = ((500, 0.33), (1000, 0.5), (1500, 1.0), (1800, 1.6), (1900, 3.0), (2000, 4.5))     # early centuries in big steps, the last ones in detail


MONTH = ((500, 6), (1000, 8), (1500, 12), (1800, 24), (1900, 86), (2000, 288))      # the last century at one month a day (288 h a year on the 57,600 h calendar); 4 years a day at the start
CURVES = dict(civ=CIV, month=MONTH)


def set_curve(curve):
    """Let the years pass unevenly over the same CAL_HOURS (None = evenly). Call after set_calendar and before a Game is made.
    Everything that is counted in years (people, integration, unrest, locals, policy locks, discoveries, seeping knowledge) follows the year;
    everything physical (marching, fighting, supply, building, upkeep and income per hour) follows the hour."""
    global CURVE, _CUM
    if isinstance(curve, str): curve = CURVES.get(curve)
    CURVE = tuple((float(y), float(w)) for y, w in curve) if curve else None; _CUM = None
    if not CURVE: return
    tot = 0.0; y0 = 0.0
    for y1, w in CURVE: tot += (y1 - y0) * w; y0 = y1
    k = CAL_HOURS / tot; rows = []; h = 0.0; y0 = 0.0
    for y1, w in CURVE:                                # (hour from, hour to, year from, years per hour)
        h1 = h + (y1 - y0) * w * k; rows.append((h, h1, y0, 1.0 / (w * k))); h = h1; y0 = y1
    _CUM = tuple(rows)


def _row(tick):
    for r in _CUM:
        if tick < r[1]: return r
    return _CUM[-1]


def year_f(tick):
    """The year (a float) at a game hour."""
    if not _CUM: return tick * CAL_YEARS / float(CAL_HOURS)
    r = _row(tick); return min(float(CAL_YEARS), r[2] + (tick - r[0]) * r[3])


def pace(tick):
    """How fast the years pass at this hour, compared with an even calendar (1.0 = even; 3 = three times as many years per hour)."""
    if not _CUM: return 1.0
    return _row(tick)[3] * CAL_HOURS / float(CAL_YEARS)


def tick_of(y):
    """The first game hour of a year."""
    if not _CUM: return int(y * CAL_HOURS / float(CAL_YEARS))
    for h0, h1, y0, ypH in _CUM:
        if y <= y0 + (h1 - h0) * ypH: return int(h0 + (y - y0) / ypH)
    return CAL_HOURS


def year(tick): return int(year_f(tick))


def seeped(p, name): return min(1.0, getattr(p, "seep", None) and p.seep.get(name, 0.0) or 0.0)


def speed(game, p):
    """How fast this faction's scholars work: more people and more income than the factions it has met make for more of them (Kremer 1993: more heads, more
    ideas; and somebody must feed them). 1.0 = of ordinary weight among those it knows; a faction that knows nobody works at 1.0."""
    ps = game.players; oth = [ps[q] for q in game.met(p.id) if q != p.id and ps[q].alive]
    if not oth: return 1.0
    mp = (sum(getattr(o, "pop", 0.0) for o in oth) + getattr(p, "pop", 0.0)) / (len(oth) + 1.0); mi = (sum(o.income for o in oth) + p.income) / (len(oth) + 1.0)
    r = 0.5 * (getattr(p, "pop", 0.0) / mp if mp > 0 else 1.0) + 0.5 * (p.income / mi if mi > 0 else 1.0)
    return max(SPEED_MIN, min(SPEED_MAX, r ** 0.5))


def daily(game):
    """Once a day: every faction's research speed; and when the calendar changes pace, the hours left of running discoveries change with it."""
    pc = pace(game.tick); old = getattr(game, "_pace", pc); game._pace = pc
    for p in game.players:
        if not p.alive: continue
        p.rspeed = speed(game, p)
        dy = year_f(game.tick) - year_f(max(0, game.tick - 24)); arms = max(0.0, getattr(p, "arms", 0.0) - dy / TOURN_YEARS)
        for prov, b in game.battles.items():
            o = game.owner[prov]; q = b.get("side", -1)
            if o < 0 or q < 0 or o == q or p.id not in (o, q): continue
            if game.players[q if o == p.id else o].income >= TOURN_PEER * p.income: arms = 1.0; break
        p.arms = arms
        if old != pc:
            for r in p.research:
                if r[0] in TREE: r[2] = r[2] * old / pc


RIPE_YEARS = 40.0; RIPE_MAX = 6.0                          # v21: an idea whose time has come. Once the age a discovery belongs to is over in our own history (ERA_YEAR of the age after it), it is worked out faster by 1/RIPE_YEARS for every year since, up to RIPE_MAX times: the tools, the mathematics and the travellers' tales it rests on are by then everywhere (Ogburn & Thomas 1922 list 148 inventions made independently by several people at once; Merton 1961 on multiples; Kremer 1993). Games 3 and 4 of the ten-game run: the leader came to gunpowder in 1419 and 1331 and to industry in 1831 and 1858, and then nobody at all left the industrial age by 2000 (game 2, where the leader had industry by 1748, reached space in 1974): a late start was never made up, though late starters in history (Germany, Japan, Russia) closed such gaps within decades
RIPE_AT = dict(sailing=1150, navigation=1420)                # v29: these two ripen from the year the thing itself was at sea in our history, not from the end of their age: the cog carried the Hanse's trade from the 1100s (Unger 1980, The Ship in the Medieval Economy), the caravel and the Portuguese volta do mar date from the 1420s-40s (Parry 1963, The Age of Reconnaissance). In the gen 19 war nine factions of 31 ever had ocean-going ships, the first about 1730


def ripe(name, tick):
    """How many times faster this discovery is worked out because its time has long come (1.0 until the age it belongs to is over in our own history)."""
    e = TREE[name][0]
    if name in RIPE_AT: return max(1.0, min(RIPE_MAX, 1.0 + (year_f(tick) - RIPE_AT[name]) / RIPE_YEARS))
    if e + 1 >= len(ERA_YEAR): return 1.0
    return max(1.0, min(RIPE_MAX, 1.0 + (year_f(tick) - ERA_YEAR[e + 1]) / RIPE_YEARS))


def military(name):
    """A discovery that opens a model of unit (v23: these go faster for a faction under arms)."""
    return name in TREE and bool(TREE[name][2])


def hours(p, name, tick=0):
    """Hours the discovery still takes this faction: what has seeped in from abroad need not be worked out again.
    On an uneven calendar a discovery takes the same number of YEARS whenever it is begun."""
    return max(6, int(round(HOURS[TREE[name][0]] * (1.0 - seeped(p, name)) / pace(tick) / ripe(name, tick))))


def cost(game, pid, name):
    """What the discovery costs this faction now: cheaper for every met faction that already knows it, and cheaper by the share of it that has already seeped in."""
    e = TREE[name][0]; p = game.players[pid]
    k = sum(1 for o in p.met if name in game.players[o].known)
    f = (1.0 - min(DIFFUSE_MAX, DIFFUSE * k)) * (1.0 - seeped(p, name)) / pace(game.tick)       # uneven calendar: the price follows the hours it takes
    c = dict(res=int(round(COST[e] * f)))
    for r, v in NEEDS[e]: c[r] = int(round(v * f))
    return c


def price(game, pid, name):
    """What starting the discovery would take out of the purse right now: (what is paid from stock, res in all, res of that spent buying what is lacking)."""
    c = cost(game, pid, name); p = game.players[pid]; pay = {}; extra = 0
    for k, v in c.items():
        if k == "res": continue
        have = int(p.bank[k]); pay[k] = min(v, have); extra += (v - pay[k]) * MARKET
    return pay, c["res"] + extra, extra


def model(p, code, g):
    """Stats of model g of a kind for player p (hidden quality included; what p has learned on its side lines carried over)."""
    tech, name, e = GENS[code][g]; s = dict(p.base[code]); q = p._q.get((code, g), 1.0)
    f = POW[e] * q * 1.12 ** sum(1 for x in GENS[code][:g] if x[2] == e)        # a second model within one age is a step up too
    s["atk"] = round(s["atk"] * f, 2); s["dfn"] = round(s["dfn"] * f, 2); s["range"] = round(max(1.5, s["range"] * RNG[e]), 2)
    s["steel"] = int(round(s["steel"] * STEEL[e]))
    if e < 4: s["oil"] = 0; s["fuel"] = 0.0
    if e < 5: s["rare"] = 0
    if e < 4: s["va"] = 0.0
    if e < 3 and s["dom"] == 1: s["hard"] = 0.0
    if p.aa and s["dom"] == 0 and code in ("inf", "mec", "grn", "mtn"): s["va"] = 0.15
    s["name"] = name; s["gen"] = g; s["era"] = e
    for k, v in p.lmul.get(code, {}).items(): s[k] = round(s[k] * v, 3)
    s["xp0"] += p.gadd["xp0"]; s["dig"] = round(s["dig"] * p.gmul["dig"], 3); s["cost"] = max(1, int(round(s["cost"] * p.gmul["cost"])))
    return s


def setup(game, p, rng):
    """Put player p in the year 0."""
    p.base = p.stats; p.known = set(); p.known_t = {}; p.seep = {}; p.gen = {}; p.lmul = {}; p.gmul = dict(dig=1.0, cost=1.0); p.gadd = dict(xp0=0)
    p.fort_cap = 1; p.sail = 0.0; p.sea_reach = 0; p.ocean = False; p.sat = False; p.missile = False; p.aa = False
    p._q = {(c, g): round(rng.uniform(*QUALITY), 3) for c, gs in GENS.items() for g in range(len(gs))}
    p.stats = {}; p.marks = {}
    for c in START:
        st = model(p, c, 0); st["mark"] = 1; p.stats[c] = st; p.marks[c] = [st]; p.gen[c] = 0


def modern(p):
    """No ages (small maps, tests): everything is open, in its newest form."""
    p.base = p.stats; p.known = set(TREE); p.gen = {c: len(GENS[c]) - 1 for c in GENS}; p.lmul = {}; p.gmul = dict(dig=1.0, cost=1.0); p.gadd = dict(xp0=0)
    p.fort_cap = D.FORT_MAX; p.sail = 3.5; p.sea_reach = 20; p.ocean = True; p.sat = False; p.missile = False; p.aa = False; p._q = {}


def status(game, pid, name):
    """'known' | 'researching' | 'open' | 'locked'"""
    p = game.players[pid]
    if name in p.known: return "known"
    if any(r[0] == name for r in p.research): return "researching"
    return "open" if all(r in p.known for r in TREE[name][1]) and not gate(p, name) else "locked"


GATE_SEEP = 0.4                                            # v17: to TAKE UP what others already have, less of the age before is enough (Gerschenkron 1962, the advantages of backwardness: Meiji Japan and Russia took up steam and rail without first walking the whole road of early modern Europe). In check war 6 fourteen of seventeen factions still sat in the gunpowder age in 1930 with three or four of its seven discoveries, because nobody they knew had the naval ones
GATE = 0.6                                                 # v16: a discovery of an age can only be begun (or seep in) once you hold this share of the age before it
_PER_AGE = [sum(1 for v in TREE.values() if v[0] == e) for e in range(len(ERAS))]


def gate(p, name, share=None):
    """How many more discoveries of the age before this one the faction still needs before it can begin it (0: none). No age rested on one invention."""
    e = TREE[name][0]
    if e == 0: return 0
    need = int((GATE if share is None else share) * _PER_AGE[e - 1] + 0.999); have = sum(1 for t in p.known if TREE[t][0] == e - 1)
    return max(0, need - have)


def era_of(p):
    return max([TREE[t][0] for t in p.known] or [0])


def finish(game, p, name):
    """The discovery is made. Returns the text of what it brought."""
    e, req, unlocks, fx, word = TREE[name]; p.known.add(name); p.known_t[name] = game.tick; out = list(D.pop_fx(name))
    for code, label in unlocks:
        g = [i for i, x in enumerate(GENS[code]) if x[0] == name][0]
        if p.gen.get(code, -1) >= g: continue
        old = p.stats.get(code); st = model(p, code, g); st["mark"] = (old["mark"] + 1) if old else 1
        p.stats[code] = st; p.marks.setdefault(code, []).append(st); p.gen[code] = g
        if old is None: out.append("%s (%s) can now be raised: atk %g dfn %g spd %g range %g" % (code, label, st["atk"], st["dfn"], st["spd"], st["range"]))
        else: out.append("%s new model '%s': atk %g -> %g, dfn %g -> %g (units in the field keep the old model until refitted)" % (code, label, old["atk"], st["atk"], old["dfn"], st["dfn"]))
    if fx in SAIL:
        p.sail, p.sea_reach = SAIL[fx]; out.append("troops sail at speed %g; ships and transports are supplied up to %d sea zones from a home coast" % (p.sail, p.sea_reach))
    elif fx == "flow": p.mult["flow"] *= 1.25; out.append("supply inflow +25%")
    elif fx == "fort2": p.fort_cap = max(p.fort_cap, 2); out.append("forts up to level 2")
    elif fx == "fort3": p.fort_cap = max(p.fort_cap, 3); out.append("forts up to level 3")
    elif fx == "farm": p.mult["res"] *= 1.12; out.append("res yield +12%")
    elif fx == "bank": p.mult["res"] *= 1.12; out.append("res yield +12%")
    elif fx == "steam": p.mult["res"] *= 1.15; p.mult["mp"] *= 1.15; out.append("res and manpower yield +15%")
    elif fx == "rail": p.mult["flow"] *= 1.5; out.append("supply inflow +50%")
    elif fx == "ocean": p.ocean = True; out.append("ships and transports can cross deep water and use the long sea lanes")
    elif fx == "sat": p.sat = True; out.append("you now see every province in the world")
    elif fx == "missile": p.missile = True; out.append("'strike P<id>' is available (%s each)" % ", ".join("%d %s" % (v, k) for k, v in D.STRIKE.items()))
    elif fx in D.POP_FX and D.POP_FX[fx]: out.append(D.POP_FX[fx])
    elif fx == "aa":
        p.aa = True
        for c in ("inf", "mec", "grn", "mtn"):
            if c in p.stats: p.stats[c]["va"] = max(p.stats[c]["va"], 0.15)
    game._pfree.clear(); game._pown.clear(); game.sdirty[p.id] = True; game.vdirty[p.id] = True; game._seadirty = True
    return "%s (%s age): %s" % (name, ERAS[e], "; ".join(out) or word)


_PRACTICE = tuple(sorted(set(D.POP_R_TECH) | set(D.POP_CAP_TECH) | set([D.FEVER_CURE, 'sanitation'])))


def _pt(p):
    """When each practice reached this people (hour)."""
    d = getattr(p, "practice_t", None)
    if d is None: d = p.practice_t = {}
    return d

def _held(q, name):
    """Hour since which faction q has the discovery or its practice, or None."""
    x = q.known_t.get(name)
    return x if x is not None else getattr(q, "practice_t", {}).get(name)

def leak(game):
    """Once a day: knowledge seeps in from the peoples you have met. Each discovery whose prerequisites you have fills up a little for every met
    faction that has it (more the longer they have had it); the filled share comes off its price and its hours, and at 100% it is yours."""
    t = game.tick; ps = game.players; pc = pace(t)
    for p in ps:
        if not p.alive or not hasattr(p, "known_t"): continue
        met = [ps[q] for q in game.met(p.id) if q != p.id and hasattr(ps[q], "known_t")]
        pr = getattr(p, "practice", None)
        if pr is None: pr = p.practice = set(); p.pseep = {}
        e = era_of(p); dy = year_f(t) - year_f(t - 24)         # the people's own practice (D.POP_OWN): farmers, physicians and town councils work these out without the state's scholars
        for name, yrs in D.POP_OWN.items():
            if name in p.known or name in pr or TREE[name][0] > e: continue
            x = p.pseep[name] = p.pseep.get(name, 0.0) + dy / yrs
            if x >= 1.0:
                pr.add(name); _pt(p)[name] = t; game.event(p.id, "people", "your own people have taken up the practice of %s: it now counts for them (what the land feeds, births and deaths), though the discovery itself is not yours" % name)
        if not met: continue
        busy = set(r[0] for r in p.research)
        for name, v in TREE.items():
            if name in p.known or name in busy or any(r not in p.known for r in v[1]) or gate(p, name, GATE_SEEP): continue
            k = SEEP_AGE[v[0]]
            w = min(SEEP_CAP, sum(min(1.0, (t - q.known_t[name]) * pc * k / SEEP_FULL) for q in met if name in q.known_t))
            if w <= 0: continue
            x = p.seep[name] = p.seep.get(name, 0.0) + SEEP * w * pc * k
            if x >= 1.0:
                text = finish(game, p, name)
                p.tech_log.append(dict(t=t, line=name, level=0, ok=True, gain=0.0, text=text, leak=True))
                game.event(p.id, "tech", "learned from abroad: " + text)
        # what feeds and heals people also travels as practice (D.POP_SEEP): no prerequisites, no age gate, and it counts for people only
        for name in _PRACTICE:
            if name in p.known or name in pr: continue
            k = SEEP_AGE[TREE[name][0]]
            w = min(SEEP_CAP, sum(min(1.0, (t - _held(q, name)) * pc * k / SEEP_FULL) for q in met if _held(q, name) is not None))   # v19: a neighbour whose people merely PRACTISE it passes it on too (Preston 1975: the health techniques of 1930-60 were imported from wherever they were in use, not only from where they were invented)
            if w <= 0: continue
            x = p.pseep[name] = p.pseep.get(name, 0.0) + SEEP * w * pc * k * D.POP_SEEP
            if x >= 1.0:
                pr.add(name); _pt(p)[name] = t; game.event(p.id, "people", "the practice of %s has come from abroad: it now counts for your people (what the land feeds, births and deaths), though the discovery itself is not yours" % name)
