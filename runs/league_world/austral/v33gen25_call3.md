The economy, pacts and research work, so I keep them. What blocked us: no war of choice may start while over 35% of units are old models, and target strength counted the stacks of pact partners next door, so Kongo's last province (60 units, pact ending t6222) looked too big to assault. Changes: refit three times faster, accept more old units before a war, ignore pact partners' troops in the estimate, allow larger stacks per staging province, and spend idle manpower on bigger recruit batches. Kongo should be picked first, then Abyssinia once we clearly outweigh what it shows; its pact runs out and is not renewed. Maghreb and the rest stay under pact. Conquest still stops at 0.35 overreach or after losing six provinces. Later ages get larger garrisons and earlier fertiliser.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

TDF = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}
HEAVY = ("art", "eng", "arm", "hvt", "rkt")
AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
ORDER = ["iron_working", "siege_engines", "roads", "irrigation", "horse_riding",
         "crop_rotation", "pikes_crossbows", "trebuchet", "galleys", "sailing", "stirrup",
         "gunpowder", "banking", "matchlock", "navigation", "masonry", "hillmen", "castles",
         "grenadiers", "dragoons",
         "steam_power", "rifling", "steel_guns", "railways", "sanitation", "vaccination",
         "public_schooling", "field_engineering",
         "fertiliser", "machine_guns", "heavy_artillery", "combustion", "tanks", "anti_tank_guns",
         "green_revolution", "assault_rifles", "rocket_artillery", "mechanisation", "heavy_armour",
         "antibiotics", "flight", "composite_armour", "jet_engines", "bombers", "rocketry",
         "guided_weapons", "satellites"]
RANK = {}
for _i in range(len(ORDER)):
    RANK[ORDER[_i]] = _i
UPG = ["farming", "industry", "conscription", "art.weapons", "inf.weapons", "inf.protection", "refining",
       "medicine", "art.protection", "logistics", "discipline", "drill", "staffwork", "art.mobility",
       "inf.mobility", "fieldworks", "mining", "drilling", "arm.weapons", "rkt.weapons",
       "mil.protection", "mec.protection", "arm.protection", "hvt.weapons",
       "hvt.protection", "grn.weapons", "grn.protection", "mec.weapons", "rkt.protection",
       "cav.weapons", "cav.protection", "mtn.weapons", "mtn.protection", "eng.protection"]

def _num(v, d=0.0):
    try: return float(v)
    except Exception: return d

def _csv(ids):
    return ",".join(str(i) for i in ids)

def _ai(api):
    return AGES.index(api.age) if api.age in AGES else 0

def _keep(api, k):
    # what we hold back of each good; the rest is sold
    late = _ai(api) >= 3
    if k == "coal":
        if late: return 800
        return 700 if api.stock.get("res", 0) > 10000 else 250
    if k == "rare": return 800 if late else 60
    if k == "rubber": return 600 if late else 60
    if k == "oil": return 1500 if late else 80
    return 1e12

def _extra_income(api):
    # what the daily surplus of our deposits fetches on the open market
    s = 0.0
    mk = api.market or {}
    ib = api.income_by or {}
    for k in ("rare", "rubber", "coal", "oil"):
        inc = _num(ib.get(k))
        if inc > 0: s += inc * _num((mk.get(k) or {}).get("sell_price")) * 0.8
    return s

def _afford(api, typ, n=1, extra=15, mp=None):
    c = api.unit_costs.get(typ)
    if not c: return False
    st = api.stock
    if mp is None: mp = api.mp
    if st.get("res", 0) < c.get("res", 0) * n + extra: return False
    if mp < c.get("mp", 0) * n + 5: return False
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
            if _num(tr.get("gate")) > 0: continue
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
            inc = max(1.0, _num(api.income) + _extra_income(api))
            if res < pick[1] + 50 and pick[1] - res > 40 * inc:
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

    def choose(area, want, tag):
        if pol.get(area) != want and want in (cc.get(area) or []):
            if api.cmd("policy %s %s" % (area, want)).startswith("ok"): api.count(tag)

    # our land is nearly empty: people first
    if "equality" in (cc.get("family") or []): choose("family", "equality", "pol_eq")
    elif pol.get("family") == "custom": choose("family", "natalist", "pol_natal")
    choose("borders", "open", "pol_open")
    if "sanitation" not in (api.known or []): choose("settle", "rural", "pol_rural")
    if api.mp < 400 and pol.get("service") == "standard": choose("service", "mass", "pol_mass")
    elif api.mp > 6000 and pol.get("service") == "mass": choose("service", "standard", "pol_std")
    if api.income > 80: choose("health", "public", "pol_health")
    # one garrison unit holds a province until the age of nations: press integration before it
    loose = _num(pe.get("provinces")) - _num(pe.get("integrated"))
    if _ai(api) < 3 and api.year < 1700:
        if loose >= 4: choose("rule", "assimilate", "pol_assim")
    elif pol.get("rule") == "assimilate": choose("rule", "direct", "pol_direct")

