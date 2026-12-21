Germania (270k seen vs our 14k) and haedong (122k vs 20k) cannot be beaten by force, and our assaults lose more than twice what they inflict. We are short of men, not money: manpower is 0, while we hold 19k res, 18.8k oil and 8k steel that we cannot use. Changes: (1) while in danger, start no new prepared attacks; only take empty, unfortified provinces, so strength stays on the fortified front. (2) Every 96 h, offer our pact partners res/oil/steel in trade for manpower. (3) Accept incoming offers that pay us in manpower, even when we pay in oil or steel, as long as stock stays above a floor. Everything else is unchanged: diplomacy, peace offers, research toward matchlock/rifling, refits and garrisons.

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
       "cav.protection", "inf.mobility", "cav.mobility", "arm.weapons", "mec.weapons",
       "art.mobility", "rkt.weapons", "hvt.weapons"]

DPRI = ["castles", "gunpowder", "matchlock", "roads", "irrigation", "horse_riding", "iron_working", "galleys", "masonry", "siege_engines",
        "crop_rotation", "pikes_crossbows", "hillmen", "sailing", "stirrup", "dragoons", "banking", "navigation",
        "trebuchet", "steam_power", "public_schooling", "railways",
        "sanitation", "vaccination", "rifling", "steel_guns", "field_engineering", "grenadiers",
        "ships_of_the_line", "fertiliser", "combustion", "machine_guns", "heavy_artillery", "tanks",
        "anti_tank_guns", "flight", "antibiotics", "green_revolution", "mechanisation", "assault_rifles",
        "rocket_artillery", "heavy_armour", "jet_engines", "bombers", "rocketry", "satellites",
        "ballistic_missiles", "composite_armour", "guided_weapons"]

def _threat(api):
    fr = getattr(api, "fronts", None) or {}
    worst = 0.0
    for f, d in fr.items():
        d = d or {}
        if d.get("relation") != "war": continue
        ours = _f(d.get("str", 0)); seen = _f(d.get("seen_str", 0))
        r = seen / (ours + 1.0)
        if r > worst: worst = r
    return worst

def _strong(api):
    fr = getattr(api, "fronts", None) or {}
    s = set()
    for f, d in fr.items():
        d = d or {}
        if _f(d.get("seen_str", 0)) > 0.8 * _f(d.get("str", 0)) + 100:
            s.add(f)
    return s

def _danger(api, m):
    return _threat(api) > 1.0 or bool(m.get("falling"))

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
    reserve = 100 if api.t < 300 else 300
    order = [d for d in DPRI if d in tree] + sorted(d for d in tree if d not in DPRI)
    dbusy = sum(1 for r in api.research if r[0] in tree)
    if dbusy == 0:
        first_open = None
        for d in order:
            if d in busy: continue
            td = tree.get(d) or {}
            if td.get("status") != "open": continue
            need = _f(td.get("res_now", 0)) or _f((td.get("cost") or {}).get("res", 9999))
            if first_open is None: first_open = (d, need)
            if api.res - need < reserve:
                continue
            r = api.cmd("research " + d)
            if r.startswith("ok"):
                n += 1; dbusy += 1; busy.add(d)
                api.count("discover")
                break
        if dbusy == 0 and first_open is not None:
            api.count("disc_wait")
    if n >= 2: return
    if n == 0 and dbusy == 0 and api.t < 200: return
    for line in PRI:
        if n >= 2: break
        if line in busy: continue
        tl = api.tech.get(line)
        if not tl or tl.get("status") != "open": continue
        if _afford(api, tl.get("cost"), reserve + 250):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                n += 1
                busy.add(line)
                api.count("research")
    if n >= 2: return
    try:
        for line in sorted(api.tech.keys()):
            if n >= 2: break
            if line in busy or line in PRI: continue
            tl = api.tech.get(line) or {}
            if tl.get("status") != "open": continue
            if _afford(api, tl.get("cost"), reserve + 250):
                r = api.cmd("research " + line)
                if r.startswith("ok"):
                    n += 1
                    busy.add(line)
                    api.count("research_extra")
    except Exception:
        api.count("err_research_extra")

