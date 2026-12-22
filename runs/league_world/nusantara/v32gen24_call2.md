The treasury holds 132 res and the check-in reports a net of -26 a day. Shedding never fired in this war (no 'shed' tally): its filter skipped every front and hot-border unit, which is nearly the whole army. Meanwhile P3637 holds 623 units where its supply feeds about 272 in contact, so most of that upkeep buys nothing and the stack starves. v22 lets the shed take units standing above what their province's supply feeds first (weakest first, old models first), then falls back to the old filter for the rest of the deficit. Nothing else changes: diplomacy, depots, attack waves and recruiting stay as in v21, and recruiting is already held while net is negative.

```python
# Nusantara standing orders, v22.
# v22 (from the check-in at year 900): the army sits far above what supply
# feeds (P3637: 623 units against about 272 in contact) and shedding never
# fired, because it skipped every front and hot-border unit. Shedding now
# takes units standing above their province's feed first, then the old filter.
# v21 (from the check-in at year 600): upkeep was 24 res a day above income
# with the treasury empty. Shedding now scales with the deficit (every 24 h,
# up to SHED_MAX units, old models first, never on a front with a faction at
# war with us). While broke, surplus rubber and oil are sold for res.
# v20 (from the latest review): MIN_RATIO raised 1.3 -> 2.5. Defended assaults
# were 1 of 13 taken and cost about ten times the defenders' strength.
# Everything else as v19.
# v19 (from war 19 review): two depots were captured with 25% of the treasury
# each. New depots now open only in cities at least 3 steps from foreign land
# (deepest first), and a depot 1 step from foreign land is closed while at
# least two safer depots remain. Everything else as v18.
# v18 (from war 17 review): depots were placed on the border and captured with
# their treasury shares (four lost, 22-43% each). Recruiting on a rich
# bank now stops when net income is more than RICH_DEFICIT negative.

BASE_MIX = [
    ("inf", 0.28), ("grn", 0.05), ("cav", 0.05), ("mtn", 0.04),
    ("art", 0.10), ("eng", 0.06), ("atg", 0.05), ("mot", 0.07),
    ("arm", 0.10), ("mec", 0.05), ("hvt", 0.03), ("mil", 0.04),
    ("rkt", 0.02),
]

HEAVY_MIX = [
    ("inf", 0.24), ("grn", 0.05), ("cav", 0.03), ("mtn", 0.04),
    ("art", 0.13), ("eng", 0.06), ("atg", 0.07), ("mot", 0.10),
    ("arm", 0.13), ("mec", 0.06), ("hvt", 0.05), ("rkt", 0.03),
]

EXPAND_MIX = [("inf", 0.45), ("mil", 0.35), ("cav", 0.10), ("eng", 0.10)]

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

MAX_WAVES = 3
WAVE_CAP = 12
MIN_READY = 60
MIN_BONUS = 15
PREP_MIN_H = 12
PREP_ABORT_H = 40
MIN_RATIO = 2.5
MAX_FORT = 2
REFIT_PER_TICK = 60
REFIT_RESERVE = 80
DEPOT_LOAD = 30
DEPOT_MIN_RES = 200
MAX_DEPOTS = 4
ECON_RESERVE = 300
MAX_SHIPS = 8
UPKEEP_LIMIT = 0.7
RICH = 6000
RICH_DEFICIT = 40
SHED_PER_TICK = 20
SHED_MAX = 150
FRONT_MAX = 4
REST_RDY = 35
ARMY_CAP = 4000
STARVE_CAP = 2000
BUY_KEEP = 150
BUY_LOTS = 120
SELL_ABOVE = 1500
SELL_LOTS = 800
BAIL_KEEP = {"rubber": 60, "oil": 150}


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


def _num(x):
    if isinstance(x, (list, tuple, dict)):
        return len(x)
    try:
        return float(x or 0)
    except Exception:
        return 0


def _front_stress(api):
    try:
        a = api.army(1) or {}
    except Exception:
        return 0, 100
    fr = a.get("front", {}) or {}
    tot = a.get("totals", {}) or {}
    empty = _num(fr.get("stock_empty", 0))
    rdy = _num(a.get("rdy", tot.get("rdy", 100)))
    return empty, rdy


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


def _hot_provs(api):
    # my provinces that touch land of a faction we are at war with
    wars = set(api.wars or [])
    hot = set()
    for p, pv in api.provs.items():
        if pv.get("owner") != "me":
            continue
        for n in pv.get("nbrs", []):
            if api.owner_name.get(n) in wars:
                hot.add(p)
                break
    return hot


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
    nb = _neighbour_factions(api)
    for o in list(api.offers_in):
        kind = o.get("kind")
        frm = o.get("frm")
        if kind == "pact":
            hrs = o.get("hours")
            short = hrs is not None and hrs <= 120
            if frm not in nb or short:
                api.cmd("accept %d" % o["id"])
            else:
                api.cmd("reject %d" % o["id"])
            continue
        give = o.get("you_give", {}) or {}
        recv = o.get("they_give", {}) or {}
        cheap = give.get("res", 0) <= 150
        pays = any(k != "res" for k in recv)
        if cheap and pays and _can_pay(api, give):
            api.cmd("accept %d" % o["id"])
        else:
            api.cmd("reject %d" % o["id"])

    pt = mem.setdefault("pact_t", {})
    sent = [o.get("to") for o in api.offers_out]
    for f in api.met:
        if f in api.pacts or f in sent or f in nb or f in api.wars:
            continue
        if api.t - pt.get(f, -999) < 480:
            continue
        pt[f] = api.t
        api.cmd("offer %s pact" % f)

    acc = set(api.economy.get("access", []) or [])
    sent_acc = 0
    for f in api.met:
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


def _buy_steel(api, mem):
    if api.stock.get("steel", 0) >= 150 or api.res < 800:
        return
    if api.t - mem.get("steel_t", -999) < 96:
        return
    pw = api.powers or {}
    for f in api.met:
        if f in api.wars:
            continue
        dep = (pw.get(f, {}) or {}).get("deposits", {}) or {}
        if dep.get("steel", 0) > 0:
            mem["steel_t"] = api.t
            api.cmd("offer %s trade 300 res for 60 steel" % f)
            _count(api, "steel_offer")
            return


def _market(api, mem):
    if api.t - mem.get("mkt_t", -999) < 24:
        return
    mkt = api.market or {}
    if not mkt:
        return
    # v21: broke and running a deficit: turn surplus rubber and oil into res
    if api.res < ECON_RESERVE and ((api.budget or {}).get("net", 0) or 0) < 0:
        for good, keep in BAIL_KEEP.items():
            have = api.stock.get(good, 0) or 0
            if have - keep >= 50:
                n = int(min(SELL_LOTS, have - keep))
                if api.cmd("sell %s %d" % (good, n)).startswith("ok"):
                    mem["mkt_t"] = api.t
                    _count(api, "bail_" + good)
                    return
    for good in ("coal", "steel", "oil", "rare", "rubber"):
        if api.stock.get(good, 0) >= BUY_KEEP:
            continue
        m = mkt.get(good)
        if not m or (m.get("stock", 0) or 0) < 60:
            continue
        n = min(BUY_LOTS, int(m.get("stock", 0)))
        price = m.get("buy_price") or m.get("price") or 12
        if api.res - n * price < 800:
            continue
        if api.cmd("buy %s %d" % (good, n)).startswith("ok"):
            mem["mkt_t"] = api.t
            _count(api, "buy_" + good)
            return
    for good in ("oil", "rubber"):
        if api.stock.get(good, 0) >= SELL_ABOVE:
            if api.cmd("sell %s %d" % (good, SELL_LOTS)).startswith("ok"):
                mem["mkt_t"] = api.t
                _count(api, "sell_" + good)
                return


def _research(api):
    tree = api.tree or {}
    disc_busy = any(v.get("status") == "researching" for v in tree.values())
    slots = len(api.research) + (1 if disc_busy else 0)
    if slots >= 2:
        return
    if not disc_busy:
        for d in DISC_ORDER:
            v = tree.get(d)
            if not v or v.get("status") != "open":
                continue
            need = v.get("res_now")
            if need is None:
                need = (v.get("cost") or {}).get("res", 0)
            if api.res >= need + 80:
                r = api.cmd("research %s" % d)
                if r.startswith("ok"):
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
        if api.res < cost.get("res", 0) + 150:
            continue
        ok = True
        for k in cost:
            if k == "res":
                continue
            if api.stock.get(k, 0) < cost[k] + 60:
                ok = False
                break
        if not ok:
            continue
        r = api.cmd("research %s" % line)
        if r.startswith("ok"):
            return


def _economy(api, mem):
    b = api.budget or {}
    if b.get("days_left") is not None:
        return
    if api.res < ECON_RESERVE + 50:
        return
    works = set()
    for w in (api.economy.get("works") or []):
        if len(w) > 1:
            works.add(w[1])
    rich = api.res >= RICH
    spent = 0
    for r in api.economy.get("provs", []) or []:
        if api.res - spent < ECON_RESERVE + 50:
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
        if r.get("can_infra") and r.get("infra", 0) < 3 and (rich or api.res - spent >= 600):
            c = (r.get("infra_cost") or {}).get("res", 0)
            if api.cmd("build P%d" % p).startswith("ok"):
                spent += c
                works.add(p)
                _count(api, "build")


def _depots(api, mem):
    if api.res < DEPOT_MIN_RES or len(api.depots) >= MAX_DEPOTS:
        return
    if api.t - mem.get("depot_t", -999) < 48:
        return
    overloaded = any((d.get("load", 0) or 0) > DEPOT_LOAD for d in api.depots.values())
    if not overloaded and len(api.depots) >= 1 and api.t % 96 != 0:
        return
    border = api.border or {}
    cdist = api.city_dist or {}
    best = None
    bestv = 0
    for p, pv in api.provs.items():
        if p in api.depots or p == api.capital:
            continue
        if p in border:
            continue
        if pv.get("owner") != "me" or not pv.get("supplied"):
            continue
        if not pv.get("city"):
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
    r = api.cmd("depot P%d 1" % best)
    if r.startswith("ok"):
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
    p = exposed[0]
    if api.cmd("depot P%d 0" % p).startswith("ok"):
        _count(api, "depot_closed")


def _refit(api):
    if api.old_units <= 0:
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
    b = api.budget or {}
    net = b.get("net", 0) or 0
    if net >= 0 and api.res >= ECON_RESERVE:
        return
    if api.t - mem.get("shed_t", -999) < 24:
        return
    mem["shed_t"] = api.t
    # v22: shed in proportion to the deficit (about 0.08 res a day per unit)
    if net < 0:
        need = int(min(SHED_MAX, -net / 0.08 + 1))
    else:
        need = SHED_PER_TICK
    hot = _hot_provs(api)
    here = {}
    for u in api.units:
        if _is_land(u):
            here[u["prov"]] = here.get(u["prov"], 0) + 1
    # units above what a province's supply feeds are surplus: shed them first
    allow = {}
    for p, n in here.items():
        pv = api.provs.get(p, {})
        over = n - float(pv.get("holds", 0) or 0)
        if over >= 1:
            allow[p] = int(over)
    cands = []
    for u in api.units:
        if not _is_land(u) or u["type"] == "rec":
            continue
        if u.get("path") or u.get("state") != "ready" or u.get("plan", -1) >= 0:
            continue
        p = u["prov"]
        pv = api.provs.get(p, {})
        if allow.get(p, 0) > 0:
            allow[p] -= 1
            pri = 0
        else:
            if u.get("front") or u.get("expand") or u.get("explore"):
                continue
            if p in hot:
                continue
            if (pv.get("integ", 1) or 0) < 1 or (pv.get("unrest", 0) or 0) >= 0.1:
                continue
            pri = 1
        cands.append((pri, 0 if u.get("old") else 1, u.get("str", 0), u["id"]))
    cands.sort()
    ids = [c[-1] for c in cands[:need]]
    if ids:
        api.cmd("disband %s" % _sel(ids))
        _count(api, "shed", len(ids))


def _mix(api):
    st = api.stock
    if api.neutral_border and len(api.neutral_border) > 0:
        return EXPAND_MIX
    if st.get("steel", 0) >= 250 and st.get("oil", 0) >= 100:
        return HEAVY_MIX
    if api.res >= RICH:
        return HEAVY_MIX
    return BASE_MIX


def _port(api, mem):
    if api.t - mem.get("port_t", -999) < 96 and mem.get("port") in api.provs:
        return mem.get("port")
    best = None
    bestn = 0
    for p, pv in api.provs.items():
        if pv.get("owner") != "me" or not pv.get("city") or not pv.get("supplied"):
            continue
        n = len(pv.get("coast", []) or [])
        if n > bestn:
            best = p
            bestn = n
    mem["port_t"] = api.t
    mem["port"] = best
    return best


def _recruit(api, mem):
    counts = {}
    for u in api.units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    nonrec = sum(v for k, v in counts.items() if k not in ("rec", "shp"))
    total = len(api.units)

    res_left = api.res
    mp_left = api.mp
    stock_left = dict(api.stock)

    def can(typ, reserve):
        c = api.costs.get(typ)
        if not c:
            return False
        if res_left - c[0] < reserve or mp_left < c[1]:
            return False
        uc = api.unit_costs.get(typ, {})
        for k in ("steel", "oil", "rare"):
            if stock_left.get(k, 0) < uc.get(k, 0):
                return False
        return True

    def spend(typ):
        c = api.costs.get(typ)
        uc = api.unit_costs.get(typ, {})
        for k in ("steel", "oil", "rare"):
            stock_left[k] = stock_left.get(k, 0) - uc.get(k, 0)
        return c[0], c[1]

    if counts.get("rec", 0) < 3 and can("rec", 40):
        dr, dm = spend("rec")
        res_left -= dr
        mp_left -= dm
        r = api.cmd("recruit rec P%d" % api.capital)
        counts["rec"] = counts.get("rec", 0) + 1
        if not r.startswith("ok"):
            return

    b = api.budget or {}
    net = b.get("net", 0) or 0
    share = b.get("upkeep_share", 0) or 0
    # v18: a rich treasury may raise units only while net income is not
    # badly negative; otherwise need positive, affordable upkeep.
    econ_ok = (api.res >= RICH and net > -RICH_DEFICIT) or ((net > 0) and share < UPKEEP_LIMIT)
    if not econ_ok:
        _count(api, "recruit_held_upkeep")
        return

    empty, _rdy = _front_stress(api)
    if total >= ARMY_CAP or (empty > 0 and total >= STARVE_CAP):
        _count(api, "recruit_held_supply")
        return

    navy = None
    for k in ("shp",):
        if k in api.costs:
            navy = k
    if navy and counts.get("shp", 0) < MAX_SHIPS and can(navy, 150):
        port = _port(api, mem)
        if port is not None:
            dr, dm = spend(navy)
            res_left -= dr
            mp_left -= dm
            r = api.cmd("recruit %s P%d" % (navy, port))
            if r.startswith("ok"):
                counts[navy] = counts.get(navy, 0) + 1
                _count(api, "recruit_" + navy)
            else:
                _count(api, "recruit_port_refused")

    mix = _mix(api)
    for _ in range(4):
        best = None
        bestv = -1e9
        for typ, share_t in mix:
            if share_t <= 0 or typ not in api.costs:
                continue
            if not can(typ, 60):
                continue
            deficit = share_t * (nonrec + 1) - counts.get(typ, 0)
            if deficit > bestv:
                best = typ
                bestv = deficit
        if best is None or bestv < 0:
            break
        dr, dm = spend(best)
        res_left -= dr
        mp_left -= dm
        r = api.cmd("recruit %s P%d" % (best, api.capital))
        if not r.startswith("ok"):
            _count(api, "recruit_refused")
            break
        counts[best] = counts.get(best, 0) + 1
        nonrec += 1
        total += 1
        _count(api, "recruit_" + best)


def _navy(api, mem):
    if api.t - mem.get("navy_t", -999) < 48:
        return
    mem["navy_t"] = api.t
    ships = [u for u in api.units if u.get("type") == "shp" and not u.get("path")
             and u.get("plan", -1) < 0]
    if not ships:
        return
    best = None
    bestv = 0
    for z, zv in api.sea.items():
        if zv.get("closed") or zv.get("reach") is None:
            continue
        v = 0
        for p in zv.get("coast", []) or []:
            if api.provs.get(p, {}).get("owner") == "enemy":
                v += 1
        if v > bestv:
            best = z
            bestv = v
    if best is None:
        return
    ids = [u["id"] for u in ships if u.get("prov") != best]
    if ids:
        api.cmd("move %s P%d" % (_sel(ids), int(best)))
        _count(api, "navy_sail")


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
        if u.get("type") == "shp" or not _is_land(u):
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

    if api.neutral_border:
        idle = idle_front + idle_rear
        if idle:
            api.cmd("expand %s" % _sel(idle))
    else:
        if idle_front:
            if api.t - mem.get("fmax_t", -999) >= 48:
                mem["fmax_t"] = api.t
                api.cmd("front %s max%d" % (_sel(idle_front), FRONT_MAX))
            else:
                api.cmd("front %s" % _sel(idle_front))
        if idle_rear:
            api.cmd("garrison %s" % _sel(idle_rear))
            _count(api, "garrison_rear", len(idle_rear))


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

    if len(waves) >= MAX_WAVES or api.res < 60:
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
        ("steel", lambda: _buy_steel(api, mem)),
        ("market", lambda: _market(api, mem)),
        ("research", lambda: _research(api)),
        ("economy", lambda: _economy(api, mem)),
        ("depots", lambda: _depots(api, mem)),
        ("retreat", lambda: _retreat(api, mem)),
        ("refit", lambda: _refit(api)),
        ("shed", lambda: _shed(api, mem)),
        ("recruit", lambda: _recruit(api, mem)),
        ("navy", lambda: _navy(api, mem)),
        ("attacks", lambda: _attacks(api, mem)),
        ("orders", lambda: _orders(api, mem)),
    ):
        try:
            fn()
        except Exception:
            _count(api, "err_" + name)
    mem["calls"] = mem.get("calls", 0) + 1
```