def _market(api):
    if api.t % 24 >= 6 or not api.met: return
    mk = api.market or {}
    st = api.stock
    res = st.get("res", 0)
    save = api.mem.get("save", 0)
    # goods that no use exists for in this age become res
    if res < 30000:
        for k in ("rare", "rubber", "coal", "oil"):
            over = st.get(k, 0) - _keep(api, k)
            if over < 10: continue
            price = _num((mk.get(k) or {}).get("sell_price"))
            if price < 1.4: continue
            if price < 2.5 and res > 3000 and over < 3000: continue
            n = int(min(over, max(250, over * 0.4)))
            r = api.cmd("sell %s %d" % (k, n))
            if r.startswith("ok"): api.count("mk_sell_" + k)
            else: api.count("mk_sell_ref")
    ai = _ai(api)
    big = 1 if res < 50000 else (4 if res < 200000 else 12)
    coalw = 600 if res > 10000 else 200
    wants = [("steel", (500 if ai == 0 else 1500) * big, 0), ("coal", coalw * big, 0),
             ("oil", 500 * big, 4), ("rare", 150 * big, 3), ("rubber", 100 * big, 3)]
    for k, want, minage in wants:
        if ai < minage: continue
        have = st.get(k, 0)
        m = mk.get(k) or {}
        avail = _num(m.get("stock"))
        price = _num(m.get("buy_price"), 99.0)
        floor = (1200 if price < 7 else 4000) + save
        if res <= floor or have >= want or avail < 10 or price > 15: continue
        n = int(min(want - have, avail * 0.9, (res - floor) * 0.3 / max(price * 1.3, 1.0)))
        if n < 5: continue
        r = api.cmd("buy %s %d" % (k, n))
        if r.startswith("ok"):
            api.count("mk_buy_" + k)
            res -= n * price * 1.2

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
    if res > 3000: lim = 4
    if res > 5000: maxw = 16
    if res > 8000: lim = 8
    if res > 20000: maxw = 30; lim = 14
    if res > 50000: maxw = 50; lim = 20
    if res > 100000: maxw = 80; lim = 40
    if res > 300000: maxw = 150; lim = 60
    if len(works) >= maxw: return
    reserve = 500.0 + api.mem.get("save", 0)
    if api.income < 0: reserve += 1500.0
    bord = api.border or {}
    if res > 60000: bord = {}
    # idle money buys a first level where people are fewer: it widens the markets around it
    thin = res > 12000 and api.income > 10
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
        ppl = _num((api.provs.get(pid) or {}).get("people"), 1e9)
        # a level needs 50 thousand people to work it
        hands = ppl >= 45 * lvl
        if hands and lvl <= cap and lvl <= 6:
            if skip.get("d%d" % pid, -1) > api.t or p.get("dev_cost") is None: continue
            gain = (base * 0.3 + 0.8) * agg - 0.12 * (lvl * lvl - d * d)
            cost = 50.0 * lvl + 24 * lvl
            if gain > 0: cands.append((gain / cost, "develop", pid, 50 * lvl, 8 * lvl, 0))
        elif thin and lvl == 1 and ppl >= 14 and skip.get("d%d" % pid, -1) <= api.t:
            cands.append((0.0005 + base * 0.00005 + ppl * 0.00001, "develop", pid, 50, 8, 0))
        elif inf < 3 and ((hands and (city or d >= 1)) or res > 60000):
            if skip.get("b%d" % pid, -1) > api.t or p.get("infra_cost") is None: continue
            il = int(inf) + 1
            gain = (base * 0.3 + 0.8) * agg * 0.8
            cost = 60.0 * il
            cands.append((gain / cost * 0.7, "build", pid, 30 * il, 0, 6 * il))
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or pid in seen or pid in busy or pid in bord or not p.get("supplied"): continue
        ppl = _num(p.get("people"))
        if ppl >= 45 and not p.get("harsh"):
            if skip.get("d%d" % pid, -1) <= api.t:
                cands.append(((_num(p.get("y")) * 0.3 + 0.6) / 74.0, "develop", pid, 50, 8, 0))
        elif thin and ppl >= 14 and not p.get("harsh") and skip.get("d%d" % pid, -1) <= api.t:
            cands.append((0.0005 + _num(p.get("y")) * 0.00005 + ppl * 0.00001, "develop", pid, 50, 8, 0))
        elif res > 30000 and skip.get("b%d" % pid, -1) <= api.t:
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
    if api.t % 48 >= 6 or api.t < 2000: return
    res = api.stock.get("res", 0)
    if res < 8000: return
    known = api.known or []
    kind = "rail" if "railways" in known else ("road" if "roads" in known else None)
    if kind == "rail" and api.stock.get("steel", 0) < 300: kind = "road" if "roads" in known else None
    if not kind: return
    deps = [p for p, d in (api.depots or {}).items() if (d.get("opens_in") or 0) <= 0]
    bord = list((api.border or {}).keys())
    if not deps or not bord: return
    for _ in range(2 if res > 15000 else 1):
        i = api.mem.get("rl_i", 0)
        api.mem["rl_i"] = i + 1
        b = bord[i % len(bord)]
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
    # what the land can feed: the line and its reserve, and a share for every province
    res = api.stock.get("res", 0)
    loose = 40 * nown + 300
    upp, hl = _frontinfo(api)
    if hl <= 0: return loose
    cap = 1.8 * hl * max(1, len(api.border or {})) + 20 * nown + 300
    if api.wars or api.mem.get("foe"): cap *= 1.4
    if res < 20000: cap = min(cap, loose)
    return int(cap)

