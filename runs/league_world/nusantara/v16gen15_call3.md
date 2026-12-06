The step-in asks for rear reserves to be moved onto the p29 front, so the current file needs changing. I'm adding a reinforcement routine. Every 12 hours it picks the friendly province with the most enemy strength seen across its border and sends up to 150 rested rear units there. Upkeep, shedding, treasury and diplomacy logic are unchanged.

```python
# Nusantara standing orders, v19.
# v19 (step-in, year 1400): reinforce the threatened border with rested rear
# units every 12 h (toward the province with the most enemy strength seen across
# it). Upkeep, shedding, treasury and diplomacy unchanged from v18.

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
MIN_RATIO = 1.6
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
SHED_PER_TICK = 150
SHED_CADENCE = 24
ARMY_FLOOR = 450
CASH_LOW = 400
CASH_KEEP = {"steel": 60, "coal": 40, "oil": 60, "rare": 20, "rubber": 0}
FRONT_MAX = 4
REST_RDY = 35
ARMY_CAP = 4000
STARVE_CAP = 2000
BUY_KEEP = 150
BUY_LOTS = 120
SELL_ABOVE = 5000
SELL_LOTS = 1000
REINF_MAX = 150
REINF_CADENCE = 12
# Offers accepted at the step-in (year 200): oceania pact, hindustan access.
STEP_IN_IDS = (640, 721)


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
        oid = o.get("id")
        kind = o.get("kind")
        frm = o.get("frm")
        if oid in STEP_IN_IDS:
            api.cmd("accept %d" % oid)
            continue
        if kind == "pact":
            hrs = o.get("hours")
            short = hrs is not None and hrs <= 120
            if frm not in nb or short:
                api.cmd("accept %d" % oid)
            else:
                api.cmd("reject %d" % oid)
            continue
        give = o.get("you_give", {}) or {}
        recv = o.get("they_give", {}) or {}
        cheap = give.get("res", 0) <= 150
        pays = any(k != "res" for k in recv)
        free = not give or all((v or 0) <= 0 for v in give.values())
        if cheap and (pays or free) and _can_pay(api, give):
            api.cmd("accept %d" % oid)
        else:
            api.cmd("reject %d" % oid)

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


def _raise_cash(api, mem):
    # Turn surplus strategic stock into res while the purse is short.
    if api.res >= CASH_LOW:
        return
    net = (api.budget or {}).get("net", 0) or 0
    if net >= 0:
        return
    if api.t - mem.get("cash_t", -999) < 12:
        return
    for good, keep in CASH_KEEP.items():
        n = int(api.stock.get(good, 0) - keep)
        if n < 20:
            continue
        if api.cmd("sell %s %d" % (good, n)).startswith("ok"):
            mem["cash_t"] = api.t
            _count(api, "cash_" + good)
            return


def _market(api, mem):
    # Buy short strategic goods (coal first: research needs it), sell big surpluses.
    if api.t - mem.get("mkt_t", -999) < 24:
        return
    mkt = api.market or {}
    if not mkt:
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
    border = api.border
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
    r = api.cmd("depot P%d 1" % best)
    if r.startswith("ok"):
        mem["depot_t"] = api.t
        _count(api, "depot_opened")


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
    # Upkeep is the collapse: disband the weakest land units (rear first, then
    # front) while net is negative, down to a floor of ARMY_FLOOR.
    b = api.budget or {}
    net = b.get("net", 0) or 0
    if net >= 0 and api.res >= ECON_RESERVE:
        return
    if api.t - mem.get("shed_t", -999) < SHED_CADENCE:
        return
    total = len([u for u in api.units if u.get("type") != "shp"])
    excess = total - ARMY_FLOOR
    if excess <= 0:
        return
    mem["shed_t"] = api.t
    committed = set()
    for w in mem.get("waves", {}).values():
        committed.update(w.get("ids", []))
    border = api.border or {}
    rear = []
    front = []
    for u in api.units:
        if not _is_land(u) or u["type"] == "rec":
            continue
        if u["id"] in committed or u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("state") not in ("ready", "shaken"):
            continue
        if u["prov"] in border or u.get("front"):
            front.append(u)
        else:
            rear.append(u)
    rear.sort(key=lambda u: u.get("str", 0))
    front.sort(key=lambda u: u.get("str", 0))
    cands = rear + front
    n = min(SHED_PER_TICK, excess, len(cands))
    if n <= 0:
        return
    ids = [u["id"] for u in cands[:n]]
    api.cmd("disband %s" % _sel(ids))
    _count(api, "shed", len(ids))


def _mix(api):
    st = api.stock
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

    b = api.budget or {}
    net = b.get("net", 0) or 0
    share = b.get("upkeep_share", 0) or 0
    econ_ok = (net > 0 or api.res >= RICH) and share < UPKEEP_LIMIT
    if not econ_ok:
        _count(api, "recruit_held_upkeep")
        return

    if counts.get("rec", 0) < 3 and can("rec", 40):
        dr, dm = spend("rec")
        res_left -= dr
        mp_left -= dm
        r = api.cmd("recruit rec P%d" % api.capital)
        counts["rec"] = counts.get("rec", 0) + 1
        if not r.startswith("ok"):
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


def _reinforce(api, mem):
    # Step-in order: bring rested rear units up to the border province that
    # faces the most enemy strength seen across it.
    if api.t - mem.get("reinf_t", -999) < REINF_CADENCE:
        return
    mem["reinf_t"] = api.t
    tgt = None
    tgt_v = 0
    for p, pv in api.provs.items():
        if pv.get("owner") != "me" or not pv.get("supplied"):
            continue
        v = 0
        for n in pv.get("nbrs", []):
            nv = api.provs.get(n)
            if not nv or nv.get("owner") == "me":
                continue
            info = api.enemy.get(n)
            if info:
                v += info.get("str", 0) or 0
        if v > tgt_v:
            tgt = p
            tgt_v = v
    if tgt is None:
        return
    waves_ids = set()
    for w in mem.get("waves", {}).values():
        waves_ids.update(w.get("ids", []))
    border = api.border or {}
    cand = []
    for u in api.units:
        if not _is_land(u) or u["type"] == "rec":
            continue
        if u["id"] in waves_ids or u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("state") not in ("ready", "shaken"):
            continue
        if u.get("rdy", 0) < 50:
            continue
        if u["prov"] == tgt or u["prov"] in border:
            continue
        pv = api.provs.get(u["prov"], {})
        if pv.get("owner") != "me":
            continue
        cand.append(u)
    cand.sort(key=lambda u: -u.get("str", 0))
    ids = [u["id"] for u in cand[:REINF_MAX]]
    if ids:
        api.cmd("move %s P%d" % (_sel(ids), int(tgt)))
        _count(api, "reinforce", len(ids))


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

    # No expansion: idle units hold the border or garrison our own land.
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
        ("cash", lambda: _raise_cash(api, mem)),
        ("market", lambda: _market(api, mem)),
        ("research", lambda: _research(api)),
        ("economy", lambda: _economy(api, mem)),
        ("depots", lambda: _depots(api, mem)),
        ("refit", lambda: _refit(api)),
        ("shed", lambda: _shed(api, mem)),
        ("recruit", lambda: _recruit(api, mem)),
        ("navy", lambda: _navy(api, mem)),
        ("reinforce", lambda: _reinforce(api, mem)),
        ("attacks", lambda: _attacks(api, mem)),
        ("orders", lambda: _orders(api, mem)),
    ):
        try:
            fn()
        except Exception:
            _count(api, "err_" + name)
    mem["calls"] = mem.get("calls", 0) + 1
```