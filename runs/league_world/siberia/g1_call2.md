We lead on land (969 provinces) but have been stalled for 8000 h. Every border is under a pact, and the victim filter rejects every front. Meanwhile 4M res sits idle. Three fixes:
1) Economy. _economy only looked at api.economy rows, which list provinces with dev>0 or infra>0, so most of our 969 provinces were never developed. It now scans every supplied, non-border province of ours and raises infrastructure and development up to the age cap, with more works running when we are rich. Territory yield decides the score.
2) Army. The size cap stopped recruiting. While rich, the cap is raised and new units are modern types (hvt, mec, rkt), which we can pay for in steel, oil and rare.
3) Expansion. Small factions (at most 150 provinces) whose seen strength is up to 2x ours may become the victim, and half of the new units are sent to that front.

```python
def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0

TDM = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
OILK = ("mot", "arm", "mec", "hvt", "rkt")
AGE_DEV = {'ancient': 3, 'medieval': 3, 'gunpowder': 4, 'industrial': 5, 'great-war': 6, 'modern': 6, 'space': 6}
AGE_INF = {'ancient': 1, 'medieval': 1, 'gunpowder': 2, 'industrial': 3, 'great-war': 3, 'modern': 3, 'space': 3}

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
       "art.mobility", "rkt.weapons", "hvt.weapons", "hvt.protection", "mec.protection",
       "rkt.protection", "hvt.mobility", "mec.mobility"]

DPRI = ["horse_riding", "iron_working", "roads", "masonry", "siege_engines", "crop_rotation",
        "irrigation", "pikes_crossbows", "stirrup", "castles", "trebuchet", "banking", "hillmen", "gunpowder",
        "matchlock", "steam_power", "public_schooling", "railways", "rifling", "dragoons", "steel_guns",
        "field_engineering", "grenadiers", "sanitation", "vaccination", "combustion", "machine_guns", "heavy_artillery",
        "tanks", "anti_tank_guns", "flight", "mechanisation", "assault_rifles", "rocket_artillery",
        "heavy_armour", "jet_engines", "bombers", "rocketry", "satellites", "ballistic_missiles",
        "composite_armour", "guided_weapons"]

def _oil_ok(api):
    fuel = _f(getattr(api, "fuel_per_day", 0))
    oin = _f((getattr(api, "income_by", None) or {}).get("oil", 0))
    st = api.stock.get("oil", 0)
    if st > 50000: return True
    return st > 40 * max(fuel, 5.0) and oin >= 0

def _research(api, m):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    n = len(api.research)
    tree = getattr(api, "tree", None) or {}
    reserve = 150 if api.t < 300 else 500
    order = [d for d in DPRI if d in tree] + sorted(d for d in tree if d not in DPRI)
    dbusy = sum(1 for r in api.research if r[0] in tree)
    for d in order:
        if n >= 2 or dbusy >= 2: break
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
    t = api.t
    if t < 900: return
    if "last_take" not in m: m["last_take"] = t
    if t - m.get("vic_t", -9999) < 300: return
    m["vic_t"] = t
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
    if cur and adj.get(cur, 0) >= 1 and not stale:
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
    fr = getattr(api, "fronts", None) or {}
    pw = getattr(api, "powers", None) or {}
    rich = api.res > 1000000
    lim = 2.0 if rich else 1.15
    best = None
    for f, c in adj.items():
        if c < 2: continue
        if t - _f(ban.get(f, -99999)) < 3000: continue
        land = _f((pw.get(f) or {}).get("land", 0))
        if rich and land > 150: continue
        fd = fr.get(f) or {}
        ours = _f(fd.get("str", 0)); seen = _f(fd.get("seen_str", 0))
        if ours > 0:
            if seen > lim * ours: continue
            sc = c * (ours + 1.0) / (ours + 1.5 * seen + 1.0)
        else:
            sc = c / (1.0 + sid.get(f, 0.0) / 300.0)
        if best is None or sc > best[0]:
            best = (sc, f)
    m["victim"] = best[1] if best else None
    if best:
        api.count("victim_new")
        m["last_take"] = t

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
    vic = m.get("victim")
    try:
        for o in api.offers_in:
            k = o.get("kind")
            if k in ("pact", "alliance") and o.get("frm") != vic:
                api.cmd("accept %s" % o["id"])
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
    if vic and vic in api.pacts:
        pc = api.pacts.get(vic) or {}
        if pc.get("kind") != "truce" and api.t - m.get("broke_" + vic, -99999) > 400:
            m["broke_" + vic] = api.t
            r = api.cmd("break %s" % vic)
            if r.startswith("ok"): api.count("break")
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
        if f == vic: continue
        pc = api.pacts.get(f)
        if pc:
            en = pc.get("ends")
            if en is None or _f(en) - api.t > 90: continue
        if f in out: continue
        api.cmd("offer %s pact 720" % f)
        k += 1
        if k >= 6: break
    if api.t - m.get("tr_t", -999) >= 96:
        m["tr_t"] = api.t
        cands = [f for f in api.met if f not in out and f != vic]
        pw = api.powers or {}
        need_coal = api.stock.get("coal", 0) < 150
        need_steel = api.stock.get("steel", 0) < 300
        known = set(getattr(api, "known", None) or [])
        need_oil = ("combustion" in known) and not _oil_ok(api)
        def dep(f, kd):
            return _f(((pw.get(f) or {}).get("deposits") or {}).get(kd, 0))
        if need_coal and api.res > 2000:
            for f in sorted(cands, key=lambda f: -dep(f, "coal"))[:2]:
                api.cmd("offer %s trade 120 res for 50 coal" % f)
        if need_steel and api.res > 2500:
            for f in sorted(cands, key=lambda f: -dep(f, "steel"))[:2]:
                api.cmd("offer %s trade 150 res for 50 steel" % f)
        if need_oil and api.res > 4000:
            amt = 400 if api.res > 100000 else 150
            for f in sorted(cands, key=lambda f: -dep(f, "oil"))[:3]:
                if dep(f, "oil") <= 0: continue
                r = api.cmd("offer %s trade %d res for %d oil" % (f, amt, amt // 3))
                if r.startswith("ok"): api.count("oil_offer")

def _depots(api, m):
    t = api.t
    pe = api.people or {}
    overr = _f(pe.get("over", 0))
    gap = 12 if overr > 0.02 else 24
    if t < 30 or t - m.get("dp_t", -999) < gap: return
    deps = api.depots or {}
    if len(deps) >= 70: return
    over = False
    pending = 0
    for p, d in deps.items():
        d = d or {}
        if _f(d.get("opens_in", 0)) > 0:
            pending += 1
        cap = _f(d.get("capacity", 30)) or 30.0
        if _f(d.get("load", 0)) > 0.85 * cap:
            over = True
    if pending >= 2: return
    if overr > 0.02 and t > 12000:
        over = True
    if not over: return
    dc = getattr(api, "depot_cost", 150)
    cost = _f(dc.get("res", 150)) if isinstance(dc, dict) else _f(dc)
    if cost <= 0: cost = 150
    if api.res < cost + 60: return
    m["dp_t"] = t
    provs = api.provs
    danger = set(api.border)
    for p in list(danger):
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
        if dm < 8: continue
        nb = sum(1 for n in pr.get("nbrs", []) if (provs.get(n) or {}).get("owner") == "me")
        sc = min(dm, 50) * (2.0 if pr.get("city") else 1.0) + nb + 2 * _f(pr.get("infra", 0))
        if pr.get("harsh"): sc *= 0.4
        best.append((sc, i))
    best.sort(reverse=True)
    for sc, i in best[:4]:
        r = api.cmd("depot P%d" % i)
        if r.startswith("ok"):
            api.count("depot")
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
    if api.res > 1000000: wcap = 450
    elif api.res > 200000: wcap = 160
    elif api.res > 20000: wcap = 30
    else: wcap = 12
    if len(works) >= wcap: return
    reserve = 500 if t < 600 else 1000
    if api.res > 1000000: reserve = 300000
    border = set(api.border)
    rows = {}
    for r in (ec.get("provs") or []):
        rows[r.get("prov")] = r
    age = str(getattr(api, "age", "") or "")
    dmax = AGE_DEV.get(age, 6)
    imax = AGE_INF.get(age, 3)
    bad = m.setdefault("ec_bad", {})
    coal = _f(api.stock.get("coal", 0)); steel = _f(api.stock.get("steel", 0))
    cand = []
    for p, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        if p in busy or p in border: continue
        if t - _f(bad.get(str(p), -99999)) < 480: continue
        r = rows.get(p)
        if r:
            agg = _f(r.get("agg", 1)) or 1.0
            base = _f(r.get("base", 0))
            val = (0.3 * base + 0.8) * agg
            dev = _f(r.get("dev", 0))
            if r.get("can_dev") and dev + 1 <= _f(r.get("room", 0)):
                dc = r.get("dev_cost") or {}
                c = _f(dc.get("res", 100)) if isinstance(dc, dict) else 100
                cand.append((val / (c + 1), "develop", p))
            elif r.get("can_infra") and _f(r.get("infra", 0)) < imax:
                ic = r.get("infra_cost") or {}
                c = _f(ic.get("res", 60)) if isinstance(ic, dict) else 60
                cand.append((0.6 * val / (c + 1), "build", p))
        else:
            dev = _f(pr.get("dev", 0)); inf = _f(pr.get("infra", 0))
            agg = _f(pr.get("agg", 1)) or 1.0
            base = _f(pr.get("y", 0))
            val = (0.3 * base + 0.8) * agg
            if pr.get("harsh"): val *= 0.5
            room = 2.0 + 1.5 * inf - (0.0 if pr.get("city") else 1.0)
            if dev + 1 <= room and dev < dmax and coal > 8 * (dev + 1) + 200:
                c = 50.0 * (dev + 1)
                cand.append((val / (c + 1), "develop", p))
            elif inf < imax and steel > 6 * (inf + 1) + 200:
                c = 30.0 * (inf + 1)
                cand.append((0.6 * val / (c + 1), "build", p))
    cand.sort(reverse=True)
    n = len(works)
    issued = 0
    for sc, kind, p in cand:
        if n >= wcap or api.res < reserve or issued >= 150: break
        r = api.cmd("%s P%d" % (kind, p))
        issued += 1
        if r.startswith("ok"):
            n += 1
            busy.add(p)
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
    if api.t < 400:
        return True, net, gross
    nb = max(1, len(api.border))
    lim = 220 * nb + 3000
    if api.res > 1000000: lim = 420 * nb + 3000
    elif api.res > 300000: lim = 300 * nb + 3000
    if len(api.units) > lim:
        api.count("rec_stop_size")
        return False, net, gross
    if _f(getattr(api, "old_units", 0)) > 0.3 * max(1, len(api.units)) and api.res < 60000 and api.t > 3000:
        api.count("rec_stop_refit")
        return False, net, gross
    if net < 0.25 * max(gross, 1.0) or share > 0.62:
        if api.res < 1000000:
            return False, net, gross
    return True, net, gross

def _can_pay(api, uc, st, reserve):
    if not uc: return False
    for kk in ("steel", "oil", "rare"):
        if _f(uc.get(kk, 0)) > st.get(kk, 0): return False
    if api.res - _f(uc.get("res", 9)) < reserve: return False
    if api.mp < _f(uc.get("mp", 9)) + 5: return False
    return True

RICH_MIX = (("hvt", "arm"), ("mec", "mot"), ("rkt", "art"), ("hvt", "arm"), ("mec", "inf"), ("inf",))

def _recruit(api, units, m):
    t = api.t
    can = set(getattr(api, "can_raise", None) or ["inf", "mil", "rec"])
    ok_b, net, gross = _budget_ok(api, m)
    if not ok_b:
        api.count("rec_stop_budget"); return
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
    if t < 250: reserve = 60
    elif t < 600: reserve = 300
    else: reserve = 900
    if t > 600 and _f(getattr(api, "old_units", 0)) > 200:
        reserve += 1500
    rich = api.res > 500000
    if rich: reserve = 400000
    oil_ok = _oil_ok(api)
    cap = 4 + int(max(0, api.res - reserve) // 150)
    if t > 500 and not rich:
        cap = min(cap, 2 + int(max(0.0, net) / 40.0))
    if cap > 25: cap = 25
    st = api.stock
    made = 0
    while made < cap:
        if api.res < reserve + 8: break
        k = m.get("rk", 0); m["rk"] = k + 1
        r6 = k % 6
        if "rec" in can and cnt.get("rec", 0) < (5 if t < 300 else 3) and t < 1500:
            ty = "rec"
        elif "cav" in can and api.neutral_border and cnt.get("cav", 0) < 15 + t // 25:
            ty = "cav"
        elif rich:
            ty = "inf"
            if armour_seen and "atg" in can and k % 10 == 7 and cnt.get("atg", 0) < 400:
                ty = "atg"
            else:
                for x in RICH_MIX[r6]:
                    if x in can and (x not in OILK or oil_ok):
                        ty = x; break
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
        r = api.cmd("recruit %s" % ty)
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
    on = api.owner_name or {}
    for p in api.border:
        pr = provs.get(p)
        if not pr: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy":
                own = on.get(n)
                if own and own in api.pacts: continue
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
    busy = set((m.get("gar") or {}).values())
    for a in m.get("atks", []):
        busy.update(a["ids"])
    vic = m.get("victim")
    fr = getattr(api, "fronts", None) or {}
    vs_of = m.get("vs_of")
    if vs_of and vs_of != vic:
        alive = set(u["id"] for u in units)
        old = [i for i in (m.get("vs_ids") or []) if i in alive and i not in busy]
        for k in range(0, len(old), 800):
            api.cmd("front " + ",".join(map(str, old[k:k + 800])))
        m["vs_ids"] = []
        m["vs_of"] = None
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
        if api.neutral_border and u["type"] not in ("art", "atg", "mil", "rkt") and len(exp_ids) < 20:
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if scout_ids: api.cmd("explore " + ",".join(map(str, scout_ids)))
    if exp_ids: api.cmd("expand " + ",".join(map(str, exp_ids)))
    if front_ids:
        if vic and vic in fr and api.res > 500000 and len(m.get("vs_ids") or []) < 6000:
            half = front_ids[::2]
            rest = front_ids[1::2]
            r = api.cmd("front " + ",".join(map(str, half)) + " vs " + vic)
            if r.startswith("ok"):
                m["vs_of"] = vic
                lst = m.setdefault("vs_ids", [])
                lst.extend(half)
                api.count("vs_sent", len(half))
                front_ids = rest
        if front_ids:
            if not m.get("fmax"):
                r = api.cmd("front " + ",".join(map(str, front_ids)) + " max180")
                if r.startswith("ok"): m["fmax"] = 1
                else: api.cmd("front " + ",".join(map(str, front_ids)))
            else:
                api.cmd("front " + ",".join(map(str, front_ids)))

def _watch(api, m):
    t = api.t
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
    own = len([1 for p in api.provs.values() if p.get("owner") == "me"])
    if own > m.get("pmax", 0):
        m["pmax"] = own; m["pmax_t"] = t
    if own < 0.85 * m.get("pmax", 0) and m.get("pmax", 0) > 100 and getattr(api, "calls_left", 0) > 0 \
            and t - m.get("last_call", -99999) >= 3000:
        why = "Land fell from %d to %d provinces. victim=%s units %d res %.0f" % (m.get("pmax", 0), own, m.get("victim"), len(api.units), api.res)
        if api.call_home(why):
            m["last_call"] = t
            m["pmax"] = own
    if t > 12000 and t - m.get("pmax_t", t) > 6000 and m.get("stall_calls", 0) < 2 \
            and t - m.get("last_call", -99999) >= 8000 and getattr(api, "calls_left", 0) > 1:
        fr = getattr(api, "fronts", None) or {}
        fs = "; ".join("%s %s %.0f/%.0f" % (f, (d or {}).get("relation"), _f((d or {}).get("str")), _f((d or {}).get("seen_str"))) for f, d in fr.items())
        why = "Land stalled at %d provinces for %d h. victim=%s. fronts: %s" % (own, t - m.get("pmax_t", t), m.get("victim"), fs[:250])
        if api.call_home(why):
            m["stall_calls"] = m.get("stall_calls", 0) + 1
            m["last_call"] = t
            m["pmax_t"] = t

def tick(api):
    m = api.mem
    units = api.units
    for fn in (_pick_victim, _diplo, _research, _depots, _economy, _infra, _policy, _watch):
        try:
            fn(api, m)
        except Exception:
            api.count("err" + fn.__name__)
    try:
        _attacks(api, units, m)
    except Exception:
        api.count("err_attacks")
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
        try:
            if not _oil_ok(api): api.count("oil_short")
        except Exception:
            pass
        _recruit(api, units, m)
    except Exception:
        api.count("err_recruit")
```
