The purse is empty while about 20,000 goods lie unsold, because my price floor (2.0) sits above the market minimum (1.35). I sell them now, which pays for discoveries, refits and upkeep. Army targets are cut, so infantry recruiting stops until the border really needs it; supply cost now counts in every balance check.

Overreach (0.72) blocked every war. I allow war up to 0.8, stop conquest at 0.9 (at 1.0 the realm breaks), and stop taking free land above 0.7 until the gunpowder age raises my limit. Granada is thinly held, so it is the likely first target: its pact runs out unrenewed, the army masses, and only supplied units assault. Other pacts are renewed. Landings beyond three sea zones wait until the plague has begun anyway.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

DISC = ["roads", "crop_rotation", "iron_working", "horse_riding", "irrigation", "siege_engines", "galleys", "masonry",
        "pikes_crossbows", "trebuchet", "gunpowder", "matchlock", "rifling", "banking", "sailing", "steam_power",
        "railways", "navigation", "castles", "stirrup", "hillmen",
        "steel_guns", "machine_guns", "vaccination", "sanitation", "public_schooling",
        "fertiliser", "combustion", "heavy_artillery", "assault_rifles", "tanks", "field_engineering", "dragoons",
        "grenadiers", "anti_tank_guns", "mechanisation", "green_revolution",
        "antibiotics", "rocket_artillery", "heavy_armour", "flight", "jet_engines", "rocketry",
        "ballistic_missiles", "composite_armour", "satellites", "guided_weapons"]

# discoveries that carry the army and the economy forward: studied well before side branches
CRIT = set(["crop_rotation", "pikes_crossbows", "trebuchet", "gunpowder", "matchlock", "rifling", "steam_power",
            "steel_guns", "machine_guns", "heavy_artillery", "assault_rifles", "fertiliser", "mechanisation",
            "heavy_armour"])
# side branches: only when quick, or needed to open the next age
SIDE = set(["masonry", "dragoons", "grenadiers", "ships_of_the_line",
            "field_engineering", "ironclads", "dreadnoughts", "submarines", "carriers", "contraception",
            "bombers", "flight", "anti_tank_guns"])
# these seep in from abroad or bring little: last choice inside their age
LATE = set(["hillmen", "castles", "stirrup"])

RES_ORDER = ["conscription", "art.weapons", "staffwork", "inf.weapons", "industry", "medicine", "farming",
             "inf.protection", "logistics", "discipline", "mining", "drill", "hvt.weapons", "hvt.protection",
             "arm.weapons", "drilling",
             "refining", "fieldworks", "art.protection", "grn.weapons", "art.mobility", "inf.mobility",
             "cav.mobility", "grn.protection", "cav.weapons", "atg.weapons"]
SKIP_LINES = ("eng.", "rec.", "shp.", "sub.", "cvn.", "ftr.", "bmr.")

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
TMULT = [1.0, 1.0, 1.15, 1.4, 2.0, 2.6, 3.2]
# provinces an age can administer before depots; depots add at most as much again
ADMBASE = [80, 110, 150, 210, 290, 380, 480]

# stock of each good kept back from the market, by age
KEEP = {"steel": [300, 2000, 3000, 5000, 12000, 12000, 12000],
        "coal": [200, 500, 1500, 4000, 5000, 5000, 5000],
        "oil": [100, 300, 800, 3000, 6000, 6000, 6000],
        "rubber": [60, 150, 300, 1500, 2500, 2500, 2500],
        "rare": [60, 150, 300, 800, 4000, 4000, 4000]}

# armies of the neighbours as the review of the year 900 gave them
ARMY_HINT = {"granada": 66, "anahuac": 806, "laurentia": 92, "cascadia": 458}

# overreach: no free land above GROW, no new war above WARMAX, conquest ends at FULL (at 1.0 the realm breaks)
GROW = 0.70
WARMAX = 0.80
FULL = 0.90

MAXU = 20000
MAXDEP = 80

def _ids(lst):
    return ",".join(str(i) for i in lst)

def _ageidx(api):
    try: return AGES.index(api.age)
    except Exception: return 0

def _over(api):
    return (api.people or {}).get("over", 0) or 0

def _foe(m):
    # the faction we fight, or are getting ready to fight
    return m.get("war") or m.get("next")

def _afford(api, cost):
    if not cost: return False
    st = api.stock
    for k, v in cost.items():
        if st.get(k, 0) < v: return False
    return True

def _dneed(api, m):
    if api.t < 48: return 0
    return min(80000, m.get("disc_need", 0) or 0)

def _keep(api, g, ai):
    # with money to spare, steel and coal are worth more in works than on the market
    k = KEEP[g][ai]
    if ai <= 2 and g in ("steel", "coal") and api.stock.get("res", 0) > 6000: k = k * 2
    return k

def _salein(api):
    # res a day that selling our daily surplus of goods should bring
    if not api.met: return 0.0
    ai = _ageidx(api)
    mk = api.market or {}
    inc = api.income_by or {}
    s = 0.0
    for g in KEEP:
        if api.stock.get(g, 0) < _keep(api, g, ai): continue
        s += max(0, inc.get(g, 0) or 0) * ((mk.get(g) or {}).get("sell_price", 0) or 0) * 0.8
    return s

def _net(api):
    # the true daily balance: taxes and sales against upkeep and the supplies the army burns
    b = api.budget or {}
    return (b.get("net", api.income) or 0) + _salein(api) - (b.get("supply_cost", 0) or 0)

def _dweight(api, d):
    yr = api.year or 0
    if d == "sailing": return 0.35 if yr >= 1180 else 1.2
    if d == "navigation": return 0.35 if yr >= 1430 else 1.0
    if d == "galleys": return 0.5
    if d in CRIT: return 0.3
    if d in LATE: return 3.0
    if d in SIDE: return 1.6
    return 1.0

def _discover(api, busy, m):
    tree = api.tree or {}
    for b in busy:
        if b in tree:
            m["disc_need"] = 0
            return True
    res = api.stock.get("res", 0)
    gross = ((api.budget or {}).get("income", 0) or 0) + _salein(api)
    cands = []
    for d, tr in tree.items():
        if not tr or tr.get("status") != "open": continue
        if (tr.get("gate") or 0) > 0: continue
        h = tr.get("hours")
        try: h = float(h)
        except Exception: h = 1e6
        rank = DISC.index(d) if d in DISC else len(DISC)
        cands.append((h * _dweight(api, d) * (1.0 + 0.008 * rank), d, tr))
    if not cands:
        m["disc_need"] = 0
        return False
    cands.sort(key=lambda c: c[0])
    need = None
    for _, d, tr in cands[:4]:
        rn = tr.get("res_now")
        if rn is None:
            rn = (tr.get("cost") or {}).get("res", 0)
        if res - rn < 20:
            if need is None or rn < need: need = rn
            if (d in CRIT or d in ("sailing", "navigation")) and rn - res < 15 * gross:
                need = rn
                api.count("disc_save_crit")
                break
            continue
        r = api.cmd("research " + d)
        if r.startswith("ok"):
            busy.add(d)
            m["disc_need"] = 0
            api.count("disc_started")
            return True
    if need is not None:
        api.count("disc_wait_res")
        m["disc_need"] = need
    return True

def _research(api, m):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    want = _discover(api, busy, m)
    if len(busy) >= 2: return
    tl_all = api.tech or {}
    nup = sum(1 for b in busy if b in tl_all)
    if nup >= 1: return
    if want and api.stock.get("res", 0) < 700 + _dneed(api, m): return
    lines = list(RES_ORDER) + sorted(k for k in tl_all.keys() if k not in RES_ORDER)
    for line in lines:
        if line.startswith(SKIP_LINES): continue
        tl = tl_all.get(line)
        if not tl or line in busy or tl.get("status") != "open": continue
        c = tl.get("cost")
        if c and _afford(api, c) and api.stock.get("res", 0) - c.get("res", 0) > 200 + _dneed(api, m):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                busy.add(line)
                return

