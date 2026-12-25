The army dwarfs every neighbour, but assaults starve: too many units draw on one province's stock. Changes:

- Assault stacks are now sized by each source province's stock and inflow. Dry sources are skipped and dry stacks wait.
- At most 80 front units stand per border province, weighted away from pacted borders.
- "Too strong" now means army seen, not land held. Targets are ranked by yield gained per defender, and a target is kept until its pact lapses. Tiny remnants are finished off.
- The hoard goes into roads between all my provinces, looser development limits, more depots, a small fleet against pirates and offers to buy border land.
- Service returns to standard while manpower is plentiful.
- Research puts trebuchet, sailing and gunpowder first.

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

def _over(api):
    return (api.people or {}).get("over", 0) or 0.0

def _haspact(pacts, f):
    return f in pacts and not pacts[f].get("broken_by")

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
        "pikes_crossbows", "trebuchet", "sailing", "stirrup", "castles", "gunpowder", "banking", "matchlock",
        "steam_power", "navigation", "rifling", "railways", "public_schooling", "vaccination", "sanitation",
        "steel_guns", "grenadiers",
        "field_engineering", "dragoons", "combustion", "machine_guns", "fertiliser",
        "heavy_artillery", "anti_tank_guns", "tanks",
        "hillmen", "assault_rifles", "mechanisation", "rocket_artillery", "flight", "heavy_armour",
        "green_revolution", "composite_armour", "jet_engines", "bombers", "rocketry", "satellites",
        "ballistic_missiles", "guided_weapons", "galleys", "antibiotics", "ships_of_the_line", "ironclads"]

