The debt is self-made: my market rule refused to sell below 1.8, so about 78,000 units of surplus goods sat idle. Even at a floor price near 1.35 that stock is worth tens of thousands of res, plus several hundred a day. I now sell daily down to a reserve, starting at once.

The real danger is Germania: 35 of my units face 76,000 strength in the west and eight provinces just fell. Recruits are now raised in cities near the most outnumbered war front, and nearby rear units are bound to that front instead of marching across Asia. Recruiting counts full supply cost and trade income. Attacks never start from provinces with empty stores. Pact offers rotate their length. Overreach limits stay, since a realm at 1.0 breaks.

```python
END = 57600
GOODS = ("steel", "oil", "rare", "coal", "rubber")
AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
ADMIN = [80, 110, 150, 210, 290, 380, 480]
TDM = {"p": 1.0, "f": 1.25, "h": 1.5, "m": 2.0}
HEAVY = ("art", "eng", "rkt", "arm", "hvt")
OILK = ("mot", "arm", "mec", "hvt", "rkt")
BADST = ("routing", "shaken", "assault", "refitting")
OVER_VICTIM = 0.75   # above this no war of choice
OVER_ATTACK = 0.8    # above this no new attack (a realm breaks at 1.0)

PRI = ["farming", "conscription", "logistics", "inf.protection", "industry", "inf.weapons",
       "medicine", "art.weapons", "staffwork", "discipline", "drill", "mining", "fieldworks",
       "cav.weapons", "refining", "drilling", "art.protection", "cav.protection",
       "inf.mobility", "cav.mobility", "arm.weapons", "mec.weapons", "rkt.weapons",
       "hvt.weapons", "grn.weapons", "mec.protection", "arm.protection", "hvt.protection"]

DVAL = {
    "roads": 5, "irrigation": 4, "iron_working": 4, "horse_riding": 3, "siege_engines": 2.5,
    "galleys": 2.5, "masonry": 2.5,
    "crop_rotation": 6, "pikes_crossbows": 5.5, "trebuchet": 3.5, "sailing": 3, "stirrup": 2.5,
    "castles": 2.5, "hillmen": 1.5,
    "banking": 6, "gunpowder": 5, "matchlock": 5.5, "navigation": 4, "grenadiers": 2,
    "dragoons": 2, "ships_of_the_line": 1.5,
    "steam_power": 7, "rifling": 6, "steel_guns": 5, "railways": 5, "sanitation": 3,
    "vaccination": 3, "public_schooling": 3.5, "field_engineering": 2, "ironclads": 1,
    "machine_guns": 6, "heavy_artillery": 5, "combustion": 5, "fertiliser": 5, "tanks": 4,
    "anti_tank_guns": 2.5, "flight": 2, "bombers": 1, "dreadnoughts": 0.8, "submarines": 0.5,
    "assault_rifles": 6, "rocket_artillery": 5, "mechanisation": 5, "heavy_armour": 4,
    "antibiotics": 4, "green_revolution": 4, "jet_engines": 2, "carriers": 0.5, "contraception": 0.3,
    "composite_armour": 5, "rocketry": 4, "guided_weapons": 3, "satellites": 2, "ballistic_missiles": 2,
}

G = {}     # api tables fetched during this call, each at most once
PUR = {}   # what is left to spend in this call


def _f(x):
    try:
        return float(x)
    except Exception:
        return 0.0


def _g(api, name):
    if name not in G:
        G[name] = getattr(api, name, None)
    return G[name]


def _d(api, name):
    return _g(api, name) or {}


def _l(api, name):
    return _g(api, name) or []


def _age(api):
    a = _g(api, "age")
    if a in AGES:
        return AGES.index(a)
    try:
        return max(0, min(6, int(a)))
    except Exception:
        return 0


def _pay(cost, n=1):
    for k, v in (cost or {}).items():
        if k in PUR:
            PUR[k] -= _f(v) * n


def _afford(cost, reserve, n=1):
    if not cost:
        return False
    for k, v in cost.items():
        if k == "hours" or k not in PUR:
            continue
        left = PUR[k] - _f(v) * n
        if left < (reserve if k == "res" else 0):
            return False
    return True


def _sel(ids):
    return ",".join(map(str, ids))


def _ok(api, line):
    return str(api.cmd(line)).startswith("ok")


def _threat(api):
    if "_thr" not in G:
        w = 0.0
        for f, d in _d(api, "fronts").items():
            d = d or {}
            if d.get("relation") == "war":
                w = max(w, _f(d.get("seen_str")) / (_f(d.get("str")) + 1.0))
        G["_thr"] = w
    return G["_thr"]


def _danger(api, m):
    return _threat(api) > 1.0 or bool(m.get("falling"))


def _men_short(api):
    return PUR["mp"] < 1500 and PUR["res"] > 5000


def _over(api):
    return _f(_d(api, "people").get("over"))


# ---------------------------------------------------------------- watch
def _watch(api, m):
    t = api.t
    own = int(_f(_d(api, "people").get("provinces")))
    if own <= 0:
        return
    m["own"] = own
    if own > m.get("pmax", 0):
        m["pmax"] = own
        m["pmax_t"] = t
    pmax = m.get("pmax", own)
    rp = max(_f(m.get("rpeak")) * 0.999, own)
    m["rpeak"] = rp
    m["falling"] = bool(rp >= 30 and own < 0.88 * rp)
    left = _f(_g(api, "calls_left"))
    since = t - m.get("last_call", -99999)
    if left <= 0:
        return
    why = None
    if pmax >= 30 and own < 0.8 * pmax and since >= 1500:
        why = "Land falling"
    elif t > 9000 and t < END - 1500 and t - m.get("pmax_t", t) > 5000 and since >= 6000:
        why = "Land stalled"
    if why:
        why = "%s: %d provinces, peak %d, units %d, res %.0f, mp %.0f, net %.0f, over %.2f, victim %s, age %s" % (
            why, own, pmax, len(_l(api, "units")), PUR["res"], PUR["mp"], _f(_g(api, "income")),
            _over(api), m.get("victim"), _g(api, "age"))
        if api.call_home(why[:400]):
            m["last_call"] = t
            m["pmax"] = own
            m["pmax_t"] = t


# ---------------------------------------------------------------- research
def _research(api, m):
    act = _l(api, "research")
    n = len(act)
    if n >= 2:
        return
    busy = set(r[0] for r in act)
    if not _g(api, "discovery") and not any(b in DVAL for b in busy):
        m["save"] = 0
        rows = []
        top = 0
        for d, td in _d(api, "tree").items():
            if td.get("status") != "open" or _f(td.get("gate")) > 0:
                continue
            a = td.get("age")
            a = AGES.index(a) if a in AGES else int(_f(a))
            top = max(top, a)
            rows.append((d, td, a))
        sc = []
        for d, td, a in rows:
            v = DVAL.get(d, 1.0) * (3.0 if a == top else (1.5 if a == top - 1 else 0.7))
            sc.append((v / (max(0.0, _f(td.get("hours"))) + 80.0) ** 0.8, d, td))
        sc.sort(key=lambda s: -s[0])
        for s, d, td in sc:
            need = _f(td.get("res_now")) or _f((td.get("cost") or {}).get("res"))
            if PUR["res"] - need < 200:
                if not m.get("save"):
                    m["save"] = need + 200
                continue
            if _ok(api, "research " + d):
                PUR["res"] -= need
                m["save"] = 0
                n += 1
                api.count("discover")
                break
    if n >= 2:
        return
    tech = _d(api, "tech")
    save = _f(m.get("save"))
    for line in PRI:
        if n >= 2:
            break
        if line in busy:
            continue
        tl = tech.get(line)
        if not tl or tl.get("status") != "open":
            continue
        floor = 400 if line == "farming" else max(500, save)
        if _afford(tl.get("cost"), floor) and _ok(api, "research " + line):
            _pay(tl.get("cost"))
            n += 1
            api.count("research")


# ---------------------------------------------------------------- diplomacy and trade
def _offers(api, m):
    offers = _l(api, "offers_in")
    if not offers:
        return
    vic = m.get("victim")
    scared = _threat(api) > 0.8 or m.get("falling")
    for o in offers:
        k = o.get("kind")
        yes = False
        give = 0.0
        if k in ("pact", "alliance"):
            yes = o.get("frm") != vic or scared
        elif k in ("trade", "supply"):
            yg = o.get("you_give") or {}
            tg = o.get("they_give") or {}
            if all(x == "res" for x in yg) and not any(str(x).startswith("P") for x in tg):
                give = _f(yg.get("res"))
                worth = _f(tg.get("res")) + (30.0 if _men_short(api) else 3.0) * _f(tg.get("mp"))
                worth += 1.3 * sum(_f(v) for x, v in tg.items() if x in GOODS)
                yes = worth > 0 and give <= worth and PUR["res"] - give * (10 if k == "supply" else 1) > 500
        if yes and _ok(api, "accept %s" % o["id"]):
            PUR["res"] -= give
        elif not yes:
            api.cmd("reject %s" % o["id"])


def _diplo(api, m):
    t = api.t
    vic = m.get("victim")
    scared = _threat(api) > 0.8 or m.get("falling")
    pacts = _d(api, "pacts")
    out = set()
    outt = set()
    for o in _l(api, "offers_out"):
        (out if o.get("kind") in ("pact", "alliance") else outt).add(o.get("to"))
    met = _l(api, "met")
    for f in met:
        if (f == vic and not scared) or f in out:
            continue
        pc = pacts.get(f)
        if pc and (pc.get("ends") is None or _f(pc.get("ends")) - t > 90):
            continue
        # whoever turned down a long pact may take a shorter one
        hours = 720 if pc else (720, 192, 360, 96)[(t // 96) % 4]
        if _ok(api, "offer %s pact %d" % (f, hours)):
            api.count("pact_offer")
    if t - m.get("men_t", -9999) >= 96 and _men_short(api):
        m["men_t"] = t
        ps = [f for f in met if f in pacts and f not in outt]
        if ps:
            n = int(min(400, PUR["res"] / 200.0))
            s = (t // 96) % len(ps)
            for f in (ps[s:] + ps[:s])[:3]:
                if _ok(api, "offer %s trade %d res for %d mp" % (f, n * 20, n)):
                    api.count("men_offer")


def _keep(api):
    # what stays in store; all above it is worth more as money
    fuel = _f(_g(api, "fuel_per_day"))
    x = 1.0 if _age(api) < 2 else (1.5 if _age(api) < 4 else 2.0)
    if PUR["res"] > 100000:
        x *= 4.0
    return {"steel": 4000.0 * x, "oil": 4000.0 * x + 90.0 * fuel, "rare": 2000.0 * x,
            "coal": 2500.0 * x, "rubber": 1200.0 * x}


def _trade_income(api):
    # res a day that the goods coming in will fetch, for those we are selling
    inc = _d(api, "income_by")
    mk = _d(api, "market")
    s = 0.0
    for g, k in _keep(api).items():
        if PUR[g] > 0.9 * k:
            s += max(0.0, _f(inc.get(g))) * min(3.0, _f((mk.get(g) or {}).get("sell_price")))
    return 0.9 * s


def _market(api, m):
    if not _l(api, "met"):
        return
    mk = _d(api, "market")
    poor = PUR["res"] < 1000
    for g, k in _keep(api).items():
        d = mk.get(g) or {}
        st = PUR[g]
        sp = _f(d.get("sell_price"))
        if poor:
            k *= 0.6
        if st > k + 100 and sp >= 0.8:
            n = int(min(st - k, 8000))
            if _ok(api, "sell %s %d" % (g, n)):
                PUR[g] -= n
                PUR["res"] += n * min(sp, 1.3)
                api.count("sell_" + g)
        elif st < 0.1 * k and PUR["res"] > 6000 and _f(d.get("stock")) > 300:
            bp = _f(d.get("buy_price"))
            if 0 < bp < (18 if PUR["res"] > 100000 else 7):
                n = int(min(1500 if PUR["res"] > 50000 else 300, _f(d.get("stock")) / 4))
                if _ok(api, "buy %s %d" % (g, n)):
                    PUR["res"] -= n * bp * 1.4
                    api.count("buy_" + g)


def _policy(api, m):
    pe = _d(api, "people")
    can = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    age = _age(api)
    res = PUR["res"]
    want = {}
    fam = can.get("family") or []
    if "equality" in fam:
        want["family"] = "equality"
    elif "natalist" in fam and pol.get("family") == "custom" and res > 2000:
        want["family"] = "natalist"
    if "rural" in (can.get("settle") or []) and pol.get("settle") == "mixed" and age < 3:
        want["settle"] = "rural"
    if "public" in (can.get("health") or []) and _f(_g(api, "income")) > 3 * _f(pe.get("health_cost")) + 30:
        want["health"] = "public"
    rule = "assimilate"
    if age >= 3 and len(pe.get("restless") or []) > 12:
        rule = "autonomy"
    want["rule"] = rule
    cur = pol.get("service", "standard")
    sv = cur
    if _men_short(api):
        sv = "mass"
        if age >= 3 and _danger(api, m) and "total" in (can.get("service") or []):
            sv = "total"
    elif cur in ("mass", "total") and (PUR["mp"] > 25000 or (res < 500 and _f(_g(api, "income")) < 0)):
        lv = pe.get("levy") or {}
        cap = _f(lv.get("cap"))
        # step down only when the army fits under the lower cap
        if cap <= 0 or _f(lv.get("share")) / cap < (0.25 if cur == "mass" else 0.12):
            sv = "standard"
    want["service"] = sv
    for area, ch in want.items():
        if pol.get(area) != ch and ch in (can.get(area) or []):
            if _ok(api, "policy %s %s" % (area, ch)):
                api.count("pol_" + ch)


# ---------------------------------------------------------------- depots, works, roads
def _depots(api, m):
    deps = _d(api, "depots")
    provs = _d(api, "provs")
    pend = 0
    full = False
    for p, d in deps.items():
        if _f(d.get("opens_in")) > 0:
            pend += 1
        elif _f(d.get("load")) > 0.85 * (_f(d.get("capacity")) or 30.0):
            full = True
    step = _f(_d(api, "budget").get("supply_step"))
    far = step > 0.2 and PUR["res"] > 2000
    admin = len(deps) < ADMIN[_age(api)] // 10 and _over(api) > -0.01 and PUR["res"] > 700
    pe = _d(api, "people")
    if admin and _f(pe.get("load")) < 0.9 * _f(pe.get("admin")):
        admin = False
    if pend < 2 and len(deps) < (60 if PUR["res"] > 20000 else 30) and (full or admin or far) and PUR["res"] > 350:
        pos = [(_f(provs[p].get("x")), _f(provs[p].get("y0"))) for p in deps if p in provs]
        border = _d(api, "border")
        best = []
        mind = 9 if (admin or far) else 12
        for i, pr in provs.items():
            if pr.get("owner") != "me" or i in deps or i in border or not pr.get("supplied"):
                continue
            x = _f(pr.get("x"))
            y = _f(pr.get("y0"))
            dm = 2500.0
            for a, b in pos:
                q = (x - a) * (x - a) + (y - b) * (y - b)
                if q < dm:
                    dm = q
            if dm < mind * mind:
                continue
            s = dm ** 0.5 * (2.0 if pr.get("city") else 1.0) * (0.4 if pr.get("harsh") else 1.0)
            best.append((s, i))
        best.sort(reverse=True)
        for s, i in best[:3]:
            if _ok(api, "depot P%d" % i):
                PUR["res"] -= 150
                api.count("depot")
                break
    if len(deps) < 2:
        return
    cap = _g(api, "capital")
    for p, d in deps.items():
        if _f(d.get("opens_in")) > 0:
            continue
        fd = d.get("foreign_dist")
        w = 1 if (d.get("exposed") or fd == 1) else (3 if fd == 2 else (5 if fd == 3 else 7))
        if p == cap:
            w += 3
        if int(_f(d.get("weight"))) != w:
            api.cmd("depot P%d %d" % (p, w))


def _roads(api, m):
    # long orders: the engine finds the way and starts what we can pay
    known = _l(api, "known")
    if "railways" in known:
        kind = "rail"
        floor = 3000
    elif "roads" in known:
        kind = "road"
        floor = 1500
    else:
        return
    floor = max(floor, _f(m.get("save")))
    if PUR["res"] < floor:
        return
    cap = _g(api, "capital")
    goals = sorted(d for d in _d(api, "depots") if d != cap)
    if PUR["res"] > 6000:
        goals += sorted(_d(api, "border"))[:40]
    if not goals:
        return
    left = 3 if PUR["res"] > 10000 else 1
    tries = min(len(goals), 8 if left > 1 else 1)
    while tries > 0 and left > 0 and PUR["res"] >= floor:
        tries -= 1
        k = m.get("road_k", 0)
        m["road_k"] = k + 1
        if _ok(api, "%s P%d P%d" % (kind, cap, goals[k % len(goals)])):
            PUR["res"] -= 300 if kind == "road" else 1000
            left -= 1
            api.count(kind)


def _economy(api, m):
    ec = _d(api, "economy")
    works = ec.get("works") or []
    res = PUR["res"]
    wcap = 16 if res < 8000 else (30 if res < 50000 else 80)
    room = min(wcap - len(works), 12 if res < 50000 else 30)
    if room <= 0:
        return
    reserve = max(800.0, _f(m.get("save")))
    if _danger(api, m):
        reserve = max(reserve, 4000.0)
    if res < reserve:
        return
    busy = set(w[1] for w in works if len(w) > 1)
    provs = _d(api, "provs")
    border = _d(api, "border")
    imax = (1, 1, 2, 3, 3, 3, 3)[_age(api)]
    cand = []
    seen = set()
    for r in ec.get("provs") or []:
        p = r.get("prov")
        seen.add(p)
        pr = provs.get(p)
        if not pr or p in busy or p in border or not pr.get("supplied"):
            continue
        dev = _f(r.get("dev"))
        inf = _f(r.get("infra"))
        agg = _f(r.get("agg")) or 1.0
        ppl = pr.get("people")
        hands = ppl is None or _f(ppl) >= 50.0 * (dev + 1)
        dc = r.get("dev_cost")
        ic = r.get("infra_cost")
        if dc and hands and dev + 1 <= _f(r.get("room")):
            cand.append(((0.3 * _f(r.get("base")) + 0.8) * agg / (_f(dc.get("res")) + 1), "develop", p, dc))
        elif ic and inf < imax and (hands or _f(r.get("yield_now")) >= 1.0 * (inf + 1)):
            cand.append((0.3 * _f(r.get("yield_now")) / (_f(ic.get("res")) + 1), "build", p, ic))
    if res > 3000:
        first = {"res": 30.0, "steel": 6.0}
        ymin = 1.0 if res < 10000 else (0.6 if res < 50000 else 0.5)
        firstdev = {"res": 50.0, "coal": 8.0}
        for p, pr in provs.items():
            if pr.get("owner") != "me" or p in seen or p in busy or p in border or not pr.get("supplied"):
                continue
            y = _f(pr.get("yield_now"))
            if _f(pr.get("people")) >= 50.0 and _f(pr.get("integ")) > 0.6:
                cand.append(((0.3 * y + 0.6) / 51.0, "develop", p, firstdev))
            elif y >= ymin:
                cand.append((0.3 * y / 31.0, "build", p, first))
    cand.sort(key=lambda c: -c[0])
    fails = 0
    for s, kind, p, cost in cand:
        if room <= 0 or fails >= 4:
            break
        if not _afford(cost, reserve):
            continue
        if _ok(api, "%s P%d" % (kind, p)):
            _pay(cost)
            room -= 1
            api.count(kind)
        else:
            fails += 1


# ---------------------------------------------------------------- army
def _strike_ids(m):
    b = set()
    for a in m.get("atks") or []:
        b.update(a["ids"])
    for s in m.get("sea") or []:
        b.update(s["ids"])
    return b


def _busy_ids(m):
    b = _strike_ids(m)
    b.update((m.get("gar") or {}).values())
    return b


def _garrison(api, m, units, byid):
    # one unit calms a province in a few days and then goes on to the next
    gar = m.setdefault("gar", {})
    provs = _d(api, "provs")
    roving = _age(api) < 3
    free = []
    for k in list(gar.keys()):
        p = int(k)
        uid = gar[k]
        pr = provs.get(p) or {}
        u = byid.get(uid)
        if u is None:
            del gar[k]
        elif pr.get("owner") != "me" or (_f(pr.get("unrest")) < 0.05 and (roving or _f(pr.get("integ")) > 0.6)):
            del gar[k]
            free.append(uid)
        elif u["prov"] != p and not u.get("path"):
            api.cmd("move %d P%d" % (uid, p))
    if free:
        api.cmd("front " + _sel(free))
        api.count("gar_done", len(free))
    if len(gar) >= 150:
        return
    cap = _g(api, "capital")
    need = [(_f(pr.get("unrest")), p) for p, pr in provs.items()
            if pr.get("owner") == "me" and p != cap and str(p) not in gar and _f(pr.get("unrest")) >= 0.15]
    if not need:
        return
    need.sort(reverse=True)
    border = _d(api, "border")
    busy = _busy_ids(m)
    cnt = {}
    occ = set()
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
        if u["type"] != "rec" and u.get("dom", 0) == 0 and not u.get("path"):
            occ.add(u["prov"])
    pool = []
    for u in units:
        p = u["prov"]
        if u["id"] in busy or u["type"] not in ("mil", "inf", "cav") or u.get("at_sea") or u.get("fighting"):
            continue
        if u.get("garrison") or u.get("state") in BADST or _f(u.get("rdy")) < 25:
            continue
        if p in border and cnt.get(p, 0) <= 6:
            continue
        q = provs.get(p)
        if q:
            pool.append((_f(q.get("x")), _f(q.get("y0")), 0.7 if u["type"] == "mil" else 1.2, u["id"]))
    if len(pool) > 400:
        pool = pool[::len(pool) // 300]
    sent = 0
    for ur, p in need:
        if sent >= 24 or not pool:
            break
        if p in occ:
            continue
        pr = provs[p]
        x = _f(pr.get("x"))
        y = _f(pr.get("y0"))
        b = min(pool, key=lambda c: ((c[0] - x) * (c[0] - x) + (c[1] - y) * (c[1] - y)) * c[2])
        pool.remove(b)
        sent += 1
        if _ok(api, "move %d P%d" % (b[3], p)):
            gar[str(p)] = b[3]
            api.count("gar_sent")


def _nation_garrison(api, m, units):
    if _age(api) < 3:
        return
    provs = _d(api, "provs")
    need = 0
    for pr in provs.values():
        if pr.get("owner") == "me" and _f(pr.get("integ")) < 0.95:
            need += max(1, int(_f(pr.get("garrison_need"))))
    land = [u for u in units if u.get("dom", 0) == 0]
    have = sum(1 for u in land if u.get("garrison"))
    want = min(need, int((0.12 if _danger(api, m) else 0.25) * len(land))) - have
    if want <= 0:
        return
    busy = _busy_ids(m)
    border = _d(api, "border")
    c = [u for u in land if u["type"] in ("mil", "cav", "inf") and u["id"] not in busy and not u.get("garrison")
         and u["prov"] not in border and not u.get("fighting") and not u.get("at_sea")
         and u.get("state") not in BADST]
    c.sort(key=lambda u: 0 if u["type"] == "mil" else 1)
    ids = [u["id"] for u in c[:min(want, 300)]]
    if ids and _ok(api, "garrison " + _sel(ids)):
        api.count("nation_gar", len(ids))


def _refit(api, m, units):
    if not _g(api, "old_units") or PUR["res"] < 500:
        return
    rc = _d(api, "refit_cost")
    busy = _strike_ids(m)      # garrisons standing in their province may be refitted
    border = _d(api, "border")
    c = [u for u in units if u.get("old") and u.get("can_refit") and not u.get("path") and not u.get("fighting")
         and u["id"] not in busy and _f(u.get("rdy")) >= 35]
    c.sort(key=lambda u: (1 if u["prov"] in border else 0, -_f(u.get("xp"))))
    # never the whole border line at once: a refit costs 30 readiness
    lim = 1000 if PUR["res"] > 100000 else 150
    ids = []
    front = 0
    for u in c:
        if len(ids) >= lim:
            break
        if u["prov"] in border:
            if front >= 60:
                break
            front += 1
        cost = rc.get(u["type"])
        if not _afford(cost, 400):
            continue
        _pay(cost)
        ids.append(u["id"])
    if ids and _ok(api, "refit " + _sel(ids)):
        api.count("refit_batch")


def _home(provs, border, enemy, start):
    seen = set([start])
    ring = [start]
    for depth in range(4):
        nxt = []
        best = None
        for p in ring:
            for n in (provs.get(p) or {}).get("nbrs", []):
                if n in seen:
                    continue
                seen.add(n)
                q = provs.get(n)
                if not q:
                    continue
                nxt.append(n)
                if q.get("owner") == "me":
                    s = (0 if q.get("supplied") else 2) + (1 if n in border else 0) + (2 if n in enemy else 0)
                    if best is None or s < best[0]:
                        best = (s, n)
        if best:
            return best[1]
        ring = nxt
    return None


def _rest(api, m, units):
    # nobody walks into foreign land outside a planned attack, and the exhausted stand still
    t = api.t
    provs = _d(api, "provs")
    on = _d(api, "owner_name")
    pacts = _d(api, "pacts")
    border = _d(api, "border")
    busy = _busy_ids(m)
    old = m.get("rest") or {}
    rest = {}
    hold = []
    back = {}
    tot = 0.0
    n = 0
    for u in units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u["type"] == "rec":
            continue
        rdy = _f(u.get("rdy"))
        tot += rdy
        n += 1
        i = u["id"]
        if i in busy or u.get("state") in ("routing", "refitting"):
            continue
        k = str(i)
        own = (provs.get(u["prov"]) or {}).get("owner")
        path = u.get("path")
        dest = path[-1] if path else None
        down = (provs.get(dest) or {}).get("owner") if dest is not None else None
        if own == "enemy":
            if on.get(u["prov"]) not in pacts and down != "me":
                back.setdefault(u["prov"], []).append(i)
                rest[k] = t
        elif own == "me":
            if down == "enemy" and on.get(dest) not in pacts:
                hold.append(i)
                rest[k] = t
            elif k in old:
                if rdy < 65 and t - old[k] <= 240:
                    rest[k] = old[k]
            elif path and rdy < (15 if u.get("garrison") else 35):
                hold.append(i)
                rest[k] = t
    m["rest"] = rest
    m["tired"] = bool(n > 50 and tot / n < 45)
    if hold:
        api.cmd("hold " + _sel(hold))
    if back:
        enemy = _d(api, "enemy")
        for p, ids in back.items():
            q = _home(provs, border, enemy, p)
            if q is not None:
                api.cmd("move %s P%d" % (_sel(ids), q))
                api.count("rest_back", len(ids))


def _pick_victim(api, m, units):
    t = api.t
    if t - m.get("vic_t", -9999) < 240:
        return
    m["vic_t"] = t
    if _threat(api) > 0.8 or m.get("falling") or m.get("tired") or _over(api) > OVER_VICTIM:
        m["victim"] = None
        api.count("victim_none")
        return
    on = _d(api, "owner_name")
    fr = _d(api, "fronts")
    pacts = _d(api, "pacts")
    lands = {}
    for f in on.values():
        lands[f] = lands.get(f, 0) + 1
    army = sum(_f(u.get("str")) for u in units if u.get("dom", 0) == 0 and u["type"] not in ("rec", "mil"))
    ban = m.setdefault("vban", {})
    cur = m.get("victim")
    if cur and t - m.get("last_take", t) > 1200:
        ban[cur] = t
        m["last_take"] = t
        cur = None
        api.count("victim_ban")
    if cur and _f((fr.get(cur) or {}).get("seen_str")) <= 0.9 * army and cur in fr:
        return
    openstr = dict((f, _f((d or {}).get("seen_str"))) for f, d in fr.items() if f not in pacts)
    best = None
    for f, d in fr.items():
        d = d or {}
        seen = _f(d.get("seen_str"))
        c = len(d.get("provs") or [])
        if c < 1 or lands.get(f, 0) > _f(m.get("own")) or seen > 0.7 * army:
            continue
        if t - ban.get(f, -99999) < 2400:
            continue
        if sum(v for g, v in openstr.items() if g != f) > 0.35 * army:
            continue
        rem = 0.0
        if f in pacts:
            en = pacts[f].get("ends")
            if en is None:
                continue
            rem = max(0.0, _f(en) - t)
            if rem > 1500 or t + rem > END - 300:
                continue
        s = c * army / (army + 1.5 * seen + 1.0) / (1.0 + rem / 400.0)
        if best is None or s > best[0]:
            best = (s, f, rem)
    m["victim"] = best[1] if best else None
    if best:
        m["last_take"] = t + best[2]
        api.count("victim_new")


def _attacks(api, m, units, byid):
    t = api.t
    atks = m.setdefault("atks", [])
    wars = _l(api, "wars")
    vic = m.get("victim")
    if not atks and not wars and not vic:
        return
    provs = _d(api, "provs")
    enemy = _d(api, "enemy")
    pacts = _d(api, "pacts")
    on = _d(api, "owner_name")
    keep = []
    for a in atks:
        ids = [i for i in a["ids"] if i in byid]
        if not ids:
            continue
        tgt = a["tgt"]
        pr = provs.get(tgt) or {}
        sel = _sel(ids)
        if (pr.get("owner") == "me" and tgt not in enemy) or on.get(tgt) in pacts:
            if pr.get("owner") == "me" and a["st"] == "go":
                api.count("taken")
                m["last_take"] = max(t, m.get("last_take", t))
            api.cmd("front " + sel)
            continue
        es = _f((enemy.get(tgt) or {}).get("str"))
        us = [byid[i] for i in ids]
        mine = sum(_f(u["str"]) for u in us)
        rd = sum(_f(u.get("rdy")) for u in us) / len(us)
        if a["st"] == "prep":
            bon = max(_f(u.get("bonus")) for u in us)
            if t - a["t0"] >= 150 or mine < 1.8 * es:
                api.cmd("front " + sel)
                api.count("prep_drop")
                continue
            if rd >= 70 and (bon >= 32 or (t - a["t0"] >= 60 and bon >= 25)):
                if _g(api, "missiles") and tgt in enemy and PUR["res"] > 5000 and PUR["rare"] > 200 and PUR["oil"] > 500:
                    if _ok(api, "strike P%d" % tgt):
                        _pay({"res": 260, "oil": 40, "rare": 12})
                api.cmd("move %s P%d" % (sel, tgt))
                a["st"] = "go"
                a["t1"] = t
                api.count("launch")
        else:
            lost = es > (40 if len(ids) == 1 else 1.2 * mine)
            if t - a["t1"] > 84 or lost or (len(ids) > 1 and rd < 25):
                api.cmd("front " + sel)
                api.count("called_off")
                continue
        a["ids"] = ids
        keep.append(a)
    m["atks"] = atks = keep
    if t % 12:
        return
    foes = set(wars)
    if vic:
        foes.add(vic)
    foes = set(f for f in foes if f not in pacts)
    big = sum(1 for a in atks if len(a["ids"]) > 1)
    maxb = 4 if m.get("falling") else (24 if len(units) > 3000 else 10)
    if not foes or big >= maxb or _over(api) > OVER_ATTACK:
        return
    tgts = set(a["tgt"] for a in atks)
    cands = set()
    for p in _d(api, "border"):
        for n in (provs.get(p) or {}).get("nbrs", []):
            if on.get(n) in foes and n not in tgts and (provs.get(n) or {}).get("visible"):
                cands.add(n)
    if not cands:
        return
    busy = _busy_ids(m)
    by = {}
    for u in units:
        if (u["id"] in busy or u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison")
                or u["type"] in ("rec", "mil") or u.get("state") in BADST):
            continue
        by.setdefault(u["prov"], []).append(u)
    fit = {}
    for p, us in by.items():
        # nobody attacks out of empty stores
        if _f((provs.get(p) or {}).get("stock")) < 200:
            continue
        g = [u for u in us if _f(u["str"]) >= 60 and _f(u.get("rdy")) >= 65]
        g.sort(key=lambda u: -_f(u["str"]))
        fit[p] = g[:max(0, len(us) - max(2, len(us) // 5))]
    scored = []
    used = set()
    snatched = 0
    for tgt in cands:
        q = provs[tgt]
        fort = _f(q.get("fort"))
        src = [n for n in q.get("nbrs", []) if (provs.get(n) or {}).get("owner") == "me" and fit.get(n)]
        if not src:
            continue
        e = enemy.get(tgt)
        if e is None:
            # an empty province, forts or not, falls to whoever walks in
            if snatched < 6 and not m.get("falling"):
                fr = [u for n in src for u in fit[n] if u["id"] not in used and u["type"] not in HEAVY]
                if fr:
                    one = max(fr, key=lambda u: 1 if u["type"] == "cav" else 0)
                    if _ok(api, "move %d P%d" % (one["id"], tgt)):
                        used.add(one["id"])
                        atks.append({"tgt": tgt, "ids": [one["id"]], "st": "go", "t0": t, "t1": t})
                        snatched += 1
                        api.count("snatch")
            continue
        es = _f(e.get("str"))
        pool = [u for n in src for u in fit[n]]
        mys = sum(_f(u["str"]) for u in pool)
        guns = sum(1 for u in pool if u["type"] in ("art", "eng", "rkt"))
        tdf = TDM.get(str(q.get("terrain", "p"))[:1], 1.0) * (1.25 if q.get("city") else 1.0) * (1.0 + 0.25 * fort)
        need = 2.4 * es * tdf * (1.4 if fort >= 3 else 1.0)
        if len(src) < 2:
            need *= 1.3
        if fort >= 1 and guns < 2:
            need *= 1.4
        if mys < need or (fort >= 3 and guns < 8):
            continue
        s = min(6.0, mys / (need + 1.0)) + 0.3 * len(src) + (2.0 if on.get(tgt) == vic else 0.0)
        s += (0.5 if q.get("city") else 0.0) + 0.05 * _f(q.get("y"))
        scored.append((s, tgt, pool, need))
    scored.sort(key=lambda c: -c[0])
    started = 0
    for s, tgt, pool, need in scored:
        if started >= min(4, maxb - big):
            break
        pool = [u for u in pool if u["id"] not in used]
        guns = [u for u in pool if u["type"] in HEAVY]
        foot = [u for u in pool if u["type"] not in HEAVY]
        want = max(1.6 * need, 600.0)
        take = []
        have = 0.0
        while (guns or foot) and have < want and len(take) < 120:
            for src in (foot, guns, foot):
                if src:
                    u = src.pop(0)
                    take.append(u["id"])
                    have += _f(u["str"])
        if have < need or len(take) < 2:
            continue
        if _ok(api, "prepare %s P%d" % (_sel(take), tgt)):
            atks.append({"tgt": tgt, "ids": take, "st": "prep", "t0": t, "t1": t})
            used.update(take)
            started += 1
            api.count("prepare")


def _overseas(api, m, units, byid):
    t = api.t
    provs = _d(api, "provs")
    keep = []
    for s in m.get("sea") or []:
        ids = [i for i in s["ids"] if i in byid]
        if not ids:
            continue
        mine = (provs.get(s["tgt"]) or {}).get("owner") == "me"
        if mine or t - s["t0"] > 480:
            land = [i for i in ids if not byid[i].get("at_sea")]
            if land:
                api.cmd("expand " + _sel(land))
            if not mine:
                m.setdefault("sea_bad", {})[str(s["tgt"])] = t
            continue
        s["ids"] = ids
        keep.append(s)
    m["sea"] = keep
    if len(keep) >= 4 or not _f(_g(api, "transport_speed")) or PUR["res"] < 1500:
        return
    if _over(api) > 0.25 or _threat(api) > 0.8 or m.get("falling"):
        return
    bad = m.setdefault("sea_bad", {})
    tg = set(s["tgt"] for s in keep)
    c = []
    for p, z in _d(api, "overseas").items():
        pr = provs.get(p)
        if not pr or pr.get("owner") != "neutral" or p in tg or t - bad.get(str(p), -99999) < 3000:
            continue
        loc = _f(pr.get("locals"))
        if loc > 20:
            loc /= 100.0
        c.append((_f(z) + 0.5 * loc - 0.5 * _f(pr.get("fert")) + (2.0 if pr.get("harsh") else 0.0), p, loc))
    if not c:
        return
    s, p, loc = min(c)
    busy = _busy_ids(m)
    border = _d(api, "border")
    x = _f(provs[p].get("x"))
    y = _f(provs[p].get("y0"))
    pool = []
    for u in units:
        if (u["type"] in ("inf", "cav", "mtn", "grn") and u["id"] not in busy and not u.get("path")
                and not u.get("at_sea") and not u.get("fighting") and not u.get("garrison")
                and u["prov"] not in border and _f(u["str"]) >= 80 and u.get("state") not in BADST):
            q = provs.get(u["prov"]) or {}
            pool.append(((_f(q.get("x")) - x) ** 2 + (_f(q.get("y0")) - y) ** 2, u["id"]))
    n = max(4, min(12, int(3 * loc + 2)))
    if len(pool) < n:
        return
    pool.sort()
    ids = [i for d, i in pool[:n]]
    if _ok(api, "move %s P%d" % (_sel(ids), p)):
        m["sea"].append({"tgt": p, "ids": ids, "t0": t})
        api.count("sea_go")
    else:
        bad[str(p)] = t


def _assign(api, m, units):
    danger = _danger(api, m)
    fw = "6 0.15" if danger else "4 0.3"
    if m.get("fw") != fw and _ok(api, "frontweights " + fw):
        m["fw"] = fw
    busy = _busy_ids(m)
    rest = m.get("rest") or {}
    over = _over(api)
    grow = not danger and over < 0.35 and bool(_l(api, "neutral_border"))
    stop = over >= 0.45 or m.get("falling")
    ex = []
    fr = []
    sc = []
    for u in units:
        i = u["id"]
        if u.get("dom", 0) != 0 or i in busy or u.get("at_sea"):
            continue
        if u.get("expand"):
            if stop and u["type"] != "rec":
                fr.append(i)
            continue
        if u.get("front") or u.get("explore") or u.get("garrison") or u.get("path"):
            continue
        if u.get("plan", -1) not in (-1, None) or u.get("state") == "refitting" or str(i) in rest:
            continue
        if u["type"] == "rec":
            sc.append(i)
        elif grow and u["type"] not in ("art", "atg", "mil", "rkt"):
            ex.append(i)
        else:
            fr.append(i)
    if sc and _l(api, "unexplored"):
        api.cmd("explore " + _sel(sc))
    if ex:
        api.cmd("expand " + _sel(ex))
    if fr:
        api.cmd("front " + _sel(fr) + ("" if m.get("fmax") else " max165"))
        m["fmax"] = 1


def _war_fronts(api):
    # {faction at war: (key points of our provinces facing it, seen strength, our strength)}
    if "_wf" not in G:
        provs = _d(api, "provs")
        w = {}
        for f, d in _d(api, "fronts").items():
            d = d or {}
            if d.get("relation") != "war":
                continue
            pts = [(_f(provs[p].get("x")), _f(provs[p].get("y0"))) for p in (d.get("provs") or []) if p in provs]
            if pts:
                w[f] = (pts, _f(d.get("seen_str")), _f(d.get("str")))
        G["_wf"] = w
    return G["_wf"]


def _near(pts, x, y):
    return min((a - x) * (a - x) + (b - y) * (b - y) for a, b in pts)


def _split(api, m, units):
    # with wars at both ends of the realm, men stay with the front they are close to
    t = api.t
    war = _war_fronts(api)
    named = m.setdefault("vsf", [])
    gone = [f for f in named if f not in war]
    busy = _busy_ids(m)
    if gone:
        ids = [u["id"] for u in units if u.get("front") and not u.get("expand") and u["id"] not in busy]
        if ids:
            api.cmd("front " + _sel(ids))
        m["vsf"] = named = []
        m["vs"] = {}
    asg = m.setdefault("vs", {})
    live = set(str(u["id"]) for u in units)
    for k in list(asg.keys()):
        if k not in live or t - asg[k][1] > 480:
            del asg[k]
    if len(war) < 2:
        return
    provs = _d(api, "provs")
    border = _d(api, "border")
    cache = {}
    bound = {}
    for u in units:
        a = asg.get(str(u["id"]))
        if a:
            bound[a[0]] = bound.get(a[0], 0.0) + _f(u.get("str"))
    send = {}
    for u in units:
        i = u["id"]
        p = u["prov"]
        if (u.get("dom", 0) != 0 or u["type"] == "rec" or not u.get("front") or u.get("expand") or i in busy
                or str(i) in asg or p in border or u.get("fighting") or u.get("at_sea") or u.get("state") in BADST):
            continue
        if p not in cache:
            q = provs.get(p)
            if not q:
                continue
            x = _f(q.get("x"))
            y = _f(q.get("y0"))
            cache[p] = min((_near(w[0], x, y), f) for f, w in war.items())[1]
        f = cache[p]
        pts, seen, mine = war[f]
        if seen < 0.8 * mine or bound.get(f, 0.0) > 1.3 * seen:
            continue
        bound[f] = bound.get(f, 0.0) + _f(u.get("str"))
        send.setdefault(f, []).append(i)
    for f, ids in send.items():
        if _ok(api, "front %s vs %s" % (_sel(ids), f)):
            for i in ids:
                asg[str(i)] = [f, t]
            if f not in named:
                named.append(f)
            api.count("vs_sent", len(ids))


# ---------------------------------------------------------------- recruiting
def _recruit(api, m, units):
    uc = _d(api, "unit_costs")
    if PUR["mp"] < 14:
        return
    b = _d(api, "budget")
    gross = max(1.0, _f(b.get("income")))
    net = _f(b.get("net"))
    nat = b.get("net_after_training")
    danger = _danger(api, m)
    fnet = (min(net, _f(nat)) if nat is not None else net) - _f(b.get("supply_cost")) + _trade_income(api)
    res = PUR["res"]
    days = min(500.0, (END - api.t) / 24.0 + 5.0)
    if danger:
        ok = res + min(200.0, days) * min(fnet, 0.0) > 1500
    else:
        ok = (res > 6000 and res + days * min(fnet, 0.0) > 4000) or (res > 1000 and fnet > 0.15 * gross)
    if not ok:
        api.count("rec_stop_budget")
        return
    if len(units) > min(20000, 150 * max(1, len(_d(api, "border"))) + 1200 + res / 60.0):
        api.count("rec_stop_size")
        return
    provs = _d(api, "provs")
    cd = _d(api, "city_dist")
    cap = _g(api, "capital")
    # the war front where we are most outnumbered
    weak = None
    for f, w in _war_fronts(api).items():
        r = w[1] / (w[2] + 500.0)
        if r > 1.0 and (weak is None or r > weak[0]):
            weak = (r, f)
    cs = []
    for c in _l(api, "cities"):
        if (provs.get(c) or {}).get("supplied"):
            d = cd.get(c)
            cs.append(((6.0 if d is None else _f(d)) + (2.5 if c == cap else 0.0), c))
    if not cs:
        return
    cs.sort(reverse=True)
    cities = [c for d, c in cs if d >= 3.0][:4] or [cs[0][1]]
    if weak:
        pts = _war_fronts(api)[weak[1]][0]
        safe = [c for d, c in cs if d >= 2.0]
        safe.sort(key=lambda c: _near(pts, _f(provs[c].get("x")), _f(provs[c].get("y0"))))
        if safe:
            cities = safe[:3]
    reserve = 1300.0 if danger else max(900.0, 0.8 * _f(m.get("save")))
    can = set(_l(api, "can_raise"))
    stock = _f(_d(api, "stock").get("oil"))
    oil = stock > 60 * max(5.0, _f(_g(api, "fuel_per_day")))
    cnt = {}
    for u in units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    # men are scarce and money is not: guns give the most fire for a man
    more_guns = _men_short(api) and cnt.get("art", 0) < 0.4 * len(units)
    lim = 40
    if danger:
        lim = 100 if (weak and weak[0] > 2.0 and res > 8000) else 60
    total = min(lim, 3 + int(max(0.0, res - reserve) / 200.0))
    if res > 200000:
        total = 150
    # a few larger orders instead of many small ones
    batch = max(1, total // 4)
    while total > 0:
        k = m.get("rk", 0)
        m["rk"] = k + 1
        n = min(batch, total)
        total -= n
        ty = "inf"
        if "rec" in can and cnt.get("rec", 0) < 2:
            ty = "rec"
            n = 1
        elif "cav" in can and cnt.get("cav", 0) < 40 and not danger and k % 3 == 0:
            ty = "cav"
        else:
            r = k % 6
            opts = ()
            if r in (2, 5):
                opts = ("rkt", "art")
            elif r in (0, 3):
                opts = ("mec", "arm", "grn")
            elif r == 4:
                opts = ("hvt", "arm", "grn")
            if more_guns and r in (0, 3, 4):
                opts = opts + ("art",)
            for x in opts:
                if x in can and (oil or x not in OILK):
                    ty = x
                    break
        while n > 0 and not _afford(uc.get(ty), reserve, n):
            n //= 2
        if n <= 0:
            if ty == "inf":
                break
            ty = "inf"
            n = 1
            if not _afford(uc.get(ty), reserve, n):
                break
        if not _ok(api, "recruit %s %d P%d" % (ty, n, cities[k % len(cities)])):
            api.count("rec_fail")
            break
        _pay(uc.get(ty), n)
        cnt[ty] = cnt.get(ty, 0) + n
        api.count("rec_" + ty, n)


def _ships(api, m, units):
    if "shp" not in _l(api, "can_raise") or PUR["res"] < 2500:
        return
    provs = _d(api, "provs")
    co = [c for c in _l(api, "cities") if (provs.get(c) or {}).get("coast") and provs[c].get("supplied")]
    if not co:
        return
    have = sum(1 for u in units if u["type"] == "shp")
    if have >= min(12, len(co) // 2 + 1):
        return
    uc = _d(api, "unit_costs").get("shp")
    if _afford(uc, 2000) and _ok(api, "recruit shp 1 P%d" % co[(api.t // 48) % len(co)]):
        _pay(uc)
        api.count("ship")


def _run(api, name, fn, *args):
    try:
        fn(api, *args)
    except Exception:
        api.count("err_" + name)


def tick(api):
    G.clear()
    PUR.clear()
    m = api.mem
    t = api.t
    PUR["res"] = _f(_g(api, "res"))
    PUR["mp"] = _f(_g(api, "mp"))
    st = _d(api, "stock")
    for k in GOODS:
        PUR[k] = _f(st.get(k))
    units = _l(api, "units")
    byid = dict((u["id"], u) for u in units)
    h = t % 24
    day = t // 24
    if not m.get("v1200"):
        # out of debt at once: the stores are full
        m["v1200"] = 1
        _run(api, "market", _market, m)
    # light work every call, heavy work spread over the four calls of a day
    _run(api, "offers", _offers, m)
    _run(api, "research", _research, m)
    if h == 0:
        _run(api, "watch", _watch, m)
        _run(api, "victim", _pick_victim, m, units)
        _run(api, "diplo", _diplo, m)
        _run(api, "market", _market, m)
        if day % 2 == 0:
            _run(api, "policy", _policy, m)
    elif h == 6:
        if day % 2 == 0:
            _run(api, "depots", _depots, m)
            _run(api, "roads", _roads, m)
        else:
            _run(api, "economy", _economy, m)
    elif h == 12:
        _run(api, "garrison", _garrison, m, units, byid)
        if day % 2 == 0:
            _run(api, "nation", _nation_garrison, m, units)
    else:
        _run(api, "refit", _refit, m, units)
        _run(api, "split", _split, m, units)
        if day % 2 == 0:
            _run(api, "overseas", _overseas, m, units, byid)
        else:
            _run(api, "ships", _ships, m, units)
    _run(api, "attacks", _attacks, m, units, byid)
    if t % 12 == 0:
        _run(api, "rest", _rest, m, units)
    else:
        _run(api, "assign", _assign, m, units)
        _run(api, "recruit", _recruit, m, units)
```
