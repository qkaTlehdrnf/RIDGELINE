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

DISC = ["iron_working", "siege_engines", "roads", "horse_riding", "irrigation", "masonry", "galleys",
        "crop_rotation", "pikes_crossbows", "trebuchet", "stirrup", "hillmen", "castles", "sailing",
        "banking", "gunpowder", "matchlock", "dragoons", "grenadiers", "navigation", "ships_of_the_line",
        "steam_power", "rifling", "railways", "steel_guns", "vaccination", "sanitation",
        "field_engineering", "public_schooling", "ironclads",
        "machine_guns", "combustion", "heavy_artillery", "fertiliser", "tanks", "anti_tank_guns",
        "flight", "bombers", "dreadnoughts", "submarines",
        "assault_rifles", "mechanisation", "heavy_armour", "rocket_artillery", "antibiotics",
        "green_revolution", "jet_engines", "contraception", "carriers",
        "rocketry", "ballistic_missiles", "satellites", "composite_armour", "guided_weapons"]

RESEARCH = ["farming", "conscription", "logistics", "industry", "medicine", "mining", "drilling",
            "inf.weapons", "inf.protection", "art.weapons", "grn.weapons", "discipline", "drill", "staffwork",
            "refining", "cav.weapons", "art.protection", "atg.weapons", "fieldworks",
            "grn.protection", "cav.protection", "mtn.weapons", "arm.weapons", "atg.protection",
            "inf.mobility", "art.mobility", "eng.protection", "arm.protection",
            "eng.weapons", "mtn.protection", "cav.mobility", "grn.mobility", "mtn.mobility"]

MIX_EARLY = [("cav", 0.55), ("inf", 0.40), ("art", 0.05)]
MIX = [("inf", 0.30), ("art", 0.19), ("grn", 0.15), ("atg", 0.08), ("mtn", 0.05),
       ("eng", 0.04), ("arm", 0.08), ("cav", 0.05), ("mil", 0.06)]
MIX_DEF = [("inf", 0.38), ("art", 0.25), ("atg", 0.10), ("eng", 0.07), ("mtn", 0.05), ("mil", 0.15)]
MIX_LOWMP = [("art", 0.35), ("atg", 0.25), ("arm", 0.25), ("mil", 0.15)]
VAL = {"res": 1.0, "mp": 1.0, "steel": 0.6, "oil": 0.4, "rare": 4.0, "coal": 1.5, "rubber": 0.8}
STRIKE_T = ("grn", "inf", "mtn", "art", "eng", "arm", "mot", "mec", "hvt", "rkt", "cav")
EXP_T = ("cav", "inf", "mot", "mtn", "mil", "grn", "mec")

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
    pick = None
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
    keep = 120 + (api.mem.get("disc_need", 0) or 0)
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
    setp("family", "equality")
    net = api.income or 0
    if (net > 40 and api.res > 1500) or api.res > 50000:
        setp("health", "public")
    lr = _levy_ratio(api)
    if (t > 8000 or mem.get("defend")) and api.mp < 400 and net > 20:
        setp("service", "mass")
    elif lr is not None and lr > 0.9 and api.res > 100000 and api.mp > 3000 and net > 100:
        setp("service", "mass")
    elif api.mp > 3000 and pol.get("service") == "mass" and not mem.get("defend"):
        if lr is None or api.res < 40000:
            setp("service", "standard")

KEEP_G = {"steel": 2500, "oil": 4000, "coal": 2500, "rubber": 2000, "rare": 1500}
WANT_G = (("coal", 2000), ("steel", 2000), ("rubber", 300), ("rare", 200), ("oil", 500))