def _shed(api, nown, inop):
    # an army far beyond what the land feeds starves as a whole: send its spent part home
    if api.t % 48 >= 6 or api.t < 3000: return
    n = len(api.units)
    cap = _armycap(api, nown)
    if n < 1.6 * cap or n < 1500: return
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
    xin = _extra_income(api)
    if len(api.units) > 0 and api.income + xin < 2 and res < 3000: return
    if len(api.units) > _armycap(api, nown):
        api.count("rec_size_cap")
        return
    if mem.get("rec_blk", -1) > api.t: return
    atwar = bool(api.wars) or bool(mem.get("foe"))
    b = api.budget or {}
    gross = _num(b.get("income")) + xin
    upk = _num(b.get("upkeep_units")) + _num(b.get("upkeep_works")) + _num(b.get("upkeep_in_training"))
    us = upk / max(gross, 1.0)
    nat = b.get("net_after_training")
    nat = _num(nat if nat is not None else api.income) + xin
    ucap = 0.7 if atwar else 0.57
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
    extra = 150 + (0.4 if atwar else 1.0) * save
    n = 3
    if res > 800: n = 5
    if res > 2500: n = 8
    if res > 6000: n = 14
    if res > 15000: n = 24
    if res > 40000: n = 40
    if res > 80000: n = 60
    # idle men and money together: raise bigger batches
    if api.mp > 2500 and res > 2500: n = max(n, 30)
    cities = _rcities(api)
    ci = mem.get("ci", 0)
    fails = 0
    ntot = len(api.units)
    # the pool also replaces losses: leave a little in it while we fight
    mpl = _num(api.mp) - (25 if atwar else 0)
    lean = _ai(api) < 3 and api.mp < 1500 and res > 3000 and "art" in (api.can_raise or [])
    for _ in range(n):
        nrec = counts.get("rec", 0)
        ncomb = ntot - nrec
        if nrec < 3 or (nrec < 10 and nrec * 60 < ncomb):
            typ = "rec"
        elif gneed > 0 and counts.get("mil", 0) < gneed:
            typ = "mil"
        else:
            k = pend % 10
            if lean:
                # men are scarce and money is not: guns hit hardest for each man
                typ = "inf"
                if k not in (1, 5, 9) and counts.get("art", 0) < 0.45 * ncomb: typ = _pick(api, ["art"])
            elif armor_seen and k in (3, 8): typ = _pick(api, ["atg", "art"])
            elif k in (2, 6): typ = _pick(api, ["rkt", "art"])
            elif k == 9: typ = _pick(api, ["hvt", "arm", "art"])
            elif k in (4, 7): typ = _pick(api, ["mec", "grn", "mtn"])
            elif k == 5: typ = _pick(api, ["arm", "inf"])
            elif k == 0: typ = _pick(api, ["arm", "mot", "cav"])
            else: typ = "inf"
        if not _afford(api, typ, 1, extra, mpl):
            if typ != "mil" and _steel_short(api) and _afford(api, "mil", 1, extra, mpl): typ = "mil"
            else: break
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
        mpl -= _num((api.unit_costs.get(typ) or {}).get("mp"))
        counts[typ] = counts.get(typ, 0) + 1
        ntot += 1
        api.count("rec_" + typ)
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

