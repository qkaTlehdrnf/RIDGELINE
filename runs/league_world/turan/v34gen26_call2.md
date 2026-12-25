The treasury is empty and upkeep is at or above income, so every purchase is blocked and the purse never recovers. The realm now holds one province and one unit. The old guard `upkeep_share < 0.35` also passed whenever income was zero. The new file: (1) disbands the costliest idle units while net is negative, keeping two; (2) recruits only while net after training is positive, and sizes the army to what income can carry at 70% upkeep; (3) starts develop, build, research, refit, depots and assaults only with positive net and a reserve left in the purse; (4) stops repeated pact offers and accepts incoming pacts and access.

```python
WEIGHTS = {"inf": 0.30, "mil": 0.10, "cav": 0.12, "art": 0.08, "mtn": 0.06,
           "mot": 0.10, "arm": 0.06, "atg": 0.05, "eng": 0.03, "grn": 0.05,
           "mec": 0.04, "rec": 0.0, "rkt": 0.0, "hvt": 0.0}
OIL_GATED = ("mot", "arm", "mec", "hvt")
REAR_TYPES = ("rec", "art", "atg", "eng", "rkt")
HEAVY = ("art", "eng", "arm", "hvt", "rkt")
DISC_ORDER = ["iron_working", "masonry", "roads", "horse_riding", "irrigation",
              "siege_engines", "pikes_crossbows", "stirrup", "crop_rotation",
              "galleys", "hillmen", "trebuchet", "castles", "sailing",
              "banking", "vaccination", "gunpowder", "matchlock", "steam_power",
              "sanitation", "public_schooling", "navigation", "railways",
              "dragoons", "grenadiers", "rifling", "steel_guns",
              "field_engineering", "fertiliser", "combustion", "machine_guns",
              "tanks", "anti_tank_guns", "heavy_artillery", "flight",
              "mechanisation", "ironclads", "bombers", "heavy_armour",
              "rocket_artillery", "assault_rifles", "green_revolution",
              "jet_engines", "antibiotics", "composite_armour"]
RESEARCH = ["farming", "medicine", "logistics", "industry", "discipline",
            "inf.protection", "fieldworks", "conscription", "refining",
            "inf.weapons", "mining", "drill", "drilling", "staffwork",
            "arm.protection", "mot.mobility", "mot.protection", "arm.weapons",
            "mot.weapons", "mtn.weapons"]
NEEDS = ("res", "steel", "oil", "rare", "coal", "rubber")
MIN_KEEP = 2          # units never disbanded
NET_MIN = 1.0         # net per day wanted before spending on growth
UPKEEP_SAFE = 0.7     # unit upkeep may use at most this share of income
MAX_PLANS = 2
MIN_ATTACKERS = 8
ATK_NEED_LOW = 5.0
ATK_NEED_HIGH = 9.0
SCOUTS = 4
ARMY_MAX = 400
DEV_GAP = 12
REISSUE = 12
OFFER_GAP = 240
PLAN_TIMEOUT = 96
CAPITAL_WEIGHT = 8
MAX_DEPOTS = 4
OVER_STOP = 0.3


def _pid(x):
    if isinstance(x, int):
        return x
    d = ""
    for ch in str(x):
        if ch.isdigit():
            d += ch
    return int(d) if d else -1


def _ok(s):
    return isinstance(s, str) and s.startswith("ok")


def _ids(lst):
    return ",".join([str(i) for i in lst])


def _count(api, name, n=1):
    try:
        api.count(name, n)
    except Exception:
        pass


def _money(api):
    b = api.budget or {}
    inc = float(b.get("income", 0) or 0)
    up = float(b.get("upkeep_units", 0) or 0)
    net = float(b.get("net", 0) or 0)
    return inc, up, net


def _grow_ok(api, cost_res=0, extra_upkeep=0.0):
    # growth is bought only if net income stays clearly positive after it
    inc, up, net = _money(api)
    if net - extra_upkeep < NET_MIN:
        return False
    return api.res - cost_res >= 150


def _need(t):
    rn = t.get("res_now")
    if isinstance(rn, dict):
        return rn.get("res", 0) or 0
    return rn or 0


def _avail(api):
    st = api.stock or {}
    return {"res": api.res, "steel": st.get("steel", 0), "oil": st.get("oil", 0),
            "rare": st.get("rare", 0), "coal": st.get("coal", 0),
            "rubber": st.get("rubber", 0)}


def _can(c, avail, keep):
    for k in NEEDS:
        need = c.get(k, 0) or 0
        if need > 0 and avail.get(k, 0) - keep.get(k, 0) < need:
            return False
    return True


def _oil_ok(api):
    st = api.stock or {}
    inc = (api.income_by or {}).get("oil", 0) or 0
    return st.get("oil", 0) >= 150 or inc >= 3


def _cities(api):
    out = [c for c in (api.cities or []) if c in api.provs]
    if not out:
        out = [api.capital]
    return out


def _supplied(api, p):
    return bool((api.provs.get(p) or {}).get("supplied"))


def _over(api):
    return (api.people or {}).get("over", 0) or 0


def _army_want(api):
    inc, up, net = _money(api)
    nb = len(api.neutral_border or [])
    bd = len(api.border or {})
    want = min(ARMY_MAX, 6 + 3 * bd + 2 * min(nb, 30))
    # never more units than the income can carry at the safe upkeep share
    room = UPKEEP_SAFE * inc - up
    if room <= 0:
        return MIN_KEEP
    return min(want, MIN_KEEP + int(room / 0.09))


def _next_open_cost(api):
    tree = api.tree or {}
    for d in DISC_ORDER:
        t = tree.get(d)
        if t and t.get("status") == "open":
            return _need(t)
    return 0


def _works_busy(api):
    econ = api.economy or {}
    works = econ.get("works", []) or []
    busy = set()
    for w in works:
        try:
            busy.add(int(w[1]))
        except Exception:
            pass
    return econ, works, busy


def _busy_ids(m):
    busy = set(m.get("refit", []))
    for k in m.get("plans", {}):
        busy.update(m["plans"][k][1])
    return busy


def _diplomacy(api):
    m = api.mem
    last = m.setdefault("dip", {})
    for o in api.offers_in:
        if o.get("kind") in ("pact", "alliance", "access"):
            api.cmd("accept %s" % o["id"])
    pending = set()
    for o in api.offers_out:
        pending.add(o.get("to"))
    sent = 0
    for f in api.met:
        if sent >= 2:
            break
        if f in pending:
            continue
        pk = api.pacts.get(f)
        if pk is not None:
            # renew a dated pact only in its last 96 h; never offer over a running one
            ends = pk.get("ends")
            if ends is None or ends - api.t > 96:
                continue
            if api.t - last.get("ren" + f, -999) < 24:
                continue
            last["ren" + f] = api.t
            api.cmd("offer %s pact" % f)
            sent += 1
            continue
        if api.t - last.get(f, -999) < OFFER_GAP:
            continue
        api.cmd("offer %s pact" % f)
        last[f] = api.t
        sent += 1
    acc = set((api.economy or {}).get("access", []) or [])
    for f in list(api.pacts.keys()):
        if f in acc or f in pending:
            continue
        if api.t - last.get("acc" + f, -999) < OFFER_GAP:
            continue
        api.cmd("offer %s access" % f)
        last["acc" + f] = api.t
        break


def _depot_safety(api):
    ds = api.depots or {}
    if len(ds) <= 1:
        return
    for p, d in ds.items():
        if p == api.capital:
            continue
        fd = d.get("foreign_dist")
        if fd is not None and fd <= 1:
            api.cmd("depot P%d 0" % p)
            _count(api, "depot_closed")
            return


def _capital_weight(api, m):
    if api.t - m.get("cw_t", -999) < 24:
        return
    m["cw_t"] = api.t
    ds = api.depots or {}
    if len(ds) <= 1:
        return
    d = ds.get(api.capital)
    if not d:
        return
    if (d.get("weight", 1) or 1) < CAPITAL_WEIGHT:
        if _ok(api.cmd("depot P%d %d" % (api.capital, CAPITAL_WEIGHT))):
            _count(api, "capital_weight")


def _disband(api, units, m):
    # a purse that drains is stopped by sending the costliest idle units home
    inc, up, net = _money(api)
    if net >= 0 and (inc <= 0 or up <= 0.9 * inc):
        return
    if len(units) <= MIN_KEEP or api.t - m.get("dis_t", -999) < 12:
        return
    m["dis_t"] = api.t
    upk = (api.budget or {}).get("upkeep_per_unit", {}) or {}
    spare = [u for u in units
             if not u.get("path") and not u.get("fighting")
             and u.get("state") in ("ready", "defending")]
    spare.sort(key=lambda u: (-(upk.get(u["type"], 0) or 0), u.get("str", 0)))
    n = min(3, len(units) - MIN_KEEP, len(spare))
    if n <= 0:
        return
    ids = [u["id"] for u in spare[:n]]
    if _ok(api.cmd("disband " + _ids(ids))):
        _count(api, "disband", len(ids))


def _depot(api, m):
    ds = api.depots or {}
    if api.t < 96 or api.t - m.get("depot_t", -999) < 96:
        return
    if len(ds) >= MAX_DEPOTS + 1 or not _grow_ok(api, 400):
        return
    cands = []
    for p, pr in api.provs.items():
        if pr.get("owner") != "me" or p in ds or p in api.border:
            continue
        if not pr.get("supplied"):
            continue
        nbs = pr.get("nbrs", [])
        interior = True
        for nb in nbs:
            npr = api.provs.get(_pid(nb)) or {}
            if npr.get("owner") != "me":
                interior = False
                break
        if not interior:
            continue
        cands.append((len(nbs), p))
    cands.sort(reverse=True)
    cap = api.capital
    for _, p in cands[:40]:
        path = api.path(cap, p)
        if not path:
            continue
        steps = len(path) - 1
        if steps < 3 or steps > 4:
            continue
        if _ok(api.cmd("depot P%d 1" % p)):
            m["depot_t"] = api.t
        return


def _policy(api, m):
    if api.t - m.get("pol_t", -999) < 96:
        return
    m["pol_t"] = api.t
    people = api.people or {}
    pol = people.get("policies", {}) or {}
    can = people.get("can_choose", {}) or {}
    if (pol.get("health") == "none" and "public" in can.get("health", [])
            and api.res > 500 and _money(api)[2] >= 2.0):
        api.cmd("policy health public")
        _count(api, "health_public")
    if (pol.get("family") == "custom" and "equality" in can.get("family", [])
            and api.year >= 600):
        api.cmd("policy family equality")
        _count(api, "family_equality")


def _discover(api):
    inc, up, net = _money(api)
    tree = api.tree or {}
    for t in tree.values():
        if t and t.get("status") == "researching":
            return
    if net < NET_MIN and api.res < 3000:
        return
    for d in DISC_ORDER:
        t = tree.get(d)
        if not t or t.get("status") != "open":
            continue
        if api.res - _need(t) < 150:
            return
        if _ok(api.cmd("research " + d)):
            _count(api, "disc_started")
        return


def _economy(api):
    inc, up, net = _money(api)
    if len(api.research) >= 2 or net < 2.0 or api.res < 600:
        return
    avail = _avail(api)
    keep = {"res": max(400, _next_open_cost(api) + 150), "oil": 20}
    for line in RESEARCH:
        tt = (api.tech or {}).get(line)
        if not tt or tt.get("status") != "open":
            continue
        c = tt.get("cost")
        if not c or not _can(c, avail, keep):
            continue
        if _ok(api.cmd("research " + line)):
            return


def _develop(api, m):
    if api.t < 48 or api.t - m.get("dev_t", -999) < DEV_GAP:
        return
    econ, works, busy = _works_busy(api)
    if len(works) >= 3:
        return
    for pr in econ.get("provs", []):
        p = pr.get("prov")
        if p is None or p in busy or not _supplied(api, p):
            continue
        dev = pr.get("dev", 0) or 0
        room = pr.get("room", 0) or 0
        if dev + 1 > room:
            continue
        c = pr.get("dev_cost")
        if c is None or not pr.get("can_dev", False):
            continue
        need = c.get("res", 0) if isinstance(c, dict) else 0
        extra = 0.12 * (2 * dev + 1)   # upkeep the new level adds per day
        if not _grow_ok(api, need, extra):
            return
        if _ok(api.cmd("develop P%d" % p)):
            m["dev_t"] = api.t
            _count(api, "develop_ordered")
        return


def _build(api, m):
    if api.t < 48 or api.t - m.get("bld_t", -999) < DEV_GAP:
        return
    econ, works, busy = _works_busy(api)
    if len(works) >= 3:
        return
    for pr in econ.get("provs", []):
        p = pr.get("prov")
        if p is None or p in busy or not _supplied(api, p):
            continue
        if (pr.get("infra", 0) or 0) >= 3:
            continue
        c = pr.get("infra_cost")
        if c is None or not pr.get("can_infra", False):
            continue
        need = c.get("res", 0) if isinstance(c, dict) else 0
        if not _grow_ok(api, need, 0.15):
            return
        if _ok(api.cmd("build P%d" % p)):
            m["bld_t"] = api.t
            _count(api, "build_ordered")
        return


def _fortify(api, m):
    if api.t - m.get("fort_t", -999) < 24:
        return
    lvl = api.fort_cap or 0
    if lvl <= 0:
        return
    by_prov = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("path") or u.get("fighting"):
            continue
        by_prov.setdefault(u["prov"], []).append(u["id"])
    for p in list((api.border or {}).keys()):
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me":
            continue
        if (pr.get("fort", 0) or 0) >= lvl:
            continue
        exposed = False
        for nb in pr.get("nbrs", []):
            if (api.provs.get(_pid(nb)) or {}).get("owner") == "enemy":
                exposed = True
                break
        if not exposed:
            continue
        ids = by_prov.get(p, [])
        if not ids:
            continue
        if _ok(api.cmd("fortify " + _ids(ids[:30]))):
            m["fort_t"] = api.t
            _count(api, "fortify_ordered")
        return


def _recruit(api, units, m):
    inc, up, net = _money(api)
    net_t = float((api.budget or {}).get("net_after_training", 0) or 0)
    if inc <= 0 or net_t < NET_MIN or api.res < 400:
        return
    want = _army_want(api)
    if len(units) >= want:
        _count(api, "army_hold")
        return
    costs = api.unit_costs
    weights = dict(WEIGHTS)
    if not _oil_ok(api):
        for typ in OIL_GATED:
            weights[typ] = 0.0
    avail = _avail(api)
    keep = {"res": 400}
    mp = api.mp
    have = {}
    for u in units:
        have[u["type"]] = have.get(u["type"], 0) + 1
    cl = [c for c in _cities(api) if _supplied(api, c)] or [api.capital]
    made = 0
    for _ in range(2):
        n = len(units) + made + 1
        if n > want:
            break
        options = []
        if have.get("rec", 0) < SCOUTS and "rec" in costs:
            options.append((1e9, "rec"))
        for typ, w in weights.items():
            if w <= 0 or typ not in costs:
                continue
            options.append((w * n - have.get(typ, 0), typ))
        options.sort(key=lambda x: x[0], reverse=True)
        cand = None
        for d, typ in options:
            c = costs[typ]
            if _can(c, avail, keep) and (c.get("mp", 0) or 0) <= mp - 4:
                cand = typ
                break
        if cand is None:
            break
        c = costs[cand]
        city = cl[m.get("cidx", 0) % len(cl)]
        r = api.cmd("recruit %s 1 P%d" % (cand, city))
        if not _ok(r):
            m["cidx"] = m.get("cidx", 0) + 1
            break
        made += 1
        have[cand] = have.get(cand, 0) + 1
        for k in ("res", "steel", "oil", "rare"):
            avail[k] = avail[k] - (c.get(k, 0) or 0)
        mp -= (c.get("mp", 0) or 0)


def _refit_old(api, units, m):
    inc, up, net = _money(api)
    if api.old_units <= 0 or api.t < 6 or net < 0 or api.res < 300:
        return
    if api.t - m.get("rf_t", -999) < 8:
        return
    m["rf_t"] = api.t
    busy = _busy_ids(m)
    avail = _avail(api)
    rc = api.refit_cost or {}
    batch = {}
    total = 0
    for u in units:
        if total >= 20:
            break
        if not u.get("old") or u["id"] in busy or u.get("path"):
            continue
        if u.get("state") != "ready" or u.get("dry"):
            continue
        if u.get("str", 0) < 50:
            continue
        pr = api.provs.get(u["prov"]) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        typ = u["type"]
        c = rc.get(typ)
        if not c or not _can(c, avail, {"res": 300}):
            continue
        for k in ("res", "steel", "oil", "rare"):
            avail[k] = avail[k] - (c.get(k, 0) or 0)
        batch.setdefault(typ, []).append(u["id"])
        total += 1
    for typ, ids in batch.items():
        api.cmd("refit " + _ids(ids))


def _refit(api, units, m):
    rs = set(m.get("refit", []))
    cap = api.capital
    for u in units:
        i = u["id"]
        if u.get("path"):
            continue
        if i in rs:
            if u["str"] >= 85:
                api.cmd("front %d" % i)
                rs.discard(i)
        elif u["str"] < 45:
            if u["prov"] != cap:
                api.cmd("move %d P%d" % (i, cap))
            rs.add(i)
    m["refit"] = list(rs)


def _eligible(u, refit, busy):
    i = u["id"]
    return (u["str"] >= 45 and u["rdy"] >= 50 and not u.get("path")
            and u.get("plan", -1) == -1 and i not in refit and i not in busy
            and u.get("state") in ("ready", "defending", "pinned")
            and not u.get("dry") and u["type"] != "rec")


def _prob(api, tg, atk, srcs, ours, es):
    md = api.model
    feats = md.get("features", [])
    w = md.get("w", [])
    mean = md.get("mean", [])
    std = md.get("std", [])
    z = md.get("b", 0.0)
    pr = api.provs.get(tg, {})
    terr = str(pr.get("terrain", "plain"))
    tdfn = 1.0
    if "forest" in terr:
        tdfn = 1.25
    elif "hill" in terr:
        tdfn = 1.5
    elif "mount" in terr:
        tdfn = 2.0
    fort = float(pr.get("fort", 0) or 0)
    city = 1.0 if pr.get("city") else 0.0
    n = float(len(atk)) if atk else 1.0
    heavy = 0.0
    rdy = 0.0
    for u in atk:
        rdy += u["rdy"]
        if u["type"] in HEAVY:
            heavy += 1.0
    heavy = heavy / n
    rdy = rdy / n / 100.0
    vals = {"log_ratio": math.log((ours / 100.0 + 1.0) / (es / 100.0 + 1.0)),
            "terrain_dfn": tdfn, "fort": fort, "city": city, "bonus": 0.5,
            "att_rdy": rdy, "heavy_share": heavy, "dirs": float(len(set(srcs)))}
    for j, f in enumerate(feats):
        if j >= len(w) or j >= len(mean) or j >= len(std):
            break
        x = vals.get(f, 0.0)
        sd = std[j] if std[j] else 1.0
        z += w[j] * (x - mean[j]) / sd
    if z > 30:
        z = 30.0
    if z < -30:
        z = -30.0
    return 1.0 / (1.0 + math.exp(-z))


def _attack(api, units, m):
    t = api.t
    inc, up, net = _money(api)
    byid = {}
    by_prov = {}
    for u in units:
        byid[u["id"]] = u
        by_prov.setdefault(u["prov"], []).append(u)
    plans = m.get("plans", {})
    pact_names = set(api.pacts.keys())

    for k in list(plans.keys()):
        rec = plans[k]
        tt, ids = rec[0], rec[1]
        wait = rec[2] if len(rec) > 2 else 40
        tgt = int(k)
        live = [i for i in ids if i in byid and byid[i].get("plan", -1) == tgt]
        if not live or t - tt > PLAN_TIMEOUT:
            if live:
                api.cmd("hold " + _ids(live))
            del plans[k]
            continue
        if api.owner_name.get(tgt) in pact_names:
            api.cmd("hold " + _ids(live))
            del plans[k]
            continue
        if t - tt >= wait:
            if len(live) < MIN_ATTACKERS - 1:
                api.cmd("hold " + _ids(live))
                _count(api, "plan_cancel_thin")
                del plans[k]
                continue
            api.cmd("move %s P%d" % (_ids(live), tgt))
            _count(api, "assault_launched")
            del plans[k]
    m["plans"] = plans

    # assaults burn res every day: plan them only with a positive net and a purse
    if len(plans) >= MAX_PLANS or t < 12 or net < 0 or api.res < 300:
        return

    busy = _busy_ids(m)
    refit = set(m.get("refit", []))
    cands = []
    seen = set()
    for tg, tp in api.provs.items():
        if tp.get("owner") != "enemy" or tg in seen:
            continue
        if api.owner_name.get(tg) in pact_names:
            continue
        srcs = []
        ids = []
        atk = []
        for nb in tp.get("nbrs", []):
            sp = _pid(nb)
            s_pr = api.provs.get(sp)
            if not s_pr or s_pr.get("owner") != "me":
                continue
            for u in by_prov.get(sp, []):
                if _eligible(u, refit, busy):
                    ids.append(u["id"])
                    atk.append(u)
                    srcs.append(sp)
        if not ids:
            continue
        seen.add(tg)
        ours = 0.0
        for u in atk:
            ours += u["str"]
        e = api.enemy.get(tg)
        if e:
            es = float(e.get("str", 0))
            if not e.get("exact", False):
                es *= 1.5
        else:
            es = 80.0
        fort = float(tp.get("fort", 0) or 0)
        need = ATK_NEED_LOW if fort < 2 else ATK_NEED_HIGH
        if len(atk) < MIN_ATTACKERS:
            _count(api, "skip_too_few")
            continue
        if ours < need * es + 200.0:
            _count(api, "skip_weak")
            continue
        if api.model and api.model.get("w"):
            if _prob(api, tg, atk, srcs, ours, es) < 0.7:
                _count(api, "skip_prob")
                continue
        cands.append((ours / (es + 60.0), tg, ids))

    cands.sort(key=lambda x: x[0], reverse=True)
    used = set()
    for margin, tg, ids in cands:
        if len(plans) >= MAX_PLANS:
            break
        if str(tg) in plans:
            continue
        ids2 = [i for i in ids if i not in used]
        if len(ids2) < MIN_ATTACKERS:
            continue
        r = api.cmd("prepare %s P%d" % (_ids(ids2), tg))
        if _ok(r):
            wait = 30 if margin >= 6.0 else 48
            plans[str(tg)] = [t, ids2, wait]
            used.update(ids2)
            _count(api, "plan_made")
    m["plans"] = plans


def _over_ok(api):
    return _over(api) < OVER_STOP


def _assign(api, units, m):
    so = m.setdefault("so", {})
    if len(so) > 20000:
        so.clear()
    refit = set(m.get("refit", []))
    busy = _busy_ids(m)
    t = api.t
    nb = len(api.neutral_border)
    # free land is grabbed only while the realm stays within its administrable size
    grab = nb > 0 and _over_ok(api)
    scouts = 0
    for u in units:
        if u.get("explore"):
            scouts += 1
    for u in units:
        i = u["id"]
        if i in refit or i in busy:
            continue
        if u.get("path") or u.get("front") or u.get("expand") or u.get("explore"):
            continue
        if u.get("plan", -1) != -1:
            continue
        if u.get("state") in ("moving", "assault", "preparing", "routing", "digging"):
            continue
        if t - so.get(i, -999) < REISSUE:
            continue
        typ = u["type"]
        so[i] = t
        if typ == "rec" and scouts < SCOUTS:
            api.cmd("explore %d" % i)
            scouts += 1
        elif typ in REAR_TYPES or not grab:
            api.cmd("front %d" % i)
        else:
            api.cmd("expand %d" % i)


def tick(api):
    m = api.mem
    m["n"] = m.get("n", 0) + 1
    units = api.units
    steps = (
        lambda: _diplomacy(api),
        lambda: _depot_safety(api),
        lambda: _capital_weight(api, m),
        lambda: _disband(api, units, m),
        lambda: _refit(api, units, m),
        lambda: _refit_old(api, units, m),
        lambda: _attack(api, units, m),
        lambda: _assign(api, units, m),
        lambda: _fortify(api, m),
        lambda: _discover(api),
        lambda: _develop(api, m),
        lambda: _build(api, m),
        lambda: _economy(api),
        lambda: _recruit(api, units, m),
        lambda: _depot(api, m),
        lambda: _policy(api, m),
    )
    for fn in steps:
        try:
            fn()
        except Exception:
            pass
```
