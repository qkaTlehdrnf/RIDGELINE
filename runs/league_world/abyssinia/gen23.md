Last war ended eliminated: the last depot fell after twelve depot losses, each taking 100% of the treasury, and the 42 assaults on defended provinces took none. Wars 1-9 reached 110-143 final provinces with this same policy, and the results have been weak since. The record does not show that the front, expansion, research order, recruitment caps or assault gate are the cause, so a full rewrite is not justified by this review. I keep the policy and make one targeted change to depots: a depot that is lost marks its province and its neighbours as bad for 480 hours, so placement stops reopening the same spots; depots within two steps of foreign land drop to weight 0.3 so the treasury sits deeper inside. Everything else is unchanged. The assault failures (0 of 42 on defended provinces) are not addressed here: the odds model is not checked against that record, and I do not have the evidence to retune its gate.

```python
def tick(api):
    mem = api.mem
    now = api.t
    units = api.units
    byid = {u["id"]: u for u in units}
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
    purse_ok = dl is None or dl > 30
    busy = len(api.research)
    tree = api.tree or {}
    disc_running = any(d.get("status") == "researching" for d in tree.values())
    pact_names = set()
    for f, pd in api.pacts.items():
        e = pd.get("ends")
        if e is None or e > now:
            pact_names.add(f)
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

    TERR = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}

    def odds(my, en, fort, city, bonus, rdy, heavy, dirs, terr):
        m = api.model or {}
        if not m.get("w"):
            return 1.0 if my >= 5.0 * en else 0.0
        feats = {"log_ratio": math.log((my + 1.0) / (en + 1.0)), "terrain_dfn": terr,
                 "fort": fort, "city": city, "bonus": bonus, "att_rdy": rdy,
                 "heavy_share": heavy, "dirs": dirs}
        s = m["b"]
        for f, w, mu, sd in zip(m["features"], m["w"], m["mean"], m["std"]):
            s += w * (feats.get(f, 0.0) - mu) / sd
        s = max(-30.0, min(30.0, s))
        return 1.0 / (1.0 + math.exp(-s))

    # ---- diplomacy ----
    try:
        for o in api.offers_in:
            try:
                if o.get("kind") in ("pact", "alliance", "access"):
                    api.cmd("accept %d" % o["id"])
                elif affordable(o) and val(o.get("they_give")) >= 1.5 * val(o.get("you_give")):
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

    # ---- people: public health once sanitation is known ----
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

    # ---- research: one discovery at a time; upgrades use the other slot ----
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
                if api.res - rn < 300:
                    continue
                r = api.cmd("research " + n)
                if r.startswith("ok"):
                    api.count("discovery_started")
                    break
    except Exception:
        pass

    # ---- upgrades: only from a comfortable purse and a free slot ----
    try:
        if busy < 2 and purse_ok and api.res >= 500:
            pri = ["mil.weapons", "inf.weapons", "inf.protection", "farming", "conscription",
                   "drill", "discipline", "staffwork", "mining", "fieldworks", "logistics",
                   "drilling", "mot.mobility", "arm.weapons", "arm.protection"]
            names = [l for l in pri if l in api.tech] + [l for l in api.tech if l not in pri]
            for line in names:
                tv = api.tech.get(line) or {}
                if tv.get("status") != "open":
                    continue
                cost = tv.get("cost") or {}
                ok = all(api.stock.get(k, 0) >= cost[k] + (300 if k == "res" else 0) for k in cost)
                if ok and api.cmd("research " + line).startswith("ok"):
                    break
    except Exception:
        pass

    # ---- economy: develop and build where the purse allows ----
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
                    if (api.stock.get("res", 0) - dc.get("res", 0) >= 300
                            and api.stock.get("coal", 0) >= dc.get("coal", 0)):
                        if api.cmd("develop P%d" % p).startswith("ok"):
                            done_dev = True
                            in_progress.add(("dev", p))
                if (not done_inf and e.get("infra", 0) < 2 and e.get("can_infra")
                        and ("infra", p) not in in_progress):
                    ic = e.get("infra_cost") or {}
                    if (api.stock.get("res", 0) - ic.get("res", 0) >= 300
                            and api.stock.get("steel", 0) >= ic.get("steel", 0)):
                        if api.cmd("build P%d" % p).startswith("ok"):
                            done_inf = True
                            in_progress.add(("infra", p))
                if done_dev and done_inf:
                    break
    except Exception:
        pass

    # ---- depots: deep inside my land; exposed ones give up their treasury share;
    #      a depot that was lost marks its neighbourhood as bad for 480 h ----
    dep_bad = mem.setdefault("dep_bad", {})
    try:
        dep_prev = set(int(k) for k in (mem.get("dep_prev") or []))
        dep_now = set(int(k) for k in (api.depots or {}).keys())
        for p in dep_prev - dep_now:
            dep_bad[str(p)] = now
            for nb in provs.get(p, {}).get("nbrs", []):
                dep_bad[str(nb)] = now
        mem["dep_prev"] = sorted(dep_now)
    except Exception:
        pass

    try:
        for d, info in (api.depots or {}).items():
            try:
                fd = info.get("foreign_dist")
                if fd is not None and fd <= 2 and info.get("weight", 1) > 0.3:
                    api.cmd("depot P%d 0.3" % int(d))
            except Exception:
                pass
    except Exception:
        pass

    try:
        if now - mem.get("dep_t", -100) >= 24 and api.stock.get("res", 0) >= 300:
            mem["dep_t"] = now
            dep = set(int(k) for k in api.depots.keys())
            want = min(4, 2 + len(owned) // 50)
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
                    if now - dep_bad.get(str(p), -10000) < 480:
                        continue
                    if any(d in dep for d in provs.get(p, {}).get("nbrs", [])):
                        continue
                    if any(now - dep_bad.get(str(x), -10000) < 480
                           for x in provs.get(p, {}).get("nbrs", [])):
                        continue
                    sc = bd[p] + (1 if provs.get(p, {}).get("city") else 0)
                    cands.append((sc, p))
                if cands:
                    cands.sort(reverse=True)
                    if cands[0][0] >= 3:
                        api.cmd("depot P%d 1" % cands[0][1])
    except Exception:
        pass

    # ---- refit outdated units when the purse can carry it ----
    try:
        if api.old_units > 0 and purse_ok and api.res >= 600:
            rcost = api.refit_cost or {}
            budget = dict(api.stock)
            ids = []
            for u in units:
                if len(ids) >= 30:
                    break
                if not u.get("old") or not u.get("can_refit") or u.get("path"):
                    continue
                if u.get("state") != "ready" or u.get("fighting"):
                    continue
                c = rcost.get(u["type"])
                if not c:
                    continue
                if budget.get("res", 0) - c.get("res", 0) < 600:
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

    # ---- recruitment: supplied cities only, the safest first, capped ----
    try:
        if purse_ok and api.res >= 150:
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
                if counts.get("rec", 0) < 2 and api.res >= 150 and api.mp >= 10:
                    if api.cmd("recruit rec 1 P%d" % rc).startswith("ok"):
                        counts["rec"] = counts.get("rec", 0) + 1
                cap_units = 120 + 10 * len(owned)
                weights = {"inf": 3, "mil": 2, "cav": 1, "art": 2, "arm": 1, "mot": 1,
                           "atg": 1, "eng": 1, "mtn": 1, "mec": 1, "hvt": 1, "grn": 1}
                st = dict(api.stock)
                if st.get("steel", 0) > 300:
                    weights["arm"] += 1
                    weights["hvt"] += 1
                    weights["mec"] += 1
                if st.get("rare", 0) > 100:
                    weights["rkt"] = 1
                upk = bud.get("upkeep_per_unit") or {}
                spare = net_after - 0.25 * income
                res = api.res
                mp = api.mp
                total = len(units)
                for _ in range(20):
                    if total >= cap_units or spare <= 0:
                        break
                    best = None
                    bs = 1e9
                    for ty, w in weights.items():
                        uc = api.unit_costs.get(ty)
                        if not uc:
                            continue
                        if res - uc.get("res", 0) < 300 or mp - uc.get("mp", 0) < 25:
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

    # ---- staged assaults: gather real force, prepare, go only on strong odds ----
    try:
        at = {}
        for u in units:
            if u.get("path") or u.get("state") != "ready":
                continue
            if u["str"] < 60 or u.get("rdy", 100) < 60 or u["type"] == "rec":
                continue
            at.setdefault(u["prov"], []).append(u)

        op = mem.get("op")
        if op:
            tgt = op["tgt"]
            alive = [i for i in op["ids"] if i in byid]
            if provs.get(tgt, {}).get("owner") == "me" or not alive or now - op["t0"] > 96:
                mem["op"] = None
            elif not op["go"]:
                ready_ids = [i for i in alive if not byid[i].get("path")]
                my = sum(byid[i]["str"] for i in ready_ids)
                e = api.enemy.get(tgt)
                en = (e.get("str", 0) if e else 0) + (provs.get(tgt, {}).get("locals") or 0)
                fort = provs.get(tgt, {}).get("fort") or 0
                if now - op["t0"] >= 24 and len(ready_ids) >= 6 and fort < 2:
                    heavy = sum(1 for i in ready_ids if byid[i]["type"] in ("art", "eng", "arm")) / float(len(ready_ids))
                    p = odds(my, en, fort, 1 if provs.get(tgt, {}).get("city") else 0,
                             0.0, 0.5, heavy, 1,
                             TERR.get(provs.get(tgt, {}).get("terrain"), 1.0))
                    if p >= 0.85 and my >= 5.0 * en:
                        api.cmd("move %s P%d" % (",".join(str(i) for i in ready_ids), tgt))
                        api.count("assault_go")
                        op["go"] = True
                        op["t0"] = now
                    elif now - op["t0"] > 48:
                        mem["op"] = None
                elif now - op["t0"] > 48:
                    mem["op"] = None
            elif now - op["t0"] >= 36:
                mem["op"] = None

        if not mem.get("op"):
            best = None
            bsc = -1e18
            for s in list(api.border.keys()):
                sp = provs.get(s)
                if not sp or sp.get("owner") != "me":
                    continue
                staged = at.get(s, [])
                if len(staged) < 6:
                    continue
                my = sum(u["str"] for u in staged)
                heavy = sum(1 for u in staged if u["type"] in ("art", "eng", "arm")) / float(len(staged))
                arty = sum(1 for u in staged if u["type"] == "art")
                rdy = sum(u.get("rdy", 50) for u in staged) / float(len(staged)) / 100.0
                for nb in sp.get("nbrs", []):
                    npr = provs.get(nb)
                    if not npr or npr.get("owner") == "me":
                        continue
                    own = npr.get("owner")
                    if own not in ("neutral", "enemy"):
                        continue
                    if api.owner_name.get(nb) in pact_names:
                        continue
                    e = api.enemy.get(nb)
                    if own == "enemy" and e is None:
                        continue
                    if e is not None and not e.get("exact", False):
                        continue
                    en = (e.get("str", 0) if e else 0) + (npr.get("locals") or 0)
                    if my < 5.0 * en:
                        continue
                    fort = npr.get("fort") or 0
                    if fort >= 2:
                        continue
                    if my < 200:
                        continue
                    dirs = sum(1 for x in npr.get("nbrs", []) if provs.get(x, {}).get("owner") == "me")
                    p = odds(my, en, fort, 1 if npr.get("city") else 0, 0.0, rdy, heavy,
                             max(1, dirs), TERR.get(npr.get("terrain"), 1.0))
                    if p < 0.85:
                        continue
                    sc = 100 * p + (40 if own == "neutral" else 0) - 20 * fort
                    if sc > bsc:
                        bsc = sc
                        best = (nb, staged)
            if best:
                nb, staged = best
                r = api.cmd("prepare %s P%d" % (",".join(str(u["id"]) for u in staged), nb))
                if r.startswith("ok"):
                    mem["op"] = {"tgt": nb, "ids": [u["id"] for u in staged],
                                 "t0": now, "go": False}
                    api.count("assault_prepared")
    except Exception:
        pass

    # ---- garrisons for restless land, concentrated front, expansion into free land ----
    try:
        opset = set(mem["op"]["ids"]) if mem.get("op") else set()
        handled = set()
        explore_ids, expand_ids, front_ids, gar_ids = [], [], [], []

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
                if u["id"] in opset or u.get("path") or u.get("state") != "ready":
                    continue
                if u["type"] == "rec" or u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
                    continue
                if u["prov"] in api.border:
                    continue
                gar_ids.append(str(u["id"]))
                handled.add(u["id"])
            if gar_ids:
                api.cmd("garrison " + ",".join(gar_ids))

        for u in units:
            if u["id"] in opset or u.get("path") or u.get("state") != "ready":
                continue
            p = u["prov"]
            if p in api.border and p in owned_set:
                handled.add(u["id"])
                if u.get("str", 100) < 40:
                    rear = [n for n in provs.get(p, {}).get("nbrs", [])
                            if n in owned_set and n not in api.border]
                    if rear:
                        api.cmd("move %d P%d" % (u["id"], rear[0]))
                    continue
                front_ids.append(str(u["id"]))

        for u in units:
            if u["id"] in opset or u["id"] in handled:
                continue
            if u.get("path") or u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
                continue
            if u.get("state") != "ready":
                continue
            if u["type"] == "rec":
                explore_ids.append(str(u["id"]))
            elif api.neutral_border and len(expand_ids) < 60:
                expand_ids.append(str(u["id"]))
            else:
                front_ids.append(str(u["id"]))
        if explore_ids:
            api.cmd("explore " + ",".join(explore_ids))
        if expand_ids:
            api.cmd("expand " + ",".join(expand_ids))
        if front_ids:
            api.cmd("front " + ",".join(front_ids) + " max8")
    except Exception:
        pass

    mem["last_units"] = len(units)
```

REVIEW: standard