def _refit_halt(api, inop):
    # old units that keep marching behind the line never get their new arms: stop some of them
    if not api.old_units or api.mem.get("rf_blk", -1) > api.t: return
    if api.stock.get("res", 0) < 2000 + api.mem.get("save", 0): return
    ids = []
    for u in api.units:
        if len(ids) >= 80: break
        if not u.get("old") or u["id"] in inop or u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if not u.get("path") or u.get("fighting") or u["type"] == "rec" or u.get("garrison"): continue
        if u.get("state") in ("assault", "defending", "routing", "shaken", "pinned"): continue
        if _norefit(api, u["type"]): continue
        p = api.provs.get(u["prov"]) or {}
        if p.get("owner") != "me" or not p.get("supplied"): continue
        ids.append(u["id"])
    if ids and api.cmd("hold " + _csv(ids)).startswith("ok"):
        api.count("refit_halt", len(ids))
        for i in ids: inop.add(i)

def _refit(api, inop):
    if not api.old_units or api.mem.get("rf_blk", -1) > api.t: return
    res = api.stock.get("res", 0)
    if res < 600 + api.mem.get("save", 0): return
    lim = 15
    if res > 2000: lim = 60
    if res > 3500: lim = 120
    if res > 20000: lim = 250
    done = 0
    skip = set()
    for u in api.units:
        if done >= lim: break
        if not u.get("old") or u["id"] in inop or u.get("dom", 0) != 0: continue
        if not u.get("can_refit") or u.get("path") or u["type"] in skip: continue
        if u.get("state") in ("moving", "assault", "defending", "routing"): continue
        if _norefit(api, u["type"]): continue
        c = api.refit_cost.get(u["type"]) or {}
        if api.stock.get("res", 0) < c.get("res", 0) + 400: break
        if any(c.get(k, 0) and api.stock.get(k, 0) < c.get(k, 0) + 30 for k in ("steel", "oil", "rare")):
            skip.add(u["type"])
            continue
        r = api.cmd("refit %d" % u["id"])
        if r.startswith("ok"):
            done += 1
            inop.add(u["id"])
        elif "need" in r:
            api.mem["rf_blk"] = api.t + 36
            api.count("refit_block")
            return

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
    if res > 2500 and len(deps) < 3: over = True
    if res > 8000 and len(deps) < 6: over = True
    if res > 40000 and len(deps) < 10: over = True
    pe = api.people or {}
    if res > 1200 and _num(pe.get("load"), _num(pe.get("provinces"))) >= _num(pe.get("admin"), 999.0) - 10:
        over = True
        api.count("depot_admin")
    # each depot adds 10 to what we administer, up to 100% of the age's own number
    maxd = (14, 14, 17, 23, 30, 36, 36)[_ai(api)]
    if not over or len(deps) >= maxd or res < 500 + mem.get("save", 0): return
    provs = api.provs
    near = set((api.border or {}).keys())
    for _ in range(2):
        for b in list(near):
            for n in provs.get(b, {}).get("nbrs", []): near.add(n)
    dxy = []
    for p in deps:
        pp = provs.get(p)
        if pp: dxy.append((pp.get("x", 0), pp.get("y0", 0)))
    best = None
    bs = -1e9
    mind = 20 if len(deps) < 6 else (14 if len(deps) < 14 else 9)
    for pid, p in provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or pid in deps or pid in near: continue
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
    if k == "mp": return 6.0 if api.mp < 300 else 2.0
    have = api.stock.get(k, 0)
    if k == "steel":
        if have < 500: return 8.0
        if have < 2000: return 4.0
        return 1.0
    sp = _num(((api.market or {}).get(k) or {}).get("sell_price"))
    if have > _keep(api, k) and sp > 0: return sp
    if have < 150: return max(4.0, sp)
    if have < 500: return max(1.5, sp)
    return max(0.3, sp)

