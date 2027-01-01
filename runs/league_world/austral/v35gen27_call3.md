Kongo was beaten once and came back by a rising at hour 5712, while my garrison order sat at its ceiling. So: (1) Kongo becomes the chosen foe now, its pact (ends t6294) runs out unrenewed, and every other pact is kept; no other war of choice before 1500. (2) Old infantry is refitted first and much faster. (3) Attacks on Kongo may be more numerous and need a slightly smaller surplus, with its capital preferred. (4) Two units stay as garrison in every province taken, and the garrison ceiling rises. (5) Idle rare, rubber and coal are sold even at low prices, and the money goes into developing provinces with enough people. The code for calling home is removed, since no calls are left.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

TDF = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}
HEAVY = ("art", "eng", "arm", "hvt", "rkt")
AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
ORDER = ["iron_working", "roads", "irrigation", "siege_engines", "masonry",
         "crop_rotation", "galleys", "pikes_crossbows", "trebuchet", "castles", "sailing", "hillmen",
         "gunpowder", "matchlock", "banking", "navigation", "grenadiers",
         "steam_power", "rifling", "railways", "steel_guns", "vaccination", "sanitation",
         "machine_guns", "heavy_artillery", "fertiliser", "public_schooling",
         "combustion", "tanks", "anti_tank_guns",
         "assault_rifles", "heavy_armour", "mechanisation", "rocket_artillery", "antibiotics",
         "green_revolution", "horse_riding", "stirrup", "dragoons", "field_engineering",
         "flight", "composite_armour", "jet_engines", "bombers", "rocketry",
         "guided_weapons", "satellites"]
RANK = {}
for _i in range(len(ORDER)):
    RANK[ORDER[_i]] = _i
UPG = ["farming", "industry", "conscription", "inf.protection", "inf.weapons", "medicine",
       "logistics", "discipline", "fieldworks", "art.weapons", "mining", "drilling", "refining",
       "art.protection", "drill", "staffwork", "arm.weapons", "rkt.weapons", "art.mobility",
       "mil.protection", "inf.mobility", "mec.protection", "arm.protection", "hvt.weapons",
       "hvt.protection", "grn.weapons", "grn.protection", "mec.weapons", "rkt.protection",
       "cav.weapons", "cav.protection", "mtn.weapons", "mtn.protection", "eng.protection"]
# the war of choice: our own language family, absorbed fastest
KIN = "kongo"
# what is kept of each good, by age; the rest goes to the open market
KEEP = {"rare": (300, 300, 300, 300, 300, 900, 900),
        "coal": (1500, 1500, 1500, 1500, 1500, 1500, 1500),
        "oil": (30, 30, 30, 60, 2500, 4000, 4000),
        "rubber": (300, 300, 300, 300, 300, 600, 900)}

def _num(v, d=0.0):
    try: return float(v)
    except Exception: return d

def _csv(ids):
    return ",".join(str(i) for i in ids)

def _ai(api):
    return AGES.index(api.age) if api.age in AGES else 0

def _afford(api, typ, n=1, extra=15):
    c = api.unit_costs.get(typ)
    if not c: return False
    st = api.stock
    if st.get("res", 0) < c.get("res", 0) * n + extra: return False
    if api.mp < c.get("mp", 0) * n + 5: return False
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < c.get(k, 0) * n + (5 if c.get(k, 0) else 0): return False
    return True

def _dneed(tr):
    need = tr.get("res_now")
    if need is None:
        c = tr.get("cost") or {}
        need = c.get("res", 9999) if isinstance(c, dict) else 9999
    return _num(need, 9999.0)

def _research(api):
    mem = api.mem
    busy = set(r[0] for r in api.research)
    tree = api.tree or {}
    res = api.stock.get("res", 0)
    dbusy = bool(api.discovery) or any((tr.get("status") == "researching") for tr in tree.values())
    mem["save"] = 0
    if not dbusy:
        opens = []
        for d, tr in tree.items():
            if d in busy or tr.get("status") != "open": continue
            opens.append((RANK.get(d, 100), _dneed(tr), d, _num(tr.get("hours"), 9999.0)))
        opens.sort()
        if opens:
            top = opens[0]
            pick = top
            for o in opens[1:]:
                # nearly seeped in: take it in passing
                if o[0] < 100 and o[3] < 0.3 * top[3] and o[1] <= 0.6 * top[1] + 100:
                    pick = o
                    break
            if res < pick[1] + 50 and pick[1] - res > 40 * max(1.0, _num(api.income)):
                for o in opens:
                    if res >= o[1] + 50:
                        pick = o
                        break
            if res >= pick[1] + 50:
                r = api.cmd("research " + pick[2])
                if r.startswith("ok"):
                    busy.add(pick[2])
                    res -= pick[1]
                    api.count("disc")
            else:
                mem["save"] = pick[1]
    if len(busy) >= 2: return
    rich = res > 6000
    if not rich and mem.get("save", 0) > 0 and res < mem["save"] + 400: return
    for line in UPG:
        if len(busy) >= 2: return
        tl = api.tech.get(line)
        if not tl or tl.get("status") != "open" or line in busy: continue
        cost = tl.get("cost") or {}
        ok = True
        for k in cost:
            v = cost[k]
            if k == "res": v = v + 300
            elif k == "steel": v = v + 60
            if api.stock.get(k, 0) < v:
                ok = False
                break
        if not ok: continue
        r = api.cmd("research " + line)
        if r.startswith("ok"):
            busy.add(line)
            api.count("upg")
            if not rich: return

def _policy(api):
    if api.t % 24 >= 6: return
    pe = api.people or {}
    cc = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    fam = cc.get("family") or []
    if "equality" in fam:
        if pol.get("family") != "equality":
            if api.cmd("policy family equality").startswith("ok"): api.count("pol_eq")
    elif "natalist" in fam and pol.get("family") == "custom":
        # births compound over centuries
        if api.cmd("policy family natalist").startswith("ok"): api.count("pol_nat")
    if "assimilate" in (cc.get("rule") or []) and pol.get("rule") == "direct":
        if api.cmd("policy rule assimilate").startswith("ok"): api.count("pol_assim")
    if "public" in (cc.get("health") or []) and pol.get("health") != "public" and api.income > 80:
        if api.cmd("policy health public").startswith("ok"): api.count("pol_health")
    # service: few men while manpower lies idle, a nation in arms when the levy cap binds
    cur = pol.get("service")
    sc = cc.get("service") or []
    want = cur
    res = api.stock.get("res", 0)
    if _ai(api) < 3:
        if cur == "standard" and (api.t < 24 or api.mp > 3000): want = "light"
        elif api.t > 120 and api.mp < 300:
            if cur == "light": want = "standard"
            elif cur == "standard": want = "mass"
        elif cur == "mass" and api.mp > 5000: want = "standard"
    else:
        lv = pe.get("levy") or {}
        cap = _num(lv.get("cap"))
        pct = {"light": 1.0, "standard": 2.0, "mass": 6.0, "total": 13.0}.get(cur, 2.0)
        under = pct * _num(lv.get("share")) / cap if cap > 0 else 1.0
        if cur == "total":
            if res < 40000: want = "mass"
        elif under > 4.8 and res > 300000 and "total" in sc: want = "total"
        elif cur != "mass":
            if under > 1.4 or api.mp < 1000: want = "mass"
            else: want = "standard"
    if want != cur and want in sc:
        if api.cmd("policy service " + want).startswith("ok"): api.count("pol_" + want)

def _market(api):
    # surplus goods become money; idle money becomes the goods the army and the scholars lack
    if api.t % 24 >= 6 or not api.met: return
    mk = api.market or {}
    st = api.stock
    res = st.get("res", 0)
    floor = 4000 + api.mem.get("save", 0)
    ai = _ai(api)
    if res < 30000:
        for k in ("coal", "rare", "rubber", "oil"):
            spare = st.get(k, 0) - KEEP[k][ai]
            if spare < 20: continue
            # a heap that lies idle for centuries is worth more as money, even at the lowest price
            low = 1.2 if (ai < 3 or spare > 2000) else 3.0
            if _num((mk.get(k) or {}).get("sell_price")) < low: continue
            if api.cmd("sell %s %d" % (k, int(min(spare, 500)))).startswith("ok"):
                api.count("mk_sell")
    big = 1 if res < 50000 else (4 if res < 200000 else 12)
    wants = [("steel", (400 if ai == 0 else 1500) * big, 0), ("coal", 200 * big, 0), ("oil", 500 * big, 4),
             ("rare", 150 * big, 3), ("rubber", 100 * big, 3)]
    if res <= floor: return
    for k, want, minage in wants:
        if ai < minage: continue
        have = st.get(k, 0)
        m = mk.get(k) or {}
        avail = _num(m.get("stock"))
        price = _num(m.get("buy_price"), 99.0)
        if have >= want or avail < 10 or price > 15: continue
        n = int(min(want - have, avail * 0.9, (res - floor) * 0.3 / max(price * 1.3, 1.0)))
        if n < 5: continue
        r = api.cmd("buy %s %d" % (k, n))
        if r.startswith("ok"):
            api.count("mk_buy_" + k)
            res -= n * price * 1.2
        if res <= floor: break

