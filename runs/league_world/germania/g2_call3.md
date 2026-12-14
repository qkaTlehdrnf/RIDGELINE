The surplus is not a spending bug. Manpower caps recruiting, and discoveries are limited by time, not res. So res must go where no manpower is needed:
- Market: when rich, stop selling and never sell coal (we sold 3050 coal while 326 developments failed for lack of coal). Buy coal instead.
- Economy: when rich, build infrastructure everywhere and take up to 60 works.
- A full road net between adjacent own provinces.
- Up to 10 depots when rich.
- More artillery, which needs little manpower (op_noart 601).
- Refit every 12 h, up to 800 units.
- Rank discoveries by hours; push castles and trebuchet toward the gunpowder gate.

```python
TERR = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
ARTT = ("art", "rkt")
ASLT = ("inf", "grn", "eng", "mec", "arm", "hvt", "mtn", "mot", "cav")
GOODS = ("steel", "oil", "rare", "coal", "rubber")
KEEP = {"steel": 800, "oil": 400, "rare": 120, "coal": 500, "rubber": 120}

def _sig(x):
    if x < -30: return 0.0
    if x > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-x))

def _td(pr):
    return TERR.get(str(pr.get("terrain", "p"))[:1].lower(), 1.0)

def _bon(u):
    b = u.get("bonus", 0) or 0
    if 0 < b <= 0.76:
        b = b * 100.0
    return b

def _gname(tg):
    return "op" + "".join(chr(97 + int(c)) for c in str(int(tg)))

def _pwin(api, ast, ds, pr, bon, rd, heavy, dirs):
    m = api.model or {}
    w = m.get("w"); mu = m.get("mean"); sd = m.get("std")
    lr = math.log((ast + 1.0) / (ds + 1.0))
    if not w or not mu or not sd or len(w) < 8:
        return _sig(1.2 * lr + 0.8 * (rd - 0.6) + 0.8 * bon / 100.0 - 0.35 * (pr.get("fort", 0) or 0))
    x = [lr, _td(pr), pr.get("fort", 0) or 0, 1.0 if pr.get("city") else 0.0, bon / 100.0, rd, heavy, dirs]
    z = m.get("b", 0)
    for k in range(8):
        z += w[k] * (x[k] - mu[k]) / (sd[k] or 1.0)
    return _sig(z)

PRI = {"roads": 1.6, "irrigation": 1.6, "crop_rotation": 2.0, "banking": 2.0, "horse_riding": 1.3,
       "masonry": 1.2, "pikes_crossbows": 2.0, "castles": 2.0, "trebuchet": 2.2, "stirrup": 1.2,
       "gunpowder": 2.4, "matchlock": 2.0, "steam_power": 2.0, "rifling": 1.8, "railways": 1.5,
       "galleys": 0.8, "sailing": 1.0, "hillmen": 1.0, "navigation": 1.0, "dragoons": 1.2}

RESEARCH_ORDER = ["industry", "farming", "conscription", "inf.weapons", "art.weapons", "medicine",
                  "inf.protection", "discipline", "drill", "staffwork", "logistics", "mining",
                  "art.protection", "grn.weapons", "arm.weapons", "atg.weapons", "refining", "drilling",
                  "inf.mobility", "grn.protection", "mec.weapons", "mec.protection", "rkt.weapons",
                  "arm.protection", "hvt.weapons", "hvt.protection", "cav.weapons", "eng.weapons",
                  "atg.protection", "fieldworks", "rkt.protection", "cav.protection", "eng.protection",
                  "mtn.weapons", "mot.weapons", "arm.mobility", "mec.mobility", "art.mobility",
                  "cav.mobility", "eng.mobility", "mil.weapons", "mil.protection", "rec.weapons",
                  "rec.protection", "mil.mobility", "rec.mobility", "shp.weapons", "shp.protection",
                  "shp.mobility"]

def _afford(api, cost, reserve=0):
    st = api.stock or {}
    if not isinstance(cost, dict):
        return api.res >= (cost or 0) + reserve
    for k, v in cost.items():
        if k in ("hours", "mp"):
            continue
        if not isinstance(v, (int, float)):
            continue
        have = api.res if k == "res" else st.get(k, 0)
        if (have or 0) < (v or 0) + (reserve if k == "res" else 0):
            return False
    return True

def _gval(api, k):
    if k == "res":
        return 1.0
    if k == "mp":
        return 0.6
    if k in GOODS:
        m = (api.market or {}).get(k) or {}
        sp = m.get("sell_price") or m.get("price") or 6.0
        return max(1.5, min(12.0, float(sp)))
    return None

def _worth(api, d, giving):
    s = 0.0
    for k, v in (d or {}).items():
        g = _gval(api, k)
        if g is None:
            if giving:
                return 1e12
            g = 0.0
        s += g * (v or 0)
    return s

def _market(api, mem):
    if api.t % 12 != 6 or not api.met:
        return
    mk = api.market or {}
    st = api.stock or {}
    if api.res > 20000:
        m = mk.get("coal") or {}
        bp = m.get("buy_price") or m.get("price") or 99
        mst = m.get("stock", 0) or 0
        if (st.get("coal", 0) or 0) < 4000 and mst > 50 and bp < 16:
            n = int(min(300, mst * 0.5))
            if n > 0 and str(api.cmd("buy coal %d" % n)).startswith("ok"):
                api.count("buy_coal", n)
        return
    for g, keep in KEEP.items():
        if g == "coal":
            continue
        have = st.get(g, 0) or 0
        sur = have - keep
        if sur < 20:
            continue
        m = mk.get(g) or {}
        sp = m.get("sell_price")
        if sp is None:
            sp = (m.get("price") or 0) * 0.9
        if sp < 4:
            continue
        n = int(min(sur, 200))
        if str(api.cmd("sell %s %d" % (g, n))).startswith("ok"):
            api.count("sell_" + g, n)

def _research(api, mem):
    rs = api.research or []
    tree = api.tree or {}
    tech = api.tech or {}
    busy = set(r[0] for r in rs)
    disc_busy = any(b in tree for b in busy)
    mem["rsv"] = 0
    if not disc_busy:
        cands = []
        for d, info in tree.items():
            if info.get("status") != "open":
                continue
            if (info.get("gate") or 0) > 0:
                continue
            need = info.get("res_now")
            if need is None:
                c = info.get("cost") or {}
                need = c.get("res", 99999) if isinstance(c, dict) else 99999
            hrs = info.get("hours")
            key = hrs if isinstance(hrs, (int, float)) and hrs > 0 else (need or 0)
            cands.append((key / PRI.get(d, 1.0), need or 0, d))
        cands.sort()
        for _, need, d in cands[:8]:
            if api.res >= need + 10:
                if str(api.cmd("research " + d)).startswith("ok"):
                    busy.add(d); disc_busy = True
                    api.count("disc_" + d[:12])
                    break
        if not disc_busy and cands:
            mem["rsv"] = cands[0][1] + 20
    if len(busy) >= 2:
        return
    if any(b in tech for b in busy):
        return
    rsv = mem.get("rsv", 0)
    tries = 0
    for line in RESEARCH_ORDER:
        if tries >= 20:
            break
        info = tech.get(line)
        if not info or line in busy or info.get("status") != "open":
            continue
        cost = info.get("cost")
        if cost is None:
            continue
        tries += 1
        if _afford(api, cost, rsv + 60):
            if str(api.cmd("research " + line)).startswith("ok"):
                api.count("line_" + line[:12])
                return
    for line, info in tech.items():
        if line in busy or line in RESEARCH_ORDER or info.get("status") != "open":
            continue
        cost = info.get("cost")
        if cost is None:
            continue
        if _afford(api, cost, rsv + 60):
            if str(api.cmd("research " + line)).startswith("ok"):
                api.count("line_" + line[:12])
                return

def _refit(api, mem, units, in_op):
    if api.t % 12 != 6:
        return
    spare = api.res - mem.get("rsv", 0) - 2000
    if spare <= 0:
        return
    rc = api.refit_cost or {}
    st = dict(api.stock or {})
    by = {}
    for u in units:
        if u.get("old") and u.get("can_refit") and u["id"] not in in_op:
            by.setdefault(u["type"], []).append(u["id"])
    for ty, ids in by.items():
        c = rc.get(ty) or {}
        pr = max(0.5, float(c.get("res", 0) or 0))
        n = min(len(ids), int(spare / pr), 800)
        for g in ("steel", "oil", "rare"):
            need = c.get(g, 0) or 0
            if need > 0:
                n = min(n, int(((st.get(g, 0) or 0) - 50) / need))
        if n <= 0:
            continue
        sel = ids[:n]
        if str(api.cmd("refit " + ",".join(str(i) for i in sel))).startswith("ok"):
            api.count("refit_" + ty, len(sel))
            spare -= pr * len(sel)
            for g in ("steel", "oil", "rare"):
                st[g] = (st.get(g, 0) or 0) - (c.get(g, 0) or 0) * len(sel)

def _policies(api, mem):
    if api.t % 96 != 54:
        return
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    if pol.get("family") != "equality" and "equality" in (can.get("family") or []):
        if str(api.cmd("policy family equality")).startswith("ok"):
            api.count("pol_equality")
    inc = (api.income_by or {}).get("res", api.income) or 0
    if pol.get("health") != "public" and "public" in (can.get("health") or []) and inc > 80:
        if str(api.cmd("policy health public")).startswith("ok"):
            api.count("pol_health")
    sv = pol.get("service")
    if api.res > 15000 and api.mp < 3000 and sv in ("standard", "light", None) \
            and "mass" in (can.get("service") or []):
        if str(api.cmd("policy service mass")).startswith("ok"):
            api.count("pol_mass")
    elif api.res > 15000 and api.mp < 3000 and sv == "mass" and "total" in (can.get("service") or []):
        if str(api.cmd("policy service total")).startswith("ok"):
            api.count("pol_total")
    elif api.res < 3000 and sv in ("mass", "total") and "standard" in (can.get("service") or []):
        if str(api.cmd("policy service standard")).startswith("ok"):
            api.count("pol_standard")

def _economy(api, mem, provs):
    t = api.t
    rich = api.res > 20000
    if t < 36 or (t % 24 != 12 and not rich):
        return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = 12 if api.res > 3000 else 5
    if rich:
        maxw = 60
    if len(works) >= maxw:
        return
    busy = set(w[1] for w in works if len(w) > 1)
    border = set((api.border or {}).keys())
    st = dict(api.stock or {})
    inc = (api.income_by or {}).get("res", api.income) or 0
    if inc < 3 and api.res < 5000:
        return
    res_reserve = 150 if inc < 60 else 100
    if api.res > 3000:
        res_reserve = 1000
    res_reserve += mem.get("rsv", 0)
    cands = []
    listed = set()
    for p in (eco.get("provs") or []):
        pid = p.get("prov")
        listed.add(pid)
        if pid in busy or pid in border:
            continue
        pr = provs.get(pid, {})
        if pr and not pr.get("supplied", True):
            continue
        base = p.get("base", 0) or 0
        dev = p.get("dev", 0) or 0
        sc = base * (1.3 if p.get("city") else 1.0) * (p.get("agg", 1) or 1) - 0.4 * dev
        cands.append((-sc, pid, p))
    cands.sort(key=lambda z: z[0])
    n = 0
    dmax = 6 if api.res > 3000 else 5
    for _, pid, p in cands[:60]:
        if n >= maxw - len(works):
            break
        dev = p.get("dev", 0) or 0
        room = p.get("room", 0) or 0
        did = False
        if p.get("can_dev") and dev + 1 <= room and dev < dmax:
            c = p.get("dev_cost") or {"res": 50 * (dev + 1), "coal": 8 * (dev + 1)}
            if _afford(api, c, res_reserve):
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    api.count("develop"); n += 1; did = True
        if did:
            continue
        if (dev + 1 > room or rich) and p.get("can_infra") and (p.get("infra", 0) or 0) < 3 \
                and (st.get("steel", 0) or 0) > 30:
            c = p.get("infra_cost") or {"res": 30, "steel": 6}
            if _afford(api, c, res_reserve + 10):
                if str(api.cmd("build P%d" % pid)).startswith("ok"):
                    api.count("build"); n += 1
    if rich and n < maxw - len(works):
        fresh = []
        for pid, pr in provs.items():
            if pr.get("owner") != "me" or pid in listed or pid in busy or pid in border:
                continue
            if not pr.get("supplied") or pr.get("harsh"):
                continue
            fresh.append((-((pr.get("y", 0) or 0) + (3 if pr.get("city") else 0)), pid))
        fresh.sort()
        tries = 0
        for _, pid in fresh:
            if n >= maxw - len(works) or tries >= 25:
                break
            tries += 1
            ok = False
            if (api.stock or {}).get("coal", 0) >= 20:
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    api.count("develop_new"); n += 1; ok = True
            if not ok and (api.stock or {}).get("steel", 0) >= 60:
                if str(api.cmd("build P%d" % pid)).startswith("ok"):
                    api.count("build_new"); n += 1

def _links(api, mem, provs):
    t = api.t
    if t < 1000 or t % 24 != 18:
        return
    known = set(api.known or [])
    st = api.stock or {}
    kind = None
    if "railways" in known and (st.get("steel", 0) or 0) > 300 and api.res > 4000:
        kind = "rail"
    elif "roads" in known and api.res > 1500:
        kind = "road"
    if not kind:
        return
    border = sorted((api.border or {}).keys())
    deps = [d for d, i in (api.depots or {}).items() if not i.get("opens_in")]
    if not border or not deps:
        return
    k = mem.get("lk", 0)
    for j in range(2):
        b = border[(k + j) % len(border)]
        pb = provs.get(b, {})
        bx = pb.get("x", 0) or 0; by = pb.get("y0", 0) or 0
        d = min(deps, key=lambda q: abs((provs.get(q, {}).get("x", 0) or 0) - bx) + abs((provs.get(q, {}).get("y0", 0) or 0) - by))
        if d == b:
            continue
        r = api.cmd("%s P%d P%d" % (kind, d, b))
        if str(r).startswith("ok"):
            api.count("link_" + kind)
    mem["lk"] = k + 2

def _roadnet(api, mem, provs):
    t = api.t
    if t % 24 != 18 or api.res < 20000 or "roads" not in (api.known or []):
        return
    have = set()
    for l in (api.links or []):
        try:
            have.add((l[0], l[1])); have.add((l[1], l[0]))
        except Exception:
            pass
    mine = sorted(pid for pid, pr in provs.items() if pr.get("owner") == "me" and pr.get("supplied"))
    if not mine:
        return
    ms = set(mine)
    start = mem.get("rn", 0) % len(mine)
    order = mine[start:] + mine[:start]
    n = 0
    for a in order:
        sea = set(provs[a].get("sea", []) or [])
        for b in provs[a].get("nbrs", []):
            if b in ms and b not in sea and (a, b) not in have:
                have.add((a, b)); have.add((b, a))
                r = api.cmd("road P%d P%d" % (a, b))
                n += 1
                if str(r).startswith("ok"):
                    api.count("roadnet")
            if n >= 30:
                break
        if n >= 30:
            break
    mem["rn"] = start + 15

def _depots(api, mem, provs):
    t = api.t
    if t < 48 or t % 48 != 18:
        return
    deps = api.depots or {}
    rich = api.res > 20000
    if len(deps) >= (10 if rich else 9) or api.res < 300 + mem.get("rsv", 0):
        return
    over = False
    for d, info in deps.items():
        cap = info.get("capacity", 30) or 30
        if (info.get("load", 0) or 0) > 0.8 * cap:
            over = True
    if not over and len(deps) >= 2 and not rich:
        return
    border = set((api.border or {}).keys())
    dpts = [(provs.get(d, {}).get("x", 0) or 0, provs.get(d, {}).get("y0", 0) or 0) for d in deps]
    best = None
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pid in border or pid in deps:
            continue
        if pr.get("harsh"):
            continue
        if any(n in border for n in pr.get("nbrs", [])):
            continue
        x = pr.get("x", 0) or 0; y = pr.get("y0", 0) or 0
        dm = min(math.hypot(x - a, y - b) for a, b in dpts) if dpts else 0
        if dm < 12:
            continue
        sc = dm + (25 if pr.get("city") else 0)
        if best is None or sc > best[0]:
            best = (sc, pid)
    if best:
        if str(api.cmd("depot P%d" % best[1])).startswith("ok"):
            api.count("depot_open")

def _recruit(api, mem, units, armour_seen):
    t = api.t
    can = set(api.can_raise or ["inf", "mil", "rec"])
    bud = api.budget or {}
    net = bud.get("net", api.income) or 0
    dl = bud.get("days_left")
    rich = api.res > 50000
    if net < 0 and dl is not None and dl < 40:
        api.count("rec_pause_budget")
        return
    nb = len(api.border or {})
    cap_n = 600 + 150 * max(8, nb)
    if rich:
        cap_n *= 3
    if t > 3000 and len(units) > cap_n:
        api.count("rec_cap")
        return
    if len(units) > 1400 and api.res < 3000:
        api.count("rec_cap_soft")
        return
    share = bud.get("upkeep_share") or 0
    lim = 0.9 if t < 1500 else 0.7
    if not rich and t > 1200 and share > lim and len(units) > 200:
        api.count("rec_pause_upkeep")
        return
    nat = bud.get("net_after_training")
    if not rich and nat is not None and t > 1200 and nat < 0.1 * max(1, (bud.get("income") or 1)):
        api.count("rec_pause_nat")
        return
    nrec = sum(1 for u in units if u["type"] == "rec")
    reserve = 70 if t > 200 else 5
    if api.res > 600:
        reserve = 150
    if rich:
        reserve = 20000
    reserve += mem.get("rsv", 0)
    if t >= 1800:
        reserve += 150
    n = 8 if api.res > 500 else 5
    batch = 4 if rich else 1
    for _ in range(n):
        if nrec < (8 if t < 600 else 5):
            typ = "rec"
        else:
            if net < 1 and len(units) > 40 and not rich:
                return
            k = mem.get("cyc", 0)
            if rich:
                cyc = ["art", "inf", "art", "cav", "eng", "inf", "art", "grn", "inf", "arm", "mec"]
            else:
                cyc = ["art", "inf", "grn", "inf", "art", "cav", "eng", "inf", "arm", "inf", "mec"]
            if armour_seen:
                cyc += ["atg", "atg"]
            mem["cyc"] = k + 1
            typ = cyc[k % len(cyc)]
            if typ == "art" and "rkt" in can and k % 2 == 0:
                typ = "rkt"
            if typ == "arm" and "hvt" in can and k % 3 == 0:
                typ = "hvt"
            if typ not in can:
                typ = "inf"
        c = (api.unit_costs or {}).get(typ) or {"res": 8, "mp": 9}
        mpres = 60 if t > 300 else 5
        bn = batch if typ != "rec" else 1
        cc = dict((kk, (vv or 0) * bn) for kk, vv in c.items() if isinstance(vv, (int, float)))
        if not _afford(api, cc, reserve) or api.mp < (c.get("mp", 9) or 0) * bn + mpres:
            typ = "art" if "art" in can else "inf"; bn = 1
            c = (api.unit_costs or {}).get(typ) or {"res": 8, "mp": 9}
            if not _afford(api, c, reserve) or api.mp < (c.get("mp", 9) or 0) + mpres:
                return
        r = api.cmd("recruit %s %d P%d" % (typ, bn, api.capital))
        if not str(r).startswith("ok"):
            return
        api.count("recruit_" + typ)
        if typ == "rec":
            nrec += 1

def _trim(api, units, in_op):
    if api.t % 96 != 42 or api.t < 2000:
        return
    bud = api.budget or {}
    net = bud.get("net", 0) or 0
    dl = bud.get("days_left")
    if net >= 0 or (dl is not None and dl > 60):
        return
    c = [u for u in units if u["id"] not in in_op and not u.get("fighting") and u["type"] != "rec"
         and u["state"] in ("ready", "digging")]
    c.sort(key=lambda u: (0 if u["type"] == "mil" else 1, 0 if u.get("old") else 1, u["str"]))
    k = max(1, int(len(units) * 0.03))
    ids = [u["id"] for u in c[:k]]
    if ids:
        if str(api.cmd("disband " + ",".join(str(i) for i in ids))).startswith("ok"):
            api.count("disband", len(ids))

def _strong(api):
    pw = api.powers or {}
    me = pw.get(api.me) or {}
    myl = me.get("land", 0) or len([1 for p in (api.provs or {}).values() if p.get("owner") == "me"])
    s = set()
    for f, d in pw.items():
        if f == api.me:
            continue
        l = d.get("land", 0) or 0
        if l > max(60, 1.1 * myl):
            s.add(f)
    return s

def _diplomacy(api, mem, provs, strong):
    t = api.t
    pacts = api.pacts or {}
    met = api.met or []
    on = api.owner_name or {}
    nb = {}
    cnt = {}
    for p, f in on.items():
        cnt[f] = cnt.get(f, 0) + 1
    for a in (api.border or {}):
        for b in provs.get(a, {}).get("nbrs", []):
            f = on.get(b)
            if f and f != api.me and f not in strong:
                nb[f] = nb.get(f, 0)
    for p, e in (api.enemy or {}).items():
        f = on.get(p)
        if f in nb:
            nb[f] += e.get("str", 0) or 0
    target = mem.get("target")
    if target in strong:
        target = None
        mem["target"] = None
    stale = t - max(mem.get("lastop", -999), mem.get("tset", -999)) >= 150 and not mem.get("ops")
    if mem.get("nocand", 0) >= 40 and api.res > 50000:
        stale = True
        mem["nocand"] = 0
    if t >= 24 and nb and (target not in nb or stale or t - mem.get("tset", -999) >= 400 and not mem.get("ops")):
        cands = [(s / 100.0 + cnt.get(f, 0) + (50 if f == target and stale else 0), f) for f, s in nb.items()]
        cands.sort()
        if cands[0][1] != target:
            api.count("retarget")
        target = cands[0][1]
        mem["target"] = target
        mem["tset"] = t
    targets = set([target]) if target else set()
    if t > 4000 and api.res > 30000 and api.mp > 800:
        for f in nb:
            targets.add(f)
    mem["targets"] = list(targets)
    if t >= 24:
        for f in targets:
            if f in pacts and not pacts[f].get("broken_by") and f not in strong:
                api.cmd("break %s" % f)
                api.count("break_pact")
    if t >= 12:
        for o in (api.offers_in or []):
            kind = o.get("kind")
            if kind in ("pact", "alliance"):
                if o.get("frm") not in targets or o.get("frm") in strong:
                    api.cmd("accept %s" % o["id"])
                else:
                    api.cmd("reject %s" % o["id"])
            elif kind in ("trade", "supply"):
                yg_d = o.get("you_give") or {}
                tg = _worth(api, o.get("they_give") or {}, False)
                yg = _worth(api, yg_d, True)
                margin = 1.15 if kind == "trade" else 1.3
                if api.res > 30000 and all(k == "res" for k in yg_d):
                    margin = 0.8
                if tg >= margin * yg and tg > 0 and _afford(api, yg_d, 0):
                    if str(api.cmd("accept %s" % o["id"])).startswith("ok"):
                        api.count("trade_accept")
                else:
                    api.cmd("reject %s" % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
    if t % 24 == 0 and t >= 24:
        out = set(o.get("to") for o in (api.offers_out or []))
        sent = mem.setdefault("psent", {})
        for f in met:
            if f in targets or f in out:
                continue
            p = pacts.get(f)
            if p and not p.get("broken_by"):
                e = p.get("ends")
                if e is None or e - t > 90:
                    continue
            per = 48 if f in strong else 96
            if t - sent.get(f, -999) < per:
                continue
            api.cmd("offer %s pact" % f)
            api.cmd("say %s Germania offers lasting peace. We have no claims on you." % f)
            sent[f] = t

def _garrison(api, mem, units, in_op, garrison):
    t = api.t
    if t < 300 or t % 24 != 6:
        return
    pe = api.people or {}
    nprov = pe.get("provinces", 0) or 0
    restless = pe.get("restless") or []
    over = pe.get("over", 0) or 0
    ngar = sum(1 for u in units if u.get("garrison"))
    if restless or over > 0.05:
        want = min(int(nprov * 0.6), int(len(units) * 0.15))
    else:
        want = min(int(nprov * 0.3), int(len(units) * 0.10))
    api.count("gar_check")
    if ngar >= want:
        return
    border = set((api.border or {}).keys())
    cands = []
    for u in units:
        if u["type"] not in ("mil", "inf") or u.get("garrison") or u["id"] in in_op or u["id"] in garrison:
            continue
        if u.get("expand") or u.get("explore") or u.get("fighting"):
            continue
        if u["state"] in ("routing", "shaken", "assault", "preparing", "refitting"):
            continue
        sc = (0 if u["type"] == "mil" else 2) + (1 if u["prov"] in border else 0)
        cands.append((sc, u["id"]))
    cands.sort()
    ids = [i for _, i in cands[:min(want - ngar, 200)]]
    if ids:
        r = api.cmd("garrison " + ",".join(str(i) for i in ids))
        if str(r).startswith("ok"):
            api.count("gar_assign", len(ids))

def _fcmd(api, ids):
    mx = 140 if api.t > 3000 else 200
    return api.cmd("front %s max%d" % (",".join(str(i) for i in ids), mx))

def _done(api, ops, key, byid, in_op):
    op = ops[key]
    ids = [i for i in op["art"] + op["inf"] + op.get("rec", []) if i in byid]
    if ids:
        _fcmd(api, ids)
    for i in ids:
        in_op.discard(i)
    del ops[key]

def _prep(api, op, byid, ids):
    bya = {}
    for i in ids:
        a = op["asg"].get(str(i))
        if a is None:
            continue
        bya.setdefault(a, []).append(i)
    ok = []
    for a, li in bya.items():
        r = api.cmd("prepare %s P%d" % (",".join(str(i) for i in li), op["b"]))
        if str(r).startswith("ok"):
            ok += li
    return ok

def _blacklist(mem, b, t):
    bl = mem.setdefault("bl", {})
    bl[str(b)] = t

def _manage_ops(api, mem, ops, byid, provs, enemy, on, pacts, in_op, strong, wars):
    t = api.t
    for key in list(ops.keys()):
        op = ops[key]
        tg = op["b"]
        op["art"] = [i for i in op["art"] if i in byid]
        op["inf"] = [i for i in op["inf"] if i in byid]
        op["rec"] = [i for i in op.get("rec", []) if i in byid]
        pr = provs.get(tg, {})
        f = on.get(tg)
        if pr.get("owner") == "me":
            api.count("op_won")
            mem["lastop"] = t
            _done(api, ops, key, byid, in_op); continue
        if (f in pacts and not pacts[f].get("broken_by")) or t - op["t0"] > 400 or len(op["inf"]) < 3 \
                or (f in strong and f not in wars and op["ph"] != "go"):
            api.count("op_abort")
            _blacklist(mem, tg, t)
            _done(api, ops, key, byid, in_op); continue
        ph = op["ph"]
        inf = op["inf"]
        if ph == "gather":
            at = [i for i in inf if byid[i]["prov"] == op["asg"].get(str(i)) and not byid[i]["path"]]
            if len(at) >= 0.85 * len(inf) or t - op["t0"] > 120:
                if len(at) < 4:
                    api.count("op_nogather")
                    _done(api, ops, key, byid, in_op); continue
                ok = _prep(api, op, byid, at)
                if len(ok) < 4:
                    api.count("op_noprep")
                    _blacklist(mem, tg, t)
                    _done(api, ops, key, byid, in_op); continue
                rest = [i for i in inf if i not in ok]
                if rest:
                    _fcmd(api, rest)
                op["inf"] = ok
                api.cmd("group %s %s" % (_gname(tg), ",".join(str(i) for i in ok)))
                arts = [i for i in op["art"] if not byid[i]["path"]]
                if arts:
                    api.cmd("hold " + ",".join(str(i) for i in arts))
                op["ph"] = "siege"; op["t1"] = t
        elif ph == "siege":
            redo = [i for i in inf if not byid[i]["path"] and byid[i]["prov"] == op["asg"].get(str(i))
                    and byid[i]["state"] != "preparing" and _bon(byid[i]) <= 0 and byid[i].get("plan") != tg]
            if redo:
                _prep(api, op, byid, redo)
            arts = [i for i in op["art"] if not byid[i]["path"] and byid[i]["state"] == "ready"]
            if arts and t % 24 == 0:
                api.cmd("hold " + ",".join(str(i) for i in arts))
            e = enemy.get(tg)
            if e:
                ds = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
            else:
                ds = 0 if pr.get("visible") else 150
            n = float(len(inf))
            bon = sum(_bon(byid[i]) for i in inf) / n
            rd = sum(byid[i]["rdy"] for i in inf) / 100.0 / n
            ast = sum(byid[i]["str"] for i in inf)
            heavy = sum(1 for i in inf if byid[i]["type"] in ("eng", "arm", "art")) / n
            dirs = len(set(op["asg"].get(str(i)) for i in inf))
            p = _pwin(api, ast, ds, pr, bon, rd, heavy, dirs)
            age = t - op["t1"]
            go = False
            if rd >= 0.6 and age >= 18:
                if ds <= 40:
                    go = True
                elif bon >= 20 and p >= 0.5:
                    go = True
                elif bon >= 40 and p >= 0.35:
                    go = True
            if age >= 120 and rd >= 0.5 and p >= 0.35 and ast >= 2.0 * ds and bon >= 10:
                go = True
            if go:
                api.cmd("move %s P%d" % (",".join(str(i) for i in inf), tg))
                api.count("op_launch")
                mem["lastop"] = t
                op["ph"] = "go"; op["t2"] = t
            elif age >= 220:
                api.count("op_timeout")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op)
        elif ph == "go":
            avg = sum(byid[i]["str"] for i in inf) / float(len(inf))
            if t - op["t2"] > 72 or avg < 35:
                api.count("op_fail")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op); continue

def _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, garrison, strong, wars):
    t = api.t
    maxops = 3 if t < 600 else (4 if t < 1500 else 5)
    if t > 3000 and api.res > 20000:
        maxops = 7
    if t > 5000 and api.res > 20000:
        maxops = 8
    if t > 5000 and api.res > 100000:
        maxops = 12
    if t < 48 or len(ops) >= maxops:
        return
    caps = set((api.enemy_capitals or {}).values())
    edep = set((api.enemy_depots or {}).keys())
    targets = set(mem.get("targets") or [])
    bl = mem.get("bl", {})
    tb = set(op["b"] for op in ops.values())
    hasart = "art" in (api.can_raise or [])
    late = (t > 12000 or api.res > 100000) and hasart
    seen = {}
    for a in (api.border or {}):
        pa = provs.get(a)
        if not pa or pa.get("owner") != "me" or not pa.get("supplied", True):
            continue
        for b in pa.get("nbrs", []):
            if b in tb:
                continue
            if t - bl.get(str(b), -9999) < 240:
                continue
            pb = provs.get(b)
            if not pb or pb.get("owner") != "enemy":
                continue
            seen.setdefault(b, []).append(a)
    cands = []
    for b, srcs in seen.items():
        pb = provs[b]
        f = on.get(b)
        if f in pacts and not pacts[f].get("broken_by"):
            continue
        if f in strong and f not in wars:
            api.count("skip_strong")
            continue
        if pb.get("harsh") and not late:
            continue
        fort = pb.get("fort", 0) or 0
        if fort >= 3 and not late:
            continue
        e = enemy.get(b)
        if e is None and not pb.get("visible"):
            ds = 150
        else:
            ds = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3) if e else 0
        td = _td(pb)
        val = (pb.get("y", 0) or 0) + 2 * (pb.get("steel", 0) or 0) + 2 * (pb.get("oil", 0) or 0) \
            + 3 * (pb.get("rare", 0) or 0) + (4 if pb.get("city") else 0)
        if b in caps:
            val += 80
        if b in edep:
            val += 60
        if f in targets:
            val += 15
        sc = val - ds / 60.0 - 6 * (td - 1.0) - 6 * fort + 5 * min(3, len(srcs))
        if pb.get("harsh"):
            sc -= 8
        cands.append((-sc, b, srcs, ds))
    if not cands:
        api.count("ops_nocand")
        mem["nocand"] = mem.get("nocand", 0) + 1
        return
    mem["nocand"] = 0
    cands.sort(key=lambda z: z[0])
    pool = [u for u in units if u["id"] not in in_op and u["id"] not in garrison and not u.get("expand")
            and not u.get("explore") and not u.get("garrison")
            and (u.get("front") or (not u["path"] and u["state"] == "ready"))
            and u["str"] >= 70 and u["rdy"] >= 55 and not u.get("fighting") and u.get("dom", 0) == 0
            and u["state"] not in ("routing", "shaken", "refitting")
            and (u["type"] in ARTT or u["type"] in ASLT)]
    short_f = 0.7 if api.res > 50000 else 0.8
    for _, b, srcs, ds in cands[:10]:
        if len(ops) >= maxops:
            break
        pb = provs[b]
        srcs = sorted(srcs, key=lambda a: -((provs[a].get("stock", 0) or 0)))[:3]
        pts = [(a, provs[a].get("x", 0) or 0, provs[a].get("y0", 0) or 0) for a in srcs]
        near_i = []; near_a = []
        for u in pool:
            if u["id"] in in_op:
                continue
            pu = provs.get(u["prov"], {})
            ux = pu.get("x", 0) or 0; uy = pu.get("y0", 0) or 0
            best = None
            for a, ax, ay in pts:
                d = abs(ux - ax) + abs(uy - ay)
                if best is None or d < best[0]:
                    best = (d, a)
            if best is None or best[0] > 90:
                continue
            if u["type"] in ARTT:
                near_a.append((best[0], u))
            else:
                near_i.append((best[0], best[1], u))
        near_i.sort(key=lambda z: z[0]); near_a.sort(key=lambda z: z[0])
        fm = 1.0 + 0.25 * (pb.get("fort", 0) or 0)
        td = _td(pb) + (0.25 if pb.get("city") else 0)
        need = max(2.5 * ds * fm * td, 600)
        need = min(need, 16000)
        pick = []; s = 0
        for d, a, u in near_i:
            if s >= need or len(pick) >= 160:
                break
            pick.append((a, u)); s += u["str"]
        if len(pick) < 6 or s < need * short_f:
            api.count("op_short")
            continue
        arts = [u for d, u in near_a[:40]]
        if hasart and ds > 600 and len(arts) < 3:
            api.count("op_noart")
            continue
        if len(srcs) > 1:
            pick = [(srcs[k % len(srcs)], u) for k, (a, u) in enumerate(pick)]
        bya = {}
        asg = {}
        for a, u in pick:
            bya.setdefault(a, []).append(u["id"])
        for a, li in bya.items():
            api.cmd("move %s P%d" % (",".join(str(i) for i in li), a))
            for i in li:
                asg[str(i)] = a
                in_op.add(i)
        a0 = srcs[0]
        if arts:
            api.cmd("move %s P%d" % (",".join(str(u["id"]) for u in arts), a0))
            for u in arts:
                in_op.add(u["id"])
        recs = []
        for u in units:
            if u["type"] == "rec" and u["id"] not in in_op and not u.get("fighting"):
                api.cmd("move %d P%d" % (u["id"], a0))
                in_op.add(u["id"]); recs.append(u["id"])
                break
        api.count("op_new")
        mem["lastop"] = t
        ops[str(b)] = {"b": b, "inf": [u["id"] for a, u in pick], "art": [u["id"] for u in arts],
                       "rec": recs, "asg": asg, "t0": t, "ph": "gather"}

def _callhome(api, mem):
    t = api.t
    if (api.calls_left or 0) <= 0:
        return
    nown = sum(1 for p in (api.provs or {}).values() if p.get("owner") == "me")
    peak = max(mem.get("peak", 0), nown)
    mem["peak"] = peak
    nd = len(api.depots or {})
    pd = mem.get("ndep", nd)
    mem["ndep"] = max(nd, 0)
    last = mem.get("lastcall", -99999)
    if last < 6200:
        last = 6200
    why = None
    if nd < pd and t - last > 300:
        why = "a depot was lost (%d -> %d), provinces %d peak %d" % (pd, nd, nown, peak)
    elif peak > 30 and nown < 0.75 * peak and t - last > 1500:
        why = "land shrank to %d from peak %d" % (nown, peak)
    elif t - last > 8000 and t > 2000:
        why = "periodic review at t%d year %d, provinces %d, known %d" % (t, api.year, nown, len(api.known or []))
    if why:
        if api.call_home(why):
            mem["lastcall"] = t
            mem["peak"] = nown

def tick(api):
    mem = api.mem
    t = api.t
    units = [u for u in (api.units or []) if u.get("dom", 0) == 0 and not u.get("at_sea")]
    provs = api.provs or {}
    enemy = api.enemy or {}
    pacts = api.pacts or {}
    on = api.owner_name or {}
    wars = set(api.wars or [])
    try:
        strong = _strong(api)
    except Exception:
        strong = set()
    ops = mem.setdefault("ops", {})
    for k in list(ops.keys()):
        if "inf" not in ops[k]:
            del ops[k]
    in_op = set()
    for op in ops.values():
        for i in op["inf"] + op["art"] + op.get("rec", []):
            in_op.add(int(i))
    garrison = set(mem.get("gar", []))
    byid = {}
    for u in units:
        byid[u["id"]] = u

    armour_seen = False
    for e in enemy.values():
        ty = e.get("types") or {}
        if isinstance(ty, dict) and (ty.get("arm") or ty.get("hvt") or ty.get("mec")):
            armour_seen = True
            break

    try: _callhome(api, mem)
    except Exception: api.count("err_call")
    try: _market(api, mem)
    except Exception: api.count("err_market")
    try: _diplomacy(api, mem, provs, strong)
    except Exception: api.count("err_dip")
    try: _research(api, mem)
    except Exception: api.count("err_research")
    try: _refit(api, mem, units, in_op)
    except Exception: api.count("err_refit")
    try: _policies(api, mem)
    except Exception: api.count("err_policy")
    try: _economy(api, mem, provs)
    except Exception: api.count("err_econ")
    try: _links(api, mem, provs)
    except Exception: api.count("err_links")
    try: _roadnet(api, mem, provs)
    except Exception: api.count("err_roadnet")
    try: _depots(api, mem, provs)
    except Exception: pass
    try: _recruit(api, mem, units, armour_seen)
    except Exception: api.count("err_recruit")
    try: _trim(api, units, in_op)
    except Exception: api.count("err_trim")

    try:
        cap = api.capital
        cp = provs.get(cap, {})
        near = set(cp.get("nbrs", []))
        for n in list(near):
            for n2 in provs.get(n, {}).get("nbrs", []):
                near.add(n2)
        threat = cap in enemy or any(p in near for p in enemy)
        garrison = set(i for i in garrison if i in byid)
        if threat and len(garrison) < 6:
            cands = sorted([u for u in units if u["type"] in ("inf", "grn", "mil", "eng", "atg")
                            and u["id"] not in garrison and u["id"] not in in_op and u["str"] > 50],
                           key=lambda u: 0 if u["prov"] == cap else 1)
            for u in cands[:6 - len(garrison)]:
                if u["prov"] == cap:
                    api.cmd("fortify %d" % u["id"])
                else:
                    api.cmd("move %d P%d" % (u["id"], cap))
                garrison.add(u["id"])
        elif not threat and garrison and t % 48 == 0:
            _fcmd(api, list(garrison))
            garrison = set()
        else:
            for i in garrison:
                u = byid[i]
                if u["prov"] == cap and not u["path"] and u["state"] == "ready":
                    api.cmd("fortify %d" % i)
        mem["gar"] = list(garrison)
    except Exception:
        pass

    try: _garrison(api, mem, units, in_op, garrison)
    except Exception: api.count("err_garrison")

    far = mem.get("far", [])
    if t % 24 == 0:
        try:
            cx = provs.get(api.capital, {}).get("x", 0) or 0
            cy = provs.get(api.capital, {}).get("y0", 0) or 0
            ns = []
            for pid, pr in provs.items():
                if pr.get("owner") == "neutral" and not pr.get("harsh"):
                    d = abs((pr.get("x", 0) or 0) - cx) + abs((pr.get("y0", 0) or 0) - cy)
                    val = (pr.get("y", 0) or 0) + (pr.get("mp", 0) or 0) + 2 * ((pr.get("steel", 0) or 0)
                          + (pr.get("oil", 0) or 0) + (pr.get("rare", 0) or 0)) + (4 if pr.get("city") else 0)
                    ns.append((-val + 0.03 * d, pid))
            ns.sort()
            far = [p for _, p in ns[:10]]
            mem["far"] = far
        except Exception:
            pass

    claimed = mem.setdefault("claim", {})
    try:
        if t < 3000:
            for k in list(claimed.keys()):
                pr = provs.get(int(k), {})
                if pr.get("owner") != "neutral" or t - claimed[k][1] > 120 or claimed[k][0] not in byid:
                    del claimed[k]
            targ = []
            for a in (api.neutral_border or []):
                for b in provs.get(a, {}).get("nbrs", []):
                    pb = provs.get(b)
                    if not pb or pb.get("owner") != "neutral" or pb.get("harsh") or str(b) in claimed:
                        continue
                    if b in enemy:
                        continue
                    targ.append(b)
            targ = list(set(targ))[:6]
            busy = set(v[0] for v in claimed.values())
            free = [u for u in units if u["type"] in ("inf", "mil", "cav", "mot", "mtn") and not u["path"]
                    and u["id"] not in in_op and u["id"] not in garrison and u["id"] not in busy
                    and not u.get("garrison")
                    and not u.get("fighting") and u["state"] in ("ready", "digging")]
            for b in targ:
                if not free:
                    break
                pb = provs[b]
                bx = pb.get("x", 0) or 0; by = pb.get("y0", 0) or 0
                best = None
                for u in free:
                    pu = provs.get(u["prov"], {})
                    d = math.hypot((pu.get("x", 0) or 0) - bx, (pu.get("y0", 0) or 0) - by)
                    if best is None or d < best[0]:
                        best = (d, u)
                if best and best[0] < 30:
                    u = best[1]
                    if str(api.cmd("move %d P%d" % (u["id"], b))).startswith("ok"):
                        claimed[str(b)] = (u["id"], t)
                        free.remove(u)
    except Exception:
        pass
    busyc = set(v[0] for v in claimed.values())

    try: _manage_ops(api, mem, ops, byid, provs, enemy, on, pacts, in_op, strong, wars)
    except Exception: api.count("err_ops")
    try: _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, garrison, strong, wars)
    except Exception: api.count("err_newops")

    try:
        nexp = sum(1 for u in units if u.get("expand"))
        cap_exp = max(40, int(len(units) * 0.4)) if t < 700 else (40 if t < 1500 else 20)
        can_expand = bool(api.neutral_border) or bool(far)
        idle_front = []
        k = mem.get("fk", 0)
        for u in units:
            i = u["id"]
            if i in in_op or i in garrison or i in busyc:
                continue
            if u.get("explore") or u.get("front") or u.get("expand") or u.get("garrison"):
                continue
            if u["path"] or u["state"] in ("routing", "shaken", "preparing", "assault", "refitting"):
                continue
            if u["type"] == "rec":
                if api.unexplored:
                    api.cmd("explore %d" % i)
                else:
                    idle_front.append(i)
                continue
            if can_expand and nexp < cap_exp and u["type"] in ("cav", "inf", "mil", "mot", "mtn", "mec"):
                if far and (not api.neutral_border or k % 3 == 0):
                    r = api.cmd("expand %d P%d" % (i, far[(k // 3) % len(far)]))
                    if not str(r).startswith("ok"):
                        api.cmd("expand %d" % i)
                else:
                    api.cmd("expand %d" % i)
                k += 1
                nexp += 1
            else:
                idle_front.append(i)
        mem["fk"] = k
        if idle_front:
            _fcmd(api, idle_front)
    except Exception:
        pass
```
