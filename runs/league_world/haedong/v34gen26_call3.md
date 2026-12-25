Overreach (0.85), not soldiers, is what limits us: 180 of 270 provinces are unintegrated, 19 rose, and autonomy halves both yield and integration. So the idle rear goes to work first as posts of 3 men in every unintegrated province. Once they stand, the rule changes to assimilation (about 3x faster), which lowers the load and frees room to conquer. Conquest is tied to overreach: when Siberia's pact runs out, several supplied squads overrun its one-unit border provinces. They stop near overreach 1.0, where realms break up, and resume as land integrates. Zhongyuan stays under pact until it is the weakest prey. Idle manpower allows light service and natalist families. Research heads for trebuchet and gunpowder, which raise what we can administer. Refits run faster.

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

def _over(api):
    return float((api.people or {}).get("over", 0) or 0)

def _nations(api):
    return str(api.age) not in ("ancient", "medieval", "gunpowder")

def _draining(api):
    return _net(api) < 0 and api.res < 20000

def _defensive(api, m):
    return api.t < m.get("def_until", -1)

def _campids(m):
    s = set()
    c = m.get("camp")
    if c:
        for q in c["sq"]: s.update(q["ids"])
    return s

def _busyids(m):
    # units with a task of their own: no other routine may give them orders
    s = _campids(m)
    for o in (m.get("sea") or {}).values(): s.update(o["ids"])
    for ids in (m.get("post") or {}).values(): s.update(ids)
    for o in m["ops"].values(): s.update(o["ids"])
    return s

def _sel(ids):
    return ",".join(str(i) for i in ids)

def _fstr(api, f):
    fr = (api.fronts or {}).get(f) or {}
    return float(fr.get("str", 0) or 0), float(fr.get("seen_str", 0) or 0)

def _land(api, f):
    pw = api.powers or {}
    return float((pw.get(f, {}) or {}).get("land", 0) or 0)

def _threat(api, m):
    own = max(1, m.get("own", 50))
    prey = m.get("prey")
    fronts = api.fronts or {}
    for f in (api.wars or []):
        if f != prey and _land(api, f) > own * 0.8 and f in fronts:
            mine, seen = _fstr(api, f)
            if seen > 200 and seen > 0.5 * mine: return True
    for f, fr in fronts.items():
        if not fr or fr.get("relation") == "pact" or f == prey: continue
        mine, seen = _fstr(api, f)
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
    return best[1] if best else None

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
        hard = 11000 if vrich else 6200
        if xrich:
            hard = 27000; cap = max(cap, own * 70)
        if thr and rich:
            hard = max(hard, 12000); cap = max(cap, own * 36)
        waiting = int(b.get("in_training", 0) or 0)
        if n + waiting > cap or n + waiting > hard:
            api.count("recruit_blocked_cap"); return
    city = _rcity(api)
    if city is None:
        api.count("recruit_no_city"); return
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
    used = _busyids(m)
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
    ids = [i for _, i in cand[:need]]
    if ids:
        if str(api.cmd("disband %s" % _sel(ids))).startswith("ok"): api.count("disband", len(ids))
        else: api.count("disband_fail")

# ---- posts: a fixed garrison in every province that is not yet one with the realm ----

