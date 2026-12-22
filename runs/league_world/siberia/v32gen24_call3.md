The real problem is Germania: about 230,000 strength seen against our 7,400, and 65 provinces lost to it. The front order keeps marching our men along a moving border, so they arrive at readiness 0 and stumble into lost provinces; every recent assault failed. Rested, dug-in men earlier held at 1:4.

Changes:
- Against an overwhelming enemy the front order is dropped. Units stand on a few strong, fortified sites (capital, depots, hills), wounded go to rear depots, and paths into enemy land are cancelled.
- No attacks on such an enemy; elsewhere attacks count nearby enemy reserves.
- Germania is offered pacts, and poor border land in exchange for a truce.
- Idle res goes into development that yields manpower, higher bids for men, castles and refits.
- Pact renewal continues.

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
ADMIN = (80, 110, 150, 210, 290, 380, 480)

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

def _capped(api, extra=0):
    # at twice the administrable number the realm starts to break up: stay below it
    pe = api.people or {}
    adm = _f(pe.get("admin", 0))
    if adm <= 0: return False
    return _f(pe.get("provinces", 0)) + extra >= 1.93 * adm

PRI = ["farming", "conscription", "inf.weapons", "inf.protection", "art.weapons", "industry",
       "logistics", "staffwork", "medicine", "drill", "discipline", "mining",
       "fieldworks", "art.protection", "cav.weapons", "drilling", "refining",
       "cav.protection", "inf.mobility", "cav.mobility", "arm.weapons", "mec.weapons",
       "rkt.weapons", "hvt.weapons", "grn.weapons", "grn.protection", "mec.protection",
       "arm.protection", "hvt.protection", "art.mobility"]

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]

