The army starves because it is stacked: 400 units stand where supply feeds a fraction of that. Changes:
- Exhausted assaults are called off and spent units withdraw to provinces with spare supply. Every 12 h, stacks above what a province feeds are thinned into the interior.
- The front limit follows real supply capacity, and recruiting stops while the army exceeds it.
- More depots, roads and infrastructure near the front; idle money goes into development.
- One target at a time: the neighbour with the most weakly held border provinces. A pact near its end is allowed to lapse rather than broken.
- Assault size is limited by the stores of the launching provinces, and troops must be rested.
- Calls home are saved for real trouble.

```python
TERR = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
ARTT = ("art", "rkt")
ASLT = ("inf", "grn", "eng", "mec", "arm", "hvt", "mtn", "mot", "cav")
LATE_AGES = ("industrial", "great-war", "modern", "space")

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

def _over(api):
    # overreach that matters: early on one unit holds a province, so growth is not braked
    if api.t < 20000:
        return 0.0
    return (api.people or {}).get("over", 0) or 0.0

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
        "pikes_crossbows", "trebuchet", "stirrup", "castles", "banking", "gunpowder", "matchlock",
        "steam_power", "rifling", "railways", "public_schooling", "vaccination", "steel_guns", "grenadiers",
        "field_engineering", "sanitation", "dragoons", "combustion", "machine_guns", "fertiliser",
        "heavy_artillery", "anti_tank_guns", "tanks",
        "hillmen", "assault_rifles", "mechanisation", "rocket_artillery", "flight", "heavy_armour",
        "green_revolution", "composite_armour", "jet_engines", "bombers", "rocketry", "satellites",
        "ballistic_missiles", "guided_weapons", "galleys", "sailing", "navigation", "antibiotics"]

RESEARCH_ORDER = ["industry", "logistics", "farming", "staffwork", "inf.weapons", "art.weapons",
                  "conscription", "mining", "inf.protection", "medicine", "discipline", "drill",
                  "art.protection", "grn.weapons", "arm.weapons", "atg.weapons", "refining", "drilling",
                  "inf.mobility", "grn.protection", "mec.weapons", "mec.protection", "rkt.weapons",
                  "arm.protection", "hvt.weapons", "hvt.protection", "cav.weapons", "eng.weapons",
                  "atg.protection", "fieldworks", "rkt.protection", "cav.protection", "eng.protection",
                  "mtn.weapons", "mot.weapons", "arm.mobility", "mec.mobility", "art.mobility"]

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

def _research(api):
    rs = api.research or []
    if len(rs) >= 2:
        return
    busy = set(r[0] for r in rs)
    tree = api.tree or {}
    reserve = 40 if api.t < 300 else 100
    if not api.discovery:
        for d in DISC:
            if len(busy) >= 2:
                return
            info = tree.get(d)
            if not info or d in busy or info.get("status") != "open":
                continue
            need = info.get("res_now")
            if need is None:
                c = info.get("cost") or {}
                need = c.get("res", 9999) if isinstance(c, dict) else 9999
            if api.res >= (need or 0) + reserve:
                if str(api.cmd("research " + d)).startswith("ok"):
                    busy.add(d); api.count("disc_" + d[:12])
            break
    if len(busy) >= 2:
        return
    tech = api.tech or {}
    tries = 0
    for line in RESEARCH_ORDER:
        if len(busy) >= 2 or tries >= 4:
            break
        info = tech.get(line)
        if not info or line in busy or info.get("status") != "open":
            continue
        cost = info.get("cost")
        if cost is None:
            continue
        tries += 1
        if _afford(api, cost, reserve + 150):
            if str(api.cmd("research " + line)).startswith("ok"):
                busy.add(line)

def _policies(api, mem):
    if api.t % 96 != 54:
        return
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    if pol.get("family") != "equality" and "equality" in (can.get("family") or []):
        if str(api.cmd("policy family equality")).startswith("ok"):
            api.count("pol_equality")
    inc = (api.income_by or {}).get("res", api.income) or 0
    if pol.get("health") != "public" and "public" in (can.get("health") or []) and inc > 80:
        if str(api.cmd("policy health public")).startswith("ok"):
            api.count("pol_health")
    # one unit holds a province before the industrial age: press integration then.
    # Later no garrison holds a nation for ever: calm it instead.
    rule = None
    if str(api.age) in LATE_AGES:
        n = pe.get("provinces", 0) or 0
        done = pe.get("integrated", 0) or 0
        rule = "autonomy" if n - done > 0.2 * max(1, n) else "direct"
    elif api.t >= 500:
        rule = "assimilate"
    if rule and pol.get("rule") != rule and rule in (can.get("rule") or []):
        if str(api.cmd("policy rule " + rule)).startswith("ok"):
            api.count("pol_" + rule)

def _economy(api, mem, provs):
    t = api.t
    if t < 36 or t % 24 != 12:
        return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = 12 if api.res > 1000 else 5
    if api.res > 50000:
        maxw = 40
    if api.res > 300000:
        maxw = 150
    if len(works) >= maxw:
        return
    busy = set(w[1] for w in works if len(w) > 1)
    border = set((api.border or {}).keys())
    st = api.stock or {}
    steel = st.get("steel", 0) or 0
    coal = st.get("coal", 0) or 0
    inc = (api.income_by or {}).get("res", api.income) or 0
    if inc < 3 and api.res < 5000:
        return
    res_reserve = 400 if t > 1500 else 150
    if api.res > 5000:
        res_reserve = 1000
    steel_floor = 30 if t < 13000 else 250
    n = 0
    # streets and yards at the front and at the depots first: they carry the supplies
    if api.res > res_reserve + 200:
        need = []
        deps = set((api.depots or {}).keys())
        for pid in border | deps:
            pr = provs.get(pid, {})
            if pr.get("owner") != "me" or not pr.get("supplied") or pid in busy:
                continue
            if (pr.get("infra", 0) or 0) >= 1:
                continue
            need.append((0 if pid in deps else 1, pr.get("holds", 0) or 0, pid))
        need.sort()
        for _, _, pid in need[:3]:
            if steel <= steel_floor + 6 or n >= maxw - len(works):
                break
            if str(api.cmd("build P%d" % pid)).startswith("ok"):
                api.count("build_supply"); n += 1; steel -= 6
                busy.add(pid)
    cands = []
    listed = set()
    for p in (eco.get("provs") or []):
        pid = p.get("prov")
        listed.add(pid)
        if pid in busy or pid in border:
            continue
        pr = provs.get(pid, {})
        if pr and not pr.get("supplied", True):
            continue
        base = p.get("base", 0) or 0
        dev = p.get("dev", 0) or 0
        sc = base * (1.3 if p.get("city") else 1.0) * (p.get("agg", 1) or 1) - 0.4 * dev
        cands.append((-sc, pid, p))
    cands.sort(key=lambda z: z[0])
    dmax = 6 if api.res > 3000 else 5
    look = len(cands) if api.res > 100000 else 40
    for _, pid, p in cands[:look]:
        if n >= maxw - len(works):
            break
        dev = p.get("dev", 0) or 0
        room = p.get("room", 0) or 0
        hands = provs.get(pid, {}).get("dev_hands")
        if p.get("can_dev") and dev + 1 <= room and dev < dmax and (hands is None or dev + 1 <= hands + 0.5):
            c = p.get("dev_cost") or {"res": 50 * (dev + 1), "coal": 8 * (dev + 1)}
            if _afford(api, c, res_reserve) and coal >= (c.get("coal", 0) or 0):
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    api.count("develop"); n += 1
                    coal -= c.get("coal", 0) or 0
                    continue
        if dev + 1 > room and p.get("can_infra") and (p.get("infra", 0) or 0) < 3 and steel > steel_floor:
            c = p.get("infra_cost") or {"res": 30, "steel": 6}
            if _afford(api, c, res_reserve + 10):
                if str(api.cmd("build P%d" % pid)).startswith("ok"):
                    api.count("build"); n += 1
                    steel -= c.get("steel", 0) or 0
    # land with no development at all is not in that list: give it a first level when there is money
    if api.res < 1200:
        return
    raw = []
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or pid in listed or pid in busy or pid in border:
            continue
        if not pr.get("supplied") or pr.get("harsh") or (pr.get("dev") or 0) > 0:
            continue
        hands = pr.get("dev_hands")
        if hands is not None and hands < 0.5:
            continue
        raw.append((-(pr.get("y", 0) or 0), pid))
    raw.sort()
    for _, pid in raw:
        if n >= maxw - len(works) or coal < 8:
            break
        if not str(api.cmd("develop P%d" % pid)).startswith("ok"):
            break
        api.count("develop_raw"); n += 1; coal -= 8

def _links(api, mem, provs):
    t = api.t
    if t < 1000 or t % 24 != 18:
        return
    known = set(api.known or [])
    st = api.stock or {}
    kind = None
    if "railways" in known and (st.get("steel", 0) or 0) > 1500 and api.res > 4000:
        kind = "rail"
    elif "roads" in known and api.res > 800:
        kind = "road"
    if not kind:
        return
    border = sorted((api.border or {}).keys())
    deps = [d for d, i in (api.depots or {}).items() if not i.get("opens_in")]
    if not border or not deps:
        return
    k = mem.get("lk", 0)
    m = 5 if api.res > 100000 else 3
    for j in range(min(m, len(border))):
        b = border[(k + j) % len(border)]
        pb = provs.get(b, {})
        bx = pb.get("x", 0) or 0; by = pb.get("y0", 0) or 0
        d = min(deps, key=lambda q: abs((provs.get(q, {}).get("x", 0) or 0) - bx) + abs((provs.get(q, {}).get("y0", 0) or 0) - by))
        if d == b:
            continue
        r = api.cmd("%s P%d P%d" % (kind, d, b))
        if str(r).startswith("ok"):
            api.count("link_" + kind)
    mem["lk"] = k + m

def _hops(provs, srcs, own, limit=99):
    # steps over my own land from the nearest of the given provinces
    dist = {}
    cur = []
    for s in srcs:
        if s in own:
            dist[s] = 0
            cur.append(s)
    d = 0
    while cur and d < limit:
        d += 1
        nxt = []
        for a in cur:
            for b in provs[a].get("nbrs", []):
                if b in own and b not in dist:
                    dist[b] = d
                    nxt.append(b)
        cur = nxt
    return dist

def _depots(api, mem, provs):
    t = api.t
    if t < 48 or t % 24 != 18:
        return
    deps = api.depots or {}
    nown = (api.people or {}).get("provinces", 0) or 0
    # +10 provinces administered per depot, and short ways for the carts to the front
    limit = min(48, max(9, nown // 12))
    if len(deps) >= limit or api.res < 600:
        return
    own = set(p for p, pr in provs.items() if pr.get("owner") == "me")
    border = set((api.border or {}).keys())
    todo = 3 if api.res > 5000 else (2 if api.res > 1500 else 1)
    sites = [d for d in deps if d in own]
    for _ in range(todo):
        if len(sites) >= limit:
            break
        old = _hops(provs, sites, own)
        best = None
        for pid in own:
            pr = provs[pid]
            if pid in border or pid in sites or not pr.get("supplied") or pr.get("harsh"):
                continue
            if (pr.get("unrest") or 0) > 0.6 or old.get(pid, 9) < 2:
                continue
            new = _hops(provs, [pid], own, 5)
            gain = 0.0
            for q, h in new.items():
                o = old.get(q, 20)
                if h < o:
                    gain += (1.0 / (1 + h) - 1.0 / (1 + o)) * (3.0 if q in border else 1.0)
            if pr.get("city"):
                gain *= 1.25
            if best is None or gain > best[0]:
                best = (gain, pid)
        if best is None or best[0] < 1.2:
            break
        if not str(api.cmd("depot P%d 1" % best[1])).startswith("ok"):
            break
        api.count("depot_open")
        sites.append(best[1])

def _depot_weights(api, mem):
    # keep the treasury away from the front: exposed depots hold little
    t = api.t
    if t < 60 or t % 48 != 30:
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
        if str(api.cmd("depot P%d %d" % (d, w))).startswith("ok"):
            api.count("depot_weight")

def _market(api, mem):
    t = api.t
    if t < 48 or not api.met:
        return
    st = api.stock or {}
    mk = api.market or {}
    if api.res > 20000 and t > 3000:
        big = api.res > 200000
        wants = [("steel", 20000 if big else 1500), ("coal", 8000 if big else 800)]
        if str(api.age) in ("great-war", "modern", "space"):
            wants += [("oil", 10000 if big else 1000), ("rare", 3000 if big else 300),
                      ("rubber", 3000 if big else 300)]
        for g, want in wants:
            have = st.get(g, 0) or 0
            if have >= want:
                continue
            stock = (mk.get(g) or {}).get("stock", 0) or 0
            n = int(min(want - have, stock * 0.8, api.res * 0.05 / 14.0))
            if n >= 5:
                if str(api.cmd("buy %s %d" % (g, n))).startswith("ok"):
                    api.count("buy_" + g)
    elif api.res > 2000 and t % 24 == 6:
        # a little steel and coal keeps the works going
        for g in ("steel", "coal"):
            have = st.get(g, 0) or 0
            if have >= 120:
                continue
            stock = (mk.get(g) or {}).get("stock", 0) or 0
            n = int(min(120 - have, stock * 0.3, 40))
            if n >= 5:
                if str(api.cmd("buy %s %d" % (g, n))).startswith("ok"):
                    api.count("buy_" + g)
    if t % 24 != 6 or api.res > 200000:
        return
    for g, keep in (("rare", 4000), ("rubber", 4000), ("coal", 9000)):
        have = st.get(g, 0) or 0
        if have > keep + 200:
            n = int(min(1500, have - keep))
            if str(api.cmd("sell %s %d" % (g, n))).startswith("ok"):
                api.count("sell_" + g, 1)

def _sites(api, provs):
    # cities close behind the front, so that new units do not march across the realm
    if api.t < 600:
        return [api.capital]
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
    out = [c for d, c in li[:6] if d < 50]
    return out or [api.capital]

def _raise(api, mem, sites, typ, n):
    k = mem.get("site", 0)
    mem["site"] = k + 1
    c = sites[k % len(sites)]
    r = str(api.cmd("recruit %s %d P%d" % (typ, n, c)))
    if not r.startswith("ok") and c != api.capital:
        r = str(api.cmd("recruit %s %d P%d" % (typ, n, api.capital)))
    return r.startswith("ok")

def _can_pay(purse, c, n, res_reserve, mp_reserve):
    for k, v in c.items():
        if k == "hours" or not isinstance(v, (int, float)) or v <= 0:
            continue
        keep = res_reserve if k == "res" else (mp_reserve if k == "mp" else 0)
        if (purse.get(k, 0) or 0) < v * n + keep:
            return False
    return True

def _pay(purse, c, n):
    for k, v in c.items():
        if k != "hours" and isinstance(v, (int, float)):
            purse[k] = (purse.get(k, 0) or 0) - v * n

def _thrifty(api, can):
    # the assault kind with the most fire for its steel
    best = None
    for ty in ASLT:
        if ty not in can:
            continue
        c = (api.unit_costs or {}).get(ty) or {}
        s = (api.stats or {}).get(ty) or {}
        v = ((s.get("atk", 0) or 0) + 0.5 * (s.get("dfn", 0) or 0)) / ((c.get("steel", 0) or 0) + 0.5)
        if best is None or v > best[0]:
            best = (v, ty)
    return best[1] if best else "inf"

def _recruit(api, mem, units, armour_seen, provs):
    t = api.t
    can = set(api.can_raise or ["inf", "mil", "rec"])
    ucost = api.unit_costs or {}
    bud = api.budget or {}
    net = bud.get("net", api.income) or 0
    dl = bud.get("days_left")
    rich = api.res > 50000
    if net < 0 and dl is not None and dl < 40:
        api.count("rec_pause_budget")
        return
    # what is left after the orders given in this very call
    purse = dict(api.stock or {})
    purse["res"] = api.res
    purse["mp"] = api.mp
    sites = _sites(api, provs)
    # cheap militia to hold down restless land once one unit is no longer enough
    if rich and str(api.age) in LATE_AGES and "mil" in can and api.mp > 8000:
        nmil = sum(1 for u in units if u["type"] == "mil")
        want = min(mem.get("garneed", 0), 10000)
        c = ucost.get("mil") or {"res": 3, "mp": 8}
        for _ in range(3):
            if nmil >= want or not _can_pay(purse, c, 20, 20000, 0):
                break
            if not _raise(api, mem, sites, "mil", 20):
                break
            _pay(purse, c, 20)
            nmil += 20
            api.count("recruit_mil", 20)
    nrec = sum(1 for u in units if u["type"] == "rec")
    want_rec = 8 if t < 600 else 5
    # never more men than the land can feed, and none while the army goes hungry
    if t > 600:
        feed = sum((pr.get("holds", 0) or 0) for pr in provs.values()
                   if pr.get("owner") == "me" and pr.get("supplied"))
        dry = sum(1 for u in units if u.get("dry")) / float(max(1, len(units)))
        if len(units) > (0.65 if rich else 0.45) * feed or dry > 0.15:
            api.count("rec_cap_supply")
            c = ucost.get("rec") or {"res": 4, "mp": 2}
            if nrec < want_rec and _can_pay(purse, c, 1, 100, 5):
                if _raise(api, mem, sites, "rec", 1):
                    api.count("recruit_rec")
            return
    field = sum(1 for u in units if not u.get("garrison") and u["type"] != "mil") if rich else len(units)
    nb = len(api.border or {})
    cap_n = 600 + 150 * max(8, nb)
    if rich:
        cap_n *= 2.3
    if t > 3000 and field > cap_n:
        api.count("rec_cap")
        return
    share = bud.get("upkeep_share") or 0
    lim = 0.9 if t < 1500 else 0.5
    if not rich and t > 1200 and share > lim and len(units) > 200:
        api.count("rec_pause_upkeep")
        return
    nat = bud.get("net_after_training")
    if not rich and nat is not None and t > 1200 and nat < 0.1 * max(1, (bud.get("income") or 1)):
        api.count("rec_pause_nat")
        return
    reserve = 70 if t > 200 else 5
    if api.res > 600:
        reserve = 150
    if t > 1500:
        reserve = 700
    if rich:
        reserve = 20000
    n = 8 if api.res > 500 else 5
    batch = 4 if rich else 1
    if api.res > 300000:
        batch = 8
    # men are kept back to make good the losses of the units we have
    mpres = 5 if t <= 300 else (60 if t < 1500 else 400)
    if "mec" in can:
        cyc = ["art", "arm", "grn", "inf", "art", "mec", "arm", "eng", "grn", "arm", "mec"]
    else:
        cyc = ["art", "inf", "grn", "inf", "art", "cav", "eng", "inf", "arm", "inf", "mec"]
    if armour_seen:
        cyc += ["atg"]
    for _ in range(n):
        if nrec < want_rec:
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
        c = ucost.get(typ) or {"res": 8, "mp": 9}
        bn = batch if typ != "rec" else 1
        if not _can_pay(purse, c, bn, reserve, mpres):
            typ = _thrifty(api, can); bn = 1
            c = ucost.get(typ) or {"res": 8, "mp": 9}
            if not _can_pay(purse, c, bn, reserve, mpres):
                typ = "inf"
                c = ucost.get(typ) or {"res": 8, "mp": 9}
                if not _can_pay(purse, c, bn, reserve, mpres):
                    return
        if not _raise(api, mem, sites, typ, bn):
            return
        _pay(purse, c, bn)
        api.count("recruit_" + typ, bn)
        if typ == "rec":
            nrec += 1

def _trim(api, units, in_op):
    if api.t % 96 != 42 or api.t < 2000:
        return
    bud = api.budget or {}
    net = bud.get("net", 0) or 0
    dl = bud.get("days_left")
    if net >= 0 or (dl is not None and dl > 60):
        return
    c = [u for u in units if u["id"] not in in_op and not u.get("fighting") and u["type"] != "rec"
         and not u.get("garrison") and u["state"] in ("ready", "digging")]
    c.sort(key=lambda u: (0 if u.get("old") else 1, 0 if u["type"] == "mil" else 1, u["str"]))
    k = max(1, int(len(units) * 0.03))
    ids = [u["id"] for u in c[:k]]
    if ids:
        if str(api.cmd("disband " + _ids(ids))).startswith("ok"):
            api.count("disband", len(ids))

def _strong(api, units):
    pw = api.powers or {}
    me = pw.get(api.me) or {}
    myl = me.get("land", 0) or len([1 for p in (api.provs or {}).values() if p.get("owner") == "me"])
    s = set()
    for f, d in pw.items():
        if f == api.me:
            continue
        l = d.get("land", 0) or 0
        if l > max(60, 1.1 * myl):
            s.add(f)
    # an army across the border heavier than the whole of my field army
    if api.t > 3000:
        mine = sum(u["str"] for u in units if u["type"] != "mil" and not u.get("garrison"))
        for f, d in (api.fronts or {}).items():
            if (d.get("seen_str", 0) or 0) > max(20000, 1.0 * mine):
                s.add(f)
    s.discard(api.me)
    return s

def _purchases(api, mem, provs, targets):
    # idle money: ask partners for steel or for a province on our common border
    t = api.t
    if t % 24 != 18 or api.res < 200000:
        return
    pacts = api.pacts or {}
    on = api.owner_name or {}
    st = api.stock or {}
    out = set(o.get("to") for o in (api.offers_out or []))
    edep = set((api.enemy_depots or {}).keys()) | set((api.enemy_capitals or {}).values())
    land = {}
    for a in (api.border or {}):
        for b in provs.get(a, {}).get("nbrs", []):
            f = on.get(b)
            if f and f != api.me and b not in edep and provs.get(b, {}).get("owner") == "enemy":
                land.setdefault(f, set()).add(b)
    k = mem.get("buyk", 0)
    mem["buyk"] = k + 1
    room = _over(api) < 0.5
    short = (st.get("steel", 0) or 0) < 5000
    price, amount = (6000, 300)
    if api.res > 1000000:
        price, amount = [(20000, 500), (40000, 300), (30000, 100)][k % 3]
    n = 0
    for f in sorted(pacts.keys()):
        if n >= 8:
            break
        if pacts[f].get("broken_by") or f in out or f in targets:
            continue
        if short and (k % 2 == 0 or not room):
            r = api.cmd("offer %s trade %d res for %d steel" % (f, price, amount))
            api.count("ask_steel")
        elif room and land.get(f):
            li = sorted(land[f])
            r = api.cmd("offer %s trade %d res for P%d" % (f, int(min(60000, api.res * 0.05)), li[k % len(li)]))
            api.count("ask_land")
        else:
            continue
        if str(r).startswith("ok"):
            n += 1

def _diplomacy(api, mem, provs, strong):
    t = api.t
    pacts = api.pacts or {}
    met = api.met or []
    on = api.owner_name or {}
    enemy = api.enemy or {}
    wars = set(api.wars or [])
    ov = _over(api)
    cnt = {}
    for p, f in on.items():
        cnt[f] = cnt.get(f, 0) + 1
    # the provinces of each neighbour that touch mine, and how strongly they are held
    adj = {}
    for a in (api.border or {}):
        for b in provs.get(a, {}).get("nbrs", []):
            f = on.get(b)
            if f and f != api.me and f not in strong:
                adj.setdefault(f, set()).add(b)
    nb = {}
    for f, bs in adj.items():
        strs = [((enemy.get(b) or {}).get("str", 0) or 0) for b in bs]
        weak = sum(1 for s in strs if s < 1500)
        nb[f] = sum(strs) / 100.0 / max(1, len(strs)) - 6.0 * min(weak, 10) + 0.3 * cnt.get(f, 0)
    if ov >= 0.95:
        # the realm is at breaking point: finish the wars we have, begin none
        nb = dict((f, s) for f, s in nb.items() if f in wars and (f not in pacts or pacts[f].get("broken_by")))
        api.count("over_brake")
    target = mem.get("target")
    if target in strong or (target and ov >= 0.95 and target not in nb):
        target = None
        mem["target"] = None
    ops = mem.get("ops")
    stale = t - max(mem.get("lastop", -999), mem.get("tset", -999)) >= 400 and not ops
    if mem.get("nocand", 0) >= 40 and api.res > 50000:
        stale = True
        mem["nocand"] = 0
    if t >= 24 and nb and (target not in nb or stale):
        cands = [(s + (50 if f == target and stale else 0), f) for f, s in nb.items()]
        cands.sort()
        if cands[0][1] != target:
            api.count("retarget")
        target = cands[0][1]
        mem["target"] = target
        mem["tset"] = t
    targets = set([target]) if target else set()
    # much later, with a full purse, up to two more; none while a strong power is at war with us
    if t > 4000 and api.res > 30000:
        if (wars & strong) or ov >= 0.6:
            api.count("no_extra")
            for f in nb:
                if f in wars and f not in pacts:
                    targets.add(f)
        else:
            extra = sorted([f for f in nb if f != target], key=lambda f: nb[f])
            for f in extra[:2]:
                targets.add(f)
    mem["targets"] = list(targets)
    if t >= 24:
        for f in targets:
            if f in pacts and not pacts[f].get("broken_by") and f not in strong:
                e = pacts[f].get("ends")
                # a pact close to its end is simply not renewed
                if e is not None and e - t <= 240:
                    continue
                api.cmd("break %s" % f)
                api.count("break_pact")
    if t >= 12:
        for o in (api.offers_in or []):
            if o.get("kind") in ("pact", "alliance"):
                if o.get("frm") not in targets or o.get("frm") in strong:
                    api.cmd("accept %s" % o["id"])
                else:
                    api.cmd("reject %s" % o["id"])
            elif o.get("kind") == "trade":
                val = {"res": 1.0, "mp": 0.8, "steel": 0.3, "oil": 0.5, "rare": 2.0, "coal": 0.2, "rubber": 0.5}
                if api.res > 100000:
                    val = {"res": 1.0, "mp": 0.5, "steel": 12.0, "oil": 8.0, "rare": 12.0, "coal": 6.0, "rubber": 8.0}
                if api.res > 1000000:
                    val["steel"] = 40.0
                tg = sum(val.get(k, 1) * (v or 0) for k, v in (o.get("they_give") or {}).items()
                         if isinstance(v, (int, float)))
                yg = sum(val.get(k, 1) * (v or 0) for k, v in (o.get("you_give") or {}).items()
                         if isinstance(v, (int, float)))
                sells_land = any(k not in val for k in (o.get("you_give") or {}))
                if not sells_land and tg >= 1.1 * yg and _afford(api, o.get("you_give") or {}, 20):
                    api.cmd("accept %s" % o["id"])
                else:
                    api.cmd("reject %s" % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
    if t % 24 == 0 and t >= 24:
        out = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
        sent = mem.setdefault("psent", {})
        for f in met:
            if f in targets or f in out:
                continue
            p = pacts.get(f)
            if p and not p.get("broken_by"):
                e = p.get("ends")
                if e is None or e - t > 90:
                    continue
            per = 48 if f in strong else 96
            if t - sent.get(f, -999) < per:
                continue
            api.cmd("offer %s pact" % f)
            api.cmd("say %s Germania offers a pact for as long as it runs." % f)
            sent[f] = t
    if t % 48 == 12 and api.res < 100000:
        st = api.stock or {}
        partners = [f for f, p in pacts.items() if not p.get("broken_by")]
        out = set(o.get("to") for o in (api.offers_out or []))
        n = 0
        for f in partners:
            if n >= 2 or f in out:
                continue
            if (st.get("coal", 0) or 0) > 1500:
                api.cmd("offer %s trade 300 coal for 60 res" % f); n += 1
            elif (st.get("steel", 0) or 0) > 6000:
                api.cmd("offer %s trade 300 steel for 60 res" % f); n += 1
            elif (st.get("oil", 0) or 0) > 5000:
                api.cmd("offer %s trade 400 oil for 80 res" % f); n += 1
            elif (st.get("rare", 0) or 0) > 5000:
                api.cmd("offer %s trade 200 rare for 150 res" % f); n += 1
    _purchases(api, mem, provs, targets)

def _garrison(api, mem, units, in_op, garrison, provs):
    t = api.t
    if t < 300 or t % 24 != 6:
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
    if t < 700:
        frac = 0.10
    elif api.res > 50000:
        frac = 0.40
    else:
        frac = 0.20
    want = min(need, int(len(units) * frac))
    api.count("gar_check")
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
        sc = (0 if u["type"] == "mil" else 2) + (1 if u["prov"] in border else 0)
        cands.append((sc, u["id"]))
    cands.sort()
    step = 500 if api.res > 50000 else 200
    ids = [i for _, i in cands[:min(want - ngar, step)]]
    if ids:
        r = api.cmd("garrison " + _ids(ids))
        if str(r).startswith("ok"):
            api.count("gar_assign", len(ids))

def _fcmd(api, ids):
    return api.cmd("front %s max%d" % (_ids(ids), int(api.mem.get("fmax", 40))))

def _front_limit(api, mem, units, provs):
    # units per border province that the stores there can really feed
    hs = [(provs.get(b, {}).get("holds", 0) or 0) for b in (api.border or {})]
    if not hs:
        return
    mx = int(max(15, min(120, 0.6 * sum(hs) / len(hs))))
    old = mem.get("fmax", 0)
    if old and abs(mx - old) < 0.15 * old and api.t % 96 != 0:
        return
    mem["fmax"] = mx
    for u in units:
        if u.get("front"):
            _fcmd(api, [u["id"]])
            break

def _cap(pr, isborder):
    h = pr.get("holds", 0) or 0
    c = (0.7 if isborder else 1.2) * h
    if (pr.get("stock", 0) or 0) < 150:
        c *= 0.7            # let the stores fill again
    return max(c, 12.0)

def _dest(u):
    pa = u.get("path")
    if pa:
        try:
            return int(pa[-1])
        except Exception:
            return u["prov"]
    return u["prov"]

def _spread(api, mem, units, provs, in_op, garrison, busyc):
    # bring stray units home, and thin out every stack that its province cannot feed
    moved = set()
    border = set((api.border or {}).keys())
    own = set(p for p, pr in provs.items() if pr.get("owner") == "me" and pr.get("supplied"))
    if not own:
        return moved
    cnt = {}
    here = {}
    for u in units:
        d = _dest(u)
        cnt[d] = cnt.get(d, 0) + 1
        if d == u["prov"] and d in own:
            here.setdefault(d, []).append(u)
    caps = dict((p, _cap(provs[p], p in border)) for p in own)
    room = dict((p, 0.85 * caps[p] - cnt.get(p, 0)) for p in own)
    orders = {}

    def place(u, opts):
        for q in opts:
            if room.get(q, 0) >= 1:
                room[q] -= 1
                orders.setdefault(q, []).append(u["id"])
                moved.add(u["id"])
                return True
        return False

    # units left on foreign soil with no operation to fight for
    near = {}
    for u in units:
        i = u["id"]
        if i in in_op or i in garrison or i in busyc:
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
            continue
        if u["state"] == "routing" or provs.get(u["prov"], {}).get("owner") != "enemy":
            continue
        if _dest(u) in own:
            continue
        a = u["prov"]
        if a not in near:
            ax = provs[a].get("x", 0) or 0; ay = provs[a].get("y0", 0) or 0
            near[a] = sorted(own, key=lambda q: math.hypot((provs[q].get("x", 0) or 0) - ax, (provs[q].get("y0", 0) or 0) - ay)
                             + (6 if q in border else 0))
        if not place(u, near[a]):
            orders.setdefault(near[a][0], []).append(i)
            moved.add(i)
        api.count("withdraw")

    if api.t % 12 == 0:
        left = 900
        for p in sorted(here.keys(), key=lambda q: -(cnt.get(q, 0) - caps.get(q, 0))):
            if left <= 0:
                break
            c = caps[p]
            if cnt.get(p, 0) <= 1.15 * c + 2:
                continue
            exc = int(cnt.get(p, 0) - 0.9 * c)
            li = [u for u in here[p] if u["id"] not in in_op and u["id"] not in garrison and u["id"] not in busyc
                  and not u.get("garrison") and not u.get("fighting") and not u.get("explore")
                  and u["id"] not in moved and u["state"] not in ("routing", "refitting")]
            # the most tired go to the rear first
            li.sort(key=lambda u: (u["rdy"], u["str"]))
            hop = _hops(provs, [p], own)
            opts = sorted([q for q in hop if q != p], key=lambda q: hop[q] + (3 if q in border else 0))
            for u in li[:min(exc, left)]:
                if not place(u, opts):
                    break
                left -= 1
                api.count("thinned")
    for q, li in orders.items():
        api.cmd("move %s P%d" % (_ids(li), q))
    return moved

def _done(api, ops, key, byid, in_op, rest=False):
    op = ops[key]
    ids = [i for i in op["art"] + op["inf"] + op.get("rec", []) if i in byid]
    if ids and not rest:
        _fcmd(api, ids)
    for i in ids:
        in_op.discard(i)
    del ops[key]

def _prep(api, op, byid, ids):
    bya = {}
    for i in ids:
        a = op["asg"].get(str(i))
        if a is None:
            continue
        bya.setdefault(a, []).append(i)
    ok = []
    for a, li in bya.items():
        r = api.cmd("prepare %s P%d" % (_ids(li), op["b"]))
        if str(r).startswith("ok"):
            ok += li
    return ok

def _blacklist(mem, b, t):
    bl = mem.setdefault("bl", {})
    bl[str(b)] = t

def _manage_ops(api, mem, ops, byid, provs, enemy, on, pacts, in_op, strong, wars):
    t = api.t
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
        if (f in pacts and not pacts[f].get("broken_by")) or t - op["t0"] > 500 or len(op["inf"]) < 3 \
                or (f in strong and f not in wars and op["ph"] != "go"):
            api.count("op_abort")
            _blacklist(mem, tg, t)
            _done(api, ops, key, byid, in_op, op["ph"] == "go"); continue
        ph = op["ph"]
        inf = op["inf"]
        if ph == "gather":
            at = [i for i in inf if byid[i]["prov"] == op["asg"].get(str(i)) and not byid[i]["path"]]
            if len(at) >= 0.85 * len(inf) or t - op["t0"] > 120:
                if len(at) < 4:
                    api.count("op_nogather")
                    _done(api, ops, key, byid, in_op); continue
                ok = _prep(api, op, byid, at)
                if len(ok) < 4:
                    api.count("op_noprep")
                    _blacklist(mem, tg, t)
                    _done(api, ops, key, byid, in_op); continue
                okset = set(ok)
                rest = [i for i in inf if i not in okset]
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
                _prep(api, op, byid, redo)
            arts = [i for i in op["art"] if not byid[i]["path"] and byid[i]["state"] == "ready"]
            if arts and t % 24 == 0:
                api.cmd("hold " + _ids(arts))
            e = enemy.get(tg)
            if e:
                ds = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
            else:
                ds = 0 if pr.get("visible") else 150
            n = float(len(inf))
            bon = sum(_bon(byid[i]) for i in inf) / n
            rd = sum(byid[i]["rdy"] for i in inf) / 100.0 / n
            ast = sum(byid[i]["str"] for i in inf)
            heavy = sum(1 for i in inf if byid[i]["type"] in ("eng", "arm", "art")) / n
            srcs = set(op["asg"].get(str(i)) for i in inf)
            dirs = len(srcs)
            p = _pwin(api, ast, ds, pr, bon, rd, heavy, dirs)
            age = t - op["t1"]
            # stores for about sixteen hours of assault must lie ready
            stores = sum((provs.get(a, {}).get("stock", 0) or 0) for a in srcs if a is not None)
            fed = ds <= 40 or stores >= 8.0 * n
            # most assaults at under 2 to 1 failed; a full fortress wants more still
            odds = ast >= (2.5 if (pr.get("fort", 0) or 0) >= 1.5 else 2.0) * ds
            go = False
            if rd >= 0.65 and age >= 18 and fed:
                if ds <= 40:
                    go = True
                elif odds and bon >= 20 and p >= 0.55:
                    go = True
                elif odds and bon >= 40 and p >= 0.42:
                    go = True
                elif ast >= 4 * ds and bon >= 15:
                    go = True
            if go:
                api.cmd("move %s P%d" % (_ids(inf), tg))
                api.count("op_launch")
                mem["lastop"] = t
                op["ph"] = "go"; op["t2"] = t
            elif age >= 168:
                api.count("op_timeout")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op)
        elif ph == "go":
            n = float(len(inf))
            avg = sum(byid[i]["str"] for i in inf) / n
            rd = sum(byid[i]["rdy"] for i in inf) / n
            # crossing a river, hills or frozen ground takes more than four days
            busy = sum(1 for i in inf if byid[i].get("fighting") or byid[i]["path"])
            lim = 168 if busy >= 0.4 * len(inf) else 96
            left = (enemy.get(tg) or {}).get("str", 0) or 0
            spent = rd < 18 and left > 0.15 * avg * n
            if t - op["t2"] > lim or avg < 35 or spent:
                api.count("op_spent" if spent else "op_fail")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op, True); continue

def _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, garrison, strong, wars):
    t = api.t
    ov = _over(api)
    maxops = 3 if t < 600 else (4 if t < 1500 else 5)
    if t > 5000 and api.res > 20000:
        maxops = 8
    if t > 5000 and api.res > 100000:
        maxops = 12
    if t > 5000 and api.res > 500000:
        maxops = 16
    if ov >= 0.95:
        maxops = min(maxops, 5)
    elif ov >= 0.6:
        maxops = min(maxops, 8)
    if t < 48 or len(ops) >= maxops:
        return
    caps = set((api.enemy_capitals or {}).values())
    edep = set((api.enemy_depots or {}).keys())
    targets = set(mem.get("targets") or [])
    mean = (api.people or {}).get("world_mean", 0) or 0
    bl = mem.get("bl", {})
    tb = set(op["b"] for op in ops.values())
    # stores already spoken for by the operations under way
    used = {}
    for op in ops.values():
        for a in op["asg"].values():
            used[a] = used.get(a, 0) + 1
    hasart = "art" in (api.can_raise or [])
    late = (t > 12000 or api.res > 100000) and hasart
    seen = {}
    for a in (api.border or {}):
        pa = provs.get(a)
        if not pa or pa.get("owner") != "me" or not pa.get("supplied", True):
            continue
        for b in pa.get("nbrs", []):
            if b in tb:
                continue
            if t - bl.get(str(b), -9999) < 240:
                continue
            pb = provs.get(b)
            if not pb or pb.get("owner") != "enemy":
                continue
            seen.setdefault(b, []).append(a)
    cands = []
    for b, srcs in seen.items():
        pb = provs[b]
        f = on.get(b)
        if targets and f not in targets:
            continue            # one war at a time
        if f in pacts and not pacts[f].get("broken_by"):
            continue
        if f in strong and f not in wars:
            api.count("skip_strong")
            continue
        if ov >= 0.95 and f not in wars:
            continue
        if pb.get("harsh") and not late:
            continue
        fort = pb.get("fort", 0) or 0
        if fort >= 3 and not late:
            continue
        e = enemy.get(b)
        if e is None and not pb.get("visible"):
            ds = 150
        else:
            ds = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3) if e else 0
        td = _td(pb)
        val = (pb.get("y", 0) or 0) + 2 * (pb.get("steel", 0) or 0) + 2 * (pb.get("oil", 0) or 0) \
            + 3 * (pb.get("rare", 0) or 0) + (4 if pb.get("city") else 0)
        if t > 20000:
            val += 3 * (pb.get("steel", 0) or 0)
        if b in caps:
            val += 80
        if b in edep:
            val += 60
        if ov > 0.3 and mean > 0 and b not in caps and b not in edep:
            # a crowded foreign plain weighs many times an empty one
            val -= 6 * ov * min(6.0, (pb.get("people") or mean) / float(mean))
        sc = val - ds / 60.0 - 6 * (td - 1.0) - 6 * fort + 5 * min(3, len(srcs))
        if pb.get("harsh"):
            sc -= 8
        cands.append((-sc, b, srcs, ds))
    if not cands:
        api.count("ops_nocand")
        mem["nocand"] = mem.get("nocand", 0) + 1
        return
    mem["nocand"] = 0
    cands.sort(key=lambda z: z[0])
    pool = [u for u in units if u["id"] not in in_op and u["id"] not in garrison and not u.get("expand")
            and not u.get("explore") and not u.get("garrison")
            and (u.get("front") or (not u["path"] and u["state"] == "ready"))
            and u["str"] >= 70 and u["rdy"] >= 60 and not u.get("fighting") and u.get("dom", 0) == 0
            and u["state"] not in ("routing", "shaken", "refitting")
            and (u["type"] in ARTT or u["type"] in ASLT)]
    short_f = 0.7 if api.res > 50000 else 0.8
    for _, b, srcs, ds in cands[:12]:
        if len(ops) >= maxops:
            break
        pb = provs[b]
        # how many attackers the stores of each starting province can carry
        rooms = {}
        for a in srcs:
            st = provs[a].get("stock", 0) or 0
            r = int(st * 0.085) - used.get(a, 0)
            if st >= 150 and r >= 4:
                rooms[a] = r
        srcs = sorted(rooms.keys(), key=lambda a: -rooms[a])[:3]
        if not srcs:
            api.count("op_nostores")
            continue
        pts = [(a, provs[a].get("x", 0) or 0, provs[a].get("y0", 0) or 0) for a in srcs]
        near_i = []; near_a = []
        for u in pool:
            if u["id"] in in_op:
                continue
            pu = provs.get(u["prov"], {})
            ux = pu.get("x", 0) or 0; uy = pu.get("y0", 0) or 0
            best = min(abs(ux - ax) + abs(uy - ay) for a, ax, ay in pts)
            if best > 90:
                continue
            if u["type"] in ARTT:
                near_a.append((best, u))
            else:
                near_i.append((best, u))
        near_i.sort(key=lambda z: z[0]); near_a.sort(key=lambda z: z[0])
        fm = 1.0 + 0.3 * (pb.get("fort", 0) or 0)
        td = _td(pb) + (0.25 if pb.get("city") else 0)
        need = max(2.2 * ds * fm * td, 800)
        need = min(need, 16000)
        if need * short_f < 1.6 * ds:
            api.count("op_toostrong")
            continue
        left = dict((a, rooms[a]) for a in srcs)
        pick = []; s = 0
        for d, u in near_i:
            if s >= need or len(pick) >= 160:
                break
            a = max(srcs, key=lambda q: left[q])
            if left[a] < 1:
                break
            left[a] -= 1
            pick.append((a, u)); s += u["str"]
        if len(pick) < 6 or s < need * short_f:
            api.count("op_short")
            continue
        arts = [u for d, u in near_a[:16]]
        if hasart and ds > 1500 and len(arts) < 3:
            api.count("op_noart")
            continue
        bya = {}
        asg = {}
        for a, u in pick:
            bya.setdefault(a, []).append(u["id"])
        for a, li in bya.items():
            api.cmd("move %s P%d" % (_ids(li), a))
            used[a] = used.get(a, 0) + len(li)
            for i in li:
                asg[str(i)] = a
                in_op.add(i)
        a0 = srcs[0]
        if ds <= 300:
            arts = []
        if arts:
            api.cmd("move %s P%d" % (_ids([u["id"] for u in arts]), a0))
            for u in arts:
                in_op.add(u["id"])
        recs = []
        for u in units:
            if u["type"] == "rec" and u["id"] not in in_op and not u.get("fighting"):
                api.cmd("move %d P%d" % (u["id"], a0))
                in_op.add(u["id"]); recs.append(u["id"])
                break
        api.count("op_new")
        mem["lastop"] = t
        ops[str(b)] = {"b": b, "inf": [u["id"] for a, u in pick], "art": [u["id"] for u in arts],
                       "rec": recs, "asg": asg, "t0": t, "ph": "gather"}

def _callhome(api, mem):
    t = api.t
    if (api.calls_left or 0) <= 0:
        return
    nown = sum(1 for p in (api.provs or {}).values() if p.get("owner") == "me")
    peak = max(mem.get("peak", 0), nown)
    mem["peak"] = peak
    nd = len(api.depots or {})
    pd = mem.get("ndep", nd)
    mem["ndep"] = max(nd, 0)
    last = mem.get("lastcall", -99999)
    ov = (api.people or {}).get("over", 0) or 0
    why = None
    if nd < pd and nd <= 2 and t - last > 300:
        why = "a depot was lost (%d -> %d), provinces %d peak %d, overreach %.2f" % (pd, nd, nown, peak, ov)
    elif peak > 30 and nown < 0.75 * peak and t - last > 1500:
        why = "land shrank to %d from peak %d, overreach %.2f" % (nown, peak, ov)
    elif t - last > 12000 and t > 2000:
        why = "periodic review at t%d year %d, provinces %d, overreach %.2f" % (t, api.year, nown, ov)
    if why:
        if api.call_home(why):
            mem["lastcall"] = t
            mem["peak"] = nown

def _reset(api, mem, ops, byid, enemy):
    # first call of this file: end the exhausted assaults, keep only one that is clearly being won
    t = api.t
    for key in list(ops.keys()):
        op = ops[key]
        ids = [i for i in op["inf"] if i in byid]
        if ids and op.get("ph") == "go":
            rd = sum(byid[i]["rdy"] for i in ids) / float(len(ids))
            s = sum(byid[i]["str"] for i in ids)
            ds = (enemy.get(op["b"]) or {}).get("str", 0) or 0
            if rd >= 40 and s >= 2.0 * ds:
                continue
        li = [i for i in ids + op["art"] + op.get("rec", []) if i in byid and not byid[i].get("fighting")]
        if li:
            api.cmd("hold " + _ids(li))
        del ops[key]
    mem["bl"] = {}
    mem["target"] = None
    mem["targets"] = []
    mem["tset"] = t
    mem["lastop"] = t
    mem["nocand"] = 0
    mem["lastcall"] = t
    mem["peak"] = 0
    mem["ndep"] = len(api.depots or {})
    mem["fmax"] = 0

def tick(api):
    mem = api.mem
    t = api.t
    units = [u for u in (api.units or []) if u.get("dom", 0) == 0 and not u.get("at_sea")]
    provs = api.provs or {}
    enemy = api.enemy or {}
    pacts = api.pacts or {}
    on = api.owner_name or {}
    wars = set(api.wars or [])
    byid = {}
    for u in units:
        byid[u["id"]] = u
    try:
        strong = _strong(api, units)
    except Exception:
        strong = set()
        api.count("err_strong")
    ops = mem.setdefault("ops", {})
    for k in list(ops.keys()):
        if "inf" not in ops[k]:
            del ops[k]
    if not mem.get("v2"):
        mem["v2"] = t + 1
        try: _reset(api, mem, ops, byid, enemy)
        except Exception: api.count("err_reset")
    in_op = set()
    for op in ops.values():
        for i in op["inf"] + op["art"] + op.get("rec", []):
            in_op.add(int(i))
    garrison = set(mem.get("gar", []))

    armour_seen = False
    for e in enemy.values():
        ty = e.get("types") or {}
        if isinstance(ty, dict) and (ty.get("arm") or ty.get("hvt") or ty.get("mec")):
            armour_seen = True
            break

    try: _callhome(api, mem)
    except Exception: api.count("err_call")
    try: _front_limit(api, mem, units, provs)
    except Exception: api.count("err_flimit")
    if not mem.get("fmax"):
        mem["fmax"] = 40
    try: _research(api)
    except Exception: api.count("err_research")
    try: _policies(api, mem)
    except Exception: api.count("err_policy")
    try: _depots(api, mem, provs)
    except Exception: api.count("err_depots")
    try: _economy(api, mem, provs)
    except Exception: api.count("err_econ")
    try: _links(api, mem, provs)
    except Exception: api.count("err_links")
    try: _depot_weights(api, mem)
    except Exception: api.count("err_dweight")
    try: _market(api, mem)
    except Exception: api.count("err_market")
    try: _recruit(api, mem, units, armour_seen, provs)
    except Exception: api.count("err_recruit")
    try: _trim(api, units, in_op)
    except Exception: api.count("err_trim")
    try: _diplomacy(api, mem, provs, strong)
    except Exception: api.count("err_dip")
    try:
        if t % 96 == 30 and (api.old_units or 0) > 0 and api.res > 400:
            api.cmd("refit old")
    except Exception: pass

    try:
        cap = api.capital
        cp = provs.get(cap, {})
        near = set(cp.get("nbrs", []))
        for n in list(near):
            for n2 in provs.get(n, {}).get("nbrs", []):
                near.add(n2)
        threat = cap in enemy or any(p in near for p in enemy)
        garrison = set(i for i in garrison if i in byid)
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
        elif not threat and garrison and t % 48 == 0:
            _fcmd(api, list(garrison))
            garrison = set()
        else:
            for i in garrison:
                u = byid[i]
                if u["prov"] == cap and not u["path"] and u["state"] == "ready":
                    api.cmd("fortify %d" % i)
        mem["gar"] = list(garrison)
    except Exception:
        pass

    try: _garrison(api, mem, units, in_op, garrison, provs)
    except Exception: api.count("err_garrison")

    far = mem.get("far", [])
    if t % 24 == 0:
        try:
            cx = provs.get(api.capital, {}).get("x", 0) or 0
            cy = provs.get(api.capital, {}).get("y0", 0) or 0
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
        except Exception:
            pass

    claimed = mem.setdefault("claim", {})
    try:
        if t < 3000:
            for k in list(claimed.keys()):
                pr = provs.get(int(k), {})
                if pr.get("owner") != "neutral" or t - claimed[k][1] > 120 or claimed[k][0] not in byid:
                    del claimed[k]
            targ = []
            for a in (api.neutral_border or []):
                for b in provs.get(a, {}).get("nbrs", []):
                    pb = provs.get(b)
                    if not pb or pb.get("owner") != "neutral" or pb.get("harsh") or str(b) in claimed:
                        continue
                    if b in enemy:
                        continue
                    targ.append(b)
            targ = list(set(targ))[:6]
            busy = set(v[0] for v in claimed.values())
            free = [u for u in units if u["type"] in ("inf", "mil", "cav", "mot", "mtn") and not u["path"]
                    and u["id"] not in in_op and u["id"] not in garrison and u["id"] not in busy
                    and not u.get("garrison")
                    and not u.get("fighting") and u["state"] in ("ready", "digging")]
            for b in targ:
                if not free:
                    break
                pb = provs[b]
                bx = pb.get("x", 0) or 0; by = pb.get("y0", 0) or 0
                best = None
                for u in free:
                    pu = provs.get(u["prov"], {})
                    d = math.hypot((pu.get("x", 0) or 0) - bx, (pu.get("y0", 0) or 0) - by)
                    if best is None or d < best[0]:
                        best = (d, u)
                if best and best[0] < 30:
                    u = best[1]
                    if str(api.cmd("move %d P%d" % (u["id"], b))).startswith("ok"):
                        claimed[str(b)] = (u["id"], t)
                        free.remove(u)
        else:
            claimed.clear()
    except Exception:
        pass
    busyc = set(v[0] for v in claimed.values())

    try: _manage_ops(api, mem, ops, byid, provs, enemy, on, pacts, in_op, strong, wars)
    except Exception: api.count("err_ops")
    try: _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, garrison, strong, wars)
    except Exception: api.count("err_newops")

    moved = set()
    if t >= 300:
        try: moved = _spread(api, mem, units, provs, in_op, garrison, busyc)
        except Exception: api.count("err_spread")

    try:
        nexp = sum(1 for u in units if u.get("expand"))
        cap_exp = max(40, int(len(units) * 0.4)) if t < 700 else (40 if t < 1500 else 20)
        can_expand = bool(api.neutral_border) or bool(far)
        if _over(api) >= 0.95:
            can_expand = False
        idle_front = []
        k = mem.get("fk", 0)
        for u in units:
            i = u["id"]
            if i in in_op or i in garrison or i in busyc or i in moved:
                continue
            if u.get("explore") or u.get("front") or u.get("expand") or u.get("garrison"):
                continue
            if u["path"] or u["state"] in ("routing", "shaken", "preparing", "assault", "refitting"):
                continue
            if u["type"] == "rec":
                if api.unexplored:
                    api.cmd("explore %d" % i)
                continue
            if u["type"] == "mil" and t > 3000 and api.res > 50000:
                continue        # waits where it was raised for the daily garrison order
            if can_expand and nexp < cap_exp and u["rdy"] >= 50 and u["type"] in ("cav", "inf", "mil", "mot", "mtn", "mec"):
                if far and (not api.neutral_border or k % 3 == 0):
                    r = api.cmd("expand %d P%d" % (i, far[(k // 3) % len(far)]))
                    if not str(r).startswith("ok"):
                        api.cmd("expand %d" % i)
                else:
                    api.cmd("expand %d" % i)
                k += 1
                nexp += 1
            else:
                idle_front.append(u)
        mem["fk"] = k
        # the front takes only what it can feed; everyone else rests in the interior as the reserve
        nfront = sum(1 for u in units if u.get("front") and u["id"] not in in_op and u["id"] not in moved)
        want = int(max(1, len(api.border or {})) * mem.get("fmax", 40))
        if t < 600:
            want = 100000
        free = want - nfront
        if idle_front and free > 0:
            idle_front.sort(key=lambda u: (0 if u["type"] == "mil" else 1, -u["rdy"]))
            ids = [u["id"] for u in idle_front if t < 600 or u["rdy"] >= 50][:free]
            if ids:
                _fcmd(api, ids)
    except Exception:
        api.count("err_idle")
```