def _posts(api, m):
    if api.t % 24 != 0 and m.get("post_ready"): return
    post = m.setdefault("post", {})
    byid = {u["id"]: u for u in api.units}
    provs = api.provs
    nations = _nations(api)
    total = len(api.units)
    base = 3 if total >= 2500 else (2 if total >= 1200 else 1)
    free = []
    for p in list(post.keys()):
        ids = [i for i in post[p] if i in byid]
        pr = provs.get(p) or {}
        ig = pr.get("integ")
        if pr.get("owner") != "me" or (ig is not None and ig >= 0.97):
            free += ids
            del post[p]
        else:
            post[p] = ids
    if free:
        api.cmd("front %s" % _sel(free))
    need = []
    for p, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        ig = pr.get("integ")
        if ig is None or ig >= 0.95: continue
        w = base
        if nations:
            try: w = max(w, int(pr.get("garrison_need") or 1))
            except Exception: pass
        have = post.get(p) or []
        for i in have:
            u = byid[i]
            if u["prov"] != p and not u.get("path") and not u.get("fighting"):
                api.cmd("move %d P%d" % (i, p))
        need.append((-float(pr.get("unrest") or 0), -float(pr.get("people") or 0), p, w - len(have)))
    need.sort()
    unint = len(need)
    held = sum(1 for r in need if any(byid[i]["prov"] == r[2] for i in (post.get(r[2]) or [])))
    m["postcov"] = held / float(unint) if unint else 1.0
    used = _busyids(m)
    border = api.border or {}
    pool = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] not in ("inf", "mil") or u["id"] in used: continue
        if u.get("path") or u.get("fighting") or u.get("explore") or u.get("expand") or u.get("at_sea"): continue
        if u.get("plan", -1) != -1 or u.get("state") == "refitting" or u["str"] < 40: continue
        if u["prov"] in border and not u.get("garrison"): continue
        q = provs.get(u["prov"])
        if not q or q.get("owner") != "me": continue
        pool.setdefault(u["prov"], []).append((0 if u["type"] == "mil" else 1, u["id"]))
    for v in pool.values(): v.sort(reverse=True)
    budget = int(total * (0.5 if nations else 0.25)) - sum(len(v) for v in post.values())
    for _, _, p, k in need:
        if budget <= 0 or not pool: break
        x = provs[p].get("x", 0); y = provs[p].get("y0", 0)
        while k > 0 and budget > 0 and pool:
            s = min(pool, key=lambda a: (provs[a].get("x", 0) - x) ** 2 + (provs[a].get("y0", 0) - y) ** 2)
            ids = []
            while pool[s] and len(ids) < k and len(ids) < budget:
                ids.append(pool[s].pop()[1])
            if not pool[s]: del pool[s]
            if not ids: break
            if s == p: r = "ok" if str(api.cmd("hold %s" % _sel(ids))).startswith("ok") else ""
            else: r = str(api.cmd("move %s P%d" % (_sel(ids), p)))
            if not r.startswith("ok"):
                api.count("post_refused"); break
            post[p] = (post.get(p) or []) + ids
            k -= len(ids); budget -= len(ids)
            api.count("post_units", len(ids))
    m["post_ready"] = True

def _assign(api, m):
    busy = _busyids(m)
    nexp = 0; nex = 0; ngar = 0
    full = _over(api) > 0.95
    stop = []
    for u in api.units:
        if u.get("explore"): nexp += 1
        if u.get("expand"):
            nex += 1
            if full and u["id"] not in busy and not u.get("fighting"): stop.append(u["id"])
        if u.get("garrison"): ngar += 1
    if stop and api.t % 24 == 0:
        # more land would only weigh on a realm that cannot administer it
        api.cmd("front %s" % _sel(stop)); api.count("expand_stopped", len(stop))
    restless = len((api.people or {}).get("restless") or [])
    gwant = min(400, 40 + restless * 3)
    thr = m.get("_thr", False)
    tofront = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u["id"] in busy: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison") or u.get("path"): continue
        if u.get("plan", -1) != -1: continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored and nexp < 4:
                api.cmd("explore %d" % u["id"]); nexp += 1
            else:
                tofront.append(u["id"])
        elif u["type"] in ("mil", "inf") and ngar < gwant:
            api.cmd("garrison %d" % u["id"]); ngar += 1; api.count("garrison")
        elif u["type"] in ("inf", "cav", "mot", "mtn") and api.neutral_border and not full and nex < (25 if thr else 70):
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            tofront.append(u["id"])
    for i in range(0, len(tofront), 200):
        api.cmd("front %s" % _sel(tofront[i:i + 200]))

