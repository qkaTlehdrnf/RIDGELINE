Reasoning: last war I finished 8th with 209 provinces. The economy and defence were sound: no province rose, no assault on me succeeded, and 17 of my 23 assaults on defended provinces took the target. But I grew too little once the free land ran out (only 47 neutral provinces left by day 845). I ended with 8693 units, most of them idle on quiet, pact-covered fronts, eating 72% of all income as upkeep. Only 5 operations could run at once, and an enemy was picked just 3 times because the thresholds were strict (3000 strength of mine on the border and a 2.5 strength ratio).

Changes:
- Pick an enemy earlier: from hour 2500, with 2000 strength on the border and a 1.8 ratio. After a war with one enemy ends, wait 240 hours before picking the next one (was 480).
- Run more operations at once: up to 8 to 16, with a bigger share of the army committed as the treasury grows.
- Keep recruiting while I have an enemy. The "I already outmatch them" pause on recruitment now applies only in peace.
- Stop refitting units that are moving, assaulting or defending. Refits refused because a unit was on the move were my most common rejection.

Everything else stays as it was: research, economy, depots, pact diplomacy with everyone else, and garrisons.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

TDF = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}
HEAVY = ("art", "eng", "arm", "hvt", "rkt")
AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
FIRST = ("masonry", "castles", "iron_working", "siege_engines", "roads", "irrigation", "crop_rotation", "banking")
PRI = ("iron_working", "pikes_crossbows", "matchlock", "rifling", "machine_guns", "assault_rifles",
       "siege_engines", "trebuchet", "gunpowder", "steel_guns", "heavy_artillery", "masonry", "castles",
       "roads", "crop_rotation", "banking", "steam_power", "railways", "combustion", "tanks",
       "anti_tank_guns", "mechanisation", "rocket_artillery", "horse_riding", "stirrup",
       "irrigation", "fertiliser", "green_revolution", "sanitation", "vaccination", "public_schooling",
       "galleys", "sailing", "navigation")
NAVAL = ("ships_of_the_line", "ironclads", "dreadnoughts", "submarines", "carriers")
UPG = ["farming", "industry", "mining", "conscription", "inf.protection", "inf.weapons", "medicine",
       "fieldworks", "logistics", "art.weapons", "discipline", "drilling", "refining",
       "art.protection", "drill", "staffwork", "arm.weapons", "rkt.weapons", "art.mobility",
       "mil.protection", "inf.mobility", "mec.protection", "arm.protection", "cav.weapons",
       "cav.protection", "grn.weapons", "mtn.weapons", "mtn.protection", "mec.weapons",
       "eng.protection", "grn.protection"]
REVS = (3000, 6500, 9600, 13000, 16500, 20200, 24000, 27000, 32000, 40000, 50000)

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
    try: return float(need)
    except Exception: return 9999.0

def _research(api):
    mem = api.mem
    busy = set(r[0] for r in api.research)
    tree = api.tree or {}
    res = api.stock.get("res", 0)
    dbusy = any((tr.get("status") == "researching") for tr in tree.values())
    opens = []
    for d, tr in tree.items():
        if d in busy or tr.get("status") != "open": continue
        need = _dneed(tr)
        w = 1.0
        if d in PRI: w = 0.75
        if d in FIRST: w = 0.45
        if d in NAVAL: w = 1.3
        opens.append((need * w, need, d))
    opens.sort()
    mem["save"] = 0
    if not dbusy:
        for pr, need, d in opens[:1]:
            if res >= need + 50:
                r = api.cmd("research " + d)
                if r.startswith("ok"):
                    busy.add(d); res -= need
                    api.count("disc")
            else:
                mem["save"] = need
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
                ok = False; break
        if not ok: continue
        r = api.cmd("research " + line)
        if r.startswith("ok"):
            busy.add(line); api.count("upg")
            if not rich: return