def _economy(api):
    if api.t < 48 or api.t % 24 >= 6: return
    eco = api.economy or {}
    works = eco.get("works") or []
    busy = set()
    for w in works:
        try: busy.add(w[1])
        except Exception: pass
    skip = api.mem.setdefault("ecoskip", {})
    ag = api.age
    if api.mem.get("eco_age") != ag:
        api.mem["eco_age"] = ag
        skip.clear()
    st = api.stock
    res = st.get("res", 0)
    coal = st.get("coal", 0)
    steel = st.get("steel", 0)
    maxw = 12
    lim = 3
    if res > 1500: lim = 5
    if res > 3000: maxw = 20; lim = 8
    if res > 4500: lim = 10
    if res > 10000: maxw = 30; lim = 14
    if res > 25000: maxw = 50; lim = 20
    if res > 60000: maxw = 80; lim = 40
    if res > 200000: maxw = 150; lim = 60
    if len(works) >= maxw: return
    reserve = 500.0 + api.mem.get("save", 0)
    if api.income < 0: reserve += 1500.0
    bord = api.border or {}
    if res > 60000 or (_ai(api) >= 3 and res > 15000): bord = {}
    cands = []
    seen = set()
    for p in eco.get("provs") or []:
        pid = p.get("prov")
        seen.add(pid)
        if pid is None or pid in busy or pid in bord: continue
        d = p.get("dev", 0) or 0
        inf = p.get("infra", 0) or 0
        city = p.get("city")
        cap = 2 + 1.5 * inf - (0 if city else 1)
        base = p.get("base", 0) or 0
        agg = p.get("agg", 1.0) or 1.0
        lvl = int(d) + 1
        pp = api.provs.get(pid) or {}
        ppl = pp.get("people")
        if ppl is not None:
            # 50 thousand people work one level
            hands = lvl <= _num(ppl) / 50.0 + 0.4
        else:
            dh = pp.get("dev_hands")
            hands = dh is None or lvl <= _num(dh, 9.0) + 0.5
        if hands and lvl <= cap and lvl <= 6:
            if skip.get("d%d" % pid, -1) > api.t or p.get("dev_cost") is None: continue
            gain = (base * 0.3 + 0.8) * agg - 0.12 * (lvl * lvl - d * d)
            cost = 50.0 * lvl + 24 * lvl
            if gain > 0: cands.append((gain / cost, "develop", pid, 50 * lvl, 8 * lvl, 0))
        elif inf < 3 and ((hands and (city or d >= 1)) or res > 30000):
            if skip.get("b%d" % pid, -1) > api.t or p.get("infra_cost") is None: continue
            il = int(inf) + 1
            gain = (base * 0.3 + 0.8) * agg * 0.8
            cost = 60.0 * il
            cands.append((gain / cost * 0.7, "build", pid, 30 * il, 0, 6 * il))
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or pid in seen or pid in busy or pid in bord or not p.get("supplied"): continue
        # bare land with people enough for a first level
        if _num(p.get("people")) >= 32 and _num(p.get("integ"), 1.0) >= 0.5 and skip.get("d%d" % pid, -1) <= api.t:
            gain = 0.3 * _num(p.get("y")) + 0.68
            cands.append((gain / 74.0, "develop", pid, 50, 8, 0))
        elif res > 15000 and skip.get("b%d" % pid, -1) <= api.t:
            # with infrastructure the works of the land reach its people
            cands.append((0.0001, "build", pid, 30, 0, 6))
    cands.sort(reverse=True)
    n = 0
    tries = 0
    for sc, kind, pid, cr, cc, cs in cands:
        if n >= lim or len(works) + n >= maxw or tries > lim * 3: break
        if res - cr < reserve or coal < cc or steel < cs + (40 if cs else 0): continue
        tries += 1
        r = api.cmd("%s P%d" % (kind, pid))
        if r.startswith("ok"):
            n += 1
            res -= cr
            coal -= cc
            steel -= cs
            api.count(kind)
        else:
            skip[("d" if kind == "develop" else "b") + str(pid)] = api.t + (2400 if "top level" in r else 240)

def _rails(api):
    ai = _ai(api)
    if api.t < 2000 or api.t % (24 if ai >= 3 else 96) >= 6: return
    res = api.stock.get("res", 0)
    if res < (6000 if ai >= 3 else 12000): return
    known = api.known or []
    kind = "rail" if "railways" in known else ("road" if "roads" in known else None)
    if kind == "rail" and api.stock.get("steel", 0) < 300: kind = "road" if "roads" in known else None
    if not kind: return
    deps = [p for p, d in (api.depots or {}).items() if (d.get("opens_in") or 0) <= 0]
    bord = sorted((api.border or {}).keys())
    if not deps or not bord: return
    todo = 1
    if ai >= 3: todo = min(8, 1 + int(res / 15000.0), len(bord))
    i = api.mem.get("rl_i", 0)
    for _ in range(todo):
        b = bord[i % len(bord)]
        i += 1
        bp = api.provs.get(b) or {}
        best = None
        bd = 1e18
        for d in deps:
            dp = api.provs.get(d) or {}
            q = (dp.get("x", 0) - bp.get("x", 0)) ** 2 + (dp.get("y0", 0) - bp.get("y0", 0)) ** 2
            if q < bd and d != b:
                bd = q
                best = d
        if best is None: continue
        r = api.cmd("%s P%d P%d" % (kind, best, b))
        if r.startswith("ok"): api.count("rail_" + kind)
    api.mem["rl_i"] = i

def _ships(api):
    # a small fleet at home: every warship keeps pirates off two harbours
    if api.t % 24 >= 6 or "shp" not in (api.can_raise or []): return
    mem = api.mem
    if api.t < mem.get("shp_t", -1) or api.income < 30: return
    if not _afford(api, "shp", 1, 500 + mem.get("save", 0)): return
    tr = (api.budget or {}).get("sea_trade") or {}
    ports = tr.get("ports")
    if isinstance(ports, (list, tuple, set, dict)): ports = len(ports)
    coastal = []
    for c in (api.cities or []):
        p = api.provs.get(c) or {}
        if p.get("coast") and p.get("supplied") and p.get("owner") == "me": coastal.append(c)
    if not coastal: return
    ports = max(_num(ports), float(len(coastal)))
    have = sum(1 for u in api.units if u["type"] == "shp")
    if have >= min(16, int(ports / 2.0) + 1): return
    i = mem.get("shp_i", 0)
    mem["shp_i"] = i + 1
    r = api.cmd("recruit shp 1 P%d" % coastal[i % len(coastal)])
    if r.startswith("ok"):
        mem["shp_t"] = api.t + 96
        api.count("ship")
    else:
        mem["shp_t"] = api.t + 48
        api.count("ship_refused")

def _steel_short(api):
    return api.mem.get("stl_blk", -1) > api.t

def _nosteel(api, t):
    c = api.unit_costs.get(t) or {}
    return not c.get("steel") and not c.get("oil") and not c.get("rare")

def _pick(api, prefs, fallback="inf"):
    short = _steel_short(api)
    for t in prefs:
        if t in (api.can_raise or []) and _afford(api, t):
            if short and not _nosteel(api, t): continue
            return t
    return fallback

def _rcities(api):
    mem = api.mem
    if api.t - mem.get("rc_t", -999) < 24 and "rc" in mem: return mem["rc"]
    bord = api.border or {}
    out = []
    for c in (api.cities or []):
        p = api.provs.get(c, {})
        if not p.get("supplied") or p.get("owner") != "me" or c in bord: continue
        out.append(c)
    if api.capital not in out: out.append(api.capital)
    mem["rc"] = out
    mem["rc_t"] = api.t
    return out

def _frontinfo(api):
    # (units per border province, units a border province feeds), once a day
    mem = api.mem
    if api.t - mem.get("fi_t", -999) < 24 and "fi" in mem: return mem["fi"]
    upp = 0.0
    hl = 0.0
    try:
        fr = (api.army(1) or {}).get("front") or {}
        upp = _num(fr.get("units_per_province"))
        hl = _num(fr.get("holds")) / max(1, len(api.border or {}))
    except Exception:
        pass
    mem["fi"] = [upp, hl]
    mem["fi_t"] = api.t
    return mem["fi"]

def _armycap(api, nown):
    # what the land really feeds: a share of what the line holds, and a share for every province
    loose = 40 * nown + 300
    if api.t < 1500: return loose
    upp, hl = _frontinfo(api)
    if hl <= 0: return min(loose, 30 * nown + 300)
    cap = 0.5 * hl * max(1, len(api.border or {})) + 35 * nown + 300
    if api.wars or api.mem.get("foe"): cap *= 1.3
    if api.stock.get("res", 0) > 100000: cap *= 1.3
    return int(cap)