def _market(api):
    mem = api.mem
    if api.t - mem.get("mkt_t", -999) < 24: return
    mem["mkt_t"] = api.t
    if not api.met: return
    mk = api.market or {}
    st = api.stock or {}
    for g, keep in KEEP_G.items():
        ex = (st.get(g, 0) or 0) - keep
        m = mk.get(g) or {}
        sp = m.get("sell_price", 0) or 0
        if ex > 200 and sp >= 2:
            n = int(min(ex, 3000))
            if str(api.cmd("sell %s %d" % (g, n))).startswith("ok"):
                api.count("sell_" + g)
    # buy what blocks development, rails, refits and upgrades
    floor = 6000 + (mem.get("disc_need", 0) or 0)
    purse = (api.res - floor) * 0.15
    for g, want in WANT_G:
        if purse < 200: break
        w = want if api.res > 40000 else want * 0.25
        lack = w - (st.get(g, 0) or 0)
        m = mk.get(g) or {}
        avail = (m.get("stock", 0) or 0) * 0.9
        # the price rises while the stock falls, so reckon with the dearest it can be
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
                api.cmd("front " + ",".join(map(str, idle)))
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
    if str(api.cmd("garrison " + ",".join(map(str, ids)))).startswith("ok"):
        api.count("garrison", len(ids))
        for i in ids: inop.add(i)
    else:
        api.count("garr_refused")

def _refit(api, units):
    mem = api.mem
    if api.t - mem.get("refit_t", -999) < 24: return
    mem["refit_t"] = api.t
    if not api.old_units or api.res < 400: return
    rc = api.refit_cost or {}
    provs = api.provs
    stock = api.stock or {}
    budget = (api.res - 300 - (mem.get("disc_need", 0) or 0)) * 0.5
    ids = []
    if api.res > 300000: cap = 700
    elif api.res > 100000: cap = 350
    elif api.res > 50000: cap = 100
    else: cap = 30
    used = {"steel": 0.0, "oil": 0.0, "rare": 0.0}
    for u in units:
        if not u.get("old") or u.get("fighting") or u.get("dom", 0) != 0: continue
        if not u.get("can_refit", True): continue
        if u["rdy"] < 65: continue
        if provs.get(u["prov"], {}).get("owner") != "me": continue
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
        if str(api.cmd("refit " + ",".join(map(str, ids)))).startswith("ok"):
            api.count("refit", len(ids))