def _policy(api):
    if api.t % 24 >= 6: return
    pe = api.people or {}
    cc = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    fam = cc.get("family") or []
    if "equality" in fam and pol.get("family") != "equality":
        if api.cmd("policy family equality").startswith("ok"): api.count("pol_eq")
    sv = cc.get("service") or []
    if api.t > 120 and api.mp < 400 and pol.get("service") == "standard" and "mass" in sv:
        if api.cmd("policy service mass").startswith("ok"): api.count("pol_mass")
    hl = cc.get("health") or []
    if "public" in hl and pol.get("health") != "public" and api.income > 80:
        if api.cmd("policy health public").startswith("ok"): api.count("pol_health")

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
    res = st.get("res", 0); coal = st.get("coal", 0); steel = st.get("steel", 0)
    if coal < 30 and res > 1500 + api.mem.get("save", 0) and api.met:
        try:
            m = (api.market or {}).get("coal") or {}
            if (m.get("stock") or 0) >= 20 and (m.get("buy_price") or 99) < 9:
                if api.cmd("buy coal 20").startswith("ok"):
                    api.count("buy_coal"); coal += 20; res -= 20 * m.get("buy_price", 9)
        except Exception:
            pass
    maxw = 8
    if res > 5000: maxw = 16
    if res > 20000: maxw = 30
    if res > 60000: maxw = 50
    if res > 100000: maxw = 70
    if res > 200000: maxw = 110
    if res > 300000: maxw = 150
    if len(works) >= maxw: return
    reserve = 500.0 + api.mem.get("save", 0) * 1.0
    if api.income < 0: reserve += 1500.0
    bord = api.border or {}
    if res > 60000: bord = {}
    cands = []
    for p in eco.get("provs") or []:
        pid = p.get("prov")
        if pid is None or pid in busy or pid in bord: continue
        d = p.get("dev", 0) or 0
        inf = p.get("infra", 0) or 0
        city = p.get("city")
        cap = 2 + 1.5 * inf - (0 if city else 1)
        base = p.get("base", 0) or 0
        agg = p.get("agg", 1.0) or 1.0
        lvl = d + 1
        dh = (api.provs.get(pid) or {}).get("dev_hands")
        if dh is not None:
            try:
                if lvl > float(dh) + 0.5: continue
            except Exception:
                pass
        if lvl <= cap and lvl <= 6:
            if skip.get("d%d" % pid, -1) > api.t: continue
            if p.get("dev_cost") is None: continue
            gain = (base * 0.3 + 0.8) * agg - 0.12 * (lvl * lvl - d * d)
            cost = 50.0 * lvl + 8 * lvl * 3
            if gain > 0: cands.append((gain / cost, "develop", pid, 50 * lvl, 8 * lvl, 0))
        elif inf < 3 and (city or d >= 1):
            if skip.get("b%d" % pid, -1) > api.t: continue
            if p.get("infra_cost") is None: continue
            il = inf + 1
            gain = (base * 0.3 + 0.8) * agg * 0.8
            cost = 30.0 * il + 6 * il * 5
            cands.append((gain / cost * 0.7, "build", pid, 30 * il, 0, 6 * il))
    cands.sort(reverse=True)
    n = 0
    lim = 2
    if res > 3000: lim = 4
    if res > 8000: lim = 8
    if res > 20000: lim = 14
    if res > 50000: lim = 20
    if res > 150000: lim = 40
    if res > 300000: lim = 60
    tries = 0
    for sc, kind, pid, cr, cc, cs in cands:
        if n >= lim or len(works) + n >= maxw or tries > lim * 3: break
        if res - cr < reserve or coal < cc or steel < cs + (40 if cs else 0): continue
        tries += 1
        r = api.cmd("%s P%d" % (kind, pid))
        if r.startswith("ok"):
            n += 1; res -= cr; coal -= cc; steel -= cs
            api.count(kind)
        elif "top level" in r:
            skip[("d" if kind == "develop" else "b") + str(pid)] = api.t + 2400

def _rails(api):
    if api.t % 96 >= 6 or api.t < 2000: return
    res = api.stock.get("res", 0)
    if res < 30000: return
    known = api.known or []
    kind = "rail" if "railways" in known else ("road" if "roads" in known else None)
    if not kind: return
    if kind == "rail" and api.stock.get("steel", 0) < 300: kind = "road" if "roads" in known else None
    if not kind: return
    deps = [p for p, d in (api.depots or {}).items() if (d.get("opens_in") or 0) <= 0]
    bord = list((api.border or {}).keys())
    if not deps or not bord: return
    i = api.mem.get("rl_i", 0)
    api.mem["rl_i"] = i + 1
    b = bord[i % len(bord)]
    d = deps[i % len(deps)]
    if b == d: return
    r = api.cmd("%s P%d P%d" % (kind, d, b))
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
    if api.t - mem.get("rc_t", -999) < 24 and "rc" in mem:
        return mem["rc"]
    bord = api.border or {}
    out = []
    for c in (api.cities or []):
        p = api.provs.get(c, {})
        if not p.get("supplied") or p.get("owner") != "me": continue
        if c in bord: continue
        out.append(c)
    if api.capital not in out: out.append(api.capital)
    mem["rc"] = out; mem["rc_t"] = api.t
    return out

def _overfed(api):
    mem = api.mem
    if api.t - mem.get("of_t", -999) < 24 and "of" in mem:
        return mem["of"]
    v = False
    try:
        a = api.army(1) or {}
        fr = a.get("front") or {}
        upp = float(fr.get("units_per_province") or 0)
        hl = float(fr.get("holds") or 0)
        nb = max(1, len(api.border or {}))
        if hl > 0 and upp > 2.0 * (hl / nb) and upp > 150: v = True
    except Exception:
        v = False
    mem["of"] = v; mem["of_t"] = api.t
    return v

def _outmatch(api):
    mem = api.mem
    if api.t - mem.get("om_t", -999) < 24 and "om" in mem:
        return mem["om"]
    v = False
    try:
        mine = 0.0; theirs = 0.0
        for f, d in (api.fronts or {}).items():
            if d.get("relation") == "pact": continue
            mine += float(d.get("str") or 0)
            theirs += float(d.get("seen_str") or 0)
        if mine > 20000 and mine > 1.8 * theirs: v = True
    except Exception:
        v = False
    mem["om"] = v; mem["om_t"] = api.t
    return v