def _frontcap(api, m):
    if api.t % 24 != 12: return
    hs = []
    for bp in (api.border or {}):
        h = (api.provs.get(bp, {}) or {}).get("holds")
        if h: hs.append(float(h))
    if len(hs) < 3: return
    hs.sort()
    if api.res > 300000 or m.get("_thr"):
        base = hs[len(hs) // 3] * 1.2
    else:
        # the worst fed border provinces set the limit; the rest waits one step behind
        base = hs[len(hs) // 8]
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
    return not (name and name in api.pacts)

def _need(tp):
    # strength ratio wanted before an assault: 3.0 on plain, 3.6 on hill, 4.2 in mountains
    return 3.0 * (0.6 + 0.4 * _tdef(tp))

def _ops(api, m):
    # local attacks by the troops of the line on neighbours without a pact
    t = api.t
    byid = {u["id"]: u for u in api.units}
    provs = api.provs
    used = _busyids(m)
    byprov = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u["id"] in used or u["type"] in ("mil", "rec"): continue
        if u.get("garrison") or u.get("path"): continue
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
            if t - o["start"] >= 120 or (t - o["start"] >= 36 and avg >= 40):
                att = sum(byid[i]["str"] for i in ids)
                if rdy < 70 or avg < 30:
                    api.count("op_abort_rdy"); done.append(tgt); continue
                if att < 0.8 * _need(pr) * dstr:
                    api.count("op_abort_odds"); done.append(tgt); continue
                if "ballistic_missiles" in (api.known or []) and dstr > 0:
                    if api.stock.get("oil", 0) > 300 and api.stock.get("rare", 0) > 100 and api.res > 50000:
                        if str(api.cmd("strike P%d" % tgt)).startswith("ok"):
                            api.count("strike")
                api.cmd("move %s P%d" % (_sel(ids), tgt))
                o["go"] = t
                api.count("launch")
            continue
        run = t - o["go"]
        if o.get("empty"):
            if run > 72: done.append(tgt)
            continue
        if run < 48: continue
        live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["rdy"] >= 30]
        if run % 24 == 0:
            # worn units go back to the line, rested neighbours take their place
            lset = set(live)
            worn = [i for i in ids if i not in lset]
            if worn and live:
                api.cmd("front %s" % _sel(worn))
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
            if add and sum(byid[i]["str"] for i in live + add) >= 2.0 * dstr:
                api.cmd("move %s P%d" % (_sel(add), tgt))
                live = live + add
                api.count("op_reinforced")
            if live: o["ids"] = live
        att = sum(byid[i]["str"] for i in live)
        if not live or att < 1.8 * dstr or run > 240:
            api.count("op_stop_odds"); done.append(tgt)
    for tgt in done:
        o = m["ops"].pop(tgt)
        ids = [i for i in o["ids"] if i in byid]
        if ids: api.cmd("front %s" % _sel(ids))
        if provs.get(tgt, {}).get("owner") == "me": api.count("op_won")
        else: api.count("op_ended")

    if _draining(api) or _defensive(api, m) or _over(api) > 0.97: return
    maxops = 2 if m.get("_thr") else (6 if api.res > 300000 else 4)
    if len(m["ops"]) >= maxops or (t // 6) % 2 != 1 or len(api.units) < 15: return
    # never open a war with a neighbour whose army on our border outweighs ours
    wars = set(api.wars or [])
    avoid = set()
    for f in (api.fronts or {}):
        mine, seen = _fstr(api, f)
        if f not in wars and seen > 0.9 * mine: avoid.add(f)
    objs = set(q.get("obj") for q in (m.get("camp") or {}).get("sq", []))
    taken = set()
    for o in m["ops"].values(): taken.update(o["ids"])
    best = None
    for bp in api.border:
        pr = provs.get(bp)
        if not pr: continue
        for nb in pr.get("nbrs", []):
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy" or nb in m["ops"] or nb in objs: continue
            if not _hostile(api, nb) or api.owner_name.get(nb) in avoid: continue
            e = api.enemy.get(nb)
            dstr = float(e["str"]) if e else 0.0
            if m.get("_thr") and dstr > 0: continue
            if not e and not tp.get("visible"): continue
            att = 0.0; rd = 0.0; hv = 0; nn = 0; dirs = 0; pick = []
            for ap in tp.get("nbrs", []):
                if provs.get(ap, {}).get("owner") != "me": continue
                us = [u for u in byprov.get(ap, []) if u["id"] not in taken]
                if not us or (len(us) == 1 and dstr > 0): continue
                us.sort(key=lambda x: -x["str"])
                take = us[:max(1, (len(us) * 2) // 3)]
                dirs += 1
                for u in take:
                    pick.append(u["id"]); att += u["str"]; rd += u["rdy"]; nn += 1
                    if u["type"] in ("art", "eng", "arm", "rkt", "hvt"): hv += 1
            if not pick: continue
            if dstr <= 0:
                sc = 5.0 + (tp.get("y", 0) or 0)
                if best is None or sc > best[0]: best = (sc, nb, pick[:4], True)
                continue
            if att < _need(tp) * dstr or rd / nn < 78: continue
            p = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.45, rd / nn / 100.0, hv / float(nn), dirs)
            if p < 0.7: continue
            sc = p * 4 + (tp.get("y", 0) or 0) * 0.3 + (3 if tp.get("city") else 0) + min(3.0, att / (dstr + 1.0) / 4.0)
            if best is None or sc > best[0]: best = (sc, nb, pick, False)
    if best:
        _, tgt, ids, empty = best
        r = str(api.cmd("%s %s P%d" % ("move" if empty else "prepare", _sel(ids), tgt)))
        if not r.startswith("ok"):
            api.count("op_refused"); return
        if empty: m["ops"][tgt] = {"start": t, "ids": ids, "go": t, "empty": True}
        else: m["ops"][tgt] = {"start": t, "ids": ids, "go": 0}
        api.count("op_start")

def _free_inf(api, m, x, y):
    # rested troops without a special task, rear units first, then the nearest
    used = _busyids(m)
    border = api.border or {}
    out = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] not in ("inf", "mtn", "cav", "art", "grn", "arm", "mec", "mot", "hvt", "rkt"): continue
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
            if ids: m.setdefault("post", {})[tgt] = ids[:3]
            if len(ids) > 3: api.cmd("expand %s" % _sel(ids[3:]))
            continue
        mean = sum(byid[i]["str"] for i in ids) / float(len(ids)) if ids else 0
        if not ids or own == "enemy" or mean < 40 or api.t - o["start"] > 480:
            sea.pop(tgt)
            bad[tgt] = api.t
            api.count("sea_failed")
            if ids: api.cmd("front %s" % _sel(ids))
            continue
        idle = [i for i in ids if not byid[i].get("path") and byid[i]["prov"] != tgt and not byid[i].get("fighting")]
        if idle and api.t > o["start"]:
            api.cmd("move %s P%d" % (_sel(idle), tgt))
    if not api.transport_speed or not api.overseas or _draining(api) or _defensive(api, m): return
    if _over(api) > 0.3: return
    maxs = 10 if api.res > 100000 else (8 if api.res > 30000 else 5)
    if len(sea) >= maxs: return
    room = int(len(api.units) * 0.15) - sum(len(o["ids"]) for o in sea.values())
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
        if str(api.cmd("move %s P%d" % (_sel(ids), i))).startswith("ok"):
            sea[i] = {"ids": ids, "start": api.t}
            room -= need
            api.count("sea_party")
        else:
            bad[i] = api.t
            api.count("sea_refused")
            api.cmd("front %s" % _sel(ids))

# ---- the campaign: several squads against one weak realm at a time, as far as we can administer ----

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
    ids = _campids(m)
    m["camp"] = None
    m["prey"] = None
    m["camp_wait"] = api.t + (120 if why in ("won", "full") else 900)
    api.count("camp_" + why)
    ids = [u["id"] for u in api.units if u["id"] in ids]
    if ids: api.cmd("front %s" % _sel(ids))

def _camp_pick(api, m):
    # the weakest realm within reach
    own = max(1, m.get("own", 50))
    total = sum(u["str"] for u in api.units if u.get("dom", 0) == 0 and u["type"] != "rec")
    best = None
    for f in api.met:
        cs = _camp_cands(api, f)
        if not cs: continue
        seen = 0.0
        for p, e in api.enemy.items():
            if api.owner_name.get(p) == f: seen += float(e.get("str", 0) or 0)
        if seen > 0.35 * total: continue
        needs = sorted(_camp_need(api, p, cs[p][1]) for p in cs)
        if needs[0] > 0.15 * total: continue
        sc = needs[0] + 0.5 * seen + 20.0 * min(_land(api, f), 4.0 * own)
        if all(v[1] for v in cs.values()): sc = sc * 1.5 + 5000.0
        if best is None or sc < best[0]: best = (sc, f, needs[min(len(needs) - 1, 4)])
    return best

def _squad(api, m, c, q, byid, cands, claimed, pa):
    t = api.t
    provs = api.provs
    f = c["f"]
    q["ids"] = [i for i in q["ids"] if i in byid]
    obj = q.get("obj")
    if obj is not None and (provs.get(obj) or {}).get("owner") == "me":
        api.count("camp_took")
        c["prog"] = t
        stay = sorted((i for i in q["ids"] if byid[i]["prov"] == obj), key=lambda i: byid[i]["str"])
        if len(q["ids"]) > 12 and stay:
            post = m.setdefault("post", {})
            left = stay[:3]
            post[obj] = (post.get(obj) or []) + left
            api.cmd("hold %s" % _sel(left))
            q["ids"] = [i for i in q["ids"] if i not in left]
        obj = q["obj"] = None
    elif obj is not None and api.owner_name.get(obj) != f:
        obj = q["obj"] = None
    base = q.get("base")
    if obj is not None and (provs.get(base) or {}).get("owner") != "me":
        obj = q["obj"] = None
    ids = q["ids"]
    want = c["size"]
    if obj is None:
        cs = cands()
        if not cs: return
        force = max(sum(byid[i]["str"] for i in ids), want * 90.0)
        caps = set((api.enemy_capitals or {}).values())
        deps = api.enemy_depots or {}
        where = {}
        sx = 0.0; sy = 0.0; ns = 0
        for i in ids:
            pv = byid[i]["prov"]
            where[pv] = where.get(pv, 0) + 1
            pp = provs.get(pv)
            if pp:
                sx += pp.get("x", 0) or 0; sy += pp.get("y0", 0) or 0; ns += 1
        best = None
        for p, (near, sea) in cs.items():
            if p in claimed or p in m["ops"]: continue
            nd = _camp_need(api, p, sea)
            if nd > force: continue
            pr = provs.get(p) or {}
            b = max(near, key=lambda n: (where.get(n, 0), float((provs.get(n) or {}).get("holds") or 0)))
            sc = 3.0 * (1.0 - nd / max(1.0, force)) + 0.3 * float(pr.get("y", 0) or 0)
            sc += (5.0 if p in caps else 0.0) + (3.0 if p in deps else 0.0) + (1.5 if pr.get("city") else 0.0)
            sc += 3.0 * where.get(b, 0) / float(max(1, len(ids))) - (2.0 if sea else 0.0)
            if pr.get("harsh"): sc -= 2.0
            if ns:
                bp = provs.get(b) or {}
                sc -= 0.08 * math.sqrt(((bp.get("x", 0) or 0) - sx / ns) ** 2 + ((bp.get("y0", 0) or 0) - sy / ns) ** 2)
            if best is None or sc > best[0]: best = (sc, p, b, sea)
        if not best:
            api.count("camp_no_odds"); return
        obj = q["obj"] = best[1]; base = q["base"] = best[2]
        q["sea"] = best[3]; q["stage"] = "gather"; q["t"] = t
        claimed.add(obj)
    pb = provs.get(base) or {}
    need = _camp_need(api, obj, q.get("sea"))
    if q["stage"] == "gather":
        holds = float(pb.get("holds") or 0)
        if holds > 0: want = min(want, max(40, int(1.5 * holds)))
        if len(ids) < 0.85 * want and (t % 24 == 0 or not ids):
            fresh = [u["id"] for u in _free_inf(api, m, pb.get("x", 0), pb.get("y0", 0))[:want - len(ids)]]
            ids = q["ids"] = ids + fresh
        if not ids: return
        go = [i for i in ids if byid[i]["prov"] != base and not byid[i].get("path") and not byid[i].get("fighting")]
        if go and not str(api.cmd("move %s P%d" % (_sel(go), base))).startswith("ok"):
            api.count("camp_move_refused")
        if pa: return
        there = [i for i in ids if byid[i]["prov"] == base and not byid[i].get("path")]
        fit = [i for i in there if byid[i]["str"] >= 50 and byid[i]["rdy"] >= 60]
        late = t - q["t"]
        power = sum(byid[i]["str"] for i in fit)
        if not fit or power < need:
            if late > 480: q["obj"] = None
            return
        # twice what is needed is enough: no waiting for the stragglers
        if power < 2.0 * need or len(fit) < 10:
            if len(there) < 0.8 * len(ids) and late < 300: return
            if len(fit) < 0.7 * len(there) and late < 400: return
        r = str(api.cmd("prepare %s P%d" % (_sel(fit), obj)))
        q["noprep"] = not r.startswith("ok")
        q["stage"] = "prep"; q["t"] = t
        return
    if pa:
        q["stage"] = "gather"; q["t"] = t; return
    if q["stage"] == "prep":
        fit = [i for i in ids if byid[i]["prov"] == base and byid[i]["str"] >= 45 and byid[i]["rdy"] >= 50]
        if not fit:
            q["stage"] = "gather"; q["t"] = t; return
        bon = sum(byid[i].get("bonus", 0) or 0 for i in fit) / float(len(fit))
        rdy = sum(byid[i]["rdy"] for i in fit) / float(len(fit))
        power = sum(byid[i]["str"] for i in fit)
        empty = need <= 0
        easy = power > 3.0 * need and bon >= 15
        if empty or easy or q.get("noprep") or bon >= 45 or t - q["t"] >= 66:
            if power < 0.85 * need or (rdy < 65 and not empty):
                if t - q["t"] > 160: q["obj"] = None
                return
            if str(api.cmd("move %s P%d" % (_sel(fit), obj))).startswith("ok"):
                q["stage"] = "go"; q["t"] = t; api.count("camp_launch")
            else:
                api.count("camp_refused"); q["obj"] = None
        return
    # the assault is on
    run = t - q["t"]
    live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["rdy"] >= 25]
    att = sum(byid[i]["str"] for i in live)
    e = api.enemy.get(obj)
    dstr = float(e.get("str", 0) or 0) if e else 0.0
    if run >= 48 and (run > 200 or att < 1.3 * dstr or len(live) < 0.35 * len(ids)):
        # spent: fall back to the staging province, rest and come again
        api.cmd("move %s P%d" % (_sel(ids), base))
        q["stage"] = "gather"; q["t"] = t
        api.count("camp_rest")
        return
    if run > 0 and t % 12 == 0:
        idle = [i for i in live if not byid[i].get("path") and byid[i]["prov"] != obj
                and not byid[i].get("fighting") and byid[i]["rdy"] >= 45]
        if idle: api.cmd("move %s P%d" % (_sel(idle), obj))

def _campaign(api, m):
    t = api.t
    c = m.get("camp")
    over = _over(api)
    if not c:
        if t % 24 != 0 or t < m.get("camp_wait", -1): return
        if _defensive(api, m) or _draining(api) or m.get("_thr") or len(api.units) < 300: return
        # land we cannot administer costs more than it brings
        if over > 0.88: return
        pick = _camp_pick(api, m)
        if not pick: return
        n = len(api.units)
        if pick[2] < 4500:
            size = 60; cnt = max(1, min(8, n // 400))
        else:
            size = int(min(400, 0.15 * n)); cnt = 3 if n > 2000 else 1
        m["camp"] = c = {"f": pick[1], "prog": t, "start": t, "size": size,
                         "sq": [{"ids": [], "obj": None, "base": None, "stage": "gather", "t": t} for _ in range(cnt)]}
        m["prey"] = pick[1]
        api.count("camp_start")
    f = c["f"]
    if _defensive(api, m):
        _camp_end(api, m, "off"); return
    if f not in api.owner_name.values():
        _camp_end(api, m, "won"); return
    if over > 0.97:
        _camp_end(api, m, "full"); return
    if t - c["prog"] > 1200:
        _camp_end(api, m, "stale"); return
    pa = api.pacts.get(f)
    if pa and t % 24 == 0 and pa.get("kind") != "truce":
        ends = pa.get("ends")
        # pacts are left to run out; only one without a near end is given notice
        if (ends is None or ends - t > 400) and len(_campids(m)) >= 100:
            api.cmd("break %s" % f)
    byid = {u["id"]: u for u in api.units}
    claimed = set(q["obj"] for q in c["sq"] if q.get("obj") is not None)
    cache = {}
    def cands():
        if "x" not in cache: cache["x"] = _camp_cands(api, f)
        return cache["x"]
    for q in c["sq"]:
        _squad(api, m, c, q, byid, cands, claimed, pa)

def _diplo(api, m):
    prey = m.get("prey")
    defn = _defensive(api, m)
    thr = m.get("_thr", False)
    for o in api.offers_in:
        k = o.get("kind")
        frm = o.get("frm")
        if k in ("pact", "alliance"):
            if frm == prey and not defn:
                api.cmd("reject %d" % o["id"]); continue
            api.cmd("accept %d" % o["id"]); api.count("acc_pact"); continue
        if k == "access":
            if frm == prey:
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
        give = sum(val.get(a, 3) * float(b) for a, b in yg.items())
        get = sum(val.get(a, 3) * float(b) for a, b in tgv.items() if not str(a).startswith("P"))
        ok = get > give * 1.05
        for a, b in yg.items():
            have = api.res if a == "res" else (api.mp if a == "mp" else api.stock.get(a, 0))
            if have < float(b) * 2: ok = False
        api.cmd(("accept %d" if ok else "reject %d") % o["id"])
    sent = m.setdefault("pact_sent", {})
    own = max(1, m.get("own", 50))
    st = api.stock
    partners = [f for f in api.pacts.keys() if f != prey and (api.pacts[f] or {}).get("kind") != "truce"]
    if (api.t // 6) % 4 == 2:
        for f in list(api.wars or []):
            if not (defn or thr or _land(api, f) > own * 0.8): continue
            if f == prey and not defn: continue
            if f in api.met and api.t - sent.get(f, -999) >= 96:
                api.cmd("offer %s pact" % f); sent[f] = api.t
                api.cmd("say %s Haedong seeks peace. Let our border be quiet; a pact serves us both." % f)
                api.count("peace_offer")
        cand = []
        for f in api.met:
            if f == prey: continue
            pa = api.pacts.get(f)
            if pa:
                e = pa.get("ends")
                if e is None or e - api.t > 90: continue
            # a neighbour on our border is asked again sooner
            near = f in (api.fronts or {})
            if api.t - sent.get(f, -999) < (72 if near else 200): continue
            cand.append((0 if near else 1, -_land(api, f), f))
        cand.sort()
        for _, _, f in cand[:3]:
            api.cmd("offer %s pact" % f); sent[f] = api.t
            api.cmd("say %s Haedong proposes a pact and fair trade for its term." % f)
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
            if api.res > 1000000: api.cmd("offer %s trade 12000 res for 500 steel" % f)
            elif api.res > 200000: api.cmd("offer %s trade 4000 res for 200 steel" % f)
            elif api.res > 30000: api.cmd("offer %s trade 1500 res for 100 steel" % f)
            elif api.res > 8000: api.cmd("offer %s trade 500 res for 40 steel" % f)
            if st.get("coal", 0) > 3000: api.cmd("offer %s trade 200 coal for 60 steel" % f)
            if st.get("rare", 0) > 3000: api.cmd("offer %s trade 150 rare for 60 steel" % f)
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
    if not api.met: return
    mk = api.market or {}
    st = m["_st"]
    # rare earth has little use before the late ages: part of a big pile is turned into money
    rp = float((mk.get("rare") or {}).get("sell_price", 0) or 0)
    if st.get("rare", 0) > 2500 and rp >= 5:
        if str(api.cmd("sell rare 100")).startswith("ok"):
            st["rare"] -= 100
            st["res"] = st.get("res", 0) + 100 * rp * 0.9
            api.count("sell_rare")
    if api.res < 2500: return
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
        if p == cap: w = 30 if (fd is None or fd >= 2) else 10
        elif fd is None: w = 2
        else: w = 1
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
    dm = DEPMAX.get(str(api.age), 12)
    admin_short = adm > 0 and load > 0.85 * adm and len(deps) < dm
    opening = sum(1 for d in deps.values() if (d.get("opens_in", 0) or 0) > 0)
    maxd = max(32 if api.res > 1000000 else (22 if api.res > 100000 else 12), dm)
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

def _links(api, m):
    fast = api.res > 25000
    if (api.t // 6) % (4 if fast else 16) != (3 if fast else 7): return
    if api.res < 3000 or _net(api) < 10: return
    known = set(api.known or [])
    deps = [d for d in (api.depots or {}) if d != api.capital]
    if not deps: return
    kind = None
    if "railways" in known and m["_st"].get("steel", 0) > 600 and api.res > 20000: kind = "rail"
    elif "roads" in known: kind = "road"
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
    top = 8 if api.res > 300000 else (3 if api.res > 20000 else 1)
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
        if str(api.cmd("road P%d P%d" % (best[1], bp))).startswith("ok"): api.count("front_road")
        else: api.count("front_road_refused")

PRIO = {"roads": 9, "crop_rotation": 10, "banking": 12, "steam_power": 13, "railways": 9,
        "iron_working": 7, "pikes_crossbows": 10, "matchlock": 9, "rifling": 10, "machine_guns": 12,
        "assault_rifles": 12, "masonry": 6, "castles": 4, "siege_engines": 9, "gunpowder": 13,
        "steel_guns": 7, "heavy_artillery": 7, "combustion": 6, "tanks": 6, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 4, "stirrup": 6, "dragoons": 3, "grenadiers": 3,
        "field_engineering": 4, "hillmen": 4, "trebuchet": 13, "rocket_artillery": 5,
        "heavy_armour": 5, "composite_armour": 5, "flight": 3, "jet_engines": 3, "rocketry": 5,
        "satellites": 3, "galleys": 12, "sailing": 9, "navigation": 11, "irrigation": 8,
        "public_schooling": 7, "sanitation": 8, "vaccination": 7, "fertiliser": 10,
        "green_revolution": 9, "ballistic_missiles": 4, "guided_weapons": 2, "antibiotics": 7}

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
        if not tc or tc.get("status") != "open" or line in busy: continue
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
            if tr.get("gate"): continue
            need = tr.get("res_now") or (tr.get("cost") or {}).get("res", 99999)
            seep = float(tr.get("seeped", 0) or 0)
            if seep > 0.93: continue
            sc = PRIO.get(d, 2) * (1.0 + 1.5 * seep) / (1.0 + need / scale)
            cands.append((-sc, d, need))
        cands.sort()
        for _, d, need in cands[:6]:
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
    if api.res < 1200 or not api.old_units: return
    if (api.t // 6) % 2 != 1 and api.res < 20000: return
    if _draining(api): return
    rf = m.setdefault("rf", {})
    kmax = 200 if api.res > 200000 else (120 if api.res > 20000 else (60 if api.res > 4000 else 25))
    # the treasury keeps enough for the next discovery and for works
    keep = 1000 if api.res < 8000 else 4000
    k = 0
    st = m["_st"]
    rcm = api.refit_cost or {}
    skip = set()
    for o in m["ops"].values(): skip.update(o["ids"])
    for o in (m.get("sea") or {}).values(): skip.update(o["ids"])
    c = m.get("camp")
    if c and not api.pacts.get(c["f"]): skip |= _campids(m)
    for u in api.units:
        if k >= kmax: break
        if not u.get("old") or not u.get("can_refit") or u["id"] in skip: continue
        if u["rdy"] < 55 or api.t - rf.get(u["id"], -9999) < 240: continue
        rc = rcm.get(u["type"]) or {}
        if any(st.get(x, 0) < (rc.get(x, 0) or 0) + 1 for x in ("steel", "oil", "rare") if (rc.get(x, 0) or 0) > 0): continue
        if st.get("res", 0) - (rc.get("res", 0) or 0) < keep: break
        r = str(api.cmd("refit %d" % u["id"]))
        if r.startswith("ok"):
            k += 1; api.count("refit")
            for x in ("res", "steel", "oil", "rare"):
                st[x] = st.get(x, 0) - (rc.get(x, 0) or 0)
        else:
            rf[u["id"]] = api.t
            api.count("refit_fail")
            if "steel" in r or "oil" in r: break
    if len(rf) > 3000:
        m["rf"] = dict((a, b) for a, b in rf.items() if api.t - b < 240)

def _policy(api, m):
    if (api.t // 6) % 4 != 1: return
    pe = api.people or {}
    cc = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    def choose(area, what):
        if pol.get(area) == what or what not in (cc.get(area) or []): return
        if str(api.cmd("policy %s %s" % (area, what))).startswith("ok"):
            api.count("pol_" + what)
    fam = cc.get("family") or []
    if "equality" in fam: choose("family", "equality")
    elif api.year < 1750 and api.res > 5000: choose("family", "natalist")
    if _net(api) > 20: choose("health", "public")
    # from the age of nations the service policy caps the share of the people under arms
    lev = pe.get("levy") or {}
    lcap = lev.get("cap")
    cs = pol.get("service")
    if lcap:
        share = float(lev.get("share", 0) or 0)
        if cs == "light": choose("service", "standard")
        elif cs == "standard" and api.res > 300000 and share > 0.8 * float(lcap): choose("service", "mass")
        elif cs == "mass" and api.res < 40000 and not m.get("_thr"): choose("service", "standard")
    elif cs == "standard" and api.mp > 6000 and len(api.units) > 4000 and not m.get("_thr"):
        # more recruits wait than we can pay for
        choose("service", "light")
    elif cs == "light" and (api.mp < 1200 or m.get("_thr")):
        choose("service", "standard")
    restless = len(pe.get("restless") or [])
    cur = pol.get("rule")
    if not _nations(api):
        # while one post holds down a province, pressing our law on it costs nothing
        cov = m.get("postcov", 0)
        if cov >= 0.8 and restless < 15: choose("rule", "assimilate")
        elif cur != "autonomy" and restless > 25 and cov < 0.5: choose("rule", "autonomy")
    elif restless > 8: choose("rule", "autonomy")
    elif restless < 2 and cur == "autonomy": choose("rule", "direct")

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
    elif api.res > 20000: lim, tries = 40, 20
    elif api.res > 3000: lim, tries = 20, 8
    else: lim, tries = 6, 2
    border = api.border or {}
    rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
    dmax = DEVMAX.get(str(api.age), 6)
    imax = INFMAX.get(str(api.age), 3)
    refused = m.setdefault("devref", {})
    mine = [(i, p) for i, p in api.provs.items() if p.get("owner") == "me" and p.get("supplied")]
    if nw < lim and api.res > 500 and _net(api) > 3:
        # every province counts here, also those with nothing built yet
        cand = []
        for i, p in mine:
            if ("dev", i) in busy or p.get("harsh"): continue
            if i in border and api.res < 20000: continue
            r = rows.get(i) or {}
            dev = r.get("dev", p.get("dev", 0)) or 0
            if dev >= dmax: continue
            rf = refused.get(i)
            if rf and rf[0] == dev and api.t - rf[1] < 1000: continue
            room = r.get("room", p.get("room"))
            if room is None:
                room = 2 + 1.5 * (p.get("infra", 0) or 0) - (0 if p.get("city") else 1)
            if dev + 1 > room: continue
            hands = p.get("people")
            if hands is not None and hands < (40.0 if api.res > 20000 else 45.0) * (dev + 1): continue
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
                refused[i] = [dev, api.t]
                api.count("develop_refused")
    if nw < lim and api.res > 600:
        front_ok = api.res > 20000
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
    deps = api.depots or {}
    prev = m.get("deps_prev")
    if prev:
        lost = [p for p in prev if p not in deps]
        if lost:
            api.count("depot_lost", len(lost))
            money = any(prev[p] > max(20000, 0.06 * api.res) for p in lost)
            # one small depot of many is no reason to stop a war
            if money or len(lost) >= 2 or len(deps) < 4:
                m["def_until"] = max(m.get("def_until", -1), api.t + 600)
    m["deps_prev"] = dict((p, float(d.get("res_held", 0) or 0)) for p, d in deps.items())

def tick(api):
    m = api.mem
    if "ops" not in m:
        m["ops"] = {}
    if not m.get("v4"):
        # leftovers of older routines: their units go back to the line by themselves
        m["v4"] = True
        m["desc"] = None; m["spy"] = None; m["prey"] = None; m["camp"] = None
        m["target"] = None; m["camp_wait"] = -1; m["post"] = {}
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
    for f, name in ((_watch, "watch"), (_posts, "posts"), (_campaign, "campaign"), (_diplo, "diplo"),
                    (_research, "research"), (_market, "market"), (_econ, "econ"), (_disband, "disband"),
                    (_settle, "settle"), (_refit, "refit"), (_recruit, "recruit"), (_ops, "ops"),
                    (_assign, "assign"), (_frontcap, "frontcap"), (_policy, "policy")):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + name)
```