def _economy(api):
    mem = api.mem; t = api.t
    if t < 200 or t - mem.get("eco_t", -99) < 12: return
    mem["eco_t"] = t
    eco = api.economy or {}
    works = eco.get("works") or []
    if api.res > 150000: maxw = 80
    elif api.res > 50000: maxw = 50
    elif api.res > 20000: maxw = 30
    elif api.res > 5000: maxw = 14
    elif api.res > 1500: maxw = 5
    else: maxw = 3
    if len(works) >= maxw: return
    net = api.income
    if api.res < 220 + (mem.get("disc_need", 0) or 0) or (net is not None and net < 3 and api.res < 20000): return
    busy = set()
    for w in works:
        try: busy.add(w[1])
        except Exception: pass
    plist = list(eco.get("provs") or [])
    def sc(p):
        return (p.get("yield_now", 0) or 0) * (p.get("agg", 1) or 1) + (3 if p.get("city") else 0)
    plist.sort(key=lambda p: -sc(p))
    n = len(works)
    keep = 180 + (mem.get("disc_need", 0) or 0)
    rich = api.res > 8000
    provs = api.provs
    look = 300 if api.res > 100000 else 100
    for p in plist[:look]:
        if n >= maxw: return
        pid = p.get("prov")
        if pid is None or pid in busy: continue
        if not provs.get(pid, {}).get("supplied", True): continue
        dev = p.get("dev", 0) or 0
        room = p.get("room", 0) or 0
        hands = provs.get(pid, {}).get("dev_hands")
        ppl = provs.get(pid, {}).get("people")
        manned = True
        if ppl is not None and ppl < 50 * (dev + 1): manned = False
        elif hands is not None and hands < dev: manned = False
        c = p.get("dev_cost")
        if manned and isinstance(c, dict) and dev + 1 <= room and dev < 6 and p.get("can_dev"):
            if _afford(api, c, keep):
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    api.count("develop"); n += 1; busy.add(pid); continue
        infra = p.get("infra", 0) or 0
        c = p.get("infra_cost")
        if isinstance(c, dict) and infra < 3 and dev >= 1 and (dev + 1 > room or rich) and p.get("can_infra"):
            if _afford(api, c, keep):
                if str(api.cmd("build P%d" % pid)).startswith("ok"):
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
    if api.res < 600: return
    provs = api.provs
    own = [pid for pid, pr in provs.items() if pr.get("owner") == "me"]
    deps = _depot_ids(api)
    if not deps: return
    if any((api.depots.get(d) or api.depots.get(str(d)) or {}).get("opens_in", 0) for d in deps): return
    if len(deps) >= min(30, max(2, len(own) // 20)): return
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
        if d is None or d < 5 or pid in danger: continue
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
    if "railways" in known:
        kind = "rail"
        if api.res < 3000 or (api.stock or {}).get("steel", 0) < 200: kind = "road" if api.res > 1500 else None
    elif "roads" in known:
        kind = "road" if api.res > 1500 else None
    else:
        kind = None
    if not kind: return
    provs = api.provs
    cnt = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    bl = [b for b in api.border if provs.get(b, {}).get("owner") == "me" and provs.get(b, {}).get("supplied", True)]
    bl.sort(key=lambda b: -cnt.get(b, 0))
    deps = [d for d in _depot_ids(api) if d in provs]
    if not deps: return
    done = mem.setdefault("rail_done", {})
    kmax = 5 if api.res > 30000 else 2
    k = 0
    for b in bl[:20]:
        if k >= kmax: break
        pb = provs[b]
        dep = min(deps, key=lambda d: _dist(provs[d], pb))
        if dep == b: continue
        key = "%s:%d:%d" % (kind, dep, b)
        if t - done.get(key, -9999) < 2000: continue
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
    want = 6 if api.t < 600 else 5
    if nrec < want and api.res > 8:
        api.cmd("recruit rec" + suf)
        if api.t < 48: return
    own = api.mem.get("own_now", 0) or 0
    ucap = max(250, 14 * own, int(api.res / 50))
    if defend or api.mem.get("victim"): ucap = int(ucap * 1.5)
    if api.t > 150 and len(units) >= ucap:
        api.count("unit_cap"); return
    b = api.budget or {}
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
    reserve += (api.mem.get("disc_need", 0) or 0)
    mpfloor = 30 if api.t < 300 else 120
    mp0 = api.mp
    if api.t < 500 and api.neutral_border and not defend: mix = MIX_EARLY
    elif mp0 < 250: mix = MIX_LOWMP
    elif defend: mix = MIX_DEF
    else: mix = MIX
    ucosts = api.unit_costs or {}
    can = set(api.can_raise or ucosts.keys())
    mix = [(ty, s) for ty, s in mix if ty in can]
    if not mix: mix = [("inf", 0.8), ("mil", 0.2)]
    total = max(1, len(units) - nrec)
    st = dict(api.stock or {})
    res = api.res; mp = mp0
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
        if not str(api.cmd("recruit " + best + suf)).startswith("ok"): return
        c = ucosts.get(best) or {}
        res -= c.get("res", 0) or 0; mp -= c.get("mp", 0) or 0
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - (c.get(k, 0) or 0)
        counts[best] = counts.get(best, 0) + 1
        total += 1

def _trade(api):
    mem = api.mem
    if api.t - mem.get("trade_t", -999) < 24: return
    if any(o.get("kind") == "trade" for o in (api.offers_out or [])): return
    partners = [f for f, p in (api.pacts or {}).items() if not p.get("broken_by")]
    if not partners: return
    stock = api.stock or {}
    oil = stock.get("oil", 0); st = stock.get("steel", 0); coal = stock.get("coal", 0)
    what = None
    j = mem.get("trade_k", 0); mem["trade_k"] = j + 1
    if api.res > 50000 and (st < 400 or coal < 400) and j % 2 == 0:
        g = "coal" if coal <= st else "steel"
        what = ("res", 1500, 300, g)
    elif oil > 400:
        opts = [("oil", 150, 60, "res"), ("oil", 150, 25, "coal"), ("oil", 120, 30, "rubber")]
        what = opts[j % 3]
    elif st > 400: what = ("steel", 150, 65, "res")
    if not what: return
    i = mem.get("trade_i", 0) % len(partners)
    mem["trade_i"] = i + 1
    mem["trade_t"] = api.t
    api.cmd("offer %s trade %d %s for %d %s" % (partners[i], what[1], what[0], what[2], what[3]))

def _victim_locked(api, f):
    m = api.mem
    return f and f == m.get("victim") and api.t - m.get("victim_t", -9999) < 700

def _diplo(api):
    mem = api.mem
    po = mem.setdefault("pact_off", {})
    for o in list(api.offers_in or []):
        try:
            if o.get("kind") in ("pact", "alliance"):
                if _victim_locked(api, o.get("frm")) and not mem.get("defend"):
                    api.cmd("reject %s" % o["id"])
                else:
                    api.cmd("accept %s" % o["id"])
            elif o.get("kind") == "trade":
                if any(str(k).startswith("P") for k in (o.get("you_give") or {})):
                    api.cmd("reject %s" % o["id"]); continue
                get = sum(VAL.get(k, 1) * v for k, v in (o.get("they_give") or {}).items())
                give = sum(VAL.get(k, 1) * v for k, v in (o.get("you_give") or {}).items())
                ok = get >= give * 1.0
                for k, v in (o.get("you_give") or {}).items():
                    have = _have(api, k)
                    if have - v < 150: ok = False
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
        if p and not p.get("broken_by") and p.get("kind") != "truce" and (p.get("ends") is None or p.get("ends") - api.t > 48): continue
        gap = 48 if f == thr else 96
        if f in outs or api.t - po.get(f, -999) < gap: continue
        api.cmd("offer %s pact" % f)
        if f not in mem.setdefault("said", {}):
            api.cmd("say %s Maghreb offers a pact and trades spare oil for res, coal or steel." % f)
            mem["said"][f] = api.t
        po[f] = api.t
        sent += 1

def _dist(a, b):
    return math.hypot((a.get("x", 0) or 0) - (b.get("x", 0) or 0), (a.get("y0", 0) or 0) - (b.get("y0", 0) or 0))

def _hostile(api, f):
    if not f: return False
    p = (api.pacts or {}).get(f)
    return not (p and not p.get("broken_by"))

def _pwin(api, att, dstr, q, bonus, rdy, heavy):
    m = api.model or {}
    w = m.get("w"); mu = m.get("mean"); sd = m.get("std")
    if not w or not mu or not sd: return 0.5 if att > 3 * dstr else 0.2
    x = [math.log((att + 1.0) / (dstr + 1.0)), _tdf(q), q.get("fort", 0) or 0,
         1.0 if q.get("city") else 0.0, bonus, rdy, heavy, 1.0]
    z = m.get("b", 0)
    for i in range(min(len(w), len(x))):
        z += w[i] * (x[i] - mu[i]) / (sd[i] or 1)
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))

