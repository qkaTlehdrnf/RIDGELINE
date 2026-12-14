The treasury is the binding constraint. At year 300 the purse held 55 res at -53 a day, with 948 units whose upkeep (about 5178 res over the war) was roughly three times the 1874 res earned. Research, works and refits were never affordable, so the economy never grew. The new file raises units only while net income is positive and the treasury covers them, and while net is negative it disbands rear units first (old models first), then surplus front units, down to a floor of 150 units. Offensives are held while net is negative. Strategic stocks above a reserve are sold for res. Research, development, refits and depots wait for a positive net. Pacts are accepted, so no new war starts from our side. Expansion into neutral land runs only when the purse is positive.

```python
# Nusantara standing orders, v18: the purse first.
# v17 kept recruiting and upkeep ran net to -53 a day with the treasury
# near zero. Units are raised only while net income is positive and the
# treasury covers them; while net is negative, rear units and then surplus
# front units are disbanded; no new offensive while net is negative;
# surplus strategic stock is sold for res; research, works and refits wait
# for a positive net.

BASE_MIX = [("inf", 0.50), ("mil", 0.30), ("eng", 0.08), ("art", 0.12)]
EXPAND_MIX = [("inf", 0.55), ("mil", 0.35), ("eng", 0.10)]

DISC_ORDER = [
    "iron_working", "horse_riding", "roads", "irrigation", "siege_engines",
    "masonry", "pikes_crossbows", "stirrup", "crop_rotation", "galleys",
    "hillmen", "trebuchet", "castles", "sailing", "gunpowder", "matchlock",
    "banking", "dragoons", "grenadiers", "steam_power", "railways",
    "vaccination", "sanitation", "public_schooling", "rifling", "steel_guns",
    "field_engineering", "fertiliser", "combustion", "machine_guns", "tanks",
    "anti_tank_guns", "heavy_artillery", "flight", "submarines", "ironclads",
    "navigation", "ships_of_the_line", "dreadnoughts", "bombers",
    "mechanisation", "heavy_armour", "rocket_artillery", "assault_rifles",
    "antibiotics", "green_revolution", "contraception", "carriers",
    "jet_engines", "rocketry", "ballistic_missiles", "satellites",
    "guided_weapons", "composite_armour",
]

RESEARCH = [
    "farming", "mining", "drilling", "logistics", "medicine",
    "inf.protection", "arm.protection", "mec.protection", "drill",
    "arm.weapons", "art.weapons", "mot.mobility", "conscription",
    "mot.weapons", "inf.weapons", "refining", "industry", "discipline",
    "staffwork", "fieldworks", "atg.weapons", "inf.mobility", "arm.mobility",
]

TERR_DEF = [("mountain", 2.0), ("hill", 1.5), ("forest", 1.25), ("plain", 1.0)]

RES_FLOOR = 150        # res kept in hand before spending on units or works
RICH = 3000            # above this treasury units may be raised regardless
RECRUIT_NET = 5        # net income a day needed before raising units
ARMY_CAP = 500
ARMY_FLOOR = 150       # never disband below this many units
SHED_STEP = 40
SHED_PERIOD = 12       # hours between disband rounds
SHED_FRONT_NET = -15   # front units are disbanded only below this net
MAX_RECRUIT_TICK = 2
MAX_WAVES = 3
WAVE_CAP = 12
MIN_READY = 60
MIN_BONUS = 15
PREP_MIN_H = 12
PREP_ABORT_H = 40
MIN_RATIO = 1.3
MAX_FORT = 2
REFIT_PER_TICK = 20
REFIT_RESERVE = 400
DEPOT_LOAD = 30
DEPOT_MIN_RES = 400
MAX_DEPOTS = 3
ECON_RESERVE = 200
REST_RDY = 35
SELL_KEEP = {"steel": 200, "oil": 200, "rubber": 100, "coal": 120, "rare": 60}
SELL_LOTS = 300


def _count(api, name, n=1):
    try:
        api.count(name, n)
    except Exception:
        pass


def _sel(ids):
    return ",".join(str(i) for i in ids)


def _bonus(u):
    b = float(u.get("bonus", 0) or 0)
    if b <= 2.0:
        b *= 100.0
    return b


def _is_land(u):
    return u.get("dom", 0) == 0 and not u.get("at_sea")


def _net(api):
    b = api.budget or {}
    try:
        return float(b.get("net", 0) or 0)
    except Exception:
        return 0.0


def _neighbour_factions(api):
    nb = set()
    for p, pv in api.provs.items():
        if pv.get("owner") != "me":
            continue
        for n in pv.get("nbrs", []):
            f = api.owner_name.get(n)
            if f:
                nb.add(f)
    return nb


def _can_pay(api, give):
    for k, v in give.items():
        if k == "res":
            if api.res < v:
                return False
        elif k == "mp":
            if api.mp < v:
                return False
        elif api.stock.get(k, 0) < v:
            return False
    return True


def _diplomacy(api, mem):
    for o in list(api.offers_in or []):
        kind = o.get("kind")
        if kind == "pact":
            api.cmd("accept %d" % o["id"])
            continue
        give = o.get("you_give", {}) or {}
        recv = o.get("they_give", {}) or {}
        cheap = (give.get("res", 0) or 0) <= 150
        pays = any(k != "res" for k in recv)
        if cheap and pays and _can_pay(api, give):
            api.cmd("accept %d" % o["id"])
        else:
            api.cmd("reject %d" % o["id"])

    pt = mem.setdefault("pact_t", {})
    sent = [o.get("to") for o in (api.offers_out or [])]
    for f in api.met or []:
        if f in api.pacts or f in sent or f in api.wars:
            continue
        if api.t - pt.get(f, -999) < 480:
            continue
        pt[f] = api.t
        api.cmd("offer %s pact" % f)

    acc = set(api.economy.get("access", []) or [])
    sent_acc = 0
    for f in api.met or []:
        if sent_acc >= 3:
            break
        if f in acc or f in api.wars:
            continue
        key = "acc_" + str(f)
        if api.t - mem.get(key, -999) < 240:
            continue
        mem[key] = api.t
        api.cmd("offer %s access" % f)
        sent_acc += 1


def _market(api, mem):
    if api.t - mem.get("mkt_t", -999) < 24:
        return
    if api.res >= RICH:
        return
    for good, keep in SELL_KEEP.items():
        surplus = int(api.stock.get(good, 0) - keep)
        if surplus < 50:
            continue
        n = min(SELL_LOTS, surplus)
        if api.cmd("sell %s %d" % (good, n)).startswith("ok"):
            mem["mkt_t"] = api.t
            _count(api, "sell_" + good)
            return


def _research(api):
    if _net(api) <= 5:
        return
    tree = api.tree or {}
    busy = any(v.get("status") == "researching" for v in tree.values())
    slots = len(api.research) + (1 if busy else 0)
    if slots >= 2:
        return
    if not busy:
        for d in DISC_ORDER:
            v = tree.get(d)
            if not v or v.get("status") != "open":
                continue
            need = v.get("res_now")
            if need is None:
                need = (v.get("cost") or {}).get("res", 0)
            if api.res >= (need or 0) + 600:
                if api.cmd("research %s" % d).startswith("ok"):
                    _count(api, "disc_" + d)
                    slots += 1
                    break
                _count(api, "disc_refused")
    if slots >= 2:
        return
    for line in RESEARCH:
        t = api.tech.get(line)
        if not t or t.get("status") != "open":
            continue
        cost = t.get("cost")
        if not cost:
            continue
        if api.res < cost.get("res", 0) + 300:
            continue
        ok = True
        for k in cost:
            if k == "res":
                continue
            if api.stock.get(k, 0) < cost[k] + 100:
                ok = False
                break
        if not ok:
            continue
        if api.cmd("research %s" % line).startswith("ok"):
            return


def _economy(api, mem):
    if _net(api) <= 0 or api.res < ECON_RESERVE:
        return
    works = set()
    for w in (api.economy.get("works") or []):
        if len(w) > 1:
            works.add(w[1])
    rich = api.res >= RICH
    spent = 0
    for r in api.economy.get("provs", []) or []:
        if api.res - spent < ECON_RESERVE:
            break
        p = r.get("prov")
        if p is None or p in works:
            continue
        if r.get("can_dev") and r.get("dev", 0) + 1 <= r.get("room", 0):
            c = (r.get("dev_cost") or {}).get("res", 0)
            if api.res - spent - c < ECON_RESERVE:
                continue
            if api.cmd("develop P%d" % p).startswith("ok"):
                spent += c
                works.add(p)
                _count(api, "develop")
            continue
        if rich and r.get("can_infra") and r.get("infra", 0) < 3:
            c = (r.get("infra_cost") or {}).get("res", 0)
            if api.cmd("build P%d" % p).startswith("ok"):
                spent += c
                works.add(p)
                _count(api, "build")


def _depots(api, mem):
    if api.res < DEPOT_MIN_RES or len(api.depots) >= MAX_DEPOTS or _net(api) <= 0:
        return
    if api.t - mem.get("depot_t", -999) < 96:
        return
    if not any((d.get("load", 0) or 0) > DEPOT_LOAD for d in api.depots.values()):
        return
    border = api.border or {}
    best = None
    bestv = 0
    for p, pv in api.provs.items():
        if p in api.depots or p == api.capital:
            continue
        if pv.get("owner") != "me" or not pv.get("supplied"):
            continue
        v = (2 if pv.get("city") else 0) + (1 if p in border else 0)
        if v > bestv:
            best = p
            bestv = v
    if best is None:
        return
    if api.cmd("depot P%d 1" % best).startswith("ok"):
        mem["depot_t"] = api.t
        _count(api, "depot_opened")


def _refit(api):
    if api.old_units <= 0 or _net(api) <= 10:
        return
    budget = api.res - REFIT_RESERVE
    if budget <= 0:
        return
    stock = dict(api.stock)
    by_type = {}
    n = 0
    for u in api.units:
        if n >= REFIT_PER_TICK:
            break
        if not u.get("old") or u["type"] == "rec" or not _is_land(u):
            continue
        if u.get("path") or u.get("state") != "ready" or u.get("plan", -1) >= 0:
            continue
        pv = api.provs.get(u["prov"], {})
        if pv.get("owner") != "me" or not pv.get("supplied"):
            continue
        rc = api.refit_cost.get(u["type"], {})
        if rc.get("res", 0) > budget:
            continue
        if any(stock.get(k, 0) < rc.get(k, 0) for k in ("steel", "oil", "rare")):
            continue
        budget -= rc.get("res", 0)
        for k in ("steel", "oil", "rare"):
            stock[k] = stock.get(k, 0) - rc.get(k, 0)
        by_type.setdefault(u["type"], []).append(u["id"])
        n += 1
    for typ in by_type:
        api.cmd("refit %s" % _sel(by_type[typ]))
        _count(api, "refit_" + typ, len(by_type[typ]))


def _shed(api, mem):
    net = _net(api)
    if net >= 0:
        return
    if api.t - mem.get("shed_t", -999) < SHED_PERIOD:
        return
    mem["shed_t"] = api.t
    total = len(api.units)
    room = total - ARMY_FLOOR
    if room <= 0:
        _count(api, "shed_floor")
        return
    want = int(min(SHED_STEP, max(5.0, (-net) / 0.06), room))
    border = api.border or {}
    rear = []
    front = []
    for u in api.units:
        if u.get("type") == "rec" or not _is_land(u):
            continue
        if u.get("path") or u.get("state") != "ready" or u.get("plan", -1) >= 0:
            continue
        if u.get("fighting"):
            continue
        key = 0 if u.get("old") else 1
        if u["prov"] in border:
            front.append((key, u["id"]))
        else:
            rear.append((key, u["id"]))
    rear.sort()
    front.sort()
    ids = [i for _, i in rear[:want]]
    if len(ids) < want and net < SHED_FRONT_NET and total > ARMY_FLOOR + 200:
        more = want - len(ids)
        ids.extend(i for _, i in front[:more])
    if ids:
        api.cmd("disband %s" % _sel(ids))
        _count(api, "shed", len(ids))


def _recruit(api, mem):
    b = api.budget or {}
    net = _net(api)
    try:
        net_after = float(b.get("net_after_training", net) or 0)
    except Exception:
        net_after = net
    if api.res < RICH and (net < RECRUIT_NET or net_after < 0 or api.res < RES_FLOOR + 100):
        _count(api, "recruit_held_purse")
        return
    total = len(api.units)
    if total >= ARMY_CAP:
        _count(api, "recruit_held_cap")
        return
    counts = {}
    for u in api.units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    res_left = api.res
    mp_left = api.mp
    stock_left = dict(api.stock)
    mix = EXPAND_MIX if api.neutral_border else BASE_MIX
    for _ in range(MAX_RECRUIT_TICK):
        best = None
        bestv = -1e9
        for typ, s in mix:
            c = api.costs.get(typ)
            if not c:
                continue
            uc = api.unit_costs.get(typ, {}) or {}
            if res_left - c[0] < RES_FLOOR or mp_left < c[1]:
                continue
            if any(stock_left.get(k, 0) < uc.get(k, 0) for k in ("steel", "oil", "rare")):
                continue
            deficit = s * (total + 1) - counts.get(typ, 0)
            if deficit > bestv:
                best = typ
                bestv = deficit
        if best is None:
            break
        c = api.costs[best]
        uc = api.unit_costs.get(best, {}) or {}
        r = api.cmd("recruit %s P%d" % (best, api.capital))
        if not r.startswith("ok"):
            _count(api, "recruit_refused")
            break
        res_left -= c[0]
        mp_left -= c[1]
        for k in ("steel", "oil", "rare"):
            stock_left[k] = stock_left.get(k, 0) - uc.get(k, 0)
        counts[best] = counts.get(best, 0) + 1
        total += 1
        _count(api, "recruit_" + best)


def _rest(api, mem, waves_ids):
    if api.t - mem.get("rest_t", -999) < 24:
        return
    mem["rest_t"] = api.t
    border = api.border or {}
    ids = []
    for u in api.units:
        if len(ids) >= 200:
            break
        if not _is_land(u) or u["type"] == "rec":
            continue
        if u["id"] in waves_ids or u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("state") != "ready" and u.get("state") != "shaken":
            continue
        if u["prov"] not in border:
            continue
        if u.get("rdy", 100) >= REST_RDY:
            continue
        ids.append(u["id"])
    if ids and api.capital is not None:
        api.cmd("move %s P%d" % (_sel(ids), int(api.capital)))
        _count(api, "rest_home", len(ids))


def _orders(api, mem):
    waves_ids = []
    for w in mem.get("waves", {}).values():
        waves_ids.extend(w["ids"])

    _rest(api, mem, set(waves_ids))

    border = api.border or {}
    scouts = []
    idle_front = []
    idle_rear = []
    for u in api.units:
        if not _is_land(u):
            continue
        if u["type"] == "rec":
            if not u.get("path") and not u.get("explore") and u["id"] not in waves_ids:
                scouts.append(u["id"])
            continue
        if u.get("path") or u["id"] in waves_ids:
            continue
        if u.get("plan", -1) >= 0:
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
            continue
        if u["prov"] in border:
            idle_front.append(u["id"])
        else:
            idle_rear.append(u["id"])

    if scouts:
        api.cmd("explore %s" % _sel(scouts))

    if api.neutral_border and _solvent(api):
        idle = idle_front + idle_rear
        if idle:
            api.cmd("expand %s" % _sel(idle))
    else:
        if idle_front:
            if api.t - mem.get("fmax_t", -999) >= 48:
                mem["fmax_t"] = api.t
                api.cmd("front %s max4" % _sel(idle_front))
            else:
                api.cmd("front %s" % _sel(idle_front))
        if idle_rear:
            api.cmd("garrison %s" % _sel(idle_rear))
            _count(api, "garrison_rear", len(idle_rear))


def _solvent(api):
    return _net(api) > 0 and api.res >= RES_FLOOR


def _attacks(api, mem):
    t = api.t
    waves = mem.setdefault("waves", {})
    alive = {u["id"]: u for u in api.units}

    for n in list(waves.keys()):
        w = waves[n]
        ids = [i for i in w["ids"] if i in alive]
        pv = api.provs.get(int(n), {})
        if not ids or pv.get("owner") == "me":
            if pv.get("owner") == "me":
                _count(api, "wave_taken")
            del waves[n]
            continue
        w["ids"] = ids
        if w["stage"] == "prep":
            tot_b = 0.0
            tot_r = 0.0
            for i in ids:
                tot_b += _bonus(alive[i])
                tot_r += alive[i].get("rdy", 0)
            avg_bonus = tot_b / float(len(ids))
            avg_rdy = tot_r / float(len(ids))
            waited = t - w["t0"]
            go = (avg_bonus >= MIN_BONUS and avg_rdy >= MIN_READY) or \
                 (waited >= PREP_MIN_H and avg_rdy >= MIN_READY)
            if go:
                api.cmd("move %s P%d" % (_sel(ids), int(n)))
                w["stage"] = "move"
                w["t0"] = t
                _count(api, "wave_launch")
            elif waited >= PREP_ABORT_H:
                home = w.get("from", api.capital)
                if api.provs.get(home, {}).get("owner") != "me":
                    home = api.capital
                api.cmd("move %s P%d" % (_sel(ids), int(home)))
                del waves[n]
                _count(api, "wave_abort_prep")
        else:
            tot_s = 0.0
            moving = False
            for i in ids:
                tot_s += alive[i].get("str", 0)
                if alive[i].get("path"):
                    moving = True
            worn = tot_s < 0.5 * max(1, len(ids)) * 100
            if (not moving) and (t - w["t0"] >= 6 or worn):
                home = w.get("from", api.capital)
                if api.provs.get(home, {}).get("owner") != "me":
                    home = api.capital
                api.cmd("move %s P%d" % (_sel(ids), int(home)))
                del waves[n]
                _count(api, "wave_worn" if worn else "wave_pulled_back")

    # No new offensive while the purse is negative or nearly empty.
    if len(waves) >= MAX_WAVES or not _solvent(api) or api.res < 300:
        return

    committed = []
    for w in waves.values():
        committed.extend(w["ids"])

    by_prov = {}
    for u in api.units:
        if u["type"] in ("rec", "shp") or u["id"] in committed or not _is_land(u):
            continue
        if u.get("path") or u.get("state") != "ready":
            continue
        if u.get("rdy", 0) < MIN_READY:
            continue
        by_prov.setdefault(u["prov"], []).append(u)

    best = None
    bestv = 0.0
    for p in by_prov:
        lst = by_prov[p]
        pv = api.provs.get(p)
        if not pv or pv.get("owner") != "me":
            continue
        if (pv.get("stock", 0) or 0) < 30:
            continue
        s_total = sum(u.get("str", 0) for u in lst)
        if len(lst) < 4 or s_total < 250:
            continue
        for n in pv.get("nbrs", []):
            if n in waves:
                continue
            nv = api.provs.get(n)
            if not nv or nv.get("owner") != "enemy":
                continue
            if api.owner_name.get(n) in api.pacts:
                continue
            info = api.enemy.get(n)
            if not info:
                continue
            fort = nv.get("fort", 0) or 0
            if fort > MAX_FORT:
                continue
            elev = (nv.get("elev", 0) or 0) - (pv.get("elev", 0) or 0)
            if elev > 0:
                continue
            e = info.get("str", 0)
            terr = str(nv.get("terrain", ""))
            dm = 1.0
            for k, v in TERR_DEF:
                if k in terr:
                    dm = v
                    break
            if nv.get("city"):
                dm += 0.25
            e_eff = e * dm * (1.0 + 0.25 * fort)
            s_eff = s_total
            if elev < 0:
                s_eff = s_total * (1.08 ** (-elev))
            if s_eff < MIN_RATIO * e_eff + 120:
                continue
            v = s_eff / (e_eff + 1.0)
            if v > bestv:
                best = (p, n, lst)
                bestv = v

    if best is None:
        _count(api, "wave_none")
        return
    p, n, lst = best
    lst = sorted(lst, key=lambda u: -u.get("str", 0))[:WAVE_CAP]
    ids = [u["id"] for u in lst]
    sel = _sel(ids)
    api.cmd("group w%d %s" % (int(n), sel))
    r = api.cmd("prepare %s P%d" % (sel, int(n)))
    if r.startswith("ok"):
        waves[n] = {"ids": ids, "stage": "prep", "t0": t, "from": p}
        _count(api, "wave_prepare")


def tick(api):
    mem = api.mem
    for name, fn in (
        ("diplomacy", lambda: _diplomacy(api, mem)),
        ("market", lambda: _market(api, mem)),
        ("research", lambda: _research(api)),
        ("economy", lambda: _economy(api, mem)),
        ("depots", lambda: _depots(api, mem)),
        ("refit", lambda: _refit(api)),
        ("shed", lambda: _shed(api, mem)),
        ("recruit", lambda: _recruit(api, mem)),
        ("attacks", lambda: _attacks(api, mem)),
        ("orders", lambda: _orders(api, mem)),
    ):
        try:
            fn()
        except Exception:
            _count(api, "err_" + name)
    mem["calls"] = mem.get("calls", 0) + 1
```
