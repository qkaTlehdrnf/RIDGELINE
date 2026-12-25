Reasoning: The war was called home because depots fell one by one, and the treasury went with them. The depot placement code measured distance from enemy land with api.city_dist, which only holds your own cities. So for every non-city province the distance was unknown, the minimum-distance rule never applied, and depots were placed on the enemy border (germania took P1199, P1201, P1356, P1278, P1279 and others). The fix measures distance from enemy-owned provinces by a short breadth-first search over the known map, requires DEPOT_MIN_DIST steps from any enemy, and prefers the province farthest from enemy land. Nothing else changes, so the rest of the file runs as before. The new function is wrapped in the existing try/except, so a failure only loses that call.

```python
RES_RESERVE = 60
DISC_RESERVE = 120
PREP_TICKS = 12
P_MIN = 0.7
MIN_READY = 60
EXPAND_SHARE = 0.5
OVER_MAX = 0.2
REFIT_MIN_READY = 50
REFIT_PER_TICK = 20
MIN_WAVE = 5
MIN_INCOME = 15
UNIT_BASE = 40
UNIT_PER_INCOME = 6
MAX_UPKEEP_SHARE = 0.45
MIN_DAYS_LEFT = 150
DEPOTS_WANTED = 10
DEPOT_MIN_COUNT = 5
DEPOT_COST_HOLD = 200
DEPOT_MIN_DIST = 4
GARRISON_MAX = 4

BASE_MIX = {"inf": 0.16, "mil": 0.02, "mtn": 0.05, "grn": 0.06, "mot": 0.11,
            "arm": 0.15, "mec": 0.08, "atg": 0.06, "art": 0.15, "eng": 0.05,
            "rkt": 0.05, "hvt": 0.05, "cav": 0.04}

LINES = ["farming", "industry", "conscription", "logistics", "art.weapons",
         "mot.mobility", "inf.protection", "arm.weapons", "staffwork", "drill",
         "discipline", "medicine", "fieldworks", "mtn.weapons", "grn.weapons",
         "arm.protection", "mining", "drilling", "refining"]

DISC_PRIO = ["iron_working", "roads", "irrigation", "siege_engines", "masonry",
             "horse_riding", "crop_rotation", "pikes_crossbows", "banking",
             "stirrup", "galleys", "trebuchet", "castles", "sailing",
             "gunpowder", "vaccination", "public_schooling", "steam_power",
             "sanitation", "railways", "matchlock", "rifling", "steel_guns",
             "fertiliser", "combustion", "machine_guns", "tanks",
             "heavy_artillery", "flight", "mechanisation", "heavy_armour",
             "assault_rifles", "rocket_artillery", "jet_engines"]


def _ids(lst):
    return ",".join(str(u["id"]) for u in lst)


def _solvent(api):
    b = api.budget or {}
    share = b.get("upkeep_share", 0) or 0
    days = b.get("days_left")
    if share > MAX_UPKEEP_SHARE:
        return False
    if days is not None and days < MIN_DAYS_LEFT:
        return False
    return True


def _recruit_city(api):
    # Recruit only where we hold a city that is supplied; the capital if it is one.
    good = []
    for c in api.cities or []:
        if (api.provs.get(c) or {}).get("supplied"):
            good.append(c)
    if not good:
        return None
    if api.capital in good:
        return api.capital
    return good[0]


def _diplomacy(api):
    # Accept only dated pacts: open-ended pacts froze the land last war.
    for o in list(api.offers_in or []):
        if o.get("kind") == "pact" and o.get("hours"):
            api.cmd("accept %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])


def _trade(api):
    st = api.stock
    last = api.mem.setdefault("trade_t", {})
    pending = set(o.get("to") for o in (api.offers_out or []))
    if st.get("steel", 0) < 100 and st.get("res", 0) >= 800:
        kind = "res"
    elif st.get("oil", 0) > 400 and st.get("steel", 0) < 150:
        kind = "oil"
    else:
        return
    for f in api.met or []:
        if f in pending or api.t - last.get(f, -999) < 96:
            continue
        if kind == "res":
            api.cmd("offer %s trade 60 res for 20 steel" % f)
        else:
            api.cmd("offer %s trade 60 oil for 25 steel" % f)
        last[f] = api.t
        break


def _discover(api):
    tree = api.tree or {}
    running = [r[0] for r in (api.research or [])]
    if any(d in running for d in DISC_PRIO):
        return False
    if len(running) >= 2:
        return False
    for d in DISC_PRIO:
        info = tree.get(d)
        if not info or info.get("status") != "open":
            continue
        need = info.get("res_now") or (info.get("cost") or {}).get("res", 0) or 0
        if api.stock.get("res", 0) < need + DISC_RESERVE:
            return True
        r = api.cmd("research " + d)
        if r.startswith("ok"):
            api.mem["disc_started_t"] = api.t
        return False
    return False


def _research(api, saving):
    if saving:
        return
    if api.mem.get("disc_started_t") == api.t:
        return
    running = [r[0] for r in (api.research or [])]
    slots = 2 - len(running)
    if slots <= 0:
        return
    for line in LINES:
        if slots <= 0:
            break
        if line in running:
            continue
        info = api.tech.get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost")
        if not cost:
            continue
        ok = True
        for k, v in cost.items():
            need = v + (RES_RESERVE if k == "res" else 0)
            if api.stock.get(k, 0) < need:
                ok = False
                break
        if not ok:
            continue
        r = api.cmd("research " + line)
        if r.startswith("ok"):
            slots -= 1
        elif "slots are busy" in r:
            break


def _can_pay(api, cost):
    # Every price in the list must be in stock, with the res reserve kept back.
    if not cost:
        return False
    for k, v in cost.items():
        need = v + (RES_RESERVE if k == "res" else 0)
        if api.stock.get(k, 0) < need:
            return False
    return True


def _economy(api):
    eco = api.economy or {}
    works = eco.get("works") or []
    if len(works) >= 3 or api.res < 400:
        return
    busy = set()
    for w in works:
        if len(w) >= 2:
            busy.add(w[1])
    # A province whose develop or build was refused waits 96 hours before the next try.
    fail = api.mem.setdefault("econ_fail", {})
    started = 0
    for r in eco.get("provs") or []:
        if started >= 2:
            break
        p = r.get("prov")
        if p in busy or api.t - fail.get(p, -999) < 96:
            continue
        if (r.get("dev", 0) + 1 <= r.get("room", 0)
                and _can_pay(api, r.get("dev_cost"))):
            if api.cmd("develop P%d" % p).startswith("ok"):
                started += 1
                busy.add(p)
            else:
                fail[p] = api.t
        elif (r.get("infra", 0) < 1 and r.get("dev", 0) >= 2
              and _can_pay(api, r.get("infra_cost"))):
            if api.cmd("build P%d" % p).startswith("ok"):
                started += 1
                busy.add(p)
            else:
                fail[p] = api.t


def _policy(api):
    pp = api.people or {}
    pol = pp.get("policies", {}) or {}
    can = pp.get("can_choose", {}) or {}
    if pol.get("health") != "public" and "public" in (can.get("health") or []):
        if api.cmd("policy health public").startswith("ok"):
            api.count("policy_health")


def _enemy_dist(api):
    # Steps from every province to the nearest enemy-owned province we know of
    # (search up to 8 steps; anything further or unknown is absent from the result).
    dist = {}
    frontier = []
    for p, pr in api.provs.items():
        if pr.get("owner") == "enemy":
            dist[p] = 0
            frontier.append(p)
    d = 0
    while frontier and d < 8:
        d += 1
        nxt = []
        for p in frontier:
            for q in (api.provs.get(p) or {}).get("nbrs", []) or []:
                if q not in dist:
                    dist[q] = d
                    nxt.append(q)
        frontier = nxt
    return dist


def _depot(api):
    # Survival first: the war is lost when the last depot falls, so the
    # treasury must sit in several depots well away from enemy land.
    depots = api.depots or {}
    n = len(depots)
    gap = 48 if n < DEPOT_MIN_COUNT else 144
    if api.t - api.mem.get("depot_t", -999) < gap:
        return
    if n >= DEPOTS_WANTED or api.res < DEPOT_COST_HOLD:
        return
    ed = _enemy_dist(api)
    cands = []
    for p, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if p in depots or p == api.capital:
            continue
        d = ed.get(p)  # None = more than 8 steps from enemy land
        if d is not None and d < DEPOT_MIN_DIST:
            continue
        city = 0 if pr.get("city") else 1
        # prefer the province farthest from enemy land, then cities
        cands.append((-(d if d is not None else 99), city, p))
    if not cands:
        return
    api.mem["depot_t"] = api.t
    api.cmd("depot P%d 1" % sorted(cands)[0][2])


def _watch_depots(api):
    # Call home only when a realm that had several depots is down to one.
    n = len(api.depots or {})
    best = api.mem.get("max_depots", 0)
    if n > best:
        api.mem["max_depots"] = n
        best = n
    if n <= 1 and best >= 2 and api.calls_left > 0 and api.t - api.mem.get("call_t", -999) > 240:
        api.mem["call_t"] = api.t
        api.call_home("only %d depot(s) left; treasury at risk" % n)


def _refit(api):
    rc = api.refit_cost
    if not rc:
        return
    mine = set(p for p, pr in api.provs.items() if pr.get("owner") == "me")
    border = api.border or {}
    cands = []
    for u in api.units:
        if not u.get("old"):
            continue
        if u.get("state") != "ready" or u.get("path"):
            continue
        if u.get("rdy", 0) < REFIT_MIN_READY or not u.get("supplied"):
            continue
        if u.get("prov") not in mine or u.get("prov") in border:
            continue
        cands.append(u)
    budget = dict(api.stock)
    chosen = []
    for u in cands:
        if len(chosen) >= REFIT_PER_TICK:
            break
        c = rc.get(u["type"])
        if not c:
            continue
        ok = True
        for k, v in c.items():
            need = v + (RES_RESERVE if k == "res" else 0)
            if budget.get(k, 0) < need:
                ok = False
                break
        if not ok:
            continue
        for k, v in c.items():
            budget[k] = budget.get(k, 0) - v
        chosen.append(u)
    if chosen:
        api.cmd("refit " + _ids(chosen))


def _mix(api):
    w = dict(BASE_MIX)
    st = api.stock
    oil = st.get("oil", 0)
    steel = st.get("steel", 0)
    if oil > 300 and steel > 200:
        for k in ("mot", "arm", "hvt", "mec"):
            w[k] = w.get(k, 0) * 1.7
    if oil > 900 and steel > 700:
        for k in ("arm", "hvt", "mec"):
            w[k] = w.get(k, 0) * 1.5
    if steel < 30:
        w["cav"] = w.get("cav", 0) * 2.0
        w["inf"] = w.get("inf", 0) * 1.3
    if st.get("rare", 0) > 80:
        w["rkt"] = w.get("rkt", 0) + 0.04
    return w


def _affordable(api, typ, hold=0):
    uc = api.unit_costs.get(typ)
    if not uc:
        return False
    st = api.stock
    if st.get("res", 0) < uc.get("res", 0) + RES_RESERVE + hold:
        return False
    if api.mp < uc.get("mp", 0):
        return False
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < uc.get(k, 0):
            return False
    return True


def _recruit(api, cnt, total):
    if api.no_fuel:
        # With no oil, engine units fire at 60% and regain nothing: wait.
        api.count("recruit_held_fuel")
        return
    if api.res < RES_RESERVE:
        return
    if api.income < MIN_INCOME:
        return
    if not _solvent(api):
        api.count("recruit_held_upkeep")
        return
    if total >= UNIT_BASE + UNIT_PER_INCOME * api.income:
        return
    city = _recruit_city(api)
    if city is None:
        api.count("recruit_no_city")
        return
    # Hold back the cost of a depot while we have too few of them.
    hold = DEPOT_COST_HOLD if len(api.depots or {}) < DEPOT_MIN_COUNT else 0
    if hold and api.t - api.mem.get("depot_t", -999) >= 48:
        api.count("recruit_held_depot")
    if cnt.get("rec", 0) < 2 and _affordable(api, "rec", hold):
        r = api.cmd("recruit rec P%d" % city)
        if r.startswith("ok"):
            cnt["rec"] = cnt.get("rec", 0) + 1
            total += 1
    w = _mix(api)
    sum_w = sum(w.values())
    for _ in range(2):
        best, bd = None, -1e9
        size = total + 1
        for typ, wt in w.items():
            if wt <= 0 or not _affordable(api, typ, hold):
                continue
            d = wt / sum_w * size - cnt.get(typ, 0)
            if d > bd:
                best, bd = typ, d
        if best is None:
            break
        r = api.cmd("recruit %s P%d" % (best, city))
        if not r.startswith("ok"):
            break
        cnt[best] = cnt.get(best, 0) + 1
        total += 1


def _assign(api):
    units = api.units
    total = len(units)
    n_exp = sum(1 for u in units if u.get("expand"))
    n_gar = sum(1 for u in units if u.get("garrison"))
    over = (api.people or {}).get("over", 0) or 0
    idle = []
    for u in units:
        if u.get("path"):
            continue
        if u.get("state") not in ("ready", "refitting"):
            continue
        if (u.get("front") or u.get("expand") or u.get("explore")
                or u.get("group") or u.get("garrison")):
            continue
        idle.append(u)
    restless = (api.people or {}).get("restless") or []
    want = min(GARRISON_MAX, len(restless)) - n_gar
    gar = []
    if want > 0:
        for u in idle:
            if len(gar) >= want:
                break
            if u["type"] in ("inf", "mil", "mtn", "grn", "mot", "mec", "cav"):
                gar.append(u)
        if gar:
            gids = set(u["id"] for u in gar)
            idle = [u for u in idle if u["id"] not in gids]
            api.cmd("garrison " + _ids(gar))
    scouts, exp, fr = [], [], []
    for u in idle:
        if u["type"] == "rec":
            if api.unexplored:
                scouts.append(u)
        elif (u["type"] in ("art", "atg", "eng") or not api.neutral_border
              or n_exp >= EXPAND_SHARE * total or over > OVER_MAX):
            fr.append(u)
        else:
            exp.append(u)
            n_exp += 1
    if scouts:
        api.cmd("explore " + _ids(scouts))
    if exp:
        api.cmd("expand " + _ids(exp))
    if fr:
        api.cmd("front " + _ids(fr))


def _tdfn(pr):
    t = str(pr.get("terrain", ""))
    if "mtn" in t or "mountain" in t:
        return 2.0
    if "hill" in t:
        return 1.5
    if "forest" in t:
        return 1.25
    return 1.0


def _pwin(api, att, srcs, q, sa, sd):
    m = api.model
    if not m or "w" not in m or "features" not in m:
        return None
    pr = api.provs.get(q, {})
    n = float(len(att)) or 1.0
    avg_rdy = sum(u.get("rdy", 50) for u in att) / n / 100.0
    heavy = sum(1 for u in att if u["type"] in ("art", "eng", "arm")) / n
    vals = {
        "log_ratio": math.log((sa + 1.0) / (sd + 1.0)),
        "terrain_dfn": _tdfn(pr),
        "fort": float(pr.get("fort", 0) or 0),
        "city": 1.0 if pr.get("city") else 0.0,
        "bonus": 0.0,
        "att_rdy": avg_rdy,
        "heavy_share": heavy,
        "dirs": float(len(srcs)),
    }
    z = m["b"]
    for i, name in enumerate(m["features"]):
        if name not in vals:
            continue
        z += m["w"][i] * (vals[name] - m["mean"][i]) / m["std"][i]
    return 1.0 / (1.0 + math.exp(-z))


def _thresholds(fort):
    # strength ratio needed, and artillery needed, by the fort level of the target
    if fort == 0:
        return 4.0, 0
    if fort == 1:
        return 5.0, 0
    if fort == 2:
        return 6.0, 1
    return 8.0, 2


def _attack(api):
    if api.no_fuel:
        # Engines at 60% with no oil: do not launch new assaults.
        api.count("attack_held_fuel")
        return
    mem = api.mem
    prep = mem.setdefault("prep", {})
    t = api.t
    for q in list(prep.keys()):
        if t - prep[q] > 60:
            del prep[q]
    pact_with = set((api.pacts or {}).keys())
    mine = set(p for p, pr in api.provs.items() if pr.get("owner") == "me")
    by_prov = {}
    for u in api.units:
        if u.get("path") or u.get("garrison"):
            continue
        if u.get("prov") in mine:
            by_prov.setdefault(u["prov"], []).append(u)
    cands = {}
    for p in by_prov:
        for q in api.provs[p].get("nbrs", []):
            if q not in api.enemy or api.provs.get(q, {}).get("owner") == "me":
                continue
            if (api.owner_name or {}).get(q) in pact_with:
                api.count("gate_pact")
                continue
            cands.setdefault(q, []).append(p)
    order = sorted(cands.keys(), key=lambda q: (
        api.provs.get(q, {}).get("fort", 0) or 0,
        api.enemy[q].get("str", 0)))
    used = set()
    for q in order:
        srcs = cands[q]
        if q in used:
            continue
        pr = api.provs.get(q, {})
        fort = pr.get("fort", 0) or 0
        ratio, arty_need = _thresholds(fort)
        en = api.enemy[q]
        sd = en.get("str", 0) * 1.3
        att = []
        for p in srcs:
            for u in by_prov.get(p, []):
                if u["id"] in used or u["type"] == "rec":
                    continue
                if u.get("rdy", 0) >= MIN_READY and u.get("str", 0) >= 50 and \
                   u.get("state") in ("ready", "preparing"):
                    att.append(u)
        if len(att) < MIN_WAVE:
            api.count("gate_wave_small")
            continue
        sa = sum(u["str"] * u.get("rdy", 50) / 100.0 for u in att)
        if sa < ratio * sd:
            api.count("gate_ratio")
            continue
        arty = sum(1 for u in att if u["type"] in ("art", "rkt"))
        if arty < arty_need:
            api.count("gate_arty")
            continue
        p_win = _pwin(api, att, srcs, q, sa, sd)
        if p_win is not None and p_win < P_MIN:
            api.count("gate_model")
            continue
        if q not in prep:
            r = api.cmd("prepare %s P%d" % (_ids(att), q))
            if r.startswith("ok"):
                prep[q] = t
                api.count("prep_started")
                used.update(u["id"] for u in att)
        elif t - prep[q] >= PREP_TICKS:
            api.cmd("move %s P%d" % (_ids(att), q))
            del prep[q]
            api.count("launched")
            used.update(u["id"] for u in att)
            break


def tick(api):
    api.mem["n"] = api.mem.get("n", 0) + 1
    cnt = {}
    for u in api.units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    total = len(api.units)
    saving = False
    try:
        _diplomacy(api)
    except Exception:
        pass
    try:
        _trade(api)
    except Exception:
        pass
    try:
        saving = _discover(api)
    except Exception:
        pass
    try:
        _research(api, saving)
    except Exception:
        pass
    try:
        _economy(api)
    except Exception:
        pass
    try:
        _policy(api)
    except Exception:
        pass
    try:
        _depot(api)
    except Exception:
        pass
    try:
        _watch_depots(api)
    except Exception:
        pass
    try:
        _refit(api)
    except Exception:
        pass
    try:
        _recruit(api, cnt, total)
    except Exception:
        pass
    try:
        _assign(api)
    except Exception:
        pass
    try:
        _attack(api)
    except Exception:
        pass
```
