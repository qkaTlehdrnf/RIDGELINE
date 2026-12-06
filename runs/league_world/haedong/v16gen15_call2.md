The stockpile sits idle for four reasons:
- **Recruiting is stopped by the cap.** The limit is own×11, about 869 units, and we have 863.
- **Most land is never developed.** The development step only looks at provinces that are already developed.
- **No infrastructure is built across the realm.**
- **Roads only join the capital to the depots.**

Both research slots are already busy, with irrigation and masonry.

Changes in the new file:
1. **Grow every province.** Build infrastructure level 1 in every own province outside the border, then develop each one up to its room, cities and richest land first. A province whose order is refused is skipped for 10 days.
2. **Build a local road network.** Add up to 8 cheap road stretches a day between neighbouring own provinces. This raises the market bonus and speeds supply.
3. **Recruit more while rich.** Raise the cap to own×15 when res and manpower are plentiful, still keeping the upkeep checks.
4. **Take more free land.** Raise the expand order from 70 to 140 units.

The defensive posture against p26 stays as it is.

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

def _recruit(api, m):
    units = api.units
    n = len(units)
    b = api.budget or {}
    inc = float(b.get("income", 0) or 0)
    upk = float(b.get("upkeep_units", 0) or 0) + float(b.get("upkeep_in_training", 0) or 0)
    own = m.get("own", 0)
    rich = api.res > 20000
    vrich = api.res > 300000
    xrich = api.res > 1000000
    flush = api.res > 4000 and api.mp > 2500
    if n > 40:
        a = m.get("army0") or {}
        tot = max(1, a.get("n", n))
        if a.get("dry", 0) / float(tot) > 0.08 or a.get("spent", 0) / float(tot) > 0.25:
            api.count("recruit_blocked"); return
        lim = 0.6 if not rich else 0.7
        if vrich: lim = 0.85
        if xrich: lim = 1.0
        if _net(api) < 10 and not xrich: lim = 0.45
        if inc > 0 and upk > lim * inc:
            api.count("recruit_blocked_upkeep"); return
        nat = b.get("net_after_training")
        if not xrich and nat is not None and nat < max(5, inc * (0.06 if vrich else 0.12)):
            api.count("recruit_blocked_net"); return
        if _net(api) < 8 and api.res < 2500:
            api.count("recruit_blocked_net"); return
        cap = max(250, own * 16) if rich else max(180, own * 11)
        if flush: cap = max(cap, own * 15)
        hard = 8500 if vrich else 6000
        if vrich: cap = max(cap, own * 20)
        if xrich:
            hard = 12000; cap = max(cap, own * 26)
        if n > cap or n > hard:
            api.count("recruit_blocked_cap"); return
    blk = m.setdefault("blk", {})
    can = set(api.can_raise or [])
    cnt = {}
    for u in units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    land = max(1, n)
    want = []
    if cnt.get("rec", 0) < 6: want.append("rec")
    shares = [("art", 0.14), ("arm", 0.10), ("atg", 0.06), ("cav", 0.06), ("grn", 0.08),
              ("eng", 0.04), ("mtn", 0.05), ("mec", 0.06), ("rkt", 0.05), ("hvt", 0.04)]
    if n > 15:
        for typ, sh in shares:
            if typ in can and cnt.get(typ, 0) < land * sh:
                if typ == "cav" and "arm" in can: continue
                want.append(typ)
    want.append("inf")
    want.append("mil")
    kmax = 12 if xrich else (8 if vrich else (5 if (rich or flush) else 3))
    k = 0
    for typ in want:
        if typ not in can: continue
        if api.t - blk.get(typ, -9999) < 48: continue
        if typ == "mil" and k > 0: break
        while k < kmax and _afford(api, m, typ):
            r = str(api.cmd("recruit %s 1" % typ))
            if not r.startswith("ok"):
                blk[typ] = api.t
                api.count("recruit_refused")
                break
            _spend(m, api.unit_costs.get(typ) or {})
            k += 1
            api.count("recruit_" + typ)
            if typ != "inf": break
        if k >= kmax: break

