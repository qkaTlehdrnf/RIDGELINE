We lead the map (231 provinces) at peace, so we stay defensive and put idle reserves into growth. Changes: (1) Recruitment stopped at a hard cap of 2700 units, which is why res and manpower piled up. The cap is now 2900, or 3300 while we are flush, and the upkeep and net checks still apply. (2) Research: when no discovery is running, both slots go to upgrade lines, and more lines are listed. (3) The economy spends more on development and infrastructure when rich, and buys coal earlier. (4) New frost rule: land units standing on frozen ground that is not our supplied land pull back to an adjacent supplied province of ours. In winter, no new expand orders are given and no ops target frozen provinces. Everything else is kept.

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

def _over(api):
    return float((api.people or {}).get("over", 0) or 0)

def _winter(api):
    return str((api.season or {}).get("name", "")).lower() == "winter"

def _front_ok(api, f):
    fr = (api.fronts or {}).get(f) or {}
    mine = float(fr.get("str", 0) or 0)
    seen = float(fr.get("seen_str", 0) or 0)
    return mine > 0 and mine >= 1.5 * seen

def _land(api, f):
    pw = api.powers or {}
    return float((pw.get(f, {}) or {}).get("land", 0) or 0)

def _threat(api, m):
    own = max(1, m.get("own", 50))
    for f in (api.wars or []):
        if _land(api, f) > own * 0.8: return True
    for f, fr in (api.fronts or {}).items():
        if not fr or fr.get("relation") == "pact": continue
        mine = float(fr.get("str", 0) or 0)
        seen = float(fr.get("seen_str", 0) or 0)
        if seen > 200 and seen > 1.2 * mine: return True
    return False

def _gneed(api, m):
    if api.t - m.get("gneed_t", -9999) < 24 and "gneed" in m:
        return m["gneed"]
    need = 0
    border = api.border or {}
    for i, p in api.provs.items():
        if p.get("owner") != "me": continue
        if i in border: continue
        integ = p.get("integ")
        if integ is None: integ = 1.0
        un = p.get("unrest") or 0
        if integ < 0.999 or un > 0.05:
            gn = p.get("garrison_need") or 1
            need += max(1, int(gn))
    m["gneed"] = need; m["gneed_t"] = api.t
    return need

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
        if c.get(k, 0) * n > st.get(k, 0): return False
    return True

def _spend(m, c, n=1):
    st = m["_st"]
    for k in ("res", "steel", "oil", "rare"):
        st[k] = st.get(k, 0) - (c.get(k, 0) or 0) * n
    m["_mp"] -= (c.get("mp", 0) or 0) * n

