The front starves because its cap was 500 units a province and stacks reached 866 where supply feeds about 500. Changes: the cap is now about half of what a province feeds; exhausted surplus units rotate to stocked rear provinces and return at readiness 85. Attacks draw only from provinces with stores, limited by stock, and pending attacks from dry provinces are cancelled. Surplus rare is sold daily; the money goes to development, artillery refits (once the running mobility project ends) and research towards gunpowder. Recruiting is capped lower until 1500. Depots grow with each age to raise administration. New conquest and expansion stop before overreach breaks the realm. The finished Yamato landing code is removed.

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

def _over(api):
    return float((api.people or {}).get("over", 0) or 0)

def _fstr(api, f):
    fr = (api.fronts or {}).get(f) or {}
    return float(fr.get("str", 0) or 0), float(fr.get("seen_str", 0) or 0)

def _land(api, f):
    return float(((api.powers or {}).get(f, {}) or {}).get("land", 0) or 0)

def _stock(api, p):
    return float((api.provs.get(p) or {}).get("stock", 0) or 0)

def _can_fight(api, f, own, keep=False):
    mine, seen = _fstr(api, f)
    if mine <= 0: return False
    big = _land(api, f) > own * 0.6
    k = 1.3 if big else 1.5
    if big and api.t > 26000: k = 1.6
    if big and len(api.units) < 1000 and not keep: return False
    if keep: k = 0.9
    return mine >= k * seen

def _threat(api, m):
    own = max(1, m.get("own", 50))
    tg = m.get("target")
    wars = api.wars or []
    for f, fr in (api.fronts or {}).items():
        if not fr or fr.get("relation") == "pact" or f in api.pacts: continue
        mine, seen = _fstr(api, f)
        if seen <= 200: continue
        lim = 1.2
        if f != tg and f in wars and _land(api, f) > own * 0.8: lim = 0.8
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
    # a small fleet: each warship keeps two harbours safe from pirates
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
        # more men than the front can feed are no use: a smaller army until 1500
        cap = max(250, own * (38 if (thr or api.t > 13000) else 21))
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

def _rotate(api, m):
    # provinces eaten empty send their most exhausted surplus to stocked land in the rear
    t = api.t
    rest = m.setdefault("rest", {})
    alive = dict((u["id"], u) for u in api.units)
    for i in list(rest.keys()):
        u = alive.get(i)
        if u is None or t >= rest[i] or (u["rdy"] >= 85 and not u.get("path")): del rest[i]
    if t % 12 != 0: return
    used = _busy_ids(m)
    here = {}
    count = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        p = u["prov"]
        count[p] = count.get(p, 0) + 1
        here.setdefault(p, []).append(u)
    border = api.border or {}
    room = {}
    for p in sorted(here.keys(), key=lambda q: -count[q]):
        n = count[p]
        if n < 40: break
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me": continue
        holds = float(pr.get("holds", 0) or 0)
        if _stock(api, p) > 120 or n <= 0.5 * holds: continue
        worst = 0.0
        for nb in pr.get("nbrs", []):
            e = api.enemy.get(nb)
            if e and _hostile(api, nb): worst = max(worst, float(e.get("str", 0) or 0))
        keep = max(30, int(0.45 * holds), int(min(worst * 1.2 / 100.0, 0.8 * holds)))
        extra = min(300, n - keep)
        if extra <= 0: continue
        cand = [u for u in here[p] if u["id"] not in used and u["id"] not in rest and not u.get("path")
                and not u.get("fighting") and not u.get("garrison") and u["type"] != "rec"
                and u.get("state") not in ("routing", "assault", "refitting")]
        cand.sort(key=lambda u: u["rdy"])
        cand = [u["id"] for u in cand[:extra]]
        if not cand: continue
        seen = set([p]); cur = [p]; depth = 0
        while cur and cand and depth < 7:
            depth += 1
            nxt = []
            for a in cur:
                ap = api.provs.get(a) or {}
                sea = ap.get("sea") or []
                for b in ap.get("nbrs", []):
                    if b in seen or b in sea: continue
                    seen.add(b)
                    bp = api.provs.get(b) or {}
                    if bp.get("owner") != "me" or not bp.get("supplied"): continue
                    nxt.append(b)
                    if b in border or bp.get("harsh") or bp.get("cold") or _stock(api, b) < 250: continue
                    if b not in room:
                        room[b] = int(min(150, 0.6 * float(bp.get("holds", 0) or 0)) - count.get(b, 0))
                    k = min(room[b], len(cand), 100)
                    if k < 5 and k < len(cand): continue
                    if k <= 0: continue
                    go = cand[:k]
                    if _ok(api.cmd("move %s P%d" % (_ids(go), b))):
                        cand = cand[k:]
                        room[b] -= k
                        for i in go: rest[i] = t + 260
                        api.count("rotated", k)
                    else:
                        room[b] = 0
                        api.count("rotate_refused")
                    if not cand: break
                if not cand: break
            cur = nxt