def _disband(api, m):
    if (api.t // 6) % 4 != 1: return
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
    gwant = min(40, restless * 2)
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
        elif u["type"] in ("inf", "mil") and ngar < gwant:
            api.cmd("garrison %d" % u["id"]); ngar += 1; api.count("garrison")
        elif u["type"] in ("inf", "cav", "mot", "mtn") and api.neutral_border and nex < 140:
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            api.cmd("front %d" % u["id"])
    # pull extra units from the over-stacked front into expansion when neutral land exists
    if api.neutral_border and nex < 140 and (api.t // 6) % 8 == 3:
        cnt = {}
        for u in api.units:
            if u.get("front") and not u.get("expand"):
                cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
        moved = 0
        for u in api.units:
            if moved >= 20 or nex >= 140: break
            if u["type"] != "inf" or not u.get("front") or u.get("expand") or u.get("fighting"): continue
            if u["id"] in ops_ids: continue
            if cnt.get(u["prov"], 0) < 60: continue
            if u["str"] < 80: continue
            api.cmd("expand %d" % u["id"]); nex += 1; moved += 1
            cnt[u["prov"]] -= 1
            api.count("front_to_expand")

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
    pw = api.powers or {}
    if tg and tg in adj:
        if api.t - m.get("last_win", 0) < 3000 or api.t - m.get("tg_since", 0) < 3000:
            if tg in api.pacts and (api.pacts[tg] or {}).get("kind") != "truce":
                land = float((pw.get(tg, {}) or {}).get("land", 0) or 0)
                if land < own:
                    api.cmd("break %s" % tg)
            return
    best = None
    for f, s in adj.items():
        if len(s) < 2 or f == tg and len(adj) > 1: continue
        land = float((pw.get(f, {}) or {}).get("land", 0) or 0)
        if land > own * 1.2: continue
        st = 0.0
        for p in s:
            e = api.enemy.get(p)
            if e: st += float(e.get("str", 0) or 0)
        sc = st / len(s) * (1.0 + land / own)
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
        if pr.get("owner") == "me" or not ids or t - o["start"] > 170 or not _hostile(api, tgt):
            done.append(tgt); continue
        if not o.get("go"):
            if _defensive(api, m):
                done.append(tgt); continue
            bon = [byid[i].get("bonus", 0) for i in ids]
            avg = sum(bon) / max(1, len(bon))
            rdy = sum(byid[i].get("rdy", 0) for i in ids) / max(1, len(ids))
            if t - o["start"] >= 96 or (t - o["start"] >= 36 and avg >= 40) or o.get("empty"):
                if rdy < 55 and not o.get("empty"):
                    api.count("op_abort_rdy"); done.append(tgt); continue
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
    if defn: maxops = 2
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
        if u["str"] < 70 or u["rdy"] < 65 or u.get("fighting"): continue
        byprov.setdefault(u["prov"], []).append(u)
    best = None
    for bp in api.border:
        pr = provs.get(bp)
        if not pr: continue
        for nb in pr.get("nbrs", []):
            tp = provs.get(nb)
            if not tp or tp.get("owner") != "enemy" or nb in m["ops"]: continue
            if not _hostile(api, nb): continue
            if tg and api.owner_name.get(nb) != tg: continue
            e = api.enemy.get(nb)
            dstr = float(e["str"]) if e else 0.0
            if defn and dstr > 0: continue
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
            if att < 2.5 * dstr: continue
            if rd / nn < 72: continue
            p = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.45, rd / nn / 100.0, hv / float(nn), dirs)
            if p < 0.55: continue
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

def _diplo(api, m):
    tg = m.get("target")
    defn = _defensive(api, m)
    for o in api.offers_in:
        k = o.get("kind")
        frm = o.get("frm")
        if k in ("pact", "alliance"):
            if frm == tg and not defn:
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
    sent = m.setdefault("pact_sent", {})
    if defn and (api.t // 6) % 4 == 2:
        for f in list(api.wars or []):
            if f in api.met and api.t - sent.get(f, -999) >= 96:
                api.cmd("offer %s pact" % f); sent[f] = api.t
                api.cmd("say %s Haedong seeks peace. Let our border be quiet; a pact serves us both." % f)
                api.count("peace_offer")
    if (api.t // 6) % 8 != 2: return
    pw = api.powers or {}
    cand = []
    for f in api.met:
        if f == tg: continue
        pa = api.pacts.get(f)
        if pa:
            e = pa.get("ends")
            if e is None or e - api.t > 90: continue
        if api.t - sent.get(f, -999) < 200: continue
        land = (pw.get(f, {}) or {}).get("land", 0) or 0
        cand.append((-land, f))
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

def _depots(api, m):
    deps = api.depots or {}
    if not deps: return
    cap = api.capital
    for p, d in deps.items():
        if d.get("opens_in", 0) > 0: continue
        fd = d.get("foreign_dist")
        if p == cap:
            w = 2000
        elif fd is None:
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
    opening = any((d.get("opens_in", 0) or 0) > 0 for d in deps.values())
    maxd = 14 if api.res > 100000 else 10
    if not over or opening or len(deps) >= maxd or api.res < 450: return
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
    if best and best[2] > 150:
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

def _roadnet(api, m):
    # cheap local road stretches between neighbouring own provinces
    if (api.t // 6) % 4 != 1: return
    if "roads" not in set(api.known or []): return
    if api.res < 2500 or _net(api) < 15: return
    have = set()
    for l in (api.links or []):
        try:
            a, b = int(l[0]), int(l[1])
        except Exception:
            continue
        have.add((min(a, b), max(a, b)))
    tried = m.setdefault("rtried", {})
    border = api.border or {}
    provs = api.provs
    mine = [i for i, p in provs.items() if p.get("owner") == "me" and p.get("supplied")]
    mine.sort(key=lambda i: -((provs[i].get("y", 0) or 0) + (3 if provs[i].get("city") else 0)))
    n = 0
    nmax = 8 if api.res > 5000 else 4
    for a in mine:
        if n >= nmax: break
        for b in provs[a].get("nbrs", []):
            if n >= nmax: break
            pb = provs.get(b)
            if not pb or pb.get("owner") != "me" or not pb.get("supplied"): continue
            key = (min(a, b), max(a, b))
            if key in have: continue
            if a in border and b in border: continue
            ks = "%d:%d" % key
            if api.t - tried.get(ks, -99999) < 2000: continue
            tried[ks] = api.t
            r = str(api.cmd("road P%d P%d" % (a, b)))
            have.add(key)
            if r.startswith("ok"):
                n += 1; api.count("road_local")
            else:
                api.count("road_fail")

def _grow(api, m, busy, nw, lim):
    # infrastructure and development for provinces not yet in the economy list
    if api.res < 1200 or _net(api) < 5: return nw
    provs = api.provs
    border = api.border or {}
    rows = dict((p["prov"], p) for p in ((api.economy or {}).get("provs") or []))
    tried = m.setdefault("gtried", {})
    st = m["_st"]
    mine = [i for i, p in provs.items() if p.get("owner") == "me" and p.get("supplied") and not p.get("harsh")]
    mine.sort(key=lambda i: -((provs[i].get("y", 0) or 0) + (5 if provs[i].get("city") else 0)))
    n = 0
    tries = 10 if api.res > 5000 else 4
    for pid in mine:
        if n >= tries or nw >= lim or api.res < 900: break
        if pid in border: continue
        if api.t - tried.get(pid, -99999) < 240: continue
        r = rows.get(pid)
        inf = r.get("infra", 0) if r else (provs[pid].get("infra", 0) or 0)
        dev = r.get("dev", 0) if r else (provs[pid].get("dev", 0) or 0)
        did = False
        if inf < 1 and ("infra", pid) not in busy and st.get("steel", 0) > 60:
            res = str(api.cmd("build P%d" % pid))
            if res.startswith("ok"):
                api.count("grow_build"); n += 1; nw += 1; did = True
                busy.add(("infra", pid)); st["steel"] = st.get("steel", 0) - 6
            else:
                tried[pid] = api.t
        if ("dev", pid) not in busy and nw < lim and (r is None or (r.get("can_dev") and dev + 1 <= r.get("room", 0))):
            if r is None and dev >= 1: continue
            res = str(api.cmd("develop P%d" % pid))
            if res.startswith("ok"):
                api.count("grow_dev"); n += 1; nw += 1; did = True
                busy.add(("dev", pid))
            else:
                tried[pid] = api.t
        if not did:
            tried[pid] = api.t
    return nw

PRIO = {"roads": 9, "crop_rotation": 9, "banking": 9, "steam_power": 9, "railways": 8,
        "iron_working": 7, "pikes_crossbows": 7, "matchlock": 7, "rifling": 8, "machine_guns": 8,
        "assault_rifles": 8, "masonry": 6, "castles": 5, "siege_engines": 6, "gunpowder": 6,
        "steel_guns": 6, "heavy_artillery": 6, "combustion": 5, "tanks": 5, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 5, "stirrup": 3, "dragoons": 3, "grenadiers": 4,
        "field_engineering": 4, "hillmen": 3, "trebuchet": 4, "rocket_artillery": 4,
        "heavy_armour": 4, "composite_armour": 4, "flight": 3, "jet_engines": 3, "rocketry": 3,
        "satellites": 3, "galleys": 3, "sailing": 2, "navigation": 2, "irrigation": 6,
        "public_schooling": 5, "sanitation": 5, "vaccination": 4, "fertiliser": 6,
        "green_revolution": 6, "ballistic_missiles": 2}

LINES = ["logistics", "farming", "medicine", "industry", "mining", "conscription", "inf.weapons",
         "inf.protection", "discipline", "art.weapons", "staffwork", "drill", "fieldworks",
         "refining", "drilling", "art.protection", "art.mobility", "inf.mobility",
         "arm.weapons", "arm.protection"]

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
    busy = set(r[0] for r in api.research)
    nlines = sum(1 for r in api.research if "." in r[0] or r[0] in LINES)
    if api.res > 30000 and nlines == 0 and _net(api) > 20:
        _try_line(api, m, busy)
        if len(busy) >= 2: return
    tree = api.tree or {}
    net = _net(api)
    cands = []
    for d, tr in tree.items():
        if not tr or tr.get("status") != "open" or d in busy: continue
        if tr.get("age") == "space" and d not in ("rocketry", "satellites", "composite_armour", "guided_weapons", "ballistic_missiles"): continue
        need = tr.get("res_now") or (tr.get("cost") or {}).get("res", 99999)
        seep = float(tr.get("seeped", 0) or 0)
        if seep > 0.9: continue
        sc = PRIO.get(d, 2) / (1.0 + need / 2000.0)
        cands.append((-sc, d, need))
    cands.sort()
    for _, d, need in cands[:4]:
        if len(busy) >= 2: return
        if api.res - need >= 400 and (net > 0 or api.res - need > 3000):
            if str(api.cmd("research %s" % d)).startswith("ok"):
                api.count("disc"); busy.add(d)
    if len(busy) >= 2 or api.res < 800 or net < 5: return
    _try_line(api, m, busy)

def _refit(api, m):
    if api.res < 900 or not api.old_units: return
    if _draining(api): return
    rf = m.setdefault("rf", {})
    kmax = 150
    k = 0
    st = m["_st"]
    rcm = api.refit_cost or {}
    for u in api.units:
        if k >= kmax: break
        if not u.get("old") or not u.get("can_refit"): continue
        if api.t - rf.get(u["id"], -9999) < 48: continue
        if u["rdy"] < 50 or u.get("fighting"): continue
        rc = rcm.get(u["type"]) or {}
        if any(st.get(x, 0) < (rc.get(x, 0) or 0) + 1 for x in ("steel", "oil", "rare")): continue
        if st.get("res", 0) - rc.get("res", 0) < 800: break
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

def _coal(api, m):
    if (api.t // 6) % 8 != 4: return
    if api.res < 3500 or not api.met: return
    if m["_st"].get("coal", 0) > 150: return
    mk = (api.market or {}).get("coal") or {}
    if (mk.get("stock", 0) or 0) < 20: return
    bp = mk.get("buy_price", 99) or 99
    if bp > 14: return
    n = int(min(60, mk.get("stock", 0) * 0.5))
    if n >= 10 and str(api.cmd("buy coal %d" % n)).startswith("ok"):
        api.count("buy_coal")

def _econ(api, m):
    try:
        _roadnet(api, m)
    except Exception:
        api.count("err_roadnet")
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
    if api.res > 300000: lim, tries = 50, 15
    elif api.res > 100000: lim, tries = 30, 8
    elif api.res > 30000: lim, tries = 20, 6
    elif api.res > 4000: lim, tries = 18, 6
    elif api.res > 2500: lim, tries = 12, 4
    else: lim, tries = 4, 1
    border = api.border or {}
    if nw < lim and api.res > 500 and _net(api) > 3:
        n = 0
        for p in (eco.get("provs") or [])[:80]:
            if n >= tries: break
            if ("dev", p["prov"]) in busy or p["prov"] in border: continue
            if p.get("can_dev") and p.get("dev", 0) + 1 <= p.get("room", 0):
                if str(api.cmd("develop P%d" % p["prov"])).startswith("ok"):
                    api.count("develop"); nw += 1; n += 1; busy.add(("dev", p["prov"]))
    if nw < lim and api.res > 600:
        cand = [d for d in (api.depots or {})] + [p["prov"] for p in (eco.get("provs") or [])[:40]]
        rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
        n = 0
        for pid in cand:
            if n >= tries or nw >= lim: break
            if ("infra", pid) in busy or pid in border: continue
            r = rows.get(pid)
            inf = r.get("infra", 0) if r else (api.provs.get(pid, {}).get("infra", 0) or 0)
            if inf >= 3: continue
            if r is not None and not r.get("can_infra"): continue
            if st.get("steel", 0) < 6 * (inf + 1) + 40: continue
            if str(api.cmd("build P%d" % pid)).startswith("ok"):
                api.count("build"); n += 1; nw += 1; busy.add(("infra", pid))
                st["steel"] = st.get("steel", 0) - 6 * (inf + 1)
    if nw < lim:
        try:
            nw = _grow(api, m, busy, nw, lim)
        except Exception:
            api.count("err_grow")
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
    if api.t - m.get("last_crisis", -99999) < 3000 or m.get("crises", 0) >= 8: return
    why = None
    if m["peak"] > 60 and own < 0.75 * m["peak"]:
        why = "Crisis: provinces %d, down from peak %d. wars %s." % (own, m["peak"], ",".join((api.wars or [])[:6]))
    elif lost_money:
        why = "Crisis: lost a depot holding >20k res."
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
    for f in (_watch, _target, _diplo, _research, _disband, _refit, _coal, _econ, _recruit, _ops, _assign, _policy, _home):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + f.__name__)
```