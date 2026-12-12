The treasury is healthy (35k res, +166/day), so the austerity rules are obsolete. I'll accept any pact offer, including the 240-hour Oceania ones, and raise the unit cap so recruitment can replace the lost cavalry. I'll also refit old-model units from the rear while the purse is large, and start a few more recruits per tick when funds allow.

```python
# Nusantara standing orders, v20 (check-in year 1400).
# Treasury recovered (35k res, +166/day): accept pacts, rebuild the army,
# refit old models in the rear, keep the front held.

BASE_MIX = [("inf", 0.35), ("mil", 0.25), ("cav", 0.15), ("art", 0.10), ("eng", 0.05), ("mtn", 0.10)]
EXPAND_MIX = [("inf", 0.40), ("mil", 0.25), ("cav", 0.15), ("eng", 0.10), ("art", 0.10)]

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

ARMY_CAP = 480
RECRUIT_PER_TICK = 6
RES_FLOOR = 400
ECON_RESERVE = 300
REST_RDY = 35


def _count(api, name, n=1):
    try:
        api.count(name, n)
    except Exception:
        pass


def _sel(ids):
    return ",".join(str(i) for i in ids)


def _is_land(u):
    return u.get("dom", 0) == 0 and not u.get("at_sea")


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


def _diplomacy(api, mem):
    nb = _neighbour_factions(api)
    for o in list(api.offers_in):
        kind = o.get("kind")
        if kind == "pact":
            # Accept every pact: the army is rebuilt, peace on all fronts helps.
            api.cmd("accept %d" % o["id"])
            continue
        give = o.get("you_give", {}) or {}
        recv = o.get("they_give", {}) or {}
        cheap = give.get("res", 0) <= 300
        pays = any(k != "res" for k in recv)
        if cheap and pays and api.res >= give.get("res", 0):
            api.cmd("accept %d" % o["id"])
        else:
            api.cmd("reject %d" % o["id"])

    pt = mem.setdefault("pact_t", {})
    sent = [o.get("to") for o in api.offers_out]
    for f in api.met:
        if f in api.pacts or f in sent or f in api.wars:
            continue
        if api.t - pt.get(f, -999) < 240:
            continue
        pt[f] = api.t
        api.cmd("offer %s pact 240" % f)

    acc = set(api.economy.get("access", []) or [])
    sent_acc = 0
    for f in api.met:
        if sent_acc >= 2:
            break
        if f in acc or f in api.wars:
            continue
        key = "acc_" + str(f)
        if api.t - mem.get(key, -999) < 240:
            continue
        mem[key] = api.t
        api.cmd("offer %s access" % f)
        sent_acc += 1


def _research(api):
    b = api.budget or {}
    net = b.get("net", 0) or 0
    if net < 0 or api.res < 400:
        return
    tree = api.tree or {}
    if any(v.get("status") == "researching" for v in tree.values()):
        return
    for d in DISC_ORDER:
        v = tree.get(d)
        if not v or v.get("status") != "open":
            continue
        need = v.get("res_now")
        if need is None:
            need = (v.get("cost") or {}).get("res", 0)
        if api.res >= need + 200:
            if api.cmd("research %s" % d).startswith("ok"):
                _count(api, "disc_" + d)
                return


def _economy(api, mem):
    b = api.budget or {}
    if b.get("days_left") is not None or (b.get("net", 0) or 0) < 0:
        return
    if api.res < ECON_RESERVE + 200:
        return
    works = set()
    for w in (api.economy.get("works") or []):
        if len(w) > 1:
            works.add(w[1])
    spent = 0
    for r in api.economy.get("provs", []) or []:
        if api.res - spent < ECON_RESERVE + 200:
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


def _refit(api, mem):
    # Re-equip old-model units standing in the rear while the purse is large.
    if api.t - mem.get("refit_t", -999) < 48:
        return
    if api.res < 3000:
        return
    mem["refit_t"] = api.t
    border = api.border or {}
    rc = api.refit_cost or {}
    budget_res = api.res - 2000
    ids = []
    for u in api.units:
        if not _is_land(u) or not u.get("old") or not u.get("can_refit"):
            continue
        if u["prov"] in border:
            continue
        if u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("state") not in ("ready", "shaken"):
            continue
        c = rc.get(u["type"], {}) or {}
        cost = c.get("res", 0) or 0
        if cost > budget_res:
            break
        budget_res -= cost
        ids.append(u["id"])
        if len(ids) >= 60:
            break
    if ids:
        r = api.cmd("refit %s" % _sel(ids))
        _count(api, "refit", len(ids))


def _mix(api):
    if api.neutral_border and len(api.neutral_border) > 0:
        return EXPAND_MIX
    return BASE_MIX


def _recruit(api, mem):
    b = api.budget or {}
    net = b.get("net", 0) or 0
    if net <= 0 or api.res < RES_FLOOR:
        _count(api, "recruit_held_budget")
        return
    total = len(api.units)
    if total >= ARMY_CAP:
        _count(api, "recruit_held_cap")
        return
    counts = {}
    for u in api.units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    nonrec = sum(v for k, v in counts.items() if k not in ("rec", "shp"))
    res_left = api.res
    mp_left = api.mp
    n = min(RECRUIT_PER_TICK, ARMY_CAP - total)
    for _ in range(n):
        best = None
        bestv = -1e9
        for typ, share_t in _mix(api):
            c = api.costs.get(typ)
            if not c or res_left - c[0] < 150 or mp_left < c[1]:
                continue
            deficit = share_t * (nonrec + 1) - counts.get(typ, 0)
            if deficit > bestv:
                best = typ
                bestv = deficit
        if best is None:
            break
        c = api.costs[best]
        res_left -= c[0]
        mp_left -= c[1]
        if not api.cmd("recruit %s P%d" % (best, api.capital)).startswith("ok"):
            _count(api, "recruit_refused")
            break
        counts[best] = counts.get(best, 0) + 1
        nonrec += 1
        _count(api, "recruit_" + best)


def _rest(api, mem):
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
        if u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("state") not in ("ready", "shaken"):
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
    _rest(api, mem)
    border = api.border or {}
    scouts = []
    idle_front = []
    idle_rear = []
    for u in api.units:
        if not _is_land(u):
            continue
        if u["type"] == "rec":
            if not u.get("path") and not u.get("explore"):
                scouts.append(u["id"])
            continue
        if u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
            continue
        if u["prov"] in border:
            idle_front.append(u["id"])
        else:
            idle_rear.append(u["id"])
    if scouts:
        api.cmd("explore %s" % _sel(scouts))
    if api.neutral_border:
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


def tick(api):
    mem = api.mem
    for name, fn in (
        ("diplomacy", lambda: _diplomacy(api, mem)),
        ("research", lambda: _research(api)),
        ("economy", lambda: _economy(api, mem)),
        ("refit", lambda: _refit(api, mem)),
        ("recruit", lambda: _recruit(api, mem)),
        ("rest_orders", lambda: _orders(api, mem)),
    ):
        try:
            fn()
        except Exception:
            _count(api, "err_" + name)
    mem["calls"] = mem.get("calls", 0) + 1
```

REVIEW: The treasury recovery made the austerity rules obsolete; the new file accepts all pacts, raises the army cap to 480, recruits up to 6 units per tick when funded, and refits rear units once the purse exceeds 3000.