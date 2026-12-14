The step-in asks me to merge the scattered front stacks into a few concentrated armies on the threatened provinces, starting at P439 against P441. The current file only reinforces from rear units, and the rear is nearly empty (one unit), so nothing moves toward the threat while about 390 units sit spread over seven border provinces. I add _concentrate: it ranks own border provinces by enemy strength seen across them, and draws ready units from own border provinces within three steps whose surplus stays above their own threat, capped at 60 units a tick. Units already on a march are skipped. Everything else is unchanged, and the new call sits in the same try/except wrapper as the others, so an error loses only that call.

```python
MIX = {"inf": 0.24, "mil": 0.10, "eng": 0.08, "atg": 0.06, "art": 0.10,
       "mtn": 0.06, "mot": 0.06, "arm": 0.06, "mec": 0.05, "cav": 0.04,
       "grn": 0.04, "hvt": 0.02}
PREF_RES = ["farming", "conscription", "inf.protection", "arm.protection",
            "medicine", "fieldworks", "inf.weapons", "atg.weapons",
            "discipline", "logistics", "drill", "arm.weapons", "art.weapons",
            "mot.mobility", "staffwork", "mec.weapons", "industry",
            "mining", "drilling", "refining"]
DISC_ORDER = ["iron_working", "masonry", "horse_riding", "hillmen", "roads",
              "siege_engines", "pikes_crossbows", "crop_rotation", "stirrup",
              "castles", "banking", "gunpowder", "matchlock", "steam_power",
              "railways", "rifling", "field_engineering", "steel_guns",
              "machine_guns", "combustion", "tanks", "heavy_artillery",
              "anti_tank_guns", "flight", "bombers", "mechanisation",
              "heavy_armour", "assault_rifles", "rocket_artillery",
              "jet_engines", "rocketry", "satellites", "ballistic_missiles",
              "guided_weapons", "composite_armour"]
DISC_SET = set(DISC_ORDER)
AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
DEV_CAP = [3, 3, 4, 5, 6, 6, 6]
INF_CAP = [1, 1, 2, 3, 3, 3, 3]
EXPAND_TYPES = ("inf", "mil", "mtn", "mot", "cav", "eng", "mec", "arm", "grn")
ARMY_PER_PROV = 10
UPKEEP_CAP = 0.45
UPKEEP_DISBAND = 0.95
UPKEEP_REFIT = 0.45
REFIT_MIN_RES = 600
DEPOT_MIN_RES = 600
DEPOT_SAFE_STEPS = 2
DISBAND_PER_TICK = 25
MIN_INCOME_RECRUIT = 8
RES_RESERVE = 150
DISC_MARGIN = 100
MIN_RATIO = 1.8
FORT_EXTRA = 0.5
MIN_ATTACKERS = 8
PREP_HOURS = 24
MAX_STRIKE = 14
GRAB_PER_TICK = 12
GRAB_STR = 40
MAX_REFIT = 6
MAX_REC = 2
MAX_DEPOTS = 4
DEPOT_GAP = 96
HOME_WEIGHT = 4
RETREAT_STR = 40
ECO_EVERY = 6
ECO_MIN_RES = 300
ECO_MAX_WORKS = 4
REINFORCE_PER_TICK = 80
CONCENTRATE = 3
CONC_PER_TICK = 60
CONC_MIN_STR = 2000


def _age_idx(api):
    a = api.age
    if isinstance(a, int):
        return max(0, min(6, a))
    try:
        return AGES.index(a)
    except Exception:
        return 0


def _free(api):
    return api.res - (api.mem.get("reserve") or 0)


def _can(api, t, bud):
    uc = api.unit_costs.get(t)
    if not uc:
        return False
    if bud["res"] < uc.get("res", 0) + RES_RESERVE:
        return False
    if bud["mp"] < uc.get("mp", 0):
        return False
    for k in ("steel", "oil", "rare"):
        if bud[k] < uc.get(k, 0):
            return False
    return True


def _spend(api, t, bud):
    uc = api.unit_costs.get(t, {})
    bud["res"] -= uc.get("res", 0)
    bud["mp"] -= uc.get("mp", 0)
    for k in ("steel", "oil", "rare"):
        bud[k] -= uc.get(k, 0)


def _ids(items):
    out = []
    for x in items:
        out.append(str(x["id"]) if isinstance(x, dict) else str(x))
    return ",".join(out)


def _recruit(api, units, own_n, grow_ok):
    if not grow_ok:
        return
    if api.income < MIN_INCOME_RECRUIT and api.res < 800:
        return
    if len(units) >= ARMY_PER_PROV * max(own_n, 1):
        return
    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    bud = {"res": _free(api), "mp": api.mp,
           "steel": api.stock.get("steel", 0),
           "oil": api.stock.get("oil", 0),
           "rare": api.stock.get("rare", 0)}
    can = set(api.can_raise or [])
    if counts.get("rec", 0) < MAX_REC and "rec" in can and _can(api, "rec", bud):
        if api.cmd("recruit rec P%d" % api.capital).startswith("ok"):
            counts["rec"] = counts.get("rec", 0) + 1
            _spend(api, "rec", bud)
    for _ in range(3):
        total = sum(counts.values()) + 1
        pick = None
        best = -1e9
        for t, w in MIX.items():
            if t not in can or not _can(api, t, bud):
                continue
            d = w * total - counts.get(t, 0)
            if d > best:
                best = d
                pick = t
        if pick is None:
            break
        if not api.cmd("recruit %s P%d" % (pick, api.capital)).startswith("ok"):
            break
        counts[pick] = counts.get(pick, 0) + 1
        _spend(api, pick, bud)


def _disband(api, units, used, share):
    if share < UPKEEP_DISBAND:
        return
    cands = []
    for u in units:
        if u["id"] in used or u.get("path") or u.get("state") != "ready":
            continue
        if u.get("prov") in api.border or u.get("fighting"):
            continue
        if u.get("garrison") or u.get("front") or u.get("expand") or u.get("explore"):
            continue
        if u["type"] == "rec":
            continue
        cands.append(u)
    cands.sort(key=lambda u: u.get("str", 0))
    pick = cands[:DISBAND_PER_TICK]
    if pick:
        if api.cmd("disband " + _ids(pick)).startswith("ok"):
            api.count("disband_order", len(pick))
        for u in pick:
            used.add(u["id"])


def _research(api):
    m = api.mem
    if len(api.research) >= 2:
        return
    busy = set(r[0] for r in api.research)
    busy_disc = any(b in DISC_SET for b in busy)
    slots = 2 - len(api.research)
    tree = api.tree or {}
    pend = m.get("pend")
    if pend and not busy_disc:
        t = tree.get(pend) or {}
        if api.res >= (t.get("res_now") or 0) + DISC_MARGIN:
            api.cmd("research %s" % pend)
        return
    if slots <= 0:
        return
    for line in PREF_RES:
        if slots <= 0:
            return
        if line in busy:
            continue
        t = api.tech.get(line)
        if not t or t.get("status") != "open":
            continue
        cost = t.get("cost") or {}
        if _free(api) < cost.get("res", 0) + 150:
            continue
        ok = True
        for k, v in cost.items():
            if k != "res" and api.stock.get(k, 0) < v:
                ok = False
        if ok and api.cmd("research %s" % line).startswith("ok"):
            slots -= 1


def _economy(api, n):
    if n % ECO_EVERY != 0:
        return
    if _free(api) < ECO_MIN_RES or api.income < 4:
        return
    idx = _age_idx(api)
    dcap = DEV_CAP[idx]
    icap = INF_CAP[idx]
    eco = api.economy or {}
    works = eco.get("works") or []
    if len(works) >= ECO_MAX_WORKS:
        return
    busy = set(w[1] for w in works if len(w) > 1)
    provs = sorted(eco.get("provs") or [], key=lambda x: -(x.get("agg") or 0))
    dev_done = False
    inf_done = False
    for pr in provs:
        p = pr.get("prov")
        if p is None or p in busy:
            continue
        dev = pr.get("dev") or 0
        inf = pr.get("infra") or 0
        if not dev_done and dev < dcap and (pr.get("room") or 0) > dev:
            need_res = 50 * (dev + 1) + 200
            need_coal = 8 * (dev + 1)
            if _free(api) >= need_res and api.stock.get("coal", 0) >= need_coal:
                if api.cmd("develop P%d" % p).startswith("ok"):
                    dev_done = True
                    busy.add(p)
                    continue
        if not inf_done and inf < icap:
            need_res = 30 * (inf + 1) + 200
            need_steel = 6 * (inf + 1)
            if _free(api) >= need_res and api.stock.get("steel", 0) >= need_steel:
                if api.cmd("build P%d" % p).startswith("ok"):
                    inf_done = True
                    busy.add(p)
        if dev_done and inf_done:
            break


def _access(api, n):
    if n % 96 != 36:
        return
    have = set(api.economy.get("access") or [])
    pending = set(o.get("to") for o in api.offers_out)
    for f, pc in (api.pacts or {}).items():
        if pc.get("kind") not in ("pact", "alliance"):
            continue
        if f in have or f in pending:
            continue
        api.cmd("offer %s access" % f)


def _enemy_near(api, p, enemy):
    frontier = set(api.provs.get(p, {}).get("nbrs", []))
    seen = set([p])
    for _ in range(DEPOT_SAFE_STEPS):
        if frontier & enemy:
            return True
        seen |= frontier
        nxt = set()
        for q in frontier:
            for r in api.provs.get(q, {}).get("nbrs", []):
                if r not in seen:
                    nxt.add(r)
        frontier = nxt
    return bool(frontier & enemy)


def _depots(api, own, n):
    cap = api.capital
    dep = api.depots or {}
    home = dep.get(cap)
    enemy = set(p for p, pr in api.provs.items() if pr.get("owner") == "enemy")
    if n % 24 == 0:
        if home is not None and abs((home.get("weight") or 0) - HOME_WEIGHT) > 0.01:
            api.cmd("depot P%d %d" % (cap, HOME_WEIGHT))
        for p, d in dep.items():
            if p == cap:
                continue
            if (d.get("exposed") or d.get("foreign_dist") == 1) and len(dep) > 1:
                api.cmd("depot P%d 0" % p)
                continue
            if abs((d.get("weight") or 0) - 1) > 0.01:
                api.cmd("depot P%d 1" % p)
    if _free(api) < DEPOT_MIN_RES or api.income < 5:
        return
    if api.t - api.mem.get("depot_t", -999) < DEPOT_GAP:
        return
    if len(dep) >= MAX_DEPOTS:
        return
    home_load = (home or {}).get("load") or 0
    if len(dep) >= 2 and home_load < 22:
        return
    cp = api.provs.get(cap, {})
    cx, cy = cp.get("x", 0), cp.get("y0", 0)
    best = None
    for p in own:
        if p in dep or p == cap or p in api.border:
            continue
        pr = api.provs.get(p, {})
        if not pr.get("supplied"):
            continue
        if _enemy_near(api, p, enemy):
            continue
        dist = math.sqrt((pr.get("x", 0) - cx) ** 2 + (pr.get("y0", 0) - cy) ** 2)
        sc = abs(dist - 8.0)
        if best is None or sc < best[0]:
            best = (sc, p)
    if best and api.cmd("depot P%d 1" % best[1]).startswith("ok"):
        api.mem["depot_t"] = api.t


def _refit(api, units, used):
    if api.old_units <= 0 or api.income < 0:
        return
    if api.mem.get("share", 0.0) > UPKEEP_REFIT:
        return
    if _free(api) < REFIT_MIN_RES:
        return
    if api.mem.get("refit_t", -99) > api.t - 4:
        return
    api.mem["refit_t"] = api.t
    cands = []
    for u in units:
        if not (u.get("old") and u.get("state") == "ready"
                and not u.get("path") and u["id"] not in used):
            continue
        p = u.get("prov")
        pr = api.provs.get(p, {})
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if p in api.border:
            continue
        cands.append(u)
    if not cands:
        return
    picked = []
    res_need = 0
    steel_need = 0
    oil_need = 0
    rare_need = 0
    for u in cands:
        if len(picked) >= MAX_REFIT:
            break
        rc = api.refit_cost.get(u["type"], {})
        if _free(api) - res_need - rc.get("res", 0) < REFIT_MIN_RES:
            break
        if api.stock.get("steel", 0) - steel_need < rc.get("steel", 0):
            continue
        if api.stock.get("oil", 0) - oil_need < rc.get("oil", 0):
            continue
        if api.stock.get("rare", 0) - rare_need < rc.get("rare", 0):
            continue
        res_need += rc.get("res", 0)
        steel_need += rc.get("steel", 0)
        oil_need += rc.get("oil", 0)
        rare_need += rc.get("rare", 0)
        picked.append(u)
    if picked:
        api.cmd("refit " + _ids(picked))
        for u in picked:
            used.add(u["id"])


def _reinforce(api, units, used):
    border = api.border or {}
    threat = {}
    for b in border:
        s = 0.0
        for nb in api.provs.get(b, {}).get("nbrs", []):
            if api.provs.get(nb, {}).get("owner") != "enemy" or _at_peace(api, nb):
                continue
            e = api.enemy.get(nb)
            if e:
                s += e.get("str", 0) or 0
        if s > 0:
            threat[b] = s
    if not threat:
        return
    have = {}
    for u in units:
        p = u.get("prov")
        if p in threat:
            have[p] = have.get(p, 0) + u.get("str", 0)
    need = {}
    for b, s in threat.items():
        short = s * 1.5 - have.get(b, 0)
        if short > 0:
            need[b] = short
    if not need:
        return
    pool = [u for u in units if u["id"] not in used and u.get("prov") not in border
            and not u.get("path") and not u.get("fighting") and u.get("state") == "ready"
            and u["type"] != "rec" and not u.get("explore") and not u.get("expand")]
    pool.sort(key=lambda u: -u.get("str", 0))
    k = 0
    sent = 0
    for b in sorted(need, key=lambda x: -need[x])[:CONCENTRATE]:
        grp = []
        short = need[b]
        while k < len(pool) and short > 0 and sent < REINFORCE_PER_TICK:
            u = pool[k]
            k += 1
            grp.append(u)
            short -= u.get("str", 0)
            sent += 1
        if grp and api.cmd("move %s P%d" % (_ids(grp), b)).startswith("ok"):
            for u in grp:
                used.add(u["id"])
        if k >= len(pool) or sent >= REINFORCE_PER_TICK:
            break


def _hop_donors(api, h, own, depth):
    dist = {h: 0}
    frontier = [h]
    for d in range(1, depth + 1):
        nxt = []
        for q in frontier:
            for r in api.provs.get(q, {}).get("nbrs", []):
                if r in dist or r not in own:
                    continue
                dist[r] = d
                nxt.append(r)
        frontier = nxt
    return dist


def _concentrate(api, units, used):
    border = api.border or {}
    if not border:
        return
    own = set(p for p, pr in api.provs.items() if pr.get("owner") == "me")
    threat = {}
    for b in border:
        s = 0.0
        for nb in api.provs.get(b, {}).get("nbrs", []):
            if api.provs.get(nb, {}).get("owner") != "enemy" or _at_peace(api, nb):
                continue
            e = api.enemy.get(nb)
            if e:
                s += e.get("str", 0) or 0
        if s > 0:
            threat[b] = s
    if not threat:
        return
    have = {}
    byprov = {}
    for u in units:
        p = u.get("prov")
        if p in border:
            have[p] = have.get(p, 0) + (u.get("str", 0) or 0)
            byprov.setdefault(p, []).append(u)
    hot = sorted(threat, key=lambda b: -(threat[b] / max(have.get(b, 0), 1.0)))
    moved = 0
    for h in hot[:CONCENTRATE]:
        short = threat[h] * 1.5 - have.get(h, 0)
        if short <= 0 or moved >= CONC_PER_TICK:
            continue
        dist = _hop_donors(api, h, own, 3)
        donors = sorted((b for b in dist if b != h and b in border), key=lambda b: dist[b])
        for b in donors:
            if short <= 0 or moved >= CONC_PER_TICK:
                break
            surplus = have.get(b, 0) - max(threat.get(b, 0) * 1.5, CONC_MIN_STR)
            if surplus <= 0:
                continue
            grp = []
            taken = 0
            for u in byprov.get(b, []):
                if moved + len(grp) >= CONC_PER_TICK or surplus <= 0 or short <= 0:
                    break
                if u["id"] in used or u.get("path") or u.get("fighting") or u.get("state") != "ready":
                    continue
                if u["type"] == "rec" or u.get("garrison") or u.get("explore") or u.get("expand"):
                    continue
                s = u.get("str", 0) or 0
                grp.append(u)
                surplus -= s
                short -= s
                taken += s
            if grp and api.cmd("move %s P%d" % (_ids(grp), h)).startswith("ok"):
                for u in grp:
                    used.add(u["id"])
                moved += len(grp)
                have[b] = have.get(b, 0) - taken
                have[h] = have.get(h, 0) + taken


def _at_peace(api, prov):
    f = (api.owner_name or {}).get(prov)
    if f is None:
        return False
    return f in (api.pacts or {})


def _attackers(api, tgt, units):
    nb = api.provs.get(tgt, {}).get("nbrs", [])
    out = []
    for u in units:
        if u.get("prov") not in nb:
            continue
        if api.provs.get(u.get("prov"), {}).get("owner") != "me":
            continue
        if u.get("path") or u.get("type") == "rec":
            continue
        if u.get("state") not in ("ready", "preparing"):
            continue
        if u.get("str", 0) < 75 or u.get("rdy", 0) < 80:
            continue
        out.append(u)
    return out


def _odds(att, es):
    if es is None:
        return 0.0
    s = sum(u.get("str", 0) for u in att)
    return s / max(float(es), 1.0)


def _need(api, tgt):
    fort = api.provs.get(tgt, {}).get("fort") or 0
    return MIN_RATIO + (FORT_EXTRA if fort >= 2 else 0.0)


def _free_rec(units, used):
    for u in units:
        if u["id"] in used:
            continue
        if u["type"] == "rec" and u.get("state") == "ready" and not u.get("path") \
                and not u.get("explore"):
            return u
    return None


def _stage_rec(api, units, att, used):
    r = _free_rec(units, used)
    if r is None or not att:
        return
    dest = att[0].get("prov")
    if dest is not None and r.get("prov") != dest:
        api.cmd("move %d P%d" % (r["id"], dest))
        used.add(r["id"])


def _strike(api, units, used):
    m = api.mem
    prep = m.get("prep")
    if prep:
        tgt, t0, ids = prep
        if api.provs.get(tgt, {}).get("owner") == "me":
            m["prep"] = None
            return
        if api.t - t0 < PREP_HOURS:
            for i in ids:
                used.add(i)
            return
        m["prep"] = None
        byid = dict((u["id"], u) for u in units)
        alive = [byid[i] for i in ids if i in byid]
        if not alive:
            return
        att = _attackers(api, tgt, alive)
        es = api.enemy.get(tgt, {}).get("str")
        if len(att) >= MIN_ATTACKERS and _odds(att, es) >= _need(api, tgt) * 0.9 \
                and not _at_peace(api, tgt):
            api.cmd("move %s P%d" % (_ids(att), tgt))
        else:
            api.cmd("hold %s" % _ids(alive))
        for u in alive:
            used.add(u["id"])
        return

    own = [p for p, pr in api.provs.items() if pr.get("owner") == "me"]
    cands = set()
    for p in own:
        for nb in api.provs[p].get("nbrs", []):
            pr = api.provs.get(nb)
            if pr and pr.get("owner") == "enemy" and not _at_peace(api, nb):
                cands.add(nb)
    best = None
    for tgt in cands:
        es = api.enemy.get(tgt, {}).get("str")
        if es is None:
            continue
        att = _attackers(api, tgt, units)
        if len(att) < MIN_ATTACKERS:
            continue
        r = _odds(att, es)
        if r >= _need(api, tgt) and (best is None or r > best[0]):
            best = (r, tgt, att)
    if best:
        r, tgt, att = best
        att = att[:MAX_STRIKE]
        ids = [u["id"] for u in att]
        _stage_rec(api, units, att, used)
        api.cmd("prepare %s P%d" % (_ids(ids), tgt))
        m["prep"] = (tgt, api.t, ids)
        for i in ids:
            used.add(i)


def _targets(api):
    own = [p for p, pr in api.provs.items() if pr.get("owner") == "me"]
    seen = set()
    out = []
    cap = api.provs.get(api.capital, {})
    cx, cy = cap.get("x", 0), cap.get("y0", 0)
    for p in own:
        for nb in api.provs[p].get("nbrs", []):
            if nb in seen:
                continue
            seen.add(nb)
            pr = api.provs.get(nb)
            if not pr or pr.get("owner") != "neutral":
                continue
            d = (pr.get("x", 0) - cx) ** 2 + (pr.get("y0", 0) - cy) ** 2
            if pr.get("harsh"):
                d += 1000000
            out.append((d, nb))
    out.sort()
    return [nb for d, nb in out]


def _grab(api, units, used):
    m = api.mem
    claims = m.get("claims", {})
    byid = dict((u["id"], u) for u in units)
    live = {}
    for k, (tgt, t0) in claims.items():
        u = byid.get(int(k))
        if not u or api.provs.get(tgt, {}).get("owner") == "me":
            continue
        if api.t - t0 > 96:
            continue
        if not u.get("path") and u.get("prov") != tgt:
            continue
        live[k] = (tgt, t0)
    claimed = set(v[0] for v in live.values())
    targets = [t for t in _targets(api) if t not in claimed]
    if targets:
        cands = [u for u in units if u.get("state") == "ready" and not u.get("path")
                 and u["type"] in EXPAND_TYPES and not u.get("explore")
                 and u["id"] not in used and u.get("prov") not in api.border
                 and u.get("str", 0) >= GRAB_STR]
        cands.sort(key=lambda u: -u.get("str", 0))
        k = 0
        made = 0
        for tgt in targets:
            if made >= GRAB_PER_TICK or k >= len(cands):
                break
            u = cands[k]
            k += 1
            if api.cmd("move %d P%d" % (u["id"], tgt)).startswith("ok"):
                live[str(u["id"])] = (tgt, api.t)
                used.add(u["id"])
                made += 1
                api.count("grab_order")
    m["claims"] = live


def _defence(api, units, used, n):
    bord = api.border
    fort_ids, rest_ids, back = [], [], []
    for u in units:
        if u["id"] in used or u["type"] == "rec":
            continue
        if u.get("path") or u.get("state") != "ready":
            continue
        p = u.get("prov")
        if p in bord:
            if u.get("str", 0) < RETREAT_STR:
                back.append(u)
            elif (api.provs.get(p, {}).get("fort") or 0) < 2:
                fort_ids.append(u["id"])
            else:
                rest_ids.append(u["id"])
        else:
            rest_ids.append(u["id"])
    for u in back:
        api.cmd("move %d P%d" % (u["id"], api.capital))
        used.add(u["id"])
    if fort_ids:
        api.cmd("fortify " + _ids(fort_ids))
    if rest_ids and n % 2 == 0:
        api.cmd("hold " + _ids(rest_ids))


def _diplomacy(api, n):
    for o in list(api.offers_in):
        oid = o.get("id")
        if o.get("kind") == "pact":
            api.cmd("accept %s" % oid)
            continue
        if o.get("kind") == "trade":
            give = o.get("you_give", {})
            ok = True
            for k, v in give.items():
                if k in ("steel", "oil"):
                    if api.stock.get(k, 0) < v + 100:
                        ok = False
                elif k == "res":
                    if v > 150 or _free(api) - v < RES_RESERVE:
                        ok = False
                else:
                    ok = False
            if ok:
                api.cmd("accept %s" % oid)
    if n % 36 == 0:
        pending = set(o.get("to") for o in api.offers_out)
        for f in api.met:
            if f in api.pacts or f in pending:
                continue
            api.cmd("offer %s pact 240" % f)
    if n % 192 == 0:
        for f in api.met:
            api.cmd("say %s Scandia keeps its pacts and takes only free land." % f)


def tick(api):
    m = api.mem
    n = m.get("n", 0) + 1
    m["n"] = n
    units = api.units
    own = set(p for p, pr in api.provs.items() if pr.get("owner") == "me")
    used = set()

    tree = api.tree or {}
    pend = None
    for d in DISC_ORDER:
        t = tree.get(d)
        if t and t.get("status") == "open":
            pend = d
            break
    busy_disc = any(r[0] in DISC_SET for r in (api.research or []))
    m["pend"] = pend if not busy_disc else None
    if pend and not busy_disc:
        m["reserve"] = (tree.get(pend, {}).get("res_now") or 0) + DISC_MARGIN
    else:
        m["reserve"] = 0

    try:
        b = api.budget or {}
    except Exception:
        b = {}
    share = b.get("upkeep_share") or 0.0
    net_t = b.get("net_after_training")
    m["share"] = share
    grow_ok = share < UPKEEP_CAP and (net_t is None or net_t > 0)

    for fn, args in ((_diplomacy, (api, n)), (_access, (api, n)),
                     (_research, (api,)), (_economy, (api, n)),
                     (_recruit, (api, units, len(own), grow_ok)),
                     (_disband, (api, units, used, share)),
                     (_depots, (api, own, n))):
        try:
            fn(*args)
        except Exception:
            pass
    try:
        if api.unexplored:
            ex = [u for u in units if u["type"] == "rec" and u.get("state") == "ready"
                  and not u.get("path") and not u.get("explore")][:MAX_REC]
            if ex:
                api.cmd("explore " + _ids(ex))
                for u in ex:
                    used.add(u["id"])
    except Exception:
        pass
    for fn, args in ((_strike, (api, units, used)),
                     (_refit, (api, units, used)),
                     (_reinforce, (api, units, used)),
                     (_concentrate, (api, units, used)),
                     (_grab, (api, units, used)),
                     (_defence, (api, units, used, n))):
        try:
            fn(*args)
        except Exception:
            pass
    try:
        if n % 12 == 0:
            core = ("inf", "mtn", "mil", "atg", "mec", "arm", "hvt", "art", "grn", "eng")
            new = [str(u["id"]) for u in units if u.get("prov") in api.border
                   and not u.get("group") and u["type"] in core]
            if new:
                if not m.get("grp"):
                    api.cmd("group line " + ",".join(new))
                    m["grp"] = True
                else:
                    api.cmd("group line + " + ",".join(new))
    except Exception:
        pass

    m["calls"] = n
```