def _assign(api, m):
    used = _busy_ids(m)
    rest = m.get("rest") or {}
    nexp = 0; nex = 0; ngar = 0
    for u in api.units:
        if u.get("explore"): nexp += 1
        if u.get("expand"): nex += 1
        if u.get("garrison"): ngar += 1
    thr = m.get("_thr", False)
    restless = len((api.people or {}).get("restless") or [])
    gwant = max(restless * 2 + 6, int(_gneed(api, m) * 1.35))
    gwant = min(gwant, max(40, len(api.units) // (6 if thr else 3)))
    if api.res > 300000: gwant = max(gwant, min(4000, int(m["gneed"] * 1.1)))
    neutral = bool(api.neutral_border) and _over(api) < 0.5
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
            rest.pop(u["id"], None)
        elif u["id"] in rest:
            continue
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

def _frontcap(api, m):
    # no border province gets more front units than about half of what its supply feeds
    if api.t % 24 != 12 and m.get("cap_v") == 4: return
    hs = []
    for bp in (api.border or {}):
        h = (api.provs.get(bp, {}) or {}).get("holds")
        if h: hs.append(float(h))
    if len(hs) < 3: return
    hs.sort()
    lim = int(max(40, min(320, hs[len(hs) // 2] * (0.65 if m.get("_thr") else 0.48))))
    old = m.get("fmax", 0)
    if m.get("cap_v") == 4 and old and abs(lim - old) < max(10, 0.2 * old): return
    for u in api.units:
        if u.get("front") and not u.get("expand") and u.get("dom", 0) == 0:
            if _ok(api.cmd("front %d max%d" % (u["id"], lim))):
                m["fmax"] = lim; m["cap_v"] = 4; api.count("fmax_set")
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
    if api.t < 2100 or len(api.units) < 700 or m.get("_thr") or _over(api) > 0.8: return
    wars = api.wars or []
    best = None
    for f, s in adj.items():
        if api.t - m.get("tgbad", {}).get(f, -99999) < 1000: continue
        if not _can_fight(api, f, own): continue
        st = 0.0
        for p in s:
            e = api.enemy.get(p)
            if e: st += float(e.get("str", 0) or 0)
        sc = st / len(s) * (1.0 + min(_land(api, f), own * 3) / own)
        # finish the war we have before opening another
        key = (0 if f in wars else 1, sc)
        if best is None or key < best[0]: best = (key, f)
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
    rest = m.get("rest") or {}
    byprov = {}
    recs = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["id"] in used or u["type"] == "mil" or u.get("garrison"): continue
        if u["type"] == "rec":
            if not u.get("explore"): recs.append(u)
            continue
        if u["str"] < 75 or u["rdy"] < 70 or u.get("fighting") or u["id"] in rest: continue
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
            hungry = sum(1 for i in ids if _stock(api, byid[i]["prov"]) < 60)
            if hungry > 0.5 * len(ids):
                # an attack out of empty stores fights at half power
                api.count("op_abort_dry"); done.append(tgt); continue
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
            most = int(max(12, 6.0 * dstr / 90.0)) - len(live)
            if not _defensive(api, m) and most > 0:
                for ap in pr.get("nbrs", []):
                    if provs.get(ap, {}).get("owner") != "me" or _stock(api, ap) < 200: continue
                    us = byprov.get(ap) or []
                    if len(us) < 4 or len(add) >= most: continue
                    us.sort(key=lambda x: -x["rdy"])
                    k = min(len(us) // 2, _spare(api, ap, tgt, us), int(_stock(api, ap) / 5.0), most - len(add))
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
            for i in range(0, len(ids), 100):
                api.cmd("front %s" % _ids(ids[i:i + 100]))
        if provs.get(tgt, {}).get("owner") == "me":
            api.count("op_won"); m["last_win"] = t
        else:
            api.count("op_ended")

    if _draining(api) or len(api.units) < 15 or (t // 6) % 2 != 1: return
    if _over(api) > 0.85:
        # at overreach 1 the realm breaks up: digest first
        api.count("ops_overreach"); return
    quiet = _defensive(api, m) or m.get("_thr", False)
    tg = m.get("target")
    maxops = 4 if tg else 2
    if api.res > 300000 and len(api.units) > 2000: maxops = 10 if tg else 5
    if tg and api.res > 1000000 and len(api.units) > 4000: maxops = 18
    if quiet: maxops = 2
    if len(m["ops"]) >= maxops: return
    taken = _busy_ids(m)
    best = None
    seen = set()
    for bp in (api.border or {}):
        for nb in (provs.get(bp) or {}).get("nbrs", []):
            if nb in seen: continue
            seen.add(nb)
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy" or nb in m["ops"] or not _hostile(api, nb): continue
            name = api.owner_name.get(nb)
            # only the chosen enemy, or one already at war with us
            if name != tg and name not in (api.wars or []): continue
            e = api.enemy.get(nb)
            dstr = float(e["str"]) if e else 0.0
            if name != tg and dstr > 300: continue
            if quiet and dstr > 0: continue
            if not e and not tp.get("visible"): continue
            att = 0.0; rd = 0.0; hv = 0; dirs = 0; pick = []
            for ap in tp.get("nbrs", []):
                if provs.get(ap, {}).get("owner") != "me": continue
                us = [u for u in byprov.get(ap, []) if u["id"] not in taken]
                if not us: continue
                k = _spare(api, ap, nb, us)
                if dstr > 0:
                    # an assault burns 0.5 supplies an hour a unit: only what the stores can carry
                    s = _stock(api, ap)
                    if s < 250: continue
                    k = min(k, int(s / 5.0))
                if k <= 0: continue
                us.sort(key=lambda x: -(x["str"] + x["rdy"]))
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
                # no more than six times the defenders: the rest stays free for the next blow
                lim = int(max(12, 6.0 * dstr / 90.0))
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
    if _defensive(api, m) or m.get("_thr", False): tg = None
    for o in api.offers_in:
        k = o.get("kind"); frm = o.get("frm")
        if k in ("pact", "alliance", "access"):
            good = frm != tg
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
            if f == tg: continue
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
    partners = [f for f in api.pacts if f != tg and (api.pacts[f] or {}).get("kind") != "truce"]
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
    if (api.t // 6) % 4 != 2 or not api.met: return
    st = m["_st"]
    # rare earths pile up unused: sell what lies above a reserve while the price is fair
    keep = 1200 if api.t < 28000 else 2500
    spare = st.get("rare", 0) - keep
    sp = float(((api.market or {}).get("rare") or {}).get("sell_price", 0) or 0)
    if spare >= 20 and sp >= 3 and api.res < 300000:
        k = int(min(spare, 250))
        if _ok(api.cmd("sell rare %d" % k)):
            st["rare"] -= k
            api.count("sell_rare", k)
    if api.res < 2500: return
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

# depots add 10 provinces each to what we can administer, up to the age's own number
MAXDEP = {"ancient": 9, "medieval": 12, "gunpowder": 16, "industrial": 22, "great-war": 30, "modern": 39, "space": 49}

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
    maxd = MAXDEP.get(str(api.age), 12)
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
    if best and best[2] > 60 and _ok(api.cmd("depot P%d 1" % best[1])): api.count("depot")

def _links(api, m):
    if (api.t // 6) % 16 != 7 or api.res < 3000 or _net(api) < 10: return
    known = set(api.known or [])
    # the border provinces that hold most of the army first, each from its nearest depot; then the depots
    deps = [d for d in (api.depots or {})]
    cnt = {}
    for u in api.units: cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    goals = []
    for p in sorted([p for p in (api.border or {}) if cnt.get(p, 0) >= 60], key=lambda p: -cnt[p])[:8]:
        a = api.provs.get(p) or {}
        near = None
        for d in deps:
            q = api.provs.get(d) or {}
            dd = (a.get("x", 0) - q.get("x", 0)) ** 2 + (a.get("y0", 0) - q.get("y0", 0)) ** 2
            if near is None or dd < near[0]: near = (dd, d)
        if near and near[1] != p: goals.append((near[1], p))
    goals += [(api.capital, d) for d in deps if d != api.capital]
    kind = None
    if "railways" in known and m["_st"].get("steel", 0) > 600 and api.res > 20000: kind = "rail"
    elif "roads" in known: kind = "road"
    if not kind: return
    tried = m.setdefault("ltried", {})
    n = 0
    for a, d in goals:
        key = "%s:%d:%d" % (kind, a, d)
        if api.t - tried.get(key, -99999) < 2000: continue
        tried[key] = api.t
        if _ok(api.cmd("%s P%d P%d" % (kind, a, d))): api.count("link_" + kind)
        n += 1
        if n >= 2: return

PRIO = {"galleys": 16, "roads": 9, "crop_rotation": 12, "banking": 10, "steam_power": 10, "railways": 8,
        "iron_working": 7, "pikes_crossbows": 12, "matchlock": 9, "rifling": 8, "machine_guns": 8,
        "assault_rifles": 8, "masonry": 6, "castles": 5, "siege_engines": 7, "gunpowder": 11,
        "steel_guns": 6, "heavy_artillery": 6, "combustion": 6, "tanks": 6, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 5, "stirrup": 3, "dragoons": 3, "grenadiers": 4,
        "field_engineering": 4, "hillmen": 3, "trebuchet": 11, "rocket_artillery": 5,
        "heavy_armour": 5, "composite_armour": 5, "flight": 3, "jet_engines": 3, "rocketry": 4,
        "satellites": 3, "sailing": 8, "navigation": 8, "irrigation": 8,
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

NEWMODEL = {"pikes_crossbows": "inf", "matchlock": "inf", "rifling": "inf", "machine_guns": "inf",
            "assault_rifles": "inf", "trebuchet": "art", "gunpowder": "art", "steel_guns": "art",
            "heavy_artillery": "art", "stirrup": "cav", "dragoons": "cav"}

def _refit(api, m):
    if (api.t // 6) % 2 != 1 or api.res < 1200 or not api.old_units or _draining(api): return
    # a type whose next model is about to be finished waits for it
    wait = set()
    if not m.get("_thr"):
        for r in api.research:
            name = str(r[0])
            if name in NEWMODEL:
                if r[2] < 80: wait.add(NEWMODEL[name])
            elif "." in name and r[2] < 200:
                wait.add(name.split(".")[0])
    rf = m.setdefault("rf", {})
    kmax = 200 if api.res > 1000000 else (120 if api.res > 200000 else (80 if api.res > 5000 else 30))
    k = 0
    st = m["_st"]
    rcm = api.refit_cost or {}
    used = _busy_ids(m)
    for u in api.units:
        if k >= kmax: break
        if not u.get("old") or not u.get("can_refit") or u["id"] in used or u["type"] in wait: continue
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
    elif restless < 2 and cur == "autonomy" and "direct" in rules and _over(api) < 0.1:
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
    elif api.res > 5000: lim, tries = 45, 15
    elif api.res > 2500: lim, tries = 20, 8
    else: lim, tries = 4, 1
    border = api.border or {}
    rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
    if nw < lim and api.res > 500 and _net(api) > 3:
        n = 0
        cand = []
        for p in (eco.get("provs") or []):
            pid = p["prov"]
            if ("dev", pid) in busy or pid in border: continue
            pr = api.provs.get(pid) or {}
            nd = (p.get("dev", 0) or 0) + 1
            if not p.get("can_dev") or nd > (p.get("room", 0) or 0) or not pr.get("supplied"): continue
            ig = pr.get("integ")
            ig = 1.0 if ig is None else float(ig)
            if ig < 0.35: continue
            # a level pays in full only where 50 thousand people stand behind it
            ppl = pr.get("people")
            ppl = 50.0 * nd if ppl is None else float(ppl)
            work = min(1.0, max(0.1, ppl / 50.0 - (nd - 1)))
            if work < 0.55: continue
            gain = (0.3 * float(p.get("base", 1) or 1) + 0.8) * work * (0.25 + 0.75 * ig)
            cand.append((-gain / nd, pid, p))
        cand.sort(key=lambda x: (x[0], x[1]))
        for _, pid, p in cand:
            if n >= tries or nw >= lim: break
            dc = p.get("dev_cost") or {}
            coal = float(dc.get("coal", 0) or 0)
            cres = float(dc.get("res", 0) or 0)
            if st.get("coal", 0) < coal or st["res"] - cres < 1200: continue
            if _ok(api.cmd("develop P%d" % pid)):
                st["coal"] = st.get("coal", 0) - coal
                st["res"] -= cres
                api.count("develop"); nw += 1; n += 1
    if nw < lim and api.res > 600:
        cnt = {}
        for u in api.units: cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
        # crowded border provinces first: streets and stores bring more supplies in
        front = [p for p in sorted(border, key=lambda q: -cnt.get(q, 0)) if cnt.get(p, 0) >= 50]
        fset = set(front)
        bare = [(-(p.get("people") or 0), i) for i, p in api.provs.items()
                if p.get("owner") == "me" and p.get("supplied") and not p.get("infra") and not p.get("harsh") and i not in rows]
        bare.sort()
        cand = front + list(api.depots or {}) + [p["prov"] for p in (eco.get("provs") or [])[:200]] + [i for _, i in bare[:60]]
        n = 0
        for pid in cand:
            if n >= tries: break
            if ("infra", pid) in busy or (pid in border and pid not in fset): continue
            r = rows.get(pid)
            inf = int((r.get("infra", 0) if r else api.provs.get(pid, {}).get("infra", 0)) or 0)
            if inf >= 3 or (r is not None and not r.get("can_infra")): continue
            if st.get("steel", 0) < 6 * (inf + 1) + 40 or st["res"] < 30 * (inf + 1) + 500: continue
            busy.add(("infra", pid))
            if _ok(api.cmd("build P%d" % pid)):
                api.count("build"); n += 1
                st["steel"] -= 6 * (inf + 1)
                st["res"] -= 30 * (inf + 1)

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
    deps = api.depots or {}
    for p in (m.get("deps_prev") or {}):
        if p not in deps:
            m["def_until"] = max(m.get("def_until", -1), api.t + 600)
            api.count("depot_lost")
    m["deps_prev"] = dict((p, float(d.get("res_held", 0) or 0)) for p, d in deps.items())

def tick(api):
    m = api.mem
    m.setdefault("ops", {})
    m.setdefault("col", {})
    m.setdefault("rest", {})
    m["strike"] = None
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
    for f, name in ((_watch, "watch"), (_frontcap, "frontcap"), (_target, "target"), (_diplo, "diplo"),
                    (_research, "research"), (_market, "market"), (_econ, "econ"), (_disband, "disband"),
                    (_refit, "refit"), (_navy, "navy"), (_recruit, "recruit"),
                    (_ops, "ops"), (_colony, "colony"), (_rescue, "rescue"), (_rotate, "rotate"),
                    (_assign, "assign"), (_policy, "policy"), (_home, "home")):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + name)
```
