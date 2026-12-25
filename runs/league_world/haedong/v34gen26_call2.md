The purse is idle because recruiting is capped at 20 units per province and undeveloped land never entered the build list. Zhongyuan shows 183k strength against 81k of mine on our border, so I keep that pact, raise about 1000 more infantry, and do not provoke it. Yamato is the real opening: 10 provinces, about 100 units, its capital next to my foothold at P1531. A new campaign routine replaces the old descent. It gathers up to 320 rear units, lets the pact lapse, prepares, assaults only at good odds, rests and repeats. Afterwards it picks the next weak realm, such as thinly held Siberia. Development now covers all provinces, pikes and siege engines rank higher, and the last call is saved for 1800 or a crisis.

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

def _defensive(api, m):
    return api.t < m.get("def_until", -1)

def _seaids(m):
    # units on overseas work or on campaign: no other routine may give them orders
    s = set()
    for o in (m.get("sea") or {}).values(): s.update(o["ids"])
    c = m.get("camp")
    if c: s.update(c["ids"])
    return s

def _fstr(api, f):
    fr = (api.fronts or {}).get(f) or {}
    return float(fr.get("str", 0) or 0), float(fr.get("seen_str", 0) or 0)

def _front_ok(api, f):
    mine, seen = _fstr(api, f)
    return mine > 0 and mine >= 1.5 * seen

def _strong(api, f, keep=False):
    # may we fight a neighbour of our own size or bigger?
    if api.t < 8000 or api.res < 30000 or len(api.units) < 2500: return False
    mine, seen = _fstr(api, f)
    if mine <= 0: return False
    k = 1.6 if api.t > 50000 else 2.2
    if keep: k = 1.25
    return mine >= k * seen

def _land(api, f):
    pw = api.powers or {}
    return float((pw.get(f, {}) or {}).get("land", 0) or 0)

