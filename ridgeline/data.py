"""Tables for Ridgeline v2. 1 tick = 1 game hour. All names and numbers are original."""

TERRAIN = {
    #            move cost (hours for speed 1), defence multiplier, elevation (plain/forest are 0 or 1 depending on the ground), resource yield range, manpower range
    "plain":    dict(cost=16, dfn=1.00, elev=0, y=(2, 3), mp=(1, 2)),
    "forest":   dict(cost=24, dfn=1.25, elev=0, y=(1, 2), mp=(0, 1)),
    "hill":     dict(cost=28, dfn=1.50, elev=2, y=(1, 2), mp=(0, 1)),
    "mountain": dict(cost=44, dfn=2.00, elev=3, y=(0, 1), mp=(0, 0)),
    "water":    dict(cost=0, dfn=0, elev=0, y=(0, 0), mp=(0, 0)),       # lakes and sea: impassable
}
ROUGH = ("forest", "hill", "mountain")
HIGH = ("hill", "mountain")
CITY_YIELD = 4; CITY_MP = 3; CITY_DFN = 0.25

UNITS = {
    # atk/dfn: attack and defence power      spd: speed          sight: provinces seen      cost: resource
    # mp: manpower to raise                  time: hours to raise          upkeep: resource per day
    # rough: attack multiplier in forest/hill/mountain              high: attack AND defence multiplier in hill/mountain
    # climb: movement-cost multiplier in hill/mountain   dig: fort-building speed   pierce: share of fort bonus ignored
    "inf": dict(atk=10, dfn=14, spd=1.0, sight=1, cost=30, mp=30, time=36, upkeep=0.30, rough=1.0, high=1.0, climb=1.0, dig=1.0, pierce=0.0),
    "mil": dict(atk=3,  dfn=10, spd=0.6, sight=1, cost=12, mp=25, time=18, upkeep=0.10, rough=1.0, high=1.0, climb=1.0, dig=1.0, pierce=0.0),
    "mtn": dict(atk=10, dfn=13, spd=1.0, sight=1, cost=40, mp=30, time=48, upkeep=0.35, rough=1.0, high=1.35, climb=0.55, dig=1.0, pierce=0.0),
    "mot": dict(atk=11, dfn=12, spd=2.0, sight=1, cost=55, mp=30, time=48, upkeep=0.45, rough=0.8, high=1.0, climb=1.4, dig=0.8, pierce=0.0),
    "arm": dict(atk=20, dfn=10, spd=2.0, sight=1, cost=70, mp=15, time=60, upkeep=0.60, rough=0.6, high=1.0, climb=1.6, dig=0.3, pierce=0.25),
    "art": dict(atk=16, dfn=5,  spd=0.7, sight=1, cost=50, mp=15, time=48, upkeep=0.45, rough=0.9, high=1.0, climb=1.2, dig=0.5, pierce=0.6),
    "eng": dict(atk=4,  dfn=8,  spd=1.0, sight=1, cost=40, mp=20, time=36, upkeep=0.30, rough=1.0, high=1.0, climb=1.0, dig=4.0, pierce=0.4),
    "rec": dict(atk=3,  dfn=6,  spd=4.0, sight=2, cost=20, mp=5,  time=18, upkeep=0.15, rough=1.0, high=1.0, climb=1.0, dig=0.3, pierce=0.0),
    # --- v5: more kinds, built from several resources (see EXTRA below for steel / oil / rare, armour and anti-armour)
    "cav": dict(atk=8,  dfn=9,  spd=2.4, sight=1, cost=28, mp=20, time=30, upkeep=0.28, rough=0.9, high=1.0, climb=1.1, dig=0.6, pierce=0.0),
    "grn": dict(atk=14, dfn=13, spd=1.0, sight=1, cost=40, mp=30, time=48, upkeep=0.38, rough=1.0, high=1.0, climb=1.0, dig=1.0, pierce=0.2),
    "atg": dict(atk=6,  dfn=10, spd=0.8, sight=1, cost=30, mp=12, time=36, upkeep=0.25, rough=1.0, high=1.0, climb=1.2, dig=0.8, pierce=0.0),
    "mec": dict(atk=12, dfn=15, spd=1.9, sight=1, cost=60, mp=28, time=54, upkeep=0.50, rough=0.8, high=1.0, climb=1.4, dig=0.8, pierce=0.1),
    "hvt": dict(atk=26, dfn=16, spd=1.3, sight=1, cost=95, mp=15, time=84, upkeep=0.90, rough=0.5, high=1.0, climb=1.8, dig=0.2, pierce=0.35),
    "rkt": dict(atk=20, dfn=4,  spd=1.4, sight=1, cost=70, mp=12, time=60, upkeep=0.55, rough=0.9, high=1.0, climb=1.3, dig=0.3, pierce=0.3),
    # --- v11: ships (dom 1: live in sea zones) and aircraft (dom 2: fly over anything). The numbers are the newest model; see ages.py
    "shp": dict(atk=24, dfn=20, spd=3.0, sight=2, cost=90, mp=15, time=96, upkeep=0.80, rough=1.0, high=1.0, climb=1.0, dig=0.0, pierce=0.3),
    "sub": dict(atk=22, dfn=8,  spd=2.2, sight=1, cost=60, mp=8,  time=72, upkeep=0.50, rough=1.0, high=1.0, climb=1.0, dig=0.0, pierce=0.0),
    "cvn": dict(atk=22, dfn=14, spd=2.8, sight=3, cost=150, mp=25, time=120, upkeep=1.40, rough=1.0, high=1.0, climb=1.0, dig=0.0, pierce=0.3),
    "ftr": dict(atk=14, dfn=9,  spd=12.0, sight=3, cost=70, mp=4,  time=60, upkeep=0.70, rough=1.0, high=1.0, climb=1.0, dig=0.0, pierce=0.0),
    "bmr": dict(atk=26, dfn=6,  spd=9.0, sight=2, cost=100, mp=6, time=72, upkeep=0.90, rough=0.9, high=1.0, climb=1.0, dig=0.0, pierce=0.5),
}
# Resources. `res` (general supplies and money) comes from every province; the other three only from deposits.
RES = ("res", "steel", "oil", "rare", "coal", "rubber")
STRAT = ("steel", "oil", "rare", "coal", "rubber")      # strategic resources: only from deposits, unevenly spread over the world
DEP_CODE = dict(steel="s", oil="o", rare="r", coal="k", rubber="u")      # letters used in province rows
# steel / oil / rare cost of a unit; hard = how armoured it is (0 soft .. 1 tank); ap = fire multiplier against a fully
# armoured target (fire at a target is x(1 + hard x (ap - 1))); supp = suppression multiplier of its fire
EXTRA = {
    "inf": dict(ap=0.5), "mil": dict(ap=0.4), "mtn": dict(ap=0.5), "rec": dict(ap=0.4), "cav": dict(ap=0.4),
    "eng": dict(steel=3, ap=0.7), "grn": dict(steel=8, ap=0.8),
    "mot": dict(steel=4, oil=6, ap=0.6), "art": dict(steel=10, ap=0.8, supp=2.5), "atg": dict(steel=10, ap=2.5),
    "arm": dict(steel=18, oil=8, hard=1.0, ap=1.0), "mec": dict(steel=12, oil=8, hard=0.5, ap=0.7),
    "hvt": dict(steel=30, oil=14, rare=2, hard=1.0, ap=1.3), "rkt": dict(steel=16, oil=8, rare=3, ap=0.7, supp=4.0),
    # dom: 0 land, 1 sea, 2 air.  vg / vs / va: fire multiplier against ground units / ships / aircraft (0 = cannot hit them at all)
    "shp": dict(steel=30, oil=10, hard=0.6, ap=1.0, dom=1, vg=0.6, vs=1.0, va=0.3), "sub": dict(steel=18, oil=8, ap=1.5, dom=1, vg=0.0, vs=1.3, va=0.0),
    "cvn": dict(steel=40, oil=16, rare=3, hard=0.4, ap=1.0, dom=1, vg=1.0, vs=1.0, va=0.6),
    "ftr": dict(steel=8, oil=10, rare=1, ap=0.6, dom=2, vg=0.35, vs=0.3, va=1.0), "bmr": dict(steel=12, oil=14, rare=1, ap=1.0, supp=3.0, dom=2, vg=1.0, vs=0.8, va=0.1),
}
for _c, _u in UNITS.items():
    _u.update(dict(steel=0, oil=0, rare=0, hard=0.0, ap=0.5, supp=1.0, dom=0, vg=1.0, vs=0.6 if _c in ("art", "rkt") else 0.2, va=0.0)); _u.update(EXTRA[_c])
DEPOSIT = dict(steel=(0.11, 2, 5), oil=(0.07, 2, 5), rare=(0.04, 1, 3), coal=(0.09, 2, 5), rubber=(0.05, 2, 4))      # share of land provinces with a deposit, daily yield range

# ---- upgrades (v5). A faction researches LINES; every line has up to TECH_LEVELS levels, each costing resources and
# time. What a faction cannot know: how far a line really goes for IT in THIS war. Each faction has its own hidden depth
# (0..TECH_LEVELS) for every line and a hidden size for every level. Researching a level beyond the depth is a DEAD END:
# the resources are gone and the line is closed. Nothing shows the depth or the sizes in advance, to anyone.
TECH_LEVELS = 3
TECH_SLOTS = 2                           # projects a faction can run at once
DISC_SLOTS = 1                           # ... of which discoveries (v17: the gen 15 policies kept one slot for unit lines, so ages came about twice as late as the two-slot dates)
TECH_HOURS = 96                          # level L takes L x this
TECH_DEPTH = (0.22, 0.26, 0.28, 0.24)    # hidden: chance that a line is good for 0, 1, 2, 3 levels
TECH_SIZE = (0.06, 0.16)                 # hidden: each successful level is worth this much (uniform)
# per unit type: three lines. cost of level L = L x these amounts
# v8: every line NEEDS strategic resources, more kinds the further it goes: level 1 takes the first kind of `needs`, level 2 the
# first two, level 3 all three (each amount x level). What a level costs is known to everyone; whether it works is not.
TECH_UNIT = dict(weapons=dict(stat="atk", cost=dict(res=60), needs=(("steel", 25), ("coal", 20), ("rare", 6))),
                 protection=dict(stat="dfn", cost=dict(res=50), needs=(("steel", 35), ("rubber", 12), ("coal", 15))),
                 mobility=dict(stat="spd", cost=dict(res=50), needs=(("oil", 30), ("rubber", 15), ("steel", 15))))
# general lines: what they would improve, and the cost of level L = L x these amounts
TECH_GENERAL = dict(
    farming=dict(what="res yield of every province", cost=dict(res=90), needs=(("coal", 15), ("oil", 12), ("rare", 4))),
    mining=dict(what="steel yield of deposits", cost=dict(res=60), needs=(("steel", 20), ("coal", 15), ("rubber", 8))),
    drilling=dict(what="oil yield of deposits", cost=dict(res=60), needs=(("oil", 20), ("steel", 15), ("rare", 4))),
    refining=dict(what="rare yield of deposits", cost=dict(res=60), needs=(("rare", 8), ("coal", 15), ("oil", 12))),
    conscription=dict(what="manpower yield", cost=dict(res=80), needs=(("coal", 12), ("rubber", 8), ("steel", 15))),
    logistics=dict(what="supplies flowing into your provinces", cost=dict(res=70), needs=(("oil", 20), ("rubber", 12), ("coal", 15))),
    medicine=dict(what="how fast units regain strength", cost=dict(res=70), needs=(("rare", 6), ("rubber", 8), ("oil", 12))),
    drill=dict(what="experience of newly raised units", cost=dict(res=80), needs=(("steel", 15), ("oil", 12), ("rubber", 8))),
    fieldworks=dict(what="fort building speed", cost=dict(res=50), needs=(("steel", 25), ("coal", 15), ("rare", 4))),
    discipline=dict(what="morale of newly raised units and morale recovery", cost=dict(res=80), needs=(("coal", 12), ("rare", 4), ("rubber", 8))),
    industry=dict(what="res cost of every unit (cheaper)", cost=dict(res=100), needs=(("coal", 20), ("steel", 20), ("rare", 6))),
    staffwork=dict(what="how fast a prepared attack builds its bonus", cost=dict(res=70), needs=(("rare", 10), ("oil", 12), ("coal", 12))),
)