RESEARCH_ORDER = ["industry", "farming", "conscription", "staffwork", "art.weapons", "inf.weapons", "logistics",
                  "medicine", "inf.protection", "mining", "discipline", "drill",
                  "art.protection", "grn.weapons", "arm.weapons", "atg.weapons", "refining", "drilling",
                  "inf.mobility", "grn.protection", "mec.weapons", "mec.protection", "rkt.weapons",
                  "arm.protection", "hvt.weapons", "hvt.protection", "art.mobility", "cav.weapons", "eng.weapons",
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
                else:
                    continue
            break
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
            if str(api.cmd("research " + line)).startswith("ok"):
                busy.add(line)

def _policies(api, mem):
    # first look at once after this file takes over, then every four days
    if api.t % 96 != 54 and mem.get("polv3"):
        return
    mem["polv3"] = 1
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    late = str(api.age) in LATE_AGES
    fam = can.get("family") or []
    if pol.get("family") != "equality" and "equality" in fam:
        if str(api.cmd("policy family equality")).startswith("ok"):
            api.count("pol_equality")
    elif pol.get("family") == "custom" and "natalist" in fam and not late:
        if str(api.cmd("policy family natalist")).startswith("ok"):
            api.count("pol_natalist")
    inc = (api.income_by or {}).get("res", api.income) or 0
    srv = can.get("service") or []
    if not late and api.mp < 800 and api.res > 2000 and inc > 100:
        if pol.get("service") != "mass" and "mass" in srv:
            if str(api.cmd("policy service mass")).startswith("ok"):
                api.count("pol_mass")
    elif pol.get("service") == "mass" and "standard" in srv and (late or inc < 30 or api.mp > 6000):
        # enough men in the pool: more births and more yield instead
        if str(api.cmd("policy service standard")).startswith("ok"):
            api.count("pol_standard")
    if pol.get("health") != "public" and "public" in (can.get("health") or []) and inc > 80:
        if str(api.cmd("policy health public")).startswith("ok"):
            api.count("pol_health")
    # one unit holds a province before the industrial age: press integration then.
    # Later no garrison holds a nation for ever: calm it instead.
    rule = None
    if late:
        n = pe.get("provinces", 0) or 0
        done = pe.get("integrated", 0) or 0
        rule = "autonomy" if n - done > 0.2 * max(1, n) else "direct"
    elif api.t >= 500:
        rule = "assimilate"
    if rule and pol.get("rule") != rule and rule in (can.get("rule") or []):
        if str(api.cmd("policy rule " + rule)).startswith("ok"):
            api.count("pol_" + rule)

def _hot(api):
    # my provinces next to somebody I have no pact with
    s = set()
    for f, d in (api.fronts or {}).items():
        if d.get("relation") != "pact":
            for p in (d.get("provs") or []):
                s.add(p)
    return s

def _economy(api, mem, provs):
    t = api.t
    if t < 36 or t % 24 != 12:
        return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = 5
    if api.res > 2500:
        maxw = 25
    if api.res > 15000:
        maxw = 60
    if api.res > 300000:
        maxw = 150
    # roads do not count against the building crews
    nworks = sum(1 for w in works if len(w) > 1 and w[0] in ("dev", "infra"))
    if nworks >= maxw:
        return
    busy = set(w[1] for w in works if len(w) > 1 and w[0] in ("dev", "infra"))
    # quiet borders are safe enough to build on once there is money
    border = _hot(api) if api.res > 2500 else set((api.border or {}).keys())
    st = api.stock or {}
    steel = st.get("steel", 0) or 0
    coal = st.get("coal", 0) or 0
    purse = api.res
    inc = (api.income_by or {}).get("res", api.income) or 0
    if inc < 3 and api.res < 5000:
        return
    res_reserve = 150 if inc < 60 else 100
    if api.res > 3000:
        res_reserve = 1000
    steel_floor = 30 if t < 13000 else 250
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
    n = 0
    dmax = 6 if api.res > 3000 else 5
    look = len(cands) if api.res > 15000 else 80
    for _, pid, p in cands[:look]:
        if n >= maxw - nworks:
            break
        dev = p.get("dev", 0) or 0
        room = p.get("room", 0) or 0
        hands = provs.get(pid, {}).get("dev_hands")
        if api.res > 10000:
            # levels grow by fractions: a part level over the mark still pays while money lies idle
            fits = dev + 0.5 <= room and (hands is None or dev + 0.5 <= hands)
        else:
            fits = dev + 1 <= room and (hands is None or dev + 1 <= hands + 0.5)
        if p.get("can_dev") and fits and dev < dmax:
            c = p.get("dev_cost") or {"res": 50 * (dev + 1), "coal": 8 * (dev + 1)}
            cr = c.get("res", 0) or 0; cc = c.get("coal", 0) or 0
            if purse >= cr + res_reserve and coal >= cc:
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    api.count("develop"); n += 1
                    coal -= cc; purse -= cr
                    continue
        inf = p.get("infra", 0) or 0
        if p.get("can_infra") and inf < 3 and steel > steel_floor and (dev + 1 > room or (inf < 1 and api.res > 2500)
                                                                        or api.res > 15000):
            c = p.get("infra_cost") or {"res": 30, "steel": 6}
            cr = c.get("res", 0) or 0; cs = c.get("steel", 0) or 0
            if purse >= cr + res_reserve and steel >= cs:
                if str(api.cmd("build P%d" % pid)).startswith("ok"):
                    api.count("build"); n += 1
                    steel -= cs; purse -= cr
    # land with no development at all is not in that list: give it a first level when there is money
    if purse < 2000:
        return
    raw = []
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or pid in busy or pid in border:
            continue
        if pid in listed or not pr.get("supplied") or pr.get("harsh") or (pr.get("dev") or 0) > 0:
            continue
        hands = pr.get("dev_hands")
        if hands is not None and hands < 0.5:
            continue
        raw.append((-(pr.get("y", 0) or 0), pid))
    raw.sort()
    for _, pid in raw:
        if n >= maxw - nworks or coal < 8 or purse < 1100:
            break
        if str(api.cmd("develop P%d" % pid)).startswith("ok"):
            api.count("develop_raw"); n += 1; coal -= 8; purse -= 50

def _links(api, mem, provs):
    t = api.t
    if t < 1000 or t % 24 != 18:
        return
    known = set(api.known or [])
    st = api.stock or {}
    # railways from the depots to the border
    if "railways" in known and (st.get("steel", 0) or 0) > 1500 and api.res > 4000:
        border = sorted((api.border or {}).keys())
        deps = [d for d, i in (api.depots or {}).items() if not i.get("opens_in")]
        if border and deps:
            k = mem.get("lk", 0)
            m = 5 if api.res > 5000 else 2
            seen = mem.setdefault("railseen", {})
            for j in range(min(m, len(border))):
                b = border[(k + j) % len(border)]
                pb = provs.get(b, {})
                bx = pb.get("x", 0) or 0; by = pb.get("y0", 0) or 0
                d = min(deps, key=lambda q: abs((provs.get(q, {}).get("x", 0) or 0) - bx) + abs((provs.get(q, {}).get("y0", 0) or 0) - by))
                key = "%d-%d" % (d, b)
                if d == b or t - seen.get(key, -9999) < 480:
                    continue
                r = str(api.cmd("rail P%d P%d" % (d, b)))
                if r.startswith("ok"):
                    api.count("link_rail")
                elif "already" in r:
                    seen[key] = t
            mem["lk"] = k + m
    # roads between all neighbours of the realm: supply, marching and markets
    if "roads" not in known or api.res < 2500:
        return
    have = set()
    for l in (api.links or []):
        have.add((min(l[0], l[1]), max(l[0], l[1])))
    for w in ((api.economy or {}).get("works") or []):
        if len(w) >= 4:
            have.add((min(w[1], w[3]), max(w[1], w[3])))
    hot = _hot(api)
    todo = []
    for a, pa in provs.items():
        if pa.get("owner") != "me" or not pa.get("supplied"):
            continue
        sea = set(pa.get("sea") or [])
        for b in pa.get("nbrs", []):
            if b <= a or b in sea or (a, b) in have:
                continue
            pb = provs.get(b)
            if not pb or pb.get("owner") != "me" or not pb.get("supplied"):
                continue
            sc = (pa.get("y", 0) or 0) + (pb.get("y", 0) or 0)
            if a in hot or b in hot:
                sc += 30        # the supply lines of the war come first
            if pa.get("harsh") or pb.get("harsh"):
                sc -= 10
            todo.append((-sc, a, b))
    todo.sort()
    lim = 60 if api.res > 20000 else (20 if api.res > 6000 else 6)
    bad = 0
    for _, a, b in todo[:lim]:
        if str(api.cmd("road P%d P%d" % (a, b))).startswith("ok"):
            api.count("link_road")
        else:
            bad += 1
            if bad >= 6:
                break

def _depots(api, mem, provs):
    t = api.t
    if t < 48 or t % 48 != 18:
        return
    deps = api.depots or {}
    nown = (api.people or {}).get("provinces", 0) or 0
    wealthy = api.res > 4000
    # +10 provinces administered per depot, up to 48 of them in the space age
    limit = min(48, max(9, nown // (7 if api.res > 10000 else 10)))
    if len(deps) >= limit or api.res < 300:
        return
    over = False
    for d, info in deps.items():
        cap = info.get("capacity", 30) or 30
        if (info.get("load", 0) or 0) > 0.8 * cap:
            over = True
    strained = _over(api) > 0
    if not over and not strained and not wealthy and len(deps) >= 2:
        return
    border = set((api.border or {}).keys())
    hot = _hot(api)
    dpts = [(provs.get(d, {}).get("x", 0) or 0, provs.get(d, {}).get("y0", 0) or 0,
             (info.get("load", 0) or 0) / float(info.get("capacity", 30) or 30)) for d, info in deps.items()]
    cands = []
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pid in border or pid in deps:
            continue
        if pr.get("harsh") or (pr.get("unrest") or 0) > 0.6:
            continue
        near_hot = any(n in hot for n in pr.get("nbrs", []))
        near_b = any(n in border for n in pr.get("nbrs", []))
        if near_b and not (wealthy and near_hot):
            continue
        x = pr.get("x", 0) or 0; y = pr.get("y0", 0) or 0
        dm = 0; ld = 0
        if dpts:
            dm, ld = min((math.hypot(x - a, y - b), l) for a, b, l in dpts)
        if dm < 12:
            continue
        # far from the nearest depot, above all where it is overloaded or behind a fighting front
        sc = min(dm, 60) + (25 if pr.get("city") else 0) + 20 * min(5.0, ld) + (15 if near_hot else 0)
        cands.append((-sc, pid, x, y))
    cands.sort()
    todo = 3 if api.res > 5000 else 1
    placed = []
    for _, pid, x, y in cands:
        if len(placed) >= todo or len(deps) + len(placed) >= limit:
            break
        if any(math.hypot(x - a, y - b) < 20 for a, b in placed):
            continue
        if str(api.cmd("depot P%d" % pid)).startswith("ok"):
            api.count("depot_open")
            placed.append((x, y))
        else:
            break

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
    wants = []
    if api.res > 20000 and t > 3000:
        big = api.res > 200000
        wants = [("steel", 20000 if big else 1500), ("coal", 8000 if big else 800)]
        if str(api.age) in ("great-war", "modern", "space"):
            wants += [("oil", 10000 if big else 1000), ("rare", 3000 if big else 300),
                      ("rubber", 3000 if big else 300)]
    elif api.res > 6000 and t % 24 == 0:
        wants = [("steel", 400), ("coal", 400)]
    for g, want in wants:
        have = st.get(g, 0) or 0
        if have >= want:
            continue
        stock = (mk.get(g) or {}).get("stock", 0) or 0
        n = int(min(want - have, stock * 0.8, api.res * 0.05 / 14.0))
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

def _fleet(api, mem, provs):
    # a few warships at home keep pirates off the sea trade
    if api.t % 96 != 0 or api.res < 3000 or "shp" not in (api.can_raise or []):
        return
    ns = sum(1 for u in (api.units or []) if u["type"] == "shp")
    want = 8 if api.res < 100000 else 16
    if ns >= want:
        return
    ports = []
    for c in (api.cities or []):
        pr = provs.get(c, {})
        if pr.get("coast") and pr.get("supplied"):
            ports.append(c)
    if not ports:
        api.count("no_port")
        return
    k = mem.get("port", 0)
    for j in range(min(3, want - ns)):
        c = ports[(k + j) % len(ports)]
        if str(api.cmd("recruit shp 1 P%d" % c)).startswith("ok"):
            api.count("recruit_shp")
    mem["port"] = k + 3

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
    field = sum(1 for u in units if not u.get("garrison") and u["type"] != "mil") if rich else len(units)
    nb = len(api.border or {})
    cap_n = 600 + 150 * max(8, nb)
    if rich:
        cap_n *= 2.3
    if t > 3000 and field > cap_n:
        api.count("rec_cap")
        return
    share = bud.get("upkeep_share") or 0
    lim = 0.9 if t < 1500 else 0.7
    if not rich and t > 1200 and share > lim and len(units) > 200:
        api.count("rec_pause_upkeep")
        return
    nat = bud.get("net_after_training")
    if not rich and nat is not None and t > 1200 and nat < 0.1 * max(1, (bud.get("income") or 1)):
        api.count("rec_pause_nat")
        return
    nrec = sum(1 for u in units if u["type"] == "rec")
    nart = sum(1 for u in units if u["type"] in ARTT)
    reserve = 70 if t > 200 else 5
    if api.res > 600:
        reserve = 150
    if rich:
        reserve = 20000
    n = 8 if api.res > 500 else 5
    if api.res > 3000:
        n = 14
    batch = 4 if rich else 1
    if api.res > 300000:
        batch = 8
    mpres = 60 if t > 300 else 5
    if mem.get("ops") and len(units) > 1500:
        mpres = 250        # replacements for the units that are fighting come first
    # money without men: guns need the fewest men for their fire
    menshort = api.mp < 1500 and api.res > 1500 and "art" in can
    if menshort:
        cyc = ["art", "art", "inf", "art", "eng", "art", "cav", "art", "grn"]
    elif "mec" in can:
        cyc = ["art", "arm", "grn", "inf", "art", "mec", "arm", "eng", "grn", "arm", "mec"]
    else:
        cyc = ["art", "inf", "grn", "inf", "art", "cav", "eng", "inf", "arm", "inf", "mec"]
    if armour_seen:
        cyc = cyc + ["atg"]
    for _ in range(n):
        if nrec < (8 if t < 600 else 5):
            typ = "rec"
        else:
            if net < 1 and len(units) > 40 and not rich:
                return
            k = mem.get("cyc", 0)
            mem["cyc"] = k + 1
            typ = cyc[k % len(cyc)]
            if typ == "art" and nart > 0.33 * max(1, len(units)):
                typ = "inf"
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
        if typ in ARTT:
            nart += bn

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
        if str(api.cmd("disband " + ",".join(str(i) for i in ids))).startswith("ok"):
            api.count("disband", len(ids))

def _field(units):
    return sum(u["str"] for u in units if u["type"] != "mil" and not u.get("garrison")) or 1.0

def _strong(api, units):
    # strength is counted in armies seen, not in acres: a vast empty realm is a target, not a threat
    s = set()
    mine = _field(units)
    for f, d in (api.fronts or {}).items():
        if (d.get("seen_str", 0) or 0) > max(5000, 0.6 * mine):
            s.add(f)
    if len(units) < 1000:
        pw = api.powers or {}
        myl = (pw.get(api.me) or {}).get("land", 0) or len([1 for p in (api.provs or {}).values() if p.get("owner") == "me"])
        for f, d in pw.items():
            if (d.get("land", 0) or 0) > max(60, 1.3 * myl):
                s.add(f)
    s.discard(api.me)
    return s

def _purchases(api, mem, provs, targets):
    # idle money: ask partners for steel or for a province on our common border
    t = api.t
    if t % 24 != 18 or api.res < 20000:
        return
    pacts = api.pacts or {}
    on = api.owner_name or {}
    st = api.stock or {}
    out = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
    edep = set((api.enemy_depots or {}).keys()) | set((api.enemy_capitals or {}).values())
    land = {}
    for a in (api.border or {}):
        for b in provs.get(a, {}).get("nbrs", []):
            f = on.get(b)
            if f and f != api.me and b not in edep and provs.get(b, {}).get("owner") == "enemy":
                land.setdefault(f, set()).add(b)
    k = mem.get("buyk", 0)
    mem["buyk"] = k + 1
    room = _over(api) < 0.3
    short = (st.get("steel", 0) or 0) < (5000 if api.res > 200000 else 1200)
    price, amount = (900, 300)
    if api.res > 200000:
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
            r = api.cmd("offer %s trade %d res for P%d" % (f, int(min(60000, api.res * 0.06)), li[k % len(li)]))
            api.count("ask_land")
        else:
            continue
        if str(r).startswith("ok"):
            n += 1

def _longpact(p, t):
    e = p.get("ends")
    return e is None or e - t > 400

def _diplomacy(api, mem, provs, strong, units):
    t = api.t
    pacts = api.pacts or {}
    met = api.met or []
    on = api.owner_name or {}
    wars = set(api.wars or [])
    ov = _over(api)
    mine = _field(units)
    if not mem.get("v3"):
        mem["v3"] = 1
        mem["target"] = None        # choose afresh with the new yardstick
        mem["bl"] = {}
        api.cmd("frontweights 4 0.2")
    nb = {}
    cnt = {}
    gain = {}
    allnb = set()
    for p, f in on.items():
        cnt[f] = cnt.get(f, 0) + 1
        pr = provs.get(p) or {}
        gain[f] = gain.get(f, 0) + (pr.get("y", 0) or 0) * (0.3 if pr.get("harsh") else 1.0) + (3 if pr.get("city") else 0)
    for a in (api.border or {}):
        for b in provs.get(a, {}).get("nbrs", []):
            f = on.get(b)
            if f and f != api.me:
                allnb.add(f)
                if f not in strong:
                    nb[f] = nb.get(f, 0)
    for p, e in (api.enemy or {}).items():
        f = on.get(p)
        if f in nb:
            nb[f] += e.get("str", 0) or 0
    if ov >= 0.95:
        # the realm is at breaking point: finish the wars we have, begin none
        nb = dict((f, s) for f, s in nb.items() if f in wars and not _haspact(pacts, f))
        api.count("over_brake")
    target = mem.get("target")
    if target in strong or (target and ov >= 0.95 and target not in nb):
        target = None
        mem["target"] = None
    # while a pact with the target still runs there is nothing to do but wait for it to lapse
    waiting = bool(target) and _haspact(pacts, target)
    stale = t - max(mem.get("lastop", -999), mem.get("tset", -999)) >= 150 and not mem.get("ops") and not waiting
    if mem.get("nocand", 0) >= 40 and api.res > 20000 and not waiting:
        stale = True
        mem["nocand"] = 0
    # the best neighbour: least strength for the yield it holds
    def score(f):
        return (nb[f] + 3000.0) / max(5.0, gain.get(f, 0))
    if t >= 24 and nb and (target not in nb or stale or (t - mem.get("tset", -999) >= 400 and not mem.get("ops") and not waiting)):
        cands = []
        for f, s in nb.items():
            if s > 0.5 * mine and f not in wars:
                continue
            sc = score(f) * (2.0 if f == target and stale else 1.0)
            if f in wars and not _haspact(pacts, f):
                sc *= 0.4       # finish what has been begun
            cands.append((sc, f))
        cands.sort()
        new = cands[0][1] if cands else None
        if new != target:
            api.count("retarget")
        target = new
        mem["target"] = target
        mem["tset"] = t
    targets = set([target]) if target else set()
    # a weaker faction already at war with us and without a pact stays a target
    for f in sorted(nb, key=score):
        if len(targets) >= 2:
            break
        if f in wars and not _haspact(pacts, f) and nb[f] < 0.6 * mine:
            targets.add(f)
    if t > 3000 and ov < 0.6:
        # remnants of broken realms are finished off whenever their pact runs out
        for f in nb:
            if cnt.get(f, 0) <= 6 and nb[f] < 0.03 * mine:
                targets.add(f)
    if t > 3000 and api.res > 10000:
        if (wars & strong) or ov >= 0.6:
            api.count("no_extra")
            for f in nb:
                if f in wars and f not in pacts:
                    targets.add(f)
        else:
            # one more, so that its pact lapses by the time the present war is won
            busy_str = sum(nb.get(f, 0) for f in targets)
            keep = mem.get("next")
            if keep in nb and keep not in targets and nb[keep] < 0.3 * mine and busy_str < 0.3 * mine:
                targets.add(keep)
            else:
                extra = sorted([f for f in nb if f not in targets and nb[f] < 0.15 * mine], key=score)
                mem["next"] = None
                if extra and busy_str < 0.25 * mine:
                    mem["next"] = extra[0]
                    targets.add(extra[0])
    mem["targets"] = list(targets)
    if t >= 24:
        for f in targets:
            # a pact that runs out soon is left to lapse; only a very long one is broken
            if _haspact(pacts, f) and f not in strong and _longpact(pacts[f], t):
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
                if api.res > 5000:
                    val = {"res": 1.0, "mp": 2.0, "steel": 3.0, "oil": 0.5, "rare": 3.0, "coal": 2.0, "rubber": 0.5}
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
            per = 24 if f in allnb else 48
            if t - sent.get(f, -999) < per:
                continue
            api.cmd("offer %s pact" % f)
            if t - sent.get(f, -999) >= 96:
                api.cmd("say %s Germania offers a pact and will renew it when it runs out." % f)
            sent[f] = t
    if t % 48 == 12 and api.res < 100000:
        st = api.stock or {}
        partners = sorted(f for f, p in pacts.items() if not p.get("broken_by") and f not in targets)
        out = set(o.get("to") for o in (api.offers_out or []))
        n = 0
        if api.res > 4000 and api.mp < 1500 and partners:
            # men for money
            k = mem.get("mpk", 0)
            mem["mpk"] = k + 4
            for j in range(min(4, len(partners))):
                f = partners[(k + j) % len(partners)]
                if f in out:
                    continue
                if str(api.cmd("offer %s trade 450 res for 250 mp" % f)).startswith("ok"):
                    api.count("ask_mp")
                    out.add(f)
        for f in partners:
            if n >= 2 or api.res > 20000:
                break
            if f in out:
                continue
            if (st.get("coal", 0) or 0) > 3000:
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
        r = api.cmd("garrison " + ",".join(str(i) for i in ids))
        if str(r).startswith("ok"):
            api.count("gar_assign", len(ids))

def _fcmd(api, ids):
    # the surplus waits one step behind the line, where it burns half the stores
    mx = 80 if api.t > 3000 else 200
    return api.cmd("front %s max%d" % (",".join(str(i) for i in ids), mx))

def _done(api, ops, key, byid, in_op):
    op = ops[key]
    ids = [i for i in op["art"] + op["inf"] + op.get("rec", []) if i in byid]
    if ids:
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
        r = api.cmd("prepare %s P%d" % (",".join(str(i) for i in li), op["b"]))
        if str(r).startswith("ok"):
            ok += li
    return ok

def _blacklist(mem, b, t):
    bl = mem.setdefault("bl", {})
    bl[str(b)] = t

def _feeds(pr):
    # how many assaulting units (0.5 an hour each) a province feeds through two days of battle
    st = pr.get("stock", 0) or 0
    fl = pr.get("flow", 0) or 0
    return max(20, int((st + 48.0 * fl) / 24.0 * 1.2))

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
        if _haspact(pacts, f) or t - op["t0"] > 500 or len(op["inf"]) < 3 \
                or (f in strong and f not in wars and op["ph"] != "go"):
            api.count("op_abort")
            _blacklist(mem, tg, t)
            _done(api, ops, key, byid, in_op); continue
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
                op["inf"] = ok
                api.cmd("group %s %s" % (_gname(tg), ",".join(str(i) for i in ok)))
                arts = [i for i in op["art"] if not byid[i]["path"]]
                if arts:
                    api.cmd("hold " + ",".join(str(i) for i in arts))
                op["ph"] = "siege"; op["t1"] = t
        elif ph == "siege":
            redo = [i for i in inf if not byid[i]["path"] and byid[i]["prov"] == op["asg"].get(str(i))
                    and byid[i]["state"] != "preparing" and _bon(byid[i]) <= 0 and byid[i].get("plan") != tg]
            if redo:
                _prep(api, op, byid, redo)
            arts = [i for i in op["art"] if not byid[i]["path"] and byid[i]["state"] == "ready"]
            if arts and t % 24 == 0:
                api.cmd("hold " + ",".join(str(i) for i in arts))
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
            dirs = len(set(op["asg"].get(str(i)) for i in inf))
            dry = sum(1 for i in inf if byid[i].get("dry")) / n
            p = _pwin(api, ast, ds, pr, bon, rd, heavy, dirs)
            age = t - op["t1"]
            # most assaults at under 2 to 1 failed; a full fortress wants more still
            odds = ast >= (2.3 if (pr.get("fort", 0) or 0) >= 2.5 else 1.6) * ds
            go = False
            if rd >= 0.6 and age >= 18:
                if ds <= 40:
                    go = True
                elif odds and bon >= 20 and p >= 0.55:
                    go = True
                elif odds and bon >= 40 and p >= 0.42:
                    go = True
            if age >= 120 and rd >= 0.5 and p >= 0.38 and ast >= 2.3 * ds and bon >= 10:
                go = True
            if go and dry > 0.3 and ast < 8.0 * ds:
                # an empty store halves the attack: wait for the wagons
                api.count("op_wait_dry")
                go = False
            if go:
                api.cmd("move %s P%d" % (",".join(str(i) for i in inf), tg))
                api.count("op_launch")
                mem["lastop"] = t
                op["ph"] = "go"; op["t2"] = t
            elif age >= 220:
                api.count("op_timeout")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op)
        elif ph == "go":
            avg = sum(byid[i]["str"] for i in inf) / float(len(inf))
            # crossing a river, hills or frozen ground takes more than four days
            busy = sum(1 for i in inf if byid[i].get("fighting") or byid[i]["path"])
            lim = 168 if busy >= 0.4 * len(inf) else 96
            if t - op["t2"] > lim or avg < 35:
                api.count("op_fail")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op); continue

def _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, garrison, strong, wars):
    t = api.t
    ov = _over(api)
    maxops = 3 if t < 600 else (4 if t < 1500 else 5)
    if len(units) > 1500:
        maxops = max(maxops, 8)
    if len(units) > 4000:
        maxops = 10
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
    hasart = "art" in (api.can_raise or [])
    # guns that cannot reach the next key point (about 5.7 cells) must march with the assault
    arange = ((api.stats or {}).get("art") or {}).get("range", 9) or 9
    march = hasart and arange < 5.5
    late = (t > 12000 or api.res > 25000) and hasart
    # what each of my provinces already has to feed for the assaults under way
    used = {}
    for op in ops.values():
        for i in op["inf"]:
            a = op["asg"].get(str(i))
            if a is not None:
                used[a] = used.get(a, 0) + 1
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
        if _haspact(pacts, f):
            continue
        if f in strong and f not in wars:
            api.count("skip_strong")
            continue
        if f not in targets and f not in wars:
            continue        # a lapsed pact is being renewed: do not open another front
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
        if f in targets:
            val += 15
        if f == mem.get("target"):
            val += 15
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
            and u["str"] >= 70 and u["rdy"] >= 55 and not u.get("fighting") and u.get("dom", 0) == 0
            and u["state"] not in ("routing", "shaken", "refitting")
            and (u["type"] in ARTT or u["type"] in ASLT)]
    short_f = 0.7 if api.res > 50000 else 0.8
    needcap = 34000 if len(units) > 1500 else 16000
    pickcap = 360 if len(units) > 1500 else 160
    for _, b, srcs, ds in cands[:14]:
        if len(ops) >= maxops:
            break
        pb = provs[b]
        # only provinces with stores can carry an assault, each no more men than it feeds
        room = {}
        for a in srcs:
            if (provs[a].get("stock", 0) or 0) < 150:
                continue
            r = _feeds(provs[a]) - used.get(a, 0)
            if r >= 6:
                room[a] = r
        if not room:
            api.count("op_drysrc")
            continue
        srcs = sorted(room.keys(), key=lambda a: -room[a])[:4]
        lim = min(pickcap, sum(room[a] for a in srcs))
        pts = [(a, provs[a].get("x", 0) or 0, provs[a].get("y0", 0) or 0) for a in srcs]
        fm = 1.0 + 0.4 * (pb.get("fort", 0) or 0)
        td = _td(pb) + (0.25 if pb.get("city") else 0)
        need = max(2.5 * ds * fm * td, 600)
        need = min(need, needcap, lim * 95.0)
        if need * short_f < 1.6 * ds:
            api.count("op_toostrong")
            continue
        near_i = []; near_a = []
        for u in pool:
            if u["id"] in in_op:
                continue
            pu = provs.get(u["prov"], {})
            ux = pu.get("x", 0) or 0; uy = pu.get("y0", 0) or 0
            best = None
            for a, ax, ay in pts:
                d = abs(ux - ax) + abs(uy - ay)
                if best is None or d < best[0]:
                    best = (d, a)
            if best is None or best[0] > 90:
                continue
            if u["type"] in ARTT:
                near_a.append((best[0], best[1], u))
            else:
                near_i.append((best[0], best[1], u))
        near_i.sort(key=lambda z: z[0]); near_a.sort(key=lambda z: z[0])
        pick = []; s = 0
        guns = []
        if march and ds > 200:
            for d, a, u in near_a:
                if s >= 0.3 * need or d > 60:
                    break
                guns.append((a, u)); s += u["str"]
        for d, a, u in near_i:
            if s >= need or len(pick) + len(guns) >= lim:
                break
            pick.append((a, u)); s += u["str"]
        if len(pick) < 6 or s < need * short_f:
            api.count("op_short")
            continue
        arts = [] if march else [u for d, a, u in near_a[:40]]
        if hasart and not march and ds > 600 and len(arts) < 3:
            api.count("op_noart")
            continue
        pick = pick + guns
        # share the stack out over the sources in proportion to what each can feed
        left = dict((a, room[a]) for a in srcs)
        placed = []
        for a, u in pick:
            a2 = max(srcs, key=lambda q: left[q] / float(room[q]))
            left[a2] -= 1
            placed.append((a2, u))
        pick = placed
        bya = {}
        asg = {}
        for a, u in pick:
            bya.setdefault(a, []).append(u["id"])
        for a, li in bya.items():
            api.cmd("move %s P%d" % (",".join(str(i) for i in li), a))
            used[a] = used.get(a, 0) + len(li)
            for i in li:
                asg[str(i)] = a
                in_op.add(i)
        a0 = srcs[0]
        if arts:
            api.cmd("move %s P%d" % (",".join(str(u["id"]) for u in arts), a0))
            for u in arts:
                in_op.add(u["id"])
        recs = []
        for u in units:
            if u["type"] == "rec" and u["id"] not in in_op and not u.get("fighting"):
                api.cmd("move %d P%d" % (u["id"], a0))
                in_op.add(u["id"]); recs.append(u["id"])
                break
        api.count("op_new")
        if guns:
            api.count("op_guns", len(guns))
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
    if "lastcall" not in mem or not mem.get("callv3"):
        mem["callv3"] = 1
        mem["lastcall"] = t        # just rewritten: the next periodic review is far off
    last = mem["lastcall"]
    ov = _over(api)
    pd = max(mem.get("dpeak", 0), nd)
    mem["dpeak"] = pd
    why = None
    if pd >= 3 and nd <= 0.6 * pd and t - last > 600:
        why = "depots were lost (%d -> %d), provinces %d peak %d, overreach %.2f" % (pd, nd, nown, peak, ov)
    elif peak > 30 and nown < 0.75 * peak and t - last > 1500:
        why = "land shrank to %d from peak %d, overreach %.2f" % (nown, peak, ov)
    elif t - last > 11000:
        why = "periodic review at t%d year %d, provinces %d, overreach %.2f" % (t, api.year, nown, ov)
    if why:
        if api.call_home(why):
            mem["lastcall"] = t
            mem["peak"] = nown
            mem["dpeak"] = nd