def _recruit(api, counts, armor_seen, nown, contact, gneed):
    if len(api.units) > 0 and api.income < 2 and api.t > 48 and api.stock.get("res", 0) < 3000: return
    res = api.stock.get("res", 0)
    per = 40
    if len(api.units) > per * nown + 300: return
    if api.mem.get("rec_blk", -1) > api.t: return
    if api.t > 3000 and not api.wars and _overfed(api):
        api.count("rec_overfed"); return
    if api.t > 3000 and res < 50000 and gneed <= 0 and not api.mem.get("foe") and _outmatch(api):
        api.count("rec_outmatch"); return
    b = api.budget or {}
    try: us = float(b.get("upkeep_share") or 0)
    except Exception: us = 0.0
    try: nat = float(b.get("net_after_training") if b.get("net_after_training") is not None else api.income)
    except Exception: nat = api.income
    atwar = bool(api.wars)
    if api.t > 400:
        ucap = 0.42 if not atwar else 0.7
        if res < 3000: ucap -= 0.05
        if us > ucap and res < 20000:
            api.count("rec_upkeep_cap"); return
        if nat < 0 and res < -nat * 300:
            api.count("rec_bank_cap"); return
    pend = api.mem.get("rq", 0)
    save = api.mem.get("save", 0)
    extra = 15
    if api.t > 200: extra = 200 + (1.0 if not atwar else 0.4) * save
    n = 3
    if res > 800: n = 5
    if res > 2500: n = 8
    if res > 6000: n = 14
    if res > 15000: n = 24
    if res > 40000: n = 40
    if res > 80000: n = 60
    nb = bool(api.neutral_border) or bool(api.mem.get("ovn"))
    early = nb and api.t < 900
    if early: n += 2
    cities = _rcities(api)
    ci = api.mem.get("ci", 0)
    fails = 0
    for _ in range(n):
        nrec = counts.get("rec", 0)
        ncomb = len(api.units) - nrec
        if nrec < (5 if api.t < 400 else 3) or (nrec < 10 and api.t > 300 and ncomb > 20 and nrec * 20 < ncomb):
            typ = "rec"
        elif gneed > 0 and counts.get("mil", 0) < gneed:
            typ = "mil"
        elif early and pend % 3 != 2:
            typ = _pick(api, ["mot", "cav"]) if pend % 4 != 3 else "inf"
        else:
            k = pend % 10
            if armor_seen and k in (3, 8): typ = _pick(api, ["atg", "art"])
            elif k in (2, 6): typ = _pick(api, ["rkt", "art"])
            elif k == 9: typ = _pick(api, ["hvt", "arm", "art"])
            elif k in (4, 7): typ = _pick(api, ["mec", "grn", "mtn"])
            elif k == 5: typ = _pick(api, ["eng", "arm"])
            elif k == 0: typ = _pick(api, ["arm", "mot", "cav"])
            else: typ = "inf"
            if not _afford(api, typ): typ = "inf"
        if not _afford(api, typ, 1, extra):
            if typ != "mil" and _afford(api, "mil", 1, extra) and _steel_short(api):
                typ = "mil"
            else:
                break
        city = cities[ci % len(cities)] if cities else api.capital
        ci += 1
        r = api.cmd("recruit %s 1 P%d" % (typ, city))
        if not r.startswith("ok"):
            r = api.cmd("recruit %s 1" % typ)
            if not r.startswith("ok"):
                if "steel" in r or "oil" in r or "rare" in r:
                    api.mem["stl_blk"] = api.t + 48
                    api.count("rec_steel_ref")
                fails += 1
                if fails >= 2:
                    api.mem["rec_blk"] = api.t + 12
                    break
                continue
        counts[typ] = counts.get(typ, 0) + 1
        if typ not in ("rec", "mil"): pend += 1
        api.mem["rq"] = pend
    api.mem["ci"] = ci

def _models(api):
    mem = api.mem
    pst = mem.setdefault("pst", {})
    norf = mem.setdefault("norf", {})
    marks = api.marks or {}
    for ty, s in (api.stats or {}).items():
        mk = marks.get(ty)
        try: v = float(s.get("atk", 0)) + float(s.get("dfn", 0))
        except Exception: continue
        old = pst.get(ty)
        if old and old[0] != mk and mk is not None:
            if v < 1.04 * old[1]:
                norf[ty] = mk; api.count("norefit_model")
        pst[ty] = [mk, v]

def _norefit(api, ty):
    return api.mem.get("norf", {}).get(ty) == (api.marks or {}).get(ty) and (api.marks or {}).get(ty) is not None

def _refit(api, inop):
    if not api.old_units: return
    if api.mem.get("rf_blk", -1) > api.t: return
    res = api.stock.get("res", 0)
    if res < 600 + 1.0 * api.mem.get("save", 0): return
    lim = 10
    if res > 3000: lim = 40
    if res > 20000: lim = 150
    done = 0
    skip = set()
    for u in api.units:
        if done >= lim: break
        if not u.get("old") or u["id"] in inop: continue
        if u.get("dom", 0) != 0: continue
        if not u.get("can_refit"): continue
        if u.get("path"): continue
        if u.get("state") in ("moving", "assault", "defending", "routing"): continue
        if u["type"] in skip: continue
        if _norefit(api, u["type"]): continue
        c = api.refit_cost.get(u["type"]) or {}
        ok = api.stock.get("res", 0) >= c.get("res", 0) + 400
        if not ok: break
        for k in ("steel", "oil", "rare"):
            if api.stock.get(k, 0) < c.get(k, 0) + 30: ok = False
        if not ok:
            skip.add(u["type"]); continue
        r = api.cmd("refit %d" % u["id"])
        if r.startswith("ok"): done += 1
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
    pn = mem.get("ndep", nd)
    if nd < pn: mem["deplost"] = t
    mem["ndep"] = nd
    safe = [p for p, d in deps.items() if (d.get("opens_in") or 0) <= 0 and d.get("foreign_dist") not in (1, 2)]
    for p, d in deps.items():
        if (d.get("opens_in") or 0) > 0: continue
        fd = d.get("foreign_dist")
        if fd == 1: w = 0.05
        elif fd == 2: w = 0.3
        else: w = 2.0
        if p == cap: w = 8.0 if fd != 1 else 1.0
        if fd == 1 and p != cap and safe and len(deps) > 2 and (d.get("load") or 0) < 8:
            api.cmd("depot P%d 0" % p); api.count("depot_close")
            continue
        if abs((d.get("weight") or 0) - w) > 0.04:
            api.cmd("depot P%d %s" % (p, w))
    for d in deps.values():
        if (d.get("opens_in") or 0) > 0: return
    over = False
    for d in deps.values():
        if (d.get("load") or 0) > (d.get("capacity") or 30) * 0.9: over = True
    if api.stock.get("res", 0) > 4000 and len(deps) < 3: over = True
    pe = api.people or {}
    try:
        if float(pe.get("provinces") or 0) >= float(pe.get("admin") or 999) - 8 and api.stock.get("res", 0) > 1500:
            over = True; api.count("depot_admin")
    except Exception:
        pass
    if not over or len(deps) >= 12: return
    if api.stock.get("res", 0) < 500 + api.mem.get("save", 0): return
    bord = set(api.border.keys())
    provs = api.provs
    near = set(bord)
    for b in bord:
        for n in provs.get(b, {}).get("nbrs", []): near.add(n)
    near2 = set(near)
    for b in list(near):
        for n in provs.get(b, {}).get("nbrs", []): near2.add(n)
    dxy = []
    for p in deps:
        pp = provs.get(p)
        if pp: dxy.append((pp.get("x", 0), pp.get("y0", 0)))
    best = None; bs = -1e9
    for pid, p in provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or pid in deps or pid in near2: continue
        x = p.get("x", 0); y = p.get("y0", 0)
        dmin = 1e9
        for (a, b) in dxy:
            d = math.sqrt((x - a) ** 2 + (y - b) ** 2)
            if d < dmin: dmin = d
        if dmin < 20: continue
        sc = min(dmin, 80) + (40 if p.get("city") else 0) - (40 if p.get("harsh") else 0)
        if sc > bs: bs = sc; best = pid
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
    if have < 500: return 1.5
    return 0.3

