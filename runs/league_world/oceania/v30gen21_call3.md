The treasury is 238 res at -18 a day, but the shed rule only fired below 50 res, so nothing was cut while the purse fell. This version starts shedding idle inland units below 400 res, and also sheds garrison units in calm, fully integrated provinces (no unrest, no overreach). It sells surplus rare stock alongside coal below 400 res, and starts no new discovery or upgrade while income is negative. Attacks, recruiting, new depots and economy spending were already held by the deficit gates and are unchanged. A discovery already under way keeps running.

```python
W = {"inf": 0.12, "mot": 0.06, "arm": 0.10, "mec": 0.08, "art": 0.20,
     "atg": 0.08, "mtn": 0.05, "eng": 0.06, "rec": 0.02, "mil": 0.03,
     "cav": 0.06, "grn": 0.08, "rkt": 0.05, "hvt": 0.04}

OIL_BURN = ("mot", "arm", "mec", "hvt", "rkt", "shp", "sub", "cvn", "ftr", "bmr")

DISC_ORDER = ["iron_working", "siege_engines", "horse_riding", "roads", "irrigation",
              "masonry", "galleys", "stirrup", "pikes_crossbows", "hillmen",
              "trebuchet", "castles", "sailing", "crop_rotation", "gunpowder",
              "matchlock", "banking", "steam_power", "railways", "sanitation",
              "vaccination", "public_schooling", "steel_guns", "rifling",
              "field_engineering", "combustion", "machine_guns", "fertiliser",
              "tanks", "flight", "heavy_artillery", "anti_tank_guns",
              "mechanisation", "heavy_armour", "assault_rifles", "rocket_artillery",
              "jet_engines", "antibiotics", "green_revolution", "satellites",
              "rocketry", "composite_armour", "navigation", "grenadiers", "dragoons",
              "ships_of_the_line", "ironclads", "dreadnoughts", "submarines",
              "bombers", "carriers", "contraception", "ballistic_missiles",
              "guided_weapons"]

RESEARCH = ["medicine", "logistics", "fieldworks", "art.weapons", "arm.weapons",
            "mining", "drilling", "conscription", "drill", "discipline",
            "staffwork", "industry", "farming", "refining",
            "mot.mobility", "inf.weapons", "inf.protection", "arm.protection"]

RES_RESERVE = 150
P_GATE = 0.50
NEED_MULT = 1.5
MIN_ATTACKERS = 10
MAX_ATTACK_FORT = 1
PREP_WAIT = 24
LAUNCH_MIN_RDY = 45
MIN_READY = 60
REFIT_RES_FLOOR = 120
REFIT_BATCH = 40
PACT_EVERY = 96
REST_BELOW = 35
REST_UNTIL = 80
FRONT_MAX = 40
DEPOT_RES = 300
DEPOT_LOAD = 0.5
DEPOT_GAP = 24
DEPOT_MAX = 60
DEPOT_SEARCH = 14
ECON_FLOOR = 800
ECON_GAP = 6
ECON_MAX_WORKS = 60
ECON_PER_TICK = 3
RECRUIT_MIN_NET = 40.0
RECRUIT_FREE_UNITS = 800
UPKEEP_CAP = 0.6
UPKEEP_CAP_UNITS = 400
UPKEEP_OK_RES = 60000
OIL_MIN_STOCK = 300
SUPPLY_EVERY = 24
SUPPLY_BURN_RATIO = 1.3
SUPPLY_FREE_UNITS = 600
DISBAND_STR = 20
DISBAND_BATCH = 30
POLICY_EVERY = 96
DEFICIT_HOLD_UNITS = 200
SHED_FLOOR = 150
SHED_RES = 400
SELL_EVERY = 96
COAL_KEEP = 700
RUBBER_KEEP = 50
RARE_KEEP = 500


def _ids(lst):
    return ",".join(str(u["id"]) for u in lst)


def _idlist(ids):
    return ",".join(str(i) for i in ids)


def _nbs(p):
    out = []
    for nb in (p.get("nbrs") or []):
        try:
            if isinstance(nb, dict):
                out.append(int(nb.get("id", -1)))
            elif isinstance(nb, (list, tuple)):
                out.append(int(nb[0]))
            elif isinstance(nb, str):
                out.append(int(nb.strip().lstrip("~P")))
            else:
                out.append(int(nb))
        except Exception:
            pass
    return [x for x in out if x >= 0]


def _bfs(provs, start, maxd, ok, walk):
    seen = {start: 0}
    q = [start]
    out = []
    i = 0
    while i < len(q):
        p = q[i]
        i += 1
        d = seen[p]
        if d > 0 and ok(p):
            out.append((d, p))
        if d >= maxd:
            continue
        pr = provs.get(p)
        if not pr:
            continue
        if d > 0 and not walk(p):
            continue
        for n in _nbs(pr):
            if n not in seen:
                seen[n] = d + 1
                q.append(n)
    return out


def _diplomacy(api):
    m = api.mem
    for o in (api.offers_in or []):
        try:
            if o.get("kind") == "pact":
                api.cmd("accept %s" % o.get("id"))
        except Exception:
            pass
    pacts = api.pacts or {}
    out_to = set(o.get("to") for o in (api.offers_out or []))
    last = m.setdefault("pact_t", {})
    for f in (api.met or []):
        if f in pacts or f in out_to:
            continue
        if api.t - last.get(f, -10000) < PACT_EVERY:
            continue
        last[f] = api.t
        try:
            api.cmd("offer %s pact 240" % f)
        except Exception:
            pass


def _policy(api):
    m = api.mem
    if api.t - m.get("pol_t", -10 ** 9) < POLICY_EVERY:
        return
    m["pol_t"] = api.t
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    if pol.get("health") != "public" and "public" in (can.get("health") or []):
        api.cmd("policy health public")


def _upkeep_share(api):
    try:
        return float((api.budget or {}).get("upkeep_share") or 0.0)
    except Exception:
        return 0.0


def _in_deficit(api):
    return (api.income or 0) < 0


def _supply(api):
    m = api.mem
    if api.t - m.get("sup_t", -10 ** 9) >= SUPPLY_EVERY:
        m["sup_t"] = api.t
        try:
            a = api.army(1) or {}
            f = a.get("front") or {}
            m["sup"] = {"inflow": float(f.get("inflow_per_h") or 0.0),
                        "burn": float(f.get("burn_per_h") or 0.0),
                        "empty": float(f.get("stock_empty") or 0.0)}
        except Exception:
            pass
    return m.get("sup") or {"inflow": 0.0, "burn": 0.0, "empty": 0.0}


def _recruit(api, counts, total, sup):
    if total >= RECRUIT_FREE_UNITS and (api.income or 0) < RECRUIT_MIN_NET:
        return
    if total >= DEFICIT_HOLD_UNITS and _in_deficit(api):
        api.count("recruit_held_deficit")
        return
    if (total >= UPKEEP_CAP_UNITS and _upkeep_share(api) > UPKEEP_CAP
            and (api.res or 0) < UPKEEP_OK_RES):
        api.count("recruit_held_upkeep")
        return
    if total >= SUPPLY_FREE_UNITS and sup["burn"] > sup["inflow"] * SUPPLY_BURN_RATIO:
        api.count("recruit_held_supply")
        return
    budget = api.res - RES_RESERVE
    mp = api.mp
    stock = api.stock
    oil_stock = stock.get("oil", 0) or 0
    oil_net = float((api.income_by or {}).get("oil", 0) or 0)
    oil_ok = oil_stock >= OIL_MIN_STOCK and oil_net > 0
    done = 0
    cap = 4
    while done < cap:
        best = None
        bd = -1e9
        tot = total + done + 1
        for ty, w in W.items():
            uc = api.unit_costs.get(ty)
            if not uc:
                continue
            if ty in OIL_BURN and not oil_ok:
                continue
            if uc.get("res", 0) > budget or uc.get("mp", 0) > mp:
                continue
            if (uc.get("steel", 0) > (stock.get("steel", 0) or 0) or
                    uc.get("oil", 0) > oil_stock or
                    uc.get("rare", 0) > (stock.get("rare", 0) or 0)):
                continue
            d = w * tot - counts.get(ty, 0)
            if d > bd:
                bd = d
                best = ty
        if best is None:
            break
        r = api.cmd("recruit %s 1 P%d" % (best, api.capital))
        if not str(r).startswith("ok"):
            break
        uc = api.unit_costs[best]
        counts[best] = counts.get(best, 0) + 1
        budget -= uc.get("res", 0)
        mp -= uc.get("mp", 0)
        done += 1


def _terrain_dfn(p):
    s = str(p.get("terrain") or "")
    if "mountain" in s or s.startswith("mtn"):
        return 2.0
    if "hill" in s:
        return 1.5
    if "forest" in s:
        return 1.25
    return 1.0


def _p_take(api, a, d, fort, tdfn, rdy, heavy_share, climb):
    a_eff = a / (1.0 + 0.15 * climb)
    model = api.model or {}
    if not model or "features" not in model:
        z = (a_eff - (d * (1.6 + 0.3 * fort) + 40)) / 40.0
        z = max(-20.0, min(20.0, z))
        return 1.0 / (1.0 + math.exp(-z))
    vals = {
        "log_ratio": math.log((a_eff + 1.0) / (d + 1.0)),
        "terrain_dfn": tdfn,
        "fort": fort,
        "city": 0.0,
        "bonus": 0.0,
        "att_rdy": rdy / 100.0,
        "heavy_share": heavy_share,
        "dirs": 1.0,
    }
    z = model.get("b", 0.0)
    feats = model["features"]
    w = model["w"]
    mean = model["mean"]
    std = model["std"]
    for i, f in enumerate(feats):
        x = vals.get(f, 0.0)
        s = std[i] if std[i] else 1.0
        z += w[i] * (x - mean[i]) / s
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _launch_ok(api, tgt, ids, alive, owner_name):
    tp = api.provs.get(tgt)
    if not tp or tp.get("owner") != "enemy":
        return False
    en = api.enemy.get(tgt)
    if not en or not en.get("exact"):
        return False
    live = [alive[i] for i in ids if i in alive]
    if len(live) < MIN_ATTACKERS:
        return False
    avg_rdy = sum(u.get("rdy", 0) for u in live) / float(len(live))
    if avg_rdy < LAUNCH_MIN_RDY:
        return False
    total = sum(u["str"] for u in live)
    fort = tp.get("fort") or 0
    climb = max(0, (tp.get("elev") or 0) - (api.provs.get(live[0]["prov"], {}).get("elev") or 0))
    need = (en["str"] * (1.6 + 0.3 * fort) + 40) * (1.0 + 0.15 * climb)
    return total >= need * 1.5


def _attack(api, m, t, units, provs):
    preps = m.setdefault("prep", {})
    alive = {u["id"]: u for u in units}
    pacts = api.pacts or {}
    owner_name = api.owner_name or {}
    for key in list(preps.keys()):
        pr = preps[key]
        src, tgt = pr["src"], pr["tgt"]
        ids = [i for i in pr["ids"] if i in alive and alive[i]["prov"] == src]
        if not ids or t - pr["t"] > 72:
            del preps[key]
            continue
        if t - pr["t"] >= PREP_WAIT:
            if _launch_ok(api, tgt, ids, alive, owner_name):
                api.cmd("move %s P%d" % (_idlist(ids), tgt))
            else:
                api.cmd("hold %s" % _idlist(ids))
            del preps[key]

    if _in_deficit(api):
        api.count("attack_held_deficit")
        return

    by_prov = {}
    for u in units:
        if u.get("state") in ("routing", "refitting", "pinned"):
            continue
        by_prov.setdefault(u["prov"], []).append(u)

    busy_src = set(pr["src"] for pr in preps.values())
    for src, lst in by_prov.items():
        p = provs.get(src)
        if not p or p.get("owner") != "me" or src in busy_src:
            continue
        if (p.get("stock") or 0) < 60:
            continue
        avail = [u for u in lst if u.get("state") in ("ready", "defending")
                 and u.get("rdy", 100) >= MIN_READY and not u.get("dry")]
        if len(avail) < MIN_ATTACKERS:
            continue
        avail.sort(key=lambda u: -u["str"])
        total_str = sum(u["str"] for u in avail)
        best = None
        for tgt in _nbs(p):
            tp = provs.get(tgt)
            if not tp or tp.get("owner") != "enemy":
                continue
            if owner_name.get(tgt) in pacts:
                continue
            en = api.enemy.get(tgt)
            if not en or not en.get("exact"):
                api.count("attack_no_exact_view")
                continue
            estr = en["str"]
            fort = tp.get("fort") or 0
            if fort > MAX_ATTACK_FORT:
                api.count("attack_fort_too_high")
                continue
            climb = max(0, (tp.get("elev") or 0) - (p.get("elev") or 0))
            need = (estr * (1.6 + 0.3 * fort) + 40) * (1.0 + 0.15 * climb)
            want = need * NEED_MULT
            if total_str < want:
                api.count("attack_too_weak")
                continue
            picked = []
            acc = 0.0
            for u in avail:
                if acc >= want:
                    break
                picked.append(u)
                acc += u["str"]
            if len(picked) < MIN_ATTACKERS or len(picked) >= len(avail):
                continue
            heavy = sum(1 for u in picked if u["type"] in ("art", "eng", "arm", "hvt", "rkt"))
            hs = heavy / float(len(picked))
            avg_rdy = sum(u.get("rdy", 100) for u in picked) / float(len(picked))
            p_take = _p_take(api, acc, estr, fort, _terrain_dfn(tp),
                             avg_rdy, hs, climb)
            if p_take < P_GATE:
                api.count("attack_low_odds")
                continue
            score = p_take - 0.05 * fort
            if best is None or score > best[0]:
                best = (score, tgt, picked)
        if best is not None:
            _, tgt, picked = best
            api.cmd("prepare %s P%d" % (_ids(picked), tgt))
            preps[str(src) + "_" + str(tgt)] = {
                "src": src, "tgt": tgt, "t": t,
                "ids": [u["id"] for u in picked]}
            busy_src.add(src)


def _release_rest(rest, by_id):
    for uid in list(rest.keys()):
        u = by_id.get(uid)
        if u is None or u.get("rdy", 0) >= REST_UNTIL:
            del rest[uid]


def _send_rest(api, units, rest, border, provs):
    tired = [u for u in units if u["type"] != "rec" and u["prov"] in border
             and u.get("rdy", 100) < REST_BELOW
             and u.get("state") in ("ready", "defending")
             and not u.get("path") and u["id"] not in rest]
    if not tired:
        return
    groups = {}
    for u in tired:
        groups.setdefault(u["prov"], []).append(u)

    def own(p):
        pr = provs.get(p) or {}
        return pr.get("owner") == "me"

    for prov, lst in groups.items():
        cands = _bfs(provs, prov, 3,
                     lambda p: own(p) and p not in border and bool((provs.get(p) or {}).get("supplied")),
                     own)
        if not cands:
            continue
        cands.sort(key=lambda x: x[0])
        dest = cands[0][1]
        ids = [u["id"] for u in lst[:200]]
        if str(api.cmd("move %s P%d" % (_idlist(ids), dest))).startswith("ok"):
            for i in ids:
                rest[i] = api.t


def _disband(api, units, rest, border):
    m = api.mem
    if api.t - m.get("dis_t", -10 ** 9) < 24:
        return
    weak = [u["id"] for u in units
            if u.get("str", 100) < DISBAND_STR and u["prov"] not in border
            and u.get("state") == "ready" and not u.get("path")
            and u["id"] not in rest and u["type"] != "rec"]
    if len(weak) < 5:
        return
    weak = weak[:DISBAND_BATCH]
    api.cmd("disband " + _idlist(weak))
    m["dis_t"] = api.t


def _calm(api, prov):
    # A garrison may go only where the land is fully ours, quiet, and the realm is not overstretched.
    p = (api.provs or {}).get(prov) or {}
    over = float((api.people or {}).get("over") or 0.0)
    return (float(p.get("integ") or 0.0) >= 0.95
            and float(p.get("unrest") or 0.0) < 0.05 and over <= 0.0)


def _shed(api, units, rest, border):
    # Deficit: the treasury is falling and upkeep is above income. Send idle
    # inland units home (their upkeep ends) while the army stays above a floor.
    m = api.mem
    if not _in_deficit(api) or (api.res or 0) > SHED_RES:
        return
    if api.t - m.get("shed_t", -10 ** 9) < 12:
        return
    excess = len(units) - SHED_FLOOR
    if excess < 5:
        return
    cands = [u for u in units
             if u["type"] != "rec" and u["prov"] not in border
             and u.get("state") == "ready" and not u.get("path")
             and not u.get("front") and not u.get("expand")
             and not u.get("explore")
             and not u.get("at_sea") and u["id"] not in rest
             and (not u.get("garrison") or _calm(api, u["prov"]))]
    if len(cands) < 5:
        return
    cands.sort(key=lambda u: u.get("str", 100))
    n = min(DISBAND_BATCH, excess, len(cands))
    api.cmd("disband " + _ids(cands[:n]))
    m["shed_t"] = api.t
    api.count("shed_deficit", n)


def _sell(api):
    # Deficit: convert surplus strategic stock into res on the open market.
    m = api.mem
    if not _in_deficit(api) or (api.res or 0) >= SHED_RES:
        return
    if not (api.met or []):
        return
    if api.t - m.get("sell_t", -10 ** 9) < SELL_EVERY:
        return
    st = api.stock or {}
    coal = (st.get("coal", 0) or 0) - COAL_KEEP
    if coal >= 100:
        if str(api.cmd("sell coal %d" % int(min(coal, 1000)))).startswith("ok"):
            m["sell_t"] = api.t
            return
    rub = (st.get("rubber", 0) or 0) - RUBBER_KEEP
    if rub >= 100:
        if str(api.cmd("sell rubber %d" % int(min(rub, 250)))).startswith("ok"):
            m["sell_t"] = api.t
            return
    rare = (st.get("rare", 0) or 0) - RARE_KEEP
    if rare >= 100:
        if str(api.cmd("sell rare %d" % int(min(rare, 1000)))).startswith("ok"):
            m["sell_t"] = api.t


def _depots(api, units, sup):
    m = api.mem
    if api.res < DEPOT_RES or api.t - m.get("dep_t", -10 ** 9) < DEPOT_GAP:
        return
    deps = api.depots or {}
    if not deps:
        return
    mine = set(int(k) for k in deps)
    if len(mine) >= DEPOT_MAX:
        return
    provs = api.provs
    border = api.border

    def own(p):
        return (provs.get(p) or {}).get("owner") == "me"

    def good(p):
        pr = provs.get(p) or {}
        return (own(p) and p not in mine and p not in border
                and bool(pr.get("supplied")) and not pr.get("harsh"))

    worst = None
    wr = 0.0
    for k, d in deps.items():
        cap = d.get("capacity") or 1
        r = (d.get("load") or 0) / float(cap)
        if r > wr:
            wr = r
            worst = int(k)

    dest = None
    if worst is not None and wr >= DEPOT_LOAD:
        cands = _bfs(provs, worst, DEPOT_SEARCH, good, own)
        if cands:
            cands.sort(key=lambda x: -x[0])
            dest = cands[0][1]

    if dest is None and sup.get("empty", 0) > 3:
        cnt = {}
        for u in units:
            cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
        bn = 0
        for p in border:
            if p in mine or not (provs.get(p) or {}).get("supplied"):
                continue
            n = cnt.get(p, 0)
            if n > bn:
                bn = n
                dest = p

    if dest is not None and str(api.cmd("depot P%d" % dest)).startswith("ok"):
        m["dep_t"] = api.t


def _economy(api):
    m = api.mem
    if api.t - m.get("econ_t", -10 ** 9) < ECON_GAP:
        return
    if api.res < ECON_FLOOR:
        return
    econ = api.economy or {}
    works = econ.get("works") or []
    if len(works) >= ECON_MAX_WORKS:
        return
    busy = set()
    for w in works:
        try:
            busy.add(int(w[1]))
        except Exception:
            pass
    done = 0
    for pr in (econ.get("provs") or []):
        if done >= ECON_PER_TICK or len(works) + done >= ECON_MAX_WORKS:
            break
        try:
            p = int(pr.get("prov"))
        except Exception:
            continue
        if p in busy:
            continue
        dev = pr.get("dev") or 0
        infra = pr.get("infra") or 0
        room = pr.get("room") or 0
        if pr.get("can_dev") and dev + 1 <= room and dev < 6:
            r = api.cmd("develop P%d" % p)
        elif pr.get("can_infra") and infra < 3 and dev >= 2:
            r = api.cmd("build P%d" % p)
        else:
            continue
        if str(r).startswith("ok"):
            busy.add(p)
            done += 1
    if done:
        m["econ_t"] = api.t


def _refit(api, units, rest):
    if api.res < REFIT_RES_FLOOR:
        return
    if (api.income or 0) < 0:
        return
    rc = api.refit_cost or {}
    st = api.stock or {}
    border = api.border
    cands = []
    for u in units:
        if not (u.get("old") and u.get("can_refit")) or u["id"] in rest:
            continue
        c = rc.get(u["type"]) or {}
        if (c.get("oil", 0) or 0) > (st.get("oil", 0) or 0):
            continue
        if (c.get("steel", 0) or 0) > (st.get("steel", 0) or 0):
            continue
        if (c.get("rare", 0) or 0) > (st.get("rare", 0) or 0):
            continue
        cands.append(u)
    if not cands:
        return
    cands.sort(key=lambda u: (u["prov"] in border, -u.get("str", 0)))
    budget = api.res - REFIT_RES_FLOOR
    pick = []
    for u in cands:
        c = (rc.get(u["type"]) or {}).get("res", 0)
        if c <= 0 or c > budget:
            continue
        budget -= c
        pick.append(u)
        if len(pick) >= REFIT_BATCH:
            break
    if pick:
        api.cmd("refit " + _ids(pick))


def _research(api):
    if len(api.research) >= 2:
        return
    if _in_deficit(api):
        # No new discoveries or upgrades while upkeep outruns income.
        return
    busy = set(r[0] for r in api.research)
    stock = api.stock
    tree = api.tree or {}

    if not any(d in busy for d in DISC_ORDER):
        for d in DISC_ORDER:
            t = tree.get(d)
            if not t or t.get("status") != "open":
                continue
            rn = t.get("res_now")
            if rn is None or rn > api.res - RES_RESERVE:
                continue
            if str(api.cmd("research " + d)).startswith("ok"):
                return

    for line in RESEARCH:
        if line in busy:
            continue
        tc = api.tech.get(line)
        if not tc or tc.get("status") != "open":
            continue
        cost = tc.get("cost") or {}
        ok = True
        for k, v in cost.items():
            have = stock.get(k, 0) or 0
            reserve = RES_RESERVE if k == "res" else 0
            if have - v < reserve:
                ok = False
                break
        if not ok:
            continue
        if str(api.cmd("research " + line)).startswith("ok"):
            return


def _tick(api):
    m = api.mem
    t = api.t
    units = api.units
    provs = api.provs
    border = api.border

    try:
        _diplomacy(api)
    except Exception:
        pass

    try:
        _policy(api)
    except Exception:
        pass

    sup = _supply(api)

    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1

    try:
        _recruit(api, counts, len(units), sup)
    except Exception:
        pass

    by_id = {u["id"]: u for u in units}
    rest = m.setdefault("rest", {})
    try:
        _release_rest(rest, by_id)
    except Exception:
        pass
    try:
        _send_rest(api, units, rest, border, provs)
    except Exception:
        pass

    try:
        _sell(api)
    except Exception:
        pass

    try:
        _shed(api, units, rest, border)
    except Exception:
        pass

    try:
        scouts = [u for u in units if u["type"] == "rec" and not u.get("explore")
                  and not u.get("at_sea") and u.get("dom", 0) == 0]
        if scouts:
            api.cmd("explore " + _ids(scouts))
    except Exception:
        pass

    try:
        idle = [u for u in units if u["type"] != "rec" and not u.get("path")
                and not u.get("front") and not u.get("expand")
                and not u.get("explore") and not u.get("garrison")
                and u.get("state") == "ready"
                and u["id"] not in rest and not u.get("at_sea")]
        on_border = [u for u in idle if u["prov"] in border]
        inland = [u for u in idle if u["prov"] not in border]
        if on_border:
            r = api.cmd("front " + _ids(on_border) + " max%d" % FRONT_MAX)
            if not str(r).startswith("ok"):
                api.cmd("front " + _ids(on_border))
        if inland:
            restless = (api.people or {}).get("restless") or []
            garrison_part = []
            other = inland
            if restless:
                half = len(inland) // 2
                garrison_part = inland[:half]
                other = inland[half:]
            if garrison_part:
                api.cmd("garrison " + _ids(garrison_part))
            if other:
                if api.neutral_border and not _in_deficit(api):
                    api.cmd("expand " + _ids(other))
                else:
                    api.cmd("front " + _ids(other))
    except Exception:
        pass

    try:
        _attack(api, m, t, units, provs)
    except Exception:
        pass

    try:
        _disband(api, units, rest, border)
    except Exception:
        pass

    try:
        _refit(api, units, rest)
    except Exception:
        pass

    try:
        _depots(api, units, _supply(api))
    except Exception:
        pass

    try:
        _economy(api)
    except Exception:
        pass

    try:
        _research(api)
    except Exception:
        pass


def tick(api):
    try:
        _tick(api)
    except Exception:
        pass
```
