Reasoning: All neighbours are under pact and our assaults fail (1/20), so economy and technology matter now, not war. The old economy code only looked at provinces that were already developed, so most of our land never grew. Now every supplied province gets infrastructure 1 and development up to its room. Coal is kept for that work, and bought when short. Recruiting is capped near the current army size with a 5000 reserve. The upgrade slot gets more lines, industry first. Discoveries go by fewest hours left, favouring the gunpowder path. Service goes to light (+5% res). Old infantry refit only once a model beats the ancient one. Orders to expand into far-off land are dropped, and spent scouts come home.

```python
TERR = {'p': 1.0, 'f': 1.25, 'h': 1.5, 'm': 2.0}
ARTT = ("art", "rkt")
ASLT = ("inf", "grn", "eng", "mec", "arm", "hvt", "mtn", "mot", "cav")
FRONT_MAX = 40
RECRUIT_CAP = 1300
TRIM_FLOOR = 900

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

# lower = preferred (multiplies hours left)
KEYD = {"pikes_crossbows": 0, "trebuchet": 0, "gunpowder": 0, "banking": 0, "matchlock": 1,
        "stirrup": 1, "castles": 2, "sailing": 2, "hillmen": 3, "navigation": 2, "steam_power": 0,
        "dragoons": 3, "grenadiers": 3, "ships_of_the_line": 4, "rifling": 1, "railways": 1,
        "vaccination": 2, "sanitation": 2, "public_schooling": 3, "steel_guns": 2, "field_engineering": 3,
        "irrigation": 0, "roads": 0, "crop_rotation": 0}

RESEARCH_ORDER = ["industry", "farming", "mining", "refining", "drilling", "logistics", "staffwork",
                  "inf.weapons", "inf.protection", "art.weapons", "art.protection", "cav.weapons",
                  "cav.protection", "eng.weapons", "eng.protection", "fieldworks", "conscription",
                  "medicine", "discipline", "drill", "inf.mobility", "art.mobility", "cav.mobility",
                  "mil.protection", "mil.weapons", "rec.protection", "shp.weapons", "shp.protection",
                  "grn.weapons", "mtn.weapons", "eng.mobility"]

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

def _research(api):
    rs = api.research or []
    if len(rs) >= 2:
        return
    busy = set(r[0] for r in rs)
    tree = api.tree or {}
    disc_busy = any(r[0] in tree for r in rs)
    if not disc_busy:
        cands = []
        for d, info in tree.items():
            if info.get("status") != "open":
                continue
            need = info.get("res_now")
            if need is None:
                c = info.get("cost") or {}
                need = c.get("res", 99999) if isinstance(c, dict) else 99999
            hrs = info.get("hours") or 99999
            sc = hrs * (1.0 + 0.2 * KEYD.get(d, 5))
            cands.append((sc, need, d))
        cands.sort()
        for sc, need, d in cands[:4]:
            if api.res >= (need or 0) + 30:
                if str(api.cmd("research " + d)).startswith("ok"):
                    busy.add(d); api.count("disc_" + d[:12])
                    break
            else:
                api.count("disc_wait")
    if len(busy) >= 2:
        return
    if api.res < 500:
        return
    tech = api.tech or {}
    tries = 0
    for line in RESEARCH_ORDER:
        if len(busy) >= 2 or tries >= 8:
            break
        info = tech.get(line)
        if not info or line in busy or info.get("status") != "open":
            continue
        cost = info.get("cost")
        if cost is None:
            continue
        tries += 1
        if _afford(api, cost, 400):
            if str(api.cmd("research " + line)).startswith("ok"):
                busy.add(line)
                api.count("line_start")

def _policies(api, mem):
    if api.t % 96 != 54:
        return
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    if pol.get("family") != "equality" and "equality" in (can.get("family") or []):
        if str(api.cmd("policy family equality")).startswith("ok"):
            api.count("pol_equality")
    if pol.get("service") == "standard" and "light" in (can.get("service") or []) and (api.mp or 0) > 2500:
        if str(api.cmd("policy service light")).startswith("ok"):
            api.count("pol_light")
    if pol.get("service") == "light" and (api.mp or 0) < 800 and "standard" in (can.get("service") or []):
        if str(api.cmd("policy service standard")).startswith("ok"):
            api.count("pol_standard")
    inc = (api.income_by or {}).get("res", api.income) or 0
    if pol.get("health") != "public" and "public" in (can.get("health") or []) and inc > 80:
        if str(api.cmd("policy health public")).startswith("ok"):
            api.count("pol_health")

def _economy(api, mem, provs):
    t = api.t
    if t % 24 != 12:
        return
    eco = api.economy or {}
    works = eco.get("works") or []
    if api.res > 8000:
        maxw = 24
    elif api.res > 2000:
        maxw = 8
    else:
        maxw = 3
    if len(works) >= maxw:
        return
    busy = set(w[1] for w in works if len(w) > 1)
    erow = {}
    for p in (eco.get("provs") or []):
        erow[p.get("prov")] = p
    fail = mem.setdefault("ecof", {})
    reserve = 3000 if api.res > 10000 else 300
    cands = []
    for pid, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pid in busy:
            continue
        if t - fail.get(str(pid), -9999) < 240:
            continue
        r = erow.get(pid) or {}
        dev = r.get("dev", pr.get("dev", 0)) or 0
        infra = r.get("infra", pr.get("infra", 0)) or 0
        base = r.get("base", pr.get("y", 0)) or 0
        sc = (base or 1.0) * (1.4 if pr.get("city") else 1.0) * (0.5 if pr.get("harsh") else 1.0) - 0.3 * dev
        cands.append((-sc, pid, dev, infra, r, pr))
    cands.sort(key=lambda z: z[0])
    n = 0
    tries = 0
    for _, pid, dev, infra, r, pr in cands:
        if len(works) + n >= maxw or tries >= 40:
            break
        room = r.get("room")
        if room is None:
            room = 2 + 1.5 * infra - (0 if pr.get("city") else 1)
        done = False
        if dev + 1 <= room:
            c = r.get("dev_cost") or {"res": 50 * (dev + 1), "coal": 8 * (dev + 1)}
            if _afford(api, c, reserve):
                tries += 1
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    api.count("develop"); n += 1; done = True
            else:
                api.count("dev_short")
        if done:
            continue
        c = r.get("infra_cost") or {"res": 30 * (infra + 1), "steel": 6 * (infra + 1)}
        if _afford(api, c, reserve):
            tries += 1
            if str(api.cmd("build P%d" % pid)).startswith("ok"):
                api.count("build"); n += 1; done = True
        if not done:
            fail[str(pid)] = t

def _links(api, mem, provs):
    t = api.t
    if t % 24 != 18:
        return
    known = set(api.known or [])
    st = api.stock or {}
    kind = None
    if "railways" in known and (st.get("steel", 0) or 0) > 300 and api.res > 4000:
        kind = "rail"
    elif "roads" in known and api.res > 300:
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

def _depots(api, mem, provs):
    t = api.t
    if t < 48 or t % 48 != 18:
        return
    deps = api.depots or {}
    if len(deps) >= 9 or api.res < 300:
        return
    over = False
    for d, info in deps.items():
        cap = info.get("capacity", 30) or 30
        if (info.get("load", 0) or 0) > 0.8 * cap:
            over = True
    if not over and len(deps) >= 3:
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
    can = set(api.can_raise or ["inf", "mil", "rec"])
    bud = api.budget or {}
    net = bud.get("net", api.income) or 0
    dl = bud.get("days_left")
    if net < 0 and dl is not None and dl < 60:
        api.count("rec_pause_budget")
        return
    nrec = sum(1 for u in units if u["type"] == "rec")
    if len(units) >= RECRUIT_CAP and nrec >= 5:
        api.count("rec_cap")
        return
    if nrec >= 5 and (net < 15 or api.res < 5000):
        return
    cyc = ["art", "inf", "inf", "cav", "eng", "inf", "art", "inf", "grn", "mtn"]
    if armour_seen:
        cyc += ["atg", "atg"]
    for _ in range(3):
        if nrec < 5:
            typ = "rec"
        else:
            typ = None
            k = mem.get("cyc", 0)
            for j in range(len(cyc)):
                c = cyc[(k + j) % len(cyc)]
                if c in can:
                    typ = c
                    mem["cyc"] = k + j + 1
                    break
            if typ is None:
                return
        c = (api.unit_costs or {}).get(typ) or {"res": 8, "mp": 9}
        if not _afford(api, c, 5000 if typ != "rec" else 100) or (api.mp or 0) < (c.get("mp", 9) or 0) + 60:
            return
        r = api.cmd("recruit %s 1 P%d" % (typ, api.capital))
        if not str(r).startswith("ok"):
            return
        api.count("recruit_" + typ)
        if typ == "rec":
            nrec += 1

def _trim(api, units, in_op):
    if api.t % 48 != 42:
        return
    bud = api.budget or {}
    net = bud.get("net", 0) or 0
    dl = bud.get("days_left")
    nl = len([u for u in units if u["type"] != "rec"])
    if nl <= TRIM_FLOOR or net >= 0 or (dl is not None and dl > 80):
        return
    border = set((api.border or {}).keys())
    c = [u for u in units if u["id"] not in in_op and not u.get("fighting") and u["type"] in ("inf", "mil")
         and u["state"] in ("ready", "digging") and not u["path"] and u["prov"] not in border
         and not u.get("garrison")]
    c.sort(key=lambda u: (0 if u["type"] == "mil" else 1, u["str"]))
    k = max(1, min(30, nl - TRIM_FLOOR))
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
    if t >= 12:
        for o in (api.offers_in or []):
            if o.get("kind") in ("pact", "alliance"):
                api.cmd("accept %s" % o["id"])
                api.count("pact_in")
            elif o.get("kind") == "trade":
                val = {"res": 1.0, "mp": 0.8, "steel": 1.0, "oil": 0.5, "rare": 2.0, "coal": 2.0, "rubber": 0.5}
                tg = sum(val.get(k, 1) * (v or 0) for k, v in (o.get("they_give") or {}).items() if isinstance(v, (int, float)))
                yg = sum(val.get(k, 1) * (v or 0) for k, v in (o.get("you_give") or {}).items() if isinstance(v, (int, float)))
                if tg >= 1.1 * yg and _afford(api, o.get("you_give") or {}, 20):
                    api.cmd("accept %s" % o["id"])
                else:
                    api.cmd("reject %s" % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
    if t % 24 == 0:
        out = set(o.get("to") for o in (api.offers_out or []))
        sent = mem.setdefault("psent", {})
        wars = set(api.wars or [])
        for f in met:
            if f in out:
                continue
            p = pacts.get(f)
            if p and not p.get("broken_by"):
                e = p.get("ends")
                if e is None or e - t > 90:
                    continue
            per = 48 if (f in wars or f in strong) else 96
            if t - sent.get(f, -999) < per:
                continue
            api.cmd("offer %s pact" % f)
            if f in wars:
                api.cmd("say %s Germania ends its offensive and withdraws to its own land. Peace, and we keep to our borders." % f)
            else:
                api.cmd("say %s Germania offers lasting peace. We have no claims on you." % f)
            sent[f] = t

def _market(api):
    if api.t % 24 != 6 or not api.met:
        return
    st = api.stock or {}
    mk = api.market or {}
    for g, keep in (("oil", 700), ("rubber", 300)):
        have = st.get(g, 0) or 0
        if have > keep + 50:
            pr = (mk.get(g) or {}).get("sell_price", 0) or 0
            if pr >= 2.0:
                n = min(150, int(have - keep))
                if str(api.cmd("sell %s %d" % (g, n))).startswith("ok"):
                    api.count("sell_" + g)
    coal = st.get("coal", 0) or 0
    if coal < 250 and api.res > 8000:
        m = mk.get("coal") or {}
        bp = m.get("buy_price", 99) or 99
        stock = m.get("stock", 0) or 0
        if bp <= 15 and stock > 20:
            n = int(min(150, stock * 0.5))
            if n > 0 and str(api.cmd("buy coal %d" % n)).startswith("ok"):
                api.count("buy_coal")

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
    if not ids:
        return ""
    return api.cmd("front %s max%d" % (",".join(str(i) for i in ids), FRONT_MAX))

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

def _recall(api, mem, units, provs, in_op, garrison):
    if api.t % 12 != 0:
        return
    ids = []
    for u in units:
        i = u["id"]
        if i in in_op or i in garrison:
            continue
        pr = provs.get(u["prov"], {})
        if u["type"] == "rec":
            # spent scouts stuck out of supply come home
            if u.get("explore") and (u.get("rdy", 100) or 0) < 10 and u.get("supplied") is False and not u["path"]:
                api.cmd("move %d P%d" % (i, api.capital))
                api.count("rec_home")
            continue
        if u.get("expand") or u.get("explore") or u.get("garrison"):
            if u.get("expand") and u.get("supplied") is False and pr.get("owner") != "neutral":
                ids.append(i)
            continue
        foreign = pr.get("owner") != "me"
        unsup = not pr.get("supplied", True)
        if foreign and pr.get("owner") == "neutral" and u["path"]:
            continue
        if foreign or (unsup and u.get("supplied") is False):
            if foreign and u.get("front") and not u["path"]:
                ids.append(i)
            elif foreign and not u.get("front"):
                ids.append(i)
            elif unsup:
                ids.append(i)
    if ids:
        if str(_fcmd(api, ids[:300])).startswith("ok"):
            api.count("recall", len(ids[:300]))

def _manage_ops(api, mem, ops, byid, provs, enemy, on, pacts, in_op):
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
            _done(api, ops, key, byid, in_op); continue
        if (f in pacts and not pacts[f].get("broken_by")) or t - op["t0"] > 240 or len(op["inf"]) < 3:
            api.count("op_abort")
            _blacklist(mem, tg, t)
            _done(api, ops, key, byid, in_op); continue
        ph = op["ph"]
        inf = op["inf"]
        e = enemy.get(tg)
        if e:
            ds = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
        else:
            ds = 0 if pr.get("visible") else 150
        if ph != "go" and ds > op.get("ds0", 0) * 1.5 + 100:
            api.count("op_reinforced")
            _blacklist(mem, tg, t)
            _done(api, ops, key, byid, in_op); continue
        if ph == "gather":
            at = [i for i in inf if byid[i]["prov"] == op["asg"].get(str(i)) and not byid[i]["path"]]
            if len(at) >= 0.85 * len(inf) or t - op["t0"] > 72:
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
                op["ph"] = "siege"; op["t1"] = t
        elif ph == "siege":
            redo = [i for i in inf if not byid[i]["path"] and byid[i]["prov"] == op["asg"].get(str(i))
                    and byid[i]["state"] != "preparing" and _bon(byid[i]) <= 0 and byid[i].get("plan") != tg]
            if redo:
                _prep(api, op, byid, redo)
            n = float(len(inf))
            bon = sum(_bon(byid[i]) for i in inf) / n
            rd = sum(byid[i]["rdy"] for i in inf) / 100.0 / n
            ast = sum(byid[i]["str"] for i in inf)
            heavy = sum(1 for i in inf if byid[i]["type"] in ("eng", "arm", "art")) / n
            dirs = len(set(op["asg"].get(str(i)) for i in inf))
            p = _pwin(api, ast, ds, pr, bon, rd, heavy, dirs)
            age = t - op["t1"]
            go = False
            if rd >= 0.65 and age >= 24:
                if ds <= 40:
                    go = True
                elif bon >= 35 and p >= 0.7 and ast >= 5 * ds:
                    go = True
            if go:
                api.cmd("move %s P%d" % (",".join(str(i) for i in inf), tg))
                api.count("op_launch")
                op["ph"] = "go"; op["t2"] = t
            elif age >= 96:
                api.count("op_timeout")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op)
        elif ph == "go":
            avg = sum(byid[i]["str"] for i in inf) / float(len(inf))
            if t - op["t2"] > 36 or avg < 55:
                api.count("op_fail")
                _blacklist(mem, tg, t)
                _done(api, ops, key, byid, in_op); continue

def _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, garrison):
    t = api.t
    maxops = 2
    if len(ops) >= maxops:
        return
    caps = set((api.enemy_capitals or {}).values())
    edep = set((api.enemy_depots or {}).keys())
    bl = mem.get("bl", {})
    tb = set(op["b"] for op in ops.values())
    seen = {}
    for a in (api.border or {}):
        pa = provs.get(a)
        if not pa or pa.get("owner") != "me" or not pa.get("supplied", True):
            continue
        if (pa.get("stock", 0) or 0) < 300:
            continue
        for b in pa.get("nbrs", []):
            if b in tb:
                continue
            if t - bl.get(str(b), -9999) < 480:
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
        if pb.get("harsh"):
            continue
        fort = pb.get("fort", 0) or 0
        if fort >= 2:
            continue
        e = enemy.get(b)
        if e is None and not pb.get("visible"):
            continue
        ds = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.4) if e else 0
        if ds > 250:
            continue
        td = _td(pb)
        val = (pb.get("y", 0) or 0) + 2 * (pb.get("steel", 0) or 0) + 2 * (pb.get("oil", 0) or 0) \
            + 3 * (pb.get("rare", 0) or 0) + (4 if pb.get("city") else 0)
        if b in caps:
            val += 80
        if b in edep:
            val += 60
        sc = val - ds / 30.0 - 6 * (td - 1.0) - 6 * fort + 5 * min(3, len(srcs))
        cands.append((-sc, b, srcs, ds))
    if not cands:
        api.count("ops_nocand")
        return
    cands.sort(key=lambda z: z[0])
    pool = [u for u in units if u["id"] not in in_op and u["id"] not in garrison and not u.get("expand")
            and not u.get("explore") and not u.get("garrison")
            and (u.get("front") or (not u["path"] and u["state"] == "ready"))
            and u["str"] >= 80 and u["rdy"] >= 65 and not u.get("fighting") and u.get("dom", 0) == 0
            and u["state"] not in ("routing", "shaken", "refitting")
            and (u["type"] in ASLT)]
    for _, b, srcs, ds in cands[:5]:
        if len(ops) >= maxops:
            break
        pb = provs[b]
        srcs = sorted(srcs, key=lambda a: -((provs[a].get("stock", 0) or 0)))[:3]
        pts = [(a, provs[a].get("x", 0) or 0, provs[a].get("y0", 0) or 0) for a in srcs]
        near_i = []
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
            if best is None or best[0] > 30:
                continue
            near_i.append((best[0], best[1], u))
        near_i.sort(key=lambda z: z[0])
        fm = 1.0 + 0.25 * (pb.get("fort", 0) or 0)
        td = _td(pb) + (0.25 if pb.get("city") else 0)
        need = max(6.0 * ds * fm * td, 500)
        need = min(need, 6000)
        pick = []; s = 0
        for d, a, u in near_i:
            if s >= need or len(pick) >= 60:
                break
            pick.append((a, u)); s += u["str"]
        if len(pick) < 5 or s < need:
            api.count("op_short")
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
        api.count("op_new")
        ops[str(b)] = {"b": b, "inf": [u["id"] for a, u in pick], "art": [],
                       "rec": [], "asg": asg, "t0": t, "ph": "gather", "ds0": ds}

def _refit(api, units):
    if api.t % 48 != 30 or (api.old_units or 0) <= 0 or api.res < 1500:
        return
    stt = api.stats or {}
    inf = stt.get("inf") or {}
    inf_ok = (inf.get("atk", 0) or 0) >= 0.74 or (inf.get("dfn", 0) or 0) >= 1.0
    kinds = set(u["type"] for u in units if u.get("old") and u["type"] != "rec")
    for ty in kinds:
        if ty == "inf" and not inf_ok:
            continue
        r = api.cmd("refit old:%s" % ty)
        if str(r).startswith("ok"):
            api.count("refit_" + ty)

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
    last = mem.get("lastcall", 1800)
    why = None
    if nd < pd and t - last > 300:
        why = "a depot was lost (%d -> %d), provinces %d peak %d" % (pd, nd, nown, peak)
    elif peak > 30 and nown < 0.75 * peak and t - last > 1500:
        why = "land shrank to %d from peak %d" % (nown, peak)
    elif t - last > 12000 and t > 14000:
        why = "periodic review at t%d year %d, provinces %d, age %s, res %d" % (t, api.year, nown, api.age, api.res)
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
    try:
        strong = _strong(api)
    except Exception:
        strong = set()
    ops = mem.setdefault("ops", {})
    byid = {}
    for u in units:
        byid[u["id"]] = u
    for k in list(ops.keys()):
        if "inf" not in ops[k]:
            del ops[k]
    in_op = set()
    if not mem.get("v3"):
        mem["v3"] = t
        mem["ecof"] = {}
        mem["far"] = []
        # expand units heading for far-off land go back to the front
        ids = [u["id"] for u in units if u.get("expand") and u.get("supplied") is False]
        if ids:
            _fcmd(api, ids)
    for op in ops.values():
        for i in op["inf"] + op["art"] + op.get("rec", []):
            in_op.add(int(i))
    garrison = set(mem.get("gar", []))

    armour_seen = False
    for e in enemy.values():
        ty = e.get("types") or {}
        if isinstance(ty, dict) and (ty.get("arm") or ty.get("hvt") or ty.get("mec")):
            armour_seen = True
            break

    try: _callhome(api, mem)
    except Exception: api.count("err_call")
    try: _research(api)
    except Exception: api.count("err_research")
    try: _policies(api, mem)
    except Exception: api.count("err_policy")
    try: _economy(api, mem, provs)
    except Exception: api.count("err_econ")
    try: _links(api, mem, provs)
    except Exception: api.count("err_links")
    try: _depots(api, mem, provs)
    except Exception: pass
    try: _recruit(api, mem, units, armour_seen)
    except Exception: api.count("err_recruit")
    try: _trim(api, units, in_op)
    except Exception: api.count("err_trim")
    try: _diplomacy(api, mem, provs, strong)
    except Exception: api.count("err_dip")
    try: _market(api)
    except Exception: api.count("err_market")
    try: _refit(api, units)
    except Exception: api.count("err_refit")

    try:
        if mem.get("fr2", 0) == 0 or t % 96 == 0:
            fids = [u["id"] for u in units if u.get("front") and u["id"] not in in_op]
            if fids:
                _fcmd(api, fids)
            mem["fr2"] = 1
    except Exception: api.count("err_front")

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

    claimed = mem.setdefault("claim", {})
    try:
        for k in list(claimed.keys()):
            pr = provs.get(int(k), {})
            if pr.get("owner") != "neutral" or t - claimed[k][1] > 120 or claimed[k][0] not in byid:
                del claimed[k]
        targ = []
        for a in (api.neutral_border or []):
            pa = provs.get(a, {})
            if not pa.get("supplied"):
                continue
            for b in pa.get("nbrs", []):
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
                and not u.get("garrison") and u["str"] >= 60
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
            if best and best[0] < 20:
                u = best[1]
                if str(api.cmd("move %d P%d" % (u["id"], b))).startswith("ok"):
                    claimed[str(b)] = (u["id"], t)
                    free.remove(u)
    except Exception:
        pass
    busyc = set(v[0] for v in claimed.values())

    try: _manage_ops(api, mem, ops, byid, provs, enemy, on, pacts, in_op)
    except Exception: api.count("err_ops")
    try: _new_ops(api, mem, ops, units, provs, enemy, on, pacts, in_op, garrison)
    except Exception: api.count("err_newops")
    try: _recall(api, mem, units, provs, in_op | busyc, garrison)
    except Exception: api.count("err_recall")

    try:
        nexp = sum(1 for u in units if u.get("expand"))
        cap_exp = 30
        can_expand = bool(api.neutral_border)
        idle_front = []
        for u in units:
            i = u["id"]
            if i in in_op or i in garrison or i in busyc:
                continue
            if u.get("explore") or u.get("front") or u.get("expand") or u.get("garrison"):
                continue
            if u["path"] or u["state"] in ("routing", "shaken", "preparing", "assault", "refitting"):
                continue
            if u["type"] == "rec":
                if api.unexplored and (u.get("rdy", 0) or 0) >= 50:
                    api.cmd("explore %d" % i)
                else:
                    idle_front.append(i)
                continue
            if can_expand and nexp < cap_exp and u["type"] in ("cav", "inf", "mil", "mot", "mtn", "mec"):
                api.cmd("expand %d" % i)
                nexp += 1
            else:
                idle_front.append(i)
        if idle_front:
            _fcmd(api, idle_front)
    except Exception:
        pass
```