def _border_factions(api, pacted):
    provs = api.provs; on = api.owner_name or {}
    enemy = api.enemy or {}
    cnt = {}; st = {}; fort = {}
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
            st[f] = st.get(f, 0) + (e["str"] if e else 150)
            fort[f] = fort.get(f, 0) + (q.get("fort", 0) or 0)
    return cnt, st, fort

def _mystr(api, units):
    return sum(u["str"] for u in units if u["type"] in STRIKE_T)

def _pick_foe(api, units):
    cnt, st, fort = _border_factions(api, False)
    if not cnt: return None
    ms = _mystr(api, units)
    own = _own_n(api)
    best = None; bs = -1
    for f, c in cnt.items():
        if st[f] > 0.6 * ms: continue
        if _power(api, f) > 1.6 * own: continue
        sc = c / (1.0 + st[f] * (1 + 0.3 * fort[f] / c) / (100.0 * c))
        if sc > bs: bs = sc; best = f
    return best

def _choose_victim(api, units):
    cnt, st, fort = _border_factions(api, True)
    if not cnt: return None
    mystr = _mystr(api, units)
    own = _own_n(api)
    best = None; bs = 1e18
    for f, c in cnt.items():
        if 2.5 * st[f] > mystr: continue
        if _power(api, f) > 1.6 * own: continue
        per = st[f] / float(c) * (1 + 0.3 * fort[f] / float(c))
        if per < bs: bs = per; best = f
    return best