def _pick_victim(api, m):
    t = api.t
    if t < 900: return
    if "last_take" not in m: m["last_take"] = t
    if t - m.get("vic_t", -9999) < 300: return
    m["vic_t"] = t
    if _threat(api) > 0.8:
        if m.get("victim"): api.count("victim_drop_threat")
        m["victim"] = None
        return
    on = api.owner_name or {}
    adj = {}
    for p in api.border:
        pr = api.provs.get(p)
        if not pr: continue
        for n in pr.get("nbrs", []):
            f = on.get(n)
            if f and f != api.me:
                adj[f] = adj.get(f, 0) + 1
    cur = m.get("victim")
    ban = m.setdefault("vban", {})
    stale = t - m.get("last_take", t) >= 900
    fr = getattr(api, "fronts", None) or {}
    strong = _strong(api)
    if cur and adj.get(cur, 0) >= 2 and not stale and cur not in strong:
        fd = fr.get(cur) or {}
        if _f(fd.get("seen_str", 0)) <= 1.0 * _f(fd.get("str", 0)) + 1:
            return
    if cur and stale:
        ban[cur] = t
        m["last_take"] = t
        api.count("victim_ban")
    if not adj:
        m["victim"] = None
        return
    sid = {}
    for p, e in api.enemy.items():
        f = on.get(p)
        if f:
            sid[f] = sid.get(f, 0.0) + _f(e.get("str", 0))
    best = None
    for f, c in adj.items():
        if c < 2: continue
        if f in strong: continue
        if t - _f(ban.get(f, -99999)) < 3000: continue
        rem = 0.0
        pc = api.pacts.get(f)
        if pc:
            en = pc.get("ends")
            if en is None:
                api.count("victim_skip_endless")
                continue
            rem = max(0.0, _f(en) - t)
            if rem > 1500: continue
        fd = fr.get(f) or {}
        ours = _f(fd.get("str", 0)); seen = _f(fd.get("seen_str", 0))
        if ours > 0:
            if seen > 1.0 * ours: continue
            sc = c * (ours + 1.0) / (ours + 1.5 * seen + 1.0)
        else:
            if sid.get(f, 0.0) > 200: continue
            sc = c / (1.0 + sid.get(f, 0.0) / 300.0)
        sc = sc / (1.0 + rem / 400.0)
        if best is None or sc > best[0]:
            best = (sc, f, rem)
    new = best[1] if best else None
    if new and new != cur:
        m["last_take"] = t + best[2]
        api.count("victim_new")
        if best[2] > 0: api.count("victim_in_pact")
    m["victim"] = new

GOOD = ("steel", "coal", "rubber", "rare", "oil", "mp")
CHEAP = ("res",)

def _fair(o):
    tg = o.get("they_give") or {}
    yg = o.get("you_give") or {}
    getmp = _f(tg.get("mp", 0)) > 0
    for k in yg:
        if k in CHEAP: continue
        if getmp and k in ("oil", "steel"): continue
        return False
    for k in tg:
        if str(k).startswith("P"): return False
    got = sum(_f(v) for k, v in tg.items() if k in GOOD)
    if got <= 0: return False
    give = sum(_f(v) for v in yg.values())
    if getmp:
        return give <= 8.0 * got
    return give <= 3.0 * got

def _peace(api, m):
    t = api.t
    if t - m.get("peace_t", -999) < 24: return
    m["peace_t"] = t
    wars = list(api.wars or [])
    if not wars: return
    out = set()
    try:
        for o in api.offers_out:
            out.add(o.get("to"))
    except Exception:
        pass
    fr = getattr(api, "fronts", None) or {}
    met = set(api.met or [])
    alt = m.get("peace_alt", 0)
    m["peace_alt"] = alt + 1
    for f in wars:
        if f not in met: continue
        pc = api.pacts.get(f)
        if pc and pc.get("kind") != "truce": continue
        if f not in out:
            if alt % 2 == 0:
                r = api.cmd("offer %s pact" % f)
            else:
                r = api.cmd("offer %s pact 480" % f)
            if r.startswith("ok"): api.count("peace_offer")
        d = fr.get(f) or {}
        seen = _f(d.get("seen_str", 0)); ours = _f(d.get("str", 0))
        tk = "trib_" + f
        if seen > 2.0 * ours + 500 and api.res > 15000 and t - m.get(tk, -99999) >= 240:
            if api.res > 30000:
                amt = int(min(5000, api.res * 0.05))
            else:
                amt = int(min(3000, api.res * 0.03))
            r = api.cmd("give %s %d res" % (f, amt))
            if r.startswith("ok"): api.count("tribute")
            api.cmd("say %s Siberia accepts lasting peace. We claim nothing of yours and will not attack. A pact is offered; this gift is our pledge." % f)
            m[tk] = t

