Money has no sink at home, so land is the only thing worth buying with it. Muscovy (at war with us, weakly held, capital P645 next to our lines) becomes the first target. Albion is second: its pact runs out at t6366 and its capital lies beside 212 idle men. The front order is weighted towards wars and capped lower on quiet borders. More and larger prepared operations run at once, with earlier relief of worn units. Dry stacks such as P717 are thinned so stores refill. A neighbour's size alone no longer protects it, only its visible army. Spare res goes to development, a road net, more depots (vital from the industrial age), natalist families, and offers to buy border provinces.

```python
TERR = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
LAND = ("inf", "grn", "eng", "mec", "arm", "hvt", "mtn", "mot", "cav", "art", "rkt")
GUNS = ("art", "rkt", "eng")
LATE = ("industrial", "great-war", "modern", "space")
EARLY = ("ancient", "medieval", "gunpowder")

DISC = ["roads", "irrigation", "masonry", "iron_working", "siege_engines", "horse_riding", "galleys",
        "pikes_crossbows", "crop_rotation", "trebuchet", "sailing", "stirrup",
        "gunpowder", "banking", "matchlock", "navigation", "grenadiers",
        "steam_power", "rifling", "vaccination", "steel_guns", "railways", "public_schooling", "sanitation",
        "machine_guns", "fertiliser", "heavy_artillery", "combustion", "tanks", "anti_tank_guns", "flight",
        "bombers",
        "assault_rifles", "mechanisation", "green_revolution", "antibiotics", "rocket_artillery",
        "heavy_armour", "jet_engines",
        "rocketry", "composite_armour", "satellites", "ballistic_missiles", "guided_weapons",
        "dragoons", "ships_of_the_line", "castles", "hillmen", "field_engineering", "ironclads",
        "dreadnoughts", "submarines", "contraception", "carriers"]

LINES = ["logistics", "staffwork", "farming", "industry", "art.weapons", "inf.protection", "medicine",
         "discipline", "conscription", "mining", "drill", "art.protection", "grn.weapons", "arm.weapons",
         "mec.weapons", "inf.mobility", "cav.weapons", "grn.protection", "arm.protection", "mec.protection",
         "rkt.weapons", "hvt.weapons", "hvt.protection", "atg.weapons", "refining", "drilling", "fieldworks",
         "eng.weapons", "cav.protection", "art.mobility", "arm.mobility", "mec.mobility", "eng.protection",
         "eng.mobility", "cav.mobility", "mil.protection", "mil.weapons"]

MIX = {"inf": 5.0, "art": 2.5, "cav": 0.4, "eng": 0.4, "grn": 2.0, "mtn": 0.3, "mot": 0.5,
       "arm": 3.0, "mec": 3.0, "hvt": 1.0, "rkt": 1.5, "atg": 0.4}


def _ok(r):
    return str(r).startswith("ok")

def _ids(li):
    return ",".join(str(i) for i in li)

def _td(pr):
    return TERR.get(str(pr.get("terrain", "p"))[:1].lower(), 1.0)

def _bon(u):
    b = u.get("bonus", 0) or 0
    if 0 < b <= 0.76:
        b = b * 100.0
    return b

def _holds(pr):
    h = pr.get("holds")
    if h is None:
        h = 100
    return max(5.0, float(h))

def _xy(pr):
    return (pr.get("x", 0) or 0, pr.get("y0", 0) or 0)

def _dist(provs, a, b):
    ax, ay = _xy(provs.get(a, {}))
    bx, by = _xy(provs.get(b, {}))
    return math.hypot(ax - bx, ay - by)

def _ds(enemy, provs, b):
    e = enemy.get(b)
    if e:
        return (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
    return 0.0 if provs.get(b, {}).get("visible") else 200.0

def _pact(pacts, f):
    return f in pacts and not pacts[f].get("broken_by")

def _overreach(api):
    return (api.people or {}).get("over", 0) or 0.0

def _targets(mem):
    return set(f for f in (mem.get("target"), mem.get("target2")) if f)

def _afford(api, cost, reserve=0):
    st = api.stock or {}
    if not isinstance(cost, dict):
        return api.res >= (cost or 0) + reserve
    for k, v in cost.items():
        if k in ("hours", "mp") or not isinstance(v, (int, float)):
            continue
        have = api.res if k == "res" else st.get(k, 0)
        if (have or 0) < v + (reserve if k == "res" else 0):
            return False
    return True

def _fcmd(api, ids):
    # no border province gets more front units than its inflow can feed with a lot to spare
    if not ids:
        return ""
    provs = api.provs or {}
    hs = [_holds(provs.get(b, {})) for b in (api.border or {})]
    m = sum(hs) / len(hs) if hs else 120.0
    mx = int(max(12, min(200, 0.45 * m)))
    return api.cmd("front %s max%d" % (_ids(ids), mx))


# ---------------------------------------------------------------- research, state

def _next_disc(api):
    best = None
    for k, d in enumerate(DISC):
        i = (api.tree or {}).get(d)
        if not i or i.get("status") != "open" or (i.get("gate") or 0) > 0:
            continue
        key = (0 if (i.get("seeped") or 0) >= 0.6 else 1, k)
        if best is None or key < best[0]:
            need = i.get("res_now")
            if need is None:
                c = i.get("cost") or {}
                need = c.get("res", 9999) if isinstance(c, dict) else 9999
            best = (key, d, need or 0)
    return best

def _research(api, mem):
    rs = api.research or []
    busy = set(r[0] for r in rs)
    nx = _next_disc(api)
    save = 0
    if nx and not api.discovery:
        save = nx[2]
        if len(rs) < 2 and api.res >= nx[2] + 10:
            if _ok(api.cmd("research " + nx[1])):
                busy.add(nx[1])
                save = 0
                api.count("disc_started")
    elif nx and api.discovery:
        for r in rs:
            if r[0] == api.discovery and (r[2] or 0) <= 96:
                save = nx[2]
    mem["save"] = save
    # one slot always stays free for the discovery
    lines = [b for b in busy if b != api.discovery and b not in DISC]
    if lines or len(busy) >= 2:
        return
    tries = 0
    for line in LINES:
        i = (api.tech or {}).get(line)
        if not i or i.get("status") != "open" or not i.get("cost"):
            continue
        if "." in line and line.split(".")[0] not in (api.can_raise or []):
            continue
        if _afford(api, i["cost"], save + 60):
            if _ok(api.cmd("research " + line)):
                api.count("line_started")
                return
            tries += 1
            if tries >= 4:
                return

def _policies(api):
    if api.t % 96 != 54:
        return
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    want = []
    if "equality" in (can.get("family") or []) or pol.get("family") == "equality":
        want.append(("family", "equality"))
    elif api.res > 5000 and str(api.age) in EARLY:
        # money is plentiful, people are not
        want.append(("family", "natalist"))
    if (api.income or 0) > 80:
        want.append(("health", "public"))
    if str(api.age) in LATE:
        n = pe.get("provinces", 0) or 0
        done = pe.get("integrated", 0) or 0
        want.append(("rule", "autonomy" if n - done > 0.2 * max(1, n) else "direct"))
        want.append(("service", "standard"))
    else:
        want.append(("rule", "assimilate"))
        if api.mp > 4000:
            want.append(("service", "light"))
        elif api.mp < 1500:
            want.append(("service", "standard"))
    for area, ch in want:
        if pol.get(area) != ch and ch in (can.get(area) or []):
            if _ok(api.cmd("policy %s %s" % (area, ch))):
                api.count("pol_" + ch)

def _hot(api, provs, on, pacts, targets):
    hot = set()
    wars = set(api.wars or [])
    for a in (api.border or {}):
        for b in provs.get(a, {}).get("nbrs", []):
            f = on.get(b)
            if f and f != api.me and not _pact(pacts, f) and (f in wars or f in targets):
                hot.add(a)
                break
    return hot

def _market(api):
    if not api.met or api.t % 24 != 6:
        return
    st = api.stock or {}
    mk = api.market or {}
    if str(api.age) in EARLY:
        keep = {"oil": 3000, "rubber": 1200, "rare": 1200, "coal": 3000, "steel": 5000}
        if api.res < 5000:
            keep = {"oil": 60, "rubber": 40, "rare": 35, "coal": 900, "steel": 1800}
    else:
        keep = {"oil": 5000, "rubber": 2000, "rare": 2000, "coal": 4000, "steel": 8000}
    if api.res < 20000:
        for g, k in keep.items():
            have = st.get(g, 0) or 0
            pr = (mk.get(g) or {}).get("sell_price", 0) or 0
            if have > k + 15 and pr >= 3.0:
                n = int(min(300, have - k))
                if _ok(api.cmd("sell %s %d" % (g, n))):
                    api.count("sell_" + g, n)
    if api.res > 5000:
        rich = api.res > 20000
        for g, want in (("steel", 5000 if rich else 1500), ("coal", 2500 if rich else 500),
                        ("rubber", 1500 if rich else 0), ("oil", 4000 if rich else 0)):
            have = st.get(g, 0) or 0
            m = mk.get(g) or {}
            if have < want and (m.get("buy_price", 99) or 99) < 12:
                n = int(min(want - have, 0.5 * (m.get("stock", 0) or 0), api.res * 0.1 / 12.0))
                if n >= 5 and _ok(api.cmd("buy %s %d" % (g, n))):
                    api.count("buy_" + g, n)

def _hands_ok(pr, level, slack=10.0):
    # a level is worth its full yield only with 50 thousand people behind it
    p = pr.get("people")
    if p is not None:
        return p >= 50.0 * level - slack
    h = pr.get("dev_hands")
    return h is None or level <= h + 0.3

def _economy(api, mem, provs, hot):
    if api.t % 24 != 12:
        return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = 8 if api.res < 3000 else (24 if api.res < 50000 else 80)
    n = maxw - len(works)
    if n <= 0:
        return
    busy = set(w[1] for w in works if len(w) > 1 and w[0] in ("dev", "infra"))
    st = api.stock or {}
    left = api.res - mem.get("save", 0) - 60
    coal = st.get("coal", 0) or 0
    steel = st.get("steel", 0) or 0
    floor = 30 if str(api.age) == "ancient" else 150
    rich = api.res > 20000 + mem.get("save", 0)
    hs = 35.0 if rich else 10.0
    if rich:
        hot = set()
    slack = 0.5 if api.res > 4000 + mem.get("save", 0) else 0.0
    cands = []
    listed = set()
    for p in (eco.get("provs") or []):
        i = p.get("prov")
        listed.add(i)
        pr = provs.get(i, {})
        if i in busy or i in hot or not pr.get("supplied", True):
            continue
        dev = p.get("dev", 0) or 0
        sc = (p.get("base", 0) or 0) * (p.get("agg", 1) or 1) * (1.3 if p.get("city") else 1.0) - 0.6 * dev
        cands.append((-sc, i, p))
    cands.sort(key=lambda z: (z[0], z[1]))
    for over in ((0.0, slack) if slack else (0.0,)):
        for _, i, p in cands:
            if n <= 0:
                return
            if i in busy:
                continue
            dev = p.get("dev", 0) or 0
            room = p.get("room", 0) or 0
            c = p.get("dev_cost")
            if c and dev + 1 <= room + over and _hands_ok(provs.get(i, {}), dev + 1, hs):
                if left >= (c.get("res", 0) or 0) and coal >= (c.get("coal", 0) or 0):
                    if _ok(api.cmd("develop P%d" % i)):
                        api.count("develop")
                        left -= c.get("res", 0) or 0
                        coal -= c.get("coal", 0) or 0
                        n -= 1
                        busy.add(i)
                        continue
            c = p.get("infra_cost")
            if c and ((p.get("infra", 0) or 0) < 1 or dev + 1 > room or rich):
                if left >= (c.get("res", 0) or 0) and steel >= (c.get("steel", 0) or 0) + floor:
                    if _ok(api.cmd("build P%d" % i)):
                        api.count("build")
                        left -= c.get("res", 0) or 0
                        steel -= c.get("steel", 0) or 0
                        n -= 1
                        busy.add(i)
    raw = []
    for i, pr in provs.items():
        if pr.get("owner") != "me" or i in listed or i in busy or i in hot:
            continue
        if not pr.get("supplied") or pr.get("harsh"):
            continue
        if not _hands_ok(pr, 1, hs):
            continue
        raw.append((-(pr.get("y", 0) or 0), i))
    raw.sort()
    for _, i in raw:
        if n <= 0 or left < 50 or coal < 8:
            break
        if _ok(api.cmd("develop P%d" % i)):
            api.count("develop_raw")
            n -= 1
            left -= 50
            coal -= 8

def _links(api, mem, provs, hot):
    if api.t % 24 != 18:
        return
    known = set(api.known or [])
    spare = api.res - mem.get("save", 0)
    kind = None
    steel = (api.stock or {}).get("steel", 0) or 0
    if "railways" in known and steel > 800 and spare > 1500:
        kind = "rail"
    elif "roads" in known and spare > 250:
        kind = "road"
    ends = sorted(hot) or sorted((api.border or {}).keys())
    deps = [d for d, i in (api.depots or {}).items() if not i.get("opens_in")]
    if not kind:
        return
    done = mem.setdefault("lkdone", {})
    if ends and deps:
        k = mem.get("lk", 0)
        m = 2 if spare < 10000 else 6
        for j in range(min(m, len(ends))):
            b = ends[(k + j) % len(ends)]
            d = min(deps, key=lambda q: _dist(provs, q, b))
            key = "%s%d-%d" % (kind, d, b)
            if d == b or api.t - done.get(key, -9999) < 600:
                continue
            if _ok(api.cmd("%s P%d P%d" % (kind, d, b))):
                api.count("link_" + kind)
            else:
                done[key] = api.t
        mem["lk"] = k + m
    if spare < 15000:
        return
    # idle money: a net of roads (later railways) between all neighbouring provinces of ours
    lvl = 2 if kind == "rail" and steel > 2000 else 1
    kind = "rail" if lvl == 2 else "road"
    have = set()
    for r in (api.links or []):
        if r[2] >= lvl:
            have.add((min(r[0], r[1]), max(r[0], r[1])))
    n = 0
    for a, pa in provs.items():
        if pa.get("owner") != "me" or not pa.get("supplied") or pa.get("harsh"):
            continue
        sea = set(pa.get("sea") or [])
        for b in pa.get("nbrs", []):
            if b <= a or b in sea or (a, b) in have:
                continue
            pb = provs.get(b, {})
            if pb.get("owner") != "me" or not pb.get("supplied") or pb.get("harsh"):
                continue
            key = "%s%d-%d" % (kind, a, b)
            if api.t - done.get(key, -9999) < 600:
                continue
            done[key] = api.t
            if _ok(api.cmd("%s P%d P%d" % (kind, a, b))):
                api.count("net_" + kind)
            n += 1
            if n >= 40:
                return

def _depots(api, mem, provs):
    t = api.t
    deps = api.depots or {}
    if t % 48 == 30 and len(deps) > 1:
        # exposed depots hold little of the treasury
        for d, i in deps.items():
            if i.get("opens_in"):
                continue
            fd = i.get("foreign_dist")
            w = 1 if (i.get("exposed") or fd == 1) else (3 if fd == 2 else (6 if fd == 3 else 12))
            if d == api.capital:
                w *= 2
            cur = i.get("weight")
            if cur is None or abs(float(cur) - w) > 0.01:
                api.cmd("depot P%d %d" % (d, w))
    if t % 24 != 18 or api.res < 250 + mem.get("save", 0):
        return
    late = str(api.age) in LATE
    rich = api.res > 10000 + mem.get("save", 0)
    nown = (api.people or {}).get("provinces", 0) or 0
    # from the industrial age every step from a depot costs dearly: many depots, close together
    per = 4 if late and rich else (7 if late or rich else 12)
    if len(deps) >= min(110, max(4, nown // per)):
        return
    loaded = any((i.get("load", 0) or 0) > 0.8 * (i.get("capacity", 30) or 30) for i in deps.values())
    if not loaded and _overreach(api) <= 0 and api.res < 3000 and not late:
        return
    border = set((api.border or {}).keys())
    gap = 9 if late and rich else 13
    pts = list(deps.keys())
    for _ in range(3 if rich else 1):
        best = None
        for i, pr in provs.items():
            if pr.get("owner") != "me" or not pr.get("supplied") or pr.get("harsh") or i in border or i in pts:
                continue
            if (pr.get("unrest") or 0) > 0.5:
                continue
            dm = min([_dist(provs, i, d) for d in pts] or [99])
            if dm < gap:
                continue
            sc = min(dm, 60) + (25 if pr.get("city") else 0)
            if best is None or sc > best[0]:
                best = (sc, i)
        if not best:
            break
        pts.append(best[1])
        if _ok(api.cmd("depot P%d" % best[1])):
            api.count("depot_open")


# ---------------------------------------------------------------- army size and quality

def _sites(api, provs):
    li = []
    for c, d in (api.city_dist or {}).items():
        d = 50 if d is None else d
        pr = provs.get(c, {})
        if d >= 2 and pr.get("owner") == "me" and pr.get("supplied") and not pr.get("harsh"):
            li.append((d, c))
    li.sort()
    return [c for d, c in li[:5]] or [api.capital]

def _can_pay(purse, c, n, keep_res, keep_mp):
    for k, v in c.items():
        if k == "hours" or not isinstance(v, (int, float)) or v <= 0:
            continue
        keep = keep_res if k == "res" else (keep_mp if k == "mp" else 0)
        if (purse.get(k, 0) or 0) < v * n + keep:
            return False
    return True

def _recruit(api, mem, units, provs, armour):
    bud = api.budget or {}
    net = (bud.get("net", api.income) or 0) - (bud.get("supply_cost") or 0)
    nat = bud.get("net_after_training")
    nat = net if nat is None else nat - (bud.get("supply_cost") or 0)
    income = max(1.0, bud.get("income") or 1)
    can = set(api.can_raise or ["inf"])
    costs = api.unit_costs or {}
    save = mem.get("save", 0)
    purse = dict(api.stock or {})
    purse["res"] = api.res
    purse["mp"] = api.mp
    # money for the next discovery and for re-equipping the army comes before more men
    keep = save + 120 + min(4000, 1.0 * len(units))
    sites = _sites(api, provs)
    # men kept back to replace the losses of the units that fight
    keep_mp = 1500 if len(units) > 1500 else 40
    cnt = {}
    for u in (api.units or []):
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1

    def buy(typ, n, where, floor):
        c = costs.get(typ)
        if not c or not _can_pay(purse, c, n, floor, keep_mp):
            return False
        if not _ok(api.cmd("recruit %s %d P%d" % (typ, n, where))):
            return False
        for k, v in c.items():
            if k != "hours" and isinstance(v, (int, float)):
                purse[k] = (purse.get(k, 0) or 0) - v * n
        cnt[typ] = cnt.get(typ, 0) + n
        api.count("recruit_" + typ, n)
        return True

    if cnt.get("rec", 0) < 6 and api.t % 24 == 0:
        buy("rec", 1, sites[0], save + 60)
    # a few warships keep pirates off the sea trade
    if "shp" in can and api.t % 48 == 0 and cnt.get("shp", 0) < 12 and net > 20:
        for c in (api.cities or []):
            pr = provs.get(c, {})
            if pr.get("coast") and pr.get("supplied"):
                if buy("shp", 1, c, save + 60):
                    break
    if net < 0 or nat < 0.12 * income:
        api.count("rec_pause_budget")
        return
    nown = sum(1 for p in provs.values() if p.get("owner") == "me")
    late = str(api.age) in LATE
    cap = max((25.0 if late else 40.0) * nown, 300.0)
    if api.res > 20000 + save:
        cap *= 1.5
    cap = min(cap, 8000.0)
    n = len(units)
    if isinstance(bud.get("in_training"), (int, float)):
        n += int(bud.get("in_training"))
    if late and "mil" in can and api.res > 2000 + save:
        want = min(mem.get("garneed", 0), 2000)
        if cnt.get("mil", 0) < want:
            buy("mil", 10, sites[0], keep)
    k = mem.get("site", 0)
    for _ in range(6):
        if n >= cap:
            api.count("rec_cap")
            break
        kinds = [x for x in MIX if x in can]
        if not kinds:
            break
        w = dict((x, MIX[x]) for x in kinds)
        if armour and "atg" in w:
            w["atg"] = 1.5
        tw = sum(w.values())
        tot = max(1, sum(cnt.get(x, 0) for x in kinds))
        kinds.sort(key=lambda x: cnt.get(x, 0) / float(tot) - w[x] / tw)
        done = False
        size = 1 if api.res < 20000 else 5
        for x in kinds[:4] + ["inf"]:
            if x in can and buy(x, size, sites[k % len(sites)], keep):
                done = True
                break
        if not done:
            break
        k += 1
        n += size
    mem["site"] = k

def _refit(api, mem, units, busy, hot):
    if api.t % 12 != 0 or (api.old_units or 0) <= 0:
        return
    c = [u for u in units if u.get("old") and u.get("can_refit") and u["id"] not in busy
         and not u.get("fighting") and not u["path"] and u["type"] != "rec"]
    if not c:
        return
    # the rear first, militia last
    c.sort(key=lambda u: (1 if u["type"] == "mil" else 0, 1 if u["prov"] in hot else 0, u["id"]))
    purse = dict(api.stock or {})
    purse["res"] = api.res - mem.get("save", 0) - 60
    out = []
    for u in c:
        cost = (api.refit_cost or {}).get(u["type"]) or {}
        its = [(k, v) for k, v in cost.items() if isinstance(v, (int, float)) and k != "hours" and v > 0]
        if any((purse.get(k, 0) or 0) < v for k, v in its):
            continue
        for k, v in its:
            purse[k] = purse.get(k, 0) - v
        out.append(u["id"])
        if len(out) >= 400:
            break
    if out and _ok(api.cmd("refit " + _ids(out))):
        api.count("refit", len(out))

def _trim(api, units, busy):
    if api.t % 96 != 42:
        return
    bud = api.budget or {}
    net = (bud.get("net", 0) or 0) - (bud.get("supply_cost") or 0)
    if net >= 0 or api.res > 40 * -net:
        return
    c = [u for u in units if u["id"] not in busy and not u.get("fighting") and u["type"] != "rec"
         and not u.get("garrison") and u["state"] in ("ready", "digging")]
    c.sort(key=lambda u: (0 if u.get("old") else 1, 0 if u["type"] == "mil" else 1, u["str"]))
    ids = [u["id"] for u in c[:max(1, int(0.03 * len(units)))]]
    if ids and _ok(api.cmd("disband " + _ids(ids))):
        api.count("disband", len(ids))


# ---------------------------------------------------------------- diplomacy

def _strong(api, units):
    # what counts is the army we see across the border, not the size of the realm behind it
    s = set()
    mine = sum(u["str"] for u in units if u["type"] != "mil")
    for f, d in (api.fronts or {}).items():
        if (d.get("seen_str", 0) or 0) > max(20000, 0.7 * mine):
            s.add(f)
    s.discard(api.me)
    return s

def _diplomacy(api, mem, units, provs, on, pacts, strong, enemy):
    t = api.t
    wars = set(api.wars or [])
    nb = {}
    cnt = {}
    for p, f in on.items():
        cnt[f] = cnt.get(f, 0) + 1
    seen = {}
    for a in (api.border or {}):
        for b in provs.get(a, {}).get("nbrs", []):
            f = on.get(b)
            if f and f != api.me and b not in seen:
                seen[b] = f
                nb[f] = nb.get(f, 0) + _ds(enemy, provs, b)
    target = mem.get("target")
    second = mem.get("target2")
    ov = _overreach(api)
    fit = (api.army(0) or {}).get("ready", 1) or 0
    if fit > 1.5:
        fit = fit / 100.0

    def score(f, old):
        return (nb[f] / 100.0 + 0.6 * cnt.get(f, 0) - (60 if f in wars else 0)
                + (400 if f == old else 0))

    # the first target
    last = max(mem.get("lastwin", -9999), mem.get("tset", -9999))
    old = None
    if target and (target not in nb or (target in strong and target not in wars) or t - last > 900):
        old = target
        target = None
    if not target and second and second in nb and second not in strong:
        target = second
        second = None
        mem["tset"] = t
    if not target and nb and ov < 0.8:
        c = [(score(f, old), f) for f in nb if f not in strong or f in wars]
        # a new war is begun only by an army that is fit for it
        c = [z for z in c if z[1] in wars or fit >= 0.5]
        if c:
            target = min(c)[1]
            mem["tset"] = t
            api.count("retarget")

    # a second one, only when it is weak and the army has men to spare
    mine = sum(u["str"] for u in units if u["type"] != "mil")
    if second and (second == target or second not in nb or second in strong or ov >= 0.5
                   or t - mem.get("tset2", t) > 1500):
        second = None
    if target and not second and ov < 0.5 and len(units) > 1500 and fit >= 0.5:
        c = [(score(f, None), f) for f in nb
             if f != target and f != old and f not in strong and nb[f] < 0.25 * mine]
        if c:
            second = min(c)[1]
            mem["tset2"] = t
            api.count("second_target")
    mem["target"] = target
    mem["target2"] = second
    aims = _targets(mem)

    # a dated pact with a target is left to run out; only an endless one has to be ended
    for f in aims:
        if _pact(pacts, f) and pacts[f].get("ends") is None:
            api.cmd("break %s" % f)
            api.count("break_pact")
    for o in (api.offers_in or []):
        f = o.get("frm")
        kind = o.get("kind")
        yes = False
        if kind in ("pact", "alliance"):
            yes = f not in aims
        elif kind == "trade":
            val = {"res": 1.0, "mp": 0.8, "steel": 5.0, "oil": 4.0, "rare": 5.0, "coal": 4.0, "rubber": 4.0}
            give = o.get("you_give") or {}
            get = o.get("they_give") or {}
            if all(k in val for k in give):
                g = sum(val.get(k, 1.0) * v for k, v in get.items() if isinstance(v, (int, float)))
                y = sum(1.3 * val[k] * v for k, v in give.items() if isinstance(v, (int, float)))
                yes = g >= y and _afford(api, give, mem.get("save", 0) + 50)
        api.cmd("%s %s" % ("accept" if yes else "reject", o["id"]))
    if t % 24 == 0:
        out = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
        sent = mem.setdefault("psent", {})
        for f in (api.met or []):
            if f in aims or f in out:
                continue
            if _pact(pacts, f):
                e = pacts[f].get("ends")
                if e is None or e - t > 90:
                    continue
            if t - sent.get(f, -999) < 48:
                continue
            api.cmd("offer %s pact 192" % f)
            sent[f] = t
    # idle money may buy land outright
    if t % 96 == 36 and api.res > 30000 + mem.get("save", 0) and ov < 0.5:
        edep = set((api.enemy_depots or {}).keys()) | set((api.enemy_capitals or {}).values())
        asked = mem.setdefault("asked", {})
        best = {}
        for b, f in seen.items():
            if f in aims or f in wars or b in edep:
                continue
            key = (asked.get(str(b), -1), -(provs.get(b, {}).get("y", 0) or 0), b)
            if f not in best or key < best[f]:
                best[f] = key
        for f, key in best.items():
            b = key[2]
            asked[str(b)] = t
            if _ok(api.cmd("offer %s trade 2500 res for P%d" % (f, b))):
                api.count("land_bid")


# ---------------------------------------------------------------- holding and feeding

def _garrison(api, mem, units, busy, provs):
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
    want = min(need, int(0.3 * len(units)))
    if ngar >= want:
        return
    border = set((api.border or {}).keys())
    c = []
    for u in units:
        if u["type"] not in ("mil", "inf") or u.get("garrison") or u["id"] in busy or u.get("fighting"):
            continue
        if u.get("expand") or u.get("explore") or u["state"] in ("routing", "shaken", "assault", "refitting"):
            continue
        c.append(((0 if u["type"] == "mil" else 2) + (1 if u["prov"] in border else 0), u["id"]))
    c.sort()
    ids = [i for _, i in c[:min(200, want - ngar)]]
    if ids and _ok(api.cmd("garrison " + _ids(ids))):
        api.count("gar_assign", len(ids))

def _shed(api, mem, units, busy, provs, count):
    # stacks that eat more than arrives send their most worn units to rest in the interior
    rest = mem.setdefault("rest", {})
    byid = dict((u["id"], u) for u in units)
    back = []
    for k in list(rest.keys()):
        u = byid.get(int(k))
        if not u:
            del rest[k]
            continue
        age = api.t - rest[k]
        if (age >= 24 and u["rdy"] >= 80 and u["str"] >= 75 and not u["path"]) or age > 400:
            del rest[k]
            back.append(u["id"])
    if back:
        _fcmd(api, back)
        api.count("rest_back", len(back))
    if api.t % 12 != 0:
        return
    border = set((api.border or {}).keys())
    room = {}
    for i, pr in provs.items():
        if pr.get("owner") == "me" and pr.get("supplied") and not pr.get("harsh") and i not in border \
                and (pr.get("stock", 0) or 0) > 250:
            r = int(0.9 * _holds(pr)) - count.get(i, 0)
            if r > 0:
                room[i] = r
    byp = {}
    for u in units:
        if u["id"] in busy or str(u["id"]) in rest or u.get("fighting") or u.get("garrison") or u.get("expand"):
            continue
        if u["path"] or u["type"] == "rec" or u["state"] in ("routing", "assault", "refitting"):
            continue
        byp.setdefault(u["prov"], []).append(u)
    for p, li in byp.items():
        pr = provs.get(p, {})
        if pr.get("owner") != "me":
            continue
        h = _holds(pr)
        n = count.get(p, 0)
        stock = pr.get("stock", 0) or 0
        if n > 1.1 * h and stock <= 200:
            surplus = n - int(0.75 * h)
        elif stock < 60 and n > 0.12 * h + 10 and sum(u["rdy"] for u in li) < 40.0 * len(li):
            # an empty store and spent men: leave a guard and let the stock fill again
            surplus = n - int(0.08 * h + 10)
            api.count("dry_relief")
        else:
            continue
        li.sort(key=lambda u: (u["rdy"], u["str"]))
        li = li[:surplus]
        for q in sorted(room, key=lambda q: _dist(provs, p, q)):
            if not li:
                break
            m = room[q]
            if m <= 0:
                continue
            part = li[:m]
            li = li[m:]
            if _ok(api.cmd("move %s P%d" % (_ids([u["id"] for u in part]), q))):
                room[q] -= len(part)
                for u in part:
                    rest[str(u["id"])] = api.t
                api.count("rest_sent", len(part))


# ---------------------------------------------------------------- attacks

def _pool(units, provs, busy, in_op):
    return [u for u in units if u["id"] not in busy and u["id"] not in in_op and u["type"] in LAND
            and not u.get("expand") and not u.get("explore") and not u.get("garrison")
            and not u.get("fighting") and u["str"] >= 70 and u["rdy"] >= 60
            and u["state"] not in ("routing", "shaken", "refitting", "assault")
            and provs.get(u["prov"], {}).get("owner") == "me"]

def _contest(api, units, provs, enemy, on, pacts, in_op):
    # units standing inside an enemy province outside any operation: finish it or get out
    held = set()
    byp = {}
    for u in units:
        if u["id"] in in_op or u["type"] == "rec" or u.get("expand"):
            continue
        pr = provs.get(u["prov"])
        if pr and pr.get("owner") == "enemy" and not _pact(pacts, on.get(u["prov"])):
            byp.setdefault(u["prov"], []).append(u)
    for b, li in byp.items():
        mine = sum(u["str"] for u in li)
        rd = sum(u["rdy"] for u in li) / float(len(li))
        ds = _ds(enemy, provs, b)
        go = [u["id"] for u in li if not u["path"] and u["state"] not in ("routing", "shaken")]
        if len(li) >= 3 and mine >= 1.4 * ds and (rd >= 20 or ds < 0.25 * mine):
            held.update(u["id"] for u in li)
            if go:
                api.cmd("move %s P%d" % (_ids(go), b))
            api.count("contest_push")
        elif len(li) < 3 or mine < 0.9 * ds or rd < 15:
            if go:
                _fcmd(api, go)
            api.count("contest_leave")
        else:
            held.update(u["id"] for u in li)
    return held

def _prepare(api, op, ids):
    by = {}
    for i in ids:
        a = op["asg"].get(str(i))
        if a is not None:
            by.setdefault(a, []).append(i)
    ok = []
    for a, li in by.items():
        if _ok(api.cmd("prepare %s P%d" % (_ids(li), op["b"]))):
            ok += li
    return ok

def _finish(api, mem, ops, key, byid, in_op, why, bl):
    op = ops.pop(key)
    ids = [i for i in op["ids"] + op.get("rec", []) if i in byid]
    _fcmd(api, ids)
    for i in ids:
        in_op.discard(i)
    api.count("op_" + why)
    if bl:
        mem.setdefault("bl", {})[key] = api.t

def _relieve(api, op, byid, provs, ds, in_op, pool):
    # an assault is spent after about a day: the worn go back, rested units take their place
    b = op["b"]
    worn = [i for i in op["ids"] if byid[i]["rdy"] < 18 or byid[i]["str"] < 35]
    ws = set(worn)
    keep = [i for i in op["ids"] if i not in ws]
    if op.get("waves", 0) >= 14:
        return
    pr = provs.get(b, {})
    need = max(1500.0, 3.5 * ds * (1 + 0.1 * (pr.get("fort", 0) or 0)))
    have = sum(byid[i]["str"] * (0.3 + 0.7 * byid[i]["rdy"] / 100.0) for i in keep)
    if have >= need:
        return
    srcs = [a for a in pr.get("nbrs", []) if provs.get(a, {}).get("owner") == "me"
            and (provs[a].get("stock", 0) or 0) >= 120]
    if not srcs:
        return
    limit = int(sum((provs[a].get("stock", 0) or 0) for a in srcs) / 3.0)
    c = []
    memo = {}
    for u in pool:
        if u["id"] in in_op or u["rdy"] < 75:
            continue
        p = u["prov"]
        if p not in memo:
            memo[p] = min((_dist(provs, p, q), q) for q in srcs)
        d, a = memo[p]
        if d <= 16:
            c.append((d, u["id"], a, u))
    c.sort(key=lambda z: (z[0], z[1]))
    fresh = []
    guns = 0
    for d, i, a, u in c:
        if have >= need or len(keep) + len(fresh) >= limit or len(fresh) >= 150:
            break
        if u["type"] in GUNS:
            if guns >= 4 + 0.5 * (len(fresh) - guns):
                continue
            guns += 1
        fresh.append((i, a))
        have += u["str"]
    if len(fresh) < 3:
        return
    if not _ok(api.cmd("move %s P%d" % (_ids([i for i, a in fresh]), b))):
        return
    for i, a in fresh:
        op["asg"][str(i)] = a
        in_op.add(i)
    if worn:
        _fcmd(api, worn)
        for i in worn:
            in_op.discard(i)
    op["ids"] = keep + [i for i, a in fresh]
    op["waves"] = op.get("waves", 0) + 1
    api.count("op_wave")

def _manage_ops(api, mem, ops, byid, provs, enemy, on, pacts, in_op, pool):
    t = api.t
    for key in list(ops.keys()):
        op = ops[key]
        b = op["b"]
        pr = provs.get(b, {})
        op["ids"] = [i for i in op["ids"] if i in byid]
        op["rec"] = [i for i in op.get("rec", []) if i in byid]
        if pr.get("owner") == "me":
            mem["lastwin"] = t
            _finish(api, mem, ops, key, byid, in_op, "won", False)
            continue
        if len(op["ids"]) < 4 or _pact(pacts, on.get(b)) or t - op["t0"] > 800:
            _finish(api, mem, ops, key, byid, in_op, "abort", True)
            continue
        ds = _ds(enemy, provs, b)
        if op["ph"] == "go" and t % 12 == 0:
            _relieve(api, op, byid, provs, ds, in_op, pool)
        ids = op["ids"]
        n = float(len(ids))
        ast = sum(byid[i]["str"] for i in ids)
        rd = sum(byid[i]["rdy"] for i in ids) / n
        srcs = set(op["asg"].get(str(i)) for i in ids)
        srcs.discard(None)
        if op["ph"] != "go" and any(provs.get(a, {}).get("owner") != "me" for a in srcs):
            _finish(api, mem, ops, key, byid, in_op, "lostbase", False)
            continue
        if op["ph"] == "gather":
            at = [i for i in ids if byid[i]["prov"] == op["asg"].get(str(i)) and not byid[i]["path"]]
            if len(at) >= 0.85 * n or t - op["t0"] > 180:
                ok = _prepare(api, op, at) if len(at) >= 4 else []
                if len(ok) < 4:
                    _finish(api, mem, ops, key, byid, in_op, "noprep", True)
                    continue
                late = set(ids) - set(ok)
                if late:
                    _fcmd(api, sorted(late))
                    for i in late:
                        in_op.discard(i)
                op["ids"] = ok
                op["ph"] = "siege"
                op["t1"] = t
        elif op["ph"] == "siege":
            redo = [i for i in ids if not byid[i]["path"] and byid[i]["state"] != "preparing"
                    and _bon(byid[i]) <= 0 and byid[i].get("plan") != b
                    and byid[i]["prov"] == op["asg"].get(str(i))]
            if redo:
                _prepare(api, op, redo)
            bon = sum(_bon(byid[i]) for i in ids) / n
            stock = sum((provs.get(a, {}).get("stock", 0) or 0) for a in srcs)
            age = t - op["t1"]
            fort = pr.get("fort", 0) or 0
            odds = ast / max(1.0, ds)
            fed = stock >= 3.5 * n
            go = False
            if ds <= 60 and rd >= 45:
                go = True
            elif fed and rd >= 60 and odds >= 8:
                go = True
            elif fed and rd >= 75 and bon >= 35 and odds >= 2.2 + 0.2 * max(0, fort - 1):
                go = True
            elif fed and rd >= 65 and age >= 72 and odds >= 2.3:
                go = True
            if go:
                if _ok(api.cmd("move %s P%d" % (_ids(ids), b))):
                    api.count("op_launch")
                    op["ph"] = "go"
                    op["t2"] = t
            elif age >= 168:
                _finish(api, mem, ops, key, byid, in_op, "timeout", True)
        else:
            age = t - op["t2"]
            inside = [i for i in ids if byid[i]["prov"] == b]
            ins = sum(byid[i]["str"] for i in inside)
            winning = ins >= 1.5 * ds and len(inside) >= 3
            if ast / n < 40 or (rd < 12 and not winning) or age > 500 or (age > 220 and not winning):
                _finish(api, mem, ops, key, byid, in_op, "fail", True)
                continue
            idle = [i for i in ids if not byid[i]["path"] and not byid[i].get("fighting")
                    and byid[i]["state"] not in ("routing", "shaken") and byid[i]["rdy"] >= 25]
            if idle:
                api.cmd("move %s P%d" % (_ids(idle), b))

def _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, pool, strong, count):
    t = api.t
    aims = _targets(mem)
    maxops = 4 if len(aims) > 1 else 3
    if api.res > 10000 or len(units) > 2500:
        maxops = 8
    if api.res > 40000 and len(units) > 2500:
        maxops = 12
    if len(ops) >= maxops:
        return
    big = len(units) > 2500
    reach = 55 if big else 40
    wars = set(api.wars or [])
    ov = _overreach(api)
    bl = mem.setdefault("bl", {})
    caps = set((api.enemy_capitals or {}).values())
    edep = set((api.enemy_depots or {}).keys())
    seen = {}
    for a in (api.border or {}):
        pa = provs.get(a)
        if not pa or pa.get("owner") != "me" or not pa.get("supplied", True) or (pa.get("stock", 0) or 0) < 200:
            continue
        for b in pa.get("nbrs", []):
            pb = provs.get(b)
            if pb and pb.get("owner") == "enemy" and str(b) not in ops and t - bl.get(str(b), -9999) >= 72:
                seen.setdefault(b, []).append(a)
    cands = []
    for b, srcs in seen.items():
        f = on.get(b)
        pb = provs[b]
        if not f or _pact(pacts, f) or (f in strong and f not in wars and f not in aims):
            continue
        ds = _ds(enemy, provs, b)
        if f not in aims and not (f in wars and ds < 1500):
            continue
        if ov >= 0.8 and b not in caps and b not in edep:
            continue
        if pb.get("harsh") and str(api.age) in ("ancient", "medieval") and b not in caps and b not in edep:
            continue
        val = (pb.get("y", 0) or 0) + 2 * (pb.get("steel", 0) or 0) + 2 * (pb.get("rare", 0) or 0)
        val += (6 if pb.get("city") else 0) + (60 if b in caps else 0) + (40 if b in edep else 0)
        # land next to an enemy capital opens further directions against it
        if any(x in caps for x in pb.get("nbrs", [])):
            val += 12
        sc = val - ds / 100.0 - 8 * (_td(pb) - 1.0) - 5 * (pb.get("fort", 0) or 0) + 8 * min(3, len(srcs))
        cands.append((-sc, b, srcs, ds))
    if not cands:
        api.count("ops_nocand")
        return
    cands.sort(key=lambda z: (z[0], z[1]))
    for _, b, srcs, ds in cands[:12]:
        if len(ops) >= maxops:
            break
        pb = provs[b]
        srcs = sorted(srcs, key=lambda a: (-(provs[a].get("stock", 0) or 0), a))[:4]
        lim = {}
        room = {}
        got = {}
        for a in srcs:
            # an assault burns half a point per unit and hour: the stock must last a good part of a day
            lim[a] = int(min(160, max(8, (provs[a].get("stock", 0) or 0) / 4.5)))
            room[a] = max(0, int(1.1 * _holds(provs[a])) - count.get(a, 0))
            got[a] = 0
        fort = pb.get("fort", 0) or 0
        need = max(2500.0 if big else 1000.0, (3.8 if big else 3.2) * ds * (1 + 0.1 * fort) * (0.6 + 0.4 * _td(pb)))
        if sum(lim.values()) * 100.0 < 2.3 * ds:
            api.count("op_toostrong")
            continue
        near = []
        memo = {}
        for u in pool:
            if u["id"] in in_op:
                continue
            p = u["prov"]
            d = memo.get(p)
            if d is None:
                d = min(_dist(provs, p, a) for a in srcs)
                memo[p] = d
            if d <= reach:
                near.append((d - (8 if u["type"] in GUNS else 0), u["id"], u))
        near.sort(key=lambda z: (z[0], z[1]))
        pick = []
        taken = set()
        s = 0.0
        guns = 0
        # first an even share from every side, then whatever the stocks still allow
        share = int(need / 90.0 / len(srcs)) + 2
        total = sum(lim.values())
        for rnd in (0, 1):
            for d, i, u in near:
                if s >= need or len(pick) >= total:
                    break
                if i in taken:
                    continue
                gun = u["type"] in GUNS
                if gun and guns >= 6 + 0.4 * len(pick):
                    continue
                a = None
                for q in sorted(srcs, key=lambda q: (0 if q == u["prov"] else 1, got[q])):
                    top = min(lim[q], share) if rnd == 0 else lim[q]
                    if got[q] >= top:
                        continue
                    if q != u["prov"]:
                        if room[q] <= 0:
                            continue
                        room[q] -= 1
                    a = q
                    break
                if a is None:
                    continue
                got[a] += 1
                taken.add(i)
                pick.append((a, u))
                s += u["str"]
                if gun:
                    guns += 1
        if len(pick) < 8 or s < 2.3 * ds:
            api.count("op_short")
            continue
        asg = {}
        by = {}
        for a, u in pick:
            asg[str(u["id"])] = a
            by.setdefault(a, []).append(u)
            in_op.add(u["id"])
        for a, li in by.items():
            here = [u["id"] for u in li if u["prov"] == a and not u["path"]]
            come = [u["id"] for u in li if not (u["prov"] == a and not u["path"])]
            if here:
                api.cmd("hold " + _ids(here))
            if come:
                api.cmd("move %s P%d" % (_ids(come), a))
                count[a] = count.get(a, 0) + len(come)
        recs = []
        for u in units:
            if u["type"] == "rec" and u["id"] not in in_op and not u.get("fighting"):
                api.cmd("move %d P%d" % (u["id"], srcs[0]))
                in_op.add(u["id"])
                recs.append(u["id"])
                break
        ops[str(b)] = {"b": b, "ids": [u["id"] for a, u in pick], "rec": recs, "asg": asg, "t0": t, "ph": "gather"}
        api.count("op_new")


# ---------------------------------------------------------------- the rest

def _start(api, mem, units, provs):
    # once, when this file takes over: running operations go on, the rear is brought up to the front
    if mem.get("ver") == 4:
        return
    mem["ver"] = 4
    mem.setdefault("ops", {})
    mem["bl"] = {}
    mem["target"] = "muscovy"
    mem["tset"] = api.t
    mem["target2"] = "albion"
    mem["tset2"] = api.t
    api.cmd("frontweights 12 0.4")
    skip = set()
    for op in mem["ops"].values():
        skip.update(op.get("ids", []))
        skip.update(op.get("rec", []))
    skip.update(int(k) for k in mem.get("rest", {}))
    ids = [u["id"] for u in units if u["type"] != "rec" and u["id"] not in skip
           and not u.get("garrison") and not u.get("expand") and not u.get("explore")
           and not u.get("fighting") and provs.get(u["prov"], {}).get("owner") == "me"
           and u["state"] not in ("routing", "refitting")]
    _fcmd(api, ids)

def _guard(api, mem, units, byid, provs, enemy, busy):
    cap = api.capital
    gar = set(i for i in mem.get("gar", []) if i in byid)
    near = set([cap])
    for n in provs.get(cap, {}).get("nbrs", []):
        near.add(n)
        near.update(provs.get(n, {}).get("nbrs", []))
    threat = any(p in near for p in enemy)
    if threat and len(gar) < 6:
        c = [u for u in units if u["type"] in ("inf", "grn", "mil", "atg") and u["id"] not in gar
             and u["id"] not in busy and u["str"] > 50 and not u.get("fighting") and not u.get("garrison")]
        c.sort(key=lambda u: _dist(provs, u["prov"], cap))
        for u in c[:6 - len(gar)]:
            if u["prov"] != cap:
                api.cmd("move %d P%d" % (u["id"], cap))
            gar.add(u["id"])
    elif not threat and gar and api.t % 48 == 0:
        _fcmd(api, sorted(gar))
        gar = set()
    dig = [i for i in gar if byid[i]["prov"] == cap and not byid[i]["path"] and byid[i]["state"] == "ready"]
    if dig:
        api.cmd("fortify " + _ids(dig))
    mem["gar"] = sorted(gar)
    return gar

def _colonise(api, mem, units, provs, busy):
    # parties from the idle rear take free land, next door or over the sea
    t = api.t
    if t % 24 != 0 or _overreach(api) >= 0.5:
        return
    over = set((api.overseas or {}).keys()) if (api.transport_speed or 0) > 0 else set()
    nbn = set()
    for a in (api.neutral_border or []):
        nbn.update(provs.get(a, {}).get("nbrs", []))
    tried = mem.setdefault("ctry", {})
    ns = []
    for i, pr in provs.items():
        if pr.get("owner") != "neutral" or pr.get("harsh") or not (i in nbn or i in over):
            continue
        tr = tried.get(str(i))
        if tr and (t - tr[1] < 120 or (tr[0] >= 3 and t - tr[1] < 1000)):
            continue
        val = (pr.get("y", 0) or 0) + 0.5 * (pr.get("mp", 0) or 0) + 2 * ((pr.get("steel", 0) or 0)
              + (pr.get("rare", 0) or 0)) + (4 if pr.get("city") else 0)
        ns.append((0.06 * _dist(provs, i, api.capital) - val, i))
    ns.sort()
    if not ns:
        return
    nexp = sum(1 for u in units if u.get("expand"))
    room = min(400, int(0.08 * len(units))) - nexp
    if room < 8:
        return
    border = set((api.border or {}).keys())
    c = [u for u in units if u["type"] in ("inf", "mot", "mtn") and u["id"] not in busy
         and not u.get("expand") and not u.get("explore") and not u.get("garrison")
         and not u.get("fighting") and not u["path"] and u["str"] >= 80 and u["rdy"] >= 70
         and u["state"] in ("ready", "digging") and u["prov"] not in border
         and provs.get(u["prov"], {}).get("owner") == "me"]
    for _, i in ns[:12]:
        loc = provs[i].get("locals")
        loc = float(loc) if isinstance(loc, (int, float)) else 250.0
        n = int(max(6, min(24, 3.2 * loc / 100.0 + 1)))
        if n > room or n > len(c):
            break
        c.sort(key=lambda u: _dist(provs, u["prov"], i))
        party = c[:n]
        tr = tried.get(str(i)) or [0, t]
        tried[str(i)] = [1 if tr[0] >= 3 else tr[0] + 1, t]
        if _ok(api.cmd("expand %s P%d" % (_ids([u["id"] for u in party]), i))):
            c = c[n:]
            room -= n
            for u in party:
                busy.add(u["id"])
            api.count("colony_party")
        else:
            api.count("colony_refused")

def _idle(api, mem, units, provs, busy):
    front = []
    for u in units:
        i = u["id"]
        if i in busy or u.get("explore") or u.get("front") or u.get("expand") or u.get("garrison"):
            continue
        if u["path"] or u["state"] in ("routing", "shaken", "preparing", "assault", "refitting"):
            continue
        if u["type"] == "rec":
            if api.unexplored:
                api.cmd("explore %d" % i)
            continue
        front.append(i)
    if front:
        _fcmd(api, front)


def tick(api):
    mem = api.mem
    units = [u for u in (api.units or []) if u.get("dom", 0) == 0 and not u.get("at_sea")]
    provs = api.provs or {}
    enemy = api.enemy or {}
    pacts = api.pacts or {}
    on = api.owner_name or {}
    # troops of an operation that are at sea for the moment still belong to it
    byid = dict((u["id"], u) for u in (api.units or []) if u.get("dom", 0) == 0)
    count = {}
    for u in units:
        count[u["prov"]] = count.get(u["prov"], 0) + 1
    armour = False
    for e in enemy.values():
        ty = e.get("types") or {}
        if isinstance(ty, dict) and (ty.get("arm") or ty.get("hvt") or ty.get("mec")):
            armour = True
            break

    try: _start(api, mem, units, provs)
    except Exception: api.count("err_start")
    ops = mem.setdefault("ops", {})
    in_op = set()
    for op in ops.values():
        in_op.update(op["ids"])
        in_op.update(op.get("rec", []))

    try: strong = _strong(api, units)
    except Exception:
        strong = set()
        api.count("err_strong")
    try: _diplomacy(api, mem, units, provs, on, pacts, strong, enemy)
    except Exception: api.count("err_dip")
    try: hot = _hot(api, provs, on, pacts, _targets(mem))
    except Exception: hot = set()

    try: _market(api)
    except Exception: api.count("err_market")
    try: _research(api, mem)
    except Exception: api.count("err_research")
    try: _policies(api)
    except Exception: api.count("err_policy")

    try: held = _contest(api, units, provs, enemy, on, pacts, in_op)
    except Exception:
        held = set()
        api.count("err_contest")
    resting = set(int(k) for k in mem.get("rest", {}))
    gar = set(mem.get("gar", []))
    try:
        pool = _pool(units, provs, held | gar | resting, in_op)
        _manage_ops(api, mem, ops, byid, provs, enemy, on, pacts, in_op, pool)
    except Exception: api.count("err_ops")
    try: gar = _guard(api, mem, units, byid, provs, enemy, in_op | held | resting)
    except Exception: api.count("err_guard")
    try:
        pool = _pool(units, provs, held | gar | resting, in_op)
        _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, pool, strong, count)
    except Exception: api.count("err_newops")
    try: _shed(api, mem, units, in_op | held | gar, provs, count)
    except Exception: api.count("err_shed")
    resting = set(int(k) for k in mem.get("rest", {}))
    busy = in_op | held | gar | resting

    try: _refit(api, mem, units, in_op | held, hot)
    except Exception: api.count("err_refit")
    try: _economy(api, mem, provs, hot)
    except Exception: api.count("err_econ")
    try: _links(api, mem, provs, hot)
    except Exception: api.count("err_links")
    try: _depots(api, mem, provs)
    except Exception: api.count("err_depots")
    try: _recruit(api, mem, units, provs, armour)
    except Exception: api.count("err_recruit")
    try: _trim(api, units, busy)
    except Exception: api.count("err_trim")
    try: _garrison(api, mem, units, busy, provs)
    except Exception: api.count("err_garrison")
    try: _colonise(api, mem, units, provs, busy)
    except Exception: api.count("err_colonise")
    try: _idle(api, mem, units, provs, busy)
    except Exception: api.count("err_idle")
```