NOTES = dict(inf="line infantry", mil="militia: cheap, slow, holds ground only", mtn="mountain troops: fast and x1.35 in hill/mountain",
             mot="motorised: fast on open ground", arm="armour: breakthrough on plains, poor in rough ground",
             art="artillery: strong attack, ignores 60% of forts, fragile", eng="engineers: dig forts 4x faster, ignore 40% of forts",
             rec="scout: very fast, sight 2, exact enemy counts; cannot take or hold a province",
             cav="cavalry: fast, cheap, needs no oil, weak against armour", grn="assault infantry: strong attack, ignores 20% of forts",
             atg="anti-tank guns: weak fire, but x2.5 against armour", mec="mechanised infantry: fast, half armoured",
             hvt="heavy armour: very strong, fully armoured, slow and costly, poor in rough ground",
             rkt="rocket artillery: range 10, heavy suppression, ignores 30% of forts, fragile",
             shp="warship: fights ships, shells the coast, cuts enemy sea supply and sinks troops at sea", sub="submarine: strong against ships, cannot hit land",
             cvn="aircraft carrier: its air group reaches 10 cells against ships, land and aircraft", ftr="fighter: shoots down aircraft, strafes a little, sight 3",
             bmr="bomber: heavy fire on ground units and ships far behind the front, ignores 50% of forts")
FACTIONS = {
    "aurum": dict(blurb="Aurum Compact: defence +10%, speed -10%.",
                  names=dict(inf="Line Brigade", mil="Levy", mtn="Crag Guard", mot="Road Legion", arm="Iron Column",
                             art="Siege Battery", eng="Sapper Corps", rec="Outrider")),
    "sable": dict(blurb="Sable Drift: speed +10%, units 10% cheaper, defence -5%.",
                  names=dict(inf="Drift Band", mil="Hearth Watch", mtn="Ridge Stalker", mot="Swift Host", arm="Storm Wedge",
                             art="Thunder Crew", eng="Delver", rec="Shade Rider")),
    "cinder": dict(blurb="Cinder Reach: attack +10%, units 5% dearer.",
                   names=dict(inf="Ember Cohort", mil="Ash Guard", mtn="Slag Climber", mot="Kiln Runner", arm="Forge Ram",
                              art="Furnace Train", eng="Smelter Gang", rec="Spark Scout")),
}
# The world map (ridgeline/worldgen.py): about 30 factions, each starting around a real city. Names are old regional
# names, not present-day states. (faction, capital city, latitude, longitude, doctrine)
WORLD = [
    ("cascadia", "Seattle", 47.6, -122.3, "drift"), ("laurentia", "New York", 40.7, -74.0, "guard"), ("anahuac", "Mexico City", 19.4, -99.1, "levy"),
    ("granada", "Bogota", 4.7, -74.1, "bulwark"), ("andea", "Lima", -12.0, -77.0, "ember"), ("amazonia", "Brasilia", -15.8, -47.9, "levy"),
    ("platina", "Buenos Aires", -34.6, -58.4, "drift"), ("albion", "London", 51.5, -0.1, "guard"), ("gallia", "Paris", 48.9, 2.3, "bulwark"),
    ("iberia", "Madrid", 40.4, -3.7, "ember"), ("germania", "Berlin", 52.5, 13.4, "drift"), ("scandia", "Stockholm", 59.3, 18.1, "bulwark"),
    ("sarmatia", "Kyiv", 50.4, 30.5, "levy"), ("muscovy", "Moscow", 55.8, 37.6, "ember"), ("anatolia", "Ankara", 39.9, 32.9, "guard"),
    ("maghreb", "Algiers", 36.7, 3.1, "drift"), ("nilotica", "Cairo", 30.0, 31.2, "bulwark"), ("sahelia", "Kano", 12.0, 8.5, "levy"),
    ("abyssinia", "Addis Ababa", 9.0, 38.7, "bulwark"), ("kongo", "Kinshasa", -4.3, 15.3, "ember"), ("austral", "Johannesburg", -26.2, 28.0, "guard"),
    ("persia", "Tehran", 35.7, 51.4, "ember"), ("arabia", "Riyadh", 24.7, 46.7, "drift"), ("hindustan", "Delhi", 28.6, 77.2, "levy"),
    ("turan", "Tashkent", 41.3, 69.2, "drift"), ("siberia", "Novosibirsk", 55.0, 82.9, "bulwark"), ("zhongyuan", "Beijing", 39.9, 116.4, "levy"),
    ("yamato", "Tokyo", 35.7, 139.7, "guard"), ("nusantara", "Jakarta", -6.2, 106.8, "ember"), ("oceania", "Sydney", -33.9, 151.2, "drift"),
    ("haedong", "Hanseong", 37.6, 127.0, "bulwark"),
]
DOCTRINES = dict(bulwark="defence +10%, speed -10%", drift="speed +10%, units 10% cheaper, defence -5%", ember="attack +10%, units 5% dearer",
                 levy="units need 20% less manpower, attack -5%", guard="new units start with +15 experience, units 10% dearer")
HARSH_COST = 6          # extra move-hours in desert and tundra; supplies also arrive at half speed there
AMPHIB = 0.7            # attack multiplier when firing across a sea link (strait or sea lane)
DMG_K = 0.10            # battle damage scale per hour
RETREAT_AT = 20         # strength below which a unit breaks off
REINFORCE = 0.25        # strength regained per hour in supplied home territory (uses manpower)
ATTRITION = 0.30        # strength lost per hour when out of supply
UNSUPPLIED_MULT = 0.7   # attack/defence when out of supply
SKIRMISH = 0.2          # share of attack power exchanged automatically across every contact border, each hour
UPHILL = 0.90; DOWNHILL = 1.08; FLANK = 0.10      # attack multiplier PER LEVEL of height difference (4 levels, 0..3)
# --- preparing an offensive -------------------------------------------------------------------------------
STOCK_CAP = 660; STOCK_CAP_CITY = 1320      # supplies a province can hold
STOCK_FLOW = 10.0; STOCK_HOP = 0.2          # hourly inflow = FLOW / (1 + HOP * provinces from the capital)
USE_IDLE = 0.02; USE_CONTACT = 0.04; USE_DEFEND = 0.20; USE_ASSAULT = 0.50     # supplies a unit burns per hour
DRY_MULT = 0.5                             # attack power when the province's stock is empty
RDY_REST = 1.0; RDY_CONTACT = 0.8; RDY_MOVE = -0.5; RDY_ASSAULT = (-3.5 if __import__('os').environ.get('RL_WW', '1') == '1' else -1.5); RDY_DEFEND = -0.6   # readiness change per hour
RDY_ATK = 0.6; RDY_DFN = 0.3               # attack = x(1-RDY_ATK + RDY_ATK*rdy/100); defence likewise with RDY_DFN
RDY_NEW = 50                               # readiness of a freshly raised unit
PLAN_RATE = 1.0; PLAN_MAX = 50; PLAN_MAX_EXACT = 75; PLAN_DECAY = 1.0   # prepared attack: +% per hour waiting, cap, cap with exact intel, loss per hour attacking
FORT_MAX = 3            # fort levels: trench, bunker line, fortress
FORT_DFN = 0.25         # each level: defenders take 1/(1+0.25*L) damage (less the attacker's pierce) ...
FORT_FIRE = 0.10        # ... and return +10% fire per level
FORT_HOURS = 150        # unit-hours (dig 1.0) for level 1; level L costs L times that
XP_NEW = dict(mil=0)    # experience of a freshly raised unit (default 10)
FORT_NAMES = ("none", "trench", "bunkers", "fortress")


GENERIC = dict(inf="Infantry", mil="Militia", mtn="Mountain Troops", mot="Motorised", arm="Armour", art="Artillery", eng="Engineers", rec="Scouts",
               cav="Cavalry", grn="Assault Infantry", atg="Anti-tank Guns", mec="Mechanised Infantry", hvt="Heavy Armour", rkt="Rocket Artillery",
               shp="Warship", sub="Submarine", cvn="Carrier", ftr="Fighter", bmr="Bomber")
for _w in WORLD:
    FACTIONS[_w[0]] = dict(blurb="%s (capital %s): %s." % (_w[0].capitalize(), _w[1], DOCTRINES[_w[4]]), names=GENERIC, doctrine=_w[4])
FACTIONS["aurum"]["doctrine"] = "bulwark"; FACTIONS["sable"]["doctrine"] = "drift"; FACTIONS["cinder"]["doctrine"] = "ember"


def stats_for(faction):
    out = {}; fname = faction; faction = FACTIONS[faction]["doctrine"]
    for code, base in UNITS.items():
        s = dict(base); s["code"] = code; s["xp0"] = XP_NEW.get(code, 10)
        if faction == "levy": s["mp"] = int(round(s["mp"] * 0.8)); s["atk"] = round(s["atk"] * 0.95, 1)
        elif faction == "guard": s["xp0"] += 15; s["cost"] = int(round(s["cost"] * 1.1))
        if faction == "bulwark":
            s["dfn"] = round(s["dfn"] * 1.1, 1); s["spd"] = round(s["spd"] * 0.9, 2)
        elif faction == "drift":
            s["spd"] = round(s["spd"] * 1.1, 2); s["cost"] = int(round(s["cost"] * 0.9)); s["dfn"] = round(s["dfn"] * 0.95, 1)
        elif faction == "ember":
            s["atk"] = round(s["atk"] * 1.1, 1); s["cost"] = int(round(s["cost"] * 1.05))
        s["cost"] = max(1, int(round(s["cost"] * UNIT_SCALE))); s["mp"] = max(1, int(round(s["mp"] * UNIT_SCALE))); s["upkeep"] = round(s["upkeep"] * UNIT_SCALE, 3)
        for k in ("steel", "oil", "rare"): s[k] = int(round(s[k] * UNIT_SCALE)) if s[k] else 0
        s["range"] = RANGE[code]; s["fuel"] = FUEL.get(code, 0.0); s["gen"] = 0
        s["name"] = FACTIONS[fname]["names"].get(code, GENERIC[code])
        out[code] = s
    return out

# Combat frontage (force-to-space): only so many units can fight across one border at once. Per attack direction the
# FRONTAGE[target terrain] strongest units fight at full weight, the rest only as SUPPORT. Artillery fires over
# the line and is never crowded out. Defenders get the same width per attacked direction plus FRONT_DEPTH.
FRONTAGE = {"plain": 5, "forest": 4, "hill": 3, "mountain": 2}
SUPPORT = 0.25
FRONT_DEPTH = 2

