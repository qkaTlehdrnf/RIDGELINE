Year 600 check-in: the treasury is negative (-19 res at step-in, -26 in the status line) and net income is -7 a day, with 623 units, 437 of them on the old infantry model and no refit affordable. Upkeep and supply burn are the drain. The existing disband rule never fires in the ancient age because it waits for armour units. The pacts with amazonia, andea and cascadia are in force, so I keep the front where it faces land without a pact. While the purse is negative, the new _shed sends 40 surplus inf and mil home every 24 hours, never below 420 units, and never from provinces that touch a non-pact faction or neutral land. Recruitment caps drop to 500 (800 when rich) so the army does not regrow before income recovers. Everything else is kept.

```python
RES_RESERVE = 150
MP_RESERVE = 40
MAX_UNITS = 500
MAX_UNITS_RICH = 800
UPKEEP_CAP = 0.20
REC_SHARE_CAP = 0.03
REC_FLOOR = 20
LOAD_CAP = 0.95
LOAD_DEPOT = 0.6
POL_GAP = 24

TYPE_MIX = {
    "inf": 0.18, "cav": 0.06, "art": 0.10, "atg": 0.04,
    "eng": 0.04, "arm": 0.05, "mot": 0.05, "rec": 0.02, "mtn": 0.05,
    "grn": 0.06, "rkt": 0.04, "hvt": 0.06, "mec": 0.08,
}

DISC_ORDER = [
    "iron_working", "roads", "irrigation", "crop_rotation", "masonry",
    "horse_riding", "siege_engines", "pikes_crossbows", "galleys",
    "trebuchet", "stirrup", "hillmen", "castles", "sailing", "gunpowder",
    "banking", "matchlock", "navigation", "grenadiers", "dragoons",
    "steam_power", "ships_of_the_line", "sanitation", "railways", "rifling",
    "steel_guns", "vaccination", "public_schooling", "field_engineering",
    "fertiliser", "ironclads", "combustion", "machine_guns", "tanks",
    "heavy_artillery", "anti_tank_guns", "dreadnoughts", "submarines",
    "flight", "bombers", "mechanisation", "heavy_armour", "rocket_artillery",
    "assault_rifles", "antibiotics", "jet_engines", "carriers", "rocketry",
    "satellites", "ballistic_missiles", "green_revolution", "contraception",
    "guided_weapons", "composite_armour",
]

LINES = [
    "farming", "mining", "drilling", "refining", "logistics", "conscription",
    "inf.weapons", "grn.weapons", "art.protection", "arm.weapons",
    "mot.weapons", "hvt.weapons", "mec.weapons", "arm.protection",
    "inf.protection", "mtn.weapons", "medicine", "industry", "discipline",
    "drill", "fieldworks", "staffwork", "mot.mobility",
    "arm.mobility", "mec.protection", "hvt.protection", "atg.weapons",
    "art.weapons", "cav.weapons", "cav.protection", "cav.mobility",
    "mec.mobility", "mtn.protection", "eng.weapons",
]

TERRAIN_DEF = {"hill": 1.5, "mountain": 2.0, "forest": 1.25}
BAD_STATE = ("routing", "digging", "refitting", "preparing", "pinned")
ATTACK_MIN_UNITS = 12
ATTACK_MIN_RDY = 65
ATTACK_MIN_STR = 55
RATIO_BASE = 4.0
RATIO_FORT = 6.0
ATTACK_SETTLE = 120
REFIT_CAP = 30
REFIT_MIN_RES = 250
REFIT_BACKOFF = 24
EXPAND_SHARE = 0.6
GARRISON_MAX = 30

RES_RICH = 1500
MAX_DEPOTS = 5
DEPOT_LOAD = 20
DISBAND_NEAR_CAP = 40
DISBAND_BATCH = 60
SHED_FLOOR = 420
SHED_BATCH = 40

WEIGHT = {"res": 1.0, "mp": 0.5, "steel": 3.0, "oil": 2.0, "rare": 4.0,
          "coal": 3.0, "rubber": 2.0}


def _cap(api):
    if api.stock.get("res", 0) > RES_RICH * 2:
        return MAX_UNITS_RICH
    return MAX_UNITS


def _cities(api):
    out = []
    for p, pv in api.provs.items():
        if pv.get("city") and pv.get("owner") == "me" and pv.get("supplied"):
            out.append(p)
    if not out and api.capital is not None:
        out.append(api.capital)
    return out


def _load_ratio(api):
    # how far the people we rule exceed what our age can administer (1.0 = at the limit)
    p = api.people or {}
    adm = p.get("admin") or 80
    return (p.get("load") or 0) / max(adm, 1)


def _load_ok(api, q):
    # would taking province q keep the load under the cap? a crowded foreign plain weighs many times empty land
    p = api.people or {}
    adm = p.get("admin") or 80
    mean = p.get("world_mean") or 1
    pv = api.provs.get(q) or {}
    if pv.get("owner") == "me":
        w = 0.0
    else:
        w = max(1.0, (pv.get("people") or 0) / max(mean, 1))
    return (p.get("load") or 0) + w <= LOAD_CAP * adm


def _recruit(api, counts, total, pend):
    bud = api.budget or {}
    if (api.income or 0) <= 0:
        return
    if (bud.get("upkeep_share") or 0) > UPKEEP_CAP:
        return
    dl = bud.get("days_left")
    if dl is not None and dl < 60:
        return
    left = {
        "res": api.stock.get("res", 0) - pend, "mp": api.mp,
        "steel": api.stock.get("steel", 0), "oil": api.stock.get("oil", 0),
        "rare": api.stock.get("rare", 0),
    }
    boost = {}
    if left["steel"] > 800 and left["oil"] > 1000:
        boost = {"arm": 1.5, "hvt": 1.6, "mec": 1.4, "rkt": 1.4}
    elif left["steel"] > 800:
        boost = {"arm": 1.3, "hvt": 1.3, "mec": 1.2, "rkt": 1.2}
    res_free = left["res"]
    n = 3
    if res_free > 6000:
        n = 30
    elif res_free > 3000:
        n = 16
    elif res_free > 1500:
        n = 8
    elif res_free > 800:
        n = 4
    cities = _cities(api)
    if not cities:
        return
    cap = _cap(api)
    ci = 0
    tries = 0
    rec_cap = REC_SHARE_CAP * (total + 1) + REC_FLOOR
    while n > 0 and tries < n + 15:
        tries += 1
        if total >= cap or not cities:
            break
        best = None
        bestv = 1e18
        for typ, share in TYPE_MIX.items():
            c = api.unit_costs.get(typ)
            if not c:
                continue
            if typ == "rec" and counts.get("rec", 0) >= rec_cap:
                continue
            if left["res"] < c["res"] + RES_RESERVE:
                continue
            if left["mp"] < c["mp"] + MP_RESERVE:
                continue
            if (c.get("steel", 0) > left["steel"] or c.get("oil", 0) > left["oil"]
                    or c.get("rare", 0) > left["rare"]):
                continue
            w = share * boost.get(typ, 1.0)
            v = (counts.get(typ, 0) + 1) / w
            if v < bestv:
                bestv = v
                best = typ
        if best is None:
            break
        city = cities[ci % len(cities)]
        r = api.cmd("recruit %s P%d" % (best, city))
        if not str(r).startswith("ok"):
            if "not your city" in str(r):
                if city in cities:
                    cities.remove(city)
                if not cities:
                    break
            else:
                break
            continue
        c = api.unit_costs[best]
        left["res"] -= c["res"]
        left["mp"] -= c["mp"]
        left["steel"] -= c.get("steel", 0)
        left["oil"] -= c.get("oil", 0)
        left["rare"] -= c.get("rare", 0)
        ci += 1
        counts[best] = counts.get(best, 0) + 1
        total += 1
        n -= 1


def _research(api, total):
    tree = api.tree or {}
    slots = list(api.research or [])
    busy = set(r[0] for r in slots)
    # the scholars work on ONE discovery at a time; the other slot is for unit lines
    disc_now = sum(1 for r in slots if r[0] in tree)
    pend = 0
    started = 0
    for d in DISC_ORDER:
        if disc_now + started >= 1 or len(slots) + started >= 2:
            break
        if d in busy:
            continue
        tr = tree.get(d)
        if not tr or tr.get("status") != "open":
            continue
        cost = tr.get("res_now") or (tr.get("cost") or {}).get("res", 0) or 0
        if api.stock.get("res", 0) >= cost + 60:
            r = api.cmd("research %s" % d)
            if str(r).startswith("ok"):
                started += 1
                busy.add(d)
                continue
            break
        # save for the first blocked discovery, but let affordable ones behind it start
        if pend == 0:
            pend = cost
    if len(slots) + started >= 2:
        return pend
    for line in LINES:
        t = api.tech.get(line)
        if not t or t.get("status") != "open":
            continue
        c = t.get("cost")
        if not c:
            continue
        if all(api.stock.get(k, 0) >= v for k, v in c.items()) \
                and api.stock.get("res", 0) >= c.get("res", 0) + 100:
            api.cmd("research %s" % line)
            return pend
    return pend


def _disband(api, m, t, total):
    if total < _cap(api) - DISBAND_NEAR_CAP:
        return
    if t - m.get("disb_t", -999) < 24:
        return
    if api.stock.get("steel", 0) < 200:
        return
    if not any(api.unit_costs.get(k) for k in ("arm", "mec", "hvt", "art", "grn", "mtn", "rkt", "atg")):
        return
    cand = []
    for u in api.units:
        if u.get("state") != "ready" or u.get("fighting") or u.get("path") or u.get("at_sea"):
            continue
        ty = u["type"]
        if ty == "mil" or (ty == "inf" and u.get("old")):
            cand.append(u)
    if not cand:
        return
    cand.sort(key=lambda u: u.get("str", 0))
    ids = [u["id"] for u in cand[:DISBAND_BATCH]]
    m["disb_t"] = t
    api.cmd("disband %s" % ",".join(str(i) for i in ids))


def _shed(api, m, t, total):
    # the purse is running dry: send surplus foot home, keeping every unit that faces land without a pact
    if t - m.get("shed_t", -999) < 24:
        return
    net = (api.budget or {}).get("net") or 0
    if not ((api.stock.get("res", 0) < 0) or net < 0):
        return
    if total <= SHED_FLOOR:
        return
    guarded = set(api.neutral_border or [])
    for f, fr in (api.fronts or {}).items():
        if fr.get("relation") != "pact":
            guarded.update(fr.get("provs") or [])
    cand = []
    for u in api.units:
        if u["type"] not in ("inf", "mil"):
            continue
        if u.get("garrison") or u.get("expand") or u.get("explore"):
            continue
        if u.get("state") != "ready" or u.get("fighting") or u.get("path") or u.get("at_sea"):
            continue
        if u.get("prov") in guarded:
            continue
        cand.append(u)
    if not cand:
        return
    cand.sort(key=lambda u: u.get("str", 0))
    n = min(SHED_BATCH, total - SHED_FLOOR, len(cand))
    if n <= 0:
        return
    ids = [u["id"] for u in cand[:n]]
    m["shed_t"] = t
    api.cmd("disband %s" % ",".join(str(i) for i in ids))
    api.count("shed", n)


def _refit(api, m, t):
    if api.stock.get("res", 0) < REFIT_MIN_RES:
        return
    if t < m.get("refit_block", -1):
        return
    old = []
    for u in api.units:
        if not u.get("old") or not u.get("can_refit"):
            continue
        if u.get("fighting") or u.get("path") or u.get("at_sea"):
            continue
        if u.get("state") != "ready" or u.get("rdy", 0) < 50:
            continue
        if u.get("plan", -1) not in (-1, None):
            continue
        old.append(u)
    if not old:
        return
    left = {
        "res": api.stock.get("res", 0) - RES_RESERVE,
        "steel": api.stock.get("steel", 0),
        "oil": api.stock.get("oil", 0),
        "rare": api.stock.get("rare", 0),
    }
    ids = []
    for u in old:
        c = api.refit_cost.get(u["type"])
        if not c:
            continue
        if (c.get("res", 0) > left["res"] or c.get("steel", 0) > left["steel"]
                or c.get("oil", 0) > left["oil"] or c.get("rare", 0) > left["rare"]):
            continue
        left["res"] -= c.get("res", 0)
        left["steel"] -= c.get("steel", 0)
        left["oil"] -= c.get("oil", 0)
        left["rare"] -= c.get("rare", 0)
        ids.append(u["id"])
        if len(ids) >= REFIT_CAP:
            break
    if ids:
        r = api.cmd("refit %s" % ",".join(str(i) for i in ids))
        if not str(r).startswith("ok"):
            m["refit_block"] = t + REFIT_BACKOFF


def _value(d):
    return sum(WEIGHT.get(k, 1.0) * v for k, v in (d or {}).items())


def _can_pay(api, d):
    for k, v in (d or {}).items():
        if k == "mp":
            if api.mp < v:
                return False
        elif api.stock.get(k, 0) < v:
            return False
    return True


def _diplomacy(api, m, t):
    seen = m.setdefault("acc", {})
    for k in list(seen.keys()):
        if t - seen[k] > 200:
            del seen[k]
    for o in api.offers_in or []:
        oid = o.get("id")
        if oid is None or oid in seen:
            continue
        kind = o.get("kind")
        if kind == "pact":
            seen[oid] = t
            api.cmd("accept %s" % oid)
        elif kind == "trade":
            if not _can_pay(api, o.get("you_give")):
                continue
            if _value(o.get("you_give")) <= _value(o.get("they_give")):
                seen[oid] = t
                api.cmd("accept %s" % oid)


def _trade(api, m, t):
    if t - m.get("trade_t", -999) < 12:
        return
    if len(api.offers_out or []) >= 3 or not api.met:
        return
    st = api.stock
    f = api.met[(t // 12) % len(api.met)]
    if st.get("steel", 0) < 150 and st.get("res", 0) > 600:
        m["trade_t"] = t
        api.cmd("offer %s trade 150 steel for 60 res" % f)


def _economy(api, m, t):
    if t - m.get("econ_t", -999) < 12:
        return
    res = api.stock.get("res", 0)
    if res < 250:
        return
    econ = api.economy or {}
    works = econ.get("works") or []
    if len(works) >= 10:
        return
    busy = set(w[1] for w in works if len(w) >= 2)
    provs = econ.get("provs") or []

    for pv in provs:
        p = pv.get("prov")
        if p is None or p in busy or not pv.get("can_dev"):
            continue
        dev = pv.get("dev", 0) or 0
        room = pv.get("room")
        if room is None or dev + 1 > room or dev >= 6:
            continue
        if (res >= 50 * (dev + 1) + RES_RESERVE
                and api.stock.get("coal", 0) >= 8 * (dev + 1)):
            r = api.cmd("develop P%d" % p)
            if str(r).startswith("ok"):
                m["econ_t"] = t
                return

    for pv in sorted(provs, key=lambda x: -(x.get("agg", 0) or 0)):
        p = pv.get("prov")
        if p is None or p in busy or not pv.get("can_infra"):
            continue
        inf = pv.get("infra", 0) or 0
        if inf >= 3:
            continue
        if (res >= 30 * (inf + 1) + RES_RESERVE
                and api.stock.get("steel", 0) >= 6 * (inf + 1)):
            r = api.cmd("build P%d" % p)
            if str(r).startswith("ok"):
                m["econ_t"] = t
                return


def _safe_site(api, pv):
    # a depot site: every neighbour and every neighbour of a neighbour is ours and off the front
    for nb in pv.get("nbrs", []):
        nv = api.provs.get(nb, {})
        if nv.get("owner") != "me" or nb in api.border:
            return False
        for nb2 in nv.get("nbrs", []):
            if nb2 in api.border or api.provs.get(nb2, {}).get("owner") in ("enemy", "neutral"):
                return False
    return True


def _depot_guard(api, m, t):
    # a depot within 2 steps of enemy land is lost with its share of the treasury:
    # close it only while another depot stands at least 3 steps from foreign land
    dep = api.depots or {}
    if len(dep) < 2:
        return
    safe = [p for p, d in dep.items()
            if d.get("foreign_dist") is None or d.get("foreign_dist") >= 3]
    if not safe:
        return
    for p, d in dep.items():
        fd = d.get("foreign_dist")
        if fd is not None and fd <= 2 and any(q != p for q in safe):
            api.cmd("depot P%d 0" % p)
            return


def _depot_site(api, dep, strict):
    # the interior province of ours furthest from the depots we have;
    # strict = only sites whose whole neighbourhood is ours and off the front
    border = api.border or {}
    best = None
    best_d = -1.0
    for p, pv in api.provs.items():
        if pv.get("owner") != "me" or not pv.get("supplied"):
            continue
        if p in dep or p == api.capital or p in border:
            continue
        if strict and not _safe_site(api, pv):
            continue
        x = pv.get("x", 0) or 0
        y = pv.get("y0", 0) or 0
        dmin = 1e9
        for q in dep:
            qv = api.provs.get(q, {})
            dx = x - (qv.get("x", 0) or 0)
            dy = y - (qv.get("y0", 0) or 0)
            dd = math.sqrt(dx * dx + dy * dy)
            if dd < dmin:
                dmin = dd
        if dmin > best_d:
            best_d = dmin
            best = p
    return best


def _depots(api, m, t):
    # depots also raise what we can administer, so they are built when the load runs high
    if t - m.get("depot_t", -999) < 48:
        return
    dep = api.depots or {}
    if len(dep) >= MAX_DEPOTS or api.stock.get("res", 0) < 300:
        return
    busy = any((d.get("load", 0) or 0) > DEPOT_LOAD for d in dep.values())
    need = len(dep) < 2 or busy or _load_ratio(api) > LOAD_DEPOT
    if not need:
        return
    best = _depot_site(api, dep, True)
    if best is None:
        # no fully safe site: a second depot is still worth more than a single one
        best = _depot_site(api, dep, False)
    if best is None:
        return
    m["depot_t"] = t
    api.cmd("depot P%d 1" % best)


def _policy(api, m, t):
    if t - m.get("pol_t", -999) < POL_GAP:
        return
    p = api.people or {}
    cc = p.get("can_choose") or {}
    pol = p.get("policies") or {}
    if "public" in (cc.get("health") or []) and pol.get("health") != "public":
        m["pol_t"] = t
        api.cmd("policy health public")


def _eff_def(qv, e, exact):
    es = max(e.get("str", 0), 1.0)
    if not exact:
        es *= 1.4
    terr = str(qv.get("terrain", ""))
    tdef = 1.0
    for k, v in TERRAIN_DEF.items():
        if terr.startswith(k):
            tdef = v
    fort = qv.get("fort") or 0
    return es * tdef * (1.0 + 0.5 * fort)


def _need(qv, q, m):
    # how many times my strength must exceed the defence; doubled by each failed attempt
    base = RATIO_FORT if (qv.get("fort") or 0) >= 2 else RATIO_BASE
    return base * (1.0 + m.get("fail", {}).get(q, 0))


def _ratio(qv, e, mine):
    if not e or e.get("n", 0) <= 0 or not e.get("exact"):
        return 0.0
    ms = sum(u.get("str", 0) for u in mine)
    return ms / max(_eff_def(qv, e, True), 1.0)


def _settle(api, m, t):
    # an attack counts as failed when its target still is not mine after the settle time
    att = m.setdefault("att", {})
    fails = m.setdefault("fail", {})
    for q, t0 in list(att.items()):
        if t - t0 < ATTACK_SETTLE:
            continue
        del att[q]
        qv = api.provs.get(q) or {}
        if qv.get("owner") != "me":
            fails[q] = fails.get(q, 0) + 1
            api.count("attack_failed")


def _orders(api, m, units):
    cap = api.capital
    recs, idle, weak, dig = [], [], [], []
    n_exp = 0
    n_front = 0
    n_gar = 0
    for u in units:
        if u.get("at_sea"):
            continue
        if u.get("garrison"):
            n_gar += 1
            continue
        if u.get("expand"):
            n_exp += 1
        if u.get("front"):
            n_front += 1
        if (u.get("path") or u.get("fighting") or u.get("expand")
                or u.get("explore") or u.get("front")):
            continue
        if u.get("plan", -1) not in (-1, None):
            continue
        if u.get("state") in ("routing", "digging", "refitting", "preparing"):
            continue
        if u["type"] == "rec":
            recs.append(u["id"])
            continue
        if u.get("str", 100) < 40:
            weak.append(u)
            continue
        if u["type"] == "eng" and u.get("prov") in api.border:
            dig.append(u["id"])
            continue
        idle.append(u)

    # the load brake: expansion units stop taking land and hold the front instead
    if _load_ratio(api) >= LOAD_CAP:
        ex = [u["id"] for u in units
              if u.get("expand") and not u.get("fighting") and not u.get("at_sea")]
        if ex:
            api.cmd("front %s" % ",".join(str(i) for i in ex))
            api.count("expand_stopped", len(ex))

    if recs:
        api.cmd("explore %s" % ",".join(str(i) for i in recs))
    if dig:
        api.cmd("fortify %s" % ",".join(str(i) for i in dig))

    to_cap = [u["id"] for u in weak if u.get("prov") != cap]
    if to_cap:
        api.cmd("move %s P%d" % (",".join(str(i) for i in to_cap), cap))

    if not idle:
        return

    # restless land: a garrison of idle interior units holds it down
    restless = (api.people or {}).get("restless") or []
    want_gar = min(GARRISON_MAX, len(restless)) - n_gar
    if want_gar > 0:
        pool = [u for u in idle
                if u.get("prov") not in api.border and u.get("str", 0) >= 50]
        pick = pool[:want_gar]
        if pick:
            api.cmd("garrison %s" % ",".join(str(u["id"]) for u in pick))
            api.count("garrison_sent", len(pick))
            taken = set(u["id"] for u in pick)
            idle = [u for u in idle if u["id"] not in taken]
    if not idle:
        return

    nonrec = n_exp + n_front + len(idle)
    want_exp = 0
    if api.neutral_border and _load_ratio(api) < LOAD_CAP:
        want_exp = min(len(idle), max(0, int(EXPAND_SHARE * nonrec) - n_exp))
    exp_ids = [u["id"] for u in idle[:want_exp]]
    front_ids = [u["id"] for u in idle[want_exp:]]
    if exp_ids:
        api.cmd("expand %s" % ",".join(str(i) for i in exp_ids))
    if front_ids:
        api.cmd("front %s" % ",".join(str(i) for i in front_ids))
        grouped = m.setdefault("grouped", [])
        new = [i for i in front_ids if i not in grouped]
        if new:
            sel = ",".join(str(i) for i in new)
            if m.get("gfront"):
                api.cmd("group line + %s" % sel)
            else:
                api.cmd("group line %s" % sel)
                m["gfront"] = True
            grouped.extend(new)
            if len(grouped) > 3000:
                del grouped[:1000]


def _strike(api, m, t, by_prov):
    plan = m.get("plan")
    if plan:
        p, q, t0 = plan["p"], plan["q"], plan["t0"]
        ids = plan["ids"]
        uids = set(plan["uids"])
        mine = [u for u in by_prov.get(p, []) if u["id"] in uids]
        qv = api.provs.get(q, {})
        ok = False
        if mine:
            ok = _ratio(qv, api.enemy.get(q), mine) >= _need(qv, q, m)
        if t - t0 >= 8:
            if ok:
                api.cmd("move %s P%d" % (ids, q))
                m.setdefault("att", {})[q] = t
            else:
                api.cmd("hold %s" % ids)
                api.count("attack_called_off")
            m["plan"] = None
        elif not ok:
            api.cmd("hold %s" % ids)
            m["plan"] = None
        return

    pacts = api.pacts or {}
    fails = m.get("fail", {})
    for p in list(api.border.keys()):
        pv = api.provs.get(p)
        if not pv:
            continue
        mine = [u for u in by_prov.get(p, [])
                if u.get("str", 0) >= ATTACK_MIN_STR and u.get("rdy", 0) >= ATTACK_MIN_RDY
                and not u.get("path") and not u.get("expand")
                and not u.get("at_sea")
                and u.get("state") not in BAD_STATE]
        if len(mine) < ATTACK_MIN_UNITS:
            continue
        best = None
        best_v = 1.0
        for q in pv.get("nbrs", []):
            if fails.get(q, 0) >= 2:
                continue
            qv = api.provs.get(q)
            if not qv or qv.get("owner") == "me":
                continue
            if api.owner_name.get(q) in pacts:
                continue
            if not _load_ok(api, q):
                continue
            v = _ratio(qv, api.enemy.get(q), mine) / _need(qv, q, m)
            if v >= best_v:
                best_v = v
                best = q
        if best is not None:
            ids = ",".join(str(u["id"]) for u in mine)
            api.cmd("prepare %s P%d" % (ids, best))
            m["plan"] = {"p": p, "q": best, "t0": t, "ids": ids,
                         "uids": [u["id"] for u in mine]}
            return


def tick(api):
    m = api.mem
    t = api.t
    units = api.units

    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    total = len(units)
    pend = [0]

    def do_research():
        pend[0] = _research(api, total)

    def do_recruit():
        _recruit(api, counts, total, pend[0])

    for fn in (
        lambda: _diplomacy(api, m, t),
        lambda: _trade(api, m, t),
        do_research,
        lambda: _economy(api, m, t),
        lambda: _depot_guard(api, m, t),
        lambda: _depots(api, m, t),
        lambda: _policy(api, m, t),
        lambda: _disband(api, m, t, total),
        lambda: _shed(api, m, t, total),
        do_recruit,
        lambda: _refit(api, m, t),
        lambda: _orders(api, m, units),
    ):
        try:
            fn()
        except Exception:
            pass

    try:
        _settle(api, m, t)
    except Exception:
        pass

    try:
        by_prov = {}
        for u in units:
            by_prov.setdefault(u.get("prov"), []).append(u)
        _strike(api, m, t, by_prov)
    except Exception:
        pass

    m["calls"] = m.get("calls", 0) + 1
```
