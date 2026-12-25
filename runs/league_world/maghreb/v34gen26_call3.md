The review shows my building programme was choked: five refusals ("already at the top level") ended every pass, so 97 provinces stay undeveloped and only 5171 of 132737 res went into works. I now remember refused sites and build everywhere else. Idle oil and rubber are sold down even at low prices. All old units are refitted quickly; recruiting is capped lower. The front limit follows the poorer border provinces, so the dry stacks thin out. Research goes to the gunpowder age before castles and hillmen. Pacts are renewed with everyone except Sahelia, whose border is the weakest per province (about 2300 strength against 6300 to 8000 elsewhere): I break that pact and attack with refitted groups sized to the defender, so they do not eat their stage empty.

```python
class _A(object):
    CACHE = ("provs", "owner_name", "enemy", "border", "units", "tree", "neutral_border", "unexplored",
             "pacts", "met", "known", "model", "unit_costs", "can_raise", "refit_cost", "depots",
             "people", "capital", "mem", "me", "offers_in", "economy", "budget", "market", "tech",
             "powers", "wars", "cities", "overseas", "age", "losses", "stats")
    def __init__(self, api):
        self.__dict__["_api"] = api
    def __getattr__(self, k):
        v = getattr(self.__dict__["_api"], k)
        if k in _A.CACHE: self.__dict__[k] = v
        return v

AGES = {"ancient": 0, "medieval": 1, "gunpowder": 2, "industrial": 3, "great-war": 4, "great_war": 4,
        "modern": 5, "space": 6}
DEV_MAX = (3, 3, 4, 5, 6, 6, 6)
INF_MAX = (1, 1, 2, 3, 3, 3, 3)

def _agei(api):
    return AGES.get(str(api.age), 0)

def _ok(r):
    return str(r).startswith("ok")

def _js(ids):
    return ",".join(map(str, ids))

def _tdf(pr):
    c = str(pr.get("terrain", "p"))[:1]
    return {"m": 2.0, "h": 1.5, "f": 1.25}.get(c, 1.0)

def _dist(a, b):
    return math.hypot((a.get("x", 0) or 0) - (b.get("x", 0) or 0), (a.get("y0", 0) or 0) - (b.get("y0", 0) or 0))

def _have(api, k):
    if k == "res": return api.res
    if k == "mp": return api.mp
    return (api.stock or {}).get(k, 0) or 0

def _afford(api, cost, keep):
    if not cost: return False
    for k, v in cost.items():
        if k == "res":
            if api.res - v < keep: return False
        elif k != "mp":
            if _have(api, k) < v: return False
    return True

def _need(api):
    return api.mem.get("disc_need", 0) or 0

def _hostile(api, f):
    if not f: return False
    p = (api.pacts or {}).get(f)
    return not (p and not p.get("broken_by"))

def _own_nbrs(pr):
    out = list(pr.get("nbrs", []) or [])
    for s in (pr.get("sea") or []):
        if s not in out: out.append(s)
    return out

def _power(api, f):
    p = (api.powers or {}).get(f) or {}
    try: return float(p.get("land", 0) or 0)
    except Exception: return 0.0

def _own_n(api):
    return float(api.mem.get("own_now", 0) or 1)

def _levy_ratio(api):
    lv = (api.people or {}).get("levy") or {}
    cap = lv.get("cap"); sh = lv.get("share")
    if not cap or sh is None: return None
    try: return float(sh) / float(cap)
    except Exception: return None

# ------------------------------------------------------------------ research
DISC = ["iron_working", "siege_engines", "roads", "horse_riding", "masonry", "galleys", "irrigation",
        "crop_rotation", "pikes_crossbows", "trebuchet", "sailing", "stirrup",
        "banking", "gunpowder", "navigation", "matchlock", "grenadiers",
        "steam_power", "rifling", "vaccination", "sanitation", "railways", "steel_guns",
        "public_schooling", "dragoons", "ships_of_the_line",
        "machine_guns", "fertiliser", "combustion", "heavy_artillery", "tanks", "anti_tank_guns",
        "flight", "bombers", "field_engineering", "ironclads", "castles", "hillmen",
        "dreadnoughts", "submarines",
        "assault_rifles", "mechanisation", "heavy_armour", "rocket_artillery", "antibiotics",
        "green_revolution", "jet_engines", "contraception", "carriers",
        "rocketry", "ballistic_missiles", "satellites", "composite_armour", "guided_weapons"]

RESEARCH = ["farming", "conscription", "logistics", "industry", "inf.weapons", "inf.protection",
            "art.weapons", "discipline", "drilling", "drill", "medicine", "mining", "grn.weapons", "staffwork",
            "art.protection", "refining", "atg.weapons", "inf.mobility", "art.mobility", "fieldworks",
            "grn.protection", "cav.weapons", "cav.protection", "mtn.weapons", "arm.weapons", "atg.protection",
            "eng.protection", "arm.protection",
            "eng.weapons", "mtn.protection", "cav.mobility", "grn.mobility", "mtn.mobility"]

def _disc_cost(e):
    need = e.get("res_now")
    if need is None:
        c = e.get("cost") or {}
        need = c.get("res", 0) if isinstance(c, dict) else 0
    try: return float(need)
    except Exception: return 0.0

def _discover(api):
    tree = api.tree or {}
    api.mem["disc_need"] = 0
    if not tree: return
    res = api.research or []
    running = [r for r in res if r[0] in tree]
    cands = []
    for d in DISC + [x for x in tree if x not in DISC]:
        e = tree.get(d)
        if e and e.get("status") == "open" and not (e.get("gate") or 0) > 0:
            cands.append((d, e))
    pick = None
    for d, e in cands:
        # what has nearly seeped in comes by itself: work on something else
        if (e.get("seeped") or 0) < 0.7:
            pick = (d, e); break
    if pick is None and cands: pick = cands[0]
    if running:
        api.count("disc_running")
        if pick and (running[0][2] or 0) < 240:
            api.mem["disc_need"] = 0.7 * _disc_cost(pick[1])
        return
    if not pick: return
    need = _disc_cost(pick[1])
    if len(res) >= 2 or api.res - need < 10:
        api.mem["disc_need"] = need
        api.count("disc_wait"); return
    if _ok(api.cmd("research " + pick[0])): api.count("disc_start")
    else: api.mem["disc_need"] = need

def _research(api):
    tree = api.tree or {}
    busy = [r[0] for r in (api.research or [])]
    if len(busy) >= 2 or any(b not in tree for b in busy): return
    keep = 100 + _need(api)
    tech = api.tech or {}
    for line in RESEARCH:
        tl = tech.get(line)
        if not tl or tl.get("status") != "open" or line in busy: continue
        if _afford(api, tl.get("cost"), keep):
            if _ok(api.cmd("research " + line)): return

# ------------------------------------------------------------------ people
def _policies(api):
    mem = api.mem; t = api.t
    if t - mem.get("pol_t", -999) < 48: return
    mem["pol_t"] = t
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    def setp(area, ch):
        if pol.get(area) == ch or ch not in (can.get(area) or []): return
        if _ok(api.cmd("policy %s %s" % (area, ch))): api.count("policy_" + area + "_" + ch)
    ag = _agei(api)
    known = set(api.known or []) | set(api.practice or [])
    if "equality" in (can.get("family") or []) or pol.get("family") == "equality":
        setp("family", "equality")
    elif "crop_rotation" in known:
        setp("family", "natalist")
    setp("settle", "rural" if ag < 3 else "mixed")
    # one unit holds a province before the age of nations: press integration while that lasts
    setp("rule", "assimilate" if ag < 3 else "direct")
    net = api.income or 0
    if (net > 40 and api.res > 1500) or api.res > 50000: setp("health", "public")
    lr = _levy_ratio(api)
    if ag < 3:
        if api.mp > 2500 and not mem.get("defend"): setp("service", "light")
        elif api.mp < 300: setp("service", "mass" if mem.get("defend") else "standard")
    else:
        if (mem.get("defend") and api.mp < 400 and net > 20) or (lr is not None and lr > 0.9 and net > 100):
            setp("service", "mass")
        elif pol.get("service") == "light" or (api.mp > 3000 and (lr is None or lr < 0.3)):
            setp("service", "standard")

# ------------------------------------------------------------------ market
def _market(api):
    mem = api.mem
    if api.t - mem.get("mkt_t", -999) < 24: return
    mem["mkt_t"] = api.t
    if not api.met: return
    mk = api.market or {}
    ag = _agei(api)
    rich = api.res > 4000
    if ag <= 1: keep = {"steel": 600, "oil": 1000, "rubber": 500, "rare": 200, "coal": 1200}
    elif ag == 2: keep = {"steel": 900, "oil": 1500, "rubber": 800, "rare": 300, "coal": 1200}
    else: keep = {"steel": 2500, "oil": 4000, "rubber": 1500, "rare": 1200, "coal": 2500}
    for g, k in keep.items():
        ex = _have(api, g) - k
        sp = (mk.get(g) or {}).get("sell_price", 0) or 0
        if ex >= 10 and sp >= (1.3 if g in ("oil", "rubber") else 1.8):
            n = int(min(ex, 400 if ag < 3 else 2000))
            if _ok(api.cmd("sell %s %d" % (g, n))): api.count("sell_" + g)
    if ag <= 1:
        if rich: want = (("steel", 400), ("coal", 450), ("rare", 25))
        else: want = (("coal", 100), ("steel", 150))
    elif ag == 2: want = (("coal", 500), ("steel", 600), ("rare", 40)) if rich else (("coal", 250), ("steel", 300))
    else: want = (("coal", 900), ("steel", 900), ("oil", 400), ("rubber", 200), ("rare", 100))
    purse = (api.res - 100 - _need(api)) * 0.3
    for g, w in want:
        if purse < 30: break
        m = mk.get(g) or {}
        lack = w - _have(api, g)
        avail = (m.get("stock", 0) or 0) * 0.9
        n = int(min(lack, avail, purse / 13.5))
        if n < 4: continue
        if _ok(api.cmd("buy %s %d" % (g, n))):
            api.count("buy_" + g)
            purse -= n * 13.5

# ------------------------------------------------------------------ works
def _economy(api):
    mem = api.mem; t = api.t
    if t - mem.get("eco_t", -99) < 12: return
    mem["eco_t"] = t
    eco = api.economy or {}
    works = eco.get("works") or []
    r = api.res
    maxw = 80 if r > 50000 else (50 if r > 10000 else (40 if r > 4000 else (20 if r > 1500 else 8)))
    n = len(works)
    if n >= maxw: return
    net = api.income
    if net is not None and net < 3 and r < 20000: return
    keep = 100 + _need(api)
    if r < keep + 50: return
    busy = set()
    for w in works:
        try: busy.add(w[1])
        except Exception: pass
    rows = {}
    for p in (eco.get("provs") or []): rows[p.get("prov")] = p
    ag = _agei(api); dmax = DEV_MAX[ag]; imax = INF_MAX[ag]
    # sites the engine refused as finished: {verb+province: [age, level]}
    full = mem.setdefault("full", {})
    def closed(verb, pid, lev):
        f = full.get("%s%d" % (verb, pid))
        return bool(f) and f[0] == ag and lev >= f[1]
    rich = r > 3000
    cand = []
    for pid, pr in api.provs.items():
        if pr.get("owner") != "me" or pid in busy or not pr.get("supplied", True): continue
        integ = pr.get("integ", 1)
        if integ is None: integ = 1
        if (pr.get("unrest", 0) or 0) > 0.5: continue
        row = rows.get(pid) or {}
        d = pr.get("dev", 0) or 0; inf = pr.get("infra", 0) or 0
        room = row.get("room")
        if room is None: room = (2 if pr.get("city") else 1) + 1.5 * inf
        ppl = pr.get("people")
        # the part of the next level that the people there can work
        hands = 0.0 if ppl is None else max(0.0, min(1.0, ppl / 50.0 - d))
        manned = hands >= (0.4 if rich else 0.9)
        y = pr.get("y", 0) or 0
        done = False
        if manned and d < dmax and d + 1 <= room and not closed("develop", pid, d):
            gain = (0.3 * y + 0.8) * hands * (0.3 + 0.7 * integ) - 0.12 * (2 * d + 1)
            c = row.get("dev_cost") or {"res": 50 * (d + 1), "coal": 8 * (d + 1)}
            if gain > 0.08:
                cand.append((gain / (100.0 * (d + 1)), "develop", pid, c, d)); done = True
        if not done and inf < imax and (manned or rich) and not closed("build", pid, inf):
            c = row.get("infra_cost") or {"res": 30 * (inf + 1), "steel": 6 * (inf + 1)}
            gain = 0.15 * y + 0.4
            cand.append((gain / (90.0 * (inf + 1)), "build", pid, c, inf))
    cand.sort(key=lambda x: -x[0])
    fails = 0
    for s, verb, pid, c, lev in cand[:300]:
        if n >= maxw or fails > 40: return
        if not _afford(api, c, keep): continue
        a = api.cmd("%s P%d" % (verb, pid))
        if _ok(a):
            api.count(verb); n += 1
        else:
            fails += 1
            if "top level" in str(a): full["%s%d" % (verb, pid)] = [ag, lev]

def _depot_ids(api):
    out = []
    for k in (api.depots or {}).keys():
        try: out.append(int(k))
        except Exception: pass
    return out

def _depots(api, units):
    mem = api.mem; t = api.t
    if t - mem.get("dep_t", -999) < 48: return
    mem["dep_t"] = t
    if api.res < 300 + _need(api): return
    provs = api.provs
    own = set(pid for pid, pr in provs.items() if pr.get("owner") == "me")
    deps = _depot_ids(api)
    if not deps: return
    if any((api.depots.get(d) or api.depots.get(str(d)) or {}).get("opens_in", 0) for d in deps): return
    if len(deps) >= min(30, max(2, len(own) // 8)): return
    pe = api.people or {}
    crowded = (pe.get("load") or 0) > 0.85 * (pe.get("admin") or 1e9)
    dmin = 2 if crowded else 3
    dist = {}; fr = []
    for d in deps:
        if d in own: dist[d] = 0; fr.append(d)
    while fr:
        nf = []
        for p in fr:
            for n in _own_nbrs(provs.get(p, {})):
                if n in own and n not in dist:
                    dist[n] = dist[p] + 1; nf.append(n)
        fr = nf
    cnt = {}
    for u in units: cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    best = None; bs = -1
    for pid in own:
        d = dist.get(pid)
        if d is None or d < dmin: continue
        pr = provs[pid]
        if not pr.get("supplied", True) or pr.get("harsh"): continue
        if any(provs.get(n, {}).get("owner") == "enemy" for n in _own_nbrs(pr)): continue
        near = sum(cnt.get(n, 0) for n in _own_nbrs(pr)) + cnt.get(pid, 0)
        s = min(d, 6) + (3 if pr.get("city") else 0) + min(5.0, near / 40.0)
        if s > bs: bs = s; best = pid
    if best is not None:
        api.count("depot_open" if _ok(api.cmd("depot P%d 0.3" % best)) else "depot_fail")

def _rails(api, units):
    mem = api.mem; t = api.t
    if t - mem.get("rail_t", -999) < 72: return
    mem["rail_t"] = t
    known = set(api.known or [])
    spare = api.res - _need(api)
    kind = None
    if "railways" in known and spare > 3000 and _have(api, "steel") >= 200: kind = "rail"
    elif "roads" in known and spare > 300: kind = "road"
    if not kind: return
    provs = api.provs
    cnt = {}
    for u in units: cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    bl = [b for b in api.border if provs.get(b, {}).get("owner") == "me" and provs[b].get("supplied", True)]
    bl.sort(key=lambda b: -cnt.get(b, 0))
    deps = [d for d in _depot_ids(api) if d in provs]
    if not deps: return
    done = mem.setdefault("rail_done", {})
    kmax = 5 if api.res > 6000 else (2 if spare > 900 else 1)
    k = 0
    for b in bl[:40]:
        if k >= kmax: break
        dep = min(deps, key=lambda d: _dist(provs[d], provs[b]))
        if dep == b: continue
        key = "%s:%d:%d" % (kind, dep, b)
        if t - done.get(key, -9999) < 1500: continue
        done[key] = t
        if _ok(api.cmd("%s P%d P%d" % (kind, dep, b))): api.count("rail_ok"); k += 1
        else: api.count("rail_fail")

# ------------------------------------------------------------------ army upkeep
def _refit(api, units):
    mem = api.mem
    if api.t - mem.get("refit_t", -999) < 24: return
    mem["refit_t"] = api.t
    if not api.old_units: return
    budget = (api.res - 200 - _need(api)) * 0.4
    if budget < 10: return
    rc = api.refit_cost or {}
    provs = api.provs
    cap = 700 if api.res > 100000 else (400 if api.res > 5000 else (200 if api.res > 2000 else 60))
    used = {"steel": 0.0, "oil": 0.0, "rare": 0.0}
    busy = set()
    for c in (mem.get("camps") or []):
        if c and c.get("phase") in ("prep", "pre", "go"): busy.update(c.get("ids") or [])
    old = [u for u in units if u.get("old") and u["id"] not in busy]
    old.sort(key=lambda u: 1 if u["type"] == "mil" else 0)
    ids = []
    for u in old:
        if u.get("fighting") or not u.get("can_refit", True) or u["rdy"] < 60: continue
        if provs.get(u["prov"], {}).get("owner") != "me": continue
        c = rc.get(u["type"]) or {}
        cr = c.get("res", 0) or 0
        if any((c.get(k, 0) or 0) > 0 and _have(api, k) < used[k] + c[k] for k in used): continue
        if cr > budget: break
        budget -= cr
        for k in used: used[k] += (c.get(k, 0) or 0)
        ids.append(u["id"])
        if len(ids) >= cap: break
    if ids and _ok(api.cmd("refit " + _js(ids))): api.count("refit", len(ids))

def _recruit_city(api):
    cities = list(api.cities or [])
    provs = api.provs
    if (api.t // 6) % 2 == 1:
        near = None; bd = 99
        cd = api.city_dist or {}
        for c in cities:
            d = cd.get(c, cd.get(str(c)))
            pr = provs.get(c, {})
            if d is None or d < 2 or d >= bd: continue
            if not pr.get("supplied", True) or (pr.get("unrest", 0) or 0) > 0.5: continue
            bd = d; near = c
        if near is not None: return " P%d" % near
    if api.capital in cities and provs.get(api.capital, {}).get("supplied", True): return ""
    good = [c for c in cities if provs.get(c, {}).get("supplied", True)]
    if not good: return None
    return " P%d" % max(good, key=lambda c: provs.get(c, {}).get("mp", 0) or 0)

MIX = [("inf", 0.36), ("art", 0.20), ("grn", 0.14), ("atg", 0.07), ("mtn", 0.05),
       ("eng", 0.03), ("arm", 0.10), ("cav", 0.05)]
MIX_EARLY = [("inf", 0.56), ("art", 0.27), ("grn", 0.12), ("mtn", 0.03), ("eng", 0.03), ("cav", 0.03)]
MIX_DEF = [("inf", 0.43), ("art", 0.27), ("atg", 0.10), ("eng", 0.05), ("mtn", 0.05), ("mil", 0.10)]
MIX_LOWMP = [("art", 0.35), ("atg", 0.25), ("arm", 0.25), ("mil", 0.15)]

def _ships(api, allunits):
    # a few warships keep the pirates off the sea trade
    mem = api.mem
    if "shp" not in (api.can_raise or []) or api.t - mem.get("shp_t", -999) < 48: return
    mem["shp_t"] = api.t
    n = sum(1 for u in allunits if u["type"] == "shp")
    ports = [c for c in (api.cities or []) if api.provs.get(c, {}).get("coast") and api.provs[c].get("supplied", True)]
    if not ports or n >= min(8, 2 + len(ports)): return
    c = (api.unit_costs or {}).get("shp") or {}
    cost = dict((k, c.get(k, 0) or 0) for k in ("res", "steel", "oil", "rare"))
    if not _afford(api, cost, 100 + _need(api)) or api.mp < (c.get("mp", 0) or 0) + 50: return
    if _ok(api.cmd("recruit shp P%d" % ports[n % len(ports)])): api.count("ship")

def _recruit(api, units):
    lr = _levy_ratio(api)
    if lr is not None and lr >= 0.999: api.count("levy_cap"); return
    suf = _recruit_city(api)
    if suf is None: api.count("no_city"); return
    defend = api.mem.get("defend")
    counts = {}
    for u in units: counts[u["type"]] = counts.get(u["type"], 0) + 1
    nrec = counts.get("rec", 0)
    b = api.budget or {}
    if nrec < 6 and api.res > 20 and api.t - api.mem.get("rec_t", -999) >= 24:
        api.mem["rec_t"] = api.t
        api.cmd("recruit rec" + suf)
    ucap = max(300, int(14 * _own_n(api)), int(api.res / 50))
    if defend: ucap = int(ucap * 1.8)
    elif api.mem.get("victim"): ucap = int(ucap * 1.2)
    if len(units) >= ucap: api.count("unit_cap"); return
    us = b.get("upkeep_share")
    res = api.res
    cap = 0.85 if res > 60000 else (0.7 if res > 15000 else (0.55 if res > 5000 else 0.42))
    if defend: cap = min(0.92, cap + 0.2)
    if us is not None and us > cap: api.count("upkeep_cap"); return
    bnet = b.get("net_after_training")
    if bnet is not None and bnet < 0 and res < -bnet * 400: api.count("upkeep_cap"); return
    reserve = (60 if defend else 200) + (0 if defend else _need(api))
    mix = MIX_LOWMP if api.mp < 250 else (MIX_DEF if defend else (MIX_EARLY if _agei(api) < 4 else MIX))
    ucosts = api.unit_costs or {}
    can = set(api.can_raise or ucosts.keys())
    mix = [(ty, s) for ty, s in mix if ty in can] or [("inf", 1.0)]
    whole = float(sum(s for ty, s in mix)) or 1.0
    mix = [(ty, s / whole) for ty, s in mix]
    kinds = set(ty for ty, s in mix)
    total = max(1, sum(v for k, v in counts.items() if k in kinds))
    st = dict(api.stock or {})
    mp = api.mp
    nmax = 40 if res > 60000 else (24 if res > 15000 else (10 if res > 4000 else 6))
    for _ in range(min(nmax, ucap - len(units))):
        best = None; bd = -9
        for typ, share in mix:
            c = ucosts.get(typ)
            if not c: continue
            if res - (c.get("res", 0) or 0) < reserve or mp - (c.get("mp", 0) or 0) < 120: continue
            if any((c.get(k, 0) or 0) > 0 and (st.get(k, 0) or 0) < c[k] + 1 for k in ("steel", "oil", "rare")): continue
            d = share - counts.get(typ, 0) / float(total)
            if d > bd: bd = d; best = typ
        if not best or not _ok(api.cmd("recruit " + best + suf)): return
        c = ucosts[best]
        res -= c.get("res", 0) or 0; mp -= c.get("mp", 0) or 0
        for k in ("steel", "oil", "rare"): st[k] = (st.get(k, 0) or 0) - (c.get(k, 0) or 0)
        counts[best] = counts.get(best, 0) + 1; total += 1

def _garrison(api, units, inop):
    here = {}; garr = []
    for u in units:
        if u["type"] == "rec": continue
        if u.get("garrison"): garr.append(u)
        if not u["path"]: here[u["prov"]] = here.get(u["prov"], 0) + 1
    deficit = 0; total = 0
    for pid, pr in api.provs.items():
        if pr.get("owner") != "me" or pid == api.capital: continue
        un = pr.get("unrest", 0) or 0
        integ = pr.get("integ", 1)
        if integ is None: integ = 1
        need = int(math.ceil(pr.get("garrison_need", 1) or 1))
        if integ >= 0.999 and un < 0.1: continue
        if need <= 1 and un < 0.12: continue
        total += need
        deficit += max(0, need - here.get(pid, 0))
    want = deficit - sum(1 for u in garr if u["path"])
    if want <= 0:
        spare = len(garr) - int(1.5 * total) - 10
        if spare > 0:
            idle = [u["id"] for u in garr if not u["path"]][:spare]
            if idle: api.cmd("front " + _js(idle))
        return
    n = min(want, 300, int(0.3 * len(units)) - len(garr))
    if n <= 0: return
    pool = [u for u in units if u["id"] not in inop and not u.get("garrison")
            and u["type"] in ("mil", "inf", "cav", "mtn") and u["str"] >= 40
            and u["state"] not in ("assault", "routing", "pinned", "moving", "refitting")]
    rank = {"mil": 0, "cav": 1, "inf": 2, "mtn": 3}
    pool.sort(key=lambda u: (rank.get(u["type"], 4), 0 if u.get("old") else 1))
    ids = [u["id"] for u in pool[:n]]
    if ids and _ok(api.cmd("garrison " + _js(ids))):
        api.count("garrison", len(ids))
        inop.update(ids)

def _front_cap(api, units):
    # sized on the poorer border provinces; the rest wait one step behind, where stores are full
    mem = api.mem; t = api.t
    if t - mem.get("fcap_t", -999) < 48: return
    mem["fcap_t"] = t
    hs = []
    for b in api.border:
        pr = api.provs.get(b) or {}
        if pr.get("owner") == "me" and pr.get("supplied", True) and pr.get("holds"):
            hs.append(float(pr["holds"]))
    fu = [u["id"] for u in units if u["front"] and not u["expand"]]
    if not hs or not fu: return
    hs.sort()
    n = int(max(15, min(180, 0.8 * hs[len(hs) // 4])))
    if abs(n - mem.get("fcap", 0)) < 5: return
    if _ok(api.cmd("front %d max%d" % (fu[0], n))):
        mem["fcap"] = n; api.count("front_cap")

def _strays(api, units, inop):
    # men left on foreign soil without supply come home
    mem = api.mem
    if api.t - mem.get("stray_t", -999) < 48: return
    mem["stray_t"] = api.t
    provs = api.provs
    own = [(p, pr) for p, pr in provs.items() if pr.get("owner") == "me" and pr.get("supplied", True)]
    if not own: return
    by = {}
    for u in units:
        if u["id"] in inop or u["path"] or u["expand"] or u["explore"] or u["type"] == "rec": continue
        pr = provs.get(u["prov"])
        if pr and pr.get("owner") != "me": by.setdefault(u["prov"], []).append(u["id"])
    for p, ids in list(by.items())[:10]:
        home = min(own, key=lambda x: _dist(x[1], provs[p]))[0]
        api.cmd("move %s P%d" % (_js(ids), home))
        inop.update(ids); api.count("stray", len(ids))

# ------------------------------------------------------------------ free land
def _settle(api, units, byid, inop):
    mem = api.mem; t = api.t; provs = api.provs
    ops = mem.setdefault("settle", {})
    bad = mem.setdefault("settle_bad", {})
    for tgt in list(ops.keys()):
        o = ops[tgt]
        ids = [i for i in o["ids"] if i in byid]
        ow = provs.get(tgt, {}).get("owner")
        if ow == "me":
            api.count("settle_win")
            if ids: api.cmd("garrison %d" % ids[0])
            if ids[1:]: api.cmd("front " + _js(ids[1:]))
            inop.update(ids); del ops[tgt]
        elif not ids or ow == "enemy" or t - o["t0"] > 300:
            api.count("settle_fail")
            if ids: api.cmd("front " + _js(ids))
            inop.update(ids); bad[tgt] = t; del ops[tgt]
        else:
            o["ids"] = ids
            inop.update(ids)
            lag = [i for i in ids if not byid[i]["path"] and byid[i]["prov"] != tgt
                   and byid[i]["state"] not in ("routing", "moving", "assault") and byid[i]["str"] >= 35]
            if lag: api.cmd("move %s P%d" % (_js(lag), tgt))
    if mem.get("defend") or t % 12 != 0: return
    pe = api.people or {}
    adm = pe.get("admin") or 0
    if adm and (pe.get("load") or 0) + len(ops) > 0.97 * adm: api.count("admin_full"); return
    smax = 5 if len(units) < 2000 else 9
    if len(ops) >= smax: return
    enemy = api.enemy or {}
    sc = {}
    def look(n, pen):
        if n in sc or n in ops or n in enemy or t - bad.get(n, -9999) < 1200: return
        q = provs.get(n)
        if not q or q.get("owner") != "neutral": return
        s = 3 * (q.get("y", 0) or 0) + (q.get("mp", 0) or 0) + min(6.0, (q.get("people") or 0) / 20.0)
        s += 2 * ((q.get("steel", 0) or 0) + (q.get("oil", 0) or 0) + (q.get("coal", 0) or 0) + (q.get("rubber", 0) or 0))
        s += 4 * (q.get("rare", 0) or 0) + (6 if q.get("city") else 0)
        sc[n] = s - pen - (5 if q.get("harsh") else 0)
    for pid in (api.neutral_border or []):
        for n in _own_nbrs(provs.get(pid) or {}): look(n, 0)
    if api.transport_speed:
        for n in list((api.overseas or {}).keys()):
            try: look(int(n), 5)
            except Exception: pass
    if not sc: return
    cnt = {}
    for u in units: cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    pool = [u for u in units if u["id"] not in inop and u["type"] in ("inf", "cav", "mtn", "mot", "grn", "mec")
            and u["str"] >= 70 and u["rdy"] >= 50 and (u.get("mor", 70) or 0) >= 30 and not u["path"]
            and not u["expand"] and not u["explore"]
            and u["state"] not in ("routing", "shaken", "assault", "pinned", "refitting", "moving")
            and provs.get(u["prov"], {}).get("owner") == "me"]
    for n in sorted(sc, key=lambda k: -sc[k])[:12]:
        if len(ops) >= smax: break
        q = provs[n]
        loc = q.get("locals")
        try: loc = float(loc) if loc is not None else 280.0
        except Exception: loc = 280.0
        if 0 < loc < 15: loc *= 100.0
        k = int(max(3, min(40, math.ceil(loc * 4.0 * _tdf(q) / 100.0))))
        near = sorted(pool, key=lambda u: _dist(provs[u["prov"]], q))
        ids = []
        for u in near:
            if len(ids) >= k: break
            if cnt.get(u["prov"], 0) <= 5 and u["prov"] in api.border: continue
            ids.append(u["id"]); cnt[u["prov"]] -= 1
        if len(ids) < k: api.count("settle_short"); break
        if _ok(api.cmd("move %s P%d" % (_js(ids), n))):
            ops[n] = {"ids": ids, "t0": t}
            inop.update(ids); api.count("settle_start")
            got = set(ids)
            pool = [u for u in pool if u["id"] not in got]
        else:
            bad[n] = t; api.count("settle_refused")

# ------------------------------------------------------------------ diplomacy
def _val(api, k):
    if k == "res": return 1.0
    if k == "mp": return 0.5
    m = (api.market or {}).get(k) or {}
    return float(m.get("sell_price") or 3.0)

def _diplo(api):
    mem = api.mem; t = api.t
    po = mem.setdefault("pact_off", {})
    vic = mem.get("victim")
    for o in list(api.offers_in or []):
        try:
            kind = o.get("kind")
            if kind in ("pact", "alliance"):
                lock = vic and o.get("frm") == vic and not mem.get("defend")
                api.cmd("%s %s" % ("reject" if lock else "accept", o["id"]))
            elif kind == "trade":
                yg = o.get("you_give") or {}; tg = o.get("they_give") or {}
                ok = not any(str(k).startswith("P") for k in yg)
                if ok:
                    get = sum(_val(api, k) * v for k, v in tg.items() if not str(k).startswith("P"))
                    give = sum(_val(api, k) * v for k, v in yg.items())
                    ok = get >= give and all(_have(api, k) - v >= 50 for k, v in yg.items())
                api.cmd("%s %s" % ("accept" if ok else "reject", o["id"]))
            else:
                api.cmd("reject %s" % o["id"])
        except Exception: pass
    pacts = api.pacts or {}
    outs = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
    sent = 0
    for f in (api.met or []):
        if f == api.me or sent >= 8 or f == vic or f in outs: continue
        p = pacts.get(f)
        if p and not p.get("broken_by") and p.get("kind") != "truce" and \
                (p.get("ends") is None or p["ends"] - t > 95): continue
        if t - po.get(f, -999) < (24 if p or f in (api.wars or []) else 72): continue
        api.cmd("offer %s pact" % f)
        po[f] = t; sent += 1

# ------------------------------------------------------------------ war
STRIKE_T = ("grn", "inf", "mtn", "art", "eng", "arm", "mot", "mec", "hvt", "rkt")
GUNS = ("art", "rkt", "atg")

def _short(api, ty):
    # guns that cannot reach the next key point (about 5.7 cells) have to go in with the others
    try: return float(((api.stats or {}).get(ty) or {}).get("range", 0) or 0) < 5.5
    except Exception: return True

def _pwin(api, att, dstr, q, bonus, rdy, heavy):
    m = api.model or {}
    w = m.get("w"); mu = m.get("mean"); sd = m.get("std")
    if not w or not mu or not sd: return 0.5 if att > 3 * dstr else 0.2
    x = [math.log((att + 1.0) / (dstr + 1.0)), _tdf(q), q.get("fort", 0) or 0,
         1.0 if q.get("city") else 0.0, bonus, rdy, heavy, 1.0]
    z = m.get("b", 0)
    for i in range(min(len(w), len(x))): z += w[i] * (x[i] - mu[i]) / (sd[i] or 1)
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))

def _border_factions(api, pacted):
    provs = api.provs; on = api.owner_name or {}; enemy = api.enemy or {}
    cnt = {}; st = {}; fort = {}; seen = set()
    for pid in api.border:
        pr = provs.get(pid)
        if not pr or not pr.get("supplied", True): continue
        for n in _own_nbrs(pr):
            q = provs.get(n)
            if n in seen or not q or q.get("owner") != "enemy": continue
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
    best = None; bs = 1e18
    for f, c in cnt.items():
        if st[f] * (2.5 if pacted else 1.7) > ms: continue
        if _power(api, f) > 1.5 * _own_n(api): continue
        per = st[f] / float(c) * (1 + 0.3 * fort[f] / float(c))
        if per < bs: bs = per; best = f
    return best

def _camp_size(api, units, stage):
    kmax = 260 if api.res > 100000 else (200 if api.res > 40000 else 150)
    holds = (api.provs.get(stage) or {}).get("holds") or 40
    return int(min(kmax, max(16, 0.3 * len(units)), max(24, 1.3 * holds)))

def _new_target(api, units, foe, near, bad):
    provs = api.provs; on = api.owner_name or {}; enemy = api.enemy or {}
    taken = api.mem.get("taken") or []; stages = api.mem.get("taken_st") or []
    best = None; bs = 1e18
    for pid in api.border:
        pr = provs.get(pid)
        if pid in stages or not pr or not pr.get("supplied", True): continue
        size = _camp_size(api, units, pid) * 90.0
        land = pr.get("nbrs", []) or []
        for n in _own_nbrs(pr):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or on.get(n) != foe or n in bad or n in taken: continue
            fort = q.get("fort", 0) or 0
            e = enemy.get(n)
            est = e["str"] if e else 200
            if est * (2.5 + 0.4 * fort) > size: continue
            cost = (est + 50) * _tdf(q) * (1 + fort) * (1.6 if q.get("harsh") else 1.0)
            if fort >= 3: cost *= 2.2
            if n in (pr.get("river") or []): cost *= 1.5
            if n not in land: cost *= 1.4
            cost -= 15 * (q.get("y", 0) or 0) + (60 if q.get("city") else 0)
            if near: cost += 2.0 * _dist(q, near)
            if pr.get("harsh"): cost += 100
            if cost < bs: bs = cost; best = (n, pid)
    return best

def _overfull(api):
    try: return float((api.people or {}).get("over") or 0) > 0.15
    except Exception: return False

def _end_camp(api, ids):
    if ids: api.cmd("front " + _js(ids))
    api.mem["camp"] = None; api.mem["camp_end"] = api.t

SLOT_NAMES = ("strikea", "strikeb", "strikec", "striked")

def _campaigns(api, units, byid, inop):
    mem = api.mem
    camps = mem.setdefault("camps", [None] * 4)
    ends = mem.setdefault("camp_ends", [-999] * 4)
    nu = len(units)
    n = 4 if nu > 1600 else (3 if nu > 1000 else (2 if nu > 600 else 1))
    for c in camps:
        if c:
            inop.update(i for i in c["ids"] if i in byid)
            if c.get("rec") in byid: inop.add(c["rec"])
    for s in range(4):
        if s >= n and not camps[s]: continue
        mem["taken"] = [c["tgt"] for j, c in enumerate(camps) if c and j != s]
        mem["taken_st"] = [c["stage"] for j, c in enumerate(camps) if c and j != s]
        mem["camp"] = camps[s]; mem["camp_end"] = ends[s]; mem["slot"] = s
        try: _campaign(api, units, byid, inop)
        except Exception:
            mem["camp"] = None; api.count("camp_err")
        camps[s] = mem.get("camp"); ends[s] = mem.get("camp_end", -999)
    mem["camp"] = None

def _campaign(api, units, byid, inop):
    mem = api.mem; provs = api.provs; t = api.t
    c = mem.get("camp")
    if c:
        ids = [i for i in c["ids"] if i in byid]
        c["ids"] = ids
        if mem.get("defend"): _end_camp(api, ids); return
        tgt = c["tgt"]; stage = c["stage"]
        pr = provs.get(tgt, {})
        f = (api.owner_name or {}).get(tgt)
        if pr.get("owner") == "me":
            api.count("camp_win"); mem["last_win"] = t
            # a few men stay to hold the place down
            stay = [i for i in ids if byid[i]["prov"] == tgt and byid[i]["type"] not in GUNS and byid[i]["str"] >= 30]
            stay.sort(key=lambda i: byid[i]["str"])
            stay = stay[:3]
            if stay: api.cmd("garrison " + _js(stay))
            ss = set(stay)
            ids = [i for i in ids if i not in ss]
            keep = [i for i in ids if byid[i]["str"] >= 50 and byid[i]["mor"] >= 30]
            ks = set(keep)
            weak = [i for i in ids if i not in ks]
            if weak: api.cmd("front " + _js(weak))
            nt = None
            if len(keep) >= 25 and not _overfull(api):
                nt = _new_target(api, units, mem.get("foe"), pr, set(mem.get("bad", [])))
            if nt:
                e = (api.enemy or {}).get(nt[0])
                if e and e["str"] * 3 > 90.0 * len(keep): nt = None
            if nt:
                c.update({"tgt": nt[0], "stage": nt[1], "ids": keep, "phase": "gather", "t0": t, "fails": 0})
                api.cmd("move %s P%d" % (_js(keep), nt[1]))
            else: _end_camp(api, keep)
            return
        if len(ids) < 4 or pr.get("owner") == "neutral" or (f and not _hostile(api, f)) \
                or provs.get(stage, {}).get("owner") != "me":
            _end_camp(api, ids); return
        rec = c.get("rec")
        if rec in byid and byid[rec]["prov"] != stage and not byid[rec]["path"]:
            api.cmd("move %d P%d" % (rec, stage))
        ph = c["phase"]
        here = [i for i in ids if byid[i]["prov"] == stage and not byid[i]["path"]]
        if ph in ("gather", "prep"):
            lag = [i for i in ids if byid[i]["prov"] != stage and not byid[i]["path"]
                   and byid[i]["state"] not in ("moving", "routing", "refitting")]
            if lag: api.cmd("move %s P%d" % (_js(lag), stage))
        if ph == "gather":
            if len(here) >= 0.75 * len(ids) or t - c["t0"] > 120:
                if here and _ok(api.cmd("prepare %s P%d" % (_js(here), tgt))):
                    c["phase"] = "prep"; c["tp"] = t; api.count("camp_prep")
                elif t - c["t0"] > 240:
                    mem.setdefault("bad", []).append(tgt)
                    api.count("camp_prep_fail"); _end_camp(api, ids)
            return
        if ph == "rest":
            if t - c["tr"] > 72: c["phase"] = "gather"; c["t0"] = t
            return
        if ph == "prep":
            late = [i for i in here if byid[i].get("plan", -1) != tgt]
            if late: api.cmd("prepare %s P%d" % (_js(late), tgt))
            age = t - c["tp"]
            if age > 150:
                mem.setdefault("bad", []).append(tgt)
                api.count("camp_stale"); _end_camp(api, ids); return
            pl = [byid[i] for i in here]
            movers = [u for u in pl if u["type"] not in GUNS]
            if not movers: return
            e = (api.enemy or {}).get(tgt)
            dstr = e["str"] if e else (0 if pr.get("visible") else 150)
            att = sum(u["str"] for u in pl)
            rdy = sum(u["rdy"] for u in movers) / (100.0 * len(movers))
            bon = max([u.get("bonus", 0) or 0 for u in movers] + [0])
            if bon > 1.0: bon /= 100.0
            heavy = sum(1 for u in pl if u["type"] in ("art", "eng", "arm")) / float(len(pl))
            p = _pwin(api, att, dstr, pr, bon, rdy, heavy)
            strong = att >= 3 * dstr and rdy >= 0.65 and (provs.get(stage, {}).get("stock", 0) or 0) >= 250
            if (dstr == 0 and pr.get("visible") and rdy >= 0.4) or \
                    (strong and ((bon >= 0.4 and p >= 0.5) or (age > 60 and p >= 0.6) or (age > 48 and att > 4 * dstr))):
                api.count("camp_launch")
                near_guns = [u["id"] for u in pl if u["type"] in GUNS and _short(api, u["type"])]
                far_guns = [u["id"] for u in pl if u["type"] in GUNS and not _short(api, u["type"])]
                if far_guns: api.cmd("hold " + _js(far_guns))
                c["tl"] = t
                if near_guns and dstr > 0:
                    # slow guns set out one call (6 h) before the foot, so that they arrive together
                    api.cmd("move %s P%d" % (_js(near_guns), tgt))
                    c["phase"] = "pre"
                else:
                    api.cmd("move %s P%d" % (_js([u["id"] for u in movers]), tgt))
                    c["phase"] = "go"
            return
        if ph == "pre":
            foot = [i for i in here if byid[i]["type"] not in GUNS]
            if foot: api.cmd("move %s P%d" % (_js(foot), tgt))
            c["phase"] = "go"; c["tl"] = t
            return
        if ph == "go":
            live = [i for i in ids if byid[i]["str"] >= 35 and (byid[i]["prov"] != stage or byid[i]["path"])]
            # an attack that clearly has the upper hand gets more time
            e = (api.enemy or {}).get(tgt)
            left = e["str"] if e else 0
            limit = 100 if sum(byid[i]["str"] for i in live) > 3 * left else 66
            if t - c["tl"] > limit or (t - c["tl"] > 18 and not live):
                api.count("camp_fail")
                api.cmd("move %s P%d" % (_js(ids), stage))
                c["fails"] = c.get("fails", 0) + 1
                if c["fails"] >= 2:
                    mem.setdefault("bad", []).append(tgt); _end_camp(api, ids)
                else: c["phase"] = "rest"; c["tr"] = t
        return
    foe = mem.get("foe")
    if mem.get("defend") or not foe or not _hostile(api, foe) or t < mem.get("peace_until", 0): return
    if _overfull(api): api.count("over_wait"); return
    if t - mem.get("camp_end", -999) < 24: return
    nt = _new_target(api, units, foe, None, set(mem.get("bad", [])))
    slot = mem.get("slot", 0)
    if not nt:
        if slot == 0 and not mem.get("taken"):
            mem["foe_fail"] = mem.get("foe_fail", 0) + 1; api.count("no_target")
        return
    tgt, stage = nt
    sp = provs.get(stage, {})
    if (sp.get("stock", 0) or 0) < 250: api.count("stage_dry"); return
    fighters = [u for u in units if u["id"] not in inop and u["type"] in STRIKE_T
                and u["str"] >= 75 and u["rdy"] >= 60 and u.get("mor", 70) >= 45
                and u["state"] not in ("routing", "shaken", "assault", "pinned", "refitting")
                and not u["expand"] and not u["explore"]]
    # the nearest men, but rather new models from a little further off
    fighters.sort(key=lambda u: _dist(provs.get(u["prov"], {}), sp) + (25 if u.get("old") else 0))
    e = (api.enemy or {}).get(tgt)
    est = e["str"] if e else 200
    fort = provs.get(tgt, {}).get("fort", 0) or 0
    # no more than the job takes: a bigger party only empties the stores of its stage
    size = min(_camp_size(api, units, stage), max(36, int(est * (3.4 + 0.4 * fort) / 90.0) + 8))
    gmax = int(0.4 * size); emax = int(0.1 * size)
    ids = []; ng = 0; ne = 0
    for u in fighters:
        if len(ids) >= size: break
        if u["type"] in GUNS:
            if ng >= gmax: continue
            ng += 1
        elif u["type"] == "eng":
            if ne >= emax: continue
            ne += 1
        ids.append(u["id"])
    if len(ids) < 14: return
    api.cmd("move %s P%d" % (_js(ids), stage))
    api.cmd("group %s %s" % (SLOT_NAMES[slot], _js(ids)))
    recs = [u for u in units if u["type"] == "rec" and u["id"] not in inop]
    rec = None
    if recs:
        rec = min(recs, key=lambda u: _dist(provs.get(u["prov"], {}), sp))["id"]
        api.cmd("move %d P%d" % (rec, stage)); inop.add(rec)
    mem["camp"] = {"tgt": tgt, "stage": stage, "ids": ids, "phase": "gather", "t0": t, "rec": rec, "fails": 0}
    api.count("camp_start")
    inop.update(ids)

def _defence(api):
    # on the defensive only when a stronger power is really taking land
    mem = api.mem; t = api.t
    by = {}
    for r in ((api.losses or {}).get("recent") or []):
        if r.get("cause") == "assault" and t - (r.get("tick", -9999) or 0) < 240:
            by[r.get("to")] = by.get(r.get("to"), 0) + 1
    thr = None
    for f in (api.wars or []):
        if by and _power(api, f) > 1.1 * _own_n(api):
            if thr is None or _power(api, f) > _power(api, thr): thr = f
    if thr:
        if mem.get("defend") != thr:
            api.count("defend_on"); mem["foe"] = None; mem["victim"] = None
            api.cmd("frontweights 4 0.3")
        mem["defend"] = thr; mem["def_t"] = t
    elif mem.get("defend") and t - mem.get("def_t", t) > 96:
        mem["defend"] = None; api.count("defend_off")
        api.cmd("frontweights 1 0.3")

def _war_policy(api, units):
    mem = api.mem; t = api.t
    if t - mem.get("own_chk", -999) >= 24 or "own_now" not in mem:
        mem["own_chk"] = t
        n = (api.people or {}).get("provinces")
        if not isinstance(n, (int, float)) or n <= 0:
            n = sum(1 for pr in api.provs.values() if pr.get("owner") == "me")
        mem["own_now"] = int(n)
        if n > mem.get("own_max", 0): mem["own_max"] = int(n); mem["own_t"] = t
    _defence(api)
    if mem.get("defend") or t < mem.get("peace_until", 0) or t - mem.get("war_chk", -999) < 24: return
    mem["war_chk"] = t
    v = mem.get("victim")
    if v:
        if _hostile(api, v) and t - max(mem.get("last_win", 0), mem.get("victim_t", 0)) < 600 \
                and mem.get("foe_fail", 0) <= 24:
            mem["foe"] = v
            # places given up on are looked at again after a while
            if t - mem.get("bad_t", t) > 360: mem["bad"] = []; mem["bad_t"] = t
            return
        mem["victim"] = None; mem["foe"] = None; v = None
        api.count("victim_over")
    foe = mem.get("foe")
    if not foe or not _hostile(api, foe) or mem.get("foe_fail", 0) > 24 or \
            t - max(mem.get("last_win", 0), mem.get("foe_t", 0)) > 400:
        mem["foe"] = _pick(api, units, False)
        mem["foe_t"] = t; mem["bad"] = []; mem["foe_fail"] = 0
    if mem.get("foe") or api.wars: return
    if t - mem.get("own_t", 0) < 300 or t - mem.get("victim_t", -9999) < 1200: return
    pe = api.people or {}
    if (pe.get("over") or 0) > 0: return
    if units and sum(u["rdy"] for u in units) / float(len(units)) < 65: api.count("army_tired"); return
    nv = _pick(api, units, True)
    if nv and _ok(api.cmd("break %s" % nv)):
        api.count("break")
        mem["victim"] = nv; mem["victim_t"] = t; mem["foe"] = nv
        mem["foe_t"] = t; mem["last_win"] = t; mem["bad"] = []; mem["bad_t"] = t; mem["foe_fail"] = 0
    else: api.count("no_victim")

def _grabs(api, units, byid, inop):
    # walk into enemy provinces that stand visibly empty
    mem = api.mem; t = api.t; provs = api.provs
    ops = mem.setdefault("ops", {})
    for tgt in list(ops.keys()):
        o = ops[tgt]
        ids = [i for i in o["ids"] if i in byid]
        if not ids or provs.get(tgt, {}).get("owner") == "me" or t - o["start"] > 48 or mem.get("defend"):
            if ids: api.cmd("front " + _js(ids))
            del ops[tgt]
        else: o["ids"] = ids
        inop.update(ids)
    foe = mem.get("foe")
    if mem.get("defend") or not foe or t < mem.get("peace_until", 0) or not _hostile(api, foe): return
    if _overfull(api): return
    on = api.owner_name or {}; enemy = api.enemy or {}
    avail = {}
    for u in units:
        if u["id"] in inop or u["type"] in ("rec", "mil") or u["type"] in GUNS or u["path"]: continue
        if u["str"] < 80 or u["rdy"] < 60 or u["state"] in ("routing", "shaken", "moving", "assault", "pinned", "refitting"): continue
        avail.setdefault(u["prov"], []).append(u["id"])
    sent = 0
    for pid in api.border:
        if sent >= 6: return
        men = avail.get(pid) or []
        if len(men) < 6: continue
        for n in (provs.get(pid) or {}).get("nbrs", []):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or not q.get("visible") or n in ops or on.get(n) != foe: continue
            if (enemy.get(n) or {}).get("n", 0) > 0: continue
            ids = [men.pop(), men.pop(), men.pop()]
            api.cmd("move %s P%d" % (_js(ids), n))
            ops[n] = {"ids": ids, "start": t}
            inop.update(ids); api.count("free_grab"); sent += 1
            break

def _reset(api):
    # once, when this file takes over: all effort on Sahelia, the thinnest border next to us
    mem = api.mem
    if mem.get("v4"): return
    mem["v4"] = True
    t = api.t
    mem["bad"] = []; mem["bad_t"] = t; mem["foe_fail"] = 0
    mem["eco_t"] = -99; mem["mkt_t"] = -999; mem["refit_t"] = -999; mem["fcap_t"] = -999
    mem["full"] = {}
    # war fronts count somewhat more than pact fronts, but Iberia's border is not stripped
    api.cmd("frontweights 1 0.3")
    foe = "sahelia"
    if foe in (api.met or []) and not mem.get("defend"):
        ok = True
        if not _hostile(api, foe):
            ok = _ok(api.cmd("break " + foe))
            if ok: api.count("break")
        if ok:
            mem["victim"] = foe; mem["foe"] = foe
            mem["victim_t"] = t; mem["foe_t"] = t; mem["last_win"] = t
            mem["war_chk"] = t
            mem["peace_until"] = t + 48

def _safe(api, name, fn, *a):
    try: fn(api, *a)
    except Exception: api.count("err_" + name)

def tick(api):
    api = _A(api)
    allunits = api.units
    units = [u for u in allunits if u.get("dom", 0) == 0 and not u.get("at_sea")]
    land_all = dict((u["id"], u) for u in allunits if u.get("dom", 0) == 0)
    t = api.t
    _safe(api, "reset", _reset)
    _safe(api, "war", _war_policy, units)
    _safe(api, "disc", _discover)
    _safe(api, "res", _research)
    _safe(api, "dip", _diplo)
    _safe(api, "mkt", _market)
    _safe(api, "pol", _policies)
    _safe(api, "dep", _depots, units)
    _safe(api, "eco", _economy)
    _safe(api, "rail", _rails, units)
    _safe(api, "refit", _refit, units)
    _safe(api, "ship", _ships, allunits)
    _safe(api, "rec", _recruit, units)

    inop = set(u["id"] for u in units if u.get("garrison"))
    _safe(api, "camp", _campaigns, units, land_all, inop)
    _safe(api, "settle", _settle, units, land_all, inop)
    _safe(api, "grab", _grabs, units, land_all, inop)
    if t % 24 == 0: _safe(api, "garr", _garrison, units, inop)
    _safe(api, "stray", _strays, units, inop)

    scouts = []; front = []
    for u in units:
        if u["id"] in inop or u["front"] or u["expand"] or u["explore"] or u["path"]: continue
        if u["state"] in ("moving", "assault", "preparing", "routing", "refitting"): continue
        (scouts if u["type"] == "rec" else front).append(u["id"])
    if scouts: api.cmd(("explore " if api.unexplored else "front ") + _js(scouts))
    if front: api.cmd("front " + _js(front))
    _safe(api, "fcap", _front_cap, units)
```