def _market(api, m):
    if not api.met: return
    mk = api.market or {}
    ai = _ageidx(api)
    # the world price never falls below 1.5 (1.35 for a seller): idle goods are always worth selling
    for g in ("rubber", "oil", "rare", "steel", "coal"):
        have = api.stock.get(g, 0)
        spare = have - _keep(api, g, ai)
        if spare < 20: continue
        d = mk.get(g) or {}
        if (d.get("sell_price", 0) or 0) < 1.0: continue
        n = int(min(2000, spare))
        r = api.cmd("sell %s %d" % (g, n))
        if r.startswith("ok"): api.count("sold_" + g, n)
    if api.t % 24 != 18: return
    res = api.stock.get("res", 0)
    dn = _dneed(api, m)
    # steel holds up infrastructure, refits and guns: buy it early when short
    slim = 600 if res > 8000 + dn else 300
    if api.stock.get("steel", 0) < slim and res > 2500 + dn:
        st = (mk.get("steel") or {}).get("stock", 0) or 0
        n = int(min(st * 0.6, 300, (res - dn) / 60.0))
        if n >= 10:
            r = api.cmd("buy steel %d" % n)
            if r.startswith("ok"):
                api.count("buy_steel_short")
                res = api.stock.get("res", 0)
    # small stocks of the goods the upgrade lines ask for
    if ai <= 2 and res > 5000 + dn:
        for g in ("rare", "rubber", "coal"):
            if api.stock.get(g, 0) >= 40: continue
            st = (mk.get(g) or {}).get("stock", 0) or 0
            n = int(min(st * 0.6, 40))
            if n < 5: continue
            r = api.cmd("buy %s %d" % (g, n))
            if r.startswith("ok"): api.count("buy_small_" + g)
        res = api.stock.get("res", 0)
    if res < 20000 + dn or ai < 3: return
    rich = res > 100000 + dn
    wants = (("steel", 11000 if rich else 3000), ("rare", 3500 if rich else 500), ("coal", 3500),
             ("oil", 5500 if rich else 1500), ("rubber", 600))
    for g, lim in wants:
        if api.stock.get(g, 0) >= min(lim, KEEP[g][ai]): continue
        d = mk.get(g) or {}
        st = d.get("stock", 0) or 0
        if st < 20: continue
        n = int(min(st * (0.9 if rich else 0.6), lim, res / 40.0))
        if n < 10: continue
        r = api.cmd("buy %s %d" % (g, n))
        if r.startswith("ok"):
            api.count("buy_" + g)
            res = api.stock.get("res", 0)

def _can_build(api, typ, reserve, mpres):
    c = api.unit_costs.get(typ)
    if not c: return False
    st = api.stock
    if st.get("res", 0) - c.get("res", 0) < reserve: return False
    if api.mp < c.get("mp", 0) + mpres: return False
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < (c.get(k, 0) or 0): return False
    return True

def _neutrals(api, m):
    out = []
    for i, pr in api.provs.items():
        if pr.get("owner") == "neutral" and not pr.get("harsh"):
            out.append(i)
    return out

def _foe_border(api, f):
    # our provinces that touch the land of faction f
    own = api.owner_name or {}
    out = []
    for p in (api.border or {}):
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            if own.get(n) == f:
                out.append(p); break
    return out

def _centre(api, provs):
    xs = []; ys = []
    for p in provs:
        pr = api.provs.get(p)
        if pr:
            xs.append(pr.get("x", 0) or 0); ys.append(pr.get("y0", 0) or 0)
    if not xs: return None
    return sum(xs) / float(len(xs)), sum(ys) / float(len(ys))

def _dist2(api, p, c):
    pr = api.provs.get(p) or {}
    return ((pr.get("x", 0) or 0) - c[0]) ** 2 + ((pr.get("y0", 0) or 0) - c[1]) ** 2

def _worst_depot(api):
    best = None
    for p, d in (api.depots or {}).items():
        cap = d.get("capacity", 30) or 30
        r = (d.get("load", 0) or 0) / float(cap)
        if r > 0.85 and (best is None or r > best[0]): best = (r, p)
    return best[1] if best else None

def _hungry_depot(api, deps, border):
    # a depot just behind the largest stack that stands on an empty store
    cnt = {}
    for u in api.units:
        if u.get("dom", 0) == 0 and not u.get("at_sea"):
            cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    hungry = []
    for p, n in cnt.items():
        if n < 8: continue
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me": continue
        holds = pr.get("holds")
        low = (pr.get("stock", 0) or 0) < 300
        if low and (holds is None or n > 0.5 * holds): hungry.append((n, p))
    hungry.sort(reverse=True)
    for n, p in hungry[:6]:
        ring = [p]; seen = set([p])
        for step in range(2):
            nxt = []
            for q in ring:
                for x in (api.provs.get(q) or {}).get("nbrs", []):
                    if x in seen: continue
                    if (api.provs.get(x) or {}).get("owner") != "me": continue
                    seen.add(x); nxt.append(x)
            ring = nxt
        if any(q in deps for q in seen): continue
        c = _centre(api, [p])
        if not c: continue
        best = None
        for q in seen:
            pr = api.provs.get(q) or {}
            if q in border or not pr.get("supplied") or pr.get("harsh"): continue
            sc = math.sqrt(_dist2(api, q, c)) - (4 if pr.get("city") else 0)
            if best is None or sc < best[0]: best = (sc, q)
        if best: return best[1]
    return None

def _depots(api, m):
    m["dep_save"] = False
    if api.t < 24: return
    deps = api.depots or {}
    if not deps or len(deps) >= MAXDEP: return
    for d in deps.values():
        if (d.get("opens_in", 0) or 0) > 0: return
    cost = api.depot_cost or 150
    if isinstance(cost, dict): cost = cost.get("res", 150)
    res = api.stock.get("res", 0)
    border = api.border or {}
    # a forward depot behind the front we mean to attack from
    foe = _foe(m)
    if foe and m.get("fwd") != foe and res >= cost + 30:
        fb = _foe_border(api, foe)
        c = _centre(api, fb)
        if c:
            best = None; near = False
            for i, pr in api.provs.items():
                if pr.get("owner") != "me" or not pr.get("supplied") or pr.get("harsh"): continue
                dd = math.sqrt(_dist2(api, i, c))
                if i in deps:
                    if dd < 9: near = True
                    continue
                if i in border: continue
                sc = dd - (5 if pr.get("city") else 0)
                if best is None or sc < best[0]: best = (sc, i)
            if near or not best:
                m["fwd"] = foe
            else:
                r = api.cmd("depot P%d" % best[1])
                if r.startswith("ok"):
                    m["fwd"] = foe
                    api.count("depot_forward")
                    return
    if api.t % 24 == 6 and res > 900 + cost + _dneed(api, m):
        h = _hungry_depot(api, deps, border)
        if h is not None:
            r = api.cmd("depot P%d" % h)
            if r.startswith("ok"):
                api.count("depot_hungry")
                return
    worst = _worst_depot(api)
    pe = api.people or {}
    load = pe.get("load", 0) or 0
    adm = pe.get("admin", 0) or 0
    if isinstance(adm, dict): adm = 0
    tight = (pe.get("over", 0) or 0) > 0 or (adm > 0 and load > 0.88 * adm)
    # depots add at most the age's own number to what we can administer
    if (len(deps) - 1) * 10 >= ADMBASE[_ageidx(api)]: tight = False
    if worst is None and not tight: return
    if res < cost + 30:
        if worst is not None: m["dep_save"] = True
        return
    if api.t % 24 != 6: return
    pts = []
    for p in deps:
        pr = api.provs.get(p)
        if pr: pts.append((p, pr.get("x", 0) or 0, pr.get("y0", 0) or 0))
    best = None
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pr.get("harsh"): continue
        if i in deps or i in border: continue
        risky = False
        for n in pr.get("nbrs", []):
            if n in border or api.provs.get(n, {}).get("owner") == "enemy": risky = True; break
        if risky: continue
        x = pr.get("x", 0) or 0; y = pr.get("y0", 0) or 0
        dmin = 1e9; near = None
        for p, a, b in pts:
            dd = (x - a) ** 2 + (y - b) ** 2
            if dd < dmin: dmin = dd; near = p
        dmin = math.sqrt(dmin) if pts else 100
        if worst is not None and near != worst: continue
        sc = dmin * (1.6 if pr.get("city") else 1.0)
        if best is None or sc > best[0]: best = (sc, i)
    lim = 4 if worst is not None else 7
    if best and best[0] > lim:
        r = api.cmd("depot P%d" % best[1])
        if r.startswith("ok"): api.count("depot_opened")

def _cost_ok(api, c, reserve):
    if c is None: return False
    if isinstance(c, dict):
        for k, v in c.items():
            have = api.stock.get(k, 0)
            if k == "res":
                if have - v < reserve: return False
            elif have < v + 10: return False
        return True
    try:
        return api.stock.get("res", 0) - float(c) >= reserve
    except Exception:
        return False