def _foe(api, nown, rdy, ncomb, army):
    # a war of choice: clear superiority, a rested army, and dropped as soon as it goes wrong
    mem = api.mem
    t = api.t
    foe = mem.get("foe")
    fr = api.fronts or {}
    pacts = api.pacts or {}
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
        if nown > mem.get("foe_hi", n0):
            mem["foe_hi"] = nown
            mem["foe_g"] = t
        hi = mem.get("foe_hi", n0)
        bad = nown <= hi - 6
        stale = t - mem.get("foe_g", mem.get("foe_t", t)) > 1800
        over = _num((api.people or {}).get("over")) > 0.35
        gone = foe not in fr
        if gone or bad or stale or over:
            api.count("foe_bad" if bad else ("foe_gone" if gone else "foe_end"))
            mem["foe"] = None
            mem["foe_cd"] = t + (3500 if bad else (150 if gone else 1000))
            return None
        return foe
    if api.year < 400 or t < mem.get("foe_cd", -1) or t > 55500: return None
    ai = _ai(api)
    purse = (1500, 2000, 4000, 8000, 12000, 15000, 15000)[ai]
    if api.stock.get("res", 0) < purse or rdy < 62: return None
    # a war already running may be taken up as the war of choice, but no second one
    if api.wars and not any(w in fr for w in api.wars): return None
    if api.income + _extra_income(api) < 40: return None
    if ncomb < 400: return None
    olds = 0
    for u in api.units:
        if u.get("old") and not _norefit(api, u["type"]): olds += 1
    oldsh = olds / float(max(1, len(api.units)))
    if oldsh > 0.6: return None
    pe = api.people or {}
    if _num(pe.get("over")) > 0.15: return None
    seen = {}
    for pid, e in api.enemy.items():
        f = api.owner_name.get(pid)
        if f: seen[f] = seen.get(f, 0.0) + _num(e.get("str")) * (1.0 if e.get("exact") else 1.3)
    best = None
    # with many old models only a far weaker neighbour is worth a war
    bs = 1.8 if oldsh < 0.3 else 3.0
    for f, d in fr.items():
        if api.wars and f not in api.wars: continue
        p = pacts.get(f)
        if p and (p.get("ends") is None or p.get("ends") - t > 1500): continue
        ts = max(_num(d.get("seen_str")), seen.get(f, 0.0))
        land = _num(((api.powers or {}).get(f) or {}).get("land"))
        if land > 1.4 * nown: continue
        others = 0.0
        for g, d2 in fr.items():
            if g != f: others += _num(d2.get("seen_str"))
        ms = min(army * 0.7, max(_num(d.get("str")), army - 0.7 * others))
        if ms < 15000: continue
        r = ms / (ts + 3000.0)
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

def _diplo(api, nown, rdy, ncomb, army):
    mem = api.mem
    pacts = api.pacts or {}
    wars = api.wars or []
    foe = _foe(api, nown, rdy, ncomb, army)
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
        if api.mp < 300 and res > 6000 + api.mem.get("save", 0) and sent < 2:
            # money is idle and men are short
            q = "600 res for 100 mp"
            tag = "buy_mp"
        elif needoil and (sent % 2 == 0 or st.get("steel", 0) >= swant):
            q = "3000 res for 400 oil" if res > 50000 else "500 res for 100 oil"
            tag = "buy_oil"
        elif res > 3000 + api.mem.get("save", 0) and st.get("steel", 0) < swant and (ai >= 1 or res > 15000):
            if res > 200000: q = "8000 res for 500 steel"
            elif res > 50000: q = "3000 res for 300 steel"
            elif res > 10000: q = "800 res for 100 steel"
            else: q = "400 res for 60 steel"
            tag = "buy_steel"
        elif ai < 3 and st.get("steel", 0) < 400:
            # goods we have no use for yet, against steel for the medieval discoveries
            for k in ("coal", "rare", "rubber"):
                if st.get(k, 0) > _keep(api, k) + 60:
                    q = "60 %s for 60 steel" % k
                    tag = "swap_offer"
                    break
        if not q: break
        r = api.cmd("offer %s trade %s" % (f, q))
        if r.startswith("ok"): api.count(tag)
        sent += 1

def _dstr(api, tgt):
    e = api.enemy.get(tgt)
    d = 0.0
    if e: d = e["str"] * (1.0 if e.get("exact") else 1.4)
    pacts = api.pacts or {}
    for n in api.provs.get(tgt, {}).get("nbrs", []):
        e2 = api.enemy.get(n)
        if e2 and api.provs.get(n, {}).get("owner") == "enemy":
            # troops of a pact partner next door take no part
            if api.owner_name.get(n) in pacts: continue
            d += 0.15 * e2["str"]
    return d

def _need(api, tgt):
    pr = api.provs.get(tgt, {})
    f = pr.get("fort", 0) or 0
    return _dstr(api, tgt) * 2.4 * TDF.get(pr.get("terrain"), 1.0) * (1 + 0.2 * f) * (1.1 if pr.get("city") else 1.0) + 700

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
            if fails.get(str(n), -9999) > api.t - 480: continue
            if (pr.get("fort", 0) or 0) >= 2 and not hvok: continue
            sc = _need(api, n) - (pr.get("y", 0) or 0) * 8
            sc -= (pr.get("steel", 0) or 0) * 60 + (pr.get("oil", 0) or 0) * 30
            sc -= min(400.0, _num(pr.get("people")) * 2)
            if pr.get("city"): sc -= 60
            if pr.get("harsh"): sc += 200
            if n in caps: sc -= 1500
            if n in (api.enemy_depots or {}): sc -= 800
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
    if u["str"] < 80 or u["mor"] < 60 or u["rdy"] < 60: return False
    return u["state"] not in ("routing", "shaken", "refitting", "assault", "preparing")