def _new_target(api, foe, near, bad):
    provs = api.provs; on = api.owner_name or {}
    enemy = api.enemy or {}
    taken = api.mem.get("taken") or []
    stages = api.mem.get("taken_st") or []
    best = None; bs = 1e18
    for pid in api.border:
        if pid in stages: continue
        pr = provs.get(pid)
        if not pr or not pr.get("supplied", True): continue
        land = set(pr.get("nbrs", []) or [])
        for n in _own_nbrs(pr):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or on.get(n) != foe or n in bad or n in taken: continue
            fort = q.get("fort", 0) or 0
            e = enemy.get(n)
            est = e["str"] if e else 200
            cost = (est + 50) * _tdf(q) * (1 + 1.0 * fort) * (1.6 if q.get("harsh") else 1.0)
            if fort >= 3: cost *= 2.2
            if n in (pr.get("river") or []): cost *= 1.5
            if n not in land: cost *= 1.4
            cost -= 15 * (q.get("y", 0) or 0)
            if q.get("city"): cost -= 60
            if near: cost += 2.0 * _dist(q, near)
            if pr.get("harsh"): cost += 100
            if cost < bs: bs = cost; best = (n, pid)
    return best

def _end_camp(api, ids):
    if ids: api.cmd("front " + ",".join(map(str, ids)))
    api.mem["camp"] = None; api.mem["camp_end"] = api.t

SLOT_NAMES = ("strikea", "strikeb", "strikec", "striked")

def _campaigns(api, units, byid, inop):
    # runs _campaign once per slot; mem["camp"] / mem["camp_end"] are the slot in hand
    mem = api.mem
    camps = mem.setdefault("camps", [None, None, None, None])
    ends = mem.setdefault("camp_ends", [-999, -999, -999, -999])
    nu = len(units)
    if nu > 12000: n = 4
    elif nu > 5000: n = 3
    elif nu > 1500: n = 2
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
            keep = [i for i in ids if byid[i]["str"] >= 50 and byid[i]["mor"] >= 30]
            ks = set(keep)
            weak = [i for i in ids if i not in ks]
            if weak: api.cmd("front " + ",".join(map(str, weak)))
            mem["last_win"] = t
            nt = _new_target(api, mem.get("foe"), pr, set(mem.get("bad", [])))
            if nt and len(keep) >= 8:
                c.update({"tgt": nt[0], "stage": nt[1], "ids": keep, "phase": "gather", "t0": t, "fails": 0})
                api.cmd("move %s P%d" % (",".join(map(str, keep)), nt[1]))
            else:
                _end_camp(api, keep)
            for i in ids: inop.add(i)
            return
        if len(ids) < 4 or pr.get("owner") == "neutral" or (f and not _hostile(api, f)):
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
            if lag: api.cmd("move %s P%d" % (",".join(map(str, lag)), stage))
            if len(here) >= 0.75 * len(ids) or t - c["t0"] > 120:
                if here:
                    r = api.cmd("prepare %s P%d" % (",".join(map(str, here)), tgt))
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
            if late: api.cmd("prepare %s P%d" % (",".join(map(str, late)), tgt))
            lag = [i for i in ids if byid[i]["prov"] != stage and not byid[i]["path"]
                   and byid[i]["state"] not in ("moving", "routing")]
            if lag: api.cmd("move %s P%d" % (",".join(map(str, lag)), stage))
            age = t - c["tp"]
            if age > 150:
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
            rdy = sum(u["rdy"] for u in movers) / (100.0 * len(movers))
            bon = max([u.get("bonus", 0) or 0 for u in movers] + [0])
            if bon > 1.0: bon /= 100.0
            heavy = sum(1 for u in pl if u["type"] in ("art", "eng", "arm")) / float(len(pl))
            p = _pwin(api, att, dstr, pr, bon, rdy, heavy)
            strong = att >= 3 * dstr and rdy >= 0.6
            go = (dstr == 0 and pr.get("visible") and rdy >= 0.4) or \
                 (strong and bon >= 0.4 and p >= 0.5) or \
                 (strong and age > 60 and p >= 0.6) or \
                 (age > 48 and att > 5 * dstr and rdy >= 0.6)
            if go:
                api.count("camp_launch")
                api.cmd("move %s P%d" % (",".join(str(u["id"]) for u in movers), tgt))
                arts = [u["id"] for u in pl if u["type"] in ("art", "rkt", "atg")]
                if arts: api.cmd("hold " + ",".join(map(str, arts)))
                c["phase"] = "go"; c["tl"] = t
            return
        if ph == "go":
            live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["prov"] != stage]
            if t - c["tl"] > 60 or (t - c["tl"] > 12 and not live):
                api.count("camp_fail")
                api.cmd("move %s P%d" % (",".join(map(str, ids)), stage))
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
    fighters = [u for u in units if u["id"] not in inop and u["type"] in STRIKE_T
                and u.get("dom", 0) == 0
                and u["str"] >= 75 and u["rdy"] >= 60 and u.get("mor", 70) >= 45
                and u["state"] not in ("routing", "shaken", "assault", "pinned", "refitting")
                and not u["expand"] and not u["explore"]]
    kmax = 260 if api.res > 100000 else (200 if api.res > 40000 else 160)
    k = int(min(kmax, max(16, 0.3 * len(units))))
    dcache = {}
    def dd(u):
        p = u["prov"]
        v = dcache.get(p)
        if v is None:
            v = _dist(provs.get(p, {}), sp); dcache[p] = v
        return v
    fighters.sort(key=dd)
    pick = fighters[:k]
    if len(pick) < 12: return
    ids = [u["id"] for u in pick]
    api.cmd("move %s P%d" % (",".join(map(str, ids)), stage))
    api.cmd("group %s %s" % (SLOT_NAMES[slot], ",".join(map(str, ids))))
    recs = [u for u in units if u["type"] == "rec" and u["id"] not in inop]
    rec = None
    if recs:
        recs.sort(key=dd); rec = recs[0]["id"]
        api.cmd("move %d P%d" % (rec, stage))
    mem["camp"] = {"tgt": tgt, "stage": stage, "ids": ids, "phase": "gather", "t0": t, "rec": rec, "fails": 0}
    api.count("camp_start")
    for i in ids: inop.add(i)
    if rec: inop.add(rec)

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
            api.cmd("expand %s P%d x2" % (",".join(map(str, part)), n))
            i += sz
        if ids[i:]: api.cmd("expand %s x2" % ",".join(map(str, ids[i:])))
    else:
        api.cmd("expand %s x2" % ",".join(map(str, ids)))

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
                api.cmd("say %s Maghreb asks for a pact and fair trade in oil; let our border be quiet." % thr)
                sd[thr] = t
        mem["defend"] = thr
        mem["def_t"] = t
    elif old and t - mem.get("def_t", t) > 96:
        mem["defend"] = None
        api.count("defend_off")
        api.cmd("frontweights 3 0.3")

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
        cnt, st, fort = _border_factions(api, False)
        if cnt.get(v, 0) > 0 and t - mem.get("last_win", mem.get("victim_t", t)) < 500:
            mem["foe"] = v
            return
        if t - mem.get("victim_t", t) > 300:
            api.cmd("offer %s pact" % v)
            api.count("peace_offer")
            mem["victim"] = None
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