def _economy(api, m):
    if api.t < 72 or api.t % 12 != 6: return
    res = api.stock.get("res", 0)
    dn = _dneed(api, m)
    early = _ageidx(api) <= 1
    rsv = 350 + dn + (900 if early else 0)
    if res < rsv + 100: return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = min(80, 4 + int(max(0, res - dn) // 2000))
    if len(works) >= maxw: return
    busyp = set(w[1] for w in works)
    border = api.border or {}
    atwar = bool(api.wars)
    net = _net(api)
    n = len(works)
    listed = set()
    coal = api.stock.get("coal", 0)
    devok = api.t - m.get("nocoal_t", -9999) >= 48
    for p in (eco.get("provs") or []):
        pid = p.get("prov")
        listed.add(pid)
        if n >= maxw: continue
        if pid in busyp: continue
        if atwar and pid in border: continue
        pr = api.provs.get(pid) or {}
        if not pr.get("supplied", True): continue
        dc = p.get("dev_cost") or {}
        dev = p.get("dev", 0) or 0
        # a level of development is worth its yield only with 50 thousand people to work it
        hands = (pr.get("people", 0) or 0) >= 47 * (dev + 1)
        if devok and hands and dev + 1 <= (p.get("room", 0) or 0) and dev < 6 \
                and coal >= (dc.get("coal", 0) if isinstance(dc, dict) else 0) + 10:
            if _cost_ok(api, p.get("dev_cost"), rsv):
                r = api.cmd("develop P%d" % pid)
                if r.startswith("ok"):
                    api.count("develop"); n += 1; busyp.add(pid)
                    coal = api.stock.get("coal", 0)
                    continue
                elif "coal" in r:
                    m["nocoal_t"] = api.t; devok = False
                elif "need" in r:
                    return
        if net < 0: continue
        if (p.get("infra", 0) or 0) < 3 and (not early or (p.get("yield_now", 0) or 0) >= 2.5):
            if _cost_ok(api, p.get("infra_cost"), rsv):
                r = api.cmd("build P%d" % pid)
                if r.startswith("ok"):
                    api.count("build"); n += 1; busyp.add(pid)
                elif "res" in r and "need" in r:
                    return
    if n >= maxw or res < (4000 if early else 1500) + dn or api.stock.get("steel", 0) < 40: return
    # every street and store has its upkeep: no new ones when the daily balance is thin
    if net < 15: return
    cands = []
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or i in listed or i in busyp: continue
        if not pr.get("supplied") or pr.get("harsh"): continue
        if atwar and i in border: continue
        cands.append(((pr.get("y", 0) or 0) + (3 if pr.get("city") else 0), i))
    cands.sort(key=lambda c: -c[0])
    for _, i in cands[:12]:
        if n >= maxw or api.stock.get("steel", 0) < 30: break
        r = api.cmd("build P%d" % i)
        if r.startswith("ok"):
            api.count("build_new"); n += 1
        else:
            break

def _roads(api, m):
    if api.t < 200 or api.t % 48 != 42: return
    known = set(api.known or [])
    if "roads" not in known: return
    if api.stock.get("res", 0) < 2500 + _dneed(api, m): return
    rail = "railways" in known and api.stock.get("steel", 0) > 300 and api.stock.get("res", 0) > 6000
    kind = "rail" if rail else "road"
    cap = api.capital
    built = set()
    for a, b, lv in (api.links or []):
        if lv >= (2 if rail else 1):
            built.add((a, b)); built.add((b, a))
    fail = m.setdefault("rfail", {})
    tg = [d for d in (api.depots or {}) if d != cap]
    foe = _foe(m)
    fb = _foe_border(api, foe) if foe else []
    fbs = set(fb)
    tg += fb
    tg += sorted(p for p in (api.border or {}) if p not in fbs)
    if not tg: return
    i0 = m.get("road_i", 0)
    done = 0
    tries = 0
    most = 1 if _ageidx(api) == 0 and api.stock.get("res", 0) < 8000 + _dneed(api, m) else 4
    for k in range(len(tg)):
        if done >= most or tries >= 12: break
        p = tg[(i0 + k) % len(tg)]
        if (cap, p) in built: continue
        key = "%s%d" % (kind, p)
        if api.t - fail.get(key, -99999) < 6000: continue
        tries += 1
        r = api.cmd("%s P%d P%d" % (kind, cap, p))
        if r.startswith("ok"):
            done += 1; api.count("road_" + kind)
        else:
            fail[key] = api.t
    m["road_i"] = i0 + most
    if len(fail) > 3000:
        for kk in list(fail.keys())[:1000]: del fail[kk]

def _policies(api, m):
    if api.t % 24 != 12: return
    pe = api.people or {}
    pol = pe.get("policies") or {}
    cc = pe.get("can_choose") or {}
    want = [("family", "equality"), ("health", "public"), ("settle", "urban")]
    nu = max(1, len(api.units))
    lv = pe.get("levy") or {}
    lcap = lv.get("cap")
    cur = pol.get("service")
    spare = api.stock.get("res", 0) - _dneed(api, m)
    if lcap:
        # age of nations: the service policy caps the army; step up as the cap binds, never back down
        share = lv.get("share", 0) or 0
        if cur == "light" and share > 0.6 * lcap: want.append(("service", "standard"))
        elif cur == "standard" and share > 0.75 * lcap: want.append(("service", "mass"))
    elif _ageidx(api) >= 2 and api.mp < 3000 and spare > (2500 if cur == "mass" else 6000):
        # money lies idle for want of men: call up more of them
        want.append(("service", "mass"))
    elif api.mp < 4000 or _foe(m):
        want.append(("service", "standard"))
    elif not api.wars and api.mp > 8000 + 5 * nu:
        want.append(("service", "light"))
    rest = len(pe.get("restless") or [])
    if pol.get("rule") != "autonomy" and (_ageidx(api) >= 2 or rest >= 4):
        want.append(("rule", "autonomy"))
    known = set(api.known or [])
    for area, ch in want:
        if pol.get(area) == ch: continue
        if ch not in (cc.get(area) or []): continue
        if area == "settle" and "sanitation" not in known: continue
        r = api.cmd("policy %s %s" % (area, ch))
        if r.startswith("ok"): api.count("policy_" + area + "_" + ch)

def _levy_room(api):
    # how many more units the service policy allows; large when there is no cap yet
    pe = api.people or {}
    lv = pe.get("levy") or {}
    cap = lv.get("cap")
    if not cap: return 100000
    share = lv.get("share", 0) or 0
    ppl = pe.get("people", 0) or 0
    if ppl <= 0: return 100000
    intr = 0
    try: intr = int((api.budget or {}).get("in_training", 0) or 0)
    except Exception: intr = 0
    return int((cap - share) * ppl / 100.0) - intr

def _target(api, expanding):
    nb = len(api.border or {})
    ai = _ageidx(api)
    # the standing army is far larger than the thin fronts of the early ages need
    per = 60 if ai <= 1 else (120 if ai == 2 else 220)
    base = per * nb + 200
    if expanding: base += 100 if ai <= 1 else 400
    bank = api.stock.get("res", 0)
    base += int(max(0, min(bank / 300.0, api.mp / 30.0, 6000)))
    return max(60, min(MAXU, base))

def _rcity(api, m):
    # raise troops in the city nearest to the front we fight on
    foe = _foe(m)
    if not foe: return None
    c = _centre(api, _foe_border(api, foe))
    if not c: return None
    border = api.border or {}
    best = None
    for p in (api.cities or []):
        pr = api.provs.get(p) or {}
        if not pr.get("supplied"): continue
        d = _dist2(api, p, c) + (30 if p in border else 0)
        if best is None or d < best[0]: best = (d, p)
    return best[1] if best else None

def _recruit(api, m, neut):
    t = api.t
    if m.get("dep_save"): return
    room = _levy_room(api)
    if room <= 0:
        api.count("rec_levy_block"); return
    can = set(api.can_raise or [])
    dn = _dneed(api, m)
    ai = _ageidx(api)
    city = _rcity(api, m)
    at = " P%d" % city if city is not None else ""
    gm = m.get("gmil", 0) or 0
    if gm > 0 and "mil" in can and len(api.units) < MAXU + 3000:
        c = api.unit_costs.get("mil") or {}
        cr = max(1.0, float(c.get("res", 4) or 4))
        cm = max(1.0, float(c.get("mp", 5) or 5))
        n = int(min(gm, 500, room, (api.stock.get("res", 0) - 200 - dn) / cr, (api.mp - 50) / cm))
        k = 0
        if n >= 1:
            r = api.cmd("recruit mil %d%s" % (n, at))
            if not r.startswith("ok") and at: r = api.cmd("recruit mil %d" % n)
            if r.startswith("ok"): k = n
        m["gmil"] = gm - k
        room -= k
        if k: api.count("rec_garrison_mil", k)
    b = api.budget or {}
    gross = (b.get("income", 0) or 0) + _salein(api)
    uu = b.get("upkeep_units", 0) or 0
    net = _net(api)
    nu = len(api.units)
    border = api.border or {}
    floor = 20 + 6 * len(border)
    foe = _foe(m)
    expanding = (api.neutral_border or len(neut) > 0) and t < 20000 and _over(api) < GROW
    tgt = _target(api, expanding)
    if api.wars or foe: tgt = min(MAXU, int(tgt * (1.1 if ai <= 1 else 1.3)))
    tgt = min(MAXU + 1500, tgt + (m.get("ngar", 0) or 0))
    if nu >= tgt and nu >= floor:
        api.count("rec_target_block"); return
    bank = api.stock.get("res", 0)
    share = 0.36 if expanding else 0.26
    if ai >= 3: share = max(share, 0.34)
    if api.wars or foe: share += 0.12
    if dn > 0: share -= 0.06
    if ai <= 1 and bank > 1500 + dn: share = max(share, 0.45)
    if ai <= 2 and bank > 10000 + dn: share = max(share, 0.55)
    if bank > 100000 + dn: share = max(share, 0.60)
    if bank > 500000 + dn: share = 0.90
    if nu >= floor:
        if t > 48 and net <= max(2, 0.08 * gross) and bank < 50000:
            api.count("rec_net_block"); return
        if uu > share * gross: api.count("rec_upkeep_block"); return
    nrec = 0; nart = 0; nfight = 0
    for u in api.units:
        if u["type"] == "rec": nrec += 1
        elif u["type"] == "art": nart += 1; nfight += 1
        elif u["type"] != "mil" and u.get("dom", 0) == 0: nfight += 1
    armour_seen = m.get("armour", False)
    if not armour_seen:
        for e in api.enemy.values():
            ty = e.get("types") or {}
            if isinstance(ty, dict) and (ty.get("arm", 0) or ty.get("hvt", 0) or ty.get("mec", 0)):
                armour_seen = True; m["armour"] = True; break
    reserve = 30 + (600 if t > 200 else 0) + dn
    mpres = 20 + 0.05 * nu
    # men are short and money is not: guns give the most fire for each man called up
    guns = "art" in can and ai <= 2 and bank > 4000 + dn and api.mp < 3000
    if guns: mpres = 10
    built = 0
    cap = 12
    if ai >= 3 and bank > 4000 + dn: cap = 24
    if bank > 20000: cap = 40
    if bank > 200000: cap = 80
    cap = min(cap, room)
    steel = api.stock.get("steel", 0)
    reccap = 6 if ai == 0 else 16
    est = uu
    # a rich treasury buys the strongest machines first
    elite = [x for x in ("hvt", "arm", "rkt", "mec") if x in can] if bank > 40000 + dn else []
    while built < cap:
        if nu + built >= floor and (est > share * gross or nu + built >= tgt): break
        rc = m.get("rc", 0)
        typ = None
        if nrec < reccap and (api.unexplored or nrec < 6):
            typ = "rec"
        elif elite and rc % 5 != 4:
            pick = elite[(rc % 5) % len(elite)]
            for x in [pick] + elite:
                if api.stock.get("steel", 0) > 300 and _can_build(api, x, reserve, mpres):
                    typ = x; break
        if typ is None and guns and rc % 6 != 5 and nart < 0.40 * (nfight + 1):
            typ = "art"
        if typ is None:
            if expanding and not foe:
                typ = "cav" if rc % 4 != 3 else "inf"
                if "mot" in can and rc % 4 == 1: typ = "mot"
            else:
                k = rc % 10
                if armour_seen and k == 9 and "atg" in can: typ = "atg"
                elif k in (1, 4, 7) and "art" in can: typ = "art"
                elif k == 5 and "rkt" in can: typ = "rkt"
                elif k == 5 and "art" in can: typ = "art"
                elif k == 3 and "arm" in can and api.stock.get("oil", 0) > 100: typ = "arm"
                elif k == 8 and "grn" in can and steel > 80: typ = "grn"
                elif k == 6 and "mtn" in can: typ = "mtn"
                else: typ = "inf"
        if typ not in can: typ = "inf"
        if not _can_build(api, typ, reserve, mpres):
            if typ != "inf" and _can_build(api, "inf", reserve, mpres): typ = "inf"
            else: break
        r = api.cmd("recruit %s 1%s" % (typ, at))
        if not r.startswith("ok"):
            if not at: break
            at = ""
            r = api.cmd("recruit %s 1" % typ)
            if not r.startswith("ok"): break
        m["rc"] = m.get("rc", 0) + 1
        if typ == "rec": nrec += 1
        elif typ == "art": nart += 1; nfight += 1
        else: nfight += 1
        built += 1
        est += 0.1
        api.count("recruited")
        if typ == "art": api.count("rec_art")
        if typ in ("hvt", "arm", "mec", "rkt"): api.count("rec_elite")

def _ships(api, m):
    t = api.t
    if t % 24 != 0: return
    if "shp" not in set(api.can_raise or []): return
    if t - m.get("shp_t", -9999) < 72: return
    st = (api.budget or {}).get("sea_trade") or {}
    try: ports = int(st.get("ports", 0) or 0)
    except Exception: ports = 0
    coast = []
    for c in (api.cities or []):
        pr = api.provs.get(c) or {}
        if pr.get("coast") and pr.get("supplied"): coast.append(c)
    if not coast: return
    want = min(150, max(3, ports // 2 + 1))
    have = sum(1 for u in api.units if u["type"] == "shp")
    if have >= want: return
    if api.stock.get("res", 0) < 800 + _dneed(api, m) // 2: return
    k = 0
    while have + k < want and k < 8:
        if not _can_build(api, "shp", 300 + _dneed(api, m) // 2, 10): break
        c = coast[k % len(coast)]
        r = api.cmd("recruit shp 1 P%d" % c)
        if not r.startswith("ok"): break
        k += 1
    if k:
        m["shp_t"] = t
        api.count("rec_shp", k)

def _garrison(api, m, inatk):
    if api.t % 24 != 18 or api.t < 200: return
    cap = api.capital
    need = 0
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or i == cap: continue
        ig = pr.get("integ")
        un = pr.get("unrest") or 0
        if (ig is not None and ig < 0.9) or un > 0.12:
            gn = pr.get("garrison_need") or 1
            try: gn = int(gn)
            except Exception: gn = 1
            need += max(1, min(20, gn))
    G = min(9000, need)
    have = 0
    for u in api.units:
        if u.get("garrison"): have += 1
    m["ngar"] = have
    if have >= G:
        m["gmil"] = 0
        return
    api.count("garrison_short_days")
    border = api.border or {}
    foe = _foe(m)
    c = _centre(api, _foe_border(api, foe)) if foe else None
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison"): continue
        if u["id"] in inatk: continue
        if u["type"] not in ("mil", "inf", "cav", "mtn", "mot"): continue
        if not u.get("front") or u.get("expand"): continue
        # militia may leave the line; the fighting troops only from the rear
        if u.get("fighting") or (u["prov"] in border and (u["type"] != "mil" or not foe)): continue
        if u["state"] in ("assault", "moving", "preparing", "refitting", "routing", "shaken"): continue
        pri = (0 if u["type"] == "mil" else (1 if u["type"] == "cav" else 2),
               _dist2(api, u["prov"], c) if c else 0, u.get("xp", 0) or 0)
        cands.append((pri, u["id"]))
    cands.sort()
    want = min(G - have, 1500)
    ids = [i for _, i in cands[:want]]
    if ids:
        r = api.cmd("garrison " + _ids(ids))
        if r.startswith("ok"): api.count("garrisoned", len(ids))
    short = (G - have) - len(ids)
    m["gmil"] = max(0, short)

def _trim(api, m, inatk, neut):
    if api.t % 24 != 18 or api.t < 2000: return
    nu = len(api.units)
    expanding = bool(api.neutral_border or neut) and api.t < 20000 and _over(api) < GROW
    tgt = _target(api, expanding) + (m.get("ngar", 0) or 0)
    net = _net(api)
    bank = api.stock.get("res", 0)
    broke = net < 0 and bank < 100 - 15 * net
    if (api.wars or _foe(m)) and not (broke and bank < 0): return
    if broke:
        excess = min(300, max(nu - tgt, int(nu * 0.03)))
        api.count("trim_broke")
    else:
        if nu <= 1.5 * tgt: return
        excess = min(300, nu - int(1.2 * tgt))
    if excess <= 0: return
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison"): continue
        if u["id"] in inatk or u.get("fighting") or u["type"] == "rec": continue
        if u["state"] in ("assault", "moving", "preparing", "refitting"): continue
        pri = (0 if u["type"] == "mil" else 1, 0 if u.get("old") else 1, u.get("mark", 0) or 0,
               u.get("xp", 0) or 0, u["str"])
        cands.append((pri, u["id"]))
    cands.sort()
    ids = [i for _, i in cands[:excess]]
    if ids:
        r = api.cmd("disband " + _ids(ids))
        if r.startswith("ok"): api.count("disbanded", len(ids))

def _refit(api, m, inatk):
    res = api.stock.get("res", 0) - _dneed(api, m)
    if res < 250: return
    rc = api.refit_cost or {}
    border = api.border or {}
    war = m.get("war")
    left = (res - 150) * 0.7
    cands = []
    for u in api.units:
        if not u.get("old") or u.get("fighting") or u["id"] in inatk: continue
        if u["type"] not in ("art", "grn", "inf", "cav", "mtn", "arm", "mil", "mec", "atg", "rkt", "hvt", "mot"): continue
        if u.get("can_refit") is False: continue
        if u["state"] in ("routing", "shaken", "refitting", "moving", "assault", "preparing"): continue
        if war and u["prov"] in border and u.get("rdy", 0) < 85: continue
        cands.append((1 if u["type"] == "mil" else 0, u["id"], u["type"]))
    cands.sort()
    ids = []
    sp = {}
    for _, i, ty in cands[:2000]:
        c = rc.get(ty) or {}
        cost = c.get("res", 3.5) or 0
        if cost > left: break
        short = False
        for k in ("steel", "oil", "rare"):
            if (c.get(k, 0) or 0) + sp.get(k, 0) > api.stock.get(k, 0): short = True
        if short: continue
        for k in ("steel", "oil", "rare"): sp[k] = sp.get(k, 0) + (c.get(k, 0) or 0)
        left -= cost
        ids.append(i)
    if ids:
        r = api.cmd("refit " + _ids(ids))
        if r.startswith("ok"): api.count("refit_units", len(ids))
        else: api.count("refit_refused")

def _pact_live(pa):
    return bool(pa) and not pa.get("broken_by")

def _worth(api, k):
    if k == "res": return 1.0
    p = ((api.market or {}).get(k) or {}).get("sell_price", 0) or 0
    return max(1.5, p)

def _diplo(api, m):
    t = api.t
    met = list(api.met or [])
    pacts = api.pacts or {}
    foe = _foe(m)
    for o in api.offers_in or []:
        if o.get("kind") == "pact":
            if o.get("frm") == foe: api.cmd("reject %s" % o["id"])
            else: api.cmd("accept %s" % o["id"])
        elif o.get("kind") == "trade":
            yg = o.get("you_give") or {}
            tg = o.get("they_give") or {}
            ok = True
            give = 0.0
            for k, v in yg.items():
                if (isinstance(k, str) and k[:1] == "P") or k == "mp" or not isinstance(v, (int, float)):
                    ok = False; continue
                if k == "res":
                    if api.stock.get("res", 0) < v + 500 + _dneed(api, m): ok = False
                elif api.stock.get(k, 0) < v: ok = False
                give += v * _worth(api, k)
            get = sum(v * _worth(api, k) for k, v in tg.items() if isinstance(v, (int, float)) and k != "mp")
            if ok and get >= give * 1.05: api.cmd("accept %s" % o["id"])
            else: api.cmd("reject %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])
    if t % 24 == 6:
        outp = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "pact")
        for f in met:
            if f == foe or f in outp: continue
            pa = pacts.get(f)
            if _pact_live(pa) and pa.get("kind") != "truce":
                en = pa.get("ends")
                if en is None or en - t > 90: continue
            api.cmd("offer %s pact 192" % f)
    if t % 48 == 30 and met and _ageidx(api) >= 3:
        outt = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
        res = api.stock.get("res", 0)
        big = res > 100000
        for f in met:
            if f in outt or f == foe: continue
            if res > 8000 + _dneed(api, m):
                pay = 600
                if res > 50000: pay = 3000
                if res > 300000: pay = 15000
                if res > 1000000: pay = 40000
                if big:
                    lims = (("steel", 8000), ("rare", 3000), ("coal", 3000), ("oil", 3000))
                else:
                    lims = (("coal", 3000), ("steel", 800), ("oil", 800), ("rare", 500))
                for k, lm in lims:
                    if api.stock.get(k, 0) < lm:
                        amt = 100 if not big else 250
                        api.cmd("offer %s trade %d res for %d %s" % (f, pay, amt, k))
                        break
    gr = m.setdefault("greeted", [])
    for f in met:
        if f not in gr:
            gr.append(f)
            api.cmd("say %s Amazonia greets you and is open to fair trade." % f)

def _adjacency(api):
    own = api.owner_name or {}
    border = api.border or {}
    adj = {}
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            f = own.get(n)
            if f and f != api.me and api.provs.get(n, {}).get("owner") != "me":
                adj[f] = adj.get(f, 0) + 1
    sea = {}
    if api.transport_speed:
        for p in (api.overseas or {}):
            f = own.get(p)
            if f and f != api.me:
                sea[f] = sea.get(f, 0) + 1
    return adj, sea

def _pick_target(api, m, adj, sea):
    t = api.t
    if t - m.get("war_end", -9999) < 24: return None
    if api.stock.get("res", 0) < 400: return None
    pe = api.people or {}
    nprov = pe.get("provinces", 0) or 0
    if _over(api) > WARMAX or len(pe.get("restless") or []) > max(12, 0.15 * nprov):
        api.count("war_wait_over"); return None
    if _net(api) < 0 and api.stock.get("res", 0) < (4000 if _ageidx(api) <= 1 else 20000):
        api.count("war_wait_net"); return None
    own = api.owner_name or {}
    es = {}
    for p, e in api.enemy.items():
        f = own.get(p)
        if f: es[f] = es.get(f, 0) + (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
    total = 0.0
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] in ("rec", "mil") or u.get("garrison"): continue
        total += u["str"]
    stalled = m.get("stalled") or {}
    mine = total * 0.8
    best = None
    for f in set(list(adj.keys()) + list(sea.keys())):
        a = adj.get(f, 0); s = sea.get(f, 0)
        if a + s < 1: continue
        if t - stalled.get(f, -99999) < 4000: continue
        e = es.get(f, 0)
        if t < 9000 and f in ARMY_HINT: e = max(e, 100.0 * ARMY_HINT[f])
        pw = (api.powers or {}).get(f) or {}
        land = pw.get("land", 0) or 0
        mult = _tm_for(api, f)
        if a == 0 and mult < 2.0: continue
        if mine * mult < 1.25 * (e + 1): continue
        sc = (land + 5 * a + 2 * s) / (e + 50.0) * mult
        # armies of a faction seen only across water are mostly unknown: do not mistake that for weakness
        if a == 0: sc *= 0.3
        if best is None or sc > best[0]: best = (sc, f)
    if not best:
        api.count("war_no_target"); return None
    return best[1]

def _war(api, m, byprov):
    t = api.t
    if t < 1500: return
    adj, sea = _adjacency(api)
    war = m.get("war")
    if war:
        if t % 24 != 0: return
        a = adj.get(war, 0) + sea.get(war, 0)
        if a == 0:
            api.count("war_won_or_ended")
            m["war"] = None; m["war_end"] = t; return
        if _over(api) >= FULL:
            # we rule all we can: make peace before the realm grows too large to hold
            api.count("war_ended_full")
            m["war"] = None; m["war_end"] = t
            api.cmd("offer %s pact 192" % war)
            return
        # a war with no land front must show a landing soon, or give up its place
        patience = 900 if adj.get(war, 0) > 0 else 700
        if t - m.get("war_chk", t) >= patience:
            if m.get("war_prog", 0) == 0:
                api.count("war_stalled" if adj.get(war, 0) > 0 else "war_stalled_sea")
                m["war"] = None; m["war_end"] = t
                m.setdefault("stalled", {})[war] = t
                api.cmd("offer %s pact 192" % war)
                return
            m["war_chk"] = t; m["war_prog"] = 0
        return
    nx = m.get("next")
    if not nx:
        if t % 24 != 0: return
        f = _pick_target(api, m, adj, sea)
        if f:
            m["next"] = f; m["next_t"] = t; m["fwd"] = None
            api.count("target_chosen")
            api.count("target_" + f)
        return
    # getting ready: the pact runs out by itself while the army is refitted and gathers
    if adj.get(nx, 0) + sea.get(nx, 0) == 0:
        m["next"] = None; m["war_end"] = t; return
    wait = t - m.get("next_t", t)
    pa = (api.pacts or {}).get(nx)
    if _pact_live(pa):
        en = pa.get("ends")
        if (en is None or en - t > 400) and wait >= 96 and not m.get("broke_" + nx):
            api.cmd("break %s" % nx)
            m["broke_" + nx] = t
        return
    fb = set(_foe_border(api, nx))
    vs = set(m.get("vs") or [])
    n = 0; rdy = 0.0; tot = 0
    for u in api.units:
        if u["id"] not in vs: continue
        tot += 1
        if u["prov"] in fb:
            n += 1; rdy += u.get("rdy", 0) or 0
    massed = tot > 0 and n >= 0.45 * tot and rdy / max(1, n) >= 65
    if massed or wait >= 300 or adj.get(nx, 0) == 0:
        m["war"] = nx; m["next"] = None
        m["war_t"] = t; m["war_chk"] = t; m["war_prog"] = 0
        m["first_done"] = True
        api.count("war_started")
    else:
        api.count("war_massing")

def _tofront(api, m, ids):
    # fighting troops go back to the front against the foe, or to the common front when there is none
    if not ids: return
    foe = _foe(m)
    if foe:
        r = api.cmd("front %s vs %s" % (_ids(ids), foe))
        if r.startswith("ok"):
            s = set(m.get("vs") or []); s.update(ids)
            m["vs"] = list(s)
            return
        api.count("front_vs_refused")
    api.cmd("front " + _ids(ids))

def _mass(api, m, inatk, uby, neut):
    foe = _foe(m)
    vs = [i for i in (m.get("vs") or []) if i in uby]
    if not foe:
        if vs:
            ids = [i for i in vs if i not in inatk and not uby[i].get("garrison") and not uby[i].get("at_sea")]
            grow = (api.neutral_border or neut) and _over(api) < GROW
            half = [i for i in ids[::2] if uby[i]["type"] != "art"] if grow else []
            hs = set(half)
            rest = [i for i in ids if i not in hs]
            if half: api.cmd("expand " + _ids(half))
            if rest: api.cmd("front " + _ids(rest))
        m["vs"] = []
        return
    m["vs"] = vs
    # leave a day for the first refits before the march
    if not m.get("war") and api.t - m.get("next_t", 0) < 18: return
    if api.t % 12 != 0 and vs: return
    c = _centre(api, _foe_border(api, foe))
    if not c: return
    have = set(vs)
    cand = []; n_all = 0
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u["type"] in ("mil", "rec") or u.get("garrison"): continue
        n_all += 1
        if u["id"] in have or u["id"] in inatk or u.get("fighting"): continue
        if u["state"] in ("refitting", "assault", "routing", "shaken", "preparing"): continue
        # those who are taking free land go on doing so; guns belong at the battle front
        if u.get("expand") and u["type"] != "art": continue
        cand.append((_dist2(api, u["prov"], c) * (0.5 if u["type"] == "art" else 1.0), u["id"]))
    want = int((0.65 if _ageidx(api) <= 2 else 0.85) * n_all) - len(vs)
    if want <= 0 or not cand: return
    cand.sort()
    ids = [i for _, i in cand[:want]]
    _tofront(api, m, ids)
    api.count("massed", len(ids))

def _grab_empty(api, m, byprov, busy):
    war = m.get("war")
    if not war or api.t - m.get("war_t", 0) < 6: return
    if _over(api) >= FULL: return
    if _pact_live((api.pacts or {}).get(war)): return
    own = api.owner_name or {}
    border = api.border or {}
    sent = 0
    seen = set()
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            if n in seen or own.get(n) != war or n in api.enemy: continue
            if api.provs.get(n, {}).get("owner") == "me": continue
            here = [u for u in byprov.get(p, []) if u["id"] not in busy and u.get("dom", 0) == 0
                    and not u.get("garrison")
                    and u["type"] not in ("rec", "mil") and u["str"] >= 60 and not u["path"]
                    and u.get("rdy", 0) >= 35
                    and u["state"] not in ("routing", "shaken", "refitting")]
            if len(here) < 5: continue
            seen.add(n)
            # men on foot or horse go in first, guns stay behind them
            here.sort(key=lambda u: (1 if u["type"] == "art" else 0, -u["str"]))
            ids = [u["id"] for u in here[:4]]
            r = api.cmd("move %s P%d" % (_ids(ids), n))
            if r.startswith("ok"):
                busy.update(ids); sent += 1
                m["war_prog"] = m.get("war_prog", 0) + 1
                api.count("grab_empty")
            if sent >= 16: return

def _strikes(api, m):
    if not api.missiles: return
    st = api.stock
    dn = _dneed(api, m)
    n = int(min(20, (st.get("res", 0) - 10000 - dn) / 260.0, (st.get("oil", 0) - 200) / 40.0,
                (st.get("rare", 0) - 20) / 12.0))
    if n < 1: return
    own = api.owner_name or {}
    pacts = api.pacts or {}
    war = m.get("war")
    atks = m.get("atk", {})
    seaops = m.get("sea", {})
    cands = []
    for p, e in api.enemy.items():
        ow = own.get(p)
        if not ow or ow == api.me or _pact_live(pacts.get(ow)): continue
        a = str(p) in atks or str(p) in seaops
        if not a and ow != war: continue
        pr = api.provs.get(p) or {}
        s = e.get("str", 0) or 0
        if s < (200 if a else 600): continue
        if not a:
            near = False
            for q in pr.get("nbrs", []):
                if api.provs.get(q, {}).get("owner") == "me": near = True; break
            if not near: continue
        v = s * (0.5 ** (pr.get("fort", 0) or 0)) * (3.0 if a else 1.0)
        cands.append((v, p))
    cands.sort(key=lambda c: -c[0])
    for v, p in cands[:n]:
        r = api.cmd("strike P%d" % p)
        if r.startswith("ok"): api.count("strike")
        else:
            api.count("strike_refused")
            break

TDF = {"m": 2.0, "h": 1.5, "f": 1.25}

def _eff_def(pr, d_str, art_share):
    ter = pr.get("terrain", "plain") or "plain"
    tdf = TDF.get(ter[0], 1.0)
    fort = pr.get("fort", 0) or 0
    fort_eff = fort * (1 - 0.6 * art_share)
    return tdf, fort, d_str * tdf * (1 + 0.25 * fort_eff) * (1.25 if pr.get("city") else 1.0)

def _tm_for(api, ow):
    pw = (api.powers or {}).get(ow) or {}
    if (pw.get("land", 0) or 0) >= 800: return 1.0
    return TMULT[_ageidx(api)]

def _attacks(api, m, byprov, uby, busy):
    atks = m.setdefault("atk", {})
    t = api.t
    provs = api.provs
    pacts = api.pacts or {}
    own = api.owner_name or {}
    for tg, a in list(atks.items()):
        tgi = int(tg)
        pr = provs.get(tgi)
        ids = [i for i in a["ids"] if i in uby]
        took = pr and pr.get("owner") == "me"
        if took: m["war_prog"] = m.get("war_prog", 0) + 1; api.count("assault_won")
        done = took or len(ids) < 3 or _pact_live(pacts.get(own.get(tgi)))
        if a.get("launch") is not None:
            el = t - a["launch"]
            if el > 96: done = True; api.count("assault_timeout")
            elif el >= 18 and not took:
                avs = sum(uby[i]["str"] for i in ids) / max(1, len(ids))
                avr = sum(uby[i].get("rdy", 0) for i in ids) / max(1, len(ids))
                if avs < 40 or avr < 8: done = True; api.count("assault_spent")
        elif t - a["start"] > 120: done = True
        if done:
            _tofront(api, m, ids)
            del atks[tg]; continue
        busy.update(ids)
        if a.get("launch") is None:
            pool = [uby[i] for i in ids]
            n = float(len(pool))
            avgb = sum(u.get("bonus", 0) or 0 for u in pool) / n
            avgr = sum(u.get("rdy", 0) for u in pool) / n
            ready = (avgb >= 45 and avgr >= 70) or (t - a["start"] >= 90 and avgr >= 50 and avgb >= 30)
            if not ready: continue
            e = api.enemy.get(tgi)
            ok = True
            if e and pr:
                art = sum(1 for u in pool if u["type"] in ("art", "rkt")) / n
                d = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
                _, fort, ed = _eff_def(pr, d, art)
                a_str = sum(u["str"] * (0.4 + 0.6 * u["rdy"] / 100.0) for u in pool)
                a_str *= (1 + avgb / 100.0) * _tm_for(api, own.get(tgi))
                if a_str < 1.7 * (ed + 1): ok = False
            if ok:
                api.cmd("move %s P%d" % (_ids(ids), tgi))
                a["launch"] = t
                api.count("assault_launched")
            else:
                api.count("assault_called_off")
                _tofront(api, m, ids)
                del atks[tg]
    # no new conquests when the realm is as large as it can be ruled
    if _over(api) >= FULL: return
    maxa = min(40, 4 + len(api.units) // 200)
    if len(atks) >= maxa: return
    mdl = api.model or {}
    cands = []
    caps = set(api.enemy_capitals.values()) if api.enemy_capitals else set()
    war = m.get("war")
    wars = set(api.wars or [])
    for p, e in api.enemy.items():
        pr = provs.get(p)
        if not pr or str(p) in atks: continue
        ow = own.get(p)
        if ow is None or ow == api.me or _pact_live(pacts.get(ow)): continue
        tm = _tm_for(api, ow)
        # one enemy at a time: no chance fights with others while a pact is being renewed
        if ow != war and ow not in wars and tm < 2.0: continue
        fort = pr.get("fort", 0) or 0
        adj = [n for n in pr.get("nbrs", []) if provs.get(n, {}).get("owner") == "me"]
        if not adj: continue
        ranked = []; dirs = 0; elev_pen = 0
        for n in adj:
            here = byprov.get(n, [])
            # only men with supplies in hand attack: with empty stores they fight at half power
            us = [u for u in here if u["id"] not in busy and u["type"] not in ("rec", "mil")
                  and u.get("dom", 0) == 0 and not u.get("garrison") and not u.get("dry")
                  and u["str"] >= 60 and u.get("rdy", 0) >= 45 and u.get("mor", 70) >= 35
                  and u["state"] not in ("routing", "shaken", "refitting")]
            if not us: continue
            us.sort(key=lambda u: -u["str"])
            # militia left behind can keep the province; otherwise a few of the others do
            nmil = sum(1 for u in here if u["type"] == "mil")
            keep = 0 if nmil >= 3 else max(1, len(us) // 8)
            take = us[keep:keep + 150]
            if take:
                dirs += 1
                elev_pen += max(0, (pr.get("elev", 0) or 0) - (provs.get(n, {}).get("elev", 0) or 0))
            for k, u in enumerate(take): ranked.append((k, u["id"], u))
        if len(ranked) < 6: continue
        ranked.sort(key=lambda r: (r[0], r[1]))
        pool = [r[2] for r in ranked]
        d_str = e.get("str", 0) or 0
        if not e.get("exact"): d_str *= 1.3
        art = sum(1 for u in pool if u["type"] in ("art", "rkt")) / float(len(pool))
        if fort >= 3 and art < 0.15 and tm < 1.5: continue
        tdf, fort, ed = _eff_def(pr, d_str, art)
        pen = 0.9 ** (elev_pen / float(dirs)) if dirs else 1.0
        # take as many as give a crushing superiority, and leave the rest for other targets
        a_eff = 0.0; cut = []
        for u in pool:
            cut.append(u)
            a_eff += u["str"] * (0.4 + 0.6 * u["rdy"] / 100.0) * 1.45 * tm * pen
            if len(cut) >= 10 and a_eff >= 4.5 * (ed + 1): break
        pool = cut
        if a_eff < 2.0 * (ed + 1): continue
        score = 0.6
        if mdl.get("w"):
            heavy = sum(1 for u in pool if u["type"] in ("art", "eng", "arm")) / float(len(pool))
            a_str = sum(u["str"] for u in pool) * tm
            x = [math.log((a_str + 1) / (d_str + 1)), tdf, fort, 1 if pr.get("city") else 0,
                 0.45, 0.7, heavy, dirs]
            z = mdl["b"]
            for i in range(len(x)):
                z += mdl["w"][i] * (x[i] - mdl["mean"][i]) / (mdl["std"][i] or 1)
            score = _sig(z)
            if score < 0.40: continue
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + (pr.get("steel", 0) or 0) \
              + (pr.get("oil", 0) or 0) + (pr.get("rare", 0) or 0)
        if p in caps: val += 50
        if p in (api.enemy_depots or {}): val += 30
        if ow == war: val += 20
        # work towards the enemy's seat: the realm falls with its last depot
        near = 0.0
        for cp in caps:
            if own.get(cp) == ow and cp in provs:
                cpr = provs[cp]
                near = -0.01 * math.sqrt(_dist2(api, p, (cpr.get("x", 0) or 0, cpr.get("y0", 0) or 0)))
        cands.append((score + 0.02 * val + 0.12 * dirs + near, p, pool))
    cands.sort(key=lambda c: -c[0])
    for sc, p, pool in cands:
        if len(atks) >= maxa: break
        ids = [u["id"] for u in pool if u["id"] not in busy]
        # units already promised to a better target: look again next time with what is left
        if len(ids) < 6 or len(ids) < 0.7 * len(pool): continue
        r = api.cmd("prepare %s P%d" % (_ids(ids), p))
        if r.startswith("ok"):
            atks[str(p)] = {"ids": ids, "start": api.t, "launch": None}
            busy.update(ids)
            api.count("assault_prepared")
        else:
            api.count("prepare_refused")

def _sea_ops(api, m, byprov, uby, busy):
    t = api.t
    if t < 3000 or not api.transport_speed: return
    ops = m.setdefault("sea", {})
    provs = api.provs
    pacts = api.pacts or {}
    own = api.owner_name or {}
    for tg, o in list(ops.items()):
        tgi = int(tg)
        pr = provs.get(tgi) or {}
        ids = [i for i in o["ids"] if i in uby]
        done = pr.get("owner") == "me" or len(ids) < 3 or t - o["t"] > 420
        ow = own.get(tgi)
        if ow and _pact_live(pacts.get(ow)): done = True
        if pr.get("owner") == "me":
            api.count("sea_won"); m["war_prog"] = m.get("war_prog", 0) + (0 if o.get("neu") else 1)
        if not done:
            ph = o["ph"]
            if ph == "gather":
                arr = [i for i in ids if uby[i]["prov"] == o["st"] and not uby[i]["path"]]
                if len(arr) >= 0.8 * len(ids) or (t - o["t"] > 160 and len(arr) >= max(6, 0.5 * len(ids))):
                    if o.get("neu"):
                        r = api.cmd("move %s P%d" % (_ids(arr), tgi))
                    else:
                        r = api.cmd("prepare %s P%d" % (_ids(arr), tgi))
                    if r.startswith("ok"):
                        sarr = set(arr)
                        rest = [i for i in ids if i not in sarr]
                        if rest: api.cmd("front " + _ids(rest))
                        o["ids"] = arr; ids = arr
                        o["ph"] = "go" if o.get("neu") else "prep"; o["pt"] = t
                        api.count("sea_staged")
                    else:
                        done = True; api.count("sea_prep_fail")
                elif t - o["t"] > 240:
                    done = True
            elif ph == "prep":
                avgb = sum(uby[i].get("bonus", 0) or 0 for i in ids) / float(len(ids))
                if avgb >= 40 or t - o["pt"] >= 60:
                    api.cmd("move %s P%d" % (_ids(ids), tgi))
                    o["ph"] = "go"; o["pt"] = t
                    api.count("sea_launched")
            else:
                if t - o["pt"] > 150: done = True
        if done:
            if ids: api.cmd("front " + _ids(ids))
            del ops[tg]; continue
        busy.update(ids)
    late = _ageidx(api) >= 4
    maxops = 16 if late else 5
    if t % 24 != 12 or len(ops) >= maxops: return
    over = _over(api)
    if over >= FULL: return
    ov = api.overseas or {}
    if not ov: return
    sea = api.sea or {}
    war = m.get("war")
    # land held in the old world brings its diseases home: stay near our own coasts until they are here anyway
    plague = bool((api.people or {}).get("plague"))
    zmap = {}
    for i, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        for z in pr.get("coast") or []:
            zmap.setdefault(z, []).append(i)
    if not zmap: return
    cands = []
    for p in ov:
        if str(p) in ops or str(p) in m.get("atk", {}): continue
        far = ov[p]
        if not plague and isinstance(far, (int, float)) and far > 3: continue
        pr = provs.get(p)
        if not pr: continue
        ow = own.get(p)
        neu = False
        if ow:
            if ow == api.me or _pact_live(pacts.get(ow)): continue
            tm = _tm_for(api, ow)
            if tm < 2.0 and ow != war: continue
            e = api.enemy.get(p)
            d = ((e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)) if e else 150.0
        elif pr.get("owner") == "neutral":
            if pr.get("harsh") or over >= GROW: continue
            neu = True; tm = TMULT[_ageidx(api)]
            d = float(pr.get("locals", 2) or 2)
            if d < 10: d *= 100.0
        else:
            continue
        st = None
        for z in pr.get("coast") or []:
            zs = sea.get(z) or {}
            if zs.get("closed"): continue
            for c in zmap.get(z, []):
                sc = len(byprov.get(c, []))
                if st is None or sc > st[0]: st = (sc, c)
        if st is None: continue
        _, _, ed = _eff_def(pr, d, 0.1)
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + (40 if ow == war and ow else 0) \
              + (5 if ow else 0) - ed / 200.0
        if p in (api.enemy_depots or {}): val += 30
        n = int(3.0 * ed / (60.0 * tm * 0.7)) + 6
        top = 160 if late else 80
        if n > 2 * top: continue
        n = max(8, min(top, n))
        cands.append((val, p, st[1], n, neu))
    if not cands: return
    cands.sort(key=lambda c: -c[0])
    border = api.border or {}
    pool = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea") and u["id"] not in busy
            and u["type"] not in ("rec", "mil") and u.get("front") and not u.get("expand")
            and not u.get("garrison")
            and u["str"] >= 70 and u.get("rdy", 0) >= 40 and u["prov"] not in border
            and u["state"] not in ("routing", "shaken", "refitting", "assault", "moving")]
    if len(pool) < 10: return
    used = set()
    tried = 0
    for val, p, stg, n, neu in cands:
        if len(ops) >= maxops or tried >= 20: break
        av = [u for u in pool if u["id"] not in used]
        if len(av) < 8: break
        if len(av) < n: continue
        tried += 1
        sp = provs.get(stg) or {}
        c = (sp.get("x", 0) or 0, sp.get("y0", 0) or 0)
        av.sort(key=lambda u: _dist2(api, u["prov"], c))
        ids = [u["id"] for u in av[:n]]
        r = api.cmd("move %s P%d" % (_ids(ids), stg))
        if r.startswith("ok"):
            used.update(ids); busy.update(ids)
            ops[str(p)] = {"ids": ids, "st": stg, "ph": "gather", "t": t, "neu": neu}
            api.count("sea_op" if neu else "sea_op_enemy")

def _far_targets(api, neut, k):
    cap = api.provs.get(api.capital) or {}
    cx = cap.get("x", 0) or 0; cy = cap.get("y0", 0) or 0
    nb = set(api.neutral_border or [])
    sc = []
    for i in neut:
        pr = api.provs.get(i)
        if not pr: continue
        adj = False
        for n in pr.get("nbrs", []):
            if n in nb: adj = True; break
        v = (pr.get("y", 0) or 0) + 2 * (1 if pr.get("city") else 0) + (pr.get("mp", 0) or 0) * 0.3
        v += 0.5 * ((pr.get("steel", 0) or 0) + (pr.get("oil", 0) or 0) + (pr.get("rare", 0) or 0)
                    + (pr.get("coal", 0) or 0) + (pr.get("rubber", 0) or 0))
        d = math.sqrt(((pr.get("x", 0) or 0) - cx) ** 2 + ((pr.get("y0", 0) or 0) - cy) ** 2)
        sc.append((v - 0.004 * d + (0 if adj else 0.5), i))
    sc.sort(key=lambda s: -s[0])
    return [i for _, i in sc[:k]]

def tick(api):
    m = api.mem
    byprov = {}; uby = {}
    for u in api.units:
        byprov.setdefault(u["prov"], []).append(u); uby[u["id"]] = u
    try:
        _market(api, m)
    except Exception:
        api.count("mkt_err")
    try:
        _war(api, m, byprov)
    except Exception:
        api.count("war_err")
    try:
        _diplo(api, m)
    except Exception:
        api.count("diplo_err")
    try:
        _research(api, m)
    except Exception:
        api.count("res_err")
    try:
        _policies(api, m)
    except Exception:
        api.count("pol_err")
    try:
        _depots(api, m)
    except Exception:
        m["dep_save"] = False
        api.count("dep_err")
    inatk = set()
    for a in m.get("atk", {}).values(): inatk.update(a["ids"])
    for a in m.get("sea", {}).values(): inatk.update(a["ids"])
    # better weapons for the men we have come before new men
    try:
        _refit(api, m, inatk)
    except Exception:
        api.count("refit_err")
    try:
        if not m.get("dep_save"): _economy(api, m)
    except Exception:
        api.count("eco_err")
    try:
        _roads(api, m)
    except Exception:
        api.count("road_err")
    neut = _neutrals(api, m)
    try:
        if not m.get("dep_save"): _ships(api, m)
    except Exception:
        api.count("shp_err")
    try:
        _recruit(api, m, neut)
    except Exception:
        api.count("rec_err")
    try:
        _garrison(api, m, inatk)
    except Exception:
        api.count("gar_err")
    try:
        _trim(api, m, inatk, neut)
    except Exception:
        api.count("trim_err")
    try:
        _mass(api, m, inatk, uby, neut)
    except Exception:
        api.count("mass_err")
    foe = _foe(m)
    over = _over(api)
    expanding = bool(api.neutral_border or neut) and over < GROW
    exp_ids = []; front_ids = []; foe_ids = []; explore_ids = []
    any_front = None
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("front") and not u.get("expand") and any_front is None and u["type"] == "mil": any_front = u["id"]
        if u["id"] in inatk: continue
        if u.get("expand") and over >= GROW + 0.02 and not u.get("fighting"):
            # more free land would only weigh on the rest: call the settlers' escorts back to the line
            if foe and u["type"] != "mil": foe_ids.append(u["id"])
            else: front_ids.append(u["id"])
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u["path"] or u.get("plan", -1) not in (-1, None): continue
        if u["state"] == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: explore_ids.append(u["id"])
            continue
        if foe and u["type"] != "mil":
            foe_ids.append(u["id"])
        elif expanding and u["type"] in ("cav", "inf", "mot", "mtn"):
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if explore_ids: api.cmd("explore " + _ids(explore_ids))
    if foe_ids: _tofront(api, m, foe_ids)
    if exp_ids:
        if neut and len(exp_ids) >= 3:
            tg = _far_targets(api, neut, max(1, len(exp_ids) // 4))
            j = 0
            for p in tg:
                grp = exp_ids[j:j + 2]
                if len(grp) < 2: break
                r = api.cmd("expand %s P%d" % (_ids(grp), p))
                if r.startswith("ok"): j += 2
            exp_ids = exp_ids[j:]
        if exp_ids: api.cmd("expand " + _ids(exp_ids))
    fmax = 70 if (foe or api.wars) else 30
    if _ageidx(api) >= 4: fmax = 110 if (foe or api.wars) else 80
    if front_ids:
        r = api.cmd("front %s max%d" % (_ids(front_ids), fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    elif m.get("fmax") != fmax and any_front is not None:
        r = api.cmd("front %d max%d" % (any_front, fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    busy = set(inatk)
    if api.enemy or m.get("atk"):
        try:
            _attacks(api, m, byprov, uby, busy)
        except Exception:
            api.count("atk_err")
    try:
        _sea_ops(api, m, byprov, uby, busy)
    except Exception:
        api.count("sea_err")
    try:
        _strikes(api, m)
    except Exception:
        api.count("strike_err")
    try:
        _grab_empty(api, m, byprov, busy)
    except Exception:
        api.count("grab_err")
```
