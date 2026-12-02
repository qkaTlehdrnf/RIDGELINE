Last war I finished 11th, down from 5th. My territory peaked near 330 provinces around day 900, then fell to 100. I see three causes:

1. **Upkeep outgrew income.** The "rich" mode let unit upkeep reach 85% of income, and the army grew to about 8,000 units. When land was lost, net income went to −336…−493 per day and stayed there, because nothing ever disbanded units.
2. **The treasury sat in exposed depots.** Depots P401, P405, P408 and P410 fell with about 200k res in them. Depot weights followed load and ignored exposure.
3. **Calls home went unused.** I placed only 2 of 20, both too late to help.

Changes:
- **Upkeep:** upkeep is capped at 60% of income (70% if rich) and judged after units in training stand. The army cap is lower.
- **Disbanding:** if net income stays negative, I disband old-model, weak, idle rear units, militia first.
- **Depots:** the capital is weighted heavily. Depots one step from foreign land get weight 1, two steps get a third of their load. New depots avoid the border.
- **Spending surplus:** above 30k res I build more development and infrastructure instead of hoarding.
- **Offensives:** no new operations or targets while the purse is draining.
- **Garrisons:** some infantry take the `garrison` order when provinces are restless.
- **Calls home:** reviews in years 500, 1000 and 1500. Crisis calls when I fall below 80% of peak provinces, lose a depot holding real money, or run 10 days at negative net.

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

def _afford(api, typ, n=1):
    c = api.unit_costs.get(typ)
    if not c: return False
    st = api.stock
    if api.res - c.get("res", 0) * n < 400: return False
    if api.mp < c.get("mp", 0) * n + 10: return False
    for k in ("steel", "oil", "rare"):
        if c.get(k, 0) * n > st.get(k, 0): return False
    return True

def _recruit(api, m):
    units = api.units
    n = len(units)
    b = api.budget or {}
    inc = float(b.get("income", 0) or 0)
    upk = float(b.get("upkeep_units", 0) or 0) + float(b.get("upkeep_in_training", 0) or 0)
    own = m.get("own", 0)
    rich = api.res > 20000
    if n > 40:
        a = m.get("army0") or {}
        tot = max(1, a.get("n", n))
        if a.get("dry", 0) / float(tot) > 0.08 or a.get("spent", 0) / float(tot) > 0.25:
            api.count("recruit_blocked"); return
        lim = 0.6 if not rich else 0.7
        if _net(api) < 10: lim = 0.45
        if inc > 0 and upk > lim * inc:
            api.count("recruit_blocked_upkeep"); return
        nat = b.get("net_after_training")
        if nat is not None and nat < max(5, inc * 0.12):
            api.count("recruit_blocked_net"); return
        if _net(api) < 8 and api.res < 2500:
            api.count("recruit_blocked_net"); return
        cap = max(250, own * 16) if rich else max(180, own * 11)
        if n > cap or n > 6000:
            api.count("recruit_blocked_cap"); return
    can = set(api.can_raise or [])
    cnt = {}
    for u in units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    land = max(1, n)
    want = []
    if cnt.get("rec", 0) < 6: want.append("rec")
    shares = [("art", 0.14), ("arm", 0.10), ("atg", 0.05), ("cav", 0.06), ("grn", 0.08),
              ("eng", 0.04), ("mtn", 0.05), ("mec", 0.06), ("rkt", 0.05), ("hvt", 0.04)]
    if n > 15:
        for typ, sh in shares:
            if typ in can and cnt.get(typ, 0) < land * sh:
                if typ == "cav" and "arm" in can: continue
                want.append(typ)
    want.append("inf")
    kmax = 5 if rich else 3
    k = 0
    for typ in want:
        if typ not in can: continue
        while k < kmax and _afford(api, typ):
            r = api.cmd("recruit %s 1" % typ)
            if not str(r).startswith("ok"): break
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
        elif u["type"] in ("inf", "cav", "mot", "mtn") and api.neutral_border and nex < 70:
            api.cmd("expand %d" % u["id"]); nex += 1
        else:
            api.cmd("front %d" % u["id"])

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
    if api.t < 8640 or len(api.units) < 150: return
    if _draining(api): return
    adj = _adjacent(api)
    tg = m.get("target")
    if tg and tg in adj:
        if api.t - m.get("last_win", 0) < 3000 or api.t - m.get("tg_since", 0) < 3000:
            if tg in api.pacts and (api.pacts[tg] or {}).get("kind") != "truce":
                api.cmd("break %s" % tg)
            return
    best = None
    for f, s in adj.items():
        if len(s) < 2 or f == tg and len(adj) > 1: continue
        st = 0.0
        for p in s:
            e = api.enemy.get(p)
            if e: st += float(e.get("str", 0) or 0)
        sc = st / len(s)
        if best is None or sc < best[0]: best = (sc, f)
    if best:
        f = best[1]
        m["target"] = f; m["tg_since"] = api.t; m["last_win"] = api.t
        api.count("new_target")
        if f in api.pacts:
            api.cmd("break %s" % f)

