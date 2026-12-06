The rewrite targets the three problems that kept recurring.

1. **Research.** Both slots now go to discoveries first, in this order: machine_guns, heavy_artillery, combustion, then tanks and the rest. Each costs about 10k res against a 167k bank. Upgrade lines only fill a slot when no discovery can start, and they draw on the large steel, oil and rare stockpiles.
2. **Overstacked, dry attacks.** One front unit sets a per-province cap of 30 (`max30`), so the 962-unit stack at P56 spreads out and the surplus waits as reserve. Front units that are dry and worn out (readiness under 30) and still attacking get `hold`, then rejoin the front once rested.
3. **Stockpiles and army size.** Surplus goods sell in bigger batches, while enough is kept for the great-war discoveries and refits. Recruiting stops at 8000 units, so money goes to research, refits and development instead.

```python
def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0

def _afford(api, cost, reserve):
    if not cost: return False
    for k, v in cost.items():
        if k == 'res':
            if api.res - _f(v) < reserve: return False
        elif k in ('steel', 'oil', 'rare', 'coal', 'rubber'):
            if api.stock.get(k, 0) < _f(v): return False
    return True

PRI = ["medicine", "art.weapons", "art.protection", "cav.weapons", "cav.protection", "grn.weapons",
       "grn.protection", "discipline", "drill", "staffwork", "mining", "fieldworks", "drilling",
       "refining", "inf.mobility", "art.mobility", "cav.mobility", "mil.protection", "mtn.weapons",
       "arm.weapons", "arm.protection", "mot.weapons", "mec.weapons", "rkt.weapons", "hvt.weapons",
       "atg.weapons", "farming", "industry", "inf.weapons", "inf.protection", "logistics", "conscription"]

DPRI = ["machine_guns", "heavy_artillery", "combustion", "tanks", "anti_tank_guns", "fertiliser",
        "field_engineering", "assault_rifles", "rocket_artillery", "heavy_armour", "mechanisation",
        "flight", "antibiotics", "green_revolution", "railways", "steel_guns", "public_schooling",
        "sanitation", "vaccination", "ships_of_the_line", "ironclads", "jet_engines", "bombers",
        "rocketry", "satellites", "ballistic_missiles", "composite_armour", "guided_weapons",
        "contraception", "dreadnoughts", "submarines", "carriers"]

KEEP = {"steel": 15000, "oil": 30000, "rare": 15000, "coal": 9000, "rubber": 3000}

def _market(api, m):
    if api.t - m.get("mk_t", -999) < 24: return
    m["mk_t"] = api.t
    if not api.met: return
    mk = getattr(api, "market", None) or {}
    for g, keep in KEEP.items():
        have = _f(api.stock.get(g, 0))
        if have <= keep + 100: continue
        info = mk.get(g) or {}
        sp = _f(info.get("sell_price", info.get("price", 0)))
        if sp and sp < 1.8: continue
        n = int(min(have - keep, 3000))
        if n < 50: continue
        r = api.cmd("sell %s %d" % (g, n))
        if r.startswith("ok"): api.count("sell_" + g)

def _research(api, m):
    if len(api.research) >= 2: return
    tree = getattr(api, "tree", None) or {}
    busy = set(r[0] for r in api.research)
    reserve = 5000
    order = [d for d in DPRI if d in tree] + sorted(d for d in tree if d not in DPRI)

    def try_disc():
        for d in order:
            if d in busy: continue
            td = tree.get(d) or {}
            if td.get("status") != "open": continue
            need = _f(td.get("res_now", 0)) or _f((td.get("cost") or {}).get("res", 9999))
            if api.res - need < reserve: continue
            r = api.cmd("research " + d)
            if r.startswith("ok"):
                busy.add(d); api.count("discover"); return True
        return False

    def try_up():
        lines = [l for l in PRI if l in api.tech] + sorted(l for l in api.tech if l not in PRI)
        for line in lines:
            if line in busy: continue
            tl = api.tech.get(line)
            if not tl or tl.get("status") != "open": continue
            if _afford(api, tl.get("cost"), reserve):
                r = api.cmd("research " + line)
                if r.startswith("ok"):
                    busy.add(line); api.count("upgrade"); return True
        return False

    n = len(api.research)
    while n < 2:
        if try_disc() or try_up():
            n += 1
        else:
            break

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
    for f in api.met:
        pc = api.pacts.get(f)
        if pc:
            en = pc.get("ends")
            if en is None or _f(en) - api.t > 90: continue
        if f in out: continue
        api.cmd("offer %s pact" % f)
        k += 1
        if k >= 8: break

def _depots(api, m):
    t = api.t
    if t - m.get("dp_t", -999) < 48: return
    m["dp_t"] = t
    deps = api.depots or {}
    if len(deps) >= 60: return
    over = _f((api.people or {}).get("over", 0)) > 0.0
    for p, d in deps.items():
        d = d or {}
        cap = _f(d.get("capacity", 30)) or 30.0
        if _f(d.get("load", 0)) > 0.85 * cap:
            over = True
    if not over or api.res < 3000: return
    provs = api.provs
    danger = set(api.border)
    dpos = []
    for p in deps:
        pr = provs.get(p)
        if pr: dpos.append((_f(pr.get("x", 0)), _f(pr.get("y0", 0))))
    if not dpos: return
    best = None
    for i, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        if i in deps or i in danger: continue
        x = _f(pr.get("x", 0)); y = _f(pr.get("y0", 0))
        dm = min(((x - a) ** 2 + (y - b) ** 2) ** 0.5 for a, b in dpos)
        if dm < 9: continue
        sc = min(dm, 50) * (2.0 if pr.get("city") else 1.0)
        if pr.get("harsh"): sc *= 0.4
        if best is None or sc > best[0]:
            best = (sc, i)
    if best:
        r = api.cmd("depot P%d" % best[1])
        if r.startswith("ok"): api.count("depot")

def _infra(api, m):
    t = api.t
    if t - m.get("inf_t", -999) < 96: return
    m["inf_t"] = t
    known = set(getattr(api, "known", None) or [])
    if "railways" in known:
        kind = "rail"; lvl = 2; floor = 5000
    elif "roads" in known:
        kind = "road"; lvl = 1; floor = 3000
    else:
        return
    if api.res < floor: return
    have = {}
    for l in (getattr(api, "links", None) or []):
        try:
            a, b, lv = int(l[0]), int(l[1]), int(l[2])
        except Exception:
            continue
        have[(a, b)] = lv; have[(b, a)] = lv
    issued = m.setdefault("inf_iss", {})
    cap = api.capital
    provs = api.provs
    n = 0
    lim = 16 if api.res > 30000 else 8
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
            if n >= lim: return

def _economy(api, m):
    t = api.t
    if t - m.get("ec_t", -999) < 12: return
    m["ec_t"] = t
    ec = api.economy or {}
    works = ec.get("works") or []
    busy = set(w[1] for w in works if len(w) > 1)
    if api.res > 40000: wcap = 60
    elif api.res > 15000: wcap = 25
    else: wcap = 10
    if len(works) >= wcap: return
    reserve = 15000
    border = set(api.border)
    cand = []
    for r in ec.get("provs") or []:
        p = r.get("prov")
        if p in busy or p in border: continue
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        agg = _f(r.get("agg", 1)) or 1.0
        val = (0.3 * _f(r.get("base", 0)) + 0.8) * agg
        dev = _f(r.get("dev", 0))
        if r.get("can_dev") and dev + 1 <= _f(r.get("room", 0)):
            dc = r.get("dev_cost") or {}
            c = _f(dc.get("res", 100)) if isinstance(dc, dict) else 100
            cand.append((val / (c + 1), "develop", p))
        elif r.get("can_infra") and _f(r.get("infra", 0)) < 3:
            ic = r.get("infra_cost") or {}
            c = _f(ic.get("res", 60)) if isinstance(ic, dict) else 60
            cand.append((0.6 * val / (c + 1), "build", p))
    cand.sort(reverse=True)
    n = len(works)
    for sc, kind, p in cand:
        if n >= wcap or api.res < reserve: break
        r = api.cmd("%s P%d" % (kind, p))
        if r.startswith("ok"):
            n += 1; api.count(kind)

def _policy(api, m):
    if api.t - m.get("pol_t", -999) < 96: return
    m["pol_t"] = api.t
    pe = api.people or {}
    can = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    if "equality" in (can.get("family") or []) and pol.get("family") != "equality":
        if api.cmd("policy family equality").startswith("ok"): api.count("pol_family")
    if api.mp > 8000 and pol.get("service") == "standard" and "light" in (can.get("service") or []):
        api.cmd("policy service light")
    elif api.mp < 2000 and pol.get("service") == "light" and "standard" in (can.get("service") or []):
        api.cmd("policy service standard")
    if "public" in (can.get("health") or []) and pol.get("health") != "public":
        if _f(api.income) > 3 * _f(pe.get("health_cost", 0)) + 50:
            if api.cmd("policy health public").startswith("ok"): api.count("pol_health")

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
    if len(gar) >= 80: return
    border = set(api.border)
    need = []
    for p, pr in provs.items():
        if pr.get("owner") != "me": continue
        ur = _f(pr.get("unrest", 0))
        if ur >= 0.25 and str(p) not in gar and p != api.capital:
            need.append((ur, p))
    if not need: return
    need.sort(reverse=True)
    need = need[:15]
    busy = set(gar.values())
    busy.update(int(x) for x in (m.get("rfp") or {}).keys())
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
        if api.cmd("move %d P%d" % (u["id"], p)).startswith("ok"):
            gar[str(p)] = u["id"]
            api.count("gar_sent")

def _budget_ok(api, m):
    b = getattr(api, "budget", None) or {}
    gross = _f(b.get("income", 0))
    net = b.get("net")
    net = _f(net) if net is not None else _f(api.income)
    share = _f(b.get("upkeep_share", 0))
    if len(api.units) > 8000: return False, net
    nb = max(1, len(api.border))
    if len(api.units) > 70 * nb + 1500: return False, net
    if _f(getattr(api, "old_units", 0)) > 0.1 * max(1, len(api.units)): return False, net
    if net < 0.35 * max(gross, 1.0) or share > 0.6: return False, net
    if api.res < 40000: return False, net
    return True, net

def _recruit(api, units, m):
    if api.t - m.get("rc_t", -999) < 24: return
    m["rc_t"] = api.t
    can = set(getattr(api, "can_raise", None) or ["inf"])
    ok_b, net = _budget_ok(api, m)
    if not ok_b:
        api.count("rec_stop"); return
    cap = min(15, 2 + int(max(0.0, net) / 80.0))
    seq = ["inf", "art", "inf", "grn", "inf", "art"]
    for i in range(cap):
        ty = seq[(m.get("rk", 0) + i) % len(seq)]
        if ty not in can: ty = "inf"
        uc = api.unit_costs.get(ty) or {}
        if api.mp < _f(uc.get("mp", 9)) + 500: break
        if api.res - _f(uc.get("res", 9)) < 40000: break
        if not api.cmd("recruit %s" % ty).startswith("ok"): break
    m["rk"] = m.get("rk", 0) + cap

def _refit(api, units, m):
    if api.t - m.get("rf_t", -999) < 12: return
    m["rf_t"] = api.t
    rfp = m.setdefault("rfp", {})
    byid = dict((u["id"], u) for u in units)
    rc_all = api.refit_cost or {}
    budget = api.res - 3000
    used = {"steel": 0.0, "oil": 0.0, "rare": 0.0}
    ids = []; back = []
    for k in list(rfp.keys()):
        uid = int(k)
        u = byid.get(uid)
        if not u:
            del rfp[k]; continue
        if not u.get("old"):
            if u.get("state") != "refitting":
                back.append(uid); del rfp[k]
            continue
        if api.t - rfp[k] > 60:
            back.append(uid); del rfp[k]; continue
        if u.get("can_refit"):
            rc = rc_all.get(u["type"]) or {}
            c = _f(rc.get("res", 5))
            if c > budget: continue
            okk = True
            for g in used:
                if used[g] + _f(rc.get(g, 0)) > api.stock.get(g, 0) - 50: okk = False
            if not okk: continue
            for g in used: used[g] += _f(rc.get(g, 0))
            budget -= c
            ids.append(uid)
    for u in units:
        if str(u["id"]) in rfp or not u.get("old") or not u.get("can_refit"): continue
        rc = rc_all.get(u["type"]) or {}
        c = _f(rc.get("res", 5))
        if c > budget: break
        okk = True
        for g in used:
            if used[g] + _f(rc.get(g, 0)) > api.stock.get(g, 0) - 50: okk = False
        if not okk: continue
        for g in used: used[g] += _f(rc.get(g, 0))
        budget -= c
        ids.append(u["id"])
        if len(ids) >= 1500: break
    if ids:
        for i in range(0, len(ids), 400):
            if api.cmd("refit " + ",".join(map(str, ids[i:i + 400]))).startswith("ok"):
                api.count("refit_batch")
    if back:
        api.cmd("front " + ",".join(map(str, back)))
    if len(rfp) >= 400 or budget < 2000: return
    gar = set((m.get("gar") or {}).values())
    border = set(api.border)
    cnt = {}; taken = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    new = []
    cands = []
    for u in units:
        if not u.get("old") or u["id"] in gar or str(u["id"]) in rfp: continue
        if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("fighting"): continue
        if u.get("state") in ("routing", "shaken", "assault", "refitting"): continue
        pr = api.provs.get(u["prov"]) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        cands.append((1 if u["prov"] in border else 0, u))
    cands.sort(key=lambda c: c[0])
    for b, u in cands:
        if len(rfp) + len(new) >= 400: break
        p = u["prov"]
        if b:
            if taken.get(p, 0) >= cnt.get(p, 0) // 2: continue
        taken[p] = taken.get(p, 0) + 1
        new.append(u["id"])
    if new:
        if api.cmd("hold " + ",".join(map(str, new))).startswith("ok"):
            for i in new: rfp[str(i)] = api.t
            api.count("refit_hold")

def _front_limit(api, m, units):
    # set a global per-province cap for the front order so stacks don't starve
    if api.t - m.get("fl_t", -999) < 240: return
    for u in units:
        if u.get("front") and u.get("dom", 0) == 0 and not u.get("expand"):
            if api.cmd("front %d max30" % u["id"]).startswith("ok"):
                m["fl_t"] = api.t
                api.count("front_max")
            return

def _no_dry(api, m, units):
    if api.t - m.get("nd_t", -999) < 12: return
    m["nd_t"] = api.t
    ids = []
    for u in units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if not u.get("path") and u.get("plan", -1) in (-1, None): continue
        if u.get("dry") and _f(u.get("rdy", 100)) < 30:
            pr = api.provs.get(u["prov"]) or {}
            if pr.get("owner") == "me":
                ids.append(u["id"])
    if ids:
        for i in range(0, len(ids), 500):
            api.cmd("hold " + ",".join(map(str, ids[i:i + 500])))
        api.count("dry_hold", len(ids))
        rest = m.setdefault("rest", {})
        for i in ids: rest[str(i)] = api.t

def _stand_down(api, m):
    atks = m.get("atks") or []
    if atks:
        byid = set(u["id"] for u in api.units)
        ids = []
        for a in atks:
            ids.extend(i for i in a.get("ids", []) if i in byid)
        if ids:
            api.cmd("front " + ",".join(map(str, ids)))
        m["atks"] = []
    m["victim"] = None

def _assign(api, units, m):
    busy = set((m.get("gar") or {}).values())
    busy.update(int(k) for k in (m.get("rfp") or {}).keys())
    rest = m.setdefault("rest", {})
    byid = dict((u["id"], u) for u in units)
    for k in list(rest.keys()):
        u = byid.get(int(k))
        if not u or _f(u.get("rdy", 0)) >= 70 or api.t - rest[k] > 72:
            del rest[k]
        else:
            busy.add(int(k))
    front_ids = []; scout_ids = []; exp_ids = []
    for u in units:
        if u["id"] in busy: continue
        if u.get("dom", 0) != 0: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u.get("path") or u.get("plan", -1) not in (-1, None): continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: scout_ids.append(u["id"])
            continue
        if api.neutral_border and u["type"] in ("inf", "cav") and len(exp_ids) < 20:
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if scout_ids: api.cmd("explore " + ",".join(map(str, scout_ids)))
    if exp_ids: api.cmd("expand " + ",".join(map(str, exp_ids)))
    if front_ids:
        for i in range(0, len(front_ids), 800):
            api.cmd("front " + ",".join(map(str, front_ids[i:i + 800])))

def tick(api):
    m = api.mem
    units = api.units
    for fn in (_stand_down, _research, _market, _diplo, _depots, _economy, _infra, _policy):
        try:
            fn(api, m)
        except Exception:
            api.count("err" + fn.__name__)
    for fn in (_front_limit, _no_dry, _garrison, _refit, _assign, _recruit):
        try:
            fn(api, m, units) if fn is not _refit and fn is not _assign and fn is not _recruit else fn(api, units, m)
        except Exception:
            api.count("err" + fn.__name__)
```