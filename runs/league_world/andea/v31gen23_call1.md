The treasury is empty and upkeep exceeds income, so provinces and works decay and income falls further: a death spiral. Meanwhile the stockpile sits idle: 11551 rubber, 8583 rare, 1164 coal, 497 steel, 476 oil. The old 3.0 price gate stopped almost every sale (9 in the whole war), yet the market never prices below 1.5, so selling the surplus should bring in tens of thousands of res. This file sells each good above a keep with no price gate, once a day per good. It stops new development and infrastructure while the net is under 10 a day. While the treasury is short, it disbands the units farthest from the capital first, 10 per tick. Recruiting, refits and research keep their existing gates.

```python
RESERVE = 120
MIN_DAYS_LEFT = 35
NET_KEEP = 0.25
RICH_RES = 5000
VERY_RICH_RES = 60000
SAVE_MAX_DAYS = 40
RECRUIT_PER_TICK = 6
RECRUIT_RICH = 16
REC_WANT = 4
REFIT_PER_TICK = 10
REFIT_WEAK = 40
EXPAND_WANT = 60
EXPAND_MIN_STR = 40
EXPAND_PICK = 16
DISBAND_PER_TICK = 20
DISBAND_BELOW = 55
SHORT_RES = 300
SHORT_DISBAND_PER_TICK = 10
UNIT_BASE = 300
UNIT_PER_PROV = 40
UPKEEP_CAP = 0.45
RESEARCH_MIN_RES = 150
DEV_GAP_H = 6
DEV_WORKS = 3
DEV_WORKS_RICH = 8
BUILD_GAP_H = 24
DEPOT_GAP_H = 48
DEPOT_LOAD_FRAC = 0.7
PACT_RETRY = 48
SELL_GAP_H = 24
POLICY_GAP_H = 96
MIN_ADJ = 8
MIN_RDY = 90
MAX_FORT = 2
UNKNOWN_FORT = 1
MIN_RATIO = 10.0
MIN_RATIO_FORT = 14.0
MIN_P = 0.95
MAX_PREP_H = 8
GOOD_BONUS = 35
RES_KEYS = ("steel", "oil", "rare")
MARKET_KEEP = {"rubber": 3000, "rare": 1500, "oil": 150, "coal": 300, "steel": 300}
MARKET_FRAC = 0.8
MARKET_CHUNK = 4000

WANT = {"inf": 3.0, "mil": 1.0, "rec": 0.5, "cav": 1.5, "grn": 1.5,
        "mtn": 1.0, "mot": 1.0, "arm": 1.5, "mec": 1.5, "hvt": 1.0,
        "art": 1.2, "eng": 0.5, "atg": 0.8, "rkt": 0.6}

DISC_ORDER = ["iron_working", "horse_riding", "siege_engines", "masonry", "roads",
              "hillmen", "galleys", "pikes_crossbows", "stirrup", "trebuchet",
              "castles", "sailing", "crop_rotation", "gunpowder", "matchlock",
              "banking", "navigation", "grenadiers", "dragoons", "steam_power",
              "rifling", "steel_guns", "field_engineering", "railways",
              "ships_of_the_line", "ironclads", "combustion", "machine_guns",
              "tanks", "heavy_artillery", "anti_tank_guns", "flight", "bombers",
              "dreadnoughts", "submarines", "mechanisation", "heavy_armour",
              "rocket_artillery", "assault_rifles", "jet_engines", "carriers",
              "rocketry", "satellites", "ballistic_missiles", "composite_armour",
              "guided_weapons"]

RESEARCH = ["farming", "conscription", "industry", "inf.weapons", "inf.protection",
            "mec.protection", "drill", "atg.weapons", "discipline", "logistics",
            "arm.protection", "art.weapons", "mot.mobility", "medicine", "staffwork",
            "mining", "drilling", "fieldworks"]


def _ok(api, line):
    try:
        return api.cmd(line)
    except Exception:
        return ""


def _sel(ids):
    return ",".join(str(i) for i in ids)


def _snap(api):
    b = {"res": api.stock.get("res", 0), "mp": api.mp}
    for k in RES_KEYS:
        b[k] = api.stock.get(k, 0)
    return b


def _can(api, b, typ, reserve):
    uc = api.unit_costs.get(typ)
    if not uc:
        return False
    if b["res"] - uc.get("res", 0) < reserve:
        return False
    if b["mp"] < uc.get("mp", 0):
        return False
    for k in RES_KEYS:
        if b[k] < uc.get(k, 0):
            return False
    return True


def _spend(api, b, typ):
    uc = api.unit_costs[typ]
    b["res"] -= uc.get("res", 0)
    b["mp"] -= uc.get("mp", 0)
    for k in RES_KEYS:
        b[k] -= uc.get(k, 0)


def _rich(api):
    return api.stock.get("res", 0) > RICH_RES


def _on_own_land(api, u):
    pr = api.provs.get(u.get("prov"), {}) or {}
    return pr.get("owner") == "me" and bool(pr.get("supplied"))


def _net_after(api):
    bud = api.budget or {}
    v = bud.get("net_after_training")
    if v is None:
        v = bud.get("net")
    if v is None:
        v = api.income or 0
    return v


def _own_count(api):
    n = 0
    for pr in api.provs.values():
        if pr.get("owner") == "me":
            n += 1
    return n


def _unit_cap(api, own):
    cap = UNIT_BASE + UNIT_PER_PROV * own
    if api.stock.get("res", 0) > VERY_RICH_RES:
        cap = int(cap * 1.3)
    return cap


def _upkeep_ok(api, n_combat, cap):
    bud = api.budget or {}
    inc = bud.get("income") or api.income or 0
    dl = bud.get("days_left")
    if dl is not None and dl < MIN_DAYS_LEFT:
        return False
    if n_combat >= cap:
        return False
    share = bud.get("upkeep_share")
    if share is not None and share > UPKEEP_CAP:
        return False
    return _net_after(api) >= NET_KEEP * max(inc, 0)


def _refit_weak(api, mem, combat, ids):
    refit = set(i for i in mem.get("refit", []) if i in ids)
    moves = []
    for u in combat:
        i = u["id"]
        s = u.get("str", 100)
        if i in refit:
            if s >= 85:
                refit.discard(i)
        elif s < REFIT_WEAK and u.get("prov") != api.capital and not u.get("path"):
            refit.add(i)
            moves.append(i)
    if moves:
        _ok(api, "move %s P%d" % (_sel(moves), api.capital))
    mem["refit"] = list(refit)
    return refit


def _refit_old(api, refit_set, save):
    if not api.old_units:
        return
    rc = api.refit_cost or {}
    b = _snap(api)
    b["res"] -= save
    cands = [u for u in api.units if u.get("old") and u.get("type") != "rec"
             and not u.get("path") and u["id"] not in refit_set
             and u.get("state") in ("ready", "defending")
             and _on_own_land(api, u)
             and not u.get("dry") and not u.get("at_sea")]
    cands.sort(key=lambda u: (bool(u.get("front")), -u.get("str", 0)))
    picked = []
    for u in cands:
        if len(picked) >= REFIT_PER_TICK:
            break
        c = rc.get(u.get("type"))
        if not c:
            continue
        if b["res"] - c.get("res", 0) < RESERVE:
            continue
        if any(b[k] < c.get(k, 0) for k in RES_KEYS):
            continue
        b["res"] -= c.get("res", 0)
        for k in RES_KEYS:
            b[k] -= c.get(k, 0)
        picked.append(u["id"])
    if picked:
        _ok(api, "refit " + _sel(picked))


def _recruit(api, counts, save, cap):
    n_combat = 0
    for k, v in counts.items():
        if k != "rec":
            n_combat += v
    if not _upkeep_ok(api, n_combat, cap):
        return
    b = _snap(api)
    b["res"] -= save
    can = set(api.can_raise or [])
    wts = {k: w for k, w in WANT.items() if k in can and w > 0}
    if not wts:
        return
    if "rec" in wts and counts.get("rec", 0) < REC_WANT and _can(api, b, "rec", RESERVE):
        if _ok(api, "recruit rec 1 P%d" % api.capital).startswith("ok"):
            _spend(api, b, "rec")
            counts["rec"] = counts.get("rec", 0) + 1
    total_w = sum(wts.values())
    per = RECRUIT_RICH if _rich(api) else RECRUIT_PER_TICK
    for _ in range(per):
        if n_combat >= cap:
            break
        total = sum(counts.get(t, 0) for t in wts)
        best = None
        bd = -1e9
        for typ, w in wts.items():
            if not _can(api, b, typ, RESERVE):
                continue
            d = (w / total_w) * (total + 1) - counts.get(typ, 0)
            if d > bd:
                bd = d
                best = typ
        if best is None:
            break
        if not _ok(api, "recruit %s 1 P%d" % (best, api.capital)).startswith("ok"):
            break
        _spend(api, b, best)
        counts[best] = counts.get(best, 0) + 1
        n_combat += 1


def _research(api, mem):
    mem["save"] = 0
    tree = api.tree or {}
    running = api.research or []
    busy = [r[0] for r in running]
    disc_busy = any(b in tree for b in busy)
    upg_busy = [b for b in busy if b not in tree]
    res = api.stock.get("res", 0)
    inc = api.income if (api.income or 0) > 0 else 0

    if not disc_busy and len(busy) < 2:
        for d in DISC_ORDER:
            info = tree.get(d)
            if not info or info.get("status") != "open":
                continue
            need = info.get("res_now") or (info.get("cost") or {}).get("res", 0)
            if res - need >= RESERVE:
                if _ok(api, "research " + d).startswith("ok"):
                    return
                continue
            gap = need + RESERVE - res
            if inc > 0 and gap / inc <= SAVE_MAX_DAYS:
                mem["save"] = need + RESERVE
                return
            break

    if res < RESEARCH_MIN_RES or upg_busy or len(busy) >= 2:
        return
    if mem.get("save", 0):
        return
    for line in RESEARCH:
        info = (api.tech or {}).get(line) or {}
        if info.get("status") != "open" or info.get("level", 0) >= 3:
            continue
        cost = info.get("cost")
        if not cost:
            continue
        ok = True
        for k, v in cost.items():
            need = v + (RESERVE if k == "res" else 0)
            if api.stock.get(k, 0) < need:
                ok = False
                break
        if ok and _ok(api, "research " + line).startswith("ok"):
            return


def _pact_active(api, f):
    if not f:
        return False
    p = (api.pacts or {}).get(f)
    if not p or p.get("broken_by"):
        return False
    end = p.get("ends")
    return end is None or end > api.t


def _val(api, what, n):
    if what == "res":
        return n * 1.0
    if what == "mp":
        return n * 0.8
    s = api.stock.get(what, 0)
    return n * (0.15 if s > 400 else 1.2)


def _diplomacy(api, mem):
    if api.t % 6:
        return
    for o in list(api.offers_in or []):
        oid = o.get("id")
        if oid is None:
            continue
        if o.get("kind") == "pact":
            _ok(api, "accept %s" % oid)
            continue
        if o.get("kind") == "trade":
            give = o.get("they_give", {}) or {}
            take = o.get("you_give", {}) or {}
            gain = sum(_val(api, k, v) for k, v in give.items())
            cost = sum(_val(api, k, v) for k, v in take.items())
            can = all(api.stock.get(k, 0) >= v for k, v in take.items())
            if "res" in take and api.stock.get("res", 0) - take["res"] < 150:
                can = False
            if can and gain >= cost:
                _ok(api, "accept %s" % oid)
            else:
                _ok(api, "reject %s" % oid)
    pending = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "pact")
    last = mem.setdefault("pact_t", {})
    for f in api.met or []:
        if _pact_active(api, f) or f in pending:
            continue
        if api.t - last.get(f, -10 ** 9) < PACT_RETRY:
            continue
        last[f] = api.t
        _ok(api, "offer %s pact" % f)


def _sell(api, mem):
    if api.t - mem.get("sell_t", -10 ** 9) < SELL_GAP_H:
        return
    if any(o.get("kind") == "trade" for o in (api.offers_out or [])):
        return
    if api.stock.get("rubber", 0) >= 600:
        what = "rubber"
    elif api.stock.get("rare", 0) >= 300:
        what = "rare"
    else:
        return
    n = min(200, int(api.stock.get(what, 0) * 0.3))
    if n < 50:
        return
    for f in api.met or []:
        if not _pact_active(api, f):
            continue
        if _ok(api, "offer %s trade %d %s for %d res" % (f, n, what, n // 2)).startswith("ok"):
            mem["sell_t"] = api.t
            api.count("sell_offer")
            return


def _market(api, mem):
    if not api.met:
        return
    last = mem.setdefault("mkt_last", {})
    for good, keep in MARKET_KEEP.items():
        if api.t - last.get(good, -10 ** 9) < SELL_GAP_H:
            continue
        surplus = api.stock.get(good, 0) - keep
        if surplus < 50:
            continue
        n = min(MARKET_CHUNK, int(surplus * MARKET_FRAC))
        if n < 50:
            continue
        if _ok(api, "sell %s %d" % (good, n)).startswith("ok"):
            last[good] = api.t
            api.count("sell_market")


def _policies(api, mem):
    if api.t - mem.get("pol_t", -10 ** 9) < POLICY_GAP_H:
        return
    people = api.people or {}
    cur = people.get("policies", {}) or {}
    cc = people.get("can_choose", {}) or {}
    want = []
    if "public" in (cc.get("health") or []) and cur.get("health") != "public":
        want.append(("health", "public"))
    if api.mp > 20000 and "light" in (cc.get("service") or []) and cur.get("service") != "light":
        want.append(("service", "light"))
    for area, choice in want:
        if _ok(api, "policy %s %s" % (area, choice)).startswith("ok"):
            mem["pol_t"] = api.t
            return


def _develop(api, mem):
    if api.t - mem.get("dev_t", -10 ** 9) < DEV_GAP_H:
        return
    if _net_after(api) < 10:
        return
    econ = api.economy or {}
    works = econ.get("works", []) or []
    cap_works = DEV_WORKS_RICH if _rich(api) else DEV_WORKS
    if len(works) >= cap_works:
        return
    busy = set(w[1] for w in works if w[0] == "dev")
    best = None
    bv = 0.0
    reserve_extra = 60 if api.stock.get("res", 0) < VERY_RICH_RES else 0
    for pr in econ.get("provs", []) or []:
        p = pr.get("prov")
        if p is None or p in busy:
            continue
        dev = pr.get("dev", 0)
        if dev >= 6 or dev + 1 > pr.get("room", 0):
            continue
        if not pr.get("can_dev"):
            continue
        dc = pr.get("dev_cost") or {}
        c_res = dc.get("res", 1)
        if api.stock.get("res", 0) - c_res < RESERVE + reserve_extra:
            continue
        gain = (pr.get("base", 1) * 0.3 + 0.8) * pr.get("agg", 1)
        v = gain / max(1, c_res)
        if v > bv:
            bv = v
            best = p
    if best is None:
        return
    if _ok(api, "develop P%d" % int(best)).startswith("ok"):
        mem["dev_t"] = api.t
        api.count("develop")


def _build(api, mem):
    if api.t - mem.get("build_t", -10 ** 9) < BUILD_GAP_H:
        return
    if _net_after(api) < 10:
        return
    econ = api.economy or {}
    works = econ.get("works", []) or []
    if len(works) >= 3:
        return
    busy = set(w[1] for w in works if w[0] == "infra")
    best = None
    bv = 0.0
    for pr in econ.get("provs", []) or []:
        p = pr.get("prov")
        if p is None or p in busy or not pr.get("can_infra"):
            continue
        if pr.get("infra", 0) >= 3 or pr.get("dev", 0) < 2:
            continue
        ic = pr.get("infra_cost") or {}
        if api.stock.get("res", 0) - ic.get("res", 0) < RESERVE + 100:
            continue
        v = pr.get("agg", 1) * pr.get("dev", 0) / max(1, ic.get("res", 1))
        if v > bv:
            bv = v
            best = p
    if best is None:
        return
    if _ok(api, "build P%d" % int(best)).startswith("ok"):
        mem["build_t"] = api.t
        api.count("build")


def _depots(api, mem):
    if api.t - mem.get("dep_t", -10 ** 9) < DEPOT_GAP_H:
        return
    deps = api.depots or {}
    if not deps:
        return
    worst_id, worst = max(deps.items(),
                          key=lambda kv: kv[1].get("load", 0) / max(1.0, kv[1].get("capacity", 30)))
    cap = max(1.0, worst.get("capacity", 30))
    if worst.get("load", 0) < DEPOT_LOAD_FRAC * cap:
        return
    if api.stock.get("res", 0) < 150 + RESERVE:
        return
    held = set(int(k) for k in deps.keys())
    wid = int(worst_id)
    cands = []
    for pid, pr in api.provs.items():
        pid = int(pid)
        if pid in held or pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if pr.get("harsh"):
            continue
        nb = pr.get("nbrs", []) or []
        if any(api.provs.get(n, {}).get("owner") in ("enemy", "neutral") for n in nb):
            continue
        own = sum(1 for n in nb if api.provs.get(n, {}).get("owner") == "me")
        if own < 4:
            continue
        cands.append((own, pid))
    cands.sort(reverse=True)
    best = None
    bd = -1
    for own, pid in cands[:30]:
        p = api.path(wid, pid)
        if not p:
            continue
        hops = len(p) - 1
        if 3 <= hops <= 6 and own > bd:
            bd = own
            best = pid
    if best is None:
        return
    if _ok(api, "depot P%d" % best).startswith("ok"):
        mem["dep_t"] = api.t


def _civil(api, combat, refit, neutral):
    used = set()
    recs = [u for u in api.units if u.get("type") == "rec" and not u.get("path")
            and not u.get("at_sea")]
    if api.unexplored:
        pick = [u["id"] for u in recs if not u.get("explore")]
        if pick:
            _ok(api, "explore " + _sel(pick))
    else:
        pick = [u["id"] for u in recs if not u.get("front")]
        if pick:
            _ok(api, "front " + _sel(pick))
    expanders = [u for u in combat if u.get("expand")]
    want = min(EXPAND_WANT, max(neutral, 1) * 2)
    need = want - len(expanders)
    if need > 0:
        cands = [u for u in combat
                 if u["id"] not in refit and not u.get("path")
                 and not u.get("expand") and not u.get("explore")
                 and u.get("state") == "ready"
                 and u.get("str", 0) >= EXPAND_MIN_STR]
        cands.sort(key=lambda u: (bool(u.get("front")), -u.get("str", 0)))
        pick = [u["id"] for u in cands[:min(need, EXPAND_PICK)]]
        if pick:
            _ok(api, "expand " + _sel(pick))
            used.update(pick)
    return used


def _disband(api, combat, refit, used, cap):
    bud = api.budget or {}
    share = bud.get("upkeep_share") or 0
    net = _net_after(api)
    over = len(combat) - cap
    pressed = net < 0 or share > UPKEEP_CAP or over > 0
    if not pressed:
        return
    if net < 0 and api.stock.get("res", 0) < SHORT_RES and over <= 0:
        cands = []
        for u in combat:
            if (u["id"] in refit or u["id"] in used or u.get("path")
                    or u.get("fighting") or u.get("expand") or u.get("explore")
                    or u.get("garrison") or u.get("at_sea")
                    or u.get("state") not in ("ready", "defending")
                    or u.get("prov") == api.capital):
                continue
            far = (api.provs.get(u.get("prov"), {}) or {}).get("cap_dist") or 0
            cands.append((-far, u.get("str", 0), u["id"]))
        cands.sort()
        pick = [c[2] for c in cands[:SHORT_DISBAND_PER_TICK]]
        if pick:
            _ok(api, "disband " + _sel(pick))
            api.count("disband_short", len(pick))
        return
    limit = 100 if over > 0 else DISBAND_BELOW
    cands = [u for u in combat
             if u["id"] not in refit and u["id"] not in used
             and not u.get("path") and not u.get("fighting")
             and not u.get("expand") and not u.get("explore")
             and not u.get("garrison")
             and u.get("state") in ("ready", "defending")
             and u.get("str", 100) < limit
             and u.get("prov") != api.capital]
    cands.sort(key=lambda u: (0 if u.get("old") else 1, u.get("str", 0)))
    pick = [u["id"] for u in cands[:DISBAND_PER_TICK]]
    if pick:
        _ok(api, "disband " + _sel(pick))
        api.count("disband", len(pick))


def _terrain_dfn(prov):
    t = str(prov.get("terrain", "")).lower()
    if "mount" in t:
        return 2.0
    if "hill" in t:
        return 1.5
    if "forest" in t:
        return 1.25
    return 1.0


def _win_p(api, P, adj, sE):
    m = api.model or {}
    if not m or "w" not in m:
        return None
    prov = api.provs.get(P, {})
    sA = sum(u.get("str", 0) for u in adj) + 1.0
    feats = m.get("features", [])
    n = len(adj)
    heavy = sum(1 for u in adj if u.get("type") in ("art", "eng", "arm")) / max(1, n)
    dirs = len(set(u.get("prov") for u in adj))
    bonus = max(u.get("bonus", 0) for u in adj) / 100.0
    rdy = sum(u.get("rdy", 100) for u in adj) / (100.0 * n)
    vals = {
        "log_ratio": math.log(sA / (sE + 1.0)),
        "terrain_dfn": _terrain_dfn(prov),
        "fort": float(prov.get("fort", 0) or 0),
        "city": 1.0 if prov.get("city") else 0.0,
        "bonus": bonus,
        "att_rdy": rdy,
        "heavy_share": heavy,
        "dirs": float(dirs),
    }
    w = m.get("w", [])
    mean = m.get("mean", [0.0] * len(w))
    std = m.get("std", [1.0] * len(w))
    z = m.get("b", 0.0)
    for i, f in enumerate(feats):
        if i >= len(w):
            break
        sd = std[i] if std[i] else 1.0
        z += w[i] * (vals.get(f, mean[i]) - mean[i]) / sd
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _attack(api, mem, combat, refit):
    if api.t % 3:
        return
    prep = mem.setdefault("prep", {})
    em = {}
    for key, e in (api.enemy or {}).items():
        try:
            em[int(key)] = e
        except Exception:
            continue
    for P in list(prep.keys()):
        if P not in em or api.t - prep[P]["t"] > 16:
            del prep[P]
    adjmap = {}
    for u in combat:
        if u["id"] in refit or u.get("expand") or u.get("explore"):
            continue
        if u.get("state") not in ("ready", "defending", "preparing"):
            continue
        if u.get("dry") or u.get("str", 0) < 60:
            continue
        for n in api.provs.get(u.get("prov"), {}).get("nbrs", []) or []:
            adjmap.setdefault(n, []).append(u)
    for P, e in sorted(em.items(), key=lambda kv: kv[1].get("str", 0)):
        sE = e.get("str", 0)
        if sE <= 0 or not e.get("exact", False):
            continue
        prov = api.provs.get(P, {})
        fort = prov.get("fort")
        if fort is None:
            fort = UNKNOWN_FORT
        if _pact_active(api, api.owner_name.get(P)):
            continue
        adj = adjmap.get(P, [])
        if len(adj) < MIN_ADJ:
            continue
        n_art = sum(1 for u in adj if u.get("type") == "art")
        if fort > MAX_FORT and n_art < 3:
            continue
        avg_rdy = sum(u.get("rdy", 100) for u in adj) / len(adj)
        if avg_rdy < MIN_RDY:
            continue
        sA = sum(u.get("str", 0) for u in adj)
        ratio = MIN_RATIO_FORT if fort >= 1 else MIN_RATIO
        if sA < ratio * sE:
            continue
        p = _win_p(api, P, adj, sE)
        if p is None:
            p = 0.0
        if p < MIN_P:
            continue
        ids = [u["id"] for u in adj]
        rec_p = prep.get(P)
        if rec_p is None:
            _ok(api, "prepare %s P%d" % (_sel(ids), P))
            prep[P] = {"t": api.t}
            return
        waited = api.t - rec_p["t"]
        bonus = max(u.get("bonus", 0) for u in adj)
        if waited >= MAX_PREP_H or bonus >= GOOD_BONUS:
            _ok(api, "move %s P%d" % (_sel(ids), P))
            del prep[P]
            api.count("assault")
        return


def tick(api):
    mem = api.mem
    own = _own_count(api)
    neutral = len(api.neutral_border or [])
    if own > mem.get("own_n", 0):
        mem["gain_t"] = api.t
    mem["own_n"] = own
    cap = _unit_cap(api, own)

    combat = [u for u in api.units
              if u.get("type") != "rec" and u.get("dom", 0) == 0 and not u.get("at_sea")]
    ids = set(u["id"] for u in api.units)
    counts = {}
    for u in api.units:
        counts[u.get("type")] = counts.get(u.get("type"), 0) + 1

    for fn in (lambda: _diplomacy(api, mem),
               lambda: _sell(api, mem),
               lambda: _market(api, mem),
               lambda: _policies(api, mem),
               lambda: _develop(api, mem),
               lambda: _build(api, mem),
               lambda: _depots(api, mem)):
        try:
            fn()
        except Exception:
            pass

    refit = set()
    try:
        refit = _refit_weak(api, mem, combat, ids)
    except Exception:
        refit = set(mem.get("refit", []))

    try:
        _research(api, mem)
    except Exception:
        mem["save"] = 0
    save = mem.get("save", 0)

    for fn in (lambda: _refit_old(api, refit, save),
               lambda: _recruit(api, counts, save, cap)):
        try:
            fn()
        except Exception:
            pass

    used = set()
    try:
        used = _civil(api, combat, refit, neutral)
    except Exception:
        pass

    try:
        _disband(api, combat, refit, used, cap)
    except Exception:
        pass

    try:
        _attack(api, mem, combat, refit)
    except Exception:
        pass

    try:
        idle = [u["id"] for u in combat
                if u["id"] not in refit and not u.get("path")
                and u.get("state") == "ready" and not u.get("front")
                and not u.get("expand") and not u.get("explore")
                and u["id"] not in used]
        if idle:
            _ok(api, "front " + _sel(idle))
    except Exception:
        pass

    mem["calls"] = mem.get("calls", 0) + 1
```
