I'm sending a revised file rather than KEEP. Units are still stranded outside supply, and this is the last check-in, so the change has to hold without review. The change is narrow: scouts that end up unsupplied are disbanded, and combat units that are moving through unsupplied land, and not in contact, are sent back to the rear. The rest of the policy is unchanged.

```python
RESEARCH_ORDER = [
    "farming", "conscription", "logistics", "industry", "drill",
    "inf.protection", "inf.weapons", "medicine", "discipline", "fieldworks",
    "mining", "drilling", "refining", "atg.weapons", "art.weapons",
    "staffwork", "inf.mobility", "mot.mobility", "mot.weapons",
    "arm.weapons", "arm.protection",
]

DISC_ORDER = [
    "roads", "irrigation", "iron_working", "masonry", "galleys", "crop_rotation",
    "pikes_crossbows", "banking", "horse_riding", "siege_engines", "castles",
    "sailing", "stirrup", "hillmen", "trebuchet", "gunpowder", "matchlock",
    "steam_power", "sanitation", "fertiliser", "vaccination", "public_schooling",
    "railways", "rifling", "steel_guns", "field_engineering",
    "combustion", "machine_guns", "tanks", "flight", "heavy_artillery",
    "assault_rifles", "mechanisation", "navigation", "ironclads", "carriers",
    "green_revolution", "antibiotics",
]

TARGETS = {
    "inf": 0.40, "mil": 0.06, "mot": 0.06, "mtn": 0.05, "art": 0.10,
    "atg": 0.05, "arm": 0.05, "eng": 0.04, "cav": 0.03, "grn": 0.05,
}

TERRAIN_DFN = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}
EXPAND_TYPES = ("inf", "mtn", "mot", "mil", "cav", "eng", "grn")
HEAVY = ("art", "eng", "arm")
CONTACT_MIN = 6
CONTACT_CAP = 30
ARMY_BASE = 10
ARMY_PER_PROV = 2
MAX_DEPOTS = 4
DEPOT_EVERY = 48
ASSAULT_RATIO = 10.0
ASSAULT_P = 0.8
ASSAULT_RDY = 70
MIN_FORCE = 12
PREP_HOURS = 14
PACT_EVERY = 96
ACCESS_EVERY = 120
REST_BELOW = 35
REST_UNTIL = 80
DEV_RESERVE = 400
DISC_RESERVE = 200
RECRUIT_NET = 8.0
RECRUIT_COOLDOWN = 24
UNIT_UPKEEP = 0.1
UPKEEP_SHARE = 0.45
RICH_UPKEEP_SHARE = 0.65
RICH_RES = 5000
SHED_SHARE = 0.80
GARR_CAP = 12
REFIT_EVERY = 48
POLICY_WANT = {"health": "public"}

TAKE_W = [1.1911, -0.275, -0.3529, 0.0081, 0.7296, 0.8341, -0.6001, 1.1763]
TAKE_B = -1.2756
TAKE_MEAN = [0.7328, 1.3633, 0.9561, 0.1624, 0.0369, 0.1156, 0.6737, 2.1411]
TAKE_STD = [1.6387, 0.3925, 1.2109, 0.3688, 0.1131, 0.2127, 0.3452, 1.4387]


def take_prob(feat):
    z = TAKE_B
    for i in range(8):
        z += TAKE_W[i] * (feat[i] - TAKE_MEAN[i]) / TAKE_STD[i]
    if z > 30:
        z = 30
    if z < -30:
        z = -30
    return 1.0 / (1.0 + math.exp(-z))


def home_city(api):
    cd = api.city_dist or {}
    best, bd = None, -1
    for c in api.cities or []:
        pv = api.provs.get(c, {})
        if not pv.get("supplied") or pv.get("owner") != "me":
            continue
        d = cd.get(c)
        d = 99 if d is None else d
        if d > bd:
            best, bd = c, d
    return best


def tick(api):
    m = api.mem
    for k, v in (("rest", []), ("prep", {}), ("pact_offer", {}), ("access_offer", {}),
                 ("depot_t", -999), ("dev_t", -999), ("garr", {}), ("refit_t", -999),
                 ("pol_t", -999), ("shed_t", -999), ("rec_block", {})):
        m.setdefault(k, v)
    now = api.t
    provs = api.provs
    units = api.units
    capital = api.capital
    garr = m["garr"]
    city = home_city(api)
    rear = city if city is not None else capital

    def on_land(u):
        return u.get("dom", 0) == 0 and not u.get("at_sea")

    land_units = [u for u in units if on_land(u)]
    combat = [u for u in land_units if u.get("type") != "rec"]
    own = [p for p, pv in provs.items() if pv.get("owner") == "me"]

    def nbrs(pid):
        out = []
        for x in provs.get(pid, {}).get("nbrs", []):
            try:
                out.append(int(str(x).strip("~P =")))
            except Exception:
                pass
        return out

    def ids(lst):
        return ",".join(str(i) for i in lst)

    def is_enemy(p):
        return provs.get(p, {}).get("owner") == "enemy"

    def is_supplied_me(p):
        pv = provs.get(p, {})
        return pv.get("owner") == "me" and bool(pv.get("supplied"))

    contact = [p for p in own if any(is_enemy(n) for n in nbrs(p))]
    contact_set = set(contact)

    cap = {}
    for p in contact:
        flow = provs[p].get("flow", 5.0) or 5.0
        cap[p] = max(CONTACT_MIN, min(CONTACT_CAP, int(flow * 20)))
    front_cap = sum(cap.values())

    budget = {
        "res": api.stock.get("res", 0), "mp": api.mp,
        "steel": api.stock.get("steel", 0), "oil": api.stock.get("oil", 0),
        "rare": api.stock.get("rare", 0), "coal": api.stock.get("coal", 0),
    }

    bud = api.budget if isinstance(api.budget, dict) else {}
    try:
        upk = float(bud.get("upkeep_units", 0) or 0)
    except Exception:
        upk = 0.0
    try:
        gross = float(bud.get("income", 0) or 0) or max(float(api.income or 0), 1.0)
    except Exception:
        gross = 1.0
    try:
        ushare = float(bud.get("upkeep_share", 0) or 0)
    except Exception:
        ushare = 0.0
    net = float(api.income or 0)
    share_limit = RICH_UPKEEP_SHARE if budget["res"] > RICH_RES else UPKEEP_SHARE
    healthy = net > RECRUIT_NET and ushare < UPKEEP_SHARE

    def can(tp, reserve=0.0):
        c = api.costs.get(tp)
        if not c or city is None:
            return False
        uc = api.unit_costs.get(tp, {})
        if budget["res"] < c[0] + reserve or budget["mp"] < c[1]:
            return False
        for k in ("steel", "oil", "rare"):
            if budget[k] < uc.get(k, 0):
                return False
        return True

    def spend(tp):
        c = api.costs[tp]
        uc = api.unit_costs.get(tp, {})
        budget["res"] -= c[0]
        budget["mp"] -= c[1]
        for k in ("steel", "oil", "rare"):
            budget[k] -= uc.get(k, 0)

    def affordable(c):
        if not c:
            return False
        if budget["res"] < float(c.get("res", 0) or 0) + DEV_RESERVE:
            return False
        for k, v in c.items():
            if k != "res" and api.stock.get(k, 0) < float(v or 0):
                return False
        return True

    eco = api.economy if isinstance(api.economy, dict) else {}
    works = eco.get("works", []) or []
    queued = set()
    for w in works:
        try:
            queued.add(int(w[1]))
        except Exception:
            pass

    # 0. Upkeep governor
    try:
        if (net < 0 or ushare > SHED_SHARE) and now - m["shed_t"] >= 6:
            garr_ids = set(garr.keys())
            cand = [u for u in combat
                    if str(u["id"]) not in garr_ids
                    and u.get("state") not in ("assault", "defending", "refitting")]
            cand.sort(key=lambda u: (u.get("prov") in contact_set, u.get("str", 0)))
            batch = 20 if net < -5 else 8
            pick = [u["id"] for u in cand[:batch]]
            if pick and str(api.cmd("disband %s" % ids(pick))).startswith("ok"):
                m["shed_t"] = now
                api.count("disband_batch", 1)
    except Exception:
        pass

    # 1. Scouting
    try:
        recs = [u for u in land_units if u.get("type") == "rec"]
        if len(recs) < 2 and healthy and can("rec", 80.0):
            if str(api.cmd("recruit rec P%d" % city)).startswith("ok"):
                spend("rec")
                upk += UNIT_UPKEEP
        sent = 0
        for u in recs:
            if sent >= 2:
                break
            if (not u.get("path") and not u.get("explore") and not u.get("expand")
                    and u.get("state") == "ready" and is_supplied_me(u.get("prov"))):
                api.cmd("explore %d" % u["id"])
                sent += 1
    except Exception:
        pass

    # 2. Recruiting
    try:
        rich = budget["res"] > 1500 and net > 0
        army_cap = ARMY_BASE + ARMY_PER_PROV * len(own)
        counts = {}
        for u in combat:
            tp = u.get("type")
            counts[tp] = counts.get(tp, 0) + 1
        mix = {tp: w for tp, w in TARGETS.items() if tp in api.costs}
        if not api.neutral_border and not contact:
            mix["mil"] = 0.0
        blocked = city is None or now - m["rec_block"].get(str(city), -999) < RECRUIT_COOLDOWN
        if blocked:
            api.count("recruit_blocked", 1)
        for _ in range(2):
            if blocked:
                break
            if not (net > RECRUIT_NET or rich):
                api.count("recruit_paused_income", 1)
                break
            if upk / gross >= share_limit:
                api.count("recruit_paused_upkeep", 1)
                break
            if sum(counts.values()) >= army_cap:
                break
            total = sum(counts.values()) + 1
            best, bd = None, 0.0
            for tp, w in mix.items():
                if w <= 0:
                    continue
                d = w * total - counts.get(tp, 0)
                if d > bd and can(tp, 200.0):
                    bd, best = d, tp
            if best is None:
                break
            r = api.cmd("recruit %s P%d" % (best, city))
            if not str(r).startswith("ok"):
                api.count("recruit_refused", 1)
                m["rec_block"][str(city)] = now
                break
            spend(best)
            upk += UNIT_UPKEEP
            counts[best] = counts.get(best, 0) + 1
    except Exception:
        pass

    # 3. Research
    try:
        started = False
        if len(api.research) < 2 and budget["res"] > 200:
            for d in DISC_ORDER:
                t = api.tree.get(d) or {}
                if t.get("status") != "open":
                    continue
                c = t.get("cost") or {}
                need = float(t.get("res_now") or c.get("res", 0) or 0)
                if budget["res"] >= need + DISC_RESERVE:
                    if str(api.cmd("research %s" % d)).startswith("ok"):
                        budget["res"] -= need
                        started = True
                        api.count("discovery_started", 1)
                break
        if not started and len(api.research) < 2 and budget["res"] > 350:
            for line in RESEARCH_ORDER:
                st = api.tech.get(line)
                if not st or st.get("status") != "open":
                    continue
                c = st.get("cost") or {}
                ok = True
                for k, v in c.items():
                    need = v + (250 if k == "res" else 0)
                    have = budget["res"] if k == "res" else api.stock.get(k, 0)
                    if have < need:
                        ok = False
                        break
                if ok:
                    if str(api.cmd("research %s" % line)).startswith("ok"):
                        for k, v in c.items():
                            if k in budget:
                                budget[k] -= v
                    break
    except Exception:
        pass

    # 4. Garrisons
    try:
        alive_ids = set(u["id"] for u in units)
        for k in list(garr.keys()):
            p = garr[k]
            pv = provs.get(p, {})
            if int(k) not in alive_ids or pv.get("owner") != "me":
                del garr[k]
                continue
            if (pv.get("unrest", 0) or 0) < 0.02 and (pv.get("integ", 0) or 0) >= 0.8:
                del garr[k]
        restless = api.people.get("restless", []) or []
        have_p = set(garr.values())
        rest_now = set(m["rest"])
        want = []
        for item in restless:
            try:
                p = int(item[1])
            except Exception:
                continue
            if p not in have_p and provs.get(p, {}).get("owner") == "me":
                want.append(p)
        for p in want[:3]:
            if len(garr) >= GARR_CAP or p in have_p:
                break
            cand = [u for u in combat
                    if str(u["id"]) not in garr and not u.get("path")
                    and u.get("state") == "ready" and not u.get("front")
                    and not u.get("expand") and not u.get("explore")
                    and u.get("rdy", 0) >= 40 and u["id"] not in rest_now
                    and u.get("prov") not in contact_set]
            if not cand:
                break
            u = cand[0]
            if str(api.cmd("move %d P%d" % (u["id"], p))).startswith("ok"):
                garr[str(u["id"])] = p
                have_p.add(p)
    except Exception:
        pass

    # 5. Pull back units out of supply; rest exhausted units; cap contact; single-hop expansion
    try:
        # scouts left outside supply are disbanded (they cannot be fed there)
        lost_recs = []
        for u in land_units:
            if u.get("type") != "rec":
                continue
            p = u.get("prov")
            if p is not None and not is_supplied_me(p) and p != rear and u.get("state") != "fighting":
                lost_recs.append(u["id"])
        if lost_recs:
            api.cmd("disband %s" % ids(lost_recs))

        rest = set(m["rest"])
        rest &= set(u["id"] for u in combat)
        for u in combat:
            uid = u["id"]
            p = u.get("prov")
            moving = bool(u.get("path"))
            # anything standing or marching where it is not supplied and not in contact goes home first
            if not is_supplied_me(p) and p != rear and p is not None and p not in contact_set:
                if not moving or u.get("state") in ("ready", "moving", "routing", "shaken"):
                    rest.add(uid)
                    api.cmd("move %d P%d" % (uid, rear))
                    continue
            if not moving and not is_supplied_me(p) and p != rear and p is not None:
                rest.add(uid)
                api.cmd("move %d P%d" % (uid, rear))
                continue
            if uid in rest:
                if u.get("rdy", 0) >= REST_UNTIL and u.get("str", 0) >= 70:
                    rest.discard(uid)
                elif p != rear and not moving:
                    api.cmd("move %d P%d" % (uid, rear))
            elif (p in contact_set and not moving
                  and (u.get("rdy", 100) < REST_BELOW or u.get("str", 100) < 40
                       or u.get("dry"))):
                rest.add(uid)
                api.cmd("move %d P%d" % (uid, rear))

        front_by = {}
        for u in combat:
            p = u.get("prov")
            if p in contact_set and u.get("front") and u["id"] not in rest:
                front_by.setdefault(p, []).append(u)
        for p, lst in front_by.items():
            over = len(lst) - cap.get(p, CONTACT_MIN)
            if over > 0:
                lst.sort(key=lambda u: u.get("rdy", 0))
                for u in lst[:over]:
                    if u.get("path"):
                        continue
                    rest.add(u["id"])
                    api.cmd("move %d P%d" % (u["id"], rear))
        m["rest"] = list(rest)

        idle = [
            u for u in combat
            if not u.get("path") and u.get("state") == "ready"
            and not u.get("front") and not u.get("expand") and not u.get("explore")
            and u["id"] not in rest and str(u["id"]) not in garr
            and not u.get("dry")
        ]
        front_all = sum(1 for u in combat if u.get("front"))
        room = front_cap - front_all

        # single-hop expansion: one unit per free neighbour, from a supplied province next to it
        taken_targets = set()
        for u in idle:
            if u.get("type") not in EXPAND_TYPES or u.get("rdy", 0) < 60 or u.get("str", 0) < 75:
                continue
            p = u.get("prov")
            if not is_supplied_me(p):
                continue
            for n in nbrs(p):
                pv = provs.get(n, {})
                if n in taken_targets or pv.get("owner") in ("me", "enemy"):
                    continue
                if not pv.get("explored", True) and not pv.get("terrain"):
                    continue
                supported = sum(1 for x in nbrs(n) if is_supplied_me(x))
                if supported < 2:
                    continue
                api.cmd("move %d P%d" % (u["id"], n))
                taken_targets.add(n)
                idle = [x for x in idle if x["id"] != u["id"]]
                break

        front_ids = []
        for u in idle:
            if contact and room > 0 and u.get("rdy", 0) >= 60 and u.get("str", 0) >= 60:
                front_ids.append(u["id"])
                room -= 1
        if front_ids:
            api.cmd("front %s" % ids(front_ids))
    except Exception:
        pass

    # 6. Economy: develop supplied, uncontested provinces, one job at a time
    try:
        rows = eco.get("provs", []) or []
        if (healthy and len(works) < 3 and now - m["dev_t"] >= 6
                and budget["res"] > DEV_RESERVE):
            done = False
            for pv in rows:
                p = pv.get("prov")
                if p is None or p in contact_set or p in queued or pv.get("dev", 0) >= 4:
                    continue
                if not provs.get(p, {}).get("supplied"):
                    continue
                if not affordable(pv.get("dev_cost")):
                    continue
                if str(api.cmd("develop P%d" % p)).startswith("ok"):
                    m["dev_t"] = now
                    queued.add(p)
                    done = True
                break
            if not done:
                for pv in rows:
                    p = pv.get("prov")
                    if (p is None or p in contact_set or p in queued
                            or pv.get("dev", 0) < 2 or pv.get("infra", 0) >= 2):
                        continue
                    if not provs.get(p, {}).get("supplied"):
                        continue
                    if not affordable(pv.get("infra_cost")):
                        continue
                    if str(api.cmd("build P%d" % p)).startswith("ok"):
                        m["dev_t"] = now
                        queued.add(p)
                    break
    except Exception:
        pass

    # 7. Refit outdated units
    try:
        if (now - m["refit_t"] >= REFIT_EVERY and api.old_units > 0
                and budget["res"] > 900):
            rc = api.refit_cost or {}
            spent = {"res": 0.0, "steel": 0.0, "oil": 0.0, "rare": 0.0}
            pick = []
            for u in combat:
                if not u.get("old") or not u.get("can_refit") or u.get("path"):
                    continue
                if u.get("prov") in contact_set or u.get("state") != "ready":
                    continue
                if str(u["id"]) in garr:
                    continue
                c = rc.get(u.get("type"), {}) or {}
                okk = True
                for k in ("res", "steel", "oil", "rare"):
                    have = budget["res"] if k == "res" else budget.get(k, 0)
                    if have - spent[k] - float(c.get(k, 0) or 0) < (DEV_RESERVE if k == "res" else 0):
                        okk = False
                        break
                if not okk:
                    continue
                for k in spent:
                    spent[k] += float(c.get(k, 0) or 0)
                pick.append(u["id"])
                if len(pick) >= 30:
                    break
            if pick:
                if str(api.cmd("refit %s" % ids(pick))).startswith("ok"):
                    budget["res"] -= spent["res"]
                    for k in ("steel", "oil", "rare"):
                        budget[k] -= spent[k]
                    m["refit_t"] = now
                    api.count("refit_batch", 1)
    except Exception:
        pass

    # 8. Policies
    try:
        if now - m["pol_t"] >= 96:
            pol = api.people.get("policies", {}) or {}
            can_ch = api.people.get("can_choose", {}) or {}
            for area, want_c in POLICY_WANT.items():
                if pol.get(area) != want_c and want_c in can_ch.get(area, []):
                    if str(api.cmd("policy %s %s" % (area, want_c))).startswith("ok"):
                        m["pol_t"] = now
                        break
    except Exception:
        pass

    # 9. Depots
    try:
        need = 150.0 if len(api.depots) < 2 else 300.0
        if (now - m["depot_t"] >= DEPOT_EVERY and budget["res"] > need + 100
                and len(api.depots) < MAX_DEPOTS and own):
            dist = {}
            frontier = []
            for p, pv in provs.items():
                if pv.get("owner") != "me":
                    dist[p] = 0
                    frontier.append(p)
            while frontier:
                nxt = []
                for p in frontier:
                    for n in nbrs(p):
                        if n in dist or provs.get(n, {}).get("owner") != "me":
                            continue
                        dist[n] = dist[p] + 1
                        nxt.append(n)
                frontier = nxt
            cands = [p for p in own if provs.get(p, {}).get("supplied")
                     and p not in api.depots and dist.get(p, 0) >= 3]
            if not cands and len(api.depots) < 2:
                cands = [p for p in own if provs.get(p, {}).get("supplied")
                         and p not in api.depots and dist.get(p, 0) >= 1]
            if cands:
                pick = max(cands, key=lambda p: (dist.get(p, 0),
                                                 1 if provs[p].get("city") else 0,
                                                 provs[p].get("mp", 0)))
                if str(api.cmd("depot P%d 1" % pick)).startswith("ok"):
                    budget["res"] -= 150
                    m["depot_t"] = now
                    api.count("depot_opened", 1)
    except Exception:
        pass

    # 10. Prepared attacks: only into provinces with at least two supplied neighbours of ours
    try:
        alive = {u["id"]: u for u in units}
        for k in list(m["prep"].keys()):
            if now - m["prep"][k]["t"] > 60:
                del m["prep"][k]

        launched = False
        for k, pl in list(m["prep"].items()):
            if now - pl["t"] >= PREP_HOURS:
                live = [i for i in pl["ids"]
                        if i in alive and alive[i].get("state") in ("preparing", "ready", "defending")
                        and alive[i].get("rdy", 0) >= 50 and not alive[i].get("dry")
                        and is_supplied_me(alive[i].get("prov"))]
                if len(live) >= MIN_FORCE:
                    api.cmd("move %s P%d" % (ids(live), int(k)))
                del m["prep"][k]
                launched = True
                break

        if not launched and healthy:
            rest = set(m["rest"])
            avail = {}
            for u in combat:
                if (u.get("str", 0) >= 75 and u.get("rdy", 0) >= ASSAULT_RDY and not u.get("path")
                        and u.get("state") in ("ready", "defending") and u["id"] not in rest
                        and not u.get("dry")
                        and is_supplied_me(u.get("prov"))
                        and str(u["id"]) not in garr):
                    avail.setdefault(u.get("prov"), []).append(u)
            best = None
            for T, pv in provs.items():
                if pv.get("owner") != "enemy" or str(T) in m["prep"]:
                    continue
                if api.owner_name.get(T) in api.pacts:
                    continue
                adj = [p for p in nbrs(T) if is_supplied_me(p)]
                if len(adj) < 2:
                    continue
                e = api.enemy.get(T)
                if not e:
                    continue
                force = []
                for p in adj:
                    force.extend(avail.get(p, []))
                if len(force) < MIN_FORCE:
                    continue
                tm = TERRAIN_DFN.get(pv.get("terrain"), 1.0)
                dm = tm * (1.25 if pv.get("city") else 1.0) * (1.25 ** (pv.get("fort", 0) or 0))
                uncertain = 1.0 if e.get("exact") else 1.3
                epow = (e.get("str", 0) / 100.0) * 12.0 * dm * uncertain
                fpow = 0.0
                tot_str = 0.0
                for u in force:
                    atk = api.stats.get(u["type"], {}).get("atk", 10)
                    xp = u.get("xp", 25)
                    fpow += (u.get("str", 0) / 100.0) * atk * (0.85 + 0.35 * xp / 100.0)
                    tot_str += u.get("str", 0)
                ratio = fpow / max(epow, 0.1)
                if ratio < ASSAULT_RATIO:
                    continue
                n = len(force)
                feat = [
                    math.log((tot_str + 1.0) / (e.get("str", 0) + 1.0)),
                    tm,
                    float(pv.get("fort", 0) or 0),
                    1.0 if pv.get("city") else 0.0,
                    0.14,
                    sum(u.get("rdy", 0) for u in force) / (100.0 * n),
                    sum(1 for u in force if u.get("type") in HEAVY) / float(n),
                    float(len(set(u.get("prov") for u in force))),
                ]
                pt = take_prob(feat)
                if pt < ASSAULT_P:
                    api.count("plan_skipped_low_odds", 1)
                    continue
                if best is None or pt > best[0]:
                    best = (pt, T, force)

            if best is not None:
                _, T, force = best
                fids = [u["id"] for u in force]
                api.cmd("prepare %s P%d" % (ids(fids), T))
                m["prep"][str(T)] = {"t": now, "ids": fids}
                api.count("plan_started", 1)
    except Exception:
        pass

    # 11. Diplomacy
    try:
        touch = set()
        for p in own:
            for n in nbrs(p):
                f = api.owner_name.get(n)
                if f and f != api.me:
                    touch.add(f)
        for f in api.met:
            if f in api.pacts or f not in touch:
                continue
            last = m["pact_offer"].get(f, -999)
            if now - last >= PACT_EVERY:
                api.cmd("offer %s pact 120" % f)
                m["pact_offer"][f] = now
        for f in list(api.pacts.keys()):
            if f in touch and now - m["access_offer"].get(f, -999) >= ACCESS_EVERY:
                api.cmd("offer %s access" % f)
                m["access_offer"][f] = now
        for o in api.offers_in:
            if o.get("kind") in ("pact", "alliance", "access"):
                api.cmd("accept %s" % o.get("id"))
    except Exception:
        pass
```

REVIEW: the new file targets stranding: scouts outside supply are disbanded, and combat units marching or standing in unsupplied land are pulled back to the rear, while the rest of the policy is unchanged.