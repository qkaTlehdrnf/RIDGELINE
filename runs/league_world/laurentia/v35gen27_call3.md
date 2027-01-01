The treasury is at -65 with net -56 a day and 917 units, so this file stops all new unit growth and sheds upkeep. Recruiting now needs a treasury of at least 1500 and a positive net. Shedding disbands ready units that stand outside the border line (rear reserve, including surplus front units, but not garrisons, expanders, explorers, or units in restless provinces), most expensive upkeep and furthest from the capital first: 60 every 12 hours in debt, 30 otherwise, and it stops once net and treasury are back above zero. The front is capped at 16 units per border province so the surplus waits in the rear and is shed. Sales of steel, coal, oil and rubber go deeper while in debt. Research, refits, development, and depots keep their existing treasury gates. Garrisons, rotation and attacks are unchanged, so the army is kept for the final score.

```python
RESEARCH = ["farming", "mining", "logistics", "conscription", "drilling",
            "inf.weapons", "art.weapons", "arm.weapons", "atg.weapons",
            "inf.protection", "industry", "mot.mobility",
            "drill", "medicine", "discipline", "fieldworks", "staffwork",
            "arm.protection", "mtn.weapons", "grn.weapons", "rkt.weapons",
            "hvt.weapons", "mot.weapons", "refining", "mec.weapons"]

DISCOVERIES = ["iron_working", "horse_riding", "siege_engines", "masonry",
               "roads", "galleys", "stirrup", "pikes_crossbows", "hillmen",
               "crop_rotation", "trebuchet", "castles", "sailing",
               "gunpowder", "matchlock", "banking", "navigation",
               "dragoons", "grenadiers", "steam_power", "rifling",
               "field_engineering", "steel_guns", "railways", "combustion",
               "machine_guns", "ironclads", "tanks", "anti_tank_guns",
               "heavy_artillery", "flight", "bombers", "submarines",
               "dreadnoughts", "mechanisation", "heavy_armour",
               "rocket_artillery", "assault_rifles", "jet_engines",
               "carriers", "rocketry", "satellites", "ballistic_missiles",
               "guided_weapons", "composite_armour", "ships_of_the_line",
               "irrigation", "sanitation", "vaccination", "public_schooling",
               "fertiliser", "antibiotics", "green_revolution", "contraception"]
DISC_SET = set(DISCOVERIES)

MIX_LOW = [("inf", 0.30), ("mil", 0.04), ("mtn", 0.08), ("grn", 0.07),
           ("art", 0.12), ("atg", 0.06), ("arm", 0.08), ("mot", 0.06),
           ("rkt", 0.06), ("eng", 0.05), ("cav", 0.03), ("rec", 0.03),
           ("hvt", 0.02)]

MIX_HIGH = [("inf", 0.24), ("mil", 0.03), ("mtn", 0.08), ("grn", 0.07),
            ("art", 0.14), ("atg", 0.08), ("arm", 0.10), ("mot", 0.06),
            ("rkt", 0.07), ("eng", 0.05), ("cav", 0.02), ("rec", 0.03),
            ("hvt", 0.04)]

HEAVY = ("arm", "hvt", "art", "atg", "rkt", "eng")
BUSY = ("moving", "routing", "shaken", "pinned", "preparing", "assault")
RESERVE = 150
VALUE = {"res": 1.0, "steel": 3.0, "oil": 3.0, "rare": 6.0, "rubber": 1.0, "mp": 0.0}
MAX_DEPOTS = 6
UNIT_CAP_MAX = 2400
ECO_WORKS = 10
HOLD_TIME = 300
GARRISON_MAX = 90
OVER_LIMIT = 0.3
SHED_RES = 300
FRONT_MAX = 16


def _int(x):
    if isinstance(x, bool):
        return None
    if isinstance(x, int):
        return x
    if isinstance(x, float):
        return int(x)
    if isinstance(x, str):
        d = "".join(ch for ch in x if ch.isdigit())
        return int(d) if d else None
    if isinstance(x, dict):
        return _int(x.get("id"))
    return None


def _f(d, k):
    try:
        return float(d.get(k, 0) or 0)
    except Exception:
        return 0.0


def _over(api):
    try:
        return float((api.people or {}).get("over", 0) or 0)
    except Exception:
        return 0.0


def _vals(api):
    st = api.stock or {}
    v = dict(VALUE)
    if _f(st, "oil") > 2000:
        v["oil"] = 0.5
    if _f(st, "rare") > 2000:
        v["rare"] = 0.5
    if _f(st, "rubber") > 2000:
        v["rubber"] = 0.5
    return v


def _value(d, vals=None):
    vals = vals or VALUE
    s = 0.0
    for k, v in (d or {}).items():
        try:
            s += vals.get(k, 1.0) * float(v)
        except Exception:
            pass
    return s


def _can_pay(api, d):
    st = api.stock or {}
    for k, v in (d or {}).items():
        if k == "mp":
            continue
        try:
            if _f(st, k) < float(v or 0):
                return False
        except Exception:
            return False
    return True


def _enemy_at(enemy, q):
    return enemy.get(q) or enemy.get("P%d" % q) or {}


def _afloat(u):
    return bool(u.get("at_sea")) or u.get("dom", 0) != 0


def _gname(p):
    return "gx" + "".join(chr(ord("a") + int(ch)) for ch in str(p))


def _pact_active(api, name, t):
    p = (api.pacts or {}).get(name)
    if not p or p.get("broken_by"):
        return False
    ends = p.get("ends")
    return ends is None or ends > t


def _mix(api):
    st = api.stock or {}
    if _f(st, "steel") >= 300 and _f(st, "oil") >= 100:
        return MIX_HIGH
    return MIX_LOW


def _recruit_city(api):
    cities = []
    for c in (api.cities or []):
        ci = _int(c)
        if ci is not None:
            cities.append(ci)
    if not cities:
        return api.capital
    cd = api.city_dist or {}
    safe = []
    for c in cities:
        d = cd.get(c)
        if d is None or d >= 2:
            safe.append(c)
    pool = safe or cities
    if api.capital in pool:
        return api.capital
    return pool[0]


def _diplomacy(api, m):
    t = api.t
    vals = _vals(api)
    done = m.setdefault("answered", {})
    if len(done) > 400:
        done.clear()
    for o in list(api.offers_in or []):
        oid = o.get("id")
        if oid is None or str(oid) in done:
            continue
        kind = o.get("kind")
        if kind == "pact":
            api.cmd("accept %s" % oid)
        elif kind == "trade":
            give = o.get("you_give") or {}
            get = o.get("they_give") or {}
            if "mp" in give or not _can_pay(api, give) or _value(get, vals) < _value(give, vals):
                api.cmd("reject %s" % oid)
            else:
                api.cmd("accept %s" % oid)
        else:
            continue
        done[str(oid)] = t
    pacts = api.pacts or {}
    sent = m.setdefault("pact_sent", {})
    outs = set()
    for o in list(api.offers_out or []):
        outs.add(o.get("to"))
    for f in list(api.met or []):
        if _pact_active(api, f, t) and (pacts.get(f) or {}).get("ends") is None:
            continue
        if _pact_active(api, f, t) and (pacts.get(f) or {}).get("ends", 0) > t + 12:
            continue
        if f in outs:
            continue
        if t - sent.get(f, -999) < 48:
            continue
        api.cmd("offer %s pact 480" % f)
        sent[f] = t


def _surplus_trade(api, m):
    t = api.t
    if t - m.get("trade_t", -999) < 240:
        return
    st = api.stock or {}
    what = None
    for k in ("oil", "rare", "rubber"):
        if _f(st, k) >= 3000:
            what = k
            break
    if what is None:
        return
    outs = set(o.get("to") for o in (api.offers_out or []))
    sent = 0
    for f in list(api.met or []):
        if sent >= 3:
            break
        if f in outs:
            continue
        r = api.cmd("offer %s trade 300 %s for 150 res" % (f, what))
        if str(r).startswith("ok"):
            sent += 1
            api.count("surplus_trade")
    if sent:
        m["trade_t"] = t


def _sell_surplus(api, m):
    t = api.t
    if t - m.get("sell_t", -999) < 24:
        return
    st = api.stock or {}
    if _f(st, "res") >= 3000:
        return
    if _f(st, "res") < 0:
        keep = (("steel", 400), ("coal", 400), ("oil", 250), ("rare", 100), ("rubber", 100))
    else:
        keep = (("steel", 600), ("coal", 600), ("oil", 300), ("rare", 100), ("rubber", 150))
    sold = False
    for good, k in keep:
        extra = int(_f(st, good) - k)
        if extra < 100:
            continue
        r = api.cmd("sell %s %d" % (good, min(extra, 1500)))
        if str(r).startswith("ok"):
            sold = True
            api.count("sell_" + good)
    if sold:
        m["sell_t"] = t


def _thin(api, m):
    if m.get("thin_set"):
        return
    st = api.stock or {}
    bud = api.budget or {}
    if _f(st, "res") >= 0 and _f(bud, "net_after_training") >= 0:
        return
    r = api.cmd("front land max%d" % FRONT_MAX)
    if str(r).startswith("ok"):
        m["thin_set"] = True
        api.count("front_cap")


def _recruit(api, counts, total):
    t = api.t
    st = api.stock or {}
    bud = api.budget or {}
    res = _f(st, "res")
    mp = float(api.mp or 0)
    steel = _f(st, "steel")
    oil = _f(st, "oil")
    rare = _f(st, "rare")
    inc_day = _f(bud, "income")
    net_after = _f(bud, "net_after_training")
    try:
        share = float(bud.get("upkeep_share", 0) or 0)
    except Exception:
        share = 0.0
    if share > 0.35 or res < 1500:
        return 0
    if net_after < max(60.0, 0.15 * inc_day):
        return 0
    cap = 150 + 15 * (t // 24) + int(max(0.0, res - 6000.0) // 150)
    cap = min(cap, UNIT_CAP_MAX)
    if total >= cap:
        return 0
    mix = _mix(api)
    city = _recruit_city(api)
    done = 0
    for _ in range(30):
        best = None
        bestdef = -1e9
        for typ, frac in mix:
            c = api.unit_costs.get(typ)
            if not c:
                continue
            if (res < _f(c, "res") + RESERVE or mp < _f(c, "mp")
                    or steel < _f(c, "steel") or oil < _f(c, "oil")
                    or rare < _f(c, "rare")):
                continue
            deficit = frac * (total + 1) - counts.get(typ, 0)
            if deficit > bestdef:
                bestdef = deficit
                best = typ
        if best is None:
            break
        r = api.cmd("recruit %s P%d" % (best, city))
        if not str(r).startswith("ok"):
            break
        c = api.unit_costs[best]
        res -= _f(c, "res")
        mp -= _f(c, "mp")
        steel -= _f(c, "steel")
        oil -= _f(c, "oil")
        rare -= _f(c, "rare")
        counts[best] = counts.get(best, 0) + 1
        total += 1
        done += 1
        if total >= cap:
            break
    return done


def _research(api):
    running = api.research or []
    st = api.stock or {}
    tree = api.tree or {}
    names = [r[0] for r in running if r]
    disc_running = any(n in DISC_SET or n in tree for n in names if n not in RESEARCH)
    up_running = sum(1 for n in names if n in RESEARCH or n not in tree)
    if not disc_running:
        cands = []
        for i, d in enumerate(DISCOVERIES):
            info = tree.get(d)
            if info and info.get("status") == "open":
                cands.append((-_f(info, "seeped"), i, d, info))
        for k, info in tree.items():
            if k not in DISC_SET and info and info.get("status") == "open":
                cands.append((-_f(info, "seeped"), 999, k, info))
        cands.sort()
        for _, _, d, info in cands:
            cost = info.get("cost") or {}
            if _f(st, "res") - _f(cost, "res") < 150:
                continue
            if str(api.cmd("research %s" % d)).startswith("ok"):
                break
    if up_running >= 1 or len(names) >= 2:
        return
    hoard = _f(st, "oil") > 2000 or _f(st, "rare") > 2000
    keep = 60 if hoard else 200
    for line in RESEARCH:
        info = api.tech.get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        if any(_f(st, k) < _f(cost, k) for k in ("res", "steel", "oil", "rare")):
            continue
        if _f(st, "res") - _f(cost, "res") < keep:
            continue
        if str(api.cmd("research %s" % line)).startswith("ok"):
            return


def _economy(api, m):
    t = api.t
    if t - m.get("eco_t", -999) < 12:
        return
    st = api.stock or {}
    res = _f(st, "res")
    if res < 2500:
        return
    eco = api.economy or {}
    works = eco.get("works") or []
    busy = set()
    for w in works:
        try:
            busy.add(_int(w[1]))
        except Exception:
            pass
    eco_cap = ECO_WORKS + min(20, int(res // 100000))
    slots = eco_cap - len(works)
    if slots <= 0:
        return
    m["eco_t"] = t
    bad = m.setdefault("eco_bad", {})
    provs = eco.get("provs") or []
    tried = 0
    for pr in provs:
        if slots <= 0 or tried >= 10:
            break
        p = _int(pr.get("prov"))
        if p is None or p in busy:
            continue
        if not pr.get("can_dev"):
            continue
        if _f(pr, "dev") + 1 > _f(pr, "room") or _f(pr, "dev") >= 6:
            continue
        if t - bad.get(("d", p), -999) < 240:
            continue
        tried += 1
        r = api.cmd("develop P%d" % p)
        if str(r).startswith("ok"):
            slots -= 1
            busy.add(p)
            api.count("develop")
        else:
            bad[("d", p)] = t
    steel = _f(st, "steel")
    if slots <= 0 or steel < 400:
        return
    for pr in provs:
        if slots <= 0 or tried >= 14:
            break
        p = _int(pr.get("prov"))
        if p is None or p in busy:
            continue
        if not pr.get("can_infra") or _f(pr, "infra") >= 3:
            continue
        if t - bad.get(("i", p), -999) < 240:
            continue
        tried += 1
        r = api.cmd("build P%d" % p)
        if str(r).startswith("ok"):
            slots -= 1
            busy.add(p)
            api.count("build")
        else:
            bad[("i", p)] = t


def _depots(api, m):
    t = api.t
    if not m.get("capw"):
        m["capw"] = True
        api.cmd("depot P%d 6" % api.capital)
    if t - m.get("dep_t", -999) < 36:
        return
    deps = api.depots or {}
    if len(deps) >= MAX_DEPOTS:
        return
    over = False
    for k, d in deps.items():
        cap = _f(d, "capacity")
        load = _f(d, "load")
        if load > 25 or (cap > 0 and load > 0.7 * cap):
            over = True
    if not over:
        return
    st = api.stock or {}
    if _f(st, "res") < 400:
        return
    have = [_int(k) for k in deps.keys()]
    have = [h for h in have if h is not None]
    hpts = []
    for h in have:
        pr = api.provs.get(h) or {}
        try:
            hpts.append((float(pr.get("x", 0) or 0), float(pr.get("y0", 0) or 0)))
        except Exception:
            pass
    best = None
    for p, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if pr.get("city") or p in have:
            continue
        nown = 0
        bad_nb = False
        for n in pr.get("nbrs", []):
            npv = api.provs.get(_int(n))
            if npv is None:
                bad_nb = True
                break
            own = npv.get("owner")
            if own == "me":
                nown += 1
            else:
                bad_nb = True
                break
        if bad_nb or nown < 3:
            continue
        try:
            x = float(pr.get("x", 0) or 0)
            y = float(pr.get("y0", 0) or 0)
        except Exception:
            continue
        dmin = 1e9
        for hx, hy in hpts:
            dmin = min(dmin, abs(x - hx) + abs(y - hy))
        if not hpts:
            dmin = 0.0
        score = dmin + 0.5 * nown
        if best is None or score > best[0]:
            best = (score, p)
    if best is None:
        return
    r = api.cmd("depot P%d 0.3" % best[1])
    if str(r).startswith("ok"):
        m["dep_t"] = t
        api.count("depot_open")


def _refit(api, units, m):
    if not (api.old_units or 0):
        return
    t = api.t
    rc = api.refit_cost or {}
    bad = m.setdefault("refit_bad", {})
    border = set(_int(k) for k in (api.border or {}).keys())
    st = api.stock or {}
    res = _f(st, "res")
    steel = _f(st, "steel")
    oil = _f(st, "oil")
    rare = _f(st, "rare")
    ids = []
    for u in units:
        if not u.get("old") or u.get("path") or u.get("fighting"):
            continue
        uid = u.get("id")
        if t - bad.get(uid, -999) < 240:
            continue
        if _afloat(u) or not u.get("supplied", True):
            continue
        prov = _int(u.get("prov"))
        pv = api.provs.get(prov) or {}
        if pv.get("owner") != "me" or not pv.get("supplied"):
            continue
        if prov in border:
            continue
        if u.get("state") != "ready":
            continue
        if u.get("rdy", 0) < 50 or u.get("str", 0) < 50:
            continue
        c = rc.get(u.get("type"))
        if not c:
            continue
        if (res - _f(c, "res") < 150 or steel < _f(c, "steel")
                or oil < _f(c, "oil") or rare < _f(c, "rare")):
            continue
        res -= _f(c, "res")
        steel -= _f(c, "steel")
        oil -= _f(c, "oil")
        rare -= _f(c, "rare")
        ids.append(uid)
        if len(ids) >= 240:
            break
    for i in range(0, len(ids), 25):
        chunk = ids[i:i + 25]
        r = api.cmd("refit " + ",".join(str(x) for x in chunk))
        if not str(r).startswith("ok"):
            for x in chunk:
                bad[x] = t


def _rotate(api, units, m):
    t = api.t
    if t - m.get("rot_t", -999) < 48:
        return
    old = [u for u in units if u.get("old")]
    if len(old) < 60:
        return
    border = set(_int(k) for k in (api.border or {}).keys())
    target = None
    best = -1
    for p, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or p in border:
            continue
        score = 0
        for n in pr.get("nbrs", []):
            if (api.provs.get(_int(n)) or {}).get("owner") == "me":
                score += 1
        if score > best:
            best = score
            target = p
    if target is None:
        return
    hold = m.setdefault("hold", {})
    ids = []
    for u in old:
        if len(ids) >= 40:
            break
        if u.get("path") or u.get("fighting") or _afloat(u):
            continue
        if u.get("state") != "ready" or u.get("str", 0) < 50:
            continue
        if _int(u.get("prov")) not in border:
            continue
        ids.append(u["id"])
    if ids:
        r = api.cmd("move %s P%d" % (",".join(str(x) for x in ids), target))
        if str(r).startswith("ok"):
            for x in ids:
                hold[x] = t
            m["rot_t"] = t
            api.count("rotate", len(ids))


def _attack(api, units, m):
    t = api.t
    prep = m.setdefault("prep", {})
    provs = api.provs
    enemy = api.enemy or {}
    owners = api.owner_name or {}
    byprov = {}
    for u in units:
        if u.get("type") == "rec" or _afloat(u):
            continue
        byprov.setdefault(_int(u.get("prov")), []).append(u)

    for p in list(prep.keys()):
        ent = prep[p]
        q = ent["q"]
        lst = [u for u in byprov.get(p, []) if u.get("plan", -1) == q]
        if not lst:
            del prep[p]
            continue
        ready = (t - ent["t"] >= 12) or any(u.get("bonus", 0) >= 30 for u in lst)
        if ready:
            e = _enemy_at(enemy, q)
            es = float(e.get("str", 0) or 0)
            ms = sum(u.get("str", 0) for u in lst)
            ids = ",".join(str(u["id"]) for u in lst)
            if es > 0 and ms < es * 3.0:
                api.cmd("hold %s" % ids)
            else:
                r = api.cmd("move %s P%d" % (ids, q))
                if str(r).startswith("ok"):
                    api.count("attack_launch")
            del prep[p]

    if len(prep) >= 2 or _over(api) >= OVER_LIMIT:
        return

    world_mean = _f(api.people or {}, "world_mean")
    best = None
    for praw in list(api.border.keys()):
        p = _int(praw)
        if p is None or p in prep:
            continue
        pr = provs.get(p)
        if not pr:
            continue
        lst = [u for u in byprov.get(p, [])
               if u.get("str", 0) >= 60 and not u.get("path")
               and u.get("state") not in BUSY and not u.get("dry")
               and u.get("supplied", True) and not u.get("garrison")]
        if len(lst) < 8:
            continue
        avg_rdy = sum(u.get("rdy", 0) for u in lst) / float(len(lst))
        if avg_rdy < 80:
            continue
        ms = sum(u.get("str", 0) for u in lst)
        for qraw in pr.get("nbrs", []):
            q = _int(qraw)
            if q is None:
                continue
            e = _enemy_at(enemy, q)
            if not e:
                continue
            owner = owners.get(q)
            if owner and _pact_active(api, owner, t):
                continue
            qp = provs.get(q) or {}
            if qp.get("owner") == "me":
                continue
            if int(qp.get("fort", 0) or 0) > 1:
                continue
            if world_mean > 0 and _f(qp, "people") > 2.0 * world_mean:
                continue
            es = float(e.get("str", 0) or 0)
            if ms < es * 3.0:
                continue
            score = ms / max(es, 1.0)
            if best is None or score > best[0]:
                best = (score, p, q, lst)

    if best is not None:
        _, p, q, lst = best
        ids = ",".join(str(u["id"]) for u in lst)
        api.cmd("group %s %s" % (_gname(p), ids))
        r = api.cmd("prepare %s P%d" % (ids, q))
        if str(r).startswith("ok"):
            prep[p] = {"q": q, "t": t}
            api.count("attack_prepare")


def _garrison(api, units, m):
    pe = api.people or {}
    restless = pe.get("restless") or []
    need_total = 0
    for p, pr in api.provs.items():
        if pr.get("owner") != "me":
            continue
        try:
            need_total += max(0, int(pr.get("garrison_need", 0) or 0))
        except Exception:
            pass
    if not restless and need_total <= 0:
        return
    want = min(GARRISON_MAX, max(len(restless) * 2 + 10, need_total))
    have = sum(1 for u in units if u.get("garrison"))
    if have >= want:
        return
    border = set(_int(k) for k in (api.border or {}).keys())
    cand = []
    for u in units:
        if have + len(cand) >= want:
            break
        if u.get("type") not in ("mil", "inf", "mtn", "cav", "grn"):
            continue
        if (u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison")
                or u.get("path") or u.get("fighting") or _afloat(u)):
            continue
        if u.get("state") != "ready" or u.get("str", 0) < 30:
            continue
        prov = _int(u.get("prov"))
        if prov in border:
            continue
        cand.append(u["id"])
    for i in range(0, len(cand), 25):
        api.cmd("garrison " + ",".join(str(x) for x in cand[i:i + 25]))


def _shed(api, units, m):
    t = api.t
    if t - m.get("shed_t", -999) < 12:
        return
    bud = api.budget or {}
    st = api.stock or {}
    net = _f(bud, "net_after_training")
    res = _f(st, "res")
    if net >= 0 and res >= SHED_RES:
        return
    cap = 60 if res < 0 else 30
    border = set(_int(k) for k in (api.border or {}).keys())
    upk = bud.get("upkeep_per_unit") or {}
    cands = []
    for u in units:
        if (u.get("expand") or u.get("explore") or u.get("garrison") or u.get("path")
                or u.get("fighting") or _afloat(u)):
            continue
        if u.get("state") != "ready" or u.get("type") == "rec":
            continue
        p = _int(u.get("prov"))
        if p is None or p in border:
            continue
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me" or _f(pr, "unrest") > 0.2:
            continue
        dist = _f(pr, "cap_dist")
        cands.append((-_f(upk, u.get("type")), -dist, u.get("id")))
    cands.sort()
    ids = [c[2] for c in cands[:cap] if c[2] is not None]
    if not ids:
        return
    r = api.cmd("disband " + ",".join(str(x) for x in ids))
    if str(r).startswith("ok"):
        m["shed_t"] = t
        api.count("shed", len(ids))


def _assign(api, units, m):
    t = api.t
    hold = m.setdefault("hold", {})
    budget = 80
    over = _over(api)
    neutral = bool(api.neutral_border) and over <= 0.0
    can_explore = bool(api.unexplored) and over <= 0.0
    buckets = {"expand": [], "front": [], "explore": []}
    for u in units:
        if budget <= 0:
            break
        if u.get("path") or u.get("fighting") or _afloat(u):
            continue
        if u.get("state") not in ("ready", "refitting"):
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
            continue
        uid = u.get("id")
        if uid in hold:
            if u.get("old") and t - hold[uid] < HOLD_TIME:
                continue
            hold.pop(uid, None)
        typ = u.get("type")
        if typ == "rec":
            if can_explore:
                buckets["explore"].append(uid)
            continue
        if u.get("str", 0) < 50:
            continue
        if typ in HEAVY or not neutral or uid % 5 >= 4:
            buckets["front"].append(uid)
        else:
            buckets["expand"].append(uid)
    for verb in ("explore", "expand", "front"):
        ids = buckets[verb]
        for i in range(0, len(ids), 25):
            if budget <= 0:
                return
            chunk = ",".join(str(x) for x in ids[i:i + 25])
            api.cmd("%s %s" % (verb, chunk))
            budget -= 1


def _people(api, m):
    pe = api.people or {}
    ch = pe.get("can_choose") or {}
    if not m.get("health_set") and "public" in (ch.get("health") or []):
        api.cmd("policy health public")
        m["health_set"] = True
    if not m.get("family_set") and "equality" in (ch.get("family") or []):
        api.cmd("policy family equality")
        m["family_set"] = True


def tick(api):
    m = api.mem
    units = list(api.units or [])
    counts = {}
    for u in units:
        typ = u.get("type")
        counts[typ] = counts.get(typ, 0) + 1
    for step in (
        lambda: _diplomacy(api, m),
        lambda: _surplus_trade(api, m),
        lambda: _sell_surplus(api, m),
        lambda: _thin(api, m),
        lambda: _depots(api, m),
        lambda: _economy(api, m),
        lambda: _people(api, m),
        lambda: _garrison(api, units, m),
        lambda: _recruit(api, counts, len(units)),
        lambda: _research(api),
        lambda: _refit(api, units, m),
        lambda: _rotate(api, units, m),
        lambda: _attack(api, units, m),
        lambda: _shed(api, units, m),
        lambda: _assign(api, units, m),
    ):
        try:
            step()
        except Exception:
            pass
    m["calls"] = m.get("calls", 0) + 1
```
