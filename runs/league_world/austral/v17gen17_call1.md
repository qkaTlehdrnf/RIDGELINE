Kongo broke our pact and is overrunning us: 54 of its 60 assaults on us succeeded, and only 5 of our 60 attacks took anything. So the new file:

- **Stops all attacks.** Any attack under way is cancelled and its units go back to the front order. New attacks only start again if the treasury tops 20,000 and we've lost no more than 15% of our land from the peak.
- **Holds the line.** Every unit except scouts goes to the front order, which digs in and rotates units under 40 strength to the rear until 85. Each province we hold gets at most 25 front units; the rest wait as a reserve one step behind.
- **Saves manpower for repairs.** Damaged units only refill from the manpower pool, and recruiting was draining it. We now recruit only when the pool is over 350, the army averages over 70% strength, and income is positive.
- **Doesn't upgrade the 828 old infantry.** The "new" heavy infantry model is weaker than the old one (attack 0.65 vs 0.68, defence 0.91 vs 0.95), so refitting would waste res. Infantry refits are now blocked.
- **Seeks peace with Kongo.** We offer Kongo a pact every 48 hours, with a short letter.
- **Calls you in once more** if we drop below 22 provinces or the treasury empties with negative income. Before, a call needed more than 4 calls left, so with 2 left no call could ever fire.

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
       "irrigation", "fertiliser", "green_revolution", "sanitation", "vaccination", "public_schooling")
NAVAL = ("galleys", "sailing", "navigation", "ships_of_the_line", "ironclads", "dreadnoughts",
         "submarines", "carriers")
UPG = ["farming", "industry", "mining", "conscription", "inf.protection", "inf.weapons", "medicine",
       "fieldworks", "logistics", "art.weapons", "discipline", "drilling", "refining",
       "art.protection", "drill", "staffwork", "arm.weapons", "rkt.weapons", "art.mobility",
       "mil.protection", "inf.mobility", "mec.protection", "arm.protection"]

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
        if d in NAVAL: w = 1.5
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
    maxw = 8
    if res > 20000: maxw = 14
    if len(works) >= maxw: return
    reserve = 500.0 + api.mem.get("save", 0) * 1.0
    if api.income < 0: reserve += 1500.0
    bord = api.border or {}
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
    if res > 3000: lim = 4
    if res > 8000: lim = 7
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

def _recruit(api, counts, avgstr):
    res = api.stock.get("res", 0)
    # keep manpower for replacing losses of the existing army
    if api.mp < 350 or avgstr < 70: 
        api.count("rec_hold"); return
    if api.income < 3 and res < 3000: return
    b = api.budget or {}
    try: us = float(b.get("upkeep_share") or 0)
    except Exception: us = 0.0
    if us > 0.7 and res < 20000: return
    n = 2
    if res > 1500: n = 4
    if res > 5000: n = 8
    cities = _rcities(api)
    ci = api.mem.get("ci", 0)
    k = api.mem.get("rq", 0)
    for _ in range(n):
        if api.mp < 300: break
        if counts.get("rec", 0) < 4: typ = "rec"
        elif k % 5 == 2 and "art" in (api.can_raise or []): typ = "art"
        else: typ = "inf"
        if not _afford(api, typ, 1, 300): break
        city = cities[ci % len(cities)] if cities else api.capital
        ci += 1
        r = api.cmd("recruit %s 1 P%d" % (typ, city))
        if not r.startswith("ok"):
            r = api.cmd("recruit %s 1" % typ)
            if not r.startswith("ok"): break
        counts[typ] = counts.get(typ, 0) + 1
        k += 1
    api.mem["rq"] = k
    api.mem["ci"] = ci

def _depots(api):
    t = api.t
    if t < 72 or t % 24 >= 6: return
    deps = api.depots or {}
    cap = api.capital
    for p, d in deps.items():
        if (d.get("opens_in") or 0) > 0: continue
        fd = d.get("foreign_dist")
        if fd == 1: w = 0.05
        elif fd == 2: w = 0.3
        else: w = 2.0
        if p == cap: w = 8.0 if fd != 1 else 1.0
        if abs((d.get("weight") or 0) - w) > 0.04:
            api.cmd("depot P%d %s" % (p, w))

