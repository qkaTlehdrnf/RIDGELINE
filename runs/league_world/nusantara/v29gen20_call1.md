The war was lost mainly to upkeep: about 950 units, 664 of them outdated, on six to eight provinces, with the purse empty, net at -26 a day, and no assault won. v20 holds the land with a smaller defensive army paid from income. It sheds old and rear units while net is negative, recruits only when net after training stays positive, and stops attacks and expansion. Pacts are re-offered without a time limit so they do not lapse. Surplus oil and rubber are sold for res, and development and research wait until the purse is rich and positive. Depots stay away from the border, as in v19.

```python
# Nusantara standing orders, v20 (written at the year-600 step-in).
# The purse was empty, net upkeep -26 a day, most pacts had lapsed and about
# 950 units (664 outdated) sat idle. v20: hold the land with a smaller army
# paid from income; shed old and rear units while net is negative; recruit
# only with a positive net after training; no attacks, no expansion; pacts
# re-offered without a time limit; sell surplus oil and rubber; develop and
# research only once the purse is rich and positive.

HOLD_MIX = [
    ("inf", 0.40), ("mil", 0.15), ("art", 0.15), ("eng", 0.05),
    ("cav", 0.10), ("arm", 0.10), ("atg", 0.05),
]

ARMY_MAX = 400       # hard cap on land units
SHED_FLOOR = 60      # never disband below this many land units
SHED_FAST = 40       # disband per day while the purse is nearly empty
SHED_SLOW = 12       # disband per day while net is negative but cash remains
RICH = 1500
REFIT_MIN_RES = 1200
DEPOT_MIN_RES = 400
MAX_DEPOTS = 2
DEPOT_LOAD = 30
FRONT_MAX = 4
ECON_RESERVE = 300
PACT_GAP = 96
SELL_KEEP = {"oil": 200, "rubber": 150}
SELL_LOTS = 100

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


def _count(api, name, n=1):
    try:
        api.count(name, n)
    except Exception:
        pass


def _sel(ids):
    return ",".join(str(i) for i in ids)


def _is_land(u):
    return u.get("dom", 0) == 0 and not u.get("at_sea")


def _net(api):
    return float((api.budget or {}).get("net", 0) or 0)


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
        give = o.get("you_give", {}) or {}
        recv = o.get("they_give", {}) or {}
        if kind in ("pact", "alliance"):
            api.cmd("accept %d" % o["id"])
            continue
        touches_land = any(str(k).startswith("P") for k in give)
        cheap = give.get("res", 0) <= 50 and not touches_land
        pays = any(k != "res" for k in recv)
        if cheap and pays and _can_pay(api, give):
            api.cmd("accept %d" % o["id"])
        else:
            api.cmd("reject %d" % o["id"])

    pt = mem.setdefault("pact_t", {})
    sent = set(o.get("to") for o in (api.offers_out or []))
    for f in api.met:
        if f in api.pacts or f in sent:
            continue
        if api.t - pt.get(f, -999) < PACT_GAP:
            continue
        pt[f] = api.t
        api.cmd("offer %s pact" % f)

    acc = set(api.economy.get("access", []) or [])
    n = 0
    for f in api.met:
        if n >= 3:
            break
        if f in acc:
            continue
        key = "acc_" + str(f)
        if api.t - mem.get(key, -999) < 240:
            continue
        mem[key] = api.t
        api.cmd("offer %s access" % f)
        n += 1


def _market(api, mem):
    if api.res >= RICH or api.t - mem.get("mkt_t", -999) < 24:
        return
    for good, keep in SELL_KEEP.items():
        if api.stock.get(good, 0) - SELL_LOTS >= keep:
            if api.cmd("sell %s %d" % (good, SELL_LOTS)).startswith("ok"):
                mem["mkt_t"] = api.t
                _count(api, "sell_" + good)
                return


def _research(api, mem):
    if api.res < RICH or _net(api) < 10:
        return
    if len(api.research) >= 2:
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
        if api.res < need + 600:
            return
        if api.cmd("research %s" % d).startswith("ok"):
            _count(api, "disc_" + d)
        return


def _economy(api, mem):
    if api.res < RICH // 4 or _net(api) < 5:
        return
    works = set()
    for w in (api.economy.get("works") or []):
        if len(w) > 1:
            works.add(w[1])
    for r in api.economy.get("provs", []) or []:
        if api.res < ECON_RESERVE + 100:
            break
        p = r.get("prov")
        if p is None or p in works:
            continue
        if r.get("can_dev") and r.get("dev", 0) + 1 <= r.get("room", 0):
            if api.cmd("develop P%d" % p).startswith("ok"):
                works.add(p)
                _count(api, "develop")


def _depots(api, mem):
    if api.res < DEPOT_MIN_RES or len(api.depots) >= MAX_DEPOTS:
        return
    if api.t - mem.get("depot_t", -999) < 96:
        return
    border = api.border or {}
    cdist = api.city_dist or {}
    best = None
    bestv = -1
    for p, pv in api.provs.items():
        if p in api.depots or p == api.capital or p in border:
            continue
        if pv.get("owner") != "me" or not pv.get("supplied") or not pv.get("city"):
            continue
        d = cdist.get(p)
        if d is not None and d < 3:
            continue
        v = 6 if d is None else d
        if v > bestv:
            best = p
            bestv = v
    if best is None:
        return
    if api.cmd("depot P%d 1" % best).startswith("ok"):
        mem["depot_t"] = api.t
        _count(api, "depot_opened")


def _retreat(api, mem):
    if api.t - mem.get("retreat_t", -999) < 96:
        return
    exposed = []
    safe = 0
    for p, d in (api.depots or {}).items():
        fd = d.get("foreign_dist")
        if fd is None or fd >= 3:
            safe += 1
        elif fd <= 1 and p != api.capital:
            exposed.append(p)
    if not exposed or safe < 2:
        return
    mem["retreat_t"] = api.t
    if api.cmd("depot P%d 0" % exposed[0]).startswith("ok"):
        _count(api, "depot_closed")


def _refit(api, mem):
    if api.res < REFIT_MIN_RES or _net(api) < 10 or api.old_units <= 0:
        return
    budget = api.res - ECON_RESERVE
    ids = []
    for u in api.units:
        if len(ids) >= 40:
            break
        if not u.get("old") or not _is_land(u) or u["type"] == "rec":
            continue
        if u.get("path") or u.get("state") != "ready" or u.get("plan", -1) >= 0:
            continue
        if not u.get("can_refit"):
            continue
        rc = (api.refit_cost or {}).get(u["type"], {}) or {}
        if rc.get("res", 0) > budget:
            continue
        budget -= rc.get("res", 0)
        ids.append(u["id"])
    if ids:
        api.cmd("refit %s" % _sel(ids))
        _count(api, "refit", len(ids))


def _shed(api, mem):
    net = _net(api)
    if net >= 0 or api.t - mem.get("shed_t", -999) < 24:
        return
    mem["shed_t"] = api.t
    land = [u for u in api.units if _is_land(u) and u["type"] != "rec"]
    room = len(land) - SHED_FLOOR
    if room <= 0:
        return
    border = api.border or {}

    def free(u):
        return (not u.get("path") and u.get("plan", -1) < 0
                and u.get("state") in ("ready", "shaken")
                and not u.get("fighting"))

    old = [u for u in land if u.get("old") and free(u)]
    rear = [u for u in land if not u.get("old") and u["prov"] not in border and free(u)]
    front = [u for u in land if not u.get("old") and u["prov"] in border and free(u)]
    n = SHED_FAST if api.res < 200 else SHED_SLOW
    ids = [u["id"] for u in (old + rear + front)[:min(n, room)]]
    if ids:
        api.cmd("disband %s" % _sel(ids))
        _count(api, "shed", len(ids))


def _recruit(api, mem):
    b = api.budget or {}
    net = float(b.get("net", 0) or 0)
    after = float(b.get("net_after_training", net) or 0)
    if net < 3 or after < 0 or api.res < 300:
        return
    units = api.units
    if len(units) >= ARMY_MAX:
        return
    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    n_all = float(len(units) + 1)
    best = None
    bestv = -1e9
    for typ, share in HOLD_MIX:
        c = api.costs.get(typ)
        if not c:
            continue
        if api.res - c[0] < 200 or api.mp < c[1]:
            continue
        uc = api.unit_costs.get(typ, {}) or {}
        if any(api.stock.get(k, 0) < uc.get(k, 0) for k in ("steel", "oil", "rare")):
            continue
        d = share * n_all - counts.get(typ, 0)
        if d > bestv:
            best = typ
            bestv = d
    if best is None:
        return
    r = api.cmd("recruit %s P%d" % (best, api.capital))
    if r.startswith("ok"):
        _count(api, "recruit_" + best)
    else:
        _count(api, "recruit_refused")


def _orders(api, mem):
    border = api.border or {}
    scouts = []
    idle_front = []
    idle_rear = []
    for u in api.units:
        if u.get("type") == "shp" or not _is_land(u):
            continue
        if u["type"] == "rec":
            if not u.get("path") and not u.get("explore"):
                scouts.append(u["id"])
            continue
        if u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("front") or u.get("garrison") or u.get("explore") or u.get("expand"):
            continue
        if u["prov"] in border:
            idle_front.append(u["id"])
        else:
            idle_rear.append(u["id"])

    if scouts:
        api.cmd("explore %s" % _sel(scouts))
    if idle_front:
        api.cmd("front %s max%d" % (_sel(idle_front), FRONT_MAX))
    if idle_rear:
        api.cmd("garrison %s" % _sel(idle_rear))
        _count(api, "garrison_rear", len(idle_rear))


def tick(api):
    mem = api.mem
    for name, fn in (
        ("diplomacy", lambda: _diplomacy(api, mem)),
        ("market", lambda: _market(api, mem)),
        ("research", lambda: _research(api, mem)),
        ("economy", lambda: _economy(api, mem)),
        ("depots", lambda: _depots(api, mem)),
        ("retreat", lambda: _retreat(api, mem)),
        ("refit", lambda: _refit(api, mem)),
        ("shed", lambda: _shed(api, mem)),
        ("recruit", lambda: _recruit(api, mem)),
        ("orders", lambda: _orders(api, mem)),
    ):
        try:
            fn()
        except Exception:
            _count(api, "err_" + name)
    mem["calls"] = mem.get("calls", 0) + 1
```