def _garrison_recruit(api, m):
    if (api.t // 6) % 2 != 0: return
    if "mil" not in (api.can_raise or []): return
    if api.res < 1500 or api.mp < 400 or _net(api) < 5: return
    need = _gneed(api, m)
    have = sum(1 for u in api.units if u.get("garrison"))
    idle = sum(1 for u in api.units if u.get("type") == "mil" and not (u.get("front") or u.get("expand") or u.get("garrison") or u.get("path")))
    short = need + 6 - have - idle
    if short <= 0: return
    city = _rcity(api)
    if city is None: return
    k = 0
    while k < min(12, short) and _afford(api, m, "mil"):
        r = str(api.cmd("recruit mil 1 P%d" % city))
        if not r.startswith("ok"): break
        _spend(m, api.unit_costs.get("mil") or {})
        k += 1
        api.count("recruit_mil_gar")

def _recruit(api, m):
    units = api.units
    n = len(units)
    b = api.budget or {}
    inc = float(b.get("income", 0) or 0)
    upk = float(b.get("upkeep_units", 0) or 0) + float(b.get("upkeep_in_training", 0) or 0)
    own = m.get("own", 0)
    thr = m.get("_thr", False)
    rich = api.res > 12000
    flush = api.res > 15000 and api.mp > 3000
    vrich = api.res > 300000
    xrich = api.res > 1000000
    if n > 40:
        a = m.get("army0") or {}
        tot = max(1, a.get("n", n))
        if a.get("dry", 0) / float(tot) > 0.08:
            api.count("recruit_blocked"); return
        if not thr and a.get("spent", 0) / float(tot) > 0.25:
            api.count("recruit_blocked"); return
        lim = 0.55 if not rich else 0.65
        if flush: lim = 0.75
        if vrich: lim = 0.85
        if xrich: lim = 1.0
        if _net(api) < 10 and not xrich: lim = 0.45
        allow = lim * inc
        if thr and rich: allow += api.res / 250.0
        elif vrich: allow += api.res / 600.0
        elif flush: allow += api.res / 400.0
        if inc > 0 and upk > allow:
            api.count("recruit_blocked_upkeep"); return
        nat = b.get("net_after_training")
        if not xrich and not (thr and rich) and nat is not None and nat < max(5, inc * (0.06 if (vrich or flush) else 0.15)):
            api.count("recruit_blocked_net"); return
        if _net(api) < 8 and api.res < 2500:
            api.count("recruit_blocked_net"); return
        cap = max(250, own * 15) if rich else max(180, own * 10)
        if flush: cap = max(cap, own * 24)
        hard = 8500 if vrich else 6000
        if vrich: cap = max(cap, own * 20)
        if xrich:
            hard = 14000; cap = max(cap, own * 32)
        if thr and rich:
            hard = max(hard, 12000); cap = max(cap, own * 30)
        if not thr and not vrich:
            hard = min(hard, 3300 if flush else 2900)
        if n > cap or n > hard:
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
    shares = [("art", 0.18), ("arm", 0.10), ("atg", 0.06), ("cav", 0.05), ("grn", 0.08),
              ("eng", 0.05), ("mtn", 0.05), ("mec", 0.06), ("rkt", 0.05), ("hvt", 0.04)]
    if n > 15:
        for typ, sh in shares:
            if typ in can and cnt.get(typ, 0) < land * sh:
                if typ == "cav" and "arm" in can: continue
                want.append(typ)
    want.append("inf")
    want.append("mil")
    kmax = 12 if xrich else (8 if vrich else (5 if rich else 3))
    if flush: kmax = max(kmax, 6)
    if thr:
        if vrich: kmax = 30
        elif rich: kmax = max(kmax, 15)
        else: kmax = max(kmax, 5)
        api.count("recruit_threat")
    k = 0
    for typ in want:
        if typ not in can: continue
        if api.t - blk.get(typ, -9999) < 48: continue
        if typ == "mil" and k > 0: break
        per = 3 if (typ == "art" and flush) else 1
        got = 0
        while k < kmax and _afford(api, m, typ):
            r = str(api.cmd("recruit %s 1 P%d" % (typ, city)))
            if not r.startswith("ok"):
                blk[typ] = api.t
                api.count("recruit_refused")
                break
            _spend(m, api.unit_costs.get(typ) or {})
            k += 1; got += 1
            api.count("recruit_" + typ)
            if typ != "inf" and got >= per: break
        if k >= kmax: break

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
        if u.get("garrison"): continue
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

def _frost(api, m):
    if (api.t // 6) % 2 != 0: return
    used = set()
    for o in m["ops"].values(): used.update(o["ids"])
    provs = api.provs
    k = 0
    for u in api.units:
        if k >= 80: break
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u["id"] in used: continue
        pr = provs.get(u["prov"]) or {}
        if not pr.get("cold"): continue
        if pr.get("owner") == "me" and pr.get("supplied"): continue
        dest = None
        for nb in pr.get("nbrs", []):
            q = provs.get(nb) or {}
            if q.get("owner") == "me" and q.get("supplied"):
                if dest is None or not q.get("cold"):
                    dest = nb
                    if not q.get("cold"): break
        if dest is None:
            if u.get("path"): continue
            dest = api.capital
        r = str(api.cmd("move %d P%d" % (u["id"], dest)))
        if r.startswith("ok"):
            k += 1; api.count("frost_pull")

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
    over = _over(api)
    if api.res > 300000: gcap = 700
    elif api.res > 50000: gcap = 360
    else: gcap = 280
    gwant = min(gcap, _gneed(api, m) + restless * 2 + 8)
    thr = m.get("_thr", False)
    if over >= 0.2 and ngar < gwant:
        k = 0
        for u in api.units:
            if k >= 20 or ngar >= gwant: break
            if u.get("expand") and u["type"] in ("inf", "mil", "cav") and not u.get("fighting"):
                api.cmd("garrison %d" % u["id"]); ngar += 1; nex -= 1; k += 1
                api.count("exp_to_gar")
    exp_cap = 0 if over >= 0.1 else (25 if thr else 40)
    if _winter(api): exp_cap = 0
    for u in api.units:
        if u.get("dom", 0) != 0: continue
        if u["id"] in ops_ids: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison") or u.get("path"): continue
        if u.get("plan", -1) != -1: continue
        if u.get("state") == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored and nexp < 4 and not _winter(api):
                api.cmd("explore %d" % u["id"]); nexp += 1
            else:
                api.cmd("front %d" % u["id"])
        elif u["type"] in ("inf", "mil") and ngar < gwant:
            api.cmd("garrison %d" % u["id"]); ngar += 1; api.count("garrison")
        elif u["type"] in ("inf", "cav", "mot", "mtn") and api.neutral_border and nex < exp_cap:
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            api.cmd("front %d" % u["id"])

def _frontcap(api, m):
    if not m.get("fw") and api.t - m.get("fw_try", -9999) >= 48:
        m["fw_try"] = api.t
        if str(api.cmd("frontweights 3 1")).startswith("ok"):
            m["fw"] = 1; api.count("fw_set")
    if api.t % 24 != 12: return
    hs = []
    for bp in (api.border or {}):
        h = (api.provs.get(bp, {}) or {}).get("holds")
        if h: hs.append(float(h))
    if len(hs) < 3: return
    hs.sort()
    lim = int(max(40, min(220, hs[len(hs) // 2] * 0.9)))
    if m.get("_thr"): lim = int(min(330, lim * 1.5))
    if abs(lim - m.get("fmax", 0)) < 10: return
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
    if tg and _land(api, tg) > own * 0.8:
        m["target"] = None; api.count("target_dropped_big"); tg = None
    if tg and tg in adj:
        if api.t - m.get("last_win", 0) < 3000 or api.t - m.get("tg_since", 0) < 3000:
            if tg in api.pacts and (api.pacts[tg] or {}).get("kind") != "truce":
                if _land(api, tg) < own * 0.6 and _front_ok(api, tg) and not m.get("_thr"):
                    api.cmd("break %s" % tg)
            return
    if m.get("_thr"):
        if tg and tg not in adj: m["target"] = None
        return
    best = None
    for f, s in adj.items():
        if len(s) < 2 or f == tg and len(adj) > 1: continue
        land = _land(api, f)
        if land > own * 0.6: continue
        if f in api.pacts and not _front_ok(api, f): continue
        st = 0.0
        for p in s:
            e = api.enemy.get(p)
            if e: st += float(e.get("str", 0) or 0)
        sc = st / len(s) * (1.0 + min(land, own * 3) / own)
        if best is None or sc < best[0]: best = (sc, f)
    if best:
        f = best[1]
        m["target"] = f; m["tg_since"] = api.t; m["last_win"] = api.t
        api.count("new_target")
        if f in api.pacts:
            api.cmd("break %s" % f)
    elif tg and tg not in adj:
        m["target"] = None

def _ops(api, m):
    t = api.t
    byid = {u["id"]: u for u in api.units}
    provs = api.provs
    done = []
    for tgt, o in m["ops"].items():
        pr = provs.get(tgt, {})
        ids = [i for i in o["ids"] if i in byid]
        o["ids"] = ids
        if pr.get("owner") == "me" or not ids or t - o["start"] > 200 or not _hostile(api, tgt):
            done.append(tgt); continue
        if not o.get("go"):
            if _defensive(api, m) or pr.get("cold"):
                done.append(tgt); continue
            bon = [byid[i].get("bonus", 0) for i in ids]
            avg = sum(bon) / max(1, len(bon))
            rdy = sum(byid[i].get("rdy", 0) for i in ids) / max(1, len(ids))
            if t - o["start"] >= 120 or (t - o["start"] >= 36 and avg >= 40) or o.get("empty"):
                if not o.get("empty") and (rdy < 70 or avg < 30):
                    api.count("op_abort_rdy"); done.append(tgt); continue
                if not o.get("empty") and "ballistic_missiles" in (api.known or []):
                    if api.stock.get("oil", 0) > 300 and api.stock.get("rare", 0) > 100 and api.res > 50000:
                        if str(api.cmd("strike P%d" % tgt)).startswith("ok"):
                            api.count("strike")
                api.cmd("move %s P%d" % (",".join(str(i) for i in ids), tgt))
                o["go"] = t
                api.count("launch")
        elif t - o["go"] > 72:
            done.append(tgt)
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
    tg = m.get("target")
    maxops = 6 if tg else 3
    if tg and api.res > 300000 and len(api.units) > 2000: maxops = 10
    if tg and api.res > 1000000 and len(api.units) > 4000: maxops = 18
    if defn or m.get("_thr"): maxops = 2
    if len(m["ops"]) >= maxops or (t // 6) % 2 != 1: return
    if len(api.units) < 15: return
    used = set()
    for o in m["ops"].values(): used.update(o["ids"])
    byprov = {}
    recs = []
    for u in api.units:
        if u.get("dom", 0) != 0: continue
        if u["id"] in used or u["type"] == "mil": continue
        if u["type"] == "rec":
            if not u.get("explore"): recs.append(u)
            continue
        if u["str"] < 75 or u["rdy"] < 70 or u.get("fighting"): continue
        byprov.setdefault(u["prov"], []).append(u)
    best = None
    win = _winter(api)
    for bp in api.border:
        pr = provs.get(bp)
        if not pr: continue
        for nb in pr.get("nbrs", []):
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy" or nb in m["ops"]: continue
            if not _hostile(api, nb): continue
            if tp.get("cold") or (win and tp.get("freezes")): continue
            if tg and api.owner_name.get(nb) != tg: continue
            e = api.enemy.get(nb)
            dstr = float(e["str"]) if e else 0.0
            if (defn or m.get("_thr")) and dstr > 0: continue
            if not e and not tp.get("visible"): continue
            att = 0.0; rd = 0.0; hv = 0; nn = 0; dirs = 0; pick = []
            for ap in tp.get("nbrs", []):
                if provs.get(ap, {}).get("owner") != "me": continue
                us = byprov.get(ap, [])
                if not us: continue
                us = sorted(us, key=lambda x: -x["str"])
                take = us[:max(1, (len(us) * 2) // 3)] if len(us) > 1 else us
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
            if att < 3.5 * dstr: continue
            if rd / nn < 78: continue
            p = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.45, rd / nn / 100.0, hv / float(nn), dirs)
            if p < 0.7: continue
            sc = p * 4 + (tp.get("y", 0) or 0) * 0.3 + (3 if tp.get("city") else 0)
            if best is None or sc > best[0]:
                best = (sc, nb, pick, False)
    if best:
        _, tgt, ids, empty = best
        sel = ",".join(str(i) for i in ids)
        if empty:
            api.cmd("move %s P%d" % (sel, tgt))
            m["ops"][tgt] = {"start": api.t, "ids": ids, "go": api.t, "empty": True}
        else:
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

def _renew(api, m):
    if (api.t // 6) % 2 != 0: return
    tg = m.get("target")
    ren = m.setdefault("renew", {})
    for f, pa in list((api.pacts or {}).items()):
        if not pa or pa.get("kind") == "truce" or f == tg: continue
        if f not in (api.met or []): continue
        e = pa.get("ends")
        if e is None: continue
        if e - api.t > 96: continue
        if api.t - ren.get(f, -9999) < 24: continue
        r = str(api.cmd("offer %s pact" % f))
        ren[f] = api.t
        if r.startswith("ok"):
            api.count("pact_renew")
            api.cmd("say %s Haedong renews its word: quiet borders between us, as before." % f)
    for f in (api.wars or []):
        if f == tg or f not in (api.met or []): continue
        if api.t - ren.get(f, -9999) < 48: continue
        if _land(api, f) > max(1, m.get("own", 50)) * 0.8:
            api.cmd("offer %s pact" % f); ren[f] = api.t
            api.count("war_peace_offer")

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
        if api.res > 100000: val["res"] = 0.4
        give = sum(val.get(a, 3) * float(b) for a, b in yg.items() if not str(a).startswith("P"))
        get = sum(val.get(a, 3) * float(b) for a, b in tgv.items() if not str(a).startswith("P"))
        ok = get > give * 1.05
        for a, b in yg.items():
            have = api.res if a == "res" else api.stock.get(a, 0)
            if have < float(b) * 2: ok = False
        api.cmd(("accept %d" if ok else "reject %d") % o["id"])
    try:
        _renew(api, m)
    except Exception:
        api.count("err_renew")
    sent = m.setdefault("pact_sent", {})
    own = max(1, m.get("own", 50))
    if (api.t // 6) % 4 == 2:
        for f in list(api.wars or []):
            big = _land(api, f) > own * 0.8
            if not (defn or thr or big): continue
            if f == tg and not defn and not big and _land(api, f) < own * 0.6: continue
            if f in api.met and api.t - sent.get(f, -999) >= 96:
                api.cmd("offer %s pact" % f); sent[f] = api.t
                api.cmd("say %s Haedong seeks peace. Let our border be quiet; a pact serves us both." % f)
                api.count("peace_offer")
    if (api.t // 6) % 8 != 2: return
    cand = []
    for f in api.met:
        if f == tg: continue
        pa = api.pacts.get(f)
        if pa:
            e = pa.get("ends")
            if e is None or e - api.t > 90: continue
        if api.t - sent.get(f, -999) < 200: continue
        cand.append((-_land(api, f), f))
    cand.sort()
    for _, f in cand[:2]:
        api.cmd("offer %s pact" % f); sent[f] = api.t
        api.cmd("say %s Haedong seeks quiet borders and fair trade. A pact serves us both." % f)
    st = api.stock
    partners = [f for f in api.pacts.keys() if f != tg and (api.pacts[f] or {}).get("kind") != "truce"]
    if (api.t // 6) % 32 == 2:
        for f in partners[:2]:
            if st.get("rare", 0) > 400 and st.get("coal", 0) < 2000:
                api.cmd("offer %s trade 60 rare for 80 coal" % f)
                api.count("trade_offer")
    if (api.t // 6) % 16 == 10 and st.get("steel", 0) < 800 and partners:
        i = m.get("steel_i", 0)
        m["steel_i"] = i + 1
        f = partners[i % len(partners)]
        if api.res > 200000:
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
    if (api.t // 6) % 64 == 9:
        acc = set((api.economy or {}).get("access") or [])
        asent = m.setdefault("acc_sent", {})
        for f in partners:
            if f in acc or api.t - asent.get(f, -9999) < 1500: continue
            api.cmd("offer %s access" % f); asent[f] = api.t
            api.count("access_offer")
            break

def _market(api, m):
    if (api.t // 6) % 4 != 2: return
    if not api.met or api.res < 8000: return
    mk = api.market or {}
    st = m["_st"]
    goods = [("coal", 1500, 200), ("steel", 500, 120)]
    if api.res > 300000: goods.append(("oil", 600, 100))
    for g, low, n in goods:
        info = mk.get(g) or {}
        stock = float(info.get("stock", 0) or 0)
        bp = float(info.get("buy_price", 99) or 99)
        if stock < 20 or bp > 16: continue
        if st.get(g, 0) >= low: continue
        k = int(min(n, stock * 0.5))
        if k < 5: continue
        if str(api.cmd("buy %s %d" % (g, k))).startswith("ok"):
            st[g] = st.get(g, 0) + k
            api.count("buy_" + g)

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
            w = 6
        elif fd >= 3:
            w = 3
        else:
            w = 1
        cur = d.get("weight", 1) or 1
        if w != cur:
            api.cmd("depot P%d %d" % (p, w))
    over = False
    for p, d in deps.items():
        c = d.get("capacity", 30) or 30
        if (d.get("load", 0) or 0) > 0.85 * c: over = True
    admin_more = _over(api) > 0.02 and len(deps) < 16
    opening = any((d.get("opens_in", 0) or 0) > 0 for d in deps.values())
    maxd = 22 if api.res > 100000 else 16
    if not (over or admin_more) or opening or len(deps) >= maxd or api.res < 450: return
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
        d = min((p.get("x", 0) - x) ** 2 + (p.get("y0", 0) - y) ** 2 for x, y in pts)
        sc = d * (2.0 if p.get("city") else 1.0)
        if best is None or sc > best[0]: best = (sc, i, d)
    mind = 60 if admin_more else 120
    if best and best[2] > mind:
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

PRIO = {"roads": 9, "crop_rotation": 10, "banking": 10, "steam_power": 10, "railways": 8,
        "iron_working": 7, "pikes_crossbows": 9, "matchlock": 7, "rifling": 8, "machine_guns": 8,
        "assault_rifles": 8, "masonry": 6, "castles": 9, "siege_engines": 6, "gunpowder": 7,
        "steel_guns": 6, "heavy_artillery": 6, "combustion": 6, "tanks": 6, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 4, "stirrup": 3, "dragoons": 3, "grenadiers": 4,
        "field_engineering": 4, "hillmen": 3, "trebuchet": 6, "rocket_artillery": 4,
        "heavy_armour": 4, "composite_armour": 4, "flight": 4, "jet_engines": 3, "rocketry": 3,
        "satellites": 3, "galleys": 3, "sailing": 3, "navigation": 6, "irrigation": 8,
        "public_schooling": 6, "sanitation": 7, "vaccination": 6, "fertiliser": 8,
        "green_revolution": 7, "ballistic_missiles": 3, "antibiotics": 5, "contraception": 2}

LINES = ["logistics", "farming", "medicine", "inf.protection", "conscription", "discipline",
         "industry", "mining", "inf.weapons", "art.protection", "art.weapons", "staffwork", "drill",
         "fieldworks", "refining", "drilling", "eng.protection", "art.mobility", "inf.mobility",
         "cav.weapons", "arm.weapons", "arm.protection", "cav.protection", "eng.weapons", "mil.protection",
         "mil.weapons", "cav.mobility", "eng.mobility", "mil.mobility", "rec.protection", "rec.weapons",
         "rec.mobility"]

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
        for d, tr in tree.items():
            if not tr or tr.get("status") != "open" or d in busy: continue
            need = tr.get("res_now") or (tr.get("cost") or {}).get("res", 99999)
            seep = float(tr.get("seeped", 0) or 0)
            if seep > 0.93: continue
            sc = PRIO.get(d, 2) * (1.0 + 1.5 * seep) / (1.0 + need / 6000.0)
            cands.append((-sc, d, need))
        cands.sort()
        for _, d, need in cands[:4]:
            if api.res - need >= 300 and (net > 0 or api.res - need > 3000):
                if str(api.cmd("research %s" % d)).startswith("ok"):
                    api.count("disc"); busy.add(d); disc_running = True
                    m["_st"]["res"] = m["_st"].get("res", 0) - need
                    break
    if len(busy) >= 2: return
    maxl = 1 if disc_running else 2
    if nlines >= maxl: return
    if api.res < 3000 or net < 5: return
    if not disc_running and api.res < 6000: return
    if _try_line(api, m, busy):
        nlines += 1
        if nlines < maxl and len(busy) < 2 and api.res > 10000:
            _try_line(api, m, busy)

def _refit(api, m):
    if (api.t // 6) % 2 != 1: return
    if api.res < 1200 or not api.old_units: return
    if _draining(api): return
    rf = m.setdefault("rf", {})
    rich = api.res > 12000
    kmax = 120 if api.res > 200000 else (80 if rich else 25)
    k = 0
    st = m["_st"]
    rcm = api.refit_cost or {}
    for u in api.units:
        if k >= kmax: break
        if not u.get("old") or not u.get("can_refit"): continue
        if api.t - rf.get(u["id"], -9999) < 240: continue
        if u["rdy"] < 55: continue
        rc = rcm.get(u["type"]) or {}
        if any(st.get(x, 0) < (rc.get(x, 0) or 0) + 1 for x in ("steel", "oil", "rare")): continue
        if st.get("res", 0) - rc.get("res", 0) < 1000: break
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
    if restless > 25 and cur != "autonomy" and "autonomy" in rules:
        if str(api.cmd("policy rule autonomy")).startswith("ok"): api.count("pol_autonomy")
    elif restless < 5 and cur == "autonomy" and "direct" in rules:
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
    elif api.res > 100000: lim, tries = 70, 25
    elif api.res > 30000: lim, tries = 50, 18
    elif api.res > 15000: lim, tries = 40, 14
    elif api.res > 8000: lim, tries = 24, 8
    else: lim, tries = 4, 1
    border = api.border or {}
    if nw < lim and api.res > 500 and _net(api) > 3:
        n = 0
        for p in (eco.get("provs") or [])[:250]:
            if n >= tries: break
            if ("dev", p["prov"]) in busy or p["prov"] in border: continue
            if p.get("can_dev") and p.get("dev", 0) + 1 <= p.get("room", 0):
                if str(api.cmd("develop P%d" % p["prov"])).startswith("ok"):
                    api.count("develop"); nw += 1; n += 1
    if nw < lim and api.res > 600:
        cand = [d for d in (api.depots or {})] + [p["prov"] for p in (eco.get("provs") or [])[:160]]
        rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
        n = 0
        for pid in cand:
            if n >= tries: break
            if ("infra", pid) in busy or pid in border: continue
            r = rows.get(pid)
            inf = r.get("infra", 0) if r else (api.provs.get(pid, {}).get("infra", 0) or 0)
            if inf >= 3: continue
            if r is not None and not r.get("can_infra"): continue
            if st.get("steel", 0) < 6 * (inf + 1) + 40: continue
            if str(api.cmd("build P%d" % pid)).startswith("ok"):
                api.count("build"); n += 1; busy.add(("infra", pid))
                st["steel"] = st.get("steel", 0) - 6 * (inf + 1)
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
    sched = [14400, 28800, 43200]
    si = m.get("sched_i", 0)
    if si < len(sched) and api.t >= sched[si]:
        if api.call_home("Scheduled review (year %d, age %s): own %d (peak %d), units %d, net %.0f, res %d, steel %d, target %s, defensive %s, threat %s, fmax %s." % (
                api.year, api.age, own, m["peak"], len(api.units), net, int(api.res), int(api.stock.get("steel", 0)), m.get("target"), _defensive(api, m), m.get("_thr"), m.get("fmax"))):
            m["sched_i"] = si + 1
            return
    if api.t - m.get("last_crisis", -99999) < 3000 or m.get("crises", 0) >= 8: return
    why = None
    if m["peak"] > 60 and own < 0.8 * m["peak"]:
        why = "Crisis: provinces %d, down from peak %d. wars %s." % (own, m["peak"], ",".join((api.wars or [])[:6]))
    elif lost_money:
        why = "Crisis: lost a depot holding >20k res."
    elif m.get("neg", 0) >= 240 and api.t > 2000:
        why = "Crisis: net negative 10 days; res %d, units %d." % (int(api.res), len(api.units))
    if why:
        if api.call_home(why + " year %d, target %s" % (api.year, m.get("target"))):
            m["last_crisis"] = api.t; m["crises"] = m.get("crises", 0) + 1
            m["neg"] = 0; m["peak"] = own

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
    for f in (_watch, _target, _diplo, _research, _market, _econ, _disband, _refit, _garrison_recruit, _recruit, _ops, _frost, _assign, _frontcap, _policy, _home):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + f.__name__)
```