CALLS = ((3000, "Review at year ~500: is research running nonstop? discoveries so far vs others."),
         (7000, "Review at year ~1000: research pace and ages vs rivals, conquest."),
         (13000, "Review at year ~1500: research pace, budget, conquest."),
         (20200, "Review at year ~1800: age vs rivals, spend reserves."),
         (24500, "Review at year ~1850: levy cap, garrisons, risings."),
         (29000, "Review at year ~1900: defence vs advanced rivals, spend reserves."),
         (34500, "Review at year ~1920: campaigns, garrisons, supply."),
         (40000, "Review late: survival check."),
         (46000, "Review at year ~1960: conquest pace, refits, spend reserves."),
         (52000, "Review at year ~1980: last push, put the treasury into land and development."))

def _calls(api, nunits):
    mem = api.mem
    if (api.calls_left or 0) <= 0: return
    done = mem.setdefault("called", [])
    info = " res %d net %s prov %d/%d units %d age %s known %d defend %s victim %s" % (int(api.res), str(api.income), int(mem.get("own_now", 0)),
                                                              int(mem.get("own_max", 0)), nunits, str(api.age), len(api.known or []), str(mem.get("defend")), str(mem.get("victim")))
    for mark, why in CALLS:
        if api.t >= mark and mark not in done:
            done.append(mark)
            try: api.call_home(why + info)
            except Exception: pass
            return
    om = mem.get("own_max", 0) or 0
    on = mem.get("own_now", 0) or 0
    if om >= 50 and on < 0.8 * om and api.t - mem.get("loss_call", -99999) > 3000 and (api.calls_left or 0) > 2:
        mem["loss_call"] = api.t
        try: api.call_home("ALARM: land fell below 80% of peak." + info)
        except Exception: pass