def _foe(api):
    mem = api.mem
    t = api.t
    foe = mem.get("foe")
    fr = api.fronts or {}
    if foe and (foe not in fr or t - mem.get("foe_t", t) > 3600):
        api.count("foe_end")
        mem["foe"] = None; foe = None; mem["foe_cd"] = t + 240
    if foe: return foe
    if t < 2500 or mem.get("foe_cd", -1) > t: return None
    if api.stock.get("res", 0) < 2000 or api.income < 40: return None
    tot = 0.0
    for d in fr.values():
        try: tot += float(d.get("str") or 0)
        except Exception: pass
    best = None; bs = 0.0
    for f, d in fr.items():
        try:
            ms = float(d.get("str") or 0); ts = float(d.get("seen_str") or 0)
        except Exception:
            continue
        if ms < 2000: continue
        r = ms / (ts + 500.0)
        if r > 1.8 and ts < 0.6 * tot and r > bs:
            best = f; bs = r
    if best:
        mem["foe"] = best; mem["foe_t"] = t; api.count("foe_pick")
    return best

def _diplo(api):
    mem = api.mem
    met = list(api.met or [])
    pacts = api.pacts or {}
    foe = _foe(api)
    for o in (api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance"):
            if foe and o.get("frm") == foe:
                api.cmd("reject %s" % o["id"]); continue
            r = api.cmd("accept %s" % o["id"])
            api.count("pact_acc" if r.startswith("ok") else "pact_accfail")
        elif k in ("trade", "supply"):
            tg = o.get("they_give") or {}
            yg = o.get("you_give") or {}
            bad = False
            vt = 0.0; vy = 0.0
            for kk, v in tg.items():
                if str(kk).startswith("P"): continue
                try: vt += float(v) * _val(api, kk)
                except Exception: bad = True
            for kk, v in yg.items():
                if str(kk).startswith("P"): bad = True; continue
                try: v = float(v)
                except Exception: bad = True; continue
                vy += v * _val(api, kk)
                lim = 300 if kk == "res" else 100
                if k == "supply": v = v * 10
                if kk == "mp" or v > api.stock.get(kk, 0) - lim: bad = True
            if not bad and vt > vy * 1.05:
                api.cmd("accept %s" % o["id"]); api.count("trade_acc")
            else:
                api.cmd("reject %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])
    newround = api.t - mem.get("dip_t", -1000) >= 120
    if newround: mem["dip_t"] = api.t
    pending = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
    sent = 0
    for f in met:
        if f == foe:
            p = pacts.get(f)
            if (p is None or p.get("kind") == "truce") and f not in (api.wars or []):
                r = api.cmd("declare %s" % f)
                if r.startswith("ok"): api.count("declare")
            continue
        if sent >= 10: break
        if f in pending: continue
        p = pacts.get(f)
        if p is None or p.get("kind") == "truce":
            if not newround: continue
            api.cmd("offer %s pact" % f)
            if f not in mem.setdefault("wrote", {}):
                api.cmd("say %s Austral wants lasting peace and pays well in res for steel and oil. We will not attack while a pact holds." % f)
                mem["wrote"][f] = api.t
            sent += 1
        elif p.get("ends") is not None and p.get("ends") - api.t < 96:
            r = api.cmd("offer %s pact" % f)
            if r.startswith("ok"): api.count("pact_renew")
            sent += 1

def _trade(api):
    if api.t % 24 >= 6 or api.t < 100: return
    met = set(api.met or [])
    pacts = api.pacts or {}
    fs = sorted(f for f in pacts if f in met)
    if not fs: return
    out = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
    res = api.stock.get("res", 0)
    ai = AGES.index(api.age) if api.age in AGES else 0
    st = api.stock
    k0 = (api.t // 24)
    sent = 0
    for j in range(len(fs)):
        if sent >= 3: break
        f = fs[(k0 * 3 + j) % len(fs)]
        if f in out: continue
        if res > 3000 + api.mem.get("save", 0) and st.get("steel", 0) < 1500 and ai >= 1:
            if res > 200000: q = "8000 res for 800 steel"
            elif res > 50000: q = "3000 res for 400 steel"
            elif res > 10000: q = "800 res for 120 steel"
            else: q = "400 res for 70 steel"
            r = api.cmd("offer %s trade %s" % (f, q))
            if r.startswith("ok"): sent += 1; api.count("buy_steel")
            continue
        if res > 3000 and st.get("oil", 0) < 300 and api.fuel_per_day > 0.5:
            q = "3000 res for 400 oil" if res > 50000 else "500 res for 100 oil"
            r = api.cmd("offer %s trade %s" % (f, q))
            if r.startswith("ok"): sent += 1; api.count("buy_oil")
            continue
        if res < 1500:
            for k, n in (("oil", 300), ("rare", 150), ("coal", 300), ("rubber", 300)):
                if st.get(k, 0) > n + 600:
                    api.cmd("offer %s trade %d %s for %d res" % (f, n, k, int(n * 0.6)))
                    api.count("trade_offer")
                    sent += 1
                    break
            break

def _dstr(api, tgt):
    e = api.enemy.get(tgt)
    d = 0.0
    if e: d = e["str"] * (1.0 if e.get("exact") else 1.4)
    for n in api.provs.get(tgt, {}).get("nbrs", []):
        e2 = api.enemy.get(n)
        if e2 and api.provs.get(n, {}).get("owner") == "enemy":
            d += 0.2 * e2["str"]
    return d

def _need(api, tgt):
    pr = api.provs.get(tgt, {})
    d = _dstr(api, tgt)
    f = pr.get("fort", 0) or 0
    k = 3.5
    if api.stock.get("res", 0) > 300000: k = 3.0
    return d * k * TDF.get(pr.get("terrain"), 1.0) * (1 + 0.3 * f) * (1.1 if pr.get("city") else 1.0) + 400

def _pwin(api, tgt, att, rdy, bon, heavy, dirs=1):
    m = api.model or {}
    w = m.get("w"); mu = m.get("mean"); sd = m.get("std")
    if not w or not mu or not sd: return 0.5
    pr = api.provs.get(tgt, {})
    e = api.enemy.get(tgt)
    d = e["str"] * (1.0 if e.get("exact") else 1.4) if e else 0.0
    x = [math.log((att + 1.0) / (d + 1.0)), TDF.get(pr.get("terrain"), 1.0),
         float(pr.get("fort", 0) or 0), 1.0 if pr.get("city") else 0.0,
         bon / 100.0, rdy / 100.0, heavy, float(dirs)]
    z = m.get("b", 0.0)
    for i in range(min(len(w), len(x))):
        s = sd[i] if sd[i] else 1.0
        z += w[i] * (x[i] - mu[i]) / s
    return _sig(z)

def _targets(api, base, taken):
    provs = api.provs
    pacts = api.pacts or {}
    fails = api.mem.setdefault("fails", {})
    caps = set(api.enemy_capitals.values())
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
            if fails.get(str(n), -9999) > api.t - 900: continue
            f = pr.get("fort", 0) or 0
            if f >= 2 and not hvok: continue
            need = _need(api, n)
            sc = need - (pr.get("y", 0) or 0) * 8
            sc -= (pr.get("steel", 0) or 0) * 60 + (pr.get("oil", 0) or 0) * 30
            if pr.get("city"): sc -= 60
            if pr.get("harsh"): sc += 200
            if n in caps: sc -= 400
            if n in (api.enemy_depots or {}): sc -= 300
            if foe and on == foe: sc -= 300
            out.append((sc, n, b))
    out.sort()
    return out

def _stages_for(api, tgt, cnt):
    c = []
    for n in api.provs.get(tgt, {}).get("nbrs", []):
        pr = api.provs.get(n, {})
        if pr.get("owner") != "me": continue
        s = cnt.get(n, 0) * 10 - (50 if pr.get("harsh") else 0)
        if tgt in (pr.get("sea") or []): s -= 40
        if tgt in (pr.get("river") or []): s -= 30
        c.append((s, n))
    c.sort(reverse=True)
    return [n for s, n in c[:3]]

def _free(api, u, inop):
    if u["id"] in inop or u["type"] in ("rec", "mil"): return False
    if u.get("dom", 0) != 0: return False
    if u.get("expand") or u.get("explore") or u.get("garrison"): return False
    if u.get("old") and not _norefit(api, u["type"]): return False
    if u["str"] < 85 or u["mor"] < 60 or u["rdy"] < 75: return False
    if u["state"] in ("routing", "shaken", "refitting", "assault", "preparing"): return False
    return True

def _heavy(byid, ids):
    if not ids: return 0.0
    return sum(1 for i in ids if byid[i]["type"] in HEAVY) / float(len(ids))

def _csv(ids):
    return ",".join(str(i) for i in ids)

def _rich_neutral(api):
    mem = api.mem
    if api.t - mem.get("rn_t", -999) < 24 and "rn" in mem:
        return mem["rn"]
    lst = []
    for pid, p in api.provs.items():
        if p.get("owner") != "neutral" or p.get("harsh"): continue
        v = (p.get("y", 0) or 0) + 0.5 * (p.get("mp", 0) or 0) + 3 * (p.get("steel", 0) or 0) + 2 * ((p.get("oil", 0) or 0) + (p.get("rare", 0) or 0) + (p.get("coal", 0) or 0))
        if p.get("city"): v += 5
        lst.append((v, pid))
    lst.sort(reverse=True)
    rn = [pid for v, pid in lst[:12]]
    mem["rn"] = rn; mem["rn_t"] = api.t
    return rn

def _overseas_neutral(api):
    mem = api.mem
    if api.t - mem.get("ov_t", -999) < 24 and "ovn" in mem:
        return mem["ovn"]
    lst = []
    try:
        for pid, z in (api.overseas or {}).items():
            p = api.provs.get(pid)
            if not p or p.get("owner") != "neutral" or p.get("harsh"): continue
            v = (p.get("y", 0) or 0) + 0.5 * (p.get("mp", 0) or 0) + 3 * (p.get("steel", 0) or 0) + 2 * ((p.get("oil", 0) or 0) + (p.get("rare", 0) or 0) + (p.get("coal", 0) or 0))
            if p.get("city"): v += 5
            try: v -= 0.5 * float(z or 0)
            except Exception: pass
            lst.append((v, pid))
    except Exception:
        lst = []
    lst.sort(reverse=True)
    ovn = [pid for v, pid in lst[:10]]
    mem["ovn"] = ovn; mem["ov_t"] = api.t
    return ovn

def _gneed(api, cnt):
    mem = api.mem
    if api.t - mem.get("gn_t", -999) < 24 and "gn" in mem:
        return mem["gn"]
    n = 0
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or pid == api.capital: continue
        if cnt.get(pid, 0) > 0: continue
        un = p.get("unrest") or 0
        ig = p.get("integ")
        if ig is None: ig = 1
        if un > 0.2 or ig < 0.7: n += 1
    mem["gn"] = n; mem["gn_t"] = api.t
    return n

def _call(api, nown):
    mem = api.mem
    t = api.t
    pk = mem.get("peak", 0)
    if nown > pk: pk = nown; mem["peak"] = pk
    if api.calls_left <= 0: return
    last = mem.get("lastcall", -99999)
    if t - last < 1200: return
    why = None
    lvl = mem.get("loss_lvl", 1.0)
    done = mem.setdefault("revs", [])
    due = None
    for i, h in enumerate(REVS):
        if t >= h and i not in done:
            due = i
    if pk >= 20 and nown < 0.8 * lvl * pk and api.calls_left > 4:
        mem["loss_lvl"] = nown / float(pk)
        why = "Austral lost ground: %d provinces now, peak %d. Year %d, age %s, res %d, steel %d, units %d, foe %s, wars %s." % (nown, pk, api.year, api.age, api.res, api.stock.get("steel", 0), len(api.units), mem.get("foe"), ",".join(api.wars or [])[:120])
    elif mem.get("deplost", -1) > last and mem.get("deplost", -1) >= t - 48 and api.calls_left > 6 and t > 3000:
        why = "Austral lost a depot. Year %d: %d provinces (peak %d), res %d, steel %d, wars %s." % (api.year, nown, pk, api.res, api.stock.get("steel", 0), ",".join(api.wars or [])[:150])
    elif api.res < 50 and api.income < 0 and t > 2000 and api.calls_left > 6:
        why = "Austral treasury empty, income negative. Year %d." % api.year
    elif due is not None and api.calls_left > 2:
        for i in range(due + 1):
            if i not in done: done.append(i)
        why = "Scheduled review year %d: %d provinces (peak %d), age %s, income %.0f, res %d, units %d, steel %d, foe %s, wars %s." % (api.year, nown, pk, api.age, api.income, api.res, len(api.units), api.stock.get("steel", 0), mem.get("foe"), ",".join(api.wars or [])[:100])
    if why:
        if api.call_home(why):
            mem["lastcall"] = t
            api.count("call_home")

def tick(api):
    mem = api.mem
    ops = mem.setdefault("ops", {})
    fails = mem.setdefault("fails", {})
    provs = api.provs
    units = [u for u in api.units if u.get("dom", 0) == 0]
    t = api.t
    if t - mem.get("fw_t", -9999) >= 480:
        mem["fw_t"] = t
        api.cmd("frontweights 3 1")
    try: _models(api)
    except Exception: api.count("model_err")
    byid = {}
    counts = {}
    cnt = {}
    for u in units:
        byid[u["id"]] = u
        counts[u["type"]] = counts.get(u["type"], 0) + 1
        if u["type"] != "rec":
            cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    armor_seen = mem.get("armor", False)
    for e in api.enemy.values():
        ty = e.get("types") or {}
        try:
            if ty.get("arm") or ty.get("hvt") or ty.get("mec"): armor_seen = True
        except Exception:
            pass
    mem["armor"] = armor_seen
    nown = 0
    for p in provs.values():
        if p.get("owner") == "me": nown += 1
    contact = bool(api.enemy) or bool(api.enemy_capitals)
    try: gneed = _gneed(api, cnt)
    except Exception: gneed = 0
    ngar = sum(1 for u in units if u.get("garrison"))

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
    try: _recruit(api, counts, armor_seen, nown, contact, max(0, min(gneed, 40) - ngar))
    except Exception: api.count("rec_err")
    if t % 24 < 6:
        try: _diplo(api)
        except Exception: api.count("dip_err")
        try: _trade(api)
        except Exception: api.count("trade_err")
        try: _call(api, nown)
        except Exception: api.count("call_err")

    inop = set()
    for tk in list(ops.keys()):
        for i in ops[tk]["u"]:
            if i in byid: inop.add(i)

    taken = set(int(k) for k in ops.keys())
    for tk in list(ops.keys()):
        op = ops[tk]
        tgt = op["tgt"]
        us = op.setdefault("us", {})
        ids = [i for i in op["u"] if i in byid]
        weak = [i for i in ids if byid[i]["str"] < 40 or byid[i]["state"] in ("routing", "shaken")]
        ids = [i for i in ids if i not in weak]
        if weak:
            api.cmd("front " + _csv(weak))
            for i in weak: inop.discard(i)
        lostst = [i for i in ids if provs.get(us.get(str(i), op["stage"]), {}).get("owner") != "me"]
        if lostst and op["ph"] != "a":
            api.cmd("front " + _csv(lostst))
            for i in lostst: inop.discard(i)
            ids = [i for i in ids if i not in lostst]
        op["u"] = ids
        pr = provs.get(tgt, {})
        if not ids or api.owner_name.get(tgt) in (api.pacts or {}):
            if ids:
                api.cmd("front " + _csv(ids))
                for i in ids: inop.discard(i)
            del ops[tk]; taken.discard(tgt)
            continue
        if pr.get("owner") == "me" and tgt not in api.enemy:
            api.count("op_taken")
            api.cmd("front " + _csv(ids))
            for i in ids: inop.discard(i)
            del ops[tk]; taken.discard(tgt)
            continue
        tot = sum(byid[i]["str"] for i in ids)
        if tot < 0.7 * op.get("s0", tot):
            fails[str(tgt)] = t
            api.count("op_failed")
            api.cmd("front " + _csv(ids))
            for i in ids: inop.discard(i)
            del ops[tk]; taken.discard(tgt)
            continue
        ph = op["ph"]
        drop = False
        if ph == "g":
            at = []
            lagby = {}
            for i in ids:
                s = us.get(str(i), op["stage"])
                u = byid[i]
                if u["prov"] == s and not u["path"]:
                    at.append(i)
                elif not u["path"]:
                    lagby.setdefault(s, []).append(i)
            for s in lagby:
                api.cmd("move %s P%d" % (_csv(lagby[s]), s))
            if len(at) >= 0.85 * len(ids) or (t - op["t0"] > 100 and len(at) >= 8):
                r = api.cmd("prepare %s P%d" % (_csv(at), tgt))
                if r.startswith("ok"):
                    op["ph"] = "p"; op["tp"] = t
                    late = [i for i in ids if i not in at]
                    if late:
                        api.cmd("front " + _csv(late))
                        for i in late: inop.discard(i)
                    op["u"] = at
                else:
                    drop = True
            elif t - op["t0"] > 160:
                drop = True
        elif ph == "p":
            bon = sum(byid[i].get("bonus", 0) for i in ids) / float(len(ids))
            rdy = sum(byid[i]["rdy"] for i in ids) / float(len(ids))
            e = api.enemy.get(tgt)
            waited = t - op.get("tp", t)
            dirs = len(set(us.get(str(i), op["stage"]) for i in ids))
            p = _pwin(api, tgt, tot, rdy, bon, _heavy(byid, ids), dirs)
            dd = _dstr(api, tgt)
            go = False
            if not e and waited >= 12 and rdy >= 60: go = True
            elif bon >= 40 and rdy >= 75 and p >= 0.78 and tot >= 2.2 * dd: go = True
            elif waited >= 200:
                if p >= 0.75 and rdy >= 70 and tot >= 2.2 * dd: go = True
                else:
                    fails[str(tgt)] = t
                    drop = True
            if go:
                api.count("op_launch")
                mv = [i for i in ids if byid[i]["type"] not in ("art", "rkt")]
                hd = [i for i in ids if byid[i]["type"] in ("art", "rkt")]
                if not mv: mv = ids; hd = []
                api.cmd("move %s P%d" % (_csv(mv), tgt))
                if hd: api.cmd("hold " + _csv(hd))
                op["ph"] = "a"; op["lt"] = t
        elif ph == "a":
            if t - op.get("lt", t) > 200:
                fails[str(tgt)] = t
                drop = True
        if drop:
            api.cmd("front " + _csv(ids))
            for i in ids: inop.discard(i)
            del ops[tk]; taken.discard(tgt)

    comb = [u for u in units if u["type"] != "rec"]
    rs = api.stock.get("res", 0)
    mcap = 8; div = 110; share = 0.35
    if rs > 20000: mcap = 12; div = 90; share = 0.4
    if rs > 50000: mcap = 16; div = 80; share = 0.45
    if rs > 300000: mcap = 24; div = 70; share = 0.5
    maxops = min(mcap, len(comb) // div)
    budget = int(len(comb) * share) - len(inop)
    if contact and len(ops) < maxops and t % 12 < 6 and budget > 10:
        cands = _targets(api, list(api.border.keys()), taken)
        pool = [u for u in comb if _free(api, u, inop)]
        tries = 0
        usedp = {}
        for sc, tgt, b in cands:
            if len(ops) >= maxops or tries >= 10 or len(pool) < 8 or budget < 10: break
            tries += 1
            sts = _stages_for(api, tgt, cnt)
            if not sts: continue
            sp = provs.get(sts[0], {})
            sx = sp.get("x", 0); sy = sp.get("y0", 0)
            need = _need(api, tgt)
            ds = []
            for u in pool:
                pp = provs.get(u["prov"])
                if not pp: continue
                d = (pp.get("x", 0) - sx) ** 2 + (pp.get("y0", 0) - sy) ** 2
                if d > 1600: continue
                if u["prov"] == api.capital and cnt.get(api.capital, 0) <= 8: continue
                ds.append((d, u["id"], u))
            ds.sort()
            pick = []; s = 0.0
            lim = min(600, budget)
            loc = dict(usedp)
            for d, i, u in ds:
                if s >= need or len(pick) >= lim: break
                p0 = u["prov"]
                if p0 in api.border and loc.get(p0, 0) + 1 > 0.5 * cnt.get(p0, 0): continue
                loc[p0] = loc.get(p0, 0) + 1
                pick.append(u); s += u["str"]
            if s < need or len(pick) < 8 or s < 2.2 * _dstr(api, tgt):
                api.count("cand_short"); continue
            ids = [u["id"] for u in pick]
            hv = _heavy(byid, ids)
            f = provs.get(tgt, {}).get("fort", 0) or 0
            if f >= 1 and hv < 0.15 and any(k in (api.can_raise or []) for k in ("art", "eng")): continue
            if f >= 3 and hv < 0.25: continue
            if len(sts) > 1 and len(pick) < 10: sts = sts[:1]
            pth = 0.8 if f < 3 else 0.86
            if _pwin(api, tgt, s, 80, 45, hv, len(sts)) < pth:
                api.count("cand_lowp"); continue
            groups = {}
            us = {}
            for k, i in enumerate(ids):
                st = sts[k % len(sts)]
                groups.setdefault(st, []).append(i)
                us[str(i)] = st
            ok = False
            for st in groups:
                r = api.cmd("move %s P%d" % (_csv(groups[st]), st))
                if r.startswith("ok"): ok = True
            if not ok: continue
            api.count("op_start")
            usedp = loc
            ops[str(tgt)] = {"tgt": tgt, "stage": sts[0], "u": ids, "ph": "g", "t0": t, "s0": s, "us": us}
            taken.add(tgt)
            pset = set(ids)
            for i in ids: inop.add(i)
            budget -= len(ids)
            pool = [u for u in pool if u["id"] not in pset]

    if t % 12 < 6:
        try: _refit(api, inop)
        except Exception: pass

    pe = api.people or {}
    try:
        over = float(pe.get("over") or 0)
        adm = float(pe.get("admin") or 999)
    except Exception:
        over = 0.0; adm = 999.0
    can_expand = over <= 0 and nown < adm - 5
    if not can_expand: api.count("exp_blocked")

    gwant = min(gneed + ngar, max(5, int(len(comb) * 0.2)), 80)
    if ngar < gwant and t % 12 < 6:
        cand = []
        for u in comb:
            if u["id"] in inop or u.get("garrison") or u.get("explore"): continue
            if u["state"] in ("routing", "assault", "preparing", "refitting", "shaken"): continue
            if u.get("fighting"): continue
            pri = 0 if u["type"] == "mil" else (1 if u.get("expand") else 2)
            if u["prov"] in api.border and u["type"] != "mil": pri += 3
            cand.append((pri, u["id"]))
        cand.sort()
        sel = [i for p, i in cand[:gwant - ngar]]
        if sel:
            r = api.cmd("garrison " + _csv(sel))
            if r.startswith("ok"):
                api.count("garrison", len(sel))
                for i in sel: byid[i]["garrison"] = True

    recpost = mem.setdefault("recpost", {})
    for k in list(recpost.keys()):
        if int(k) not in byid or str(recpost[k]) not in ops:
            del recpost[k]
    covered = set(recpost.values())
    needs = [ops[k]["tgt"] for k in ops if ops[k]["tgt"] not in covered]
    nexp = sum(1 for u in comb if u.get("expand"))
    cap_exp = len(comb) if not contact else int(len(comb) * 0.35)
    nexplore = sum(1 for u in units if u["type"] == "rec" and u.get("explore"))
    rn = []
    if api.neutral_border and can_expand:
        try: rn = _rich_neutral(api)
        except Exception: rn = []
    ovn = []
    if can_expand and not api.neutral_border and api.transport_speed:
        try: ovn = _overseas_neutral(api)
        except Exception: ovn = []
    else:
        mem["ovn"] = []
    ovcap = min(cap_exp, 80)
    oi = mem.get("oi", 0)
    ri = mem.get("ri", 0)
    xt = mem.setdefault("xt", {})
    fr = []
    for u in units:
        if u.get("at_sea"): continue
        if u["type"] == "rec":
            if str(u["id"]) in recpost: continue
            if u["state"] == "routing": continue
            if needs and not (u.get("explore") and nexplore <= 2 and api.unexplored):
                tgt = needs.pop(0)
                st = ops[str(tgt)]["stage"]
                if u.get("explore"): nexplore -= 1
                api.cmd("move %d P%d" % (u["id"], st))
                recpost[str(u["id"])] = tgt
                continue
            if u["path"] or u.get("explore") or u.get("front"): continue
            if api.unexplored and t - xt.get(str(u["id"]), -999) >= 48:
                xt[str(u["id"])] = t
                api.cmd("explore %d" % u["id"])
                nexplore += 1
            continue
        if u["id"] in inop: continue
        if u.get("garrison"): continue
        if u["path"] or u.get("plan", -1) != -1: continue
        if u.get("front") or u.get("expand") or u.get("explore"): continue
        if u["state"] in ("routing", "assault", "preparing", "refitting"): continue
        if can_expand and api.neutral_border and (nexp < cap_exp or u["type"] in ("cav", "mot")):
            r = "x"
            if rn and ri % 3 == 0:
                r = api.cmd("expand %d P%d" % (u["id"], rn[(ri // 3) % len(rn)]))
            ri += 1
            if not r.startswith("ok"):
                r = api.cmd("expand %d" % u["id"])
            if r.startswith("ok"):
                nexp += 1
                continue
        elif ovn and nexp < ovcap and u["type"] not in ("art", "rkt", "eng"):
            r = api.cmd("expand %d P%d x4" % (u["id"], ovn[oi % len(ovn)]))
            oi += 1
            if r.startswith("ok"):
                nexp += 1
                api.count("exp_over")
                continue
            else:
                api.count("exp_over_fail")
        fr.append(u["id"])
    if fr:
        api.cmd("front " + _csv(fr))
    mem["ri"] = ri
    mem["oi"] = oi
    if len(xt) > 200:
        for k in list(xt.keys()):
            if int(k) not in byid: del xt[k]
```

```letters
to maghreb: Austral will keep and renew our pact from hour 0 as long as you do, and will gladly buy your steel and oil for res.
```

REVIEW: standard
