Hour 3800: the P2396 pocket is dry (stock 0), readiness 0, 220 units, with enemy stacks of 40k+ strength on two sides, and both assaults failed. The file kept feeding units into that pocket and its attack bar (0.75) was too low. Changes: evacuate dry or overfull border stacks every 6 h whenever the enemy across is at least our strength (was 1.5x), keeping 25% and moving the rest to rear land with stock 100+; raise the attack bar to 0.85 (relax 0.75); cap the army at 900 (1400 when rich), since the front feeds about 250 units; cut the expansion share to 0.4; research starts the open discovery with the fewest hours, so cheap unit lines (galleys, horse_riding, siege_engines, masonry) are not stuck behind the long medieval ones. The rest is unchanged.

```python
RES_RESERVE = 150
MP_RESERVE = 40
MAX_UNITS = 900
MAX_UNITS_RICH = 1400
UPKEEP_CAP = 0.25
REC_SHARE_CAP = 0.03
REC_FLOOR = 20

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
    "drill", "fieldworks", "staffwork", "refining", "mot.mobility",
    "arm.mobility", "mec.protection", "hvt.protection", "atg.weapons",
    "art.weapons", "cav.weapons", "cav.protection", "cav.mobility",
    "mec.mobility", "mtn.protection", "eng.weapons",
]

TERRAIN_DEF = {"hill": 1.5, "mountain": 2.0, "forest": 1.25}
BAD_STATE = ("routing", "digging", "refitting", "preparing", "pinned")
ATTACK_MIN_UNITS = 8
ATTACK_MIN_RDY = 65
P_GO = 0.85
P_GO_RELAX = 0.75
RELAX_AFTER = 200
REFIT_CAP = 30
REFIT_MIN_RES = 250
REFIT_BACKOFF = 24
EXPAND_SHARE = 0.4

RES_RICH = 1500
MAX_DEPOTS = 6
DEPOT_LOAD = 25
DISBAND_NEAR_CAP = 40
DISBAND_BATCH = 60

# consolidation: pull back from dry or overfull border stacks that face an enemy at least as strong
PULL_MIN_ACROSS = 1.0   # seen enemy strength across must be this many times our strength there
PULL_KEEP = 0.25        # share of a dry stack that stays on the line
REAR_HOLD = 96          # hours a pulled-back unit stays out of the front order
FRONT_CAP = 120         # front-order units per border province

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
    if disc_now == 0 and len(slots) < 2:
        cands = []
        for d in DISC_ORDER:
            if d in busy:
                continue
            tr = tree.get(d)
            if not tr or tr.get("status") != "open":
                continue
            cost = tr.get("res_now") or (tr.get("cost") or {}).get("res", 0) or 0
            hrs = tr.get("hours") or 1e9
            cands.append((hrs, cost, d))
        cands.sort()
        for hrs, cost, d in cands:
            if api.stock.get("res", 0) >= cost + 60:
                r = api.cmd("research %s" % d)
                if str(r).startswith("ok"):
                    started += 1
                break
            pend = cost
            break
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


def _depots(api, m, t):
    if t - m.get("depot_t", -999) < 48:
        return
    dep = api.depots or {}
    if len(dep) >= MAX_DEPOTS or api.stock.get("res", 0) < 300:
        return
    busy = False
    for d in dep.values():
        if (d.get("load", 0) or 0) > DEPOT_LOAD:
            busy = True
    if not busy:
        return
    border = api.border or {}
    best = None
    best_d = -1.0
    for p, pv in api.provs.items():
        if pv.get("owner") != "me" or not pv.get("supplied"):
            continue
        if p in dep or p == api.capital or p in border:
            continue
        if any(nb in border for nb in pv.get("nbrs", [])):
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
    if best is None:
        return
    m["depot_t"] = t
    api.cmd("depot P%d 1" % best)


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


def _score(api, qv, e, mine, bonus):
    ms = sum(u.get("str", 0) for u in mine)
    exact = e.get("exact", False)
    es = max(e.get("str", 0), 1.0)
    if not exact:
        es *= 1.4
    model = api.model or {}
    feats = model.get("features")
    if feats and model.get("w") and model.get("std"):
        terr = str(qv.get("terrain", ""))
        tdef = 1.0
        for k, v in TERRAIN_DEF.items():
            if terr.startswith(k):
                tdef = v
        n = float(len(mine)) or 1.0
        x = {
            "log_ratio": math.log((ms + 1.0) / (es + 1.0)),
            "terrain_dfn": tdef,
            "fort": float(qv.get("fort") or 0),
            "city": 1.0 if qv.get("city") else 0.0,
            "bonus": bonus,
            "att_rdy": sum(u.get("rdy", 0) for u in mine) / n / 100.0,
            "heavy_share": sum(1 for u in mine
                               if u["type"] in ("art", "eng", "arm", "rkt", "hvt")) / n,
            "dirs": 1.0,
        }
        z = float(model.get("b", 0.0))
        for i, f in enumerate(feats):
            std = model["std"][i] or 1.0
            z += model["w"][i] * (x.get(f, 0.0) - model["mean"][i]) / std
        z = max(-30.0, min(30.0, z))
        return 1.0 / (1.0 + math.exp(-z))
    eff = _eff_def(qv, e, exact)
    need = 5.0 if (qv.get("fort") or 0) >= 2 else 3.0
    r = ms / max(eff, 1.0)
    if r >= need:
        return 0.8
    return 0.5 * r / need


def _rear_target(api, p, border):
    # nearest supplied province of ours, off the line, with a stock to stand on
    pv = api.provs.get(p, {})
    x0 = pv.get("x", 0) or 0
    y0 = pv.get("y0", 0) or 0
    best = None
    bestd = 1e18
    for q, qv in api.provs.items():
        if q == p or q in border or qv.get("owner") != "me" or not qv.get("supplied"):
            continue
        if (qv.get("stock", 0) or 0) < 100:
            continue
        dx = (qv.get("x", 0) or 0) - x0
        dy = (qv.get("y0", 0) or 0) - y0
        d = dx * dx + dy * dy
        if d < bestd:
            bestd = d
            best = q
    return best


def _pull_back(api, m, t, by_prov):
    if t - m.get("pull_t", -999) < 6:
        return
    border = api.border or {}
    pacts = api.pacts or {}
    rh = m.setdefault("rear", {})
    for p in list(border.keys()):
        pv = api.provs.get(p)
        if not pv or pv.get("owner") != "me":
            continue
        here = [u for u in by_prov.get(p, [])
                if u["type"] != "rec" and not u.get("path")
                and not u.get("at_sea") and u.get("state") != "routing"]
        n = len(here)
        if n < 10:
            continue
        across = 0.0
        for q in pv.get("nbrs", []):
            e = api.enemy.get(q)
            if not e or e.get("n", 0) <= 0:
                continue
            if api.owner_name.get(q) in pacts:
                continue
            across += e.get("str", 0) or 0
        mine_str = sum(u.get("str", 0) or 0 for u in here)
        dry = (pv.get("stock", 0) or 0) < 50
        holds = pv.get("holds") or 0
        over = n > holds
        if not (dry or over):
            continue
        if across < PULL_MIN_ACROSS * max(mine_str, 1.0):
            continue
        best = _rear_target(api, p, border)
        if best is None:
            continue
        keep = max(20, int(n * PULL_KEEP)) if dry else max(20, int(holds))
        here.sort(key=lambda u: -(u.get("str", 0) or 0))
        out = here[keep:]
        if len(out) < 10:
            continue
        ids = [u["id"] for u in out]
        r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), best))
        m["pull_t"] = t
        if str(r).startswith("ok"):
            for i in ids:
                rh[i] = t + REAR_HOLD
        return


def _orders(api, m, units):
    cap = api.capital
    rh = m.get("rear", {})
    recs, idle, weak, dig = [], [], [], []
    n_exp = 0
    n_front = 0
    for u in units:
        if u.get("at_sea"):
            continue
        if rh.get(u["id"], -1) > api.t:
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

    # cap the front order per border province: the surplus waits in supplied rear land
    if api.border and api.t - m.get("fcap_t", -999) >= 48:
        fids = [u["id"] for u in units if u.get("front") and rh.get(u["id"], -1) <= api.t]
        if fids:
            api.cmd("front %s max%d" % (",".join(str(i) for i in fids), FRONT_CAP))
            m["fcap_t"] = api.t

    if recs:
        api.cmd("explore %s" % ",".join(str(i) for i in recs))
    if dig:
        api.cmd("fortify %s" % ",".join(str(i) for i in dig))

    to_cap = [u["id"] for u in weak if u.get("prov") != cap]
    if to_cap:
        api.cmd("move %s P%d" % (",".join(str(i) for i in to_cap), cap))

    if not idle:
        return
    nonrec = n_exp + n_front + len(idle)
    want_exp = 0
    if api.neutral_border:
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
    threshold = P_GO
    if t - m.get("last_att", 0) >= RELAX_AFTER:
        threshold = P_GO_RELAX
    plan = m.get("plan")
    if plan:
        p, q, t0 = plan["p"], plan["q"], plan["t0"]
        ids = plan["ids"]
        uids = set(plan["uids"])
        mine = [u for u in by_prov.get(p, []) if u["id"] in uids]
        e = api.enemy.get(q)
        qv = api.provs.get(q, {})
        ok = False
        if e is not None and e.get("n", 0) > 0 and mine:
            bonus = min(0.5, (t - t0) / 100.0)
            ok = _score(api, qv, e, mine, bonus) >= threshold
        if t - t0 >= 8:
            if ok:
                api.cmd("move %s P%d" % (ids, q))
                m["last_att"] = t
            else:
                api.cmd("hold %s" % ids)
            m["plan"] = None
        elif not ok:
            api.cmd("hold %s" % ids)
            m["plan"] = None
        return

    pacts = api.pacts or {}
    for p in list(api.border.keys()):
        pv = api.provs.get(p)
        if not pv:
            continue
        # no attack out of a dry province: its units would fight without supply
        if (pv.get("stock", 0) or 0) < 100:
            continue
        mine = [u for u in by_prov.get(p, [])
                if u.get("str", 0) >= 55 and u.get("rdy", 0) >= ATTACK_MIN_RDY
                and not u.get("path") and not u.get("expand")
                and not u.get("at_sea") and u.get("supplied", True)
                and u.get("state") not in BAD_STATE]
        if len(mine) < ATTACK_MIN_UNITS:
            continue
        best = None
        best_p = 0.0
        for q in pv.get("nbrs", []):
            e = api.enemy.get(q)
            if not e or e.get("n", 0) <= 0:
                continue
            qv = api.provs.get(q)
            if not qv or qv.get("owner") == "me":
                continue
            if api.owner_name.get(q) in pacts:
                continue
            pr = _score(api, qv, e, mine, 0.5)
            if pr > best_p:
                best_p = pr
                best = q
        if best is not None and best_p >= threshold:
            ids = ",".join(str(u["id"]) for u in mine)
            api.cmd("prepare %s P%d" % (ids, best))
            m["plan"] = {"p": p, "q": best, "t0": t, "ids": ids,
                         "uids": [u["id"] for u in mine]}
            return


def tick(api):
    m = api.mem
    t = api.t
    units = api.units

    rh = m.get("rear", {})
    for i in [i for i, until in rh.items() if until <= t]:
        del rh[i]

    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    total = len(units)
    pend = [0]

    by_prov = {}
    for u in units:
        by_prov.setdefault(u.get("prov"), []).append(u)

    def do_research():
        pend[0] = _research(api, total)

    def do_recruit():
        _recruit(api, counts, total, pend[0])

    for fn in (
        lambda: _diplomacy(api, m, t),
        lambda: _trade(api, m, t),
        do_research,
        lambda: _economy(api, m, t),
        lambda: _depots(api, m, t),
        lambda: _disband(api, m, t, total),
        do_recruit,
        lambda: _pull_back(api, m, t, by_prov),
        lambda: _refit(api, m, t),
        lambda: _orders(api, m, units),
    ):
        try:
            fn()
        except Exception:
            pass

    try:
        _strike(api, m, t, by_prov)
    except Exception:
        pass

    m["calls"] = m.get("calls", 0) + 1
```