def tick(api):
    api = _A(api)
    mem = api.mem
    units = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea")]
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
    t = api.t
    try: _war_policy(api, units)
    except Exception: api.count("war_err")
    try: _discover(api)
    except Exception: api.count("disc_err")
    try: _research(api)
    except Exception: api.count("res_err")
    try: _diplo(api)
    except Exception: pass
    try: _trade(api)
    except Exception: pass
    try: _market(api)
    except Exception: api.count("mkt_err")
    try: _policies(api)
    except Exception: api.count("pol_err")
    try: _depots(api)
    except Exception: api.count("dep_err")
    try: _economy(api)
    except Exception: api.count("eco_err")
    try: _rails(api, units)
    except Exception: api.count("rail_err")
    try: _refit(api, units)
    except Exception: api.count("refit_err")
    try: _recruit(api, units)
    except Exception: api.count("rec_err")
    try: _calls(api, len(units))
    except Exception: pass

    defend = mem.get("defend")
    if t >= 150 and not defend:
        foe = mem.get("foe")
        if not foe or not _hostile(api, foe) or mem.get("foe_fail", 0) > 8 or \
                t - max(mem.get("last_win", 0), mem.get("foe_t", 0)) > 360:
            if foe and foe == mem.get("victim") and _hostile(api, foe):
                nf = foe
            else:
                nf = _pick_foe(api, units)
            if nf != foe:
                mem["foe"] = nf; mem["foe_t"] = t; mem["bad"] = []; mem["last_win"] = t
            else:
                mem["foe_t"] = t
            mem["foe_fail"] = 0

    inop = set(u["id"] for u in units if u.get("garrison"))
    ops = mem.setdefault("ops", {})
    for tgt in list(ops.keys()):
        o = ops[tgt]
        ids = [i for i in o["ids"] if i in byid]
        if not ids or provs.get(tgt, {}).get("owner") == "me" or t - o["start"] > 36 or defend:
            if ids: api.cmd("front " + ",".join(map(str, ids)))
            del ops[tgt]
        else:
            o["ids"] = ids
            for i in ids: inop.add(i)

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
        elif neutral and u["type"] in EXP_T and not defend:
            if u["type"] == "cav" and t < 1200 and ncav_explore < 8 and unexpl:
                api.cmd("explore %d" % u["id"]); ncav_explore += 1
            else:
                exp_ids.append(u["id"])
        else: front_ids.append(u["id"])
    if scout_ids:
        api.cmd(("explore " if unexpl else "front ") + ",".join(map(str, scout_ids)))
    if exp_ids: _expand_cmd(api, exp_ids)
    if front_ids: api.cmd("front " + ",".join(map(str, front_ids)))

    if defend and t - mem.get("fmax_t", -999) >= 72:
        mem["fmax_t"] = t
        api.cmd("frontweights 4 0.2")

    if neutral and not defend and t - mem.get("reexp_t", -999) >= 24:
        mem["reexp_t"] = t
        hz = _hzone(api)
        cand = [u["id"] for u in units if u["front"] and not u["expand"] and u["id"] not in inop
                and u["type"] in EXP_T and u["str"] >= 60 and u["prov"] not in hz
                and u["state"] not in ("moving", "assault", "routing", "pinned")]
        if t < 1200: frac = 0.9; lim = 400
        elif t < 6000: frac = 0.4; lim = 400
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
        if u["str"] < 80 or u["rdy"] < 60 or u["state"] in ("routing", "shaken", "moving", "assault", "pinned"): continue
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
            u = avail[pid].pop()
            api.cmd("move %d P%d" % (u["id"], n))
            ops[n] = {"ids": [u["id"]], "start": t}
            api.count("free_grab")
            cnt[pid] -= 1; sent += 1
            break
