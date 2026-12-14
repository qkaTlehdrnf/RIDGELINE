Our assaults are ruinous: 2 of 29 taken, 42k strength lost against 12k, while amazonia fields about 8x our army. So I stop feeding offensives. Prepared attacks now need a ratio of at least 5 + 1.5 x fort and p >= 0.8, with at most 2 at a time. The front order gets a per-province cap so that the huge dry stacks (P191, P766) stop starving, with the surplus waiting as reserve one step back. The treasury is short of res but sits on 20k oil, 24k rubber, 8k rare and 4k coal that we barely use. A new market routine sells the surplus each day while prices hold, to pay for research, development and refits. Diplomacy keeps offering pacts.

```python
def _tdfn(t):
    c = str(t or "p")[0]
    if c == "m": return 2.0
    if c == "h": return 1.5
    if c == "f": return 1.25
    return 1.0

def _sig(x):
    if x < -30: return 0.0
    if x > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-x))

RESEARCH = ["industry", "conscription", "farming", "logistics", "inf.weapons", "art.weapons",
            "mining", "medicine", "discipline", "staffwork", "drill", "grn.weapons",
            "inf.protection", "fieldworks", "refining", "art.protection", "atg.weapons",
            "cav.weapons", "drilling", "arm.weapons", "inf.mobility", "grn.protection",
            "atg.protection", "arm.protection", "cav.protection", "mtn.weapons"]

AGEW = {"ancient": 0, "medieval": 1, "gunpowder": 2, "industrial": 3, "great-war": 4, "modern": 5, "space": 6}
PRIO = ["roads", "iron_working", "irrigation", "siege_engines", "masonry", "horse_riding", "galleys",
        "crop_rotation", "pikes_crossbows", "trebuchet", "castles", "sailing", "stirrup", "hillmen",
        "banking", "gunpowder", "matchlock", "navigation", "grenadiers", "dragoons", "ships_of_the_line",
        "steam_power", "rifling", "railways", "sanitation", "vaccination", "steel_guns", "public_schooling",
        "field_engineering", "ironclads",
        "fertiliser", "machine_guns", "combustion", "heavy_artillery", "tanks", "anti_tank_guns", "flight",
        "dreadnoughts", "submarines", "bombers",
        "assault_rifles", "mechanisation", "green_revolution", "antibiotics", "rocket_artillery",
        "heavy_armour", "jet_engines", "carriers", "contraception",
        "rocketry", "composite_armour", "satellites", "guided_weapons", "ballistic_missiles"]
PRANK = {}
for _i, _d in enumerate(PRIO):
    PRANK[_d] = _i

def _open_discs(api):
    out = []
    tree = api.tree or {}
    rank_in_age = {}
    for d, info in tree.items():
        if info.get("status") == "open":
            rank_in_age.setdefault(info.get("age"), []).append(d)
    for a in rank_in_age:
        rank_in_age[a].sort(key=lambda d: PRANK.get(d, 99))
    for d, info in tree.items():
        if info.get("status") != "open":
            continue
        need = info.get("res_now") or (info.get("cost") or {}).get("res", 0) or 0
        hrs = info.get("hours") or 99999
        try:
            hrs = float(hrs)
        except Exception:
            hrs = 99999.0
        r = rank_in_age.get(info.get("age"), [d]).index(d)
        if d in ("hillmen", "stirrup", "dragoons", "ships_of_the_line", "submarines", "carriers", "bombers"):
            r += 3
        hrs *= (1.0 + 0.6 * r)
        out.append((need, d, info, hrs))
    out.sort(key=lambda x: (x[3], x[0]))
    return [(a, b, c) for a, b, c, h in out]

def _research(api):
    if len(api.research) >= 2:
        return
    busy = set(r[0] for r in api.research)
    st = api.stock or {}
    res = st.get("res", api.res)
    tree = api.tree or {}
    disc_busy = sum(1 for b in busy if b in tree)
    n = len(api.research)
    reserve = 150 if api.t < 1500 else 400
    opened = False
    if disc_busy == 0:
        for need, d, info in _open_discs(api):
            if n >= 2:
                break
            if d in busy:
                continue
            opened = True
            if res - need < reserve:
                break
            if str(api.cmd("research " + d)).startswith("ok"):
                busy.add(d); n += 1; res -= need; disc_busy += 1
                api.count("disc_" + str(info.get("age", "?"))[:6])
                break
    if n >= 2:
        return
    if opened and disc_busy == 0 and res < 20000:
        return
    for line in RESEARCH:
        if n >= 2:
            break
        info = api.tech.get(line)
        if not info or line in busy or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        ok = True
        for k, v in cost.items():
            have = res if k == "res" else st.get(k, 0)
            if have < v + (reserve + 200 if k == "res" else 0):
                ok = False
                break
        if not ok:
            continue
        if str(api.cmd("research " + line)).startswith("ok"):
            busy.add(line); n += 1
            res -= cost.get("res", 0)

def _cost(c, key):
    if isinstance(c, dict):
        return c.get(key, 0) or 0
    if key == "res":
        try:
            return float(c or 0)
        except Exception:
            return 0
    return 0

def _build(api, pid):
    m = api.mem
    mx = m.setdefault("maxed", {})
    k = str(pid)
    if api.t - mx.get(k, -99999) < 2400:
        return False
    r = str(api.cmd("build P%d" % pid))
    if r.startswith("ok"):
        return True
    if "top level" in r:
        mx[k] = api.t
    return False

def _econ(api):
    m = api.mem
    t = api.t
    if t - m.get("econ_t", -999) < 12:
        return
    m["econ_t"] = t
    eco = api.economy or {}
    st = dict(api.stock or {})
    if "res" not in st:
        st["res"] = api.res
    works = eco.get("works") or []
    busyp = set()
    ndev = 0
    ninf = 0
    for w in works:
        try:
            busyp.add(w[1])
            if w[0] == "dev":
                ndev += 1
            else:
                ninf += 1
        except Exception:
            pass
    border = api.border or {}
    provs = api.provs
    plist = eco.get("provs") or []
    cand = []
    for e in plist:
        pid = e.get("prov")
        if pid is None or pid in busyp:
            continue
        if pid in border and st.get("res", 0) < 30000:
            continue
        p = provs.get(pid) or {}
        if p and not p.get("supplied", True):
            continue
        cand.append(e)
    res = st.get("res", 0)
    coal = st.get("coal", 0)
    reserve = 900 if res < 20000 else min(res * 0.04, 15000)
    maxdev = min(150, 4 + int(max(0, res - reserve) / 800))
    if res > reserve + 200 and ndev < maxdev:
        scored = []
        for e in cand:
            if (e.get("room", 0) or 0) <= (e.get("dev", 0) or 0) and res < 50000:
                continue
            c = e.get("dev_cost")
            if c is None:
                continue
            cr = _cost(c, "res"); cc = _cost(c, "coal")
            if cr <= 0:
                continue
            agg = e.get("agg", 1.0) or 1.0
            base = e.get("base", 1.0) or 1.0
            gain = (base * 0.3 + 0.8) * agg
            if (e.get("room", 0) or 0) <= (e.get("dev", 0) or 0):
                gain *= 0.3
            if e.get("city"):
                gain *= 1.3
            if e.get("prov") == api.capital:
                gain *= 1.3
            scored.append((gain / (cr + 3 * cc), e["prov"], cr, cc))
        scored.sort(key=lambda s: -s[0])
        fails = 0
        for sc, pid, cr, cc in scored:
            if ndev >= maxdev:
                break
            if res - cr < reserve or coal - cc < 30:
                continue
            r = api.cmd("develop P%d" % pid)
            if str(r).startswith("ok"):
                res -= cr; coal -= cc; ndev += 1
                api.count("develop")
            else:
                api.count("develop_fail")
                fails += 1
                if fails >= 3:
                    break
    steel = st.get("steel", 0)
    maxinf = min(80, 6 + int(max(0, res - reserve) / 3000))
    if res > reserve + 300 and steel > 40:
        for d in (api.depots or {}):
            if ninf >= maxinf:
                break
            if d in busyp:
                continue
            p = provs.get(d) or {}
            if (p.get("infra", 0) or 0) >= 3:
                continue
            if _build(api, d):
                ninf += 1; busyp.add(d)
                api.count("build_depot")
                st2 = api.stock or {}
                res = st2.get("res", res); steel = st2.get("steel", steel)
    if res > reserve + 300 and steel > 40 and ninf < maxinf:
        scored = []
        mind = 2 if res < 50000 else 1
        for e in cand:
            if (e.get("dev", 0) or 0) < mind:
                continue
            if (e.get("infra", 0) or 0) >= 3 or not e.get("can_infra", True):
                continue
            c = e.get("infra_cost")
            if c is None:
                continue
            cr = _cost(c, "res"); cs = _cost(c, "steel")
            if cr <= 0:
                continue
            scored.append(((e.get("dev", 0) or 0) * (e.get("agg", 1) or 1), e["prov"], cr, cs))
        scored.sort(key=lambda s: -s[0])
        tries = 0
        for sc, pid, cr, cs in scored:
            if ninf >= maxinf or tries >= 40:
                break
            if res - cr < reserve or steel - cs < 25:
                continue
            tries += 1
            if _build(api, pid):
                res -= cr; steel -= cs; ninf += 1
                api.count("build")
    if coal < 150 and res > 3000 and t - m.get("coal_t", -999) >= 96:
        m["coal_t"] = t
        pacts = api.pacts or {}
        pending = set(o.get("to") for o in (api.offers_out or []))
        partners = [f for f in (api.met or []) if _active_pact(pacts, f) and f not in pending]
        for f in partners[:2]:
            api.cmd("offer %s trade 400 res for 60 coal" % f)
        mk = (api.market or {}).get("coal") or {}
        if (mk.get("stock") or 0) > 100 and res > 10000:
            api.cmd("buy coal 100")

KEEP_GOODS = {"oil": 3000, "rubber": 1500, "rare": 1500, "coal": 1500}

def _market(api):
    m = api.mem
    if api.t - m.get("mkt_t", -999) < 24:
        return
    m["mkt_t"] = api.t
    if not api.met:
        return
    mk = api.market or {}
    st = api.stock or {}
    for g, keep in KEEP_GOODS.items():
        have = st.get(g, 0) or 0
        extra = have - keep
        if extra < 100:
            continue
        info = mk.get(g) or {}
        sp = info.get("sell_price") or info.get("price") or 0
        if sp < 3.5:
            continue
        n = int(min(extra, 800))
        r = api.cmd("sell %s %d" % (g, n))
        if str(r).startswith("ok"):
            api.count("sell_" + g)

def _lines(api):
    m = api.mem
    t = api.t
    if t - m.get("line_t", -999) < 96:
        return
    m["line_t"] = t
    known = set(api.known or [])
    st = api.stock or {}
    res = st.get("res", api.res)
    if "railways" in known and res > 4000 and st.get("steel", 0) > 150:
        kind = "rail"
    elif "roads" in known and res > 800:
        kind = "road"
    else:
        return
    deps = [d for d, i in (api.depots or {}).items() if (i.get("opens_in") or 0) <= 0]
    if not deps:
        return
    provs = api.provs
    done = m.setdefault("lines", {})
    border = sorted((api.border or {}).items(), key=lambda kv: -(kv[1] or 0))
    n = 0
    for b, wgt in border[:12]:
        if n >= 3:
            break
        pb = provs.get(b) or {}
        if not pb.get("supplied"):
            continue
        bx = pb.get("x", 0) or 0; by = pb.get("y0", 0) or 0
        best, bd = None, 1e18
        for d in deps:
            pd = provs.get(d) or {}
            dd = ((pd.get("x", 0) or 0) - bx) ** 2 + ((pd.get("y0", 0) or 0) - by) ** 2
            if dd < bd:
                best, bd = d, dd
        if best is None or best == b:
            continue
        key = "%s:%d:%d" % (kind, best, b)
        if t - done.get(key, -99999) < 2400:
            continue
        done[key] = t
        r = api.cmd("%s P%d P%d" % (kind, best, b))
        if str(r).startswith("ok"):
            n += 1
            api.count("line_" + kind)
    if len(done) > 300:
        for k in list(done.keys())[:100]:
            del done[k]

def _policies(api):
    m = api.mem
    if api.t - m.get("pol_t", -999) < 96:
        return
    m["pol_t"] = api.t
    pp = api.people or {}
    can = pp.get("can_choose") or {}
    pol = pp.get("policies") or {}
    if "public" in (can.get("health") or []) and pol.get("health") != "public" and (api.income or 0) > 50:
        if str(api.cmd("policy health public")).startswith("ok"):
            api.count("pol_health")
    if "equality" in (can.get("family") or []) and pol.get("family") != "equality":
        if str(api.cmd("policy family equality")).startswith("ok"):
            api.count("pol_equality")

def _near_foreign(provs, pid, depth):
    seen = set([pid])
    layer = [pid]
    for _ in range(depth):
        nxt = []
        for q in layer:
            for nb in (provs.get(q) or {}).get("nbrs", []):
                if nb in seen:
                    continue
                seen.add(nb)
                pn = provs.get(nb)
                if pn is None or pn.get("owner") == "enemy":
                    return True
                nxt.append(nb)
        layer = nxt
    return False

def _depot_guard(api, strby):
    m = api.mem
    if api.t - m.get("dg_t", -999) < 24:
        return
    m["dg_t"] = api.t
    deps = api.depots or {}
    if not deps:
        return
    provs = api.provs
    enemy = api.enemy or {}
    cap = api.capital
    dw = m.setdefault("dw", {})
    working = [d for d, i in deps.items() if (i.get("opens_in") or 0) <= 0]
    closed = 0
    for d, info in deps.items():
        if d == cap:
            want = 20
        else:
            fd = info.get("foreign_dist")
            if info.get("exposed") or fd == 1:
                want = 1
            elif fd == 2:
                want = 4
            else:
                want = 10
            p = provs.get(d) or {}
            danger = 0
            mine = strby.get(d, 0)
            for nb in p.get("nbrs", []) + [d]:
                e = enemy.get(nb)
                if e:
                    danger += (e.get("str", 0) or 0)
                if nb != d and (provs.get(nb) or {}).get("owner") == "me":
                    mine += strby.get(nb, 0) * 0.5
            if danger > 0 and danger > 0.9 * mine and len(working) - closed >= 3:
                r = api.cmd("depot P%d 0" % d)
                if str(r).startswith("ok"):
                    closed += 1
                    dw.pop(str(d), None)
                    api.count("depot_close")
                continue
        if dw.get(str(d)) != want:
            r = api.cmd("depot P%d %d" % (d, want))
            if str(r).startswith("ok"):
                dw[str(d)] = want
                api.count("depot_weight")

def _depots(api):
    m = api.mem
    t = api.t
    if t - m.get("dep_t", -999) < 48:
        return
    m["dep_t"] = t
    deps = api.depots or {}
    if not deps or len(deps) >= 24:
        return
    over = False
    for d, info in deps.items():
        if (info.get("opens_in") or 0) > 0:
            return
        cap = info.get("capacity") or 30
        if (info.get("load") or 0) > cap * 0.8:
            over = True
    if not over and len(deps) >= 3:
        return
    st = api.stock or {}
    if st.get("res", api.res) < 700:
        return
    provs = api.provs
    dpos = []
    for d in deps:
        p = provs.get(d)
        if p:
            dpos.append((p.get("x", 0) or 0, p.get("y0", 0) or 0))
    if not dpos:
        return
    border = api.border or {}
    best, bs = None, -1
    for pid, p in provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or pid in deps or pid in border:
            continue
        if p.get("harsh"):
            continue
        x = p.get("x", 0) or 0; y = p.get("y0", 0) or 0
        dmin = math.sqrt(min((x - a) ** 2 + (y - b) ** 2 for a, b in dpos))
        if dmin < 18:
            continue
        sc = dmin * (2.0 if p.get("city") else 1.0)
        if sc <= bs:
            continue
        if _near_foreign(provs, pid, 2):
            continue
        best, bs = pid, sc
    if best is not None:
        r = api.cmd("depot P%d" % best)
        api.count("depot_open" if str(r).startswith("ok") else "depot_fail")

def _active_pact(pacts, f):
    pk = pacts.get(f)
    return bool(pk) and not pk.get("broken_by")

def _diplo(api, nprov):
    m = api.mem
    t = api.t
    if t - m.get("dip_t", -999) < 24:
        return
    m["dip_t"] = t
    met = list(api.met or [])
    pacts = api.pacts or {}
    m["target"] = None
    for o in (api.offers_in or []):
        if o.get("kind") == "pact":
            api.cmd("accept %s" % o.get("id"))
        elif o.get("kind") == "trade":
            tg = o.get("they_give") or {}
            yg = o.get("you_give") or {}
            st = api.stock or {}
            val = {"res": 1.0, "oil": 0.5, "rare": 2.0, "steel": 3.0, "mp": 3.0, "coal": 3.0}
            gin = sum(val.get(k, 1) * v for k, v in tg.items())
            gout = sum(val.get(k, 1) * v for k, v in yg.items())
            can = all(st.get(k, api.mp if k == "mp" else 0) >= v for k, v in yg.items())
            if can and gin >= gout and "mp" not in yg and "steel" not in yg and "coal" not in yg:
                api.cmd("accept %s" % o.get("id"))
    pending = set(o.get("to") for o in (api.offers_out or []))
    last = m.setdefault("pact_ask", {})
    for f in met:
        if f in pending:
            continue
        if _active_pact(pacts, f):
            continue
        if t - last.get(f, -999) < 96:
            continue
        last[f] = t
        api.cmd("offer %s pact" % f)
        api.cmd("say %s Cascadia offers lasting peace, no attacks either way. Pact offered and we will keep it." % f)
    if t - m.get("trade_t", -999) >= 96:
        m["trade_t"] = t
        st = api.stock or {}
        partners = [f for f in met if _active_pact(pacts, f) and f not in pending]
        for f in partners[:2]:
            if st.get("oil", 0) > 3000:
                api.cmd("offer %s trade 1000 oil for 300 res" % f)
            elif st.get("rare", 0) > 3000:
                api.cmd("offer %s trade 500 rare for 400 res" % f)
            elif st.get("steel", 0) > 4000:
                api.cmd("offer %s trade 600 steel for 500 res" % f)
            elif st.get("res", 0) > 50000 and st.get("steel", 0) < 300:
                api.cmd("offer %s trade 1500 res for 150 steel" % f)
            elif st.get("res", 0) > 50000 and st.get("oil", 0) < 300:
                api.cmd("offer %s trade 1500 res for 200 oil" % f)

def _affordable(api, typ, n, st, mp, reserve=40):
    uc = (api.unit_costs or {}).get(typ)
    if not uc:
        return False
    if st.get("res", 0) < uc.get("res", 0) * n + reserve:
        return False
    if mp < uc.get("mp", 0) * n + 5:
        return False
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < uc.get(k, 0) * n:
            return False
    return True

def _spend(api, typ, n, st):
    uc = (api.unit_costs or {}).get(typ) or {}
    for k in ("res", "steel", "oil", "rare"):
        st[k] = st.get(k, 0) - uc.get(k, 0) * n
    return uc.get("mp", 0) * n

def _recruit(api, counts, armour_seen, threat):
    m = api.mem
    cap = api.capital
    st = dict(api.stock or {})
    if "res" not in st:
        st["res"] = api.res
    mp = api.mp
    capmil = sum(1 for u in api.units if u.get("type") == "mil" and u.get("prov") == cap)
    if threat and capmil < 30 and _affordable(api, "mil", 2, st, mp):
        if str(api.cmd("recruit mil 2 P%d" % cap)).startswith("ok"):
            mp -= _spend(api, "mil", 2, st)
    inc = (api.income_by or {}).get("res", api.income) or 0
    if counts.get("rec", 0) + m.get("rec_q", 0) < 6 and api.t < 3000:
        if _affordable(api, "rec", 1, st, mp):
            if str(api.cmd("recruit rec 1")).startswith("ok"):
                m["rec_q"] = m.get("rec_q", 0) + 1
                mp -= _spend(api, "rec", 1, st)
    bank = st.get("res", 0)
    if inc < 0 and not threat and bank < 100000:
        api.count("recruit_neg")
        return
    if inc < 1 and bank < 400:
        return
    b = api.budget or {}
    gross = b.get("income") or 0
    upu = b.get("upkeep_units") or 0
    lim = 0.60 if api.t < 2000 else 0.45
    if bank > 100000:
        lim = 0.50
    if bank > 300000:
        lim = 0.58
    if bank > 800000:
        lim = 0.68
    over = (api.people or {}).get("over") or 0
    if over > 0.3:
        lim -= 0.05
    if gross > 0 and upu / float(gross) > lim and not threat:
        api.count("recruit_capped")
        return
    can = set(api.can_raise or [])
    cities = m.get("cities")
    if not cities or api.t % 48 < 6:
        cities = [cap]
        for pid in (api.cities or []):
            p = api.provs.get(pid) or {}
            if pid != cap and p.get("supplied") and pid not in api.border:
                cities.append(pid)
        if len(cities) == 1:
            for pid, p in api.provs.items():
                if p.get("city") and p.get("owner") == "me" and p.get("supplied") and pid != cap:
                    if pid not in api.border:
                        cities.append(pid)
        m["cities"] = cities[:12]
        cities = m["cities"]
    target = {"inf": 0.40, "art": 0.20, "grn": 0.10, "cav": 0.10, "eng": 0.05,
              "atg": 0.10 if armour_seen else 0.04, "arm": 0.08, "mec": 0.05,
              "mtn": 0.03, "rkt": 0.05, "hvt": 0.03}
    if mp < 150:
        target = {"art": 0.35, "atg": 0.2, "arm": 0.2, "rkt": 0.1, "hvt": 0.1, "inf": 0.05}
    target = dict((k, v) for k, v in target.items() if k in can)
    if not target:
        target = {"inf": 1.0}
    rres = 0
    disc_busy = any(r[0] in (api.tree or {}) for r in (api.research or []))
    if not disc_busy:
        od = _open_discs(api)
        if od:
            rres = od[0][0] * 1.05
            if bank < rres and not threat:
                api.count("recruit_saving")
                return
    combat = max(1, sum(v for k, v in counts.items() if k != "rec"))
    cnt = dict(counts)
    reserve = (150 if bank < 3000 else bank * 0.05) + rres
    nbatch = 1 if bank < 300 else (3 if bank < 1500 else (6 if bank < 5000 else 12))
    ci = m.get("ci", 0)
    for _ in range(nbatch):
        best, gap = None, -9
        for k, w in target.items():
            g = w - cnt.get(k, 0) / float(combat)
            if g > gap and _affordable(api, k, 2, st, mp, reserve):
                best, gap = k, g
        if best is None:
            break
        city = cities[ci % len(cities)]
        ci += 1
        r = api.cmd("recruit %s 2 P%d" % (best, city))
        if not str(r).startswith("ok"):
            r = api.cmd("recruit %s 2" % best)
            if not str(r).startswith("ok"):
                break
        mp -= _spend(api, best, 2, st)
        cnt[best] = cnt.get(best, 0) + 2
        combat += 2
    m["ci"] = ci

def _trim(api, units, busy):
    m = api.mem
    if api.t - m.get("trim_t", -999) < 24:
        return
    m["trim_t"] = api.t
    b = api.budget or {}
    share = b.get("upkeep_share") or 0
    bank = api.res or 0
    if share < 0.85:
        return
    if bank > 60000 and share < 1.0:
        return
    border = api.border or {}
    cap = api.capital
    cands = []
    for u in units:
        if u["id"] in busy or u["type"] == "rec":
            continue
        if u.get("fighting") or u["state"] in ("assault", "defending", "routing"):
            continue
        if u["prov"] == cap and u["type"] == "mil":
            continue
        key = (1 if u["prov"] in border else 0,
               0 if u["type"] == "mil" else 1,
               0 if u.get("old") else 1,
               u["str"])
        cands.append((key, u["id"]))
    if not cands:
        return
    cands.sort()
    frac = 0.02 if share < 1.1 else 0.04
    n = min(250, max(1, int(len(units) * frac)))
    ids = [i for k, i in cands[:n]]
    for j in range(0, len(ids), 100):
        r = api.cmd("disband %s" % ",".join(str(i) for i in ids[j:j + 100]))
        if str(r).startswith("ok"):
            api.count("disband")

def _refit(api):
    m = api.mem
    if (api.old_units or 0) <= 0:
        return
    if api.t - m.get("refit_t", -999) < 48:
        return
    st = api.stock or {}
    if st.get("res", api.res) < 2000 or (api.income or 0) < 0:
        return
    m["refit_t"] = api.t
    budget = st.get("res", api.res) - 1500
    od = _open_discs(api)
    if od and len(api.research or []) < 2:
        budget -= od[0][0]
    if budget <= 0:
        return
    rcost = api.refit_cost or {}
    bytype = {}
    for u in api.units:
        if u.get("old") and u.get("can_refit"):
            bytype.setdefault(u["type"], []).append(u["id"])
    for ty in ("art", "inf", "grn", "atg", "arm", "cav", "eng", "mtn", "mec", "hvt", "rkt", "mil", "rec"):
        ids = bytype.get(ty)
        if not ids:
            continue
        rc = rcost.get(ty) or {}
        c = rc.get("res", 0) or 0
        n = len(ids)
        if c > 0:
            n = min(n, int(budget / c))
        for k in ("steel", "oil", "rare"):
            ck = rc.get(k, 0) or 0
            if ck > 0:
                n = min(n, int((st.get(k, 0) or 0) / ck))
        if n <= 0:
            continue
        ids = ids[:min(n, 300)]
        if str(api.cmd("refit %s" % ",".join(str(i) for i in ids))).startswith("ok"):
            budget -= c * len(ids)
            api.count("refit")

def _release(api, ids, byid):
    for i in ids:
        u = byid.get(i)
        if not u:
            continue
        if u["type"] == "rec":
            api.cmd("explore %d" % i)
        else:
            api.cmd("front %d" % i)

def _bpct(b):
    b = b or 0
    if b <= 1.0:
        b *= 100.0
    return b

GARMAX = 160

def _unrest(api, units, byid, attackers):
    m = api.mem
    g = m.setdefault("g2", {})
    provs = api.provs
    for k in list(g.keys()):
        uid = int(k)
        pid = g[k]
        p = provs.get(pid) or {}
        if uid not in byid:
            del g[k]
            continue
        if p.get("owner") != "me" or (p.get("unrest") or 0) < 0.05:
            api.cmd("front %d" % uid)
            del g[k]
            api.count("gar_release")
    keep = set(int(k) for k in g.keys())
    if api.t % 24 != 0:
        return keep
    rl = (api.people or {}).get("restless") or []
    if not rl or len(g) >= GARMAX:
        return keep
    have = set(g.values())
    border = api.border or {}
    pool = []
    for u in units:
        if u["id"] in keep or u["id"] in attackers:
            continue
        if u["type"] not in ("inf", "mil", "cav", "mtn", "grn"):
            continue
        if u["str"] < 50 or u.get("fighting") or u["state"] in ("routing", "shaken", "assault"):
            continue
        if not (u.get("front") and not u.get("expand")):
            continue
        p = provs.get(u["prov"])
        if not p:
            continue
        pool.append((u, p.get("x", 0) or 0, p.get("y0", 0) or 0))
        if len(pool) >= 800:
            break
    used = set()
    for item in rl[:50]:
        if len(g) >= GARMAX:
            break
        try:
            un, pid = item[0], item[1]
        except Exception:
            continue
        if pid in have or pid in border:
            continue
        tp = provs.get(pid)
        if not tp:
            continue
        tx = tp.get("x", 0) or 0; ty = tp.get("y0", 0) or 0
        best, bd = None, 1e18
        for u, x, y in pool:
            if u["id"] in used:
                continue
            d = (x - tx) ** 2 + (y - ty) ** 2
            if d < bd:
                best, bd = u, d
        if best is None:
            break
        if str(api.cmd("move %d P%d" % (best["id"], pid))).startswith("ok"):
            used.add(best["id"])
            g[str(best["id"])] = pid
            keep.add(best["id"])
            have.add(pid)
            api.count("gar_send")
    return keep

def _frontmax(api, units):
    m = api.mem
    if api.t - m.get("fmax_t", -9999) < 480:
        return
    nb = max(1, len(api.border or {}))
    n = len(units)
    if n < 600:
        return
    lim = int(n / float(nb) * 1.6)
    lim = max(60, min(lim, 110))
    for u in units:
        if u.get("front") and not u.get("expand") and u["type"] != "rec":
            r = api.cmd("front %d max%d" % (u["id"], lim))
            if str(r).startswith("ok"):
                m["fmax_t"] = api.t
                api.count("front_max")
            break

def _behind(api):
    n = 0
    for d, info in (api.tree or {}).items():
        if info.get("status") in ("open", "locked") and (info.get("known_to_met") or 0) >= 2:
            n += 1
    return n

def _calls(api, nprov):
    m = api.mem
    if (api.calls_left or 0) <= 0:
        return
    peak = max(m.get("peak", 0), nprov)
    m["peak"] = peak
    done = m.setdefault("called", {})
    done["14400"] = 1
    if not done.get("reset1543"):
        done["reset1543"] = 1
        m["peak"] = nprov
        peak = nprov
    for mark in (30000, 45000):
        k = str(mark)
        if api.t >= mark and not done.get(k):
            done[k] = 1
            why = ("Scheduled review year %s: provinces %d (peak %d), units %d, age %s, income %.0f, res %.0f, upkeep share %s, behind %d."
                   % (api.year, nprov, peak, len(api.units), api.age, api.income or 0, api.res,
                      str((api.budget or {}).get("upkeep_share")), _behind(api)))
            api.call_home(why[:400])
            return
    if peak > 100 and nprov < peak * 0.7 and not done.get("loss2"):
        done["loss2"] = 1
        api.call_home(("Emergency: provinces fell from %d to %d in year %s." % (peak, nprov, api.year))[:400])
        return

def tick(api):
    m = api.mem
    if "init" not in m:
        m["init"] = 1
        m["garrison"] = []
        m["attacks"] = {}
        m["rec_q"] = 0
        m["fortd"] = {}
    t = api.t
    provs = api.provs
    cap = api.capital
    units = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea")]
    byid = {}
    counts = {}
    strby = {}
    for u in units:
        byid[u["id"]] = u
        counts[u["type"]] = counts.get(u["type"], 0) + 1
        if u["type"] != "rec":
            strby[u["prov"]] = strby.get(u["prov"], 0) + (u.get("str", 0) or 0)
    if counts.get("rec", 0) >= m.get("rec_q", 0):
        m["rec_q"] = 0
    fortd = m.setdefault("fortd", {})
    if t % 240 == 0:
        for k in list(fortd.keys()):
            if k not in byid:
                del fortd[k]

    enemy = api.enemy or {}
    armour_seen = m.get("armour", False)
    if not armour_seen:
        for e in enemy.values():
            ty = e.get("types") or {}
            try:
                for k in (ty.keys() if hasattr(ty, "keys") else ty):
                    if str(k) in ("arm", "hvt", "mec"):
                        armour_seen = True
                        m["armour"] = True
            except Exception:
                pass

    capp = provs.get(cap, {})
    threat = False
    for nb in capp.get("nbrs", []) + [cap]:
        if nb in enemy:
            threat = True

    nprov = 0
    try:
        nprov = sum(1 for p in provs.values() if p.get("owner") == "me")
        if t % 24 == 0:
            _calls(api, nprov)
    except Exception:
        pass
    try:
        _diplo(api, nprov)
    except Exception:
        pass
    try:
        _market(api)
    except Exception:
        api.count("market_err")
    try:
        _depot_guard(api, strby)
    except Exception:
        api.count("dguard_err")
    try:
        _depots(api)
    except Exception:
        pass
    try:
        _research(api)
    except Exception:
        api.count("research_err")
    try:
        _econ(api)
    except Exception:
        api.count("econ_err")
    try:
        _lines(api)
    except Exception:
        api.count("line_err")
    try:
        _policies(api)
    except Exception:
        api.count("policy_err")
    try:
        _recruit(api, counts, armour_seen, threat)
    except Exception:
        api.count("recruit_err")
    try:
        _refit(api)
    except Exception:
        api.count("refit_err")
    try:
        _frontmax(api, units)
    except Exception:
        api.count("fmax_err")

    pp = api.people or {}
    adm = pp.get("admin") or 80
    can_expand = nprov < adm * 1.25
    if not can_expand:
        api.count("expand_cap")

    attackers = set()
    for a in m["attacks"].values():
        for i in a["ids"]:
            attackers.add(i)
    try:
        g2 = _unrest(api, units, byid, attackers)
    except Exception:
        g2 = set()
        api.count("unrest_err")

    gar = [g for g in m["garrison"] if g in byid]
    gset = set(gar) | g2
    try:
        _trim(api, units, attackers | gset)
    except Exception:
        api.count("trim_err")
    for u in units:
        uid = u["id"]
        if uid in gset or uid in attackers:
            continue
        if u["expand"] and not can_expand and not u["path"]:
            api.cmd("front %d" % uid)
            continue
        if u["front"] or u["expand"] or u["explore"] or u["path"] or u.get("garrison"):
            continue
        if u["state"] in ("routing", "shaken", "refitting", "digging"):
            continue
        typ = u["type"]
        if typ == "rec":
            if api.unexplored:
                api.cmd("explore %d" % uid)
            continue
        if len(gar) < 4 and typ in ("inf", "mil", "eng", "atg", "grn") and u["prov"] == cap:
            gar.append(uid); gset.add(uid)
            api.cmd("fortify %d" % uid)
            continue
        if typ == "mil":
            if u["prov"] == cap:
                if not fortd.get(uid):
                    fortd[uid] = 1
                    api.cmd("fortify %d" % uid)
            else:
                api.cmd("front %d" % uid)
            continue
        if api.neutral_border and can_expand and typ not in ("art", "atg", "rkt"):
            api.cmd("expand %d" % uid)
        else:
            api.cmd("front %d" % uid)
    m["garrison"] = gar

    for tgt in list(m["attacks"].keys()):
        a = m["attacks"][tgt]
        ids = [i for i in a["ids"] if i in byid]
        a["ids"] = ids
        owner = provs.get(tgt, {}).get("owner")
        age = t - a["t0"]
        fighters = [i for i in ids if byid[i]["type"] != "rec"]
        if not fighters or owner == "me" or age > 220 or (a["phase"] == "go" and t - a.get("tg", t) > 72):
            if owner == "me":
                api.count("grab_ok" if a.get("grab") else "attack_ok")
            _release(api, ids, byid)
            del m["attacks"][tgt]
            continue
        if a["phase"] == "go":
            rdy = sum(byid[i]["rdy"] for i in fighters) / float(len(fighters))
            stg = sum(byid[i]["str"] for i in fighters) / float(len(fighters))
            if t - a.get("tg", t) >= 12 and (rdy < 35 or stg < 55):
                api.count("attack_abort")
                _release(api, ids, byid)
                del m["attacks"][tgt]
                continue
        if a["phase"] == "prep":
            e = enemy.get(tgt)
            astr = sum(byid[i]["str"] for i in fighters)
            if e:
                dstr = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
                if (astr + 1.0) / (dstr + 1.0) < 4.5:
                    _release(api, ids, byid)
                    del m["attacks"][tgt]
                    continue
            lost = [i for i in fighters if byid[i].get("plan") != tgt and not byid[i]["path"]]
            if lost:
                api.cmd("prepare %s P%d" % (",".join(str(i) for i in lost), tgt))
            bs = [_bpct(byid[i].get("bonus", 0)) for i in fighters]
            avgb = sum(bs) / float(len(bs))
            rdy = sum(byid[i]["rdy"] for i in fighters) / float(len(fighters))
            if avgb >= 48 and rdy >= 75:
                api.cmd("move %s P%d" % (",".join(str(i) for i in fighters), tgt))
                a["phase"] = "go"
                a["tg"] = t
                api.count("attack_launch")
            elif age >= 200:
                _release(api, ids, byid)
                del m["attacks"][tgt]
                continue

    maxa = 2
    if len(m["attacks"]) >= maxa:
        return

    model = api.model or {}
    w = model.get("w"); mean = model.get("mean"); std = model.get("std"); b0 = model.get("b", 0)
    busy = attackers | gset
    byprov = {}
    for u in units:
        if u["id"] in busy or u["type"] in ("rec", "mil"):
            continue
        if u["str"] < 85 or u["rdy"] < 75 or u["state"] in ("routing", "shaken", "pinned", "refitting"):
            continue
        byprov.setdefault(u["prov"], []).append(u)
    recs = [u for u in units if u["type"] == "rec" and u["id"] not in attackers and u["str"] > 40]
    caps = set((api.enemy_capitals or {}).values())
    names = api.owner_name or {}
    pacts = api.pacts or {}
    cands_all = []
    for tgt, e in enemy.items():
        if tgt in m["attacks"]:
            continue
        tp = provs.get(tgt)
        if not tp or tp.get("owner") == "me":
            continue
        own = names.get(tgt)
        if own and _active_pact(pacts, own):
            continue
        fort = tp.get("fort", 0) or 0
        if fort >= 3:
            continue
        cands = []
        dirs = 0
        srcs = []
        for nb in tp.get("nbrs", []):
            pn = provs.get(nb)
            if not pn or pn.get("owner") != "me" or nb == cap:
                continue
            lst = byprov.get(nb)
            if lst:
                cands.extend(lst[:150])
                dirs += 1
                srcs.append(nb)
        if len(cands) < 10:
            continue
        astr = sum(u["str"] for u in cands)
        dstr = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.5)
        ratio = (astr + 1.0) / (dstr + 1.0)
        heavy = sum(1 for u in cands if u["type"] in ("art", "eng", "arm", "rkt", "hvt")) / float(len(cands))
        need = 5.0 + 1.5 * fort
        if tgt in (tp.get("river") or []) or any(s in (tp.get("river") or []) for s in srcs):
            need += 1.5
        if ratio < need:
            continue
        if fort >= 1 and heavy < 0.3:
            continue
        rdy = sum(u["rdy"] for u in cands) / float(len(cands)) / 100.0
        x = [math.log(ratio), _tdfn(tp.get("terrain")), fort,
             1 if tp.get("city") else 0, 0.48, max(rdy, 0.75), heavy, dirs]
        if w and mean and std:
            z = b0
            for i in range(min(len(w), len(x))):
                s = std[i] if std[i] else 1
                z += w[i] * (x[i] - mean[i]) / s
            p = _sig(z)
        else:
            p = 0.7 if ratio > 6 else 0.3
        if tgt in caps:
            p += 0.1
        score = p + 0.02 * (tp.get("y", 0) or 0) + (0.05 if tp.get("city") else 0)
        if p >= 0.8:
            cands_all.append((score, tgt, cands, srcs))
    cands_all.sort(key=lambda c: -c[0])
    used = set()
    for score, tgt, cands, srcs in cands_all:
        if len(m["attacks"]) >= maxa:
            break
        cs = [u for u in cands if u["id"] not in used]
        if len(cs) < 10:
            continue
        ids = [u["id"] for u in cs]
        r = api.cmd("prepare %s P%d" % (",".join(str(i) for i in ids), tgt))
        if not str(r).startswith("ok"):
            continue
        for i in ids:
            used.add(i)
        if recs and srcs:
            rc = recs.pop(0)
            api.cmd("move %d P%d" % (rc["id"], srcs[0]))
            ids.append(rc["id"])
        m["attacks"][tgt] = {"ids": ids, "t0": t, "phase": "prep"}
        api.count("attack_prep")

    grabs = 0
    for tgt, tp in provs.items():
        if grabs >= 2:
            break
        if tp.get("owner") != "enemy" or not tp.get("visible") or tgt in enemy or tgt in m["attacks"]:
            continue
        own = names.get(tgt)
        if own and _active_pact(pacts, own):
            continue
        if (tp.get("fort", 0) or 0) >= 2:
            continue
        hot = False
        for nb in tp.get("nbrs", []):
            if nb in enemy:
                hot = True
                break
        if hot:
            continue
        pick = []
        for nb in tp.get("nbrs", []):
            pn = provs.get(nb)
            if not pn or pn.get("owner") != "me" or nb == cap:
                continue
            for u in byprov.get(nb, []):
                if u["id"] in used:
                    continue
                if len(byprov.get(nb, [])) < 4:
                    break
                pick.append(u["id"])
                if len(pick) >= 3:
                    break
            if len(pick) >= 3:
                break
        if len(pick) < 2:
            continue
        r = api.cmd("move %s P%d" % (",".join(str(i) for i in pick), tgt))
        if not str(r).startswith("ok"):
            continue
        for i in pick:
            used.add(i)
        m["attacks"][tgt] = {"ids": pick, "t0": t, "phase": "go", "tg": t, "grab": 1}
        grabs += 1
        api.count("grab_launch")
```
