The purse is idle because development waits for coal and for 25k people per province, while my own market orders sell coal and steel. I now hoard both, buy them (and manpower) from pact partners with spare res, and develop thinly peopled land while rich. Refits run faster, ready for pikemen, and more roads are built. Research order puts banking and navigation earlier.

War: finish Kongo, then prefer neighbours of my own language family (Abyssinia, Nilotica, Arabia), who integrate in 150 years, waiting for pacts to lapse. I accept overreach up to about 1.25-1.4, since income is not my bottleneck. Columns may be larger, and ready troops in other provinces beside the target join the assault for a second direction. Pact borders stay thin.

```python
class _A(object):
    CACHE = ("provs", "owner_name", "enemy", "border", "units", "tree", "neutral_border", "unexplored",
             "pacts", "met", "known", "model", "unit_costs", "can_raise", "refit_cost", "depots",
             "people", "capital", "mem", "me", "offers_in", "economy", "budget", "market", "tech",
             "powers", "wars", "cities", "fronts")
    def __init__(self, api):
        self.__dict__["_api"] = api
    def __getattr__(self, k):
        v = getattr(self.__dict__["_api"], k)
        if k in _A.CACHE: self.__dict__[k] = v
        return v

LR_START = 1.25     # load / administrable: no new war above this
LR_STOP = 1.40      # a running war is ended above this
LR_FREE = 1.20      # free land is taken up to this
RICH = 10000        # above this res is idle and is spent freely

# peoples of our own language family integrate in 150 years, strangers in 400
KIN = {"nilotica": 0.6, "arabia": 0.6, "abyssinia": 0.6, "persia": 0.9, "anatolia": 0.9}

def _tdf(pr):
    c = str(pr.get("terrain", "p"))[:1]
    return {"m": 2.0, "h": 1.5, "f": 1.25}.get(c, 1.0)

def _have(api, k):
    if k == "res": return api.res
    if k == "mp": return api.mp
    return (api.stock or {}).get(k, 0)

def _afford(api, cost, keep):
    if not cost: return False
    for k, v in cost.items():
        if k == "res":
            if api.res - v < keep: return False
        elif k != "mp":
            if _have(api, k) < v: return False
    return True

def _ids(l):
    return ",".join(map(str, l))

def _ok(r):
    return str(r).startswith("ok")

DISC = ["iron_working", "roads", "irrigation", "galleys", "masonry", "siege_engines", "horse_riding",
        "crop_rotation", "pikes_crossbows", "trebuchet", "sailing", "stirrup",
        "gunpowder", "banking", "matchlock", "navigation", "dragoons", "castles", "hillmen",
        "grenadiers", "ships_of_the_line",
        "steam_power", "rifling", "railways", "steel_guns", "vaccination", "sanitation",
        "field_engineering", "public_schooling", "ironclads",
        "machine_guns", "combustion", "heavy_artillery", "fertiliser", "tanks", "anti_tank_guns",
        "flight", "bombers", "dreadnoughts", "submarines",
        "assault_rifles", "mechanisation", "heavy_armour", "rocket_artillery", "antibiotics",
        "green_revolution", "jet_engines", "contraception", "carriers",
        "rocketry", "ballistic_missiles", "satellites", "composite_armour", "guided_weapons"]

RESEARCH = ["farming", "industry", "conscription", "logistics", "inf.weapons", "inf.protection", "drilling",
            "discipline", "art.weapons", "drill", "staffwork", "cav.weapons", "art.protection",
            "cav.protection", "medicine", "mining", "grn.weapons", "refining", "atg.weapons", "fieldworks",
            "grn.protection", "mtn.weapons", "arm.weapons", "atg.protection",
            "inf.mobility", "art.mobility", "eng.protection", "arm.protection",
            "eng.weapons", "mtn.protection", "cav.mobility", "grn.mobility", "mtn.mobility",
            "mil.protection", "mil.weapons"]

MIX = [("inf", 0.36), ("art", 0.16), ("grn", 0.14), ("atg", 0.08), ("mtn", 0.05),
       ("eng", 0.03), ("arm", 0.08), ("cav", 0.10)]
MIX_OLD = [("inf", 0.57), ("mil", 0.17), ("cav", 0.12), ("art", 0.12), ("eng", 0.02)]
MIX_DEF = [("inf", 0.38), ("art", 0.25), ("atg", 0.10), ("eng", 0.07), ("mtn", 0.05), ("mil", 0.15)]
MIX_LOWMP = [("art", 0.35), ("atg", 0.25), ("arm", 0.25), ("mil", 0.15)]
VAL = {"res": 1.0, "mp": 1.0, "steel": 2.0, "oil": 1.0, "rare": 5.0, "coal": 4.0, "rubber": 1.5}
STRIKE_T = ("grn", "inf", "mtn", "art", "eng", "arm", "mot", "mec", "hvt", "rkt", "cav")
GUNS = ("art", "rkt", "atg")
EXP_T = ("cav", "inf", "mot", "mtn", "mil", "grn", "mec")

def _is_disc(api, name):
    return name in (api.tree or {})

def _disc_need(e):
    need = e.get("res_now")
    if need is None:
        c = e.get("cost") or {}
        need = c.get("res", 0) if isinstance(c, dict) else 0
    try: return float(need)
    except Exception: return 0.0

def _power(api, f):
    p = (api.powers or {}).get(f) or {}
    try: return float(p.get("land", 0) or 0)
    except Exception: return 0.0

def _own_n(api):
    return float(api.mem.get("own_now", 0) or 1)

def _load_ratio(api):
    pe = api.people or {}
    try: return float(pe.get("load") or 0) / max(1.0, float(pe.get("admin") or 1))
    except Exception: return 0.0

def _hostile(api, f):
    if not f: return False
    p = (api.pacts or {}).get(f)
    return not (p and not p.get("broken_by"))

def _dist(a, b):
    return math.hypot((a.get("x", 0) or 0) - (b.get("x", 0) or 0), (a.get("y0", 0) or 0) - (b.get("y0", 0) or 0))

def _own_nbrs(pr):
    out = list(pr.get("nbrs", []) or [])
    for s in (pr.get("sea") or []):
        if s not in out: out.append(s)
    return out

# ---------------------------------------------------------------- research
def _discover(api):
    tree = api.tree or {}
    api.mem["disc_need"] = 0
    if not tree: return
    busy = [r[0] for r in (api.research or [])]
    if any(_is_disc(api, b) for b in busy):
        api.count("disc_running"); return
    cands = []
    for d in DISC + [x for x in tree if x not in DISC]:
        e = tree.get(d)
        if not e or e.get("status") != "open" or (e.get("gate") or 0) > 0: continue
        cands.append((d, e))
    if not cands: return
    pick = None
    for d, e in cands:
        if (e.get("seeped") or 0) < 0.93:
            pick = (d, e); break
    if pick is None: pick = cands[0]
    d, e = pick
    need = _disc_need(e)
    if len(busy) >= 2 or api.res - need < 10:
        api.mem["disc_need"] = need
        api.count("disc_wait")
        return
    if _ok(api.cmd("research " + d)): api.count("disc_start")
    else: api.mem["disc_need"] = need

def _research(api):
    busy = [r[0] for r in (api.research or [])]
    if len(busy) >= 2: return
    if any(not _is_disc(api, b) for b in busy): return
    keep = 200 + (api.mem.get("disc_need", 0) or 0)
    tech = api.tech or {}
    can = set(api.can_raise or [])
    for line in RESEARCH:
        tl = tech.get(line)
        if not tl or tl.get("status") != "open" or line in busy: continue
        if "." in line and can and line.split(".")[0] not in can: continue
        if _afford(api, tl.get("cost"), keep):
            if _ok(api.cmd("research " + line)):
                api.count("line_start"); return

# ---------------------------------------------------------------- realm
def _unintegrated(api):
    need = 0
    for pr in api.provs.values():
        if pr.get("owner") != "me": continue
        ig = pr.get("integ")
        if ig is not None and ig < 0.95:
            need += max(1, int(math.ceil(pr.get("garrison_need") or 1)))
    return need

def _policies(api):
    mem = api.mem; t = api.t
    if t - mem.get("pol_t", -999) < 48: return
    mem["pol_t"] = t
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    def setp(area, ch):
        if pol.get(area) == ch: return
        if ch not in (can.get(area) or []): return
        if _ok(api.cmd("policy %s %s" % (area, ch))):
            api.count("policy_" + area + "_" + ch)
    if "contraception" not in (api.known or []) and "equality" in (can.get("family") or []):
        setp("family", "equality")
    elif "crop_rotation" in (api.known or []) and pol.get("family") == "custom":
        setp("family", "natalist")
    net = api.income or 0
    if (net > 40 and api.res > 1500) or api.res > 50000:
        setp("health", "public")
    if mem.get("need_garr", 0) >= 5: setp("rule", "assimilate")
    fighting = mem.get("defend") or mem.get("victim") or mem.get("next")
    if api.mp < 600 and net > 20 and (mem.get("defend") or (fighting and api.res > RICH) or (t > 8000 and api.mp < 400)):
        setp("service", "mass")
    elif pol.get("service") == "mass" and not mem.get("defend") and (api.mp > 3000 or (api.res < 2500 and net < 60)):
        setp("service", "standard")

def _keeps(api):
    y = api.year or 0
    if api.res > 5000:
        # money is plentiful: coal and steel are what works, refits and discoveries wait for
        k = {"steel": 3000, "oil": 500, "coal": 3000, "rubber": 800, "rare": 700}
        if y >= 1450: k.update({"oil": 1500, "rubber": 1200, "rare": 900})
        if y >= 1780: k.update({"oil": 6000, "rubber": 2000, "rare": 1500})
        return k
    if y < 1450: return {"steel": 400, "oil": 500, "coal": 700, "rubber": 60, "rare": 80}
    if y < 1780: return {"steel": 1200, "oil": 800, "coal": 1200, "rubber": 150, "rare": 150}
    return {"steel": 2500, "oil": 6000, "coal": 2500, "rubber": 2000, "rare": 1500}

def _market(api):
    mem = api.mem
    if api.t - mem.get("mkt_t", -999) < 24: return
    mem["mkt_t"] = api.t
    if not api.met: return
    mk = api.market or {}
    st = api.stock or {}
    for g, keep in _keeps(api).items():
        ex = (st.get(g, 0) or 0) - keep
        sp = (mk.get(g) or {}).get("sell_price", 0) or 0
        # oil and rubber have no use before the great-war age: the floor price is still income
        floor = 1.0 if g in ("oil", "rubber") and (api.year or 0) < 1780 else 2.0
        if ex >= 30 and sp >= floor:
            if _ok(api.cmd("sell %s %d" % (g, int(min(ex, 1500))))):
                api.count("sell_" + g)
    spare = api.res - 500 - (mem.get("disc_need", 0) or 0)
    if api.res > RICH: want = {"coal": 1800, "steel": 1800}; pmax = 20
    elif api.res > 5000: want = {"coal": 600, "steel": 500}; pmax = 18
    else: want = {"coal": 120 if (api.year or 0) < 1500 else 300, "steel": 120}; pmax = 14
    for g in ("coal", "steel"):
        m = mk.get(g) or {}
        bp = m.get("buy_price", 0) or 0
        lack = want[g] - (st.get(g, 0) or 0)
        n = int(min(lack, m.get("stock", 0) or 0))
        if bp <= 0 or bp > pmax or spare <= 0: continue
        n = int(min(n, spare * 0.5 / (bp * 1.1)))
        if n >= 8 and _ok(api.cmd("buy %s %d" % (g, n))):
            spare -= n * bp * 1.1
            api.count("buy_" + g)

def _garrison(api, units, inop):
    mem = api.mem
    need = _unintegrated(api)
    mem["need_garr"] = need
    have = [u["id"] for u in units if u.get("garrison")]
    if need == 0:
        if have: api.cmd("front " + _ids(have))
        return
    want = min(int(0.3 * len(units)), need + 4)
    lack = want - len(have)
    if lack <= 0: return
    pool = [u for u in units if u["type"] in ("mil", "inf") and not u.get("garrison") and u["id"] not in inop
            and u["str"] >= 50 and not u["path"] and not u["expand"] and not u["explore"]
            and u["state"] not in ("assault", "routing", "pinned", "moving", "refitting")]
    pool.sort(key=lambda u: 0 if u["type"] == "mil" else 1)
    ids = [u["id"] for u in pool[:lack]]
    if ids and _ok(api.cmd("garrison " + _ids(ids))):
        for i in ids: inop.add(i)
        api.count("garrison", len(ids))

def _refit(api, units):
    mem = api.mem
    if api.t - mem.get("refit_t", -999) < 24: return
    mem["refit_t"] = api.t
    if not api.old_units or api.res < 400: return
    rc = api.refit_cost or {}
    provs = api.provs
    stock = api.stock or {}
    budget = (api.res - 300 - (mem.get("disc_need", 0) or 0)) * 0.5
    ids = []; used = {}
    if api.res > RICH: cap = 250
    elif api.res > 4000: cap = 100
    else: cap = 40
    busy = set()
    for c in mem.get("cols") or []:
        if c.get("phase") in ("prep", "go"): busy.update(c["ids"])
    for u in units:
        if not u.get("old") or u.get("fighting") or u["id"] in busy: continue
        if not u.get("can_refit", True) or u["rdy"] < 65: continue
        if provs.get(u["prov"], {}).get("owner") != "me": continue
        c = rc.get(u["type"]) or {}
        cr = c.get("res", 0) or 0
        if any(stock.get(k, 0) < used.get(k, 0) + (c.get(k, 0) or 0) for k in ("steel", "oil", "rare") if c.get(k)):
            continue
        if cr > budget: break
        budget -= cr
        for k in ("steel", "oil", "rare"): used[k] = used.get(k, 0) + (c.get(k, 0) or 0)
        ids.append(u["id"])
        if len(ids) >= cap: break
    if ids and _ok(api.cmd("refit " + _ids(ids))): api.count("refit", len(ids))

def _worked(pr, dev, rich):
    """Are there people enough to work most of one more level? With idle money a smaller part will do."""
    pp = pr.get("people")
    if pp is None: return False
    if rich: return pp >= 50 * dev + (8 if dev == 0 else 15)
    return pp >= 50 * dev + (25 if dev == 0 else 35)

def _economy(api):
    mem = api.mem; t = api.t
    if t - mem.get("eco_t", -99) < 12: return
    mem["eco_t"] = t
    eco = api.economy or {}
    works = eco.get("works") or []
    if api.res > 150000: maxw = 100
    elif api.res > 30000: maxw = 70
    elif api.res > 10000: maxw = 45
    elif api.res > 5000: maxw = 20
    elif api.res > 1500: maxw = 10
    else: maxw = 4
    n = len(works)
    if n >= maxw: return
    rich = api.res > RICH
    keep = 250 + (mem.get("disc_need", 0) or 0)
    net = api.income
    if api.res < keep or (net is not None and net < 3 and api.res < 20000): return
    busy = set()
    for w in works:
        try: busy.add(w[1])
        except Exception: pass
    purse = dict(api.stock or {})
    purse["res"] = api.res - keep
    def pay(c):
        for k, v in c.items():
            if purse.get(k, 0) < v: return False
        return True
    def spend(c):
        for k, v in c.items(): purse[k] = purse.get(k, 0) - v
    provs = api.provs
    plist = list(eco.get("provs") or [])
    listed = set()
    for p in plist: listed.add(p.get("prov"))
    plist.sort(key=lambda p: -((p.get("yield_now", 0) or 0) * (p.get("agg", 1) or 1) + (3 if p.get("city") else 0)))
    for p in plist:
        if n >= maxw: return
        pid = p.get("prov")
        if pid is None or pid in busy: continue
        pr = provs.get(pid, {})
        if not pr.get("supplied", True): continue
        dev = p.get("dev", 0) or 0
        room = p.get("room", 0) or 0
        c = p.get("dev_cost")
        if isinstance(c, dict) and p.get("can_dev") and dev + 1 <= room and dev < 6 and _worked(pr, int(dev), rich) and pay(c):
            if _ok(api.cmd("develop P%d" % pid)):
                spend(c); api.count("develop"); n += 1; busy.add(pid); continue
        c = p.get("infra_cost")
        if isinstance(c, dict) and p.get("can_infra") and (p.get("infra", 0) or 0) < 3 and pay(c):
            if _ok(api.cmd("build P%d" % pid)):
                spend(c); api.count("build"); n += 1; busy.add(pid)
    # bare land is not in the economy list: its first level of development, or of roads and yards
    bare = [(-(pr.get("y", 0) or 0), pid) for pid, pr in provs.items()
            if pr.get("owner") == "me" and pid not in listed and pid not in busy
            and pr.get("supplied") and (not pr.get("harsh") or (rich and (pr.get("people") or 0) >= 25))]
    bare.sort()
    cd = {"res": 50, "coal": 8}
    ci = {"res": 30, "steel": 6}
    fails = 0
    for _, pid in bare:
        if n >= maxw or fails >= 8: return
        pr = provs[pid]
        if _worked(pr, 0, rich) and pay(cd):
            if _ok(api.cmd("develop P%d" % pid)):
                spend(cd); n += 1; api.count("develop_bare"); continue
            fails += 1
        if not (pr.get("infra") or 0) and pay(ci):
            if _ok(api.cmd("build P%d" % pid)):
                spend(ci); n += 1; api.count("build_bare")
            else: fails += 1

def _depot_ids(api):
    out = []
    for k in (api.depots or {}).keys():
        try: out.append(int(k))
        except Exception: pass
    return out

def _depots(api):
    mem = api.mem; t = api.t
    if t - mem.get("dep_t", -999) < 48: return
    mem["dep_t"] = t
    if api.res < 600 + (mem.get("disc_need", 0) or 0): return
    provs = api.provs
    own = [pid for pid, pr in provs.items() if pr.get("owner") == "me"]
    deps = _depot_ids(api)
    if not deps: return
    if any((api.depots.get(d) or api.depots.get(str(d)) or {}).get("opens_in", 0) for d in deps): return
    if len(deps) >= min(48, max(2, len(own) // 11)): return
    owns = set(own)
    dist = {}; fr = []
    for d in deps:
        if d in owns:
            dist[d] = 0; fr.append(d)
    while fr:
        nf = []
        for p in fr:
            for n in _own_nbrs(provs.get(p, {})):
                if n in owns and n not in dist:
                    dist[n] = dist[p] + 1; nf.append(n)
        fr = nf
    danger = set()
    on = api.owner_name or {}
    for pid in api.border:
        pr = provs.get(pid) or {}
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy" and _hostile(api, on.get(n)):
                danger.add(pid); break
    best = None; bs = -1
    for pid in own:
        d = dist.get(pid)
        if d is None or d < 3 or pid in danger: continue
        pr = provs[pid]
        if not pr.get("supplied", True): continue
        s = d + (4 if pr.get("city") else 0) + (pr.get("y", 0) or 0) * 0.3 - (4 if pr.get("harsh") else 0)
        if s > bs: bs = s; best = pid
    if best is not None:
        if _ok(api.cmd("depot P%d 0.3" % best)): api.count("depot_open")
        else: api.count("depot_fail")

def _rails(api, units):
    mem = api.mem; t = api.t
    if t - mem.get("rail_t", -999) < 72: return
    mem["rail_t"] = t
    known = set(api.known or [])
    free = api.res - (mem.get("disc_need", 0) or 0)
    kind = None
    if "railways" in known and free >= 3000 and (api.stock or {}).get("steel", 0) >= 200: kind = "rail"
    elif "roads" in known and free > 1500: kind = "road"
    if not kind: return
    provs = api.provs
    cnt = {}
    for u in units: cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    bl = [b for b in api.border if provs.get(b, {}).get("owner") == "me" and provs.get(b, {}).get("supplied", True)]
    # the border of the faction we fight, or are about to fight, comes first
    tf = mem.get("foe") or mem.get("next")
    first = set(((api.fronts or {}).get(tf) or {}).get("provs") or []) if tf else set()
    bl.sort(key=lambda b: (0 if b in first else 1, -cnt.get(b, 0)))
    deps = [d for d in _depot_ids(api) if d in provs]
    if not deps: return
    pairs = []
    for b in bl[:(40 if free > RICH else 16)]:
        dep = min(deps, key=lambda d: _dist(provs[d], provs[b]))
        if dep != b: pairs.append((dep, b))
    # the depots themselves are joined to the capital
    if api.capital in provs:
        for d in deps:
            if d != api.capital: pairs.append((api.capital, d))
    # with idle money the towns are joined to their depot too: roads widen their markets
    if free > RICH:
        for c in (api.cities or []):
            if c not in provs or c in deps: continue
            dep = min(deps, key=lambda d: _dist(provs[d], provs[c]))
            pairs.append((dep, c))
    done = mem.setdefault("rail_done", {})
    kmax = 10 if free > 20000 else (5 if free > 6000 else 2)
    k = 0; tries = 0
    for a, b in pairs:
        if k >= kmax or tries >= 16: break
        key = "%s:%d:%d" % (kind, a, b)
        if t - done.get(key, -9999) < 2000: continue
        done[key] = t
        tries += 1
        if _ok(api.cmd("%s P%d P%d" % (kind, a, b))): api.count("rail_ok"); k += 1
        else: api.count("rail_fail")

# ---------------------------------------------------------------- recruiting
def _recruit_city(api):
    cities = list(api.cities or [])
    provs = api.provs
    if api.capital in cities and provs.get(api.capital, {}).get("supplied", True): return ""
    best = None; by = -1
    for c in cities:
        pr = provs.get(c, {})
        if not pr.get("supplied", True): continue
        y = pr.get("mp", 0) or 0
        if y > by: by = y; best = c
    return None if best is None else " P%d" % best

def _ships(api):
    mem = api.mem
    if "shp" not in (api.can_raise or []) or api.t - mem.get("shp_t", -999) < 72: return
    mem["shp_t"] = api.t
    if api.res < 500 + (mem.get("disc_need", 0) or 0): return
    ports = [c for c in (api.cities or []) if api.provs.get(c, {}).get("coast") and api.provs[c].get("supplied", True)]
    if not ports: return
    n = sum(1 for u in api.units if u["type"] == "shp")
    if n >= min(8, (len(ports) + 1) // 2 + 1): return
    if _ok(api.cmd("recruit shp P%d" % ports[n % len(ports)])): api.count("ship")

def _recruit(api, units):
    mem = api.mem
    ib = api.income_by
    net = ib.get("res", api.income) if ib else api.income
    suf = _recruit_city(api)
    if suf is None:
        api.count("no_city"); return
    defend = mem.get("defend")
    counts = {}
    for u in units: counts[u["type"]] = counts.get(u["type"], 0) + 1
    nrec = counts.get("rec", 0)
    # scouts are few and are not replaced as fast as they are lost
    if nrec < 2 and api.unexplored and api.res > 200 and api.t - mem.get("rec_t", -999) >= 600:
        mem["rec_t"] = api.t
        api.cmd("recruit rec" + suf)
    ucap = max(250, 16 * int(_own_n(api)), int(api.res / 50))
    if defend: ucap = int(ucap * 1.5)
    elif mem.get("victim") or mem.get("next"): ucap = int(ucap * 1.3)
    if len(units) >= ucap:
        api.count("unit_cap"); return
    b = api.budget or {}
    us = b.get("upkeep_share")
    if api.res > 300000: cap = 0.9
    elif api.res > 60000: cap = 0.85
    elif api.res > 15000: cap = 0.72
    elif api.res > 5000: cap = 0.6
    else: cap = 0.5
    if defend: cap = min(0.95, cap + 0.15)
    if us is not None and us > cap:
        api.count("upkeep_cap"); return
    bnet = b.get("net_after_training")
    if bnet is not None and bnet < 0 and api.res < -bnet * 400:
        api.count("upkeep_cap"); return
    if net is not None and net < 10 and api.res < 300: return
    reserve = 250 + (0 if defend else (mem.get("disc_need", 0) or 0))
    mpfloor = 120 if defend else 400          # losses are made good from the same pool
    ucosts = api.unit_costs or {}
    can = set(api.can_raise or ucosts.keys())
    if api.mp < 250: mix = MIX_LOWMP
    elif defend: mix = MIX_DEF
    elif "grn" in can or "arm" in can: mix = MIX
    else: mix = MIX_OLD
    mix = [(ty, s) for ty, s in mix if ty in can] or [("inf", 0.8), ("mil", 0.2)]
    total = max(1, len(units) - nrec)
    st = dict(api.stock or {})
    res = api.res; mp = api.mp
    nmax = 40 if res > 60000 else (24 if res > 15000 else (10 if res > 4000 else 6))
    nmax = min(nmax, max(0, ucap - len(units)))
    for _ in range(nmax):
        best = None; bd = -9
        for typ, share in mix:
            c = ucosts.get(typ)
            if not c: continue
            if res - c.get("res", 0) < reserve or mp - c.get("mp", 0) < mpfloor: continue
            if any(st.get(k, 0) < (c.get(k, 0) or 0) + 1 for k in ("steel", "oil", "rare") if (c.get(k, 0) or 0) > 0): continue
            d = share - counts.get(typ, 0) / float(total)
            if d > bd: bd = d; best = typ
        if not best: return
        if not _ok(api.cmd("recruit " + best + suf)): return
        c = ucosts.get(best) or {}
        res -= c.get("res", 0) or 0; mp -= c.get("mp", 0) or 0
        for k in ("steel", "oil", "rare"): st[k] = st.get(k, 0) - (c.get(k, 0) or 0)
        counts[best] = counts.get(best, 0) + 1
        total += 1

# ---------------------------------------------------------------- diplomacy
def _trade(api):
    mem = api.mem
    if api.t - mem.get("trade_t", -999) < 24: return
    if any(o.get("kind") == "trade" for o in (api.offers_out or [])): return
    bad = (mem.get("victim"), mem.get("next"))
    partners = [f for f, p in (api.pacts or {}).items() if not p.get("broken_by") and f not in bad]
    if not partners: return
    stock = api.stock or {}
    oil = stock.get("oil", 0); st = stock.get("steel", 0); coal = stock.get("coal", 0)
    j = mem.get("trade_k", 0); mem["trade_k"] = j + 1
    spare = api.res - 500 - (mem.get("disc_need", 0) or 0)
    wants = []
    if spare > RICH:
        # idle money buys what is scarce, from several partners at once
        if coal < 2500: wants.append(("res", 500, 60, "coal"))
        if api.mp < 3000: wants.append(("res", 600, 150, "mp"))
        if st < 2500: wants.append(("res", 450, 60, "steel"))
        if coal < 1000: wants.append(("res", 300, 30, "coal"))
        if api.mp < 1000: wants.append(("res", 300, 80, "mp"))
    elif coal < 300 and oil > 700 and j % 2 == 0: wants.append(("oil", 200, 40, "coal"))
    elif coal < 100 and spare > 250: wants.append(("res", 200, 30, "coal"))
    elif oil > 900 and (api.year or 0) < 1780:
        wants.append(("oil", 300, 40, "steel") if j % 2 else ("oil", 300, 40, "coal"))
    if not wants: return
    mem["trade_t"] = api.t
    i = mem.get("trade_i", 0)
    for what in wants[:len(partners)]:
        f = partners[i % len(partners)]
        i += 1
        if _ok(api.cmd("offer %s trade %d %s for %d %s" % (f, what[1], what[0], what[2], what[3]))):
            api.count("trade_offer")
    mem["trade_i"] = i

def _target_faction(api, f):
    m = api.mem
    return bool(f) and f != m.get("defend") and f in (m.get("victim"), m.get("next"))

def _diplo(api):
    mem = api.mem
    po = mem.setdefault("pact_off", {})
    for o in list(api.offers_in or []):
        try:
            kind = o.get("kind")
            if kind in ("pact", "alliance"):
                api.cmd(("reject %s" if _target_faction(api, o.get("frm")) else "accept %s") % o["id"])
            elif kind == "trade":
                yg = o.get("you_give") or {}; tg = o.get("they_give") or {}
                if any(str(k).startswith("P") for k in yg):
                    api.cmd("reject %s" % o["id"]); continue
                get = sum(VAL.get(k, 1) * v for k, v in tg.items() if isinstance(v, (int, float)))
                give = sum(VAL.get(k, 1) * v for k, v in yg.items())
                ok = get >= give
                for k, v in yg.items():
                    if _have(api, k) - v < 60: ok = False
                api.cmd(("accept %s" if ok else "reject %s") % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
        except Exception:
            pass
    pacts = api.pacts or {}
    outs = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
    sent = 0
    thr = mem.get("defend")
    for f in (api.met or []):
        if f == api.me or sent >= 6 or f in outs or _target_faction(api, f): continue
        p = pacts.get(f)
        if p and not p.get("broken_by") and p.get("kind") != "truce" and (p.get("ends") is None or p.get("ends") - api.t > 90): continue
        if api.t - po.get(f, -999) < (24 if f == thr else 36): continue
        api.cmd("offer %s pact" % f)
        po[f] = api.t
        sent += 1

# ---------------------------------------------------------------- whom to fight
def _border_factions(api, pacted):
    provs = api.provs; on = api.owner_name or {}
    enemy = api.enemy or {}
    cnt = {}; st = {}; fort = {}; seen = set()
    for pid in api.border:
        pr = provs.get(pid)
        if not pr or not pr.get("supplied", True): continue
        for n in _own_nbrs(pr):
            if n in seen: continue
            q = provs.get(n)
            if not q or q.get("owner") != "enemy": continue
            f = on.get(n)
            if not f or _hostile(api, f) == pacted: continue
            seen.add(n)
            cnt[f] = cnt.get(f, 0) + 1
            e = enemy.get(n)
            st[f] = st.get(f, 0) + (e["str"] if e else 150)
            fort[f] = fort.get(f, 0) + (q.get("fort", 0) or 0)
    return cnt, st, fort

def _pick(api, units, pacted):
    cnt, st, fort = _border_factions(api, pacted)
    ms = sum(u["str"] for u in units if u["type"] in STRIKE_T)
    own = _own_n(api); peace = api.mem.get("peace") or {}
    best = None; bs = 1e18
    for f, c in cnt.items():
        if 2.8 * st[f] > ms or _power(api, f) > 2.0 * own: continue
        if api.t - peace.get(f, -99999) < 1000: continue
        if pacted and (api.pacts.get(f) or {}).get("ends") is None: continue
        per = (st[f] / float(c) + 100) * (1 + 0.3 * fort[f] / float(c)) * KIN.get(f, 1.3)
        if per < bs: bs = per; best = f
    return best

def _set_victim(api, f):
    mem = api.mem
    mem["victim"] = f; mem["foe"] = f; mem["next"] = None
    mem["victim_t"] = api.t; mem["last_win"] = api.t; mem["bad"] = []
    mem["own_war"] = _own_n(api)
    api.count("war_start")

def _end_war(api, f):
    mem = api.mem
    mem["victim"] = None; mem["foe"] = None
    mem.setdefault("peace", {})[f] = api.t
    api.cmd("offer %s pact" % f)
    api.count("peace_offer")

def _defence(api):
    mem = api.mem; t = api.t
    if t - mem.get("def_chk", -999) < 12: return
    mem["def_chk"] = t
    own = _own_n(api); thr = None; bp = 0
    vic = mem.get("victim")
    for f in (api.wars or []):
        pw = _power(api, f)
        if f == vic: bad = own < 0.85 * mem.get("own_war", own)
        else: bad = pw > 1.2 * own
        if bad and pw > bp: bp = pw; thr = f
    old = mem.get("defend")
    if thr:
        if old != thr: api.count("defend_on")
        if vic: mem.setdefault("peace", {})[vic] = t
        mem["victim"] = None; mem["foe"] = None; mem["next"] = None
        mem["defend"] = thr; mem["def_t"] = t
    elif old and t - mem.get("def_t", t) > 96:
        mem["defend"] = None
        api.count("defend_off")

def _war_policy(api, units):
    mem = api.mem; t = api.t
    if t - mem.get("own_chk", -999) >= 12 or "own_now" not in mem:
        mem["own_chk"] = t
        own = (api.people or {}).get("provinces")
        if not own: own = sum(1 for pr in api.provs.values() if pr.get("owner") == "me")
        mem["own_now"] = int(own)
        if own > mem.get("own_max", 0):
            mem["own_max"] = int(own); mem["own_t"] = t
    _defence(api)
    if mem.get("defend"): return
    nx = mem.get("next")
    if nx and _hostile(api, nx):
        _set_victim(api, nx); return
    v = mem.get("victim")
    if v and not _hostile(api, v):
        mem["victim"] = None; mem["foe"] = None; v = None
    if t - mem.get("war_chk", -999) < 24: return
    mem["war_chk"] = t
    lr = _load_ratio(api)
    if v:
        mem["foe"] = v
        cnt = _border_factions(api, False)[0]
        if lr > LR_STOP or t - mem.get("last_win", t) > 700 or (not cnt.get(v) and t - mem.get("victim_t", t) > 200):
            _end_war(api, v)
        return
    mem["foe"] = None
    if nx:
        if lr > LR_START + 0.04: mem["next"] = None
        return
    if lr > LR_START: return
    if len(api.wars or []) >= 2: return
    f = _pick(api, units, False)
    if f:
        _set_victim(api, f); return
    f = _pick(api, units, True)
    if f:
        mem["next"] = f            # the pact is left to run out, it is not broken
        api.count("next_victim")
    else:
        api.count("no_victim")

def _mass(api, units, inop):
    """Keep a large part of the army on the border of the faction we fight or are about to fight."""
    mem = api.mem; t = api.t; provs = api.provs
    f = None if mem.get("defend") else (mem.get("foe") or mem.get("next"))
    old = mem.get("massed")
    if old and old != f:
        back = [u["id"] for u in units if u["front"] and not u["expand"] and u["id"] not in inop]
        if back: api.cmd("front " + _ids(back))
        mem["massed"] = None
        mem["mass_t"] = -999
        api.count("mass_off")
    if not f or t - mem.get("mass_t", -999) < 48: return
    if f == mem.get("next"):
        ends = (api.pacts.get(f) or {}).get("ends")
        if ends is None or ends - t > 400: return
    fr = (api.fronts or {}).get(f) or {}
    pl = [p for p in (fr.get("provs") or []) if p in provs]
    if not pl: return
    mem["mass_t"] = t
    feed = sum((provs[p].get("holds") or 0) for p in pl)
    want = int(min(0.42 * len(units), 0.5 * feed))
    busy = sum(len(c["ids"]) for c in (mem.get("cols") or []))
    lack = want - busy - int(fr.get("assigned") or 0)
    if lack < 20: return
    near = {}
    pool = []
    for u in units:
        if not u["front"] or u["expand"] or u["explore"] or u.get("garrison") or u["id"] in inop: continue
        if u["type"] not in STRIKE_T or u["str"] < 60 or u["fighting"]: continue
        if u["state"] in ("routing", "assault", "pinned", "refitting"): continue
        p = u["prov"]
        if p not in near:
            a = provs.get(p, {})
            near[p] = min(_dist(a, provs[b]) for b in pl)
        pool.append((near[p], u["id"]))
    pool.sort()
    # those already nearest may be assigned from before; asking for them again does no harm
    ids = [i for _, i in pool[:lack + int(fr.get("assigned") or 0)]]
    if ids and _ok(api.cmd("front %s vs %s" % (_ids(ids), f))):
        mem["massed"] = f
        api.count("mass_on")

# ---------------------------------------------------------------- strike columns
def _pwin(api, att, dstr, q, bonus, rdy, heavy, dirs):
    m = api.model or {}
    w = m.get("w"); mu = m.get("mean"); sd = m.get("std")
    if not w or not mu or not sd: return 0.6 if att > 3 * dstr else 0.2
    x = [math.log((att + 1.0) / (dstr + 1.0)), _tdf(q), q.get("fort", 0) or 0,
         1.0 if q.get("city") else 0.0, bonus, rdy, heavy, float(dirs)]
    z = m.get("b", 0)
    for i in range(min(len(w), len(x))):
        z += w[i] * (x[i] - mu[i]) / (sd[i] or 1)
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))

def _hard(q, est):
    return est * _tdf(q) * (1 + 0.3 * (q.get("fort", 0) or 0))

def _new_target(api, foe, near, skip, maxstr):
    provs = api.provs; on = api.owner_name or {}
    enemy = api.enemy or {}
    best = None; bs = 1e18
    for pid in api.border:
        pr = provs.get(pid)
        if not pr or pr.get("owner") != "me" or not pr.get("supplied", True): continue
        land = set(pr.get("nbrs", []) or [])
        river = pr.get("river") or []
        for n in _own_nbrs(pr):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or on.get(n) != foe or n in skip: continue
            fort = q.get("fort", 0) or 0
            e = enemy.get(n)
            est = e["str"] if e else (0 if q.get("visible") else 200)
            if 2.2 * _hard(q, est) > maxstr: continue
            cost = (est + 50) * _tdf(q) * (1 + fort) * (1.5 if q.get("harsh") else 1.0)
            if n in river: cost *= 1.5
            if n not in land: cost *= 1.5
            # more of our provinces around it: it can be struck from several sides
            sides = sum(1 for m in (q.get("nbrs") or []) if provs.get(m, {}).get("owner") == "me")
            if sides >= 2: cost *= 0.75
            cost -= 20 * (q.get("y", 0) or 0)
            if q.get("city"): cost -= 150
            if near: cost += 8.0 * _dist(q, near)
            if (pr.get("stock") or 0) < 60: cost += 200
            if cost < bs: bs = cost; best = (n, pid, est)
    return best

def _support(api, tgt, stage, units, inop):
    """Ready troops standing in our other provinces beside the target: {province: [ids]}, half of each at most."""
    provs = api.provs
    side = set(m for m in (provs.get(tgt, {}).get("nbrs") or [])
               if m != stage and provs.get(m, {}).get("owner") == "me")
    if not side: return {}
    by = {}; total = {}
    for u in units:
        p = u["prov"]
        if p not in side: continue
        total[p] = total.get(p, 0) + 1
        if u["id"] in inop or u["path"] or u.get("garrison") or u["expand"] or u["explore"]: continue
        if u["type"] not in STRIKE_T or u["type"] in GUNS: continue
        if u["str"] < 75 or u["rdy"] < 65 or u.get("mor", 70) < 45 or u["fighting"]: continue
        if u["state"] in ("routing", "shaken", "assault", "pinned", "refitting", "moving"): continue
        by.setdefault(p, []).append(u["id"])
    out = {}
    for p, l in by.items():
        k = min(30, total[p] // 2, len(l))
        if k >= 4: out[p] = l[:k]
    return out

def _step(api, c, byid, used, units, inop):
    """One column. Returns True while it goes on, False when it is to be dissolved."""
    mem = api.mem; provs = api.provs; t = api.t
    enemy = api.enemy or {}
    ids = c["ids"]; tgt = c["tgt"]; stage = c["stage"]
    pr = provs.get(tgt, {})
    f = (api.owner_name or {}).get(tgt)
    foe = mem.get("foe")
    bad = mem.setdefault("bad", [])
    def retarget(live):
        ms = sum(byid[i]["str"] for i in live)
        nt = _new_target(api, foe, provs.get(tgt), set(bad) | used, ms) if foe else None
        if not nt or len(live) < 8: return False
        c.update({"tgt": nt[0], "stage": nt[1], "ids": live, "phase": "gather", "t0": t, "fails": 0})
        used.add(nt[0])
        api.cmd("move %s P%d" % (_ids(live), nt[1]))
        return True
    if pr.get("owner") == "me":
        api.count("camp_win")
        mem["last_win"] = t
        keep = [i for i in ids if byid[i]["str"] >= 50 and byid[i]["mor"] >= 30]
        # helpers picked up on the way do not make the column grow without end
        extra = keep[130:]
        keep = keep[:130]
        ks = set(keep)
        weak = [i for i in ids if i not in ks]
        if weak: api.cmd("front " + _ids(weak))
        if extra: api.count("col_trim")
        c["ids"] = keep
        return retarget(keep)
    if len(ids) < 6: return False
    if pr.get("owner") != "enemy" or not f: return retarget(ids)
    if not _hostile(api, f):
        if f != mem.get("next"): return False
    elif f != foe:
        return False
    if provs.get(stage, {}).get("owner") != "me": return retarget(ids)
    ph = c["phase"]
    here = [i for i in ids if byid[i]["prov"] == stage and not byid[i]["path"]]
    if ph != "go":
        lag = [i for i in ids if byid[i]["prov"] != stage and not byid[i]["path"]
               and not byid[i].get("at_sea") and byid[i]["state"] not in ("moving", "routing")]
        if lag: api.cmd("move %s P%d" % (_ids(lag), stage))
    if ph == "gather":
        if not _hostile(api, f):
            c["t0"] = t
            return True
        if here and (len(here) >= 0.75 * len(ids) or t - c["t0"] > 150):
            if _ok(api.cmd("prepare %s P%d" % (_ids(here), tgt))):
                c["phase"] = "prep"; c["tp"] = t
            elif t - c["t0"] > 180:
                bad.append(tgt); api.count("camp_prep_fail")
                return retarget(ids)
        return True
    if ph == "rest":
        if t - c["tr"] > 60:
            c["phase"] = "gather"; c["t0"] = t
        return True
    if ph == "prep":
        late = [i for i in here if byid[i].get("plan", -1) != tgt]
        if late: api.cmd("prepare %s P%d" % (_ids(late), tgt))
        pl = [byid[i] for i in here]
        movers = [u for u in pl if u["type"] not in GUNS]
        age = t - c["tp"]
        if movers:
            e = enemy.get(tgt)
            dstr = e["str"] if e else (0 if pr.get("visible") else 150)
            sup = _support(api, tgt, stage, units, inop) if dstr > 0 else {}
            helpers = [i for l in sup.values() for i in l]
            att = sum(u["str"] for u in pl) + 0.7 * sum(byid[i]["str"] for i in helpers)
            rdy = sum(u["rdy"] for u in movers) / (100.0 * len(movers))
            bon = max([u.get("bonus", 0) or 0 for u in movers] + [0])
            if bon > 1.0: bon /= 100.0
            heavy = sum(1 for u in pl if u["type"] in ("art", "eng", "arm")) / float(len(pl))
            p = _pwin(api, att, dstr, pr, bon, rdy, heavy, 1 + min(2, len(sup)))
            hard = _hard(pr, dstr)
            go = (dstr == 0 and rdy >= 0.4) or (att >= 7 * hard and rdy >= 0.5) or \
                 (att >= 2.5 * hard and rdy >= 0.6 and bon >= 0.25 and p >= 0.4) or \
                 (att >= 2.2 * hard and rdy >= 0.6 and age > 60)
            if go:
                api.count("camp_launch")
                api.cmd("move %s P%d" % (_ids([u["id"] for u in movers]), tgt))
                if helpers and _ok(api.cmd("move %s P%d" % (_ids(helpers), tgt))):
                    api.count("camp_flank")
                    c["ids"] = ids + helpers
                    for i in helpers: inop.add(i)
                c["phase"] = "go"; c["tl"] = t
                return True
        if age > 130:
            bad.append(tgt)
            return retarget(ids)
        return True
    # phase go
    el = t - c["tl"]
    active = [i for i in ids if byid[i]["path"] or byid[i]["prov"] == tgt or byid[i]["state"] == "assault"]
    if el > 110 or (el > 12 and not active):
        api.count("camp_fail")
        api.cmd("move %s P%d" % (_ids(ids), stage))
        c["fails"] = c.get("fails", 0) + 1
        if c["fails"] >= 2:
            bad.append(tgt)
            return retarget(ids)
        c["phase"] = "rest"; c["tr"] = t
    return True

def _columns(api, units, byid, inop):
    mem = api.mem; t = api.t; provs = api.provs
    cols = mem.setdefault("cols", [])
    foe = mem.get("foe"); nx = mem.get("next")
    if mem.get("defend") or not (foe or nx):
        for c in cols:
            ids = [i for i in c["ids"] if i in byid]
            if ids: api.cmd("front " + _ids(ids))
        mem["cols"] = []
        return
    if t - mem.get("bad_t", 0) > 240:
        mem["bad_t"] = t; mem["bad"] = []
    used = set(c["tgt"] for c in cols)
    left = []
    for c in cols:
        c["ids"] = [i for i in c["ids"] if i in byid]
        if not c["ids"]: continue
        go_on = _step(api, c, byid, used, units, inop)
        for i in c["ids"]: inop.add(i)
        if go_on: left.append(c)
        elif c["ids"]: api.cmd("front " + _ids(c["ids"]))
    mem["cols"] = left
    if foe and _hostile(api, foe): f = foe
    elif nx:
        ends = (api.pacts.get(nx) or {}).get("ends")
        if ends is None or ends - t > 130: return
        f = nx
    else: return
    pool = None
    for _ in range(3):
        busy = sum(len(c["ids"]) for c in left)
        room = int(0.42 * len(units)) - busy
        if len(left) >= 12 or room < 16: return
        skip = set(mem.get("bad") or []) | set(c["tgt"] for c in left)
        nt = _new_target(api, f, None, skip, 95.0 * min(130, room))
        if not nt:
            api.count("no_target"); return
        tgt, stage, est = nt
        k = int(max(24, min(130, 4.0 * _hard(provs.get(tgt, {}), est) / 95.0)))
        k = min(k, room)
        sp = provs.get(stage, {})
        pool = [u for u in units if u["id"] not in inop and u["type"] in STRIKE_T
                and u["str"] >= 75 and u["rdy"] >= 55 and u.get("mor", 70) >= 45
                and u["state"] not in ("routing", "shaken", "assault", "pinned", "refitting", "moving")
                and not u["expand"] and not u["explore"] and not u.get("garrison")]
        if len(pool) < 16: return
        dc = {}
        for u in pool:
            if u["prov"] not in dc: dc[u["prov"]] = _dist(provs.get(u["prov"], {}), sp)
        pool.sort(key=lambda u: dc[u["prov"]])
        # about a third guns, as far as there are any near
        ids = []; guns = 0; gmax = max(4, k // 3)
        for u in pool:
            if len(ids) >= k: break
            if u["type"] in GUNS:
                if guns >= gmax: continue
                guns += 1
            ids.append(u["id"])
        api.cmd("move %s P%d" % (_ids(ids), stage))
        left.append({"tgt": tgt, "stage": stage, "ids": ids, "phase": "gather", "t0": t, "fails": 0})
        for i in ids: inop.add(i)
        api.count("camp_start")

# ---------------------------------------------------------------- free land and the front
def _neutral_targets(api, k):
    provs = api.provs; sc = {}
    enemy = api.enemy or {}
    for pid in api.neutral_border:
        pr = provs.get(pid)
        if not pr: continue
        for n in pr.get("nbrs", []):
            if n in sc: continue
            q = provs.get(n)
            if not q or q.get("owner") != "neutral" or n in enemy: continue
            s = 3 * (q.get("y", 0) or 0) + (q.get("mp", 0) or 0)
            s += 2 * ((q.get("steel", 0) or 0) + (q.get("oil", 0) or 0)) + 5 * (q.get("rare", 0) or 0)
            s += 3 * ((q.get("coal", 0) or 0) + (q.get("rubber", 0) or 0))
            if q.get("city"): s += 5
            if q.get("harsh"): s -= 6
            sc[n] = s
    return [n for n, s in sorted(sc.items(), key=lambda x: -x[1])[:k]]

def _hostile_zone(api):
    provs = api.provs; on = api.owner_name or {}
    z = set()
    for pid in api.border:
        pr = provs.get(pid)
        if not pr: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy" and _hostile(api, on.get(n)):
                z.add(pid); break
    return z

def _expand_cmd(api, ids):
    if not ids: return
    tg = _neutral_targets(api, 12)
    i = 0
    if tg and len(ids) >= 3:
        sz = max(3, len(ids) // (len(tg) + 1))
        for n in tg:
            part = ids[i:i + sz]
            if not part: break
            api.cmd("expand %s P%d x3" % (_ids(part), n))
            i += sz
    if ids[i:]: api.cmd("expand %s x3" % _ids(ids[i:]))

def _front_rules(api, units):
    """Never more front units in a border province than its supplies feed."""
    mem = api.mem; t = api.t
    if t - mem.get("fr_t", -999) < 48: return
    fu = [u["id"] for u in units if u["front"] and not u["expand"] and not u["path"]]
    if not fu: return
    mem["fr_t"] = t
    hs = []
    for pid in api.border:
        pr = api.provs.get(pid) or {}
        if pr.get("owner") == "me" and pr.get("supplied") and pr.get("holds"): hs.append(pr["holds"])
    if not hs: return
    hs.sort()
    lim = int(max(40, 0.6 * hs[len(hs) // 4]))
    if abs((mem.get("lim") or 0) - lim) > 5:
        # the limit is set through a unit; one that is not assigned to a single faction's border is not
        # recognisable, so the massing below is renewed afterwards
        api.cmd("front %d max%d" % (fu[0], lim))
        mem["lim"] = lim
    if not mem.get("fw3"):
        if _ok(api.cmd("frontweights 8 0.2")): mem["fw3"] = 1

def _scouts(api, units):
    """Scouts look around while they are fresh and rest at home before they starve."""
    provs = api.provs
    home = [pid for pid, pr in provs.items() if pr.get("owner") == "me" and pr.get("supplied")]
    if not home: return
    fresh = []
    for u in units:
        if u["type"] != "rec" or u["state"] == "routing": continue
        at = provs.get(u["prov"], {})
        mine = at.get("owner") == "me"
        if u["explore"]:
            if u["rdy"] >= 45 and u["str"] >= 60: continue
        else:
            if u["path"]: continue
            if mine:
                if u["rdy"] >= 85 and u["str"] >= 80: fresh.append(u["id"])
                continue
        if mine:
            api.cmd("hold %d" % u["id"])
        else:
            near = min(home, key=lambda p: _dist(provs[p], at))
            if _ok(api.cmd("move %d P%d" % (u["id"], near))): api.count("scout_home")
    if fresh and api.unexplored: api.cmd("explore " + _ids(fresh))

def tick(api):
    api = _A(api)
    mem = api.mem
    allby = dict((u["id"], u) for u in api.units if u.get("dom", 0) == 0)
    units = [u for u in allby.values() if not u.get("at_sea")]
    provs = api.provs
    t = api.t
    if not mem.get("v4"):
        # first call of this file: the running war and its columns go on, the timers start afresh
        mem["v4"] = 1
        for k in ("war_chk", "eco_t", "mkt_t", "rail_t", "mass_t", "fr_t", "trade_t", "refit_t", "pol_t"): mem[k] = -999
        mem.setdefault("ops", {}); mem.setdefault("cols", []); mem.setdefault("bad", [])
    for fn, args, tag in ((_war_policy, (api, units), "war_err"), (_discover, (api,), "disc_err"),
                          (_research, (api,), "res_err"), (_diplo, (api,), "dip_err"),
                          (_trade, (api,), "trade_err"), (_market, (api,), "mkt_err"),
                          (_policies, (api,), "pol_err"), (_depots, (api,), "dep_err"),
                          (_economy, (api,), "eco_err"), (_rails, (api, units), "rail_err"),
                          (_ships, (api,), "ship_err"), (_recruit, (api, units), "rec_err"),
                          (_refit, (api, units), "refit_err"), (_scouts, (api, units), "scout_err")):
        try: fn(*args)
        except Exception: api.count(tag)

    defend = mem.get("defend")
    inop = set()
    for c in mem.get("cols") or []:
        for i in c["ids"]: inop.add(i)
    ops = mem.setdefault("ops", {})
    for key in list(ops.keys()):
        o = ops[key]
        ids = [i for i in o["ids"] if i in allby]
        if not ids or provs.get(int(key), {}).get("owner") == "me" or t - o["start"] > 48 or defend:
            if ids: api.cmd("front " + _ids(ids))
            del ops[key]
        else:
            o["ids"] = ids
            for i in ids: inop.add(i)
    try: _columns(api, units, allby, inop)
    except Exception:
        api.count("camp_err")
    if t % 24 == 0:
        try: _garrison(api, units, inop)
        except Exception: api.count("garr_err")
        # stragglers starving abroad come home
        lost = [u["id"] for u in units if u["id"] not in inop and u["type"] != "rec" and not u["supplied"]
                and u["rdy"] < 10 and not u["path"] and not u["fighting"]
                and provs.get(u["prov"], {}).get("owner") != "me"]
        if lost: api.cmd("move %s P%d" % (_ids(lost), api.capital))

    room_land = _load_ratio(api) < LR_FREE
    neutral = bool(api.neutral_border) and room_land and not defend
    nexp = sum(1 for u in units if u["expand"])
    explim = max(40, int(0.12 * len(units)))
    exp_ids = []; front_ids = []
    for u in units:
        if u["type"] == "rec" or u["id"] in inop or u.get("garrison"): continue
        if u["front"] or u["expand"] or u["explore"] or u["path"]: continue
        if u["state"] in ("moving", "assault", "preparing", "routing", "refitting"): continue
        if neutral and u["type"] in EXP_T and nexp + len(exp_ids) < explim: exp_ids.append(u["id"])
        else: front_ids.append(u["id"])
    if exp_ids: _expand_cmd(api, exp_ids)
    if front_ids: api.cmd("front " + _ids(front_ids))

    if neutral and t - mem.get("reexp_t", -999) >= 48:
        mem["reexp_t"] = t
        n = explim - nexp - len(exp_ids)
        if n > 0 and _neutral_targets(api, 1):
            hz = _hostile_zone(api)
            cand = [u["id"] for u in units if u["front"] and not u["expand"] and u["id"] not in inop
                    and u["type"] in EXP_T and u["str"] >= 60 and u["rdy"] >= 50 and u["prov"] not in hz
                    and u["state"] not in ("moving", "assault", "routing", "pinned")]
            _expand_cmd(api, cand[:n])
            for i in cand[:n]: inop.add(i)
    try: _front_rules(api, units)
    except Exception: api.count("front_err")
    try: _mass(api, units, inop)
    except Exception: api.count("mass_err")

    # walk into empty provinces of the faction we are fighting, and of nobody else
    foe = mem.get("foe")
    if defend or not foe or not _hostile(api, foe): return
    on = api.owner_name or {}
    enemy = api.enemy or {}
    cnt = {}; avail = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
        if u["id"] in inop or u.get("garrison") or u["type"] in ("rec", "mil", "art", "atg", "rkt"): continue
        if u["str"] < 70 or u["rdy"] < 50 or u["state"] in ("routing", "shaken", "moving", "assault", "pinned"): continue
        if provs.get(u["prov"], {}).get("owner") != "me": continue
        avail.setdefault(u["prov"], []).append(u["id"])
    targets = set(c["tgt"] for c in mem.get("cols") or [])
    sent = 0
    for pid in api.border:
        if sent >= 8: break
        pr = provs.get(pid)
        if not pr or len(avail.get(pid, [])) < 2 or cnt.get(pid, 0) < 3: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or not q.get("visible"): continue
            if str(n) in ops or n in targets or on.get(n) != foe: continue
            e = enemy.get(n)
            if e and e.get("n", 0) > 0: continue
            two = [avail[pid].pop(), avail[pid].pop()]
            api.cmd("move %s P%d" % (_ids(two), n))
            ops[str(n)] = {"ids": two, "start": t}
            api.count("free_grab")
            sent += 1
            break
```