# ---- unit-level movement and fire (v3). Distances are in map cells; neighbouring key points are about SPAN apart.
RANGE = dict(inf=3.0, mil=2.5, mtn=3.0, mot=3.0, arm=3.5, art=9.0, eng=2.5, rec=3.0, cav=2.5, grn=3.0, atg=4.0, mec=3.0, hvt=3.5, rkt=10.0, shp=6.0, sub=3.0, cvn=10.0, ftr=4.0, bmr=4.0)    # firing range of each unit type
SPAN = 5.7              # a unit crosses SPAN cells in the province's move-cost hours
SLOT = 0.45             # spacing of units formed up around a point (cells): big groups take up real room
CAP_R = 1.5             # a unit this close to a province's key point holds it...
TARGETS = 3             # a unit splits its fire over at most this many nearest enemies
HOLD_FIRE = 0.8         # a unit standing its ground fires with max(atk, HOLD_FIRE * dfn)

# ---- the state of each unit (v4). Real armies are not interchangeable counters: the same battalion fights very
# differently green or seasoned, rested or worn, steady or shaken, free or pinned down.
# experience 0-100 (green < 20 <= trained < 40 <= regular < 60 <= veteran < 80 <= elite)
XP_LEVELS = ("green", "trained", "regular", "veteran", "elite")
XP_ATK0 = 0.85; XP_ATK = 0.35           # fire power x(0.85 + 0.35*xp/100): green 0.85 ... elite 1.20
XP_DFN0 = 0.90; XP_DFN = 0.30           # damage taken divided by (0.90 + 0.30*xp/100)
XP_ASSAULT = 0.12; XP_DEFEND = 0.08     # gained per hour of firing (x(1.2 - xp/100): slower near the top)
XP_KILL = 3.0                           # destroying an enemy unit
XP_TRAIN = 0.02; XP_TRAIN_CAP = 30      # drill while resting at home: slow, and only up to 'trained'
XP_REPL = 10                            # experience of replacements: refilling a mauled unit dilutes what it learned
# morale 0-100
MOR_NEW = 70
MOR_DMG = 0.6                           # lost per point of strength lost ...
MOR_VET = 0.4                           # ... less for experienced units: x(1 - 0.4*xp/100)
MOR_SHOCK = 3.0                         # a friendly unit destroyed in the same province
MOR_BREAK = 15; MOR_SHAKEN = 35         # below BREAK the unit runs even if it still has men
MOR_RALLY = 25                          # a routed unit that reaches the rear pulls itself together to at least this
MOR_SURRENDER = 8                       # surrounded, unsupplied and below this: it surrenders
MOR_REST = 0.5; MOR_CONTACT = 0.1       # recovered per hour resting / in contact but not under fire
MOR_CUT = (1.2 if __import__('os').environ.get('RL_WW', '1') == '1' else 0.4); MOR_DRY = 0.2            # lost per hour cut off from supply / with the depot empty
MOR_KILL = 4.0; MOR_WIN = 5.0           # destroying an enemy unit; taking a province from an enemy
MOR_ATK = 0.25                          # fire power x(0.75 + 0.25*morale/100)
# suppression 0-100: incoming fire pins a unit down
SUP_K = 8.0; SUP_ART = 2.5              # gained per point of damage taken (artillery x2.5)
SUP_DECAY = 0.5                         # halves every hour
SUP_FIRE = 0.5                          # fire power x(1 - 0.5*suppression/100)
# formation experience 0-100 per named group (Player.fxp): units that keep fighting side by side
FORM_MIN = 3                            # at least this many of the group in the same province to count as fighting together
FORM_GAIN = 0.06                        # per hour in which the formation fights (full rate from 10 firing units)
FORM_ATK = 0.15                         # fire power x(1 + 0.15*fxp/100)
FORM_MOR = 0.3                          # morale loss x(1 - 0.3*fxp/100)
# ---- scale: one unit is a small element, so armies are large
UNIT_SCALE = 0.3                        # cost, manpower and upkeep of every unit are multiplied by this
BUCKET = 5.0                            # spatial hash cell (map cells)
SLICES = 8                              # calm units are updated every SLICES hours, for SLICES hours at once

# re-equipping a unit in the field to its type's current model: share of the unit's price (res and special resources), and the readiness lost while it retrains
REFIT_COST = 0.35
REFIT_RDY = 30
DISBAND_MP = 0.5                    # share of a unit's manpower (scaled by its strength) that goes back to the pool when it is disbanded

# diplomacy (mechanics only; what to offer, accept or break is each faction's business)
GIVE = ("res", "mp", "steel", "oil", "rare", "coal", "rubber")     # what can change hands in a gift or a trade
PACT_NOTICE = 24        # hours between breaking a pact and the first shot
OFFER_HOURS = 72        # an unanswered offer lapses
OFFERS_OPEN = 3         # open offers per pair, per sender
MAIL_LEN = 300; MAIL_KEEP = 40; MAIL_PER_DAY = 4

# v6, from how real fronts behave (see README "역사에서 가져온 것")
MOR_FLANK = 6.0         # morale lost by units next to a province their side has just lost: an open flank unsettles the neighbours
LOOT_MP = 0.25          # share of a fallen faction's manpower pool the victor can press into service (its res and stockpiles go over whole)
RESTORE_MAX = 40; RESTORE_RES = 300.0; RESTORE_MP = 20.0   # v18 (Game.restore): most provinces a restored realm takes at once (its homeland of the year 0); res per age it is in, and manpower per province, it starts again with
PACT_MAX = 0            # 0 = no upper limit: how long a pact runs is for the two factions to decide (0 hours in an offer = until broken)
PACT_RENEW = 96
PACT_YEARS = 30.0       # v18: a pact or alliance runs at most this many years and must then be made again (it can be re-offered in its last PACT_RENEW hours). Treaties bound the rulers who swore them, not their heirs, and few outlived a generation: the Thirty Years' Peace of Athens and Sparta (446 BC) held 15 years, the 'Eternal Peace' of Rome and Persia (532) eight, and of the alliances of 1816-1989 the median ran about a decade and a third ended by one side breaking it (Bennett 1997, 'Testing alternative models of alliance duration'; Leeds & Savun 2007, 'Terminating alliances')
FLANK_COVER = (0.65, 0.4)   # share of terrain and fort cover that still counts when a province is assaulted from 2 / 3+ directions

# v7: where a faction keeps its treasury and where its supply starts is its own choice (depots); the physical limits are below
DEPOT_COST = 150        # res to set up a depot in a province of yours
DEPOT_HOURS = 48        # hours until it works
DEPOT_SHIFT = 0.02      # share of the whole treasury that can be carried between depots per hour
HUB_LOAD = 30.0; HUB_LOAD_CITY = 60.0     # what one depot can push out at full rate: the sum over the provinces it serves of 1/(1 + STOCK_HOP x steps); beyond that all get proportionally less

# v8: engines need fuel. Oil burned per day by every unit of these types (already x UNIT_SCALE); with the oil stock at zero they
# fire at FUEL_OUT of their power and do not regain readiness.
FUEL = dict(mot=0.02, arm=0.05, mec=0.04, hvt=0.07, rkt=0.03, shp=0.08, sub=0.04, cvn=0.12, ftr=0.06, bmr=0.09)
FUEL_OUT = 0.6
DEAL_MAX = 6            # standing deliveries a faction can have running with one other faction
TRUCE_HOURS = 48        # when land changes hands by agreement, the two sides do not fight for this long (time to march out)

# v8 environment. A year is 4 x SEASON_DAYS days and a war starts in spring; south of the equator the seasons are reversed.
SEASON_DAYS = 24
SEASONS = ("spring", "summer", "autumn", "winter")
COLD_LAT = 36.0         # beyond this latitude the land freezes in winter; tundra is frozen in every season but summer; high mountains (elev 3) beyond 25 freeze in winter
COLD_MOVE = 1.5         # move-hours multiplier on frozen ground
COLD_FLOW = 0.6         # supplies arriving in a frozen province
FROST = 0.12            # strength lost per hour by a unit on frozen ground that is not its own supplied land ...
HARDY = 0.35            # ... times this for factions whose capital lies beyond HARDY_LAT (they know winter)
HARDY_LAT = 50.0
JUNGLE_LAT = 15.0       # forest within this latitude is jungle
FEVER = 0.06            # strength lost per hour in jungle by units of factions from outside the tropics (capital beyond TROPIC_LAT) off their own supplied land; divided by the medicine multiplier
TROPIC_LAT = 23.5
SEA_HOPS = 4            # a sea link counts as this many steps for supply (shipping), and supplies do not cross it at all into a frozen harbour


# ---- economy (v9): cities grow, wealth follows how developed and how well connected a region is -------------------------
DEV_MAX = 6.0; INFRA_MAX = 3.0
DEV_AGE = (3.0, 3.0, 4.0, 5.0, 6.0, 6.0, 6.0); INFRA_AGE = (1.0, 1.0, 2.0, 3.0, 3.0, 3.0, 3.0)   # v16: the highest level a faction of each age can build (what stands is kept)
DEV_COST = 50; DEV_NEED = ("coal", 8); DEV_HOURS = 72       # one more level of development: cost and need are multiplied by the level being built
INFRA_COST = 30; INFRA_NEED = ("steel", 6); INFRA_HOURS = 48  # one more level of roads and rail, likewise
DEV_START_CITY = 1.0; DEV_START_CAPITAL = 2.0
DEV_Y = 0.30; DEV_FLAT = 0.8; DEV_MP = 0.15                 # yield = (base * (1 + DEV_Y * d) + DEV_FLAT * d) * agglomeration; manpower * (1 + DEV_MP * d)
DEV_ROOM = 2.0; DEV_ROOM_INFRA = 1.5; DEV_ROOM_RURAL = -1.0  # development a province can carry before it chokes: ROOM + ROOM_INFRA * infrastructure (a non-city has ROOM_RURAL less)
DEV_CHOKE = 0.3                                             # what each level beyond that room is still worth
DEV_PEOPLE = 50.0; DEV_CHOKE_PEOPLE = 0.1                   # v26, a town is its people: a level of development is worth its full yield only where the province has this many thousand people for every level; each level beyond that is still worth DEV_CHOKE_PEOPLE, and development does not grow by itself past it. In the gen 19 review war (year 1216) amazonia had developed 409 of its 575 provinces, about 17,000 people each, and drew 29% of the world's income with 3% of its people, while hindustan and zhongyuan with 54% of mankind drew 16%. Sources: Maddison 2007 (Contours of the World Economy) - income a head in the year 1000 lay between about 400 and 650 dollars of 1990 in every region, so a region's share of world income followed its share of people (India 28%, China 22%, all of Latin America under 4%); Bairoch 1988 (Cities and Economic Development) - before 1800 about a tenth of the people lived in towns, so a town of 5,000 stood on the surplus of some 50,000
AGG = 0.18                                                  # agglomeration = 1 + AGG * ln(1 + market)
LINK = 0.15; LINK_INFRA = 0.25                              # how much of a neighbour's development counts towards your market: LINK + LINK_INFRA * min(infrastructure of the two)
DEV_KEEP = 0.12; INFRA_KEEP = 0.15                          # res a day: DEV_KEEP * d^2 per province, INFRA_KEEP per infrastructure level
DEV_GROW = 0.02                                             # organic growth a day = DEV_GROW * (agglomeration - 1) * free room share
DEV_DECAY = 0.01                                            # lost a day when the upkeep cannot be paid
DEV_SACK = 0.6; INFRA_SACK = 0.75                           # what is left after a province is taken by force
DEV_BATTLE = 0.004                                          # development lost per hour while a battle is fought in the province
INFRA_MOVE = 0.2; INFRA_HOP = 0.5; INFRA_HUB = 0.25         # movement cost / (1 + MOVE * L); supply distance of a province / (1 + HOP * L); depot capacity * (1 + HUB * L)