def _shed(api, nown, inop):
    # an army far beyond what the land feeds starves as a whole: send its spent part home
    if api.t % 48 >= 6 or api.t < 3000 or api.wars: return
    n = len(api.units)
    cap = _armycap(api, nown)
    if n < 2.0 * cap or n < 1500: return
    c = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["id"] in inop or u.get("fighting") or u.get("at_sea"): continue
        if u.get("garrison") or u["rdy"] > 30: continue
        c.append((0 if u.get("old") else 1, u["str"], u["id"]))
    c.sort()
    ids = [i for a, b, i in c[:max(10, int(0.02 * n))]]
    if ids and api.cmd("disband " + _csv(ids)).startswith("ok"): api.count("shed", len(ids))

def _recruit(api, counts, armor_seen, nown, gneed):
    mem = api.mem
    res = api.stock.get("res", 0)
    if len(api.units) > 0 and api.income < 2 and api.t > 48 and res < 3000: return
    if len(api.units) > _armycap(api, nown):
        api.count("rec_size_cap")
        return
    if mem.get("rec_blk", -1) > api.t: return
    atwar = bool(api.wars) or bool(mem.get("foe"))
    b = api.budget or {}
    us = _num(b.get("upkeep_share"))
    nat = b.get("net_after_training")
    nat = _num(nat if nat is not None else api.income)
    if api.t > 400:
        ucap = 0.5 if atwar else (0.35 if api.year < 1000 else (0.4 if api.year < 1700 else 0.5))
        if atwar and api.year >= 1500: ucap = 0.65
        if res < 3000: ucap -= 0.05
        elif res > 9000: ucap += 0.4
        elif res > 6000: ucap += 0.2
        if us > ucap and res < 20000:
            api.count("rec_upkeep_cap")
            return
        # a purse may be drawn down, but it must last 300 days, or to the end of the war
        left = min(300.0, (57600 - api.t) / 24.0 + 5)
        if nat < 0 and res < -nat * left:
            api.count("rec_bank_cap")
            return
    pend = mem.get("rq", 0)
    save = mem.get("save", 0)
    extra = 15
    if api.t > 200: extra = 200 + (0.4 if atwar else 1.0) * save
    # re-equipping the men we have comes before raising new ones
    if api.old_units and api.old_units > 200: extra += 800
    n = 3
    if res > 800: n = 5
    if res > 2500: n = 8
    if res > 6000: n = 14
    if res > 15000: n = 24
    if res > 40000: n = 40
    if res > 80000: n = 60
    if res > 200000: n = 90
    cities = _rcities(api)
    ci = mem.get("ci", 0)
    fails = 0
    ntot = len(api.units)
    for _ in range(n):
        nrec = counts.get("rec", 0)
        ncomb = ntot - nrec
        if nrec < 3 or (nrec < 10 and api.t > 300 and ncomb > 20 and nrec * 20 < ncomb):
            typ = "rec"
        elif gneed > 0 and counts.get("mil", 0) < gneed:
            typ = "mil"
        else:
            k = pend % 10
            if armor_seen and k in (3, 8): typ = _pick(api, ["atg", "art"])
            elif k in (2, 6): typ = _pick(api, ["rkt", "art"])
            elif k == 9: typ = _pick(api, ["hvt", "arm", "art"])
            elif k in (4, 7): typ = _pick(api, ["mec", "grn", "mtn"])
            elif k == 5: typ = _pick(api, ["arm", "eng"])
            elif k == 0: typ = _pick(api, ["arm", "mot", "cav"])
            else: typ = "inf"
        if not _afford(api, typ, 1, extra):
            if typ != "mil" and _steel_short(api) and _afford(api, "mil", 1, extra): typ = "mil"
            else: break
        city = cities[ci % len(cities)] if cities else api.capital
        ci += 1
        r = api.cmd("recruit %s 1 P%d" % (typ, city))
        if not r.startswith("ok"):
            r = api.cmd("recruit %s 1" % typ)
            if not r.startswith("ok"):
                if "service policy" in r:
                    api.count("rec_levy_cap")
                    mem["rec_blk"] = api.t + 24
                    break
                if "steel" in r or "oil" in r or "rare" in r:
                    mem["stl_blk"] = api.t + 48
                    api.count("rec_steel_ref")
                fails += 1
                if fails >= 2:
                    mem["rec_blk"] = api.t + 12
                    break
                continue
        counts[typ] = counts.get(typ, 0) + 1
        ntot += 1
        if typ not in ("rec", "mil"): pend += 1
    mem["rq"] = pend
    mem["ci"] = ci

def _models(api):
    mem = api.mem
    pst = mem.setdefault("pst", {})
    norf = mem.setdefault("norf", {})
    marks = api.marks or {}
    for ty, s in (api.stats or {}).items():
        mk = marks.get(ty)
        v = _num(s.get("atk", 0)) + _num(s.get("dfn", 0))
        old = pst.get(ty)
        if old and old[0] == mk: continue
        if old and mk is not None and v < 1.04 * old[1]:
            norf[ty] = mk
            api.count("norefit_model")
        pst[ty] = [mk, v]

def _norefit(api, ty):
    mk = (api.marks or {}).get(ty)
    return mk is not None and api.mem.get("norf", {}).get(ty) == mk

def _refit(api, inop):
    if not api.old_units or api.mem.get("rf_blk", -1) > api.t: return
    res = api.stock.get("res", 0)
    if res < 500 + api.mem.get("save", 0): return
    lim = 40
    if res > 1000: lim = 120
    if res > 7000: lim = 160
    if res > 20000: lim = 220
    done = 0
    skip = set()
    todo = []
    for u in api.units:
        if not u.get("old") or u["id"] in inop or u.get("dom", 0) != 0: continue
        if not u.get("can_refit") or u.get("path"): continue
        if u.get("state") in ("moving", "assault", "defending", "routing"): continue
        if _norefit(api, u["type"]): continue
        # the line first, the watchmen of the interior and the militia last
        todo.append(((1 if u.get("garrison") else 0) + (2 if u["type"] == "mil" else 0), u["id"], u["type"]))
    todo.sort()
    for pri, uid, ty in todo:
        if done >= lim: break
        if ty in skip: continue
        c = api.refit_cost.get(ty) or {}
        if res < c.get("res", 0) + 350: break
        if any(c.get(k, 0) and api.stock.get(k, 0) < c.get(k, 0) * (done + 1) + 30 for k in ("steel", "oil", "rare")):
            skip.add(ty)
            continue
        r = api.cmd("refit %d" % uid)
        if r.startswith("ok"):
            done += 1
            res -= c.get("res", 0)
        elif "need" in r:
            api.mem["rf_blk"] = api.t + 24
            api.count("refit_block")
            return

