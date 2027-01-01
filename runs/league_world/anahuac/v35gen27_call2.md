The treasury is at -23 with a net of about -12 a day, and recruiting is already paused, so the bleed is upkeep plus supplies. Oil sits at 4000 and the old sell floor blocked every sale, so the treasury now sells surplus oil, steel and rubber on the open market. Research starts with the nearly free seeped discoveries, roads (0.96) and irrigation (0.87), which add land room and income. While in debt, shedding runs every 12 hours with a cap of 60 units. Border stacks that outnumber the enemy seen next door by 2.5 times are thinned to 40 units per province. Health public is dropped: it costs 0.02 res a day per million people, about 16 res a day here. Everything else is kept.

```python
RESERVE = 20
RECRUIT_MIN_INCOME = 40
UPKEEP_MAX = 0.55
BANK_DAYS_OK = 400
BANK_BIG = 20000
BASE_MIX = {"inf": 0.22, "mtn": 0.05, "grn": 0.09, "mot": 0.08, "art": 0.11,
            "atg": 0.05, "eng": 0.05, "arm": 0.12, "cav": 0.02, "mec": 0.07,
            "rkt": 0.05, "hvt": 0.06}
RESEARCH = ["farming", "conscription", "industry", "art.weapons", "inf.weapons",
            "arm.weapons", "logistics", "mining", "medicine", "inf.protection",
            "rkt.weapons", "atg.weapons", "drill", "discipline", "staffwork",
            "fieldworks", "mot.weapons", "arm.protection", "drilling", "refining",
            "inf.mobility", "mec.protection", "art.protection"]
DISC_ORDER = ["roads", "irrigation", "iron_working", "horse_riding", "masonry",
              "siege_engines", "galleys", "crop_rotation", "stirrup", "pikes_crossbows",
              "hillmen", "castles", "sailing", "trebuchet", "gunpowder", "matchlock",
              "banking", "vaccination", "navigation", "ships_of_the_line", "public_schooling",
              "grenadiers", "dragoons", "steam_power", "railways", "sanitation", "rifling",
              "steel_guns", "field_engineering", "fertiliser", "ironclads", "combustion",
              "machine_guns", "flight", "tanks", "heavy_artillery", "anti_tank_guns",
              "bombers", "submarines", "dreadnoughts", "mechanisation", "heavy_armour",
              "rocket_artillery", "assault_rifles", "antibiotics", "green_revolution",
              "jet_engines", "carriers", "rocketry", "satellites", "ballistic_missiles",
              "guided_weapons", "composite_armour", "contraception"]
EXPAND_TYPES = ("inf", "mtn", "grn", "mot", "mil", "mec", "cav")
WT = {"art": 2.0, "rkt": 2.0, "arm": 1.5, "hvt": 1.8, "eng": 1.2, "atg": 1.2, "grn": 1.2}
FORT_MULT = 1.25
MAX_PLANS = 6
PLAN_HOURS = 16
MIN_RATIO = 2.0
LAUNCH_RATIO = 1.6
MIN_PM = 0.4
MIN_ATTACK_STR = 60
SAVE_DAYS = 12
SAVE_MIN = 400
DEV_CAP = 6
DEPOT_MAX = 6
MARKET_FLOOR = [("oil", 1500), ("steel", 500), ("rubber", 300)]
MARKET_LOT = 200
SURPLUS_FLOOR = {"oil": 2000, "steel": 2000, "rubber": 1500, "coal": 3000}
POLICY_WANT = {"family": "equality"}
EXPAND_FULL_UNTIL = 8000
REPEAT_LAUNCH_MAX = 3
REPEAT_COOL = 480
SHED_FLOOR = 150
SHED_MAX = 60
THIN_KEEP = 40
THIN_PER_PROV = 20
THIN_MAX = 60
THIN_RATIO = 2.5


def _ids_str(ids):
    return ",".join(str(i) for i in ids)


def _unit_cost(uc):
    if not uc:
        return None
    return {"res": uc.get("res", 0), "mp": uc.get("mp", 0), "steel": uc.get("steel", 0),
            "oil": uc.get("oil", 0), "rare": uc.get("rare", 0)}


def _cost_ok(stock, cost, reserve):
    if not isinstance(cost, dict):
        return False
    for k, v in cost.items():
        need = v + (reserve if k == "res" else 0)
        if stock.get(k, 0) < need:
            return False
    return True


def _spend(stock, cost):
    for k, v in cost.items():
        stock[k] = stock.get(k, 0) - v


def _res_need(info):
    c = info.get("cost") if isinstance(info, dict) else None
    need = c.get("res", 0) if isinstance(c, dict) else 0
    rn = info.get("res_now") if isinstance(info, dict) else None
    if isinstance(rn, dict):
        rn = rn.get("res", 0)
    if isinstance(rn, (int, float)) and rn > need:
        need = rn
    return need


def _pacted(api, q):
    owner = (api.owner_name or {}).get(q)
    if owner is None:
        return False
    return owner in (api.pacts or {}) or owner == api.me


def _is_land(u):
    return (u.get("dom", 0) or 0) == 0 and not u.get("at_sea")


def _mix(stock):
    m = dict(BASE_MIX)
    if stock.get("rare", 0) > 200:
        m["hvt"] = m.get("hvt", 0) + 0.04
        m["rkt"] = m.get("rkt", 0) + 0.03
    if stock.get("steel", 0) > 200:
        m["arm"] = m.get("arm", 0) + 0.06
        m["hvt"] = m.get("hvt", 0) + 0.02
    if stock.get("oil", 0) > 200:
        m["mot"] = m.get("mot", 0) + 0.04
        m["arm"] = m.get("arm", 0) + 0.02
    s = sum(m.values())
    return {k: v / s for k, v in m.items()}


def _accept_offers(api, stock):
    for o in (api.offers_in or []):
        try:
            oid = int(o["id"])
            if o.get("kind") == "pact":
                api.cmd("accept %d" % oid)
                continue
            if o.get("kind") == "trade":
                give = o.get("they_give", {}) or {}
                pay = o.get("you_give", {}) or {}
                if not give or not pay:
                    continue
                if (give.get("res", 0) or 0) <= 0:
                    if set(pay.keys()) <= {"steel", "rare"} and \
                            (stock.get("steel", 0) > 400 or stock.get("rare", 0) > 400):
                        if set(give.keys()) <= {"oil", "steel"} and stock.get("oil", 0) < 150:
                            api.cmd("accept %d" % oid)
                    continue
                ok = set(pay.keys()) <= set(SURPLUS_FLOOR.keys())
                if ok:
                    for k, v in pay.items():
                        if stock.get(k, 0) - v < SURPLUS_FLOOR.get(k, 0):
                            ok = False
                            break
                if ok:
                    api.cmd("accept %d" % oid)
                    api.count("sold_accept")
        except Exception:
            pass


def _market_sell(api, stock, mem):
    # Surplus strategic stock goes to the open market for res: it is the
    # quickest way out of debt. Lots are sold until each good reaches its floor.
    if api.t - mem.get("msell_t", -99) < 12:
        return
    if stock.get("res", 0) > 1500:
        return
    for good, floor in MARKET_FLOOR:
        have = stock.get(good, 0) or 0
        n = int(min(MARKET_LOT, have - floor))
        if n < 50:
            continue
        r = api.cmd("sell %s %d" % (good, n))
        if str(r).startswith("ok"):
            stock[good] = have - n
            stock["res"] = stock.get("res", 0) + 8.0 * n
            mem["msell_t"] = api.t
            api.count("market_sell")
            return


def _policy(api, mem):
    if api.t - mem.get("pol_t", -999) < 24:
        return
    people = api.people or {}
    can = people.get("can_choose") or {}
    pols = people.get("policies") or {}
    tried = mem.setdefault("pol_tried", {})
    for area, choice in POLICY_WANT.items():
        if pols.get(area) == choice:
            continue
        if choice not in (can.get(area) or []):
            continue
        if tried.get(area + choice, -999) > api.t - 240:
            continue
        tried[area + choice] = api.t
        r = api.cmd("policy %s %s" % (area, choice))
        api.count("policy_set" if str(r).startswith("ok") else "policy_refused")
        mem["pol_t"] = api.t
        return


def _plan_save(api, mem):
    mem["save"] = 0
    rs = api.research or []
    if any("." not in r[0] for r in rs):
        return
    tree = api.tree or {}
    inc = max(float(api.income or 0), 1.0)
    for d in DISC_ORDER:
        info = tree.get(d)
        if not info or info.get("status") != "open":
            continue
        need = _res_need(info)
        if need <= max(SAVE_MIN, SAVE_DAYS * inc):
            mem["save"] = need
        return


def _economy(api, stock, mem):
    if float(api.income or 0) < 0:
        return
    eco = api.economy or {}
    if len(eco.get("works") or []) >= 8:
        return
    rows = eco.get("provs") or []
    res = stock.get("res", 0)
    save = mem.get("save", 0)
    n = 0
    for r in rows:
        if n >= 3:
            break
        try:
            dev = r.get("dev", 0) or 0
            room = r.get("room", 0) or 0
            if r.get("can_dev") and dev + 1 <= room and dev < DEV_CAP:
                c = r.get("dev_cost") or {}
                if res - c.get("res", 0) >= RESERVE + save + 60:
                    if str(api.cmd("develop P%d" % r["prov"])).startswith("ok"):
                        res -= c.get("res", 0)
                        _spend(stock, c)
                        api.count("develop")
                        n += 1
                        continue
            if r.get("can_infra") and (r.get("infra", 0) or 0) < 2 and dev >= 2:
                c = r.get("infra_cost") or {}
                if res - c.get("res", 0) >= RESERVE + save + 100 and \
                        stock.get("steel", 0) >= c.get("steel", 0) + 10:
                    if str(api.cmd("build P%d" % r["prov"])).startswith("ok"):
                        res -= c.get("res", 0)
                        _spend(stock, c)
                        api.count("build")
                        n += 1
        except Exception:
            continue


def _research(api, stock, mem):
    rs = api.research or []
    active = [r[0] for r in rs]
    disc_active = any("." not in a for a in active)
    tree = api.tree or {}
    open_disc = None
    for d in DISC_ORDER:
        info = tree.get(d)
        if info and info.get("status") == "open":
            open_disc = d
            break
    if not disc_active and open_disc is not None and len(active) < 2:
        info = tree.get(open_disc) or {}
        need = _res_need(info)
        if stock.get("res", 0) >= need + RESERVE:
            r = api.cmd("research %s" % open_disc)
            if str(r).startswith("ok"):
                _spend(stock, {"res": need})
                active.append(open_disc)
                disc_active = True
                api.count("discovery_started")
    ups = sum(1 for a in active if "." in a)
    allowed_ups = 1 if open_disc is not None else 2
    pending = open_disc is not None and not disc_active and mem.get("save", 0) > 0
    max_active = 1 if pending else 2
    tech = api.tech or {}
    for line in RESEARCH:
        if len(active) >= max_active or ups >= allowed_ups:
            break
        if line in active:
            continue
        info = tech.get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost")
        if not _cost_ok(stock, cost, RESERVE + mem.get("save", 0) + 20):
            continue
        r = api.cmd("research %s" % line)
        if str(r).startswith("ok"):
            _spend(stock, cost)
            active.append(line)
            ups += 1


def _recruit(api, stock, units, mem):
    if float(api.income or 0) < RECRUIT_MIN_INCOME:
        api.count("recruit_paused")
        return
    bud = api.budget or {}
    share = bud.get("upkeep_share", 0) or 0
    net_after = bud.get("net_after_training")
    bank = float(stock.get("res", 0) or 0)
    if net_after is not None and net_after < 0:
        bank_ok = bank >= BANK_DAYS_OK * (-net_after)
        paused = not bank_ok
    else:
        paused = share > UPKEEP_MAX and bank < BANK_BIG
    if paused:
        api.count("recruit_upkeep_paused")
        return
    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    mix = _mix(stock)
    total = len(units) + 1
    uc_all = api.unit_costs or {}
    reserve = RESERVE + mem.get("save", 0)
    for _ in range(12):
        cands = []
        if counts.get("rec", 0) < 2 and api.t < 480 and "rec" in uc_all:
            cands.append((1e9, "rec"))
        for t, share_t in mix.items():
            if t not in uc_all:
                continue
            cands.append((share_t * total - counts.get(t, 0), t))
        if not cands and "inf" in uc_all:
            cands.append((0, "inf"))
        cands.sort(reverse=True)
        picked = None
        for _, t in cands:
            cost = _unit_cost(uc_all.get(t))
            if _cost_ok(stock, cost, reserve):
                picked = (t, cost)
                break
        if picked is None:
            break
        t, cost = picked
        r = api.cmd("recruit %s 1 P%d" % (t, api.capital))
        if not str(r).startswith("ok"):
            break
        _spend(stock, cost)
        counts[t] = counts.get(t, 0) + 1
        total += 1


def _shed(api, mem, units):
    # Upkeep is what empties the treasury: while the daily net (after supplies)
    # is negative, send idle rear units home, farthest first. In debt this runs
    # every 12 hours instead of every 24.
    bank = float(api.stock.get("res", 0) or 0)
    gap = 12 if bank < 0 else 24
    if api.t - mem.get("shed_t", -999) < gap:
        return
    bud = api.budget or {}
    net = float(bud.get("net", 0) or 0) - float(bud.get("supply_cost", 0) or 0)
    if net >= 0:
        return
    if bank > BANK_BIG:
        return
    need = -net
    upk = bud.get("upkeep_per_unit") or {}
    provs = api.provs or {}
    border = api.border or {}
    land_n = sum(1 for u in units if _is_land(u))
    room = land_n - SHED_FLOOR
    if room <= 0:
        return
    cands = []
    for u in units:
        if not _is_land(u) or u.get("type") == "rec":
            continue
        if u.get("front") or u.get("expand") or u.get("garrison") or u.get("explore"):
            continue
        if u.get("path") or u.get("fighting"):
            continue
        if u.get("state") not in ("ready", "defending", "digging", "shaken"):
            continue
        if (u.get("plan", -1) or -1) >= 0:
            continue
        p = u.get("prov")
        if p in border:
            continue
        pr = provs.get(p) or {}
        if pr.get("owner") != "me":
            continue
        cands.append((pr.get("cap_dist", 0) or 0, u))
    cands.sort(key=lambda x: -x[0])
    ids = []
    saved = 0.0
    for d, u in cands:
        if saved >= need or len(ids) >= min(SHED_MAX, room):
            break
        ids.append(u["id"])
        saved += float(upk.get(u["type"], 0.05) or 0.05)
    if ids:
        r = api.cmd("disband %s" % _ids_str(ids))
        if str(r).startswith("ok"):
            mem["shed_t"] = api.t
            api.count("shed", len(ids))


def _thin_front(api, mem, units):
    # Border stacks far larger than the enemy seen next door are thinned, weakest
    # first, while the realm is in deficit. Each border province keeps THIN_KEEP.
    if api.t - mem.get("thin_t", -99) < 24:
        return
    bud = api.budget or {}
    net = float(bud.get("net", 0) or 0) - float(bud.get("supply_cost", 0) or 0)
    if net >= 0 or float(api.stock.get("res", 0) or 0) > 1000:
        return
    border = api.border or {}
    enemy = api.enemy or {}
    provs = api.provs or {}
    by_p = {}
    for u in units:
        if not _is_land(u) or u.get("type") == "rec" or not u.get("front"):
            continue
        if u.get("path") or u.get("fighting"):
            continue
        if u.get("state") not in ("ready", "defending", "digging", "shaken"):
            continue
        if (u.get("plan", -1) or -1) >= 0:
            continue
        by_p.setdefault(u.get("prov"), []).append(u)
    ids = []
    for p in border:
        grp = by_p.get(p, [])
        if len(grp) <= THIN_KEEP:
            continue
        pr = provs.get(p) or {}
        seen = 0.0
        for x in pr.get("nbrs", []) or []:
            q = _nb(x)
            if q is None:
                continue
            e = enemy.get(q)
            if e:
                seen += float(e.get("str", 0) or 0)
        ours = sum(float(u.get("str", 0) or 0) for u in grp)
        if ours < THIN_RATIO * seen + 300:
            continue
        grp.sort(key=lambda u: float(u.get("str", 0) or 0))
        k = min(THIN_PER_PROV, len(grp) - THIN_KEEP)
        ids.extend(u["id"] for u in grp[:k])
        if len(ids) >= THIN_MAX:
            break
    ids = ids[:THIN_MAX]
    if ids:
        r = api.cmd("disband %s" % _ids_str(ids))
        if str(r).startswith("ok"):
            mem["thin_t"] = api.t
            api.count("thin", len(ids))


def _micro(api, mem):
    neutral = api.neutral_border or []
    land = [u for u in api.units if _is_land(u)]
    nonrec = [u for u in land if u["type"] != "rec"]
    expand_n = sum(1 for u in land if u.get("expand"))
    if neutral and api.t < EXPAND_FULL_UNTIL:
        cap = max(3, int(len(nonrec) * 0.6))
    else:
        cap = max(2, len(nonrec) // 4)
    done = mem.setdefault("fortified", [])
    if len(done) > 400:
        del done[:200]
    border = api.border or {}
    for u in land:
        if u.get("path") or u.get("fighting") or u.get("front") or u.get("expand") or u.get("explore"):
            continue
        p = u.get("plan", -1)
        if p is None:
            p = -1
        if p >= 0:
            continue
        if u.get("state") in ("routing", "digging", "refitting"):
            continue
        if u.get("str", 0) < 25:
            continue
        if u["type"] == "rec":
            api.cmd("explore %d" % u["id"])
            continue
        if u["type"] == "eng" and u["prov"] in border:
            if u["id"] not in done:
                r = api.cmd("fortify %d" % u["id"])
                if str(r).startswith("ok"):
                    done.append(u["id"])
            continue
        if u["prov"] in border and u.get("str", 0) >= 60 and u["id"] not in done:
            r = api.cmd("fortify %d" % u["id"])
            if str(r).startswith("ok"):
                done.append(u["id"])
                continue
        if neutral and expand_n < cap and u["type"] in EXPAND_TYPES:
            r = api.cmd("expand %d" % u["id"])
            if str(r).startswith("ok"):
                expand_n += 1
                continue
        api.cmd("front %d" % u["id"])


def _nb(x):
    try:
        return int(x)
    except Exception:
        try:
            return int(str(x).replace("~", "").replace("P", ""))
        except Exception:
            return None


def _depot(api, mem):
    if api.t < 72 or api.t - mem.get("depot_t", -99) < 48:
        return
    deps = api.depots or {}
    if len(deps) >= DEPOT_MAX:
        return
    cap = api.capital
    capd = deps.get(cap) or deps.get(str(cap)) or {}
    if (capd.get("load", 0) or 0) <= 30:
        return
    if (api.stock or {}).get("res", 0) < RESERVE + 300:
        return
    provs = api.provs or {}
    dist = {cap: 0}
    frontier = [cap]
    while frontier:
        nxt = []
        for p in frontier:
            if dist[p] >= 6:
                continue
            pr = provs.get(p)
            if not pr:
                continue
            for x in pr.get("nbrs", []) or []:
                q = _nb(x)
                if q is None or q in dist:
                    continue
                dist[q] = dist[p] + 1
                nxt.append(q)
        frontier = nxt
    border = api.border or {}
    best = None
    for pid, d in dist.items():
        if d < 2 or d > 6:
            continue
        pr = provs.get(pid)
        if not pr or pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if pid in border or pid in deps or str(pid) in deps or pr.get("harsh"):
            continue
        exposed = False
        for x in pr.get("nbrs", []) or []:
            q = _nb(x)
            if q is None:
                continue
            nq = provs.get(q, {}) or {}
            if nq.get("owner") == "enemy":
                exposed = True
                break
        if exposed:
            continue
        score = (2.0 if pr.get("city") else 0.0) - abs(d - 3) * 0.5
        if best is None or score > best[0]:
            best = (score, pid)
    if best is None:
        return
    r = api.cmd("depot P%d" % best[1])
    if str(r).startswith("ok"):
        mem["depot_t"] = api.t
        if (capd.get("weight", 1) or 1) < 2:
            api.cmd("depot P%d 2" % cap)


def _model_p(api, units, pr_q, es):
    m = api.model
    if not m or "w" not in m:
        return None
    try:
        n = float(len(units))
        dfn = [1.0, 1.25, 1.5, 2.0][min(3, int(pr_q.get("elev", 0) or 0))]
        ratio = (sum(u.get("str", 0) for u in units) + 1.0) / (es + 1.0)
        x = [math.log(ratio), dfn, float(pr_q.get("fort", 0) or 0),
             1.0 if pr_q.get("city") else 0.0,
             max(u.get("bonus", 0) for u in units) / 100.0,
             sum(u.get("rdy", 50) for u in units) / (100.0 * n),
             sum(1 for u in units if u["type"] in ("art", "eng", "arm")) / n,
             1.0]
        z = m["b"]
        for i in range(len(x)):
            z += m["w"][i] * (x[i] - m["mean"][i]) / m["std"][i]
        z = max(-30.0, min(30.0, z))
        return 1.0 / (1.0 + math.exp(-z))
    except Exception:
        return None


def _strength_w(units):
    return sum(u.get("str", 0) * WT.get(u["type"], 1.0) for u in units)


def _launch_ok(api, q, units):
    e = (api.enemy or {}).get(q)
    if not e or e.get("n", 0) <= 0:
        return True
    es = e.get("str", 0) or 1.0
    fort = int((api.provs.get(q, {}) or {}).get("fort", 0) or 0)
    eff = es * (FORT_MULT ** fort)
    return _strength_w(units) / (eff + 1.0) >= LAUNCH_RATIO


def _attack(api, mem, by_prov):
    t = api.t
    plans = mem.setdefault("plans", {})
    cool = mem.setdefault("cool", {})
    launches = mem.setdefault("launches", {})
    for q in list(plans.keys()):
        if t - plans[q] >= PLAN_HOURS:
            ids = [u["id"] for u in api.units if u.get("plan", -1) == q and _is_land(u)]
            units = [u for u in api.units if u.get("plan", -1) == q and _is_land(u)]
            if ids:
                if _launch_ok(api, q, units):
                    api.cmd("move %s P%d" % (_ids_str(ids), q))
                    n_l = launches.get(str(q), 0) + 1
                    launches[str(q)] = n_l
                    if n_l >= REPEAT_LAUNCH_MAX:
                        cool[q] = t + REPEAT_COOL
                        api.count("repeat_assault_held")
                else:
                    api.cmd("hold %s" % _ids_str(ids))
                    cool[q] = t + 24
                    api.count("launch_cancelled")
            del plans[q]
    if len(plans) >= MAX_PLANS:
        return
    enemy = api.enemy or {}
    provs = api.provs
    best = None
    for p in list(api.border.keys()):
        pr = provs.get(p)
        if not pr:
            continue
        ours = []
        for u in by_prov.get(p, []):
            if not _is_land(u):
                continue
            pl = u.get("plan", -1)
            if pl is None:
                pl = -1
            if u.get("path") or u.get("fighting") or pl >= 0:
                continue
            if u.get("state") not in ("ready", "defending") or u.get("str", 0) < MIN_ATTACK_STR or u.get("rdy", 0) < 60:
                continue
            ours.append(u)
        if not ours:
            continue
        os_ = _strength_w(ours)
        if os_ < 120:
            continue
        for q in pr.get("nbrs", []):
            if q in plans or cool.get(q, -1) > t:
                continue
            if _pacted(api, q):
                continue
            e = enemy.get(q)
            if not e or e.get("n", 0) <= 0:
                continue
            es = e.get("str", 0) or 0
            if es <= 0:
                es = 1.0
            pq = provs.get(q, {}) or {}
            fort = int(pq.get("fort", 0) or 0)
            eff = es * (FORT_MULT ** fort)
            ratio = os_ / (eff + 1.0)
            if ratio < MIN_RATIO:
                continue
            pm = _model_p(api, ours, pq, es)
            if pm is not None and pm < MIN_PM:
                continue
            score = (pm if pm is not None else min(1.0, ratio / 3.0))
            score -= 0.1 * fort
            if q in set((api.enemy_capitals or {}).values()):
                score += 1.0
            if best is None or score > best[0]:
                best = (score, p, q, ours)
    if best is None:
        return
    _, p, q, ours = best
    r = api.cmd("prepare %s P%d" % (_ids_str([u["id"] for u in ours]), q))
    if str(r).startswith("ok"):
        plans[q] = t
    else:
        cool[q] = t + 24
        api.count("prepare_refused")


def _refit(api, stock, mem):
    if api.t - mem.get("refit_t", -99) < 12:
        return
    if (getattr(api, "old_units", 0) or 0) <= 0:
        return
    rc = api.refit_cost or {}
    provs = api.provs or {}
    picked = []
    for u in api.units:
        if not u.get("old"):
            continue
        if not u.get("can_refit"):
            continue
        if not _is_land(u):
            continue
        if u.get("path") or u.get("fighting") or u.get("state") not in ("ready", "defending"):
            continue
        pr = provs.get(u["prov"], {}) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if u.get("str", 0) < 50:
            continue
        cost = rc.get(u["type"])
        if not cost:
            continue
        if not _cost_ok(stock, cost, RESERVE + 60 + mem.get("save", 0)):
            continue
        _spend(stock, cost)
        picked.append(u["id"])
        if len(picked) >= 40:
            break
    if picked:
        r = api.cmd("refit %s" % _ids_str(picked))
        if str(r).startswith("ok"):
            mem["refit_t"] = api.t


def tick(api):
    mem = api.mem
    stock = dict(api.stock)
    stock["mp"] = api.mp
    by_prov = {}
    for u in api.units:
        by_prov.setdefault(u["prov"], []).append(u)
    for fn in (
        lambda: _accept_offers(api, stock),
        lambda: _market_sell(api, stock, mem),
        lambda: _policy(api, mem),
        lambda: _plan_save(api, mem),
        lambda: _economy(api, stock, mem),
        lambda: _research(api, stock, mem),
        lambda: _shed(api, mem, api.units),
        lambda: _thin_front(api, mem, api.units),
        lambda: _recruit(api, stock, api.units, mem),
        lambda: _micro(api, mem),
        lambda: _attack(api, mem, by_prov),
        lambda: _refit(api, stock, mem),
        lambda: _depot(api, mem),
    ):
        try:
            fn()
        except Exception:
            pass
    mem["calls"] = mem.get("calls", 0) + 1
```