def tick(api):
    mem = api.mem
    t = api.t
    units = [u for u in (api.units or []) if u.get("dom", 0) == 0 and not u.get("at_sea")]
    provs = api.provs or {}
    enemy = api.enemy or {}
    pacts = api.pacts or {}
    on = api.owner_name or {}
    wars = set(api.wars or [])
    try:
        strong = _strong(api, units)
    except Exception:
        strong = set()
        api.count("err_strong")
    ops = mem.setdefault("ops", {})
    for k in list(ops.keys()):
        if "inf" not in ops[k]:
            del ops[k]
    in_op = set()
    for op in ops.values():
        for i in op["inf"] + op["art"] + op.get("rec", []):
            in_op.add(int(i))
    garrison = set(mem.get("gar", []))
    byid = {}
    for u in units:
        byid[u["id"]] = u

    armour_seen = False
    for e in enemy.values():
        ty = e.get("types") or {}
        if isinstance(ty, dict) and (ty.get("arm") or ty.get("hvt") or ty.get("mec")):
            armour_seen = True
            break

    try: _callhome(api, mem)
    except Exception: api.count("err_call")
    try: _research(api)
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
    try: _fleet(api, mem, provs)
    except Exception: api.count("err_fleet")
    try: _recruit(api, mem, units, armour_seen, provs)
    except Exception: api.count("err_recruit")
    try: _trim(api, units, in_op)
    except Exception: api.count("err_trim")
    try: _diplomacy(api, mem, provs, strong, units)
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

    try:
        nexp = sum(1 for u in units if u.get("expand"))
        cap_exp = max(40, int(len(units) * 0.4)) if t < 700 else 40
        can_expand = bool(api.neutral_border) or bool(far)
        if _over(api) >= 0.95:
            can_expand = False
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
                if far and (not api.neutral_border or k % 3 == 0):
                    r = api.cmd("expand %d P%d" % (i, far[(k // 3) % len(far)]))
                    if not str(r).startswith("ok"):
                        api.cmd("expand %d" % i)
                else:
                    api.cmd("expand %d" % i)
                k += 1
                nexp += 1
            else:
                idle_front.append(i)
        mem["fk"] = k
        if idle_front:
            _fcmd(api, idle_front)
    except Exception:
        pass
```