# --- v10: great rivers (world map). A border a river runs through is a river border (Prov.river)
RIVER_ATK = 0.65        # fire of an ADVANCING unit at targets on the far bank (an opposed crossing); units holding their bank fire normally
RIVER_MOVE = 0.45       # speed of a unit on its way to the far bank (finding boats, building bridges)
RIVER_BRIDGE = 1        # infrastructure level on both banks, both yours, at which your own units cross at normal speed (bridges; blown when a bank is lost)
RDY_MARCH = -0.15       # readiness per hour marching through your own supplied land, out of contact (an administrative march); RDY_MOVE applies everywhere else
RDY_RAIL = 0.0          # ... and where that province has infrastructure 1 or more (troops moved by rail arrive fresh)
FORT_DECAY = 0.08       # fort levels lost per day in a province where no unit of its owner stands (unmanned works fall in)

# ---- v11: sea and air
SEA_COST = 9.0            # move cost of a sea zone (hours for speed 1; a zone is about 26 cells across)
AIR_COST = 6.0            # the same for aircraft, over any ground
EMBARK = 10.0             # extra hours to load troops on ships / land them
SEA_SUPPLY_HOP = 2.0      # a sea zone counts as this many steps for supply carried by ship
SEA_IDLE = 0.2            # troops lying idle at sea after their stores are gone lose this share of the out-of-supply rate
SEA_TRADE = (0.3, 0.5, 0.9, 1.2, 1.2, 1.2, 1.2)   # res yield added to coastal provinces on open water, by the owner's age, when it reaches SEA_TRADE_PORTS harbour cities and pirates take nothing.
# v17b: raised from (0.15 .. 0.4), under which the sea was 4% of the world's income and nobody built a fleet. The states that lived by the sea drew a quarter and more of what they had from it:
# Holland's trade and shipping about 30% of its income around 1650 (de Vries & van der Woude 1997), customs a quarter to a third of British tax revenue through the 18th century (O'Brien 1988),
# and the Atlantic ports grew several times faster than inland towns after 1500 (Acemoglu, Johnson & Robinson 2005). A coast that is 35% of a realm earns it about a quarter more at the full rate.
SEA_TRADE_PORTS = 12      # harbour cities within reach for the full rate (the rate follows the square root of the share reached)
SEA_PIRACY = 0.25         # share of sea trade that reaches home with no warship at all; SEA_GUARD harbour cities are kept safe by each warship. v17b: was 0.5. Unguarded trade did not half survive:
# the Cilician pirates all but stopped Rome's grain until Pompey's fleet of 67 BC (Plutarch, Pompey 24-28; de Souza 1999), the wokou emptied the Ming coast (So 1975), and the Barbary corsairs took those who paid no navy or tribute (Earle 1970).
SEA_GUARD = 2.0
SEA_UNESCORTED = 0.15     # v17: strength lost per hour by troops on transports in a sea zone that does not touch their own supplied coast and holds no warship of their own. Troop fleets without escort were scattered or taken as a matter of course: the Mongol fleets of 1274 and 1281, the Armada of 1588 (about a third of its ships), Barbary corsairs taking transports through the 1600s-1700s; from the Spanish flota (1560s) to the convoys of 1917 and 1941 the answer was always the escorted convoy (Rodger, The Safeguard of the Sea, 1997; Parker, The Grand Strategy of Philip II, 1998). A crossing of eight zones costs unescorted troops roughly a tenth to a third of their strength, by the speed of their ships
AT_SEA_DFN = 0.25         # troops on transports: helpless (cannot fire, this share of their defence)
WAR_HOURS = 720           # two factions count as at war for this long after the last real attack, strike or declaration between them
AIR_BURN = 4.0            # readiness an aircraft burns per hour away from its base (it turns back at AIR_HOME)
AIR_REST = 5.0            # readiness regained per hour on the ground at its base
AIR_HOME = 35
STRIKE = dict(res=260, oil=40, rare=12)      # one long-range missile
STRIKE_HOURS = 6; STRIKE_DMG = 22.0          # hours of flight; strength taken from every unit in the province (forts halve it)

# --- roads and railways: links between two neighbouring provinces (v13) ---
ROAD_COST = 12; ROAD_HOURS = 36                              # res per stretch (x the ground's movement cost, x LINK_RIVER across a river: a bridge)
RAIL_COST = 40; RAIL_NEED = ("steel", 8); RAIL_HOURS = 72    # likewise; a railway replaces the road on that stretch
LINK_RIVER = 2.0; LINK_GROUND = 16.0                         # prices are for open plain (movement cost 16); other ground costs in proportion (mountain about x2.75)
ROAD_KEEP = 0.03; RAIL_KEEP = 0.10                           # res a day per stretch
ROAD_MOVE = 1.5; RAIL_MOVE = 4.0                             # land units move this much faster along the stretch (rail: only its owner's and access partners' units, out of contact)
ROAD_HOP = 0.6; RAIL_HOP = 0.3                               # a supply step along the stretch counts this much
LINK_ROAD = 0.10; LINK_RAIL = 0.25                           # added to how much of the neighbour's development counts towards your market
LINK_NEED = dict(road="roads", rail="railways")              # the discovery each kind needs (on maps with the tree)

# --- local peoples: land no faction owns is not empty (v14) ---
LOCAL_BASE = 2.0; LOCAL_CITY = 4.0; LOCAL_HARSH = 0.5        # militia a free province can call out, in units' worth (x100 strength): base, more around a city, x this in desert / tundra / jungle
LOCAL_SPREAD = (0.6, 1.4)                                    # drawn per province and war
LOCAL_ATK = 8.0; LOCAL_DFN = 12.0                            # per 100 strength, x the nominal power of the locals' age, defence also x terrain cover
LOCAL_LAG = 2                                                # the locals' weapons are this many ages behind the median faction (never before ancient)
LOCAL_JOIN = 240.0                                           # years for a free province to join a neighbouring faction of the locals' own age; / (1 + ages that faction is ahead)^2
LOCAL_JOIN_SHARE = 0.5                                       # pull = this + (1 - this) x the share of the province's land neighbours the faction owns
LOCAL_CUT = 30.0                                             # years an ungarrisoned province stays yours while cut off from all your depots; then it goes to the neighbour holding most land around it, or to its own people
LOCAL_HEAL = 0.04                                            # share of their full strength they regain a day when no intruder stands on their land

# ---- v15: people ----
POP_WORLD0 = 225800.0                                        # people in the world in the year 1, in thousands (Maddison)
# People by region in the year 1 and in 2000, thousands: Maddison, "Statistics on World Population, GDP and Per Capita GDP, 1-2008 AD" (2010), regional and
# country rows as tabled in Wikipedia "Estimates of historical world population". The year 1 gives where people live at the start; the year 2000 gives what
# each land has shown it can carry with modern knowledge. Regions are (name, test on lat/lon) and the first that fits wins; Maddison's rows are grouped to them
# (Europe = Western + Eastern less the former USSR; inner Asia = former USSR + Mongolia; South-East Asia and "rest" share his unlisted "other Asia").
POP_REGIONS = (
    ("japan",        lambda la, lo: 129.5 <= lo <= 146 and 30 <= la <= 46,                                     3000.0,  126800.0),
    ("korea",        lambda la, lo: 124 <= lo < 129.5 and 33 <= la <= 43,                                      1600.0,   69000.0),
    ("india",        lambda la, lo: 66 <= lo <= 92.5 and 5 <= la < 35,                                        75000.0, 1320000.0),
    ("se_asia",      lambda la, lo: 92.5 < lo <= 155 and -11 <= la < 23 and not (lo > 105 and la > 18),       14000.0,  520000.0),
    ("china",        lambda la, lo: 73 <= lo <= 135 and 18 <= la <= 54 and not (la > 42 and lo < 120),        59600.0, 1258700.0),
    ("europe",       lambda la, lo: -11 <= lo < 27 and 35 <= la <= 72,                                        29600.0,  509000.0),
    ("inner_asia",   lambda la, lo: (lo >= 27 and la >= 45) or (46 <= lo <= 120 and la >= 36 and not (lo < 63 and la < 40)),  4700.0,  291100.0),
    ("mideast",      lambda la, lo: -18 <= lo <= 63 and ((la >= 18 and la < 45) or (lo >= 42 and la >= 12)),  21700.0,  375700.0),
    ("africa",       lambda la, lo: -18 <= lo <= 52 and la < 18,                                               8300.0,  652500.0),
    ("latin",        lambda la, lo: lo < -30 and la < 32,                                                      5600.0,  512700.0),
    ("north_am",     lambda la, lo: lo < -30,                                                                   800.0,  313000.0),
    ("oceania",      lambda la, lo: lo > 110 and la < -10,                                                      400.0,   22700.0),
    ("rest",         lambda la, lo: True,                                                                      1500.0,   76700.0))