DVAL = {
    "roads": 5, "irrigation": 4, "iron_working": 4, "horse_riding": 3.5, "siege_engines": 8,
    "galleys": 2.5, "masonry": 2,
    "crop_rotation": 6, "pikes_crossbows": 4, "trebuchet": 3.5, "sailing": 3, "stirrup": 3,
    "castles": 2, "hillmen": 1.5,
    "banking": 6, "gunpowder": 5, "matchlock": 5, "navigation": 4, "grenadiers": 2.5,
    "dragoons": 2.5, "ships_of_the_line": 1.5,
    "steam_power": 7, "rifling": 5, "steel_guns": 5, "railways": 4, "sanitation": 3,
    "vaccination": 3, "public_schooling": 3, "field_engineering": 2.5, "ironclads": 1,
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
    return _threat(api) > 1.0 or bool(m.get("falling")) or bool(m.get("foes"))

def _foes(api, m):
    # those at war with us who are far too strong to be met in the open
    t = api.t
    pacts = api.pacts or {}
    now = []
    for f, d in (getattr(api, "fronts", None) or {}).items():
        d = d or {}
        if d.get("relation") != "war" or f in pacts: continue
        if _f(d.get("seen_str", 0)) > 1.5 * _f(d.get("str", 0)) + 500: now.append(f)
    if now:
        m["foes"] = now
        m["foe_t"] = t
    elif m.get("foes"):
        if t - m.get("foe_t", -999) >= 72: m["foes"] = []
        else: m["foes"] = [f for f in m["foes"] if f not in pacts]
    foes = set(m.get("foes") or [])
    nd = {}
    if foes:
        on = api.owner_name or {}
        provs = api.provs
        cur = []
        for p, pr in provs.items():
            if pr.get("owner") != "me": continue
            for n in pr.get("nbrs", []):
                if on.get(n) in foes:
                    nd[p] = 1
                    cur.append(p)
                    break
        for d in (2, 3, 4, 5):
            nxt = []
            for p in cur:
                for n in provs[p].get("nbrs", []):
                    if n not in nd and (provs.get(n) or {}).get("owner") == "me":
                        nd[n] = d
                        nxt.append(n)
            cur = nxt
    NEAR.clear()
    NEAR.update(nd)

# my provinces -> steps to the land of an overwhelming enemy (1-5), made anew in every call
NEAR = {}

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
            if m.get("foes") and d == "castles": v = 6.0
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

def _siege_ready(api, m):
    # no war of choice against dug-in armies before there are guns
    if m.get("siege_ok"): return True
    guns = sum(1 for u in api.units if u["type"] in ("art", "rkt"))
    if guns >= 20 or api.t > 7000:
        m["siege_ok"] = 1
        m["vic_t"] = -9999
        m["last_take"] = api.t
        api.count("siege_ready")
        return True
    return False

def _pick_victim(api, m):
    t = api.t
    if t < 900: return
    if not _siege_ready(api, m):
        m["victim"] = None
        return
    if m.get("foes"):
        # one overwhelming war is enough
        m["victim"] = None
        m["last_take"] = t
        return
    if _capped(api):
        # no room to rule more land: make peace with everybody and wait for the next age
        if m.get("victim"): api.count("victim_drop_cap")
        m["victim"] = None
        m["last_take"] = t
        return
    if "last_take" not in m: m["last_take"] = t
    if t - m.get("vic_t", -9999) < 300: return
    m["vic_t"] = t
    if _threat(api) > 0.8:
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
    cur = m.get("victim")
    ban = m.setdefault("vban", {})
    stale = t - m.get("last_take", t) >= 900
    fr = getattr(api, "fronts", None) or {}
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
        if c < 2: continue
        if t - _f(ban.get(f, -99999)) < 2400: continue
        rem = 0.0
        pc = api.pacts.get(f)
        if pc:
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

def _mass(api, units, m):
    # most of the front order stands on the victim's border once its pact is about to lapse
    t = api.t
    vic = m.get("victim")
    fr = getattr(api, "fronts", None) or {}
    on_now = False
    if vic and vic in fr and not _danger(api, m):
        pc = api.pacts.get(vic)
        if not pc:
            on_now = True
        else:
            en = pc.get("ends")
            on_now = en is not None and _f(en) - t < 96
    mv = m.get("mv")
    busy = _busy_ids(m)
    if mv and (not on_now or mv[0] != vic):
        old = set(mv[1])
        ids = [u["id"] for u in units if u["id"] in old and u["id"] not in busy and u.get("front")
               and not u.get("expand")]
        if ids: api.cmd("front " + ",".join(map(str, ids)))
        m["mv"] = None
        m["ms_t"] = -999
        api.count("mass_end")
    if not on_now or t - m.get("ms_t", -999) < 72: return
    m["ms_t"] = t
    here = set((fr.get(vic) or {}).get("provs") or [])
    other = set()
    for f, d in fr.items():
        if f != vic: other.update((d or {}).get("provs") or [])
    pool = []
    for u in units:
        if u["id"] in busy or not u.get("front") or u.get("expand"): continue
        if u["type"] == "rec" or u.get("dom", 0) != 0 or u.get("at_sea") or u.get("fighting"): continue
        if u.get("state") in ("routing", "shaken", "refitting"): continue
        k = 0 if u["prov"] in here else (2 if u["prov"] in other else 1)
        if u["type"] == "mil": k += 3
        pool.append((k, u["id"]))
    if len(pool) < 10: return
    pool.sort()
    ids = [i for k, i in pool[:int(0.7 * len(pool))]]
    r = api.cmd("front %s vs %s" % (",".join(map(str, ids)), vic))
    if r.startswith("ok"):
        m["mv"] = [vic, ids]
        api.count("mass")
    else:
        api.count("mass_fail")

GOOD = ("steel", "coal", "rubber", "rare", "oil")
CHEAP = ("res",)

def _fair(o):
    tg = o.get("they_give") or {}
    yg = o.get("you_give") or {}
    for k in yg:
        if k not in CHEAP: return False
    for k in tg:
        if str(k).startswith("P"): return False
    # men are what this realm lacks: they are worth more than goods
    got = sum(_f(v) for k, v in tg.items() if k in GOOD) + 4.0 * _f(tg.get("mp", 0))
    if got <= 0: return False
    give = sum(_f(v) for v in yg.values())
    return give <= 3.0 * got

def _diplo(api, m):
    vic = m.get("victim")
    thr = _threat(api)
    try:
        for o in api.offers_in:
            k = o.get("kind")
            if k in ("pact", "alliance") and (o.get("frm") != vic or thr > 0.8 or m.get("falling")):
                r = api.cmd("accept %s" % o["id"])
                if r.startswith("ok"): api.count("pact_in")
            elif k in ("trade", "supply") and _fair(o):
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
    out = set()
    try:
        for o in api.offers_out:
            if o.get("kind") in ("pact", "alliance"): out.add(o.get("to"))
    except Exception:
        pass
    # those on our border first, then those whose pact ends soonest
    fr = getattr(api, "fronts", None) or {}
    todo = []
    for f in api.met:
        if f == vic and thr <= 0.8 and not m.get("falling"): continue
        left = 0.0
        pc = api.pacts.get(f)
        if pc:
            en = pc.get("ends")
            if en is None or _f(en) - api.t > 90: continue
            left = _f(en) - api.t
        if f in out: continue
        todo.append((0 if f in fr else 1, left, f))
    todo.sort()
    for a, b, f in todo[:12]:
        api.cmd("offer %s pact 720" % f)

def _appease(api, m):
    # land that changes hands by agreement brings a truce: offer poor border land for it
    foes = [f for f in (m.get("foes") or []) if f in api.met and f not in api.pacts]
    t = api.t
    if not foes or t - m.get("ap_t", -999) < 48: return
    m["ap_t"] = t
    pend = set()
    for o in (api.offers_out or []):
        if o.get("kind") == "trade": pend.add(o.get("to"))
    on = api.owner_name or {}
    deps = api.depots or {}
    sites = set(m.get("sites") or [])
    for f in foes[:2]:
        if t - m.get("ap_say", -999) >= 240:
            m["ap_say"] = t
            api.cmd("say %s Siberia asks for peace. We will not attack you, and we offer border land for a truce and a lasting pact." % f)
        if f in pend: continue
        best = None
        for p, d in NEAR.items():
            if d != 1 or p in deps or p in sites or p == api.capital: continue
            pr = api.provs.get(p) or {}
            if pr.get("city"): continue
            if not any(on.get(n) == f for n in pr.get("nbrs", [])): continue
            v = _f(pr.get("y", 0)) + _f(pr.get("people")) / 50.0
            if best is None or v < best[0]: best = (v, p)
        if best is None: continue
        r = api.cmd("offer %s trade P%d for 1 res" % (f, best[1]))
        api.count("land_offer" if r.startswith("ok") else "land_offer_fail")

def _buy_men(api, m):
    # money is plenty, men are not: offer res for manpower to those we have a pact with
    t = api.t
    if t - m.get("bm_t", -999) < 72: return
    m["bm_t"] = t
    if PUR["res"] < 8000 + _f(m.get("save", 0)) or PUR["mp"] > 1500: return
    try:
        if sum(1 for o in api.offers_out if o.get("kind") == "trade" and o.get("to") in api.pacts) >= 3: return
    except Exception:
        return
    vic = m.get("victim")
    names = sorted(f for f in api.met if f != vic and f in api.pacts)
    if not names: return
    k = int(m.get("bm_k", 0))
    for j in range(min(3, len(names))):
        f = names[(k + j) % len(names)]
        # alternate the size and the price, somebody may like one of them
        men, res = ((100, 2000), (50, 750), (150, 2400))[(k // 3) % 3]
        if PUR["res"] - res < 3000: break
        r = api.cmd("offer %s trade %d res for %d mp" % (f, res, men))
        if r.startswith("ok"):
            PUR["res"] -= res
            api.count("men_offer")
        else:
            api.count("men_offer_fail")
    m["bm_k"] = k + 3

def _market(api, m):
    if api.t - m.get("mk_t", -999) < 24: return
    m["mk_t"] = api.t
    if not api.met: return
    mk = getattr(api, "market", None) or {}
    fuel = _f(getattr(api, "fuel_per_day", 0))
    keep = {"steel": 2500.0, "oil": 3000.0 + 90.0 * fuel, "rare": 1200.0, "coal": 2000.0, "rubber": 1200.0}
    buy_at = dict((g, 0.15 * k) for g, k in keep.items())
    if PUR["res"] > 15000:
        # rich: goods are worth more than money, later ages need them
        for g in keep: keep[g] *= 5.0
        buy_at["coal"] = 600.0
        buy_at["steel"] = 600.0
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
        elif st < buy_at[g] and PUR["res"] > 6000:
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
    if t < 30 or t - m.get("dp_t", -999) < 12: return
    deps = api.depots or {}
    pe = api.people or {}
    rich = PUR["res"] > 20000
    well = PUR["res"] > 3000 + _f(m.get("save", 0))
    maxd = 110 if rich else 50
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
    if pending >= (3 if well else 1): return
    # each depot lets us administer 10 more provinces, up to the age's own number again
    base = ADMIN[_age_ix(getattr(api, "age", "ancient"))]
    adm = max(1.0, _f(pe.get("admin", 0)) + 10.0 * pending)
    held = _f(pe.get("provinces", 0))
    admin_need = well and held > 0.92 * adm and len(deps) * 10 < base
    if not over and not admin_need and len(deps) >= 2: return
    dc = getattr(api, "depot_cost", 150)
    cost = _f(dc.get("res", 150)) if isinstance(dc, dict) else _f(dc)
    if cost <= 0: cost = 150
    if PUR["res"] < cost + 60: return
    m["dp_t"] = t
    provs = api.provs
    danger = set(api.border)
    # no new depot in the path of an overwhelming enemy
    danger.update(p for p, d in NEAR.items() if d <= 4)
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
        if d.get("exposed") or fd == 1 or NEAR.get(p, 9) <= 3:
            w = 1
        elif fd == 2:
            w = 3
        elif fd == 3:
            w = 5
        else:
            w = 7
        if p == api.capital and NEAR.get(p, 9) > 3: w += 3
        if int(_f(d.get("weight", 1))) != w:
            r = api.cmd("depot P%d %d" % (p, w))
            if r.startswith("ok"): api.count("depot_w")

def _infra(api, m):
    t = api.t
    if t < 200 or t - m.get("inf_t", -999) < (48 if PUR["res"] > 10000 else 96): return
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
    lim = 24 if PUR["res"] > 15000 else 8
    price = 60.0 if kind == "rail" else 18.0
    goals = [d for d in (api.depots or {}).keys() if d != cap]
    if PUR["res"] > 10000 and not m.get("foes"):
        # rich: carry the lines on to the border, the victim's side first, then the worst fed
        vf = (getattr(api, "fronts", None) or {}).get(m.get("victim")) or {}
        vp = [p for p in (vf.get("provs") or []) if (provs.get(p) or {}).get("supplied")]
        goals += vp[:12]
        weak = []
        for p in api.border:
            pr = provs.get(p) or {}
            if pr.get("owner") == "me" and pr.get("supplied"):
                weak.append((_f(pr.get("stock", 0)), p))
        weak.sort()
        goals += [p for s, p in weak[:12] if p not in vp]
    for d in goals:
        try:
            pth = api.path(cap, d)
        except Exception:
            pth = None
        if not pth: continue
        for i in range(len(pth) - 1):
            a, b = pth[i], pth[i + 1]
            if have.get((a, b), 0) >= lvl: continue
            if NEAR.get(a, 9) <= 2 or NEAR.get(b, 9) <= 2: continue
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

def _dev_gain(base, dev, agg, ppl):
    # res a day one more level brings after its upkeep; hands = share of the level its people can work
    hands = 1.0 if ppl is None else max(0.0, min(1.0, _f(ppl) / 50.0 - dev))
    return (0.1 + 0.9 * hands) * (0.3 * base + 0.8) * agg * 0.55 - 0.12 * (2.0 * dev + 1.0)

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
    elif res > 15000: wcap = max(wcap, 80)
    elif res > 8000: wcap = max(wcap, 30)
    if wcap > 200: wcap = 200
    if len(works) >= wcap: return
    reserve = 400 if t < 600 else 800
    if t > 300: reserve = max(reserve, _f(m.get("save", 0)))
    if _danger(api, m): reserve = max(reserve, 5000)
    border = set(api.border) if res < 50000 else set()
    # nothing is built for an overwhelming enemy to take
    border.update(p for p, d in NEAR.items() if d <= 3)
    # development raises manpower too: when men are short and money is not, that counts
    mpv = 5.0 if PUR["mp"] < 1000 and res > 6000 and inc > 60 else 0.0
    # a work must pay itself back well before the end of the war
    days = max(0.0, min(900.0, 0.6 * (END - t) / 24.0))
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
        base = _f(r.get("base", 0))
        val = (0.3 * base + 0.8) * agg
        dev = _f(r.get("dev", 0))
        ppl = pr.get("people")
        hands = ppl is None or _f(ppl) >= 50.0 * (dev + 1)
        dc = r.get("dev_cost"); ic = r.get("infra_cost")
        g = _dev_gain(base, dev, agg, ppl) + mpv * 0.12 * _f(pr.get("mp", 0))
        if dc and dev + 1 <= _f(r.get("room", 0)) and g * days > _f(dc.get("res", 100)):
            cand.append((g / (_f(dc.get("res", 100)) + 1), "develop", p, dc))
        elif ic and _f(r.get("infra", 0)) < 3:
            if hands or res > 15000:
                cand.append((0.3 * val / (_f(ic.get("res", 60)) + 1), "build", p, ic))
    if res > 3000:
        # land with no works at all is not in api.economy
        zero = {"res": 30.0, "steel": 6.0}
        first = {"res": 50.0, "coal": 8.0}
        for p, pr in api.provs.items():
            if p in listed or p in busy or p in border: continue
            if pr.get("owner") != "me" or not pr.get("supplied"): continue
            y = _f(pr.get("y", 0))
            g = _dev_gain(y, 0.0, _f(pr.get("agg", 1)) or 1.0, _f(pr.get("people"))) + mpv * 0.12 * _f(pr.get("mp", 0))
            if g * days > 50.0:
                cand.append((g / 51.0, "develop", p, first))
                continue
            if res < 50000 and (y < 0.8 or pr.get("harsh")): continue
            cand.append((0.25 * (0.3 * y + 0.3) / 31.0, "build", p, zero))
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

    def choose(area, what):
        if pol.get(area) == what or what not in (can.get(area) or []): return False
        r = api.cmd("policy %s %s" % (area, what))
        if r.startswith("ok"):
            pol[area] = what
            api.count("pol_" + what)
            return True
        return False

    choose("family", "equality")
    # thin land beside crowded land: let settlers in and keep them on the soil
    choose("borders", "open")
    known = set(getattr(api, "known", None) or [])
    if "sanitation" not in known: choose("settle", "rural")
    over = _f(pe.get("over", 0))
    if over < 0.05 and not _danger(api, m):
        choose("rule", "assimilate")
    elif over > 0.4:
        choose("rule", "direct")
    if _f(api.income) > 3 * _f(pe.get("health_cost", 0)) + 50:
        choose("health", "public")
    sv = pol.get("service")
    if sv == "standard":
        if api.mp < 3000 and api.res > 8000:
            choose("service", "mass")
        elif api.t > 6000 and api.mp > 60000:
            choose("service", "light")
    elif sv == "mass":
        if api.mp > 20000 or api.res < 3000: choose("service", "standard")
    elif sv == "light":
        if api.mp < 6000: choose("service", "standard")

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

def _op_ids(m):
    busy = set()
    for a in m.get("atks", []):
        busy.update(a["ids"])
    for s in m.get("sea", []):
        busy.update(s["ids"])
    return busy

def _line_ids(m):
    # men posted to a strong point or healing in the rear
    return set(int(k) for k, v in (m.get("line") or {}).items() if v != -1)

def _busy_ids(m):
    busy = _op_ids(m)
    busy.update((m.get("gar") or {}).values())
    busy.update(_line_ids(m))
    return busy

def _garrison(api, m, units):
    gar = m.setdefault("gar", {})
    if api.t - m.get("gr_t", -999) < 24: return
    m["gr_t"] = api.t
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
    lining = bool(m.get("lining"))
    for k in list(gar.keys()):
        p = int(k); uid = gar[k]
        u = byid.get(uid)
        pr = provs.get(p) or {}
        if not u or pr.get("owner") != "me":
            del gar[k]
            if u: api.cmd(("hold %d" if lining else "front %d") % uid)
            continue
        if _f(pr.get("unrest", 0)) < 0.03:
            # calm: free the man, he is sent back when unrest is up again
            api.cmd(("hold %d" if lining else "front %d") % uid)
            del gar[k]
            api.count("gar_done")
            continue
        if u["prov"] == p and not u.get("path") and u.get("state") not in ("ready", "defending", "digging", "refitting"):
            api.cmd("hold %d" % uid)
        elif u["prov"] != p and not u.get("path"):
            api.cmd("move %d P%d" % (uid, p))
    gmax = 260 if PUR["res"] > 100000 else 130
    if len(gar) >= gmax: return
    border = set(api.border)
    need = []
    for p, pr in provs.items():
        if pr.get("owner") != "me": continue
        if NEAR.get(p, 9) <= 2: continue
        ur = _f(pr.get("unrest", 0))
        if ur >= 0.3 and str(p) not in gar and p != api.capital:
            need.append((ur, p))
    if not need: return
    need.sort(reverse=True)
    need = need[:(40 if gmax > 130 else 25)]
    busy = _busy_ids(m)
    occ = set(u["prov"] for u in units if u["type"] != "rec" and u.get("dom", 0) == 0 and not u.get("path"))
    cnt = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    pool = [u for u in units if u["id"] not in busy and u["type"] in ("inf", "mil", "cav")
            and u.get("dom", 0) == 0 and not u.get("at_sea") and not u.get("fighting")
            and u.get("state") not in ("routing", "shaken", "assault", "refitting")
            and (u["prov"] not in border or cnt.get(u["prov"], 0) > (2 if lining else 6))]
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
            if u["type"] == "mil": d *= 0.4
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
            if land: api.cmd(("front " if m.get("xstop") else "expand ") + ",".join(map(str, land)))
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
    if PUR["res"] < 1500 or _threat(api) > 0.8 or m.get("falling") or m.get("foes"): return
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
    if not danger and _f(getattr(api, "old_units", 0)) > 0.3 * max(1, len(api.units)) and res < 60000 and api.t > 3000:
        api.count("rec_stop_refit")
        return False, net, gross
    # days the bank must still carry a negative balance: never longer than the war lasts
    days = min(500.0, (END - api.t) / 24.0 + 5.0)
    if danger:
        api.count("threat")
        if res > 6000 and res + min(400.0, days) * min(fnet, 0.0) > 3000:
            api.count("bank_spend")
            return True, net, gross
        if net < 0.05 * max(gross, 1.0) or share > 0.85:
            api.count("rec_stop_net")
            return False, net, gross
        return True, net, gross
    if res > 20000 and res + days * min(fnet, 0.0) > 10000:
        api.count("bank_spend")
        return True, net, gross
    # a full purse carries a bigger army, as long as the balance stays above zero
    if res > 6000 and fnet > 0.08 * max(gross, 1.0):
        api.count("bank_spend")
        return True, net, gross
    if net < 0.25 * max(gross, 1.0) or share > 0.6:
        api.count("rec_stop_net")
        return False, net, gross
    return True, net, gross

def _can_pay(uc, reserve, n=1):
    if not uc: return False
    for kk in ("steel", "oil", "rare"):
        if _f(uc.get(kk, 0)) * n > PUR[kk]: return False
    if PUR["res"] - _f(uc.get("res", 9)) * n < reserve: return False
    # some manpower stays for replacements
    if PUR["mp"] < _f(uc.get("mp", 9)) * n + 40: return False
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
    danger = _danger(api, m)
    if t < 3000 and "art" not in can and not danger:
        # manpower is short: keep it for the first guns
        api.count("rec_save_mp")
        return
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
            extra = int(res // (1500.0 if danger else 3000.0))
            cap = max(cap, min(extra, 60 if danger else 40))
    top = 60 if danger else 40
    if cap > top: cap = top
    chunk = 4 if cap >= 20 else 1
    gun_goal = max(30, len(units) // 8)
    # a gun takes less than half the men of a spearman: with money to spare raise more of them
    if res > 8000 and PUR["mp"] < 1000: gun_goal = max(gun_goal, int(0.33 * len(units)))
    made = 0
    while made < cap:
        if PUR["res"] < reserve + 8: break
        k = m.get("rk", 0); m["rk"] = k + 1
        r6 = k % 6
        n = chunk
        if "rec" in can and cnt.get("rec", 0) < (5 if t < 300 else 3) and (t < 1500 or api.unexplored):
            ty = "rec"; n = 1
        elif "art" in can and not danger and cnt.get("art", 0) + cnt.get("rkt", 0) < gun_goal and r6 not in (2, 5):
            ty = "art"
        elif "cav" in can and not danger and api.neutral_border and not m.get("xstop") and cnt.get("cav", 0) < min(400, 15 + t // 25) and thr < 1.0:
            ty = "cav"
        else:
            opts = []
            if armour_seen and "atg" in can and r6 == 1 and k % 12 == 1: opts.append("atg")
            if r6 in (2, 5):
                for x in ("rkt", "art"):
                    if x in can and (x not in OILK or oil_ok):
                        if cnt.get("art", 0) + cnt.get("rkt", 0) < 0.4 * len(units): opts.append(x)
                        break
            if r6 in (0, 3):
                for x in ("mec", "arm", "mot", "grn"):
                    if x in can and (x not in OILK or oil_ok): opts.append(x); break
            if r6 == 4:
                for x in (("hvt", "arm", "grn") if danger else ("hvt", "arm", "grn", "cav")):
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
        made += n
        api.count("raised_" + ty, n)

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
    # men on garrison duty stand still in supplied land: they can be re-equipped too
    busy = _op_ids(m)
    ids = []
    budget = PUR["res"] - (500 if PUR["res"] < 100000 else 20000)
    cands = []
    for u in units:
        if not u.get("old") or u["id"] in busy: continue
        if u.get("can_refit") is False: continue
        if u.get("fighting") or u.get("at_sea"): continue
        if u.get("path"): continue
        if u.get("state") in ("assault", "defending", "routing", "refitting", "moving"): continue
        # beside an overwhelming enemy only well rested men give up 30 readiness
        if _f(u.get("rdy", 0)) < (80 if NEAR.get(u["prov"], 9) == 1 else 35): continue
        pr = api.provs.get(u["prov"])
        if not pr or pr.get("owner") != "me" or not pr.get("supplied"): continue
        pri = 0 if u["prov"] not in near else 1
        cands.append((pri, -_f(u.get("xp", 0)), u["id"], u))
    cands.sort(key=lambda c: (c[0], c[1], c[2]))
    lim = 2000 if PUR["res"] > 100000 else 400
    total = {"res": 0.0, "steel": 0.0, "oil": 0.0, "rare": 0.0}
    for pri, _, _i, u in cands:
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
        ids.append(u["id"])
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

def _attacks(api, units, m):
    t = api.t
    atks = m.setdefault("atks", [])
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
    foes = set(m.get("foes") or [])
    gar = set((m.get("gar") or {}).values())
    gar.update(_line_ids(m))
    for s in m.get("sea", []):
        gar.update(s["ids"])
    on = api.owner_name or {}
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
        if on.get(tgt) in api.pacts:
            # a pact was made meanwhile
            api.cmd("front " + sel)
            api.count("atk_pact")
            continue
        if on.get(tgt) in foes:
            # hopeless: the men are needed on the strong points (see _line)
            api.cmd("hold " + sel)
            api.count("atk_foe_off")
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
            if t - a["t1"] > 84 or not alive or (len(ids) > 1 and ard < 25):
                api.cmd("front " + sel)
                api.count("called_off")
                continue
        a["ids"] = ids
        keep.append(a)
    atks[:] = keep
    big = [a for a in atks if len(a["ids"]) > 1]
    rich = PUR["res"] > 100000 or len(units) > 8000
    MAXB = 32 if rich else 14
    if foes: MAXB = 3
    if t < 150 or len(big) >= MAXB: return
    if _capped(api, len(atks)):
        api.count("atk_capped")
        return
    # a fallen realm hands over much land at once: only when there is room to rule it
    nocap = set((getattr(api, "enemy_capitals", None) or {}).values()) if _capped(api, 45) else set()
    vic = m.get("victim")
    busy = set(gar)
    for a in atks:
        busy.update(a["ids"]); busy.add(-a["tgt"])
    byprov = {}
    for u in units:
        if u["id"] in busy or u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("state") in ("routing", "shaken", "refitting"): continue
        byprov.setdefault(u["prov"], []).append(u)
    # before the guns are there, or with a great war on our hands, we only hit those already at war with us
    wars = set(api.wars or [])
    waiting = not m.get("siege_ok") or bool(foes)
    cands = set()
    for p in api.border:
        pr = provs.get(p)
        if not pr: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy":
                own = on.get(n)
                if own and (own in api.pacts or own in foes): continue
                if waiting and own not in wars: continue
                if n in nocap: continue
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
        own = on.get(tgt)
        # what stands next door comes to help
        sup = 0.0
        for n in q.get("nbrs", []):
            if on.get(n) == own and n in api.enemy:
                sup += _f(api.enemy[n].get("str", 0))
        pool = []; dirs = 0; recnear = False
        for n in q.get("nbrs", []):
            pn = provs.get(n)
            if not pn or pn.get("owner") != "me": continue
            here = byprov.get(n, [])
            if any(u["type"] == "rec" for u in here): recnear = True
            here = [u for u in here if u["type"] not in ("rec", "mil") and u["id"] not in busy]
            us = [u for u in here if _f(u["str"]) >= 60 and _f(u.get("rdy", 0)) >= 65]
            us.sort(key=lambda u: -_f(u["str"]))
            us = us[:max(0, len(here) - max(2, len(here) // 5))]
            if us:
                dirs += 1
                pool.extend(us)
        if not pool: continue
        if es <= 0 and e is None:
            if snatched >= (8 if rich else 4) or fort >= 1: continue
            if sup > 0.7 * sum(_f(u["str"]) for u in pool): continue
            u = max(pool, key=lambda u: _f(u["str"]))
            r = api.cmd("move %d P%d" % (u["id"], tgt))
            if not r.startswith("ok"): continue
            atks.append({"tgt": tgt, "ids": [u["id"]], "st": "go", "t0": t, "t1": t})
            busy.add(u["id"]); busy.add(-tgt); used.add(u["id"])
            snatched += 1
            continue
        mys = sum(_f(u["str"]) for u in pool)
        nart = sum(1 for u in pool if u["type"] in ("art", "eng", "rkt"))
        if fort >= 3 and nart < 8: continue
        if fort >= 2 and nart < 6 and mys < 5 * es: continue
        terr = str(q.get("terrain", "p"))[:1]
        # guns ignore most of a fort: it counts for less the more of them there are
        gshare = min(1.0, 3.0 * nart / float(len(pool)))
        tdf = TDM.get(terr, 1.0) * (1.25 if q.get("city") else 1.0) * (1.0 + 0.25 * fort * (1.0 - 0.5 * gshare))
        need = 1.8 * es * tdf + 0.3 * sup
        if fort >= 3: need *= 1.4
        if mys < need: continue
        if fort >= 1 and nart < 2 and mys < 1.5 * need: continue
        if dirs < 2 and mys < 1.3 * need: continue
        rdy = sum(_f(u.get("rdy", 0)) for u in pool) / (100.0 * len(pool))
        heavy = sum(1 for u in pool if u["type"] in HEAVY) / float(len(pool))
        p = _pwin(api, mys, es, TDM.get(terr, 1.0), fort, q.get("city"), rdy, heavy, dirs)
        if p is not None and p < 0.45: continue
        score = mys / (need + 1.0) + 0.3 * dirs + (0.5 if recnear else 0) + 0.02 * min(nart, 40)
        if p is not None: score += 2.0 * p
        if vic and own == vic: score += 2.0
        if q.get("city"): score += 1.0
        score += 0.05 * _f(q.get("y", 0))
        # populous land is what this realm lacks
        score += min(2.0, _f(q.get("people")) / 60.0)
        scored.append((score, tgt, pool, fort >= 3, need))
    scored.sort(key=lambda s: -s[0])
    room = MAXB - len(big)
    per_tick = 10 if rich else 5
    for sc, tgt, pool, f3, need in scored:
        if started >= min(per_tick, room): break
        if _capped(api, len(atks)): break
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
            api.count("prepare")
        else:
            api.cmd("front " + sel)

def _hostile(api, p):
    pr = api.provs.get(p)
    if not pr or pr.get("owner") != "enemy": return False
    return (api.owner_name or {}).get(p) not in (api.pacts or {})

def _line(api, units, m):
    # against an overwhelming enemy the front order only wears men out by marching:
    # stand on a few strong points instead, dig in, rest, and heal the wounded in the rear
    t = api.t
    foes = m.get("foes")
    line = m.setdefault("line", {})
    provs = api.provs
    off = _op_ids(m)
    off.update((m.get("gar") or {}).values())
    men = [u for u in units if u["id"] not in off and u["type"] != "rec" and u.get("dom", 0) == 0
           and not u.get("at_sea") and not u.get("expand")]
    if not foes:
        if m.get("lining"):
            m["lining"] = 0
            line.clear()
            m["sites"] = []
            ids = [u["id"] for u in men if not u.get("front") and u.get("state") != "refitting"]
            if ids: api.cmd("front " + ",".join(map(str, ids)))
            api.count("line_end")
        return
    if not m.get("lining"):
        m["lining"] = 1
        m["site_t"] = -999
        api.count("line_start")
    alive = set(str(u["id"]) for u in men)
    for k in list(line.keys()):
        if k not in alive: del line[k]
    deps = api.depots or {}
    cap = api.capital
    here = {}
    for u in men: here[u["prov"]] = here.get(u["prov"], 0) + 1

    old = [p for p in (m.get("sites") or []) if (provs.get(p) or {}).get("owner") == "me"]
    want = max(3, min(12, len(men) // 28))
    if t - m.get("site_t", -999) >= 48 or len(old) < min(3, want):
        m["site_t"] = t
        cs = []
        for p, d in NEAR.items():
            pr = provs.get(p) or {}
            if p != cap and (d > 3 or not pr.get("supplied")): continue
            v = TDM.get(str(pr.get("terrain", "p"))[:1], 1.0)
            if pr.get("city"): v += 0.5
            v *= 1.0 + 0.25 * _f(pr.get("fort", 0))
            if p in deps: v += 1.0
            if p == cap: v += 5.0
            if d == 2: v += 0.4
            v += 0.02 * min(40, here.get(p, 0))
            v -= 0.05 * min(40.0, _f(pr.get("cap_dist", 10)))
            if p in old: v += 0.7
            cs.append((v, p))
        cs.sort(reverse=True)
        old = [p for v, p in cs[:want]]
        # men left where they stood are looked at again
        for k in list(line.keys()):
            if line[k] == -1: del line[k]
    m["sites"] = old
    sites = set(old)
    rears = [p for p in deps if NEAR.get(p, 9) >= 4 and (provs.get(p) or {}).get("owner") == "me"
             and _f((deps[p] or {}).get("opens_in", 0)) <= 0]
    rearset = set(rears)

    def pos(p):
        q = provs.get(p) or {}
        return _f(q.get("x", 0)), _f(q.get("y0", 0))
    spos = dict((p, pos(p)) for p in list(sites) + rears)
    fill = {}
    guns = {}
    for u in men:
        s = line.get(str(u["id"]))
        if s in sites:
            if u["type"] in HEAVY: guns[s] = guns.get(s, 0) + 1
            else: fill[s] = fill.get(s, 0) + 1
    ng = sum(1 for u in men if u["type"] in HEAVY)
    ag = max(1.0, ng / float(max(1, len(sites))))
    af = max(1.0, (len(men) - ng) / float(max(1, len(sites))))
    pactb = set()
    for f, d in (getattr(api, "fronts", None) or {}).items():
        if f not in foes: pactb.update((d or {}).get("provs") or [])
    stay = {}
    hold = []; dig = []; moves = {}
    fcap = _f(getattr(api, "fort_cap", 1))
    for u in men:
        st = u.get("state")
        if st in ("refitting", "routing"): continue
        uid = u["id"]; k = str(uid); p = u["prov"]
        mine = (provs.get(p) or {}).get("owner") == "me"
        if u.get("fighting") and mine:
            # a man in a fight on his own land stays in it, but does not advance
            if u.get("path") and st == "assault": hold.append(uid)
            continue
        stg = _f(u.get("str", 0))
        s = line.get(k)
        ok = s == -1 or s in sites or (s in rearset and stg < 80)
        if s in sites and stg < 40 and rears: ok = False
        fresh = False
        if not ok:
            fresh = True
            x, y = pos(p)
            s = -1
            if stg < 40 and rears:
                s = min(rears, key=lambda q: (spos[q][0] - x) ** 2 + (spos[q][1] - y) ** 2)
            elif mine and p in pactb and p not in NEAR and stay.get(p, 0) < 2:
                stay[p] = stay.get(p, 0) + 1
            elif sites:
                heavy = u["type"] in HEAVY
                best = None
                for q in sites:
                    d = ((spos[q][0] - x) ** 2 + (spos[q][1] - y) ** 2) ** 0.5
                    if d > 60: continue
                    full = guns.get(q, 0) / ag if heavy else fill.get(q, 0) / af
                    if q == cap: full *= 0.6
                    sc = d + 25.0 * full
                    if best is None or sc < best[0]: best = (sc, q)
                if best:
                    s = best[1]
                    if heavy: guns[s] = guns.get(s, 0) + 1
                    else: fill[s] = fill.get(s, 0) + 1
            line[k] = s
        path = u.get("path")
        if path and not fresh and not u.get("front"):
            bad = False
            if isinstance(path, (list, tuple)):
                for q in path:
                    if isinstance(q, int) and _hostile(api, q):
                        bad = True
                        break
            if not bad: continue
            api.count("path_stopped")
            hold.append(uid)
            if mine:
                line[k] = -1
                continue
        if s == -1 or s == p:
            if u.get("front") or path: hold.append(uid)
            if mine and st != "digging" and _f((provs.get(p) or {}).get("fort", 0)) < fcap:
                if s == p or p in api.border: dig.append(uid)
            continue
        # tired men rest first, unless the enemy is next door
        if mine and _f(u.get("rdy", 0)) < 25 and NEAR.get(p, 9) > 1:
            if u.get("front") or path: hold.append(uid)
            continue
        moves.setdefault((p, s), []).append(uid)
    if hold: api.cmd("hold " + ",".join(map(str, hold)))
    for (p, s), ids in moves.items():
        try:
            pth = api.path(p, s)
        except Exception:
            pth = None
        sel = ",".join(map(str, ids))
        if not pth or any(_hostile(api, q) for q in pth if q != p):
            api.cmd("hold " + sel)
            for i in ids: line[str(i)] = -1
            api.count("line_no_way")
            continue
        r = api.cmd("move %s P%d" % (sel, s))
        api.count("line_move" if r.startswith("ok") else "line_move_fail", len(ids))
    if dig: api.cmd("fortify " + ",".join(map(str, dig)))

def _expand_switch(api, units, m):
    # free land is taken only while the realm can still rule it
    over = _f((api.people or {}).get("over", 0))
    busy = _busy_ids(m)
    if over >= 0.85:
        if not m.get("xstop"): api.count("expand_stop")
        m["xstop"] = 1
        ids = [u["id"] for u in units if u.get("expand") and u["id"] not in busy and not u.get("fighting")]
        if ids: api.cmd("front " + ",".join(map(str, ids)))
    elif m.get("xstop") and over < 0.70:
        m["xstop"] = 0
        api.count("expand_go")
        if api.neutral_border and not _danger(api, m):
            ids = [u["id"] for u in units if u["type"] == "cav" and u["id"] not in busy
                   and not u.get("fighting") and not u.get("at_sea")
                   and u.get("state") not in ("routing", "shaken", "refitting")]
            if ids: api.cmd("expand " + ",".join(map(str, ids)))

def _assign(api, units, m):
    busy = _busy_ids(m)
    danger = _danger(api, m)
    lining = bool(m.get("lining"))
    exp_ids = []; front_ids = []; scout_ids = []
    for u in units:
        if u["id"] in busy: continue
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u.get("path") or u.get("plan", -1) not in (-1, None): continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: scout_ids.append(u["id"])
            continue
        if lining: continue
        if api.neutral_border and not m.get("xstop") and u["type"] not in ("art", "atg", "mil", "rkt") and not danger:
            exp_ids.append(u["id"])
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
    # no calls home are left: this only keeps the alarm for falling land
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
    NEAR.clear()
    for fn, name in ((_watch, "watch"), (_foes, "foes"), (_pick_victim, "victim"), (_diplo, "diplo"),
                     (_appease, "appease"), (_market, "market"),
                     (_research, "research"), (_depots, "depots"), (_depot_weights, "weights"),
                     (_economy, "economy"), (_infra, "infra"), (_policy, "policy"), (_buy_men, "men")):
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
        _expand_switch(api, units, m)
    except Exception:
        api.count("err_expand")
    try:
        _mass(api, units, m)
    except Exception:
        api.count("err_mass")
    try:
        _line(api, units, m)
    except Exception:
        api.count("err_line")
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
