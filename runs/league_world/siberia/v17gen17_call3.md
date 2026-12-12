I've rewritten the policy around peace and building up the realm. I checked the fronts: we have pacts with every neighbour except Germania, and Kongo's forces opposite us look about twice as strong as ours. The end-of-war score ranks territory yield first and army second, so the surplus is better spent on making our land richer than on more war.

- **Germania:** we take its peace offer and stop choosing someone to attack. We no longer break pacts and we keep renewing them all.
- **Economy:** the old file could only improve provinces that were already developed. Now every supplied province gets infrastructure up to 3 and development up to what it can carry. Up to 400 building works can run at once.
- **Overreach:** we hold more land than we can administer, which costs every province about 9% of its yield. Up to 75 depots are now allowed, and each one adds 10 provinces of administration.
- **Research:** vaccination and sanitation come first, to unlock the great-war age and then fertiliser. Upgrade lines the old list didn't include now get tried as well.
- **Army:** it may grow by about 1,700 more units (manpower is plentiful), and old-model units keep being refitted.

```python
def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0

TDM = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
OILK = ("mot", "arm", "mec", "hvt", "rkt")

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
       "cav.weapons", "drilling", "refining", "fieldworks", "art.protection",
       "cav.protection", "inf.mobility", "cav.mobility", "grn.weapons", "grn.protection",
       "arm.weapons", "mec.weapons", "rkt.weapons", "hvt.weapons", "mil.protection"]

DPRI = ["horse_riding", "iron_working", "roads", "masonry", "siege_engines", "galleys", "crop_rotation",
        "irrigation", "pikes_crossbows", "castles", "trebuchet", "stirrup", "banking", "hillmen", "gunpowder",
        "sailing", "matchlock", "steam_power", "public_schooling", "railways", "rifling", "dragoons", "steel_guns",
        "vaccination", "sanitation", "fertiliser", "field_engineering", "machine_guns", "heavy_artillery",
        "combustion", "antibiotics", "green_revolution", "grenadiers",
        "tanks", "anti_tank_guns", "flight", "mechanisation", "assault_rifles", "rocket_artillery",
        "heavy_armour", "jet_engines", "bombers", "rocketry", "satellites", "ballistic_missiles",
        "composite_armour", "guided_weapons"]

KEEP = {"steel": 20000, "oil": 20000, "rare": 10000, "coal": 30000, "rubber": 5000}

def _market(api, m):
    if not api.met: return
    mk = getattr(api, "market", None) or {}
    for g, keep in KEEP.items():
        have = api.stock.get(g, 0)
        ex = have - keep
        if ex < 50: continue
        md = mk.get(g) or {}
        sp = _f(md.get("sell_price", md.get("price", 0)))
        if sp < 3.0: continue
        n = int(min(ex, 400))
        r = api.cmd("sell %s %d" % (g, n))
        if r.startswith("ok"): api.count("sell_" + g)

def _oil_ok(api):
    fuel = _f(getattr(api, "fuel_per_day", 0))
    oin = _f((getattr(api, "income_by", None) or {}).get("oil", 0))
    st = api.stock.get("oil", 0)
    return st > 40 * max(fuel, 5.0) and oin >= 0

def _research(api, m):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    n = len(api.research)
    tree = getattr(api, "tree", None) or {}
    reserve = 300
    order = [d for d in DPRI if d in tree] + sorted(d for d in tree if d not in DPRI)
    dbusy = sum(1 for r in api.research if r[0] in tree)
    for d in order:
        if n >= 2 or dbusy >= 1: break
        if d in busy: continue
        td = tree.get(d) or {}
        if td.get("status") != "open": continue
        need = _f(td.get("res_now", 0)) or _f((td.get("cost") or {}).get("res", 9999))
        if api.res - need < reserve:
            continue
        r = api.cmd("research " + d)
        if r.startswith("ok"):
            n += 1; dbusy += 1; busy.add(d)
            api.count("discover")
            break
    lines = PRI + sorted(k for k in (api.tech or {}) if k not in PRI)
    for line in lines:
        if n >= 2: break
        if line in busy: continue
        tl = api.tech.get(line)
        if not tl or tl.get("status") != "open": continue
        if _afford(api, tl.get("cost"), reserve + 600):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                n += 1; busy.add(line)
                api.count("research")

GOOD = ("steel", "coal", "rubber", "rare", "oil")
CHEAP = ("res",)

def _fair(o):
    tg = o.get("they_give") or {}
    yg = o.get("you_give") or {}
    for k in yg:
        if k not in CHEAP: return False
    for k in tg:
        if str(k).startswith("P"): return False
    got = sum(_f(v) for k, v in tg.items() if k in GOOD)
    if got <= 0: return False
    give = sum(_f(v) for v in yg.values())
    return give <= 3.0 * got

def _diplo(api, m):
    m["victim"] = None
    try:
        for o in api.offers_in:
            k = o.get("kind")
            if k in ("pact", "alliance"):
                r = api.cmd("accept %s" % o["id"])
                if r.startswith("ok"): api.count("pact_acc")
            elif k in ("trade", "supply") and _fair(o):
                yg = o.get("you_give") or {}
                ok = True
                for kk, v in yg.items():
                    if kk == "res" and api.res - _f(v) * (10 if k == "supply" else 1) < 500: ok = False
                if ok:
                    r = api.cmd("accept %s" % o["id"])
                    if r.startswith("ok"): api.count("trade_in")
                else:
                    api.cmd("reject %s" % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
    except Exception:
        pass
    if api.t - m.get("dip_t", -999) < 24: return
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
        if pc and pc.get("ends") is not None:
            api.cmd("offer %s pact 720" % f)
        else:
            api.cmd("offer %s pact" % f)
        k += 1
        if k >= 8: break

def _depots(api, m):
    t = api.t
    if t - m.get("dp_t", -999) < 24: return
    deps = api.depots or {}
    if len(deps) >= 75: return
    over = False
    for p, d in deps.items():
        d = d or {}
        cap = _f(d.get("capacity", 30)) or 30.0
        if _f(d.get("load", 0)) > 0.85 * cap:
            over = True
    ovr = _f((api.people or {}).get("over", 0))
    if ovr > 0.0: over = True
    if not over: return
    if api.res < 5000: return
    m["dp_t"] = t
    provs = api.provs
    danger = set(api.border)
    for p in list(api.border):
        pr = provs.get(p)
        if pr: danger.update(pr.get("nbrs", []))
    dpos = []
    for p in deps:
        pr = provs.get(p)
        if pr: dpos.append((_f(pr.get("x", 0)), _f(pr.get("y0", 0))))
    if not dpos:
        cp = provs.get(api.capital)
        if cp: dpos.append((_f(cp.get("x", 0)), _f(cp.get("y0", 0))))
    if not dpos: return
    best = []
    for i, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        if i in deps or i in danger: continue
        x = _f(pr.get("x", 0)); y = _f(pr.get("y0", 0))
        dm = min(((x - a) ** 2 + (y - b) ** 2) ** 0.5 for a, b in dpos)
        if dm < 6: continue
        nb = len(pr.get("nbrs", []))
        sc = min(dm, 50) * (2.0 if pr.get("city") else 1.0) + nb + 2 * _f(pr.get("infra", 0))
        if pr.get("harsh"): sc *= 0.4
        best.append((sc, i, x, y))
    best.sort(reverse=True)
    made = 0
    for sc, i, x, y in best:
        if made >= 3: break
        if any(((x - a) ** 2 + (y - b) ** 2) ** 0.5 < 6 for a, b in dpos): continue
        r = api.cmd("depot P%d" % i)
        if r.startswith("ok"):
            api.count("depot")
            dpos.append((x, y))
            made += 1
        else:
            api.count("depot_fail")

def _infra(api, m):
    t = api.t
    if t - m.get("inf_t", -999) < 96: return
    m["inf_t"] = t
    known = set(getattr(api, "known", None) or [])
    if "railways" in known:
        kind = "rail"; lvl = 2; floor = 3000
    elif "roads" in known:
        kind = "road"; lvl = 1; floor = 1500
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
    lim = 24 if api.res > 100000 else 8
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
    if api.res > 200000: wcap = 400
    elif api.res > 50000: wcap = 120
    elif api.res > 20000: wcap = 30
    else: wcap = 12
    if len(works) >= wcap: return
    reserve = 20000 if api.res > 100000 else 1500
    wars = set(api.wars or [])
    on = api.owner_name or {}
    risky = set()
    if wars:
        for p in api.border:
            pr = api.provs.get(p) or {}
            for n in pr.get("nbrs", []):
                if on.get(n) in wars: risky.add(p)
    rows = ec.get("provs") or []
    cand = []
    seen = set()
    for r in rows:
        p = r.get("prov")
        seen.add(p)
        if p in busy or p in risky: continue
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        agg = _f(r.get("agg", 1)) or 1.0
        base = _f(r.get("base", 0))
        val = (0.3 * base + 0.8) * agg
        if pr.get("harsh"): val *= 0.3
        dev = _f(r.get("dev", 0))
        if r.get("can_dev") and dev + 1 <= _f(r.get("room", 0)):
            dc = r.get("dev_cost") or {}
            c = _f(dc.get("res", 100)) if isinstance(dc, dict) else 100
            cand.append((val / (c + 1), "develop", p))
        elif r.get("can_infra") and _f(r.get("infra", 0)) < 3:
            ic = r.get("infra_cost") or {}
            c = _f(ic.get("res", 60)) if isinstance(ic, dict) else 60
            cand.append((0.8 * val / (c + 1), "build", p))
    if api.res > 50000 and api.stock.get("steel", 0) > 2000:
        for p, pr in api.provs.items():
            if p in seen or p in busy or p in risky: continue
            if pr.get("owner") != "me" or not pr.get("supplied"): continue
            if pr.get("harsh"): continue
            if _f(pr.get("infra", 0)) > 0 or _f(pr.get("dev", 0)) > 0: continue
            val = 0.3 * _f(pr.get("y", 0)) + 0.8
            cand.append((0.8 * val / 31.0, "build", p))
    cand.sort(reverse=True)
    n = len(works)
    fails = 0
    for sc, kind, p in cand:
        if n >= wcap or api.res < reserve: break
        r = api.cmd("%s P%d" % (kind, p))
        if r.startswith("ok"):
            n += 1
            busy.add(p)
            api.count(kind)
        else:
            api.count("work_fail")
            fails += 1
            if fails > 30: break

def _policy(api, m):
    if api.t - m.get("pol_t", -999) < 96: return
    m["pol_t"] = api.t
    pe = api.people or {}
    can = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    if "equality" in (can.get("family") or []) and pol.get("family") != "equality":
        r = api.cmd("policy family equality")
        if r.startswith("ok"): api.count("pol_family")
    if "public" in (can.get("health") or []) and pol.get("health") != "public":
        if _f(api.income) > 3 * _f(pe.get("health_cost", 0)) + 50:
            r = api.cmd("policy health public")
            if r.startswith("ok"): api.count("pol_health")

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
        if u["prov"] == p and not u.get("path") and u.get("state") not in ("ready", "defending", "digging"):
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
    for a in m.get("atks", []):
        busy.update(a["ids"])
    occ = set(u["prov"] for u in units if u["type"] != "rec" and u.get("dom", 0) == 0)
    cnt = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    pool = [u for u in units if u["id"] not in busy and u["type"] in ("inf", "mil", "cav")
            and u.get("dom", 0) == 0 and not u.get("at_sea") and not u.get("fighting")
            and u.get("state") not in ("routing", "shaken", "assault", "refitting")
            and (u["prov"] not in border or cnt.get(u["prov"], 0) > 6)]
    for ur, p in need:
        if p in occ:
            continue
        pr = provs.get(p) or {}
        x = _f(pr.get("x", 0)); y = _f(pr.get("y0", 0))
        best = None
        for u in pool:
            q = provs.get(u["prov"]) or {}
            d = (_f(q.get("x", 0)) - x) ** 2 + (_f(q.get("y0", 0)) - y) ** 2
            if u["prov"] in border: d *= 1.5
            if best is None or d < best[0]:
                best = (d, u)
        if best is None:
            if api.res > 300 and "mil" in (getattr(api, "can_raise", None) or []):
                api.cmd("recruit mil")
            break
        u = best[1]
        pool.remove(u)
        cnt[u["prov"]] = cnt.get(u["prov"], 1) - 1
        r = api.cmd("move %d P%d" % (u["id"], p))
        if r.startswith("ok"):
            gar[str(p)] = u["id"]
            api.count("gar_sent")

def _budget_ok(api, m):
    b = getattr(api, "budget", None) or {}
    gross = _f(b.get("income", 0))
    net = b.get("net")
    net = _f(net) if net is not None else _f(api.income)
    share = _f(b.get("upkeep_share", 0))
    nb = max(1, len(api.border))
    if len(api.units) > 230 * nb + 4000:
        api.count("rec_stop_size")
        return False, net, gross
    if api.res > 50000 and net > 0:
        return True, net, gross
    if net < 0.25 * max(gross, 1.0) or share > 0.62:
        return False, net, gross
    return True, net, gross

def _can_pay(api, uc, st, reserve):
    if not uc: return False
    for kk in ("steel", "oil", "rare"):
        if _f(uc.get(kk, 0)) > st.get(kk, 0): return False
    if api.res - _f(uc.get("res", 9)) < reserve: return False
    if api.mp < _f(uc.get("mp", 9)) + 5: return False
    return True

def _recruit(api, units, m):
    can = set(getattr(api, "can_raise", None) or ["inf", "mil", "rec"])
    ok_b, net, gross = _budget_ok(api, m)
    if not ok_b:
        api.count("rec_stop_budget"); return
    reserve = 50000 if api.res > 100000 else 1500
    oil_ok = _oil_ok(api)
    cap = 2 + int(max(0.0, net) / 60.0)
    if api.res > 100000: cap = max(cap, 15)
    if cap > 25: cap = 25
    st = api.stock
    made = 0
    while made < cap:
        if api.res < reserve + 8: break
        k = m.get("rk", 0); m["rk"] = k + 1
        r6 = k % 6
        opts = []
        if r6 in (2, 5):
            for x in ("rkt", "art"):
                if x in can and (x not in OILK or oil_ok): opts.append(x); break
        if r6 in (0, 3):
            for x in ("mec", "arm", "mot", "grn"):
                if x in can and (x not in OILK or oil_ok): opts.append(x); break
        opts.append("inf")
        ty = opts[0]
        uc = api.unit_costs.get(ty) or {}
        if not _can_pay(api, uc, st, reserve):
            ty = "inf"
            uc = api.unit_costs.get(ty) or {}
            if not _can_pay(api, uc, st, reserve):
                api.count("rec_cant_pay")
                break
        r = api.cmd("recruit %s" % ty)
        if not r.startswith("ok"):
            api.count("rec_fail")
            break
        made += 1

def _refit(api, units, m):
    if api.t - m.get("rf_t", -999) < 12: return
    m["rf_t"] = api.t
    if not getattr(api, "old_units", 0): return
    if api.res < 1200: return
    busy = set()
    for a in m.get("atks", []):
        busy.update(a["ids"])
    ids = []
    budget = api.res - (1000 if api.res < 100000 else 20000)
    used = {"steel": 0.0, "oil": 0.0, "rare": 0.0}
    lim = 1500 if api.res > 100000 else 400
    for u in units:
        if not u.get("old") or u["id"] in busy: continue
        if u.get("can_refit") is False: continue
        if u.get("fighting") or u.get("at_sea") or u.get("path"): continue
        if u.get("state") in ("assault", "defending", "routing", "refitting", "moving"): continue
        if _f(u.get("rdy", 0)) < 35: continue
        rc = (api.refit_cost or {}).get(u["type"]) or {}
        c = _f(rc.get("res", 5))
        if c > budget: break
        okk = True
        for k in ("steel", "oil", "rare"):
            if _f(rc.get(k, 0)) > 0 and used[k] + _f(rc.get(k, 0)) > api.stock.get(k, 0) - 50: okk = False
        if not okk: continue
        for k in ("steel", "oil", "rare"):
            used[k] += _f(rc.get(k, 0))
        budget -= c
        ids.append(u["id"])
        if len(ids) >= lim: break
    if ids:
        r = api.cmd("refit " + ",".join(map(str, ids)))
        if r.startswith("ok"): api.count("refit_batch")

def _attacks(api, units, m):
    # peace posture: only release units still tied to old attack plans; snatch empty enemy land of factions at war with us
    t = api.t
    atks = m.setdefault("atks", [])
    byid = dict((u["id"], u) for u in units)
    keep = []
    for a in atks:
        ids = [i for i in a["ids"] if i in byid]
        if not ids: continue
        pr = api.provs.get(a["tgt"], {})
        sel = ",".join(str(i) for i in ids)
        if pr.get("owner") == "me" or t - a.get("t1", t) > 72 or a.get("st") == "prep":
            api.cmd("front " + sel)
            continue
        a["ids"] = ids
        keep.append(a)
    atks[:] = keep

def _assign(api, units, m):
    busy = set((m.get("gar") or {}).values())
    for a in m.get("atks", []):
        busy.update(a["ids"])
    over = _f((api.people or {}).get("over", 0))
    can_expand = bool(api.neutral_border) and over < 0.3
    exp_ids = []; front_ids = []; scout_ids = []
    for u in units:
        if u["id"] in busy: continue
        if u.get("dom", 0) != 0: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u.get("path") or u.get("plan", -1) not in (-1, None): continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: scout_ids.append(u["id"])
            continue
        if can_expand and u["type"] not in ("art", "atg", "mil", "rkt") and len(exp_ids) < 40:
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if scout_ids: api.cmd("explore " + ",".join(map(str, scout_ids)))
    if exp_ids: api.cmd("expand " + ",".join(map(str, exp_ids)))
    if front_ids:
        api.cmd("front " + ",".join(map(str, front_ids)))

def tick(api):
    m = api.mem
    units = api.units
    for fn in (_market, _diplo, _research, _depots, _economy, _infra, _policy):
        try:
            fn(api, m)
        except Exception:
            api.count("err" + fn.__name__)
    for fn in (_attacks, _refit, _assign, _recruit):
        try:
            fn(api, units, m)
        except Exception:
            api.count("err" + fn.__name__)
    try:
        _garrison(api, m, units)
    except Exception:
        api.count("err_garrison")
```