def _heavy(byid, ids):
    if not ids: return 0.0
    return sum(1 for i in ids if byid[i]["type"] in HEAVY) / float(len(ids))

def _worth(p):
    v = (p.get("y", 0) or 0) + 0.5 * (p.get("mp", 0) or 0) + 5 * (p.get("steel", 0) or 0)
    v += 4 * ((p.get("oil", 0) or 0) + (p.get("rare", 0) or 0) + (p.get("coal", 0) or 0) + (p.get("rubber", 0) or 0))
    v += min(20.0, _num(p.get("people")) / 10.0)
    return v + (5 if p.get("city") else 0)

def _locals(p):
    v = p.get("locals")
    if v is None: return 280.0
    v = _num(v)
    # shown as strength points; a tiny figure would be units' worth
    if 0 < v < 12: v = v * 100.0
    return v

def _claims(api, comb, byid, cnt, inop, room):
    # parties under direct orders that gather next to a free province and take it
    mem = api.mem
    t = api.t
    provs = api.provs
    cl = mem.setdefault("cl", {})
    cf = mem.setdefault("clf", {})
    for k in list(cl.keys()):
        c = cl[k]
        tgt = int(k)
        ids = [i for i in c["u"] if i in byid and byid[i]["str"] >= 35
               and byid[i]["state"] not in ("routing", "shaken")]
        c["u"] = ids
        ow = (provs.get(tgt) or {}).get("owner")
        if ow == "me":
            api.count("claim_taken")
            del cl[k]
            continue
        tot = sum(byid[i]["str"] for i in ids)
        lost = c["ph"] == "g" and (provs.get(c["st"]) or {}).get("owner") != "me"
        if not ids or ow == "enemy" or lost or tot < 0.45 * c["s0"] or t - c["t"] > 480:
            api.count("claim_failed")
            cf[k] = t
            back = [i for i in ids if byid[i]["state"] != "routing"]
            if back: api.cmd("front " + _csv(back))
            del cl[k]
            continue
        for i in ids: inop.add(i)
        if c["ph"] == "g":
            at = [i for i in ids if byid[i]["prov"] == c["st"] and not byid[i]["path"]]
            lag = [i for i in ids if byid[i]["prov"] != c["st"] and not byid[i]["path"]]
            if len(at) >= 0.85 * len(ids) or (t - c["t"] > 120 and len(at) >= 0.6 * len(ids)):
                r = api.cmd("move %s P%d" % (_csv(at), tgt))
                if r.startswith("ok"):
                    ats = set(at)
                    for i in ids:
                        if i not in ats: inop.discard(i)
                    c["u"] = at
                    c["s0"] = sum(byid[i]["str"] for i in at)
                    c["ph"] = "a"
                    c["mv"] = t
                else:
                    api.count("claim_refused")
                    cf[k] = t
                    for i in ids: inop.discard(i)
                    del cl[k]
            elif lag:
                api.cmd("move %s P%d" % (_csv(lag), c["st"]))
        else:
            idle = [i for i in ids if not byid[i]["path"] and byid[i]["prov"] != tgt]
            if idle and t - c.get("mv", -99) >= 24:
                c["mv"] = t
                api.cmd("move %s P%d" % (_csv(idle), tgt))
    if t % 12 >= 6: return
    room -= len(cl)
    war = bool(api.wars) or bool(mem.get("foe"))
    maxc = 4 if war else 10
    if room <= 0 or len(cl) >= maxc: return
    lst = []
    seen = set()
    for b in (api.neutral_border or []):
        for n in (provs.get(b) or {}).get("nbrs", []):
            if n in seen: continue
            seen.add(n)
            if str(n) in cl or cf.get(str(n), -99999) > t - 900: continue
            p = provs.get(n)
            if not p or p.get("owner") != "neutral" or n in api.enemy: continue
            L = _locals(p)
            sc = _worth(p) - L / 60.0 - (6 if p.get("harsh") else 0)
            own = 0
            for m in p.get("nbrs", []):
                if (provs.get(m) or {}).get("owner") == "me": own += 1
            lst.append((sc + own, n, L))
    if not lst:
        api.count("claim_none")
        return
    lst.sort(reverse=True)
    pool = []
    nfit = 0
    for u in comb:
        if u["type"] == "mil": continue
        nfit += 1
        if u["id"] in inop or u.get("garrison") or u.get("explore") or u.get("at_sea"): continue
        if u["path"] or u.get("fighting") or u["str"] < 70 or u["rdy"] < 60 or u["mor"] < 45: continue
        if u["state"] in ("routing", "shaken", "refitting", "assault", "preparing"): continue
        pool.append(u)
    used = 0
    for k in cl: used += len(cl[k]["u"])
    budget = int(nfit * (0.2 if war else 0.8)) - used
    for sc, n, L in lst:
        if room <= 0 or len(cl) >= maxc or budget < 5 or len(pool) < 5: break
        p = provs[n]
        want = int(L * 2.6 * TDF.get(p.get("terrain"), 1.0) / 100.0) + 3
        want = min(45, max(5, want))
        if want > budget: continue
        sts = _stages_for(api, n, cnt)
        if not sts: continue
        st = sts[0]
        sp = provs.get(st, {})
        x = sp.get("x", 0)
        y = sp.get("y0", 0)
        ds = []
        for u in pool:
            q = provs.get(u["prov"])
            if not q: continue
            d = (q.get("x", 0) - x) ** 2 + (q.get("y0", 0) - y) ** 2
            if d <= 3600: ds.append((d, u["id"]))
        if len(ds) < want: continue
        ds.sort()
        ids = [i for d, i in ds[:want]]
        away = [i for i in ids if byid[i]["prov"] != st]
        here = [i for i in ids if byid[i]["prov"] == st]
        ok = True
        if here and not api.cmd("hold " + _csv(here)).startswith("ok"): ok = False
        if away and not api.cmd("move %s P%d" % (_csv(away), st)).startswith("ok"): ok = False
        if not ok:
            cf[str(n)] = t
            api.count("claim_refused")
            continue
        cl[str(n)] = {"u": ids, "st": st, "t": t, "ph": "g", "s0": sum(byid[i]["str"] for i in ids)}
        api.count("claim_start")
        s = set(ids)
        for i in ids: inop.add(i)
        pool = [u for u in pool if u["id"] not in s]
        budget -= len(ids)
        room -= 1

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
    lst = []
    for pid, z in (api.overseas or {}).items():
        if str(pid) in lands or str(pid) in mem.get("cl", {}): continue
        if lfail.get(str(pid), -99999) > t - 2400: continue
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
        want = min(40, max(8, int(_locals(p) * 4 / 100.0) + 2))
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
    # the check-ins come by themselves; call only when the realm is breaking
    mem = api.mem
    t = api.t
    pk = max(mem.get("peak", 0), nown)
    mem["peak"] = pk
    if api.calls_left <= 0 or t - mem.get("lastcall", -99999) < 3000: return
    if pk >= 40 and nown < 0.65 * mem.get("loss_lvl", 1.0) * pk:
        mem["loss_lvl"] = nown / float(pk)
        why = "Austral lost ground. Year %d: %d provinces (peak %d), age %s, income %.0f, res %d, units %d, foe %s, wars %s." % (
            api.year, nown, pk, api.age, api.income, api.res, len(api.units), mem.get("foe"),
            ",".join(api.wars or [])[:80])
        if api.call_home(why):
            mem["lastcall"] = t
            api.count("call_home")

