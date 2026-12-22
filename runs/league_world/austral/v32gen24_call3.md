Kongo holds 162 provinces with about 11,000 strength seen, against 136,000 of mine on that border, and its pact ends at t6318. I let it lapse, declare war, and attack with up to ten prepared, supplied assaults at once. All other pacts are renewed. The old cooldown and tight limits blocked this, so I loosen them, but conquest stops at 1.6 times what I can administer. Kongo's people share my language family, so I assimilate them, with many more garrisons because ungarrisoned conquests rise. Autonomy replaces assimilation from the industrial age if much land is still unabsorbed. Exhausted land-grab parties turn back sooner. Idle money goes into more development, including border provinces, and refits. Research order stays: trebuchet and sailing open the gunpowder age.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

TDF = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}
HEAVY = ("art", "eng", "arm", "hvt", "rkt")
AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
ADMIN = [80, 110, 150, 210, 290, 380, 480]
# conquest stops at this many times the provinces we can administer (at 2.0 the realm breaks)
OVERMAX = 1.6
ORDER = ["irrigation", "crop_rotation", "iron_working", "siege_engines", "roads", "masonry",
         "galleys", "pikes_crossbows", "trebuchet", "sailing", "hillmen", "castles",
         "gunpowder", "banking", "navigation", "matchlock", "horse_riding",
         "grenadiers", "stirrup", "dragoons",
         "steam_power", "rifling", "sanitation", "vaccination", "steel_guns", "railways",
         "public_schooling", "field_engineering",
         "fertiliser", "machine_guns", "heavy_artillery", "combustion", "tanks", "anti_tank_guns",
         "green_revolution", "antibiotics", "assault_rifles", "rocket_artillery", "mechanisation",
         "heavy_armour", "flight", "composite_armour", "jet_engines", "bombers", "rocketry",
         "guided_weapons", "satellites"]
RANK = {}
for _i in range(len(ORDER)):
    RANK[ORDER[_i]] = _i
