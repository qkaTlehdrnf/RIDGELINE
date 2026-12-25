Germania has roughly nine times my units, and my defence trades far better than my attacks on it do (one lost assault cost it 2058 strength for 727). So I drop the plan of a western offensive. Changes:
- Factions with over twice my strength are never chosen as victims. They get pact offers and an occasional letter, and at most three prepared assaults at once, needing extra superiority except when retaking lost land.
- No lone units are sent into their land, except to retake lost provinces.
- Manpower is the limit, so guns (4 men each) rise to 35% of the army, even under threat.
- Idle money goes into development of thinly peopled land, and into higher offers for men.
- Refits at the front go in batches, so the coming pikemen model does not drain readiness everywhere at once.
- Trebuchets are researched sooner.

```python
def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0

TDM = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
OILK = ("mot", "arm", "mec", "hvt", "rkt")
END = 57600
GOODS = ("steel", "oil", "rare", "coal", "rubber")
OVER_MAX = 0.6
# attacks may go on a little further than free expansion; at 1.0 a realm breaks up
OVER_ATT = 0.85
# share of guns in the army while men are the limit
GUN_SHARE = 0.35

# what is left to spend in this call: api.res / api.mp / api.stock are a snapshot
PUR = {}

def _purse(api):
    PUR.clear()
    PUR["res"] = _f(api.res)
    PUR["mp"] = _f(api.mp)
    for k in GOODS:
        PUR[k] = _f((api.stock or {}).get(k, 0))

def _pay(cost, n=1):
    for k, v in (cost or {}).items():
        if k in PUR:
            PUR[k] -= _f(v) * n

def _afford(cost, reserve):
    if not cost: return False
    for k, v in cost.items():
        if k == 'res':
            if PUR["res"] - _f(v) < reserve: return False
        elif k in GOODS:
            if PUR[k] < _f(v): return False
    return True

PRI = ["farming", "conscription", "logistics", "inf.protection", "inf.weapons", "industry",
       "medicine", "art.weapons", "staffwork", "mining", "drill", "discipline",
       "fieldworks", "art.protection", "cav.weapons", "drilling", "refining",
       "cav.protection", "inf.mobility", "cav.mobility", "arm.weapons", "mec.weapons",
       "rkt.weapons", "hvt.weapons", "grn.weapons", "grn.protection", "mec.protection",
       "arm.protection", "hvt.protection", "art.mobility"]

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
ADMIN_BASE = [80, 110, 150, 210, 290, 380, 480]

DVAL = {
    "roads": 5, "irrigation": 4, "iron_working": 4, "horse_riding": 3, "siege_engines": 2.5,
    "galleys": 2.5, "masonry": 2.5,
    "crop_rotation": 6, "pikes_crossbows": 5.5, "trebuchet": 5.5, "sailing": 3, "stirrup": 2.5,
    "castles": 3.5, "hillmen": 1.5,
    "banking": 6, "gunpowder": 5.5, "matchlock": 5.5, "navigation": 4, "grenadiers": 2,
    "dragoons": 2, "ships_of_the_line": 1.5,
    "steam_power": 7, "rifling": 6, "steel_guns": 5, "railways": 4, "sanitation": 3,
    "vaccination": 3, "public_schooling": 3.5, "field_engineering": 2, "ironclads": 1,
    "machine_guns": 6, "heavy_artillery": 5, "combustion": 5, "fertiliser": 5, "tanks": 4,
    "anti_tank_guns": 2.5, "flight": 2, "bombers": 1, "dreadnoughts": 0.8, "submarines": 0.5,
    "assault_rifles": 6, "rocket_artillery": 5, "mechanisation": 5, "heavy_armour": 4,
    "antibiotics": 4, "green_revolution": 4, "jet_engines": 2, "carriers": 0.5, "contraception": 0.3,
    "composite_armour": 5, "rocketry": 4, "guided_weapons": 3, "satellites": 2, "ballistic_missiles": 2,
}

def _age_ix(a):
    if a in AGES: return AGES.index(a)
    try:
        return max(0, min(6, int(a)))
    except Exception:
        return 0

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

def _danger(api, m):
    return _threat(api) > 1.0 or bool(m.get("falling"))

def _giants(api, m):
    # factions whose known army is far beyond ours: hold against them, do not hunt them
    on = api.owner_name or {}
    mine = 1.0
    for u in api.units:
        if u.get("dom", 0) == 0: mine += _f(u.get("str", 0))
    sid = {}
    for p, e in api.enemy.items():
        f = on.get(p)
        if f and f != api.me:
            sid[f] = sid.get(f, 0.0) + _f((e or {}).get("str", 0))
    old = m.get("giants") or {}
    t = api.t
    out = {}
    for f, s in sid.items():
        if s > 2.0 * mine: out[f] = t
    # sight comes and goes: remember a giant for a while
    for f, t0 in old.items():
        if f not in out and t - t0 < 720: out[f] = t0
    m["giants"] = out

def _men_short(api):
    # money is there, men are not
    if api.t <= 600: return False
    return (PUR["mp"] < 300 and PUR["res"] > 3000) or (PUR["mp"] < 1000 and PUR["res"] > 8000)

def _oil_ok(api):
    fuel = _f(getattr(api, "fuel_per_day", 0))
    oin = _f((getattr(api, "income_by", None) or {}).get("oil", 0))
    st = api.stock.get("oil", 0)
    if oin < 0:
        left = max(1.0, (END - api.t) / 24.0)
        return st + oin * min(left, 300.0) > 40 * max(fuel, 5.0)
    return st > 40 * max(fuel, 5.0)

def _research(api, m):
    if api.discovery: m["save"] = 0
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    n = len(api.research)
    tree = getattr(api, "tree", None) or {}
    reserve = 100 if api.t < 300 else 300
    dbusy = sum(1 for r in api.research if r[0] in tree)
    if dbusy == 0:
        m["save"] = 0
        top = 0
        opens = []
        for d, td in tree.items():
            if td.get("status") != "open" or d in busy: continue
            if _f(td.get("gate", 0)) > 0: continue
            a = _age_ix(td.get("age"))
            if a > top: top = a
            opens.append((d, td, a))
        scored = []
        for d, td, a in opens:
            v = _f(DVAL.get(d, 1.0))
            v *= 3.0 if a == top else (1.5 if a == top - 1 else 0.7)
            h = max(0.0, _f(td.get("hours", 500)))
            scored.append((v / (h + 80.0) ** 0.8, d, td))
        scored.sort(key=lambda s: -s[0])
        waiting = False
        for sc, d, td in scored:
            need = _f(td.get("res_now", 0)) or _f((td.get("cost") or {}).get("res", 9999))
            if PUR["res"] - need < reserve:
                if not waiting:
                    waiting = True
                    m["save"] = need + reserve
                    api.count("disc_wait")
                if api.t < 3000: break
                continue
            r = api.cmd("research " + d)
            if r.startswith("ok"):
                PUR["res"] -= need
                n += 1; dbusy += 1; busy.add(d)
                m["save"] = 0
                api.count("discover")
                break
    if n >= 2: return
    if n == 0 and dbusy == 0 and api.t < 200: return
    save = _f(m.get("save", 0))
    for line in PRI:
        if n >= 2: break
        if line in busy: continue
        tl = api.tech.get(line)
        if not tl or tl.get("status") != "open": continue
        floor = reserve + 250
        if save and line != "farming": floor = max(floor, save)
        cost = tl.get("cost")
        if _afford(cost, floor):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                _pay(cost)
                n += 1
                api.count("research")

def _pick_victim(api, m):
    t = api.t
    if t < 900: return
    if "last_take" not in m: m["last_take"] = t
    fr = getattr(api, "fronts", None) or {}
    giants = m.get("giants") or {}
    # one land war at a time: while one is on, pact partners are left alone
    at_war = any((d or {}).get("relation") == "war" for d in fr.values())
    cur = m.get("victim")
    if cur and cur in giants:
        m["victim"] = None
        cur = None
        api.count("victim_giant")
    if cur and at_war and cur in api.pacts:
        m["victim"] = None
        cur = None
        api.count("victim_keep_pact")
    if t - m.get("vic_t", -9999) < 300: return
    m["vic_t"] = t
    over = _f((api.people or {}).get("over", 0))
    if _threat(api) > 0.8 or m.get("falling") or m.get("tired") or over > OVER_ATT:
        if m.get("victim"): api.count("victim_drop_threat")
        m["victim"] = None
        return
    odds = 1.25 if t > END - 7000 else 1.0
    on = api.owner_name or {}
    adj = {}
    for p in api.border:
        pr = api.provs.get(p)
        if not pr: continue
        for n in pr.get("nbrs", []):
            f = on.get(n)
            if f and f != api.me:
                adj[f] = adj.get(f, 0) + 1
    ban = m.setdefault("vban", {})
    stale = t - m.get("last_take", t) >= 900
    if cur and adj.get(cur, 0) >= 2 and not stale:
        fd = fr.get(cur) or {}
        if _f(fd.get("seen_str", 0)) <= odds * _f(fd.get("str", 0)) + 1:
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
        if c < 2 or f in giants: continue
        if t - _f(ban.get(f, -99999)) < 2400: continue
        rem = 0.0
        pc = api.pacts.get(f)
        if pc:
            if at_war: continue
            en = pc.get("ends")
            if en is None:
                api.count("victim_skip_endless")
                continue
            rem = max(0.0, _f(en) - t)
            if rem > 1500 or t + rem > END - 300: continue
        fd = fr.get(f) or {}
        ours = _f(fd.get("str", 0)); seen = _f(fd.get("seen_str", 0))
        if ours > 0:
            if seen > odds * ours: continue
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

GOOD = ("steel", "coal", "rubber", "rare", "oil")

def _fair(api, o):
    tg = o.get("they_give") or {}
    yg = o.get("you_give") or {}
    for k in yg:
        if k != "res": return False
    for k in tg:
        if str(k).startswith("P"): return False
    worth = 3.0 * sum(_f(v) for k, v in tg.items() if k in GOOD)
    # men are worth far more than goods when the pool is empty and the bank is not
    worth += (50.0 if _men_short(api) else 3.0) * _f(tg.get("mp", 0))
    worth += _f(tg.get("res", 0))
    if worth <= 0: return False
    return sum(_f(v) for v in yg.values()) <= worth

def _diplo(api, m):
    vic = m.get("victim")
    thr = _threat(api)
    try:
        for o in api.offers_in:
            k = o.get("kind")
            if k in ("pact", "alliance") and (o.get("frm") != vic or thr > 0.8 or m.get("falling")):
                api.cmd("accept %s" % o["id"])
            elif k in ("trade", "supply") and _fair(api, o):
                give = _f((o.get("you_give") or {}).get("res", 0))
                if PUR["res"] - give * (10 if k == "supply" else 1) >= 500:
                    r = api.cmd("accept %s" % o["id"])
                    if r.startswith("ok"):
                        PUR["res"] -= give
                        api.count("trade_in")
                else:
                    api.cmd("reject %s" % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
    except Exception:
        api.count("err_offers")
    # pacts are never broken: the victim's pact just lapses
    if api.t - m.get("dip_t", -999) < 24: return
    m["dip_t"] = api.t
    out = set(); out_trade = set()
    try:
        for o in api.offers_out:
            if o.get("kind") in ("pact", "alliance"): out.add(o.get("to"))
            else: out_trade.add(o.get("to"))
    except Exception:
        pass
    wars = set(getattr(api, "wars", None) or [])
    fr = getattr(api, "fronts", None) or {}
    giants = m.get("giants") or {}
    # enemies first, then neighbours, then the rest
    order = sorted(api.met, key=lambda f: (0 if (f in wars or f in giants) else (1 if f in fr else 2)))
    k = 0
    for f in order:
        if f == vic and thr <= 0.8 and not m.get("falling"): continue
        pc = api.pacts.get(f)
        if pc:
            en = pc.get("ends")
            if en is None or _f(en) - api.t > 90: continue
        elif f in giants:
            lt = m.setdefault("letters", {})
            if api.t - lt.get(f, -9999) >= 360:
                lt[f] = api.t
                r = api.cmd("say %s Siberia seeks peace on our common border. Our forts are costly to storm and we want none of your land. Accept our pact and we will offer to renew it before it runs out." % f)
                if r.startswith("ok"): api.count("peace_letter")
        if f in out: continue
        api.cmd("offer %s pact 720" % f)
        k += 1
        if k >= 12: break
    # idle money for men
    if _men_short(api) and PUR["res"] > 7000 and api.t - m.get("men_t", -9999) >= 72:
        m["men_t"] = api.t
        rnd = m.get("men_n", 0); m["men_n"] = rnd + 1
        # small and large lots in turn: some partners can spare only a few men
        price = 40 if PUR["res"] > 10000 else 20
        n = int(min(400, PUR["res"] / (4.0 * price)))
        if rnd % 2: n = max(15, n // 4)
        partners = [f for f in api.met if f in api.pacts and f not in out_trade]
        if partners:
            s = (rnd * 4) % len(partners)
            left = PUR["res"] - 3000
            for f in (partners[s:] + partners[:s])[:4]:
                if left < n * price: break
                r = api.cmd("offer %s trade %d res for %d mp" % (f, n * price, n))
                if r.startswith("ok"):
                    left -= n * price
                    api.count("men_offer")

def _market(api, m):
    if api.t - m.get("mk_t", -999) < 24: return
    m["mk_t"] = api.t
    if not api.met: return
    mk = getattr(api, "market", None) or {}
    fuel = _f(getattr(api, "fuel_per_day", 0))
    keep = {"steel": 2500.0, "oil": 3000.0 + 90.0 * fuel, "rare": 1200.0, "coal": 2000.0, "rubber": 1200.0}
    if PUR["res"] > 100000:
        # rich: goods are worth more than money
        for g in keep: keep[g] *= 5.0
    for g, k in keep.items():
        st = PUR[g]; d = mk.get(g) or {}
        sp = _f(d.get("sell_price", 0))
        if st > k + 200 and sp >= 1.8:
            n = int(min(st - k, 3000 if st > 3 * k else 1500))
            if n > 0:
                r = api.cmd("sell %s %d" % (g, n))
                if r.startswith("ok"):
                    PUR[g] -= n
                    api.count("sell_" + g)
        elif st < 0.15 * k and PUR["res"] > 6000:
            bp = _f(d.get("buy_price", 99)); stock = _f(d.get("stock", 0))
            if 0 < bp < 7 and stock > 300:
                n = int(min(1500 if PUR["res"] > 50000 else 300, stock / 4))
                if n > 0:
                    r = api.cmd("buy %s %d" % (g, n))
                    if r.startswith("ok"):
                        PUR["res"] -= n * bp * 1.3
                        api.count("buy_" + g)

def _depots(api, m):
    t = api.t
    if t < 30 or t - m.get("dp_t", -999) < 24: return
    deps = api.depots or {}
    pe = api.people or {}
    over_r = _f(pe.get("over", 0))
    rich = PUR["res"] > 20000
    maxd = 60 if rich else 26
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
    if pending >= 2: return
    # depots add at most the age's own number to what can be administered
    useful = ADMIN_BASE[_age_ix(getattr(api, "age", 0))] // 10
    admin_need = over_r > 0.01 and len(deps) < useful and PUR["res"] > 700
    if not over and not admin_need and len(deps) >= 2: return
    dc = getattr(api, "depot_cost", 150)
    cost = _f(dc.get("res", 150)) if isinstance(dc, dict) else _f(dc)
    if cost <= 0: cost = 150
    if PUR["res"] < cost + 60: return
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
            PUR["res"] -= cost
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
    floor = max(floor, _f(m.get("save", 0)))
    if PUR["res"] < floor: return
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
    lim = 24 if PUR["res"] > 10000 else 8
    price = 60.0 if kind == "rail" else 18.0
    goals = [d for d in (api.depots or {}).keys() if d != cap]
    if PUR["res"] > 8000:
        # rich: carry the lines on to the worst fed border provinces
        weak = []
        for p in api.border:
            pr = provs.get(p) or {}
            if pr.get("owner") == "me" and pr.get("supplied"):
                weak.append((_f(pr.get("stock", 0)), p))
        weak.sort()
        goals += [p for s, p in weak[:12]]
    for d in goals:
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
            pa = provs.get(a) or {}; pb = provs.get(b) or {}
            if pa.get("owner") != "me" or pb.get("owner") != "me": continue
            if not pa.get("supplied") or not pb.get("supplied"): continue
            if PUR["res"] < floor: return
            r = api.cmd("%s P%d P%d" % (kind, a, b))
            issued[k] = t
            if r.startswith("ok"):
                n += 1
                PUR["res"] -= price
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
    res = PUR["res"]
    wcap = 16 + int(inc / 10.0)
    if res > 200000: wcap = max(wcap, 200)
    elif res > 20000: wcap = max(wcap, 80)
    elif res > 8000: wcap = max(wcap, 40)
    if wcap > 200: wcap = 200
    if len(works) >= wcap: return
    reserve = 400 if t < 600 else 800
    if t > 300: reserve = max(reserve, _f(m.get("save", 0)))
    # with men as the limit a full bank does not defend anything
    if _danger(api, m): reserve = max(reserve, 3500 if _men_short(api) else 6000)
    if res < 50000:
        # only land facing someone without a pact is too risky to build on
        on = api.owner_name or {}
        border = set()
        for p in api.border:
            for n in (api.provs.get(p) or {}).get("nbrs", []):
                f = on.get(n)
                if f and f != api.me and f not in api.pacts:
                    border.add(p)
                    break
    else:
        border = set()
    # people needed for a level: a level partly worked still pays when money lies idle,
    # and it lets the land feed more people
    if res > 9000: first_hands = 4.0
    elif res > 5000: first_hands = 15.0
    else: first_hands = 50.0
    rows = ec.get("provs") or []
    cand = []
    listed = set()
    for r in rows:
        p = r.get("prov")
        listed.add(p)
        if p in busy or p in border: continue
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        agg = _f(r.get("agg", 1)) or 1.0
        val = (0.3 * _f(r.get("base", 0)) + 0.8) * agg
        dev = _f(r.get("dev", 0))
        ppl = pr.get("people")
        fh = first_hands if dev < 1 else max(15.0, first_hands)
        hands = ppl is None or _f(ppl) >= 50.0 * dev + fh
        dc = r.get("dev_cost"); ic = r.get("infra_cost")
        if dc and hands and dev + 1 <= _f(r.get("room", 0)):
            share = 1.0
            if ppl is not None:
                share = max(0.1, min(1.0, (_f(ppl) - 50.0 * dev) / 50.0))
            cand.append((share * val / (_f(dc.get("res", 100)) + 1), "develop", p, dc))
        elif ic and _f(r.get("infra", 0)) < 3:
            # infrastructure is only worth it for more room, or when money is plentiful
            if hands or res > 9000:
                cand.append((0.6 * val / (_f(ic.get("res", 60)) + 1), "build", p, ic))
    if res > 3000:
        # land with no works at all is not in api.economy
        first = {"res": 30.0, "steel": 6.0}
        fdev = {"res": 50.0, "coal": 8.0}
        ymin = 0.8 if res < 9000 else 0.4
        for p, pr in api.provs.items():
            if p in listed or p in busy or p in border: continue
            if pr.get("owner") != "me" or not pr.get("supplied"): continue
            y = _f(pr.get("y", 0))
            ppl = _f(pr.get("people", 0))
            if ppl >= first_hands:
                share = min(1.0, ppl / 50.0) * (0.3 + 0.7 * _f(pr.get("integ", 1)))
                cand.append((share * (0.3 * y + 0.8) / 51.0, "develop", p, fdev))
                continue
            if res < 50000 and (y < ymin or pr.get("harsh")): continue
            cand.append((0.2 * (0.3 * y + 0.3) / 31.0, "build", p, first))
    cand.sort(key=lambda c: -c[0])
    n = len(works)
    fails = 0
    for sc, kind, p, cost in cand:
        if n >= wcap or PUR["res"] < reserve: break
        if not _afford(cost, reserve): continue
        r = api.cmd("%s P%d" % (kind, p))
        if r.startswith("ok"):
            _pay(cost)
            n += 1
            api.count(kind)
        else:
            fails += 1
            api.count("work_fail")
            if fails >= 12: break

def _policy(api, m):
    if api.t - m.get("pol_t", -999) < 48: return
    m["pol_t"] = api.t
    pe = api.people or {}
    can = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    age = _age_ix(getattr(api, "age", 0))
    fam = can.get("family") or []
    if "equality" in fam:
        if pol.get("family") != "equality":
            r = api.cmd("policy family equality")
            if r.startswith("ok"): api.count("pol_family")
    elif "natalist" in fam and pol.get("family", "custom") == "custom" and age < 3 and PUR["res"] > 3000:
        # thin land: people are what every yield rests on
        r = api.cmd("policy family natalist")
        if r.startswith("ok"): api.count("pol_natalist")
    st = can.get("settle") or []
    wants = "rural" if age < 3 else "mixed"
    if wants in st and pol.get("settle", "mixed") != wants:
        r = api.cmd("policy settle " + wants)
        if r.startswith("ok"): api.count("pol_settle")
    ru = can.get("rule") or []
    # once nations wake, unrest cannot be garrisoned away
    wantr = "assimilate" if age < 3 and not m.get("falling") else "direct"
    if wantr in ru and pol.get("rule", "direct") != wantr:
        r = api.cmd("policy rule " + wantr)
        if r.startswith("ok"): api.count("pol_rule")
    if "public" in (can.get("health") or []) and pol.get("health") != "public":
        if _f(api.income) > 3 * _f(pe.get("health_cost", 0)) + 50:
            r = api.cmd("policy health public")
            if r.startswith("ok"): api.count("pol_health")
    # service follows whichever is short, men or money
    sv = can.get("service") or []
    cur = pol.get("service", "standard")
    want = cur
    mp = PUR["mp"]; res = PUR["res"]
    if _men_short(api):
        if "total" in sv and res > 30000: want = "total"
        elif cur in ("standard", "light"): want = "mass"
    elif mp > 60000:
        want = "light"
    elif mp > 25000 and cur in ("mass", "total"):
        want = "standard"
    elif cur in ("mass", "total") and res < 500 and _f(api.income) < 0 and mp > 1000:
        want = "standard"
    elif mp < 6000 and cur == "light":
        want = "standard"
    if want != cur and want in sv:
        r = api.cmd("policy service " + want)
        if r.startswith("ok"): api.count("pol_" + want)

def _rec_cities(api):
    cd = getattr(api, "city_dist", None) or {}
    out = []
    for c in (getattr(api, "cities", None) or []):
        pr = api.provs.get(c) or {}
        if not pr.get("supplied"): continue
        d = cd.get(c)
        d = 6.0 if d is None else _f(d)
        out.append((d + (2.5 if c == api.capital else 0.0), c))
    out.sort(reverse=True)
    if not out: return []
    good = [c for d, c in out if d >= 3.0][:5]
    return good or [out[0][1]]

def _attack_ids(m):
    busy = set()
    for a in m.get("atks", []):
        busy.update(a["ids"])
    for s in m.get("sea", []):
        busy.update(s["ids"])
    return busy

def _busy_ids(m):
    busy = _attack_ids(m)
    busy.update((m.get("gar") or {}).values())
    return busy

def _home(api, start, memo):
    # nearest province of ours, inner and quiet ones first
    if start in memo: return memo[start]
    provs = api.provs
    border = api.border
    seen = set([start]); ring = [start]; found = None
    for depth in range(5):
        nxt = []; opts = []
        for p in ring:
            for n in (provs.get(p) or {}).get("nbrs", []):
                if n in seen: continue
                seen.add(n)
                q = provs.get(n)
                if not q: continue
                nxt.append(n)
                if q.get("owner") == "me":
                    opts.append(((0 if q.get("supplied") else 2) + (1 if n in border else 0)
                                 + (2 if n in api.enemy else 0), n))
        if opts:
            opts.sort()
            found = opts[0][1]
            break
        ring = nxt
        if not ring: break
    memo[start] = found
    return found

def _rest(api, units, m):
    # nobody marches into enemy land outside a planned attack, and the exhausted stand still
    t = api.t
    provs = api.provs
    on = api.owner_name or {}
    rest = m.setdefault("rest", {})
    busy = _busy_ids(m)
    border = set(api.border)
    alive = set(); hold = []; dig = []; back = {}; memo = {}
    tot = 0.0; cnt = 0
    for u in units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u["type"] == "rec": continue
        i = u["id"]; k = str(i)
        alive.add(k)
        rdy = _f(u.get("rdy", 0))
        tot += rdy; cnt += 1
        if i in busy:
            rest.pop(k, None)
            continue
        if u.get("state") in ("routing", "refitting"): continue
        own = (provs.get(u["prov"]) or {}).get("owner")
        path = u.get("path")
        dest = None
        if path:
            try:
                dest = path[-1]
            except Exception:
                dest = None
        down = (provs.get(dest) or {}).get("owner") if dest is not None else None
        if own == "enemy":
            if on.get(u["prov"]) in api.pacts: continue
            if down == "me": continue
            q = _home(api, u["prov"], memo)
            if q is not None:
                back.setdefault(q, []).append(i)
                rest[k] = t
            continue
        if own != "me": continue
        if down == "enemy" and on.get(dest) not in api.pacts:
            hold.append(i); rest[k] = t
            if u["prov"] in border: dig.append(i)
            api.count("rest_stop")
            continue
        if k in rest:
            if rdy >= 65 or t - rest[k] > 240: del rest[k]
            continue
        if path and rdy < 35:
            hold.append(i); rest[k] = t
            if u["prov"] in border: dig.append(i)
            api.count("rest_hold")
    for k in list(rest.keys()):
        if k not in alive: del rest[k]
    m["tired"] = bool(cnt > 50 and tot / cnt < 45)
    if hold: api.cmd("hold " + ",".join(map(str, hold)))
    if dig: api.cmd("fortify " + ",".join(map(str, dig)))
    for q, ids in back.items():
        r = api.cmd("move %s P%d" % (",".join(map(str, ids)), q))
        if r.startswith("ok"): api.count("rest_back", len(ids))

def _garrison(api, m, units):
    gar = m.setdefault("gar", {})
    if api.t - m.get("gr_t", -999) < 24: return
    m["gr_t"] = api.t
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
    gmax = 260 if PUR["res"] > 100000 else 150
    crowded = len(gar) > 0.6 * gmax
    for k in list(gar.keys()):
        p = int(k); uid = gar[k]
        u = byid.get(uid)
        pr = provs.get(p) or {}
        if not u or pr.get("owner") != "me":
            del gar[k]
            if u: api.cmd("front %d" % uid)
            continue
        if u.get("state") == "refitting": continue
        ur = _f(pr.get("unrest", 0))
        # when many are tied down, a calmed province can wait for its next visit
        if ur < 0.05 and (_f(pr.get("integ", 1)) > 0.6 or (crowded and ur < 0.02)):
            api.cmd("front %d" % uid)
            del gar[k]
            api.count("gar_done")
            continue
        if u["prov"] == p and not u.get("path") and u.get("state") not in ("ready", "defending", "digging"):
            api.cmd("hold %d" % uid)
        elif u["prov"] != p and not u.get("path"):
            api.cmd("move %d P%d" % (uid, p))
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
    need = need[:(40 if gmax > 150 else 25)]
    busy = _busy_ids(m)
    occ = set(u["prov"] for u in units if u["type"] != "rec" and u.get("dom", 0) == 0 and not u.get("path"))
    cnt = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    pool = [u for u in units if u["id"] not in busy and u["type"] in ("inf", "mil", "cav")
            and u.get("dom", 0) == 0 and not u.get("at_sea") and not u.get("fighting")
            and u.get("state") not in ("routing", "shaken", "assault", "refitting")
            and (u["prov"] not in border or cnt.get(u["prov"], 0) > 6)]
    if len(pool) > 3000: pool = pool[::len(pool) // 1500]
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
            # militia cannot attack: let them keep order and free the infantry
            if u["type"] != "mil" and ur < 0.6: d *= 2.5
            if best is None or d < best[0]:
                best = (d, u)
        if best is None:
            if PUR["res"] > 300 and PUR["mp"] > 40 and "mil" in (getattr(api, "can_raise", None) or []):
                cs = _rec_cities(api)
                if cs:
                    r = api.cmd("recruit mil 2 P%d" % cs[0])
                    if r.startswith("ok"): _pay({"res": 10, "mp": 16})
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
            land = [i for i in ids if not byid[i].get("at_sea")]
            if land: api.cmd("expand " + ",".join(map(str, land)))
            api.count("sea_taken" if pr.get("owner") == "me" else "sea_timeout")
            if pr.get("owner") != "me":
                m.setdefault("sea_bad", {})[str(s["tgt"])] = t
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
    if PUR["res"] < 1500 or _threat(api) > 0.8 or m.get("falling"): return
    ov = getattr(api, "overseas", None) or {}
    tg = set(s["tgt"] for s in sea)
    bad = m.setdefault("sea_bad", {})
    cands = []
    for p, z in ov.items():
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "neutral" or p in tg: continue
        if t - bad.get(str(p), -99999) < 3000: continue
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
        def dist(u, x=x, y=y):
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
    res = PUR["res"]
    nat = b.get("net_after_training")
    fnet = min(net, _f(nat)) if nat is not None else net
    nb = max(1, len(api.border))
    danger = _danger(api, m)
    lim = 80 * nb + 800 if not danger else 150 * nb + 2500
    lim += int(res / 60.0)
    if res > 100000: lim = int(lim * 1.5)
    lim = min(lim, 36000)
    if len(api.units) > lim:
        api.count("rec_stop_size")
        return False, net, gross
    if not danger and _f(getattr(api, "old_units", 0)) > 0.3 * max(1, len(api.units)) and res < 10000 and api.t > 3000:
        api.count("rec_stop_refit")
        return False, net, gross
    # days the bank must still carry a negative balance: never longer than the war lasts
    days = min(500.0, (END - api.t) / 24.0 + 5.0)
    if danger:
        api.count("threat")
        if res > 5000 and res + min(200.0, days) * min(fnet, 0.0) > 3000:
            api.count("bank_spend")
            return True, net, gross
        if net < 0.05 * max(gross, 1.0) or share > 0.85:
            api.count("rec_stop_net")
            return False, net, gross
        return True, net, gross
    if res > 7000 and res + days * min(fnet, 0.0) > 4000:
        api.count("bank_spend")
        return True, net, gross
    if net < 0.2 * max(gross, 1.0) or share > 0.65:
        api.count("rec_stop_net")
        return False, net, gross
    return True, net, gross

def _can_pay(uc, reserve, n=1):
    if not uc: return False
    for kk in ("steel", "oil", "rare"):
        if _f(uc.get(kk, 0)) * n > PUR[kk]: return False
    if PUR["res"] - _f(uc.get("res", 9)) * n < reserve: return False
    if PUR["mp"] < _f(uc.get("mp", 9)) * n + 5: return False
    return True

def _ships(api, units, m):
    if api.t - m.get("sh_t", -999) < 48: return
    m["sh_t"] = api.t
    can = set(getattr(api, "can_raise", None) or [])
    if "shp" not in can or PUR["res"] < 2500: return
    coastal = [c for c in (getattr(api, "cities", None) or [])
               if (api.provs.get(c) or {}).get("coast") and (api.provs.get(c) or {}).get("supplied")]
    if not coastal: return
    have = sum(1 for u in units if u["type"] == "shp")
    want = min(15, (len(coastal) + 1) // 2 + 1)
    if have >= want: return
    uc = api.unit_costs.get("shp") or {}
    if not _can_pay(uc, 2000): return
    r = api.cmd("recruit shp 1 P%d" % coastal[api.t // 48 % len(coastal)])
    if r.startswith("ok"):
        _pay(uc)
        api.count("ship")

def _recruit(api, units, m):
    t = api.t
    can = set(getattr(api, "can_raise", None) or ["inf", "mil", "rec"])
    ok_b, net, gross = _budget_ok(api, m)
    if not ok_b:
        api.count("rec_stop_budget"); return
    cities = _rec_cities(api)
    if not cities:
        api.count("rec_no_city"); return
    if t < 1500: cities = cities[:1]
    cnt = {}
    for u in units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    armour_seen = False
    for e in api.enemy.values():
        ty = e.get("types") or {}
        try:
            if any(k in ty for k in ("arm", "hvt", "mec")):
                armour_seen = True
                break
        except Exception:
            pass
    thr = _threat(api)
    danger = _danger(api, m)
    short = _men_short(api)
    lean = danger or short
    # guns cost less than half the men of infantry: with men short and money idle
    # they are the most fire a man can buy, behind an infantry line that is already there
    guns = cnt.get("art", 0) + cnt.get("rkt", 0)
    nall = max(1, len(units))
    few_guns = guns < (GUN_SHARE if short else (0.15 if not danger else 0.0)) * nall
    if t < 250: reserve = 60
    elif t < 600: reserve = 300
    else: reserve = 900
    if t > 600 and _f(getattr(api, "old_units", 0)) > 200 and not danger:
        reserve += 1500
    if danger and t >= 600: reserve = 1500
    if t > 1200 and not danger and thr < 0.5:
        reserve = max(reserve, 0.6 * _f(m.get("save", 0)))
    oil_ok = _oil_ok(api)
    res = PUR["res"]
    cap = 4 + int(max(0, res - reserve) // 150)
    if t > 500:
        cap = min(cap, 2 + int(max(0.0, net) / (25.0 if thr > 1.0 else 40.0)))
        if res > 6000:
            extra = int(res // (1500.0 if danger else 4000.0))
            cap = max(cap, min(extra, 60 if danger else 40))
    top = 60 if danger else 40
    if cap > top: cap = top
    chunk = 4 if cap >= 20 else 1
    made = 0
    while made < cap:
        if PUR["res"] < reserve + 8: break
        k = m.get("rk", 0); m["rk"] = k + 1
        r6 = k % 6
        n = chunk
        if "rec" in can and cnt.get("rec", 0) < (5 if t < 300 else 3) and t < 1500:
            ty = "rec"; n = 1
        elif "cav" in can and api.neutral_border and cnt.get("cav", 0) < 60 and thr < 0.8 and not danger:
            ty = "cav"
        else:
            opts = []
            if armour_seen and "atg" in can and k % 12 == 1: opts.append("atg")
            if r6 == 2 or (r6 == 5 and not lean) or (few_guns and r6 in (0, 4, 5)):
                for x in ("rkt", "art"):
                    if x in can and (x not in OILK or oil_ok): opts.append(x); break
            if r6 in (0, 3):
                for x in (("mec", "arm") if lean else ("mec", "arm", "mot", "grn")):
                    if x in can and (x not in OILK or oil_ok): opts.append(x); break
            if r6 == 4:
                for x in (("hvt", "arm") if lean else ("hvt", "arm", "grn")):
                    if x in can and (x not in OILK or oil_ok): opts.append(x); break
            opts.append("inf")
            ty = opts[0]
        uc = api.unit_costs.get(ty) or {}
        if not _can_pay(uc, reserve, n):
            ty = "inf"; n = 1
            uc = api.unit_costs.get(ty) or {}
            if not _can_pay(uc, reserve, n):
                api.count("rec_cant_pay")
                break
        r = api.cmd("recruit %s %d P%d" % (ty, n, cities[k % len(cities)]))
        if not r.startswith("ok"):
            api.count("rec_fail")
            break
        _pay(uc, n)
        cnt[ty] = cnt.get(ty, 0) + n
        api.count("raised_" + ty, n)
        made += n

def _refit(api, units, m):
    if api.t - m.get("rf_t", -999) < 12: return
    m["rf_t"] = api.t
    if not getattr(api, "old_units", 0): return
    if PUR["res"] < 700: return
    border = set(api.border)
    near = set(border)
    for p in border:
        pr = api.provs.get(p)
        if pr: near.update(pr.get("nbrs", []))
    # garrisons standing in their province are free to re-equip
    busy = _attack_ids(m)
    ids = []
    budget = PUR["res"] - (500 if PUR["res"] < 100000 else 20000)
    # a refit costs 30 readiness: under threat a border province never re-equips all at once
    careful = _threat(api) > 0.8
    here = {}
    down = {}
    for u in units:
        if u.get("dom", 0) != 0: continue
        here[u["prov"]] = here.get(u["prov"], 0) + 1
        if u.get("state") == "refitting" or _f(u.get("rdy", 0)) < 50:
            down[u["prov"]] = down.get(u["prov"], 0) + 1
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
        cands.append((pri, -_f(u.get("xp", 0)), u["id"], u))
    cands.sort(key=lambda c: (c[0], c[1], c[2]))
    lim = 2000 if PUR["res"] > 100000 else 400
    total = {"res": 0.0, "steel": 0.0, "oil": 0.0, "rare": 0.0}
    for pri, _, uid, u in cands:
        p = u["prov"]
        if careful and p in border and down.get(p, 0) >= max(1, here.get(p, 0) // 4): continue
        rc = (api.refit_cost or {}).get(u["type"]) or {}
        c = _f(rc.get("res", 5))
        if total["res"] + c > budget: break
        okk = True
        for k in ("steel", "oil", "rare"):
            if _f(rc.get(k, 0)) > 0 and total[k] + _f(rc.get(k, 0)) > PUR[k] - 50: okk = False
        if not okk: continue
        total["res"] += c
        for k in ("steel", "oil", "rare"):
            total[k] += _f(rc.get(k, 0))
        ids.append(uid)
        down[p] = down.get(p, 0) + 1
        if len(ids) >= lim: break
    if ids:
        r = api.cmd("refit " + ",".join(map(str, ids)))
        if r.startswith("ok"):
            _pay(total)
            api.count("refit_batch")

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
    if PUR["res"] < 5000 or PUR["oil"] < 500 or PUR["rare"] < 200: return
    tgt = a["tgt"]
    if tgt not in api.enemy: return
    if a.get("sk", 0) >= 3 or t - a.get("skt", -99) < 12: return
    r = api.cmd("strike P%d" % tgt)
    a["skt"] = t
    if r.startswith("ok"):
        a["sk"] = a.get("sk", 0) + 1
        _pay({"res": 260, "oil": 40, "rare": 12})
        api.count("strike")

def _lost_provs(api):
    out = set()
    try:
        for r in (getattr(api, "losses", None) or {}).get("recent", []):
            if r.get("cause") == "assault": out.add(r.get("prov"))
    except Exception:
        pass
    return out

def _attacks(api, units, m):
    t = api.t
    atks = m.setdefault("atks", [])
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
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
                m["last_take"] = max(t, m.get("last_take", t))
            continue
        e = api.enemy.get(tgt)
        es = _f(e.get("str", 0)) if e else 0.0
        mine = sum(_f(byid[i]["str"]) for i in ids)
        if a["st"] == "prep":
            bon = 0.0; rd = 0.0
            for i in ids:
                bon = max(bon, _f(byid[i].get("bonus", 0)))
                rd += _f(byid[i].get("rdy", 0))
            rd /= len(ids)
            if t - a["t0"] >= 150 or (_f(pr.get("fort", 0)) >= 3 and not a.get("f3")):
                api.cmd("front " + sel)
                continue
            # the enemy may have reinforced while we planned
            if mine < 1.5 * es:
                api.cmd("front " + sel)
                api.count("prep_drop")
                continue
            _strike(api, a, t)
            if rd >= 70 and (bon >= 32 or (t - a["t0"] >= 60 and bon >= 25)):
                api.cmd("move %s P%d" % (sel, tgt))
                a["st"] = "go"; a["t1"] = t
                api.count("launch")
        else:
            alive = [i for i in ids if _f(byid[i]["str"]) >= 30 and _f(byid[i].get("rdy", 0)) >= 20]
            ard = sum(_f(byid[i].get("rdy", 0)) for i in ids) / float(len(ids))
            # an assault that is clearly winning gets more time
            tmax = 132 if len(ids) > 1 and mine > 2.0 * es else 84
            if t - a["t1"] > tmax or not alive or (len(ids) > 1 and ard < 25):
                # those on enemy ground are led home by _rest
                api.cmd("front " + sel)
                api.count("called_off")
                continue
        a["ids"] = ids
        keep.append(a)
    atks[:] = keep
    big = [a for a in atks if len(a["ids"]) > 1]
    rich = PUR["res"] > 100000 or len(units) > 8000
    MAXB = 32 if rich else 14
    if m.get("falling"): MAXB = 6
    if t < 150 or len(big) >= MAXB: return
    # land beyond what can be ruled costs more than it brings
    if _f((api.people or {}).get("over", 0)) > OVER_ATT: return
    vic = m.get("victim")
    giants = m.get("giants") or {}
    lost = _lost_provs(api)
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
    # against a giant: few blows, each a heavy one
    groom = 3 - sum(1 for a in big if on.get(a["tgt"]) in giants)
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
        own = on.get(tgt)
        big_foe = own in giants
        fort = _f(q.get("fort", 0))
        e = api.enemy.get(tgt)
        es = _f(e.get("str", 0)) if e else 0.0
        pool = []; dirs = 0; recnear = False
        for n in q.get("nbrs", []):
            pn = provs.get(n)
            if not pn or pn.get("owner") != "me": continue
            here = byprov.get(n, [])
            if any(u["type"] == "rec" for u in here): recnear = True
            here = [u for u in here if u["type"] not in ("rec", "mil") and u["id"] not in busy]
            us = [u for u in here if _f(u["str"]) >= 60 and _f(u.get("rdy", 0)) >= 65]
            us.sort(key=lambda u: -_f(u["str"]))
            us = us[:max(0, len(here) - max(2, len(here) // (3 if big_foe else 5)))]
            if us:
                dirs += 1
                pool.extend(us)
        if not pool: continue
        if es <= 0 and e is None:
            if snatched >= (8 if rich else 4) or fort >= 1: continue
            # lone units sent into a giant's land do not come back
            if big_foe and tgt not in lost: continue
            u = max(pool, key=lambda u: _f(u["str"]))
            api.cmd("move %d P%d" % (u["id"], tgt))
            atks.append({"tgt": tgt, "ids": [u["id"]], "st": "go", "t0": t, "t1": t})
            busy.add(u["id"]); busy.add(-tgt); used.add(u["id"])
            snatched += 1
            continue
        mys = sum(_f(u["str"]) for u in pool)
        nart = sum(1 for u in pool if u["type"] in ("art", "eng", "rkt"))
        if fort >= 3 and nart < 8: continue
        if fort >= 2 and nart < 4 and mys < 3.2 * es: continue
        terr = str(q.get("terrain", "p"))[:1]
        tdf = TDM.get(terr, 1.0) * (1.25 if q.get("city") else 1.0) * (1.0 + 0.25 * fort)
        need = 1.8 * es * tdf
        if fort >= 3: need *= 1.4
        if big_foe and tgt not in lost: need *= 1.4
        if mys < need: continue
        if fort >= 1 and nart < 2 and mys < 1.4 * need: continue
        if dirs < 2 and mys < 1.4 * need: continue
        rdy = sum(_f(u.get("rdy", 0)) for u in pool) / (100.0 * len(pool))
        heavy = sum(1 for u in pool if u["type"] in HEAVY) / float(len(pool))
        p = _pwin(api, mys, es, TDM.get(terr, 1.0), fort, q.get("city"), rdy, heavy, dirs)
        if p is not None and p < 0.40: continue
        score = mys / (need + 1.0) + 0.3 * dirs + (0.5 if recnear else 0) + 0.02 * min(nart, 40)
        if p is not None: score += 2.0 * p
        if vic and own == vic: score += 2.0
        if tgt in lost: score += 1.5
        if q.get("city"): score += 0.5
        score += 0.05 * _f(q.get("y", 0))
        scored.append((score, tgt, pool, fort >= 3, need, big_foe))
    scored.sort(key=lambda s: -s[0])
    room = MAXB - len(big)
    per_tick = 10 if rich else 5
    for sc, tgt, pool, f3, need, big_foe in scored:
        if started >= min(per_tick, room): break
        if big_foe and groom <= 0: continue
        pool = [u for u in pool if u["id"] not in used]
        if len(pool) < 2: continue
        # what others took may have made this one too weak
        if sum(_f(u["str"]) for u in pool) < need: continue
        # artillery and the rest in turn, up to well more than the need
        guns = [u for u in pool if u["type"] in HEAVY]
        foot = [u for u in pool if u["type"] not in HEAVY]
        want = max(1.8 * need, 600.0)
        take = []; s = 0.0
        while (guns or foot) and len(take) < 120 and s < want:
            for src in (foot, guns, foot):
                if src:
                    u = src.pop(0)
                    take.append(u); s += _f(u["str"])
        if s < need or len(take) < 2: continue
        ids = [u["id"] for u in take]
        sel = ",".join(str(i) for i in ids)
        r = api.cmd("prepare %s P%d" % (sel, tgt))
        if r.startswith("ok"):
            atks.append({"tgt": tgt, "ids": ids, "st": "prep", "t0": t, "t1": t, "f3": f3})
            used.update(ids)
            started += 1
            if big_foe:
                groom -= 1
                api.count("prep_giant")
            api.count("prepare")
        else:
            api.cmd("front " + sel)

def _assign(api, units, m):
    busy = _busy_ids(m)
    rest = m.get("rest") or {}
    danger = _danger(api, m)
    over = _f((api.people or {}).get("over", 0))
    grow = bool(api.neutral_border) and not danger and over < OVER_MAX
    # free land needs few hands once the realm is as large as it can administer
    ecap = 100000 if over <= 0 else 60
    nexp = sum(1 for u in units if u.get("expand") and u["type"] != "rec")
    exp_ids = []; front_ids = []; scout_ids = []
    for u in units:
        if u["id"] in busy or str(u["id"]) in rest: continue
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("expand") and u["type"] != "rec":
            if over >= OVER_MAX:
                # a realm at twice what it can administer breaks up
                front_ids.append(u["id"])
                continue
            if nexp > ecap and not u.get("path") and not u.get("fighting") and u.get("state") != "refitting" \
                    and (api.provs.get(u["prov"]) or {}).get("owner") == "me":
                front_ids.append(u["id"])
                nexp -= 1
                api.count("exp_to_front")
                continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u.get("path") or u.get("plan", -1) not in (-1, None): continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: scout_ids.append(u["id"])
            continue
        if grow and nexp < ecap and u["type"] not in ("art", "atg", "mil", "rkt"):
            exp_ids.append(u["id"])
            nexp += 1
        else:
            front_ids.append(u["id"])
    if scout_ids: api.cmd("explore " + ",".join(map(str, scout_ids)))
    if exp_ids: api.cmd("expand " + ",".join(map(str, exp_ids)))
    if front_ids:
        sel = ",".join(map(str, front_ids))
        if not m.get("fmax"):
            r = api.cmd("front " + sel + " max165")
            if r.startswith("ok"): m["fmax"] = 1
            else: api.cmd("front " + sel)
        else:
            api.cmd("front " + sel)

def _watch(api, m):
    # no calls are left in this war: only the state of the realm is followed here
    t = api.t
    own = len([1 for p in api.provs.values() if p.get("owner") == "me"])
    if own > m.get("pmax", 0):
        m["pmax"] = own; m["pmax_t"] = t
    # recent peak for danger mode, decays so a recovered realm leaves it
    rp = max(_f(m.get("rpeak", 0)) * 0.999, own)
    m["rpeak"] = rp
    m["falling"] = bool(t > 300 and rp >= 30 and own < 0.85 * rp)
    if m["falling"]: api.count("falling")

def tick(api):
    m = api.mem
    units = api.units
    _purse(api)
    for fn, name in ((_watch, "watch"), (_giants, "giants"), (_pick_victim, "victim"), (_diplo, "diplo"),
                     (_market, "market"), (_research, "research"), (_depots, "depots"),
                     (_depot_weights, "weights"), (_economy, "economy"), (_infra, "infra"),
                     (_policy, "policy")):
        try:
            fn(api, m)
        except Exception:
            api.count("err_" + name)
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
        _rest(api, units, m)
    except Exception:
        api.count("err_rest")
    try:
        _assign(api, units, m)
    except Exception:
        api.count("err_assign")
    try:
        _ships(api, units, m)
    except Exception:
        api.count("err_ships")
    try:
        _recruit(api, units, m)
    except Exception:
        api.count("err_recruit")
```
