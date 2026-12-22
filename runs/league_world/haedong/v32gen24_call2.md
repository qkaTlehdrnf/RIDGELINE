Zhongyuan matches my front strength, so its pact stays and is renewed; the strongholds keep at least 85% of their men. Siberia (287 provinces, about 700 units) is the prey: I let its pact lapse at t3918 instead of breaking it. We do not touch its land yet, so expansion parties first fill the neutral gap, then a task force of up to 12% of the army works that border with several small, high-odds assaults at once. Each conquest leaves a garrison. Overreach is the brake: extra depots (+10 administrable provinces each) are opened, and conquest stops at 0.4. Pikes and crossbows follow crop rotation for better infantry. The last call is kept for later.

```python
PREY = ("siberia",)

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

def _over(api):
    return float((api.people or {}).get("over", 0) or 0)

def _draining(api):
    return _net(api) < 0 and api.res < 20000

def _defensive(api, m):
    return api.t < m.get("def_until", -1)

def _busy_ids(m):
    # units tied to a running assault or a landing
    s = set()
    for o in m["ops"].values(): s.update(o["ids"])
    for o in m.get("sea", {}).values(): s.update(o["ids"])
    return s

def _fstr(api, f):
    fr = (api.fronts or {}).get(f) or {}
    return float(fr.get("str", 0) or 0), float(fr.get("seen_str", 0) or 0)

def _front_ok(api, f):
    mine, seen = _fstr(api, f)
    return mine > 0 and mine >= 1.5 * seen

def _strong(api, f, keep=False):
    # may we fight a neighbour of our own size or bigger?
    if api.t < 26000 or api.res < 200000 or len(api.units) < 2500: return False
    mine, seen = _fstr(api, f)
    if mine <= 0: return False
    k = 1.6 if api.t > 50000 else 2.2
    if keep: k = 1.25
    return mine >= k * seen

def _soft(api, m, f, keep=False):
    # a big but thinly held neighbour: what stands on its border is small against our whole army
    if f not in (api.fronts or {}): return False
    if len(api.units) < 1200: return False
    if _over(api) > (0.40 if keep else 0.25): return False
    _, seen = _fstr(api, f)
    total = 100.0 * len(api.units)
    return seen <= (0.20 if keep else 0.08) * total

def _tofront(api, m, ids):
    # back to the line: to the target's border while there is one
    if not ids: return
    s = ",".join(str(i) for i in ids)
    tg = m.get("target")
    if tg and tg in (api.fronts or {}):
        if str(api.cmd("front %s vs %s" % (s, tg))).startswith("ok"): return
    api.cmd("front %s" % s)

def _land(api, f):
    pw = api.powers or {}
    return float((pw.get(f, {}) or {}).get("land", 0) or 0)

def _threat(api, m):
    own = max(1, m.get("own", 50))
    tg = m.get("target")
    fronts = api.fronts or {}
    for f in (api.wars or []):
        if f == tg: continue
        if _land(api, f) > own * 0.8 and f in fronts:
            mine, seen = _fstr(api, f)
            if seen > 200 and seen > 0.5 * mine:
                if f in PREY and seen < 6000: continue
                return True
    for f, fr in fronts.items():
        if not fr or fr.get("relation") == "pact": continue
        mine = float(fr.get("str", 0) or 0)
        seen = float(fr.get("seen_str", 0) or 0)
        if f == tg or f in PREY:
            # the task force may still be on its way
            if seen > 6000 and seen > 1.5 * mine: return True
            continue
        if seen > 200 and seen > 1.2 * mine: return True
    return False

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
    if st["res"] - c.get("res", 0) * n < m.get("_floor", 400): return False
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
    if api.res < 30000 or _net(api) < 20: return
    if "mil" not in (api.can_raise or []): return
    a = m.get("army0") or {}
    tot = max(1, a.get("n", len(api.units)))
    if a.get("dry", 0) / float(tot) > 0.08: return
    b = api.budget or {}
    nat = b.get("net_after_training")
    if nat is not None and nat < 15 and api.res < 300000: return
    city = _rcity(api)
    if city is None: return
    n = int(min(gdef, 40 if api.res > 300000 else 15))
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
        if _net(api) < 10 and not xrich: lim = 0.45
        allow = lim * inc
        if thr and rich: allow += api.res / 250.0
        elif vrich: allow += api.res / 600.0
        if inc > 0 and upk > allow:
            api.count("recruit_blocked_upkeep"); return
        nat = b.get("net_after_training")
        if not xrich and not (thr and rich) and nat is not None and nat < max(5, inc * (0.06 if vrich else 0.15)):
            api.count("recruit_blocked_net"); return
        if _net(api) < 8 and api.res < 2500:
            api.count("recruit_blocked_net"); return
        cap = max(250, own * 24) if rich else max(250, own * 22)
        hard = 11000 if vrich else 6000
        if vrich: cap = max(cap, own * 28)
        if xrich:
            hard = 24000; cap = max(cap, own * 55)
        if thr:
            cap = max(cap, own * 30)
            if rich: hard = max(hard, 12000)
        # units still in training count too, or the cap would be overshot
        coming = int(b.get("in_training", 0) or 0) if not isinstance(b.get("in_training"), dict) else sum(b["in_training"].values())
        ng = m.get("ngar", 0)
        if n + coming - ng > cap or n + coming - ng > hard:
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
    kmax = 18 if xrich else (10 if vrich else (8 if api.res > 6000 else 4))
    if thr:
        if vrich: kmax = 30
        elif rich: kmax = max(kmax, 15)
        else: kmax = max(kmax, 10)
        api.count("recruit_threat")
    k = 0
    for typ in want:
        if typ not in can: continue
        if api.t - blk.get(typ, -9999) < 48: continue
        if typ == "mil" and k > 0: break
        while k < kmax and _afford(api, m, typ):
            r = str(api.cmd("recruit %s 1 P%d" % (typ, city)))
            if not r.startswith("ok"):
                blk[typ] = api.t
                api.count("recruit_refused")
                break
            _spend(m, api.unit_costs.get(typ) or {})
            k += 1
            api.count("recruit_" + typ)
            if typ != "inf" and not (typ == "art" and k < 3): break
        if k >= kmax: break

def _ships(api, m):
    # a few warships: they keep pirates off the sea trade
    if (api.t // 6) % 8 != 3: return
    if "shp" not in (api.can_raise or []): return
    if m.get("_thr") or _net(api) < 40 or api.res < 4000: return
    have = sum(1 for u in api.units if u["type"] == "shp")
    if have + m.get("shp_wait", 0) >= (6 if api.res < 100000 else 14):
        if api.t - m.get("shp_last", 0) > 400: m["shp_wait"] = 0
        return
    if api.t - m.get("shp_last", -9999) > 400: m["shp_wait"] = 0
    if api.t - m.get("shp_bad", -9999) < 480: return
    if not _afford(api, m, "shp"): return
    for c in (api.cities or []):
        p = api.provs.get(c, {}) or {}
        if not p.get("coast") or not p.get("supplied"): continue
        if str(api.cmd("recruit shp 1 P%d" % c)).startswith("ok"):
            _spend(m, api.unit_costs.get("shp") or {})
            m["shp_last"] = api.t; m["shp_wait"] = m.get("shp_wait", 0) + 1
            api.count("recruit_shp")
            return
    m["shp_bad"] = api.t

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
    used = _busy_ids(m)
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
    ops_ids = _busy_ids(m)
    nexp = 0; nex = 0; ngar = 0
    for u in api.units:
        if u.get("explore"): nexp += 1
        if u.get("expand"): nex += 1
        if u.get("garrison"): ngar += 1
    restless = len((api.people or {}).get("restless") or [])
    if api.res > 300000: gcap = 4000
    elif api.res > 50000: gcap = 1200
    elif api.res > 15000: gcap = 400
    else: gcap = 240
    gwant = restless * 6 + 6
    if api.res > 15000 or api.age == "ancient" or api.age == "medieval":
        try:
            ui = _unint(api, m)
            gwant = max(gwant, int(ui * 1.15) + 4, int(m.get("gneed", 0)))
        except Exception:
            api.count("err_unint")
    gwant = min(gcap, gwant)
    m["gdef"] = max(0, gwant - ngar)
    thr = m.get("_thr", False)
    # militia already on the front may be drawn off to hold new land
    if not thr and gwant - ngar >= 2 and (api.t // 6) % 4 == 2:
        pull = []
        for u in api.units:
            if len(pull) >= min(10, gwant - ngar): break
            if u["type"] == "mil" and u.get("front") and not u.get("fighting") and not u.get("path") and u["id"] not in ops_ids:
                pull.append(u["id"])
        if pull and str(api.cmd("garrison %s" % ",".join(str(i) for i in pull))).startswith("ok"):
            ngar += len(pull); api.count("garrison", len(pull))
            ops_ids.update(pull)
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u["id"] in ops_ids: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison") or u.get("path"): continue
        if u.get("plan", -1) != -1: continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored and nexp < 4:
                api.cmd("explore %d" % u["id"]); nexp += 1
            else:
                api.cmd("front %d" % u["id"])
        elif u["type"] in ("inf", "mil") and ngar < gwant and (u["type"] == "mil" or not thr or ngar < gwant // 2):
            api.cmd("garrison %d" % u["id"]); ngar += 1; api.count("garrison")
        elif u["type"] in ("inf", "cav", "mot", "mtn") and api.neutral_border and nex < (25 if thr else 70):
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            api.cmd("front %d" % u["id"])
    m["ngar"] = ngar
    m["gdef"] = max(0, gwant - ngar)

def _gap(api, m):
    # fill the free land between us and the prey, so that a common border comes about
    if api.t % 48 != 0: return
    if m.get("_thr") or _defensive(api, m) or _over(api) > 0.4: return
    provs = api.provs
    if any(f in (api.fronts or {}) and len(((api.fronts or {}).get(f) or {}).get("provs") or []) >= 3 for f in PREY):
        return
    nb_free = set()
    for bp in (api.neutral_border or []):
        for q in (provs.get(bp, {}) or {}).get("nbrs", []):
            if (provs.get(q, {}) or {}).get("owner") == "neutral": nb_free.add(q)
    goal = []
    for q in nb_free:
        pr = provs[q]
        near = 0
        for r in pr.get("nbrs", []):
            if api.owner_name.get(r) in PREY: near += 1
        if near and not pr.get("harsh"): goal.append((-near, -float(pr.get("y", 0) or 0), q))
    if not goal:
        # nothing touches both sides yet: go for the free land nearest to theirs
        theirs = [provs[p] for p, f in api.owner_name.items() if f in PREY and p in provs]
        if not theirs: return
        for q in nb_free:
            pr = provs[q]
            if pr.get("harsh"): continue
            d = min((t.get("x", 0) - pr.get("x", 0)) ** 2 + (t.get("y0", 0) - pr.get("y0", 0)) ** 2 for t in theirs)
            goal.append((d, 0.0, q))
    if not goal: return
    goal.sort()
    busy = _busy_ids(m)
    idle = [u["id"] for u in api.units if u.get("expand") and not u.get("path") and not u.get("fighting")
            and u["id"] not in busy and u["str"] >= 60]
    i = 0
    for _, _, q in goal[:3]:
        part = idle[i:i + 12]
        if len(part) < 4: break
        if str(api.cmd("expand %s P%d" % (",".join(str(x) for x in part), q))).startswith("ok"):
            api.count("gap_party")
        i += 12

def _force(api, m):
    # a task force for the target's border; the lines facing the other neighbours stay manned
    if not m.get("fw"):
        # strong pact partners keep facing full lines, a weak enemy does not drain them
        r = str(api.cmd("frontweights 1.5 1"))
        m["fw"] = 1
        api.count("fw_ok" if r.startswith("ok") else "fw_refused")
    if api.t % 24 != 6: return
    tg = m.get("target")
    fronts = api.fronts or {}
    force = m.get("force") or []
    if not tg or tg not in fronts:
        if force and not tg:
            alive = set(u["id"] for u in api.units if u.get("front"))
            ids = [i for i in force if i in alive]
            if ids: api.cmd("front %s" % ",".join(str(i) for i in ids))
            m["force"] = []
            m["fkeep"] = {}
        return
    if m.get("_thr") or _defensive(api, m): return
    byid = {u["id"]: u for u in api.units}
    force = [i for i in force if i in byid and not byid[i].get("garrison")]
    want = int(min(700, 0.12 * len(api.units)))
    miss = want - len(force)
    if miss < 10:
        m["force"] = force
        return
    busy = _busy_ids(m)
    have = set(force)
    guard = set()
    for f, fr in fronts.items():
        if f != tg: guard.update((fr or {}).get("provs") or [])
    tp = [api.provs[p] for p in (fronts[tg].get("provs") or []) if p in api.provs]
    if not tp: return
    num = {}
    for u in api.units:
        if u.get("dom", 0) == 0: num[u["prov"]] = num.get(u["prov"], 0) + 1
    # a guarded province never gives more than 15% of what stood there when the campaign began
    base = m.setdefault("fkeep", {})
    for p in guard:
        if p not in base: base[p] = int(0.85 * num.get(p, 0))
    cand = []
    for u in api.units:
        if u["type"] not in ("inf", "art", "cav", "mtn", "grn") or u["id"] in have or u["id"] in busy: continue
        if not u.get("front") or u.get("expand") or u.get("path") or u.get("fighting"): continue
        if u["str"] < 80 or u.get("state") == "refitting": continue
        pr = api.provs.get(u["prov"])
        if not pr: continue
        d = min((q.get("x", 0) - pr.get("x", 0)) ** 2 + (q.get("y0", 0) - pr.get("y0", 0)) ** 2 for q in tp)
        cand.append((1 if u["prov"] in guard else 0, d, u["id"], u["prov"]))
    cand.sort()
    add = []
    for g, _, i, p in cand:
        if len(add) >= miss: break
        if g:
            if num.get(p, 0) <= base.get(p, 0): continue
            num[p] -= 1
        add.append(i)
    if add:
        r = str(api.cmd("front %s vs %s" % (",".join(str(i) for i in add), tg)))
        if r.startswith("ok"):
            force += add
            api.count("force_added", len(add))
        else:
            api.count("force_refused")
    m["force"] = force

def _overseas(api, m):
    # landings on free coasts within reach of our shipping
    sea = m.setdefault("sea", {})
    bad = m.setdefault("sea_bad", {})
    if not sea and (api.t // 6) % 4 != 1: return
    provs = api.provs
    byid = {u["id"]: u for u in api.units}
    for tgt in list(sea.keys()):
        o = sea[tgt]
        ids = [i for i in o["ids"] if i in byid]
        o["ids"] = ids
        pr = provs.get(tgt, {}) or {}
        own = pr.get("owner")
        if not ids:
            bad[tgt] = api.t; del sea[tgt]; api.count("land_lost"); continue
        s = ",".join(str(i) for i in ids)
        if own == "me":
            # one stays behind, the others go on from the beachhead
            api.cmd("garrison %d" % ids[0])
            if len(ids) > 1:
                api.cmd("expand %s" % ",".join(str(i) for i in ids[1:]))
            del sea[tgt]; api.count("land_won"); continue
        avg = sum(byid[i]["str"] for i in ids) / float(len(ids))
        if own == "enemy" or avg < 40 or api.t - o["t"] > 400:
            api.cmd("front %s" % s)
            bad[tgt] = api.t; del sea[tgt]; api.count("land_ended"); continue
        if (api.t - o["t"]) % 48 == 0:
            idle = [i for i in ids if not byid[i].get("path") and byid[i]["prov"] != tgt and not byid[i].get("at_sea")]
            if idle: api.cmd("move %s P%d" % (",".join(str(i) for i in idle), tgt))
    if (api.t // 6) % 4 != 1: return
    if m.get("_thr") or _defensive(api, m) or _draining(api): return
    if not api.transport_speed or not api.overseas: return
    if _over(api) > 0.1: return
    maxp = 5 if len(api.units) < 1500 else 9
    if len(sea) >= maxp: return
    away = sum(len(o["ids"]) for o in sea.values())
    if away > 0.12 * len(api.units): return
    used = _busy_ids(m)
    src = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] != "inf" or u["id"] in used: continue
        if u.get("garrison") or u.get("path") or u.get("fighting") or u.get("at_sea"): continue
        if u.get("plan", -1) != -1 or u.get("state") == "refitting": continue
        if u["str"] < 85 or u["rdy"] < 75: continue
        src.setdefault(u["prov"], []).append(u["id"])
    pool = [(p, l) for p, l in src.items() if len(l) >= 30 and (provs.get(p, {}) or {}).get("owner") == "me"]
    if not pool: return
    cands = []
    for p, z in api.overseas.items():
        pr = provs.get(p) or {}
        if pr.get("owner") != "neutral" or p in sea or pr.get("harsh") or pr.get("cold"): continue
        if api.t - bad.get(p, -99999) < 960: continue
        if api.enemy.get(p): continue
        loc = pr.get("locals")
        try:
            loc = float(loc) if loc is not None else 280.0
        except Exception:
            loc = 280.0
        need = int(math.ceil(loc * 3.0 * (0.6 + 0.4 * _tdef(pr)) / 100.0)) + 1
        need = max(4, need)
        if need > 24: continue
        d, sp = min((((provs[q].get("x", 0) or 0) - (pr.get("x", 0) or 0)) ** 2 +
                     ((provs[q].get("y0", 0) or 0) - (pr.get("y0", 0) or 0)) ** 2, q) for q, _ in pool)
        val = 1.0 + float(pr.get("y", 0) or 0) + (4.0 if pr.get("city") else 0.0)
        if pr.get("jungle"): val *= 0.6
        sc = val / (1.0 + math.sqrt(d) / 25.0) / (1.0 + need / 12.0)
        cands.append((-sc, p, sp, need))
    cands.sort()
    left = dict(pool)
    started = 0
    for _, p, sp, need in cands:
        if started >= 2 or len(sea) >= maxp: break
        l = left.get(sp) or []
        if len(l) < need + 20: continue
        ids = l[:need]
        if str(api.cmd("move %s P%d" % (",".join(str(i) for i in ids), p))).startswith("ok"):
            left[sp] = l[need:]
            sea[p] = {"t": api.t, "ids": ids}
            started += 1; api.count("landing")
        else:
            bad[p] = api.t; api.count("landing_refused")
            api.cmd("front %s" % ",".join(str(i) for i in ids))
            break

def _frontcap(api, m):
    if api.t % 24 != 12: return
    hs = []
    for bp in (api.border or {}):
        h = (api.provs.get(bp, {}) or {}).get("holds")
        if h: hs.append(float(h))
    if len(hs) < 3: return
    hs.sort()
    lim = int(max(40, min(400, hs[len(hs) // 3] * 1.15)))
    if m.get("_thr"): lim = int(lim * 1.4)
    if abs(lim - m.get("fmax", 0)) < 10: return
    fid = None
    force = set(m.get("force") or [])
    busy = _busy_ids(m)
    for u in api.units:
        if u.get("front") and not u.get("expand") and u.get("dom", 0) == 0 and u["id"] not in force and u["id"] not in busy:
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
    if tg and _over(api) > 0.45:
        m["target"] = None; api.count("target_dropped_over"); return
    if tg and _land(api, tg) > own * 0.8 and not _strong(api, tg, True) and not _soft(api, m, tg, True):
        m["target"] = None; api.count("target_dropped_big"); tg = None
    if tg and tg in adj:
        if api.t - m.get("last_win", 0) < 3000 or api.t - m.get("tg_since", 0) < 3000:
            if tg in api.pacts and (api.pacts[tg] or {}).get("kind") != "truce":
                small = _land(api, tg) < own * 0.6 and _front_ok(api, tg)
                e = (api.pacts[tg] or {}).get("ends")
                # a pact about to run out is left to lapse: no broken word
                if (small or _strong(api, tg)) and not m.get("_thr") and (e is None or e - api.t > 200):
                    api.cmd("break %s" % tg)
            return
    if m.get("_thr"):
        if tg and tg not in adj: m["target"] = None
        return
    if _over(api) > 0.3: return
    best = None
    for f, s in adj.items():
        if len(s) < 2 or (f == tg and len(adj) > 1): continue
        land = _land(api, f)
        big = land > own * 0.6
        soft = f in PREY and _soft(api, m, f)
        if big and not soft and not _strong(api, f): continue
        if not soft and not _front_ok(api, f): continue
        if not soft and api.t < 5400: continue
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
        pa = api.pacts.get(f)
        if pa and pa.get("kind") != "truce":
            e = pa.get("ends")
            if e is None or e - api.t > 200:
                api.cmd("break %s" % f)
    elif tg and tg not in adj:
        m["target"] = None

def _need(tp):
    # strength ratio wanted before an assault: 3.0 on plain, 3.6 on hill, 4.2 in mountains
    return 3.0 * (0.6 + 0.4 * _tdef(tp))

def _ops(api, m):
    t = api.t
    byid = {u["id"]: u for u in api.units}
    provs = api.provs
    used = _busy_ids(m)
    byprov = {}
    recs = []
    for u in api.units:
        if u.get("dom", 0) != 0: continue
        if u["id"] in used or u["type"] == "mil": continue
        if u.get("garrison"): continue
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
        if not o.get("go"):
            if _defensive(api, m):
                done.append(tgt); continue
            bon = [byid[i].get("bonus", 0) for i in ids]
            avg = sum(bon) / max(1, len(bon))
            rdy = sum(byid[i].get("rdy", 0) for i in ids) / max(1, len(ids))
            if t - o["start"] >= 120 or (t - o["start"] >= 36 and avg >= 40):
                att = sum(byid[i]["str"] for i in ids)
                e = api.enemy.get(tgt)
                dstr = float(e["str"]) if e else 0.0
                if rdy < 70 or avg < 30:
                    api.count("op_abort_rdy"); done.append(tgt); continue
                if att < 0.8 * _need(pr) * dstr:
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
            e = api.enemy.get(tgt)
            if run > 130 or (e and float(e.get("str", 0) or 0) > 0.7 * sum(byid[i]["str"] for i in ids)):
                done.append(tgt)
            continue
        if run < 48: continue
        e = api.enemy.get(tgt)
        dstr = float(e["str"]) if e else 0.0
        live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["rdy"] >= 12]
        if run % 24 == 0:
            # worn units go back to the line, rested neighbours take their place
            ls = set(live)
            worn = [i for i in ids if i not in ls]
            if worn and len(live) > 0:
                _tofront(api, m, worn)
            add = []
            if not _defensive(api, m) and sum(byid[i]["str"] for i in live) < 4.0 * dstr:
                for ap in pr.get("nbrs", []):
                    if provs.get(ap, {}).get("owner") != "me": continue
                    us = byprov.get(ap) or []
                    if len(us) < 4: continue
                    us.sort(key=lambda x: -x["rdy"])
                    k = len(us) // 2
                    add += [u["id"] for u in us[:k]]
                    byprov[ap] = us[k:]
            fresh_str = sum(byid[i]["str"] for i in add)
            live_str = sum(byid[i]["str"] for i in live)
            if add and live_str + fresh_str >= 2.0 * dstr:
                api.cmd("move %s P%d" % (",".join(str(i) for i in add), tgt))
                live = live + add
                api.count("op_reinforced")
            if live: o["ids"] = live
        att = sum(byid[i]["str"] for i in live)
        if not live or att < 1.8 * dstr or run > 330:
            api.count("op_stop_odds"); done.append(tgt)
    for tgt in done:
        o = m["ops"].pop(tgt)
        ids = [i for i in o["ids"] if i in byid]
        won = provs.get(tgt, {}).get("owner") == "me"
        if won and len(ids) > 1:
            # new land rises without troops in it
            g = None
            for i in ids:
                if byid[i]["type"] == "inf" and byid[i]["prov"] == tgt: g = i; break
            if g is not None and str(api.cmd("garrison %d" % g)).startswith("ok"):
                ids = [i for i in ids if i != g]
        if ids:
            _tofront(api, m, ids)
        if won:
            api.count("op_won"); m["last_win"] = t
        else:
            api.count("op_ended")

    if _draining(api): return
    if _over(api) > 0.45: return
    defn = _defensive(api, m)
    thr = m.get("_thr", False)
    tg = m.get("target")
    own = max(1, m.get("own", 50))
    maxops = 10 if tg else 3
    if api.res > 300000 and len(api.units) > 2000: maxops = 12 if tg else 6
    if tg and api.res > 1000000 and len(api.units) > 4000: maxops = 18
    if defn or thr: maxops = 2
    if len(m["ops"]) >= maxops or (t // 6) % 2 != 1: return
    if len(api.units) < 15: return
    # units given to a running assault this very hour must not be picked again
    taken = _busy_ids(m)
    cands = []
    seen_t = set()
    for bp in api.border:
        pr = provs.get(bp)
        if not pr: continue
        for nb in pr.get("nbrs", []):
            if nb in seen_t: continue
            seen_t.add(nb)
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy" or nb in m["ops"]: continue
            if not _hostile(api, nb): continue
            e = api.enemy.get(nb)
            dstr = float(e["str"]) if e else 0.0
            name = api.owner_name.get(nb)
            if name != tg:
                # do not start a war with a strong neighbour over one province while a pact is only lapsing
                if name and not _front_ok(api, name): continue
                if name and _land(api, name) > own * 0.6 and name not in (api.wars or []): continue
                if tg and dstr > 300: continue
            if (defn or thr) and dstr > 0: continue
            if not e and not tp.get("visible"): continue
            att = 0.0; rd = 0.0; hv = 0; nn = 0; dirs = 0; pick = []
            # no more than the job needs, so that several assaults can run side by side
            enough = 0.6 * (3.5 * _need(tp) * dstr + 500.0)
            for ap in tp.get("nbrs", []):
                if provs.get(ap, {}).get("owner") != "me": continue
                us = [u for u in byprov.get(ap, []) if u["id"] not in taken]
                if not us: continue
                us = sorted(us, key=lambda x: (-x["str"], 0 if x["type"] == "cav" else 1))
                take = us[:max(1, (len(us) * 2) // 3)] if len(us) > 1 else us
                if len(us) == 1 and dstr > 0: continue
                dirs += 1
                part = 0.0
                for u in take:
                    if part >= enough: break
                    part += u["str"]
                    pick.append(u["id"]); att += u["str"]; rd += u["rdy"]; nn += 1
                    if u["type"] in ("art", "eng", "arm", "rkt", "hvt"): hv += 1
            if not pick: continue
            if dstr <= 0:
                cands.append((-(5.0 + (tp.get("y", 0) or 0)), nb, pick[:4], 0.0, "empty"))
                continue
            if att < _need(tp) * dstr: continue
            if rd / nn < 78: continue
            p = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.45, rd / nn / 100.0, hv / float(nn), dirs)
            if p < 0.7: continue
            p0 = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.0, rd / nn / 100.0, hv / float(nn), dirs)
            quick = p0 >= 0.8 and att >= 2.0 * _need(tp) * dstr
            sc = p * 4 + (tp.get("y", 0) or 0) * 0.3 + (3 if tp.get("city") else 0) + min(3.0, att / (dstr + 1.0) / 4.0)
            cands.append((-sc, nb, pick, _need(tp) * dstr, "quick" if quick else "plan"))
    cands.sort(key=lambda c: (c[0], c[1]))
    started = 0
    for _, tgt, pick, want, kind in cands:
        if started >= 3 or len(m["ops"]) >= maxops: break
        ids = [i for i in pick if i not in taken]
        if not ids: continue
        if kind != "empty" and (len(ids) < 0.7 * len(pick) or sum(byid[i]["str"] for i in ids) < want): continue
        sel = ",".join(str(i) for i in ids)
        if kind == "plan":
            r = str(api.cmd("prepare %s P%d" % (sel, tgt)))
        else:
            r = str(api.cmd("move %s P%d" % (sel, tgt)))
        if not r.startswith("ok"):
            api.count("op_refused"); continue
        o = {"start": t, "ids": ids, "go": 0 if kind == "plan" else t}
        if kind == "empty": o["empty"] = True
        m["ops"][tgt] = o
        taken.update(ids)
        started += 1
        api.count("op_start"); api.count("op_" + kind)
        if kind == "plan" and recs:
            for ap in provs.get(tgt, {}).get("nbrs", []):
                if provs.get(ap, {}).get("owner") == "me":
                    r = recs.pop()
                    api.cmd("move %d P%d" % (r["id"], ap))
                    api.count("rec_to_op")
                    break

def _hunting(api, m, f):
    # no new pact with the prey while we have room to grow
    if f not in PREY: return False
    if m.get("_thr") or _defensive(api, m): return False
    return _over(api) < 0.4 and len(api.units) >= 1200

def _diplo(api, m):
    tg = m.get("target")
    defn = _defensive(api, m)
    thr = m.get("_thr", False)
    for o in api.offers_in:
        k = o.get("kind")
        frm = o.get("frm")
        if k in ("pact", "alliance"):
            if (frm == tg and not defn and not thr) or _hunting(api, m, frm):
                api.cmd("reject %d" % o["id"]); continue
            api.cmd("accept %d" % o["id"]); api.count("acc_pact"); continue
        if k == "access":
            if frm == tg or _hunting(api, m, frm):
                api.cmd("reject %d" % o["id"])
            else:
                api.cmd("accept %d" % o["id"]); api.count("acc_access")
            continue
        yg = o.get("you_give", {}) or {}; tgv = o.get("they_give", {}) or {}
        if any(str(x).startswith("P") for x in yg):
            api.cmd("reject %d" % o["id"]); continue
        val = {"res": 1, "mp": 2, "steel": 8, "oil": 5, "rare": 3, "coal": 3, "rubber": 4}
        if api.stock.get("coal", 0) < 200: val["coal"] = 10
        if api.res > 100000: val["res"] = 0.4
        give = sum(val.get(a, 3) * float(b) for a, b in yg.items() if not str(a).startswith("P"))
        get = sum(val.get(a, 3) * float(b) for a, b in tgv.items() if not str(a).startswith("P"))
        ok = get > give * 1.05
        for a, b in yg.items():
            have = api.res if a == "res" else api.stock.get(a, 0)
            if have < float(b) * 2: ok = False
        api.cmd(("accept %d" if ok else "reject %d") % o["id"])
    sent = m.setdefault("pact_sent", {})
    own = max(1, m.get("own", 50))
    if (api.t // 6) % 4 == 2:
        for f in list(api.wars or []):
            big = _land(api, f) > own * 0.8
            if not (defn or thr or big): continue
            if f == tg and not defn and not thr: continue
            if _hunting(api, m, f): continue
            if f in api.met and api.t - sent.get(f, -999) >= 96:
                api.cmd("offer %s pact" % f); sent[f] = api.t
                api.cmd("say %s Haedong seeks peace. Let our border be quiet; a pact serves us both." % f)
                api.count("peace_offer")
    # pacts are renewed in their last 90 hours, bordering factions first
    if (api.t // 6) % 4 == 2:
        cand = []
        fronts = api.fronts or {}
        for f in api.met:
            if f == tg or _hunting(api, m, f): continue
            pa = api.pacts.get(f)
            wait = 200
            if pa:
                e = pa.get("ends")
                if e is None or e - api.t > 90: continue
                wait = 24 if f in fronts else 70
            elif f in fronts:
                wait = 48
            if api.t - sent.get(f, -999) < wait: continue
            cand.append((0 if f in fronts else 1, -_land(api, f), f))
        cand.sort()
        for _, _, f in cand[:3]:
            api.cmd("offer %s pact" % f); sent[f] = api.t
            api.cmd("say %s Haedong proposes a pact and fair trade for its term." % f)
            api.count("pact_offer")
    st = api.stock
    partners = [f for f in api.pacts.keys() if f != tg and (api.pacts[f] or {}).get("kind") != "truce"]
    if (api.t // 6) % 8 == 6 and partners and st.get("coal", 0) < 150 and 2000 < api.res < 300000:
        # coal is what holds development back
        i = m.get("coal_i", 0)
        m["coal_i"] = i + 1
        f = partners[i % len(partners)]
        if st.get("steel", 0) > 900 and i % 2 == 0:
            api.cmd("offer %s trade 40 steel for 60 coal" % f)
        else:
            api.cmd("offer %s trade 400 res for 40 coal" % f)
        api.count("coal_offer")
    if (api.t // 6) % 8 != 2: return
    if (api.t // 6) % 32 == 2:
        for f in partners[:2]:
            if st.get("rare", 0) > 400 and st.get("coal", 0) < 2000:
                api.cmd("offer %s trade 60 rare for 80 coal" % f)
                api.count("trade_offer")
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
            if f in acc or f in PREY or api.t - asent.get(f, -9999) < 1500: continue
            api.cmd("offer %s access" % f); asent[f] = api.t
            api.count("access_offer")
            break

def _market(api, m):
    if (api.t // 6) % 4 != 2: return
    if not api.met or api.res < 2000: return
    mk = api.market or {}
    st = m["_st"]
    if api.res > 1000000:
        goods = [("steel", 6000, 1500), ("coal", 3000, 1000), ("oil", 5000, 1200), ("rubber", 1000, 300)]
    elif api.res > 300000:
        goods = [("steel", 2500, 500), ("coal", 1200, 400), ("oil", 1500, 300), ("rubber", 300, 100)]
    elif api.res > 15000:
        goods = [("coal", 400, 150), ("steel", 500, 120)]
    else:
        goods = [("coal", 300 if api.res > 4000 else 120, 80), ("steel", 200, 40)]
    frac = 0.8 if api.res > 15000 else 0.6
    for g, low, n in goods:
        info = mk.get(g) or {}
        stock = float(info.get("stock", 0) or 0)
        bp = float(info.get("buy_price", 99) or 99)
        if stock < 8 or bp > 16: continue
        if st.get(g, 0) >= low: continue
        k = int(min(n, stock * frac))
        if k < 4: continue
        if st.get("res", 0) - k * bp < 1000: continue
        if str(api.cmd("buy %s %d" % (g, k))).startswith("ok"):
            st[g] = st.get(g, 0) + k
            st["res"] = st.get("res", 0) - k * bp
            api.count("buy_" + g)

ADMIN = {"ancient": 80, "medieval": 110, "gunpowder": 150, "industrial": 210, "great-war": 290, "modern": 380, "space": 480}

def _depots(api, m):
    deps = api.depots or {}
    if not deps: return
    cap = api.capital
    for p, d in deps.items():
        if (d.get("opens_in", 0) or 0) > 0: continue
        fd = d.get("foreign_dist")
        if p == cap:
            w = 30 if (fd is None or fd >= 2) else 10
        elif fd is None:
            w = 3
        elif fd >= 3:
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
    opening = sum(1 for d in deps.values() if (d.get("opens_in", 0) or 0) > 0)
    maxd = 32 if api.res > 1000000 else (22 if api.res > 100000 else 12)
    # every working depot lets us administer 10 more provinces, up to the age's own number
    adm = float((api.people or {}).get("admin", 0) or 0)
    useful = ADMIN.get(api.age, 80) // 10
    rule = adm > 0 and m.get("own", 0) > 0.92 * adm and len(deps) < useful and api.res > 1200 and _net(api) > 10
    if rule: maxd = max(maxd, useful)
    if not (over or rule) or len(deps) >= maxd or api.res < 450: return
    if opening >= (2 if rule else 1): return
    pts = [(api.provs.get(p, {}).get("x", 0), api.provs.get(p, {}).get("y0", 0)) for p in deps]
    best = None
    for i, p in api.provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or i in deps: continue
        if p.get("harsh") or i in api.border: continue
        bad = False
        for nb in p.get("nbrs", []):
            q = api.provs.get(nb, {})
            if q.get("owner") == "enemy": bad = True; break
            for nb2 in q.get("nbrs", []):
                if api.provs.get(nb2, {}).get("owner") == "enemy": bad = True; break
            if bad: break
        if bad: continue
        ig = p.get("integ")
        if ig is not None and ig < 0.4: continue
        d = min((p.get("x", 0) - x) ** 2 + (p.get("y0", 0) - y) ** 2 for x, y in pts)
        sc = d * (2.0 if p.get("city") else 1.0)
        if best is None or sc > best[0]: best = (sc, i, d)
    if best and best[2] > (40 if rule else 120):
        if str(api.cmd("depot P%d 1" % best[1])).startswith("ok"):
            api.count("depot")

def _links(api, m):
    if (api.t // 6) % 16 != 7: return
    if api.res < 3000 or _net(api) < 10: return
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

PRIO = {"roads": 9, "crop_rotation": 12, "banking": 10, "steam_power": 10, "railways": 8,
        "iron_working": 7, "pikes_crossbows": 14, "matchlock": 9, "rifling": 9, "machine_guns": 8,
        "assault_rifles": 8, "masonry": 9, "castles": 4, "siege_engines": 6, "gunpowder": 9,
        "steel_guns": 6, "heavy_artillery": 6, "combustion": 6, "tanks": 6, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 4, "stirrup": 3, "dragoons": 3, "grenadiers": 4,
        "field_engineering": 4, "hillmen": 3, "trebuchet": 7, "rocket_artillery": 5,
        "heavy_armour": 5, "composite_armour": 5, "flight": 3, "jet_engines": 3, "rocketry": 4,
        "satellites": 3, "galleys": 14, "sailing": 6, "navigation": 8, "irrigation": 8,
        "public_schooling": 6, "sanitation": 7, "vaccination": 6, "fertiliser": 8,
        "green_revolution": 7, "ballistic_missiles": 4, "guided_weapons": 2, "antibiotics": 5}

SKIP = ("contraception",)

LINES = ["logistics", "farming", "medicine", "industry", "inf.weapons", "inf.protection",
         "conscription", "mining", "discipline", "art.weapons", "staffwork", "drill", "inf.mobility",
         "fieldworks", "art.protection", "art.mobility", "refining", "drilling",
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
    if api.res < 1500 or net < 5: return
    if not disc_running and api.res < 6000: return
    _try_line(api, m, busy)

def _refit(api, m):
    if (api.t // 6) % 2 != 1: return
    if api.res < 1200 or not api.old_units: return
    if _draining(api): return
    rf = m.setdefault("rf", {})
    rich = api.res > 20000
    kmax = 200 if api.res > 1000000 else (120 if api.res > 200000 else (80 if rich else (50 if api.res > 5000 else 25)))
    k = 0
    st = m["_st"]
    rcm = api.refit_cost or {}
    inops = _busy_ids(m)
    for u in api.units:
        if k >= kmax: break
        if not u.get("old") or not u.get("can_refit"): continue
        if u["id"] in inops: continue
        if api.t - rf.get(u["id"], -9999) < 240: continue
        if u["rdy"] < 55: continue
        rc = rcm.get(u["type"]) or {}
        if any(st.get(x, 0) < (rc.get(x, 0) or 0) + 1 for x in ("steel", "oil", "rare") if (rc.get(x, 0) or 0) > 0): continue
        if st.get("res", 0) - (rc.get("res", 0) or 0) < 1000: break
        r = api.cmd("refit %d" % u["id"])
        if str(r).startswith("ok"):
            k += 1; api.count("refit")
            for x in ("res", "steel", "oil", "rare"):
                st[x] = st.get(x, 0) - (rc.get(x, 0) or 0)
        else:
            rf[u["id"]] = api.t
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
    if "public" in (cc.get("health") or []) and pol.get("health") != "public" and _net(api) > 20:
        if str(api.cmd("policy health public")).startswith("ok"): api.count("pol_health")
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
    elif api.res > 5000: lim, tries = 16, 6
    else: lim, tries = 6, 2
    border = api.border or {}
    # provinces refused as being at the top level of this age are not asked again until the next age
    if m.get("top_age") != api.age:
        m["top_age"] = api.age
        m["top"] = {}
    top = m.setdefault("top", {})
    # a border at peace may be developed too, but only once the interior has been seen to
    if nw < lim and api.res > 500 and _net(api) > 3:
        n = 0
        rowsd = (eco.get("provs") or [])[:350]
        rowsd = [p for p in rowsd if p["prov"] not in border]
        if api.res < 100000:
            # coal is short: the cheap first levels come first
            rowsd = sorted(rowsd, key=lambda p: p.get("dev", 0) or 0)
        for p in rowsd:
            if n >= tries: break
            if ("dev", p["prov"]) in busy: continue
            dv = p.get("dev", 0) or 0
            if dv >= top.get(p["prov"], 99): continue
            dc = p.get("dev_cost") or {}
            coal = float(dc.get("coal", 0) or 0)
            cres = float(dc.get("res", 0) or 0)
            if st.get("coal", 0) < coal or st.get("res", 0) - cres < 400: continue
            if dv + 1 > (p.get("room", 0) or 0): continue
            ppl = (api.provs.get(p["prov"], {}) or {}).get("people")
            if ppl is not None and ppl < 50 * (dv + 1): continue
            # can_dev was worked out before this hour's coal purchase, so the command itself decides
            r = str(api.cmd("develop P%d" % p["prov"]))
            if r.startswith("ok"):
                st["coal"] = st.get("coal", 0) - coal
                st["res"] = st.get("res", 0) - cres
                api.count("develop"); nw += 1; n += 1
            elif "top level" in r:
                top[p["prov"]] = dv
    if nw < lim and api.res > 600:
        rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
        cand = [d for d in (api.depots or {})] + [p["prov"] for p in (eco.get("provs") or [])[:200]]
        if api.res > 2500:
            # bare provinces hold less development and get only 30% of what steam and fertiliser add
            bare = [(-(p.get("people") or 0), i) for i, p in api.provs.items()
                    if p.get("owner") == "me" and p.get("supplied") and not p.get("infra") and not p.get("harsh") and i not in rows]
            bare.sort()
            cand += [i for _, i in bare[:(60 if api.res > 300000 else 12)]]
        n = 0
        fails = 0
        for pid in cand:
            if n >= tries or fails >= 12: break
            if ("infra", pid) in busy or pid in border: continue
            r = rows.get(pid)
            inf = r.get("infra", 0) if r else (api.provs.get(pid, {}).get("infra", 0) or 0)
            if inf >= 3: continue
            if r is not None and not r.get("can_infra"): continue
            if st.get("steel", 0) < 6 * (inf + 1) + 40: continue
            if str(api.cmd("build P%d" % pid)).startswith("ok"):
                api.count("build"); n += 1; busy.add(("infra", pid))
                st["steel"] = st.get("steel", 0) - 6 * (inf + 1)
                st["res"] = st.get("res", 0) - 30 * (inf + 1)
            else:
                fails += 1
    try:
        _links(api, m)
    except Exception:
        api.count("err_links")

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

def _home(api, m):
    own = m.get("own", 0)
    m["peak"] = max(m.get("peak", 0), own)
    deps = api.depots or {}
    prev = m.get("deps_prev")
    lost_money = False
    lost_any = False
    if prev:
        for p, held in prev.items():
            if p not in deps:
                lost_any = True
                if held > 20000: lost_money = True
    if lost_any:
        m["def_until"] = max(m.get("def_until", -1), api.t + 600)
        api.count("depot_lost")
    m["deps_prev"] = dict((p, float(d.get("res_held", 0) or 0)) for p, d in deps.items())
    if api.calls_left <= 0: return
    net = _net(api)
    if net < 0:
        m["neg"] = m.get("neg", 0) + 6
    else:
        m["neg"] = 0
    # one call is left: it is kept for the gunpowder age unless a crisis comes first
    sched = [14400, 22000, 28800, 36000, 43200, 50000]
    si = m.get("sched_i", 0)
    while si < len(sched) - 1 and api.t >= sched[si + 1]:
        si += 1
    if si < len(sched) and api.t >= sched[si] and m.get("sched_done", -1) < si:
        fs = []
        for f, fr in (api.fronts or {}).items():
            fs.append("%s %s %d:%d land %d" % (f, (fr or {}).get("relation"), int((fr or {}).get("str", 0) or 0), int((fr or {}).get("seen_str", 0) or 0), int(_land(api, f))))
        why = "Scheduled review (year %d, %s): own %d (peak %d), units %d, net %.0f, res %d, steel %d, target %s, def %s, threat %s, ops %d, gneed %s, ngar %s. Fronts mine:seen " % (
            api.year, api.age, own, m["peak"], len(api.units), net, int(api.res), int(api.stock.get("steel", 0)),
            m.get("target"), _defensive(api, m), m.get("_thr"), len(m["ops"]), m.get("gneed"), m.get("ngar"))
        if api.call_home((why + "; ".join(fs))[:395]):
            m["sched_done"] = si
            m["sched_i"] = si + 1
            return
    if api.t - m.get("last_crisis", -99999) < 3000 or m.get("crises", 0) >= 8: return
    why = None
    if m["peak"] > 60 and own < 0.8 * m["peak"]:
        why = "Crisis: provinces %d, down from peak %d. wars %s." % (own, m["peak"], ",".join((api.wars or [])[:6]))
    elif lost_money:
        why = "Crisis: lost a depot holding >20k res."
    elif m.get("neg", 0) >= 240 and api.t > 2000 and api.res < 300000:
        why = "Crisis: net negative 10 days; res %d, units %d." % (int(api.res), len(api.units))
    if why:
        if api.call_home(why + " year %d, target %s" % (api.year, m.get("target"))):
            m["last_crisis"] = api.t; m["crises"] = m.get("crises", 0) + 1
            m["neg"] = 0; m["peak"] = own

def tick(api):
    m = api.mem
    if "ops" not in m:
        m["ops"] = {}
    if "sea" not in m:
        m["sea"] = {}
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
    # money kept back for the next discovery, unless the enemy is at the gate
    m["_floor"] = 400 if (m["_thr"] or api.res > 30000 or len(api.units) < 200) else 3500
    for f, name in ((_watch, "watch"), (_target, "target"), (_diplo, "diplo"), (_research, "research"),
                    (_market, "market"), (_econ, "econ"), (_disband, "disband"), (_refit, "refit"),
                    (_ships, "ships"), (_recruit_gar, "recruit_gar"), (_recruit, "recruit"),
                    (_force, "force"), (_ops, "ops"),
                    (_overseas, "overseas"), (_gap, "gap"), (_assign, "assign"),
                    (_frontcap, "frontcap"), (_policy, "policy"), (_home, "home")):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + name)
```