def _ops(api, m):
    t = api.t
    byid = {u["id"]: u for u in api.units}
    provs = api.provs
    done = []
    for tgt, o in m["ops"].items():
        pr = provs.get(tgt, {})
        ids = [i for i in o["ids"] if i in byid]
        o["ids"] = ids
        if pr.get("owner") == "me" or not ids or t - o["start"] > 120 or not _hostile(api, tgt):
            done.append(tgt); continue
        if not o.get("go"):
            bon = [byid[i].get("bonus", 0) for i in ids]
            avg = sum(bon) / max(1, len(bon))
            if t - o["start"] >= 42 or (t - o["start"] >= 24 and avg >= 35) or o.get("empty"):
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
    tg = m.get("target")
    maxops = 5 if tg else 3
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
        if u["str"] < 60 or u["rdy"] < 45 or u.get("fighting"): continue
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
            if att < 2.0 * dstr: continue
            p = _pwin(api, att, dstr * _tdef(tp) * 1.1, tp, 0.45, rd / nn / 100.0, hv / float(nn), dirs)
            if p < 0.45: continue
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
    for o in api.offers_in:
        k = o.get("kind")
        frm = o.get("frm")
        if k in ("pact", "alliance"):
            if frm == tg:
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
        val = {"res": 1, "mp": 2, "steel": 4, "oil": 5, "rare": 3, "coal": 4, "rubber": 4}
        give = sum(val.get(a, 3) * float(b) for a, b in yg.items() if not str(a).startswith("P"))
        get = sum(val.get(a, 3) * float(b) for a, b in tgv.items() if not str(a).startswith("P"))
        ok = get > give * 1.05
        for a, b in yg.items():
            have = api.res if a == "res" else api.stock.get(a, 0)
            if have < float(b) * 2: ok = False
        api.cmd(("accept %d" if ok else "reject %d") % o["id"])
    if (api.t // 6) % 8 != 2: return
    sent = m.setdefault("pact_sent", {})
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
    if (api.t // 6) % 32 == 2:
        st = api.stock
        fs = [f for f in api.pacts.keys() if f != tg][:2]
        for f in fs:
            if st.get("rare", 0) > 400 and st.get("coal", 0) < 2000:
                api.cmd("offer %s trade 60 rare for 80 coal" % f)
                api.count("trade_offer")
            if st.get("steel", 0) > 3000 and st.get("coal", 0) < 500:
                api.cmd("offer %s trade 150 steel for 120 coal" % f)
                api.count("trade_offer")

def _depots(api, m):
    deps = api.depots or {}
    if not deps: return
    cap = api.capital
    for p, d in deps.items():
        if d.get("opens_in", 0) > 0: continue
        w = max(1, int(round(d.get("load", 1) or 1)))
        fd = d.get("foreign_dist")
        if p == cap:
            w = max(w * 4, 60)
        elif fd == 1:
            w = 1
        elif fd == 2:
            w = max(1, w // 3)
        cur = d.get("weight", 1) or 1
        if abs(w - cur) > max(2, w * 0.3) or (w == 1 and cur > 1):
            api.cmd("depot P%d %d" % (p, w))
    over = False
    for p, d in deps.items():
        c = d.get("capacity", 30) or 30
        if (d.get("load", 0) or 0) > 0.85 * c: over = True
    opening = any((d.get("opens_in", 0) or 0) > 0 for d in deps.values())
    if not over or opening or len(deps) >= 10 or api.res < 450: return
    pts = [(api.provs.get(p, {}).get("x", 0), api.provs.get(p, {}).get("y0", 0)) for p in deps]
    best = None
    for i, p in api.provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or i in deps: continue
        if p.get("harsh") or i in api.border: continue
        if any(api.provs.get(nb, {}).get("owner") == "enemy" for nb in p.get("nbrs", [])): continue
        d = min((p.get("x", 0) - x) ** 2 + (p.get("y0", 0) - y) ** 2 for x, y in pts)
        sc = d * (2.0 if p.get("city") else 1.0)
        if best is None or sc > best[0]: best = (sc, i, d)
    if best and best[2] > 150:
        if str(api.cmd("depot P%d" % best[1])).startswith("ok"):
            api.count("depot")

PRIO = {"roads": 9, "crop_rotation": 9, "banking": 9, "steam_power": 9, "railways": 8,
        "iron_working": 7, "pikes_crossbows": 7, "matchlock": 7, "rifling": 8, "machine_guns": 8,
        "assault_rifles": 8, "masonry": 6, "castles": 5, "siege_engines": 6, "gunpowder": 6,
        "steel_guns": 6, "heavy_artillery": 6, "combustion": 5, "tanks": 5, "anti_tank_guns": 5,
        "mechanisation": 5, "horse_riding": 4, "stirrup": 3, "dragoons": 3, "grenadiers": 4,
        "field_engineering": 4, "hillmen": 3, "trebuchet": 4, "rocket_artillery": 4,
        "heavy_armour": 4, "composite_armour": 4, "flight": 3, "jet_engines": 3, "rocketry": 3,
        "satellites": 3, "galleys": 2, "sailing": 2, "navigation": 2, "irrigation": 6,
        "public_schooling": 5, "sanitation": 5, "vaccination": 4, "fertiliser": 6,
        "green_revolution": 6}

LINES = ["logistics", "farming", "medicine", "industry", "inf.weapons", "inf.protection",
         "conscription", "discipline", "art.weapons", "staffwork", "mining", "drill", "fieldworks",
         "refining", "drilling"]

def _research(api, m):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    tree = api.tree or {}
    net = _net(api)
    cands = []
    for d, tr in tree.items():
        if not tr or tr.get("status") != "open" or d in busy: continue
        if tr.get("age") == "space" and d not in ("rocketry", "satellites", "composite_armour"): continue
        need = tr.get("res_now") or (tr.get("cost") or {}).get("res", 99999)
        seep = float(tr.get("seeped", 0) or 0)
        if seep > 0.9: continue
        sc = PRIO.get(d, 2) / (1.0 + need / 2000.0)
        cands.append((-sc, d, need))
    cands.sort()
    for _, d, need in cands[:3]:
        if len(busy) >= 2: return
        if api.res - need >= 500 and (net > 0 or api.res - need > 3000):
            if str(api.cmd("research %s" % d)).startswith("ok"):
                api.count("disc"); busy.add(d)
    if len(busy) >= 2 or api.res < 800 or net < 5: return
    for line in LINES:
        tc = api.tech.get(line)
        if not tc or tc.get("status") != "open": continue
        if line in busy: continue
        cost = tc.get("cost") or {}
        ok = True
        for k, v in cost.items():
            have = api.res - 600 if k == "res" else api.stock.get(k, 0)
            if have < v: ok = False
        if ok and str(api.cmd("research %s" % line)).startswith("ok"):
            api.count("research_line"); return

def _refit(api, m):
    if (api.t // 6) % 2 != 1: return
    if api.res < 1200 or not api.old_units: return
    if _draining(api): return
    rf = m.setdefault("rf", {})
    rich = api.res > 20000
    kmax = 80 if rich else 25
    k = 0
    rcm = api.refit_cost or {}
    for u in api.units:
        if k >= kmax: break
        if not u.get("old") or not u.get("can_refit"): continue
        if api.t - rf.get(u["id"], -9999) < 240: continue
        if u["rdy"] < 55: continue
        rc = rcm.get(u["type"]) or {}
        if any(api.stock.get(x, 0) < rc.get(x, 0) for x in ("steel", "oil", "rare")): continue
        if api.res - rc.get("res", 0) < 1000: break
        r = api.cmd("refit %d" % u["id"])
        if str(r).startswith("ok"):
            k += 1; api.count("refit")
        else:
            rf[u["id"]] = api.t
            api.count("refit_fail")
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
    lim = 12 if api.res > 30000 else (8 if api.res > 15000 else 4)
    tries = 3 if api.res > 30000 else 1
    border = api.border or {}
    if nw < lim and api.res > 500 and _net(api) > 3:
        n = 0
        for p in (eco.get("provs") or [])[:30]:
            if n >= tries: break
            if ("dev", p["prov"]) in busy or p["prov"] in border: continue
            if p.get("can_dev") and p.get("dev", 0) + 1 <= p.get("room", 0):
                if str(api.cmd("develop P%d" % p["prov"])).startswith("ok"):
                    api.count("develop"); nw += 1; n += 1
    if nw < lim and api.res > 600:
        cand = [d for d in (api.depots or {})] + [p["prov"] for p in (eco.get("provs") or [])[:12]]
        rows = dict((p["prov"], p) for p in (eco.get("provs") or []))
        n = 0
        for pid in cand:
            if n >= tries: break
            if ("infra", pid) in busy or pid in border: continue
            r = rows.get(pid)
            inf = r.get("infra", 0) if r else (api.provs.get(pid, {}).get("infra", 0) or 0)
            if inf >= 3: continue
            if r is not None and not r.get("can_infra"): continue
            if api.stock.get("steel", 0) < 6 * (inf + 1) + 10: continue
            if str(api.cmd("build P%d" % pid)).startswith("ok"):
                api.count("build"); n += 1; busy.add(("infra", pid))

def _home(api, m):
    own = m.get("own", 0)
    m["peak"] = max(m.get("peak", 0), own)
    deps = api.depots or {}
    prev = m.get("deps_prev")
    lost_money = False
    if prev:
        for p, held in prev.items():
            if p not in deps and held > 20000:
                lost_money = True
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
        if api.call_home("Scheduled review (year %d): own %d (peak %d), units %d, net %.0f, res %d, target %s." % (
                api.year, own, m["peak"], len(api.units), net, int(api.res), m.get("target"))):
            m["sched_i"] = si + 1
            return
    if api.t - m.get("last_crisis", -99999) < 4800 or m.get("crises", 0) >= 6: return
    why = None
    if m["peak"] > 60 and own < 0.8 * m["peak"]:
        why = "Crisis: provinces %d, down from peak %d." % (own, m["peak"])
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
    try:
        m["army0"] = api.army(0)
    except Exception:
        m["army0"] = {}
    try:
        m["own"] = (api.people or {}).get("provinces") or sum(1 for p in api.provs.values() if p.get("owner") == "me")
    except Exception:
        m["own"] = 50
    for f in (_target, _diplo, _research, _disband, _refit, _recruit, _ops, _assign, _econ, _policy, _home):
        try:
            f(api, m)
        except Exception:
            api.count("err_" + f.__name__)
```

```letters
to siberia: Haedong keeps the pact with Siberia. Steel is scarce for us, but oil and rare for coal or res are welcome; offer and we answer.
to zhongyuan: Haedong keeps the pact. Rare for coal as before; we will look at steel offers when our mines allow.
to yamato: Haedong offers a lasting pact across the strait from hour 0. Quiet seas serve us both.
```

```feedback
A per-depot "under threat" signal (enemy units within N steps) would help to empty depots before they fall; foreign_dist counts land, not armies. It would also help to have a projected upkeep after disband in api.budget. Is `disband` accepted for units with state 'digging' or under a front order?
```

REVIEW: standard