def _depots(api, nown):
    # depots feed the line, raise what the realm can administer, and keep it alive when the capital falls
    t = api.t
    if t < 72 or t % 24 >= 6: return
    deps = api.depots or {}
    cap = api.capital
    mem = api.mem
    nd = len(deps)
    if nd < mem.get("ndep", nd): mem["deplost"] = t
    mem["ndep"] = nd
    ai = _ai(api)
    for p, d in list(deps.items()):
        if (d.get("opens_in") or 0) > 0: continue
        fd = d.get("foreign_dist")
        if fd == 1: w = 0.05
        elif fd == 2: w = 0.1
        elif fd == 3: w = 0.5
        else: w = 2.0
        if p == cap:
            if fd == 1: w = 0.5
            elif fd == 2: w = 2.0
            else: w = 8.0
        if abs((d.get("weight") or 0) - w) > 0.04:
            api.cmd("depot P%d %s" % (p, w))
    res = api.stock.get("res", 0)
    opening = 0
    over = False
    for d in deps.values():
        if (d.get("opens_in") or 0) > 0: opening += 1
        if (d.get("load") or 0) > (d.get("capacity") or 30) * 0.9: over = True
    if opening >= (3 if ai >= 2 and res > 3000 else 1): return
    if res > 4000 and nd < 3: over = True
    if res > 12000 and nd < 6: over = True
    if res > 40000 and nd < 10: over = True
    top = 16
    mind = 20 if nd < 6 else 14
    if ai == 2 and res > 6000:
        # the industrial age feeds an army only near its depots: lay the net before it comes
        top = min(26, 4 + nown // 7)
        mind = 14
        if nd < top: over = True
    if ai >= 3:
        top = min(45, 4 + nown // 5)
        mind = 11
        if nd < top and res > 1500: over = True
    pe = api.people or {}
    load = max(_num(pe.get("load")), _num(pe.get("provinces")))
    admin = _num(pe.get("admin"), 999.0)
    if res > 600 and load >= admin - 12:
        over = True
        top = max(top, 20)
        mind = min(mind, 11)
        api.count("depot_admin")
    if not over or nd >= top or res < 350 + mem.get("save", 0): return
    provs = api.provs
    near = set((api.border or {}).keys())
    if ai < 3:
        for b in list(near):
            for n in provs.get(b, {}).get("nbrs", []): near.add(n)
    dxy = []
    for p in deps:
        pp = provs.get(p)
        if pp: dxy.append((pp.get("x", 0), pp.get("y0", 0)))
    best = None
    bs = -1e9
    for pid, p in provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or pid in deps or pid in near: continue
        x = p.get("x", 0)
        y = p.get("y0", 0)
        dmin = 1e9
        for (a, b) in dxy:
            d = math.sqrt((x - a) ** 2 + (y - b) ** 2)
            if d < dmin: dmin = d
        if dmin < mind: continue
        sc = min(dmin, 80) + (25 if p.get("city") else 0) - (40 if p.get("harsh") else 0)
        if sc > bs:
            bs = sc
            best = pid
    if best is not None:
        r = api.cmd("depot P%d 1" % best)
        api.count("depot_open" if r.startswith("ok") else "depot_fail")
    else:
        api.count("depot_nosite")

def _val(api, k):
    if k == "res": return 1.0
    if k == "mp": return 2.0
    have = api.stock.get(k, 0)
    if k == "steel":
        if have < 500: return 8.0
        if have < 2000: return 4.0
        return 1.0
    if have < 150: return 4.0
    if have < 500: return 1.5
    return 0.3

def _setfoe(mem, f, t, nown):
    mem["foe"] = f
    mem["foe_p"] = t
    mem["foe_t"] = t
    mem["foe_g"] = t
    mem["foe_n"] = nown
    mem["foe_hi"] = nown

def _foe(api, nown, rdy):
    # a war of choice: a rested army, local superiority, and dropped as soon as it goes wrong
    mem = api.mem
    t = api.t
    foe = mem.get("foe")
    fr = api.fronts or {}
    pacts = api.pacts or {}
    pe = api.people or {}
    if not foe and not mem.get("kin3") and KIN in fr and api.year < 1500:
        # the kindred neighbour rose again and is weak: its pact is not renewed, the war follows
        mem["kin3"] = t
        _setfoe(mem, KIN, t, nown)
        api.count("foe_kin")
        return KIN
    if foe:
        p = pacts.get(foe)
        if p and foe in fr:
            # the pact is running out; the clock of the war starts after it
            mem["foe_t"] = t
            mem["foe_g"] = t
            mem["foe_n"] = nown
            mem["foe_hi"] = nown
            if t - mem.get("foe_p", t) > 1800:
                mem["foe"] = None
                mem["foe_cd"] = t + 1500
                api.count("foe_pactlong")
                return None
            return foe
        n0 = mem.get("foe_n", nown)
        el = t - mem.get("foe_t", t)
        if nown > mem.get("foe_hi", n0):
            mem["foe_hi"] = nown
            mem["foe_g"] = t
        hi = mem.get("foe_hi", n0)
        bad = nown <= hi - 6
        stale = t - mem.get("foe_g", mem.get("foe_t", t)) > 2400
        full = _num(pe.get("over")) > 0.6
        if foe not in fr or bad or stale or full or el > 7200:
            api.count("foe_bad" if bad else ("foe_full" if full else "foe_end"))
            mem["foe"] = None
            mem["foe_cd"] = t + (5000 if bad else 1000)
            return None
        return foe
    if api.year < 500 or t < mem.get("foe_cd", -1) or t > 55500: return None
    ai = _ai(api)
    res = api.stock.get("res", 0)
    purse = (3000, 4000, 8000, 20000, 30000, 30000, 30000)[ai]
    if KIN in fr and api.year < 1500: purse = 1500
    if api.wars or res < purse or rdy < 65: return None
    if api.income < 60 and not (api.income > 0 and res > 2 * purse): return None
    nold = sum(1 for u in api.units if u.get("old") and not _norefit(api, u["type"]))
    if nold > 0.4 * len(api.units):
        api.count("foe_wait_refit")
        return None
    if _num(pe.get("over")) > 0.15: return None
    seen = {}
    for pid, e in api.enemy.items():
        f = api.owner_name.get(pid)
        if f: seen[f] = seen.get(f, 0.0) + _num(e.get("str")) * (1.0 if e.get("exact") else 1.3)
    total = 0.0
    for d in fr.values(): total += _num(d.get("str"))
    best = None
    bs = 0.0
    for f, d in fr.items():
        # until 1500 only the kindred neighbour; every other pact is kept
        if f != KIN and api.year < 1500: continue
        p = pacts.get(f)
        if p and (p.get("ends") is None or p.get("ends") - t > 1500): continue
        ts = max(_num(d.get("seen_str")), seen.get(f, 0.0))
        land = _num(((api.powers or {}).get(f) or {}).get("land"))
        if land > 1.3 * nown: continue
        others = 0.0
        for g, d2 in fr.items():
            if g != f: others += _num(d2.get("seen_str"))
        ms = min(total * (0.85 if f == KIN else 0.7), max(_num(d.get("str")), total - 0.7 * others))
        if ms < 5000: continue
        r = ms / (ts + 1000.0)
        if r > (1.3 if f == KIN else 3.0) and r > bs:
            best = f
            bs = r
    if best:
        _setfoe(mem, best, t, nown)
        api.count("foe_pick")
    return best

def _answers(api):
    foe = api.mem.get("foe")
    for o in (api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance"):
            if foe and o.get("frm") == foe:
                api.cmd("reject %s" % o["id"])
                continue
            r = api.cmd("accept %s" % o["id"])
            api.count("pact_acc" if r.startswith("ok") else "pact_accfail")
        elif k in ("trade", "supply"):
            bad = False
            vt = 0.0
            vy = 0.0
            for kk, v in (o.get("they_give") or {}).items():
                if str(kk).startswith("P"): continue
                vt += _num(v) * _val(api, kk)
            for kk, v in (o.get("you_give") or {}).items():
                if str(kk).startswith("P"):
                    bad = True
                    continue
                v = _num(v, 1e12)
                vy += v * _val(api, kk)
                if k == "supply": v = v * 10
                if kk == "mp" or v > api.stock.get(kk, 0) - (300 if kk == "res" else 100): bad = True
            if not bad and vt > vy * 1.05:
                r = api.cmd("accept %s" % o["id"])
                if r.startswith("ok"): api.count("trade_acc")
            else:
                api.cmd("reject %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])

def _diplo(api, nown, rdy):
    mem = api.mem
    pacts = api.pacts or {}
    wars = api.wars or []
    foe = _foe(api, nown, rdy)
    newround = api.t - mem.get("dip_t", -1000) >= 120
    if newround: mem["dip_t"] = api.t
    warround = api.t - mem.get("dipw_t", -1000) >= 48
    if warround: mem["dipw_t"] = api.t
    pending = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
    near = api.fronts or {}
    order = sorted(list(api.met or []), key=lambda f: (0 if f in wars else 1, 0 if f in near else 1, f))
    # late in the calendar an undated pact would bind for hundreds of days
    term = " 1200" if api.year >= 1500 else ""
    sent = 0
    for f in order:
        p = pacts.get(f)
        none = p is None or p.get("kind") == "truce"
        if f == foe:
            # a running pact is kept to its end; it is only not renewed
            if p is None and f not in wars:
                if api.cmd("declare %s" % f).startswith("ok"): api.count("declare")
            continue
        if sent >= 14: break
        if f in pending: continue
        if none:
            if not (newround or (warround and (f in wars or f in near))): continue
            r = api.cmd("offer %s pact%s" % (f, term))
            if term and not r.startswith("ok"): api.cmd("offer %s pact" % f)
            wrote = mem.setdefault("wrote", {})
            if f not in wrote:
                api.cmd("say %s Austral offers a pact. We will not attack while a pact holds." % f)
                wrote[f] = api.t
            sent += 1
        elif p.get("ends") is not None and p.get("ends") - api.t < 96:
            r = api.cmd("offer %s pact%s" % (f, term))
            if term and not r.startswith("ok"): r = api.cmd("offer %s pact" % f)
            if r.startswith("ok"): api.count("pact_renew")
            sent += 1

def _trade(api):
    # only purchases: what we have to sell goes to the open market
    if api.t % 24 >= 6 or api.t < 100: return
    met = set(api.met or [])
    fs = sorted(f for f in (api.pacts or {}) if f in met)
    if not fs: return
    out = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
    st = api.stock
    res = st.get("res", 0)
    ai = _ai(api)
    k0 = api.t // 24
    swant = 1500 if res < 100000 else 8000
    owant = 300 if res < 100000 else 3000
    maxs = 3 if res < 100000 else 6
    sent = 0
    for j in range(len(fs)):
        if sent >= maxs: break
        f = fs[(k0 * maxs + j) % len(fs)]
        if f in out: continue
        q = None
        tag = ""
        needoil = res > 3000 and st.get("oil", 0) < owant and api.fuel_per_day > 0.5
        if needoil and (sent % 2 == 0 or st.get("steel", 0) >= swant):
            q = "3000 res for 400 oil" if res > 50000 else "500 res for 100 oil"
            tag = "buy_oil"
        elif res > 3000 + api.mem.get("save", 0) and st.get("steel", 0) < swant and ai >= 1:
            if res > 200000: q = "8000 res for 500 steel"
            elif res > 50000: q = "3000 res for 300 steel"
            elif res > 10000: q = "800 res for 100 steel"
            else: q = "400 res for 60 steel"
            tag = "buy_steel"
        if not q: break
        r = api.cmd("offer %s trade %s" % (f, q))
        if r.startswith("ok"): api.count(tag)
        sent += 1

def _dstr(api, tgt):
    e = api.enemy.get(tgt)
    d = 0.0
    if e: d = e["str"] * (1.0 if e.get("exact") else 1.4)
    for n in api.provs.get(tgt, {}).get("nbrs", []):
        e2 = api.enemy.get(n)
        # only the neighbours of the same realm come to its help
        if e2 and api.provs.get(n, {}).get("owner") == "enemy" and api.owner_name.get(n) not in (api.pacts or {}):
            d += 0.3 * e2["str"]
    return d

def _need(api, tgt):
    pr = api.provs.get(tgt, {})
    f = pr.get("fort", 0) or 0
    k = 3.0 if api.stock.get("res", 0) > 300000 else 3.5
    if api.owner_name.get(tgt) == KIN and api.year < 1500: k = 2.9
    return _dstr(api, tgt) * k * TDF.get(pr.get("terrain"), 1.0) * (1 + 0.3 * f) * (1.1 if pr.get("city") else 1.0) + 700

def _pwin(api, tgt, att, rdy, bon, heavy, dirs=1):
    m = api.model or {}
    w = m.get("w")
    mu = m.get("mean")
    sd = m.get("std")
    if not w or not mu or not sd: return 0.8
    pr = api.provs.get(tgt, {})
    e = api.enemy.get(tgt)
    d = e["str"] * (1.0 if e.get("exact") else 1.4) if e else 0.0
    x = [math.log((att + 1.0) / (d + 1.0)), TDF.get(pr.get("terrain"), 1.0),
         float(pr.get("fort", 0) or 0), 1.0 if pr.get("city") else 0.0,
         bon / 100.0, rdy / 100.0, heavy, float(dirs)]
    z = m.get("b", 0.0)
    for i in range(min(len(w), len(x))):
        z += w[i] * (x[i] - mu[i]) / (sd[i] if sd[i] else 1.0)
    return _sig(z)

def _targets(api, base, taken):
    provs = api.provs
    pacts = api.pacts or {}
    wars = api.wars or []
    fails = api.mem.setdefault("fails", {})
    caps = set((api.enemy_capitals or {}).values())
    hvok = any(k in (api.can_raise or []) for k in ("art", "rkt", "eng"))
    foe = api.mem.get("foe")
    out = []
    seen = set()
    for b in base:
        for n in provs.get(b, {}).get("nbrs", []):
            if n in seen or n in taken: continue
            seen.add(n)
            pr = provs.get(n)
            if not pr or pr.get("owner") != "enemy": continue
            on = api.owner_name.get(n)
            if on in pacts: continue
            if on != foe and on not in wars: continue
            if fails.get(str(n), -9999) > api.t - (400 if on == KIN else 900): continue
            if (pr.get("fort", 0) or 0) >= 2 and not hvok: continue
            sc = _need(api, n) - (pr.get("y", 0) or 0) * 8
            sc -= (pr.get("steel", 0) or 0) * 60 + (pr.get("oil", 0) or 0) * 30
            if pr.get("city"): sc -= 60
            if pr.get("harsh"): sc += 200
            if n in caps: sc -= 3000
            if n in (api.enemy_depots or {}): sc -= 2000
            if foe and on == foe: sc -= 300
            out.append((sc, n))
    out.sort()
    return out

def _stages_for(api, tgt, cnt):
    c = []
    for n in api.provs.get(tgt, {}).get("nbrs", []):
        pr = api.provs.get(n, {})
        if pr.get("owner") != "me": continue
        s = cnt.get(n, 0) * 10 - (50 if pr.get("harsh") else 0)
        # a stage without stores cannot feed an assault
        if _num(pr.get("stock"), 300.0) < 200: s -= 400
        if tgt in (pr.get("sea") or []): s -= 40
        if tgt in (pr.get("river") or []): s -= 30
        c.append((s, n))
    c.sort(reverse=True)
    return [n for s, n in c[:3]]

def _free(api, u, inop):
    if u["id"] in inop or u["type"] in ("rec", "mil") or u.get("dom", 0) != 0: return False
    if u.get("expand") or u.get("explore") or u.get("garrison"): return False
    if u.get("old") and not _norefit(api, u["type"]): return False
    if u["str"] < 85 or u["mor"] < 60 or u["rdy"] < 75: return False
    return u["state"] not in ("routing", "shaken", "refitting", "assault", "preparing")

def _heavy(byid, ids):
    if not ids: return 0.0
    return sum(1 for i in ids if byid[i]["type"] in HEAVY) / float(len(ids))

def _worth(p):
    v = (p.get("y", 0) or 0) + 0.5 * (p.get("mp", 0) or 0) + 3 * (p.get("steel", 0) or 0)
    v += 2 * ((p.get("oil", 0) or 0) + (p.get("rare", 0) or 0) + (p.get("coal", 0) or 0))
    return v + (5 if p.get("city") else 0)

def _rich_neutral(api):
    mem = api.mem
    if api.t - mem.get("rn_t", -999) < 24 and "rn" in mem: return mem["rn"]
    lst = []
    for pid, p in api.provs.items():
        if p.get("owner") != "neutral" or p.get("harsh"): continue
        lst.append((_worth(p), pid))
    lst.sort(reverse=True)
    mem["rn"] = [pid for v, pid in lst[:12]]
    mem["rn_t"] = api.t
    return mem["rn"]

def _party(p):
    # units needed against the locals of a free province
    loc = p.get("locals")
    s = 250.0 if loc is None else _num(loc, 250.0)
    if 0 < s < 15: s *= 100.0
    k = TDF.get(p.get("terrain"), 1.0) + (0.25 if p.get("city") else 0.0)
    return max(5, int(s * 3.5 * k / 100.0) + 2)

def _colonise(api, units, byid, cnt, inop, can_expand):
    # the idle line takes the free land next door: gather in one province, then go in together
    mem = api.mem
    t = api.t
    provs = api.provs
    cols = mem.setdefault("cols", {})
    cfail = mem.setdefault("cfail", {})
    for k in list(cols.keys()):
        C = cols[k]
        tgt = int(k)
        ids = [i for i in C["u"] if i in byid]
        weak = [i for i in ids if byid[i]["str"] < 35 or byid[i]["state"] in ("routing", "shaken")]
        if weak:
            api.cmd("front " + _csv(weak))
            for i in weak: byid[i]["front"] = True
            ws = set(weak)
            ids = [i for i in ids if i not in ws]
        C["u"] = ids
        ow = (provs.get(tgt) or {}).get("owner")
        if ow == "me":
            api.count("col_taken")
            if ids:
                # one stays behind until the land is calm, the others are free for the next party
                if api.cmd("garrison %d" % ids[0]).startswith("ok"): byid[ids[0]]["garrison"] = True
            del cols[k]
            continue
        tot = sum(byid[i]["str"] for i in ids)
        stage_ok = (provs.get(C["s"]) or {}).get("owner") == "me"
        if (not ids or ow == "enemy" or t - C["t"] > 500 or tot < 0.45 * C["s0"]
                or (C["ph"] == "g" and not stage_ok)):
            api.count("col_failed")
            cfail[k] = t
            if ids:
                api.cmd("front " + _csv(ids))
                for i in ids: byid[i]["front"] = True
            del cols[k]
            continue
        for i in ids: inop.add(i)
        if C["ph"] == "g":
            at = [i for i in ids if byid[i]["prov"] == C["s"] and not byid[i]["path"]]
            lag = [i for i in ids if byid[i]["prov"] != C["s"] and not byid[i]["path"]]
            el = t - C["t"]
            if len(at) >= 0.9 * len(ids) or (el > 120 and len(at) >= 0.7 * len(ids)):
                if api.cmd("move %s P%d" % (_csv(ids), tgt)).startswith("ok"):
                    C["ph"] = "a"
                    C["mv"] = t
                    api.count("col_launch")
                else:
                    api.count("col_refused")
                    C["t"] = min(C["t"], t - 480)
            elif lag:
                api.cmd("move %s P%d" % (_csv(lag), C["s"]))
        elif t - C.get("mv", t) >= 24:
            idle = [i for i in ids if not byid[i]["path"] and not byid[i].get("fighting")]
            C["mv"] = t
            if idle: api.cmd("move %s P%d" % (_csv(idle), tgt))
    if t % 12 >= 6 or not can_expand: return
    maxc = 3 if (api.wars or mem.get("foe")) else 12
    if len(cols) >= maxc: return
    pe = api.people or {}
    roomy = _num(pe.get("load")) + len(cols) < 0.6 * _num(pe.get("admin"), 90.0)
    if len(cols) + _num(pe.get("load")) > _num(pe.get("admin"), 90.0) - 3: return
    cands = []
    seen = set()
    for b in (api.neutral_border or []):
        for n in (provs.get(b) or {}).get("nbrs", []):
            if n in seen: continue
            seen.add(n)
            p = provs.get(n)
            if not p or p.get("owner") != "neutral" or str(n) in cols: continue
            if n in api.enemy or cfail.get(str(n), -99999) > t - 720: continue
            if p.get("harsh") and not roomy: continue
            want = _party(p)
            if want > 45: continue
            sc = (_worth(p) + 1.0) / (want + 4.0)
            if p.get("harsh"): sc *= 0.3
            cands.append((sc, n, want))
    if not cands: return
    cands.sort(reverse=True)
    pool = []
    for u in units:
        if u["id"] in inop or u["type"] in ("rec", "mil", "art", "rkt", "eng"): continue
        if u.get("garrison") or u.get("explore") or u.get("at_sea") or u.get("fighting"): continue
        if u["path"] or u.get("plan", -1) != -1: continue
        if u["str"] < 80 or u["rdy"] < 60 or u["mor"] < 50: continue
        if u["state"] in ("routing", "shaken", "refitting", "assault", "preparing"): continue
        pool.append(u)
    left = dict(cnt)
    tries = 0
    for sc, tgt, want in cands:
        if len(cols) >= maxc or len(pool) < 5 or tries >= 16: break
        tries += 1
        sts = _stages_for(api, tgt, left)
        if not sts: continue
        st = sts[0]
        sp = provs.get(st) or {}
        ds = []
        for u in pool:
            q = provs.get(u["prov"])
            if not q: continue
            d = (q.get("x", 0) - sp.get("x", 0)) ** 2 + (q.get("y0", 0) - sp.get("y0", 0)) ** 2
            if d <= 3600: ds.append((d, u["id"], u["prov"]))
        ds.sort()
        ids = []
        loc = dict(left)
        for d, i, pv in ds:
            if len(ids) >= want: break
            # a thin watch stays on every stretch of the line
            if loc.get(pv, 0) <= 3 and pv != st: continue
            loc[pv] = loc.get(pv, 0) - 1
            ids.append(i)
        if len(ids) < want:
            api.count("col_short")
            continue
        here = [i for i in ids if byid[i]["prov"] == st]
        away = [i for i in ids if byid[i]["prov"] != st]
        ok = False
        if here and api.cmd("hold " + _csv(here)).startswith("ok"): ok = True
        if away and api.cmd("move %s P%d" % (_csv(away), st)).startswith("ok"): ok = True
        if not ok:
            cfail[str(tgt)] = t
            continue
        left = loc
        cols[str(tgt)] = {"u": ids, "s": st, "t": t, "ph": "g", "mv": t,
                          "s0": sum(byid[i]["str"] for i in ids)}
        api.count("col_start")
        s = set(ids)
        for i in ids: inop.add(i)
        pool = [u for u in pool if u["id"] not in s]

def _landings(api, units, byid, cnt, inop, can_expand):
    # parties that sail to free land overseas under direct orders, and stay until it is theirs
    mem = api.mem
    t = api.t
    provs = api.provs
    lands = mem.setdefault("lands", {})
    lfail = mem.setdefault("lfail", {})
    for k in list(lands.keys()):
        L = lands[k]
        tgt = int(k)
        ids = [i for i in L["u"] if i in byid]
        L["u"] = ids
        ow = (provs.get(tgt) or {}).get("owner")
        if ow == "me":
            api.count("land_taken")
            del lands[k]
            continue
        if not ids or ow == "enemy" or t - L["t"] > 700:
            api.count("land_failed")
            lfail[k] = t
            back = [i for i in ids if not byid[i].get("fighting")]
            if back: api.cmd("front " + _csv(back))
            del lands[k]
            continue
        for i in ids: inop.add(i)
        idle = [i for i in ids if not byid[i]["path"] and byid[i]["prov"] != tgt and byid[i]["state"] != "routing"]
        if idle and t - L.get("mv", -99) >= 24:
            L["mv"] = t
            api.cmd("move %s P%d" % (_csv(idle), tgt))
    if t % 24 >= 6 or not can_expand or not api.transport_speed: return
    if len(units) < 60 or len(lands) >= 4: return
    cols = mem.get("cols") or {}
    lst = []
    for pid, z in (api.overseas or {}).items():
        if str(pid) in lands or str(pid) in cols or lfail.get(str(pid), -99999) > t - 2400: continue
        p = provs.get(pid)
        if not p or p.get("owner") != "neutral" or p.get("harsh"): continue
        lst.append((_worth(p) - 0.7 * _num(z), pid))
    if not lst: return
    lst.sort(reverse=True)
    pool = []
    for u in units:
        if u["type"] in ("art", "rkt", "eng") or not _free(api, u, inop): continue
        if u["path"] or u.get("at_sea") or u.get("fighting"): continue
        if cnt.get(u["prov"], 0) < 4: continue
        pool.append(u)
    for sc, pid in lst[:3]:
        if len(lands) >= 4 or len(pool) < 20: break
        p = provs[pid]
        want = min(40, max(8, _party(p) + 2))
        x = p.get("x", 0)
        y = p.get("y0", 0)
        ds = []
        for u in pool:
            q = provs.get(u["prov"])
            if q: ds.append(((q.get("x", 0) - x) ** 2 + (q.get("y0", 0) - y) ** 2, u["id"]))
        ds.sort()
        ids = [i for d, i in ds[:want]]
        if len(ids) < 8: break
        r = api.cmd("move %s P%d" % (_csv(ids), pid))
        if r.startswith("ok"):
            lands[str(pid)] = {"u": ids, "t": t, "mv": t}
            api.count("land_sent")
            s = set(ids)
            for i in ids: inop.add(i)
            pool = [u for u in pool if u["id"] not in s]
        else:
            lfail[str(pid)] = t
            api.count("land_refused")

def _gneed(api, cnt):
    mem = api.mem
    if api.t - mem.get("gn_t", -999) < 24 and "gn" in mem: return mem["gn"]
    n = 0
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or pid == api.capital: continue
        ig = p.get("integ")
        if ig is None: ig = 1
        if (p.get("unrest") or 0) > 0.2 or ig < 0.7:
            want = min(12, int(_num(p.get("garrison_need"), 1.0) + 0.99))
            n += max(0, max(1, want) - cnt.get(pid, 0))
    mem["gn"] = n
    mem["gn_t"] = api.t
    return n

def _longgun(api, ty):
    # guns that reach the next key point shell from the stage; short ones must march in
    if ty not in ("art", "rkt"): return False
    return _num(((api.stats or {}).get(ty) or {}).get("range")) >= 5.7

def _run_ops(api, ops, byid, inop):
    mem = api.mem
    fails = mem.setdefault("fails", {})
    provs = api.provs
    t = api.t
    foe = mem.get("foe")
    wars = api.wars or []

    def release(ids):
        if ids:
            api.cmd("front " + _csv(ids))
            for i in ids: inop.discard(i)

    for tk in list(ops.keys()):
        op = ops[tk]
        tgt = op["tgt"]
        us = op.setdefault("us", {})
        ids = [i for i in op["u"] if i in byid]
        weak = [i for i in ids if byid[i]["str"] < 40 or byid[i]["state"] in ("routing", "shaken")]
        if weak:
            release(weak)
            ws = set(weak)
            ids = [i for i in ids if i not in ws]
        if op["ph"] != "a":
            lost = [i for i in ids if provs.get(us.get(str(i), op["stage"]), {}).get("owner") != "me"]
            if lost:
                release(lost)
                ls = set(lost)
                ids = [i for i in ids if i not in ls]
        op["u"] = ids
        pr = provs.get(tgt, {})
        on = api.owner_name.get(tgt)
        if not ids or on in (api.pacts or {}):
            release(ids)
            del ops[tk]
            continue
        if pr.get("owner") == "me" and tgt not in api.enemy:
            api.count("op_taken")
            # a conquered people rises where nobody stands: a watch stays behind
            stay = [i for i in ids if byid[i]["prov"] == tgt and byid[i]["type"] not in HEAVY][:2]
            if stay and api.cmd("garrison " + _csv(stay)).startswith("ok"):
                for i in stay:
                    byid[i]["garrison"] = True
                    inop.discard(i)
                ss = set(stay)
                ids = [i for i in ids if i not in ss]
                api.count("op_watch", len(stay))
            release(ids)
            del ops[tk]
            continue
        if op["ph"] != "a" and on != foe and on not in wars:
            release(ids)
            del ops[tk]
            continue
        tot = sum(byid[i]["str"] for i in ids)
        if tot < 0.7 * op.get("s0", tot):
            fails[str(tgt)] = t
            api.count("op_failed")
            release(ids)
            del ops[tk]
            continue
        ph = op["ph"]
        drop = False
        if ph == "g":
            at = []
            lagby = {}
            for i in ids:
                s = us.get(str(i), op["stage"])
                u = byid[i]
                if u["path"]: continue
                if u["prov"] == s: at.append(i)
                else: lagby.setdefault(s, []).append(i)
            for s in lagby:
                api.cmd("move %s P%d" % (_csv(lagby[s]), s))
            if len(at) >= 0.85 * len(ids) or (t - op["t0"] > 100 and len(at) >= max(8, 0.6 * len(ids))):
                r = api.cmd("prepare %s P%d" % (_csv(at), tgt))
                if r.startswith("ok"):
                    op["ph"] = "p"
                    op["tp"] = t
                    ats = set(at)
                    release([i for i in ids if i not in ats])
                    op["u"] = at
                    op["s0"] = sum(byid[i]["str"] for i in at)
                    ids = at
                else:
                    drop = True
            elif t - op["t0"] > 160:
                drop = True
        elif ph == "p":
            n = float(len(ids))
            bon = sum(byid[i].get("bonus", 0) for i in ids) / n
            rdy = sum(byid[i]["rdy"] for i in ids) / n
            e = api.enemy.get(tgt)
            waited = t - op.get("tp", t)
            dirs = len(set(us.get(str(i), op["stage"]) for i in ids))
            p = _pwin(api, tgt, tot, rdy, bon, _heavy(byid, ids), dirs)
            strong = tot >= 2.5 * _dstr(api, tgt)
            go = False
            if not e and waited >= 12 and rdy >= 70 and pr.get("visible"): go = True
            elif bon >= 40 and rdy >= 80 and p >= 0.78 and strong: go = True
            elif waited >= 200:
                if p >= 0.75 and rdy >= 75 and strong: go = True
                else:
                    fails[str(tgt)] = t
                    drop = True
            if go:
                api.count("op_launch")
                mv = [i for i in ids if not _longgun(api, byid[i]["type"])]
                if not mv: mv = ids
                # long guns stay in the staging province, prepared, and shell from there
                api.cmd("move %s P%d" % (_csv(mv), tgt))
                op["ph"] = "a"
                op["lt"] = t
        elif ph == "a":
            rdy = sum(byid[i]["rdy"] for i in ids) / float(len(ids))
            el = t - op.get("lt", t)
            if el > 200 or (el > 24 and rdy < 25):
                fails[str(tgt)] = t
                api.count("op_spent")
                drop = True
        if drop:
            release(ids)
            del ops[tk]

def _new_ops(api, ops, comb, byid, cnt, inop):
    provs = api.provs
    t = api.t
    rs = api.stock.get("res", 0)
    mcap = 3
    div = 90
    foe = api.mem.get("foe")
    share = 0.45 if foe else 0.35
    if foe == KIN and api.year < 1500: mcap = 6; share = 0.55
    if rs > 20000: mcap = max(mcap, 5); div = 80; share = max(share, 0.4)
    if rs > 100000: mcap = 8; div = 80; share = max(share, 0.45)
    maxops = min(mcap, len(comb) // div)
    nop = 0
    for k in ops: nop += len(ops[k]["u"])
    budget = int(len(comb) * share) - nop
    if len(ops) >= maxops or budget <= 10: return
    taken = set(int(k) for k in ops.keys())
    cands = _targets(api, list((api.border or {}).keys()), taken)
    if not cands: return
    pool = [u for u in comb if _free(api, u, inop)]
    tries = 0
    usedp = {}
    for sc, tgt in cands:
        if len(ops) >= maxops or tries >= 8 or len(pool) < 8 or budget < 10: break
        tries += 1
        sts = _stages_for(api, tgt, cnt)
        if not sts: continue
        sp = provs.get(sts[0], {})
        sx = sp.get("x", 0)
        sy = sp.get("y0", 0)
        need = _need(api, tgt)
        # an assaulting unit burns 0.5 supplies an hour: more than this empties the stage at once
        lim = min(90 * len(sts), budget)
        if need > lim * 100:
            api.count("cand_toobig")
            continue
        ds = []
        for u in pool:
            pp = provs.get(u["prov"])
            if not pp: continue
            d = (pp.get("x", 0) - sx) ** 2 + (pp.get("y0", 0) - sy) ** 2
            if d > 1600: continue
            if u["prov"] == api.capital and cnt.get(api.capital, 0) <= 8: continue
            ds.append((d, u["id"], u))
        ds.sort(key=lambda q: (q[0], q[1]))
        f = provs.get(tgt, {}).get("fort", 0) or 0
        if f >= 1:
            # a wall needs siege units: the nearest of them are chosen first, about a quarter of the force
            hwant = int(0.25 * need / 100.0) + 2
            hs = [q for q in ds if q[2]["type"] in HEAVY][:hwant]
            hset = set(q[1] for q in hs)
            ds = hs + [q for q in ds if q[1] not in hset]
        pick = []
        s = 0.0
        loc = dict(usedp)
        for d, i, u in ds:
            if (s >= need and len(pick) >= 8) or len(pick) >= lim: break
            p0 = u["prov"]
            if p0 in api.border and loc.get(p0, 0) + 1 > 0.6 * cnt.get(p0, 0): continue
            loc[p0] = loc.get(p0, 0) + 1
            pick.append(u)
            s += u["str"]
        if s < need or len(pick) < 8:
            # units a little under full strength may leave the last few percent open
            if len(pick) < 8 or s < 0.93 * need:
                api.count("cand_short")
                continue
        ids = [u["id"] for u in pick]
        hv = _heavy(byid, ids)
        if f >= 1 and hv < 0.1 and any(k in (api.can_raise or []) for k in ("art", "eng")):
            api.count("cand_nosiege")
            continue
        if f >= 3 and hv < 0.2: continue
        if len(sts) > 1 and len(pick) < 10: sts = sts[:1]
        if _pwin(api, tgt, s, 85, 45, hv, len(sts)) < (0.8 if f < 3 else 0.86):
            api.count("cand_lowp")
            continue
        groups = {}
        us = {}
        for k, i in enumerate(ids):
            st = sts[k % len(sts)]
            groups.setdefault(st, []).append(i)
            us[str(i)] = st
        ok = False
        for st in groups:
            away = [i for i in groups[st] if byid[i]["prov"] != st]
            here = [i for i in groups[st] if byid[i]["prov"] == st]
            if here and api.cmd("hold " + _csv(here)).startswith("ok"): ok = True
            if away and api.cmd("move %s P%d" % (_csv(away), st)).startswith("ok"): ok = True
        if not ok: continue
        api.count("op_start")
        usedp = loc
        ops[str(tgt)] = {"tgt": tgt, "stage": sts[0], "u": ids, "ph": "g", "t0": t, "s0": s, "us": us}
        pset = set(ids)
        for i in ids: inop.add(i)
        budget -= len(ids)
        pool = [u for u in pool if u["id"] not in pset]

def _frontmax(api, ncomb):
    # never pack more units into a border province than its supply feeds; the rest is the reserve
    if ncomb < 400: return ""
    upp, hl = _frontinfo(api)
    if hl <= 0: return ""
    return " max%d" % max(30, int(0.6 * hl))

def _feeds(p):
    # idle units a province of the interior keeps fed, with a margin
    h = _num(p.get("holds"), 100.0)
    if _num(p.get("stock"), 300.0) < 100: h *= 0.5
    return max(10.0, 1.0 * h)

def _camps(api, comb, byid, cnt, inop):
    # the reserve heaps up behind the line and starves there: spread its tired part over the interior
    mem = api.mem
    camp = mem.setdefault("camp", {})
    provs = api.provs
    inc = {}
    for k in list(camp.keys()):
        u = byid.get(int(k))
        dest = camp[k]
        if (not u or u["id"] in inop or u.get("front") or u.get("expand") or u.get("garrison")
                or u.get("explore") or (provs.get(dest) or {}).get("owner") != "me"):
            del camp[k]
            continue
        if u["prov"] != dest: inc[dest] = inc.get(dest, 0) + 1
    if api.t % 24 >= 6 or len(comb) < 300: return
    bord = api.border or {}
    over = []
    for pid, n in cnt.items():
        p = provs.get(pid)
        if not p or p.get("owner") != "me" or pid in bord: continue
        lim = _feeds(p)
        if n > lim + 5: over.append((n - lim, pid))
    if not over: return
    over.sort(reverse=True)
    src = {}
    for e, pid in over[:12]: src[pid] = []
    for u in comb:
        lst = src.get(u["prov"])
        if lst is None or u["id"] in inop or u["path"] or u.get("fighting") or u.get("at_sea"): continue
        if u.get("garrison") or u.get("expand") or u.get("explore"): continue
        if u["state"] in ("routing", "assault", "preparing", "refitting"): continue
        lst.append((u["rdy"], u["id"]))
    left = 600
    for e, pid in over[:12]:
        lst = src[pid]
        lst.sort()
        todo = [i for r, i in lst[:int(min(e, left))]]
        if not todo: continue
        seen = set([pid])
        queue = [pid]
        qi = 0
        while qi < len(queue) and qi < 250 and todo:
            a = queue[qi]
            qi += 1
            for n in (provs.get(a) or {}).get("nbrs", []):
                if n in seen: continue
                seen.add(n)
                q = provs.get(n)
                if not q or q.get("owner") != "me": continue
                queue.append(n)
                if n in bord or q.get("harsh") or not q.get("supplied") or n in src: continue
                if _num(q.get("stock"), 0.0) < 200: continue
                room = int(0.6 * _feeds(q)) - cnt.get(n, 0) - inc.get(n, 0)
                if room < 5: continue
                part = todo[:room]
                if api.cmd("move %s P%d" % (_csv(part), n)).startswith("ok"):
                    todo = todo[room:]
                    inc[n] = inc.get(n, 0) + len(part)
                    left -= len(part)
                    for i in part:
                        camp[str(i)] = n
                        byid[i]["front"] = False
                    api.count("camped", len(part))
                if not todo: break
        if left <= 0: break

def tick(api):
    mem = api.mem
    ops = mem.setdefault("ops", {})
    provs = api.provs
    units = [u for u in api.units if u.get("dom", 0) == 0]
    t = api.t
    if t - mem.get("fw_t", -9999) >= 480:
        mem["fw_t"] = t
        api.cmd("frontweights 4 0.8")
    try: _models(api)
    except Exception: api.count("model_err")
    byid = {}
    counts = {}
    cnt = {}
    rsum = 0.0
    ngar = 0
    for u in units:
        byid[u["id"]] = u
        counts[u["type"]] = counts.get(u["type"], 0) + 1
        rsum += u["rdy"]
        if u.get("garrison"): ngar += 1
        if u["type"] != "rec": cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    rdy = rsum / max(1, len(units))
    if not mem.get("armor"):
        for e in api.enemy.values():
            ty = e.get("types") or {}
            try:
                if ty.get("arm") or ty.get("hvt") or ty.get("mec"):
                    mem["armor"] = True
                    break
            except Exception:
                pass
    nown = 0
    for p in provs.values():
        if p.get("owner") == "me": nown += 1
    contact = bool(api.enemy) or bool(api.enemy_capitals)
    try: gneed = _gneed(api, cnt)
    except Exception: gneed = 0

    try: _answers(api)
    except Exception: api.count("ans_err")
    try: _market(api)
    except Exception: api.count("market_err")
    try: _research(api)
    except Exception: api.count("res_err")
    try: _policy(api)
    except Exception: api.count("pol_err")
    try: _depots(api, nown)
    except Exception: api.count("depot_err")
    try: _ships(api)
    except Exception: api.count("ship_err")
    if t % 12 < 6:
        # before the works and the recruits: the men we have get the new arms
        busy0 = set()
        for tk in ops:
            for i in ops[tk]["u"]: busy0.add(i)
        for grp in ("cols", "lands"):
            for C in (mem.get(grp) or {}).values():
                for i in C["u"]: busy0.add(i)
        try: _refit(api, busy0)
        except Exception: api.count("refit_err")
    try: _economy(api)
    except Exception: api.count("eco_err")
    try: _rails(api)
    except Exception: api.count("rail_err")
    try: _recruit(api, counts, mem.get("armor", False), nown, max(0, min(gneed, 60) - ngar))
    except Exception: api.count("rec_err")
    if t % 24 < 6 or t == 6200 or not mem.get("kin3"):
        try: _diplo(api, nown, rdy)
        except Exception: api.count("dip_err")
    if t % 24 < 6:
        try: _trade(api)
        except Exception: api.count("trade_err")

    pe = api.people or {}
    can_expand = _num(pe.get("over")) <= 0.02 and nown < _num(pe.get("admin"), 999.0) - 3
    if not can_expand: api.count("exp_blocked")

    inop = set()
    for tk in ops:
        for i in ops[tk]["u"]:
            if i in byid: inop.add(i)
    for L in (mem.get("lands") or {}).values():
        for i in L["u"]:
            if i in byid: inop.add(i)
    try: _run_ops(api, ops, byid, inop)
    except Exception: api.count("ops_err")
    comb = [u for u in units if u["type"] != "rec"]
    if contact and t % 12 < 6 and (mem.get("foe") or api.wars) and _num(pe.get("over")) <= 0.6:
        # units already in a colonising party are not to be called away
        for C in (mem.get("cols") or {}).values():
            for i in C["u"]: inop.add(i)
        try: _new_ops(api, ops, comb, byid, cnt, inop)
        except Exception: api.count("newop_err")
    try: _colonise(api, comb, byid, cnt, inop, can_expand)
    except Exception: api.count("col_err")
    try: _landings(api, comb, byid, cnt, inop, can_expand and not api.wars)
    except Exception: api.count("land_err")

    # provinces without a watch are the ones that rise: the ceiling must not bind in a large realm
    gwant = min(gneed + ngar, max(5, int(len(comb) * 0.33)), 500)
    if ngar < gwant and t % 12 < 6:
        cand = []
        for u in comb:
            if u["id"] in inop or u.get("garrison") or u.get("explore") or u.get("fighting"): continue
            if u["state"] in ("routing", "assault", "preparing", "refitting", "shaken"): continue
            pri = 0 if u["type"] == "mil" else (1 if u.get("expand") else 2)
            if u["prov"] in api.border and u["type"] != "mil": pri += 3
            # siege units are few and wanted at the walls
            if u["type"] in HEAVY: pri += 6
            cand.append((pri, u["id"]))
        cand.sort()
        sel = [i for p, i in cand[:gwant - ngar]]
        if sel and api.cmd("garrison " + _csv(sel)).startswith("ok"):
            api.count("garrison", len(sel))
            for i in sel: byid[i]["garrison"] = True

    try: _camps(api, comb, byid, cnt, inop)
    except Exception: api.count("camp_err")
    camp = mem.setdefault("camp", {})
    # in war the rested part of the camps goes back to the line, as far as the line can feed it
    recall = 0
    if camp and api.wars:
        nfront = sum(1 for u in comb if u.get("front") and not u.get("expand"))
        recall = max(0, int(0.6 * _frontinfo(api)[1] * len(api.border or {})) - nfront)

    recpost = mem.setdefault("recpost", {})
    for k in list(recpost.keys()):
        if int(k) not in byid or str(recpost[k]) not in ops: del recpost[k]
    covered = set(recpost.values())
    needs = [ops[k]["tgt"] for k in ops if ops[k]["tgt"] not in covered]
    nexp = sum(1 for u in comb if u.get("expand"))
    cap_exp = int(len(comb) * 0.25)
    if api.wars and t > 3000: cap_exp = int(len(comb) * 0.1)
    nexplore = sum(1 for u in units if u["type"] == "rec" and u.get("explore"))
    rn = []
    if can_expand and api.neutral_border:
        try: rn = _rich_neutral(api)
        except Exception: rn = []
    ri = mem.get("ri", 0)
    xt = mem.setdefault("xt", {})
    fr = []
    for u in units:
        if u.get("at_sea"): continue
        if u["type"] == "rec":
            key = str(u["id"])
            if key in recpost or u["state"] == "routing": continue
            if needs and not (u.get("explore") and nexplore <= 2 and api.unexplored):
                tgt = needs.pop(0)
                if u.get("explore"): nexplore -= 1
                api.cmd("move %d P%d" % (u["id"], ops[str(tgt)]["stage"]))
                recpost[key] = tgt
                continue
            if u["path"] or u.get("explore") or u.get("front"): continue
            if api.unexplored and t - xt.get(key, -999) >= 48:
                xt[key] = t
                api.cmd("explore %d" % u["id"])
                nexplore += 1
            continue
        if u["id"] in inop or u.get("garrison"): continue
        if u["path"] or u.get("plan", -1) != -1: continue
        if u.get("front") or u.get("expand") or u.get("explore"): continue
        if u["state"] in ("routing", "assault", "preparing", "refitting"): continue
        ck = str(u["id"])
        if ck in camp:
            if recall > 0 and u["rdy"] >= 80 and u["str"] >= 80:
                recall -= 1
                del camp[ck]
                api.count("recalled")
                fr.append(u["id"])
            continue
        if can_expand and api.neutral_border and nexp < cap_exp:
            r = "x"
            if rn and ri % 3 == 0:
                r = api.cmd("expand %d P%d" % (u["id"], rn[(ri // 3) % len(rn)]))
            ri += 1
            if not r.startswith("ok"): r = api.cmd("expand %d" % u["id"])
            if r.startswith("ok"):
                nexp += 1
                continue
        fr.append(u["id"])
    if fr:
        sfx = _frontmax(api, len(comb))
        r = api.cmd("front " + _csv(fr) + sfx)
        if sfx and not r.startswith("ok"):
            api.count("frontmax_fail")
            api.cmd("front " + _csv(fr))
    mem["ri"] = ri
    try: _shed(api, nown, inop)
    except Exception: api.count("shed_err")
    if len(xt) > 200:
        for k in list(xt.keys()):
            if int(k) not in byid: del xt[k]
```
