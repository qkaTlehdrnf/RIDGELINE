The constant "threat" from Siberia had switched off every attack on a defended province, even four-unit stacks. Meanwhile 9381 rare lay unsold behind a price floor. Changes:
- Rare is sold at any price, which pays for refits and recruits.
- Local attacks run under threat, but only at higher odds (forts counted, estimates padded, enemy stacks behind the target weighed). They use only the troops needed and at most half of a border stack.
- Worn assaults stop early. Past ones bled for 300-500 hours.
- A relief order clears raiders from our own provinces.
- Money is saved for the next discovery: sailing, then gunpowder, which also cures overreach.
- Mass service is allowed once the levy cap binds.

Pacts with the others are kept and renewed.

```python
NAMES = ["cascadia", "laurentia", "anahuac", "granada", "andea", "amazonia", "platina", "albion",
         "gallia", "iberia", "germania", "scandia", "sarmatia", "muscovy", "anatolia", "maghreb",
         "nilotica", "sahelia", "abyssinia", "kongo", "austral", "persia", "arabia", "hindustan",
         "turan", "siberia", "zhongyuan", "yamato", "nusantara", "oceania", "haedong"]

def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

def _tdef(pr):
    t = str(pr.get("terrain", "p"))[:1]
    return {"p": 1.0, "f": 1.25, "h": 1.5, "m": 2.0}.get(t, 1.0)

def _pwin(api, att, dfn, pr, bonus, rdy, heavy, dirs):
    md = api.model or {}
    w = md.get("w"); mu = md.get("mean"); sd = md.get("std")
    if not w or not mu or not sd:
        return 1.0 if att > 2.5 * dfn + 50 else 0.0
    x = [math.log((att + 1.0) / (dfn + 1.0)), _tdef(pr), float(pr.get("fort", 0) or 0),
         1.0 if pr.get("city") else 0.0, bonus, rdy, heavy, float(dirs)]
    z = md.get("b", 0.0)
    for i in range(min(len(w), len(x))):
        s = sd[i] if sd[i] else 1.0
        z += w[i] * (x[i] - mu[i]) / s
    return _sig(z)

def _net(api):
    b = api.budget or {}
    n = b.get("net")
    if n is None: n = api.income
    return n or 0

def _draining(api):
    return _net(api) < 0 and api.res < 20000

def _burn(api):
    # res a day the bank can add to the income for the rest of the war, 150k kept back
    days = max(60.0, (57600 - api.t) / 24.0 * 0.7)
    return max(0.0, float(api.res) - 150000.0) / days

def _defensive(api, m):
    return api.t < m.get("def_until", -1)

def _fstr(api, f):
    fr = (api.fronts or {}).get(f) or {}
    return float(fr.get("str", 0) or 0), float(fr.get("seen_str", 0) or 0)

def _seen_all(api):
    # all foreign strength seen across our borders, pact partners included
    s = 0.0
    for fr in (api.fronts or {}).values():
        s += float((fr or {}).get("seen_str", 0) or 0)
    return s

def _front_ok(api, f):
    mine, seen = _fstr(api, f)
    return mine > 0 and mine >= 1.5 * seen

def _thin(api, f, keep=False):
    # a neighbour whose border is nearly empty: a few hundred units are enough, whatever its size
    if f not in (api.fronts or {}): return False
    n = len(api.units)
    if n < (1800 if keep else 2400): return False
    over = float((api.people or {}).get("over", 0) or 0)
    if over > (0.6 if keep else 0.35): return False
    seen = _fstr(api, f)[1]
    if seen > (15000 if keep else 7500): return False
    rest = _seen_all(api) - seen
    return rest <= 100.0 * (n - 300) * (1.6 if keep else 1.25)

def _strong(api, f, keep=False):
    # may we fight a neighbour of our own size or bigger?
    if _thin(api, f, keep): return True
    if api.t < 22000 or len(api.units) < 2500: return False
    if api.res < (40000 if keep else 120000): return False
    mine, seen = _fstr(api, f)
    if mine <= 0: return False
    k = 1.6 if api.t > 50000 else 1.9
    if keep: k = 1.25
    return mine >= k * seen

def _land(api, f):
    pw = api.powers or {}
    return float((pw.get(f, {}) or {}).get("land", 0) or 0)

def _threat(api, m):
    own = max(1, m.get("own", 50))
    tg = m.get("target")
    fronts = api.fronts or {}
    for f in (api.wars or []):
        if _land(api, f) > own * 0.8 and f in fronts:
            mine, seen = _fstr(api, f)
            if f == tg and _thin(api, f, True): continue
            lim = 0.8 if f == tg else 0.5
            if seen > 200 and seen > lim * mine: return True
    for f, fr in fronts.items():
        if not fr or fr.get("relation") == "pact": continue
        if f == tg and _thin(api, f, True): continue
        mine = float(fr.get("str", 0) or 0)
        seen = float(fr.get("seen_str", 0) or 0)
        if seen > 200 and seen > 1.2 * mine: return True
    return False

def _reserve(api, m):
    # what must stay in the purse so that the next discovery can be begun in time
    if _defensive(api, m): return 1500.0
    best = None
    for d, tr in (api.tree or {}).items():
        if not tr or tr.get("status") != "open" or d in SKIP: continue
        if float(tr.get("seeped", 0) or 0) > 0.93: continue
        need = float(tr.get("res_now") or (tr.get("cost") or {}).get("res", 99999) or 99999)
        sc = PRIO.get(d, 2) / (1.0 + need / 6000.0)
        if best is None or sc > best[0]: best = (sc, need)
    if not best: return 1800.0
    need = best[1] + 400.0
    left = 0.0
    if api.discovery:
        for r in (api.research or []):
            if r[0] == api.discovery: left = float(r[2] or 0)
    net = max(0.0, float(_net(api)))
    need -= 0.4 * net * left / 24.0
    return max(1800.0, min(need, 1800.0 + 60.0 * net))

def _rcity(api):
    cities = list(api.cities or [])
    if not cities: return None
    cap = api.capital
    if cap in cities and (api.provs.get(cap, {}) or {}).get("supplied"):
        return cap
    cd = api.city_dist or {}
    best = None
    for c in cities:
        p = api.provs.get(c, {}) or {}
        if not p.get("supplied"): continue
        d = cd.get(c)
        d = 9 if d is None else d
        sc = d * 10 + float(p.get("mp", 0) or 0)
        if best is None or sc > best[0]: best = (sc, c)
    if best: return best[1]
    return None

def _afford(api, m, typ, n=1):
    c = api.unit_costs.get(typ)
    if not c: return False
    st = m["_st"]
    if st["res"] - c.get("res", 0) * n < 400: return False
    if m["_mp"] < c.get("mp", 0) * n + 10: return False
    for k in ("steel", "oil", "rare"):
        if (c.get(k, 0) or 0) * n > st.get(k, 0): return False
    return True

def _spend(m, c, n=1):
    st = m["_st"]
    for k in ("res", "steel", "oil", "rare"):
        st[k] = st.get(k, 0) - (c.get(k, 0) or 0) * n
    m["_mp"] -= (c.get("mp", 0) or 0) * n

def _recruit_gar(api, m):
    if (api.t // 6) % 2 != 0: return
    gdef = m.get("gdef", 0)
    if gdef < 10: return
    if api.res < 30000 or (_net(api) < 20 and api.res < 300000): return
    if "mil" not in (api.can_raise or []): return
    a = m.get("army0") or {}
    tot = max(1, a.get("n", len(api.units)))
    if a.get("dry", 0) / float(tot) > 0.08: return
    b = api.budget or {}
    nat = b.get("net_after_training")
    if nat is not None and nat < 15 and api.res < 300000: return
    city = _rcity(api)
    if city is None: return
    if api.res > 1000000: top = 100
    elif api.res > 300000: top = 40
    else: top = 15
    n = int(min(gdef, top))
    while n > 0 and not _afford(api, m, "mil", n):
        n = n // 2
    if n <= 0: return
    r = str(api.cmd("recruit mil %d P%d" % (n, city)))
    if r.startswith("ok"):
        _spend(m, api.unit_costs.get("mil") or {}, n)
        m["gdef"] = gdef - n
        api.count("recruit_gar_mil", n)
    else:
        api.count("recruit_gar_refused")

def _recruit(api, m):
    units = api.units
    n = len(units)
    b = api.budget or {}
    inc = float(b.get("income", 0) or 0)
    upk = float(b.get("upkeep_units", 0) or 0) + float(b.get("upkeep_in_training", 0) or 0)
    own = m.get("own", 0)
    thr = m.get("_thr", False)
    rich = api.res > 20000
    vrich = api.res > 300000
    xrich = api.res > 1000000
    burn = _burn(api)
    if n > 40:
        a = m.get("army0") or {}
        tot = max(1, a.get("n", n))
        if a.get("dry", 0) / float(tot) > (0.14 if xrich else 0.08):
            api.count("recruit_blocked"); return
        if not thr and a.get("spent", 0) / float(tot) > 0.25:
            api.count("recruit_blocked"); return
        lim = 0.55 if not rich else 0.65
        if vrich: lim = 0.85
        if xrich: lim = 1.0
        if _net(api) < 10 and not vrich: lim = 0.45
        allow = lim * inc
        if thr and rich: allow += max(burn, api.res / 250.0)
        elif vrich: allow += max(burn, api.res / 600.0)
        if inc > 0 and upk > allow:
            api.count("recruit_blocked_upkeep"); return
        nat = b.get("net_after_training")
        if not xrich and not (thr and rich) and nat is not None:
            sup = float(b.get("supply_cost", 0) or 0)
            if vrich:
                # the bank pays the difference; what the supplies cost is part of it
                if nat - sup < -burn:
                    api.count("recruit_blocked_burn"); return
            elif nat - sup < max(5, inc * 0.08):
                api.count("recruit_blocked_net"); return
        if _net(api) < 8 and api.res < 2500:
            api.count("recruit_blocked_net"); return
        # a reserve stays for the next discovery
        if m["_st"].get("res", 0) < m.get("_resv", 1800):
            api.count("recruit_saving"); return
        cap = max(250, own * 20) if rich else max(180, own * 18)
        # keep pace with the armies across the border, whatever our size
        cap = max(cap, min(own * 35, 1.1 * _seen_all(api) / 100.0))
        hard = 14000 if vrich else 6000
        if vrich: cap = max(cap, own * 28)
        if xrich:
            hard = 27000; cap = max(cap, own * 70)
        if thr and rich:
            hard = max(hard, 12000); cap = max(cap, own * 30)
        ng = m.get("ngar", 0)
        intr = b.get("in_training", 0)
        try:
            if isinstance(intr, dict): intr = sum(intr.values())
            intr = int(intr or 0)
        except Exception:
            intr = 0
        if n + intr - ng > cap or n - ng > hard:
            api.count("recruit_blocked_cap"); return
    city = _rcity(api)
    if city is None:
        api.count("recruit_no_city"); return
    if city != api.capital: api.count("recruit_alt_city")
    blk = m.setdefault("blk", {})
    can = set(api.can_raise or [])
    cnt = {}
    for u in units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    land = max(1, n)
    want = []
    if cnt.get("rec", 0) < 6: want.append("rec")
    shares = [("art", 0.16), ("arm", 0.10), ("atg", 0.05), ("cav", 0.06), ("grn", 0.09),
              ("eng", 0.04), ("mtn", 0.05), ("mec", 0.06), ("rkt", 0.06), ("hvt", 0.05)]
    if n > 15:
        for typ, sh in shares:
            if typ in can and cnt.get(typ, 0) < land * sh:
                if typ == "cav" and "arm" in can: continue
                want.append(typ)
    want.append("inf")
    want.append("mil")
    flush = api.res > 5000
    kmax = 60 if xrich else (20 if vrich else (16 if flush else 10))
    if thr:
        if xrich: kmax = 120
        elif vrich: kmax = 30
        elif flush: kmax = max(kmax, 20)
        api.count("recruit_threat")
    k = 0
    for typ in want:
        if k >= kmax: break
        if typ not in can: continue
        if api.t - blk.get(typ, -9999) < 48: continue
        if typ == "mil" and k > 0: break
        if typ == "inf": q = kmax - k
        elif typ == "rec" or typ == "mil": q = 1
        elif typ == "art" and not xrich: q = min(4, kmax - k)
        elif not xrich: q = min(2, kmax - k)
        else: q = min(5, kmax - k)
        while q > 0 and not _afford(api, m, typ, q):
            q = q // 2
        if q <= 0: continue
        r = str(api.cmd("recruit %s %d P%d" % (typ, q, city)))
        if not r.startswith("ok"):
            blk[typ] = api.t
            api.count("recruit_refused")
            continue
        _spend(m, api.unit_costs.get(typ) or {}, q)
        k += q
        api.count("recruit_" + typ, q)

def _ships(api, m):
    # a handful of warships: each keeps pirates off two harbour cities
    if (api.t // 6) % 4 != 1: return
    if "shp" not in (api.can_raise or []): return
    if api.res < 2500 or _net(api) < 30: return
    if api.t - m.get("shp_t", -9999) < 72: return
    have = sum(1 for u in api.units if u["type"] == "shp")
    if have >= (6 if api.res < 50000 else 8): return
    c = api.unit_costs.get("shp") or {}
    if float(c.get("res", 0) or 0) > 0.25 * api.res: return
    if not _afford(api, m, "shp", 1): return
    cd = api.city_dist or {}
    best = None
    for i in (api.cities or []):
        p = api.provs.get(i, {}) or {}
        if not p.get("supplied") or not p.get("coast"): continue
        d = cd.get(i)
        d = 9 if d is None else d
        if best is None or d > best[0]: best = (d, i)
    if not best: return
    m["shp_t"] = api.t
    if str(api.cmd("recruit shp 1 P%d" % best[1])).startswith("ok"):
        _spend(m, c, 1); api.count("recruit_shp")
    else:
        api.count("recruit_shp_refused")

def _escort(api, m):
    # a warship goes where our troops are on the water
    zones = {}
    ships = []
    for u in api.units:
        d = u.get("dom", 0)
        if d == 0 and u.get("at_sea"):
            zones[u["prov"]] = zones.get(u["prov"], 0) + 1
        elif u["type"] == "shp":
            ships.append(u)
    if not zones or not ships: return
    here = set(u["prov"] for u in ships)
    free = [u for u in ships if not u.get("path") and not u.get("fighting") and u["str"] >= 50 and u["prov"] not in zones]
    todo = sorted(((-c, z) for z, c in zones.items() if z not in here))
    sea = api.sea or {}
    for _, z in todo:
        if not free: break
        s = sea.get(z)
        if not s or s.get("deep") or s.get("reach") is None: continue
        zx = s.get("x", 0) or 0; zy = s.get("y0", 0) or 0
        best = None
        for u in free:
            q = sea.get(u["prov"]) or {}
            d = ((q.get("x", 0) or 0) - zx) ** 2 + ((q.get("y0", 0) or 0) - zy) ** 2
            if best is None or d < best[0]: best = (d, u)
        u = best[1]
        free.remove(u)
        if str(api.cmd("move %d P%d" % (u["id"], z))).startswith("ok"): api.count("escort")

def _disband(api, m):
    if (api.t // 6) % 4 != 1: return
    if m.get("_thr"): return
    net = _net(api)
    if net >= 0:
        m["dneg"] = 0; return
    m["dneg"] = m.get("dneg", 0) + 24
    b = api.budget or {}
    dl = b.get("days_left")
    if m["dneg"] < 72 and (dl is None or dl > 40): return
    if api.res > 60000: return
    used = set()
    for o in m["ops"].values(): used.update(o["ids"])
    cand = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["id"] in used or u["type"] == "rec": continue
        if u.get("fighting") or u.get("state") in ("assault", "defending", "routing"): continue
        sc = u["str"] + (0 if u.get("old") else 40) + (0 if u["type"] == "mil" else 15) + u.get("xp", 0) * 0.3
        cand.append((sc, u["id"]))
    cand.sort()
    upu = (b.get("upkeep_per_unit") or {}).get("inf", 0.5) or 0.5
    need = int(-net / max(0.05, upu) * 1.3) + 1
    need = max(1, min(need, 150, len(cand) // 6))
    ids = [str(i) for _, i in cand[:need]]
    if ids:
        r = api.cmd("disband %s" % ",".join(ids))
        if str(r).startswith("ok"): api.count("disband", len(ids))
        else: api.count("disband_fail")

def _unint(api, m):
    if (api.t // 6) % 4 == 0 or "unint" not in m:
        c = 0
        need = 0
        for p in api.provs.values():
            if p.get("owner") != "me": continue
            ig = p.get("integ")
            if ig is not None and ig < 0.95:
                c += 1
                g = p.get("garrison_need")
                try:
                    g = int(g) if g is not None else 1
                except Exception:
                    g = 1
                need += max(1, g)
        m["unint"] = c
        m["gneed"] = need
    return m.get("unint", 0)

def _assign(api, m):
    ops_ids = set()
    for o in m["ops"].values():
        ops_ids.update(o["ids"])
    nexp = 0; nex = 0; ngar = 0
    for u in api.units:
        if u.get("explore"): nexp += 1
        if u.get("expand"): nex += 1
        if u.get("garrison"): ngar += 1
    restless = len((api.people or {}).get("restless") or [])
    if api.res > 1000000: gcap = 10000
    elif api.res > 300000: gcap = 4000
    elif api.res > 50000: gcap = 1200
    elif api.res > 15000: gcap = 400
    else: gcap = 220
    gwant = restless * 6 + 6
    try:
        ui = _unint(api, m)
        if api.res > 15000:
            gwant = max(gwant, int(ui * 1.1), int(m.get("gneed", 0)))
        else:
            gwant = max(gwant, ui)
    except Exception:
        api.count("err_unint")
    gwant = min(gcap, gwant)
    m["gdef"] = max(0, gwant - ngar)
    thr = m.get("_thr", False)
    # above 4000 garrisons only militia is added: line infantry belongs at the front
    ginf = min(gwant, 4000)
    if thr and gwant > 300: ginf = min(ginf, gwant // 2)
    # free land is taken with fewer parties once the realm is hard to administer
    over = float((api.people or {}).get("over", 0) or 0)
    xmax = 25 if (thr or over > 0.35) else 70
    tofront = []
    for u in api.units:
        if u.get("dom", 0) != 0: continue
        if u["id"] in ops_ids: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison") or u.get("path"): continue
        if u.get("plan", -1) != -1: continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored and nexp < 4:
                api.cmd("explore %d" % u["id"]); nexp += 1
            else:
                api.cmd("front %d" % u["id"])
        elif (u["type"] == "mil" and ngar < gwant) or (u["type"] == "inf" and ngar < ginf):
            api.cmd("garrison %d" % u["id"]); ngar += 1; api.count("garrison")
        elif u["type"] in ("inf", "cav", "mot", "mtn") and api.neutral_border and nex < xmax:
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            tofront.append(u["id"])
    _back(api, m, tofront)
    m["ngar"] = ngar
    m["gdef"] = max(0, gwant - ngar)

def _back(api, m, ids):
    # units return to the front order: those of the strike force to the target's border
    if not ids: return
    f = m.get("massf")
    ms = set(m.get("massids") or []) if f and f in (api.fronts or {}) else set()
    a = [str(i) for i in ids if i in ms]
    b = [str(i) for i in ids if i not in ms]
    if a:
        if not str(api.cmd("front %s vs %s" % (",".join(a), f))).startswith("ok"):
            b += a
    if b: api.cmd("front %s" % ",".join(b))

def _mass(api, m):
    # a strike force for the border of a thinly held target, taken from the rear first
    if (api.t // 6) % 4 != 1: return
    tg = m.get("target")
    used = set()
    for o in m["ops"].values(): used.update(o["ids"])
    alive = set(u["id"] for u in api.units)
    ms = [i for i in (m.get("massids") or []) if i in alive]
    if m.get("massf") and (m["massf"] != tg or not _thin(api, tg, True)):
        m["massf"] = None
        m["massids"] = []
        ids = [str(i) for i in ms if i not in used]
        if ids: api.cmd("front %s" % ",".join(ids))
        api.count("mass_end")
        return
    if not tg or not _thin(api, tg, True): return
    m["massf"] = tg
    m["massids"] = ms
    fr = (api.fronts or {}).get(tg) or {}
    seen = _fstr(api, tg)[1]
    want = int(min(500, max(250, 4.0 * seen / 100.0)))
    if len(ms) >= 0.85 * want: return
    pts = []
    for p in (fr.get("provs") or []):
        q = api.provs.get(p) or {}
        pts.append((q.get("x", 0) or 0, q.get("y0", 0) or 0))
    if not pts: return
    border = api.border or {}
    have = set(ms)
    dist = {}
    cand = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] in ("rec", "mil"): continue
        if not u.get("front") or u.get("expand") or u.get("garrison") or u.get("explore"): continue
        if u["id"] in used or u["id"] in have or u.get("path") or u.get("fighting") or u.get("at_sea"): continue
        if u["str"] < 70: continue
        p = u["prov"]
        if p not in dist:
            q = api.provs.get(p) or {}
            x = q.get("x", 0) or 0; y = q.get("y0", 0) or 0
            dist[p] = min((x - a) ** 2 + (y - b) ** 2 for a, b in pts)
        cand.append((1 if p in border else 0, dist[p], u["id"]))
    cand.sort()
    ids = [c[2] for c in cand[:want - len(ms)]]
    if not ids: return
    r = str(api.cmd("front %s vs %s" % (",".join(str(i) for i in ids), tg)))
    if r.startswith("ok"):
        m["massids"] = ms + ids
        api.count("mass", len(ids))
    else:
        api.count("mass_refused")

def _frontcap(api, m):
    if api.t % 24 != 12: return
    hs = []
    for bp in (api.border or {}):
        h = (api.provs.get(bp, {}) or {}).get("holds")
        if h: hs.append(float(h))
    if len(hs) < 3: return
    hs.sort()
    k = 1.35 if api.res > 300000 else 1.1
    lim = int(max(40, min(500, hs[len(hs) // 3] * k)))
    old = m.get("fmax", 0)
    # every change of the limit sets the whole front marching: only for a real difference
    if old and abs(lim - old) < max(10, 0.2 * old): return
    fid = None
    ms = set(m.get("massids") or [])
    for u in api.units:
        if u.get("front") and not u.get("expand") and u.get("dom", 0) == 0 and u["id"] not in ms:
            fid = u["id"]; break
    if fid is None: return
    if str(api.cmd("front %d max%d" % (fid, lim))).startswith("ok"):
        m["fmax"] = lim; api.count("fmax_set")

def _hostile(api, prov):
    name = api.owner_name.get(prov)
    if name and name in api.pacts: return False
    return True

def _adjacent(api):
    adj = {}
    provs = api.provs
    for bp in api.border:
        pr = provs.get(bp)
        if not pr: continue
        for nb in pr.get("nbrs", []):
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy": continue
            name = api.owner_name.get(nb)
            if name:
                adj.setdefault(name, set()).add(nb)
    return adj

def _break(api, f):
    # a pact about to end is left to lapse: no name as a breaker of pacts
    e = (api.pacts.get(f) or {}).get("ends")
    if e is not None and e - api.t <= 260: return
    api.cmd("break %s" % f)
    api.count("break_pact")

def _target(api, m):
    if (api.t // 6) % 4 != 0: return
    if _defensive(api, m):
        if m.get("target"):
            m["target"] = None; api.count("target_dropped_def")
        return
    if len(api.units) < 150: return
    if _draining(api): return
    adj = _adjacent(api)
    tg = m.get("target")
    own = max(1, m.get("own", 50))
    if tg and _land(api, tg) > own * 0.8 and not _strong(api, tg, True):
        m["target"] = None; api.count("target_dropped_big"); tg = None
    if tg and tg in adj:
        if api.t - m.get("last_win", 0) < 3000 or api.t - m.get("tg_since", 0) < 3000:
            if tg in api.pacts and (api.pacts[tg] or {}).get("kind") != "truce":
                small = _land(api, tg) < own * 0.6 and _front_ok(api, tg)
                if (small or _strong(api, tg)) and not m.get("_thr"):
                    _break(api, tg)
            return
    if m.get("_thr"):
        if tg and tg not in adj: m["target"] = None
        return
    best = None
    for f, s in adj.items():
        if len(s) < 2 or (f == tg and len(adj) > 1): continue
        thin = _thin(api, f)
        land = _land(api, f)
        big = land > own * 0.6
        if big and not _strong(api, f): continue
        if not thin and not _front_ok(api, f): continue
        st = 0.0
        for p in s:
            e = api.enemy.get(p)
            if e: st += float(e.get("str", 0) or 0)
        sc = st / len(s) * (1.0 + min(land, own * 3) / own)
        if best is None or sc < best[0]: best = (sc, f, big)
    if best:
        f = best[1]
        m["target"] = f; m["tg_since"] = api.t; m["last_win"] = api.t
        api.count("new_target")
        if best[2]: api.count("new_target_big")
        if f in api.pacts:
            _break(api, f)
    elif tg and tg not in adj:
        m["target"] = None

def _need(tp):
    # strength ratio wanted before an assault: 3.0 on open plain, more for rough ground and forts
    return 3.0 * (0.6 + 0.4 * _tdef(tp)) * (1.0 + 0.2 * float(tp.get("fort", 0) or 0))

def _estr(api, p):
    # strength to reckon with in a province; a rough estimate is padded
    e = (api.enemy or {}).get(p)
    if not e: return 0.0
    s = float(e.get("str", 0) or 0)
    if s <= 0: return 0.0
    if not e.get("exact"): s = s * 1.4 + 100.0
    return s

def _ustr(u):
    return u["str"] * (0.75 if u.get("old") else 1.0)

def _fresh(api, m):
    # rested fighting units by province, those of running operations left out
    used = set()
    for o in m["ops"].values(): used.update(o["ids"])
    byprov = {}
    recs = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u["id"] in used or u["type"] == "mil": continue
        if u.get("garrison"): continue
        if u["type"] == "rec":
            if not u.get("explore"): recs.append(u)
            continue
        if u["str"] < 75 or u["rdy"] < 70 or u.get("fighting"): continue
        if u.get("state") == "refitting": continue
        byprov.setdefault(u["prov"], []).append(u)
    return byprov, recs

def _raider(api, e):
    # are the foreign units in this sighting hostile to us?
    who = e.get("who")
    if isinstance(who, (list, tuple, set)):
        ws = list(who)
    elif isinstance(who, dict):
        ws = list(who.keys())
    else:
        ws = [who]
    known = False
    for w in ws:
        name = None
        if isinstance(w, int) and 0 <= w < len(NAMES): name = NAMES[w]
        elif isinstance(w, str): name = w
        if name is None: continue
        known = True
        if name not in api.pacts: return True
    return not known and bool(api.wars)

def _relief(api, m):
    # raiders standing in our own land are thrown out by rested troops from next door
    if (api.t // 6) % 2 != 0: return
    rel = m.setdefault("rel", {})
    byprov = None
    n = 0
    for p, e in list((api.enemy or {}).items()):
        if n >= 4: break
        pr = api.provs.get(p)
        if not pr or pr.get("owner") != "me": continue
        if api.t - rel.get(p, -999) < 48: continue
        dstr = _estr(api, p)
        if dstr <= 0 or not _raider(api, e): continue
        if byprov is None: byprov = _fresh(api, m)[0]
        pick = []
        for ap in pr.get("nbrs", []):
            if (api.provs.get(ap) or {}).get("owner") != "me": continue
            us = byprov.get(ap) or []
            if len(us) < 2: continue
            us.sort(key=lambda x: -x["str"] - x["rdy"])
            pick += us[:len(us) // 2]
        here = sum(_ustr(u) for u in (byprov.get(p) or []))
        got = 0.0
        ids = []
        lim = 4.0 * dstr
        pick.sort(key=lambda x: -x["str"] - x["rdy"])
        for u in pick:
            if got + here >= lim: break
            ids.append(u["id"]); got += _ustr(u)
        if not ids or got + here < 2.2 * dstr: continue
        if str(api.cmd("move %s P%d" % (",".join(str(i) for i in ids), p))).startswith("ok"):
            rel[p] = api.t
            n += 1
            api.count("relief")
            s = set(ids)
            for ap in list(byprov.keys()):
                byprov[ap] = [u for u in byprov[ap] if u["id"] not in s]

def _ops(api, m):
    t = api.t
    byid = {u["id"]: u for u in api.units}
    provs = api.provs
    byprov, recs = _fresh(api, m)
    done = []
    for tgt, o in m["ops"].items():
        pr = provs.get(tgt, {})
        ids = [i for i in o["ids"] if i in byid]
        o["ids"] = ids
        if pr.get("owner") == "me" or not ids or t - o["start"] > 400 or not _hostile(api, tgt):
            done.append(tgt); continue
        dstr = _estr(api, tgt)
        if not o.get("go"):
            if _defensive(api, m):
                done.append(tgt); continue
            bon = [byid[i].get("bonus", 0) for i in ids]
            avg = sum(bon) / max(1, len(bon))
            rdy = sum(byid[i].get("rdy", 0) for i in ids) / max(1, len(ids))
            if t - o["start"] >= 120 or (t - o["start"] >= 36 and avg >= 40):
                att = sum(_ustr(byid[i]) for i in ids)
                if rdy < 70 or avg < 30:
                    api.count("op_abort_rdy"); done.append(tgt); continue
                if att < 0.85 * _need(pr) * dstr:
                    api.count("op_abort_odds"); done.append(tgt); continue
                if "ballistic_missiles" in (api.known or []):
                    if api.stock.get("oil", 0) > 300 and api.stock.get("rare", 0) > 100 and api.res > 50000:
                        if str(api.cmd("strike P%d" % tgt)).startswith("ok"):
                            api.count("strike")
                api.cmd("move %s P%d" % (",".join(str(i) for i in ids), tgt))
                o["go"] = t
                api.count("launch")
            continue
        run = t - o["go"]
        if o.get("empty"):
            if run > 72: done.append(tgt)
            continue
        if run < 24: continue
        live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["rdy"] >= 25]
        if run % 24 == 0:
            # worn units go back to the line, rested neighbours take their place if the odds are good
            lset = set(live)
            worn = [i for i in ids if i not in lset]
            add = []
            if not _defensive(api, m) and run <= 120:
                src = []
                for ap in pr.get("nbrs", []):
                    if provs.get(ap, {}).get("owner") != "me": continue
                    us = byprov.get(ap) or []
                    if len(us) < 4: continue
                    us.sort(key=lambda x: -x["rdy"])
                    src.append((ap, us, len(us) // 2))
                fresh = sum(_ustr(u) for _, us, k in src for u in us[:k])
                have = sum(_ustr(byid[i]) for i in live)
                if src and have + fresh >= 0.8 * _need(pr) * dstr:
                    for ap, us, k in src:
                        add += [u["id"] for u in us[:k]]
                        byprov[ap] = us[k:]
            if add:
                api.cmd("move %s P%d" % (",".join(str(i) for i in add), tgt))
                api.count("op_reinforced")
            if worn and (live or add):
                _back(api, m, worn)
            live = live + add
            if live: o["ids"] = live
        att = sum(_ustr(byid[i]) for i in live)
        if not live or att < 1.8 * dstr or run > 168:
            api.count("op_stop_odds"); done.append(tgt)
    for tgt in done:
        o = m["ops"].pop(tgt)
        ids = [i for i in o["ids"] if i in byid]
        if ids:
            _back(api, m, ids)
        if provs.get(tgt, {}).get("owner") == "me":
            api.count("op_won"); m["last_win"] = t
        else:
            api.count("op_ended")
            m.setdefault("opfail", {})[tgt] = t

    if _draining(api): return
    defn = _defensive(api, m)
    thr = m.get("_thr", False)
    tg = m.get("target")
    maxops = 6 if tg else 5
    if tg and m.get("massf") == tg: maxops = 10
    if api.res > 100000 and len(api.units) > 2000: maxops = 10 if tg else 8
    if tg and api.res > 1000000 and len(api.units) > 4000: maxops = 18
    if defn: maxops = 2
    elif thr: maxops = min(maxops, 6)
    if len(m["ops"]) >= maxops or (t // 6) % 2 != 1: return
    if len(api.units) < 15: return
    # units given to a running assault this very hour must not be picked again
    taken = set()
    for o in m["ops"].values(): taken.update(o["ids"])
    fail = m.setdefault("opfail", {})
    best = None
    seen = set()
    for bp in api.border:
        pr = provs.get(bp)
        if not pr: continue
        for nb in pr.get("nbrs", []):
            if nb in seen: continue
            seen.add(nb)
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy" or nb in m["ops"]: continue
            if not _hostile(api, nb): continue
            if t - fail.get(nb, -9999) < 240: continue
            dstr = _estr(api, nb)
            # with a target set, other enemies are only attacked where they are nearly absent
            if tg and api.owner_name.get(nb) != tg and dstr > 1000: continue
            if defn and dstr > 0: continue
            if dstr <= 0 and not tp.get("visible"): continue
            # hostile stacks next to the target will come to its help or strike back
            behind = 0.0
            for q in tp.get("nbrs", []):
                if (provs.get(q) or {}).get("owner") == "enemy" and _hostile(api, q):
                    behind += _estr(api, q)
            groups = []
            att = 0.0
            for ap in tp.get("nbrs", []):
                if provs.get(ap, {}).get("owner") != "me": continue
                us = [u for u in byprov.get(ap, []) if u["id"] not in taken]
                if not us: continue
                if len(us) == 1 and dstr > 0: continue
                us = sorted(us, key=lambda x: -_ustr(x))
                if len(us) == 1: take = us
                elif thr: take = us[:max(1, len(us) // 2)]
                else: take = us[:max(1, (len(us) * 2) // 3)]
                groups.append(take)
                att += sum(_ustr(u) for u in take)
            if not groups: continue
            need = _need(tp)
            if dstr <= 0:
                if att < 0.12 * behind: continue
                k = max(4, int(0.2 * behind / 100.0))
                pick = [u["id"] for g in groups for u in g][:k]
                sc = 5.0 + (tp.get("y", 0) or 0) - min(3.0, behind / (att + 1.0))
                if best is None or sc > best[0]:
                    best = (sc, nb, pick, True)
                continue
            if att < need * dstr or att < 0.25 * behind: continue
            # no more troops than the work asks for, drawn evenly from every side
            lim = max(2.0 * need * dstr, 0.5 * behind, 600.0)
            frac = min(1.0, lim / att)
            pick = []; a2 = 0.0; rd = 0.0; hv = 0
            for g in groups:
                k = min(len(g), int(len(g) * frac) + 1)
                for u in g[:k]:
                    pick.append(u["id"]); a2 += _ustr(u); rd += u["rdy"]
                    if u["type"] in ("art", "eng", "arm", "rkt", "hvt"): hv += 1
            nn = float(len(pick))
            if a2 < need * dstr or rd / nn < 78: continue
            p = _pwin(api, a2, dstr * _tdef(tp) * 1.1, tp, 0.45, rd / nn / 100.0, hv / nn, len(groups))
            if p < 0.7: continue
            sc = p * 4 + (tp.get("y", 0) or 0) * 0.3 + (3 if tp.get("city") else 0)
            sc += min(3.0, a2 / (dstr + 1.0) / 4.0) + 0.5 * len(groups) - min(3.0, behind / (att + 1.0))
            if best is None or sc > best[0]:
                best = (sc, nb, pick, False)
    if best:
        _, tgt, ids, empty = best
        sel = ",".join(str(i) for i in ids)
        if empty:
            api.cmd("move %s P%d" % (sel, tgt))
            m["ops"][tgt] = {"start": api.t, "ids": ids, "go": api.t, "empty": True}
        else:
            if thr: api.count("op_under_threat")
            api.cmd("prepare %s P%d" % (sel, tgt))
            m["ops"][tgt] = {"start": api.t, "ids": ids, "go": 0}
            tp = provs.get(tgt, {})
            spot = None
            for ap in tp.get("nbrs", []):
                if provs.get(ap, {}).get("owner") == "me":
                    spot = ap; break
            if spot is not None and recs:
                r = recs.pop()
                api.cmd("move %d P%d" % (r["id"], spot))
                api.count("rec_to_op")
        api.count("op_start")

def _diplo(api, m):
    tg = m.get("target")
    defn = _defensive(api, m)
    thr = m.get("_thr", False)
    for o in api.offers_in:
        k = o.get("kind")
        frm = o.get("frm")
        if k in ("pact", "alliance"):
            if frm == tg and not defn and not thr:
                api.cmd("reject %d" % o["id"]); continue
            api.cmd("accept %d" % o["id"]); api.count("acc_pact"); continue
        if k == "access":
            if frm == tg:
                api.cmd("reject %d" % o["id"])
            else:
                api.cmd("accept %d" % o["id"]); api.count("acc_access")
            continue
        yg = o.get("you_give", {}) or {}; tgv = o.get("they_give", {}) or {}
        if any(str(x).startswith("P") for x in yg):
            api.cmd("reject %d" % o["id"]); continue
        val = {"res": 1, "mp": 2, "steel": 8, "oil": 5, "rare": 3, "coal": 3, "rubber": 4}
        if api.stock.get("coal", 0) < 300: val["coal"] = 9
        if api.stock.get("rare", 0) > 3000: val["rare"] = 1.5
        if api.stock.get("steel", 0) > 4000: val["steel"] = 4
        if api.res > 100000: val["res"] = 0.4
        give = sum(val.get(a, 3) * float(b) for a, b in yg.items() if not str(a).startswith("P"))
        get = sum(val.get(a, 3) * float(b) for a, b in tgv.items() if not str(a).startswith("P"))
        ok = get > give * 1.05
        for a, b in yg.items():
            have = api.res if a == "res" else (api.mp if a == "mp" else api.stock.get(a, 0))
            if have < float(b) * 2: ok = False
        api.cmd(("accept %d" if ok else "reject %d") % o["id"])
    sent = m.setdefault("pact_sent", {})
    own = max(1, m.get("own", 50))
    if (api.t // 6) % 4 == 2:
        for f in list(api.wars or []):
            big = _land(api, f) > own * 0.8
            if not (defn or thr or big): continue
            if f == tg and not defn and not thr: continue
            if f in api.met and api.t - sent.get(f, -999) >= 96:
                api.cmd("offer %s pact" % f); sent[f] = api.t
                api.cmd("say %s Haedong seeks peace. Let our border be quiet; a pact serves us both." % f)
                api.count("peace_offer")
        # a pact is renewed in its last days, before it can lapse
        cand = []
        for f in api.met:
            if f == tg: continue
            pa = api.pacts.get(f)
            wait = 96
            if pa:
                e = pa.get("ends")
                if e is None or e - api.t > 90: continue
                wait = 24
            if api.t - sent.get(f, -999) < wait: continue
            cand.append((0 if f in (api.fronts or {}) else 1, -_land(api, f), f))
        cand.sort()
        for _, _, f in cand[:4]:
            api.cmd("offer %s pact" % f); sent[f] = api.t
            api.cmd("say %s Haedong proposes a pact and fair trade for its term." % f)
            api.count("pact_offer")
    if (api.t // 6) % 8 != 2: return
    st = api.stock
    partners = [f for f in api.pacts.keys() if f != tg and (api.pacts[f] or {}).get("kind") != "truce"]
    if (api.t // 6) % 32 == 2:
        for f in partners[:2]:
            if st.get("rare", 0) > 400 and st.get("coal", 0) < 2000:
                api.cmd("offer %s trade 60 rare for 80 coal" % f)
                api.count("trade_offer")
    if partners and st.get("coal", 0) < 150 and api.res > 2500:
        # coal is what holds back our towns
        i = m.get("coal_i", 0)
        m["coal_i"] = i + 1
        api.cmd("offer %s trade 360 res for 30 coal" % partners[i % len(partners)])
        api.count("coal_offer")
    if (api.t // 6) % 16 == 10 and st.get("steel", 0) < (3000 if api.res > 1000000 else 800) and partners:
        i = m.get("steel_i", 0)
        m["steel_i"] = i + 1
        f = partners[i % len(partners)]
        if api.res > 1000000:
            api.cmd("offer %s trade 12000 res for 500 steel" % f)
        elif api.res > 200000:
            api.cmd("offer %s trade 4000 res for 200 steel" % f)
        elif api.res > 50000:
            api.cmd("offer %s trade 1500 res for 100 steel" % f)
        elif api.res > 8000:
            api.cmd("offer %s trade 500 res for 40 steel" % f)
        if st.get("coal", 0) > 3000:
            api.cmd("offer %s trade 200 coal for 60 steel" % f)
        if st.get("rare", 0) > 3000:
            api.cmd("offer %s trade 150 rare for 60 steel" % f)
        api.count("steel_offer")
    if (api.t // 6) % 64 == 10:
        acc = set((api.economy or {}).get("access") or [])
        asent = m.setdefault("acc_sent", {})
        for f in partners:
            if f in acc or api.t - asent.get(f, -9999) < 1500: continue
            api.cmd("offer %s access" % f); asent[f] = api.t
            api.count("access_offer")
            break

def _sell(api, m):
    # surplus goods become money while money is what we lack
    if (api.t // 6) % 4 != 0: return
    if not api.met or api.res > 300000: return
    mk = api.market or {}
    st = m["_st"]
    early = str(api.age) in ("ancient", "medieval", "gunpowder")
    # goods idle for centuries go at any price; later ages use them, so more is kept
    goods = (("rare", 1500 if early else 4000, 1.2, 800), ("coal", 3000, 2.5, 400), ("oil", 3000, 2.5, 400),
             ("rubber", 600, 2.5, 400), ("steel", 4000 if early else 3000, 3.0, 400))
    for g, keep, low, most in goods:
        extra = float(st.get(g, 0) or 0) - keep
        price = float((mk.get(g) or {}).get("sell_price", 0) or 0)
        if extra < 50 or price < low: continue
        k = int(min(most, extra))
        if str(api.cmd("sell %s %d" % (g, k))).startswith("ok"):
            st[g] = st.get(g, 0) - k
            api.count("sell_" + g, k)

def _market(api, m):
    if (api.t // 6) % 4 != 2: return
    if not api.met or api.res < 2500: return
    mk = api.market or {}
    st = m["_st"]
    if api.res > 1000000:
        goods = [("steel", 6000, 1500), ("coal", 3000, 1000), ("oil", 5000, 1200), ("rubber", 1000, 300)]
    elif api.res > 300000:
        goods = [("steel", 2500, 500), ("coal", 1200, 400), ("oil", 1500, 300), ("rubber", 300, 100)]
    elif api.res > 15000:
        goods = [("coal", 400, 150), ("steel", 500, 120), ("rubber", 60, 30)]
    else:
        goods = [("coal", 200, 60), ("rubber", 40, 20)]
    frac = 0.8 if api.res > 300000 else 0.5
    for g, low, n in goods:
        info = mk.get(g) or {}
        stock = float(info.get("stock", 0) or 0)
        bp = float(info.get("buy_price", 99) or 99)
        if stock < 10 or bp > 16: continue
        if st.get(g, 0) >= low: continue
        k = int(min(n, stock * frac))
        if k < 5: continue
        if str(api.cmd("buy %s %d" % (g, k))).startswith("ok"):
            st[g] = st.get(g, 0) + k
            st["res"] = st.get("res", 0) - k * bp
            api.count("buy_" + g)

# how many working depots still add to what an age can administer
DEPMAX = {"ancient": 8, "medieval": 11, "gunpowder": 15, "industrial": 21, "great-war": 29,
          "modern": 38, "space": 48}

def _depots(api, m):
    deps = api.depots or {}
    if not deps: return
    cap = api.capital
    for p, d in deps.items():
        if d.get("opens_in", 0) > 0: continue
        fd = d.get("foreign_dist")
        if p == cap:
            w = 30 if (fd is None or fd >= 2) else 10
        elif fd is None:
            w = 2
        else:
            w = 1
        cur = d.get("weight", 1) or 1
        if w != cur:
            api.cmd("depot P%d %d" % (p, w))
    over = False
    for p, d in deps.items():
        c = d.get("capacity", 30) or 30
        if (d.get("load", 0) or 0) > 0.85 * c: over = True
    # every working depot adds 10 provinces to what the realm can administer
    pe = api.people or {}
    adm = float(pe.get("admin", 0) or 0)
    load = float(pe.get("load", 0) or 0)
    admin_short = adm > 0 and load > 0.9 * adm and len(deps) < DEPMAX.get(str(api.age), 12)
    opening = sum(1 for d in deps.values() if (d.get("opens_in", 0) or 0) > 0)
    maxd = 32 if api.res > 1000000 else (22 if api.res > 100000 else 16)
    maxd = max(maxd, DEPMAX.get(str(api.age), 12))
    if not (over or admin_short) or len(deps) >= maxd or api.res < 450: return
    if opening >= (3 if admin_short and api.res > 1500 else 1): return
    pts = [(api.provs.get(p, {}).get("x", 0), api.provs.get(p, {}).get("y0", 0)) for p in deps]
    # a rich realm may put a depot two steps behind the border, where the army needs it
    deep = api.res < 100000
    best = None
    for i, p in api.provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or i in deps: continue
        if p.get("harsh") or i in api.border: continue
        bad = False
        for nb in p.get("nbrs", []):
            q = api.provs.get(nb, {})
            if q.get("owner") == "enemy": bad = True; break
            if deep:
                for nb2 in q.get("nbrs", []):
                    if api.provs.get(nb2, {}).get("owner") == "enemy": bad = True; break
            if bad: break
        if bad: continue
        d = min((p.get("x", 0) - x) ** 2 + (p.get("y0", 0) - y) ** 2 for x, y in pts)
        sc = d * (2.0 if p.get("city") else 1.0)
        if best is None or sc > best[0]: best = (sc, i, d)
    if best and best[2] > (30 if admin_short else 120):
        if str(api.cmd("depot P%d 1" % best[1])).startswith("ok"):
            m["_st"]["res"] = m["_st"].get("res", 0) - 150
            api.count("depot")
            if admin_short: api.count("depot_admin")

def _links(api, m):
    if (api.t // 6) % (4 if api.res > 100000 else 16) != (3 if api.res > 100000 else 7): return
    if api.res < 3000 or (_net(api) < 10 and api.res < 150000): return
    known = set(api.known or [])
    deps = [d for d in (api.depots or {}) if d != api.capital]
    if not deps: return
    kind = None
    if "railways" in known and m["_st"].get("steel", 0) > 600 and api.res > 20000:
        kind = "rail"
    elif "roads" in known:
        kind = "road"
    if not kind: return
    tried = m.setdefault("ltried", {})
    i = m.get("link_i", 0)
    for j in range(len(deps)):
        d = deps[(i + j) % len(deps)]
        key = "%s:%d" % (kind, d)
        if api.t - tried.get(key, -99999) < 4000: continue
        m["link_i"] = i + j + 1
        r = str(api.cmd("%s P%d P%d" % (kind, api.capital, d)))
        if r.startswith("ok"):
            api.count("link_" + kind)
            if "already" in r: tried[key] = api.t
        else:
            tried[key] = api.t
        return

def _front_roads(api, m):
    # a road from the nearest depot to a border province: more supplies arrive, troops march faster
    if api.res < 15000 or (_net(api) < 10 and api.res < 150000): return
    if "roads" not in (api.known or []): return
    deps = [(d, api.provs.get(d, {}).get("x", 0), api.provs.get(d, {}).get("y0", 0))
            for d, v in (api.depots or {}).items() if not (v.get("opens_in", 0) or 0)]
    if not deps: return
    tried = m.setdefault("frtried", {})
    top = 8 if api.res > 300000 else (3 if api.res > 50000 else 1)
    n = 0
    for bp in (api.border or {}):
        if n >= top: break
        if api.t - tried.get(bp, -99999) < 3000: continue
        p = api.provs.get(bp) or {}
        if p.get("owner") != "me" or not p.get("supplied"): continue
        x = p.get("x", 0); y = p.get("y0", 0)
        best = None
        for d, dx, dy in deps:
            q = (dx - x) ** 2 + (dy - y) ** 2
            if best is None or q < best[0]: best = (q, d)
        tried[bp] = api.t
        n += 1
        if best[1] == bp: continue
        if str(api.cmd("road P%d P%d" % (best[1], bp))).startswith("ok"):
            api.count("front_road")
        else:
            api.count("front_road_refused")

PRIO = {"roads": 9, "crop_rotation": 10, "banking": 10, "steam_power": 11, "railways": 9,
        "iron_working": 7, "pikes_crossbows": 7, "matchlock": 8, "rifling": 10, "machine_guns": 12,
        "assault_rifles": 12, "masonry": 6, "castles": 3, "siege_engines": 6, "gunpowder": 10,
        "steel_guns": 7, "heavy_artillery": 7, "combustion": 6, "tanks": 6, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 4, "stirrup": 5, "dragoons": 2, "grenadiers": 2,
        "field_engineering": 4, "hillmen": 3, "trebuchet": 9, "rocket_artillery": 5,
        "heavy_armour": 5, "composite_armour": 5, "flight": 3, "jet_engines": 3, "rocketry": 4,
        "satellites": 3, "galleys": 8, "sailing": 9, "navigation": 8, "irrigation": 8,
        "public_schooling": 6, "sanitation": 7, "vaccination": 6, "fertiliser": 8,
        "green_revolution": 7, "ballistic_missiles": 4, "guided_weapons": 2, "antibiotics": 5}

SKIP = ("contraception",)

LINES = ["logistics", "farming", "medicine", "inf.protection", "inf.weapons", "industry", "mining",
         "conscription", "discipline", "art.weapons", "staffwork", "drill", "fieldworks",
         "refining", "drilling", "art.protection", "art.mobility", "inf.mobility",
         "arm.weapons", "arm.protection", "hvt.weapons", "rkt.weapons", "mec.weapons",
         "cav.weapons", "cav.protection", "mtn.weapons",
         "mtn.protection", "eng.protection", "grn.weapons", "grn.protection", "cav.mobility",
         "atg.weapons", "mec.protection", "hvt.protection", "rkt.protection"]

def _try_line(api, m, busy):
    for line in LINES:
        tc = api.tech.get(line)
        if not tc or tc.get("status") != "open": continue
        if line in busy: continue
        cost = tc.get("cost") or {}
        ok = True
        for k, v in cost.items():
            have = m["_st"].get("res", 0) - 600 if k == "res" else m["_st"].get(k, 0)
            if have < v: ok = False
        if ok and str(api.cmd("research %s" % line)).startswith("ok"):
            for k, v in cost.items():
                m["_st"][k] = m["_st"].get(k, 0) - v
            api.count("research_line"); busy.add(line); return True
    return False

def _research(api, m):
    if len(api.research) >= 2: return
    tree = api.tree or {}
    busy = set(r[0] for r in api.research)
    disc_running = any(r[0] in tree for r in api.research)
    nlines = sum(1 for r in api.research if r[0] not in tree)
    net = _net(api)
    if not disc_running:
        cands = []
        scale = 6000.0 + 0.15 * max(0.0, float(api.res))
        for d, tr in tree.items():
            if not tr or tr.get("status") != "open" or d in busy or d in SKIP: continue
            need = tr.get("res_now") or (tr.get("cost") or {}).get("res", 99999)
            seep = float(tr.get("seeped", 0) or 0)
            if seep > 0.93: continue
            sc = PRIO.get(d, 2) * (1.0 + 1.5 * seep) / (1.0 + need / scale)
            cands.append((-sc, d, need))
        cands.sort()
        for _, d, need in cands[:4]:
            if api.res - need >= 300 and (net > 0 or api.res - need > 3000):
                if str(api.cmd("research %s" % d)).startswith("ok"):
                    api.count("disc"); busy.add(d); disc_running = True
                    m["_st"]["res"] = m["_st"].get("res", 0) - need
                    break
    if len(busy) >= 2 or nlines >= 1: return
    if api.res < 1500 or (net < 5 and api.res < 100000): return
    if not disc_running and api.res < 5000: return
    _try_line(api, m, busy)

def _refit(api, m):
    if (api.t // 6) % 2 != 1: return
    st = m["_st"]
    resv = m.get("_resv", 1800)
    # old models are renewed before new units are raised, but not at the cost of the next discovery
    floor = 800.0 if resv <= 1800 else (0.7 * resv if api.discovery else resv)
    if st.get("res", 0) < floor + 50 or not api.old_units: return
    if _draining(api): return
    rf = m.setdefault("rf", {})
    rich = api.res > 20000
    kmax = 200 if api.res > 1000000 else (120 if api.res > 200000 else (80 if rich else 60))
    k = 0
    rcm = api.refit_cost or {}
    inops = set()
    for o in m["ops"].values(): inops.update(o["ids"])
    border = api.border or {}
    cand = []
    for u in api.units:
        if not u.get("old") or not u.get("can_refit"): continue
        if u["id"] in inops or u["rdy"] < 55: continue
        if api.t - rf.get(u["id"], -9999) < 240: continue
        cand.append((0 if u["prov"] in border else 1, 1 if u["type"] == "mil" else 0, u["id"], u["type"]))
    cand.sort()
    for _, _, uid, typ in cand:
        if k >= kmax: break
        rc = rcm.get(typ) or {}
        if any(st.get(x, 0) < (rc.get(x, 0) or 0) + 1 for x in ("steel", "oil", "rare") if (rc.get(x, 0) or 0) > 0): continue
        if st.get("res", 0) - (rc.get("res", 0) or 0) < floor: break
        r = api.cmd("refit %d" % uid)
        if str(r).startswith("ok"):
            k += 1; api.count("refit")
            for x in ("res", "steel", "oil", "rare"):
                st[x] = st.get(x, 0) - (rc.get(x, 0) or 0)
        else:
            rf[uid] = api.t
            api.count("refit_fail")
            if "steel" in str(r) or "oil" in str(r): break
    if len(rf) > 3000:
        m["rf"] = dict((a, b) for a, b in rf.items() if api.t - b < 240)

def _policy(api, m):
    if (api.t // 6) % 16 != 5: return
    pe = api.people or {}
    cc = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    if "equality" in (cc.get("family") or []) and pol.get("family") != "equality":
        if str(api.cmd("policy family equality")).startswith("ok"): api.count("pol_family")
    if "public" in (cc.get("health") or []) and pol.get("health") != "public" and (_net(api) > 20 or api.res > 200000):
        if str(api.cmd("policy health public")).startswith("ok"): api.count("pol_health")
    # from the age of nations the service policy caps the share of the people under arms
    lev = pe.get("levy") or {}
    lcap = lev.get("cap")
    sv = cc.get("service") or []
    cs = pol.get("service")
    if lcap:
        share = float(lev.get("share", 0) or 0)
        lcap = float(lcap)
        if cs == "standard" and "mass" in sv and share > 0.85 * lcap and (m.get("_thr") or api.res > 20000):
            if str(api.cmd("policy service mass")).startswith("ok"): api.count("pol_mass")
        elif cs == "mass" and "standard" in sv and share < 0.2 * lcap and not m.get("_thr"):
            if str(api.cmd("policy service standard")).startswith("ok"): api.count("pol_standard")
    restless = len(pe.get("restless") or [])
    rules = cc.get("rule") or []
    cur = pol.get("rule")
    if restless > 8 and cur != "autonomy" and "autonomy" in rules:
        if str(api.cmd("policy rule autonomy")).startswith("ok"): api.count("pol_autonomy")
    elif restless < 2 and cur == "autonomy" and "direct" in rules:
        if str(api.cmd("policy rule direct")).startswith("ok"): api.count("pol_direct")

def _econ(api, m):
    if (api.t // 6) % 4 != 3: return
    try:
        _depots(api, m)
    except Exception:
        api.count("err_depots")
    eco = api.economy or {}
    works = eco.get("works", []) or []
    busy = set((w[0], w[1]) for w in works)
    nw = len(works)
    st = m["_st"]
    if api.res > 1000000: lim, tries = 220, 70
    elif api.res > 300000: lim, tries = 120, 40
    elif api.res > 100000: lim, tries = 60, 20
    elif api.res > 30000: lim, tries = 25, 8
    elif api.res > 10000: lim, tries = 14, 5
    elif api.res > 900: lim, tries = 12, 4
    else: lim, tries = 4, 1
    border = api.border or {}
    resv = m.get("_resv", 1800)
    # while we save for a discovery that waits for its price, the works pause
    if resv > 1800 and not api.discovery and api.res < resv: lim = 0
    if nw < lim and api.res > 500 and (_net(api) > 3 or api.res > 150000):
        n = 0
        for p in (eco.get("provs") or [])[:350]:
            if n >= tries: break
            if ("dev", p["prov"]) in busy or p["prov"] in border: continue
            if not (api.provs.get(p["prov"], {}) or {}).get("supplied"): continue
            hands = (api.provs.get(p["prov"], {}) or {}).get("dev_hands")
            if hands is not None and p.get("dev", 0) + 1 > float(hands) + 0.5: continue
            coal = float((p.get("dev_cost") or {}).get("coal", 0) or 0)
            if st.get("coal", 0) < coal: continue
            if p.get("can_dev") and p.get("dev", 0) + 1 <= p.get("room", 0):
                if str(api.cmd("develop P%d" % p["prov"])).startswith("ok"):
                    st["coal"] = st.get("coal", 0) - coal
                    st["res"] = st.get("res", 0) - float((p.get("dev_cost") or {}).get("res", 0) or 0)
                    api.count("develop"); nw += 1; n += 1
    if nw < lim and st.get("res", 0) > 600:
        rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
        front_ok = api.res > 300000
        cand = [d for d in (api.depots or {})]
        if front_ok: cand += list(border)
        cand += [p["prov"] for p in (eco.get("provs") or [])[:200]]
        if api.res > 300000 or (api.res > 6000 and "steam_power" in (api.known or [])):
            # bare provinces get only 30% of what steam and fertiliser add to the harvest
            bare = [(-(p.get("people") or 0), i) for i, p in api.provs.items()
                    if p.get("owner") == "me" and p.get("supplied") and not p.get("infra") and not p.get("harsh") and i not in rows]
            bare.sort()
            cand += [i for _, i in bare[:60]]
        n = 0
        for pid in cand:
            if n >= tries: break
            if ("infra", pid) in busy: continue
            if pid in border and not front_ok: continue
            if not (api.provs.get(pid, {}) or {}).get("supplied"): continue
            r = rows.get(pid)
            inf = r.get("infra", 0) if r else (api.provs.get(pid, {}).get("infra", 0) or 0)
            if inf >= 3: continue
            if r is not None and not r.get("can_infra"): continue
            if st.get("steel", 0) < 6 * (inf + 1) + 40: continue
            if str(api.cmd("build P%d" % pid)).startswith("ok"):
                api.count("build"); n += 1; busy.add(("infra", pid))
                st["steel"] = st.get("steel", 0) - 6 * (inf + 1)
                st["res"] = st.get("res", 0) - 30 * (inf + 1)
    try:
        _links(api, m)
    except Exception:
        api.count("err_links")
    try:
        _front_roads(api, m)
    except Exception:
        api.count("err_front_roads")

def _watch(api, m):
    own = m.get("own", 0)
    if api.t % 24 == 0:
        h = m.setdefault("ownhist", [])
        h.append(own)
        if len(h) > 30: del h[0]
        pk = max(h) if h else own
        if pk > 40 and own < 0.9 * pk:
            if not _defensive(api, m): api.count("def_on")
            m["def_until"] = api.t + 600
    # losing depots or the treasury in them puts the realm on the defensive
    deps = api.depots or {}
    prev = m.get("deps_prev")
    lost_money = False
    lost_n = 0
    if prev:
        for p, held in prev.items():
            if p not in deps:
                lost_n += 1
                if held > max(20000, 0.06 * api.res): lost_money = True
    if lost_n:
        api.count("depot_lost", lost_n)
        # one small depot of many is no reason to stop a war
        if lost_money or lost_n >= 2 or len(deps) < 4:
            m["def_until"] = max(m.get("def_until", -1), api.t + 600)
    m["deps_prev"] = dict((p, float(d.get("res_held", 0) or 0)) for p, d in deps.items())

def tick(api):
    m = api.mem
    if "ops" not in m:
        m["ops"] = {}
    st = dict(api.stock or {})
    st["res"] = api.res
    m["_st"] = st
    m["_mp"] = api.mp
    try:
        m["army0"] = api.army(0)
    except Exception:
        m["army0"] = {}
    try:
        m["own"] = (api.people or {}).get("provinces") or sum(1 for p in api.provs.values() if p.get("owner") == "me")
    except Exception:
        m["own"] = 50
    try:
        m["_thr"] = _threat(api, m)
        if m["_thr"]: api.count("threat_tick")
    except Exception:
        m["_thr"] = False
    try:
        m["_resv"] = _reserve(api, m)
    except Exception:
        m["_resv"] = 1800.0
        api.count("err_reserve")
    for f, name in ((_watch, "watch"), (_target, "target"), (_diplo, "diplo"), (_research, "research"),
                    (_sell, "sell"), (_market, "market"), (_econ, "econ"), (_disband, "disband"), (_refit, "refit"),
                    (_ships, "ships"), (_escort, "escort"), (_recruit_gar, "recruit_gar"), (_recruit, "recruit"),
                    (_mass, "mass"), (_relief, "relief"), (_ops, "ops"),
                    (_assign, "assign"), (_frontcap, "frontcap"), (_policy, "policy")):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + name)
```
