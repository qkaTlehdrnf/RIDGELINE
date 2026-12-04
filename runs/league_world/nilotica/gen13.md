**Reasoning:** The last war ended with all 31 places but ours eliminated (0 provinces). Depot losses were decisive: six depots fell in sequence, taking 100% of the treasury at the end. Assaults also failed badly (1 of 85 taken). The depot logic keeps opening depots at distance 3 from the enemy, and it never closes exposed ones. I'll make three changes, all grounded in those losses:

1. Open new depots only at distance 4 or more from enemy land.
2. Close depots that sit next to enemy land (`foreign_dist` 1) when other safe depots exist, so the treasury moves inland.
3. Adopt public health once sanitation is known and income allows, a choice the rules offer with no stated downside beyond cost.

Attack thresholds, recruitment, and research stay as before, so this rewrite changes only what the war showed was failing.

```python
INF = ("inf", "mil", "mtn", "mot", "cav")
ARMOURED = ("arm", "hvt", "mec")
LINES = [
    "farming", "conscription", "industry", "inf.protection", "fieldworks",
    "logistics", "art.weapons", "mining", "medicine", "drill", "discipline",
    "inf.weapons", "arm.protection", "arm.weapons", "atg.weapons",
    "mtn.protection", "mot.mobility", "mot.weapons", "hvt.protection",
    "hvt.weapons", "mec.protection", "staffwork",
]
DISC = [
    "roads", "iron_working", "masonry", "crop_rotation", "banking", "irrigation",
    "pikes_crossbows", "horse_riding", "siege_engines", "castles", "stirrup",
    "hillmen", "galleys", "trebuchet", "gunpowder", "matchlock", "sailing",
    "steam_power", "sanitation", "vaccination", "public_schooling", "railways",
    "navigation", "ships_of_the_line", "rifling", "field_engineering", "steel_guns",
    "combustion", "machine_guns", "ironclads", "tanks", "flight", "heavy_artillery",
    "submarines", "bombers", "anti_tank_guns", "mechanisation", "heavy_armour",
    "assault_rifles", "rocket_artillery", "jet_engines", "carriers", "dreadnoughts",
    "fertiliser", "antibiotics", "green_revolution", "contraception",
    "rocketry", "satellites", "ballistic_missiles", "guided_weapons", "composite_armour",
]
TERRAIN_DFN = {"forest": 1.25, "hill": 1.5, "mountain": 2.0}
TREASURY_RESERVE = 300


def _ids(lst):
    return ",".join(str(u["id"]) for u in lst)


def _bon(u):
    b = u.get("bonus", 0) or 0
    return b * 100 if b <= 1 else b


def _ok(api, t, n=1):
    c = api.costs.get(t, (0, 0))
    uc = api.unit_costs.get(t, {}) or {}
    mp_need = uc.get("mp", c[1]) or 0
    if api.res < c[0] * n + 150 or api.mp < mp_need * n * 1.1:
        return False
    st = api.stock
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < uc.get(k, 0) * n:
            return False
    return True


def _affordable(api, c, extra=300):
    for k, v in (c or {}).items():
        if k == "res":
            if api.res < v + extra:
                return False
        elif api.stock.get(k, 0) < v:
            return False
    return True


def _pick(api, counts, total, armour):
    can = api.can_raise or []
    oil = api.stock.get("oil", 0)
    steel = api.stock.get("steel", 0)
    rich = oil >= 800 and steel >= 400
    prio = []
    rec_target = 6 if api.t < 400 else 2
    if counts.get("rec", 0) < rec_target and total >= 4:
        prio.append("rec")
    if counts.get("art", 0) < 0.10 * total:
        prio.append("art")
    if armour and counts.get("atg", 0) < 0.08 * total:
        prio.append("atg")
    arm_share = 0.20 if rich else (0.10 if oil >= 200 else 0.0)
    mot_share = 0.15 if rich else (0.08 if oil >= 150 else 0.0)
    hvt_share = 0.05 if (rich and total >= 60) else 0.0
    if total >= 30 and counts.get("arm", 0) < arm_share * total:
        prio.append("arm")
    if total >= 30 and counts.get("mot", 0) < mot_share * total:
        prio.append("mot")
    if hvt_share and counts.get("hvt", 0) < hvt_share * total:
        prio.append("hvt")
    if total >= 60 and counts.get("eng", 0) < 0.05 * total:
        prio.append("eng")
    prio.append("inf")
    for t in prio:
        if t in can and _ok(api, t):
            return t
    return None


def _may_recruit(api, total):
    if total < 20:
        return True
    if api.income < 15:
        return False
    b = api.budget or {}
    share = b.get("upkeep_share", 0) or 0
    if share > 0.7:
        return False
    nat = b.get("net_after_training")
    if nat is not None and nat < 0:
        return False
    return total < 30 + 3 * api.income


def _refit(api):
    try:
        if api.t % 48 != 0 or (api.old_units or 0) <= 0:
            return
        if api.res < 1500 or api.income < 30:
            return
        border = api.border or {}
        rc = api.refit_cost or {}
        cands = []
        for u in api.units:
            if not u.get("old") or u.get("state") != "ready":
                continue
            if u.get("dom", 0) != 0 or u.get("at_sea"):
                continue
            pr = api.provs.get(u["prov"]) or {}
            if pr.get("owner") != "me" or not pr.get("supplied"):
                continue
            if u["prov"] in border:
                continue
            cands.append(u)
        ids = []
        res_used = 0
        st_used = {"steel": 0, "oil": 0, "rare": 0}
        for u in cands[:40]:
            c = rc.get(u["type"], {}) or {}
            if api.res - res_used - c.get("res", 0) < 800:
                break
            short = False
            for k in ("steel", "oil", "rare"):
                if api.stock.get(k, 0) - st_used[k] < c.get(k, 0):
                    short = True
            if short:
                continue
            res_used += c.get("res", 0)
            for k in ("steel", "oil", "rare"):
                st_used[k] += c.get(k, 0)
            ids.append(u)
        if ids:
            api.cmd("refit " + _ids(ids))
    except Exception:
        pass


def _dig(api):
    try:
        if api.t % 24 != 0:
            return
        border = api.border or {}
        cands = []
        for u in api.units:
            if u["type"] == "rec" or u.get("state") != "ready":
                continue
            if u.get("path") or u.get("plan", -1) not in (-1, None):
                continue
            if u["prov"] not in border or not u.get("front"):
                continue
            pr = api.provs.get(u["prov"]) or {}
            if (pr.get("fort") or 0) >= 2:
                continue
            if u.get("rdy", 0) < 60:
                continue
            cands.append(u)
        if len(cands) >= 6:
            api.cmd("fortify " + _ids(cands[:60]))
    except Exception:
        pass


def _depot_guard(api):
    # Treasury safety: close a depot that lies next to enemy land while another
    # depot sits safely inland. The capital depot is never closed.
    try:
        if api.t % 48 != 0:
            return
        deps = api.depots or {}
        if len(deps) <= 1:
            return
        for pid, d in deps.items():
            fd = d.get("foreign_dist")
            if pid == api.capital or fd is None or fd > 1:
                continue
            safe = [q for q, e in deps.items()
                    if q != pid and (e.get("foreign_dist") is None or e.get("foreign_dist") >= 3)]
            if safe:
                if str(api.cmd("depot P%d 0" % pid)).startswith("ok"):
                    api.count("depot_close")
                return
    except Exception:
        pass


def _depots(api):
    # Spread the treasury: one more depot every 96 h, interior land only (4+ steps from enemy).
    try:
        if api.t < 96 or api.t % 96 != 0:
            return
        deps = api.depots or {}
        if len(deps) >= 5 or api.res < 600:
            return
        for d in deps.values():
            if (d.get("opens_in") or 0) > 0:
                return
        provs = api.provs or {}
        dist = {}
        q = []
        for pid, pr in provs.items():
            if pr.get("owner") == "enemy":
                dist[pid] = 0
                q.append(pid)
        i = 0
        while i < len(q):
            p = q[i]
            i += 1
            d0 = dist[p]
            if d0 >= 6:
                continue
            for n in (provs.get(p) or {}).get("nbrs", []) or []:
                if n not in dist:
                    dist[n] = d0 + 1
                    q.append(n)
        have = set(int(k) for k in deps.keys())
        best, bestkey = None, None
        for pid, pr in provs.items():
            if pr.get("owner") != "me" or not pr.get("supplied"):
                continue
            if pid in have or pr.get("harsh"):
                continue
            dd = min(dist.get(pid, 6), 6)
            if dd < 4:
                continue
            key = (dd, 1 if pr.get("city") else 0, pr.get("mp", 0) or 0)
            if bestkey is None or key > bestkey:
                best, bestkey = pid, key
        if best is not None:
            if str(api.cmd("depot P%d 1" % best)).startswith("ok"):
                api.count("depot")
    except Exception:
        pass


def _people_policy(api):
    # Public health once sanitation is known and the purse can carry its daily cost.
    try:
        if api.t % 240 != 0:
            return
        if "sanitation" not in (api.known or []):
            return
        if api.income < 150:
            return
        pp = api.people or {}
        pol = pp.get("policies") or {}
        can = pp.get("can_choose") or {}
        if pol.get("health") == "none" and "public" in (can.get("health") or []):
            api.cmd("policy health public")
    except Exception:
        pass


def _garrison(api):
    # Put some infantry on restless provinces so unheld land does not rise.
    try:
        if api.t % 24 != 0:
            return
        rest = (api.people or {}).get("restless") or []
        if not rest:
            return
        have = sum(1 for u in api.units if u.get("garrison"))
        need = min(len(rest), 60) - have
        if need <= 0:
            return
        cands = []
        for u in api.units:
            if u["type"] not in INF or u.get("state") != "ready" or u.get("path"):
                continue
            if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
                continue
            cands.append(u)
        take = cands[:need]
        if take:
            api.cmd("garrison " + _ids(take))
            api.count("garrison", len(take))
    except Exception:
        pass


def _economy(api):
    # Only spend where the economy itself says the next level is open and affordable.
    try:
        if api.t % 24 != 0 or api.res < 900:
            return
        eco = api.economy or {}
        works = eco.get("works") or []
        if len(works) >= 3:
            return
        busy = set(w[1] for w in works if len(w) > 1)
        best, dev_pick = -1.0, None
        best_i, infra_pick = -1.0, None
        for r in eco.get("provs") or []:
            p = r.get("prov")
            if p is None or p in busy:
                continue
            score = (r.get("agg", 1.0) or 1.0) * ((r.get("yield_now", 0) or 0) + 1.0)
            dev = r.get("dev", 0) or 0
            room = r.get("room", 0) or 0
            if r.get("can_dev") and dev + 1 <= room:
                if score > best:
                    best, dev_pick = score, p
            if r.get("can_infra") and (r.get("infra", 0) or 0) < 3:
                if score > best_i:
                    best_i, infra_pick = score, p
        if dev_pick is not None:
            if str(api.cmd("develop P%d" % dev_pick)).startswith("ok"):
                api.count("develop")
        if infra_pick is not None and infra_pick != dev_pick:
            if str(api.cmd("build P%d" % infra_pick)).startswith("ok"):
                api.count("build")
    except Exception:
        pass


def _p_take(api, n, lst, nd, ours, es):
    md = api.model or {}
    if not md or not md.get("w"):
        return None
    try:
        feats = md.get("features", [])
        mean = md.get("mean", [])
        std = md.get("std", [])
        w = md.get("w", [])
        terr = str(nd.get("terrain", ""))
        tdfn = 1.0
        for k, v in TERRAIN_DFN.items():
            if k in terr:
                tdfn = v
        fort = nd.get("fort", 0) or 0
        heavy = sum(1 for u in lst if u["type"] in ("art", "eng", "arm")) / float(len(lst))
        rdy = sum(u.get("rdy", 0) for u in lst) / float(len(lst)) / 100.0
        bon = max(_bon(u) for u in lst) / 100.0
        dirs = 0
        for k in nd.get("nbrs", []):
            if (api.provs.get(k) or {}).get("owner") == "me":
                dirs += 1
        vals = {
            "log_ratio": math.log((ours + 1.0) / (es + 1.0)),
            "terrain_dfn": tdfn,
            "fort": fort,
            "city": 1.0 if nd.get("city") else 0.0,
            "bonus": bon,
            "att_rdy": rdy,
            "heavy_share": heavy,
            "dirs": dirs,
        }
        s = md.get("b", 0.0)
        for i, f in enumerate(feats):
            if f in vals and i < len(w) and i < len(mean) and i < len(std):
                s += w[i] * (vals[f] - mean[i]) / (std[i] or 1.0)
        s = max(-40.0, min(40.0, s))
        return 1.0 / (1.0 + math.exp(-s))
    except Exception:
        return None


def _border_factions(api):
    out = set()
    try:
        for p in (api.border or {}):
            pr = api.provs.get(p)
            if not pr:
                continue
            for n in pr.get("nbrs", []):
                f = (api.owner_name or {}).get(n)
                if f:
                    out.add(f)
    except Exception:
        pass
    return out


def _accept_pacts(api):
    try:
        border = _border_factions(api)
        for o in (api.offers_in or []):
            if o.get("kind") != "pact":
                continue
            frm = o.get("frm")
            dated = o.get("hours") is not None
            if dated or frm not in border:
                api.cmd("accept %s" % o.get("id"))
    except Exception:
        pass


def _pacts(api):
    try:
        m = api.mem
        pt = m.setdefault("pact_try", {})
        pending = set(o.get("to") for o in (api.offers_out or []))
        for f in api.met or []:
            if f in (api.pacts or {}) or f in pending:
                continue
            if api.t < 72:
                continue
            if api.t - pt.get(f, -10**9) < 96:
                continue
            pt[f] = api.t
            api.cmd("offer %s pact" % f)
    except Exception:
        pass


def _discover(api):
    try:
        m = api.mem
        if api.t < m.get("disc_free", 0):
            return
        if len(api.research or []) >= 2:
            return
        tree = api.tree or {}
        for d in DISC:
            info = tree.get(d) or {}
            if info.get("status") != "open":
                continue
            need = info.get("res_now") or (info.get("cost") or {}).get("res", 0) or 0
            if api.res < need + TREASURY_RESERVE:
                continue
            r = api.cmd("research %s" % d)
            if str(r).startswith("ok"):
                m["disc_free"] = api.t + int(info.get("hours", 120) or 120)
                return
    except Exception:
        pass


def tick(api):
    m = api.mem
    units = api.units or []

    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    total = len(units)

    armour = False
    for v in (api.enemy or {}).values():
        ty = str(v.get("types", ""))
        if any(a in ty for a in ARMOURED):
            armour = True

    over = (api.people or {}).get("over", 0) or 0

    _refit(api)
    _dig(api)
    _depot_guard(api)
    _depots(api)
    _garrison(api)
    _people_policy(api)

    # Recruit (up to 3 per tick), only kinds the tree allows and upkeep allows
    try:
        if _may_recruit(api, total):
            for _ in range(3):
                pick = _pick(api, counts, total, armour)
                if not pick:
                    break
                r = api.cmd("recruit %s P%d" % (pick, api.capital))
                if not str(r).startswith("ok"):
                    break
                counts[pick] = counts.get(pick, 0) + 1
                total += 1
    except Exception:
        pass

    # Assign idle units
    try:
        idle = [u for u in units
                if u.get("state") == "ready" and not u.get("path")
                and not (u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"))]
        scouts = [u for u in idle if u["type"] == "rec"]
        inf_u = [u for u in idle if u["type"] in INF]
        heavy = [u for u in idle if u["type"] not in INF and u["type"] != "rec"]
        free_land = bool(api.neutral_border) and api.t < 1500 and over < 0.25
        if scouts:
            api.cmd("explore " + _ids(scouts))
        if inf_u:
            if free_land:
                api.cmd("expand " + _ids(inf_u))
            else:
                api.cmd("front " + _ids(inf_u))
        if heavy:
            if free_land:
                api.cmd("expand " + _ids(heavy))
            else:
                api.cmd("front " + _ids(heavy))
    except Exception:
        pass

    # Attacks: only with a clear superiority
    try:
        if api.stock.get("res", 0) >= 80:
            by_prov = {}
            for u in units:
                if (u.get("state") in ("ready", "preparing") and u.get("str", 0) >= 60
                        and u.get("rdy", 0) >= 70 and not u.get("path")
                        and not u.get("expand") and not u.get("explore")
                        and u["type"] != "rec"):
                    by_prov.setdefault(u["prov"], []).append(u)
            pacts = api.pacts or {}
            owners = api.owner_name or {}
            done = False
            for p, lst in by_prov.items():
                if done:
                    break
                pr = api.provs.get(p)
                if not pr:
                    continue
                for n in pr.get("nbrs", []):
                    nd = api.provs.get(n)
                    if not nd or nd.get("owner") == "me" or nd.get("who", -1) == -1:
                        continue
                    if owners.get(n) in pacts:
                        continue
                    e = (api.enemy or {}).get(n)
                    if e is None:
                        continue
                    es = e.get("str", 0)
                    ours = sum(u.get("str", 0) for u in lst)
                    fort = nd.get("fort", 0) or 0
                    n_art = sum(1 for u in lst if u["type"] == "art")
                    if fort >= 4:
                        continue
                    if fort >= 2 and n_art < 2:
                        continue
                    if fort >= 3 and n_art < 3:
                        continue
                    p_take = _p_take(api, n, lst, nd, ours, es)
                    thresh = 0.55 if fort <= 1 else 0.70
                    if p_take is not None:
                        if p_take < thresh:
                            continue
                    else:
                        need = 2.5 * es + 80 if fort < 2 else 4.0 * es + 150
                        if ours < need:
                            continue
                    planned = [u for u in lst if u.get("plan") == n]
                    if planned:
                        avg = sum(_bon(u) for u in planned) / len(planned)
                        if avg >= 30:
                            api.cmd("move %s P%d" % (_ids(planned), n))
                            done = True
                            break
                        continue
                    free = [u for u in lst if u.get("plan", -1) in (-1, None)]
                    if free:
                        api.cmd("prepare %s P%d" % (_ids(free), n))
                        done = True
                        break
    except Exception:
        pass

    # Research (kept behind a treasury reserve)
    try:
        _discover(api)
        n_active = len(api.research or [])
        active = set(r[0] for r in (api.research or []))
        if n_active < 2 and api.res > TREASURY_RESERVE:
            for line in LINES:
                if n_active >= 2:
                    break
                if line in active:
                    continue
                if "." in line and line.split(".")[0] not in counts:
                    continue
                info = (api.tech or {}).get(line)
                if not info or info.get("status") != "open":
                    continue
                c = info.get("cost") or {}
                if not _affordable(api, c):
                    continue
                r = api.cmd("research %s" % line)
                if str(r).startswith("ok"):
                    active.add(line)
                    n_active += 1
    except Exception:
        pass

    _economy(api)

    _accept_pacts(api)
    _pacts(api)

    m["calls"] = m.get("calls", 0) + 1
```

```feedback
Depot losses decided the last war: six depots fell in sequence and the treasury went with them. Useful additions: a way to see which depots are exposed before the enemy reaches them (api.depots foreign_dist exists, but a 'would this depot be cut or taken' forecast would help). Assault outcomes were the other weak point: the plan-bonus and readiness numbers were not enough to predict failures, and api.model's fit seems to be from earlier worlds. A per-assault summary in api.losses or api.army would make tuning faster. The policy command help could list which choices are open with their current costs in one line; I had to read api.people to find out.
```

REVIEW: standard