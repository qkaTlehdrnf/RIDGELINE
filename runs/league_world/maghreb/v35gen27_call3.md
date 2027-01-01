The stalemate has three causes. Every strike aims at Austral's 110-190 unit stacks and is called off as too weak (275 times). No victim qualifies, because total border strength is compared instead of weak spots. And 164 provinces stay undeveloped because the people test is too strict.

Changes:
- Foes are chosen by soft border provinces (under about 50 units). Iberia's thin southern flank fits this now.
- Strike forces are sized to about 7 times the defender, with more guns, so the stage's stock lasts. Three strikes may run at once.
- Surplus oil and rubber are sold even at the floor price, keeping a reserve for later discoveries.
- That money goes into first development levels and infrastructure before more infantry.
- Recruiting shifts to cavalry and artillery under a lower cap.
- Banking and gunpowder come earlier; natalist policy until equality.

```python
class _A(object):
    CACHE = ("provs", "owner_name", "enemy", "border", "units", "tree", "neutral_border", "unexplored",
             "pacts", "met", "known", "model", "unit_costs", "can_raise", "refit_cost", "depots",
             "people", "capital", "mem", "me", "offers_in", "economy", "budget", "market", "tech",
             "powers", "wars", "cities")
    def __init__(self, api):
        self.__dict__["_api"] = api
    def __getattr__(self, k):
        v = getattr(self.__dict__["_api"], k)
        if k in _A.CACHE: self.__dict__[k] = v
        return v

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

def _join(ids):
    return ",".join(map(str, ids))

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
INFRA_CAP = [1, 1, 2, 3, 3, 3, 3]

def _age_i(name):
    s = str(name or "ancient").replace("_", "-").replace(" ", "-")
    return AGES.index(s) if s in AGES else 0

DISC = ["iron_working", "siege_engines", "roads", "horse_riding", "irrigation", "galleys", "masonry",
        "crop_rotation", "pikes_crossbows", "trebuchet", "stirrup",
        "banking", "gunpowder", "matchlock", "sailing", "navigation", "grenadiers", "dragoons",
        "castles", "hillmen", "ships_of_the_line",
        "steam_power", "rifling", "railways", "steel_guns", "vaccination", "sanitation",
        "public_schooling", "field_engineering", "ironclads",
        "machine_guns", "fertiliser", "combustion", "heavy_artillery", "tanks", "anti_tank_guns",
        "flight", "bombers", "dreadnoughts", "submarines",
        "assault_rifles", "antibiotics", "green_revolution", "mechanisation", "heavy_armour",
        "rocket_artillery", "jet_engines", "contraception", "carriers",
        "rocketry", "ballistic_missiles", "satellites", "composite_armour", "guided_weapons"]

RESEARCH = ["farming", "logistics", "inf.weapons", "inf.protection", "medicine", "industry",
            "art.weapons", "staffwork", "drill", "discipline", "conscription", "drilling", "mining",
            "grn.weapons", "refining", "cav.weapons", "art.protection", "atg.weapons", "fieldworks",
            "grn.protection", "cav.protection", "mtn.weapons", "arm.weapons", "atg.protection",
            "inf.mobility", "art.mobility", "eng.protection", "arm.protection",
            "eng.weapons", "mtn.protection", "cav.mobility", "grn.mobility", "mtn.mobility"]

MIX_EARLY = [("cav", 0.55), ("inf", 0.40), ("art", 0.05)]
MIX = [("inf", 0.30), ("art", 0.19), ("grn", 0.15), ("atg", 0.08), ("mtn", 0.05),
       ("eng", 0.04), ("arm", 0.08), ("cav", 0.05), ("mil", 0.06)]
# before grenadiers: fewer new spearmen, more guns and horse
MIX_OLD = [("inf", 0.50), ("art", 0.27), ("mtn", 0.03), ("eng", 0.02), ("cav", 0.14), ("mil", 0.04)]
MIX_DEF = [("inf", 0.38), ("art", 0.25), ("atg", 0.10), ("eng", 0.07), ("mtn", 0.05), ("mil", 0.15)]
MIX_LOWMP = [("art", 0.35), ("atg", 0.25), ("arm", 0.25), ("mil", 0.15)]
VAL = {"res": 1.0, "mp": 1.0, "steel": 0.6, "oil": 0.4, "rare": 4.0, "coal": 1.5, "rubber": 0.8}
STRIKE_T = ("grn", "inf", "mtn", "art", "eng", "arm", "mot", "mec", "hvt", "rkt", "cav")
EXP_T = ("cav", "inf", "mot", "mtn", "mil", "grn", "mec")
# a border province held by no more than this strength is a soft spot
SOFT = 5000.0

def _is_disc(api, name):
    return name in (api.tree or {})

def _disc_need(e):
    need = e.get("res_now")
    if need is None:
        c = e.get("cost") or {}
        need = c.get("res", 0) if isinstance(c, dict) else 0
    try: return float(need)
    except Exception: return None

def _power(api, f):
    p = (api.powers or {}).get(f) or {}
    try: return float(p.get("land", 0) or 0)
    except Exception: return 0.0

def _own_n(api):
    return float(api.mem.get("own_now", 0) or 1)

def _threat(api):
    own = _own_n(api)
    best = None; bp = 0
    vic = api.mem.get("victim")
    for f in (api.wars or []):
        pw = _power(api, f)
        lim = 2.2 if f == vic else 1.2
        if pw > lim * own and pw > bp:
            bp = pw; best = f
    return best

def _discover(api):
    tree = api.tree or {}
    api.mem["disc_need"] = 0
    if not tree: return
    busy = [r[0] for r in (api.research or [])]
    if any(_is_disc(api, b) for b in busy):
        api.count("disc_running"); return
    order = DISC + [d for d in tree if d not in DISC]
    cands = []
    for d in order:
        e = tree.get(d)
        if not e or e.get("status") != "open": continue
        if (e.get("gate") or 0) > 0: continue
        cands.append((d, e))
    if not cands: return
    # the lowest age still shut: fill the age before it by the quickest discoveries
    shut = [_age_i(e.get("age")) for e in tree.values()
            if (e.get("gate") or 0) > 0 and e.get("status") != "known"]
    pick = None
    if shut:
        prev = min(shut) - 1
        fill = [(d, e) for d, e in cands if _age_i(e.get("age")) == prev or d == "galleys"]
        if fill:
            bk = 1e18
            for i, (d, e) in enumerate(fill):
                k = float(e.get("hours") or 1) * (1 + 0.04 * i)
                if k < bk: bk = k; pick = (d, e)
    if pick is None:
        for d, e in cands:
            if (e.get("seeped") or 0) < 0.55:
                pick = (d, e); break
    if pick is None: pick = cands[0]
    d, e = pick
    need = _disc_need(e) or 0
    if len(busy) >= 2:
        api.mem["disc_need"] = need; return
    if api.res - need < 10:
        api.mem["disc_need"] = need
        api.count("disc_wait")
        return
    r = str(api.cmd("research " + d))
    if r.startswith("ok"):
        api.count("disc_start")
    else:
        api.mem["disc_need"] = need

def _research(api):
    busy = [r[0] for r in (api.research or [])]
    if len(busy) >= 2: return
    if sum(1 for b in busy if not _is_disc(api, b)) >= 1: return
    if api.t < 100: return
    keep = 60 + (api.mem.get("disc_need", 0) or 0)
    tech = api.tech or {}
    for line in RESEARCH:
        tl = tech.get(line)
        if not tl or tl.get("status") != "open" or line in busy: continue
        if _afford(api, tl.get("cost"), keep):
            if str(api.cmd("research " + line)).startswith("ok"):
                return

def _levy_ratio(api):
    # share of the people under arms against the cap; None before the age of nations
    lv = (api.people or {}).get("levy") or {}
    cap = lv.get("cap"); sh = lv.get("share")
    if not cap or sh is None: return None
    try: return float(sh) / float(cap)
    except Exception: return None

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
        if str(api.cmd("policy %s %s" % (area, ch))).startswith("ok"):
            api.count("policy_" + area + "_" + ch)
    if "equality" in (can.get("family") or []):
        setp("family", "equality")
    elif pol.get("family") == "custom":
        # centuries of growth lie ahead and people are yield, recruits and scholars
        setp("family", "natalist")
    net = api.income or 0
    if (net > 40 and api.res > 1500) or api.res > 50000:
        setp("health", "public")
    lr = _levy_ratio(api)
    svc = pol.get("service")
    if (t > 8000 or mem.get("defend")) and api.mp < 400 and net > 20:
        setp("service", "mass")
    elif lr is not None and lr > 0.9 and api.res > 100000 and api.mp > 3000 and net > 100:
        setp("service", "mass")
    elif svc == "mass" and api.mp > 3000 and not mem.get("defend"):
        if lr is None or api.res < 40000:
            setp("service", "standard")
    elif svc == "light" and (api.mp < 1000 or lr is not None or mem.get("defend")):
        setp("service", "standard")
    elif svc == "standard" and lr is None and api.mp > 3000 and not mem.get("defend"):
        setp("service", "light")

# oil and rubber are kept only as far as later discoveries will need them
KEEP_EARLY = {"steel": 2000, "oil": 6000, "coal": 2500, "rubber": 3000, "rare": 800}
KEEP_MID = {"steel": 2000, "oil": 6000, "coal": 2500, "rubber": 3000, "rare": 1000}
KEEP_G = {"steel": 2500, "oil": 5000, "coal": 2500, "rubber": 2500, "rare": 1500}
WANT_G = (("coal", 2000), ("steel", 2000), ("rubber", 300), ("rare", 200), ("oil", 500))

def _market(api):
    mem = api.mem
    if api.t - mem.get("mkt_t", -999) < 24: return
    mem["mkt_t"] = api.t
    if not api.met: return
    mk = api.market or {}
    st = api.stock or {}
    ai = _age_i(api.age)
    keeps = KEEP_EARLY if ai <= 1 else (KEEP_MID if ai == 2 else KEEP_G)
    for g, keep in keeps.items():
        ex = (st.get(g, 0) or 0) - keep
        m = mk.get(g) or {}
        sp = m.get("sell_price", 0) or 0
        # the price never falls below its floor, so waiting for a better one gains little
        if ex > (50 if ai <= 2 else 200) and sp >= 1.2:
            n = int(min(ex, 3000))
            if str(api.cmd("sell %s %d" % (g, n))).startswith("ok"):
                api.count("sell_" + g)
    # coal is what development of the land runs short of in the early ages
    need = mem.get("disc_need", 0) or 0
    if ai <= 2 and (st.get("coal", 0) or 0) < 24 and api.res > 700 + need:
        m = mk.get("coal") or {}
        n = int(min(40, (m.get("stock", 0) or 0) * 0.9))
        if n >= 8 and str(api.cmd("buy coal %d" % n)).startswith("ok"):
            api.count("buy_coal")
    # buy what blocks development, rails, refits and upgrades
    floor = 6000 + need
    purse = (api.res - floor) * 0.15
    for g, want in WANT_G:
        if purse < 200: break
        w = want if api.res > 40000 else want * 0.25
        w = min(w, keeps.get(g, w))
        lack = w - (st.get(g, 0) or 0)
        m = mk.get(g) or {}
        avail = (m.get("stock", 0) or 0) * 0.9
        n = int(min(lack, avail, purse / 13.5))
        if n < 10: continue
        if str(api.cmd("buy %s %d" % (g, n))).startswith("ok"):
            api.count("buy_" + g)
            purse -= n * 13.5

def _garrison(api, units, inop):
    # the engine's standing order places the men; this only decides how many there are
    provs = api.provs
    here = {}
    garr = []
    for u in units:
        if u["type"] == "rec": continue
        if u.get("garrison"): garr.append(u)
        if not u["path"]: here[u["prov"]] = here.get(u["prov"], 0) + 1
    deficit = 0; total = 0
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or pid == api.capital: continue
        un = pr.get("unrest", 0) or 0
        integ = pr.get("integ", 1)
        if integ is None: integ = 1
        need = int(math.ceil(pr.get("garrison_need", 1) or 1))
        if integ >= 0.999 and un < 0.1: continue
        if need <= 1 and un < 0.12: continue
        total += need
        deficit += max(0, need - here.get(pid, 0))
    moving = sum(1 for u in garr if u["path"])
    want = deficit - moving
    limit = int(0.3 * len(units))
    if want <= 0:
        spare = len(garr) - int(1.5 * total) - 10
        if spare > 0:
            idle = [u["id"] for u in garr if not u["path"]][:spare]
            if idle:
                api.cmd("front " + _join(idle))
                api.count("garr_release", len(idle))
        return
    n = min(want, 300, limit - len(garr))
    if n <= 0: return
    hz = _hzone(api)
    pool = [u for u in units if u["id"] not in inop and not u.get("garrison")
            and u["type"] in ("mil", "inf", "cav", "mtn")
            and u["state"] not in ("assault", "routing", "pinned", "moving", "refitting")
            and u["str"] >= 40
            and not (u["prov"] in hz and u["type"] != "mil")]
    rank = {"mil": 0, "inf": 1, "mtn": 2, "cav": 3}
    pool.sort(key=lambda u: (rank.get(u["type"], 4), 0 if u.get("old") else 1))
    ids = [u["id"] for u in pool[:n]]
    if not ids: return
    if str(api.cmd("garrison " + _join(ids))).startswith("ok"):
        api.count("garrison", len(ids))
        for i in ids: inop.add(i)
    else:
        api.count("garr_refused")

def _refit(api, units):
    mem = api.mem
    if api.t - mem.get("refit_t", -999) < 24: return
    mem["refit_t"] = api.t
    if not api.old_units or api.res < 150: return
    # a better model of a kind is about to come: wait for it, pay once
    coming = set()
    for r in (api.research or []):
        nm = str(r[0])
        if "." in nm: coming.add(nm.split(".")[0])
    rc = api.refit_cost or {}
    provs = api.provs
    stock = api.stock or {}
    budget = (api.res - 60 - (mem.get("disc_need", 0) or 0)) * 0.6
    ids = []
    if api.res > 300000: cap = 700
    elif api.res > 100000: cap = 350
    else: cap = 120
    used = {"steel": 0.0, "oil": 0.0, "rare": 0.0}
    for u in units:
        if not u.get("old") or u.get("fighting") or u.get("dom", 0) != 0: continue
        if u["type"] in coming or u["type"] == "rec": continue
        if not u.get("can_refit", True): continue
        if u["rdy"] < 65: continue
        pr = provs.get(u["prov"], {})
        if pr.get("owner") != "me" or (pr.get("stock", 0) or 0) < 30: continue
        c = rc.get(u["type"]) or {}
        cr = c.get("res", 0) or 0
        if any((c.get(k, 0) or 0) > 0 and (stock.get(k, 0) or 0) < used[k] + (c.get(k, 0) or 0) for k in used):
            continue
        if cr > budget: break
        budget -= cr
        for k in used: used[k] += (c.get(k, 0) or 0)
        ids.append(u["id"])
        if len(ids) >= cap: break
    if ids:
        if str(api.cmd("refit " + _join(ids))).startswith("ok"):
            api.count("refit", len(ids))

def _economy(api):
    mem = api.mem; t = api.t
    if t < 200 or t - mem.get("eco_t", -99) < 12: return
    mem["eco_t"] = t
    eco = api.economy or {}
    works = eco.get("works") or []
    if api.res > 150000: maxw = 80
    elif api.res > 50000: maxw = 50
    elif api.res > 20000: maxw = 40
    elif api.res > 1500: maxw = 30
    else: maxw = 12
    if len(works) >= maxw: return
    net = api.income
    need = mem.get("disc_need", 0) or 0
    if api.res < 130 + need or (net is not None and net < 3 and api.res < 20000): return
    busy = set()
    for w in works:
        try: busy.add(w[1])
        except Exception: pass
    provs = api.provs
    plist = list(eco.get("provs") or [])
    listed = set(p.get("prov") for p in plist)
    # land without any development is not in api.economy; its first level pays back fastest
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or pid in listed or pr.get("harsh"): continue
        plist.append({"prov": pid, "dev": 0, "infra": 0, "room": 1, "agg": 1,
                      "yield_now": pr.get("yield_now", pr.get("y", 0)) or 0, "city": pr.get("city"),
                      "dev_cost": {"res": 50, "coal": 8}, "infra_cost": {"res": 30, "steel": 6},
                      "can_dev": True, "can_infra": True})
    def sc(p):
        s = (p.get("yield_now", 0) or 0) * (p.get("agg", 1) or 1) + (3 if p.get("city") else 0)
        return s / (1.0 + (p.get("dev", 0) or 0))
    plist.sort(key=lambda p: -sc(p))
    n = len(works)
    keep = 70 + need
    rich = api.res > 1200 + need
    icap = INFRA_CAP[_age_i(api.age)]
    look = 500
    st = api.stock or {}
    coal = st.get("coal", 0) or 0
    steel = st.get("steel", 0) or 0
    for p in plist[:look]:
        if n >= maxw or api.res < keep + 30: return
        pid = p.get("prov")
        if pid is None or pid in busy: continue
        pv = provs.get(pid, {})
        if not pv.get("supplied", True): continue
        dev = p.get("dev", 0) or 0
        room = p.get("room", 0) or 0
        hands = pv.get("dev_hands")
        ppl = pv.get("people")
        manned = True
        # a first level that its people work only in part still pays over the centuries left
        hpl = 18 if dev < 1 else (33 if rich else 45)
        if ppl is not None:
            if ppl < hpl * (dev + 1): manned = False
        elif hands is not None and hands < dev: manned = False
        c = p.get("dev_cost")
        if manned and isinstance(c, dict) and dev + 1 <= room and dev < 6 and p.get("can_dev"):
            if coal >= (c.get("coal", 0) or 0) and _afford(api, c, keep):
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    coal -= c.get("coal", 0) or 0
                    api.count("develop"); n += 1; busy.add(pid); continue
        infra = p.get("infra", 0) or 0
        c = p.get("infra_cost")
        if isinstance(c, dict) and infra < icap and (rich or (dev >= 1 and dev + 1 > room)) and p.get("can_infra"):
            if steel >= (c.get("steel", 0) or 0) and _afford(api, c, keep):
                if str(api.cmd("build P%d" % pid)).startswith("ok"):
                    steel -= c.get("steel", 0) or 0
                    api.count("build"); n += 1; busy.add(pid)

def _own_nbrs(pr):
    out = list(pr.get("nbrs", []) or [])
    for s in (pr.get("sea") or []):
        if s not in out: out.append(s)
    return out

def _depot_ids(api):
    out = []
    for k in (api.depots or {}).keys():
        try: out.append(int(k))
        except Exception: pass
    return out

def _depots(api):
    mem = api.mem; t = api.t
    if t < 200 or t - mem.get("dep_t", -999) < 48: return
    mem["dep_t"] = t
    if api.res < 450 + (mem.get("disc_need", 0) or 0): return
    provs = api.provs
    own = [pid for pid, pr in provs.items() if pr.get("owner") == "me"]
    deps = _depot_ids(api)
    if not deps: return
    if any((api.depots.get(d) or api.depots.get(str(d)) or {}).get("opens_in", 0) for d in deps): return
    if len(deps) >= min(30, max(2, len(own) // 14)): return
    owns = set(own)
    dist = {}
    fr = []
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
        hostile = False
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy" and _hostile(api, on.get(n)):
                hostile = True; break
        if not hostile: continue
        danger.add(pid)
        for n in pr.get("nbrs", []):
            danger.add(n)
    for p in api.enemy:
        danger.add(p)
    best = None; bs = -1
    for pid in own:
        d = dist.get(pid)
        if d is None or d < 4 or pid in danger: continue
        pr = provs[pid]
        if not pr.get("supplied", True) or pr.get("harsh"): continue
        s = d + (4 if pr.get("city") else 0) + (pr.get("y", 0) or 0) * 0.3
        if s > bs: bs = s; best = pid
    if best is not None:
        r = str(api.cmd("depot P%d 0.4" % best))
        if r.startswith("ok"): api.count("depot_open")
        else: api.count("depot_fail")

def _rails(api, units):
    mem = api.mem; t = api.t
    if t < 300 or t - mem.get("rail_t", -999) < 72: return
    mem["rail_t"] = t
    known = set(api.known or [])
    road_ok = api.res > 350 + (mem.get("disc_need", 0) or 0)
    if "railways" in known:
        kind = "rail"
        if api.res < 3000 or (api.stock or {}).get("steel", 0) < 200: kind = "road" if road_ok else None
    elif "roads" in known:
        kind = "road" if road_ok else None
    else:
        kind = None
    if not kind: return
    provs = api.provs
    cnt = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    bl = [b for b in api.border if provs.get(b, {}).get("owner") == "me" and provs.get(b, {}).get("supplied", True)]
    # the hungriest border provinces first
    bl.sort(key=lambda b: ((provs[b].get("stock", 0) or 0) >= 100, -cnt.get(b, 0)))
    deps = [d for d in _depot_ids(api) if d in provs]
    if not deps: return
    done = mem.setdefault("rail_done", {})
    kmax = 5 if api.res > 30000 else (2 if api.res > 1500 else 1)
    again = 1000 if kind == "rail" else 3000
    k = 0
    for b in bl[:30]:
        if k >= kmax: break
        pb = provs[b]
        dep = min(deps, key=lambda d: _dist(provs[d], pb))
        if dep == b: continue
        key = "%s:%d:%d" % (kind, dep, b)
        if t - done.get(key, -9999) < again: continue
        done[key] = t
        r = str(api.cmd("%s P%d P%d" % (kind, dep, b)))
        if r.startswith("ok"): api.count("rail_ok"); k += 1
        else: api.count("rail_fail")

def _recruit_city(api):
    cities = list(api.cities or [])
    cap = api.capital
    provs = api.provs
    capok = cap in cities and provs.get(cap, {}).get("supplied", True)
    # every other call: a city close to the front but not on it
    if api.t > 2000 and (api.t // 6) % 2 == 1:
        near = None; bd = 99
        cd = api.city_dist or {}
        for c in cities:
            d = cd.get(c, cd.get(str(c)))
            if d is None or d < 2 or d >= bd: continue
            pr = provs.get(c, {})
            if not pr.get("supplied", True) or (pr.get("unrest", 0) or 0) > 0.5: continue
            bd = d; near = c
        if near is not None: return " P%d" % near
    if capok: return ""
    best = None; by = -1
    for c in cities:
        pr = provs.get(c, {})
        if not pr.get("supplied", True): continue
        y = pr.get("mp", 0) or 0
        if y > by: by = y; best = c
    if best is None: return None
    return " P%d" % best

def _recruit(api, units):
    ib = api.income_by
    net = ib.get("res", api.income) if ib else api.income
    lr = _levy_ratio(api)
    if lr is not None and lr >= 0.999:
        api.count("levy_cap"); return
    suf = _recruit_city(api)
    if suf is None:
        api.count("no_city"); return
    defend = api.mem.get("defend")
    counts = {}
    for u in units: counts[u["type"]] = counts.get(u["type"], 0) + 1
    nrec = counts.get("rec", 0)
    b = api.budget or {}
    intr = b.get("in_training") or 0
    if not isinstance(intr, (int, float)): intr = 0
    if nrec < 5 and intr < 6 and api.res > 8:
        api.cmd("recruit rec" + suf)
        if api.t < 48: return
    own = api.mem.get("own_now", 0) or 0
    need = api.mem.get("disc_need", 0) or 0
    # the land is built up first; only money still idle after that becomes a larger army
    plenty = api.mp > 3000 and api.res > 6000 + need and (net or 0) > 80
    ucap = max(250, (19 if plenty else 14) * own, int(api.res / 50))
    if defend: ucap = int(ucap * 1.5)
    elif api.mem.get("victim"): ucap = int(ucap * 1.25)
    if api.t > 150 and len(units) + intr >= ucap:
        api.count("unit_cap"); return
    # better arms for the men we have come before more men
    if not defend and api.res < 2000 and len(units) > 9 * own and (api.old_units or 0) > 0.15 * len(units):
        api.count("refit_first"); return
    us = b.get("upkeep_share")
    if api.res > 300000: cap = 0.9
    elif api.res > 60000: cap = 0.85
    elif api.res > 15000: cap = 0.72
    elif api.res > 5000: cap = 0.62
    else: cap = 0.55
    if defend: cap = min(0.95, cap + 0.1)
    if api.t > 150 and us is not None and us > cap:
        api.count("upkeep_cap"); return
    bnet = b.get("net_after_training")
    if bnet is not None and bnet < 0 and api.res < -bnet * 400:
        api.count("upkeep_cap"); return
    if net is not None and api.t > 100 and net < 10 and api.res < 300: return
    reserve = 60 if api.t > 300 else 8
    if api.t > 400: reserve = 200
    reserve += need
    mpfloor = 30 if api.t < 300 else 120
    mp0 = api.mp
    ucosts = api.unit_costs or {}
    can = set(api.can_raise or ucosts.keys())
    if api.t < 500 and api.neutral_border and not defend: mix = MIX_EARLY
    elif mp0 < 250: mix = MIX_LOWMP
    elif defend: mix = MIX_DEF
    elif "grn" not in can: mix = MIX_OLD
    else: mix = MIX
    mix = [(ty, s) for ty, s in mix if ty in can]
    if not mix: mix = [("inf", 0.8), ("mil", 0.2)]
    total = max(1, len(units) - nrec)
    st = dict(api.stock or {})
    res = api.res; mp = mp0
    nmax = 40 if res > 60000 else (24 if res > 15000 else (10 if res > 4000 else 6))
    nmax = int(min(nmax, max(0, ucap - len(units) - intr)))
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
        if not str(api.cmd("recruit " + best + suf)).startswith("ok"): return
        c = ucosts.get(best) or {}
        res -= c.get("res", 0) or 0; mp -= c.get("mp", 0) or 0
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - (c.get(k, 0) or 0)
        counts[best] = counts.get(best, 0) + 1
        total += 1

def _victim_locked(api, f):
    m = api.mem
    if not f or f != m.get("victim"): return False
    # a war that has brought nothing for a while may end when the other side asks
    if api.t - m.get("last_win", -9999) > 300: return False
    return api.t - m.get("victim_t", -9999) < 1500

def _worth(api, k):
    if k in ("res", "mp"): return 1.0
    m = (api.market or {}).get(k) or {}
    return max(VAL.get(k, 1), m.get("sell_price", 0) or 0)

def _diplo(api):
    mem = api.mem
    po = mem.setdefault("pact_off", {})
    for o in list(api.offers_in or []):
        try:
            if o.get("kind") in ("pact", "alliance"):
                if _victim_locked(api, o.get("frm")) and not mem.get("defend"):
                    api.cmd("reject %s" % o["id"])
                else:
                    r = str(api.cmd("accept %s" % o["id"]))
                    if r.startswith("ok") and o.get("frm") == mem.get("victim"):
                        mem["victim"] = None
                        mem["own_t"] = api.t
                        api.count("peace_made")
            elif o.get("kind") == "trade":
                if any(str(k).startswith("P") for k in (o.get("you_give") or {})):
                    api.cmd("reject %s" % o["id"]); continue
                get = sum(_worth(api, k) * v for k, v in (o.get("they_give") or {}).items() if not str(k).startswith("P"))
                give = sum(_worth(api, k) * v for k, v in (o.get("you_give") or {}).items())
                ok = get >= give
                for k, v in (o.get("you_give") or {}).items():
                    if _have(api, k) - v < (150 if k in ("res", "mp") else 20): ok = False
                api.cmd(("accept %s" if ok else "reject %s") % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
        except Exception:
            pass
    pacts = api.pacts or {}
    outs = set(o.get("to") for o in (api.offers_out or []))
    sent = 0
    thr = mem.get("defend")
    for f in (api.met or []):
        if f == api.me or sent >= 5: continue
        if f != thr and (_victim_locked(api, f) or f == mem.get("victim")): continue
        p = pacts.get(f)
        if p and not p.get("broken_by") and p.get("kind") != "truce" and (p.get("ends") is None or p.get("ends") - api.t > 90): continue
        # a pact about to lapse is asked for again sooner
        gap = 48 if (f == thr or p) else 96
        if f in outs or api.t - po.get(f, -999) < gap: continue
        api.cmd("offer %s pact" % f)
        if f not in mem.setdefault("said", {}):
            api.cmd("say %s Maghreb offers a pact and wants a quiet border." % f)
            mem["said"][f] = api.t
        po[f] = api.t
        sent += 1

def _dist(a, b):
    return math.hypot((a.get("x", 0) or 0) - (b.get("x", 0) or 0), (a.get("y0", 0) or 0) - (b.get("y0", 0) or 0))

def _hostile(api, f):
    if not f: return False
    p = (api.pacts or {}).get(f)
    return not (p and not p.get("broken_by"))

def _pwin(api, att, dstr, q, bonus, rdy, heavy, dirs=1.0):
    m = api.model or {}
    w = m.get("w"); mu = m.get("mean"); sd = m.get("std")
    if not w or not mu or not sd: return 0.5 if att > 3 * dstr else 0.2
    x = [math.log((att + 1.0) / (dstr + 1.0)), _tdf(q), q.get("fort", 0) or 0,
         1.0 if q.get("city") else 0.0, bonus, rdy, heavy, dirs]
    z = m.get("b", 0)
    for i in range(min(len(w), len(x))):
        z += w[i] * (x[i] - mu[i]) / (sd[i] or 1)
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))

def _border_factions(api, pacted):
    # per faction: border provinces, strength in them, and how much of that border is soft
    provs = api.provs; on = api.owner_name or {}
    enemy = api.enemy or {}
    cnt = {}; st = {}; soft = {}
    seen = set()
    for pid in api.border:
        pr = provs.get(pid)
        if not pr or not pr.get("supplied", True): continue
        for n in _own_nbrs(pr):
            if n in seen: continue
            q = provs.get(n)
            if not q or q.get("owner") != "enemy": continue
            f = on.get(n)
            if not f: continue
            h = _hostile(api, f)
            if pacted and h: continue
            if not pacted and not h: continue
            seen.add(n)
            cnt[f] = cnt.get(f, 0) + 1
            e = enemy.get(n)
            s = e["str"] if e else 150
            st[f] = st.get(f, 0) + s
            if s <= SOFT:
                fort = q.get("fort", 0) or 0
                g = (1.2 - s / SOFT) / ((1.0 + 0.4 * fort) * _tdf(q))
                if fort >= 3: g *= 0.5
                if q.get("harsh"): g *= 0.7
                soft[f] = soft.get(f, 0) + g
    return cnt, st, soft

def _mystr(api, units):
    return sum(u["str"] for u in units if u["type"] in STRIKE_T)

def _pick_foe(api, units):
    # only a neighbour with a weak spot is worth a campaign
    cnt, st, soft = _border_factions(api, False)
    if not cnt: return None
    ms = _mystr(api, units)
    own = _own_n(api)
    best = None; bs = 0
    for f in cnt:
        if st[f] > 0.7 * ms: continue
        if _power(api, f) > 1.6 * own: continue
        sc = soft.get(f, 0)
        if sc > bs: bs = sc; best = f
    return best

def _choose_victim(api, units):
    cnt, st, soft = _border_factions(api, True)
    if not cnt: return None
    # only a rested army with modern arms opens a new war
    strike = [u for u in units if u["type"] in STRIKE_T]
    fit = [u for u in strike if u["rdy"] >= 60 and u["str"] >= 75]
    if len(fit) < 0.6 * max(1, len(strike)): return None
    if (api.old_units or 0) > 0.4 * len(units): return None
    mystr = sum(u["str"] for u in fit)
    own = _own_n(api)
    best = None; bs = 0.4
    for f in cnt:
        # their whole border must not outweigh us, but the war is fought at the soft spots
        if 1.5 * st[f] > mystr: continue
        if _power(api, f) > 1.3 * own: continue
        sc = soft.get(f, 0)
        if sc > bs: bs = sc; best = f
    return best

def _dirs(provs, q):
    return sum(1 for m in (q.get("nbrs") or []) if provs.get(m, {}).get("owner") == "me")

def _new_target(api, foe, near, bad):
    provs = api.provs; on = api.owner_name or {}
    enemy = api.enemy or {}
    taken = api.mem.get("taken") or []
    stages = api.mem.get("taken_st") or []
    # how many of our provinces look on each target: several sides break its cover
    best = None; bs = 1e18
    for pid in api.border:
        if pid in stages: continue
        pr = provs.get(pid)
        if not pr or not pr.get("supplied", True): continue
        stock = pr.get("stock", 0) or 0
        land = set(pr.get("nbrs", []) or [])
        for n in _own_nbrs(pr):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or on.get(n) != foe or n in bad or n in taken: continue
            fort = q.get("fort", 0) or 0
            e = enemy.get(n)
            est = e["str"] if e else 200
            # what the stage can feed must be able to beat what stands there, with a wide margin
            room = 100.0 * min(300, max(40, pr.get("holds", 100) or 0))
            if est * 4 > room: continue
            cost = (est + 50) * _tdf(q) * (1 + 1.0 * fort) * (1.6 if q.get("harsh") else 1.0)
            if fort >= 3: cost *= 2.2
            if n in (pr.get("river") or []): cost *= 1.5
            if n not in land: cost *= 1.4
            if _dirs(provs, q) >= 2: cost *= 0.75
            cost -= 15 * (q.get("y", 0) or 0)
            if q.get("city"): cost -= 60
            if near: cost += 2.0 * _dist(q, near)
            if pr.get("harsh"): cost += 100
            if stock < 200: cost += 3 * (200 - stock)
            if cost < bs: bs = cost; best = (n, pid)
    return best

def _end_camp(api, ids):
    if ids: api.cmd("front " + _join(ids))
    api.mem["camp"] = None; api.mem["camp_end"] = api.t

SLOT_NAMES = ("strikea", "strikeb", "strikec", "striked")

def _campaigns(api, units, byid, inop):
    # runs _campaign once per slot; mem["camp"] / mem["camp_end"] are the slot in hand
    mem = api.mem
    camps = mem.setdefault("camps", [None, None, None, None])
    ends = mem.setdefault("camp_ends", [-999, -999, -999, -999])
    nu = len(units)
    if nu > 8000: n = 4
    elif nu > 2500: n = 3
    elif nu > 800: n = 2
    else: n = 1
    for c in camps:
        if not c: continue
        for i in c["ids"]:
            if i in byid: inop.add(i)
        if c.get("rec") in byid: inop.add(c["rec"])
    for s in range(4):
        if s >= n and not camps[s]: continue
        mem["taken"] = [c["tgt"] for j, c in enumerate(camps) if c and j != s]
        mem["taken_st"] = [c["stage"] for j, c in enumerate(camps) if c and j != s]
        mem["camp"] = camps[s]; mem["camp_end"] = ends[s]; mem["slot"] = s
        try:
            _campaign(api, units, byid, inop)
        except Exception:
            mem["camp"] = None
            api.count("camp_err")
        camps[s] = mem.get("camp"); ends[s] = mem.get("camp_end", -999)
    mem["camp"] = None

def _campaign(api, units, byid, inop):
    mem = api.mem; provs = api.provs; t = api.t
    enemy = api.enemy or {}
    c = mem.get("camp")
    if mem.get("defend"):
        if c:
            ids = [i for i in c["ids"] if i in byid]
            _end_camp(api, ids)
            api.count("camp_abort_defend")
        return
    if c:
        ids = [i for i in c["ids"] if i in byid]
        c["ids"] = ids
        tgt = c["tgt"]; stage = c["stage"]
        pr = provs.get(tgt, {})
        f = (api.owner_name or {}).get(tgt)
        if pr.get("owner") == "me":
            api.count("camp_win")
            mem["last_win"] = t
            # only men still fit go on; the others return to the line and are rested there
            keep = [i for i in ids if byid[i]["str"] >= 50 and byid[i]["mor"] >= 30 and byid[i]["rdy"] >= 35]
            ks = set(keep)
            weak = [i for i in ids if i not in ks]
            if weak: api.cmd("front " + _join(weak))
            nt = _new_target(api, mem.get("foe"), pr, set(mem.get("bad", [])))
            go_on = False
            if nt and len(keep) >= 20:
                e = enemy.get(nt[0])
                est = e["str"] if e else 200
                # a force too small for the next province is replaced by a fresh one
                go_on = sum(byid[i]["str"] for i in keep) >= 3.5 * est
            if go_on:
                c.update({"tgt": nt[0], "stage": nt[1], "ids": keep, "phase": "gather", "t0": t, "fails": 0})
                api.cmd("move %s P%d" % (_join(keep), nt[1]))
            else:
                _end_camp(api, keep)
            for i in keep: inop.add(i)
            return
        if len(ids) < 4 or pr.get("owner") == "neutral" or (f and not _hostile(api, f)):
            _end_camp(api, ids); return
        if provs.get(stage, {}).get("owner") != "me":
            api.count("camp_stage_lost")
            _end_camp(api, ids); return
        for i in ids: inop.add(i)
        rec = c.get("rec")
        if rec in byid:
            inop.add(rec)
            if byid[rec]["prov"] != stage and not byid[rec]["path"]:
                api.cmd("move %d P%d" % (rec, stage))
        ph = c["phase"]
        here = [i for i in ids if byid[i]["prov"] == stage and not byid[i]["path"]]
        if ph == "gather":
            lag = [i for i in ids if byid[i]["prov"] != stage and not byid[i]["path"]
                   and byid[i]["state"] not in ("moving", "routing")]
            if lag: api.cmd("move %s P%d" % (_join(lag), stage))
            if len(here) >= 0.75 * len(ids) or t - c["t0"] > 120:
                if here:
                    r = api.cmd("prepare %s P%d" % (_join(here), tgt))
                    if str(r).startswith("ok"):
                        c["phase"] = "prep"; c["tp"] = t
                        api.count("camp_prep")
                    elif t - c["t0"] > 160:
                        mem.setdefault("bad", []).append(tgt)
                        api.count("camp_prep_fail")
                        _end_camp(api, ids)
                elif t - c["t0"] > 300:
                    api.count("camp_never_there")
                    _end_camp(api, ids)
            return
        if ph == "rest":
            if t - c["tr"] > 72:
                c["phase"] = "gather"; c["t0"] = t
            return
        if ph == "prep":
            late = [i for i in here if byid[i].get("plan", -1) != tgt]
            if late: api.cmd("prepare %s P%d" % (_join(late), tgt))
            lag = [i for i in ids if byid[i]["prov"] != stage and not byid[i]["path"]
                   and byid[i]["state"] not in ("moving", "routing")]
            if lag: api.cmd("move %s P%d" % (_join(lag), stage))
            age = t - c["tp"]
            if age > 150:
                api.count("camp_timeout")
                mem.setdefault("bad", []).append(tgt)
                _end_camp(api, ids)
                return
            pl = [byid[i] for i in here]
            if not pl: return
            e = enemy.get(tgt)
            dstr = e["str"] if e else (0 if pr.get("visible") else 150)
            movers = [u for u in pl if u["type"] not in ("art", "rkt", "atg")]
            if not movers: return
            att = sum(u["str"] for u in pl)
            matt = sum(u["str"] for u in movers)
            rdy = sum(u["rdy"] for u in movers) / (100.0 * len(movers))
            bon = max([u.get("bonus", 0) or 0 for u in movers] + [0])
            if bon > 1.0: bon /= 100.0
            heavy = sum(1 for u in pl if u["type"] in ("art", "eng", "arm")) / float(len(pl))
            p = _pwin(api, att, dstr, pr, bon, rdy, heavy, float(max(1, _dirs(provs, pr))))
            stock = provs.get(stage, {}).get("stock", 0) or 0
            fed = stock >= 150
            strong = att >= 2.5 * dstr and rdy >= 0.65 and fed
            # a weak garrison is overrun before it can be reinforced
            rush = matt > 5 * dstr and age >= 12 and rdy >= 0.6 and stock >= 80 and (pr.get("fort", 0) or 0) < 2
            go = (dstr == 0 and pr.get("visible") and rdy >= 0.4) or rush or \
                 (strong and bon >= 0.4 and p >= 0.45) or \
                 (strong and age > 60 and p >= 0.55) or \
                 (fed and age >= 36 and att > 5 * dstr and rdy >= 0.6)
            if go:
                api.count("camp_launch")
                if rush: api.count("camp_rush")
                api.cmd("move %s P%d" % (_join([u["id"] for u in movers]), tgt))
                arts = [u["id"] for u in pl if u["type"] in ("art", "rkt", "atg")]
                if arts and dstr == 0: api.cmd("hold " + _join(arts))
                # otherwise the guns keep their prepare order and shell the target from the stage
                c["phase"] = "go"; c["tl"] = t
                c["mov"] = [u["id"] for u in movers]
            return
        if ph == "go":
            live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["prov"] != stage]
            mv = [byid[i] for i in c.get("mov", ids) if i in byid]
            spent = bool(mv) and sum(u["rdy"] for u in mv) < 12.0 * len(mv)
            if t - c["tl"] > 60 or (t - c["tl"] > 12 and (not live or spent)):
                api.count("camp_fail")
                api.cmd("move %s P%d" % (_join(ids), stage))
                c["fails"] = c.get("fails", 0) + 1
                if c["fails"] >= 2:
                    mem.setdefault("bad", []).append(tgt)
                    _end_camp(api, ids)
                else:
                    c["phase"] = "rest"; c["tr"] = t
        return
    foe = mem.get("foe")
    if not foe or not _hostile(api, foe): return
    if t - mem.get("camp_end", -999) < 18: return
    nt = _new_target(api, foe, None, set(mem.get("bad", [])))
    slot = mem.get("slot", 0)
    if not nt:
        # a further slot without a target of its own says nothing about the foe
        if slot == 0 and not mem.get("taken"):
            mem["foe_fail"] = mem.get("foe_fail", 0) + 1
            api.count("no_target")
        return
    tgt, stage = nt
    sp = provs.get(stage, {})
    e = enemy.get(tgt)
    est = e["str"] if e else 200
    fighters = [u for u in units if u["id"] not in inop and u["type"] in STRIKE_T
                and u.get("dom", 0) == 0
                and u["str"] >= 75 and u["rdy"] >= 60 and u.get("mor", 70) >= 45
                and u["state"] not in ("routing", "shaken", "assault", "pinned", "refitting")
                and not u["expand"] and not u["explore"]]
    # as many men as the job asks, no more: an assault burns the stage's stock by the head
    feeds = int(sp.get("holds", 100) or 0)
    kmax = max(40, min(feeds, 300))
    share = 0.3 if slot == 0 or len(units) > 5000 else 0.12
    asked = max(40, int(7.0 * est / 100.0) + 10)
    k = int(min(kmax, asked, max(16, share * len(units))))
    dcache = {}
    def dd(u):
        p = u["prov"]
        v = dcache.get(p)
        if v is None:
            v = _dist(provs.get(p, {}), sp); dcache[p] = v
        return v
    fighters.sort(key=lambda u: (dd(u) + (6 if u.get("old") else 0)))
    # guns outrange the defenders and ignore most of a fort
    gshare = 3 if (provs.get(tgt, {}).get("fort", 0) or 0) >= 1 else 5
    guns = [u for u in fighters if u["type"] in ("art", "rkt")][:max(4, k // gshare)]
    gs = set(u["id"] for u in guns)
    pick = guns + [u for u in fighters if u["id"] not in gs and u["type"] not in ("art", "rkt")][:k - len(guns)]
    if len(pick) < 12: return
    if e and sum(u["str"] for u in pick) < 3.0 * est:
        api.count("camp_too_weak"); return
    ids = [u["id"] for u in pick]
    # the ordinary garrison of the stage makes room for the strike force
    ps = set(ids)
    others = [u["id"] for u in units if u["prov"] == stage and u["id"] not in ps and u["id"] not in inop
              and not u["path"] and not u.get("fighting") and u["type"] != "rec"]
    over = len(others) + len(ids) - int(1.3 * max(60, feeds))
    if over > 0 and others:
        _send_rest(api, others[:over], stage, units, inop)
    api.cmd("move %s P%d" % (_join(ids), stage))
    api.cmd("group %s %s" % (SLOT_NAMES[slot], _join(ids)))
    recs = [u for u in units if u["type"] == "rec" and u["id"] not in inop]
    rec = None
    if recs:
        recs.sort(key=dd); rec = recs[0]["id"]
        api.cmd("move %d P%d" % (rec, stage))
    mem["camp"] = {"tgt": tgt, "stage": stage, "ids": ids, "phase": "gather", "t0": t, "rec": rec, "fails": 0}
    api.count("camp_start")
    for i in ids: inop.add(i)
    if rec: inop.add(rec)

def _send_rest(api, ids, src, units, inop):
    # send these units to the nearest stocked provinces behind the line that can feed them
    provs = api.provs; mem = api.mem
    rest = mem.setdefault("resting", {})
    load = api.__dict__.get("_restload")
    if load is None:
        load = {}
        for u in units:
            path = u.get("path")
            p = u["prov"]
            if path:
                try: p = path[-1]
                except Exception: pass
            load[p] = load.get(p, 0) + 1
        api.__dict__["_restload"] = load
    sp = provs.get(src, {})
    bord = set(api.border or [])
    dest = []
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or pid == src or pid in bord: continue
        if not pr.get("supplied", True) or pr.get("harsh") or (pr.get("stock", 0) or 0) < 250: continue
        room = int(0.9 * (pr.get("holds", 60) or 0)) - load.get(pid, 0)
        if room < 5: continue
        dest.append((_dist(pr, sp), pid, room))
    dest.sort()
    i = 0
    for d, pid, room in dest:
        part = ids[i:i + room]
        if not part: break
        i += room
        if str(api.cmd("move %s P%d" % (_join(part), pid))).startswith("ok"):
            load[pid] = load.get(pid, 0) + len(part)
            api.count("rested", len(part))
            for k in part:
                rest[str(k)] = api.t
                inop.add(k)

def _rotate(api, units, byid, inop):
    mem = api.mem; t = api.t; provs = api.provs
    rest = mem.setdefault("resting", {})
    back = []
    for k in list(rest.keys()):
        i = int(k); u = byid.get(i)
        if not u: del rest[k]; continue
        if (mem.get("defend") and u["rdy"] >= 50) or (u["rdy"] >= 80 and u["str"] >= 70 and not u["path"]) or t - rest[k] > 200:
            del rest[k]; back.append(i)
        else:
            inop.add(i)
    if back: api.cmd("front " + _join(back))
    if t % 12: return
    by = {}
    for u in units:
        if u["type"] == "rec" or u["path"]: continue
        by.setdefault(u["prov"], []).append(u)
    for p, us in by.items():
        pr = provs.get(p, {})
        mine = pr.get("owner") == "me"
        if mine:
            if (pr.get("stock", 0) or 0) >= 30: continue
            lim = 45; n = len(us) - int(0.5 * (pr.get("holds", 100) or 0))
        else:
            lim = 15; n = len(us)
        if n <= 0: continue
        tired = [u for u in us if u["id"] not in inop and u["rdy"] < lim and not u.get("garrison")
                 and u["state"] not in ("routing", "refitting", "moving")]
        tired.sort(key=lambda u: u["rdy"])
        ids = [u["id"] for u in tired[:n]]
        if ids: _send_rest(api, ids, p, units, inop)

def _front_cap(api, units):
    # no border province may be given more units than it feeds; the surplus waits behind the line
    mem = api.mem
    if api.t - mem.get("fcap_t", -999) < 24: return
    provs = api.provs
    hs = sorted((provs[b].get("holds", 0) or 0) for b in api.border if provs.get(b, {}).get("owner") == "me")
    if not hs: return
    low = hs[len(hs) // 4]
    cap = int(max(15, min(400, 0.6 * low)))
    fu = [u["id"] for u in units if u["front"] and not u["expand"] and not u["path"]]
    if not fu: return
    mem["fcap_t"] = api.t
    if str(api.cmd("front %d max%d" % (fu[0], cap))).startswith("ok"): api.count("front_cap")
    else: api.count("front_cap_fail")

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
            s = 3 * (q.get("y", 0) or 0) + (q.get("mp", 0) or 0) + 2 * ((q.get("steel", 0) or 0) + (q.get("oil", 0) or 0)) + 5 * (q.get("rare", 0) or 0)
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
    for p in (api.enemy or {}):
        z.add(p)
        for n in provs.get(p, {}).get("nbrs", []): z.add(n)
    api.__dict__["_hzc"] = z
    return z

def _hzone(api):
    z = api.__dict__.get("_hzc")
    if z is None: z = _hostile_zone(api)
    return z

def _expand_cmd(api, ids):
    if not ids: return
    tg = _neutral_targets(api, 12)
    if tg and len(ids) >= 3:
        chunks = len(tg) + 1
        sz = max(2, len(ids) // chunks)
        i = 0
        for n in tg:
            part = ids[i:i + sz]
            if not part: break
            api.cmd("expand %s P%d x2" % (_join(part), n))
            i += sz
        if ids[i:]: api.cmd("expand %s x2" % _join(ids[i:]))
    else:
        api.cmd("expand %s x2" % _join(ids))

def _count_own(api):
    pe = api.people or {}
    n = pe.get("provinces")
    if isinstance(n, (int, float)) and n > 0: return int(n)
    own = 0
    for pr in api.provs.values():
        if pr.get("owner") == "me": own += 1
    return own

def _defence(api):
    mem = api.mem; t = api.t
    if t - mem.get("def_chk", -999) < 12: return
    mem["def_chk"] = t
    thr = _threat(api)
    old = mem.get("defend")
    if thr:
        if old != thr:
            api.count("defend_on")
            mem["foe"] = None
            if mem.get("victim") == thr: mem["victim"] = None
            sd = mem.setdefault("def_said", {})
            if thr not in sd:
                api.cmd("say %s Maghreb asks for a pact; let our border be quiet." % thr)
                sd[thr] = t
        mem["defend"] = thr
        mem["def_t"] = t
    elif old and t - mem.get("def_t", t) > 96:
        mem["defend"] = None
        api.count("defend_off")
        api.cmd("frontweights 3 0.5")

def _war_policy(api, units):
    mem = api.mem; t = api.t
    if t - mem.get("own_chk", -999) >= 24 or "own_now" not in mem:
        mem["own_chk"] = t
        own = _count_own(api)
        mem["own_now"] = own
        if own > mem.get("own_max", 0):
            mem["own_max"] = own; mem["own_t"] = t
    try: _defence(api)
    except Exception: api.count("def_err")
    if mem.get("defend"): return
    if t < 300 or t - mem.get("war_chk", -999) < 24: return
    mem["war_chk"] = t
    stalled = t - mem.get("own_t", 0) > 150
    v = mem.get("victim")
    if v and _hostile(api, v):
        cnt, st, soft = _border_factions(api, False)
        if cnt.get(v, 0) > 0 and t - mem.get("last_win", mem.get("victim_t", t)) < 500:
            mem["foe"] = v
            return
        if t - mem.get("victim_t", t) > 300:
            api.cmd("offer %s pact" % v)
            api.count("peace_offer")
            mem["victim"] = None
            mem["own_t"] = t
            return
    if not stalled: return
    if _pick_foe(api, units): return
    if api.neutral_border and t < 1500: return
    if len(api.wars or []) >= 2: return
    nv = _choose_victim(api, units)
    if nv:
        api.cmd("break %s" % nv)
        api.count("break")
        mem["victim"] = nv; mem["victim_t"] = t; mem["foe"] = nv
        mem["foe_t"] = t; mem["last_win"] = t; mem["bad"] = []; mem["foe_fail"] = 0
    else:
        api.count("no_victim")

def _start_v4(api):
    # once, when these orders take over: look afresh for a foe with a weak spot, build at once
    mem = api.mem
    if mem.get("v4"): return
    mem["v4"] = 1
    mem["bad"] = []
    mem["foe"] = None
    mem["foe_fail"] = 0
    mem["own_t"] = api.t - 200
    mem["war_chk"] = -999
    mem["eco_t"] = -99
    mem["mkt_t"] = -999
    mem["pol_t"] = -999
    if not mem.get("defend"): api.cmd("frontweights 3 0.5")

def tick(api):
    api = _A(api)
    mem = api.mem
    units = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea")]
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
    t = api.t
    try: _start_v4(api)
    except Exception: api.count("start_err")
    try: _war_policy(api, units)
    except Exception: api.count("war_err")
    try: _market(api)
    except Exception: api.count("mkt_err")
    try: _discover(api)
    except Exception: api.count("disc_err")
    try: _research(api)
    except Exception: api.count("res_err")
    try: _diplo(api)
    except Exception: api.count("dip_err")
    try: _policies(api)
    except Exception: api.count("pol_err")
    try: _depots(api)
    except Exception: api.count("dep_err")
    try: _rails(api, units)
    except Exception: api.count("rail_err")
    try: _refit(api, units)
    except Exception: api.count("refit_err")
    try: _economy(api)
    except Exception: api.count("eco_err")
    try: _recruit(api, units)
    except Exception: api.count("rec_err")

    defend = mem.get("defend")
    if t >= 150 and not defend:
        foe = mem.get("foe")
        if not foe or not _hostile(api, foe) or mem.get("foe_fail", 0) > 8 or \
                t - max(mem.get("last_win", 0), mem.get("foe_t", 0)) > 360:
            if foe and foe == mem.get("victim"):
                # a pact just broken still runs for a day: the victim stays the foe
                nf = foe
            else:
                nf = _pick_foe(api, units)
            if nf != foe:
                mem["foe"] = nf; mem["foe_t"] = t; mem["bad"] = []; mem["last_win"] = t
            else:
                mem["foe_t"] = t; mem["bad"] = []
            mem["foe_fail"] = 0

    inop = set(u["id"] for u in units if u.get("garrison"))
    ops = mem.setdefault("ops", {})
    for tgt in list(ops.keys()):
        o = ops[tgt]
        ids = [i for i in o["ids"] if i in byid]
        if not ids or provs.get(tgt, {}).get("owner") == "me" or t - o["start"] > 36 or defend:
            if ids: api.cmd("front " + _join(ids))
            del ops[tgt]
        else:
            o["ids"] = ids
            for i in ids: inop.add(i)
    for c in (mem.get("camps") or []):
        if c:
            for i in c["ids"]: inop.add(i)

    try: _rotate(api, units, byid, inop)
    except Exception: api.count("rot_err")
    try: _front_cap(api, units)
    except Exception: api.count("fcap_err")

    if t >= 150:
        try: _campaigns(api, units, byid, inop)
        except Exception: api.count("camps_err")

    if t >= 200 and t % 24 == 0:
        try: _garrison(api, units, inop)
        except Exception: api.count("garr_err")

    exp_ids = []; front_ids = []; scout_ids = []
    neutral = bool(api.neutral_border)
    unexpl = bool(api.unexplored)
    ncav_explore = 0
    for u in units:
        if u["explore"] and u["type"] != "rec": ncav_explore += 1
    for u in units:
        if u["id"] in inop: continue
        if u["front"] or u["expand"] or u["explore"] or u["path"]: continue
        if u["state"] in ("moving", "assault", "preparing", "routing", "refitting"): continue
        if u["type"] == "rec": scout_ids.append(u["id"])
        elif neutral and u["type"] in EXP_T and not defend and u["rdy"] >= 50:
            if u["type"] == "cav" and t < 1200 and ncav_explore < 8 and unexpl:
                api.cmd("explore %d" % u["id"]); ncav_explore += 1
            else:
                exp_ids.append(u["id"])
        else: front_ids.append(u["id"])
    if scout_ids:
        api.cmd(("explore " if unexpl else "front ") + _join(scout_ids))
    if exp_ids: _expand_cmd(api, exp_ids)
    if front_ids: api.cmd("front " + _join(front_ids))

    if defend and t - mem.get("fmax_t", -999) >= 72:
        mem["fmax_t"] = t
        api.cmd("frontweights 4 0.2")

    if neutral and not defend and t - mem.get("reexp_t", -999) >= 24:
        mem["reexp_t"] = t
        hz = _hzone(api)
        cand = [u["id"] for u in units if u["front"] and not u["expand"] and u["id"] not in inop
                and u["type"] in EXP_T and u["str"] >= 60 and u["rdy"] >= 60 and u["prov"] not in hz
                and u["state"] not in ("moving", "assault", "routing", "pinned", "refitting")]
        if t < 1200: frac = 0.9; lim = 400
        elif t < 6000: frac = 0.4; lim = 200
        else: frac = 0.15; lim = 120
        cand = cand[:min(lim, int(len(cand) * frac) + 1)] if cand else []
        if cand: _expand_cmd(api, cand)

    if t < 72 or defend: return
    on = api.owner_name or {}
    enemy = api.enemy or {}
    foe = mem.get("foe")
    cnt = {}; avail = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
        if u["id"] in inop or u["type"] in ("rec", "mil", "art", "atg"): continue
        if u["str"] < 80 or u["rdy"] < 60 or u["state"] in ("routing", "shaken", "moving", "assault", "pinned", "refitting"): continue
        if provs.get(u["prov"], {}).get("owner") != "me": continue
        avail.setdefault(u["prov"], []).append(u)
    sent = 0
    smax = 12 if len(units) > 5000 else 6
    for pid in api.border:
        if sent >= smax: break
        pr = provs.get(pid)
        if not pr or pid not in avail or cnt.get(pid, 0) < 2: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or not q.get("visible") or n in ops: continue
            f = on.get(n)
            if not _hostile(api, f) or (foe and f != foe): continue
            e = enemy.get(n)
            if e and e.get("n", 0) > 0: continue
            if not avail[pid]: break
            # a few men together, so that one stray enemy does not throw them back
            party = [avail[pid].pop() for _ in range(min(5, len(avail[pid])))]
            ids = [u["id"] for u in party]
            api.cmd("move %s P%d" % (_join(ids), n))
            ops[n] = {"ids": ids, "start": t}
            api.count("free_grab")
            cnt[pid] -= len(ids); sent += 1
            break
```
