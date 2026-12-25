Research stalled because wartime recruiting reserved only 40% of the next discovery's price and probably kept the purse just below it. Recruiting now respects the full price and pauses while many units are outdated. Idle rare, coal and rubber are sold even at the floor price, paying for discoveries and faster refits. Trebuchet, sailing, gunpowder and banking come first. Idle manpower lets service go to light until 1700.

The assault estimate counted neighbouring garrisons too heavily (2283 targets "too big"), so I lowered it to about what past successes needed. Stages must have stores, stalled assaults are pushed on, and stray preparations are cleared. Dry border provinces send surplus units inland, and forward depots open behind them. Pacts and the P18 guard stay.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

TDF = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}
HEAVY = ("art", "eng", "arm", "hvt", "rkt")
BADST = ("routing", "assault", "preparing", "refitting", "shaken")
AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
ORDER = ["iron_working", "roads", "irrigation", "galleys", "siege_engines",
         "crop_rotation", "pikes_crossbows", "trebuchet", "sailing", "masonry",
         "horse_riding", "gunpowder", "banking", "matchlock", "navigation", "castles", "hillmen",
         "grenadiers", "stirrup", "dragoons",
         "steam_power", "rifling", "steel_guns", "railways", "sanitation", "vaccination",
         "public_schooling", "field_engineering",
         "machine_guns", "heavy_artillery", "combustion", "fertiliser", "tanks", "anti_tank_guns",
         "assault_rifles", "rocket_artillery", "mechanisation", "green_revolution", "heavy_armour",
         "antibiotics", "flight", "composite_armour", "jet_engines", "bombers", "rocketry",
         "guided_weapons", "satellites"]
RANK = {}
for _i in range(len(ORDER)):
    RANK[ORDER[_i]] = _i
UPG = ["farming", "refining", "industry", "inf.weapons", "inf.protection", "conscription", "medicine",
       "art.weapons", "logistics", "discipline", "fieldworks", "mining", "drilling",
       "art.protection", "drill", "staffwork", "arm.weapons", "rkt.weapons", "art.mobility",
       "mil.protection", "inf.mobility", "mec.protection", "arm.protection", "hvt.weapons",
       "hvt.protection", "grn.weapons", "grn.protection", "mec.weapons", "rkt.protection",
       "cav.weapons", "cav.protection", "mtn.weapons", "mtn.protection", "eng.protection"]

def _num(v, d=0.0):
    try: return float(v)
    except Exception: return d

def _csv(ids):
    return ",".join(str(i) for i in ids)

def _agei(api):
    return AGES.index(api.age) if api.age in AGES else 0

def _tofront(api, ids, sfx=""):
    # with an enemy chosen, seven in ten line units stand on his border, the rest guard the others
    ids = list(ids)
    if not ids: return
    foe = api.mem.get("foe")
    if foe and foe in (api.fronts or {}):
        a = [i for i in ids if i % 10 < 7]
        b = [i for i in ids if i % 10 >= 7]
        if a:
            r = api.cmd("front %s vs %s" % (_csv(a), foe))
            if not r.startswith("ok"):
                api.count("frontvs_fail")
                b = ids
    else:
        b = ids
    if b:
        r = api.cmd("front " + _csv(b) + sfx)
        if sfx and not r.startswith("ok"):
            api.count("frontmax_fail")
            api.cmd("front " + _csv(b))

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
            if d in busy or tr.get("status") != "open" or _num(tr.get("gate")) > 0: continue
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
            if res < pick[1] + 30 and pick[1] - res > 15 * max(1.0, _num(api.income)):
                for o in opens:
                    if res >= o[1] + 30:
                        pick = o
                        break
            if res >= pick[1] + 30:
                r = api.cmd("research " + pick[2])
                if r.startswith("ok"):
                    busy.add(pick[2])
                    res -= pick[1]
                    api.count("disc")
                else:
                    api.count("disc_refused")
            else:
                mem["save"] = pick[1]
                api.count("disc_wait")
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
            elif k == "steel": v = v + (10 if rich else 60)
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
    if "equality" in fam and pol.get("family") != "equality":
        if api.cmd("policy family equality").startswith("ok"): api.count("pol_eq")
    elif "natalist" in fam and pol.get("family") == "custom":
        if api.cmd("policy family natalist").startswith("ok"): api.count("pol_natal")
    if "rural" in (cc.get("settle") or []) and pol.get("settle") == "mixed" and _agei(api) < 3:
        if api.cmd("policy settle rural").startswith("ok"): api.count("pol_rural")
    if "open" in (cc.get("borders") or []) and pol.get("borders") == "closed":
        if api.cmd("policy borders open").startswith("ok"): api.count("pol_open")
    # idle manpower is worth less than the income and births the levy costs
    sv = cc.get("service") or []
    cur = pol.get("service")
    want = None
    if _agei(api) < 3 and api.year < 1700:
        if api.mp > 8000: want = "light"
        elif api.t > 120 and api.mp < 1000: want = "mass"
    else:
        share = _num((pe.get("levy") or {}).get("share"))
        if share > 1: share = share / 100.0
        if api.year < 1800 or share > 0.015 or api.mp < 1000: want = "mass"
    if want and cur != want and cur != "total" and want in sv:
        if api.cmd("policy service " + want).startswith("ok"): api.count("pol_" + want)
    if "public" in (cc.get("health") or []) and pol.get("health") != "public" and api.income > 80:
        if api.cmd("policy health public").startswith("ok"): api.count("pol_health")

