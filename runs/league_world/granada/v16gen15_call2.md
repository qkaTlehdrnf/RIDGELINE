The current file keeps feeding units into a 565-unit assault and has no pact logic that works. Only two provinces remain, the capital is under a roughly 676-unit stack, and the file still recruits into it. I'm rewriting the file to:

- Stop all attacks, missiles and new depots.
- Accept pacts, and accept trades or supply deals only when we receive at least as much as we give.
- Offer pacts to every faction we are at war with, every 24 hours.
- Recruit only in cities with no visible enemy.
- Put idle units on the front order and fortify the border.
- Keep research, economy and refit running.
- Sell surplus oil and rubber for res.

```python
RES_RESERVE = 400
MP_RESERVE = 100
MAX_UNITS = 150
TYPE_MIX = {"inf": 0.5, "mil": 0.2, "cav": 0.15, "mtn": 0.15}
WEIGHT = {"res": 1.0, "mp": 0.5, "steel": 3.0, "oil": 2.0, "rare": 4.0,
          "coal": 3.0, "rubber": 2.0}
DISC_ORDER = [
    "iron_working", "roads", "irrigation", "masonry", "horse_riding",
    "siege_engines", "crop_rotation", "pikes_crossbows", "galleys",
    "trebuchet", "stirrup", "hillmen", "castles", "sailing", "gunpowder",
    "banking", "matchlock", "navigation", "grenadiers", "dragoons",
    "steam_power", "ships_of_the_line", "sanitation", "railways", "rifling",
    "steel_guns", "vaccination", "public_schooling", "field_engineering",
    "fertiliser", "ironclads", "combustion", "machine_guns", "tanks",
    "heavy_artillery", "anti_tank_guns", "dreadnoughts", "submarines",
    "flight", "bombers", "mechanisation", "heavy_armour", "rocket_artillery",
    "assault_rifles", "antibiotics", "jet_engines", "carriers", "rocketry",
    "satellites", "ballistic_missiles", "green_revolution", "contraception",
    "guided_weapons", "composite_armour",
]
BAD_STATE = ("routing", "digging", "refitting", "preparing", "pinned")


def _value(d):
    return sum(WEIGHT.get(k, 1.0) * v for k, v in (d or {}).items())


def _can_pay(api, d):
    for k, v in (d or {}).items():
        if k == "mp":
            if api.mp < v:
                return False
        elif api.stock.get(k, 0) < v:
            return False
    return True


def _cities(api):
    out = []
    for p, pv in api.provs.items():
        if pv.get("city") and pv.get("owner") == "me" and pv.get("supplied"):
            out.append(p)
    if not out and api.capital is not None:
        out.append(api.capital)
    return out


def _diplomacy(api, m, t):
    seen = m.setdefault("acc", {})
    for k in list(seen.keys()):
        if t - seen[k] > 300:
            del seen[k]
    for o in api.offers_in or []:
        oid = o.get("id")
        if oid is None or oid in seen:
            continue
        kind = o.get("kind")
        ok = False
        if kind in ("pact", "alliance"):
            ok = True
        elif kind in ("trade", "supply"):
            give = o.get("you_give") or {}
            get = o.get("they_give") or {}
            if any(str(k)[:1] == "P" for k in list(give) + list(get)):
                ok = False
            elif _can_pay(api, give) and _value(get) >= _value(give):
                ok = True
        if ok:
            seen[oid] = t
            api.cmd("accept %s" % oid)
    if t - m.get("pact_t", -999) >= 24:
        m["pact_t"] = t
        out = api.offers_out or []
        if len(out) < 3:
            for f in api.wars or []:
                if any(o.get("to") == f and o.get("kind") == "pact" for o in out):
                    continue
                api.cmd("offer %s pact" % f)
                break


def _market(api, m, t):
    if t - m.get("mk_t", -999) < 48 or not api.met:
        return
    if api.stock.get("res", 0) > 3000:
        return
    if api.stock.get("oil", 0) > 1000:
        m["mk_t"] = t
        api.cmd("sell oil 300")
    elif api.stock.get("rubber", 0) > 300:
        m["mk_t"] = t
        api.cmd("sell rubber 300")


def _research(api):
    tree = api.tree or {}
    slots = list(api.research or [])
    if len(slots) >= 2:
        return
    busy = set(r[0] for r in slots)
    for d in DISC_ORDER:
        if d in busy:
            continue
        tr = tree.get(d)
        if not tr or tr.get("status") != "open":
            continue
        cost = tr.get("res_now") or ((tr.get("cost") or {}).get("res", 0)) or 0
        if api.stock.get("res", 0) >= cost + RES_RESERVE:
            api.cmd("research %s" % d)
        return


def _recruit(api, m, t):
    bud = api.budget or {}
    dl = bud.get("days_left")
    if dl is not None and dl < 90:
        return
    if (api.income or 0) <= 0 and api.stock.get("res", 0) < 3000:
        return
    if t - m.get("rec_t", -999) < 24:
        return
    m["rec_t"] = t
    counts = {}
    for u in api.units or []:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    if sum(counts.values()) >= MAX_UNITS:
        return
    cities = []
    for c in _cities(api):
        if api.enemy.get(c):
            continue
        cities.append(c)
    if not cities:
        return
    left = {
        "res": api.stock.get("res", 0), "mp": api.mp,
        "steel": api.stock.get("steel", 0), "oil": api.stock.get("oil", 0),
        "rare": api.stock.get("rare", 0),
    }
    ci = 0
    for _ in range(4):
        best = None
        bestv = 1e18
        for typ, share in TYPE_MIX.items():
            c = api.unit_costs.get(typ)
            if not c:
                continue
            if left["res"] < c["res"] + RES_RESERVE:
                continue
            if left["mp"] < c["mp"] + MP_RESERVE:
                continue
            if (c.get("steel", 0) > left["steel"] or c.get("oil", 0) > left["oil"]
                    or c.get("rare", 0) > left["rare"]):
                continue
            v = (counts.get(typ, 0) + 1) / share
            if v < bestv:
                bestv = v
                best = typ
        if best is None:
            break
        city = cities[ci % len(cities)]
        ci += 1
        r = api.cmd("recruit %s P%d" % (best, city))
        if not str(r).startswith("ok"):
            break
        c = api.unit_costs[best]
        left["res"] -= c["res"]
        left["mp"] -= c["mp"]
        left["steel"] -= c.get("steel", 0)
        left["oil"] -= c.get("oil", 0)
        left["rare"] -= c.get("rare", 0)
        counts[best] = counts.get(best, 0) + 1


def _refit(api, m, t):
    if api.stock.get("res", 0) < 1500:
        return
    if t < m.get("refit_block", -1):
        return
    ids = []
    left = {"res": api.stock.get("res", 0) - RES_RESERVE,
            "steel": api.stock.get("steel", 0),
            "oil": api.stock.get("oil", 0),
            "rare": api.stock.get("rare", 0)}
    for u in api.units or []:
        if not u.get("old") or not u.get("can_refit"):
            continue
        if u.get("fighting") or u.get("path") or u.get("at_sea"):
            continue
        if u.get("state") != "ready" or u.get("rdy", 0) < 50:
            continue
        c = api.refit_cost.get(u["type"])
        if not c:
            continue
        if (c.get("res", 0) > left["res"] or c.get("steel", 0) > left["steel"]
                or c.get("oil", 0) > left["oil"] or c.get("rare", 0) > left["rare"]):
            continue
        left["res"] -= c.get("res", 0)
        left["steel"] -= c.get("steel", 0)
        left["oil"] -= c.get("oil", 0)
        left["rare"] -= c.get("rare", 0)
        ids.append(u["id"])
        if len(ids) >= 30:
            break
    if ids:
        r = api.cmd("refit %s" % ",".join(str(i) for i in ids))
        if not str(r).startswith("ok"):
            m["refit_block"] = t + 24


def _orders(api):
    idle = []
    for u in api.units or []:
        if u.get("at_sea"):
            continue
        if u.get("path") or u.get("fighting") or u.get("front") or u.get("garrison"):
            continue
        if u.get("expand") or u.get("explore"):
            continue
        if u.get("plan", -1) not in (-1, None):
            continue
        if u.get("state") in BAD_STATE:
            continue
        idle.append(u["id"])
    if idle:
        api.cmd("front %s" % ",".join(str(i) for i in idle[:300]))


def _fortify(api, m, t, by_prov):
    if t - m.get("fort_t", -999) < 48:
        return
    m["fort_t"] = t
    cap_f = getattr(api, "fort_cap", 0) or 0
    if cap_f <= 0:
        return
    for p in list((api.border or {}).keys()):
        pv = api.provs.get(p) or {}
        if pv.get("owner") != "me" or (pv.get("fort") or 0) >= cap_f:
            continue
        here = by_prov.get(p, [])
        ids = [u["id"] for u in here
               if u["type"] != "rec" and not u.get("fighting")
               and not u.get("path") and not u.get("at_sea")]
        if ids:
            api.cmd("fortify %s" % ",".join(str(i) for i in ids[:200]))


def _economy(api, m, t):
    if t - m.get("econ_t", -999) < 12:
        return
    res = api.stock.get("res", 0)
    if res < 1000:
        return
    econ = api.economy or {}
    works = econ.get("works") or []
    if len(works) >= 6:
        return
    busy = set(w[1] for w in works if len(w) >= 2)
    provs = econ.get("provs") or []
    for pv in provs:
        p = pv.get("prov")
        if p is None or p in busy or not pv.get("can_dev"):
            continue
        dev = pv.get("dev", 0) or 0
        room = pv.get("room")
        if room is None or dev + 1 > room or dev >= 6:
            continue
        if (res >= 50 * (dev + 1) + RES_RESERVE
                and api.stock.get("coal", 0) >= 8 * (dev + 1)):
            r = api.cmd("develop P%d" % p)
            if str(r).startswith("ok"):
                m["econ_t"] = t
                return
    for pv in provs:
        p = pv.get("prov")
        if p is None or p in busy or not pv.get("can_infra"):
            continue
        inf = pv.get("infra", 0) or 0
        if inf >= 3:
            continue
        if (res >= 30 * (inf + 1) + RES_RESERVE
                and api.stock.get("steel", 0) >= 6 * (inf + 1)):
            r = api.cmd("build P%d" % p)
            if str(r).startswith("ok"):
                m["econ_t"] = t
                return


def tick(api):
    m = api.mem
    t = api.t
    by_prov = {}
    for u in api.units or []:
        by_prov.setdefault(u.get("prov"), []).append(u)

    for fn in (
        lambda: _diplomacy(api, m, t),
        lambda: _market(api, m, t),
        lambda: _research(api),
        lambda: _economy(api, m, t),
        lambda: _recruit(api, m, t),
        lambda: _refit(api, m, t),
        lambda: _orders(api),
        lambda: _fortify(api, m, t, by_prov),
    ):
        try:
            fn()
        except Exception:
            pass

    m["calls"] = m.get("calls", 0) + 1
```