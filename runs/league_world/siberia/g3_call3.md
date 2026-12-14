The surplus sat idle because the old file only developed provinces already in api.economy['provs'], which lists only provinces that already have dev or infra above 0. It also built roads only on the capital-to-depot paths. Research cannot go faster by spending more: only one discovery runs at a time, so money spent there changes nothing. Its speed follows income, so the res should go into land.

New file:
- Builds infrastructure 1 in every province, then develops each one up to its room (non-cities 2, cities 3), uses 90 work slots and skips orders it already tried that were refused.
- Builds roads between all neighbouring provinces I own.
- Picks the next discovery with the fewest hours left (well seeped).
- Sets service policy to light (res +5%; manpower is plentiful and units are capped).
- Keeps the coal for development.
- Keeps the front defensive: it stays on disengage and the front order, with no prepare or move into enemy land. Refits continue.

```python
def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0

KEEP = {"steel": 5000, "oil": 6000, "rare": 2000, "coal": 12000, "rubber": 400}
DEV_CAP = {"ancient": 3, "medieval": 3, "gunpowder": 4, "industrial": 5, "great-war": 6, "modern": 6, "space": 6}
INF_CAP = {"ancient": 1, "medieval": 1, "gunpowder": 2, "industrial": 3, "great-war": 3, "modern": 3, "space": 3}

def _afford(api, cost, reserve):
    if not cost: return False
    for k, v in cost.items():
        if k == 'res':
            if api.res - _f(v) < reserve: return False
        elif k in ('steel', 'oil', 'rare', 'coal', 'rubber'):
            if api.stock.get(k, 0) < _f(v): return False
    return True

PRI = ["farming", "logistics", "conscription", "industry", "mining", "inf.weapons",
       "inf.protection", "staffwork", "medicine", "drill", "discipline", "art.weapons",
       "drilling", "refining", "fieldworks", "art.protection",
       "cav.protection", "inf.mobility", "cav.mobility", "mil.protection", "mil.weapons",
       "art.mobility", "mtn.weapons", "mtn.protection", "mtn.mobility"]

DPRI = ["banking", "gunpowder", "matchlock", "steam_power", "stirrup", "castles", "crop_rotation",
        "trebuchet", "hillmen", "sailing", "public_schooling", "railways", "rifling",
        "navigation", "dragoons", "steel_guns", "field_engineering", "grenadiers", "sanitation",
        "vaccination", "combustion", "machine_guns", "heavy_artillery", "tanks", "anti_tank_guns",
        "flight", "mechanisation", "assault_rifles", "rocket_artillery", "heavy_armour",
        "jet_engines", "bombers", "rocketry", "satellites", "ballistic_missiles",
        "composite_armour", "guided_weapons"]

def _market(api, m):
    if api.t - m.get("mk_t", -999) < 24: return
    if not api.met: return
    m["mk_t"] = api.t
    mk = getattr(api, "market", None) or {}
    for g, k in KEEP.items():
        extra = api.stock.get(g, 0) - k
        if extra < 100: continue
        info = mk.get(g) or {}
        sp = _f(info.get("sell_price", 0))
        if info and sp < 3.0: continue
        n = int(min(extra, 1500))
        r = api.cmd("sell %s %d" % (g, n))
        if r.startswith("ok"): api.count("sell_" + g)
        else: api.count("sell_fail")

def _research(api, m):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    tree = getattr(api, "tree", None) or {}
    n = len(api.research)
    dbusy = sum(1 for r in api.research if r[0] in tree)
    if dbusy == 0:
        cands = []
        for d, td in tree.items():
            td = td or {}
            if td.get("status") != "open": continue
            idx = DPRI.index(d) if d in DPRI else len(DPRI)
            hrs = _f(td.get("hours", 0)) or 99999.0
            cands.append((hrs * (1.0 + 0.03 * idx), d, td))
        cands.sort(key=lambda c: c[0])
        for sc, d, td in cands[:4]:
            need = _f(td.get("res_now", 0)) or _f((td.get("cost") or {}).get("res", 9999))
            if api.res - need < 300: continue
            r = api.cmd("research " + d)
            if r.startswith("ok"):
                n += 1; dbusy += 1; busy.add(d)
                api.count("discover")
                break
            else:
                api.count("discover_fail")
    lines_busy = n - dbusy
    if lines_busy >= 1 or n >= 2: return
    order = PRI + sorted(l for l in api.tech if l not in PRI)
    for line in order:
        if line in busy: continue
        tl = api.tech.get(line)
        if not tl or tl.get("status") != "open": continue
        if _afford(api, tl.get("cost"), 400):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                api.count("research")
                return

def _diplo(api, m):
    try:
        for o in api.offers_in:
            k = o.get("kind")
            if k in ("pact", "alliance"):
                api.cmd("accept %s" % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
    except Exception:
        pass
    if api.t - m.get("dip_t", -999) < 48: return
    m["dip_t"] = api.t
    out = set()
    try:
        for o in api.offers_out:
            out.add(o.get("to"))
    except Exception:
        pass
    k = 0
    wars = set(getattr(api, "wars", None) or [])
    order = sorted(api.met, key=lambda f: 0 if f in wars or f not in api.pacts else 1)
    for f in order:
        pc = api.pacts.get(f)
        if pc and pc.get("kind") != "truce":
            en = pc.get("ends")
            if en is None or _f(en) - api.t > 90: continue
        if f in out: continue
        api.cmd("offer %s pact 720" % f)
        k += 1
        if k >= 8: break

def _depots(api, m):
    t = api.t
    if t - m.get("dp_t", -999) < 24: return
    deps = api.depots or {}
    for p, d in deps.items():
        if _f((d or {}).get("opens_in", 0)) > 0: return
    pe = api.people or {}
    over = _f(pe.get("over", 0))
    loaded = any(_f((d or {}).get("load", 0)) > 0.85 * (_f((d or {}).get("capacity", 30)) or 30.0) for d in deps.values())
    if over < 0.03 and not loaded: return
    if len(deps) >= 30: return
    dc = getattr(api, "depot_cost", 150)
    cost = _f(dc.get("res", 150)) if isinstance(dc, dict) else _f(dc)
    if cost <= 0: cost = 150
    if api.res < cost + 400: return
    m["dp_t"] = t
    provs = api.provs
    danger = set(api.border)
    dpos = []
    for p in deps:
        pr = provs.get(p)
        if pr: dpos.append((_f(pr.get("x", 0)), _f(pr.get("y0", 0))))
    if not dpos: return
    best = []
    for i, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        if i in deps or i in danger: continue
        x = _f(pr.get("x", 0)); y = _f(pr.get("y0", 0))
        dm = min(((x - a) ** 2 + (y - b) ** 2) ** 0.5 for a, b in dpos)
        if dm < 9: continue
        nb = sum(1 for n in pr.get("nbrs", []) if (provs.get(n) or {}).get("owner") == "me")
        if nb < 2: continue
        sc = min(dm, 40) * (2.0 if pr.get("city") else 1.0) + nb + 2 * _f(pr.get("infra", 0))
        if pr.get("harsh"): sc *= 0.5
        best.append((sc, i))
    best.sort(reverse=True)
    for sc, i in best[:4]:
        r = api.cmd("depot P%d" % i)
        if r.startswith("ok"):
            api.count("depot")
            return
        api.count("depot_fail")

def _have_links(api):
    have = {}
    for l in (getattr(api, "links", None) or []):
        try:
            a, b, lv = int(l[0]), int(l[1]), int(l[2])
        except Exception:
            continue
        have[(a, b)] = lv; have[(b, a)] = lv
    return have

def _infra(api, m):
    t = api.t
    if t - m.get("inf_t", -999) < 96: return
    m["inf_t"] = t
    known = set(getattr(api, "known", None) or [])
    if "railways" in known:
        kind = "rail"; lvl = 2; floor = 3000
    else:
        return
    if api.res < floor: return
    have = _have_links(api)
    issued = m.setdefault("inf_iss", {})
    cap = api.capital
    provs = api.provs
    n = 0
    for d in list((api.depots or {}).keys()):
        if d == cap: continue
        try:
            pth = api.path(cap, d)
        except Exception:
            pth = None
        if not pth: continue
        for i in range(len(pth) - 1):
            a, b = pth[i], pth[i + 1]
            if have.get((a, b), 0) >= lvl: continue
            k = "%d_%d" % (min(a, b), max(a, b))
            if t - issued.get(k, -99999) < 400: continue
            if (provs.get(a) or {}).get("owner") != "me" or (provs.get(b) or {}).get("owner") != "me": continue
            if api.res < floor: return
            r = api.cmd("%s P%d P%d" % (kind, a, b))
            issued[k] = t
            if r.startswith("ok"):
                n += 1
                api.count(kind)
            if n >= 12: return

def _roads(api, m):
    t = api.t
    if t - m.get("rd_t", -999) < 24: return
    m["rd_t"] = t
    known = set(getattr(api, "known", None) or [])
    if "roads" not in known: return
    if api.res < 10000: return
    have = _have_links(api)
    iss = m.setdefault("rd_iss", {})
    provs = api.provs
    n = 0
    for p, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        sea = set(pr.get("sea") or [])
        for q in (pr.get("nbrs") or []):
            if q <= p or q in sea: continue
            qp = provs.get(q) or {}
            if qp.get("owner") != "me" or not qp.get("supplied"): continue
            if have.get((p, q), 0) >= 1: continue
            k = "%d_%d" % (p, q)
            if t - iss.get(k, -99999) < 720: continue
            iss[k] = t
            r = api.cmd("road P%d P%d" % (p, q))
            if r.startswith("ok"):
                n += 1
                api.count("road")
            else:
                api.count("road_fail")
            if n >= 25 or api.res < 10000: return

def _economy(api, m):
    t = api.t
    if t - m.get("ec_t", -999) < 12: return
    m["ec_t"] = t
    ec = api.economy or {}
    works = ec.get("works") or []
    busy = set(w[1] for w in works if len(w) > 1)
    if api.res > 50000: wcap = 90
    elif api.res > 20000: wcap = 50
    elif api.res > 5000: wcap = 18
    else: wcap = 6
    if len(works) >= wcap: return
    reserve = 3000
    age = getattr(api, "age", "medieval")
    dcap = DEV_CAP.get(age, 3)
    icap = INF_CAP.get(age, 1)
    bad = m.setdefault("ec_bad", {})
    border = set(api.border)
    cand = []
    for p, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        if p in busy: continue
        if t - bad.get(str(p), -99999) < 240: continue
        dev = _f(pr.get("dev", 0)); inf = _f(pr.get("infra", 0))
        city = bool(pr.get("city"))
        room = 2 + 1.5 * inf - (0 if city else 1)
        agg = _f(pr.get("agg", 1)) or 1.0
        base = _f(pr.get("y", 1))
        val = (0.3 * base + 0.8) * agg
        if p in border: val *= 0.6
        if dev < dcap and dev + 1 <= room:
            lv = dev + 1
            cand.append((val / (50.0 * lv + 1), "develop", p, 50.0 * lv, 8.0 * lv, 0.0))
        elif inf < icap:
            lv = inf + 1
            cand.append((0.8 * val / (30.0 * lv + 1), "build", p, 30.0 * lv, 0.0, 6.0 * lv))
    cand.sort(reverse=True)
    n = len(works); new = 0
    coal = api.stock.get("coal", 0); steel = api.stock.get("steel", 0)
    for sc, kind, p, cr, cc, cs in cand:
        if n >= wcap or new >= 40 or api.res < reserve + cr: break
        if cc > coal - 200 or cs > steel - 500: continue
        r = api.cmd("%s P%d" % (kind, p))
        if r.startswith("ok"):
            n += 1; new += 1
            coal -= cc; steel -= cs
            api.count(kind)
        else:
            bad[str(p)] = t
            api.count("work_fail")

def _policy(api, m):
    if api.t - m.get("pol_t", -999) < 96: return
    m["pol_t"] = api.t
    pe = api.people or {}
    can = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    if "equality" in (can.get("family") or []) and pol.get("family") != "equality":
        api.cmd("policy family equality")
    if pol.get("service") == "standard" and "light" in (can.get("service") or []) and api.mp > 8000:
        r = api.cmd("policy service light")
        if r.startswith("ok"): api.count("pol_light")
    if "public" in (can.get("health") or []) and pol.get("health") != "public":
        if _f(api.income) > 3 * _f(pe.get("health_cost", 0)) + 50:
            api.cmd("policy health public")

def _garrison(api, m, units):
    gar = m.setdefault("gar", {})
    if api.t - m.get("gr_t", -999) < 24: return
    m["gr_t"] = api.t
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
    for k in list(gar.keys()):
        p = int(k); uid = gar[k]
        u = byid.get(uid)
        pr = provs.get(p) or {}
        if not u or pr.get("owner") != "me":
            del gar[k]
            if u: api.cmd("front %d" % uid)
            continue
        if _f(pr.get("unrest", 0)) < 0.05:
            api.cmd("front %d" % uid)
            del gar[k]
            api.count("gar_done")
            continue
        if u["prov"] == p and not u.get("path") and u.get("state") not in ("ready", "defending", "digging", "refitting"):
            api.cmd("hold %d" % uid)
        elif u["prov"] != p and not u.get("path"):
            api.cmd("move %d P%d" % (uid, p))
    if len(gar) >= 60: return
    border = set(api.border)
    need = []
    for p, pr in provs.items():
        if pr.get("owner") != "me": continue
        ur = _f(pr.get("unrest", 0))
        if ur >= 0.3 and str(p) not in gar and p != api.capital:
            need.append((ur, p))
    if not need: return
    need.sort(reverse=True)
    need = need[:12]
    busy = set(gar.values())
    occ = set(u["prov"] for u in units if u["type"] != "rec" and u.get("dom", 0) == 0)
    cnt = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    pool = [u for u in units if u["id"] not in busy and u["type"] in ("inf", "mil", "cav")
            and u.get("dom", 0) == 0 and not u.get("at_sea") and not u.get("fighting")
            and u.get("state") not in ("routing", "shaken", "assault", "refitting")
            and (u["prov"] not in border or cnt.get(u["prov"], 0) > 6)]
    for ur, p in need:
        if p in occ: continue
        pr = provs.get(p) or {}
        x = _f(pr.get("x", 0)); y = _f(pr.get("y0", 0))
        best = None
        for u in pool:
            q = provs.get(u["prov"]) or {}
            d = (_f(q.get("x", 0)) - x) ** 2 + (_f(q.get("y0", 0)) - y) ** 2
            if u["prov"] in border: d *= 1.5
            if best is None or d < best[0]:
                best = (d, u)
        if best is None: break
        u = best[1]
        pool.remove(u)
        r = api.cmd("move %d P%d" % (u["id"], p))
        if r.startswith("ok"):
            gar[str(p)] = u["id"]
            api.count("gar_sent")

def _disengage(api, units, m):
    m["atks"] = []
    gar = set((m.get("gar") or {}).values())
    provs = api.provs
    ids = []
    for u in units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u["id"] in gar: continue
        if u.get("expand") or u.get("explore"): continue
        if u.get("plan", -1) not in (-1, None):
            ids.append(u["id"]); continue
        pr = provs.get(u["prov"]) or {}
        if pr.get("owner") == "enemy":
            ids.append(u["id"])
    if ids:
        api.cmd("front " + ",".join(map(str, ids)))
        api.count("disengage", len(ids))

def _refit(api, units, m):
    if api.t - m.get("rf_t", -999) < 12: return
    m["rf_t"] = api.t
    if not getattr(api, "old_units", 0): return
    if api.res < 600: return
    provs = api.provs
    border = set(api.border)
    hot = set()
    for p in (api.enemy or {}):
        hot.add(p)
        for n in (provs.get(p) or {}).get("nbrs", []):
            hot.add(n)
    gar = set((m.get("gar") or {}).values())
    cands = []
    for u in units:
        if not u.get("old"): continue
        if u.get("fighting") or u.get("at_sea"): continue
        if u.get("state") in ("assault", "defending", "routing", "refitting", "shaken", "pinned"): continue
        if _f(u.get("rdy", 0)) < 35: continue
        pr = provs.get(u["prov"])
        if not pr or pr.get("owner") != "me" or not pr.get("supplied"): continue
        moving = bool(u.get("path"))
        if moving:
            if u["id"] in gar or u.get("expand") or u.get("explore"): continue
            if u["prov"] in border or u["prov"] in hot: continue
        elif u.get("can_refit") is False:
            continue
        pri = 0 if u["prov"] not in border else 1
        cands.append((pri, -_f(u.get("xp", 0)), moving, u))
    cands.sort(key=lambda c: (c[0], c[1]))
    budget = api.res - 400
    used = {"steel": 0.0, "oil": 0.0, "rare": 0.0}
    ids = []; halt = []
    for pri, _, moving, u in cands:
        rc = (api.refit_cost or {}).get(u["type"]) or {}
        c = _f(rc.get("res", 5))
        if c > budget: break
        okk = True
        for k in ("steel", "oil", "rare"):
            if _f(rc.get(k, 0)) > 0 and used[k] + _f(rc.get(k, 0)) > api.stock.get(k, 0) - 50: okk = False
        if not okk: continue
        if moving:
            if len(halt) >= 40: continue
            halt.append(u["id"])
        for k in ("steel", "oil", "rare"):
            used[k] += _f(rc.get(k, 0))
        budget -= c
        ids.append(u["id"])
        if len(ids) >= 150: break
    if halt:
        api.cmd("hold " + ",".join(map(str, halt)))
        api.count("refit_halt", len(halt))
    if ids:
        r = api.cmd("refit " + ",".join(map(str, ids)))
        if r.startswith("ok"): api.count("refit_batch")

def _assign(api, units, m):
    busy = set((m.get("gar") or {}).values())
    exp_ids = []; front_ids = []; scout_ids = []
    for u in units:
        if u["id"] in busy or u.get("dom", 0) != 0: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u.get("path") or u.get("plan", -1) not in (-1, None): continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: scout_ids.append(u["id"])
            continue
        if api.neutral_border and u["type"] == "cav" and len(exp_ids) < 30:
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if scout_ids: api.cmd("explore " + ",".join(map(str, scout_ids)))
    if exp_ids: api.cmd("expand " + ",".join(map(str, exp_ids)))
    if front_ids: api.cmd("front " + ",".join(map(str, front_ids)))

def _recruit(api, units, m):
    if len(units) >= 1300: return
    if _f(getattr(api, "old_units", 0)) > 0.3 * max(1, len(units)): return
    b = getattr(api, "budget", None) or {}
    net = _f(b.get("net", api.income))
    gross = _f(b.get("income", 0))
    rich = api.res > 30000
    if not rich and net < 0.35 * max(gross, 1.0): return
    if net < 0 and api.res < 40000: return
    if api.res < 3000: return
    if api.t - m.get("rc_t", -999) < 24: return
    m["rc_t"] = api.t
    can = set(getattr(api, "can_raise", None) or [])
    seq = ("inf", "inf", "art", "inf", "mtn", "inf", "inf", "art", "inf", "mtn") if rich else ("inf", "inf", "art", "inf")
    n = 0
    for ty in seq:
        if ty not in can: continue
        uc = api.unit_costs.get(ty) or {}
        if api.mp < _f(uc.get("mp", 9)) + 200: break
        if api.res - _f(uc.get("res", 9)) < 2500: break
        r = api.cmd("recruit %s" % ty)
        if r.startswith("ok"):
            n += 1
        else:
            api.count("rec_fail")
            break
    if n: api.count("recruited", n)

def tick(api):
    m = api.mem
    m["victim"] = None
    units = api.units
    for fn in (_market, _diplo, _research, _depots, _economy, _roads, _infra, _policy):
        try:
            fn(api, m)
        except Exception:
            api.count("err" + fn.__name__)
    for fn in (_disengage, _garrison, _refit, _assign, _recruit):
        try:
            if fn is _garrison: fn(api, m, units)
            else: fn(api, units, m)
        except Exception:
            api.count("err" + fn.__name__)
```
