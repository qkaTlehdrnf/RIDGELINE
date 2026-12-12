I'm rewriting the file rather than keeping it. The record shows 0 of 32 assaults on defended provinces succeeded, 27 of 29 assaults on my provinces succeeded, and about 200 units are on outdated models. The new file drops offensives entirely and holds a defensive line. Hurt units retreat toward the capital along my own provinces. Front stacks are capped per border province. Old units with almost no strength are disbanded to cut upkeep. Recruitment is capped lower. Diplomacy, research, economy, depots and refits carry over from the current file.

```python
def tick(api):
    mem = api.mem
    now = api.t
    units = api.units
    provs = api.provs
    owned = [i for i, p in provs.items() if p.get("owner") == "me"]
    owned_set = set(owned)
    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    bud = api.budget or {}
    income = bud.get("income") or 0.0
    net_after = bud.get("net_after_training")
    if net_after is None:
        net_after = bud.get("net") or 0.0
    dl = bud.get("days_left")
    purse_ok = dl is None or dl > 20
    busy = len(api.research)
    tree = api.tree or {}
    disc_running = any(d.get("status") == "researching" for d in tree.values())

    W = {"res": 1.0, "mp": 1.0, "steel": 3.0, "oil": 3.0, "rare": 4.0}

    def val(d):
        s = 0.0
        for k, n in (d or {}).items():
            s += W.get(k, 1.0) * n
        return s

    def affordable(o):
        for k, n in (o.get("you_give") or {}).items():
            if api.stock.get(k, 0) < n:
                return False
        return True

    pact_names = set()
    for f, pd in api.pacts.items():
        e = pd.get("ends")
        if e is None or e > now:
            pact_names.add(f)

    # ---- diplomacy ----
    try:
        for o in api.offers_in:
            try:
                if o.get("kind") == "pact":
                    api.cmd("accept %d" % o["id"])
                elif affordable(o) and val(o.get("they_give")) >= 1.3 * val(o.get("you_give")):
                    api.cmd("accept %d" % o["id"])
                else:
                    api.cmd("reject %d" % o["id"])
            except Exception:
                pass
    except Exception:
        pass

    try:
        pof = mem.setdefault("pof", {})
        if now < 2000:
            nb_fac = set()
            for i in owned:
                for nb in provs[i].get("nbrs", []):
                    f = api.owner_name.get(nb)
                    if f:
                        nb_fac.add(f)
            for f in api.met:
                if f in pact_names or f not in nb_fac:
                    continue
                if now - pof.get(f, -1000) < 72:
                    continue
                api.cmd("offer %s pact 240" % f)
                pof[f] = now
    except Exception:
        pass

    try:
        if api.met and not mem.get("said"):
            for f in api.met:
                api.cmd("say %s Abyssinia seeks peace and free land. Keep out of our provinces and we keep out of yours." % f)
            mem["said"] = now
    except Exception:
        pass

    # ---- people ----
    try:
        if now - mem.get("pol_t", -200) >= 48:
            mem["pol_t"] = now
            ppl = api.people or {}
            can = ppl.get("can_choose", {}) or {}
            pol = ppl.get("policies", {}) or {}
            if ("public" in (can.get("health") or [])) and pol.get("health") != "public" and api.res >= 200:
                api.cmd("policy health public")
    except Exception:
        pass

    # ---- research ----
    try:
        PRI = ["irrigation", "iron_working", "horse_riding", "masonry", "roads",
               "siege_engines", "crop_rotation", "pikes_crossbows", "stirrup",
               "banking", "castles", "trebuchet", "galleys", "gunpowder", "matchlock",
               "steam_power", "sanitation", "vaccination", "public_schooling", "railways",
               "rifling", "steel_guns", "field_engineering", "ironclads", "machine_guns",
               "combustion", "tanks", "anti_tank_guns", "heavy_artillery", "flight",
               "dreadnoughts", "mechanisation", "assault_rifles", "fertiliser",
               "antibiotics", "jet_engines", "carriers", "composite_armour",
               "green_revolution", "contraception"]
        if busy < 2 and not disc_running and purse_ok:
            opens = [n for n, d in tree.items() if d.get("status") == "open"]
            pri = [n for n in PRI if n in opens]
            rest = sorted([n for n in opens if n not in PRI],
                          key=lambda n: tree[n].get("res_now") or 0)
            for n in pri + rest:
                rn = tree[n].get("res_now") or 0
                if api.res - rn < 200:
                    continue
                r = api.cmd("research " + n)
                if r.startswith("ok"):
                    api.count("discovery_started")
                    break
    except Exception:
        pass

    # ---- upgrades (defence and attack of what I field) ----
    try:
        if busy < 2 and purse_ok and api.res >= 400:
            pri = ["inf.protection", "mil.weapons", "inf.weapons", "farming", "conscription",
                   "discipline", "staffwork", "mining", "fieldworks", "logistics",
                   "drilling", "mot.mobility", "arm.weapons", "arm.protection"]
            names = [l for l in pri if l in api.tech] + [l for l in api.tech if l not in pri]
            for line in names:
                tv = api.tech.get(line) or {}
                if tv.get("status") != "open":
                    continue
                cost = tv.get("cost") or {}
                ok = all(api.stock.get(k, 0) >= cost[k] + (200 if k == "res" else 0) for k in cost)
                if ok and api.cmd("research " + line).startswith("ok"):
                    break
    except Exception:
        pass

    # ---- economy ----
    try:
        works = api.economy.get("works", []) or []
        if now - mem.get("eco_t", -100) >= 12 and len(works) < 3 and purse_ok:
            mem["eco_t"] = now
            in_progress = set()
            for w in works:
                try:
                    in_progress.add((w[0], w[1]))
                except Exception:
                    pass
            done_dev = False
            done_inf = False
            for e in api.economy.get("provs", []):
                p = e.get("prov")
                if p is None or provs.get(p, {}).get("owner") != "me":
                    continue
                dev = e.get("dev", 0)
                room = e.get("room", 0)
                if (not done_dev and dev < room and dev < 5 and e.get("can_dev")
                        and ("dev", p) not in in_progress):
                    dc = e.get("dev_cost") or {}
                    if (api.stock.get("res", 0) - dc.get("res", 0) >= 250
                            and api.stock.get("coal", 0) >= dc.get("coal", 0)):
                        if api.cmd("develop P%d" % p).startswith("ok"):
                            done_dev = True
                            in_progress.add(("dev", p))
                if (not done_inf and e.get("infra", 0) < 2 and e.get("can_infra")
                        and ("infra", p) not in in_progress):
                    ic = e.get("infra_cost") or {}
                    if (api.stock.get("res", 0) - ic.get("res", 0) >= 250
                            and api.stock.get("steel", 0) >= ic.get("steel", 0)):
                        if api.cmd("build P%d" % p).startswith("ok"):
                            done_inf = True
                            in_progress.add(("infra", p))
                if done_dev and done_inf:
                    break
    except Exception:
        pass

    # ---- depots: keep several, far from the border, so one loss does not take the treasury ----
    try:
        if now - mem.get("dep_t", -100) >= 24 and api.stock.get("res", 0) >= 300:
            mem["dep_t"] = now
            dep = set(int(k) for k in api.depots.keys())
            want = min(4, 2 + len(owned) // 40)
            if len(dep) < want:
                bq = [p for p in api.border if p in owned_set]
                bd = {p: 0 for p in bq}
                q = list(bq)
                qi = 0
                while qi < len(q):
                    x = q[qi]
                    qi += 1
                    for nb in provs.get(x, {}).get("nbrs", []):
                        if nb in bd or nb not in owned_set:
                            continue
                        bd[nb] = bd[x] + 1
                        q.append(nb)
                cands = []
                for p in bd:
                    if p in dep or not provs.get(p, {}).get("supplied"):
                        continue
                    if any(d in dep for d in provs.get(p, {}).get("nbrs", [])):
                        continue
                    sc = bd[p] + (1 if provs.get(p, {}).get("city") else 0)
                    cands.append((sc, p))
                if cands:
                    cands.sort(reverse=True)
                    if cands[0][0] >= 2:
                        api.cmd("depot P%d 1" % cands[0][1])
    except Exception:
        pass

    # ---- refit: only healthy units in quiet places ----
    try:
        if api.old_units > 0 and purse_ok:
            rcost = api.refit_cost or {}
            budget = dict(api.stock)
            ids = []
            for u in units:
                if len(ids) >= 20:
                    break
                if not u.get("old") or not u.get("can_refit") or u.get("path"):
                    continue
                if u.get("state") != "ready" or u.get("fighting") or u.get("str", 0) < 80:
                    continue
                c = rcost.get(u["type"])
                if not c:
                    continue
                if budget.get("res", 0) - c.get("res", 0) < 300:
                    continue
                if any(budget.get(k, 0) < c.get(k, 0) for k in ("steel", "oil", "rare")):
                    continue
                for k in ("res", "steel", "oil", "rare"):
                    budget[k] = budget.get(k, 0) - c.get(k, 0)
                ids.append(str(u["id"]))
            if ids:
                api.cmd("refit " + ",".join(ids))
    except Exception:
        pass

    # ---- BFS tree of my land toward the capital: retreat paths ----
    par = {}
    try:
        cap = api.capital
        par = {cap: None}
        q = [cap]
        qi = 0
        while qi < len(q):
            x = q[qi]
            qi += 1
            for nb in provs.get(x, {}).get("nbrs", []):
                if nb in owned_set and nb not in par:
                    par[nb] = x
                    q.append(nb)
    except Exception:
        par = {}

    # ---- retreat hurt units from the border, disband wrecks in the rear ----
    try:
        for u in units:
            if u.get("path") or u.get("state") in ("moving", "assault", "routing"):
                continue
            if u["type"] == "rec":
                continue
            p = u["prov"]
            s = u.get("str", 100)
            if p in api.border and s < 50:
                nxt = par.get(p)
                if nxt is not None:
                    api.cmd("move %d P%d" % (u["id"], nxt))
                    api.count("retreat")
            elif p not in api.border and s < 12 and u.get("state") == "ready":
                api.cmd("disband %d" % u["id"])
                api.count("disband_wreck")
    except Exception:
        pass

    # ---- recruitment: modest, supplied cities only, safest first ----
    try:
        if purse_ok and api.res >= 200:
            bad = mem.setdefault("badcity", {})
            safe = []
            for c in api.cities:
                pc = provs.get(c, {})
                if pc.get("owner") != "me" or not pc.get("supplied"):
                    continue
                if now - bad.get(c, -1000) < 24:
                    continue
                cd = api.city_dist.get(c)
                safe.append((cd if cd is not None else 99, c))
            if safe:
                safe.sort(reverse=True)
                rc = safe[0][1]
                hurt = sum(1 for u in units if u.get("str", 100) < 50)
                cap_units = 140 + 5 * len(owned)
                weights = {"inf": 3, "mil": 1, "cav": 1, "art": 2, "arm": 1, "mot": 1,
                           "atg": 1, "eng": 1, "mtn": 1, "mec": 1, "hvt": 1, "grn": 1}
                st = dict(api.stock)
                upk = bud.get("upkeep_per_unit") or {}
                spare = net_after - 0.15 * income
                res = api.res
                mp = api.mp
                total = len(units)
                if hurt > len(units) * 0.2:
                    spare = -1
                for _ in range(10):
                    if total >= cap_units or spare <= 0:
                        break
                    best = None
                    bs = 1e9
                    for ty, w in weights.items():
                        uc = api.unit_costs.get(ty)
                        if not uc:
                            continue
                        if res - uc.get("res", 0) < 300 or mp - uc.get("mp", 0) < 50:
                            continue
                        if any(st.get(k, 0) < uc.get(k, 0) for k in ("steel", "oil", "rare")):
                            continue
                        if spare - upk.get(ty, 0.1) < 0:
                            continue
                        sc = (counts.get(ty, 0) + 1) / float(w)
                        if sc < bs:
                            bs = sc
                            best = ty
                    if best is None:
                        break
                    r = api.cmd("recruit %s 1 P%d" % (best, rc))
                    if not r.startswith("ok"):
                        bad[rc] = now
                        break
                    uc = api.unit_costs[best]
                    res -= uc.get("res", 0)
                    mp -= uc.get("mp", 0)
                    spare -= upk.get(best, 0.1)
                    for k in ("steel", "oil", "rare"):
                        st[k] = st.get(k, 0) - uc.get(k, 0)
                    counts[best] = counts.get(best, 0) + 1
                    total += 1
    except Exception:
        pass

    # ---- garrisons for restless provinces ----
    gar_ids = []
    try:
        restless = []
        for pair in (api.people or {}).get("restless", []) or []:
            try:
                restless.append(pair[1])
            except Exception:
                pass
        gar_now = [u for u in units if u.get("garrison")]
        need = min(6, len(restless) - len(gar_now))
        if need > 0:
            for u in units:
                if len(gar_ids) >= need:
                    break
                if u.get("path") or u.get("state") != "ready" or u.get("str", 100) < 60:
                    continue
                if u["type"] == "rec" or u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
                    continue
                if u["prov"] in api.border:
                    continue
                gar_ids.append(str(u["id"]))
            if gar_ids:
                api.cmd("garrison " + ",".join(gar_ids))
    except Exception:
        pass

    # ---- front: hold the border with capped stacks; the rest waits behind ----
    try:
        explore_ids, expand_ids, front_ids = [], [], []
        for u in units:
            if u.get("path") or u.get("state") in ("moving", "assault", "routing", "refitting"):
                continue
            if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
                continue
            if str(u["id"]) in gar_ids:
                continue
            if u.get("str", 100) < 50:
                continue
            if u["type"] == "rec":
                explore_ids.append(str(u["id"]))
            elif u["prov"] in api.border:
                front_ids.append(str(u["id"]))
            elif api.neutral_border and len(expand_ids) < 20 and u.get("str", 100) >= 80:
                expand_ids.append(str(u["id"]))
            else:
                front_ids.append(str(u["id"]))
        if explore_ids:
            api.cmd("explore " + ",".join(explore_ids))
        if expand_ids:
            api.cmd("expand " + ",".join(expand_ids))
        if front_ids:
            api.cmd("front " + ",".join(front_ids) + " max5")
    except Exception:
        pass

    mem["last_units"] = len(units)
```

```feedback
The API's per-unit tallies and the refusal list were useful. A per-province view of which border stacks are at risk, and an easy way to see whether a retreat path is cut off, would help a rewrite like this one.
```

REVIEW: The file was rewritten to stop offensives (0 of 32 assaults on defended land succeeded), retreat hurt units toward the capital, cap front stacks at 5 per border province, disband wrecked units in the rear, and recruit less.