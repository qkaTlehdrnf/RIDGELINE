The surplus has three causes. Almost every remaining upgrade line needs coal or rubber, and we hold 1 and 8, so no lines can start. Development needs coal. The upkeep limit blocks recruiting. Changes in this file:
(1) Upgrade lines now come from api.tech, ordered by priority, with lines for kinds we cannot raise skipped. The file buys coal and rubber on the market and offers res for them to pact partners that have deposits.
(2) Infrastructure is built across all inland provinces we own; this needs only res and steel.
(3) Steel sales stop above 3500 instead of 2500.
(4) The upkeep limit loosens when we hold a lot of res.
(5) Prepared attacks need a 2.3x strength ratio instead of 3x, and the file does not attack frozen provinces.
(6) The front order is capped at 280 units per border province, so stacks like P1156 (550 units, no supplies) stop starving.
(7) Service switches to light while manpower is plentiful.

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

def _late(api):
    return api.t >= 36000 and api.res > 300000 and len(api.units) >= 3000

def _front_ok(api, f):
    fr = (api.fronts or {}).get(f) or {}
    mine = float(fr.get("str", 0) or 0)
    seen = float(fr.get("seen_str", 0) or 0)
    return mine > 0 and mine >= 1.4 * seen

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
    mid = api.res > 4000
    vrich = api.res > 300000
    xrich = api.res > 1000000
    net = _net(api)
    if n > 40:
        a = m.get("army0") or {}
        tot = max(1, a.get("n", n))
        if a.get("dry", 0) / float(tot) > 0.08 or a.get("spent", 0) / float(tot) > 0.25:
            api.count("recruit_blocked"); return
        lim = 0.55
        if api.res > 10000: lim = 0.68
        if rich: lim = 0.75
        if vrich: lim = 0.85
        if xrich: lim = 1.0
        if net < 10 and not xrich: lim = 0.45
        if inc > 0 and upk > lim * inc:
            api.count("recruit_blocked_upkeep"); return
        nat = b.get("net_after_training")
        nfloor = inc * (0.06 if vrich else (0.10 if api.res > 10000 else 0.15))
        if not xrich and nat is not None and nat < max(5, nfloor):
            api.count("recruit_blocked_net"); return
        if net < 8 and api.res < 2500:
            api.count("recruit_blocked_net"); return
        if rich:
            cap = max(250, own * 15)
        elif mid:
            cap = max(180, own * 13)
        else:
            cap = max(180, own * 10)
        if net > 80: cap = max(cap, own * 14)
        if net > 200: cap = max(cap, own * 16)
        if net > 150 and api.res > 12000: cap = max(cap, own * 18)
        hard = 8500 if vrich else 6000
        if vrich: cap = max(cap, own * 20)
        if xrich:
            hard = 14000; cap = max(cap, own * 32)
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
    shares = [("art", 0.24), ("arm", 0.10), ("atg", 0.06), ("cav", 0.05), ("grn", 0.08),
              ("eng", 0.04), ("mtn", 0.05), ("mec", 0.06), ("rkt", 0.05), ("hvt", 0.04)]
    if n > 15:
        for typ, sh in shares:
            if typ in can and cnt.get(typ, 0) < land * sh:
                if typ == "cav" and "arm" in can: continue
                want.append(typ)
    want.append("inf")
    want.append("mil")
    kmax = 12 if xrich else (8 if vrich else (8 if (rich or mid or net > 150) else 4))
    if api.res > 12000 and net > 100: kmax = max(kmax, 10)
    k = 0
    for typ in want:
        if typ not in can: continue
        if api.t - blk.get(typ, -9999) < 48: continue
        if typ == "mil" and k > 0: break
        per = 3 if typ == "art" else 1
        j = 0
        while k < kmax and _afford(api, m, typ):
            r = str(api.cmd("recruit %s 1" % typ))
            if not r.startswith("ok"):
                blk[typ] = api.t
                api.count("recruit_refused")
                break
            _spend(m, api.unit_costs.get(typ) or {})
            k += 1; j += 1
            api.count("recruit_" + typ)
            if typ != "inf" and j >= per: break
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
        elif u["type"] in ("inf", "cav", "mot", "mtn") and api.neutral_border and nex < 70:
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            api.cmd("front %d" % u["id"])

