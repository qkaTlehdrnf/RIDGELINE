The last war ended with 2 provinces, 16 units, and 0 of 17 defended assaults taken. Assaults cost 13,103 strength against 1,809 for the defenders, so I'm dropping the strike-group attacks and making the army defensive. Recruitment shifts toward cheap defensive lines, and the upkeep gate loosens because 5,214 res and 23,411 manpower sit unused. Depots stay deep inside the land, and the research and economy logic is kept.

```python
ECON = ["farming", "conscription", "medicine", "logistics", "industry", "discipline",
        "mining", "drilling", "refining", "fieldworks", "drill", "staffwork"]
MILLINES = ["mil.protection", "inf.protection", "mtn.protection", "eng.protection",
            "inf.weapons", "mot.weapons", "arm.weapons", "art.weapons",
            "arm.protection", "mot.mobility", "grn.weapons", "atg.weapons"]
DEPOSIT = {"mining": "steel", "drilling": "oil", "refining": "rare", "staffwork": None}
# defensive mix: the army holds its land, it does not assault
TARGET = {"inf": 0.30, "mil": 0.10, "mtn": 0.15, "eng": 0.05, "art": 0.15,
          "cav": 0.05, "atg": 0.05, "grn": 0.05, "mot": 0.05, "arm": 0.05,
          "mec": 0.03, "hvt": 0.02, "rkt": 0.02}
ATTACK = ("arm", "mot", "art", "grn", "atg", "hvt", "mec", "rkt")
FRONTT = ("inf", "mil", "mtn", "eng", "cav")
DISC = ["iron_working", "siege_engines", "masonry", "horse_riding", "galleys", "roads",
        "irrigation", "stirrup", "pikes_crossbows", "hillmen", "trebuchet", "castles",
        "sailing", "crop_rotation", "gunpowder", "matchlock", "banking", "grenadiers",
        "dragoons", "steam_power", "sanitation", "fertiliser", "vaccination",
        "public_schooling", "rifling", "steel_guns", "field_engineering", "railways",
        "combustion", "machine_guns", "tanks", "heavy_artillery", "anti_tank_guns",
        "flight", "bombers", "mechanisation", "assault_rifles", "heavy_armour",
        "rocket_artillery", "jet_engines", "carriers", "ironclads", "submarines",
        "dreadnoughts", "navigation", "ships_of_the_line", "composite_armour",
        "rocketry", "satellites", "guided_weapons", "antibiotics", "green_revolution",
        "contraception", "ballistic_missiles"]
RES_KEYS = ("res", "mp", "steel", "oil", "rare", "coal", "rubber")


def tick(api):
    m = api.mem
    t = api.t
    units = api.units
    provs = api.provs
    cap = api.capital
    m["n"] = m.get("n", 0) + 1

    def cmd(s):
        try:
            return api.cmd(s)
        except Exception:
            return "err"

    def ids(lst):
        return ",".join(str(u["id"]) for u in lst)

    def nid(x):
        try:
            return int(str(x).replace("~", "").replace("P", "").strip())
        except Exception:
            return None

    def nbrs(p):
        pr = provs.get(p)
        if not pr:
            return []
        out = []
        for x in pr.get("nbrs", []):
            v = nid(x)
            if v is not None:
                out.append(v)
        return out

    def free(u):
        return (not u.get("path") and u.get("state") == "ready"
                and not u.get("front") and not u.get("expand")
                and not u.get("explore"))

    def count(name):
        try:
            api.count(name)
        except Exception:
            pass

    pact_set = set(api.pacts.keys()) if api.pacts else set()

    # ---- diplomacy ----
    try:
        seen = m.get("offer_seen", {})
        for o in (api.offers_in or []):
            oid = o.get("id")
            if oid is None or oid in seen:
                continue
            seen[oid] = t
            if o.get("kind") == "pact":
                cmd("accept %s" % oid)
            elif o.get("kind") == "trade":
                got = o.get("they_give", {}) or {}
                paid = o.get("you_give", {}) or {}
                useful = sum(got.get(k, 0) for k in ("oil", "steel", "rare"))
                pay_res = paid.get("res", 0)
                if useful > 0 and set(paid.keys()) <= {"res"} \
                        and pay_res <= 0.5 * useful and api.stock.get("res", 0) >= pay_res + 100:
                    cmd("accept %s" % oid)
        m["offer_seen"] = {k: v for k, v in seen.items() if t - v < 500}
        pt = m.get("pact_t", {})
        for f in (api.met or []):
            if f in pact_set:
                continue
            if t - pt.get(f, -999) >= 240:
                cmd("offer %s pact" % f)
                pt[f] = t
        m["pact_t"] = pt
    except Exception:
        pass

    owned = [p for p, pr in provs.items() if pr.get("owner") == "me"]
    owned_set = set(owned)
    enemy_near = {}
    for p in owned:
        for n in nbrs(p):
            q = provs.get(n)
            if q and q.get("owner") == "enemy" and n not in pact_set:
                enemy_near.setdefault(n, []).append(p)
    enemy_adj = set(v for lst in enemy_near.values() for v in lst)

    # depth: steps from the enemy front through my own land
    depth = {}
    frontier = list(enemy_adj)
    for p in frontier:
        depth[p] = 0
    d = 0
    while frontier and d < 8:
        d += 1
        nxt = []
        for p in frontier:
            for n in nbrs(p):
                if n in depth or provs.get(n, {}).get("owner") != "me":
                    continue
                depth[n] = d
                nxt.append(n)
        frontier = nxt

    keep = 40 if api.income >= 0 else 100
    pool = {"res": api.stock.get("res", 0) - keep, "mp": api.mp,
            "steel": api.stock.get("steel", 0), "oil": api.stock.get("oil", 0),
            "rare": api.stock.get("rare", 0), "coal": api.stock.get("coal", 0),
            "rubber": api.stock.get("rubber", 0)}

    def pay(d_):
        if not d_:
            return False
        for k in RES_KEYS:
            if pool.get(k, 0) < d_.get(k, 0):
                return False
        return True

    def spend(d_):
        for k in RES_KEYS:
            pool[k] = pool.get(k, 0) - d_.get(k, 0)

    ush = (api.budget or {}).get("upkeep_share", 0) or 0

    # ---- population policy ----
    try:
        if t - m.get("pol_t", -999) >= 96:
            m["pol_t"] = t
            pe = api.people or {}
            can = pe.get("can_choose", {}) or {}
            pol = pe.get("policies", {}) or {}
            if "public" in (can.get("health", []) or []) and pol.get("health") != "public" \
                    and api.stock.get("res", 0) > 300:
                cmd("policy health public")
    except Exception:
        pass

    # ---- discoveries: one at a time ----
    disc_n = 0
    try:
        opn = (api.budget or {}).get("open_discoveries", {}) or {}
        running = [r[0] for r in api.research]
        if not any(r in DISC for r in running) and len(api.research) < 2:
            for dname in DISC:
                info = opn.get(dname)
                if not info or not info.get("can_pay_now"):
                    continue
                c = info.get("cost") or {}
                if not pay(c):
                    continue
                if api.stock.get("res", 0) < c.get("res", 0) + 60:
                    continue
                if cmd("research " + dname).startswith("ok"):
                    disc_n = 1
                    spend(c)
                    break
    except Exception:
        pass

    # ---- upgrades fill the remaining slot ----
    try:
        types_have = set(u["type"] for u in units)
        busy = set(r[0] for r in api.research)
        slots = 2 - len(api.research) - disc_n
        for line in ECON + MILLINES:
            if slots <= 0:
                break
            if line in busy:
                continue
            if "." in line and line.split(".")[0] not in types_have:
                continue
            if line in DEPOSIT:
                dep = DEPOSIT[line]
                if dep and not any(provs[p].get(dep, 0) > 0 for p in owned):
                    continue
            tk = api.tech.get(line)
            if not tk or tk.get("status") != "open" or tk.get("level", 0) >= 3:
                continue
            cost = tk.get("cost")
            if not pay(cost):
                continue
            if cmd("research " + line).startswith("ok"):
                spend(cost)
                slots -= 1
    except Exception:
        pass

    # ---- depots: deep inside own land, never on the front ----
    try:
        deps = api.depots or {}
        loads = [(dd.get("load", 0) or 0) for dd in deps.values()]
        outs = [(dd.get("output", 1) or 1) for dd in deps.values()]
        hot = (max(loads) if loads else 0) > 25 or (min(outs) if outs else 1) < 0.8
        if t - m.get("dep_t", -99) >= 24 and len(deps) < 8 and pool.get("res", 0) >= 200:
            if hot or len(deps) < 2:
                best, bkey = None, None
                for p in owned:
                    if p in deps or not provs[p].get("supplied", True):
                        continue
                    if any(provs.get(n, {}).get("owner") == "enemy" for n in nbrs(p)):
                        continue
                    dp = depth.get(p, 8)
                    if dp < 3 or dp > 6:
                        continue
                    own_nb = sum(1 for n in nbrs(p) if provs.get(n, {}).get("owner") == "me")
                    key = (1 if provs[p].get("city") else 0, own_nb, -abs(dp - 4))
                    if bkey is None or key > bkey:
                        bkey, best = key, p
                if best is not None and cmd("depot P%d 1" % best).startswith("ok"):
                    m["dep_t"] = t
                    pool["res"] = pool.get("res", 0) - 150
    except Exception:
        pass

    # ---- economy ----
    try:
        eco = api.economy or {}
        works = eco.get("works") or []
        busy_work = set()
        for w in works:
            if len(w) >= 2:
                busy_work.add((w[0], nid(w[1])))
        if t - m.get("econ_t", -99) >= 12 and len(works) < 2 and pool.get("res", 0) >= 300:
            cands = []
            for pr in (eco.get("provs") or []):
                p = nid(pr.get("prov"))
                if p is not None and p in owned_set and p not in enemy_adj:
                    cands.append((p, pr))
            done = False
            if api.stock.get("coal", 0) >= 60 and m.get("econ_k", 0) % 2 == 0:
                for p, pr in cands[:3]:
                    if ("dev", p) in busy_work:
                        continue
                    dev = pr.get("dev", 0) or 0
                    room = pr.get("room", 0) or 0
                    if pr.get("can_dev") and dev + 1 <= room and pay(pr.get("dev_cost")):
                        if cmd("develop P%d" % p).startswith("ok"):
                            spend(pr.get("dev_cost") or {})
                            done = True
                            break
            if not done and api.stock.get("steel", 0) >= 60:
                for p, pr in cands[:3]:
                    if ("infra", p) in busy_work:
                        continue
                    if pr.get("can_infra") and (pr.get("infra", 0) or 0) < 3 \
                            and pay(pr.get("infra_cost")):
                        if cmd("build P%d" % p).startswith("ok"):
                            spend(pr.get("infra_cost") or {})
                            done = True
                            break
            m["econ_k"] = m.get("econ_k", 0) + 1
            if done:
                m["econ_t"] = t
                pool["res"] = pool.get("res", 0) - 50
    except Exception:
        pass

    # ---- refit outdated units ----
    try:
        bad = m.get("ref_bad", {})
        old = [u for u in units if u.get("old") and u.get("state") == "ready"
               and not u.get("path") and u.get("can_refit")
               and t - bad.get(u["id"], -999) >= 72]
        by_type = {}
        for u in old:
            by_type.setdefault(u["type"], []).append(u)
        for ty, lst in by_type.items():
            rc = api.refit_cost.get(ty)
            if not rc:
                continue
            afford = 99
            for k in ("res", "steel", "oil", "rare"):
                c = rc.get(k, 0)
                if c > 0:
                    afford = min(afford, int(max(pool.get(k, 0), 0) // c))
            n_ref = min(afford, 24, len(lst))
            if n_ref <= 0:
                continue
            batch = lst[:n_ref]
            if cmd("refit %s" % ids(batch)).startswith("ok"):
                for k in ("res", "steel", "oil", "rare"):
                    pool[k] = pool.get(k, 0) - rc.get(k, 0) * len(batch)
            else:
                for u in batch:
                    bad[u["id"]] = t
                count("refit_refused")
        m["ref_bad"] = {k: v for k, v in bad.items() if t - v < 72}
    except Exception:
        pass

    # ---- recruitment: defensive mix, upkeep gate loosened ----
    try:
        counts = {}
        for u in units:
            counts[u["type"]] = counts.get(u["type"], 0) + 1
        n0 = len(units)
        tgt = dict(TARGET)

        front_city = cap
        for p in owned:
            if provs[p].get("city") and p in enemy_adj and provs[p].get("supplied", False):
                front_city = p
                break
        if not provs.get(front_city, {}).get("supplied", True):
            front_city = cap

        if counts.get("rec", 0) < 2 and pay(api.unit_costs.get("rec")):
            if cmd("recruit rec 1 P%d" % cap).startswith("ok"):
                spend(api.unit_costs.get("rec"))
                counts["rec"] = counts.get("rec", 0) + 1

        if ush > 0.55:
            max_new = 0
        elif ush > 0.40:
            max_new = 2
        else:
            max_new = 8
        made = 0
        while made < max_new:
            best, bd = None, -1e9
            for ty, share in tgt.items():
                dc = api.unit_costs.get(ty)
                if not pay(dc):
                    continue
                deficit = share * (n0 + made + 1) - counts.get(ty, 0)
                if deficit > bd:
                    bd, best = deficit, ty
            if best is None:
                break
            if cmd("recruit %s 1 P%d" % (best, front_city)).startswith("ok"):
                spend(api.unit_costs.get(best))
                counts[best] = counts.get(best, 0) + 1
                made += 1
            else:
                break
        count("recruit_capped" if max_new < 8 else "recruit_open")
    except Exception:
        pass

    # ---- upkeep emergency ----
    try:
        if ush > 0.6:
            rear = [u for u in units if free(u) and u.get("prov") in owned_set
                    and u.get("prov") not in enemy_adj and u.get("str", 0) < 30
                    and u.get("type") != "rec"]
            rear.sort(key=lambda u: u.get("str", 0))
            rear = rear[:15]
            if rear and cmd("disband %s" % ids(rear)).startswith("ok"):
                count("disbanded")
    except Exception:
        pass

    # ---- unit roles: hold and defend, no assaults ----
    try:
        live = set(u["id"] for u in units)
        fort_set = set(x for x in m.get("fort", []) if x in live)
        rest_t = m.get("rest_t", {})

        for u in units:
            if u["type"] == "rec" and not u.get("explore") and not u.get("path") \
                    and u.get("state") == "ready":
                cmd("explore %d" % u["id"])

        # front-line units: pull the weak back to refit, dig the strong in
        border = [u for u in units if (u["type"] in FRONTT or u["type"] in ATTACK)
                  and not u.get("path") and u.get("state") == "ready"
                  and u.get("prov") in enemy_adj
                  and not u.get("expand") and not u.get("explore")]
        weak = [u for u in border if u.get("str", 0) < 40
                and t - rest_t.get(u["id"], -99) >= 24]
        if weak and cap is not None:
            cmd("move %s P%d" % (ids(weak), cap))
            for u in weak:
                rest_t[u["id"]] = t
        dig = [u for u in border if u["id"] not in fort_set and u.get("str", 0) >= 40
               and u["type"] in FRONTT]
        if dig:
            cmd("fortify %s" % ids(dig))
            fort_set.update(u["id"] for u in dig)

        interior = [u for u in units if u["type"] in FRONTT and free(u)
                    and u.get("prov") not in enemy_adj]
        neutral = list(api.neutral_border)
        n_exp = sum(1 for u in units if u.get("expand"))
        need = 2 * len(neutral) - n_exp
        sel = []
        if need > 0 and interior:
            interior.sort(key=lambda u: 0 if u["type"] == "mil" else 1)
            sel = interior[:need]
            cmd("expand %s" % ids(sel))
        sel_ids = set(u["id"] for u in sel)
        rest = [u for u in interior if u["id"] not in sel_ids]
        if rest:
            cmd("front %s" % ids(rest))

        # artillery and armour stay in the rear, behind the line, as a reserve
        reserve = [u for u in units if u["type"] in ATTACK and free(u)
                   and u.get("prov") not in enemy_adj]
        if reserve and cap is not None:
            cmd("hold %s" % ids(reserve))

        m["fort"] = list(fort_set)
        m["rest_t"] = {k: v for k, v in rest_t.items() if k in live}
    except Exception:
        pass

    m["last_t"] = t
```

REVIEW: The central problem was assaulting into much larger enemy stacks (0 of 17 taken), so the file now holds and digs in, and the strike-group logic is removed.