The collapse from 872 to 342 provinces came from my own "focus" logic. It sent nearly all units "vs haedong", which is a faction we are not at war with and which keeps asking for peace. It also rejected Haedong's pacts. Germania meanwhile faced 12k of our strength against its 540k and overran us. Recruitment was also throttled to 60 units per tick, though we hold 2.2M res and 1.9M manpower and modern infantry needs no steel.

Fixes:
1) Drop focus and put every unit back on the whole front, weighted toward war fronts.
2) Accept all pacts, offer pacts to everyone including Germania, and never break pacts.
3) Recruit in bulk: up to 500 a tick when rich, in batched commands spread over cities nearest the war front, falling back to inf while steel is 0. Raise the unit cap to 28000.
4) Only attack factions we are at war with, or ones that are clearly weaker.

```python
def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0

TDM = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
OILK = ("mot", "arm", "mec", "hvt", "rkt")
UCAP = 28000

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
       "grn.mobility", "mtn.weapons", "mtn.protection", "arm.weapons", "mec.weapons",
       "art.mobility", "rkt.weapons", "hvt.weapons",
       "arm.mobility", "hvt.mobility", "mec.mobility", "rkt.mobility", "mot.mobility",
       "arm.protection", "hvt.protection", "mec.protection", "rkt.protection",
       "atg.weapons", "atg.protection", "atg.mobility", "mot.weapons", "mot.protection"]

DPRI = ["horse_riding", "iron_working", "roads", "masonry", "siege_engines", "crop_rotation",
        "irrigation", "pikes_crossbows", "stirrup", "castles", "trebuchet", "banking", "hillmen", "gunpowder",
        "matchlock", "steam_power", "public_schooling", "railways", "rifling", "dragoons", "steel_guns",
        "field_engineering", "grenadiers", "sanitation", "vaccination", "combustion", "machine_guns", "heavy_artillery",
        "tanks", "anti_tank_guns", "flight", "fertiliser", "mechanisation", "assault_rifles", "rocket_artillery",
        "heavy_armour", "jet_engines", "rocketry", "ballistic_missiles", "satellites", "bombers",
        "composite_armour", "guided_weapons", "antibiotics", "navigation"]

def _oil_ok(api):
    fuel = _f(getattr(api, "fuel_per_day", 0))
    oin = _f((getattr(api, "income_by", None) or {}).get("oil", 0))
    st = api.stock.get("oil", 0)
    return st > 40 * max(fuel, 5.0) and (oin >= 0 or st > 5000)

def _research(api, m):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    n = len(api.research)
    tree = getattr(api, "tree", None) or {}
    reserve = 150 if api.t < 300 else 500
    order = [d for d in DPRI if d in tree] + sorted(d for d in tree if d not in DPRI)
    dbusy = sum(1 for r in api.research if r[0] in tree)
    if getattr(api, "discovery", None): dbusy = max(dbusy, 1)
    for d in order:
        if n >= 2 or dbusy >= 1: break
        if d in busy: continue
        td = tree.get(d) or {}
        if td.get("status") != "open": continue
        need = _f(td.get("res_now", 0)) or _f((td.get("cost") or {}).get("res", 9999))
        if api.res - need < reserve:
            break
        r = api.cmd("research " + d)
        if r.startswith("ok"):
            n += 1; dbusy += 1; busy.add(d)
            api.count("discover")
        break
    if n >= 2 or n == 0 and dbusy == 0 and api.t < 200: return
    for line in PRI:
        if n >= 2: break
        if line in busy: continue
        tl = api.tech.get(line)
        if not tl or tl.get("status") != "open": continue
        if _afford(api, tl.get("cost"), reserve + 400):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                n += 1
                api.count("research")

def _pick_victim(api, m):
    # no more victims: we are on the defensive, keep everyone's pacts
    m["victim"] = None
    m["focus"] = []

GOOD = ("steel", "coal", "rubber", "rare", "oil")
CHEAP = ("res",)

def _fair(api, o):
    tg = o.get("they_give") or {}
    yg = o.get("you_give") or {}
    for k in yg:
        if k not in CHEAP: return False
    for k in tg:
        if str(k).startswith("P"): return False
    got = sum(_f(v) for k, v in tg.items() if k in GOOD)
    if got <= 0: return False
    give = sum(_f(v) for v in yg.values())
    mult = 3.0
    if api.res > 500000 and _f(tg.get("steel", 0)) > 0: mult = 40.0
    elif api.res > 500000: mult = 10.0
    return give <= mult * got

def _diplo(api, m):
    try:
        for o in api.offers_in:
            k = o.get("kind")
            if k in ("pact", "alliance"):
                r = api.cmd("accept %s" % o["id"])
                if r.startswith("ok"): api.count("pact_acc")
            elif k in ("trade", "supply") and _fair(api, o):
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
        if k >= 10: break
    if api.t - m.get("tr_t", -999) >= 96:
        m["tr_t"] = api.t
        cands = [f for f in api.met if f not in out]
        pw = api.powers or {}
        need_coal = api.stock.get("coal", 0) < 150
        known = set(getattr(api, "known", None) or [])
        need_oil = ("combustion" in known) and not _oil_ok(api)
        def dep(f, kd):
            return _f(((pw.get(f) or {}).get("deposits") or {}).get(kd, 0))
        if need_coal and api.res > 2000:
            for f in sorted(cands, key=lambda f: -dep(f, "coal"))[:2]:
                api.cmd("offer %s trade 120 res for 50 coal" % f)
        if need_oil and api.res > 4000:
            amt = 400 if api.res > 100000 else 150
            for f in sorted(cands, key=lambda f: -dep(f, "oil"))[:3]:
                if dep(f, "oil") <= 0: continue
                r = api.cmd("offer %s trade %d res for %d oil" % (f, amt, amt // 3))
                if r.startswith("ok"): api.count("oil_offer")

def _steel(api, m):
    t = api.t
    if t - m.get("st_t", -999) < 24: return
    m["st_t"] = t
    if not api.met: return
    st = api.stock.get("steel", 0)
    try:
        mk = (getattr(api, "market", None) or {}).get("steel") or {}
        stk = _f(mk.get("stock", 0))
        if stk >= 1 and api.res > 50000 and st < 20000:
            r = api.cmd("buy steel %d" % int(min(stk, 3000)))
            if r.startswith("ok"): api.count("buy_steel")
    except Exception:
        pass
    if st > 4000 or api.res < 100000: return
    if t - m.get("sto_t", -999) < 48: return
    m["sto_t"] = t
    out = set()
    try:
        for o in api.offers_out:
            out.add(o.get("to"))
    except Exception:
        pass
    wars = set(getattr(api, "wars", None) or [])
    pw = api.powers or {}
    def dep(f):
        return _f(((pw.get(f) or {}).get("deposits") or {}).get("steel", 0))
    cands = [f for f in api.met if f not in out and f not in wars and dep(f) > 0]
    cands.sort(key=lambda f: -dep(f))
    for f in cands[:6]:
        n = int(max(60, min(500, dep(f) * 3)))
        r = api.cmd("offer %s trade %d res for %d steel" % (f, n * 40, n))
        if r.startswith("ok"): api.count("steel_offer")

def _depots(api, m):
    t = api.t
    if t < 30 or t - m.get("dp_t", -999) < 24: return
    deps = api.depots or {}
    pe = api.people or {}
    over_r = _f(pe.get("over", 0))
    rich = api.res > 20000
    maxd = 110 if rich else 26
    if len(deps) >= maxd: return
    pending = 0
    over = False
    for p, d in deps.items():
        d = d or {}
        if _f(d.get("opens_in", 0)) > 0:
            pending += 1
            continue
        cap = _f(d.get("capacity", 30)) or 30.0
        if _f(d.get("load", 0)) > 0.85 * cap:
            over = True
    if pending >= (2 if rich else 1): return
    admin_need = rich and over_r > 0.01
    if not over and not admin_need: return
    dc = getattr(api, "depot_cost", 150)
    cost = _f(dc.get("res", 150)) if isinstance(dc, dict) else _f(dc)
    if cost <= 0: cost = 150
    if api.res < cost + 60: return
    m["dp_t"] = t
    provs = api.provs
    danger = set(api.border)
    dpos = []
    for p in deps:
        pr = provs.get(p)
        if pr: dpos.append((_f(pr.get("x", 0)), _f(pr.get("y0", 0))))
    if not dpos:
        cp = provs.get(api.capital)
        if cp: dpos.append((_f(cp.get("x", 0)), _f(cp.get("y0", 0))))
    if not dpos: return
    mind = 9 if admin_need else 12
    best = []
    for i, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        if i in deps or i in danger: continue
        x = _f(pr.get("x", 0)); y = _f(pr.get("y0", 0))
        dm = min(((x - a) ** 2 + (y - b) ** 2) ** 0.5 for a, b in dpos)
        if dm < mind: continue
        nb = sum(1 for n in pr.get("nbrs", []) if (provs.get(n) or {}).get("owner") == "me")
        sc = min(dm, 50) * (2.0 if pr.get("city") else 1.0) + nb + 2 * _f(pr.get("infra", 0))
        if pr.get("harsh"): sc *= 0.4
        best.append((sc, i))
    best.sort(reverse=True)
    for sc, i in best[:4]:
        r = api.cmd("depot P%d" % i)
        if r.startswith("ok"):
            api.count("depot_admin" if admin_need and not over else "depot")
            return
        api.count("depot_fail")

def _infra(api, m):
    t = api.t
    if t < 200 or t - m.get("inf_t", -999) < 96: return
    m["inf_t"] = t
    known = set(getattr(api, "known", None) or [])
    if "railways" in known:
        kind = "rail"; lvl = 2; floor = 3000
    elif "roads" in known:
        kind = "road"; lvl = 1; floor = 600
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
    if api.res > 300000: lim = 40
    elif api.res > 100000: lim = 16
    else: lim = 8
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
            if kind == "rail" and api.stock.get("steel", 0) < 2000: return
            r = api.cmd("%s P%d P%d" % (kind, a, b))
            issued[k] = t
            if r.startswith("ok"):
                n += 1
                api.count(kind)
            if n >= lim: return

def _economy(api, m):
    t = api.t
    if t < 100 or t - m.get("ec_t", -999) < 12: return
    m["ec_t"] = t
    ec = api.economy or {}
    works = ec.get("works") or []
    busy = set(w[1] for w in works if len(w) > 1)
    if api.res > 400000: wcap = 200
    elif api.res > 200000: wcap = 120
    elif api.res > 20000: wcap = 30
    else: wcap = 12
    if len(works) >= wcap: return
    reserve = 500 if t < 600 else 1000
    border = set(api.border)
    rows = ec.get("provs") or []
    cand = []
    for r in rows:
        p = r.get("prov")
        if p in busy or p in border: continue
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        agg = _f(r.get("agg", 1)) or 1.0
        base = _f(r.get("base", 0))
        val = (0.3 * base + 0.8) * agg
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
            n += 1
            busy.add(p)
            api.count(kind)
        else:
            api.count("work_fail")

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
    gmax = 150 if api.res > 100000 else 60
    if len(gar) >= gmax: return
    border = set(api.border)
    need = []
    for p, pr in provs.items():
        if pr.get("owner") != "me": continue
        ur = _f(pr.get("unrest", 0))
        if ur >= 0.3 and str(p) not in gar and p != api.capital:
            need.append((ur, p))
    if not need: return
    need.sort(reverse=True)
    need = need[:(25 if gmax > 60 else 12)]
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
    extra = 0
    if api.res > 100000:
        extra = min(25000, int((api.res - 100000) / 35.0))
    lim = 220 * nb + 3000 + extra
    lim = min(lim, UCAP)
    if len(api.units) > lim:
        api.count("rec_stop_size")
        return False, net, gross, lim
    if api.res > 150000:
        if net < -6000:
            return False, net, gross, lim
        return True, net, gross, lim
    if net < 0.25 * max(gross, 1.0) or share > 0.62:
        return False, net, gross, lim
    return True, net, gross, lim

def _rec_cities(api, m):
    t = api.t
    if t - m.get("rc_t", -999) < 48 and m.get("rc"):
        return m["rc"]
    m["rc_t"] = t
    provs = api.provs
    border = set(api.border)
    wars = set(getattr(api, "wars", None) or [])
    fr = getattr(api, "fronts", None) or {}
    targets = []
    for f, d in fr.items():
        if f in wars or (d or {}).get("relation") == "war":
            for p in (d or {}).get("provs") or []:
                pr = provs.get(p)
                if pr: targets.append((_f(pr.get("x", 0)), _f(pr.get("y0", 0))))
    cs = []
    for c in (api.cities or []):
        pr = provs.get(c) or {}
        if not pr.get("supplied") or c in border: continue
        if targets:
            x = _f(pr.get("x", 0)); y = _f(pr.get("y0", 0))
            d = min((x - a) ** 2 + (y - b) ** 2 for a, b in targets)
        else:
            d = 0.0
        cs.append((d, c))
    cs.sort()
    res = [c for _, c in cs[:5]]
    if not res: res = [api.capital]
    m["rc"] = res
    return res

def _recruit(api, units, m):
    t = api.t
    can = set(getattr(api, "can_raise", None) or ["inf", "mil", "rec"])
    ok_b, net, gross, lim = _budget_ok(api, m)
    if not ok_b:
        api.count("rec_stop_budget"); return
    b = getattr(api, "budget", None) or {}
    itr = b.get("in_training", 0)
    itr = _f(itr) if isinstance(itr, (int, float)) else (len(itr) if isinstance(itr, (list, dict)) else 0)
    room = int(lim - len(api.units) - itr)
    if room <= 0:
        api.count("rec_room_full"); return
    cnt = {}
    for u in units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    armour_seen = False
    for e in api.enemy.values():
        ty = e.get("types") or {}
        try:
            if any(k in ty for k in ("arm", "hvt", "mec")): armour_seen = True
        except Exception:
            pass
    reserve = 900
    if api.res > 150000:
        reserve = 60000
    oil_ok = _oil_ok(api)
    rich = api.res > 200000
    cap = 4 + int(max(0, api.res - reserve) // 150)
    if not rich:
        cap = min(cap, 2 + int(max(0.0, net) / 40.0))
        cap = min(cap, 25)
    else:
        cap = min(cap, 500)
    cap = min(cap, room)
    res = api.res; mp = api.mp
    st = dict(api.stock)
    plan = {}
    made = 0
    def pay(uc):
        if not uc: return False
        for kk in ("steel", "oil", "rare"):
            if _f(uc.get(kk, 0)) > st.get(kk, 0): return False
        if res - _f(uc.get("res", 9)) < reserve: return False
        if mp < _f(uc.get("mp", 9)) + 5: return False
        return True
    while made < cap:
        if res < reserve + 8: break
        if mp < 2000 and rich: break
        k = m.get("rk", 0); m["rk"] = k + 1
        r6 = k % 6
        opts = []
        if armour_seen and "atg" in can and r6 == 1: opts.append("atg")
        if r6 in (2, 5) or (rich and r6 == 1):
            for x in ("rkt", "art"):
                if x in can and (x not in OILK or oil_ok): opts.append(x); break
        if r6 in (0, 3):
            for x in ("mec", "arm", "mot", "grn"):
                if x in can and (x not in OILK or oil_ok): opts.append(x); break
        if r6 == 4:
            for x in ("hvt", "arm", "grn"):
                if x in can and (x not in OILK or oil_ok): opts.append(x); break
        opts.append("inf")
        ty = opts[0]
        uc = api.unit_costs.get(ty) or {}
        if not pay(uc):
            ty = "inf"
            uc = api.unit_costs.get(ty) or {}
            if not pay(uc):
                api.count("rec_cant_pay")
                break
        res -= _f(uc.get("res", 9)); mp -= _f(uc.get("mp", 9))
        for kk in ("steel", "oil", "rare"):
            st[kk] = st.get(kk, 0) - _f(uc.get(kk, 0))
        plan[ty] = plan.get(ty, 0) + 1
        cnt[ty] = cnt.get(ty, 0) + 1
        made += 1
    if not plan: return
    cities = _rec_cities(api, m)
    for ty, n in plan.items():
        k = max(1, min(len(cities), (n + 19) // 20))
        per = (n + k - 1) // k
        left = n
        for c in cities[:k]:
            if left <= 0: break
            q = min(per, left)
            r = api.cmd("recruit %s %d P%d" % (ty, q, c))
            if not r.startswith("ok"):
                r = api.cmd("recruit %s %d" % (ty, q))
                if not r.startswith("ok"):
                    api.count("rec_fail")
                    m["rc"] = None
                    break
            left -= q
            api.count("rec_" + ty, q)

def _trim(api, units, m):
    t = api.t
    if t - m.get("trim_t", -999) < 24: return
    m["trim_t"] = t
    extra = len(units) - UCAP
    if extra <= 0: return
    busy = set((m.get("gar") or {}).values())
    for a in m.get("atks", []):
        busy.update(a["ids"])
    c = []
    for u in units:
        if u["id"] in busy or u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("fighting") or u.get("state") in ("assault", "defending"): continue
        if u["type"] == "rec": continue
        s = 0.0
        if u["type"] in ("mil", "cav"): s += 3
        if u.get("old"): s += 2
        if u.get("dry"): s += 2
        s -= _f(u.get("xp", 0)) / 50.0
        if s < 2: continue
        c.append((-s, u["id"]))
    if not c: return
    c.sort()
    ids = [i for _, i in c[:min(extra, 400)]]
    r = api.cmd("disband " + ",".join(map(str, ids)))
    if r.startswith("ok"): api.count("disband", len(ids))
    else: api.count("disband_fail")

def _unfocus(api, units, m):
    m["focus"] = []
    if not m.get("fw_set"):
        r = api.cmd("frontweights 4 0.3")
        m["fw_set"] = 1
    if m.get("unf_done"): return
    busy = set((m.get("gar") or {}).values())
    for a in m.get("atks", []):
        busy.update(a["ids"])
    ids = [u["id"] for u in units if u.get("dom", 0) == 0 and not u.get("at_sea")
           and u["type"] != "rec" and u["id"] not in busy and u.get("front")]
    for i in range(0, len(ids), 600):
        api.cmd("front " + ",".join(map(str, ids[i:i + 600])))
    m["unf_done"] = 1
    api.count("unfocus", len(ids))

def _refit(api, units, m):
    if api.t - m.get("rf_t", -999) < 12: return
    m["rf_t"] = api.t
    if not getattr(api, "old_units", 0): return
    if api.res < 700: return
    border = set(api.border)
    near = set(border)
    for p in border:
        pr = api.provs.get(p)
        if pr: near.update(pr.get("nbrs", []))
    busy = set()
    for a in m.get("atks", []):
        busy.update(a["ids"])
    ids = []
    budget = api.res - (500 if api.res < 100000 else 20000)
    used = {"steel": 0.0, "oil": 0.0, "rare": 0.0}
    cands = []
    for u in units:
        if not u.get("old") or u["id"] in busy: continue
        if u.get("can_refit") is False: continue
        if u.get("fighting") or u.get("at_sea"): continue
        if u.get("path"): continue
        if u.get("state") in ("assault", "defending", "routing", "refitting", "moving"): continue
        if _f(u.get("rdy", 0)) < 35: continue
        pr = api.provs.get(u["prov"])
        if not pr or pr.get("owner") != "me" or not pr.get("supplied"): continue
        pri = 0 if u["prov"] not in near else 1
        tp = 0 if u["type"] in ("art", "grn") else 1
        cands.append((pri, tp, -_f(u.get("xp", 0)), u))
    cands.sort(key=lambda c: (c[0], c[1], c[2]))
    if api.res > 300000: lim = 3000
    elif api.res > 100000: lim = 1200
    else: lim = 400
    for pri, tp, _, u in cands:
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

def _pwin(api, mys, es, tdf, fort, city, rdy, heavy, dirs):
    try:
        md = api.model or {}
        w = md.get("w"); mu = md.get("mean"); sd = md.get("std")
        if not w or not mu or not sd: return None
        x = [math.log((mys + 1.0) / (es + 1.0)), tdf, fort, 1.0 if city else 0.0, 0.4, rdy, heavy, dirs]
        z = _f(md.get("b", 0))
        for i in range(min(len(w), len(x))):
            s = sd[i] if sd[i] else 1.0
            z += w[i] * (x[i] - mu[i]) / s
        if z > 30: return 1.0
        if z < -30: return 0.0
        return 1.0 / (1.0 + math.exp(-z))
    except Exception:
        return None

HEAVY = ("art", "eng", "rkt", "arm", "hvt")

def _strike(api, a, t):
    if not getattr(api, "missiles", False): return
    if api.res < 5000 or api.stock.get("oil", 0) < 500 or api.stock.get("rare", 0) < 200: return
    tgt = a["tgt"]
    if tgt not in api.enemy: return
    if a.get("sk", 0) >= 3 or t - a.get("skt", -99) < 12: return
    r = api.cmd("strike P%d" % tgt)
    a["skt"] = t
    if r.startswith("ok"):
        a["sk"] = a.get("sk", 0) + 1
        api.count("strike")

def _attacks(api, units, m):
    t = api.t
    atks = m.setdefault("atks", [])
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
    gar = set((m.get("gar") or {}).values())
    keep = []
    for a in atks:
        ids = [i for i in a["ids"] if i in byid]
        tgt = a["tgt"]
        pr = provs.get(tgt, {})
        if not ids:
            continue
        sel = ",".join(str(i) for i in ids)
        if pr.get("owner") == "me" and tgt not in api.enemy:
            api.cmd("front " + sel)
            if a["st"] == "go":
                api.count("taken")
                m["last_take"] = t
            continue
        if a["st"] == "prep":
            bon = 0.0; rd = 0.0
            for i in ids:
                bon = max(bon, _f(byid[i].get("bonus", 0)))
                rd += _f(byid[i].get("rdy", 0))
            rd /= len(ids)
            if t - a["t0"] >= 150 or (_f(pr.get("fort", 0)) >= 3 and not a.get("f3")):
                api.cmd("front " + sel)
                continue
            _strike(api, a, t)
            if rd >= 70 and (bon >= 32 or (t - a["t0"] >= 60 and bon >= 25)):
                api.cmd("move %s P%d" % (sel, tgt))
                a["st"] = "go"; a["t1"] = t
                api.count("launch")
        else:
            alive = [i for i in ids if _f(byid[i]["str"]) >= 30 and _f(byid[i].get("rdy", 0)) >= 20]
            ard = sum(_f(byid[i].get("rdy", 0)) for i in ids) / float(len(ids))
            if t - a["t1"] > 72 or not alive or (len(ids) > 1 and ard < 25):
                api.cmd("front " + sel)
                continue
        a["ids"] = ids
        keep.append(a)
    atks[:] = keep
    big = [a for a in atks if len(a["ids"]) > 1]
    MAXB = 18 if api.res > 100000 else 12
    if t < 150 or len(big) >= MAXB: return
    busy = set(gar)
    for a in atks:
        busy.update(a["ids"]); busy.add(-a["tgt"])
    byprov = {}
    for u in units:
        if u["id"] in busy or u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("state") in ("routing", "shaken", "refitting"): continue
        byprov.setdefault(u["prov"], []).append(u)
    cands = set()
    on = api.owner_name or {}
    wars = set(getattr(api, "wars", None) or [])
    fr = getattr(api, "fronts", None) or {}
    for p in api.border:
        pr = provs.get(p)
        if not pr: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy":
                own = on.get(n)
                if own and own in api.pacts: continue
                if own and own not in wars:
                    fd = fr.get(own) or {}
                    if _f(fd.get("seen_str", 0)) > 0.4 * _f(fd.get("str", 0)): continue
                cands.add(n)
    snatched = 0; started = 0
    used = set(); scored = []
    for tgt in cands:
        if -tgt in busy: continue
        q = provs.get(tgt, {})
        if not q.get("visible"): continue
        fort = _f(q.get("fort", 0))
        e = api.enemy.get(tgt)
        es = _f(e.get("str", 0)) if e else 0.0
        pool = []; dirs = 0; recnear = False
        for n in q.get("nbrs", []):
            pn = provs.get(n)
            if not pn or pn.get("owner") != "me": continue
            here = byprov.get(n, [])
            if any(u["type"] == "rec" for u in here): recnear = True
            here = [u for u in here if u["type"] not in ("rec", "mil")]
            us = [u for u in here if _f(u["str"]) >= 60 and _f(u.get("rdy", 0)) >= 65]
            us.sort(key=lambda u: -_f(u["str"]))
            us = us[:max(0, len(here) - 2)]
            if us:
                dirs += 1
                pool.extend(us)
        if not pool: continue
        if es <= 0 and e is None:
            if snatched >= 4 or fort >= 1: continue
            u = max(pool, key=lambda u: _f(u["str"]))
            api.cmd("move %d P%d" % (u["id"], tgt))
            atks.append({"tgt": tgt, "ids": [u["id"]], "st": "go", "t0": t, "t1": t})
            busy.add(u["id"]); busy.add(-tgt)
            snatched += 1
            continue
        mys = sum(_f(u["str"]) for u in pool)
        nart = sum(1 for u in pool if u["type"] in ("art", "eng", "rkt"))
        if fort >= 3 and nart < 8: continue
        if fort >= 2 and nart < 6: continue
        terr = str(q.get("terrain", "p"))[:1]
        tdf = TDM.get(terr, 1.0) * (1.25 if q.get("city") else 1.0) * (1.0 + 0.25 * fort)
        need = 2.2 * es * tdf
        if fort >= 3: need *= 1.6
        if mys < need: continue
        if fort >= 1 and nart < 2 and mys < 2 * need: continue
        if dirs < 2 and mys < 1.4 * need: continue
        rdy = sum(_f(u.get("rdy", 0)) for u in pool) / (100.0 * len(pool))
        heavy = sum(1 for u in pool if u["type"] in HEAVY) / float(len(pool))
        p = _pwin(api, mys, es, TDM.get(terr, 1.0), fort, q.get("city"), rdy, heavy, dirs)
        if p is not None and p < 0.40: continue
        score = mys / (need + 1.0) + 0.3 * dirs + (0.5 if recnear else 0) + 0.2 * nart
        if p is not None: score += 2.0 * p
        if q.get("city"): score += 0.5
        score += 0.05 * _f(q.get("y", 0))
        scored.append((score, tgt, pool, fort >= 3))
    scored.sort(key=lambda s: -s[0])
    room = MAXB - len(big)
    for sc, tgt, pool, f3 in scored:
        if started >= min(5, room): break
        pool = [u for u in pool if u["id"] not in used]
        if len(pool) < 2: continue
        pool = pool[:50]
        ids = [u["id"] for u in pool]
        sel = ",".join(str(i) for i in ids)
        r = api.cmd("prepare %s P%d" % (sel, tgt))
        if r.startswith("ok"):
            atks.append({"tgt": tgt, "ids": ids, "st": "prep", "t0": t, "t1": t, "f3": f3})
            used.update(ids)
            started += 1
            api.count("prepare")
        else:
            api.cmd("front " + sel)

def _assign(api, units, m):
    busy = set((m.get("gar") or {}).values())
    for a in m.get("atks", []):
        busy.update(a["ids"])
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
        if api.neutral_border and u["type"] not in ("art", "atg", "mil", "rkt"):
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if scout_ids: api.cmd("explore " + ",".join(map(str, scout_ids)))
    if exp_ids: api.cmd("expand " + ",".join(map(str, exp_ids)))
    if front_ids:
        if not m.get("fmax"):
            r = api.cmd("front " + ",".join(map(str, front_ids)) + " max180")
            if r.startswith("ok"): m["fmax"] = 1
            else: api.cmd("front " + ",".join(map(str, front_ids)))
        else:
            api.cmd("front " + ",".join(map(str, front_ids)))

def tick(api):
    m = api.mem
    units = api.units
    for fn in (_pick_victim, _diplo, _steel, _research, _depots, _economy, _infra, _policy):
        try:
            fn(api, m)
        except Exception:
            api.count("err" + fn.__name__)
    try:
        _unfocus(api, units, m)
    except Exception:
        api.count("err_unfocus")
    try:
        _attacks(api, units, m)
    except Exception:
        api.count("err_attacks")
    try:
        _garrison(api, m, units)
    except Exception:
        api.count("err_garrison")
    try:
        _trim(api, units, m)
    except Exception:
        api.count("err_trim")
    try:
        _refit(api, units, m)
    except Exception:
        api.count("err_refit")
    try:
        _assign(api, units, m)
    except Exception:
        api.count("err_assign")
    try:
        _recruit(api, units, m)
    except Exception:
        api.count("err_recruit")
```
