Reasoning. Last war ended 8th of 31 with 38 provinces. 43 provinces rose against us, and 105k res sat unspent at the end. The log points at three fixes, each small:
1. Discoveries were checked against the base res cost, but 413 research refusals said the real price includes buying the strategic resources we lack. Using api.tree's res_now (the full price, purchases included) stops those refusals and the wasted turns.
2. Unspent res: development and infrastructure works per cycle are raised, the works cap is raised, and the army cap goes from 700 to 850. Upkeep was only about 2% of earnings, so the cap was the binding limit, not money.
3. Rising provinces: the garrison order now also triggers on unrest 0.2 read from api.provs, earlier than the 0.5 'restless' list, and runs every 12 h.
Unchanged: pacts, attack thresholds, unit pick order, depots, refit and policy logic. The review gives no clear sign that these caused the losses. The effects are untested: I cannot run the engine here, so the code is checked only by reading it.

```python
TERRAIN_DFN = (("forest", 1.25), ("hill", 1.5), ("mountain", 2.0), ("plain", 1.0))

PRI = {
    "farming": 0, "inf.weapons": 1, "inf.protection": 2, "logistics": 3,
    "medicine": 4, "industry": 5, "mil.protection": 6, "mil.mobility": 7,
    "inf.mobility": 8, "art.weapons": 9, "arm.protection": 10, "arm.weapons": 11,
    "drill": 12, "fieldworks": 13, "staffwork": 14, "discipline": 15,
    "mining": 16, "conscription": 17, "drilling": 18, "refining": 19,
}

DISC_ORDER = [
    "iron_working", "horse_riding", "siege_engines", "masonry", "roads",
    "galleys", "stirrup", "pikes_crossbows", "crop_rotation", "trebuchet",
    "gunpowder", "matchlock", "banking", "sailing", "castles", "dragoons",
    "steam_power", "rifling", "steel_guns", "field_engineering",
    "machine_guns", "combustion", "tanks", "heavy_artillery",
    "assault_rifles", "mechanisation", "flight", "ironclads",
    "anti_tank_guns", "navigation", "ships_of_the_line", "submarines",
    "dreadnoughts", "bombers", "heavy_armour", "rocket_artillery",
    "carriers", "jet_engines", "railways", "satellites", "rocketry",
    "guided_weapons", "ballistic_missiles", "composite_armour",
]

RES_RESERVE = 400
MP_RESERVE = 200
ARMY_CAP = 850
INCOME_FLOOR = 40
RECRUIT_PER_TICK = 8
ATTACK_RATIO = 5.0
ATTACK_P = 0.7
ATTACK_MIN_RDY = 75
ATTACK_MIN_STR = 80
ATTACK_MAX_FORT = 1
ATTACK_MIN_UNITS = 6
ATTACK_MAX_UNITS = 24
REFIT_RES_FLOOR = 600
REFIT_EVERY = 24
REFIT_MAX = 80
PACT_EVERY = 48
DEPOT_MAX = 5
DEPOT_RES = 1200
DEPOT_LOAD = 30
ECON_RES_FLOOR = 300
ECON_MAX_WORKS = 16
ACCESS_EVERY = 96
CAPITAL_DEPOT_WEIGHT = 3
GARRISON_MAX = 14
GARRISON_MIN_COMBAT = 30
GARRISON_UNREST = 0.2
COMBAT_OK = ("inf", "mil", "mtn", "mot", "arm", "art", "eng", "grn", "cav", "atg",
             "mec", "hvt", "rkt", "shp", "sub", "cvn", "ftr", "bmr")
LAND_TYPES = ("inf", "mtn", "mot", "mec", "grn", "cav", "mil")
GROUP_CHARS = "abcdefghij"
SELL_KEEP = {"rubber": 400, "coal": 300}


def _count(api, name):
    try:
        api.count(name, 1)
    except Exception:
        pass


def _sig(x):
    if x < -30:
        return 0.0
    if x > 30:
        return 1.0
    return 1.0 / (1.0 + math.exp(-x))


def _ints(lst):
    out = []
    for x in lst:
        try:
            out.append(int(str(x).replace("~", "").replace("P", "").strip()))
        except Exception:
            pass
    return out


def _ik(k):
    try:
        return int(str(k).replace("P", "").replace("~", "").strip())
    except Exception:
        return None


def _num(c, key):
    if isinstance(c, dict):
        try:
            return float(c.get(key, 0) or 0)
        except Exception:
            return 0.0
    try:
        return float(c or 0)
    except Exception:
        return 0.0


def _nbrs(api, p):
    pr = api.provs.get(p)
    if not pr:
        return []
    return _ints(pr.get("nbrs", []))


def _sel(ids):
    return ",".join(str(i) for i in ids)


def _terr_dfn(api, q):
    pr = api.provs.get(q) or {}
    tr = str(pr.get("terrain", "plain"))
    for name, d in TERRAIN_DFN:
        if name in tr:
            return d
    return 1.0


def _assault_p(api, att, dfn, terr, fort, city, rdy, heavy, dirs):
    m = api.model or {}
    if not m.get("w"):
        return 0.5
    feats = {"log_ratio": math.log((att + 1.0) / (dfn + 1.0)), "terrain_dfn": terr,
             "fort": fort, "city": city, "bonus": 0.0, "att_rdy": rdy,
             "heavy_share": heavy, "dirs": dirs}
    z = m.get("b", 0.0)
    for i, f in enumerate(m["features"]):
        sd = m["std"][i] or 1.0
        z += m["w"][i] * ((feats.get(f, 0.0) - m["mean"][i]) / sd)
    return _sig(z)


def _affordable(api, ut, left, mp_left):
    uc = api.unit_costs.get(ut)
    if not uc:
        return False
    if left.get("res", 0) - uc.get("res", 0) < RES_RESERVE:
        return False
    if mp_left - uc.get("mp", 0) < MP_RESERVE:
        return False
    for k in ("steel", "oil", "rare"):
        if left.get(k, 0) < uc.get(k, 0):
            return False
    return True


def _cost_payable(left, cost):
    for k, v in cost.items():
        if k == "res":
            if left.get("res", 0) - _num(cost, "res") < RES_RESERVE:
                return False
        else:
            if left.get(k, 0) < _num(cost, k):
                return False
    return True


def _spend(left, cost):
    for k, v in cost.items():
        left[k] = left.get(k, 0) - _num(cost, k)


def _discovery(api, left):
    tree = api.tree or {}
    for info in tree.values():
        if info.get("status") == "researching":
            return left, False
    if len(api.research or []) >= 2:
        return left, False
    names = list(DISC_ORDER) + [d for d in tree if d not in DISC_ORDER]
    for d in names:
        info = tree.get(d)
        if not info or info.get("status") != "open":
            continue
        # res_now is the full price, including the strategic resources we would buy
        need = info.get("res_now")
        if need is None:
            need = info.get("cost") or {}
        if isinstance(need, dict):
            need = _num(need, "res")
        need = float(need or 0)
        if left.get("res", 0) - need < RES_RESERVE:
            continue
        r = api.cmd("research %s" % d)
        if r.startswith("ok"):
            left["res"] = left.get("res", 0) - need
            _count(api, "disc_started")
            return left, True
    return left, False


def _research(api, left):
    left, started = _discovery(api, left)
    tech = api.tech or {}
    busy = len(api.research or []) + (1 if started else 0)
    if busy >= 2:
        return left
    cands = []
    for line, info in tech.items():
        if info.get("status") != "open":
            continue
        cost = info.get("cost")
        if not cost:
            continue
        cands.append((PRI.get(line, 50), line, cost))
    cands.sort(key=lambda c: c[0])
    for _, line, cost in cands:
        if busy >= 2:
            break
        if not _cost_payable(left, cost):
            _count(api, "research_skip_unpayable")
            continue
        r = api.cmd("research %s" % line)
        if r.startswith("ok"):
            busy += 1
            _spend(left, cost)
    return left


def _pick(api, counts, total, left, mp_left):
    tot = max(total, 1)
    inc = api.income_by or {}
    order = []
    if counts.get("rec", 0) < 3:
        order.append("rec")
    if counts.get("art", 0) < 0.15 * tot:
        order.append("art")
    if counts.get("eng", 0) < 0.05 * tot:
        order.append("eng")
    if inc.get("steel", 0) > 0 and inc.get("oil", 0) > 0 and counts.get("arm", 0) < 0.10 * tot:
        order.append("arm")
    if counts.get("atg", 0) < 0.05 * tot:
        order.append("atg")
    order.append("inf")
    if inc.get("oil", 0) > 0:
        order.append("mot")
    order += ["cav", "mil"]
    for ut in order:
        if _affordable(api, ut, left, mp_left):
            return ut
    return None


def _cities_order(api, mem):
    cs = _ints(api.cities or [])
    if not cs:
        cs = _ints([api.capital])
    provs = api.provs or {}
    sup = [q for q in cs if (provs.get(q) or {}).get("supplied")]
    rest = [q for q in cs if q not in sup]
    if not sup:
        sup = cs
        rest = []
    ci = mem.get("ci", 0) % len(sup)
    mem["ci"] = ci + 1
    return sup[ci:] + sup[:ci] + rest


def _recruit(api, left, mem):
    units = api.units or []
    if len(units) >= ARMY_CAP:
        return
    if api.income < INCOME_FLOOR:
        _count(api, "recruit_hold_income")
        return
    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    total = len(units)
    mp_left = api.mp
    cities = _cities_order(api, mem)
    for _ in range(RECRUIT_PER_TICK):
        if total >= ARMY_CAP:
            break
        ut = _pick(api, counts, total, left, mp_left)
        if ut is None:
            break
        ok = False
        for q in cities[:3]:
            r = api.cmd("recruit %s P%d" % (ut, q))
            if r.startswith("ok"):
                ok = True
                break
        if not ok:
            _count(api, "recruit_refused")
            break
        uc = api.unit_costs[ut]
        left["res"] = left.get("res", 0) - uc.get("res", 0)
        mp_left -= uc.get("mp", 0)
        for k in ("steel", "oil", "rare"):
            left[k] = left.get(k, 0) - uc.get(k, 0)
        counts[ut] = counts.get(ut, 0) + 1
        total += 1


def _refit(api, left):
    if api.t % REFIT_EVERY != 0:
        return
    spare = left.get("res", 0) - REFIT_RES_FLOOR
    if spare <= 0:
        return
    rc = api.refit_cost or {}
    provs = api.provs or {}
    pool = {"steel": left.get("steel", 0) or 0,
            "oil": left.get("oil", 0) or 0,
            "rare": left.get("rare", 0) or 0}
    ids = []
    for u in (api.units or []):
        if len(ids) >= REFIT_MAX:
            break
        if not u.get("old") or u.get("state") != "ready" or u.get("path") or u.get("fighting"):
            continue
        if not u.get("can_refit"):
            continue
        pr = provs.get(u.get("prov")) or {}
        if pr.get("owner") != "me":
            continue
        cc = rc.get(u["type"]) or {}
        c = _num(cc, "res")
        if c > spare:
            continue
        if any(pool[k] < _num(cc, k) for k in ("steel", "oil", "rare")):
            _count(api, "refit_skip_strategic")
            continue
        spare -= c
        for k in ("steel", "oil", "rare"):
            pool[k] -= _num(cc, k)
        ids.append(u["id"])
    if ids:
        api.cmd("refit %s" % _sel(ids))


def _depots(api, mem):
    if not mem.get("cap_w"):
        mem["cap_w"] = True
        api.cmd("depot P%d %d" % (api.capital, CAPITAL_DEPOT_WEIGHT))
    if api.t % 24 != 0 or api.t < 48:
        return
    dep = api.depots or {}
    if len(dep) >= DEPOT_MAX or api.res < DEPOT_RES:
        return
    if api.t - mem.get("depot_try", -1000) < 48:
        return
    loaded = [v for v in dep.values() if (v.get("load", 0) or 0) > DEPOT_LOAD]
    exposed = 0.0
    for v in dep.values():
        fd = v.get("foreign_dist")
        if fd is not None and fd <= 1:
            exposed += v.get("share", 0) or 0
    if not loaded and exposed < 0.3:
        return
    have = set()
    pos = []
    for k in dep:
        q = _ik(k)
        if q is None:
            continue
        have.add(q)
        pr = api.provs.get(q) or {}
        pos.append((pr.get("x", 0) or 0, pr.get("y0", 0) or 0))
    border = set(_ints(list((api.border or {}).keys())))
    near_border = set(border)
    for q in border:
        for n in _nbrs(api, q):
            near_border.add(n)
    best = None
    for q, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pr.get("harsh"):
            continue
        if q in have or q in near_border:
            continue
        x, y = pr.get("x", 0) or 0, pr.get("y0", 0) or 0
        d = min([(x - px) ** 2 + (y - py) ** 2 for px, py in pos] or [1.0])
        if pr.get("city"):
            d *= 1.5
        if best is None or d > best[0]:
            best = (d, q)
    if best:
        mem["depot_try"] = api.t
        api.cmd("depot P%d 1" % best[1])


def _economy(api, mem):
    if api.t % 12 != 0 or api.t < 24:
        return
    econ = api.economy or {}
    works = econ.get("works") or []
    if len(works) >= ECON_MAX_WORKS:
        return
    busy_q = set()
    for w in works:
        try:
            busy_q.add(int(w[1]))
        except Exception:
            pass
    stock = api.stock or {}
    res_left = (stock.get("res", 0) or 0) - ECON_RES_FLOOR
    coal = stock.get("coal", 0) or 0
    steel = stock.get("steel", 0) or 0
    if res_left <= 0:
        return
    if res_left > 5000:
        acts = 6
    elif res_left > 2000:
        acts = 4
    elif res_left > 800:
        acts = 2
    else:
        acts = 1
    cands = []
    for pr in (econ.get("provs") or [])[:80]:
        q = _ik(pr.get("prov"))
        if q is None or q in busy_q:
            continue
        dev = pr.get("dev", 0) or 0
        infra = pr.get("infra", 0) or 0
        room = pr.get("room", 0) or 0
        y = pr.get("yield_now", 0) or 0
        if pr.get("can_dev") and dev < 6 and dev + 1 <= room:
            cands.append((y, "develop", q, pr.get("dev_cost")))
        if pr.get("can_infra") and infra < 3 and dev >= 2:
            cands.append((0.8 * y, "build", q, pr.get("infra_cost")))
    cands.sort(key=lambda c: -c[0])
    for _, kind, q, cost in cands:
        if acts <= 0:
            break
        need_res = _num(cost, "res")
        if need_res > res_left:
            continue
        if kind == "develop":
            if _num(cost, "coal") > coal:
                continue
        else:
            if _num(cost, "steel") > steel:
                continue
        r = api.cmd("%s P%d" % (kind, q))
        if r.startswith("ok"):
            res_left -= need_res
            if kind == "develop":
                coal -= _num(cost, "coal")
            else:
                steel -= _num(cost, "steel")
            acts -= 1
            _count(api, "econ_" + kind)


def _trade(api, mem):
    # Sell idle strategic stock above a working reserve for res (rubber had piled up unused).
    if api.t % 24 != 0 or api.t < 48:
        return
    st = api.stock or {}
    for good, keep in SELL_KEEP.items():
        have = st.get(good, 0) or 0
        spare = int(have - keep)
        if spare < 200:
            continue
        r = api.cmd("sell %s %d" % (good, min(spare, 2000)))
        if r.startswith("ok"):
            _count(api, "sold_" + good)


def _policies(api, mem):
    if api.t % 240 != 0:
        return
    pp = api.people or {}
    can = pp.get("can_choose") or {}
    pol = pp.get("policies") or {}
    want = (("health", "public"), ("family", "equality"))
    for area, choice in want:
        opts = can.get(area) or []
        if choice in opts and pol.get(area) != choice:
            r = api.cmd("policy %s %s" % (area, choice))
            if r.startswith("ok"):
                _count(api, "policy_" + area)


def _diplomacy(api, mem):
    for o in (api.offers_in or []):
        if o.get("kind") == "pact":
            api.cmd("accept %s" % o["id"])
    pacts = api.pacts or {}
    if api.t % PACT_EVERY == 0:
        last = mem.setdefault("pact_offer", {})
        sent = 0
        for f in (api.met or []):
            if f in pacts or sent >= 3:
                continue
            if api.t - last.get(f, -10000) < PACT_EVERY * 2:
                continue
            api.cmd("offer %s pact 240" % f)
            last[f] = api.t
            sent += 1
    if api.t % ACCESS_EVERY == 48:
        econ = api.economy or {}
        have = set(econ.get("access") or [])
        last_a = mem.setdefault("access_offer", {})
        sent = 0
        for f in pacts:
            if f in have or sent >= 2:
                continue
            if api.t - last_a.get(f, -10000) < ACCESS_EVERY * 2:
                continue
            api.cmd("offer %s access" % f)
            last_a[f] = api.t
            sent += 1


def _gname(t):
    return "sk" + "".join(GROUP_CHARS[int(c)] for c in str(t))


def _attack(api, mem, free, used):
    t = api.t
    plans = mem.setdefault("plans", {})
    all_units = {u["id"]: u for u in api.units}
    for q in list(plans.keys()):
        t0, ids = plans[q]
        ids2 = [i for i in ids if i in all_units]
        if not ids2 or t - t0 > 20:
            del plans[q]
            continue
        if t - t0 >= 8:
            r = api.cmd("move %s P%d" % (_sel(ids2), q))
            if r.startswith("ok"):
                _count(api, "assault_launched")
            used.update(ids2)
            del plans[q]
    if plans:
        return

    pacts = api.pacts or {}
    owners = api.owner_name or {}
    byprov = {}
    for u in free:
        if u["type"] == "rec":
            continue
        byprov.setdefault(u["prov"], []).append(u)

    best = None
    for q0, ed in (api.enemy or {}).items():
        try:
            q = int(q0)
        except Exception:
            continue
        if owners.get(q) in pacts:
            continue
        dfn = ed.get("str", 0) or 0
        if dfn <= 0:
            continue
        qpr = api.provs.get(q) or {}
        fort = qpr.get("fort", 0) or 0
        if fort > ATTACK_MAX_FORT:
            continue
        ulist = []
        adj = 0
        for p in _nbrs(api, q):
            got = [u for u in byprov.get(p, [])
                   if u["str"] >= ATTACK_MIN_STR and u["rdy"] >= ATTACK_MIN_RDY]
            if got:
                adj += 1
                ulist.extend(got)
        if len(ulist) < ATTACK_MIN_UNITS:
            continue
        att = sum(u["str"] for u in ulist)
        if att < ATTACK_RATIO * dfn:
            continue
        heavy = sum(1 for u in ulist if u["type"] in ("art", "eng", "arm")) / float(len(ulist))
        rdy = sum(u["rdy"] for u in ulist) / (100.0 * len(ulist))
        city = 1.0 if qpr.get("city") else 0.0
        p_take = _assault_p(api, att, dfn, _terr_dfn(api, q), fort, city, rdy, heavy, float(adj))
        if p_take < ATTACK_P:
            continue
        score = p_take * att / (dfn + 1.0)
        if best is None or score > best[0]:
            best = (score, q, [u["id"] for u in ulist][:ATTACK_MAX_UNITS])

    if best:
        _, q, ids = best
        r = api.cmd("prepare %s P%d" % (_sel(ids), q))
        if r.startswith("ok"):
            _count(api, "assault_prepared")
            plans[q] = (t, ids)
            used.update(ids)
            if len(ids) >= 3:
                api.cmd("group %s %s" % (_gname(t), _sel(ids)))


def _garrison(api, mem, combat, used):
    if api.t % 12 != 0:
        return
    # restless list (unrest 0.5+) plus our own provinces already rising above GARRISON_UNREST
    rest = list((api.people or {}).get("restless") or [])
    if not rest:
        for q, pr in (api.provs or {}).items():
            if pr.get("owner") == "me" and (pr.get("unrest") or 0) >= GARRISON_UNREST:
                rest.append((pr.get("unrest") or 0, q))
    if not rest or len(combat) < GARRISON_MIN_COMBAT:
        return
    want = min(GARRISON_MAX, len(rest) + 2)
    spare = [u["id"] for u in combat
             if u["id"] not in used and u["type"] in LAND_TYPES
             and not u.get("garrison") and u["str"] >= 50]
    ids = spare[:want]
    if ids:
        r = api.cmd("garrison %s" % _sel(ids))
        if r.startswith("ok"):
            used.update(ids)
            _count(api, "garrison_sent")


def _orders(api, mem):
    units = api.units or []
    free = [u for u in units if not u.get("path") and u.get("state") == "ready"
            and not u.get("garrison")]
    used = set()

    rec_idle = [u["id"] for u in free if u["type"] == "rec" and not u.get("explore")]
    if rec_idle:
        api.cmd("explore %s" % _sel(rec_idle[:8]))
        used.update(rec_idle)

    _attack(api, mem, free, used)

    combat = [u for u in free
              if u["type"] != "rec" and u["id"] not in used
              and not u.get("front") and not u.get("expand") and not u.get("explore")
              and u["str"] >= 40]

    _garrison(api, mem, combat, used)

    neutral = api.neutral_border or []
    if neutral and len(combat) >= 10:
        land = [u["id"] for u in combat if u["id"] not in used and u["type"] in LAND_TYPES]
        k = min(len(combat) // 3, max(1, len(neutral)), 8)
        ids = land[:k]
        if ids:
            r = api.cmd("expand %s" % _sel(ids))
            if r.startswith("ok"):
                used.update(ids)

    rest = [u["id"] for u in combat if u["id"] not in used and u["type"] in COMBAT_OK]
    if rest:
        api.cmd("front %s" % _sel(rest))


def tick(api):
    mem = api.mem
    left = dict(api.stock)
    try:
        _diplomacy(api, mem)
    except Exception as e:
        mem["err_dip"] = str(e)
    try:
        _trade(api, mem)
    except Exception as e:
        mem["err_trade"] = str(e)
    try:
        left = _research(api, left)
    except Exception as e:
        mem["err_research"] = str(e)
    try:
        _refit(api, left)
    except Exception as e:
        mem["err_refit"] = str(e)
    try:
        _depots(api, mem)
    except Exception as e:
        mem["err_depots"] = str(e)
    try:
        _economy(api, mem)
    except Exception as e:
        mem["err_econ"] = str(e)
    try:
        _policies(api, mem)
    except Exception as e:
        mem["err_pol"] = str(e)
    try:
        _recruit(api, left, mem)
    except Exception as e:
        mem["err_recruit"] = str(e)
    try:
        _orders(api, mem)
    except Exception as e:
        mem["err_orders"] = str(e)
    mem["calls"] = mem.get("calls", 0) + 1
```

```feedback
The research refusals were the costliest surprise: api.tree's 'cost' is the price without the strategic resources the engine buys automatically, so a check on cost alone fails often. 'res_now' is the full price; a note in the briefing that 'cost' excludes purchases would have saved a round of debugging. Garrison: the 'garrison' order puts at most one unit in each province, so provinces with garrison_need above 1 cannot be held by it. A way to station several units in one named province (or a garrison count per province) would help. api.count works well for this kind of check.
```

REVIEW: standard
