Yamato keeps 682 units in P1681, while its capital P1533 shows only about 42. Taking a last depot ends a faction, so I let that pact lapse at t3930 (not broken), gather a strike force mainly from the rear, prepare across the water and land on the capital, never in winter. After three failures I offer peace again.

The front stays against zhongyuan; pact offers now come with a gift of rare.

Troops adrift are sent to the nearest home coast, and colony parties only go to near shores. Warships escort landings and cut pirate losses.

Development was probably blocked by my reading of dev_hands, so I now test people directly and buy more coal. Pikes follow crop rotation. The landing code is untested; its tallies will show how it does.

```python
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
        z += w[i] * (x[i] - mu[i]) / (sd[i] if sd[i] else 1.0)
    return _sig(z)

def _ok(r):
    return str(r).startswith("ok")

def _ids(ids):
    return ",".join(str(i) for i in ids)

def _net(api):
    n = (api.budget or {}).get("net")
    if n is None: n = api.income
    return n or 0

def _draining(api):
    return _net(api) < 0 and api.res < 20000

def _defensive(api, m):
    return api.t < m.get("def_until", -1)

def _fstr(api, f):
    fr = (api.fronts or {}).get(f) or {}
    return float(fr.get("str", 0) or 0), float(fr.get("seen_str", 0) or 0)

def _land(api, f):
    return float(((api.powers or {}).get(f, {}) or {}).get("land", 0) or 0)

def _can_fight(api, f, own, keep=False):
    mine, seen = _fstr(api, f)
    if mine <= 0: return False
    big = _land(api, f) > own * 0.6
    k = 1.3 if big else 1.5
    if big and api.t > 26000: k = 1.6
    if big and len(api.units) < 1000 and not keep: return False
    if keep: k = 0.9
    return mine >= k * seen

def _prey(m):
    # the small neighbour whose capital we go for by sea; None once given up or done
    if m.get("sfail", 0) >= 3 or m.get("prey_done"): return None
    return "yamato"

def _threat(api, m):
    own = max(1, m.get("own", 50))
    tg = m.get("target")
    prey = _prey(m)
    wars = api.wars or []
    for f, fr in (api.fronts or {}).items():
        if not fr or fr.get("relation") == "pact" or f in api.pacts: continue
        mine, seen = _fstr(api, f)
        if seen <= 200: continue
        lim = 1.2
        if f == prey: lim = 2.0
        elif f != tg and f in wars and _land(api, f) > own * 0.8: lim = 0.8
        if seen > lim * mine: return True
    return False

def _rcity(api):
    cities = list(api.cities or [])
    cap = api.capital
    if cap in cities and (api.provs.get(cap, {}) or {}).get("supplied"): return cap
    cd = api.city_dist or {}
    best = None
    for c in cities:
        p = api.provs.get(c, {}) or {}
        if not p.get("supplied"): continue
        d = cd.get(c)
        sc = (9 if d is None else d) * 10 + float(p.get("mp", 0) or 0)
        if best is None or sc > best[0]: best = (sc, c)
    return best[1] if best else None

def _reserve(api, m):
    # money kept back for discoveries while nobody threatens us
    return 400 if m.get("_thr") else 3000

def _afford(api, m, typ, n=1):
    c = api.unit_costs.get(typ)
    if not c: return False
    st = m["_st"]
    if st["res"] - c.get("res", 0) * n < _reserve(api, m): return False
    if m["_mp"] < c.get("mp", 0) * n + 100: return False
    for k in ("steel", "oil", "rare"):
        if (c.get(k, 0) or 0) * n > st.get(k, 0): return False
    return True

def _spend(m, c, n=1):
    st = m["_st"]
    for k in ("res", "steel", "oil", "rare"):
        st[k] = st.get(k, 0) - (c.get(k, 0) or 0) * n
    m["_mp"] -= (c.get("mp", 0) or 0) * n

def _navy(api, m):
    # a small fleet: escorts for landings, and each warship keeps two harbours safe from pirates
    if (api.t // 6) % 4 != 3 or "shp" not in (api.can_raise or []): return
    if _draining(api) or _net(api) < 15: return
    have = sum(1 for u in api.units if u["type"] == "shp")
    if have >= 14 or api.t - m.get("navy_t", -9999) < 120: return
    best = None
    for c in (api.cities or []):
        p = api.provs.get(c, {}) or {}
        if not p.get("supplied") or not p.get("coast"): continue
        if best is None or c == api.capital: best = c
    if best is None:
        api.count("navy_no_port"); return
    q = min(7, 14 - have)
    while q > 0 and not _afford(api, m, "shp", q): q = q // 2
    if q <= 0: return
    m["navy_t"] = api.t
    if _ok(api.cmd("recruit shp %d P%d" % (q, best))):
        _spend(m, api.unit_costs.get("shp") or {}, q)
        api.count("recruit_shp", q)
    else:
        api.count("navy_refused")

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
    training = int(b.get("in_training", 0) or 0)
    if n > 40:
        a = m.get("army0") or {}
        tot = float(max(1, a.get("n", n)))
        if a.get("dry", 0) / tot > (0.14 if xrich else 0.08) or (not thr and a.get("spent", 0) / tot > 0.25):
            api.count("recruit_blocked"); return
        lim = 1.0 if xrich else (0.85 if vrich else (0.65 if rich else (0.6 if (thr or api.res > 5000) else 0.5)))
        allow = lim * inc
        if thr and rich: allow += api.res / 250.0
        elif vrich: allow += api.res / 600.0
        if inc > 0 and upk > allow:
            api.count("recruit_blocked_upkeep"); return
        nat = b.get("net_after_training")
        if not xrich and not (thr and rich) and nat is not None and nat < max(5, inc * (0.06 if vrich else 0.2)):
            api.count("recruit_blocked_net"); return
        cap = max(250, own * 38)
        hard = 6000
        if vrich: hard = 11000
        if xrich:
            hard = 24000; cap = max(cap, own * 55)
        if n + training - m.get("ngar", 0) > min(cap, hard):
            api.count("recruit_blocked_cap"); return
    city = _rcity(api)
    if city is None:
        api.count("recruit_no_city"); return
    blk = m.setdefault("blk", {})
    can = set(api.can_raise or [])
    cnt = {}
    for u in units: cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    want = []
    if cnt.get("rec", 0) < 6: want.append("rec")
    shares = [("art", 0.16), ("arm", 0.10), ("atg", 0.05), ("cav", 0.05), ("grn", 0.09),
              ("eng", 0.03), ("mtn", 0.05), ("mec", 0.06), ("rkt", 0.06), ("hvt", 0.05)]
    if n > 15:
        for typ, sh in shares:
            if typ in can and cnt.get(typ, 0) < n * sh:
                if typ == "cav" and "arm" in can: continue
                want.append(typ)
    gdef = m.get("gdef", 0)
    if gdef >= 5: want.append("mil")
    want.append("inf")
    kmax = 80 if xrich else (40 if vrich else (30 if rich else 20))
    if thr: kmax = kmax * 3 // 2
    k = 0
    for typ in want:
        if k >= kmax: break
        if typ not in can or api.t - blk.get(typ, -9999) < 48: continue
        if typ == "inf": q = kmax - k
        elif typ == "rec": q = 1
        elif typ == "mil": q = min(int(gdef), 10, kmax - k)
        else: q = min(4, kmax - k)
        while q > 0 and not _afford(api, m, typ, q): q = q // 2
        if q <= 0: continue
        if not _ok(api.cmd("recruit %s %d P%d" % (typ, q, city))):
            blk[typ] = api.t; api.count("recruit_refused"); continue
        _spend(m, api.unit_costs.get(typ) or {}, q)
        k += q
        api.count("recruit_" + typ, q)

def _busy_ids(m):
    s = set()
    for o in m["ops"].values(): s.update(o["ids"])
    for o in m.setdefault("col", {}).values(): s.update(o["ids"])
    if m.get("strike"): s.update(m["strike"]["ids"])
    return s

def _disband(api, m):
    if (api.t // 6) % 4 != 1 or m.get("_thr"): return
    net = _net(api)
    if net >= 0:
        m["dneg"] = 0; return
    m["dneg"] = m.get("dneg", 0) + 24
    b = api.budget or {}
    dl = b.get("days_left")
    if m["dneg"] < 72 and (dl is None or dl > 40): return
    if api.res > 60000 or (dl is not None and dl > 120): return
    used = _busy_ids(m)
    cand = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["id"] in used or u["type"] == "rec" or u.get("garrison"): continue
        if u.get("fighting") or u.get("state") in ("assault", "defending", "routing"): continue
        cand.append((u["str"] + (0 if u.get("old") else 40) + (0 if u["type"] == "mil" else 15) + u.get("xp", 0) * 0.3, u["id"]))
    cand.sort()
    upu = (b.get("upkeep_per_unit") or {}).get("inf", 0.5) or 0.5
    need = max(1, min(int(-net / max(0.05, upu) * 1.3) + 1, 150, len(cand) // 6))
    ids = [i for _, i in cand[:need]]
    if ids and _ok(api.cmd("disband %s" % _ids(ids))): api.count("disband", len(ids))

def _gneed(api, m):
    if (api.t // 6) % 4 == 0 or "gneed" not in m:
        need = 0
        for p in api.provs.values():
            if p.get("owner") != "me": continue
            ig = p.get("integ")
            if ig is not None and ig < 0.95:
                try: need += max(1, int(p.get("garrison_need") or 1))
                except Exception: need += 1
        m["gneed"] = need
    return m["gneed"]

def _assign(api, m):
    used = _busy_ids(m)
    nexp = 0; nex = 0; ngar = 0
    for u in api.units:
        if u.get("explore"): nexp += 1
        if u.get("expand"): nex += 1
        if u.get("garrison"): ngar += 1
    thr = m.get("_thr", False)
    restless = len((api.people or {}).get("restless") or [])
    gwant = max(restless * 2 + 6, int(_gneed(api, m) * 1.1))
    gwant = min(gwant, max(40, len(api.units) // (6 if thr else 3)))
    if api.res > 300000: gwant = max(gwant, min(4000, int(m["gneed"] * 1.1)))
    neutral = bool(api.neutral_border)
    fr = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["id"] in used or u.get("at_sea"): continue
        if u.get("fighting"): continue
        typ = u["type"]
        if typ == "mil" and ngar < gwant and not u.get("garrison"):
            if _ok(api.cmd("garrison %d" % u["id"])):
                ngar += 1; api.count("garrison")
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison") or u.get("path"): continue
        if u.get("plan", -1) not in (-1, None) or u.get("state") == "refitting": continue
        if typ == "rec":
            if api.unexplored and nexp < 4 and _ok(api.cmd("explore %d" % u["id"])): nexp += 1
            else: fr.append(u["id"])
        elif typ == "inf" and ngar < gwant and not thr:
            api.cmd("garrison %d" % u["id"]); ngar += 1; api.count("garrison")
        elif typ in ("inf", "cav", "mot", "mtn") and neutral and nex < (25 if thr else 70):
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            fr.append(u["id"])
    for i in range(0, len(fr), 100):
        api.cmd("front %s" % _ids(fr[i:i + 100]))
    m["ngar"] = ngar
    m["gdef"] = max(0, gwant - ngar)

def _winter_near(api, hours):
    s = api.season or {}
    n = s.get("name")
    if n == "winter": return True
    nx = s.get("next_in_hours")
    return n == "autumn" and nx is not None and nx < hours

def _zdist(api, start, limit=12):
    # steps over the known sea zones from a set of zones
    sea = api.sea or {}
    dist = {}
    cur = []
    for z in start:
        if z in sea:
            dist[z] = 0; cur.append(z)
    d = 0
    while cur and d < limit:
        d += 1
        nxt = []
        for z in cur:
            for y in sea[z].get("nbrs", []) or []:
                if y in sea and y not in dist:
                    dist[y] = d; nxt.append(y)
        cur = nxt
    return dist

def _rescue(api, m):
    # troops adrift at sea without a task go to the nearest coast of ours
    if (api.t // 6) % 4 != 0: return
    used = _busy_ids(m)
    res = m.setdefault("resc", {})
    byz = {}
    alive = set()
    for u in api.units:
        if u.get("dom", 0) != 0 or not u.get("at_sea") or u["id"] in used: continue
        alive.add(u["id"])
        r = res.get(u["id"])
        if r and u.get("path") and api.t - r[0] < 120: continue
        byz.setdefault(u["prov"], []).append(u["id"])
    for i in list(res.keys()):
        if i not in alive: del res[i]
    sea = api.sea or {}
    for z, ids in byz.items():
        dist = _zdist(api, [z], 20)
        best = None
        for y, d in dist.items():
            for p in sea[y].get("coast", []) or []:
                pr = api.provs.get(p) or {}
                if pr.get("owner") != "me" or not pr.get("supplied"): continue
                sc = d + (0.5 if p in (api.border or {}) else 0)
                if best is None or sc < best[0]: best = (sc, p)
        dest = best[1] if best else api.capital
        lost = [i for i in ids if (res.get(i) or (0, 0))[1] >= 5]
        go = [i for i in ids if (res.get(i) or (0, 0))[1] < 5]
        if go:
            good = _ok(api.cmd("move %s P%d" % (_ids(go), dest)))
            api.count("rescue" if good else "rescue_refused", len(go))
            for i in go: res[i] = (api.t, (res.get(i) or (0, 0))[1] + 1)
        if lost:
            # five attempts did not bring them home: save half of the men
            if _ok(api.cmd("disband %s" % _ids(lost))): api.count("sea_disband", len(lost))

def _colony(api, m):
    # parties by sea to free coasts close to home
    col = m.setdefault("col", {})
    byid = dict((u["id"], u) for u in api.units)
    for p in list(col.keys()):
        o = col[p]
        ids = [i for i in o["ids"] if i in byid]
        o["ids"] = ids
        ow = (api.provs.get(p, {}) or {}).get("owner")
        weak = bool(ids) and sum(byid[i]["str"] for i in ids) / float(len(ids)) < 50
        if ids and ow == "neutral" and api.t - o["t"] < 300 and not weak: continue
        del col[p]
        if ow == "me":
            api.count("colony_won")
            if ids: api.cmd("garrison %d" % ids[0])
            if len(ids) > 1: api.cmd("front %s" % _ids(ids[1:]))
        else:
            m.setdefault("colbad", {})[p] = api.t
            api.count("colony_failed")
            land = [i for i in ids if not byid[i].get("at_sea")]
            if land: api.cmd("front %s" % _ids(land))
    if (api.t // 6) % 4 != 2: return
    if not (api.transport_speed or 0) or not api.overseas: return
    if m.get("_thr") or _defensive(api, m) or len(col) >= 2 or _draining(api): return
    if _winter_near(api, 150): return
    pe = api.people or {}
    if float(pe.get("load", 0) or 0) > 0.95 * float(pe.get("admin", 80) or 80): return
    bad = m.setdefault("colbad", {})
    cand = []
    for p, z in api.overseas.items():
        pr = api.provs.get(p)
        if not pr or pr.get("owner") != "neutral" or p in col or pr.get("harsh") or pr.get("cold"): continue
        if float(z or 0) > 1 or pr.get("jungle"): continue
        if api.t - bad.get(p, -99999) < 4000: continue
        loc = pr.get("locals")
        loc = 250.0 if loc is None else float(loc)
        if 0 < loc < 20: loc *= 100.0
        val = float(pr.get("y", 0) or 0) + (3 if pr.get("city") else 0)
        cand.append((val / (1.0 + 0.3 * float(z or 0)) / (1.0 + loc / 600.0), p, loc))
    if not cand: return
    cand.sort(reverse=True)
    used = _busy_ids(m)
    pool = {}
    for u in api.units:
        if u["type"] != "inf" or u["id"] in used or u.get("garrison") or u.get("fighting") or u.get("path"): continue
        if u.get("at_sea") or u["str"] < 85 or u["rdy"] < 70: continue
        pool.setdefault(u["prov"], []).append(u["id"])
    for _, p, loc in cand[:1]:
        n = max(4, min(30, int(loc * 4.0 * _tdef(api.provs[p]) / 100.0) + 1))
        src = None
        for q, us in pool.items():
            if len(us) >= n and (src is None or len(us) > len(pool[src])): src = q
        if src is None: return
        ids = pool[src][:n]
        if _ok(api.cmd("move %s P%d" % (_ids(ids), p))):
            pool[src] = pool[src][n:]
            col[p] = {"ids": ids, "t": api.t}
            api.count("colony_sent")
        else:
            bad[p] = api.t
            api.cmd("front %s" % _ids(ids))
            api.count("colony_refused")

def _strike_target(api, m, prey):
    # the enemy capital first, then his depots, then the weakest coast we can see
    over = api.overseas or {}
    def good(p):
        return p in over and api.owner_name.get(p) == prey and (api.provs.get(p) or {}).get("owner") == "enemy"
    for p in (api.enemy_capitals or {}).values():
        if good(p): return p
    for p in (api.enemy_depots or {}):
        if good(p): return p
    best = None
    for p in over:
        if not good(p): continue
        e = api.enemy.get(p)
        if not e and not api.provs[p].get("visible"): continue
        s = float(e.get("str", 0) or 0) if e else 0.0
        if best is None or s < best[0]: best = (s, p)
    return best[1] if best else None

def _strike_size(api, tgt):
    e = api.enemy.get(tgt)
    d = float(e.get("str", 0) or 0) if e else 4000.0
    return d, int(max(200, min(500, 7.0 * d / 100.0)))

def _strike_end(api, m, byid, won):
    s = m.get("strike")
    m["strike"] = None
    ids = [i for i in s["ids"] if i in byid and not byid[i].get("at_sea")]
    if won:
        api.count("strike_won"); m["last_win"] = api.t
        if ids[:8]: api.cmd("garrison %s" % _ids(ids[:8]))
        ids = ids[8:]
    if ids: api.cmd("front %s" % _ids(ids))
    m["strike_t"] = api.t

def _strike(api, m):
    t = api.t
    prey = _prey(m)
    s = m.get("strike")
    byid = dict((u["id"], u) for u in api.units)
    if not s:
        if not prey or (t // 6) % 2 != 0 or not (api.transport_speed or 0): return
        if _defensive(api, m) or m.get("_thr") or _draining(api) or len(api.units) < 1200: return
        if t - m.get("strike_t", -9999) < 96 or _winter_near(api, 90): return
        pa = api.pacts.get(prey)
        if pa:
            e = pa.get("ends")
            if e is None or e - t > 150: return
        tgt = _strike_target(api, m, prey)
        if tgt is None:
            api.count("strike_no_target"); return
        d, n = _strike_size(api, tgt)
        if d > 9000:
            api.count("strike_too_strong"); return
        tz = (api.provs.get(tgt) or {}).get("coast") or []
        dist = _zdist(api, tz, 6)
        if not dist: return
        best = None
        cx = api.provs.get(api.capital) or {}
        for p, pr in api.provs.items():
            if pr.get("owner") != "me" or not pr.get("supplied") or not pr.get("coast"): continue
            ds = [dist[z] for z in pr["coast"] if z in dist]
            if not ds: continue
            far = ((pr.get("x", 0) - cx.get("x", 0)) ** 2 + (pr.get("y0", 0) - cx.get("y0", 0)) ** 2) ** 0.5
            sc = min(ds) * 100.0 + far + (6 if p in (api.border or {}) else 0)
            if best is None or sc < best[0]: best = (sc, p, min(ds))
        if not best:
            api.count("strike_no_stage"); return
        stage = best[1]
        used = _busy_ids(m)
        border = api.border or {}
        sx = api.provs[stage]
        rear = []; line = {}
        for u in api.units:
            if u.get("dom", 0) != 0 or u["type"] not in ("inf", "art", "cav", "grn", "mtn") or u["id"] in used: continue
            if u.get("garrison") or u.get("expand") or u.get("explore") or u.get("fighting") or u.get("at_sea"): continue
            if u["str"] < 80 or u["rdy"] < 60 or u.get("state") == "refitting": continue
            pr = api.provs.get(u["prov"])
            if not pr or pr.get("owner") != "me": continue
            dd = (pr.get("x", 0) - sx.get("x", 0)) ** 2 + (pr.get("y0", 0) - sx.get("y0", 0)) ** 2
            if u["prov"] in border: line.setdefault(u["prov"], []).append((dd, u["id"]))
            else: rear.append((dd, u["id"], u["type"]))
        rear.sort()
        ids = []; nart = 0
        for _, i, ty in rear:
            if len(ids) >= n: break
            if ty == "art":
                if nart >= n // 4: continue
                nart += 1
            ids.append(i)
        if len(ids) < n:
            # the line lends at most a fifth of what stands in each province
            more = []
            for us in line.values(): more += us[:len(us) // 5]
            more.sort()
            ids += [i for _, i in more[:n - len(ids)]]
        if len(ids) < max(150, int(4.5 * d / 100.0)):
            api.count("strike_too_few"); return
        for i in range(0, len(ids), 100):
            api.cmd("move %s P%d" % (_ids(ids[i:i + 100]), stage))
        m["strike"] = {"phase": "gather", "ids": ids, "stage": stage, "tgt": tgt, "t": t, "near": best[2] == 0}
        api.count("strike_gather")
        return

    ids = [i for i in s["ids"] if i in byid]
    s["ids"] = ids
    tgt = s["tgt"]; stage = s["stage"]
    tp = api.provs.get(tgt) or {}
    if tp.get("owner") == "me":
        _strike_end(api, m, byid, True); return
    if not ids:
        m["sfail"] = m.get("sfail", 0) + 1
        api.count("strike_destroyed")
        m["strike"] = None; m["strike_t"] = t; return
    if s["phase"] != "go" and (_defensive(api, m) or not prey or (api.provs.get(stage) or {}).get("owner") != "me"):
        api.count("strike_called_off"); _strike_end(api, m, byid, False); return
    d, _ = _strike_size(api, tgt)

    if s["phase"] == "gather":
        here = [i for i in ids if byid[i]["prov"] == stage and not byid[i].get("path")]
        if t - s["t"] > 420:
            api.count("strike_timeout"); _strike_end(api, m, byid, False); return
        if prey in api.pacts: return
        if len(here) < 0.85 * len(ids) and t - s["t"] < 168: return
        if _winter_near(api, 50) or len(here) < 4.5 * d / 100.0:
            api.count("strike_not_ready"); _strike_end(api, m, byid, False); return
        hs = set(here)
        rest = [i for i in ids if i not in hs]
        if rest: api.cmd("front %s" % _ids(rest))
        s["ids"] = here; s["phase"] = "prep"; s["p"] = t
        if s.get("near") and _ok(api.cmd("prepare %s P%d" % (_ids(here), tgt))):
            s["plan"] = True; api.count("strike_prepare")
        else:
            s["plan"] = False; api.count("strike_unprepared")
        return

    if s["phase"] == "prep":
        n = float(len(ids))
        att = sum(byid[i]["str"] for i in ids)
        rdy = sum(byid[i]["rdy"] for i in ids) / n
        bon = sum(byid[i].get("bonus", 0) or 0 for i in ids) / n
        wait = t - s["p"]
        ready = rdy >= 70 and (not s.get("plan") or bon >= 40 or wait >= 60 or (bon >= 25 and _winter_near(api, 54)))
        if att < 4.0 * d or wait > 144 or (api.season or {}).get("name") == "winter" or prey in api.pacts:
            api.count("strike_abort"); _strike_end(api, m, byid, False); return
        if not ready: return
        ships = [u["id"] for u in api.units if u["type"] == "shp" and u["str"] >= 50]
        tz = [z for z in (tp.get("coast") or []) if z in (api.sea or {})]
        if ships and tz:
            home = set((api.provs.get(stage) or {}).get("coast") or [])
            tz.sort(key=lambda z: 0 if z in home else 1)
            if _ok(api.cmd("move %s P%d" % (_ids(ships), tz[0]))): api.count("strike_escort")
        if _ok(api.cmd("move %s P%d" % (_ids(ids), tgt))):
            s["phase"] = "go"; s["go"] = t; s["n0"] = len(ids); s["s0"] = att
            api.count("strike_launch")
        else:
            m["sfail"] = m.get("sfail", 0) + 1
            api.count("strike_refused"); _strike_end(api, m, byid, False)
        return

    run = t - s["go"]
    att = sum(byid[i]["str"] for i in ids)
    if run > 240 or att < 0.35 * s.get("s0", att) or (run > 48 and att < 1.2 * d):
        m["sfail"] = m.get("sfail", 0) + 1
        api.count("strike_failed")
        api.cmd("move %s P%d" % (_ids(ids), stage))
        m["strike"] = None; m["strike_t"] = t
        return
    if run >= 48 and run % 24 == 0:
        idle = [i for i in ids if not byid[i].get("path") and not byid[i].get("fighting") and byid[i]["prov"] != tgt
                and byid[i]["str"] >= 35 and byid[i]["rdy"] >= 30]
        if idle: api.cmd("move %s P%d" % (_ids(idle), tgt))

def _prey_check(api, m):
    # done once the faction holds nothing we know of
    if api.t % 24 != 0 or m.get("prey_done") or not _prey(m): return
    p = _prey(m)
    if p not in api.met: return
    left = sum(1 for n in api.owner_name.values() if n == p)
    if left == 0:
        m["prey_done"] = True; api.count("prey_done")

def _frontcap(api, m):
    if api.t % 24 != 12: return
    hs = []
    for bp in (api.border or {}):
        h = (api.provs.get(bp, {}) or {}).get("holds")
        if h: hs.append(float(h))
    if len(hs) < 3: return
    hs.sort()
    lim = int(max(40, min(500, hs[len(hs) // 3] * 1.6)))
    old = m.get("fmax", 0)
    if old and abs(lim - old) < max(10, 0.2 * old): return
    for u in api.units:
        if u.get("front") and not u.get("expand") and u.get("dom", 0) == 0:
            if _ok(api.cmd("front %d max%d" % (u["id"], lim))):
                m["fmax"] = lim; api.count("fmax_set")
            return

def _hostile(api, prov):
    name = api.owner_name.get(prov)
    return not (name and name in api.pacts)

def _adjacent(api):
    adj = {}
    for bp in (api.border or {}):
        for nb in (api.provs.get(bp) or {}).get("nbrs", []):
            tp = api.provs.get(nb)
            if not tp or tp.get("owner") != "enemy": continue
            name = api.owner_name.get(nb)
            if name: adj.setdefault(name, set()).add(nb)
    return adj

def _target(api, m):
    # a target's pact is never broken: it is only not renewed
    if (api.t // 6) % 4 != 0: return
    tg = m.get("target")
    if _defensive(api, m) or _draining(api):
        if tg: api.count("target_dropped_def")
        m["target"] = None
        return
    own = max(1, m.get("own", 50))
    adj = _adjacent(api)
    if tg:
        since = max(m.get("last_win", 0), m.get("tg_since", 0))
        if tg not in adj or not _can_fight(api, tg, own, True) or api.t - since > 1500:
            m.setdefault("tgbad", {})[tg] = api.t
            m["target"] = None; api.count("target_dropped")
        return
    if api.t < 2100 or len(api.units) < 700 or m.get("_thr"): return
    best = None
    for f, s in adj.items():
        if api.t - m.get("tgbad", {}).get(f, -99999) < 1000: continue
        if not _can_fight(api, f, own): continue
        # the other neighbours must not outweigh us while we fight this one
        st = 0.0
        for p in s:
            e = api.enemy.get(p)
            if e: st += float(e.get("str", 0) or 0)
        sc = st / len(s) * (1.0 + min(_land(api, f), own * 3) / own)
        if best is None or sc < best[0]: best = (sc, f)
    if best:
        m["target"] = best[1]; m["tg_since"] = api.t
        api.count("new_target")

def _need(tp):
    return 3.0 * (0.6 + 0.4 * _tdef(tp))

def _spare(api, ap, tgt, us):
    # how many of the units in ap may leave: the rest must still face the strongest other enemy next door
    worst = 0.0
    for nb in (api.provs.get(ap) or {}).get("nbrs", []):
        if nb == tgt: continue
        e = api.enemy.get(nb)
        if e and _hostile(api, nb): worst = max(worst, float(e.get("str", 0) or 0))
    keep = max(len(us) // 5, int(worst * 0.45 / 100.0))
    return max(0, len(us) - keep)

def _ops(api, m):
    t = api.t
    provs = api.provs
    byid = dict((u["id"], u) for u in api.units)
    used = _busy_ids(m)
    byprov = {}
    recs = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["id"] in used or u["type"] == "mil" or u.get("garrison"): continue
        if u["type"] == "rec":
            if not u.get("explore"): recs.append(u)
            continue
        if u["str"] < 75 or u["rdy"] < 70 or u.get("fighting"): continue
        byprov.setdefault(u["prov"], []).append(u)
    done = []
    for tgt, o in m["ops"].items():
        pr = provs.get(tgt, {})
        ids = [i for i in o["ids"] if i in byid]
        o["ids"] = ids
        if pr.get("owner") == "me" or not ids or t - o["start"] > 460 or not _hostile(api, tgt):
            done.append(tgt); continue
        e = api.enemy.get(tgt)
        dstr = float(e["str"]) if e else 0.0
        if not o.get("go"):
            if _defensive(api, m):
                done.append(tgt); continue
            avg = sum(byid[i].get("bonus", 0) or 0 for i in ids) / float(len(ids))
            rdy = sum(byid[i].get("rdy", 0) for i in ids) / float(len(ids))
            if t - o["start"] >= 120 or (t - o["start"] >= 36 and avg >= 45):
                att = sum(byid[i]["str"] for i in ids)
                if rdy < 70 or avg < 30:
                    api.count("op_abort_rdy"); done.append(tgt); continue
                if att < 0.8 * _need(pr) * dstr:
                    api.count("op_abort_odds"); done.append(tgt); continue
                if "ballistic_missiles" in (api.known or []) and api.res > 50000:
                    if api.stock.get("oil", 0) > 300 and api.stock.get("rare", 0) > 100:
                        if _ok(api.cmd("strike P%d" % tgt)): api.count("strike")
                api.cmd("move %s P%d" % (_ids(ids), tgt))
                o["go"] = t; api.count("launch")
            continue
        run = t - o["go"]
        if o.get("empty"):
            if run > 72: done.append(tgt)
            continue
        if run < 48: continue
        live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["rdy"] >= 30]
        if run % 24 == 0:
            lset = set(live)
            worn = [i for i in ids if i not in lset]
            if worn and live: api.cmd("front %s" % _ids(worn))
            add = []
            if not _defensive(api, m):
                for ap in pr.get("nbrs", []):
                    if provs.get(ap, {}).get("owner") != "me": continue
                    us = byprov.get(ap) or []
                    if len(us) < 4: continue
                    us.sort(key=lambda x: -x["rdy"])
                    k = min(len(us) // 2, _spare(api, ap, tgt, us))
                    add += [u["id"] for u in us[:k]]
                    byprov[ap] = us[k:]
            tot = sum(byid[i]["str"] for i in add) + sum(byid[i]["str"] for i in live)
            if add and tot >= 2.0 * dstr:
                api.cmd("move %s P%d" % (_ids(add), tgt))
                live = live + add
                api.count("op_reinforced")
            if live: o["ids"] = live
        att = sum(byid[i]["str"] for i in live)
        if not live or att < 1.8 * dstr or run > 240:
            api.count("op_stop_odds"); done.append(tgt)
    for tgt in done:
        o = m["ops"].pop(tgt)
        if o["ids"]:
            ids = [i for i in o["ids"] if i in byid]
            if ids: api.cmd("front %s" % _ids(ids))
        if provs.get(tgt, {}).get("owner") == "me":
            api.count("op_won"); m["last_win"] = t
        else:
            api.count("op_ended")

    if _draining(api) or len(api.units) < 15 or (t // 6) % 2 != 1: return
    quiet = _defensive(api, m) or m.get("_thr", False)
    tg = m.get("target")
    maxops = 5 if tg else 2
    if api.res > 300000 and len(api.units) > 2000: maxops = 10 if tg else 5
    if tg and api.res > 1000000 and len(api.units) > 4000: maxops = 18
    if quiet: maxops = 2
    if len(m["ops"]) >= maxops: return
    taken = _busy_ids(m)
    skip = m["strike"]["tgt"] if m.get("strike") else None
    best = None
    seen = set()
    for bp in (api.border or {}):
        for nb in (provs.get(bp) or {}).get("nbrs", []):
            if nb in seen: continue
            seen.add(nb)
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy" or nb in m["ops"] or nb == skip or not _hostile(api, nb): continue
            name = api.owner_name.get(nb)
            # only the chosen enemy, or one already at war with us
            if name != tg and name not in (api.wars or []): continue
            e = api.enemy.get(nb)
            dstr = float(e["str"]) if e else 0.0
            if name != tg and name != _prey(m) and dstr > 300: continue
            if quiet and dstr > 0: continue
            if not e and not tp.get("visible"): continue
            att = 0.0; rd = 0.0; hv = 0; dirs = 0; pick = []
            for ap in tp.get("nbrs", []):
                if provs.get(ap, {}).get("owner") != "me": continue
                us = [u for u in byprov.get(ap, []) if u["id"] not in taken]
                if not us: continue
                k = _spare(api, ap, nb, us)
                if k <= 0: continue
                us.sort(key=lambda x: -x["str"])
                dirs += 1
                for u in us[:k]:
                    pick.append(u["id"]); att += u["str"]; rd += u["rdy"]
                    if u["type"] in ("art", "eng", "arm", "rkt", "hvt"): hv += 1
            if not pick: continue
            y = float(tp.get("y", 0) or 0)
            if dstr <= 0:
                if best is None or 5.0 + y > best[0]: best = (5.0 + y, nb, pick[:4], True)
                continue
            nn = float(len(pick))
            if att < _need(tp) * dstr or rd / nn < 78: continue
            p = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.45, rd / nn / 100.0, hv / nn, dirs)
            if p < 0.7: continue
            sc = p * 4 + y * 0.3 + (3 if tp.get("city") else 0) + min(3.0, att / (dstr + 1.0) / 4.0)
            if best is None or sc > best[0]:
                # no more than eight times the defenders: the rest stays free for the next blow
                lim = int(max(12, 8.0 * dstr / 90.0))
                if len(pick) > lim:
                    step = len(pick) / float(lim)
                    pick = [pick[int(i * step)] for i in range(lim)]
                best = (sc, nb, pick, False)
    if not best: return
    _, tgt, ids, empty = best
    if empty:
        if _ok(api.cmd("move %s P%d" % (_ids(ids), tgt))):
            m["ops"][tgt] = {"start": t, "ids": ids, "go": t, "empty": True}
            api.count("op_start")
        return
    if not _ok(api.cmd("prepare %s P%d" % (_ids(ids), tgt))):
        api.count("op_refused"); return
    m["ops"][tgt] = {"start": t, "ids": ids, "go": 0}
    api.count("op_start")
    if recs:
        for ap in provs[tgt].get("nbrs", []):
            if provs.get(ap, {}).get("owner") == "me":
                api.cmd("move %d P%d" % (recs[-1]["id"], ap)); break

def _diplo(api, m):
    tg = m.get("target")
    prey = _prey(m)
    quiet = _defensive(api, m) or m.get("_thr", False)
    if quiet: tg = None
    if _defensive(api, m): prey = None
    for o in api.offers_in:
        k = o.get("kind"); frm = o.get("frm")
        if k in ("pact", "alliance", "access"):
            good = frm != tg and frm != prey
            api.cmd(("accept %d" if good else "reject %d") % o["id"])
            if good: api.count("acc_" + k)
            continue
        yg = o.get("you_give", {}) or {}; tgv = o.get("they_give", {}) or {}
        if any(str(x).startswith("P") for x in yg):
            api.cmd("reject %d" % o["id"]); continue
        val = {"res": 1, "mp": 2, "steel": 8, "oil": 5, "rare": 3, "coal": 6, "rubber": 4}
        if api.res > 100000: val["res"] = 0.4
        give = sum(val.get(a, 3) * float(b) for a, b in yg.items())
        get = sum(val.get(a, 3) * float(b) for a, b in tgv.items() if not str(a).startswith("P"))
        ok = get > give * 1.05
        for a, b in yg.items():
            have = api.res if a == "res" else (api.mp if a == "mp" else api.stock.get(a, 0))
            if have < float(b) * 2: ok = False
        api.cmd(("accept %d" if ok else "reject %d") % o["id"])
    sent = m.setdefault("pact_sent", {})
    if (api.t // 6) % 4 == 2:
        cand = []
        for f in api.met:
            if f == tg or f == prey: continue
            pa = api.pacts.get(f)
            if pa and pa.get("kind") != "truce":
                e = pa.get("ends")
                if e is None or e - api.t > 95: continue
            if api.t - sent.get(f, -999) < (24 if pa else 72): continue
            near = 1 if f in (api.fronts or {}) else 0
            cand.append((-near, -_land(api, f), f))
        cand.sort()
        gifts = m.setdefault("gifts", {})
        for nr, _, f in cand[:5]:
            r = api.cmd("offer %s pact 192" % f)
            sent[f] = api.t
            api.count("pact_offer" if _ok(r) else "pact_refused")
            if f in (api.wars or []):
                api.cmd("say %s Haedong seeks peace. Let our border be quiet; a pact serves us both." % f)
            elif nr and f not in api.pacts and api.t - gifts.get(f, -9999) >= 360 and api.stock.get("rare", 0) > 300:
                # a neighbour who lets our pact lapse gets a present with the new offer
                gifts[f] = api.t
                if _ok(api.cmd("give %s 60 rare" % f)): api.count("gift")
                api.cmd("say %s Haedong wishes to renew our pact. Take 60 rare as a token of good will; the offer is before you." % f)
    partners = [f for f in api.pacts if f != tg and f != prey and (api.pacts[f] or {}).get("kind") != "truce"]
    if not partners: return
    st = api.stock
    if (api.t // 6) % 16 == 10:
        i = m.get("steel_i", 0)
        m["steel_i"] = i + 1
        f = partners[i % len(partners)]
        if st.get("coal", 0) < 600:
            if st.get("steel", 0) > 700: api.cmd("offer %s trade 60 steel for 80 coal" % f)
            elif api.res > 3000: api.cmd("offer %s trade 500 res for 50 coal" % f)
            api.count("coal_offer")
        if st.get("steel", 0) < (3000 if api.res > 1000000 else 600):
            if api.res > 1000000: api.cmd("offer %s trade 12000 res for 500 steel" % f)
            elif api.res > 200000: api.cmd("offer %s trade 4000 res for 200 steel" % f)
            elif api.res > 8000: api.cmd("offer %s trade 500 res for 40 steel" % f)
            api.count("steel_offer")
    if (api.t // 6) % 64 == 10:
        acc = set((api.economy or {}).get("access") or [])
        asent = m.setdefault("acc_sent", {})
        for f in partners:
            if f in acc or api.t - asent.get(f, -9999) < 1500: continue
            api.cmd("offer %s access" % f); asent[f] = api.t
            api.count("access_offer")
            break

def _market(api, m):
    if (api.t // 6) % 4 != 2 or not api.met or api.res < 2500: return
    st = m["_st"]
    if api.res > 1000000:
        goods = [("steel", 6000, 1500), ("coal", 3000, 1000), ("oil", 5000, 1200), ("rubber", 1000, 300)]
    elif api.res > 300000:
        goods = [("steel", 2500, 500), ("coal", 1200, 400), ("oil", 1500, 300), ("rubber", 300, 100)]
    elif api.res > 15000:
        goods = [("coal", 800, 250), ("steel", 500, 120), ("rubber", 60, 20)]
    elif api.res > 5000:
        goods = [("coal", 700, 150), ("rubber", 40, 15)]
    else:
        goods = [("coal", 250, 60)]
    for g, low, n in goods:
        info = (api.market or {}).get(g) or {}
        stock = float(info.get("stock", 0) or 0)
        bp = float(info.get("buy_price", 99) or 99)
        if bp > 16 or st.get(g, 0) >= low: continue
        k = int(min(n, stock * 0.8, (st["res"] - 1500) / max(1.0, bp)))
        if k < 5: continue
        if _ok(api.cmd("buy %s %d" % (g, k))):
            st[g] = st.get(g, 0) + k
            st["res"] -= k * bp
            api.count("buy_" + g)

def _depots(api, m):
    deps = api.depots or {}
    if not deps: return
    over = False; opening = False
    for p, d in deps.items():
        if (d.get("opens_in", 0) or 0) > 0:
            opening = True; continue
        fd = d.get("foreign_dist")
        if p == api.capital: w = 30 if (fd is None or fd >= 2) else 10
        elif fd is None: w = 6
        else: w = 3 if fd >= 3 else 1
        if w != (d.get("weight", 1) or 1): api.cmd("depot P%d %d" % (p, w))
        if (d.get("load", 0) or 0) > 0.85 * (d.get("capacity", 30) or 30): over = True
    pe = api.people or {}
    if float(pe.get("load", 0) or 0) > 0.9 * float(pe.get("admin", 80) or 80): over = True
    maxd = 32 if api.res > 1000000 else (22 if api.res > 100000 else 12)
    if not over or opening or len(deps) >= maxd or api.res < 700: return
    pts = [(api.provs.get(p, {}).get("x", 0), api.provs.get(p, {}).get("y0", 0)) for p in deps]
    best = None
    for i, p in api.provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or i in deps: continue
        if p.get("harsh") or i in (api.border or {}): continue
        bad = False
        for nb in p.get("nbrs", []):
            q = api.provs.get(nb, {})
            if q.get("owner") == "enemy": bad = True; break
            for nb2 in q.get("nbrs", []):
                if api.provs.get(nb2, {}).get("owner") == "enemy": bad = True; break
            if bad: break
        if bad: continue
        d = min((p.get("x", 0) - x) ** 2 + (p.get("y0", 0) - y) ** 2 for x, y in pts)
        sc = d * (2.0 if p.get("city") else 1.0)
        if best is None or sc > best[0]: best = (sc, i, d)
    if best and best[2] > 120 and _ok(api.cmd("depot P%d 1" % best[1])): api.count("depot")

def _links(api, m):
    if (api.t // 6) % 16 != 7 or api.res < 3000 or _net(api) < 10: return
    known = set(api.known or [])
    # depots first, then the border provinces that hold most of the army
    goals = [d for d in (api.depots or {}) if d != api.capital]
    cnt = {}
    for u in api.units: cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    goals += sorted([p for p in (api.border or {}) if cnt.get(p, 0) >= 60], key=lambda p: -cnt[p])[:4]
    kind = None
    if "railways" in known and m["_st"].get("steel", 0) > 600 and api.res > 20000: kind = "rail"
    elif "roads" in known: kind = "road"
    if not kind: return
    tried = m.setdefault("ltried", {})
    for d in goals:
        key = "%s:%d" % (kind, d)
        if api.t - tried.get(key, -99999) < 2000: continue
        tried[key] = api.t
        if _ok(api.cmd("%s P%d P%d" % (kind, api.capital, d))): api.count("link_" + kind)
        return

PRIO = {"galleys": 16, "roads": 9, "crop_rotation": 12, "banking": 10, "steam_power": 10, "railways": 8,
        "iron_working": 7, "pikes_crossbows": 12, "matchlock": 9, "rifling": 8, "machine_guns": 8,
        "assault_rifles": 8, "masonry": 6, "castles": 5, "siege_engines": 7, "gunpowder": 9,
        "steel_guns": 6, "heavy_artillery": 6, "combustion": 6, "tanks": 6, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 5, "stirrup": 3, "dragoons": 3, "grenadiers": 4,
        "field_engineering": 4, "hillmen": 3, "trebuchet": 7, "rocket_artillery": 5,
        "heavy_armour": 5, "composite_armour": 5, "flight": 3, "jet_engines": 3, "rocketry": 4,
        "satellites": 3, "sailing": 7, "navigation": 8, "irrigation": 8,
        "public_schooling": 6, "sanitation": 7, "vaccination": 6, "fertiliser": 8,
        "green_revolution": 7, "ballistic_missiles": 4, "guided_weapons": 2, "antibiotics": 5}

SKIP = ("contraception",)

LINES = ["inf.weapons", "inf.protection", "farming", "industry", "logistics", "conscription", "medicine",
         "art.weapons", "discipline", "staffwork", "drill", "mining", "inf.mobility", "art.protection",
         "fieldworks", "refining", "drilling", "art.mobility",
         "arm.weapons", "arm.protection", "hvt.weapons", "rkt.weapons", "mec.weapons",
         "cav.weapons", "cav.protection", "mtn.weapons", "mtn.protection", "eng.protection",
         "grn.weapons", "grn.protection", "cav.mobility", "atg.weapons", "mec.protection",
         "hvt.protection", "rkt.protection"]

def _research(api, m):
    if len(api.research) >= 2: return
    tree = api.tree or {}
    st = m["_st"]
    busy = set(r[0] for r in api.research)
    disc_running = any(r[0] in tree for r in api.research)
    nlines = sum(1 for r in api.research if r[0] not in tree)
    net = _net(api)
    if not disc_running:
        cands = []
        scale = 6000.0 + 0.15 * max(0.0, float(api.res))
        for d, tr in tree.items():
            if not tr or tr.get("status") != "open" or (tr.get("gate") or 0) > 0 or d in SKIP: continue
            need = tr.get("res_now") or (tr.get("cost") or {}).get("res", 99999)
            seep = float(tr.get("seeped", 0) or 0)
            if seep > 0.93: continue
            cands.append((-PRIO.get(d, 2) * (1.0 + 1.5 * seep) / (1.0 + need / scale), d, need))
        cands.sort()
        for _, d, need in cands[:6]:
            if st["res"] - need >= 300 and (net > 0 or st["res"] - need > 3000):
                if _ok(api.cmd("research %s" % d)):
                    api.count("disc"); disc_running = True
                    st["res"] -= need
                    break
    if nlines >= 1 or api.res < 1500 or net < 5: return
    if not disc_running and api.res < 3000: return
    for line in LINES:
        tc = api.tech.get(line)
        if not tc or tc.get("status") != "open" or line in busy: continue
        cost = tc.get("cost") or {}
        if any((st.get(k, 0) - (600 if k == "res" else 0)) < v for k, v in cost.items()): continue
        if _ok(api.cmd("research %s" % line)):
            for k, v in cost.items(): st[k] = st.get(k, 0) - v
            api.count("research_line"); return

def _refit(api, m):
    if (api.t // 6) % 2 != 1 or api.res < 1200 or not api.old_units or _draining(api): return
    # wait a few days when a better infantry model is about to be finished
    for r in api.research:
        if str(r[0]) in ("inf.weapons", "inf.protection", "pikes_crossbows") and r[2] < 80 and not m.get("_thr"): return
    rf = m.setdefault("rf", {})
    kmax = 200 if api.res > 1000000 else (120 if api.res > 200000 else (80 if api.res > 5000 else 30))
    k = 0
    st = m["_st"]
    rcm = api.refit_cost or {}
    used = _busy_ids(m)
    for u in api.units:
        if k >= kmax: break
        if not u.get("old") or not u.get("can_refit") or u["id"] in used: continue
        if u["rdy"] < 60 or api.t - rf.get(u["id"], -9999) < 240: continue
        rc = rcm.get(u["type"]) or {}
        if any(st.get(x, 0) < (rc.get(x, 0) or 0) + 1 for x in ("steel", "oil", "rare") if (rc.get(x, 0) or 0) > 0): continue
        if st["res"] - (rc.get("res", 0) or 0) < 1000: break
        if _ok(api.cmd("refit %d" % u["id"])):
            k += 1; api.count("refit")
            for x in ("res", "steel", "oil", "rare"): st[x] = st.get(x, 0) - (rc.get(x, 0) or 0)
        else:
            rf[u["id"]] = api.t; api.count("refit_fail")
    if len(rf) > 3000:
        m["rf"] = dict((a, b) for a, b in rf.items() if api.t - b < 240)

def _policy(api, m):
    if (api.t // 6) % 16 != 5: return
    pe = api.people or {}
    cc = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    if "equality" in (cc.get("family") or []) and pol.get("family") != "equality":
        if _ok(api.cmd("policy family equality")): api.count("pol_family")
    if "public" in (cc.get("health") or []) and pol.get("health") != "public" and _net(api) > 20:
        if _ok(api.cmd("policy health public")): api.count("pol_health")
    restless = len(pe.get("restless") or [])
    rules = cc.get("rule") or []
    cur = pol.get("rule")
    if restless > 8 and cur != "autonomy" and "autonomy" in rules:
        if _ok(api.cmd("policy rule autonomy")): api.count("pol_autonomy")
    elif restless < 2 and cur == "autonomy" and "direct" in rules:
        if _ok(api.cmd("policy rule direct")): api.count("pol_direct")

def _econ(api, m):
    if (api.t // 6) % 4 != 3: return
    try: _depots(api, m)
    except Exception: api.count("err_depots")
    try: _links(api, m)
    except Exception: api.count("err_links")
    eco = api.economy or {}
    works = eco.get("works", []) or []
    busy = set((w[0], w[1]) for w in works)
    nw = len(works)
    st = m["_st"]
    if api.res > 1000000: lim, tries = 220, 70
    elif api.res > 300000: lim, tries = 120, 40
    elif api.res > 100000: lim, tries = 60, 20
    elif api.res > 30000: lim, tries = 25, 8
    elif api.res > 2500: lim, tries = 20, 8
    else: lim, tries = 4, 1
    border = api.border or {}
    rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
    if nw < lim and api.res > 500 and _net(api) > 3:
        n = 0
        for p in (eco.get("provs") or [])[:350]:
            if n >= tries: break
            pid = p["prov"]
            if ("dev", pid) in busy or pid in border: continue
            dc = p.get("dev_cost") or {}
            coal = float(dc.get("coal", 0) or 0)
            cres = float(dc.get("res", 0) or 0)
            if st.get("coal", 0) < coal or st["res"] - cres < 400: continue
            nd = p.get("dev", 0) + 1
            # a level pays only where 50 thousand people stand behind it
            ppl = api.provs.get(pid, {}).get("people")
            if ppl is not None and float(ppl) < 45.0 * nd: continue
            if p.get("can_dev") and nd <= p.get("room", 0):
                if _ok(api.cmd("develop P%d" % pid)):
                    st["coal"] = st.get("coal", 0) - coal
                    st["res"] -= cres
                    api.count("develop"); nw += 1; n += 1
    if nw < lim and api.res > 600:
        bare = [(-(p.get("people") or 0), i) for i, p in api.provs.items()
                if p.get("owner") == "me" and p.get("supplied") and not p.get("infra") and not p.get("harsh") and i not in rows]
        bare.sort()
        cand = list(api.depots or {}) + [p["prov"] for p in (eco.get("provs") or [])[:200]] + [i for _, i in bare[:60]]
        n = 0
        for pid in cand:
            if n >= tries: break
            if ("infra", pid) in busy or pid in border: continue
            r = rows.get(pid)
            inf = int((r.get("infra", 0) if r else api.provs.get(pid, {}).get("infra", 0)) or 0)
            if inf >= 3 or (r is not None and not r.get("can_infra")): continue
            if st.get("steel", 0) < 6 * (inf + 1) + 40: continue
            busy.add(("infra", pid))
            if _ok(api.cmd("build P%d" % pid)):
                api.count("build"); n += 1
                st["steel"] -= 6 * (inf + 1)

def _watch(api, m):
    if api.t % 24 != 0: return
    own = m.get("own", 0)
    h = m.setdefault("ownhist", [])
    h.append(own)
    if len(h) > 30: del h[0]
    pk = max(h)
    if pk > 40 and own < 0.9 * pk:
        if not _defensive(api, m): api.count("def_on")
        m["def_until"] = api.t + 600

def _home(api, m):
    own = m.get("own", 0)
    m["peak"] = max(m.get("peak", 0), own)
    deps = api.depots or {}
    lost_money = False
    for p, held in (m.get("deps_prev") or {}).items():
        if p not in deps:
            m["def_until"] = max(m.get("def_until", -1), api.t + 600)
            api.count("depot_lost")
            if held > max(20000, 0.06 * api.res): lost_money = True
    m["deps_prev"] = dict((p, float(d.get("res_held", 0) or 0)) for p, d in deps.items())
    if api.calls_left <= 0: return
    m["neg"] = m.get("neg", 0) + 6 if _net(api) < 0 else 0
    why = None
    if api.t - m.get("last_crisis", -99999) >= 3000:
        if m["peak"] > 45 and own < 0.8 * m["peak"]:
            why = "Crisis: provinces %d, down from peak %d. wars %s." % (own, m["peak"], ",".join((api.wars or [])[:6]))
        elif lost_money:
            why = "Crisis: lost a depot holding a large share of the treasury."
        elif m["neg"] >= 240 and api.res < 3000:
            why = "Crisis: net negative 10 days; res %d, units %d." % (int(api.res), len(api.units))
        if why and api.call_home(why + " year %d, target %s" % (api.year, m.get("target"))):
            m["last_crisis"] = api.t; m["neg"] = 0; m["peak"] = own
            return
    for i, h in enumerate((10000, 24000)):
        if api.t >= h and m.get("sched2", 0) <= i:
            fs = []
            for f, fr in (api.fronts or {}).items():
                mine, seen = _fstr(api, f)
                fs.append("%s %s %d:%d land %d" % (f, (fr or {}).get("relation"), int(mine), int(seen), int(_land(api, f))))
            txt = "Scheduled review (year %d, %s): own %d, units %d, net %.0f, res %d, target %s, threat %s, ops %d, landings failed %d. Fronts mine:seen " % (
                api.year, api.age, own, len(api.units), _net(api), int(api.res), m.get("target"), m.get("_thr"), len(m["ops"]), m.get("sfail", 0))
            if api.call_home((txt + "; ".join(fs))[:395]): m["sched2"] = i + 1
            return

def tick(api):
    m = api.mem
    m.setdefault("ops", {})
    m.setdefault("col", {})
    m.setdefault("strike", None)
    st = dict(api.stock or {})
    st["res"] = api.res
    m["_st"] = st
    m["_mp"] = api.mp
    try: m["army0"] = api.army(0)
    except Exception: m["army0"] = {}
    try:
        m["own"] = (api.people or {}).get("provinces") or sum(1 for p in api.provs.values() if p.get("owner") == "me")
    except Exception:
        m["own"] = m.get("own", 46)
    try:
        m["_thr"] = _threat(api, m)
        if m["_thr"]: api.count("threat_tick")
    except Exception:
        m["_thr"] = False
    for f, name in ((_watch, "watch"), (_prey_check, "prey"), (_target, "target"), (_diplo, "diplo"),
                    (_research, "research"), (_market, "market"), (_econ, "econ"), (_disband, "disband"),
                    (_refit, "refit"), (_navy, "navy"), (_recruit, "recruit"), (_strike, "strike"),
                    (_ops, "ops"), (_colony, "colony"), (_rescue, "rescue"), (_assign, "assign"),
                    (_frontcap, "frontcap"), (_policy, "policy"), (_home, "home")):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + name)
```