POP_FULL = 14.0                                              # the year-2000 people of a land are its year-0 room x this (= all the discoveries in POP_CAP_TECH together)
POP_KEEP = 1.1                                               # land that fed its people in the year 1 still feeds this multiple of them, whatever else
POP_LAND = 0.4; POP_Y = 0.25; POP_CITY = 3.0; POP_HARSH = 0.3 # a province's share within its region: (this + manpower yield + this x res yield) x city x desert/tundra x fertility
POP_ROOM0 = 1.0                                              # what the land can feed with the knowledge of the year 0, as a multiple of its room (see POP_FULL)
# Growth and room are set so that a world where everyone has each discovery at about its real date follows Maddison's world totals:
# 281M in 1000 (real 267), 401M in 1500 (438), 623M in 1700 (603), 1,013M in 1820 (1,042), 1,618M in 1900 (1,547), 2,550M in 1950 (2,518), 5,931M in 2000 (6,048).
POP_R = 0.0004                                               # growth per year when there is room (logistic); discoveries add to it (world: under 0.1% a year before 1500, 0.5% in the 1800s, 1.9% at the peak 1950-75)
POP_R_TECH = dict(crop_rotation=0.0012, navigation=0.002, banking=0.0015, steam_power=0.002, vaccination=0.002, sanitation=0.003, fertiliser=0.008, antibiotics=0.018)
POP_CAP_TECH = dict(irrigation=1.15, crop_rotation=1.5, navigation=1.5, steam_power=1.8, fertiliser=1.6, green_revolution=2.0)      # what the land can feed, multiplied (navigation: the crops of the other hemisphere)
# v22: banking was 0.006 and with it the world grew 0.76% a year from the 1300s: 680 M in 1500 and 1,122 M in 1700 against Maddison's 438 and 603 (game 6 of the ten-game series; 97% of the world's people lived under banking by 1500). Maddison 2010: world growth 0.10% a year 1000-1500, 0.16% 1500-1700, 0.46% 1700-1820; crop rotation and banking together now give 0.31%
POP_SEEP = 3.0                                               # v17: crops, vaccines, clean water and fertiliser travel as PRACTICE, faster than the science behind them and with no regard to a people's own age: the discoveries above reach every faction that has met a holder at this multiple of the ordinary seepage, and then count for its people only (not as a discovery). Sources: Preston 1975 (Population Studies 29) - most of the fall in deaths of the 1930s-60s came from imported health techniques, whatever the income of the country; Crosby 1972 and Nunn & Qian 2011 (QJE) - maize and the potato fed the Old World within two centuries of 1492
POP_OWN = dict(navigation=200.0, steam_power=30.0, vaccination=40.0, sanitation=100.0, fertiliser=15.0, antibiotics=5.0, green_revolution=20.0)   # v17: and a people works these out for itself, this many years after its faction has entered the discovery's age, whether or not its scholars are set to it (then it counts for the people only, as above). The years are the real lag from the start of the age (ages.YEARS: gunpowder 1300, industrial 1760, great-war 1900, modern 1945): the American crops in the Old World's fields by about 1500-1600 (Nunn & Qian 2011); steam in the mills by the 1790s; Jenner's vaccine 1796, common by 1800-10; sewers and clean water in the large towns 1850-70 (Szreter 1988); Haber-Bosch ammonia 1913; penicillin in mass use 1945-50; the new wheats and rices 1965 (Evenson & Gollin 2003, Science 300). None of these was a ruler's research programme
# v31, the works of the land: what steam, fertiliser and the green revolution let a land feed reaches a province only as far as roads and
# railways carry coal, fertiliser and grain to it. A province with no infrastructure gets WORKS_MIN of that gain, one with infrastructure
# WORKS_FULL or more gets all of it. So land taken from a realm that never built keeps the old ceiling until its new ruler builds there.
# (Donaldson 2018, "Railroads of the Raj": districts reached by rail gained real income, those off the line did not; O'Brien 1977 on
# transport and European industrialisation.) RL_WORKS=0 gives the rule before v31.
WORKS = __import__('os').environ.get('RL_WORKS', '1') == '1'
WORKS_TECH = ("steam_power", "fertiliser", "green_revolution"); WORKS_MIN = 0.3; WORKS_FULL = 2.0
# v32, the people build: roads, canals and railways were mostly not a ruler's order. Britain's railways were private money: about
# 250 million pounds by 1850, close to half of a year's national income, most of the network inside some forty years (Odlyzko, "Collective
# hallucinations and inefficient markets: the British Railway Mania of the 1840s"); domestic investment was near 10% of income by the 1860s
# (Broadberry and de Pleijt, "Capital and economic growth in Britain, 1270-1870"). So in a province that is supplied, at peace and below
# the level its ruler's age can build, infrastructure rises by itself: one level in WORKS_OWN_YEARS x that level, in proportion to how
# far the land is one with the realm (integration), and only up to the level whose upkeep is WORKS_OWN_SHARE of what the province yields
# (poor, empty land gets no railway of its own accord). An order to build still does it in days, anywhere. RL_WORKS_OWN=0: off.
WORKS_OWN = __import__('os').environ.get('RL_WORKS_OWN', '1') == '1'; WORKS_OWN_YEARS = 40.0; WORKS_OWN_SHARE = 0.10
POP_DEV_CAP = 0.25                                           # each level of development lets the province feed this much more (trade brings food)
POP_DEV_DROP = 0.12                                          # ... and lowers its birth rate: rate / (1 + this x level)
POP_FALL = 0.02                                              # share of the people above what the land can feed that is lost per year
POP_BATTLE = 0.006                                           # share of a province's people lost per day of fighting in it
POP_BATTLE_YEAR = 0.03                                       # ... but never more than this share for a YEAR of fighting there (2026-12-18). On the month calendar a day of the 20th century is a month, so 0.6% a day was 7% a year, and with 81 provinces in battle at once the people of the world stood at 0.4 of the real figure in 1933 in the gen 19 review war. Poland lost about 17% of its people in the six years 1939-45 (3% a year), the German lands a fifth to a third in the thirty years 1618-48 (about 1% a year)
POP_SACK = 0.05                                              # ... when it is taken by force from another faction
POP_REVOLT = 0.01                                            # ... and in a rising (2026-12-17: was 0.05. With v25 land stays foreign for generations and rises often: in the gen 19 review war there were 2,201 risings by 1872, 796 of them against germania in India, the people of the world stood still at 0.98 thousand million from 1816 to 1872 and India's fell by half a percent a year. The Indian Rebellion of 1857-58, among the bloodiest risings on record, cost by most estimates between 100,000 and 800,000 lives of about 230 million, well under one percent)
POP_EXP_Y = 0.12; POP_EXP_MP = 0.30                          # yields follow (people now / people in the year 0) ^ these
POP_ABS = 0.5; POP_ABS_MIN = 0.1                              # v27, a ruler draws on people, not on acres: what a province yields in res and in manpower is multiplied by (its people / the mean people of a land province in the world now) ^ POP_ABS, never below POP_ABS_MIN. The mean moves with the world, so the world's income is shared out anew and not raised. Until now a province yielded by its land alone: in the gen 19 review war (year 1758) zhongyuan drew 5.6 res from a province of 943,000 people and amazonia 4.6 from one of 35,000, so amazonia had 22% of the world's income with 3% of its people. Sources: Maddison 2007 (Contours of the World Economy) - output followed heads before 1800, income a head between about 400 and 650 dollars of 1990 everywhere in the year 1000; and for the exponent below 1, that a state's revenue grew less than in step with its people: Karaman and Pamuk 2013 (Different Paths to the Modern State in Europe) and Ma and Rubin 2019 (The Paradox of Power) - Qing China, the most populous realm, took about 1 to 2% of its output in tax, a fraction of what the smaller European states took a head
# how thickly the land was peopled in the old world (McEvedy & Jones, Atlas of World Population History): 1.0 = ordinary farmland. The great river plains and
# terraced lands fed several times as many; the cold forests and steppes, the prairies, pampas and bush fed few until the steel plough, the railway and the tractor opened them.
FERT_Y = 0.6; FERT_MP = 0.8; FERT_LOCAL = 0.7                # res yield, manpower yield and the locals' militia follow (fertility) ^ these
FERT_OPEN = (0.0, 0.0, 0.1, 0.5, 0.8, 1.0, 1.0)              # share of the gap to ordinary farmland that thin land (fertility < 1) has closed, by its owner's age
# v16 the open market: the long-distance trade in strategic goods (caravans, the Indian Ocean, the Hanse, later the commodity exchanges). Anyone who has met
# another faction can sell what it has too much of and buy what others have sold; nothing is made from nothing, so the market holds only what was brought to it.
MARKET_BASE = 6.0       # res per unit when the market holds MARKET_DEPTH of the good
MARKET_DEPTH = 2000.0   # the price is base x 2 x depth / (stock + depth): twice the base when the market is empty, falling as it fills ...
MARKET_MIN = 0.25       # ... but never below this share of the base
MARKET_CUT = 0.10       # the merchants' share: a seller gets the price less this, a buyer pays it more this
FRONT_WAR = 3.0; FRONT_PACT = 0.3                            # v16 baseline of the 'front' order: weight of a border with a faction you are at war with / have a pact with (a commander can set its own)
START_PROVS = 40                                             # every faction starts with the same number of provinces around its capital; what the land is worth differs
POP_LOCAL_CAP = (1.0, 1.3, 1.5, 2.0, 3.0, 5.0, 7.0)          # what free peoples' land feeds, by their age
POP_LOCAL_R = (0.0004, 0.0016, 0.005, 0.009, 0.012, 0.019, 0.019)   # 2026-12-18: growth a year of free peoples by their age (it was POP_R, 0.04%, in every age: in the gen 19 review war 720 provinces with 393 million people were free land in 1975, most of it risen from an empire, and stood still). The figures are the rates of the discoveries of each age (POP_R_TECH) up to the world's peak of 1.9% a year in 1950-75
MIGRATE = 0.002                                              # open borders: share of a foreign neighbour province's people that moves in per year, x the room left
HEALTH_R = 0.004; HEALTH_COST = 0.02                         # public health: growth added per year; res per day per million people
POLICY_LOCK = 20; POLICY_PHASE = 15                          # years before the same area can be changed again; years over which a new choice takes effect
# policy areas: (choice, discovery needed or None, effects as multipliers, a word). The first is what everyone starts with.
# v32 (2026-12-21): 'equality' cut growth to 0.6 from the day of public schooling (about 1870), and with most of the world on it the people of
# the gen 23 and 24 wars grew 0.2% a year around 1900. In history births did fall where women went to school, but deaths fell with them and
# growth held: Western Europe grew 0.69% a year in 1820-70, 0.77% in 1870-1913, and only after the pill 0.32% in 1973-98 (Maddison 2001,
# The World Economy, population growth tables). 'births' here is growth, so: a small cut (births) until the faction has BIRTHS_THEN, the full one (births_then) after.
BIRTHS_THEN = "contraception"
POLICIES = dict(
    family=[("custom", None, {}, "families as they have always been"),
            ("natalist", None, dict(births=1.5, res=0.95), "large families are honoured and rewarded: more births, more mouths per worker"),
            ("equality", "public_schooling", dict(births=0.9, births_then=0.6, res=1.12, mp=1.25), "women learn, work and serve like men: at once more workers and recruits, somewhat fewer births, and far fewer once contraception is known"),
            ("planning", "contraception", dict(births=0.3, res=1.10), "small families: few births, more output per head")],
    service=[("standard", None, {}, "the usual levy"),
             ("light", None, dict(mp=0.6, res=1.05, births=1.05), "few are called up"),
             ("mass", None, dict(mp=1.5, res=0.92, births=0.9), "every household gives a man"),
             ("total", "rifling", dict(mp=2.2, res=0.82, births=0.75), "the nation in arms")],
    settle=[("mixed", None, {}, "town and country as they come"),
            ("urban", None, dict(dev_grow=1.5, cap_dev=1.15, city_births=0.6, city_births_clean=0.85), "people are drawn to the towns: towns grow faster and hold more, but towns bury more than they bear until there is sanitation"),
            ("rural", None, dict(dev_grow=0.6, cap_rural=1.15, births=1.1), "people are kept on the land")],
    borders=[("closed", None, {}, "strangers stay out"),
             ("open", None, dict(integ=0.8), "people from crowded land next door may settle where you have room; new land takes longer to become yours")],
    health=[("none", None, {}, "the sick look after themselves"),
            ("public", "sanitation", {}, "sewers, clinics and midwives paid from the treasury")],
    rule=[("direct", None, {}, "your own officials everywhere"),
          ("autonomy", None, dict(unrest=0.4, integ=0.5), "new land keeps its own rulers and pays tribute: calm, but it yields less until integrated and integrates slowly"),
          ("assimilate", None, dict(unrest=1.5, integ=1.6), "your law, tongue and settlers are pressed on new land: it becomes yours faster and resents it meanwhile")],
    succession=[("elective", None, {}, "the great men choose the next ruler from the ruling house (reigns about 12 years; about half end in a fight over the throne)"),
                ("seniority", None, {}, "the eldest man of the house inherits (reigns about 9 years; most end in a fight over the throne)"),
                ("primogeniture", None, {}, "the eldest child inherits (reigns about 22 years; about one in six ends in a fight over the throne)")],
    stores=[("none", None, {}, "the harvest is left to the market and the landlords"),
            ("granaries", None, dict(res=0.97), "the state keeps grain stores against bad years: far fewer die in a famine, a little of the yield goes to the stores")])
POP_FX = dict(irrig="", sanit="towns stop being deadlier than the country; health policy 'public' can be chosen", vacc="", fert="", school="family policy 'equality' can be chosen", antib="", green="",
              contra="family policy 'planning' can be chosen")     # (what a discovery does for the people themselves is said by pop_fx below, from the tables)


def pop_fx(t):
    out = []
    if t in POP_CAP_TECH: out.append("the land feeds %d%% more people" % round((POP_CAP_TECH[t] - 1) * 100))
    if t in POP_R_TECH: out.append("people +%.2g%% a year" % (POP_R_TECH[t] * 100))
    return out

