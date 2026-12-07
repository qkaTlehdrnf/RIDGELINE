I'm replacing the file rather than keeping it, because two problems from the review are still unfixed. Units stay dry and unsupplied at P716, P717, P950 and P951 because the rescue step sends them to one fixed rear city, which may be unreachable from where they stand. The Gallia and Iberia pacts also lapse without renewal. The new rescue step walks each stranded unit to the nearest supplied province of ours it can reach over our own land. The diplomacy step re-offers a pact in the last 96 hours before one ends, and offers again sooner after a lapse. The rest of the policy is unchanged. I have not tested this file.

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
EXPAND_CAP = 40
CONTACT_MIN = 6
CONTACT_CAP = 30
ARMY_BASE = 12
ARMY_PER_PROV = 4
MAX_DEPOTS = 4
DEPOT_EVERY = 48
ASSAULT_RATIO = 5.0
ASSAULT_P = 0.65
ASSAULT_RDY = 70
MIN_FORCE = 12
PREP_HOURS = 14
PACT_EVERY = 48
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
RESCUE_MAX = 40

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
    # safest recruitable city: a supplied city of ours, furthest from foreign land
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

    def interior_dist():
        dist = {}
        frontier = []
        for p, pv in provs.items():
            if pv.get("owner") != "me":
                dist[p] = 0
                frontier.append(p)
        while frontier:
            nxt = []
            for p in frontier:
                dp = dist[p]
                for n in nbrs(p):
                    if n in dist or provs.get(n, {}).get("owner") != "me":
                        continue
                    dist[n] = dp + 1
                    nxt.append(n)
            frontier = nxt
        return dist

    def nearest_supplied(start, avoid):
        # BFS over our own land from start to the nearest supplied province of ours
        seen = set([start])
        frontier = [start]
        while frontier:
            nxt = []
            for p in frontier:
                for n in nbrs(p):
                    if n in seen:
                        continue
                    seen.add(n)
                    pv = provs.get(n, {})
                    if pv.get("owner") != "me":
                        continue
                    if pv.get("supplied") and n not in avoid:
                        return n
                    nxt.append(n)
            frontier = nxt
        return None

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

    # 0a. Rescue stranded troops: at sea or cut off from supply, walk to the nearest
    #     supplied province of ours (over our own land); the hopelessly weak are disbanded
    try:
        rescued = 0
        for u in units:
            if rescued >= RESCUE_MAX:
                break
            if u.get("dom", 0) != 0 or u.get("path"):
                continue
            if u.get("state") in ("assault", "defending"):
                continue
            stranded = bool(u.get("at_sea")) or (u.get("supplied") is False)
            if not stranded:
                continue
            if (u.get("str", 100) or 0) < 20:
                api.cmd("disband %d" % u["id"])
                continue
            here = u.get("prov")
            if u.get("at_sea"):
                target = rear
            else:
                target = nearest_supplied(here, contact_set)
                if target is None:
                    target = rear
            if target is not None and target != here:
                api.cmd("move %d P%d" % (u["id"], target))
                rescued += 1
        if rescued:
            api.count("rescue_moves", rescued)
    except Exception:
        pass

    # 0. Upkeep governor: when the purse runs down, release the weakest idle units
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

    # 1. Scouting: two recs explore for land; only idle ones are sent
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
                    and u.get("state") == "ready"):
                api.cmd("explore %d" % u["id"])
                sent += 1
    except Exception:
        pass

    # 2. Recruiting: only in listed cities, only while the economy carries it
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

    # 3. Research: one discovery slot, one upgrade slot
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

    # 4. Garrisons: hold provinces where unrest is building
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

    # 5. Rest exhausted units in the rear; cap each contact province; fill the front
    try:
        rest = set(m["rest"])
        rest &= set(u["id"] for u in combat)
        for u in combat:
            uid = u["id"]
            p = u.get("prov")
            moving = bool(u.get("path"))
            if uid in rest:
                if u.get("rdy", 0) >= REST_UNTIL and u.get("str", 0) >= 70:
                    rest.discard(uid)
                elif p != rear and not moving:
                    api.cmd("move %d P%d" % (uid, rear))
            elif (p in contact_set and not moving
                  and (u.get("rdy", 100) < REST_BELOW or u.get("str", 100) < 40)):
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
        ]
        expanding = sum(1 for u in combat if u.get("expand"))
        front_all = sum(1 for u in combat if u.get("front"))
        room = front_cap - front_all
        expand_ids, front_ids = [], []
        for u in idle:
            if api.neutral_border and u.get("type") in EXPAND_TYPES and expanding < EXPAND_CAP \
                    and u.get("rdy", 0) >= 60:
                expand_ids.append(u["id"])
                expanding += 1
            elif contact and room > 0 and u.get("rdy", 0) >= 60:
                front_ids.append(u["id"])
                room -= 1
        if expand_ids:
            api.cmd("expand %s" % ids(expand_ids))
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

    # 7. Refit outdated units the game says can be refitted now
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

    # 8. Policies: adopt the wanted choice once it is open to us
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

    # 9. Depots spread through the interior, so no single loss takes the treasury
    try:
        need = 150.0 if len(api.depots) < 2 else 300.0
        if (now - m["depot_t"] >= DEPOT_EVERY and budget["res"] > need + 100
                and len(api.depots) < MAX_DEPOTS and own):
            dist = interior_dist()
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

    # 10. Prepared attacks: launch old plans, else start the best plan that passes both gates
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
                        and alive[i].get("rdy", 0) >= 50]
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
                        and str(u["id"]) not in garr):
                    avail.setdefault(u.get("prov"), []).append(u)
            best = None
            for T, pv in provs.items():
                if pv.get("owner") != "enemy" or str(T) in m["prep"]:
                    continue
                if api.owner_name.get(T) in api.pacts:
                    continue
                adj = [p for p in nbrs(T) if provs.get(p, {}).get("owner") == "me"]
                if not adj:
                    continue
                e = api.enemy.get(T)
                if not e:
                    continue  # never attack blind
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

    # 11. Diplomacy: pacts with neighbours (renewed before they end), roads open, accept offers
    try:
        touch = set()
        for p in own:
            for n in nbrs(p):
                f = api.owner_name.get(n)
                if f and f != api.me:
                    touch.add(f)
        pacts = api.pacts or {}
        for f, info in list(pacts.items()):
            ends = info.get("ends") if isinstance(info, dict) else None
            if ends is not None and ends - now <= 96 and f in touch \
                    and now - m["pact_offer"].get(f, -999) >= 12:
                api.cmd("offer %s pact 120" % f)
                m["pact_offer"][f] = now
        for f in api.met:
            if f in pacts or f not in touch:
                continue
            last = m["pact_offer"].get(f, -999)
            if now - last >= PACT_EVERY:
                api.cmd("offer %s pact 120" % f)
                m["pact_offer"][f] = now
        for f in list(pacts.keys()):
            if f in touch and now - m["access_offer"].get(f, -999) >= ACCESS_EVERY:
                api.cmd("offer %s access" % f)
                m["access_offer"][f] = now
        for o in api.offers_in:
            if o.get("kind") in ("pact", "alliance", "access"):
                api.cmd("accept %s" % o.get("id"))
    except Exception:
        pass
```