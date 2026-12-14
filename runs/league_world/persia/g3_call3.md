Reasoning: The step-in asks us to stop the offensive build-up and secure the treasury before any further attacks. The treasury is large (about 220k res), so the real risk is depots falling. I halt new recruitment and new assaults (the existing front order keeps defending and refit keeps running). I also rebuild depots faster: a higher target of 12, quicker placement while we have fewer than 8, and each new depot is still placed on the land furthest from enemy land. Expansion into free land, research, economy, diplomacy and the upkeep guards are unchanged. The call-home watch is left as it is, since it does nothing once no calls remain.

```python
RES_RESERVE = 60
DISC_RESERVE = 120
PREP_TICKS = 12
P_MIN = 0.6
MIN_READY = 60
EXPAND_SHARE = 0.5
REFIT_MIN_READY = 50
REFIT_PER_TICK = 20
MIN_WAVE = 4
MIN_INCOME = 15
UNIT_BASE = 40
UNIT_PER_INCOME = 6
MAX_UPKEEP_SHARE = 0.45
MIN_DAYS_LEFT = 150
DEPOTS_WANTED = 12
DEPOT_MIN_COUNT = 8
DEPOT_COST_HOLD = 200
DEPOT_MIN_DIST = 3
GARRISON_MAX = 4
SELL_KEEP = {"steel": 60, "oil": 80}
BROKE_DAYS = 60
DISBAND_PER_TICK = 40
# Step-in of year 1800: no new offensive build-up or assaults until depots are rebuilt.
HALT_OFFENSIVE = True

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


def _diplomacy(api):
    # Accept only dated pacts: open-ended pacts froze the land last war.
    for o in list(api.offers_in or []):
        if o.get("kind") == "pact" and o.get("hours"):
            api.cmd("accept %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])


def _sell(api):
    # The purse is nearly empty and land yields nothing yet: turn idle
    # strategic stock into res on the open market.
    if not api.met or not api.market:
        return
    st = api.stock
    for good, keep in SELL_KEEP.items():
        n = int(st.get(good, 0) - keep)
        if n >= 20 and good in api.market:
            api.cmd("sell %s %d" % (good, n))


def _disband(api):
    # If the purse keeps falling, send rear units home to stop their upkeep.
    b = api.budget or {}
    net = b.get("net", 0) or 0
    days = b.get("days_left")
    if net >= 0:
        return
    if days is not None and days > BROKE_DAYS:
        return
    per = b.get("upkeep_per_unit") or {}
    deficit = -net
    border = api.border or {}
    chosen = []
    saved = 0.0
    for u in api.units:
        if saved >= deficit or len(chosen) >= DISBAND_PER_TICK:
            break
        if u.get("path") or u.get("front") or u.get("expand") or u.get("explore"):
            continue
        if u.get("garrison") or u.get("prov") in border or u.get("state") != "ready":
            continue
        if u.get("type") == "rec":
            continue
        chosen.append(u)
        saved += per.get(u["type"], 0.05) or 0.05
    if chosen:
        api.cmd("disband " + _ids(chosen))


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


def _economy(api):
    eco = api.economy or {}
    works = eco.get("works") or []
    if len(works) >= 3 or api.res < 400:
        return
    started = 0
    for r in eco.get("provs") or []:
        if started >= 2:
            break
        if r.get("can_dev") and r.get("dev", 0) + 1 <= r.get("room", 0):
            if api.cmd("develop P%d" % r["prov"]).startswith("ok"):
                started += 1
        elif r.get("can_infra") and r.get("infra", 0) < 1 and r.get("dev", 0) >= 2:
            if api.cmd("build P%d" % r["prov"]).startswith("ok"):
                started += 1


def _policy(api):
    pp = api.people or {}
    pol = pp.get("policies", {}) or {}
    can = pp.get("can_choose", {}) or {}
    if pol.get("health") != "public" and "public" in (can.get("health") or []):
        if api.cmd("policy health public").startswith("ok"):
            api.count("policy_health")


def _depot(api):
    # Survival first: the war is lost when the last depot falls, so the
    # treasury must sit in several depots well away from enemy land.
    depots = api.depots or {}
    n = len(depots)
    gap = 24 if n < DEPOT_MIN_COUNT else 96
    if api.t - api.mem.get("depot_t", -999) < gap:
        return
    if n >= DEPOTS_WANTED or api.res < DEPOT_COST_HOLD:
        return
    cd = api.city_dist or {}
    cands = []
    for p, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if p in depots or p == api.capital:
            continue
        d = cd.get(p)
        if d is not None and d < DEPOT_MIN_DIST:
            continue
        city = 0 if pr.get("city") else 1
        # prefer land with no enemy in sight, then the farthest from it
        cands.append((0 if d is None else 1, -(d or 0), city, p))
    if not cands:
        return
    api.mem["depot_t"] = api.t
    api.cmd("depot P%d 1" % sorted(cands)[0][3])


def _watch_depots(api):
    # Only one depot left: the whole faction now rests on it. Ask for help once.
    n = len(api.depots or {})
    if n <= 1 and api.calls_left > 0 and api.t - api.mem.get("call_t", -999) > 240:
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
    if HALT_OFFENSIVE:
        # Step-in of year 1800: no new build-up while depots are rebuilt.
        api.count("recruit_halted")
        return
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
    # Hold back the cost of a depot while we have too few of them.
    hold = DEPOT_COST_HOLD if len(api.depots or {}) < DEPOT_MIN_COUNT else 0
    if hold and api.t - api.mem.get("depot_t", -999) >= 48:
        api.count("recruit_held_depot")
    if cnt.get("rec", 0) < 2 and _affordable(api, "rec", hold):
        r = api.cmd("recruit rec P%d" % api.capital)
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
        r = api.cmd("recruit %s P%d" % (best, api.capital))
        if not r.startswith("ok"):
            break
        cnt[best] = cnt.get(best, 0) + 1
        total += 1


def _assign(api):
    units = api.units
    total = len(units)
    n_exp = sum(1 for u in units if u.get("expand"))
    n_gar = sum(1 for u in units if u.get("garrison"))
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
              or n_exp >= EXPAND_SHARE * total):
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
    if fort == 0:
        return 3.0, 0
    if fort == 1:
        return 4.0, 0
    if fort == 2:
        return 5.0, 1
    return 6.5, 2


def _attack(api):
    if HALT_OFFENSIVE:
        # Step-in of year 1800: no new assaults or preparations.
        api.count("attack_halted")
        return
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
        _sell(api)
    except Exception:
        pass
    try:
        _disband(api)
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