def _diplo(api, m):
    vic = m.get("victim")
    thr = _threat(api)
    wars = set(api.wars or [])
    try:
        for o in api.offers_in:
            k = o.get("kind")
            if k in ("pact", "alliance") and (o.get("frm") != vic or thr > 0.8 or m.get("falling") or o.get("frm") in wars):
                api.cmd("accept %s" % o["id"])
            elif k in ("trade", "supply") and _fair(o):
                yg = o.get("you_give") or {}
                ok = True
                mult = 10 if k == "supply" else 1
                for kk, v in yg.items():
                    if kk == "res" and api.res - _f(v) * mult < 500: ok = False
                    if kk in ("oil", "steel") and api.stock.get(kk, 0) - _f(v) * mult < 2000: ok = False
                if ok:
                    r = api.cmd("accept %s" % o["id"])
                    if r.startswith("ok"): api.count("trade_in")
                else:
                    api.cmd("reject %s" % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
    except Exception:
        pass
    try:
        _peace(api, m)
    except Exception:
        api.count("err_peace")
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
        if f == vic and thr <= 0.8 and not m.get("falling"): continue
        if f in wars: continue
        pc = api.pacts.get(f)
        if pc:
            en = pc.get("ends")
            if en is None or _f(en) - api.t > 90: continue
        if f in out: continue
        api.cmd("offer %s pact 720" % f)
        k += 1
        if k >= 8: break

def _mp_trade(api, m):
    t = api.t
    if t - m.get("mpt_t", -999) < 96: return
    m["mpt_t"] = t
    if api.mp > 300: return
    if not api.met: return
    wars = set(api.wars or [])
    out = set()
    try:
        for o in api.offers_out:
            out.add(o.get("to"))
    except Exception:
        pass
    oil = api.stock.get("oil", 0); steel = api.stock.get("steel", 0)
    k = 0
    i0 = m.get("mpt_i", 0)
    m["mpt_i"] = i0 + 1
    fl = [f for f in api.met if f not in wars and f != api.me]
    if not fl: return
    fl = fl[i0 % len(fl):] + fl[:i0 % len(fl)]
    for f in fl:
        if f in out: continue
        parts = []
        if api.res > 8000: parts.append("500 res")
        if oil > 6000: parts.append("400 oil")
        if steel > 4000: parts.append("200 steel")
        if not parts: return
        r = api.cmd("offer %s trade %s for 150 mp" % (f, " ".join(parts)))
        if r.startswith("ok"):
            api.count("mp_offer")
            k += 1
        if k >= 3: break

def _market(api, m):
    if api.t - m.get("mk_t", -999) < 24: return
    m["mk_t"] = api.t
    if not api.met: return
    mk = getattr(api, "market", None) or {}
    fuel = _f(getattr(api, "fuel_per_day", 0))
    keep = {"steel": 2500.0, "oil": 3000.0 + 90.0 * fuel, "rare": 1200.0, "coal": 2000.0, "rubber": 1200.0}
    for g, k in keep.items():
        st = _f(api.stock.get(g, 0)); d = mk.get(g) or {}
        sp = _f(d.get("sell_price", 0))
        if st > k + 200 and sp >= 1.8:
            n = int(min(st - k, 3000 if st > 3 * k else 1500))
            if n > 0:
                r = api.cmd("sell %s %d" % (g, n))
                if r.startswith("ok"): api.count("sell_" + g)
        elif st < 0.15 * k and api.res > 6000:
            bp = _f(d.get("buy_price", 99)); stock = _f(d.get("stock", 0))
            if 0 < bp < 7 and stock > 300:
                n = int(min(300, stock / 4))
                if n > 0:
                    r = api.cmd("buy %s %d" % (g, n))
                    if r.startswith("ok"): api.count("buy_" + g)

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
    if not over and not admin_need and len(deps) >= 2: return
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

def _depot_weights(api, m):
    t = api.t
    if t - m.get("dw_t", -999) < 48: return
    m["dw_t"] = t
    deps = api.depots or {}
    if len(deps) < 2: return
    for p, d in deps.items():
        d = d or {}
        if _f(d.get("opens_in", 0)) > 0: continue
        fd = d.get("foreign_dist")
        if d.get("exposed") or fd == 1:
            w = 1
        elif fd == 2:
            w = 3
        elif fd == 3:
            w = 5
        else:
            w = 7
        if p == api.capital: w += 3
        if int(_f(d.get("weight", 1))) != w:
            r = api.cmd("depot P%d %d" % (p, w))
            if r.startswith("ok"): api.count("depot_w")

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
    lim = 16 if api.res > 100000 else 8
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
    if t < 100 or t - m.get("ec_t", -999) < 12: return
    m["ec_t"] = t
    ec = api.economy or {}
    works = ec.get("works") or []
    busy = set(w[1] for w in works if len(w) > 1)
    inc = max(0.0, _f(api.income))
    wcap = 16 + int(inc / 10.0)
    if api.res > 1000000: wcap = max(wcap, 200)
    elif api.res > 200000: wcap = max(wcap, 120)
    elif api.res > 20000: wcap = max(wcap, 50)
    elif api.res > 8000: wcap = max(wcap, 30)
    if wcap > 200: wcap = 200
    if len(works) >= wcap: return
    reserve = 400 if t < 600 else 800
    if _danger(api, m): reserve = max(reserve, 6000)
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
    sv = pol.get("service")
    if api.mp < 300 and sv in ("standard", "light", None) and "mass" in (can.get("service") or []):
        r = api.cmd("policy service mass")
        if r.startswith("ok"): api.count("pol_mass")

def _rec_city(api):
    cities = list(getattr(api, "cities", None) or [])
    cd = getattr(api, "city_dist", None) or {}
    best = None
    for c in cities:
        pr = api.provs.get(c) or {}
        if not pr.get("supplied"): continue
        d = cd.get(c)
        d = 6.0 if d is None else _f(d)
        sc = d + (2.5 if c == api.capital else 0.0)
        if best is None or sc > best[0]:
            best = (sc, c)
    return best[1] if best else None

def _busy_ids(m):
    busy = set((m.get("gar") or {}).values())
    for a in m.get("atks", []):
        busy.update(a["ids"])
    for s in m.get("sea", []):
        busy.update(s["ids"])
    return busy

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
        if _f(pr.get("unrest", 0)) < 0.05 and _f(pr.get("integ", 1)) > 0.6:
            api.cmd("front %d" % uid)
            del gar[k]
            api.count("gar_done")
            continue
        if u["prov"] == p and not u.get("path") and u.get("state") not in ("ready", "defending", "digging"):
            api.cmd("hold %d" % uid)
        elif u["prov"] != p and not u.get("path"):
            api.cmd("move %d P%d" % (uid, p))
    gmax = 220 if api.res > 100000 else 110
    if len(gar) >= gmax: return
    border = set(api.border)
    need = []
    for p, pr in provs.items():
        if pr.get("owner") != "me": continue
        ur = _f(pr.get("unrest", 0))
        if ur >= 0.2 and str(p) not in gar and p != api.capital:
            need.append((ur, p))
    if not need: return
    need.sort(reverse=True)
    need = need[:(40 if gmax > 110 else 20)]
    busy = _busy_ids(m)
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
                c = _rec_city(api)
                if c is not None:
                    api.cmd("recruit mil 2 P%d" % c)
            break
        u = best[1]
        pool.remove(u)
        cnt[u["prov"]] = cnt.get(u["prov"], 1) - 1
        r = api.cmd("move %d P%d" % (u["id"], p))
        if r.startswith("ok"):
            gar[str(p)] = u["id"]
            api.count("gar_sent")

def _overseas(api, m, units):
    t = api.t
    sea = m.setdefault("sea", [])
    byid = dict((u["id"], u) for u in units)
    keep = []
    for s in sea:
        ids = [i for i in s["ids"] if i in byid]
        if not ids: continue
        pr = api.provs.get(s["tgt"]) or {}
        if pr.get("owner") == "me" or t - s["t0"] > 480:
            api.cmd("expand " + ",".join(map(str, ids)))
            api.count("sea_taken" if pr.get("owner") == "me" else "sea_timeout")
            continue
        s["ids"] = ids
        keep.append(s)
    sea[:] = keep
    if t - m.get("ov_t", -999) < 36: return
    m["ov_t"] = t
    if not _f(getattr(api, "transport_speed", 0)): return
    MAXS = 6
    if len(sea) >= MAXS: return
    pe = api.people or {}
    if _f(pe.get("over", 0)) > 0.3: return
    if api.res < 1500 or _threat(api) > 0.8 or m.get("falling"): return
    ov = getattr(api, "overseas", None) or {}
    tg = set(s["tgt"] for s in sea)
    cands = []
    for p, z in ov.items():
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "neutral" or p in tg: continue
        loc = _f(pr.get("locals", 2))
        if loc > 20: loc = loc / 100.0
        sc = _f(z) + 0.5 * loc - 0.5 * _f(pr.get("fert", 0.5)) - (0.5 if pr.get("city") else 0.0) + (2.0 if pr.get("harsh") else 0.0)
        cands.append((sc, p, loc))
    if not cands: return
    cands.sort()
    busy = _busy_ids(m)
    border = set(api.border)
    pool = [u for u in units if u["id"] not in busy and u["type"] in ("inf", "cav", "mtn", "grn")
            and u.get("dom", 0) == 0 and not u.get("at_sea") and not u.get("fighting") and not u.get("path")
            and _f(u["str"]) >= 80 and u.get("state") not in ("routing", "shaken", "refitting", "assault")
            and u["prov"] not in border]
    for sc, p, loc in cands[:MAXS - len(sea)]:
        n = max(4, min(12, int(3 * loc + 2)))
        if len(pool) < n: break
        tp = api.provs.get(p) or {}
        x = _f(tp.get("x", 0)); y = _f(tp.get("y0", 0))
        def dist(u):
            q = api.provs.get(u["prov"]) or {}
            return (_f(q.get("x", 0)) - x) ** 2 + (_f(q.get("y0", 0)) - y) ** 2
        pool.sort(key=dist)
        grp = pool[:n]; pool = pool[n:]
        ids = [u["id"] for u in grp]
        r = api.cmd("move %s P%d" % (",".join(map(str, ids)), p))
        if r.startswith("ok"):
            sea.append({"tgt": p, "ids": ids, "t0": t})
            api.count("sea_go")
        else:
            api.count("sea_fail")
            break

def _budget_ok(api, m):
    b = getattr(api, "budget", None) or {}
    gross = _f(b.get("income", 0))
    net = b.get("net")
    net = _f(net) if net is not None else _f(api.income)
    share = _f(b.get("upkeep_share", 0))
    if api.t < 400:
        return True, net, gross
    nb = max(1, len(api.border))
    thr = _threat(api)
    danger = _danger(api, m)
    lim = 45 * nb + 600 if not danger else 120 * nb + 2000
    lim += int(api.res / 150.0)
    if api.res > 100000: lim = int(lim * 1.5)
    if len(api.units) > lim:
        api.count("rec_stop_size")
        return False, net, gross
    if not danger and _f(getattr(api, "old_units", 0)) > 0.3 * max(1, len(api.units)) and api.res < 60000 and api.t > 3000:
        api.count("rec_stop_refit")
        return False, net, gross
    if danger:
        api.count("threat")
        if api.res > 6000 and api.res + 400.0 * min(net, 0.0) > 3000:
            api.count("bank_spend")
            return True, net, gross
        if net < 0.05 * max(gross, 1.0) or share > 0.85:
            return False, net, gross
        return True, net, gross
    if api.res > 30000 and api.res + 500.0 * min(net, 0.0) > 15000:
        return True, net, gross
    if net < 0.3 * max(gross, 1.0) or share > 0.55:
        return False, net, gross
    return True, net, gross

def _can_pay(api, uc, st, reserve):
    if not uc: return False
    for kk in ("steel", "oil", "rare"):
        if _f(uc.get(kk, 0)) > st.get(kk, 0): return False
    if api.res - _f(uc.get("res", 9)) < reserve: return False
    if api.mp < _f(uc.get("mp", 9)) + 5: return False
    return True

def _ships(api, units, m):
    if api.t - m.get("sh_t", -999) < 48: return
    m["sh_t"] = api.t
    can = set(getattr(api, "can_raise", None) or [])
    if "shp" not in can or api.res < 2500: return
    coastal = [c for c in (getattr(api, "cities", None) or [])
               if (api.provs.get(c) or {}).get("coast") and (api.provs.get(c) or {}).get("supplied")]
    if not coastal: return
    have = sum(1 for u in units if u["type"] == "shp")
    want = min(15, (len(coastal) + 1) // 2 + 1)
    if have >= want: return
    uc = api.unit_costs.get("shp") or {}
    if not _can_pay(api, uc, api.stock, 2000): return
    r = api.cmd("recruit shp 1 P%d" % coastal[api.t // 48 % len(coastal)])
    if r.startswith("ok"): api.count("ship")

def _recruit(api, units, m):
    t = api.t
    can = set(getattr(api, "can_raise", None) or ["inf", "mil", "rec"])
    ok_b, net, gross = _budget_ok(api, m)
    if not ok_b:
        api.count("rec_stop_budget"); return
    city = _rec_city(api)
    if city is None:
        api.count("rec_no_city"); return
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
    thr = _threat(api)
    danger = _danger(api, m)
    if t < 250: reserve = 60
    elif t < 600: reserve = 300
    else: reserve = 900
    if t > 600 and _f(getattr(api, "old_units", 0)) > 200 and not danger:
        reserve += 1500
    if danger and t >= 600: reserve = 1500
    oil_ok = _oil_ok(api)
    cap = 4 + int(max(0, api.res - reserve) // 150)
    if t > 500:
        cap = min(cap, 2 + int(max(0.0, net) / (25.0 if thr > 1.0 else 40.0)))
        if api.res > 6000:
            extra = int(api.res // (2000.0 if danger else 8000.0))
            cap = max(cap, min(extra, 40 if danger else 15))
    top = 40 if danger else 25
    if cap > top: cap = top
    st = api.stock
    made = 0
    while made < cap:
        if api.res < reserve + 8: break
        k = m.get("rk", 0); m["rk"] = k + 1
        r6 = k % 6
        if "rec" in can and cnt.get("rec", 0) < (5 if t < 300 else 3) and t < 1500:
            ty = "rec"
        elif "cav" in can and api.neutral_border and cnt.get("cav", 0) < 15 + t // 25 and thr < 1.0:
            ty = "cav"
        else:
            opts = []
            if armour_seen and "atg" in can and r6 == 1: opts.append("atg")
            if r6 in (2, 5):
                for x in ("rkt", "art"):
                    if x in can and (x not in OILK or oil_ok): opts.append(x); break
            if r6 in (0, 3):
                for x in ("mec", "arm", "mot", "grn"):
                    if x in can and (x not in OILK or oil_ok): opts.append(x); break
            if r6 == 4:
                for x in ("hvt", "arm", "grn", "cav"):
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
        r = api.cmd("recruit %s 1 P%d" % (ty, city))
        if not r.startswith("ok"):
            api.count("rec_fail")
            break
        cnt[ty] = cnt.get(ty, 0) + 1
        made += 1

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
    busy = _busy_ids(m)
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
        cands.append((pri, -_f(u.get("xp", 0)), u))
    cands.sort(key=lambda c: (c[0], c[1]))
    lim = 1200 if api.res > 100000 else 400
    for pri, _, u in cands:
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
    on = api.owner_name or {}
    strong = _strong(api)
    danger = _danger(api, m)
    gar = set((m.get("gar") or {}).values())
    for s in m.get("sea", []):
        gar.update(s["ids"])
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
        if on.get(tgt) in strong:
            api.cmd("front " + sel)
            api.count("atk_cancel_strong")
            continue
        if a["st"] == "prep":
            if danger and len(ids) > 1:
                api.cmd("front " + sel)
                api.count("atk_cancel_danger")
                continue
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
    vic = m.get("victim")
    busy = set(gar)
    for a in atks:
        busy.update(a["ids"]); busy.add(-a["tgt"])
    byprov = {}
    for u in units:
        if u["id"] in busy or u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("state") in ("routing", "shaken", "refitting"): continue
        byprov.setdefault(u["prov"], []).append(u)
    cands = set()
    for p in api.border:
        pr = provs.get(p)
        if not pr: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy":
                own = on.get(n)
                if own and own in api.pacts: continue
                if own in strong: continue
                if not own: continue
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
        if danger:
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
        own = on.get(tgt)
        if vic and own == vic: score += 2.0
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
    busy = _busy_ids(m)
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
        if api.neutral_border and u["type"] not in ("art", "atg", "mil", "rkt") and not _danger(api, m):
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

def _watch(api, m):
    t = api.t
    own = len([1 for p in api.provs.values() if p.get("owner") == "me"])
    if own > m.get("pmax", 0):
        m["pmax"] = own; m["pmax_t"] = t
    pmax = m.get("pmax", 0)
    rp = max(_f(m.get("rpeak", 0)) * 0.999, own)
    m["rpeak"] = rp
    m["falling"] = bool(t > 300 and rp >= 30 and own < 0.85 * rp)
    if m["falling"]: api.count("falling")
    if t > 300 and pmax >= 30 and own < 0.7 * pmax and m.get("loss_calls", 0) < 6 \
            and t - m.get("last_call", -99999) >= 1500 and getattr(api, "calls_left", 0) > 0:
        fr = getattr(api, "fronts", None) or {}
        fs = "; ".join("%s %s %.0f/%.0f" % (f, (d or {}).get("relation"), _f((d or {}).get("str")), _f((d or {}).get("seen_str"))) for f, d in fr.items())
        why = "Land falling: %d provinces, peak %d. units %d, res %.0f, net %.0f, depots %d, wars %s. fronts: %s" % (
            own, pmax, len(api.units), api.res, _f(api.income), len(api.depots or {}),
            ",".join(api.wars or [])[:60], fs[:200])
        if api.call_home(why):
            m["loss_calls"] = m.get("loss_calls", 0) + 1
            m["last_call"] = t
            m["pmax"] = own; m["pmax_t"] = t
            return
    if t < 3000: return
    b = getattr(api, "budget", None) or {}
    net = b.get("net")
    net = _f(net) if net is not None else _f(api.income)
    if net < 0 and api.res < 20000:
        if m.get("neg_t") is None: m["neg_t"] = t
    else:
        m["neg_t"] = None
    nt = m.get("neg_t")
    if nt is not None and t - nt >= 600 and m.get("calls_made", 0) < 3 \
            and t - m.get("last_call", -99999) >= 6000 and getattr(api, "calls_left", 0) > 0:
        why = "Net income negative for %d h (net %.0f/day, res %.0f, units %d, old %s, garrisons %d). Rebalance army vs economy?" % (
            t - nt, net, api.res, len(api.units), getattr(api, "old_units", 0), len(m.get("gar") or {}))
        if api.call_home(why):
            m["calls_made"] = m.get("calls_made", 0) + 1
            m["last_call"] = t
    if t > 12000 and t - m.get("pmax_t", t) > 3000 and m.get("stall_calls", 0) < 3 \
            and t - m.get("last_call", -99999) >= 4000 and getattr(api, "calls_left", 0) > 0:
        fr = getattr(api, "fronts", None) or {}
        pe = api.people or {}
        fs = "; ".join("%s %s %.0f/%.0f" % (f, (d or {}).get("relation"), _f((d or {}).get("str")), _f((d or {}).get("seen_str"))) for f, d in fr.items())
        why = "Land stalled at %d provinces for %d h. over=%.2f depots=%d victim=%s sea=%d age=%s. fronts: %s" % (
            own, t - m.get("pmax_t", t), _f(pe.get("over", 0)), len(api.depots or {}), m.get("victim"),
            len(m.get("sea") or []), getattr(api, "age", "?"), fs[:200])
        if api.call_home(why):
            m["stall_calls"] = m.get("stall_calls", 0) + 1
            m["last_call"] = t
            m["pmax_t"] = t

def tick(api):
    m = api.mem
    units = api.units
    for fn in (_watch, _pick_victim, _diplo, _mp_trade, _market, _research, _depots, _depot_weights, _economy, _infra, _policy):
        try:
            fn(api, m)
        except Exception:
            api.count("err" + fn.__name__)
    try:
        _attacks(api, units, m)
    except Exception:
        api.count("err_attacks")
    try:
        _overseas(api, m, units)
    except Exception:
        api.count("err_overseas")
    try:
        _garrison(api, m, units)
    except Exception:
        api.count("err_garrison")
    try:
        _refit(api, units, m)
    except Exception:
        api.count("err_refit")
    try:
        _assign(api, units, m)
    except Exception:
        api.count("err_assign")
    try:
        _ships(api, units, m)
    except Exception:
        api.count("err_ships")
    try:
        try:
            if not _oil_ok(api): api.count("oil_short")
        except Exception:
            pass
        _recruit(api, units, m)
    except Exception:
        api.count("err_recruit")
```