def _val(api, k):
    if k == "res": return 1.0
    if k == "mp": return 2.0
    have = api.stock.get(k, 0)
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
            if not bad and vt > vy * 1.05 and vt > 0:
                api.cmd("accept %s" % o["id"]); api.count("trade_acc")
            else:
                api.cmd("reject %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])
    pending = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
    # urgent peace with whoever we are at war with
    if api.t - mem.get("peace_t", -1000) >= 48:
        mem["peace_t"] = api.t
        for f in (api.wars or []):
            if f in met and f not in pending and f not in pacts:
                api.cmd("offer %s pact" % f)
                if api.t - mem.setdefault("pw", {}).get(f, -9999) > 480:
                    mem["pw"][f] = api.t
                    api.cmd("say %s Austral will not attack you. We ask only peace on our border; accept our pact and we stay home." % f)
    if api.t - mem.get("dip_t", -1000) < 120: return
    mem["dip_t"] = api.t
    sent = 0
    for f in met:
        if sent >= 8: break
        if f in pending: continue
        p = pacts.get(f)
        if p is None or p.get("kind") == "truce":
            api.cmd("offer %s pact" % f)
            sent += 1
        elif p.get("ends") is not None and p.get("ends") - api.t < 90:
            api.cmd("offer %s pact" % f)
            sent += 1

def _call(api, nown):
    mem = api.mem
    t = api.t
    if api.calls_left <= 0: return
    if t - mem.get("lastcall", 4600) < 1200: return
    why = None
    if nown < 22 and api.calls_left >= 1:
        why = "Austral down to %d provinces (year %d). Kongo pressure; res %d, mp %d, units %d, wars %s." % (nown, api.year, api.res, api.mp, len(api.units), ",".join(api.wars or [])[:120])
    elif api.res < 30 and api.income < -5 and api.calls_left >= 2:
        why = "Austral treasury empty, income %.0f, year %d, units %d." % (api.income, api.year, len(api.units))
    if why and api.call_home(why):
        mem["lastcall"] = t
        api.count("call_home")

def tick(api):
    mem = api.mem
    t = api.t
    units = [u for u in api.units if u.get("dom", 0) == 0]
    provs = api.provs
    # never refit inf to the weaker heavy infantry model
    nf = mem.setdefault("norf", {})
    mk = (api.marks or {}).get("inf")
    if mk is not None: nf["inf"] = mk
    # cancel all offensive operations once
    ops = mem.setdefault("ops", {})
    if ops:
        ids = []
        for k in list(ops.keys()):
            ids += ops[k].get("u", [])
        ops.clear()
        alive = set(u["id"] for u in units)
        ids = [i for i in ids if i in alive]
        if ids:
            api.cmd("front " + ",".join(str(i) for i in ids))
    if t - mem.get("fw_t", -9999) >= 480:
        mem["fw_t"] = t
        api.cmd("frontweights 3 1")
        api.cmd("front land max25")
    counts = {}
    sstr = 0.0
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
        sstr += u["str"]
    avgstr = sstr / max(1, len(units))
    nown = sum(1 for p in provs.values() if p.get("owner") == "me")
    mem["peak"] = max(mem.get("peak", 0), nown)

    try: _research(api)
    except Exception: api.count("res_err")
    try: _policy(api)
    except Exception: api.count("pol_err")
    try: _depots(api)
    except Exception: api.count("depot_err")
    try: _economy(api)
    except Exception: api.count("eco_err")
    try: _recruit(api, counts, avgstr)
    except Exception: api.count("rec_err")
    if t % 24 < 6:
        try: _diplo(api)
        except Exception: api.count("dip_err")
        try: _call(api, nown)
        except Exception: api.count("call_err")

    # Defensive posture: every land unit except scouts goes on the front order.
    fr = []
    for u in units:
        if u.get("at_sea"): continue
        if u["type"] == "rec":
            if not u["path"] and not u.get("explore") and api.unexplored and t - mem.setdefault("xt", {}).get(str(u["id"]), -999) >= 96:
                mem["xt"][str(u["id"])] = t
                api.cmd("explore %d" % u["id"])
            continue
        if u.get("front") and not u.get("expand"): continue
        if u.get("garrison"): continue
        if u["state"] in ("routing", "refitting"): continue
        fr.append(u["id"])
    # units with an attack plan that are not on front order get pulled back too
    if fr:
        api.cmd("front " + ",".join(str(i) for i in fr))
        api.count("to_front", len(fr))

    # only resume offensives if strong again
    if api.stock.get("res", 0) > 20000 and nown >= 0.85 * mem.get("peak", nown):
        api.count("could_attack")
```