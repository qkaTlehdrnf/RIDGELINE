The step-in names two problems: revolts in our own provinces that are rising (unrest), and supply cuts to P1750, P1826 and P1828. The current file never issues `garrison`, and it sends every unit to the front, so unrest is never answered and cut provinces stay cut.

The new file does three things. (1) Every 12 hours it garrisons idle interior units, one per restless province (unrest 0.2 or more) plus a small reserve, drawing only units that have no front, expand or explore order, so the 533-unit front stays defended. (2) Every day it connects each cut province by road to the nearest supplied province of ours; roads are already known and cheap against our 747k res. (3) Garrisoned units are kept out of the front, attack and expand orders. Diplomacy, research, economy and depots are unchanged.

```python
PRIO = ["farming", "inf.weapons", "inf.protection", "medicine", "mining", "logistics",
        "discipline", "art.weapons", "arm.weapons", "fieldworks", "drill", "conscription",
        "industry", "staffwork", "drilling", "refining", "arm.protection", "inf.mobility",
        "mot.mobility", "eng.protection", "art.protection", "mtn.protection",
        "mec.weapons", "hvt.weapons"]

DISC = ["iron_working", "horse_riding", "masonry", "roads", "siege_engines", "galleys",
        "crop_rotation", "stirrup", "pikes_crossbows", "banking", "castles", "trebuchet",
        "sailing", "hillmen", "gunpowder", "matchlock", "steam_power", "rifling",
        "grenadiers", "dragoons", "steel_guns", "field_engineering", "railways",
        "combustion", "machine_guns", "tanks", "flight", "heavy_artillery",
        "mechanisation", "anti_tank_guns", "assault_rifles", "heavy_armour",
        "rocket_artillery", "jet_engines", "navigation", "ships_of_the_line", "ironclads",
        "bombers", "submarines", "dreadnoughts", "carriers", "composite_armour",
        "rocketry", "satellites", "ballistic_missiles", "guided_weapons"]

SHARE = {"inf": 0.26, "mil": 0.03, "cav": 0.03, "mtn": 0.05, "art": 0.12, "eng": 0.04,
         "grn": 0.07, "mot": 0.05, "arm": 0.09, "atg": 0.03, "mec": 0.05, "hvt": 0.04,
         "rkt": 0.03}
ARMOUR = ("arm", "hvt", "mec")
EXPAND_OK = ("inf", "mil", "mtn", "grn", "mot", "cav", "mec")
STRAT = ("steel", "oil", "rare")


def bud(api):
    b = getattr(api, "budget", None)
    return b if isinstance(b, dict) else {}


def reserve_of(api):
    b = bud(api)
    up = (b.get("upkeep_units", 0) or 0) + (b.get("upkeep_works", 0) or 0)
    return max(3000.0, 20.0 * up)


def res_need(d):
    v = d.get("res_now")
    if v is None:
        v = (d.get("cost") or {}).get("res", 0)
    return v or 0


def ids(lst):
    return ",".join(str(u["id"]) for u in lst)


def idlist(lst):
    return ",".join(str(i) for i in lst)


def active_pacts(api):
    out = set()
    for f, p in (api.pacts or {}).items():
        if not isinstance(p, dict) or p.get("broken_by"):
            continue
        ends = p.get("ends")
        if ends is not None and ends <= api.t:
            continue
        out.add(f)
    return out


def diplomacy(api):
    if api.t - api.mem.get("dip_t", -99) < 6:
        return
    api.mem["dip_t"] = api.t
    pacts = active_pacts(api)
    for o in list(api.offers_in or []):
        if o.get("kind") == "pact" and o.get("frm") not in pacts:
            r = api.cmd("accept %s" % o.get("id"))
            if r.startswith("ok"):
                pacts.add(o.get("frm"))
    if api.t - api.mem.get("pact_t", -99) < 72:
        return
    api.mem["pact_t"] = api.t
    pending = set(o.get("to") for o in (api.offers_out or []))
    border_with = set((api.fronts or {}).keys())
    sent = 0
    for f in (api.met or []):
        if sent >= 6:
            break
        if f == api.me or f in pacts or f in pending or f in border_with:
            continue
        r = api.cmd("offer %s pact" % f)
        if r.startswith("ok"):
            sent += 1
            api.count("pact_offered")


def trade(api):
    if api.t - api.mem.get("trade_t", -99) < 24:
        return
    api.mem["trade_t"] = api.t
    pacts = active_pacts(api)
    stock = api.stock or {}
    for o in list(api.offers_in or []):
        frm = o.get("frm")
        if frm not in pacts:
            continue
        gv = o.get("they_give") or {}
        yv = o.get("you_give") or {}
        if not any((gv.get(k, 0) or 0) > 0 for k in STRAT):
            continue
        if any((yv.get(k, 0) or 0) > 0 for k in STRAT):
            continue
        if any(stock.get(k, 0) < (v or 0) for k, v in yv.items()):
            continue
        if o.get("kind") == "supply" and (yv.get("res", 0) or 0) > 30:
            continue
        api.cmd("accept %s" % o.get("id"))
    out_to = set(o.get("to") for o in (api.offers_out or []))
    for f in pacts:
        if f == api.me or f in out_to:
            continue
        pw = (api.powers or {}).get(f) or {}
        dep = pw.get("deposits") or {}
        want = [k for k in STRAT if stock.get(k, 0) < 100 and (dep.get(k, 0) or 0) > 0]
        if not want:
            continue
        r = api.cmd("offer %s supply 20 res for 5 %s 240" % (f, want[0]))
        if r.startswith("ok"):
            api.count("trade_offered")
            break


def policies(api):
    if api.t - api.mem.get("pol_t", -99) < 96:
        return
    api.mem["pol_t"] = api.t
    pe = api.people if isinstance(api.people, dict) else {}
    cc = pe.get("can_choose", {}) or {}
    cur = pe.get("policies", {}) or {}
    if "public" in (cc.get("health") or []) and cur.get("health") != "public":
        api.cmd("policy health public")


def scan(api):
    if api.mem.get("armour"):
        return
    for v in (api.enemy or {}).values():
        s = str(v.get("types", ""))
        if any(a in s for a in ARMOUR):
            api.mem["armour"] = True
            return


def stock_ok(api, c, reserve_res):
    # every strategic kind in the price must be in stock (rubber and coal too)
    if api.res < c.get("res", 0) + reserve_res:
        return False
    for k, v in c.items():
        if k in ("res", "mp", "hours"):
            continue
        if (api.stock.get(k, 0) or 0) < (v or 0):
            return False
    return True


def blocked(api, typ):
    return api.mem.get("blk", {}).get(typ, -1) > api.t


def block(api, typ, hours=48):
    api.mem.setdefault("blk", {})[typ] = api.t + hours


def unit_ok(api, typ, reserve_res, reserve_mp):
    if blocked(api, typ):
        return False
    uc = (api.unit_costs or {}).get(typ)
    if not uc:
        return False
    if api.mp < uc.get("mp", 0) + reserve_mp:
        return False
    return stock_ok(api, uc, reserve_res)


def research(api):
    tree = api.tree or {}
    running = len(api.research or [])
    if running >= 2 or api.income <= 0:
        return
    res_res = reserve_of(api)
    # only ONE discovery may be worked on at a time (the game refuses a second)
    n_disc = sum(1 for d in tree.values() if d.get("status") == "researching")
    if n_disc < 1:
        for name in DISC:
            d = tree.get(name)
            if not d or d.get("status") != "open":
                continue
            if api.res >= res_need(d) + res_res:
                if api.cmd("research " + name).startswith("ok"):
                    running += 1
                    break
    if running >= 2 or api.res < res_res + 1000:
        return
    busy = set(r[0] for r in (api.research or []))
    order = PRIO + [k for k in (api.tech or {}).keys() if k not in PRIO]
    for line in order:
        if running >= 2:
            return
        t = (api.tech or {}).get(line)
        if not t or line in busy or t.get("status") != "open":
            continue
        c = t.get("cost")
        if not c:
            continue
        if stock_ok(api, c, res_res):
            if api.cmd("research " + line).startswith("ok"):
                running += 1
                busy.add(line)


def economy(api):
    if api.t - api.mem.get("econ_t", -99) < 12:
        return
    if api.res < 3000 or api.income < 20:
        return
    eco = api.economy if isinstance(api.economy, dict) else {}
    works = eco.get("works", []) or []
    if len(works) >= 4:
        return
    busy = set()
    for w in works:
        try:
            busy.add(w[1])
        except Exception:
            pass
    cands = []
    for p in eco.get("provs", []) or []:
        try:
            pid = p.get("prov")
            if pid is None or pid in busy:
                continue
            # only provinces our depots can reach (cut-off ones are refused)
            if not (api.provs.get(pid) or {}).get("supplied", False):
                continue
            y = p.get("yield_now", 0) or 0
            bonus = 5.0 if p.get("city") else 0.0
            dev = p.get("dev", 0) or 0
            room = p.get("room", 0) or 0
            infra = p.get("infra", 0) or 0
            if p.get("can_dev") and dev + 1 <= room and dev < 6:
                cands.append((y + bonus + 2.0, "develop", pid))
            if p.get("can_infra") and infra < 3 and api.stock.get("steel", 0) >= 40:
                cands.append((y + bonus, "build", pid))
        except Exception:
            continue
    cands.sort(reverse=True)
    tries = 0
    for _, verb, pid in cands:
        if tries >= 2:
            break
        tries += 1
        r = api.cmd("%s P%d" % (verb, pid))
        if r.startswith("ok"):
            api.mem["econ_t"] = api.t
            api.count(verb + "_ordered")
            return


def interior(api, pid, pv):
    if pv.get("owner") != "me" or not pv.get("supplied", False):
        return False
    if pv.get("harsh") or pv.get("terrain") == "mountain":
        return False
    if pid in (api.border or {}):
        return False
    for q in pv.get("nbrs", []) or []:
        qv = api.provs.get(q, {})
        if qv.get("owner") == "enemy":
            return False
    return True


def safe_site(api, pid, pv):
    if not interior(api, pid, pv):
        return False
    for q in pv.get("nbrs", []) or []:
        for r in (api.provs.get(q, {}).get("nbrs", []) or []):
            if api.provs.get(r, {}).get("owner") == "enemy":
                return False
    return True


def depots(api):
    deps = api.depots or {}
    if deps and api.t - api.mem.get("dw_t", -99) >= 48:
        api.mem["dw_t"] = api.t
        for pid, d in deps.items():
            fd = d.get("foreign_dist")
            w = d.get("weight", 1) or 1
            # keep the treasury inland and spread: no frontier depot holds much of it
            if (fd is not None and fd <= 1) or d.get("exposed"):
                target = 0.02
            elif fd is not None and fd == 2:
                target = 0.2
            else:
                target = 1.0
            if abs(w - target) > 0.02:
                api.cmd("depot P%d %s" % (pid, target))
    if api.t - api.mem.get("depot_t", -99) < 36:
        return
    if not deps or api.res < 3000:
        return
    overloaded = any((d.get("load", 0) or 0) > 25 for d in deps.values())
    # at least three depots always; a fourth while the purse allows
    want_more = (len(deps) < 3 and api.res >= 3000) or (len(deps) < 4 and api.res >= 4000)
    if not (overloaded or want_more) or len(deps) >= 6:
        return
    cands = []
    for pid, pv in api.provs.items():
        if pid in deps or not safe_site(api, pid, pv):
            continue
        score = (pv.get("stock", 0) or 0) + (300 if pv.get("city") else 0)
        cands.append((score, pid))
    cands.sort(reverse=True)
    for _, pid in cands[:15]:
        if all(len(api.path(pid, d) or []) >= 3 for d in deps):
            r = api.cmd("depot P%d 1" % pid)
            if r.startswith("ok"):
                api.mem["depot_t"] = api.t
                api.count("depot_opened")
                return


def reconnect(api):
    # a province of ours with no supply line to any depot: road it to the nearest
    # supplied province of ours (the engine routes the stretches through our land)
    if api.t - api.mem.get("rc_t", -99) < 24:
        return
    api.mem["rc_t"] = api.t
    provs = api.provs or {}
    cut = [p for p, pv in provs.items() if pv.get("owner") == "me" and pv.get("supplied") is False]
    done = 0
    for c in cut:
        if done >= 6:
            break
        seen = set([c])
        frontier = [c]
        target = None
        while frontier and target is None:
            nxt = []
            for p in frontier:
                for q in (provs.get(p, {}).get("nbrs") or []):
                    if q in seen:
                        continue
                    seen.add(q)
                    qv = provs.get(q) or {}
                    if qv.get("owner") != "me":
                        continue
                    if qv.get("supplied"):
                        target = q
                        break
                    nxt.append(q)
                if target is not None:
                    break
            frontier = nxt
        if target is None:
            continue
        if api.cmd("road P%d P%d" % (c, target)).startswith("ok"):
            done += 1
            api.count("road_ordered")


def garrison(api, units, busy):
    # hold the rising provinces: idle interior units stand in them, one each
    # (more where the age asks for it); the front order keeps its own units
    if api.t - api.mem.get("gar_t", -99) < 12:
        return
    api.mem["gar_t"] = api.t
    provs = api.provs or {}
    rest = [p for p, pv in provs.items()
            if pv.get("owner") == "me" and (pv.get("unrest", 0) or 0) >= 0.2]
    need = 6
    for p in rest:
        need += max(1, int(provs[p].get("garrison_need", 1) or 1))
    need = min(160, need)
    have = [u for u in units if u.get("garrison")]
    if len(have) >= need:
        return
    border = api.border or {}
    cands = []
    for u in units:
        if u["id"] in busy or u.get("garrison") or u.get("path"):
            continue
        if u.get("type") == "rec" or u.get("front") or u.get("expand") or u.get("explore"):
            continue
        if u.get("state") != "ready" or u.get("prov") in border:
            continue
        cands.append(u)
    cands.sort(key=lambda u: u.get("str", 0))
    pick = [u["id"] for u in cands[: need - len(have)]]
    if pick and api.cmd("garrison " + idlist(pick)).startswith("ok"):
        busy.update(pick)
        api.count("garrison_ordered", len(pick))


def refit(api, units):
    if api.t - api.mem.get("refit_t", -99) < 6:
        return
    if not getattr(api, "old_units", 0):
        return
    cands = []
    for u in units:
        if not u.get("old") or u.get("state") != "ready" or u.get("path"):
            continue
        pv = api.provs.get(u.get("prov"), {})
        if pv.get("owner") != "me" or not u.get("supplied", True):
            continue
        cands.append(u)
    cands.sort(key=lambda u: -u.get("str", 0))
    rc_all = getattr(api, "refit_cost", {}) or {}
    spend = {"res": 0, "steel": 0, "oil": 0, "rare": 0}
    pick = []
    for u in cands[:400]:
        if len(pick) >= 150:
            break
        rc = rc_all.get(u["type"])
        if not rc:
            continue
        trial = {k: spend[k] + rc.get(k, 0) for k in spend}
        if api.res - trial["res"] < 3000:
            break
        ok = True
        for k in STRAT:
            if api.stock.get(k, 0) - trial.get(k, 0) < 0:
                ok = False
                break
        if not ok:
            continue
        spend = trial
        pick.append(u["id"])
    if pick:
        api.cmd("refit " + idlist(pick))
        api.mem["refit_t"] = api.t


def recruit_cities(api):
    # only cities we hold; the capital is used only while it is in that list
    cities = list(getattr(api, "cities", None) or [])
    last = api.mem.get("city")
    order = []
    if last in cities:
        order.append(last)
    for c in cities:
        if c not in order:
            order.append(c)
    return order


def try_recruit(api, typ):
    # units that cost steel/oil/rare are drawn from the depot where the treasury
    # sits (the capital): recruiting them in other cities was refused over and over
    uc = (api.unit_costs or {}).get(typ) or {}
    strat = any((uc.get(k, 0) or 0) > 0 for k in STRAT)
    if strat:
        cities = list(getattr(api, "cities", None) or [])
        cl = [api.capital] if api.capital in cities else []
    else:
        cl = recruit_cities(api)[:3]
    last = ""
    for c in cl:
        r = api.cmd("recruit %s P%d" % (typ, c))
        if r.startswith("ok"):
            if not strat:
                api.mem["city"] = c
            return True
        last = r or ""
    strat_short = any(k in last for k in ("steel", "oil", "rare"))
    block(api, typ, 96 if (strat_short or strat) else 24)
    return False


def recruit(api, units):
    if api.income < 0:
        return
    b = bud(api)
    share = b.get("upkeep_share", 0) or 0
    if share > 0.5:
        return
    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    if counts.get("rec", 0) < 2 and api.t - api.mem.get("rec_t", -99) >= 24 \
            and unit_ok(api, "rec", 20, 20):
        if try_recruit(api, "rec"):
            api.mem["rec_t"] = api.t
    days = b.get("days_left")
    if days is not None and days < 60:
        return
    total = len(units)
    reserve_res = reserve_of(api)
    for _ in range(40):
        best, bd = None, 0.0
        for typ, sh in SHARE.items():
            if typ == "atg" and not api.mem.get("armour"):
                continue
            if typ == "hvt" and (not api.mem.get("armour") or api.income_by.get("rare", 0) <= 0):
                continue
            if typ == "arm" and api.income_by.get("steel", 0) <= 0:
                continue
            if typ == "mec" and api.income_by.get("steel", 0) <= 0:
                continue
            if typ == "mot" and api.income_by.get("oil", 0) <= 0:
                continue
            d = sh * (total + 1) - counts.get(typ, 0)
            if d > bd and unit_ok(api, typ, reserve_res, 800):
                best, bd = typ, d
        if best is None:
            break
        if not try_recruit(api, best):
            continue
        counts[best] = counts.get(best, 0) + 1
        total += 1


def attacks(api, units):
    plan = api.mem.setdefault("plan", {})
    byid = {u["id"]: u for u in units}
    pacts = active_pacts(api)

    for tgt in list(plan.keys()):
        p = plan[tgt]
        alive = [i for i in p["ids"] if i in byid]
        pv = api.provs.get(tgt, {})
        if pv.get("owner") == "me" or not alive:
            del plan[tgt]
            continue
        if api.owner_name.get(tgt) in pacts:
            api.cmd("hold " + idlist(alive))
            del plan[tgt]
            continue
        mine = sum(byid[i].get("str", 0) for i in alive)
        en = (api.enemy.get(tgt) or {}).get("str", 0)
        if mine < 6.0 * en + 100:
            api.cmd("hold " + idlist(alive))
            del plan[tgt]
            continue
        bonus = max(byid[i].get("bonus", 0) for i in alive)
        if api.t - p["t"] >= 18 or bonus >= 30:
            api.cmd("move %s P%d" % (idlist(alive), tgt))
            del plan[tgt]
            continue
        p["ids"] = alive

    if len(plan) < 2:
        busy = set(i for p in plan.values() for i in p["ids"])
        by_prov = {}
        for u in units:
            if u["id"] in busy or u.get("path"):
                continue
            if u.get("type") == "rec" or u.get("garrison"):
                continue
            if u.get("plan", -1) not in (-1, None):
                continue
            if u.get("state") not in ("ready", "defending"):
                continue
            if u.get("str", 0) < 50 or u.get("rdy", 0) < 70:
                continue
            by_prov.setdefault(u["prov"], []).append(u)
        cands = set()
        for pid in by_prov:
            for q in api.provs.get(pid, {}).get("nbrs", []):
                cands.add(q)
        best = None
        for tgt in cands:
            if tgt in plan:
                continue
            tp = api.provs.get(tgt)
            if not tp or tp.get("owner") == "me":
                continue
            if api.owner_name.get(tgt) in pacts:
                continue
            if tp.get("owner") != "enemy" and tgt not in api.enemy:
                continue
            fort = tp.get("fort", 0) or 0
            if fort >= 2:
                continue
            adj = []
            for q in tp.get("nbrs", []):
                adj.extend(by_prov.get(q, []))
            if not adj:
                continue
            mine = sum(u.get("str", 0) for u in adj)
            en = api.enemy[tgt].get("str", 0) if tgt in api.enemy else 40
            need = 6.0 + 3.0 * fort
            if mine < need * en + 120:
                continue
            if fort >= 1 and mine < 8.0 * en + 200:
                continue
            score = (mine / (en + 20.0)) / (1.0 + fort)
            if best is None or score > best[0]:
                best = (score, tgt, adj)
        if best:
            _, tgt, adj = best
            adj = sorted(adj, key=lambda u: -u.get("str", 0))[:24]
            api.cmd("prepare %s P%d" % (ids(adj), tgt))
            plan[tgt] = {"t": api.t, "ids": [u["id"] for u in adj]}

    return set(i for p in plan.values() for i in p["ids"])


def orders(api, units, busy):
    rec_idle = [u for u in units if u["type"] == "rec" and not u.get("explore")
                and not u.get("path") and u["id"] not in busy]
    if rec_idle and api.unexplored:
        api.cmd("explore " + ids(rec_idle))

    neutral = len(api.neutral_border or [])
    n_exp = sum(1 for u in units if u.get("expand"))
    want = min(neutral * 2, len(units) // 3)
    exp_l, fr_l = [], []
    for u in units:
        if u["type"] == "rec" or u["id"] in busy:
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("path") or u.get("garrison"):
            continue
        if u.get("state") not in ("ready", "refitting"):
            continue
        if neutral and n_exp < want and u["type"] in EXPAND_OK:
            exp_l.append(u)
            n_exp += 1
        else:
            fr_l.append(u)
    if exp_l:
        api.cmd("expand " + ids(exp_l))
    if fr_l:
        api.cmd("front " + ids(fr_l))


def tick(api):
    units = list(api.units)
    for f in (diplomacy, trade, policies, scan, research, economy, depots, reconnect):
        try:
            f(api)
        except Exception:
            pass
    busy = set()
    try:
        busy = attacks(api, units)
    except Exception:
        busy = set(i for p in api.mem.get("plan", {}).values() for i in p["ids"])
    try:
        garrison(api, units, busy)
    except Exception:
        pass
    try:
        orders(api, units, busy)
    except Exception:
        pass
    try:
        refit(api, units)
    except Exception:
        pass
    try:
        recruit(api, units)
    except Exception:
        pass
```