def _market(api):
    # idle goods become money, idle money becomes the goods the army and the scholars lack
    if api.t % 24 >= 6 or not api.met: return
    mk = api.market or {}
    st = api.stock
    res = st.get("res", 0)
    floor = 4000 + api.mem.get("save", 0)
    ai = _agei(api)
    if res < 12000:
        early = ai < 2
        keep = {"coal": 700 if early else 1200, "rare": 300 if ai < 4 else 900,
                "rubber": 300 if ai < 4 else 900, "oil": 800 if ai < 3 else 2500}
        for k in ("rare", "coal", "rubber", "oil"):
            spare = st.get(k, 0) - keep[k]
            if spare < 20: continue
            # these hoards earn nothing in the store: the floor price is enough for a poor purse
            if _num((mk.get(k) or {}).get("sell_price")) < (1.2 if res < 6000 else 2.0): continue
            n = int(spare if spare < 100 else spare * 0.5)
            if api.cmd("sell %s %d" % (k, n)).startswith("ok"): api.count("mk_sell_" + k)
    if res <= floor: return
    big = 1 if res < 50000 else (4 if res < 200000 else 12)
    wants = [("steel", (1500 if ai >= 1 else 500) * big, 0), ("coal", 200 * big, 0), ("oil", 500 * big, 4),
             ("rare", 150 * big, 4), ("rubber", 100 * big, 3)]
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
    maxw = 8
    lim = 2
    if res > 1500: lim = 4
    if res > 3000: maxw = 16
    if res > 4500: lim = 8
    if res > 10000: maxw = 30; lim = 14
    if res > 25000: maxw = 50; lim = 20
    if res > 60000: maxw = 80; lim = 40
    if res > 200000: maxw = 150; lim = 60
    if len(works) >= maxw: return
    reserve = 500.0 + api.mem.get("save", 0)
    if api.income < 0: reserve += 1500.0
    bord = api.border or {}
    if res > 60000 or not api.fronts: bord = {}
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
        dh = (api.provs.get(pid) or {}).get("dev_hands")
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
    ai = _agei(api)
    wm = max(1.0, _num((api.people or {}).get("world_mean"), 60.0))
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or pid in seen or pid in busy or not p.get("supplied"): continue
        # a crowded province without a town deserves its first level
        if _num(p.get("dev_hands")) >= 0.6 and pid not in bord and skip.get("d%d" % pid, -1) <= api.t:
            cands.append((((p.get("y", 0) or 0) * 0.3 + 0.6) / 74.0, "develop", pid, 50, 8, 0))
        elif (res > 15000 or (ai >= 3 and res > 5000)) and skip.get("b%d" % pid, -1) <= api.t:
            # bare land: with infrastructure the works of the land reach its people
            cands.append((0.0001 * (1 + _num(p.get("people")) / wm), "build", pid, 30, 0, 6))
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
    step = 24 if api.stock.get("res", 0) > 6000 else 96
    if api.t % step >= 6 or api.t < 2000: return
    known = api.known or []
    kind = "rail" if "railways" in known else ("road" if "roads" in known else None)
    if kind == "rail" and api.stock.get("steel", 0) < 300: kind = "road" if "roads" in known else None
    if not kind: return
    if api.stock.get("res", 0) < (12000 if kind == "rail" else 2000) + api.mem.get("save", 0): return
    deps = [p for p, d in (api.depots or {}).items() if (d.get("opens_in") or 0) <= 0]
    bord = list((api.border or {}).keys()) or list(api.neutral_border or [])
    if not deps or not bord: return
    # hungry border provinces first
    dry = [b for b in bord if _num((api.provs.get(b) or {}).get("stock"), 300.0) < 200]
    i = api.mem.get("rl_i", 0)
    api.mem["rl_i"] = i + 1
    if dry and i % 2 == 0: b = dry[(i // 2) % len(dry)]
    else: b = bord[i % len(bord)]
    bp = api.provs.get(b) or {}
    best = None
    bd = 1e18
    for d in deps:
        dp = api.provs.get(d) or {}
        q = (dp.get("x", 0) - bp.get("x", 0)) ** 2 + (dp.get("y0", 0) - bp.get("y0", 0)) ** 2
        if q < bd and d != b:
            bd = q
            best = d
    if best is None: return
    r = api.cmd("%s P%d P%d" % (kind, best, b))
    if r.startswith("ok"): api.count("rail_" + kind)

def _ships(api):
    # a small fleet at home: every warship keeps pirates off two harbours
    if api.t % 24 >= 6 or "shp" not in (api.can_raise or []): return
    mem = api.mem
    if api.t < mem.get("shp_t", -1) or api.income < 12: return
    if not _afford(api, "shp", 1, 300 + mem.get("save", 0)): return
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
    bord = (api.border or {}) if api.fronts else {}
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
    cap = 0.35 * hl * max(1, len(api.border or {})) + 30 * nown + 300
    if api.wars or api.mem.get("foe"): cap *= 1.3
    return int(cap)

def _shed(api, nown, inop):
    # an army far beyond what the land feeds starves as a whole: send its spent part home
    if api.t % 48 >= 6 or api.t < 3000: return
    n = len(api.units)
    cap = _armycap(api, nown)
    if n < 1.5 * cap or n < 1500: return
    c = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["id"] in inop or u.get("fighting") or u.get("at_sea"): continue
        if u.get("garrison") or u["rdy"] > 30: continue
        c.append((0 if u.get("old") else 1, u["str"], u["id"]))
    c.sort()
    ids = [i for a, b, i in c[:max(10, int(0.02 * n))]]
    if ids and api.cmd("disband " + _csv(ids)).startswith("ok"): api.count("shed", len(ids))

def _oldcount(api):
    norf = api.mem.get("norf", {})
    marks = api.marks or {}
    return sum(1 for u in api.units if u.get("old") and norf.get(u["type"]) != marks.get(u["type"]))

def _recruit(api, counts, armor_seen, nown, gneed):
    mem = api.mem
    res = api.stock.get("res", 0)
    if api.income < 2 and res < 1000: return
    if len(api.units) > _armycap(api, nown):
        api.count("rec_size_cap")
        return
    if mem.get("rec_blk", -1) > api.t: return
    atwar = bool(api.wars)
    b = api.budget or {}
    us = _num(b.get("upkeep_share"))
    nat = b.get("net_after_training")
    nat = _num(nat if nat is not None else api.income)
    basic = False   # over the upkeep limit only scouts and garrison militia are raised
    ucap = 0.65 if atwar else (0.35 if api.year < 1000 else 0.4)
    if res < 3000: ucap -= 0.05
    elif res > 6000:
        # a full purse beside idle manpower is a waste
        ucap = max(ucap, 0.6 if mem.get("foe") else 0.52)
    if us > ucap and res < 20000:
        api.count("rec_upkeep_cap")
        basic = True
    # a large army with old arms is re-equipped before it grows
    if len(api.units) > 1000 and res < 20000 and _oldcount(api) > 0.12 * len(api.units):
        api.count("rec_refit_first")
        basic = True
    # a purse may be drawn down, but it must last 300 days, or to the end of the war
    left = min(300.0, (57600 - api.t) / 24.0 + 5)
    if nat < 0 and res < -nat * left:
        api.count("rec_bank_cap")
        return
    pend = mem.get("rq", 0)
    # the price of the next discovery is never spent on recruits, in war or peace
    extra = 200 + mem.get("save", 0)
    n = 3
    if res > 800: n = 5
    if res > 2500: n = 8
    if res > 6000: n = 14
    if res > 15000: n = 24
    if res > 40000: n = 40
    if res > 80000: n = 60
    cities = _rcities(api)
    ci = mem.get("ci", 0)
    fails = 0
    ntot = len(api.units)
    training = _num(b.get("in_training"))
    for _ in range(n):
        nrec = counts.get("rec", 0)
        ncomb = ntot - nrec
        if nrec < 3 and training < 10:
            typ = "rec"
        elif gneed > 0 and counts.get("mil", 0) < gneed + 20 and training < 40:
            typ = "mil"
        elif basic:
            break
        elif nrec < 10 and ncomb > 20 and nrec * 40 < ncomb:
            typ = "rec"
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
        training += 1
        if typ == "mil": gneed -= 1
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
    keep = 400 + api.mem.get("save", 0)
    if res < keep + 100: return
    lim = 20
    if res > 1500: lim = 50
    if res > 3000: lim = 100
    if res > 20000: lim = 160
    done = 0
    skip = set()
    # the line infantry first, then the rest
    olds = [u for u in api.units if u.get("old") and u.get("can_refit")]
    olds.sort(key=lambda u: (0 if u["type"] == "inf" else 1, -u["rdy"], u["id"]))
    for u in olds:
        if done >= lim: break
        if u["id"] in inop or u.get("dom", 0) != 0: continue
        if u.get("path") or u["type"] in skip: continue
        if u.get("state") in ("moving", "assault", "defending", "routing"): continue
        if _norefit(api, u["type"]): continue
        c = api.refit_cost.get(u["type"]) or {}
        res -= _num(c.get("res", 0))
        if res < keep: break
        if any(c.get(k, 0) and api.stock.get(k, 0) < c.get(k, 0) * (done + 1) + 30 for k in ("steel", "oil", "rare")):
            skip.add(u["type"])
            continue
        r = api.cmd("refit %d" % u["id"])
        if r.startswith("ok"): done += 1
        elif "need" in r:
            api.mem["rf_blk"] = api.t + 36
            api.count("refit_block")
            break
    if done: api.count("refitted", done)

def _fdepot(api):
    # border provinces with empty stores get a depot one step behind them
    mem = api.mem
    t = api.t
    if t % 24 >= 6 or t - mem.get("fd_t", -9999) < 192: return
    deps = api.depots or {}
    if len(deps) >= 18 or api.stock.get("res", 0) < 400 + mem.get("save", 0): return
    for d in deps.values():
        if (d.get("opens_in") or 0) > 0: return
    provs = api.provs
    front = set()
    for d in (api.fronts or {}).values():
        for b in (d.get("provs") or []): front.add(b)
    score = {}
    for b in front:
        p = provs.get(b) or {}
        if p.get("owner") != "me" or _num(p.get("stock"), 300.0) >= 120: continue
        for n in p.get("nbrs", []):
            q = provs.get(n) or {}
            if q.get("owner") != "me" or n in front or n in deps or not q.get("supplied"): continue
            if q.get("harsh") or _num(q.get("unrest")) > 0.4: continue
            score[n] = score.get(n, 0) + 1
    best = None
    bs = 0.0
    for n in score:
        q = provs[n]
        dmin = 1e9
        for p in deps:
            pp = provs.get(p)
            if pp:
                d = math.sqrt((pp.get("x", 0) - q.get("x", 0)) ** 2 + (pp.get("y0", 0) - q.get("y0", 0)) ** 2)
                if d < dmin: dmin = d
        if dmin < 9: continue
        sc = score[n] + (1.5 if q.get("city") else 0) + 0.02 * min(dmin, 50)
        if sc > bs:
            bs = sc
            best = n
    if best is not None:
        mem["fd_t"] = t
        r = api.cmd("depot P%d 0.3" % best)
        api.count("fdepot_open" if r.startswith("ok") else "fdepot_fail")

def _depots(api):
    t = api.t
    if t < 72 or t % 24 >= 6: return
    deps = api.depots or {}
    cap = api.capital
    mem = api.mem
    nd = len(deps)
    safe = [p for p, d in deps.items() if (d.get("opens_in") or 0) <= 0 and d.get("foreign_dist") not in (1, 2)]
    for p, d in list(deps.items()):
        if (d.get("opens_in") or 0) > 0: continue
        fd = d.get("foreign_dist")
        if fd == 1: w = 0.05
        elif fd == 2: w = 0.3
        else: w = 2.0
        if p == cap: w = 8.0 if fd != 1 else 1.0
        if fd == 1 and p != cap and safe and nd > 2 and (d.get("load") or 0) < 4:
            api.cmd("depot P%d 0" % p)
            api.count("depot_close")
            nd -= 1
            continue
        if abs((d.get("weight") or 0) - w) > 0.04:
            api.cmd("depot P%d %s" % (p, w))
    over = False
    for d in deps.values():
        if (d.get("opens_in") or 0) > 0: return
        if (d.get("load") or 0) > (d.get("capacity") or 30) * 0.9: over = True
    res = api.stock.get("res", 0)
    if res > 1000 and len(deps) < 2: over = True
    if res > 2500 and len(deps) < 4: over = True
    if res > 5000 and len(deps) < 6: over = True
    if res > 40000 and len(deps) < 10: over = True
    pe = api.people or {}
    if res > 1200 and _num(pe.get("load"), _num(pe.get("provinces"))) >= _num(pe.get("admin"), 999.0) - 10:
        over = True
        api.count("depot_admin")
    # working depots add ten provinces each, at most the age's own number
    most = (14, 14, 17, 21, 24, 24, 24)[_agei(api)]
    if not over or len(deps) >= most or res < 500 + mem.get("save", 0): return
    provs = api.provs
    # only a border with another realm is dangerous, free land is not
    near = set()
    for d in (api.fronts or {}).values():
        for b in (d.get("provs") or []): near.add(b)
    for b in list(near):
        for n in provs.get(b, {}).get("nbrs", []): near.add(n)
    dxy = []
    for p in deps:
        pp = provs.get(p)
        if pp: dxy.append((pp.get("x", 0), pp.get("y0", 0)))
    best = None
    bs = -1e9
    mind = 20 if len(deps) < 6 else 14
    for pid, p in provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or pid in deps or pid in near: continue
        if _num(p.get("unrest")) > 0.4: continue
        x = p.get("x", 0)
        y = p.get("y0", 0)
        dmin = 1e9
        for (a, b) in dxy:
            d = math.sqrt((x - a) ** 2 + (y - b) ** 2)
            if d < dmin: dmin = d
        if dmin < mind: continue
        sc = min(dmin, 80) + (40 if p.get("city") else 0) - (40 if p.get("harsh") else 0)
        if sc > bs:
            bs = sc
            best = pid
    if best is not None:
        r = api.cmd("depot P%d 1" % best)
        api.count("depot_open" if r.startswith("ok") else "depot_fail")

def _val(api, k):
    if k == "res": return 1.0
    if k == "mp": return 2.0
    have = api.stock.get(k, 0)
    if k == "steel":
        if have < 500: return 8.0
        if have < 2000: return 4.0
        return 1.0
    if have < 150: return 4.0
    # never below what the open market pays
    return max(0.3, _num(((api.market or {}).get(k) or {}).get("sell_price"), 1.5))

def _foe(api, nown, rdy):
    # a war of choice: strength enough to mass on one border, a rested army, dropped as soon as it goes wrong
    mem = api.mem
    t = api.t
    foe = mem.get("foe")
    fr = api.fronts or {}
    pacts = api.pacts or {}
    pe = api.people or {}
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
        full = _num(pe.get("over")) > 0.35
        if foe not in fr or bad or stale or full or el > 7200:
            api.count("foe_bad" if bad else ("foe_full" if full else "foe_end"))
            mem["foe"] = None
            mem["foe_cd"] = t + (5000 if bad else 1000)
            return None
        return foe
    if api.year < 450 or t < mem.get("foe_cd", -1) or t > 55500: return None
    ai = _agei(api)
    purse = (1500, 2500, 8000, 20000, 30000, 30000, 30000)[ai]
    if api.wars or api.stock.get("res", 0) < purse or api.income < (20 if ai < 2 else 60) or rdy < 58: return None
    if _oldcount(api) > 0.25 * len(api.units): return None
    if _num(pe.get("over")) > 0.15: return None
    seen = {}
    for pid, e in api.enemy.items():
        f = api.owner_name.get(pid)
        if f: seen[f] = seen.get(f, 0.0) + _num(e.get("str")) * (1.0 if e.get("exact") else 1.3)
    # all that can march, not only what happens to stand on the border today
    mine = 0.0
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] in ("rec", "mil") or u.get("garrison"): continue
        mine += u["str"]
    best = None
    bs = 1.15
    for f, d in fr.items():
        p = pacts.get(f)
        if p and (p.get("ends") is None or p.get("ends") - t > 1500): continue
        ts = max(_num(d.get("seen_str")), seen.get(f, 0.0))
        land = _num(((api.powers or {}).get(f) or {}).get("land"))
        if land > 1.3 * nown: continue
        ms = 0.7 * mine
        if ms < 12000: continue
        r = ms / (ts + 1000.0)
        if r > bs:
            best = f
            bs = r
    if best:
        mem["foe"] = best
        mem["foe_p"] = t
        mem["foe_t"] = t
        mem["foe_g"] = t
        mem["foe_n"] = nown
        mem["foe_hi"] = nown
        api.count("foe_pick")
    else:
        api.count("foe_none")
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
        if sent >= 12: break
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
    if api.t % 24 >= 6 or api.t < 100: return
    met = set(api.met or [])
    fs = sorted(f for f in (api.pacts or {}) if f in met)
    if not fs: return
    out = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
    st = api.stock
    res = st.get("res", 0)
    ai = _agei(api)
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
        elif res > 3000 + api.mem.get("save", 0) and st.get("steel", 0) < swant and (ai >= 1 or (res > 6000 and st.get("steel", 0) < 500)):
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
    # the garrison itself, and a small part of what stands next door
    e = api.enemy.get(tgt)
    d = 0.0
    if e: d = e["str"] * (1.0 if e.get("exact") else 1.4)
    pacts = api.pacts or {}
    side = 0.0
    for n in api.provs.get(tgt, {}).get("nbrs", []):
        e2 = api.enemy.get(n)
        if e2 and api.provs.get(n, {}).get("owner") == "enemy" and api.owner_name.get(n) not in pacts:
            side += 0.1 * e2["str"]
    return d + min(side, 0.5 * d + 300.0)

def _need(api, tgt):
    pr = api.provs.get(tgt, {})
    f = pr.get("fort", 0) or 0
    td = TDF.get(pr.get("terrain"), 1.0)
    return _dstr(api, tgt) * 2.3 * (0.4 + 0.6 * td) * (1 + 0.15 * f) * (1.1 if pr.get("city") else 1.0) + 700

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
    seat = None
    for c in caps:
        if foe and api.owner_name.get(c) == foe: seat = provs.get(c)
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
            if fails.get(str(n), -9999) > api.t - 500: continue
            if (pr.get("fort", 0) or 0) >= 2 and not hvok: continue
            sc = _need(api, n) - (pr.get("y", 0) or 0) * 8
            sc -= (pr.get("steel", 0) or 0) * 60 + (pr.get("oil", 0) or 0) * 30
            if pr.get("city"): sc -= 60
            if pr.get("harsh"): sc += 200
            if n in caps: sc -= 3000
            if n in (api.enemy_depots or {}): sc -= 2000
            if foe and on == foe:
                sc -= 300
                if seat:
                    # the road to his capital comes first
                    sc += 60 * math.sqrt((pr.get("x", 0) - seat.get("x", 0)) ** 2 + (pr.get("y0", 0) - seat.get("y0", 0)) ** 2)
            out.append((sc, n))
    out.sort()
    return out

def _stages_for(api, tgt, cnt):
    c = []
    for n in api.provs.get(tgt, {}).get("nbrs", []):
        pr = api.provs.get(n, {})
        if pr.get("owner") != "me": continue
        # a stage without stores cannot feed an assault
        if _num(pr.get("stock"), 300.0) < 200 or pr.get("supplied") is False: continue
        s = min(cnt.get(n, 0), 80) * 10 - (50 if pr.get("harsh") else 0) + 0.5 * _num(pr.get("stock"), 300.0)
        if tgt in (pr.get("sea") or []): s -= 400
        if tgt in (pr.get("river") or []): s -= 200
        c.append((s, n))
    c.sort(reverse=True)
    return [n for s, n in c[:3]]

def _free(api, u, inop):
    if u["id"] in inop or u["type"] in ("rec", "mil") or u.get("dom", 0) != 0: return False
    if u.get("explore") or u.get("garrison"): return False
    # old arms are changed first where that can be done now; otherwise the unit fights as it is
    if u.get("old") and u.get("can_refit") and not _norefit(api, u["type"]):
        if api.stock.get("res", 0) > 1000 + api.mem.get("save", 0): return False
    if u["str"] < 85 or u["mor"] < 60 or u["rdy"] < 70: return False
    return u["state"] not in BADST

def _heavy(byid, ids):
    if not ids: return 0.0
    return sum(1 for i in ids if byid[i]["type"] in HEAVY) / float(len(ids))

def _worth(api, p):
    # land is worth its yield times what its people make of it, and its deposits
    wm = max(1.0, _num((api.people or {}).get("world_mean"), 60.0))
    pp = p.get("people")
    f = 0.4 if pp is None else max(0.1, min(2.5, math.sqrt(max(0.0, _num(pp)) / wm)))
    v = ((p.get("y", 0) or 0) + 0.3 * (p.get("mp", 0) or 0)) * f
    v += 3 * ((p.get("steel", 0) or 0) + (p.get("coal", 0) or 0) + (p.get("rare", 0) or 0))
    v += 1.5 * ((p.get("oil", 0) or 0) + (p.get("rubber", 0) or 0))
    return v + (4 if p.get("city") else 0)

def _colonise(api, comb, byid, cnt, inop, can_expand, room):
    # parties under direct orders take the best free land next to ours
    mem = api.mem
    t = api.t
    provs = api.provs
    col = mem.setdefault("col", {})
    cf = mem.setdefault("colf", {})
    for k in list(col.keys()):
        L = col[k]
        tgt = int(k)
        ids = [i for i in L["u"] if i in byid and byid[i]["str"] >= 40 and byid[i]["state"] not in ("routing", "shaken")]
        L["u"] = ids
        ow = (provs.get(tgt) or {}).get("owner")
        if ow == "me":
            api.count("col_taken")
            here = [i for i in ids if byid[i]["prov"] == tgt]
            if here and api.cmd("garrison %d" % here[0]).startswith("ok"): byid[here[0]]["garrison"] = True
            del col[k]
            continue
        tot = sum(byid[i]["str"] for i in ids)
        if not ids or ow == "enemy" or t - L["t"] > 300 or tot < 0.55 * L["s0"]:
            api.count("col_failed")
            cf[k] = t
            _tofront(api, ids)
            for i in ids: byid[i]["front"] = True
            del col[k]
            continue
        for i in ids: inop.add(i)
        idle = [i for i in ids if not byid[i]["path"] and byid[i]["prov"] != tgt]
        if idle and t - L.get("mv", -99) >= 18:
            L["mv"] = t
            api.cmd("move %s P%d" % (_csv(idle), tgt))
    if t % 12 >= 6 or not can_expand: return
    room = int(room) - len(col)
    maxc = 8 if len(comb) < 600 else 14
    if mem.get("foe"): maxc = 3
    if room <= 0 or len(col) >= maxc: return
    cands = {}
    for b in (api.neutral_border or []):
        bp = provs.get(b) or {}
        if bp.get("owner") != "me" or not bp.get("supplied"): continue
        for n in bp.get("nbrs", []):
            if n in cands:
                cands[n][1] += 1
                continue
            p = provs.get(n)
            if not p or p.get("owner") != "neutral" or n in api.enemy: continue
            if str(n) in col or cf.get(str(n), -99999) > t - 480: continue
            cands[n] = [b, 1]
    if not cands: return
    cap = provs.get(api.capital) or {}
    lst = []
    for n in cands:
        p = provs[n]
        d = math.sqrt((p.get("x", 0) - cap.get("x", 0)) ** 2 + (p.get("y0", 0) - cap.get("y0", 0)) ** 2)
        sc = _worth(api, p) + 0.3 * cands[n][1] - 0.02 * d - 0.003 * _num(p.get("locals"))
        if p.get("harsh"): sc -= 15
        if p.get("cold"): sc -= 5
        lst.append((sc, n))
    lst.sort(reverse=True)
    fprov = set()
    for d in (api.fronts or {}).values():
        for b in (d.get("provs") or []): fprov.add(b)
    pool = []
    for u in comb:
        if u["id"] in inop or u["type"] in ("mil", "art", "rkt", "eng", "atg"): continue
        if u["path"] or u.get("garrison") or u.get("explore") or u.get("fighting") or u.get("at_sea"): continue
        if u["state"] in BADST or u["str"] < 70 or u["rdy"] < 60 or u["mor"] < 45: continue
        pool.append(u)
    used = {}
    for sc, n in lst[:20]:
        if room <= 0 or len(col) >= maxc or len(pool) < 6: break
        p = provs[n]
        loc = _num(p.get("locals"), 250.0)
        want = int(loc / 100.0 * 3.0 * TDF.get(p.get("terrain"), 1.0)) + 4
        want = max(6, min(45, want))
        x = p.get("x", 0)
        y = p.get("y0", 0)
        ds = []
        for u in pool:
            q = provs.get(u["prov"])
            if not q: continue
            d = (q.get("x", 0) - x) ** 2 + (q.get("y0", 0) - y) ** 2
            if d <= 3600: ds.append((d, u["id"], u["prov"]))
        ds.sort()
        ids = []
        loc_used = dict(used)
        for d, i, pv in ds:
            if len(ids) >= want: break
            if pv in fprov and loc_used.get(pv, 0) + 1 > 0.6 * cnt.get(pv, 0): continue
            loc_used[pv] = loc_used.get(pv, 0) + 1
            ids.append(i)
        if len(ids) < want:
            api.count("col_short")
            continue
        r = api.cmd("move %s P%d" % (_csv(ids), n))
        if not r.startswith("ok"):
            cf[str(n)] = t
            api.count("col_refused")
            continue
        used = loc_used
        api.count("col_sent")
        col[str(n)] = {"u": ids, "t": t, "mv": t, "s0": sum(byid[i]["str"] for i in ids)}
        s = set(ids)
        for i in ids: inop.add(i)
        pool = [u for u in pool if u["id"] not in s]
        room -= 1
    if len(cf) > 300:
        for k in list(cf.keys()):
            if cf[k] < t - 480: del cf[k]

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
            _tofront(api, back)
            del lands[k]
            continue
        for i in ids: inop.add(i)
        idle = [i for i in ids if not byid[i]["path"] and byid[i]["prov"] != tgt and byid[i]["state"] != "routing"]
        if idle and t - L.get("mv", -99) >= 24:
            L["mv"] = t
            api.cmd("move %s P%d" % (_csv(idle), tgt))
    if t % 24 >= 6 or not can_expand or not api.transport_speed: return
    if len(units) < 60 or len(lands) >= 4: return
    col = mem.get("col") or {}
    lst = []
    for pid, z in (api.overseas or {}).items():
        if str(pid) in lands or str(pid) in col or lfail.get(str(pid), -99999) > t - 2400: continue
        p = provs.get(pid)
        if not p or p.get("owner") != "neutral" or p.get("harsh") or pid in api.enemy: continue
        lst.append((_worth(api, p) - 0.7 * _num(z), pid))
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
        want = max(8, int(_num(p.get("locals")) * 4 / 100.0) + 2)
        if want > 40: want = 40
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

def _call(api, nown):
    # calls, if any are left, are kept for a real collapse
    mem = api.mem
    t = api.t
    pk = mem.get("peak", 0)
    if nown > pk:
        pk = nown
        mem["peak"] = pk
    if api.calls_left <= 0 or t - mem.get("lastcall", -99999) < 2400: return
    lvl = mem.get("loss_lvl", 1.0)
    if pk < 20 or nown >= 0.75 * lvl * pk: return
    why = "Austral lost ground. Year %d: %d provinces (peak %d), age %s, income %.0f, res %d, units %d, foe %s, wars %s." % (
        api.year, nown, pk, api.age, api.income, api.res, len(api.units), mem.get("foe"), ",".join(api.wars or [])[:80])
    if api.call_home(why):
        mem["loss_lvl"] = nown / float(pk)
        mem["lastcall"] = t
        api.count("call_home")

def _run_ops(api, ops, byid, inop):
    mem = api.mem
    fails = mem.setdefault("fails", {})
    provs = api.provs
    t = api.t
    foe = mem.get("foe")
    wars = api.wars or []

    def release(ids):
        if ids:
            _tofront(api, ids)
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
            release(ids)
            del ops[tk]
            continue
        if op["ph"] != "a" and on != foe and on not in wars:
            release(ids)
            del ops[tk]
            continue
        tot = sum(byid[i]["str"] for i in ids)
        if tot < (0.55 if op["ph"] == "a" else 0.7) * op.get("s0", tot):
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
            if len(at) >= 0.85 * len(ids) or (t - op["t0"] > 160 and len(at) >= max(8, 0.6 * len(ids))):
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
                    api.count("op_noprep")
                    drop = True
            elif t - op["t0"] > 280:
                api.count("op_late")
                drop = True
        elif ph == "p":
            n = float(len(ids))
            bon = sum(byid[i].get("bonus", 0) for i in ids) / n
            rdy = sum(byid[i]["rdy"] for i in ids) / n
            e = api.enemy.get(tgt)
            waited = t - op.get("tp", t)
            dirs = len(set(us.get(str(i), op["stage"]) for i in ids))
            p = _pwin(api, tgt, tot, rdy, bon, _heavy(byid, ids), dirs)
            strong = tot >= 1.9 * _dstr(api, tgt)
            go = False
            if not e and waited >= 12 and rdy >= 70 and pr.get("visible"): go = True
            elif bon >= 40 and rdy >= 80 and p >= 0.75 and strong: go = True
            elif waited >= 160:
                if p >= 0.7 and rdy >= 70 and strong: go = True
                else:
                    api.count("op_notstrong" if not strong else "op_notready")
                    fails[str(tgt)] = t
                    drop = True
            if go:
                api.count("op_launch")
                # guns that reach the next key point shell from the stage; short-ranged ones must go along
                stay = [k for k in ("art", "rkt") if _num(((api.stats or {}).get(k) or {}).get("range")) >= 6.0]
                mv = [i for i in ids if byid[i]["type"] not in stay]
                if not mv: mv = ids
                api.cmd("move %s P%d" % (_csv(mv), tgt))
                op["ph"] = "a"
                op["lt"] = t
                op["mv"] = mv
        elif ph == "a":
            rdy = sum(byid[i]["rdy"] for i in ids) / float(len(ids))
            el = t - op.get("lt", t)
            if el > 200 or (el > 24 and rdy < 20):
                fails[str(tgt)] = t
                api.count("op_spent")
                drop = True
            elif el >= 12:
                # those who stopped short go on while they still can
                goers = set(op.get("mv") or ids)
                idle = [i for i in ids if i in goers and not byid[i]["path"] and byid[i]["prov"] != tgt and byid[i]["rdy"] >= 30]
                if idle:
                    api.cmd("move %s P%d" % (_csv(idle), tgt))
                    api.count("op_push")
        if drop:
            release(ids)
            del ops[tk]

def _new_ops(api, ops, comb, byid, cnt, inop):
    provs = api.provs
    t = api.t
    rs = api.stock.get("res", 0)
    mcap = 4
    div = 90
    share = 0.55 if api.mem.get("foe") else 0.45
    if rs > 20000: mcap = 5; div = 80
    if rs > 100000: mcap = 8; div = 80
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
        if len(ops) >= maxops or tries >= 12 or len(pool) < 8 or budget < 10: break
        tries += 1
        sts = _stages_for(api, tgt, cnt)
        if not sts:
            api.count("cand_nostage")
            continue
        sp = provs.get(sts[0], {})
        sx = sp.get("x", 0)
        sy = sp.get("y0", 0)
        need = _need(api, tgt)
        # an assaulting unit burns 0.5 supplies an hour: more than this empties the stage at once
        lim = min(85 * len(sts), budget)
        if need > lim * 97:
            api.count("cand_toobig")
            continue
        ds = []
        for u in pool:
            pp = provs.get(u["prov"])
            if not pp: continue
            d = (pp.get("x", 0) - sx) ** 2 + (pp.get("y0", 0) - sy) ** 2
            if d > 4900: continue
            if u["prov"] == api.capital and cnt.get(api.capital, 0) <= 8: continue
            ds.append((d, u["id"], u))
        ds.sort(key=lambda q: (q[0], q[1]))
        # the nearest guns first, up to a quarter of the force, then the nearest of the rest
        ng = max(2, int(need / 400.0))
        guns = [q for q in ds if q[2]["type"] in HEAVY][:ng]
        gset = set(q[1] for q in guns)
        ds = guns + [q for q in ds if q[1] not in gset and q[2]["type"] not in HEAVY]
        pick = []
        s = 0.0
        loc = dict(usedp)
        for d, i, u in ds:
            if (s >= need and len(pick) >= 8) or len(pick) >= lim: break
            p0 = u["prov"]
            if p0 in api.border and p0 not in sts and loc.get(p0, 0) + 1 > 0.5 * cnt.get(p0, 0): continue
            loc[p0] = loc.get(p0, 0) + 1
            pick.append(u)
            s += u["str"]
        if s < need or len(pick) < 8:
            api.count("cand_short")
            continue
        ids = [u["id"] for u in pick]
        hv = _heavy(byid, ids)
        f = provs.get(tgt, {}).get("fort", 0) or 0
        if (f >= 1 and hv < 0.08 and any(k in (api.can_raise or []) for k in ("art", "eng"))) or (f >= 3 and hv < 0.2):
            api.count("cand_noguns")
            continue
        if len(sts) > 1 and len(pick) < 10: sts = sts[:1]
        if _pwin(api, tgt, s, 85, 45, hv, len(sts)) < (0.78 if f < 3 else 0.85):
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
    return " max%d" % max(30, int(0.45 * hl))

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
        if not p or p.get("owner") != "me": continue
        if pid in bord:
            # a border province whose stores are gone sends away what it cannot feed
            if _num(p.get("stock"), 300.0) >= 60: continue
            lim = max(35.0, 0.6 * _num(p.get("holds"), 60.0))
        else:
            lim = _feeds(p)
        if n > lim + 5: over.append((n - lim, pid))
    if not over: return
    over.sort(reverse=True)
    src = {}
    for e, pid in over[:12]: src[pid] = []
    for u in comb:
        lst = src.get(u["prov"])
        if lst is None or u["id"] in inop or u["path"] or u.get("fighting") or u.get("at_sea"): continue
        if u.get("garrison") or u.get("explore"): continue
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

def _scout_home(api, u):
    # a scout spent far from any supply walks back to the nearest land of ours to rest
    here = api.provs.get(u["prov"]) or {}
    if here.get("owner") == "me" or u["rdy"] >= 10: return False
    hm = api.mem.setdefault("sch", {})
    key = str(u["id"])
    if api.t - hm.get(key, -999) < 96: return bool(u["path"]) and not u.get("explore")
    x = here.get("x", 0)
    y = here.get("y0", 0)
    best = None
    bd = 1e18
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or not p.get("supplied"): continue
        d = (p.get("x", 0) - x) ** 2 + (p.get("y0", 0) - y) ** 2
        if d < bd:
            bd = d
            best = pid
    hm[key] = api.t
    if best is None: return False
    if api.cmd("move %d P%d" % (u["id"], best)).startswith("ok"):
        api.count("scout_home")
        return True
    return False

def tick(api):
    mem = api.mem
    ops = mem.setdefault("ops", {})
    provs = api.provs
    units = [u for u in api.units if u.get("dom", 0) == 0]
    t = api.t
    if t - mem.get("fw_t", -9999) >= 480:
        mem["fw_t"] = t
        api.cmd("frontweights 4 0.8")
    if not mem.get("v4"):
        # new orders: targets given up under the old estimate may be tried again
        mem["v4"] = True
        mem["fails"] = {}
        mem["rf_blk"] = -1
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
    # sell first: the same hour's research can then be paid
    try: _market(api)
    except Exception: api.count("market_err")
    try: _research(api)
    except Exception: api.count("res_err")
    try: _policy(api)
    except Exception: api.count("pol_err")
    try: _fdepot(api)
    except Exception: api.count("fdepot_err")
    try: _depots(api)
    except Exception: api.count("depot_err")
    try: _ships(api)
    except Exception: api.count("ship_err")

    pe = api.people or {}
    room = _num(pe.get("admin"), 80.0) - 3 - max(float(nown), _num(pe.get("load")))
    can_expand = _num(pe.get("over")) <= 0 and room > 0
    if not can_expand: api.count("exp_blocked")

    inop = set()
    for tk in ops:
        for i in ops[tk]["u"]:
            if i in byid: inop.add(i)
    for k in (mem.get("lands") or {}):
        for i in mem["lands"][k]["u"]:
            if i in byid: inop.add(i)
    for k in (mem.get("col") or {}):
        for i in mem["col"][k]["u"]:
            if i in byid: inop.add(i)

    # new arms come before new towns and new recruits
    if t % 12 < 6:
        try: _refit(api, inop)
        except Exception: api.count("refit_err")
    try: _economy(api)
    except Exception: api.count("eco_err")
    try: _rails(api)
    except Exception: api.count("rail_err")
    try: _recruit(api, counts, mem.get("armor", False), nown, min(gneed, 60))
    except Exception: api.count("rec_err")
    if t % 24 < 6:
        try: _diplo(api, nown, rdy)
        except Exception: api.count("dip_err")
        try: _trade(api)
        except Exception: api.count("trade_err")
        try: _call(api, nown)
        except Exception: api.count("call_err")

    try: _run_ops(api, ops, byid, inop)
    except Exception: api.count("ops_err")
    comb = [u for u in units if u["type"] != "rec"]

    # a new enemy, or none any more: the whole line is shared out afresh
    foe = mem.get("foe")
    if foe != mem.get("vs_foe"):
        mem["vs_foe"] = foe
        try:
            _tofront(api, [u["id"] for u in comb if u.get("front") and not u.get("expand")
                           and u["id"] not in inop and not u.get("fighting") and not u.get("at_sea")])
            api.count("line_shift")
        except Exception: api.count("shift_err")

    if contact and t % 12 < 6 and (foe or api.wars):
        try: _new_ops(api, ops, comb, byid, cnt, inop)
        except Exception: api.count("newop_err")
    try: _colonise(api, comb, byid, cnt, inop, can_expand, room)
    except Exception: api.count("col_err")
    try: _landings(api, comb, byid, cnt, inop, can_expand and not api.wars and not foe)
    except Exception: api.count("land_err")

    gwant = min(gneed + ngar, max(5, int(len(comb) * 0.35)), 400)
    if ngar < gwant and t % 12 < 6:
        cand = []
        for u in comb:
            if u["id"] in inop or u.get("garrison") or u.get("explore") or u.get("fighting"): continue
            if u["state"] in BADST: continue
            pri = 0 if u["type"] == "mil" else 2
            if u["type"] in HEAVY: pri += 4
            if u["prov"] in api.border and u["type"] != "mil": pri += 3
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
    if camp and (api.wars or foe):
        nfront = sum(1 for u in comb if u.get("front") and not u.get("expand"))
        recall = max(0, int(0.45 * _frontinfo(api)[1] * len(api.border or {})) - nfront)

    recpost = mem.setdefault("recpost", {})
    for k in list(recpost.keys()):
        if int(k) not in byid or str(recpost[k]) not in ops: del recpost[k]
    covered = set(recpost.values())
    needs = [ops[k]["tgt"] for k in ops if ops[k]["tgt"] not in covered]
    nexplore = sum(1 for u in units if u["type"] == "rec" and u.get("explore"))
    xt = mem.setdefault("xt", {})
    fr = []
    stray = []
    for u in units:
        if u.get("at_sea"): continue
        if u["type"] == "rec":
            key = str(u["id"])
            if key in recpost or u["state"] == "routing": continue
            if _scout_home(api, u): continue
            if needs and u["rdy"] >= 20 and not (u.get("explore") and nexplore <= 2 and api.unexplored):
                tgt = needs.pop(0)
                if u.get("explore"): nexplore -= 1
                api.cmd("move %d P%d" % (u["id"], ops[str(tgt)]["stage"]))
                recpost[key] = tgt
                continue
            if u["path"] or u.get("explore") or u.get("front"): continue
            if api.unexplored and u["rdy"] >= 60 and t - xt.get(key, -999) >= 48:
                xt[key] = t
                api.cmd("explore %d" % u["id"])
                nexplore += 1
            continue
        if u["id"] in inop or u.get("garrison"): continue
        if u["path"]: continue
        if u.get("front") or u.get("expand") or u.get("explore"): continue
        if u["state"] in ("routing", "assault", "refitting"): continue
        ck = str(u["id"])
        if u.get("plan", -1) not in (-1, None) or u["state"] == "preparing":
            # still planning an attack that was called off
            stray.append(u["id"])
            if ck not in camp: fr.append(u["id"])
            continue
        if ck in camp:
            if recall > 0 and u["rdy"] >= 80 and u["str"] >= 80:
                recall -= 1
                del camp[ck]
                api.count("recalled")
                fr.append(u["id"])
            continue
        fr.append(u["id"])
    if stray:
        api.cmd("hold " + _csv(stray))
        api.count("stray", len(stray))
    if fr: _tofront(api, fr, _frontmax(api, len(comb)))
    # the limit per border province follows the supply, also when nobody new joins the line
    if t - mem.get("fm_t", -9999) >= 120:
        mem["fm_t"] = t
        sfx = _frontmax(api, len(comb))
        if sfx:
            for u in comb:
                if u.get("front") and not u.get("expand") and u["id"] not in inop and not u.get("garrison") and u["id"] % 10 >= 7:
                    api.cmd("front %d%s" % (u["id"], sfx))
                    break
    try: _shed(api, nown, inop)
    except Exception: api.count("shed_err")
    if len(xt) > 200:
        for k in list(xt.keys()):
            if int(k) not in byid: del xt[k]
    sch = mem.get("sch") or {}
    if len(sch) > 200:
        for k in list(sch.keys()):
            if int(k) not in byid: del sch[k]
```