# ---- v15: ruling a realm ----
ADMIN = (80, 110, 150, 210, 290, 380, 480)                   # provinces a realm of each age can administer without loss
ADMIN_DEPOT = 10; ADMIN_DEPOT_MAX = 1.0                                             # ... more for every working depot (a seat of government in the provinces)
REACH = (12.0, 14.0, 17.0, 22.0, 30.0, 40.0, 55.0)           # supply distance from the nearest depot at which a province counts as fully remote, by age (roads and rails shorten the distance)
CORR_DIST = 0.30; CORR_OVER = 0.40; CORR_MAX = 0.70          # yield lost: this x remoteness + this x overreach (provinces / administrable - 1), at most
INTEG_TAKEN = 0.1; INTEG_FREE = 0.4; INTEG_BACK = 0.8        # integration of a province when you get it: from another faction / from free people / one that was yours before
INTEG_MIN = 0.25                                             # share of its yield a province with integration 0 gives
INTEG_YEARS = 60.0                                           # years from 0 to full integration when near and not overreached; slower x 1/(1 + overreach), x (1 - remoteness/2); none while fighting there
AUTONOMY_YIELD = 0.5
UNREST_YEARS = 40.0; UNREST_CALM = 10.0; UNREST_REST = 0.5   # years for unrest to fill at pressure 1 with no garrison; years for a garrison to empty it; what a loyal province in a realm within its limits sheds
ASSIM = 1.0             # v22, the few do not absorb the many: land that was another realm's homeland integrates at full speed only while the ruler's own people (its homeland and what is already integrated) are at least this multiple of the not yet integrated homeland people it rules; below that the speed falls in proportion (own / (ASSIM x foreign)). In game 6 of the ten-game series siberia (175,000 people in the year 1) held 53% of mankind by 1900 as fully integrated land. Sources: the Mongol Yuan, about a million rulers over 60-80 million, were driven out in 1368 after 97 years and left no Mongol China; the Manchu took up the language of those they ruled (Elliott 2001, The Manchu Way); the Normans became English and the Franks French; 300 million Indians under some 150,000 British were not made British in 190 years (Lieberman 2003/2009, Strange Parallels, on why only gradual expansion by a larger core made lasting states)
PEOPLES = __import__('os').environ.get('RL_PEOPLES', '2') in ('1', '2')      # v24, every people counts (the rule since 2026-12-17 together with v25; RL_PEOPLES=0 gives the old rule, 1 gives v24 alone). Games 8 and 9 of the ten-game series showed why v22 and v19 did not stop one realm from holding two thirds of mankind: both rules looked only at the 40 provinces each realm began with. The rest of China or India is "free peoples' land" in the game, so its people counted as the conqueror's own from the day they were taken (in game 9 siberia had 3.7 thousand million such people and an assimilation figure of 1.0), and no garrison in proportion to the people was needed there. With v24 (a) every province that was not the ruler's own homeland counts as a foreign people until it is integrated, for D.ASSIM, and (b) the age-of-nations garrison (D.NATION_POP) applies to every such province and follows the troop densities of the record (D.NATION_POP24). Sources for (b): British India about 1880, some 200,000 soldiers including sepoys for 250 million people (0.8 per thousand); Quinlivan 1995 (Parameters 25), 4 to 20 soldiers per thousand inhabitants to hold a country that does not want to be held (Malaya, Northern Ireland, Algeria); Jansen and Osterhammel 2017 (Decolonization) on 1945-75 in Africa and Asia, where no earlier state had to come back for a nation to rise.
NATION_POP24 = (0, 0, 0, 125.0, 60.0, 25.0, 25.0)               # v24: thousand people one unit (a hundred men) holds down, by the ruler's age: 0.8, 1.7 and 4 soldiers per thousand
# v29, the sinews of power: three things had let one realm hold the world (gen 19 results war: germania 94% of the world's people in 2000, upkeep 20% of what it earned, two thirds of its
# income never spent, overreach 0 at 75% of mankind in 1800). (1) FAR_UPKEEP: a unit costs (1 + FAR_UPKEEP x remoteness) times its upkeep, remoteness = steps from the CAPITAL / CAP_REACH of
# the owner's age, at most 1 (depots do not shorten it). Boulding 1962 (the loss-of-strength gradient); Parker 1972, The Army of Flanders and the Spanish Road: Spain's army in the Low Countries
# cost several times one at home and broke the crown's credit in 1557, 1575, 1596, 1607; Brewer 1989, The Sinews of Power: 75-85% of British spending in the 18th century went on the forces and
# war debt. (2) land of another people that is not yet integrated yields INTEG_MIN x (1 - remoteness) of its worth and not a flat INTEG_MIN: distant possessions seldom paid for their own rule
# (Davis & Huttenback 1986, Mammon and the Pursuit of Empire; O'Brien 1988, The Costs and Benefits of British Imperialism). (3) ADMIN_DEPOT_MAX: depots add at most this x the age's own
# number to what a realm can administer (before, a hundred depots let an industrial realm administer 1,200 provinces; the largest empire ever, Britain in 1920, held a quarter of the world's land,
# Taagepera 1997). (4) RESTORE_SEATS: a nation that rises again has this many seats of government (depots) when its land is wide enough and does not fall with one town (Poland 1920, Turkey 1919-22).
FAR_UPKEEP = 2.0; CAP_REACH = (30.0, 35.0, 45.0, 60.0, 80.0, 110.0, 150.0); RESTORE_SEATS = 3; SINEWS = __import__('os').environ.get('RL_SINEWS', '1') == '1'
SEA_STEP_DIST = 0.5; SEA_PORT_DIST = 0.5   # v29: distance by water. A sea zone is about two and a half provinces across and counts as half a land step, and so does going through a harbour: a ton went by sea for about a twentieth of the wagon's price and by river for a fifth (Diocletian's price edict, AD 301; Duncan-Jones 1974), and until the railway that ratio hardly moved (Bairoch 1988: before 1800 carrying grain 100 km overland added about half its price), so Lisbon ruled Goa and London ruled Calcutta more cheaply than Moscow ruled Irkutsk
OCEAN_TRADE = 2.0; OCEAN_TRADE_PORTS = 40   # v29: with ocean-going ships the sea-trade rate is up to this many times SEA_TRADE, following the square root of harbour cities reached / OCEAN_TRADE_PORTS. Customs and excise were 70-80% of the British crown's tax income in the 1700s (Brewer 1989; O'Brien 1988) and exports rose from about 8% of British income in 1700 to about 30% in 1913; the Dutch Republic lived on carrying trade (de Vries & van der Woude 1997; Findlay & O'Rourke 2007, Power and Plenty)
# v30, the charting of the coasts. A faction's map used to grow only where its own land and soldiers looked, so a realm whose ships could reach another
# continent still did not know that the continent was there, and no policy can send troops to land it has never seen. Yet coasts were known from shipping long
# before any army went: the Periplus of the Erythraean Sea (1st century) lists the harbours from Egypt to India, the portolan charts drew the Mediterranean
# and Black Sea coasts from pilots' reckoning by about 1300 (Campbell 1987, "Portolan charts from the late thirteenth century to 1500", History of
# Cartography vol. 1), and within thirty years of 1492 the Atlantic coast of the Americas from Labrador to the Plate stood on the Cantino (1502) and
# Ribeiro (1529) maps, before any conquest inland (Parry 1963, "The Age of Reconnaissance"). So the land provinces on every sea zone a faction's shipping can
# use are charted for it: it knows the land is there and who rules it, as traders would, but it does not see armies there.
CHART = __import__('os').environ.get('RL_CHART', '1') == '1'; CHART_NEWS = 5
PLAGUE = SINEWS; PLAGUE_YEARS = 100.0; PLAGUE_LEFT = 0.15; PLAGUE_LAT = 60.0; PLAGUE_ZONES = (("the Americas", lambda la, lo: lo < -30), ("Oceania", lambda la, lo: lo > 110 and la < -10))
# v29, the great dying. The peoples of the Americas and of Oceania had been apart from the Old World for over ten thousand years and had met none of its crowd diseases (smallpox, measles, influenza, typhus). From the first lasting contact
# (a faction seated outside the zone holding land inside it below PLAGUE_LAT degrees of latitude, or one seated inside holding such land outside) the people of every province of the zone fall to PLAGUE_LEFT of their number over PLAGUE_YEARS
# years: Koch, Brierley, Maslin & Lewis 2019 (Quaternary Science Reviews 207): 60.5 million people in the Americas in 1492, about 90% dead by 1600; Denevan 1992; Crosby 1972 and 1986; Australia 1788-1900 (Smith 1980; Butlin 1983) fell by a like share.
# Contact across the far north did not carry the diseases (the Norse in Greenland and Vinland, the peoples of the Bering Strait): the crowds that keep them alive were not there, hence PLAGUE_LAT.
NATION_HELD = 0.5                                            # v28, no garrison holds a nation for ever: in the age of nations (the ruler industrial or later) a province outside the ruler's old homeland that is not yet integrated grows restless even under its full garrison, at this share of the ungarrisoned pace (about a century to the rising under direct rule, far longer under autonomy, whose unrest factor applies as always). In the gen 19 review war germania held 69% of mankind in 1966 with 513 million unintegrated subjects; the garrisons the age of nations asks for came to 21,000 units and it had 37,000, so a policy that placed them well would have held that empire for good. Sources: Jansen and Osterhammel 2017 (Decolonization) - the empires over foreign nations ended between 1918 and 1975 whatever their garrisons; France kept over 400,000 soldiers in Algeria for nine million Muslims (some 45 per thousand, far above Quinlivan's figures) and left in 1962; Portugal fought in Africa from 1961 to 1974 with most of its army and left; the dominions that were given self-rule stayed far longer
PEOPLES_GEN = __import__('os').environ.get('RL_PEOPLES', '2') == '2'; INTEG_YEARS_PEOPLE = 250.0      # v25, a people is absorbed over generations (the rule since 2026-12-17, RL_PEOPLES=0 or 1 turns it off; the check war on seed 2 without interventions had the largest realm at 29/27/22/27% of mankind in 1500/1800/1900/2000 against 32/51/56/67% in game 8, with 16 realms alive against 11). The v24 check war showed no effect by 1900 (largest realm 60% of mankind against 56% without it): with D.INTEG_YEARS = 60 a realm that grows a little at a time has made each conquest its own people before the next, so the few never face the many and nothing is left unintegrated when the age of nations comes. With v25 land that is not the ruler's homeland takes INTEG_YEARS_PEOPLE years, not 60, to integrate (the other factors are unchanged). Sources: Woolf 1998 (Becoming Roman) - the towns of Gaul took up Latin within about three generations, the countryside spoke Gaulish into the fifth century, 400 years and more after the conquest; Weber 1976 (Peasants into Frenchmen) - the official survey of 1863 found about a quarter of the people of France speaking no French after eight centuries of the kingdom; Ireland was held from 1171 and rose in 1916. 250 years, about ten generations, is a middle figure
# v31, tongue and custom: how long a people takes to be absorbed depends on how far it stands from its ruler. Peoples of one language
# family take CULTURE_YEARS[0] years, peoples of one cultural sphere [1] (the v25 figure), strangers [2]; land of free peoples [1].
# It is never impossible, only slow. (Gaul took about three centuries to speak Latin, Woolf 1998 "Becoming Roman"; Egypt was majority
# Coptic-speaking for three to four centuries after the Arab conquest, Bulliet 1979; the south of China took far longer to become Chinese
# than the north took to absorb its steppe conquerors.) RL_CULTURE=0 gives one figure for every people.
CULTURE_ON = __import__('os').environ.get('RL_CULTURE', '1') == '1'; CULTURE_YEARS = (150.0, 250.0, 400.0)
CULTURE = dict(cascadia=("salish", "america"), laurentia=("algic", "america"), anahuac=("nahua", "america"), granada=("chibcha", "america"), andea=("quechua", "america"),
               amazonia=("tupi", "america"), platina=("tupi", "america"), albion=("germanic", "europe"), germania=("germanic", "europe"), scandia=("germanic", "europe"),
               gallia=("romance", "europe"), iberia=("romance", "europe"), sarmatia=("slavic", "europe"), muscovy=("slavic", "europe"), anatolia=("anatolian", "neareast"),
               persia=("iranian", "neareast"), arabia=("afroasiatic", "neareast"), maghreb=("afroasiatic", "neareast"), nilotica=("afroasiatic", "neareast"),
               abyssinia=("afroasiatic", "africa"), sahelia=("niger", "africa"), kongo=("bantu", "africa"), austral=("bantu", "africa"), hindustan=("indic", "india"),
               turan=("turkic", "steppe"), siberia=("uralic", "steppe"), zhongyuan=("sinitic", "eastasia"), yamato=("japonic", "eastasia"), haedong=("koreanic", "eastasia"),
               nusantara=("austronesian", "pacific"), oceania=("austronesian", "pacific"))


