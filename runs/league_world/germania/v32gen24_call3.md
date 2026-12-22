The army wins about four assaults in five and never loses ground, so the limits are elsewhere. Changes:
- More simultaneous operations and targets, bigger stacks against Persia. Harsh land on the road to an enemy capital is no longer skipped (this may have shielded Siberia).
- Populous land is preferred. Conquest stops just short of overreach 1, where realms break up, and resumes with each new age.
- Warships are raised to protect sea trade from pirates; I had none.
- Development is allowed on thinner populations; surplus steel and oil are sold.
- Recruiting is capped lower, and money is kept back for the next discovery.
- Refits only when a new model is really better.
- No calls remain, so call and land-purchase code is gone.

```python
TERR = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
ARTT = ("art", "rkt")
ASLT = ("inf", "grn", "eng", "mec", "arm", "hvt", "mtn", "mot", "cav")
LATE_AGES = ("industrial", "great-war", "modern", "space")
OIL_AGES = ("great-war", "modern", "space")

def _sig(x):
    if x < -30: return 0.0
    if x > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-x))

def _td(pr):
    return TERR.get(str(pr.get("terrain", "p"))[:1].lower(), 1.0)

def _bon(u):
    b = u.get("bonus", 0) or 0
    if 0 < b <= 0.76:
        b = b * 100.0
    return b

def _gname(tg):
    return "op" + "".join(chr(97 + int(c)) for c in str(int(tg)))

def _ids(li):
    return ",".join(str(i) for i in li)

def _ok(r):
    return str(r).startswith("ok")

def _pact(pacts, f):
    return f in pacts and not pacts[f].get("broken_by")

def _xy(provs, p):
    pr = provs.get(p, {})
    return (pr.get("x", 0) or 0, pr.get("y0", 0) or 0)

def _over(api):
    return (api.people or {}).get("over", 0) or 0

def _pwin(api, ast, ds, pr, bon, rd, heavy, dirs):
    m = api.model or {}
    w = m.get("w"); mu = m.get("mean"); sd = m.get("std")
    lr = math.log((ast + 1.0) / (ds + 1.0))
    if not w or not mu or not sd or len(w) < 8:
        return _sig(1.2 * lr + 0.8 * (rd - 0.6) + 0.8 * bon / 100.0 - 0.35 * (pr.get("fort", 0) or 0))
    x = [lr, _td(pr), pr.get("fort", 0) or 0, 1.0 if pr.get("city") else 0.0, bon / 100.0, rd, heavy, dirs]
    z = m.get("b", 0)
    for k in range(8):
        z += w[k] * (x[k] - mu[k]) / (sd[k] or 1.0)
    return _sig(z)

DISC = ["iron_working", "siege_engines", "masonry", "roads", "irrigation", "horse_riding", "crop_rotation",
        "galleys", "pikes_crossbows", "trebuchet", "sailing", "stirrup", "banking", "gunpowder", "matchlock",
        "navigation", "steam_power", "rifling", "railways", "public_schooling", "vaccination", "steel_guns",
        "sanitation", "grenadiers", "field_engineering", "dragoons", "castles", "machine_guns", "combustion",
        "fertiliser", "heavy_artillery", "tanks", "anti_tank_guns",
        "hillmen", "assault_rifles", "mechanisation", "green_revolution", "antibiotics", "rocket_artillery",
        "flight", "heavy_armour", "composite_armour", "jet_engines", "bombers", "rocketry", "satellites",
        "ballistic_missiles", "guided_weapons"]

RESEARCH_ORDER = ["industry", "farming", "conscription", "staffwork", "art.weapons", "logistics", "inf.weapons",
                  "inf.protection", "mining", "medicine", "discipline", "drill",
                  "art.protection", "grn.weapons", "arm.weapons", "atg.weapons", "cav.weapons", "eng.weapons",
                  "inf.mobility", "art.mobility", "refining", "drilling",
                  "grn.protection", "mec.weapons", "mec.protection", "rkt.weapons",
                  "arm.protection", "hvt.weapons", "hvt.protection",
                  "atg.protection", "fieldworks", "rkt.protection", "cav.protection", "eng.protection",
                  "mtn.weapons", "mot.weapons", "arm.mobility", "mec.mobility"]

def _afford(api, cost, reserve=0):
    st = api.stock or {}
    if not isinstance(cost, dict):
        return api.res >= (cost or 0) + reserve
    for k, v in cost.items():
        if k in ("hours", "mp"):
            continue
        have = api.res if k == "res" else st.get(k, 0)
        if (have or 0) < (v or 0) + (reserve if k == "res" else 0):
            return False
    return True

def _disc_price(info):
    need = info.get("res_now")
    if need is None:
        c = info.get("cost") or {}
        need = c.get("res", 9999) if isinstance(c, dict) else 9999
    return need or 0

def _research(api, mem):
    rs = api.research or []
    busy = set(r[0] for r in rs)
    tree = api.tree or {}
    reserve = 100
    save = 0
    started = bool(api.discovery)
    for d in DISC:
        info = tree.get(d)
        if not info or d in busy or info.get("status") != "open":
            continue
        need = _disc_price(info)
        if not started and len(rs) < 2:
            if api.res >= need + reserve:
                if _ok(api.cmd("research " + d)):
                    busy.add(d); api.count("disc_" + d[:12])
                    started = True
                continue
            save = need + 200       # nothing else may eat the price of the next discovery
            break
        # one is running: in the late ages put the price of the next one aside in time
        if str(api.age) in LATE_AGES:
            save = need + 200
        break
    mem["save"] = save
    if len(busy) >= 2:
        return
    tech = api.tech or {}
    tries = 0
    for line in RESEARCH_ORDER:
        if len(busy) >= 2 or tries >= 8:
            break
        info = tech.get(line)
        if not info or line in busy or info.get("status") != "open":
            continue
        cost = info.get("cost")
        if cost is None:
            continue
        tries += 1
        if _afford(api, cost, reserve + 150):
            if _ok(api.cmd("research " + line)):
                busy.add(line)

def _policies(api, mem):
    if api.t % 24 != 6:
        return
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    inc = (api.income_by or {}).get("res", api.income) or 0
    want = {}
    if pol.get("family") != "equality":
        # many children until schooling opens the better choice
        want["family"] = "equality" if "equality" in (can.get("family") or []) else "natalist"
    if inc > 80:
        want["health"] = "public"
    sv = pol.get("service")
    if api.mp < 2000 and api.res > 3000 and inc > 150:
        want["service"] = "mass"
    elif sv == "mass" and (inc < 40 or api.mp > 20000):
        want["service"] = "standard"
    elif api.mp > 30000:
        # men stand idle: leave them at the plough
        want["service"] = "light"
    elif sv == "light" and api.mp < 10000:
        want["service"] = "standard"
    if str(api.age) in LATE_AGES:
        n = pe.get("provinces", 0) or 0
        done = pe.get("integrated", 0) or 0
        want["rule"] = "autonomy" if n - done > 0.2 * max(1, n) else "direct"
    else:
        want["rule"] = "assimilate"
    for area, ch in want.items():
        if pol.get(area) != ch and ch in (can.get(area) or []):
            if _ok(api.cmd("policy %s %s" % (area, ch))):
                api.count("pol_" + ch)

def _economy(api, mem, provs):
    t = api.t
    if t % 12 != 0:
        return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = 16 if api.res > 3000 else 5
    if api.res > 10000:
        maxw = 40
    if api.res > 100000:
        maxw = 80
    room_w = maxw - len(works)
    if room_w <= 0:
        return
    busy = set(w[1] for w in works if len(w) > 1)
    st = api.stock or {}
    inc = (api.income_by or {}).get("res", api.income) or 0
    if inc < 3 and api.res < 5000:
        return
    # works pay back within a few months of days: they may use half of what is saved up
    res_reserve = (1000 if api.res > 3000 else 150) + 0.5 * (mem.get("save", 0) or 0)
    wealthy = api.res > 6000
    hot = set()
    for u in api.units or []:
        if u.get("fighting"):
            hot.add(u["prov"])
    rows = {}
    for p in (eco.get("provs") or []):
        rows[p.get("prov")] = p
    cands = []
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or pid in busy or pid in hot or not pr.get("supplied", True):
            continue
        p = rows.get(pid)
        if p is None:
            if pr.get("harsh"):
                continue
            p = {"prov": pid, "dev": 0, "infra": 0, "room": 2.0 if pr.get("city") else 1.0,
                 "agg": 1, "base": pr.get("y", 0) or 0, "city": pr.get("city"),
                 "dev_cost": {"res": 50, "coal": 8}, "infra_cost": {"res": 30, "steel": 6},
                 "can_dev": True, "can_infra": True}
        base = p.get("base", 0) or 0
        dev = p.get("dev", 0) or 0
        sc = base * (1.3 if p.get("city") else 1.0) * (p.get("agg", 1) or 1) - 0.4 * dev
        cands.append((-sc, pid, p))
    cands.sort(key=lambda z: (z[0], z[1]))
    n = 0; bad = 0
    for _, pid, p in cands[:500]:
        if n >= room_w or bad >= 12:
            break
        dev = p.get("dev", 0) or 0
        infra = p.get("infra", 0) or 0
        room = p.get("room", 0) or 0
        ppl = provs.get(pid, {}).get("people")
        # a level is worth its full price with 50 thousand people behind it; with money idle half of that will do
        manned = ppl is None or ppl >= (50.0 * dev + 22 if wealthy else 50.0 * (dev + 1) - 10)
        lim = room + (0.5 if wealthy else 0.0)
        if p.get("can_dev") and p.get("dev_cost") is not None and dev + 1 <= lim and dev < 6 and manned:
            if _afford(api, p["dev_cost"], res_reserve):
                if _ok(api.cmd("develop P%d" % pid)):
                    api.count("develop"); n += 1
                    continue
                bad += 1
        if p.get("can_infra") and p.get("infra_cost") is not None and infra < 3 \
                and (dev + 1 > room or infra == 0) and (st.get("steel", 0) or 0) > 60:
            if _afford(api, p["infra_cost"], res_reserve):
                if _ok(api.cmd("build P%d" % pid)):
                    api.count("build"); n += 1
                else:
                    bad += 1

def _links(api, mem, provs):
    if api.t % 24 != 18:
        return
    known = set(api.known or [])
    st = api.stock or {}
    kind = None
    save = mem.get("save", 0) or 0
    if "railways" in known and (st.get("steel", 0) or 0) > 300 and api.res > 4000 + save:
        kind = "rail"
    elif "roads" in known and api.res > 1500 + save:
        kind = "road"
    if not kind:
        return
    border = sorted((api.border or {}).keys())
    deps = [d for d, i in (api.depots or {}).items() if not i.get("opens_in")]
    if not border or not deps:
        return
    done = mem.setdefault("lkd", {})
    for key in list(done.keys()):
        if api.t - done[key] > 1200:
            del done[key]
    m = 5 if api.res > 20000 else 3
    n = 0
    for b in border:
        if n >= m:
            break
        bx, by = _xy(provs, b)
        d = min(deps, key=lambda q: abs(_xy(provs, q)[0] - bx) + abs(_xy(provs, q)[1] - by))
        key = "%s%d-%d" % (kind, d, b)
        if d == b or key in done:
            continue
        n += 1
        done[key] = api.t
        if _ok(api.cmd("%s P%d P%d" % (kind, d, b))):
            api.count("link_" + kind)

def _depots(api, mem, provs):
    t = api.t
    if t % 48 != 18:
        return
    deps = api.depots or {}
    nown = (api.people or {}).get("provinces", 0) or 0
    # every depot also adds ten provinces to what the realm can administer
    limit = min(48, max(14, nown // 11))
    if len(deps) >= limit or api.res < 300:
        return
    over = any((i.get("load", 0) or 0) > 0.8 * (i.get("capacity", 30) or 30) for i in deps.values())
    if not over and _over(api) <= 0 and api.res <= 5000 and len(deps) >= 2:
        return
    border = set((api.border or {}).keys())
    dpts = [(_xy(provs, d)[0], _xy(provs, d)[1],
             (info.get("load", 0) or 0) / float(info.get("capacity", 30) or 30)) for d, info in deps.items()]
    cands = []
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pid in border or pid in deps or pr.get("harsh"):
            continue
        if any(n in border for n in pr.get("nbrs", [])):
            continue
        x, y = _xy(provs, pid)
        dm = 99; ld = 0
        if dpts:
            dm, ld = min((math.hypot(x - a, y - b), l) for a, b, l in dpts)
        if dm < 11:
            continue
        sc = min(dm, 60) + (25 if pr.get("city") else 0) + 20 * min(5.0, ld)
        cands.append((-sc, pid, x, y))
    cands.sort()
    todo = 3 if api.res > 5000 else 1
    placed = []
    for _, pid, x, y in cands:
        if len(placed) >= todo or len(deps) + len(placed) >= limit:
            break
        if any(math.hypot(x - a, y - b) < 18 for a, b in placed):
            continue
        if not _ok(api.cmd("depot P%d" % pid)):
            break
        api.count("depot_open")
        placed.append((x, y))

def _depot_weights(api, mem):
    # keep the treasury away from the front: exposed depots hold little
    if api.t % 48 != 30:
        return
    deps = api.depots or {}
    if len(deps) < 2:
        return
    for d, info in deps.items():
        if info.get("opens_in"):
            continue
        fd = info.get("foreign_dist")
        if info.get("exposed") or fd == 1:
            w = 1
        elif fd == 2:
            w = 3
        elif fd == 3:
            w = 6
        else:
            w = 12
        if d == api.capital:
            w *= 2
        cur = info.get("weight")
        try:
            if cur is not None and abs(float(cur) - w) < 0.01:
                continue
        except Exception:
            pass
        if _ok(api.cmd("depot P%d %d" % (d, w))):
            api.count("depot_weight")

def _market(api, mem):
    t = api.t
    if not api.met:
        return
    st = api.stock or {}
    mk = api.market or {}
    age = str(api.age)
    if api.res > 6000 and t % 24 == 0:
        rich = api.res > 20000
        big = api.res > 200000
        wants = [("steel", 20000 if big else (1500 if rich else 400)), ("coal", 8000 if big else (800 if rich else 400))]
        if age in OIL_AGES:
            wants += [("oil", 10000 if big else 1500), ("rare", 3000 if big else 300),
                      ("rubber", 3000 if big else 300)]
        for g, want in wants:
            have = st.get(g, 0) or 0
            if have >= want:
                continue
            stock = (mk.get(g) or {}).get("stock", 0) or 0
            n = int(min(want - have, stock * 0.8, api.res * 0.05 / 14.0))
            if n >= 20 and _ok(api.cmd("buy %s %d" % (g, n))):
                api.count("buy_" + g)
    if t % 24 != 6 or api.res > 200000:
        return
    # what lies idle for centuries is worth more as money now; stocks are built up again before engines come
    late = age in LATE_AGES
    keeps = (("steel", 30000 if late else 10000), ("oil", 40000 if late else 5000),
             ("rare", 6000 if late else 2500), ("rubber", 5000 if late else 2500), ("coal", 9000 if late else 6000))
    for g, keep in keeps:
        have = st.get(g, 0) or 0
        if have > keep + 50:
            if _ok(api.cmd("sell %s %d" % (g, int(min(600, have - keep))))):
                api.count("sell_" + g)

def _navy(api, mem, provs):
    # without warships pirates take three quarters of the sea trade; each ship keeps two harbours safe
    if api.t % 120 != 0 or "shp" not in set(api.can_raise or []):
        return
    if api.res < 2000 + (mem.get("save", 0) or 0):
        return
    have = sum(1 for u in (api.units or []) if u.get("type") == "shp")
    want = 22 if "navigation" in set(api.known or []) else 8
    if have >= want:
        return
    if mem.get("shpn", 0) >= 6 * want:
        return              # they keep being sunk: no more good money after bad
    ports = [c for c in (api.cities or []) if provs.get(c, {}).get("coast") and provs.get(c, {}).get("supplied")]
    if not ports:
        api.count("navy_noport")
        return
    k = mem.get("shpk", 0)
    c = (api.unit_costs or {}).get("shp") or {"res": 19, "mp": 4}
    for j in range(min(4, want - have)):
        if not _afford(api, c, 1000):
            break
        if _ok(api.cmd("recruit shp 1 P%d" % ports[(k + j) % len(ports)])):
            api.count("recruit_shp")
            mem["shpn"] = mem.get("shpn", 0) + 1
    mem["shpk"] = k + 4

def _refit(api, mem, units, in_op):
    # pay for a new model only when it is really better than the one last paid for
    if api.t % 48 != 30 or (api.old_units or 0) <= 0 or api.res < 1500:
        return
    rec = mem.setdefault("rf", {})
    marks = api.marks or {}
    old = {}
    for u in units:
        if u.get("old") and u.get("can_refit") and u["id"] not in in_op and not u.get("fighting"):
            old.setdefault(u["type"], []).append(u)
    st = dict(api.stock or {})
    st["res"] = api.res - 1000 - (mem.get("save", 0) or 0)
    for typ in sorted(old, key=lambda k: -len(old[k])):
        s = (api.stats or {}).get(typ)
        if not s:
            continue
        val = (s.get("atk", 0) or 0) + (s.get("dfn", 0) or 0)
        mk = marks.get(typ)
        r = rec.get(typ)
        if r and r[0] != mk and val < 1.05 * r[1]:
            api.count("refit_skip")
            continue
        cost = (api.refit_cost or {}).get(typ) or {}
        n = min(len(old[typ]), 2500)
        for g, v in cost.items():
            if isinstance(v, (int, float)) and v > 0:
                n = min(n, int(max(0, st.get(g, 0) or 0) / v))
        if n < 1:
            continue
        li = sorted(old[typ], key=lambda u: -u["rdy"])[:n]
        if _ok(api.cmd("refit " + _ids([u["id"] for u in li]))):
            rec[typ] = [mk, val]
            api.count("refit_n", n)
            for g, v in cost.items():
                if isinstance(v, (int, float)):
                    st[g] = (st.get(g, 0) or 0) - v * n

def _sites(api, provs):
    # cities close behind the front, so that new units do not march across the realm
    li = []
    for c, d in (api.city_dist or {}).items():
        if d is None:
            d = 50
        if d < 2:
            continue
        pr = provs.get(c, {})
        if pr.get("owner") != "me" or not pr.get("supplied") or pr.get("harsh"):
            continue
        li.append((d, c))
    li.sort()
    return [c for d, c in li[:6] if d < 50] or [api.capital]

def _raise(api, mem, sites, typ, n):
    k = mem.get("site", 0)
    mem["site"] = k + 1
    c = sites[k % len(sites)]
    if _ok(api.cmd("recruit %s %d P%d" % (typ, n, c))):
        return True
    if c != api.capital:
        return _ok(api.cmd("recruit %s %d P%d" % (typ, n, api.capital)))
    return False

def _times(c, n):
    return dict((k, (v or 0) * n) for k, v in c.items() if isinstance(v, (int, float)))

def _recruit(api, mem, units, armour_seen, provs):
    can = set(api.can_raise or ["inf", "mil", "rec"])
    bud = api.budget or {}
    net = bud.get("net", api.income) or 0
    dl = bud.get("days_left")
    save = (mem.get("save", 0) or 0) if len(units) > 3000 else 0
    rich = api.res > 30000 + save
    if net < 0 and dl is not None and dl < 40:
        api.count("rec_pause_budget")
        return
    sites = _sites(api, provs)
    # cheap militia to hold down restless land once one unit is no longer enough
    if rich and str(api.age) in LATE_AGES and "mil" in can and api.mp > 8000:
        nmil = sum(1 for u in units if u["type"] == "mil")
        want = min(mem.get("garneed", 0), 8000)
        c = (api.unit_costs or {}).get("mil") or {"res": 3, "mp": 8}
        for _ in range(3):
            if nmil >= want or not _afford(api, _times(c, 20), 20000 + save):
                break
            if not _raise(api, mem, sites, "mil", 20):
                break
            nmil += 20
            api.count("recruit_mil", 20)
    field = sum(1 for u in units if not u.get("garrison") and u["type"] != "mil") if rich else len(units)
    cap_n = 1200 + 140 * max(8, len(api.border or {}))
    if api.res > 100000:
        cap_n *= 2
    elif rich:
        cap_n *= 1.3
    if field > cap_n:
        api.count("rec_cap")
        return
    share = bud.get("upkeep_share") or 0
    if not rich and share > 0.6 and len(units) > 200:
        api.count("rec_pause_upkeep")
        return
    nat = bud.get("net_after_training")
    if not rich and nat is not None and nat < 0.1 * max(1, (bud.get("income") or 1)):
        api.count("rec_pause_nat")
        return
    nrec = sum(1 for u in units if u["type"] == "rec")
    reserve = (20000 if rich else (150 if api.res > 600 else 70)) + save
    n = 14 if api.res > 3000 else (8 if api.res > 500 else 5)
    batch = 1
    if rich:
        batch = 4
    if api.res > 300000:
        batch = 8
    # guns take 4 men, a foot unit 9: with money idle and men short, raise guns
    short_men = api.mp < 1500 and api.res > 2000
    nart = sum(1 for u in units if u["type"] in ARTT)
    if short_men and nart < 0.4 * len(units):
        cyc = ["art", "art", "inf", "art", "cav", "art", "grn"]
    else:
        cyc = ["art", "inf", "grn", "inf", "art", "cav", "art", "inf", "arm", "eng", "mec"]
    if armour_seen:
        cyc = cyc + ["atg", "atg"]
    mpres = 30
    for _ in range(n):
        if nrec < 6:
            typ = "rec"
        else:
            if net < 1 and len(units) > 40 and not rich:
                return
            k = mem.get("cyc", 0)
            mem["cyc"] = k + 1
            typ = cyc[k % len(cyc)]
            if typ == "art" and "rkt" in can and k % 2 == 0:
                typ = "rkt"
            if typ == "arm" and "hvt" in can and k % 3 == 0:
                typ = "hvt"
            if typ not in can:
                typ = "inf"
        c = (api.unit_costs or {}).get(typ) or {"res": 8, "mp": 9}
        bn = batch if typ != "rec" else 1
        if not _afford(api, _times(c, bn), reserve) or api.mp < (c.get("mp", 9) or 0) * bn + mpres:
            typ = "inf"; bn = 1
            c = (api.unit_costs or {}).get(typ) or {"res": 8, "mp": 9}
            if not _afford(api, c, reserve) or api.mp < (c.get("mp", 9) or 0) + mpres:
                return
        if not _raise(api, mem, sites, typ, bn):
            return
        api.count("recruit_" + typ, bn)
        if typ == "rec":
            nrec += 1

def _trim(api, units, in_op):
    if api.t % 96 != 42:
        return
    bud = api.budget or {}
    net = bud.get("net", 0) or 0
    dl = bud.get("days_left")
    if net >= 0 or (dl is not None and dl > 60):
        return
    c = [u for u in units if u["id"] not in in_op and not u.get("fighting") and u["type"] != "rec"
         and not u.get("garrison") and u["state"] in ("ready", "digging")]
    c.sort(key=lambda u: (0 if u.get("old") else 1, 0 if u["type"] == "mil" else 1, u["str"]))
    ids = [u["id"] for u in c[:max(1, int(len(units) * 0.03))]]
    if ids and _ok(api.cmd("disband " + _ids(ids))):
        api.count("disband", len(ids))

def _seen(api):
    # strength seen (in units) of every faction
    on = api.owner_name or {}
    s = {}
    for p, e in (api.enemy or {}).items():
        f = on.get(p)
        if f and f != api.me:
            s[f] = s.get(f, 0) + (e.get("str", 0) or 0) / 100.0
    return s

def _strong(api, seen, units):
    # strong = an army we would not beat with the whole of ours to spare
    lim = 0.35 * max(100, len(units))
    return set(f for f, s in seen.items() if s > lim)

def _capitals(api):
    # known capitals by the name of the faction that holds the ground
    on = api.owner_name or {}
    r = {}
    for p in (api.enemy_capitals or {}).values():
        f = on.get(p)
        if f and f != api.me:
            r[f] = p
    return r

def _on_road(provs, caps, f, b):
    # within some five provinces of its owner's capital
    c = caps.get(f)
    if c is None or c not in provs:
        return False
    cx, cy = _xy(provs, c)
    x, y = _xy(provs, b)
    return math.hypot(x - cx, y - cy) <= 30.0

def _diplomacy(api, mem, provs, strong, seen, nunits):
    t = api.t
    pacts = api.pacts or {}
    met = api.met or []
    on = api.owner_name or {}
    wars = set(api.wars or [])
    cnt = {}
    for p, f in on.items():
        cnt[f] = cnt.get(f, 0) + 1
    border = list((api.border or {}).keys())
    nb = set()
    for a in border:
        for b in provs.get(a, {}).get("nbrs", []):
            f = on.get(b)
            if f and f != api.me and f not in strong:
                nb.add(f)
    cur = [f for f in (mem.get("targets") or []) if f in nb]
    age = t - mem.get("tset2", -9999)
    # weakest army for the most land, nearest capital first; the rest stay under pact
    if age >= 96 or (nb and not cur):
        idle = t - max(mem.get("lastop", -999), mem.get("tset3", -999)) > 400 and not mem.get("ops")
        room = 2
        if nunits > 2000: room = 3
        if nunits > 6000: room = 4
        if _over(api) > 0.9: room = 2
        if wars & strong: room = 1
        caps = _capitals(api)
        cands = []
        for f in nb:
            sc = (seen.get(f, 0) + 5.0) / (min(cnt.get(f, 0), 120) + 8.0)
            c = caps.get(f)
            if c is not None and c in provs and border:
                cx, cy = _xy(provs, c)
                d = min(math.hypot(_xy(provs, a)[0] - cx, _xy(provs, a)[1] - cy) for a in border)
                sc *= 0.3 + min(d, 60.0) / 40.0
            else:
                sc *= 1.8
            if f in cur:
                sc *= 3.0 if idle else 0.4
            elif f in wars:
                sc *= 0.6
            cands.append((sc, f))
        cands.sort()
        new = []
        load = 0.0
        for sc, f in cands:
            if len(new) >= room:
                break
            if new and load + seen.get(f, 0) > 0.3 * nunits:
                continue
            new.append(f)
            load += seen.get(f, 0)
        if set(new) != set(cur):
            api.count("retarget")
            mem["tset3"] = t
        cur = new
        mem["tset2"] = t
    targets = set(cur)
    mem["targets"] = list(cur)
    # a target's pact is left to run out; only a very long one is broken
    for f in targets:
        if _pact(pacts, f):
            e = pacts[f].get("ends")
            if e is None or e - t > 260:
                api.cmd("break %s" % f)
                api.count("break_pact")
    val = {"res": 1.0, "mp": 1.5, "steel": 0.6, "oil": 0.3, "rare": 1.0, "coal": 0.8, "rubber": 0.3}
    if api.res > 100000:
        val = {"res": 1.0, "mp": 2.0, "steel": 12.0, "oil": 8.0, "rare": 12.0, "coal": 6.0, "rubber": 8.0}
    for o in (api.offers_in or []):
        good = False
        if o.get("kind") in ("pact", "alliance"):
            good = o.get("frm") not in targets
        elif o.get("kind") == "trade":
            tgv = o.get("they_give") or {}
            ygv = o.get("you_give") or {}
            tg = sum(val.get(k, 1) * (v or 0) for k, v in tgv.items() if isinstance(v, (int, float)))
            yg = sum(val.get(k, 1) * (v or 0) for k, v in ygv.items() if isinstance(v, (int, float)))
            sells_land = any(k not in val for k in ygv)
            good = not sells_land and tg >= 1.1 * yg and _afford(api, ygv, 20) and (ygv.get("mp") or 0) <= 0
        api.cmd("%s %s" % ("accept" if good else "reject", o["id"]))
    if t % 24 == 0:
        out = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
        sent = mem.setdefault("psent", {})
        for f in met:
            if f in targets or f in out:
                continue
            if _pact(pacts, f):
                e = pacts[f].get("ends")
                if e is None or e - t > 90:
                    continue
            if t - sent.get(f, -999) < (24 if f in strong or f in nb else 72):
                continue
            # dated pacts, so that they can be left to lapse later
            api.cmd("offer %s pact 240" % f)
            sent[f] = t

def _garrison(api, mem, units, in_op, garrison, provs):
    if api.t % 24 != 6:
        return
    need = 0
    for pr in provs.values():
        if pr.get("owner") != "me":
            continue
        g = pr.get("integ")
        if (g is not None and g < 0.99) or (pr.get("unrest") or 0) > 0.05:
            need += max(1, int(pr.get("garrison_need") or 1))
    mem["garneed"] = need
    ngar = sum(1 for u in units if u.get("garrison"))
    want = min(need, int(len(units) * 0.35))
    if ngar >= want:
        return
    border = set((api.border or {}).keys())
    cands = []
    for u in units:
        if u["type"] not in ("mil", "inf") or u.get("garrison") or u["id"] in in_op or u["id"] in garrison:
            continue
        if u.get("expand") or u.get("explore") or u.get("fighting"):
            continue
        if u["state"] in ("routing", "shaken", "assault", "preparing", "refitting"):
            continue
        cands.append(((0 if u["type"] == "mil" else 2) + (1 if u["prov"] in border else 0), u["id"]))
    cands.sort()
    ids = [i for _, i in cands[:min(want - ngar, 500 if api.res > 50000 else 200)]]
    if ids and _ok(api.cmd("garrison " + _ids(ids))):
        api.count("gar_assign", len(ids))

def _fcmd(api, ids):
    # units massed against a target go back to that border, the others to the whole front;
    # max100 is about half of what a province feeds, the surplus waits one step behind
    mem = api.mem
    targets = mem.get("targets") or []
    left = list(ids)
    for f, li in (mem.get("mass") or {}).items():
        if f not in targets:
            continue
        s = set(li)
        part = [i for i in left if i in s]
        if part and _ok(api.cmd("front %s vs %s" % (_ids(part), f))):
            ps = set(part)
            left = [i for i in left if i not in ps]
    if left:
        return api.cmd("front %s max100" % _ids(left))
    return "ok"

def _mass(api, mem, units, byid, provs, in_op, held, seen):
    # bring the idle rear to the borders of the targets while their pacts run out
    mass = mem.setdefault("mass", {})
    targets = mem.get("targets") or []
    for f in list(mass.keys()):
        if f not in targets:
            ids = [i for i in mass[f] if i in byid and i not in in_op and i not in held
                   and byid[i].get("front") and not byid[i].get("expand")]
            del mass[f]
            if ids:
                api.cmd("front %s max100" % _ids(ids))
    if api.t % 24 != 12 and mem.get("massed") == sorted(targets):
        return
    mem["massed"] = sorted(targets)
    fronts = api.fronts or {}
    used = set()
    total = 0
    for f in list(mass.keys()):
        mass[f] = [i for i in mass[f] if i in byid and not byid[i].get("garrison")]
        used.update(mass[f])
        total += len(mass[f])
    border = set((api.border or {}).keys())
    for f in targets:
        info = fronts.get(f) or {}
        fp = info.get("provs") or []
        pts = [_xy(provs, p) for p in fp]
        if not pts:
            continue
        have = mass.setdefault(f, [])
        # never more than the border can feed
        want = int(min(3000, 220 * len(pts), max(300, 3.5 * seen.get(f, 0) + 300)))
        want = min(want, len(have) + int(0.65 * len(units)) - total)
        if want - len(have) < 10:
            continue
        c = []
        for u in units:
            i = u["id"]
            if i in used or i in in_op or i in held or not u.get("front") or u.get("expand"):
                continue
            if u["prov"] in border or u.get("fighting") or u["str"] < 70:
                continue
            if u["type"] not in ASLT and u["type"] not in ARTT:
                continue
            x, y = _xy(provs, u["prov"])
            c.append((min(abs(x - a) + abs(y - b) for a, b in pts), i))
        c.sort()
        ids = [i for _, i in c[:want - len(have)]]
        if ids and _ok(api.cmd("front %s vs %s" % (_ids(ids), f))):
            have.extend(ids)
            used.update(ids)
            total += len(ids)
            api.count("massed", len(ids))
        elif ids:
            api.count("mass_refused")

def _done(api, ops, key, byid, in_op):
    op = ops[key]
    ids = [i for i in op["art"] + op["inf"] + op.get("rec", []) if i in byid]
    if ids:
        _fcmd(api, ids)
    for i in ids:
        in_op.discard(i)
    del ops[key]

def _prep(api, op, ids):
    bya = {}
    for i in ids:
        a = op["asg"].get(str(i))
        if a is not None:
            bya.setdefault(a, []).append(i)
    ok = []
    for a, li in bya.items():
        if _ok(api.cmd("prepare %s P%d" % (_ids(li), op["b"]))):
            ok += li
    return ok

def _blacklist(mem, b, t):
    mem.setdefault("bl", {})[str(b)] = t

def _short_guns(api):
    # guns that cannot reach the next province must go in with the infantry
    r = ((api.stats or {}).get("art") or {}).get("range", 2.7) or 2.7
    return r < 5.5

def _defence(enemy, tg, pr):
    e = enemy.get(tg)
    if e:
        return (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
    return 0 if pr.get("visible") else 150

def _manage_ops(api, mem, ops, units, byid, provs, enemy, on, pacts, in_op, strong, wars, garrison):
    t = api.t
    shortg = _short_guns(api)
    for key in list(ops.keys()):
        op = ops[key]
        tg = op["b"]
        op["art"] = [i for i in op["art"] if i in byid]
        op["inf"] = [i for i in op["inf"] if i in byid]
        op["rec"] = [i for i in op.get("rec", []) if i in byid]
        pr = provs.get(tg, {})
        f = on.get(tg)
        if pr.get("owner") == "me":
            api.count("op_won")
            mem["lastop"] = t
            _done(api, ops, key, byid, in_op); continue
        if _pact(pacts, f) or t - op["t0"] > 700 or len(op["inf"]) < 3 \
                or (f in strong and f not in wars and op["ph"] != "go"):
            api.count("op_abort")
            _blacklist(mem, tg, t)
            _done(api, ops, key, byid, in_op); continue
        ph = op["ph"]
        inf = op["inf"]
        ds = _defence(enemy, tg, pr)
        if ph == "gather":
            at = [i for i in inf if byid[i]["prov"] == op["asg"].get(str(i)) and not byid[i]["path"]]
            if len(at) >= 0.85 * len(inf) or t - op["t0"] > 150:
                if len(at) < 4:
                    api.count("op_nogather")
                    _done(api, ops, key, byid, in_op); continue
                ok = _prep(api, op, at)
                if len(ok) < 4:
                    api.count("op_noprep")
                    _blacklist(mem, tg, t)
                    _done(api, ops, key, byid, in_op); continue
                oks = set(ok)
                rest = [i for i in inf if i not in oks]
                if rest:
                    _fcmd(api, rest)
                    for i in rest:
                        in_op.discard(i)
                op["inf"] = ok
                api.cmd("group %s %s" % (_gname(tg), _ids(ok)))
                arts = [i for i in op["art"] if not byid[i]["path"]]
                if arts:
                    api.cmd("hold " + _ids(arts))
                op["ph"] = "siege"; op["t1"] = t
        elif ph == "siege":
            redo = [i for i in inf if not byid[i]["path"] and byid[i]["prov"] == op["asg"].get(str(i))
                    and byid[i]["state"] != "preparing" and _bon(byid[i]) <= 0 and byid[i].get("plan") != tg]
            if redo:
                _prep(api, op, redo)
            n = float(len(inf))
            bon = sum(_bon(byid[i]) for i in inf) / n
            rd = sum(byid[i]["rdy"] for i in inf) / 100.0 / n
            # a gun that goes in counts for more than its strength
            ast = sum(byid[i]["str"] * (1.4 if byid[i]["type"] in ARTT else 1.0) for i in inf)
            heavy = sum(1 for i in inf if byid[i]["type"] in ("eng", "arm")) / n
            dirs = len(set(op["asg"].get(str(i)) for i in inf))
            p = _pwin(api, ast, ds, pr, bon, rd, heavy, dirs)
            age = t - op["t1"]
            fm = (1.0 + 0.25 * (pr.get("fort", 0) or 0)) * _td(pr)
            go = False
            # overwhelming odds need no long plan
            if rd >= 0.6 and age >= 6 and ast >= 5.0 * ds * fm:
                go = True
            if rd >= 0.65 and age >= 18:
                if ds <= 40 or (bon >= 30 and p >= 0.6) or (bon >= 50 and p >= 0.45):
                    go = True
            if age >= 96 and rd >= 0.55 and p >= 0.38 and ast >= 2.0 * ds and bon >= 10:
                go = True
            if go:
                force = list(inf)
                if shortg:
                    force += op["art"]
                api.cmd("move %s P%d" % (_ids(force), tg))
                api.count("op_launch")
                mem["lastop"] = t
                op["ph"] = "go"; op["t2"] = t
            elif age >= 200:
                api.count("op_timeout")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op)
        elif ph == "go":
            t2 = op.get("t2", t)
            el = t - t2
            ast = sum(byid[i]["str"] for i in inf)
            if el > 330 or (el >= 48 and ast < 0.7 * ds) or ast / float(len(inf)) < 30:
                api.count("op_fail")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op); continue
            mem["lastop"] = t
            if el > 0 and el % 24 == 0:
                # assaults last for days: tired units go back, fresh ones follow
                worn = [i for i in inf if byid[i]["str"] < 40 or (byid[i]["rdy"] < 8 and byid[i]["prov"] != tg)]
                srcs = set(op["asg"].values())
                fresh = [u for u in units if u["prov"] in srcs and u["id"] not in in_op and u["id"] not in garrison
                         and not u["path"] and not u.get("garrison") and not u.get("expand")
                         and (u["type"] in ASLT or (shortg and u["type"] in ARTT))
                         and u["str"] >= 70 and u["rdy"] >= 65 and u["state"] in ("ready", "digging")]
                fresh.sort(key=lambda u: (0 if u["type"] in ARTT else 1, -u["rdy"]))
                room = max(0, min(80, 500 - len(inf)))
                new = [u["id"] for u in fresh[:room]]
                if ds <= 40:
                    new = new[:6]
                if len(worn) < len(inf) + len(new) - 3 and worn:
                    ws = set(worn)
                    op["inf"] = [i for i in inf if i not in ws]
                    _fcmd(api, worn)
                    for i in worn:
                        in_op.discard(i)
                if new and _ok(api.cmd("move %s P%d" % (_ids(new), tg))):
                    api.count("op_wave")
                    for i in new:
                        op["asg"][str(i)] = byid[i]["prov"]
                        op["inf"].append(i)
                        in_op.add(i)
                stuck = [i for i in op["inf"] if not byid[i]["path"] and byid[i]["prov"] != tg
                         and i not in new and byid[i]["str"] >= 40 and byid[i]["rdy"] >= 40
                         and byid[i]["state"] not in ("routing", "shaken")]
                if stuck:
                    api.cmd("move %s P%d" % (_ids(stuck), tg))

def _too_big(api, pb):
    # at twice what we can administer the realm breaks up: stop short of it,
    # and on the way there take only populous land
    ov = _over(api)
    if ov >= 0.93:
        return True
    if ov < 0.7:
        return False
    return (pb.get("people") or 0) < ((api.people or {}).get("world_mean") or 0)

def _walkin(api, mem, ops, units, provs, enemy, on, pacts, in_op, held, strong, wars):
    # enemy provinces next door that we see to be empty: three units simply walk in
    t = api.t
    if t % 12 != 0:
        return
    walk = mem.setdefault("walk", {})
    for k in list(walk.keys()):
        if t - walk[k] > 60:
            del walk[k]
    tb = set(op["b"] for op in ops.values())
    keep = set((api.enemy_capitals or {}).values()) | set((api.enemy_depots or {}).keys())
    caps = _capitals(api)
    todo = {}
    for a in (api.border or {}):
        pa = provs.get(a)
        if not pa or pa.get("owner") != "me":
            continue
        for b in pa.get("nbrs", []):
            pb = provs.get(b)
            if not pb or pb.get("owner") != "enemy" or not pb.get("visible") or b in enemy or b in tb:
                continue
            f = on.get(b)
            if not f or _pact(pacts, f) or (f in strong and f not in wars) or str(b) in walk:
                continue
            if b not in keep:
                if _too_big(api, pb) or (pb.get("harsh") and not _on_road(provs, caps, f, b)):
                    continue
            todo.setdefault(a, []).append(b)
    if not todo:
        return
    here = {}
    for u in units:
        if u["prov"] in todo and u["type"] in ASLT and not u["path"] and u["id"] not in in_op \
                and u["id"] not in held and not u.get("garrison") and not u.get("expand") \
                and not u.get("fighting") and u["str"] >= 60 and u["rdy"] >= 40 \
                and u["state"] in ("ready", "digging"):
            here.setdefault(u["prov"], []).append(u)
    n = 0
    for a, li in todo.items():
        us = here.get(a, [])
        us.sort(key=lambda u: (0 if u["type"] == "cav" else 1, -u["rdy"]))
        for b in li:
            if n >= 20 or len(us) < 4:
                break
            if str(b) in walk:
                continue
            ids = [u["id"] for u in us[:3]]
            us = us[3:]
            if _ok(api.cmd("move %s P%d" % (_ids(ids), b))):
                walk[str(b)] = t
                in_op.update(ids)
                n += 1
                mem["lastop"] = t
                api.count("walkin")

def _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, garrison, strong, wars):
    t = api.t
    nu = len(units)
    maxops = 6 if nu < 2000 else (12 if nu < 6000 else 20)
    if len(ops) >= maxops or len(in_op) > 0.6 * nu:
        return
    caps = set((api.enemy_capitals or {}).values())
    capof = _capitals(api)
    edep = set((api.enemy_depots or {}).keys())
    targets = set(mem.get("targets") or [])
    bl = mem.get("bl", {})
    tb = set(op["b"] for op in ops.values())
    shortg = _short_guns(api)
    late = t > 12000 or api.res > 100000
    wm = float((api.people or {}).get("world_mean") or 0)
    seen = {}
    for a in (api.border or {}):
        pa = provs.get(a)
        if not pa or pa.get("owner") != "me" or not pa.get("supplied", True):
            continue
        for b in pa.get("nbrs", []):
            if b in tb or t - bl.get(str(b), -9999) < 120 or str(b) in mem.get("walk", {}):
                continue
            pb = provs.get(b)
            if pb and pb.get("owner") == "enemy":
                seen.setdefault(b, []).append(a)
    cands = []
    for b, srcs in seen.items():
        pb = provs[b]
        f = on.get(b)
        if _pact(pacts, f):
            continue
        if f in strong and f not in wars:
            api.count("skip_strong")
            continue
        fort = pb.get("fort", 0) or 0
        prize = b in caps or b in edep
        if (pb.get("harsh") or fort >= 3) and not late and not prize and not _on_road(provs, capof, f, b):
            continue
        if not prize and _too_big(api, pb):
            api.count("skip_big")
            continue
        ds = _defence(enemy, b, pb)
        td = _td(pb)
        val = (pb.get("y", 0) or 0) + 2 * (pb.get("steel", 0) or 0) + 2 * (pb.get("oil", 0) or 0) \
            + 3 * (pb.get("rare", 0) or 0) + (4 if pb.get("city") else 0)
        if wm > 0:
            # a ruler draws on people, not on acres
            val += 6.0 * min(3.0, (pb.get("people") or 0) / wm)
        if b in caps:
            val += 80
        if b in edep:
            val += 60
        if f in targets:
            val += 25
        c = capof.get(f)
        if c is not None and c in provs:
            # the road to the capital comes first
            cx, cy = _xy(provs, c)
            x, y = _xy(provs, b)
            val += 24.0 * (1.0 - min(60.0, math.hypot(x - cx, y - cy)) / 60.0)
        sc = val - ds / 100.0 - 6 * (td - 1.0) - 4 * fort + 6 * min(4, len(srcs))
        if pb.get("harsh"):
            sc -= 8
        cands.append((-sc, b, srcs, ds))
    if not cands:
        api.count("ops_nocand")
        return
    cands.sort(key=lambda z: (z[0], z[1]))
    pool = []
    for u in units:
        if u["id"] in in_op or u["id"] in garrison or u.get("expand") or u.get("explore") or u.get("garrison"):
            continue
        if not (u.get("front") or (not u["path"] and u["state"] == "ready")):
            continue
        if u["str"] < 70 or u["rdy"] < 50 or u.get("fighting") or u["state"] in ("routing", "shaken", "refitting"):
            continue
        if u["type"] not in ARTT and u["type"] not in ASLT:
            continue
        x, y = _xy(provs, u["prov"])
        pool.append((u, x, y))
    made = 0
    for _, b, srcs, ds in cands[:24]:
        if len(ops) >= maxops or len(in_op) > 0.6 * nu or made >= 6:
            break
        pb = provs[b]
        srcs = sorted(srcs, key=lambda a: -((provs[a].get("stock", 0) or 0)))[:5]
        # a source feeds an assault only from its store: spread the stack by stock
        room = {}
        for a in srcs:
            room[a] = int(min(200, max(30, (provs[a].get("stock", 0) or 0) / 4.0)))
        pts = [(a, _xy(provs, a)[0], _xy(provs, a)[1]) for a in srcs]
        near_i = []; near_a = []
        for u, ux, uy in pool:
            if u["id"] in in_op:
                continue
            d = min(abs(ux - ax) + abs(uy - ay) for a, ax, ay in pts)
            if d > 60:
                continue
            if u["type"] in ARTT and not shortg:
                near_a.append((d, u["id"], u))
            else:
                # guns first among those equally near
                near_i.append((d - (8 if u["type"] in ARTT else 0), u["id"], u))
        near_i.sort(key=lambda z: (z[0], z[1])); near_a.sort(key=lambda z: (z[0], z[1]))
        fm = 1.0 + 0.4 * (pb.get("fort", 0) or 0)
        td = _td(pb) + (0.25 if pb.get("city") else 0)
        full = max(3.0 * ds * fm * td, 800)
        need = min(full, 100.0 * sum(room.values()), 60000)
        if need < 1.5 * ds:
            api.count("op_nosupply")
            continue
        pick = []; s = 0
        for d, i, u in near_i:
            if s >= need:
                break
            pick.append(u); s += u["str"]
        if len(pick) < 6 or s < max(0.6 * need, 1.5 * ds):
            api.count("op_short")
            continue
        # each unit to the nearest source that still has room
        bya = {}
        asg = {}
        tot = float(sum(room.values()))
        quota = dict((a, int(len(pick) * room[a] / tot) + 1) for a in srcs)
        for u in pick:
            ux, uy = _xy(provs, u["prov"])
            free = [z for z in pts if quota[z[0]] > 0] or pts
            a = min(free, key=lambda z: abs(ux - z[1]) + abs(uy - z[2]))[0]
            quota[a] -= 1
            bya.setdefault(a, []).append(u)
            asg[str(u["id"])] = a
            in_op.add(u["id"])
        for a, li in bya.items():
            here = [u["id"] for u in li if u["prov"] == a and not u["path"]]
            hs = set(here)
            away = [u["id"] for u in li if u["id"] not in hs]
            if here:
                api.cmd("hold " + _ids(here))
            if away:
                api.cmd("move %s P%d" % (_ids(away), a))
        a0 = srcs[0]
        arts = [u["id"] for d, i, u in near_a[:60]]
        if arts:
            api.cmd("move %s P%d" % (_ids(arts), a0))
            in_op.update(arts)
        recs = []
        for u in units:
            if u["type"] == "rec" and u["id"] not in in_op and not u.get("fighting") and u.get("supplied", True):
                api.cmd("move %d P%d" % (u["id"], a0))
                in_op.add(u["id"]); recs.append(u["id"])
                break
        api.count("op_new")
        made += 1
        mem["lastop"] = t
        ops[str(b)] = {"b": b, "inf": [u["id"] for u in pick], "art": arts,
                       "rec": recs, "asg": asg, "t0": t, "ph": "gather"}

def _claims(api, mem, units, byid, provs, enemy, in_op, garrison):
    # free land next door, and across the water once we have ships: small parties sized to the locals
    t = api.t
    claimed = mem.setdefault("claim", {})
    for k in list(claimed.keys()):
        pr = provs.get(int(k), {})
        if pr.get("owner") != "neutral" or t - claimed[k][1] > 200 or claimed[k][0] not in byid:
            del claimed[k]
    busy = set()
    for v in claimed.values():
        busy.add(v[0])
        if len(v) > 2:
            busy.update(v[2])
    if len(claimed) >= 10 or _over(api) > 0.5:
        return busy
    targ = {}
    for a in (api.neutral_border or []):
        for b in provs.get(a, {}).get("nbrs", []):
            targ[b] = 40
    if (api.transport_speed or 0) > 0:
        for b in (api.overseas or {}):
            targ.setdefault(b, 80)
    li = []
    for b, reach in targ.items():
        pb = provs.get(b)
        if not pb or pb.get("owner") != "neutral" or pb.get("harsh") or str(b) in claimed or b in enemy:
            continue
        li.append((reach, -((pb.get("y", 0) or 0) + (4 if pb.get("city") else 0)), b))
    li.sort()
    if not li:
        return busy
    free = [u for u in units if u["type"] in ("inf", "mil", "cav", "mot", "mtn") and not u["path"]
            and u["id"] not in in_op and u["id"] not in garrison and u["id"] not in busy
            and not u.get("garrison") and not u.get("fighting") and u.get("supplied", True)
            and u["str"] >= 60 and u["rdy"] >= 40 and u["state"] in ("ready", "digging")]
    for reach, _, b in li[:4]:
        pb = provs[b]
        bx, by = _xy(provs, b)
        loc = pb.get("locals") or 0
        if not isinstance(loc, (int, float)):
            loc = 200
        n = int(min(24, max(4 if reach < 50 else 6, 3 * loc / 100.0 + 1)))
        ds = []
        for u in free:
            ux, uy = _xy(provs, u["prov"])
            d = math.hypot(ux - bx, uy - by)
            if d < reach:
                ds.append((d, u["id"]))
        ds.sort()
        ids = [i for _, i in ds[:n]]
        if len(ids) < min(n, 4):
            continue
        if _ok(api.cmd("move %s P%d" % (_ids(ids), b))):
            claimed[str(b)] = (ids[0], t, ids)
            busy.update(ids)
            s = set(ids)
            free = [u for u in free if u["id"] not in s]
            api.count("claim_sea" if reach > 50 else "claim_land")
    return busy

def _capital_guard(api, mem, units, byid, provs, enemy, in_op):
    cap = api.capital
    cp = provs.get(cap, {})
    garrison = set(i for i in mem.get("gar", []) if i in byid)
    pacts = api.pacts or {}
    on = api.owner_name or {}
    near = set(cp.get("nbrs", []))
    for n in list(near):
        near.update(provs.get(n, {}).get("nbrs", []))
    threat = cap in enemy or any(p in near and not _pact(pacts, on.get(p)) for p in enemy)
    if threat and len(garrison) < 6:
        cands = sorted([u for u in units if u["type"] in ("inf", "grn", "mil", "eng", "atg")
                        and u["id"] not in garrison and u["id"] not in in_op and u["str"] > 50],
                       key=lambda u: 0 if u["prov"] == cap else 1)
        for u in cands[:6 - len(garrison)]:
            if u["prov"] == cap:
                api.cmd("fortify %d" % u["id"])
            else:
                api.cmd("move %d P%d" % (u["id"], cap))
            garrison.add(u["id"])
    elif not threat and garrison and api.t % 48 == 0:
        _fcmd(api, list(garrison))
        garrison = set()
    else:
        for i in garrison:
            u = byid[i]
            if u["prov"] == cap and not u["path"] and u["state"] == "ready":
                api.cmd("fortify %d" % i)
    mem["gar"] = list(garrison)
    return garrison

def _idle(api, mem, units, provs, in_op, garrison, busyc):
    t = api.t
    far = mem.get("far", [])
    if t % 24 == 0:
        cx, cy = _xy(provs, api.capital)
        ns = []
        for pid, pr in provs.items():
            if pr.get("owner") == "neutral" and not pr.get("harsh"):
                d = abs((pr.get("x", 0) or 0) - cx) + abs((pr.get("y0", 0) or 0) - cy)
                val = (pr.get("y", 0) or 0) + (pr.get("mp", 0) or 0) + 2 * ((pr.get("steel", 0) or 0)
                      + (pr.get("oil", 0) or 0) + (pr.get("rare", 0) or 0)) + (4 if pr.get("city") else 0)
                ns.append((-val + 0.03 * d, pid))
        ns.sort()
        far = [p for _, p in ns[:10]]
        mem["far"] = far
    # room left in the realm goes to the enemy's populous land before thin free land
    full = _over(api) > 0.5
    if full:
        back = [u["id"] for u in units if u.get("expand") and not u.get("fighting") and u["id"] not in in_op]
        if back:
            _fcmd(api, back)
    nexp = sum(1 for u in units if u.get("expand"))
    cap_exp = 0 if full else 40
    can_expand = bool(api.neutral_border) or bool(far)
    idle_front = []
    k = mem.get("fk", 0)
    for u in units:
        i = u["id"]
        if i in in_op or i in garrison or i in busyc:
            continue
        if u.get("explore") or u.get("front") or u.get("expand") or u.get("garrison"):
            continue
        if u["path"] or u["state"] in ("routing", "shaken", "preparing", "assault", "refitting"):
            continue
        if u["type"] == "rec":
            if api.unexplored:
                api.cmd("explore %d" % i)
            else:
                idle_front.append(i)
            continue
        if u["type"] == "mil" and t > 3000 and api.res > 50000:
            continue        # waits where it was raised for the daily garrison order
        if can_expand and nexp < cap_exp and u["type"] in ("cav", "inf", "mil", "mot", "mtn", "mec"):
            r = ""
            if far and (not api.neutral_border or k % 3 == 0):
                r = api.cmd("expand %d P%d" % (i, far[(k // 3) % len(far)]))
            if not _ok(r):
                api.cmd("expand %d" % i)
            k += 1
            nexp += 1
        else:
            idle_front.append(i)
    mem["fk"] = k
    if idle_front:
        _fcmd(api, idle_front)

def tick(api):
    mem = api.mem
    t = api.t
    units = [u for u in (api.units or []) if u.get("dom", 0) == 0 and not u.get("at_sea")]
    provs = api.provs or {}
    enemy = api.enemy or {}
    pacts = api.pacts or {}
    on = api.owner_name or {}
    wars = set(api.wars or [])
    if not mem.get("v4"):
        # new orders: look at the choice of targets again at once, keeping a lean to the present ones
        mem["v4"] = 1
        mem["tset2"] = -9999
        mem["tset3"] = t
    try:
        seen = _seen(api)
        strong = _strong(api, seen, units)
    except Exception:
        seen = {}; strong = set()
        api.count("err_strong")
    if not mem.get("fw"):
        api.cmd("frontweights 4 0.4")
        mem["fw"] = 1
    ops = mem.setdefault("ops", {})
    for k in list(ops.keys()):
        if "inf" not in ops[k]:
            del ops[k]
    in_op = set()
    for op in ops.values():
        for i in op["inf"] + op["art"] + op.get("rec", []):
            in_op.add(int(i))
    byid = {}
    for u in units:
        byid[u["id"]] = u

    armour_seen = False
    for e in enemy.values():
        ty = e.get("types") or {}
        if isinstance(ty, dict) and (ty.get("arm") or ty.get("hvt") or ty.get("mec")):
            armour_seen = True
            break

    try: _research(api, mem)
    except Exception: api.count("err_research")
    try: _policies(api, mem)
    except Exception: api.count("err_policy")
    try: _economy(api, mem, provs)
    except Exception: api.count("err_econ")
    try: _links(api, mem, provs)
    except Exception: api.count("err_links")
    try: _depots(api, mem, provs)
    except Exception: api.count("err_depots")
    try: _depot_weights(api, mem)
    except Exception: api.count("err_dweight")
    try: _market(api, mem)
    except Exception: api.count("err_market")
    try: _navy(api, mem, provs)
    except Exception: api.count("err_navy")
    try: _refit(api, mem, units, in_op)
    except Exception: api.count("err_refit")
    try: _recruit(api, mem, units, armour_seen, provs)
    except Exception: api.count("err_recruit")
    try: _trim(api, units, in_op)
    except Exception: api.count("err_trim")
    try: _diplomacy(api, mem, provs, strong, seen, len(units))
    except Exception: api.count("err_dip")

    garrison = set(mem.get("gar", []))
    try: garrison = _capital_guard(api, mem, units, byid, provs, enemy, in_op)
    except Exception: api.count("err_guard")
    try: _garrison(api, mem, units, in_op, garrison, provs)
    except Exception: api.count("err_garrison")
    busyc = set()
    try: busyc = _claims(api, mem, units, byid, provs, enemy, in_op, garrison)
    except Exception: api.count("err_claims")
    held = garrison | busyc
    try: _mass(api, mem, units, byid, provs, in_op, held, seen)
    except Exception: api.count("err_mass")
    try: _manage_ops(api, mem, ops, units, byid, provs, enemy, on, pacts, in_op, strong, wars, held)
    except Exception: api.count("err_ops")
    try: _walkin(api, mem, ops, units, provs, enemy, on, pacts, in_op, held, strong, wars)
    except Exception: api.count("err_walkin")
    try: _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, held, strong, wars)
    except Exception: api.count("err_newops")
    try: _idle(api, mem, units, provs, in_op, garrison, busyc)
    except Exception: api.count("err_idle")
```