def _threat(api, m):
    own = max(1, m.get("own", 50))
    tg = m.get("target")
    prey = m.get("prey")
    fronts = api.fronts or {}
    for f in (api.wars or []):
        if f != prey and _land(api, f) > own * 0.8 and f in fronts:
            mine, seen = _fstr(api, f)
            lim = 0.8 if f == tg else 0.5
            if seen > 200 and seen > lim * mine: return True
    for f, fr in fronts.items():
        if not fr or fr.get("relation") == "pact" or f == prey: continue
        mine = float(fr.get("str", 0) or 0)
        seen = float(fr.get("seen_str", 0) or 0)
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
    rich2 = api.res > 30000
    vrich = api.res > 300000
    xrich = api.res > 1000000
    if n > 40:
        a = m.get("army0") or {}
        tot = max(1, a.get("n", n))
        if a.get("dry", 0) / float(tot) > 0.14:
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
        cap = max(180, own * 10)
        if api.res > 4000: cap = max(cap, own * 18)
        if rich: cap = max(cap, own * 22)
        if rich2: cap = max(cap, own * 34)
        hard = 11000 if vrich else 6000
        if xrich:
            hard = 27000; cap = max(cap, own * 70)
        if thr and rich:
            hard = max(hard, 12000); cap = max(cap, own * 36)
        ng = m.get("ngar", 0)
        waiting = int(b.get("in_training", 0) or 0)
        if n + waiting - ng > cap or n + waiting - ng > hard:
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
    kmax = 60 if xrich else (30 if vrich else (24 if rich2 else (6 if api.res > 5000 else 3)))
    if thr:
        if xrich: kmax = 120
        elif rich: kmax = max(kmax, 30)
        else: kmax = max(kmax, 5)
        api.count("recruit_threat")
    k = 0
    for typ in want:
        if k >= kmax: break
        if typ not in can: continue
        if api.t - blk.get(typ, -9999) < 48: continue
        if typ == "mil" and k > 0: break
        if typ == "inf": q = kmax - k
        elif typ == "rec" or typ == "mil" or not rich2: q = 1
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
    used = _seaids(m)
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
    ops_ids = _seaids(m)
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
    else: gcap = 160
    gwant = restless * 6 + 6
    try:
        ui = _unint(api, m)
        gwant = max(gwant, int(ui * 1.1), int(m.get("gneed", 0)))
    except Exception:
        api.count("err_unint")
    gwant = min(gcap, gwant)
    m["gdef"] = max(0, gwant - ngar)
    thr = m.get("_thr", False)
    # above 4000 garrisons only militia is added: line infantry belongs at the front
    ginf = min(gwant, 4000)
    if thr: ginf = min(ginf, gwant // 2)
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
        elif u["type"] in ("inf", "cav", "mot", "mtn") and api.neutral_border and nex < (25 if thr else 70):
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            api.cmd("front %d" % u["id"])
    m["ngar"] = ngar
    m["gdef"] = max(0, gwant - ngar)

def _frontcap(api, m):
    if api.t % 24 != 12: return
    hs = []
    for bp in (api.border or {}):
        h = (api.provs.get(bp, {}) or {}).get("holds")
        if h: hs.append(float(h))
    if len(hs) < 3: return
    hs.sort()
    if api.res > 300000:
        base = hs[len(hs) // 3] * 1.35
    else:
        # the worst fed border provinces set the limit; the rest waits one step behind
        base = hs[len(hs) // 8] * 1.0
    lim = int(max(40, min(500, base)))
    old = m.get("fmax", 0)
    # every change of the limit sets the whole front marching: only for a real difference
    if old and abs(lim - old) < max(8, 0.15 * old): return
    fid = None
    for u in api.units:
        if u.get("front") and not u.get("expand") and u.get("dom", 0) == 0:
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
    if api.t < 8640 or len(api.units) < 150: return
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
                    api.cmd("break %s" % tg)
            return
    if m.get("_thr"):
        if tg and tg not in adj: m["target"] = None
        return
    # one war at a time: the campaign comes first
    if m.get("camp"): return
    best = None
    for f, s in adj.items():
        if len(s) < 2 or (f == tg and len(adj) > 1): continue
        land = _land(api, f)
        big = land > own * 0.6
        if big and not _strong(api, f): continue
        if f in api.pacts and not _front_ok(api, f): continue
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
    used = _seaids(m)
    for o in m["ops"].values(): used.update(o["ids"])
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
            if run > 72: done.append(tgt)
            continue
        if run < 48: continue
        e = api.enemy.get(tgt)
        dstr = float(e["str"]) if e else 0.0
        live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["rdy"] >= 30]
        if run % 24 == 0:
            # worn units go back to the line, rested neighbours take their place
            lset = set(live)
            worn = [i for i in ids if i not in lset]
            if worn and len(live) > 0:
                api.cmd("front %s" % ",".join(str(i) for i in worn))
            add = []
            if not _defensive(api, m):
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
        if not live or att < 1.8 * dstr or run > 240:
            api.count("op_stop_odds"); done.append(tgt)
    for tgt in done:
        o = m["ops"].pop(tgt)
        ids = [i for i in o["ids"] if i in byid]
        if ids:
            api.cmd("front %s" % ",".join(str(i) for i in ids))
        if provs.get(tgt, {}).get("owner") == "me":
            api.count("op_won"); m["last_win"] = t
        else:
            api.count("op_ended")

    if _draining(api): return
    defn = _defensive(api, m)
    thr = m.get("_thr", False)
    # a full treasury can pay for local attacks even against a strong neighbour
    bold = thr and not defn and api.res > 1000000 and len(api.units) > 4000
    tg = m.get("target")
    maxops = 6 if tg else 3
    if api.res > 300000 and len(api.units) > 2000: maxops = 10 if tg else 6
    if tg and api.res > 1000000 and len(api.units) > 4000: maxops = 18
    if bold: maxops = 6
    elif defn or thr: maxops = 2
    if len(m["ops"]) >= maxops or (t // 6) % 2 != 1: return
    if len(api.units) < 15: return
    # never open a war with a neighbour whose army on our border outweighs ours
    wars = set(api.wars or [])
    avoid = set()
    for f in (api.fronts or {}):
        mine, seen = _fstr(api, f)
        if f not in wars and f != tg and seen > 0.9 * mine: avoid.add(f)
    camp = m.get("camp") or {}
    # units given to a running assault this very hour must not be picked again
    taken = set()
    for o in m["ops"].values(): taken.update(o["ids"])
    best = None
    for bp in api.border:
        pr = provs.get(bp)
        if not pr: continue
        for nb in pr.get("nbrs", []):
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy" or nb in m["ops"]: continue
            if nb == camp.get("obj"): continue
            if not _hostile(api, nb): continue
            if api.owner_name.get(nb) in avoid: continue
            e = api.enemy.get(nb)
            dstr = float(e["str"]) if e else 0.0
            # with a target set, other enemies are only attacked where they are nearly absent
            if tg and api.owner_name.get(nb) != tg and dstr > 300 and not bold: continue
            if (defn or thr) and not bold and dstr > 0: continue
            if not e and not tp.get("visible"): continue
            att = 0.0; rd = 0.0; hv = 0; nn = 0; dirs = 0; pick = []
            for ap in tp.get("nbrs", []):
                if provs.get(ap, {}).get("owner") != "me": continue
                us = [u for u in byprov.get(ap, []) if u["id"] not in taken]
                if not us: continue
                us = sorted(us, key=lambda x: -x["str"])
                if bold: take = us[:max(1, len(us) // 2)]
                else: take = us[:max(1, (len(us) * 2) // 3)] if len(us) > 1 else us
                if len(us) == 1 and dstr > 0: continue
                dirs += 1
                for u in take:
                    pick.append(u["id"]); att += u["str"]; rd += u["rdy"]; nn += 1
                    if u["type"] in ("art", "eng", "arm", "rkt", "hvt"): hv += 1
            if not pick: continue
            if dstr <= 0:
                sc = 5.0 + (tp.get("y", 0) or 0)
                if best is None or sc > best[0]:
                    best = (sc, nb, pick[:4], True)
                continue
            if att < _need(tp) * dstr: continue
            if rd / nn < 78: continue
            p = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.45, rd / nn / 100.0, hv / float(nn), dirs)
            if p < 0.7: continue
            sc = p * 4 + (tp.get("y", 0) or 0) * 0.3 + (3 if tp.get("city") else 0) + min(3.0, att / (dstr + 1.0) / 4.0)
            if best is None or sc > best[0]:
                best = (sc, nb, pick, False)
    if best:
        _, tgt, ids, empty = best
        sel = ",".join(str(i) for i in ids)
        if empty:
            api.cmd("move %s P%d" % (sel, tgt))
            m["ops"][tgt] = {"start": api.t, "ids": ids, "go": api.t, "empty": True}
        else:
            if bold: api.count("op_bold")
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

def _sea_ready(api):
    return bool(api.transport_speed) and bool(api.overseas)

def _free_inf(api, m, x, y):
    # rested infantry without a special task, rear units first, then the nearest
    used = _seaids(m)
    for o in m["ops"].values(): used.update(o["ids"])
    border = api.border or {}
    out = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] not in ("inf", "mtn", "cav", "art", "grn", "arm", "mec", "mot"): continue
        if u["id"] in used or u.get("garrison") or u.get("explore") or u.get("fighting"): continue
        if u.get("path") or u.get("at_sea") or u.get("plan", -1) != -1 or u.get("state") == "refitting": continue
        if u["str"] < 75 or u["rdy"] < 65: continue
        p = api.provs.get(u["prov"])
        if not p or p.get("owner") != "me": continue
        d = (p.get("x", 0) - x) ** 2 + (p.get("y0", 0) - y) ** 2
        out.append((1 if u["prov"] in border else 0, d, u["id"], u))
    out.sort(key=lambda r: r[:3])
    return [r[3] for r in out]

def _settle(api, m):
    # landing parties for free coasts overseas; once ashore they go on taking free land
    if (api.t // 6) % 2 != 0: return
    sea = m.setdefault("sea", {})
    bad = m.setdefault("seabad", {})
    byid = {u["id"]: u for u in api.units}
    provs = api.provs
    for tgt in list(sea.keys()):
        o = sea[tgt]
        ids = [i for i in o["ids"] if i in byid]
        o["ids"] = ids
        own = provs.get(tgt, {}).get("owner")
        if own == "me":
            sea.pop(tgt)
            api.count("sea_won")
            if ids: api.cmd("garrison %d" % ids[0])
            if len(ids) > 1:
                api.cmd("expand %s" % ",".join(str(i) for i in ids[1:]))
            continue
        mean = sum(byid[i]["str"] for i in ids) / float(len(ids)) if ids else 0
        if not ids or own == "enemy" or mean < 40 or api.t - o["start"] > 480:
            sea.pop(tgt)
            bad[tgt] = api.t
            api.count("sea_failed")
            if ids: api.cmd("front %s" % ",".join(str(i) for i in ids))
            continue
        idle = [i for i in ids if not byid[i].get("path") and byid[i]["prov"] != tgt and not byid[i].get("fighting")]
        if idle and api.t > o["start"]:
            api.cmd("move %s P%d" % (",".join(str(i) for i in idle), tgt))
    if not _sea_ready(api) or _draining(api) or _defensive(api, m): return
    pe = api.people or {}
    adm = float(pe.get("admin", 0) or 0)
    load = float(pe.get("load", 0) or 0)
    if adm > 0 and load + len(sea) > 0.95 * adm: return
    maxs = 10 if api.res > 100000 else (8 if api.res > 30000 else 5)
    if len(sea) >= maxs: return
    committed = sum(len(o["ids"]) for o in sea.values())
    room = int(len(api.units) * 0.15) - committed
    if room < 4: return
    cp = provs.get(api.capital, {}) or {}
    cx = cp.get("x", 0); cy = cp.get("y0", 0)
    cands = []
    for i, z in (api.overseas or {}).items():
        p = provs.get(i)
        if not p or p.get("owner") != "neutral" or i in sea: continue
        if api.t - bad.get(i, -99999) < 1000: continue
        if i in api.enemy: continue
        val = float(p.get("y", 0) or 0) + 0.5 * float(p.get("mp", 0) or 0)
        val += min(3.0, float(p.get("people") or 0) / 60.0)
        for k in ("steel", "coal", "oil", "rare", "rubber"):
            if p.get(k): val += 1.0
        if p.get("harsh"): val *= 0.3
        far = math.sqrt((p.get("x", 0) - cx) ** 2 + (p.get("y0", 0) - cy) ** 2)
        cands.append((-(val + 0.3) / (1.0 + 0.4 * float(z or 0) + far / 40.0), i))
    cands.sort()
    for _, i in cands[:4]:
        if len(sea) >= maxs or room < 4: break
        p = provs[i]
        loc = float(p.get("locals", 0) or 0)
        need = max(6, int(math.ceil((loc if loc > 0 else 250.0) * 4.0 * _tdef(p) / 100.0)))
        if need > room or need > 40: continue
        us = [u for u in _free_inf(api, m, p.get("x", 0), p.get("y0", 0)) if u["type"] == "inf"][:need]
        if len(us) < need: break
        ids = [u["id"] for u in us]
        r = str(api.cmd("move %s P%d" % (",".join(str(a) for a in ids), i)))
        if r.startswith("ok"):
            sea[i] = {"ids": ids, "start": api.t}
            room -= need
            api.count("sea_party")
        else:
            bad[i] = api.t
            api.count("sea_refused")
            api.cmd("front %s" % ",".join(str(a) for a in ids))

# ---- the campaign: one strong stack against one weak realm at a time ----

def _camp_cands(api, f):
    # provinces of f we can assault: {target: (staging provinces of ours, over water?)}
    provs = api.provs
    over = api.overseas or {}
    coast = None
    out = {}
    for p, nm in api.owner_name.items():
        if nm != f: continue
        pr = provs.get(p)
        if not pr or pr.get("owner") != "enemy": continue
        near = [n for n in pr.get("nbrs", []) if (provs.get(n) or {}).get("owner") == "me" and provs[n].get("supplied")]
        if near:
            out[p] = (near, False); continue
        if p in over and api.transport_speed:
            zs = set(pr.get("coast") or [])
            if not zs: continue
            if coast is None:
                coast = [(i, set(q.get("coast") or [])) for i, q in provs.items()
                         if q.get("owner") == "me" and q.get("supplied") and q.get("coast")]
            near = [i for i, c in coast if zs & c]
            if near: out[p] = (near, True)
    return out

def _camp_need(api, tgt, sea):
    pr = api.provs.get(tgt) or {}
    e = api.enemy.get(tgt)
    if e: d = float(e.get("str", 0) or 0)
    elif pr.get("visible"): d = 0.0
    else: d = 1500.0
    fort = float(pr.get("fort", 0) or 0)
    return d * _need(pr) * (1.0 + 0.15 * fort) * (1.3 if sea else 1.0)

def _camp_end(api, m, why):
    c = m.get("camp")
    m["camp"] = None
    m["prey"] = None
    m["camp_wait"] = api.t + (120 if why == "won" else 900)
    api.count("camp_" + why)
    if c:
        have = set(u["id"] for u in api.units)
        ids = [i for i in c["ids"] if i in have]
        if ids: api.cmd("front %s" % ",".join(str(i) for i in ids))

def _camp_pick(api, m):
    # the weakest realm within reach
    own = max(1, m.get("own", 50))
    total = sum(u["str"] for u in api.units if u.get("dom", 0) == 0 and u["type"] != "rec")
    pe = api.people or {}
    adm = float(pe.get("admin", 0) or 0)
    if adm > 0 and float(pe.get("load", 0) or 0) > 1.1 * adm: return None
    best = None
    for f in api.met:
        cs = _camp_cands(api, f)
        if not cs: continue
        seen = 0.0
        for p, e in api.enemy.items():
            if api.owner_name.get(p) == f: seen += float(e.get("str", 0) or 0)
        if seen > 0.3 * total: continue
        needs = [_camp_need(api, p, cs[p][1]) for p in cs]
        low = min(needs)
        if low > 0.2 * total: continue
        sc = low + 0.5 * seen + 20.0 * min(_land(api, f), 4.0 * own)
        if best is None or sc < best[0]: best = (sc, f)
    return best[1] if best else None

def _campaign(api, m):
    t = api.t
    provs = api.provs
    c = m.get("camp")
    if not c:
        if t % 24 != 0 or t < m.get("camp_wait", -1): return
        if _defensive(api, m) or _draining(api) or m.get("_thr") or len(api.units) < 300: return
        if m.get("target"): return
        f = _camp_pick(api, m)
        if not f: return
        m["camp"] = c = {"f": f, "ids": [], "obj": None, "base": None, "stage": "gather",
                         "t": t, "start": t, "prog": t}
        m["prey"] = f
        api.count("camp_start")
    f = c["f"]
    byid = {u["id"]: u for u in api.units}
    c["ids"] = [i for i in c["ids"] if i in byid]
    if _defensive(api, m):
        _camp_end(api, m, "off"); return
    if f not in api.owner_name.values():
        _camp_end(api, m, "won"); return
    if t - c["prog"] > 1200:
        _camp_end(api, m, "stale"); return
    pa = api.pacts.get(f)
    if pa and t % 24 == 0 and pa.get("kind") != "truce":
        ends = pa.get("ends")
        # pacts are left to run out; only one without a near end is given notice
        if (ends is None or ends - t > 400) and len(c["ids"]) >= 100:
            api.cmd("break %s" % f)
    obj = c.get("obj")
    if obj is not None and (provs.get(obj) or {}).get("owner") == "me":
        api.count("camp_took")
        c["prog"] = t; m["last_win"] = t
        stay = [i for i in c["ids"] if byid[i]["prov"] == obj]
        stay.sort(key=lambda i: byid[i]["str"])
        left = stay[:2] if len(c["ids"]) > 30 else []
        if left:
            api.cmd("garrison %s" % ",".join(str(i) for i in left))
            ls = set(left)
            c["ids"] = [i for i in c["ids"] if i not in ls]
        obj = c["obj"] = None
    elif obj is not None and api.owner_name.get(obj) != f:
        obj = c["obj"] = None
    base = c.get("base")
    if obj is not None and (provs.get(base) or {}).get("owner") != "me":
        obj = c["obj"] = None
    ids = c["ids"]
    want = int(min(320, 0.2 * len(api.units)))
    if obj is None:
        if t % 12 != 0 and ids: return
        cs = _camp_cands(api, f)
        if not cs: return
        force = max(sum(byid[i]["str"] for i in ids), want * 90.0)
        caps = set((api.enemy_capitals or {}).values())
        deps = api.enemy_depots or {}
        where = {}
        for i in ids:
            where[byid[i]["prov"]] = where.get(byid[i]["prov"], 0) + 1
        best = None
        for p, (near, sea) in cs.items():
            nd = _camp_need(api, p, sea)
            if nd > force: continue
            pr = provs.get(p) or {}
            b = max(near, key=lambda n: (where.get(n, 0), float((provs.get(n) or {}).get("holds") or 0)))
            sc = 3.0 * (1.0 - nd / max(1.0, force)) + 0.2 * float(pr.get("y", 0) or 0)
            sc += (5.0 if p in caps else 0.0) + (3.0 if p in deps else 0.0) + (1.5 if pr.get("city") else 0.0)
            sc += 3.0 * where.get(b, 0) / float(max(1, len(ids))) - (2.0 if sea else 0.0)
            if best is None or sc > best[0]: best = (sc, p, b, sea)
        if not best:
            api.count("camp_no_odds"); return
        obj = c["obj"] = best[1]; base = c["base"] = best[2]
        c["sea"] = best[3]; c["stage"] = "gather"; c["t"] = t
    pb = provs.get(base) or {}
    pr = provs.get(obj) or {}
    need = _camp_need(api, obj, c.get("sea"))
    if c["stage"] == "gather":
        holds = float(pb.get("holds") or 0)
        if holds > 0: want = min(want, max(60, int(0.9 * holds)))
        if len(ids) < 0.85 * want and t % 24 == 0:
            fresh = [u["id"] for u in _free_inf(api, m, pb.get("x", 0), pb.get("y0", 0))[:want - len(ids)]]
            ids = c["ids"] = ids + fresh
        if not ids: return
        away = [i for i in ids if byid[i]["prov"] != base]
        go = [i for i in away if not byid[i].get("path") and not byid[i].get("fighting")]
        if go:
            r = str(api.cmd("move %s P%d" % (",".join(str(i) for i in go), base)))
            if not r.startswith("ok"):
                api.count("camp_move_refused")
        there = [i for i in ids if byid[i]["prov"] == base and not byid[i].get("path")]
        if len(there) < 0.8 * len(ids) and t - c["t"] < 360: return
        if pa: return
        fit = [i for i in there if byid[i]["str"] >= 50 and byid[i]["rdy"] >= 60]
        if not fit: return
        if sum(byid[i]["str"] for i in fit) < need:
            if t - c["t"] > 480: c["obj"] = None
            return
        if len(fit) < 0.7 * len(there) and t - c["t"] < 480: return
        r = str(api.cmd("prepare %s P%d" % (",".join(str(i) for i in fit), obj)))
        c["noprep"] = not r.startswith("ok")
        c["stage"] = "prep"; c["t"] = t
        return
    if pa:
        c["stage"] = "gather"; c["t"] = t; return
    if c["stage"] == "prep":
        fit = [i for i in ids if byid[i]["prov"] == base and byid[i]["str"] >= 45 and byid[i]["rdy"] >= 50]
        if not fit:
            c["stage"] = "gather"; c["t"] = t; return
        bon = sum(byid[i].get("bonus", 0) or 0 for i in fit) / float(len(fit))
        rdy = sum(byid[i]["rdy"] for i in fit) / float(len(fit))
        empty = need <= 0
        if empty or c.get("noprep") or bon >= 45 or t - c["t"] >= 66:
            if sum(byid[i]["str"] for i in fit) < 0.85 * need or (rdy < 70 and not empty):
                api.count("camp_wait")
                if t - c["t"] > 160:
                    c["obj"] = None
                return
            r = str(api.cmd("move %s P%d" % (",".join(str(i) for i in fit), obj)))
            if r.startswith("ok"):
                c["stage"] = "go"; c["t"] = t; c["prog"] = t; api.count("camp_launch")
            else:
                api.count("camp_refused"); c["obj"] = None
        return
    # the assault is on
    run = t - c["t"]
    live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["rdy"] >= 25]
    att = sum(byid[i]["str"] for i in live)
    e = api.enemy.get(obj)
    dstr = float(e.get("str", 0) or 0) if e else 0.0
    if run >= 48 and (run > 200 or att < 1.3 * dstr or len(live) < 0.35 * len(ids)):
        # spent: fall back to the staging province, rest and come again
        api.cmd("move %s P%d" % (",".join(str(i) for i in ids), base))
        c["stage"] = "gather"; c["t"] = t
        api.count("camp_rest")
        return
    if run > 0 and t % 12 == 0:
        idle = [i for i in live if not byid[i].get("path") and byid[i]["prov"] != obj
                and not byid[i].get("fighting") and byid[i]["rdy"] >= 45]
        if idle: api.cmd("move %s P%d" % (",".join(str(i) for i in idle), obj))

def _diplo(api, m):
    tg = m.get("target")
    prey = m.get("prey")
    defn = _defensive(api, m)
    thr = m.get("_thr", False)
    for o in api.offers_in:
        k = o.get("kind")
        frm = o.get("frm")
        if k in ("pact", "alliance"):
            if (frm == tg and not defn and not thr) or (frm == prey and not defn):
                api.cmd("reject %d" % o["id"]); continue
            api.cmd("accept %d" % o["id"]); api.count("acc_pact"); continue
        if k == "access":
            if frm == tg or frm == prey:
                api.cmd("reject %d" % o["id"])
            else:
                api.cmd("accept %d" % o["id"]); api.count("acc_access")
            continue
        yg = o.get("you_give", {}) or {}; tgv = o.get("they_give", {}) or {}
        if any(str(x).startswith("P") for x in yg):
            api.cmd("reject %d" % o["id"]); continue
        val = {"res": 1, "mp": 2, "steel": 8, "oil": 5, "rare": 3, "coal": 3, "rubber": 4}
        if api.stock.get("coal", 0) < 200: val["coal"] = 9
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
            if f == prey and not defn: continue
            if f in api.met and api.t - sent.get(f, -999) >= 96:
                api.cmd("offer %s pact" % f); sent[f] = api.t
                api.cmd("say %s Haedong seeks peace. Let our border be quiet; a pact serves us both." % f)
                api.count("peace_offer")
    if (api.t // 6) % 4 != 2: return
    cand = []
    for f in api.met:
        if f == tg or f == prey: continue
        pa = api.pacts.get(f)
        if pa:
            e = pa.get("ends")
            if e is None or e - api.t > 90: continue
        # a big neighbour on our border is asked again sooner
        gap = 72 if f in (api.fronts or {}) else 200
        if api.t - sent.get(f, -999) < gap: continue
        cand.append((0 if f in (api.fronts or {}) else 1, -_land(api, f), f))
    cand.sort()
    for _, _, f in cand[:3]:
        api.cmd("offer %s pact" % f); sent[f] = api.t
        api.cmd("say %s Haedong proposes a pact and fair trade for its term." % f)
    st = api.stock
    partners = [f for f in api.pacts.keys() if f != tg and f != prey and (api.pacts[f] or {}).get("kind") != "truce"]
    if (api.t // 6) % 16 == 2 and st.get("coal", 0) < 400:
        # coal is what holds development back
        for f in partners[:3]:
            if st.get("steel", 0) > 2500:
                api.cmd("offer %s trade 60 steel for 100 coal" % f)
            elif api.res > 3000:
                api.cmd("offer %s trade 600 res for 80 coal" % f)
            api.count("coal_offer")
    if (api.t // 6) % 32 == 2:
        for f in partners[:2]:
            if st.get("rare", 0) > 400 and st.get("coal", 0) < 2000:
                api.cmd("offer %s trade 60 rare for 80 coal" % f)
                api.count("trade_offer")
    if (api.t // 6) % 16 == 10 and st.get("steel", 0) < (3000 if api.res > 30000 else 800) and partners:
        i = m.get("steel_i", 0)
        m["steel_i"] = i + 1
        f = partners[i % len(partners)]
        if api.res > 1000000:
            api.cmd("offer %s trade 12000 res for 500 steel" % f)
        elif api.res > 200000:
            api.cmd("offer %s trade 4000 res for 200 steel" % f)
        elif api.res > 30000:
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

def _market(api, m):
    if (api.t // 6) % 4 != 2: return
    if not api.met or api.res < 2500: return
    mk = api.market or {}
    st = m["_st"]
    if api.res > 1000000:
        goods = [("steel", 6000, 1500), ("coal", 3000, 1000), ("oil", 5000, 1200), ("rubber", 1000, 300)]
    elif api.res > 300000:
        goods = [("steel", 4000, 500), ("coal", 1500, 400), ("oil", 1500, 300), ("rubber", 300, 100)]
    elif api.res > 30000:
        goods = [("coal", 1000, 200), ("steel", 3000, 300)]
    elif api.res > 15000:
        goods = [("coal", 400, 150), ("steel", 800, 120)]
    else:
        goods = [("coal", 160, 80)]
    frac = 0.8 if api.res > 300000 or api.res < 15000 else 0.5
    for g, low, n in goods:
        info = mk.get(g) or {}
        stock = float(info.get("stock", 0) or 0)
        bp = float(info.get("buy_price", 99) or 99)
        if stock < 12 or bp > 16: continue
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
# highest development and infrastructure an age can build
DEVMAX = {"ancient": 3, "medieval": 3, "gunpowder": 4, "industrial": 5}
INFMAX = {"ancient": 1, "medieval": 1, "gunpowder": 2}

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
    admin_short = adm > 0 and load > 0.85 * adm and len(deps) < DEPMAX.get(str(api.age), 12)
    opening = sum(1 for d in deps.values() if (d.get("opens_in", 0) or 0) > 0)
    maxd = 32 if api.res > 1000000 else (22 if api.res > 100000 else 12)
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

def _front_roads(api, m):
    # a road from the nearest depot to a border province: more supplies arrive, troops march faster
    if api.res < 3000 or _net(api) < 10: return
    if "roads" not in (api.known or []): return
    deps = [(d, api.provs.get(d, {}).get("x", 0), api.provs.get(d, {}).get("y0", 0))
            for d, v in (api.depots or {}).items() if not (v.get("opens_in", 0) or 0)]
    if not deps: return
    tried = m.setdefault("frtried", {})
    top = 8 if api.res > 300000 else (3 if api.res > 50000 else 1)
    n = 0
    # the worst fed border provinces first
    bps = sorted((api.border or {}).keys(), key=lambda b: float((api.provs.get(b) or {}).get("holds") or 0))
    for bp in bps:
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
        "iron_working": 7, "pikes_crossbows": 9, "matchlock": 8, "rifling": 10, "machine_guns": 12,
        "assault_rifles": 12, "masonry": 6, "castles": 3, "siege_engines": 9, "gunpowder": 9,
        "steel_guns": 7, "heavy_artillery": 7, "combustion": 6, "tanks": 6, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 4, "stirrup": 3, "dragoons": 2, "grenadiers": 2,
        "field_engineering": 4, "hillmen": 3, "trebuchet": 7, "rocket_artillery": 5,
        "heavy_armour": 5, "composite_armour": 5, "flight": 3, "jet_engines": 3, "rocketry": 4,
        "satellites": 3, "galleys": 12, "sailing": 6, "navigation": 8, "irrigation": 8,
        "public_schooling": 6, "sanitation": 7, "vaccination": 6, "fertiliser": 8,
        "green_revolution": 7, "ballistic_missiles": 4, "guided_weapons": 2, "antibiotics": 5}

SKIP = ("contraception",)

LINES = ["logistics", "farming", "medicine", "industry", "mining", "conscription", "inf.weapons",
         "inf.protection", "discipline", "art.weapons", "staffwork", "drill", "inf.mobility", "fieldworks",
         "refining", "drilling", "art.protection", "art.mobility",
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
    if api.res < 3000 or net < 5: return
    if not disc_running and api.res < 15000: return
    _try_line(api, m, busy)

def _refit(api, m):
    if (api.t // 6) % 2 != 1: return
    if api.res < 1200 or not api.old_units: return
    if _draining(api): return
    rf = m.setdefault("rf", {})
    rich = api.res > 20000
    kmax = 200 if api.res > 1000000 else (120 if api.res > 200000 else (80 if rich else (60 if api.res > 4000 else 25)))
    k = 0
    st = m["_st"]
    rcm = api.refit_cost or {}
    inops = _seaids(m)
    c = m.get("camp")
    if c and c.get("stage") == "gather" and api.pacts.get(c["f"]):
        # the campaign stack is re-equipped while it waits for the pact to end
        inops = inops - set(c["ids"])
    for o in m["ops"].values(): inops.update(o["ids"])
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
    # from the age of nations the service policy caps the share of the people under arms
    lev = pe.get("levy") or {}
    lcap = lev.get("cap")
    sv = cc.get("service") or []
    cs = pol.get("service")
    if lcap:
        share = float(lev.get("share", 0) or 0)
        if cs in ("standard", "light") and "mass" in sv and api.res > 300000 and share > 0.8 * float(lcap):
            if str(api.cmd("policy service mass")).startswith("ok"): api.count("pol_mass")
        elif cs == "mass" and "standard" in sv and api.res < 40000 and not m.get("_thr"):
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
    elif api.res > 100000: lim, tries = 60, 30
    elif api.res > 30000: lim, tries = 40, 20
    elif api.res > 3000: lim, tries = 20, 8
    else: lim, tries = 6, 2
    border = api.border or {}
    rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
    dmax = DEVMAX.get(str(api.age), 6)
    imax = INFMAX.get(str(api.age), 3)
    mine = [(i, p) for i, p in api.provs.items() if p.get("owner") == "me" and p.get("supplied")]
    if nw < lim and api.res > 500 and _net(api) > 3:
        # every province counts here, also those with nothing built yet
        cand = []
        for i, p in mine:
            if ("dev", i) in busy or p.get("harsh"): continue
            if i in border and api.res < 30000: continue
            r = rows.get(i) or {}
            dev = r.get("dev", p.get("dev", 0)) or 0
            if dev >= dmax: continue
            room = r.get("room", p.get("room"))
            if room is None:
                room = 2 + 1.5 * (p.get("infra", 0) or 0) - (0 if p.get("city") else 1)
            if dev + 1 > room: continue
            hands = p.get("people")
            if hands is not None and hands < 45.0 * (dev + 1): continue
            integ = p.get("integ")
            integ = 1.0 if integ is None else float(integ)
            val = (float(p.get("y", 0) or 0) * 0.3 + 0.8) * (0.25 + 0.75 * integ) / (dev + 1.0)
            cand.append((-val, i, dev, r))
        cand.sort(key=lambda c: c[:2])
        n = 0
        for _, i, dev, r in cand:
            if n >= tries or nw >= lim: break
            cost = r.get("dev_cost") or {}
            coal = float(cost.get("coal", 8 * (dev + 1)) or 0)
            price = float(cost.get("res", 50 * (dev + 1)) or 0)
            if st.get("coal", 0) < coal or st.get("res", 0) - price < 400: continue
            if str(api.cmd("develop P%d" % i)).startswith("ok"):
                st["coal"] = st.get("coal", 0) - coal
                st["res"] = st.get("res", 0) - price
                api.count("develop"); nw += 1; n += 1
            else:
                api.count("develop_refused")
    if nw < lim and api.res > 600:
        front_ok = api.res > 30000
        cand = [d for d in (api.depots or {})]
        if front_ok: cand += list(border)
        cand += [p["prov"] for p in (eco.get("provs") or [])[:200]]
        if api.res > 10000:
            # bare provinces have no yards or stores and little share in the works of the land
            bare = [(-(p.get("people") or 0), i) for i, p in mine
                    if not p.get("infra") and not p.get("harsh") and i not in rows]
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
            if inf >= imax: continue
            if r is not None and not r.get("can_infra"): continue
            if st.get("steel", 0) < 6 * (inf + 1) + 40: continue
            if str(api.cmd("build P%d" % pid)).startswith("ok"):
                api.count("build"); n += 1; busy.add(("infra", pid))
                st["steel"] = st.get("steel", 0) - 6 * (inf + 1)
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

def _home(api, m):
    own = m.get("own", 0)
    m["peak"] = max(m.get("peak", 0), own)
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
    if api.calls_left <= 0: return
    net = _net(api)
    if net < 0:
        m["neg"] = m.get("neg", 0) + 6
    else:
        m["neg"] = 0
    # one call is left: it is kept for the age of nations, or for a real crisis before that
    if api.t >= 20200 and not m.get("review_done"):
        fs = []
        for f, fr in (api.fronts or {}).items():
            fs.append("%s %s %d:%d land %d" % (f, (fr or {}).get("relation"), int((fr or {}).get("str", 0) or 0), int((fr or {}).get("seen_str", 0) or 0), int(_land(api, f))))
        a = m.get("army0") or {}
        c = m.get("camp") or {}
        why = "Scheduled review (year %d, %s): own %d (peak %d), over %.2f, depots %d, units %d, dry %s, spent %s, net %.0f, res %d, steel %d, target %s, campaign %s, def %s, threat %s. Fronts mine:seen " % (
            api.year, api.age, own, m["peak"], float((api.people or {}).get("over", 0) or 0), len(deps),
            len(api.units), a.get("dry"), a.get("spent"), net, int(api.res), int(api.stock.get("steel", 0)),
            m.get("target"), c.get("f"), _defensive(api, m), m.get("_thr"))
        if api.call_home((why + "; ".join(fs))[:395]):
            m["review_done"] = True
            return
    if api.t - m.get("last_crisis", -99999) < 3000 or m.get("crises", 0) >= 8: return
    why = None
    if m["peak"] > 60 and own < 0.75 * m["peak"]:
        why = "Crisis: provinces %d, down from peak %d. wars %s." % (own, m["peak"], ",".join((api.wars or [])[:6]))
    elif lost_money:
        why = "Crisis: lost a depot holding a large share of the treasury."
    elif m.get("neg", 0) >= 240 and api.t > 2000 and api.res < 10000:
        why = "Crisis: net negative 10 days; res %d, units %d." % (int(api.res), len(api.units))
    if why:
        if api.call_home(why + " year %d, target %s" % (api.year, m.get("target"))):
            m["last_crisis"] = api.t; m["crises"] = m.get("crises", 0) + 1
            m["neg"] = 0; m["peak"] = own

def tick(api):
    m = api.mem
    if "ops" not in m:
        m["ops"] = {}
    if not m.get("v3"):
        # leftovers of the old descent routine: its units go back to the line by themselves
        m["v3"] = True
        m["desc"] = None; m["spy"] = None; m["prey"] = None; m["camp"] = None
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
    for f, name in ((_watch, "watch"), (_target, "target"), (_campaign, "campaign"), (_diplo, "diplo"),
                    (_research, "research"), (_market, "market"), (_econ, "econ"), (_disband, "disband"),
                    (_settle, "settle"), (_refit, "refit"),
                    (_recruit_gar, "recruit_gar"), (_recruit, "recruit"), (_ops, "ops"), (_assign, "assign"),
                    (_frontcap, "frontcap"), (_policy, "policy"), (_home, "home")):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + name)
```