def people_years(ruler, home):
    """Years for the people of faction number `home` (below 0: free peoples) to be absorbed by faction number `ruler`."""
    if not CULTURE_ON or home < 0 or ruler >= len(WORLD) or home >= len(WORLD): return INTEG_YEARS_PEOPLE
    a = CULTURE.get(WORLD[ruler][0]); b = CULTURE.get(WORLD[home][0])
    if a is None or b is None: return INTEG_YEARS_PEOPLE
    return CULTURE_YEARS[0 if a[0] == b[0] else 1 if a[1] == b[1] else 2]
# v33, the weight of the ruled. The gen 24 results war (v32, interventions on) ended with germania ruling 60% of mankind (2,763 of 4,625 million) from 35 home
# provinces: 44% of its subjects lived on land taken from free peoples, 15% in the old land of hindustan, 6% in that of zhongyuan, and only a quarter in land it had
# made its own. Two things let it stand. (1) What a realm can administer was counted in PROVINCES, so the Ganges plain weighed what a stretch of steppe weighs and
# germania sat at overreach 0.7-0.9 for a thousand years. RULED: a province of another people that is not yet integrated now counts as its people / the world's mean
# people per province (never less than 1); your own homeland and integrated land count 1 as before. The empires that held a quarter to a third of mankind did so over
# people they had made their own (Han and Rome about AD 150, Qing about 1800: Scheidel 2009, "Rome and China"; McEvedy & Jones 1978; Maddison 2007); rule of the few
# over many times their number was short (the Mongol khanates broke within a century of the conquest; British India, 300 million under a home people of 40, lasted
# from 1858 to 1947: Taagepera 1979 and 1997; Darwin 2007, "After Tamerlane"). (2) A rising was as weak as the tribe of the year 0: a nation that came back stood up
# ONE militia unit per province whatever its people (hindustan with 380 million came back with about 40 units against 90,000, and fell 41 times). RISE_ARMS: in the
# age of nations (wherever D.NATION_POP24 asks for garrisons by the people) the people in arms are 1 unit for every NATION_POP24 thousand, the same count the ruler
# needed to hold them, up to RISE_MAX units a province (the cap keeps the unit count workable; the Viet Minh fielded over 1% of the people of the north in 1954, the
# Indonesian republic about 0.5% in 1947: Fall 1961; Reid 1974; Clodfelter 2017). Risen land of free peoples calls out the same strength as militia.
# (3) RISE_AS_ONE: the first v33 review war still had germania at 47% of mankind in 1900: a nation came back in the one to nine provinces that had no troops in them
# and was put down within a year or two (hindustan again and again), because its other provinces waited for their own unrest to fill. A nation does not rise a
# district at a time: when a fallen realm comes back by a rising in the age of nations, every province of its old homeland joined to the seat that its ruler has
# not yet integrated rises with it, garrisons and all (the Indian rising of 1857 held the north from Delhi to Bihar within weeks; Spanish America 1810; the
# springtime of 1848; Indonesia 1945; Eastern Europe 1989: Bayly 1988; Lynch 1973; Darwin 2007). Integrated land and land where another army stands do not go.
RULED = __import__('os').environ.get('RL_RULED', '1') == '1'; RISE_MAX = 150; RISE_AS_ONE = RULED
# (4) the second review war showed the rising put down at little cost all the same (germania 54% of mankind in 1916; hindustan rose as one after 1908 and all its 41
# provinces were germania's again by 1916 with unrest near 0): the nation fell as soon as its three seats were taken, its whole army disbanding with them, and land
# taken back began its wait for the next rising from nothing. RISE_SEATS: a nation that rises as one has a seat of government for every RISE_SEATS provinces (never
# fewer than RESTORE_SEATS): its government goes to the hills and the war goes on (Juarez 1863-67; Chongqing 1938-45; the Viet Minh 1946-54). RETAKE_UNREST: in the
# age of nations a province taken from its own people in their homeland starts with this much unrest and not 0: a nation put down is not a nation reconciled
# (Poland rose in 1794, 1830 and 1863; Ireland from 1798 to 1921; Davies 1981, "God's Playground"; Hobsbawm 1990).
RISE_SEATS = 4; RETAKE_UNREST = 0.6
# ---- v34 (2026-12-24): the two world wars held against the game (research/ww_vs_ridgeline.md, with research/ww1_history.md and ww2_history.md) ----
# Five things in the gen 24 war were far from the wars of 1914-18 and 1939-45, and each is changed here on the figures of those wars.
# (1) THE NATION IN ARMS (D.LEVY). The world's armies stood at 17 to 19 million men from 1850 to 2000 while its people went from 1.2 to 4.6 thousand
# million, because manpower followed (people)^0.3 against the world's mean. From the age of nations (wherever NATION_POP24 is set) a province gives
# manpower nearly in proportion to its people ((people / LEVY_REF thousand) ^ LEVY_EXP), the share of the people under arms is capped by the service
# policy (LEVY_CAP: Germany had 12.6% of its people in uniform at the peak of 1944, Britain 10.7%, the USA about 8%; peacetime armies about 1%:
# Harrison 1998, The Economics of World War II; Ferguson 1998, The Pity of War), every man under arms above LEVY_FREE is missing from the fields and
# workshops (income x (1 - LEVY_OUT x that share)), and in every age the men who are raised leave the people and only those sent home come back
# (France lost 3.4% of its people dead in 1914-18, Germany 3.0%). The service policy can be changed every LEVY_LOCK years and works within LEVY_PHASE.
# (2) WAR COSTS MONEY (D.SUPPLY_RES, D.DEBT_YEARS). Supplies flowed for nothing, so a realm at war grew richer. Now every point of supplies a unit
# burns is paid for: an hour of assault costs 25 times an hour of rest, as the burn rates already said. Government spending was 8-10% of output in
# peace and 45-64% in 1915-18, 40-75% in 1942-44 (Broadberry & Harrison 2005, The Economics of World War I; Harrison 1998). It was paid by debt and
# inflation more than by taxes (British debt went from 25% to 135% of output in 1914-19): the treasury may fall below zero as far as DEBT_YEARS
# years of income, nothing new can be bought while it is below zero, and income shrinks by up to DEBT_INFL as the debt nears that limit.
# (3) SUPPLY BY CART AND BY LORRY (D.STOCK_HOP_AGE, per province of the world map, about 190 km). On the world map a step lost 1/(1 + 0.05 x steps) in every age: 87% arrived 570 km out. Horse-drawn supply
# failed 100-150 km from the railhead (the German right wing on the Marne, 1914: van Creveld 1977, Supplying War), lorries 300-600 km out
# (Barbarossa 1941, the pursuit across France 1944). Roads and railways shorten the steps as before, so the railhead is where an offensive ends.
# (4) AN OFFENSIVE RUNS OUT (RDY_ASSAULT). At -1.5 an hour an attack could go on for 83 days of the 20th century; the German spring offensives of
# 1918 ran one to two weeks each, the fast advances of 1939-44 two to four weeks (Zabecki 2006, The German 1918 Offensives; Glantz & House 1995).
# (5) THE POCKET (MOR_CUT, MOR_CUT_HELD). Cut-off troops held out about six months; Kiev 1941 fell 10 days after the ring closed, the Ruhr in 18,
# Stalingrad with an air bridge in 72, the fortress of Przemysl with its stores in 133 (Glantz & House 1995; Stone 1975, The Eastern Front).
WW = __import__('os').environ.get('RL_WW', '1') == '1'
LEVY = WW; LEVY_EXP = 0.9; LEVY_REF = 250.0; LEVY_CAP = dict(light=0.01, standard=0.02, mass=0.06, total=0.13); LEVY_FREE = 0.01; LEVY_OUT = 1.5
LEVY_LOCK = 3; LEVY_PHASE = 1                                # years before the service policy can change again / over which it takes effect, in the age of nations
SUPPLY_RES = 0.08 if WW else 0.0                             # res for each point of supplies a unit burns
DEBT_YEARS = 1.5 if WW else 0.0; DEBT_INFL = 0.3             # how far below zero the treasury may go, in years of income; share of income lost at that limit
HOP_FROM = int(__import__('os').environ.get('RL_HOP_FROM', '3'))     # v35: first age in which the step by age holds (3 = industrial, the railway age). Older ages keep D.STOCK_HOP: before railways an army lived off the country it crossed and its depots mattered far less (van Creveld 1977, ch. 1-2; Engels 1978 on Alexander's logistics)
STOCK_HOP_AGE = tuple(None if e < HOP_FROM else v for e, v in enumerate((1.0, 1.0, 1.0, 1.0, 0.8, 0.5, 0.5))) if WW else None   # supply lost per step by the owner's age: pack animals and carts, then lorries from the great war on, fully motorised after it
MOR_CUT_HELD = 0.4                                           # cut-off troops in their own city or fort lose morale at this share of MOR_CUT: they eat its stores
SPLIT_OVER = 1.0; SPLIT_YEARS = 30.0; SPLIT_HOLD = 3      # v20, a realm too large for its age breaks: while overreach is at or above SPLIT_OVER (twice the provinces the realm can administer), once every SPLIT_YEARS the fallen realm whose old homeland lies farthest from the ruler's depots comes back there (Game.restore): its governors and garrisons make themselves kings. Homeland provinces with SPLIT_HOLD or more of the ruler's units stay loyal; thinner garrisons go over. Sources: Alexander's realm and the Diadochi (323 BC), the Gallic and Palmyrene empires (260-274), the Carolingian division (843), the four Mongol khanates (1260), the Timurid collapse (1405); Taagepera 1979 (the largest pre-modern empires held their peak size for about a generation); Scheidel 2019 (Escape from Rome) on why no realm held a majority of mankind
NATION_POP = (0, 0, 0, 900.0, 600.0, 400.0, 400.0)         # v19, the age of nations: from the industrial age of the RULER a province that was another realm's homeland and is not yet integrated is held down only by 1 unit + 1 for every this many thousand people (0: any one unit holds it, as in the old empires). Sources: Gellner 1983 (Nations and Nationalism) and Anderson 1983 (Imagined Communities) - print, schools and conscript armies turn subjects into nations from about 1800; Quinlivan 1995 (Parameters 25) - occupations that held needed troops in proportion to the PEOPLE, not the land; the empires over foreign nations ended 1918-75 whatever their garrisons
REVOLT_MILITIA = 0.6; REVOLT_SPREAD = 0.2                    # militia of a province that has risen (share of full); unrest added to its unintegrated neighbours of the same owner
POP_JUNGLE = 0.6                                             # people of a jungle province in the year 0, as a share of what the same land would hold elsewhere
FEVER_CAP = 0.6; FEVER_CURE = "vaccination"                  # what jungle land can feed is x this for an owner without this discovery (sleeping sickness, malaria, no draught animals)
WILD_REMOTE = (2.0, 2.0, 1.8, 1.5, 1.2, 1.0, 1.0)            # desert, tundra and jungle provinces count this many times as remote, by the owner's age (caravans and porters, then rail, lorries, aircraft)

