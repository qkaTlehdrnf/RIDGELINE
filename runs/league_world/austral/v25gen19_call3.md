Austral is boxed in: 17 provinces against Germania's 38,833 units. Our assaults went 0 for 42 and cost 105k strength while killing 5k. No author calls are left, so the file has to be safe for the rest of the war. Changes: all offensive operations stop; units already in operations go back to the defensive front, where forts at level 3 and holding our own bank make us strong and a quiet front costs nothing. Score comes from territory yield and army, so preserving both matters most. Every faction gets a pact offer every 48 h, Germania above all, since it keeps writing that it wants peace. The 314k res goes to development, infrastructure and the most useful discoveries (heavy_artillery, sanitation, tanks) in priority order, plus refits. Recruiting stays within supply and upkeep limits.

```python
AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
FIRST = ("masonry", "castles", "iron_working", "siege_engines", "roads", "irrigation", "crop_rotation", "banking",
         "railways", "steel_guns", "sanitation", "vaccination", "public_schooling", "fertiliser", "machine_guns")
PRI = ("iron_working", "pikes_crossbows", "matchlock", "rifling", "machine_guns", "assault_rifles",
       "siege_engines", "trebuchet", "gunpowder", "steel_guns", "heavy_artillery", "masonry", "castles",
       "roads", "crop_rotation", "banking", "steam_power", "railways", "combustion", "tanks",
       "anti_tank_guns", "mechanisation", "rocket_artillery", "horse_riding", "stirrup",
       "irrigation", "fertiliser", "green_revolution", "sanitation", "vaccination", "public_schooling")
RICHPRI = ("heavy_artillery", "sanitation", "anti_tank_guns", "tanks", "assault_rifles", "rocket_artillery",
           "antibiotics", "green_revolution", "mechanisation", "heavy_armour", "contraception")
NAVAL = ("galleys", "sailing", "navigation", "ships_of_the_line", "ironclads", "dreadnoughts",
         "submarines", "carriers")
UPG = ["farming", "industry", "mining", "conscription", "inf.protection", "inf.weapons", "medicine",
       "fieldworks", "logistics", "art.weapons", "discipline", "drilling", "refining",
       "art.protection", "drill", "staffwork", "arm.weapons", "rkt.weapons", "art.mobility",
       "mil.protection", "inf.mobility", "mec.protection", "arm.protection",
       "atg.weapons", "atg.protection", "mtn.protection", "mtn.weapons", "grn.protection", "cav.protection"]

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
        if res > 50000:
            if d in RICHPRI: key = RICHPRI.index(d) * 1e7 + need
            elif d in NAVAL: key = 9e8 + need
            else: key = 5e8 + need
        else:
            w = 1.0
            if d in PRI: w = 0.75
            if d in FIRST: w = 0.45
            if d in NAVAL: w = 1.5
            key = need * w
        opens.append((key, need, d))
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
    rich = res > 15000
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
    if res > 5000: maxw = 12
    if res > 20000: maxw = 24
    if res > 100000: maxw = 40
    if res > 200000: maxw = 80
    if res > 300000: maxw = 120
    if len(works) >= maxw: return
    reserve = 500.0 + api.mem.get("save", 0) * 1.0
    if api.income < 0: reserve += 1500.0
    bord = api.border or {}
    if res > 100000 or not api.wars: bord = {}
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
    if res > 3000: lim = 5
    if res > 8000: lim = 9
    if res > 30000: lim = 14
    if res > 150000: lim = 30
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
    if api.t % 48 >= 6 or api.t < 2000: return
    res = api.stock.get("res", 0)
    if res < 20000: return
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

def _frontcap(api, units):
    if api.t % 24 >= 6: return
    mem = api.mem
    try:
        a = api.army(1) or {}
        fr = a.get("front") or {}
        hl = float(fr.get("holds") or 0)
    except Exception:
        return
    nb = max(1, len(api.border or {}))
    if hl <= 0: return
    cap = int(hl / nb * 1.1)
    if api.wars: cap = int(cap * 1.4)
    cap = max(60, min(400, cap))
    if abs(cap - mem.get("fcap", 0)) < 10: return
    uid = None
    for u in units:
        if u.get("front") and not u.get("expand") and not u.get("garrison"):
            uid = u["id"]; break
    if uid is None: return
    r = api.cmd("front %d max%d" % (uid, cap))
    if r.startswith("ok"):
        mem["fcap"] = cap
        api.count("front_cap")

def _navy(api):
    if api.t % 24 >= 6: return
    if "shp" not in (api.can_raise or []): return
    mem = api.mem
    if mem.get("nv_t", -999) > api.t: return
    provs = api.provs
    ncoast = 0
    for pid, p in provs.items():
        if p.get("owner") == "me" and p.get("coast"): ncoast += 1
    if ncoast == 0: return
    target = min(24, ncoast // 2 + 2)
    nshp = sum(1 for u in api.units if u.get("type") == "shp")
    nshp += mem.get("shp_pend", 0)
    if nshp >= target: return
    if api.stock.get("res", 0) < 2000: return
    ports = [c for c in (api.cities or []) if provs.get(c, {}).get("coast") and provs.get(c, {}).get("supplied")]
    if not ports: return
    k = 0
    for j in range(min(3, target - nshp)):
        if not _afford(api, "shp", 1, 500): break
        c = ports[(mem.get("nv_i", 0) + j) % len(ports)]
        r = api.cmd("recruit shp 1 P%d" % c)
        if r.startswith("ok"):
            k += 1; api.count("navy")
    mem["nv_i"] = mem.get("nv_i", 0) + 3
    mem["shp_pend"] = k
    mem["nv_t"] = api.t + 100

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

def _recruit(api, counts, armor_seen, nown, gneed):
    if len(api.units) > 0 and api.income < 2 and api.t > 48 and api.stock.get("res", 0) < 3000: return
    res = api.stock.get("res", 0)
    per = 40
    if len(api.units) > per * nown + 300: return
    if api.mem.get("rec_blk", -1) > api.t: return
    if api.t > 3000 and not api.wars and _overfed(api):
        api.count("rec_overfed"); return
    b = api.budget or {}
    try: us = float(b.get("upkeep_share") or 0)
    except Exception: us = 0.0
    try: nat = float(b.get("net_after_training") if b.get("net_after_training") is not None else api.income)
    except Exception: nat = api.income
    atwar = bool(api.wars)
    if api.t > 400:
        ucap = 0.55 if not atwar else 0.75
        if res < 3000: ucap -= 0.05
        if us > ucap and res < 20000:
            api.count("rec_upkeep_cap"); return
        if nat < 0 and res < -nat * 300:
            api.count("rec_bank_cap"); return
    pend = api.mem.get("rq", 0)
    save = api.mem.get("save", 0)
    extra = 200 + (1.0 if not atwar else 0.4) * save
    n = 3
    if res > 800: n = 5
    if res > 2500: n = 8
    if res > 6000: n = 14
    if res > 15000: n = 24
    if res > 40000: n = 40
    cities = _rcities(api)
    ci = api.mem.get("ci", 0)
    fails = 0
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
            elif k == 9: typ = _pick(api, ["atg", "art"])
            elif k in (4, 7): typ = _pick(api, ["mec", "mtn"])
            elif k == 5: typ = _pick(api, ["eng", "inf"])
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

def _refit(api):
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
        if not u.get("old"): continue
        if u.get("dom", 0) != 0: continue
        if not u.get("can_refit"): continue
        if u.get("path"): continue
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

def _diplo(api):
    mem = api.mem
    met = list(api.met or [])
    pacts = api.pacts or {}
    for o in (api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance"):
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
    newround = api.t - mem.get("dip_t", -1000) >= 48
    if newround: mem["dip_t"] = api.t
    pending = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
    sent = 0
    order = sorted(met, key=lambda f: 0 if f == "germania" else 1)
    for f in order:
        if sent >= 10: break
        if f in pending: continue
        p = pacts.get(f)
        if p is None or p.get("kind") == "truce":
            if not newround and f != "germania": continue
            r = api.cmd("offer %s pact" % f)
            if r.startswith("ok"): api.count("pact_offer")
            if f == "germania" and api.t - mem.get("gsay", -9999) >= 240:
                mem["gsay"] = api.t
                api.cmd("say germania Austral accepts lasting peace. We will make no attack on Germania; please accept our pact.")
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
        break

def _buysteel(api):
    if api.t % 24 >= 6: return
    st = api.stock
    if st.get("steel", 0) >= 1500 or st.get("res", 0) < 50000: return
    try:
        m = (api.market or {}).get("steel") or {}
        if (m.get("stock") or 0) >= 50 and (m.get("buy_price") or 99) < 14:
            if api.cmd("buy steel 50").startswith("ok"): api.count("mkt_steel")
    except Exception:
        pass

def _csv(ids):
    return ",".join(str(i) for i in ids)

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

def tick(api):
    mem = api.mem
    ops = mem.setdefault("ops", {})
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

    # no more offensive operations: hand any running ones back to the front
    if ops:
        ids = []
        for tk in list(ops.keys()):
            for i in ops[tk].get("u", []):
                if i in byid: ids.append(i)
        if ids: api.cmd("front " + _csv(ids))
        ops.clear()
        api.count("ops_cleared")
    mem["recpost"] = {}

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
    try: _navy(api)
    except Exception: api.count("navy_err")
    try: _frontcap(api, units)
    except Exception: api.count("fcap_err")
    try: _recruit(api, counts, armor_seen, nown, max(0, min(gneed, 40) - ngar))
    except Exception: api.count("rec_err")
    if t % 24 < 6:
        try: _diplo(api)
        except Exception: api.count("dip_err")
        try: _trade(api)
        except Exception: api.count("trade_err")
        try: _buysteel(api)
        except Exception: api.count("bs_err")

    if t % 12 < 6:
        try: _refit(api)
        except Exception: pass

    comb = [u for u in units if u["type"] != "rec"]
    gwant = min(gneed + ngar, max(5, int(len(comb) * 0.2)), 80)
    if ngar < gwant and t % 12 < 6:
        cand = []
        for u in comb:
            if u.get("garrison") or u.get("explore"): continue
            if u["state"] in ("routing", "assault", "preparing", "refitting", "shaken"): continue
            if u.get("fighting"): continue
            pri = 0 if u["type"] == "mil" else 2
            if u["prov"] in api.border and u["type"] != "mil": pri += 3
            cand.append((pri, u["id"]))
        cand.sort()
        sel = [i for p, i in cand[:gwant - ngar]]
        if sel:
            r = api.cmd("garrison " + _csv(sel))
            if r.startswith("ok"):
                api.count("garrison", len(sel))
                for i in sel: byid[i]["garrison"] = True

    pe = api.people or {}
    try:
        over = float(pe.get("over") or 0)
        adm = float(pe.get("admin") or 999)
    except Exception:
        over = 0.0; adm = 999.0
    can_expand = over <= 0 and nown < adm - 5 and bool(api.neutral_border)
    xt = mem.setdefault("xt", {})
    fr = []
    for u in units:
        if u.get("at_sea"): continue
        if u["type"] == "rec":
            if u["path"] or u.get("explore") or u.get("front"): continue
            if u["state"] == "routing": continue
            if api.unexplored and t - xt.get(str(u["id"]), -999) >= 48:
                xt[str(u["id"])] = t
                api.cmd("explore %d" % u["id"])
            continue
        if u.get("garrison"): continue
        if u["path"] or u.get("plan", -1) != -1: continue
        if u.get("front") or u.get("expand") or u.get("explore"): continue
        if u["state"] in ("routing", "assault", "preparing", "refitting"): continue
        if can_expand:
            r = api.cmd("expand %d" % u["id"])
            if r.startswith("ok"): continue
        fr.append(u["id"])
    if fr:
        api.cmd("front " + _csv(fr))
    if len(xt) > 200:
        for k in list(xt.keys()):
            if int(k) not in byid: del xt[k]
```