def _stay_back(api, typ):
    # guns stay in the staging province only if they reach the next key point from there
    if typ not in ("art", "rkt"): return False
    return _num(((api.stats or {}).get(typ) or {}).get("range")) >= 6.0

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
            release(ids)
            del ops[tk]
            continue
        if op["ph"] != "a" and on != foe and on not in wars:
            release(ids)
            del ops[tk]
            continue
        tot = sum(byid[i]["str"] for i in ids)
        if tot < 0.65 * op.get("s0", tot):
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
            strong = tot >= 2.0 * _dstr(api, tgt)
            go = False
            if not e and waited >= 12 and rdy >= 65 and pr.get("visible"): go = True
            elif bon >= 40 and rdy >= 78 and p >= 0.78 and strong: go = True
            elif waited >= 160:
                if p >= 0.75 and rdy >= 70 and strong: go = True
                else:
                    fails[str(tgt)] = t
                    drop = True
            if go:
                api.count("op_launch")
                mv = [i for i in ids if not _stay_back(api, byid[i]["type"])]
                if not mv: mv = ids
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
    mcap = 6
    div = 70
    share = 0.6
    if rs > 10000: mcap = 8
    if rs > 100000: mcap = 10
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
        if len(ops) >= maxops or tries >= 14 or len(pool) < 8 or budget < 10: break
        tries += 1
        sts = _stages_for(api, tgt, cnt)
        if not sts: continue
        sp = provs.get(sts[0], {})
        sx = sp.get("x", 0)
        sy = sp.get("y0", 0)
        need = _need(api, tgt)
        # an assaulting unit burns 0.5 supplies an hour: far more than this empties the stage at once
        lim = min(120 * len(sts), budget)
        if need > lim * 100:
            api.count("cand_toobig")
            continue
        ds = []
        for u in pool:
            pp = provs.get(u["prov"])
            if not pp: continue
            d = (pp.get("x", 0) - sx) ** 2 + (pp.get("y0", 0) - sy) ** 2
            if d > 2500: continue
            if u["prov"] == api.capital and cnt.get(api.capital, 0) <= 8: continue
            ds.append((d, u["id"], u))
        ds.sort(key=lambda q: (q[0], q[1]))
        pick = []
        s = 0.0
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
    army = 0.0
    ngar = 0
    for u in units:
        byid[u["id"]] = u
        counts[u["type"]] = counts.get(u["type"], 0) + 1
        rsum += u["rdy"]
        if u.get("garrison"): ngar += 1
        if u["type"] != "rec":
            cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
            if u["type"] != "mil": army += u["str"]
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
    comb = [u for u in units if u["type"] != "rec"]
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
    try: _recruit(api, counts, mem.get("armor", False), nown, max(0, min(gneed, 60)))
    except Exception: api.count("rec_err")
    if t % 24 < 6:
        try: _diplo(api, nown, rdy, len(comb), army)
        except Exception: api.count("dip_err")
        try: _trade(api)
        except Exception: api.count("trade_err")
        try: _call(api, nown)
        except Exception: api.count("call_err")

    pe = api.people or {}
    load = max(float(nown), _num(pe.get("load")))
    room = int(_num(pe.get("admin"), 80.0) - 4 - load)
    can_expand = _num(pe.get("over")) <= 0 and room > 0
    if not can_expand: api.count("exp_blocked")

    inop = set()
    for tk in ops:
        for i in ops[tk]["u"]:
            if i in byid: inop.add(i)
    for k in mem.get("lands", {}):
        for i in mem["lands"][k]["u"]: inop.add(i)
    try: _run_ops(api, ops, byid, inop)
    except Exception: api.count("ops_err")
    try: _claims(api, comb, byid, cnt, inop, room if can_expand else 0)
    except Exception: api.count("claim_err")
    try: _landings(api, comb, byid, cnt, inop, can_expand and not api.wars)
    except Exception: api.count("land_err")
    if t % 12 < 6 and (mem.get("foe") or api.wars):
        try: _new_ops(api, ops, comb, byid, cnt, inop)
        except Exception: api.count("newop_err")
    if t % 12 < 6:
        try: _refit(api, inop)
        except Exception: api.count("refit_err")
    else:
        try: _refit_halt(api, inop)
        except Exception: api.count("halt_err")

    # in the age of nations a foreign province needs more than one unit
    gwant = min(gneed + ngar, max(5, int(len(comb) * 0.25)), 250 if _ai(api) < 3 else 800)
    if ngar < gwant and t % 24 < 6:
        cand = []
        for u in comb:
            if u["id"] in inop or u.get("garrison") or u.get("explore") or u.get("fighting"): continue
            if u["state"] in ("routing", "assault", "preparing", "refitting", "shaken"): continue
            pri = 0 if u["type"] == "mil" else (4 if u["type"] == "art" else 2)
            if u["prov"] in api.border and u["type"] != "mil": pri += 3
            cand.append((pri, u["id"]))
        cand.sort()
        sel = [i for p, i in cand[:gwant - ngar]]
        if sel and api.cmd("garrison " + _csv(sel)).startswith("ok"):
            api.count("garrison", len(sel))
            for i in sel: byid[i]["garrison"] = True

    recpost = mem.setdefault("recpost", {})
    for k in list(recpost.keys()):
        if int(k) not in byid or str(recpost[k]) not in ops: del recpost[k]
    covered = set(recpost.values())
    needs = [ops[k]["tgt"] for k in ops if ops[k]["tgt"] not in covered]
    nexplore = sum(1 for u in units if u["type"] == "rec" and u.get("explore"))
    nfront = sum(1 for u in comb if u.get("front") and not u.get("expand"))
    # with free land still to take, half the army stays loose near it; otherwise all man the line
    loose_ok = can_expand and bool(api.neutral_border) and not api.wars and not mem.get("foe")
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
        home = (provs.get(u["prov"]) or {}).get("owner") == "me"
        if loose_ok and home and u["type"] != "mil" and nfront + len(fr) >= 0.5 * len(comb): continue
        fr.append(u["id"])
    if fr:
        sfx = _frontmax(api, len(comb))
        r = api.cmd("front " + _csv(fr) + sfx)
        if sfx and not r.startswith("ok"):
            api.count("frontmax_fail")
            api.cmd("front " + _csv(fr))
    try: _shed(api, nown, inop)
    except Exception: api.count("shed_err")
    if len(xt) > 200:
        for k in list(xt.keys()):
            if int(k) not in byid: del xt[k]
```