# v36, THE NEWS TRAVELS AT THE PACE OF A RIDER. Before the electric telegraph a capital saw its far provinces as they had been weeks or months before, and its orders took as long to reach them:
# the Roman imperial post made about 50 Roman miles (75 km) a day as a rule (Ramsay 1925, "The Speed of the Roman Imperial Post", JRS 15), news of an emperor's accession took a median of
# about two months to be acted on in Egypt (Duncan-Jones 1990, Structure and Scale in the Roman Economy, ch. 1), and in the sixteenth century a letter from Constantinople reached Venice in
# about five weeks as a rule (Sardella 1948, in Braudel 1949/1972, The Mediterranean, part II ch. 1, "distance, the first enemy"). A relay of riders is four to five times as fast as marching
# infantry (15-20 km a day); on the world map infantry takes about 31 hours a province, so news takes NEWS_STEP hours per step from the capital (steps as in cap_dist: by sea a zone is half a
# step), a little less on the post roads of the gunpowder age, and nothing from the industrial age on (telegraph 1844, Atlantic cable 1866). What is late: the state of far provinces, of your
# own far units and of the enemy seen there, as the orders file reads them, and the orders it sends to far units and provinces. Standing orders (front, expand, explore, garrison) are carried
# out on the spot, as a governor or a general carried out his instructions. RL_NEWS=0 gives v35.
NEWS = __import__('os').environ.get('RL_NEWS', '1') == '1'
NEWS_STEP = (7.0, 7.0, 5.0, 0.0, 0.0, 0.0, 0.0)          # hours per step from the capital, by the faction's age
NEWS_FAR = 60.0                                          # steps counted for a place the capital has no route to
NEWS_QUEUE = 4000                                        # orders on the road at one time, at most

# v37, THE THREE SCOURGES: strife, pestilence and dearth (the audit of 2027-01-01, thread "빠진 역사 요소 전수 점검하기"; each part has its own switch).
# (1) STRIFE (RL_STRIFE). Every realm has a ruler; a reign ends at random and the succession may fail. Kokkonen & Sundell 2014 ("Delivering Stability: Primogeniture and
# Autocratic Survival in European Monarchies 1000-1800", APSR 108), 961 monarchs of 42 states: mean reign 12.4 years where the ruler was elected, 9.1 under agnatic
# seniority, 21.6 under primogeniture; deposed 49%, 57% and 16% (by the authors' own coding). A deposition is counted here as a failed succession. Killings of kings
# fell from 1.1 to 0.19 per 100 ruler-years between the 11th and the 18th century (Eisner 2011, "Killing Kings", Br. J. Criminology 51), and the bureaucratic states of
# the age of nations mostly passed power on without war, hence STRIFE_AGE. A failed succession sets the unintegrated land astir (STRIFE_UNREST); where the realm has a
# second seat of power (a depot) far from the capital and is large for what its age can administer, that region may go its own way under its governor and the army there
# (the Mongol realm after 1259, the Carolingian after 843, the Gallic and Palmyrene empires of 260-274; Scheidel 2019, Escape from Rome; Turchin & Nefedov 2009, Secular Cycles).
# The chance of a split given a failed succession (STRIFE_SPLIT x (load/admin - STRIFE_FROM), at most 0.9) is the project's own estimate, to be checked against how often
# realms of each size broke up; it is not a published figure.
STRIFE = __import__('os').environ.get('RL_STRIFE', '1') == '1'
REIGN = dict(elective=12.4, seniority=9.1, primogeniture=21.6)      # mean years of a reign by the law of succession
DEPOSED = dict(elective=0.49, seniority=0.57, primogeniture=0.16)   # share of reigns that end in a failed succession
STRIFE_AGE = (1.0, 1.0, 0.5, 0.2, 0.2, 0.2, 0.2)                    # ... x this by the ruler's age
STRIFE_UNREST = 0.25; STRIFE_SPLIT = 0.6; STRIFE_FROM = 0.4; STRIFE_MIN = 8; STRIFE_SHARE = 0.45   # unrest added; split chance per unit of load/admin above STRIFE_FROM; smallest and largest region that goes
# (2) PESTILENCE (RL_EPID). The crowd diseases of the Old World came back in great waves that followed the roads and the sea lanes: the Antonine plague (165-180), the
# plague of Cyprian (249-262), the Justinianic plague (541-549, returning until about 750), the Black Death (1346-53, returning until about 1720), cholera from 1817, the
# influenza of 1918. The Black Death killed a third to a half of Europe (Benedictow 2004 up to 60%; Daileader 45-50%, 75-80% around the Mediterranean, about 20% in England
# and Germany), a third of the Middle East (Dols 1977) and a quarter to a third of Europe in Zhang et al. 2007 (PNAS 104); how deadly the Justinianic wave was is disputed
# (Mordechai et al. 2019, PNAS 116, argue for local rather than general loss). Here a pandemic breaks out at random (EPID_RATE a year) in a crowded province, spreads along
# land links (EPID_LAND a year) and by ship between coasts within EPID_HOPS sea zones (EPID_SEA a year), and kills in each province it reaches a share that grows with the
# crowd (EPID_CROWD). A province it has passed is spared for EPID_IMMUNE years. Inoculation, sanitation and antibiotics and the health policy 'public' cut the toll
# (EPID_CURE); a closed border halves its passage into your land (the quarantine of Ragusa, 1377). The Americas and Oceania are apart until the great dying reaches them.
EPID = __import__('os').environ.get('RL_EPID', '1') == '1'
# The toll of a wave is drawn between EPID_KILL: the Black Death, the worst on record, took the world from about 475 to 350-375 million (a fifth to a quarter; see above),
# the Antonine and Justinianic waves far less over the world as a whole (Harper 2017, The Fate of Rome; Mordechai et al. 2019), so most waves are mild and few are
# as deadly as the Black Death: the toll is EPID_KILL[0] + (EPID_KILL[1] - EPID_KILL[0]) x u^2 for u drawn evenly from 0 to 1 (mean about 12%). About seven great waves
# struck the Old World from 165 to 1918 (the list above), one every 250-270 years, hence EPID_RATE.
EPID_RATE = 1.0 / 250.0; EPID_KILL = (0.03, 0.30); EPID_CROWD = 0.3; EPID_CROWD_LIM = (0.5, 1.3)
EPID_LAND = 3.0; EPID_SEA = 2.0; EPID_HOPS = 2; EPID_DUR = 3.0; EPID_IMMUNE = 60.0; EPID_CLOSED = 0.5
EPID_CURE = dict(vaccination=0.5, sanitation=0.5, antibiotics=0.3); EPID_HEALTH = 0.7
# (3) DEARTH (RL_FAMINE). Bad harvests struck whole regions: the Great Famine of 1315-17 killed about 10-15% in southern England and 10% in northern France, 10-25% in many towns
# (Jordan 1996, The Great Famine), the seventeenth-century crisis of the Little Ice Age cost China some 43% of its people in 1620-50 (Zhang et al. 2007; Parker 2013, Global
# Crisis), the monsoon failures of 1876-78 and 1896-1902 some 30-60 million lives (Davis 2001). Famine kills where people press on what the land feeds, little where there is
# room (FAMINE_FROM: share of the land's room at which a bad year starts to kill). Cold phases raise the odds: the Late Antique Little Ice Age 536-660 (Buentgen et al. 2016,
# Nature Geoscience 9) and the Little Ice Age's coldest spells (Zhang et al. 2007: war and famine clustered in the cold phases; Parker 2013). Railways ended the link between
# bad rain and famine deaths in India (Burgess & Donaldson 2010, AER P&P 100), and fertiliser and the green revolution made harvests steadier (FAMINE_CURE); public granaries
# (the stores policy; Will & Wong 1991, Nourish the People, on the Qing ever-normal granaries) save lives at a cost in yield. A famine also stirs unrest.
FAMINE = __import__('os').environ.get('RL_FAMINE', '1') == '1'
FAMINE_RATE = 1.0 / 40.0; FAMINE_KILL = 0.15; FAMINE_FROM = 0.6; FAMINE_UNREST = 0.15; FAMINE_RAIL = 2.0
FAMINE_COLD = ((536, 660, 1.5), (1300, 1350, 1.5), (1560, 1720, 2.0))    # (from year, to year, odds x)
FAMINE_CURE = dict(railways=0.3, fertiliser=0.5, green_revolution=0.3); FAMINE_STORES = 0.5
# Land emptied by pestilence or famine fills again faster than the slow long-run growth: England went from 2.8 to 5.3 million in 1541-1656, about 0.55% a year, while it
# regained the land the late-medieval plagues had emptied (Wrigley & Schofield 1981, The Population History of England). So the people lost to them come back at up to
# POP_RECOVER a year (on top of ordinary growth, while there is room) until the loss is made good.
POP_RECOVER = 0.005

# v38, THE GUARDIAN'S DILEMMA (RL_GENERALS). Before the telegraph a realm could hold a far frontier only by giving the commander there an army and the right to use it,
# and that army was the gravest danger to the ruler: most Roman emperors of 235-284 were raised by frontier armies and 62% of all Roman emperors met a violent end
# (Saleh 2019, "Statistical reliability analysis for a most dangerous occupation: Roman emperor", Palgrave Communications 5); An Lushan, holding three frontier commands
# of the Tang, rose in 755 and the dynasty never recovered its old reach (Twitchett ed. 1979, Cambridge History of China 3); the Gallic empire of 260-274 was a frontier
# command gone its own way. The Song answered by rotating generals so that "the soldiers do not know their general" and paid for it with a weak army (Lorge 2005, War,
# Politics and Society in Early Modern China). Political science calls it the guardianship dilemma (McMahon & Slantchev 2015, APSR 109; Svolik 2012; Quinlivan 1999 on
# coup-proofing). Professional officer corps and the telegraph made such revolts rarer from the nineteenth century (Huntington 1957), hence GEN_AGE.
# Here the land army is grouped by the nearest seat of power (depot). A command whose seat lies GEN_FAR or more steps from the capital and which holds GEN_MIN or more
# of the army builds up tenure; its commander rises in a year with chance GEN_RATE x (share / GEN_REF) x min(1, tenure / GEN_TENURE) x GEN_AGE. Half the time he takes
# the throne (a failed succession); otherwise his region breaks away with his army (as in the strife of v37). `rotate P<depot>` sends a new commander: tenure starts again
# and the troops there lose GEN_ROTATE_RDY readiness and GEN_ROTATE_MOR morale. GEN_RATE, GEN_REF and GEN_TENURE are the project's own estimate, not published figures:
# a command with a third of the army held for ten years or more rises in about one case in three within ten years.
GENERALS = __import__('os').environ.get('RL_GENERALS', '1') == '1'
GEN_FAR = 7.0; GEN_MIN = 0.10; GEN_REF = 0.33; GEN_RATE = 0.04; GEN_TENURE = 10.0; GEN_USURP = 0.5
GEN_AGE = (1.0, 1.0, 1.0, 0.2, 0.1, 0.1, 0.1)
GEN_ROTATE_RDY = 30.0; GEN_ROTATE_MOR = 10.0