def _frontmax(api, m):
    if (api.t // 6) % 8 != 4: return
    want = 280
    if m.get("fmax") == want and api.t - m.get("fmax_t", 0) < 2400: return
    for u in api.units:
        if u.get("dom", 0) == 0 and u.get("front") and not u.get("expand"):
            r = str(api.cmd("front %d max%d" % (u["id"], want)))
            if r.startswith("ok"):
                m["fmax"] = want; m["fmax_t"] = api.t
                api.count("front_max")
            return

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
    late = _late(api)
    if tg and tg in adj:
        if api.t - m.get("last_win", 0) < 3000 or api.t - m.get("tg_since", 0) < 3000:
            if tg in api.pacts and (api.pacts[tg] or {}).get("kind") != "truce":
                land = float((pw.get(tg, {}) or {}).get("land", 0) or 0)
                if land < own or (late and _front_ok(api, tg)):
                    api.cmd("break %s" % tg)
            return
    best = None
    for f, s in adj.items():
        if len(s) < 2 or f == tg and len(adj) > 1: continue
        land = float((pw.get(f, {}) or {}).get("land", 0) or 0)
        big = False
        if land > own * 1.0:
            if not late or not _front_ok(api, f): continue
            big = True
        st = 0.0
        for p in s:
            e = api.enemy.get(p)
            if e: st += float(e.get("str", 0) or 0)
        sc = st / len(s) * (1.0 + min(land, own * 3) / own)
        if big: sc = sc * 1.5 + 1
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
            if t - o["start"] >= 96 or (t - o["start"] >= 42 and avg >= 45) or o.get("empty"):
                if rdy < 60 and not o.get("empty"):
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
    if tg and api.res > 300000 and len(api.units) > 2000: maxops = 12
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
            if tp.get("cold"): continue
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
            if att < 2.3 * dstr: continue
            if rd / nn < 70: continue
            p = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.5, rd / nn / 100.0, hv / float(nn), dirs)
            if p < 0.6: continue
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
        if api.stock.get("coal", 0) < 300: val["coal"] = 12
        if api.stock.get("rubber", 0) < 200: val["rubber"] = 12
        if api.stock.get("rare", 0) > 2000: val["rare"] = 1.5
        if api.res > 100000: val["res"] = 0.4
        elif api.res > 15000: val["res"] = 0.7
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
    pw = api.powers or {}
    st = api.stock
    partners = [f for f in api.pacts.keys() if f != tg and (api.pacts[f] or {}).get("kind") != "truce"]
    # scarce coal / rubber: offer res and rare to partners holding deposits
    if (api.t // 6) % 8 == 6 and partners and api.res > 3000:
        for g, low in (("coal", 300), ("rubber", 200)):
            if st.get(g, 0) >= low: continue
            have = [f for f in partners if float(((pw.get(f, {}) or {}).get("deposits") or {}).get(g, 0) or 0) > 0]
            pool = have or partners
            i = m.get("gi_" + g, 0); m["gi_" + g] = i + 1
            f = pool[i % len(pool)]
            if api.res > 8000:
                api.cmd("offer %s trade 400 res for 30 %s" % (f, g))
            else:
                api.cmd("offer %s trade 200 res for 15 %s" % (f, g))
            if st.get("rare", 0) > 1500:
                api.cmd("offer %s trade 120 rare for 30 %s" % (f, g))
            api.count("offer_" + g)
    if (api.t // 6) % 8 != 2: return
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

def _sell(api, m):
    if (api.t // 6) % 4 != 0: return
    if not api.met: return
    age = str(api.age or "")
    if age not in ("ancient", "medieval"): return
    keep = 1300 if age == "ancient" else 3500
    st = m["_st"]
    have = st.get("steel", 0)
    if have <= keep + 50: return
    info = (api.market or {}).get("steel") or {}
    sp = float(info.get("sell_price", 0) or 0)
    floor = 2.5 if have > keep + 1000 else 3.5
    if sp < floor: return
    n = int(min(300, have - keep))
    if n < 20: return
    r = str(api.cmd("sell steel %d" % n))
    if r.startswith("ok"):
        st["steel"] = have - n
        api.count("sell_steel", n)
    else:
        api.count("sell_fail")

def _market(api, m):
    if (api.t // 6) % 2 != 0: return
    if not api.met or api.res < 2500: return
    mk = api.market or {}
    st = m["_st"]
    goods = [("coal", 400, 120, 22), ("rubber", 250, 80, 22)]
    if api.res > 15000: goods.append(("steel", 500, 120, 16))
    if api.res > 300000: goods.append(("oil", 600, 100, 16))
    for g, low, n, pmax in goods:
        info = mk.get(g) or {}
        stock = float(info.get("stock", 0) or 0)
        bp = float(info.get("buy_price", 99) or 99)
        if stock < 3 or bp > pmax: continue
        if st.get(g, 0) >= low: continue
        k = int(min(n, stock * 0.6, (api.res - 2000) / max(1.0, bp * 1.3)))
        if k < 2: continue
        if str(api.cmd("buy %s %d" % (g, k))).startswith("ok"):
            st[g] = st.get(g, 0) + k
            st["res"] = st.get("res", 0) - k * bp
            api.count("buy_" + g, k)

def _depots(api, m):
    deps = api.depots or {}
    if not deps: return
    cap = api.capital
    for p, d in deps.items():
        if d.get("opens_in", 0) > 0: continue
        fd = d.get("foreign_dist")
        if p == cap:
            w = 30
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
    opening = any((d.get("opens_in", 0) or 0) > 0 for d in deps.values())
    maxd = 14 if api.res > 100000 else (12 if api.res > 15000 else 10)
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

def _infra(api, m):
    # broad infrastructure on inland land: needs only res + steel
    if (api.t // 6) % 4 != 1: return
    if api.res < 3000 or _net(api) < 20: return
    st = m["_st"]
    eco = api.economy or {}
    works = eco.get("works") or []
    if len(works) >= 40: return
    busy = set(w[1] for w in works if w and w[0] == "infra")
    bad = m.setdefault("infra_bad", {})
    border = api.border or {}
    rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
    n = 0; tries = 0
    nmax = 16 if api.res > 15000 else 8
    for pid, pr in api.provs.items():
        if n >= nmax or tries >= 30: break
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        if pid in busy or pid in border: continue
        if api.t - bad.get(pid, -99999) < 1500: continue
        r = rows.get(pid)
        inf = (r.get("infra", 0) if r else pr.get("infra", 0)) or 0
        if r is not None and not r.get("can_infra"):
            bad[pid] = api.t; continue
        if st.get("steel", 0) < 6 * (inf + 1) + 400: break
        if st.get("res", 0) < 30 * (inf + 1) + 2500: break
        tries += 1
        res = str(api.cmd("build P%d" % pid))
        if res.startswith("ok"):
            n += 1; api.count("build")
            st["steel"] = st.get("steel", 0) - 6 * (inf + 1)
            st["res"] = st.get("res", 0) - 30 * (inf + 1)
        else:
            bad[pid] = api.t
    if len(bad) > 4000:
        m["infra_bad"] = dict((a, b) for a, b in bad.items() if api.t - b < 1500)

LPRIO = {"logistics": 10, "farming": 10, "medicine": 8, "discipline": 8, "drill": 7,
         "inf.weapons": 9, "inf.protection": 8, "art.weapons": 9, "art.protection": 7,
         "staffwork": 7, "fieldworks": 6, "industry": 7, "conscription": 4, "mining": 5,
         "refining": 3, "drilling": 3, "inf.mobility": 5, "art.mobility": 5,
         "eng.weapons": 4, "eng.protection": 4, "cav.weapons": 4, "cav.protection": 4,
         "mil.weapons": 4, "mil.protection": 5, "arm.weapons": 8, "arm.protection": 8,
         "grn.weapons": 6, "grn.protection": 5, "atg.weapons": 6, "mtn.weapons": 5,
         "rkt.weapons": 6, "mec.weapons": 6, "hvt.weapons": 6, "cav.mobility": 3,
         "eng.mobility": 2, "mil.mobility": 2, "rec.weapons": 1, "rec.protection": 1,
         "rec.mobility": 1}

def _lines_order(api):
    can = set(api.can_raise or [])
    out = []
    for line, tc in (api.tech or {}).items():
        if not tc or tc.get("status") != "open": continue
        if "." in line:
            kind = line.split(".")[0]
            if kind not in can: continue
            if kind in ("shp", "sub", "cvn") : pr = 1
            else: pr = LPRIO.get(line, 3)
        else:
            pr = LPRIO.get(line, 3)
        out.append((-pr, line))
    out.sort()
    return [l for _, l in out]

def _try_line(api, m, busy):
    for line in _lines_order(api):
        if line in busy: continue
        tc = api.tech.get(line) or {}
        cost = tc.get("cost") or {}
        ok = True
        for k, v in cost.items():
            have = m["_st"].get("res", 0) - 600 if k == "res" else m["_st"].get(k, 0)
            if have < v:
                ok = False
                if k in ("coal", "rubber"):
                    m["need_" + k] = api.t
        if ok and str(api.cmd("research %s" % line)).startswith("ok"):
            for k, v in cost.items():
                m["_st"][k] = m["_st"].get(k, 0) - v
            api.count("research_line"); busy.add(line); return True
    return False

PRIO = {"roads": 9, "crop_rotation": 10, "banking": 10, "steam_power": 10, "railways": 8,
        "iron_working": 7, "pikes_crossbows": 12, "matchlock": 7, "rifling": 8, "machine_guns": 8,
        "assault_rifles": 8, "masonry": 6, "castles": 10, "siege_engines": 6, "gunpowder": 9,
        "steel_guns": 6, "heavy_artillery": 6, "combustion": 6, "tanks": 6, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 4, "stirrup": 3, "dragoons": 3, "grenadiers": 4,
        "field_engineering": 4, "hillmen": 4, "trebuchet": 8, "rocket_artillery": 4,
        "heavy_armour": 4, "composite_armour": 4, "flight": 4, "jet_engines": 3, "rocketry": 3,
        "satellites": 3, "galleys": 3, "sailing": 3, "navigation": 6, "irrigation": 8,
        "public_schooling": 6, "sanitation": 7, "vaccination": 6, "fertiliser": 8,
        "green_revolution": 7, "ballistic_missiles": 3, "antibiotics": 5, "contraception": 2}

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
    if len(busy) >= 2 or nlines >= 1: return
    if api.res < 1500 or net < 5: return
    if not disc_running and api.res < 8000: return
    if not _try_line(api, m, busy):
        api.count("line_none")

def _refit(api, m):
    if (api.t // 6) % 2 != 1: return
    if api.res < 900 or not api.old_units: return
    if _draining(api): return
    rf = m.setdefault("rf", {})
    rich = api.res > 20000
    kmax = 150 if api.res > 200000 else (120 if api.res > 10000 else (60 if api.res > 2500 else 30))
    k = 0
    st = m["_st"]
    rcm = api.refit_cost or {}
    for u in api.units:
        if k >= kmax: break
        if not u.get("old") or not u.get("can_refit"): continue
        if api.t - rf.get(u["id"], -9999) < 120: continue
        if u["rdy"] < 50: continue
        rc = rcm.get(u["type"]) or {}
        if any(st.get(x, 0) < (rc.get(x, 0) or 0) + 1 for x in ("steel", "oil", "rare")): continue
        if st.get("res", 0) - rc.get("res", 0) < 700: break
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
    sv = pol.get("service")
    svc = cc.get("service") or []
    if sv == "standard" and api.mp > 6000 and "light" in svc and not _defensive(api, m):
        if str(api.cmd("policy service light")).startswith("ok"): api.count("pol_light")
    elif sv == "light" and (api.mp < 2000 or _defensive(api, m)) and "standard" in svc:
        if str(api.cmd("policy service standard")).startswith("ok"): api.count("pol_standard")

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
    if api.res > 300000: lim, tries = 120, 40
    elif api.res > 100000: lim, tries = 60, 20
    elif api.res > 30000: lim, tries = 25, 8
    elif api.res > 10000: lim, tries = 14, 5
    else: lim, tries = 4, 1
    border = api.border or {}
    if nw < lim and api.res > 500 and _net(api) > 3:
        n = 0
        for p in (eco.get("provs") or [])[:150]:
            if n >= tries: break
            if ("dev", p["prov"]) in busy or p["prov"] in border: continue
            if p.get("can_dev") and p.get("dev", 0) + 1 <= p.get("room", 0):
                if str(api.cmd("develop P%d" % p["prov"])).startswith("ok"):
                    api.count("develop"); nw += 1; n += 1
            elif not p.get("can_dev") and p.get("dev", 0) + 1 <= p.get("room", 0):
                dc = p.get("dev_cost") or {}
                if dc.get("coal", 0) > st.get("coal", 0):
                    m["need_coal"] = api.t
    if nw < lim and api.res > 600:
        cand = [d for d in (api.depots or {})] + [p["prov"] for p in (eco.get("provs") or [])[:80]]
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
        if api.call_home("Scheduled review (year %d, age %s): own %d (peak %d), units %d, net %.0f, res %d, steel %d, target %s, defensive %s." % (
                api.year, api.age, own, m["peak"], len(api.units), net, int(api.res), int(api.stock.get("steel", 0)), m.get("target"), _defensive(api, m))):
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
    for f in (_watch, _target, _diplo, _market, _research, _sell, _econ, _infra, _disband, _refit,
              _recruit, _ops, _assign, _frontmax, _policy, _home):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + f.__name__)
```