UPG = ["farming", "inf.protection", "inf.weapons", "logistics", "industry", "medicine",
       "discipline", "art.weapons", "conscription", "fieldworks", "refining", "mining", "drilling",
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

def _market(api):
    # surplus deposits are money: sell them abroad, a slice at a time
    mk = api.market or {}
    if not mk or not api.met: return
    ai = _agei(api)
    # coal is what building up the land needs, so a good stock of it is kept
    keep = {"coal": [900, 900, 900, 1000, 1200, 1200, 1200][ai],
            "rare": [60, 60, 80, 120, 300, 700, 900][ai],
            "oil": [40, 40, 60, 300, 1500, 2500, 2500][ai],
            "rubber": [40, 40, 60, 100, 400, 900, 900][ai]}
    st = api.stock
    for g in keep:
        m = mk.get(g) or {}
        price = _num(m.get("sell_price"))
        spare = int(st.get(g, 0) - keep[g])
        if spare < 10: continue
        floor = 2.0 if ai < 2 or spare > 2000 else 3.0
        if price < floor: continue
        r = api.cmd("sell %s %d" % (g, min(spare, 150)))
        api.count("sell_" + g if r.startswith("ok") else "sell_fail")
    if api.t % 24 >= 6: return
    res = st.get("res", 0)
    save = api.mem.get("save", 0)
    # steel is needed for discoveries, roads inside provinces and arms
    want = [400, 500, 700, 1000, 1500, 1500, 1500][ai]
    m = mk.get("steel") or {}
    have = st.get("steel", 0)
    if have < want and res > 1200 + save:
        n = int(min(60, want - have, _num(m.get("stock"))))
        if n >= 10 and _num(m.get("buy_price"), 99.0) < 10:
            if api.cmd("buy steel %d" % n).startswith("ok"): api.count("buy_steel_mkt")
    m = mk.get("coal") or {}
    have = st.get("coal", 0)
    if have < 300 and res > 6000 + save and api.mem.get("coal_short"):
        n = int(min(100, _num(m.get("stock"))))
        if n >= 10 and _num(m.get("buy_price"), 99.0) < 9:
            if api.cmd("buy coal %d" % n).startswith("ok"): api.count("buy_coal_mkt")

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
            if k == "res": v = v + 200
            elif k == "steel": v = v + 30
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
    def setp(area, choice):
        if choice in (cc.get(area) or []) and pol.get(area) != choice:
            if api.cmd("policy %s %s" % (area, choice)).startswith("ok"):
                api.count("pol_" + choice)
    # few people on wide land: everything that brings more of them
    if "equality" in (cc.get("family") or []) or pol.get("family") == "equality":
        setp("family", "equality")
    else:
        setp("family", "natalist")
    setp("settle", "rural")
    # how much of the realm is not yet one with us
    unint = 1.0 - _num(pe.get("integrated")) / max(1.0, _num(pe.get("provinces"), 1.0))
    ai = _agei(api)
    if ai < 3:
        # one unit still holds any province down, so the resentment costs nothing
        setp("rule", "assimilate" if unint > 0.15 else "direct")
    else:
        # nations rise in spite of garrisons: keep a large unabsorbed share calm
        setp("rule", "autonomy" if unint > 0.3 else "direct")
    setp("borders", "closed" if unint > 0.3 else "open")
    sv = pol.get("service")
    fighting = bool(api.wars) or bool(api.mem.get("foe"))
    if api.mp > 900 and not fighting: setp("service", "light")
    elif fighting and api.mp < 1500 and sv == "light": setp("service", "standard")
    elif api.mp < 250 and sv == "light": setp("service", "standard")
    elif api.mp < 250 and sv == "standard" and api.wars: setp("service", "mass")
    if api.income > 80: setp("health", "public")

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
    lim = 3
    if res > 3000: lim = 5
    if res > 5000: maxw = 16
    if res > 8000: maxw = 30; lim = 12
    if res > 20000: maxw = 40; lim = 18
    if res > 50000: maxw = 60; lim = 25
    if res > 100000: maxw = 80; lim = 40
    if res > 300000: maxw = 150; lim = 60
    if len(works) >= maxw: return
    reserve = 300.0 + api.mem.get("save", 0)
    if api.income < 0: reserve += 700.0
    fbord = set()
    if res <= 8000:
        for d in (api.fronts or {}).values():
            for b in d.get("provs") or []: fbord.add(b)
    ai = _agei(api)
    mean = _num((api.people or {}).get("world_mean"))
    left = max(0.0, (57600 - api.t) / 24.0 - 5)
    # with money lying idle a slower return is still a return
    payback = 1.3 if res > 8000 else 2.0
    cands = []
    seen = set()
    rows = list(eco.get("provs") or [])
    for p in rows: seen.add(p.get("prov"))
    # the economy list leaves bare land out, so add it here
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or pid in seen or not p.get("supplied"): continue
        rows.append({"prov": pid, "dev": 0, "infra": 0, "city": p.get("city"),
                     "base": p.get("y", 0), "agg": 1.0, "dev_cost": 1, "infra_cost": 1, "bare": True})
    for p in rows:
        pid = p.get("prov")
        if pid is None or pid in busy or pid in fbord: continue
        d = p.get("dev", 0) or 0
        inf = p.get("infra", 0) or 0
        city = p.get("city")
        cap = 2 + 1.5 * inf - (0 if city else 1)
        base = _num(p.get("base"))
        agg = _num(p.get("agg"), 1.0) or 1.0
        lvl = int(d) + 1
        pr = api.provs.get(pid) or {}
        # the part of the new level that the people there can work
        ppl = pr.get("people")
        if ppl is not None: hd = _num(ppl) / 50.0
        else: hd = _num(pr.get("dev_hands"), 0.0 if p.get("bare") else 9.0)
        frac = max(0.1, min(1.0, hd - int(d)))
        pf = 1.0
        if ppl is not None and mean > 0:
            pf = max(0.1, min(2.0, math.sqrt(max(0.0, _num(ppl)) / mean)))
        ig = pr.get("integ")
        ig = 1.0 if ig is None else _num(ig, 1.0)
        pf *= 0.4 + 0.6 * ig
        hands = frac >= 0.5
        if lvl <= cap and lvl <= 6:
            if skip.get("d%d" % pid, -1) > api.t or p.get("dev_cost") is None: continue
            gain = (base * 0.3 + 0.8) * agg * frac * pf - 0.12 * (lvl * lvl - d * d)
            cost = 114.0 * lvl
            # it has to earn its price back with a margin before the war is out
            if gain > 0 and gain * left > payback * cost:
                cands.append((gain / cost, "develop", pid, 50 * lvl, 8 * lvl, 0))
        elif inf < 3 and ((hands and (city or d >= 1)) or res > 60000 or (ai >= 3 and inf < 2 and res > 5000)):
            if skip.get("b%d" % pid, -1) > api.t or p.get("infra_cost") is None: continue
            il = int(inf) + 1
            gain = (base * 0.3 + 0.8) * agg * 0.8 * pf
            cands.append((gain / (60.0 * il) * (0.7 if hands else 0.2), "build", pid, 30 * il, 0, 6 * il))
    cands.sort(reverse=True)
    n = 0
    tries = 0
    short = False
    for sc, kind, pid, cr, cc, cs in cands:
        if n >= lim or len(works) + n >= maxw or tries > lim * 3: break
        if coal < cc: short = True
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
    api.mem["coal_short"] = short
    if short: api.count("eco_coal_short")

def _rails(api):
    if api.t % 96 >= 6: return
    if api.stock.get("res", 0) < 2000 + 1.2 * api.mem.get("save", 0) or api.income < 5: return
    known = api.known or []
    kind = "rail" if "railways" in known else ("road" if "roads" in known else None)
    if kind == "rail" and (api.stock.get("steel", 0) < 300 or api.stock.get("res", 0) < 15000):
        kind = "road" if "roads" in known else None
    if not kind: return
    deps = [p for p, d in (api.depots or {}).items() if (d.get("opens_in") or 0) <= 0]
    bord = sorted((api.border or {}).keys())
    if not deps or not bord: return
    i = api.mem.get("rl_i", 0)
    api.mem["rl_i"] = i + 1
    b = bord[(i * 5) % len(bord)] if len(bord) % 5 else bord[i % len(bord)]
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
    if r.startswith("ok"): api.count("link_" + kind)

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
    fb = set()
    for d in (api.fronts or {}).values():
        for b in d.get("provs") or []: fb.add(b)
    out = []
    for c in (api.cities or []):
        p = api.provs.get(c, {})
        if not p.get("supplied") or p.get("owner") != "me" or c in fb: continue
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

def _threat(api):
    # is more seen across the borders than stands on our side of them?
    ours = 0.0
    seen = 0.0
    for d in (api.fronts or {}).values():
        ours += _num(d.get("str"))
        seen += _num(d.get("seen_str"))
    return seen > 1.2 * ours + 1000

def _recruit(api, counts, armor_seen, nown, gneed):
    mem = api.mem
    res = api.stock.get("res", 0)
    if len(api.units) > 0 and api.income < 2 and res < 1500: return
    per = 40
    if res > 20000: per = 40 + min(120, int(res / 2000.0))
    if len(api.units) > per * nown + 300:
        api.count("rec_size_cap")
        return
    if mem.get("rec_blk", -1) > api.t: return
    atwar = bool(api.wars)
    calm = not atwar and not mem.get("foe") and not _threat(api)
    # in peace the army grows with the realm and the age, not with the purse
    if calm and len(api.units) >= (5.5 + 2.5 * _agei(api)) * nown + 60:
        api.count("rec_peace_cap")
        return
    if api.t > 3000 and not atwar:
        upp, hl = _frontinfo(api)
        if hl > 0 and upp > 150 and upp > 2.5 * hl:
            api.count("rec_overfed")
            return
    b = api.budget or {}
    us = _num(b.get("upkeep_share"))
    nat = b.get("net_after_training")
    nat = _num(nat if nat is not None else api.income)
    ucap = 0.7 if atwar else 0.4
    if us > ucap and res < 4000 + mem.get("save", 0):
        api.count("rec_upkeep_cap")
        return
    # a purse may be drawn down, but it must last 300 days, or to the end of the war
    left = min(300.0, (57600 - api.t) / 24.0 + 5)
    if nat < 0 and res < -nat * left:
        api.count("rec_bank_cap")
        return
    pend = mem.get("rq", 0)
    extra = 300 + (0.4 if atwar else 1.0) * mem.get("save", 0)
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
    mpl = _num(api.mp)
    for _ in range(n):
        nrec = counts.get("rec", 0)
        if nrec < 3:
            typ = "rec"
        elif gneed > 0 and counts.get("mil", 0) < gneed:
            typ = "mil"
        else:
            k = pend % 10
            if armor_seen and k in (3, 8): typ = _pick(api, ["atg", "art"])
            elif k in (2, 6): typ = _pick(api, ["rkt", "art"])
            elif k == 9: typ = _pick(api, ["hvt", "arm", "art"])
            elif k in (4, 7): typ = _pick(api, ["mec", "grn", "mtn"])
            elif k == 5: typ = _pick(api, ["arm", "grn"])
            elif k == 0: typ = _pick(api, ["arm", "mot", "cav"])
            else: typ = "inf"
        if not _afford(api, typ, 1, extra):
            if typ != "mil" and _steel_short(api) and _afford(api, "mil", 1, extra): typ = "mil"
            else: break
        # the pool shown is that of the start of this call: keep our own account
        mc = _num((api.unit_costs.get(typ) or {}).get("mp"))
        if mpl < mc + 2: break
        city = cities[ci % len(cities)] if cities else api.capital
        ci += 1
        r = api.cmd("recruit %s 1 P%d" % (typ, city))
        if not r.startswith("ok"):
            if "manpower" in r: break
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
        mpl -= mc
        counts[typ] = counts.get(typ, 0) + 1
        ntot += 1
        if typ not in ("rec", "mil"): pend += 1
    mem["rq"] = pend
    mem["ci"] = ci

def _models(api):
    # remember what every model was worth, so that a unit is compared with its own
    mv = api.mem.setdefault("mv", {})
    marks = api.marks or {}
    for ty, s in (api.stats or {}).items():
        mk = marks.get(ty)
        if mk is None: continue
        mv.setdefault(ty, {})[str(mk)] = _num(s.get("atk", 0)) + _num(s.get("dfn", 0))

def _norefit(api, u):
    # True when the current model is hardly better than the one this unit has
    ty = u["type"]
    d = api.mem.get("mv", {}).get(ty) or {}
    now = d.get(str((api.marks or {}).get(ty)))
    old = d.get(str(u.get("mark")))
    if now is None or old is None: return False
    return now < 1.04 * old

def _refit(api, inop):
    if not api.old_units or api.mem.get("rf_blk", -1) > api.t: return
    res = api.stock.get("res", 0)
    if res < 600 + api.mem.get("save", 0): return
    lim = 10
    if res > 3000: lim = 40
    if res > 10000: lim = 60
    if res > 40000: lim = 100
    done = 0
    skip = set()
    for u in api.units:
        if done >= lim: break
        if not u.get("old") or u["id"] in inop or u.get("dom", 0) != 0: continue
        if not u.get("can_refit") or u.get("path") or u["type"] in skip: continue
        if u.get("state") in ("moving", "assault", "defending", "routing"): continue
        if u.get("rdy", 0) < 50 or _norefit(api, u): continue
        c = api.refit_cost.get(u["type"]) or {}
        res -= c.get("res", 0)
        if res < 400: break
        if any(c.get(k, 0) and api.stock.get(k, 0) < c.get(k, 0) + 30 for k in ("steel", "oil", "rare")):
            skip.add(u["type"])
            continue
        r = api.cmd("refit %d" % u["id"])
        if r.startswith("ok"): done += 1
        elif "need" in r:
            api.mem["rf_blk"] = api.t + 36
            api.count("refit_block")
            break
    if done: api.count("refit_done", done)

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
        if fd == 1 and p != cap and safe and nd > 2 and (d.get("load") or 0) < 8:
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
    if res > 1200 and len(deps) < 3: over = True
    if len(deps) >= 24: over = False
    pe = api.people or {}
    # each depot lets us govern ten more provinces, up to double the age's number
    if (_num(pe.get("provinces")) >= _num(pe.get("admin"), 999.0) - 25
            and len(deps) < ADMIN[_agei(api)] // 10):
        over = True
        api.count("depot_admin")
    if not over or res < 400 + mem.get("save", 0): return
    provs = api.provs
    near = set()
    for d in (api.fronts or {}).values():
        for b in d.get("provs") or []: near.add(b)
    for _ in range(2):
        for b in list(near):
            for n in provs.get(b, {}).get("nbrs", []): near.add(n)
    dxy = []
    for p in deps:
        pp = provs.get(p)
        if pp: dxy.append((pp.get("x", 0), pp.get("y0", 0)))
    best = None
    bs = -1e9
    mind = 12 if res > 8000 else 18
    for pid, p in provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or pid in deps or pid in near: continue
        x = p.get("x", 0)
        y = p.get("y0", 0)
        dmin = 1e9
        for (a, b) in dxy:
            d = math.sqrt((x - a) ** 2 + (y - b) ** 2)
            if d < dmin: dmin = d
        if dmin < mind: continue
        mates = sum(1 for n in p.get("nbrs", []) if provs.get(n, {}).get("owner") == "me")
        sc = min(dmin, 60) + (25 if p.get("city") else 0) - (40 if p.get("harsh") else 0) + 4 * mates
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
        return 1.5
    mk = _num(((api.market or {}).get(k) or {}).get("sell_price"))
    if k == "coal" and have < 300: return max(6.0, mk)
    if have < 150: return max(4.0, mk)
    return max(1.0, mk)

def _full(api, nown):
    # as much land as we dare to hold beyond what we can administer
    return nown >= OVERMAX * _num((api.people or {}).get("admin"), 999.0)

def _foe(api, nown, rdy):
    # a war of choice against one weakly held neighbour at a time, dropped when it goes wrong
    mem = api.mem
    t = api.t
    foe = mem.get("foe")
    fr = api.fronts or {}
    if foe:
        n0 = mem.get("foe_n", nown)
        el = t - mem.get("foe_t", t)
        if nown > mem.get("foe_hi", n0):
            mem["foe_hi"] = nown
            mem["foe_g"] = t
        hi = mem.get("foe_hi", n0)
        bad = nown <= hi - max(8, int(0.06 * hi))
        stale = t - mem.get("foe_g", mem.get("foe_t", t)) > 2400
        full = _full(api, nown)
        if foe not in fr or bad or stale or full or el > 9000:
            api.count("foe_bad" if bad else ("foe_full" if full else "foe_end"))
            mem["foe"] = None
            mem["foe_cd"] = t + (3000 if bad else 480)
            return None
        return foe
    if t < mem.get("foe_cd", -1) or t > 55500: return None
    # a war with someone who no longer borders us does not stand in the way
    if any(f in fr for f in (api.wars or [])): return None
    if api.stock.get("res", 0) < 3000 or api.income < 10 or rdy < 65: return None
    if nown > (OVERMAX - 0.25) * _num((api.people or {}).get("admin"), 999.0): return None
    nold = sum(1 for u in api.units if u.get("old") and not _norefit(api, u))
    if nold > 0.3 * len(api.units): return None
    seen = {}
    for pid, e in api.enemy.items():
        f = api.owner_name.get(pid)
        if f: seen[f] = seen.get(f, 0.0) + _num(e.get("str")) * (1.0 if e.get("exact") else 1.3)
    total = 0.0
    for d in fr.values(): total += _num(d.get("str"))
    best = None
    bs = 2.0
    for f, d in fr.items():
        ts = max(_num(d.get("seen_str")), seen.get(f, 0.0))
        land = _num(((api.powers or {}).get(f) or {}).get("land"))
        if land > 1.5 * nown: continue
        others = 0.0
        for g, d2 in fr.items():
            if g != f: others += _num(d2.get("seen_str"))
        ms = min(total * 0.7, max(_num(d.get("str")), total - 0.7 * others))
        if ms < 8000: continue
        r = ms / (ts + 1000.0)
        if r > bs:
            best = f
            bs = r
    if best:
        mem["foe"] = best
        mem["foe_t"] = t
        mem["foe_g"] = t
        mem["foe_n"] = nown
        mem["foe_hi"] = nown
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
                if kk == "mp" or v > api.stock.get(kk, 0) - (300 if kk == "res" else 50): bad = True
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
    sent = 0
    for f in order:
        p = pacts.get(f)
        none = p is None or p.get("kind") == "truce"
        if f == foe:
            # a running pact is kept to its end; it is only not renewed
            if none and f not in wars:
                if api.cmd("declare %s" % f).startswith("ok"): api.count("declare")
            continue
        if sent >= 12: break
        if f in pending: continue
        if none:
            if not (newround or (warround and (f in wars or f in near))): continue
            api.cmd("offer %s pact" % f)
            wrote = mem.setdefault("wrote", {})
            if f not in wrote:
                api.cmd("say %s Austral wants lasting peace. We will not attack while a pact holds." % f)
                wrote[f] = api.t
            sent += 1
        elif p.get("ends") is not None and p.get("ends") - api.t < 96:
            if api.cmd("offer %s pact" % f).startswith("ok"): api.count("pact_renew")
            sent += 1

def _trade(api):
    if api.t % 24 >= 6: return
    met = set(api.met or [])
    fs = sorted(f for f in (api.pacts or {}) if f in met)
    if not fs: return
    out = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
    st = api.stock
    res = st.get("res", 0)
    ai = _agei(api)
    save = api.mem.get("save", 0)
    k0 = api.t // 24
    swant = 1500 if res < 100000 else 8000
    if ai == 0: swant = 600
    owant = 300 if res < 100000 else 3000
    sent = 0
    for j in range(len(fs)):
        if sent >= 3: break
        f = fs[(k0 * 3 + j) % len(fs)]
        if f in out: continue
        q = None
        tag = ""
        needoil = res > 3000 and st.get("oil", 0) < owant and api.fuel_per_day > 0.5
        needcoal = res > 8000 + save and st.get("coal", 0) < 300 and api.mem.get("coal_short")
        if needoil and (sent % 2 == 0 or st.get("steel", 0) >= swant):
            q = "3000 res for 400 oil" if res > 50000 else "500 res for 100 oil"
            tag = "buy_oil"
        elif needcoal and sent % 2 == 0:
            q = "500 res for 80 coal"
            tag = "buy_coal"
        elif res > 3000 + save and st.get("steel", 0) < swant and (ai >= 1 or res > 8000):
            if res > 200000: q = "8000 res for 800 steel"
            elif res > 50000: q = "3000 res for 400 steel"
            elif res > 10000: q = "800 res for 120 steel"
            else: q = "400 res for 70 steel"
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
        if e2 and api.provs.get(n, {}).get("owner") == "enemy": d += 0.3 * e2["str"]
    return d

def _need(api, tgt):
    pr = api.provs.get(tgt, {})
    f = pr.get("fort", 0) or 0
    k = 3.0 if api.stock.get("res", 0) > 300000 else 3.5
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
            if fails.get(str(n), -9999) > api.t - 600: continue
            if (pr.get("fort", 0) or 0) >= 2 and not hvok: continue
            sc = _need(api, n) - (pr.get("y", 0) or 0) * 8
            sc -= (pr.get("steel", 0) or 0) * 60 + (pr.get("oil", 0) or 0) * 30
            if pr.get("city"): sc -= 60
            if pr.get("harsh"): sc += 200
            if n in caps: sc -= 400
            if n in (api.enemy_depots or {}): sc -= 300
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
        if not pr.get("supplied"): s -= 400
        if tgt in (pr.get("sea") or []): s -= 40
        if tgt in (pr.get("river") or []): s -= 30
        c.append((s, n))
    c.sort(reverse=True)
    return [n for s, n in c[:3]]

def _free(api, u, inop):
    if u["id"] in inop or u["type"] in ("rec", "mil") or u.get("dom", 0) != 0: return False
    if u.get("explore") or u.get("garrison") or u.get("at_sea"): return False
    if u.get("old") and not _norefit(api, u): return False
    if u["str"] < 80 or u["mor"] < 55 or u["rdy"] < 65: return False
    return u["state"] not in ("routing", "shaken", "refitting", "assault", "preparing")

def _heavy(byid, ids):
    if not ids: return 0.0
    return sum(1 for i in ids if byid[i]["type"] in HEAVY) / float(len(ids))

def _worth(p, mean):
    v = (p.get("y", 0) or 0) + 0.3 * (p.get("mp", 0) or 0)
    pp = p.get("people")
    if pp is not None and mean > 0:
        v *= max(0.1, min(3.0, math.sqrt(max(0.0, _num(pp)) / mean)))
    v += 3 * (p.get("steel", 0) or 0)
    v += 2 * ((p.get("oil", 0) or 0) + (p.get("rare", 0) or 0) + (p.get("coal", 0) or 0))
    return v + (3 if p.get("city") else 0)

def _gneed(api, cnt):
    # units still missing to hold down restless and unabsorbed land
    mem = api.mem
    if api.t - mem.get("gn_t", -999) < 12 and "gn" in mem: return mem["gn"]
    n = 0
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or pid == api.capital: continue
        ig = p.get("integ")
        if ig is None: ig = 1
        if (p.get("unrest") or 0) > 0.2 or ig < 0.8:
            want = min(8, max(1, int(_num(p.get("garrison_need"), 1.0))))
            n += max(0, want - cnt.get(pid, 0))
    mem["gn"] = n
    mem["gn_t"] = api.t
    return n

def _grow(api, comb, byid, inop, can, nown):
    # take free land with whole parties: gather next door, then go in together
    mem = api.mem
    provs = api.provs
    t = api.t
    gro = mem.setdefault("gro", {})
    gf = mem.setdefault("gfail", {})
    for k in list(gro.keys()):
        op = gro[k]
        tgt = op["tgt"]
        ids = [i for i in op["u"] if i in byid and not byid[i].get("garrison")
               and i not in inop and byid[i]["state"] not in ("routing", "shaken")]
        own = provs.get(tgt, {}).get("owner")
        if own == "me":
            api.count("grow_taken")
            gf.pop(k, None)
            del gro[k]
            continue
        s = sum(byid[i]["str"] for i in ids)
        el = t - op["t0"]
        bad = not ids or own != "neutral" or s < 0.45 * op["s0"] or el > op["lim"]
        if op["ph"] == "g" and provs.get(op["st"], {}).get("owner") != "me": bad = True
        if not bad and op["ph"] == "a" and el > 48:
            # a party that is worn out and unfed goes home before it wastes away
            mr = sum(byid[i]["rdy"] for i in ids) / float(len(ids))
            dry = sum(1 for i in ids if byid[i].get("dry") or not byid[i].get("supplied"))
            if mr < 12 or (mr < 30 and dry > 0.5 * len(ids)):
                api.count("grow_worn")
                bad = True
        if not bad and op["ph"] == "g":
            at = [i for i in ids if byid[i]["prov"] == op["st"]]
            if len(at) >= 0.85 * len(ids) or (el > 150 and len(at) >= 0.6 * len(ids) and len(at) >= 4):
                r = api.cmd("move %s P%d" % (_csv(at), tgt))
                if r.startswith("ok"):
                    ids = at
                    op["ph"] = "a"
                    op["s0"] = sum(byid[i]["str"] for i in at)
                    op["t0"] = t
                    api.count("grow_go")
                else:
                    api.count("grow_refused")
                    bad = True
            else:
                lag = [i for i in ids if byid[i]["prov"] != op["st"] and not byid[i]["path"]]
                if lag: api.cmd("move %s P%d" % (_csv(lag), op["st"]))
        elif not bad:
            lag = [i for i in ids if byid[i]["prov"] != tgt and not byid[i]["path"]
                   and not byid[i].get("fighting")]
            if lag: api.cmd("move %s P%d" % (_csv(lag), tgt))
        if bad:
            api.count("grow_failed")
            f = gf.get(k) or [0, 0]
            gf[k] = [t, f[1] + 1]
            back = [i for i in ids if not byid[i].get("at_sea")]
            if back:
                # out of foreign land by a plain march; the front order takes them up at home
                if op["ph"] == "a" and provs.get(op["st"], {}).get("owner") == "me":
                    api.cmd("move %s P%d" % (_csv(back), op["st"]))
                else:
                    api.cmd("front " + _csv(back))
            del gro[k]
            continue
        op["u"] = ids
        for i in ids: inop.add(i)
    if not can or t % 12 >= 6: return
    admin = _num((api.people or {}).get("admin"), 999.0)
    room = int(admin - nown - len(gro))
    maxops = 14
    if room <= 0 or len(gro) >= maxops: return
    mean = _num((api.people or {}).get("world_mean"))
    # local strength may be told in units or in strength points
    top = 0.0
    for p in provs.values():
        v = _num(p.get("locals"))
        if v > top: top = v
    scale = 100.0 if 0 < top < 20 else 1.0
    cands = []
    seen = set()
    def consider(n, st, sea):
        p = provs.get(n)
        if not p or p.get("owner") != "neutral" or str(n) in gro: return
        f = gf.get(str(n))
        if f and t - f[0] < 480 * f[1]: return
        e = api.enemy.get(n)
        if e and _num(e.get("who"), 0.0) >= 0: return
        # what we can govern is scarce: deserts only when there is plenty of room
        if p.get("harsh") and (sea or room < 30): return
        lc = p.get("locals")
        lc = 250.0 if lc is None else _num(lc) * scale
        need = 100.0 * (3 + (2 if sea else 0)) + 3.0 * lc * TDF.get(p.get("terrain"), 1.0)
        if f: need *= 1.0 + 0.4 * f[1]
        mates = sum(1 for q in p.get("nbrs", []) if provs.get(q, {}).get("owner") == "me")
        sc = _worth(p, mean) + 0.4 * mates - need / 600.0
        if p.get("harsh"): sc -= 6
        if p.get("jungle"): sc -= 1
        if sea: sc -= 2
        cands.append((sc, n, st, need, sea))
    coastal = []
    for b, bp in provs.items():
        if bp.get("owner") != "me" or not bp.get("supplied"): continue
        if bp.get("coast"): coastal.append(b)
        for n in bp.get("nbrs", []):
            if n in seen: continue
            q = provs.get(n)
            if not q or q.get("owner") != "neutral": continue
            seen.add(n)
            sts = [m for m in q.get("nbrs", []) if provs.get(m, {}).get("owner") == "me"
                   and provs.get(m, {}).get("supplied")]
            if not sts: sts = [b]
            sts.sort(key=lambda m: (1 if n in (provs[m].get("sea") or []) else 0,
                                    1 if n in (provs[m].get("river") or []) else 0,
                                    provs[m].get("elev", 0) * -1, m))
            consider(n, sts[0], False)
    if len(cands) < 4 and api.transport_speed and coastal:
        for n in (api.overseas or {}):
            if n in seen: continue
            q = provs.get(n)
            if not q or q.get("owner") != "neutral": continue
            x = q.get("x", 0)
            y = q.get("y0", 0)
            st = min(coastal, key=lambda m: (provs[m].get("x", 0) - x) ** 2 + (provs[m].get("y0", 0) - y) ** 2)
            consider(n, st, True)
    if not cands:
        api.count("grow_nocand")
        return
    cands.sort(reverse=True)
    pacts = api.pacts or {}
    hostile = bool(api.wars) or any(f not in pacts for f in (api.fronts or {}))
    budget = int(len(comb) * (0.2 if hostile else 0.65)) - sum(len(o["u"]) for o in gro.values())
    pool = []
    for u in comb:
        if u["id"] in inop or u["type"] in ("mil", "art", "eng", "rkt") or u.get("garrison") or u.get("at_sea"): continue
        if u["str"] < 65 or u["rdy"] < 55 or u["mor"] < 45 or u.get("fighting"): continue
        if u["state"] in ("routing", "shaken", "refitting", "assault", "preparing"): continue
        pp = provs.get(u["prov"])
        if pp: pool.append((pp.get("x", 0), pp.get("y0", 0), u))
    tries = 0
    for sc, n, st, need, sea in cands:
        if len(gro) >= maxops or room <= 0 or budget < 4 or tries >= 16: break
        tries += 1
        sp = provs.get(st, {})
        sx = sp.get("x", 0)
        sy = sp.get("y0", 0)
        ds = []
        for (x, y, u) in pool:
            d = (x - sx) ** 2 + (y - sy) ** 2
            if d <= 8100: ds.append((d, u["id"], u))
        ds.sort(key=lambda q: (q[0], q[1]))
        s = 0.0
        ids = []
        far = 0.0
        for d, i, u in ds:
            if s >= need and len(ids) >= 4: break
            if len(ids) >= budget: break
            ids.append(i)
            s += u["str"]
            far = d
        if s < need or len(ids) < 4:
            api.count("grow_short")
            continue
        here = [i for i in ids if byid[i]["prov"] == st]
        away = [i for i in ids if byid[i]["prov"] != st]
        ok = False
        if here and api.cmd("hold " + _csv(here)).startswith("ok"): ok = True
        if away and api.cmd("move %s P%d" % (_csv(away), st)).startswith("ok"): ok = True
        if not ok: continue
        api.count("grow_start")
        gro[str(n)] = {"tgt": n, "st": st, "u": ids, "ph": "g", "t0": t, "s0": s,
                       "lim": 600 if sea or far > 2500 else 360}
        ps = set(ids)
        for i in ids: inop.add(i)
        pool = [q for q in pool if q[2]["id"] not in ps]
        budget -= len(ids)
        room -= 1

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
            # one unit stays behind to hold the people down
            stay = [i for i in ids if byid[i]["prov"] == tgt and byid[i]["type"] not in ("art", "rkt")]
            if stay:
                stay.sort(key=lambda i: byid[i]["str"])
                g = stay[0]
                if api.cmd("garrison %d" % g).startswith("ok"):
                    byid[g]["garrison"] = True
                    inop.discard(g)
                    ids = [i for i in ids if i != g]
                    api.count("op_garrison")
            release(ids)
            del ops[tk]
            continue
        if op["ph"] != "a" and on != foe and on not in wars:
            release(ids)
            del ops[tk]
            continue
        tot = sum(byid[i]["str"] for i in ids)
        if tot < 0.6 * op.get("s0", tot):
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
            ds = _dstr(api, tgt)
            strong = tot >= 2.5 * ds
            go = False
            if not e and waited >= 6 and rdy >= 60 and pr.get("visible"): go = True
            elif tot >= 6.0 * ds and waited >= 18 and rdy >= 70 and p >= 0.75: go = True
            elif bon >= 40 and rdy >= 75 and p >= 0.75 and strong: go = True
            elif waited >= 200:
                if p >= 0.7 and rdy >= 70 and strong: go = True
                else:
                    fails[str(tgt)] = t
                    drop = True
            if go:
                api.count("op_launch")
                mv = [i for i in ids if byid[i]["type"] not in ("art", "rkt")]
                if not mv: mv = ids
                # the guns stay in the staging province, prepared, and shell from there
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
            else:
                # those that stopped short go on while the assault lasts
                lag = [i for i in ids if byid[i]["type"] not in ("art", "rkt") and byid[i]["prov"] != tgt
                       and not byid[i]["path"] and not byid[i].get("fighting")]
                if lag and el >= 12: api.cmd("move %s P%d" % (_csv(lag), tgt))
        if drop:
            release(ids)
            del ops[tk]

def _new_ops(api, ops, comb, byid, cnt, inop, nown):
    provs = api.provs
    t = api.t
    if _full(api, nown + len(ops)): return
    rs = api.stock.get("res", 0)
    # the wider our margin over what is seen, the more fronts at once
    ours = 0.0
    seen = 0.0
    for d in (api.fronts or {}).values():
        ours += _num(d.get("str"))
        seen += _num(d.get("seen_str"))
    mcap = 4
    div = 70
    share = 0.35
    if ours > 2.5 * seen + 2000: mcap = 7; share = 0.5
    if ours > 5.0 * seen + 2000: mcap = 10; share = 0.6
    if rs > 100000: mcap += 3; div = 60
    maxops = max(1 if len(comb) >= 40 else 0, min(mcap, len(comb) // div))
    budget = int(len(comb) * share) - sum(len(o["u"]) for o in ops.values())
    if len(ops) >= maxops or budget <= 10: return
    taken = set(int(k) for k in ops.keys())
    cands = _targets(api, list((api.border or {}).keys()), taken)
    if not cands: return
    pool = [u for u in comb if _free(api, u, inop)]
    tries = 0
    usedp = {}
    for sc, tgt in cands:
        if len(ops) >= maxops or tries >= 16 or len(pool) < 8 or budget < 10: break
        tries += 1
        sts = _stages_for(api, tgt, cnt)
        if not sts: continue
        sp = provs.get(sts[0], {})
        sx = sp.get("x", 0)
        sy = sp.get("y0", 0)
        need = _need(api, tgt)
        ds = []
        for u in pool:
            pp = provs.get(u["prov"])
            if not pp: continue
            d = (pp.get("x", 0) - sx) ** 2 + (pp.get("y0", 0) - sy) ** 2
            if d > 1600: continue
            if u["prov"] == api.capital and cnt.get(api.capital, 0) <= 8: continue
            ds.append((d, u["id"], u))
        ds.sort(key=lambda q: (q[0], q[1]))
        pick = []
        s = 0.0
        lim = min(400, budget)
        loc = dict(usedp)
        for d, i, u in ds:
            if (s >= need and len(pick) >= 8) or len(pick) >= lim: break
            p0 = u["prov"]
            if p0 in api.border and loc.get(p0, 0) + 1 > 0.7 * cnt.get(p0, 0): continue
            loc[p0] = loc.get(p0, 0) + 1
            pick.append(u)
            s += u["str"]
        if s < need or len(pick) < 8:
            api.count("cand_short")
            continue
        ids = [u["id"] for u in pick]
        hv = _heavy(byid, ids)
        f = provs.get(tgt, {}).get("fort", 0) or 0
        # guns alone cannot walk in and take the place
        if hv > 0.85:
            api.count("cand_noinf")
            continue
        easy = s >= 6.0 * _dstr(api, tgt)
        if not easy:
            if f >= 2 and hv < 0.15 and any(k in (api.can_raise or []) for k in ("art", "eng")): continue
            if f >= 3 and hv < 0.25: continue
        if len(sts) > 1 and len(pick) < 10: sts = sts[:1]
        if _pwin(api, tgt, s, 85, 45, hv, len(sts)) < (0.78 if f < 3 else 0.86):
            api.count("cand_lowp")
            continue
        groups = {}
        us = {}
        for k, i in enumerate(ids):
            st = sts[k % len(sts)]
            # whoever stands in a staging province already starts from there
            if byid[i]["prov"] in sts: st = byid[i]["prov"]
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
    if ncomb < 600: return ""
    upp, hl = _frontinfo(api)
    if hl <= 0: return ""
    return " max%d" % max(60, int(0.85 * hl))

def tick(api):
    mem = api.mem
    ops = mem.setdefault("ops", {})
    provs = api.provs
    units = [u for u in api.units if u.get("dom", 0) == 0]
    t = api.t
    if not mem.get("v900"):
        # a new plan: forget the old refusals and the old cooldown on wars of choice
        mem["v900"] = 1
        mem["gfail"] = {}
        mem["ecoskip"] = {}
        mem["fails"] = {}
        mem["foe_cd"] = -1
    if t - mem.get("fw_t", -9999) >= 480:
        mem["fw_t"] = t
        api.cmd("frontweights 4 0.3")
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
    try: _depots(api)
    except Exception: api.count("depot_err")
    try: _economy(api)
    except Exception: api.count("eco_err")
    try: _rails(api)
    except Exception: api.count("rail_err")
    try: _recruit(api, counts, mem.get("armor", False), nown, min(gneed + ngar, 150))
    except Exception: api.count("rec_err")
    if t % 24 < 6:
        try: _diplo(api, nown, rdy)
        except Exception: api.count("dip_err")
        try: _trade(api)
        except Exception: api.count("trade_err")

    inop = set()
    for tk in ops:
        for i in ops[tk]["u"]:
            if i in byid: inop.add(i)
    try: _run_ops(api, ops, byid, inop)
    except Exception: api.count("ops_err")
    comb = [u for u in units if u["type"] != "rec"]

    pe = api.people or {}
    can_expand = _num(pe.get("over")) <= 0 and nown < _num(pe.get("admin"), 999.0) - 1
    if not can_expand: api.count("exp_blocked")
    try: _grow(api, comb, byid, inop, can_expand, nown)
    except Exception:
        api.count("grow_err")
        for o in (mem.get("gro") or {}).values():
            for i in o.get("u", []): inop.add(i)

    # garrisons come first: land that rises was conquered for nothing
    gwant = min(gneed + ngar, max(5, int(len(comb) * 0.4)), 600)
    if ngar < gwant and t % 12 < 6:
        cand = []
        for u in comb:
            if u["id"] in inop or u.get("garrison") or u.get("explore") or u.get("fighting") or u.get("at_sea"): continue
            if u["state"] in ("routing", "assault", "preparing", "refitting", "shaken"): continue
            pri = 0 if u["type"] == "mil" else (3 if u["type"] == "art" else 2)
            if u["prov"] in api.border and u["type"] != "mil": pri += 3
            cand.append((pri, u["id"]))
        cand.sort()
        sel = [i for p, i in cand[:gwant - ngar]]
        if sel and api.cmd("garrison " + _csv(sel)).startswith("ok"):
            api.count("garrison", len(sel))
            for i in sel: byid[i]["garrison"] = True

    if t % 12 < 6 and (mem.get("foe") or api.wars):
        try: _new_ops(api, ops, comb, byid, cnt, inop, nown)
        except Exception: api.count("newop_err")
    if t % 12 < 6:
        try: _refit(api, inop)
        except Exception: api.count("refit_err")

    recpost = mem.setdefault("recpost", {})
    for k in list(recpost.keys()):
        if int(k) not in byid or str(recpost[k]) not in ops: del recpost[k]
    covered = set(recpost.values())
    needs = [ops[k]["tgt"] for k in ops if ops[k]["tgt"] not in covered]
    nexplore = sum(1 for u in units if u["type"] == "rec" and u.get("explore"))
    xt = mem.setdefault("xt", {})
    fr = []
    for u in units:
        if u.get("at_sea"):
            if not u["path"] and u["id"] not in inop:
                api.cmd("move %d P%d" % (u["id"], api.capital))
            continue
        if u["type"] == "rec":
            key = str(u["id"])
            if key in recpost or u["state"] == "routing": continue
            home = provs.get(u["prov"], {}).get("owner") == "me"
            tired = u["rdy"] < 50 or u["mor"] < 50 or u["str"] < 60
            if tired and not home:
                # turn back while there is still strength for the way home
                if u.get("explore") or not u["path"]:
                    if api.cmd("move %d P%d" % (u["id"], api.capital)).startswith("ok"):
                        api.count("scout_home")
                    if u.get("explore"): nexplore -= 1
                continue
            if needs and not (u.get("explore") and nexplore <= 2 and api.unexplored):
                tgt = needs.pop(0)
                if u.get("explore"): nexplore -= 1
                api.cmd("move %d P%d" % (u["id"], ops[str(tgt)]["stage"]))
                recpost[key] = tgt
                continue
            if u["path"] or u.get("explore") or u.get("front"): continue
            # rested scouts only, and never the whole lot at once
            if u["rdy"] < 90 or u["str"] < 80 or nexplore >= 4: continue
            if api.unexplored and t - xt.get(key, -999) >= 48:
                xt[key] = t
                api.cmd("explore %d" % u["id"])
                nexplore += 1
            continue
        if u["id"] in inop or u.get("garrison"): continue
        if u["path"] or u.get("plan", -1) != -1: continue
        if u.get("explore"): continue
        # the old expand order stood idle; those units join the common pool
        if u.get("front") and not u.get("expand"): continue
        if u["state"] in ("routing", "assault", "preparing", "refitting"): continue
        fr.append(u["id"])
    if fr:
        sfx = _frontmax(api, len(comb))
        r = api.cmd("front " + _csv(fr) + sfx)
        if sfx and not r.startswith("ok"):
            api.count("frontmax_fail")
            api.cmd("front " + _csv(fr))
    if len(xt) > 200:
        for k in list(xt.keys()):
            if int(k) not in byid: del xt[k]
```
