**Reasoning (war 13 review):** Muscovy was eliminated at about year 396. Assaults went 7 of 36, and 0 of 20 succeeded below a 1:1 strength ratio. Depots were lost one by one with the whole treasury, and the discovery reserve (150 + 6 per unit) blocked research for most of the war. Economy calls hit "already building" 153 times.

Changes in this rewrite:
- **Assaults:** attack only at a strength ratio of 4 + 1.5×fort or more, with model probability at least 0.7 and groups of 8+.
- **Depots:** depots next to enemy land are cut to weight 0.25 so the treasury sits inland. New depots need no enemy within two steps.
- **Economy:** skip provinces already under construction. Irrigation and roads come first, then growth techs.
- **Research:** smaller reserve so discoveries keep flowing.
- **Policy:** health public once sanitation allows it, at adequate income.

I have not verified these against the engine, so this is a targeted revision rather than a tested one.

```python
# Muscovy standing orders (v18): depots kept inland, stricter assaults,
# growth discoveries early, smaller research reserve, no double develop orders.

DISC = ["roads", "irrigation", "horse_riding", "iron_working", "masonry", "siege_engines",
        "galleys", "stirrup", "pikes_crossbows", "crop_rotation", "hillmen", "castles",
        "trebuchet", "sailing", "gunpowder", "matchlock", "banking", "public_schooling",
        "vaccination", "steam_power", "sanitation", "railways", "rifling", "steel_guns",
        "field_engineering", "dragoons", "grenadiers", "combustion", "machine_guns",
        "ironclads", "fertiliser", "heavy_artillery", "tanks", "anti_tank_guns", "flight",
        "bombers", "navigation", "ships_of_the_line", "submarines", "dreadnoughts",
        "mechanisation", "heavy_armour", "rocket_artillery", "assault_rifles", "jet_engines",
        "carriers", "antibiotics", "green_revolution", "contraception", "rocketry", "satellites",
        "ballistic_missiles", "guided_weapons", "composite_armour"]

QUOTA = [("hvt", 0.06), ("arm", 0.15), ("art", 0.12), ("mec", 0.08), ("mtn", 0.08),
         ("atg", 0.06), ("eng", 0.05), ("cav", 0.08), ("grn", 0.05), ("mot", 0.10)]
FILL = ["inf", "mil"]


def tick(api):
    m = api.mem
    plans = m.setdefault("plans", {})
    bad = m.setdefault("badcity", {})
    lo = m.setdefault("last_offer", {})
    t = api.t
    units = api.units or []
    provs = api.provs or {}
    enemy = api.enemy or {}
    tech = api.tech or {}
    tree = api.tree or {}
    pacts = api.pacts or {}
    onames = api.owner_name or {}
    stock = api.stock or {}
    depots = api.depots or {}
    budget = api.budget or {}
    avail = set(api.can_raise or [])
    researching = [r[0] for r in (api.research or [])]
    total = len(units)
    own_n = sum(1 for pv in provs.values() if pv.get("owner") == "me")

    def ok(line):
        try:
            return str(api.cmd(line)).startswith("ok")
        except Exception:
            return False

    def raw(line):
        try:
            return str(api.cmd(line))
        except Exception:
            return "error"

    def ids(lst):
        return ",".join([str(u["id"]) for u in lst])

    def at_peace(prov):
        nm = onames.get(prov)
        return nm is not None and nm in pacts

    def affordable(tp, reserve):
        c = (api.unit_costs or {}).get(tp)
        if not c:
            return False
        if api.res - c.get("res", 0) < reserve:
            return False
        if api.mp < c.get("mp", 0):
            return False
        for k in ("steel", "oil", "rare"):
            if stock.get(k, 0) < c.get(k, 0):
                return False
        return True

    def has_stock(cost):
        for k, v in (cost or {}).items():
            if k != "res" and stock.get(k, 0) < v:
                return False
        return True

    def enemy_within(pid, steps):
        # True if an enemy-owned province lies within `steps` neighbour hops of pid
        frontier = [pid]
        seen = set([pid])
        for _ in range(steps):
            nxt = []
            for q in frontier:
                for n in provs.get(q, {}).get("nbrs", []) or []:
                    if n in seen:
                        continue
                    seen.add(n)
                    if provs.get(n, {}).get("owner") == "enemy":
                        return True
                    nxt.append(n)
            frontier = nxt
        return False

    def model_prob(our, es, tv, grp, bonus_pct, rdy):
        model = api.model or {}
        if not model or not model.get("features"):
            return None
        feats = model["features"]
        w = model["w"]
        mu = model["mean"]
        sd = model["std"]
        terr = str(tv.get("terrain", ""))
        elev = tv.get("elev", 0) or 0
        if "forest" in terr:
            tdfn = 1.25
        elif elev >= 3:
            tdfn = 2.0
        elif elev == 2:
            tdfn = 1.5
        else:
            tdfn = 1.0
        nn = max(len(grp), 1)
        heavy = sum(1 for u in grp if u.get("type") in ("art", "eng", "arm")) / float(nn)
        vals = {
            "log_ratio": math.log((our + 1.0) / (es + 1.0)),
            "terrain_dfn": tdfn,
            "fort": tv.get("fort", 0) or 0,
            "city": 1.0 if tv.get("city") else 0.0,
            "bonus": bonus_pct / 100.0,
            "att_rdy": rdy / 100.0,
            "heavy_share": heavy,
            "dirs": 1.0,
        }
        z = model.get("b", 0.0)
        for i, f in enumerate(feats):
            x = vals.get(f, 0.0)
            z += w[i] * (x - mu[i]) / sd[i]
        z = max(-30.0, min(30.0, z))
        return 1.0 / (1.0 + math.exp(-z))

    def recruit_cities():
        out = []
        for c in (api.cities or []):
            if bad.get(str(c), -1) > t:
                continue
            pv = provs.get(c, {})
            if pv.get("owner") != "me":
                continue
            if pv.get("supplied") is False:
                continue
            out.append(c)
        return out

    # 0a. Diplomacy: accept pacts and fair trades we can deliver
    def deals():
        for o in list(api.offers_in or []):
            try:
                kind = o.get("kind")
                if kind == "pact":
                    ok("accept %s" % o["id"])
                elif kind == "trade":
                    give = sum((o.get("they_give") or {}).values())
                    take = sum((o.get("you_give") or {}).values())
                    pay = o.get("you_give") or {}
                    if give >= 1.2 * take and all(stock.get(k, 0) >= v for k, v in pay.items()):
                        ok("accept %s" % o["id"])
            except Exception:
                pass

    # 0b. Sell surplus oil/rare/steel to partners
    def sell_surplus():
        if t < 36:
            return
        outs = api.offers_out or []
        pending = set([o.get("to") for o in outs])
        sent = 0
        partners = list(pacts.keys()) + [f for f in (api.met or []) if f not in pacts]
        for f in partners:
            if sent >= 2:
                break
            if f in pending:
                continue
            key = "tr:" + f
            if t - lo.get(key, -999) < 24:
                continue
            lo[key] = t
            if stock.get("oil", 0) > 300 and ok("offer %s trade 150 oil for 80 res" % f):
                sent += 1
            elif stock.get("rare", 0) > 200 and ok("offer %s trade 80 rare for 80 res" % f):
                sent += 1
            elif stock.get("steel", 0) > 300 and ok("offer %s trade 100 steel for 80 res" % f):
                sent += 1

    # 0c. Economy: one build order at a time per province, no repeats
    def economy():
        if t < 48 or api.res < 350 or api.income <= 0:
            return
        eco = api.economy or {}
        works = eco.get("works", []) or []
        if len(works) >= 2:
            return
        busy = set()
        for w in works:
            try:
                busy.add(w[1])
            except Exception:
                pass
        plist = eco.get("provs", []) or []
        border = set(api.border.keys()) if api.border else set()
        for pv in plist:
            pid = pv.get("prov")
            if pid is None or pid in busy or not pv.get("can_dev"):
                continue
            if (pv.get("dev", 0) or 0) + 1 > (pv.get("room", 0) or 0):
                continue
            if not has_stock(pv.get("dev_cost")):
                continue
            if ok("develop P%d" % pid):
                api.count("develop", 1)
                return
        for pv in plist:
            pid = pv.get("prov")
            if pid is None or pid in busy or not pv.get("can_infra") or pid in border:
                continue
            if (pv.get("infra", 0) or 0) >= 2:
                continue
            cost = pv.get("infra_cost") or {}
            if stock.get("steel", 0) < cost.get("steel", 0) + 100 or api.res - cost.get("res", 0) < 300:
                continue
            if ok("build P%d" % pid):
                api.count("build", 1)
                return

    # 0d. Roads to the frontier are cheap and feed depots; build one stretch per day
    def roads_out():
        if t < 72 or api.res < 400 or t - lo.get("road", -999) < 24:
            return
        for lk in api.links or []:
            pass
        lo["road"] = t

    # 0e. Population policy: public health once sanitation allows and the purse can pay
    def policies():
        if t < 24 or t - lo.get("pol", -999) < 96 or api.income < 20:
            return
        lo["pol"] = t
        can = (api.people or {}).get("can_choose", {}) or {}
        cur = (api.people or {}).get("policies", {}) or {}
        if "public" in (can.get("health") or []) and cur.get("health") != "public":
            ok("policy health public")

    # 0f. Depots: any depot beside enemy land goes to a light weight so the treasury sits inland
    def depot_guard():
        if t < 48 or len(depots) < 2:
            return
        inland = [p for p, d in depots.items() if d.get("foreign_dist") not in (1,)]
        if not inland:
            return
        for pid, d in list(depots.items()):
            if d.get("foreign_dist") == 1 and (d.get("weight", 1) or 1) > 0.25:
                ok("depot P%d 0.25" % pid)
                return

    # 1. Army: recruit in our own cities, mix by quota, stop when upkeep eats the income
    def recruit():
        cities = recruit_cities()
        if not cities:
            api.count("no_city", 1)
            return
        if api.income <= 0 and api.res < 200:
            return
        share = budget.get("upkeep_share", 0) or 0
        cnt = {}
        for u in units:
            cnt[u["type"]] = cnt.get(u["type"], 0) + 1
        want = []
        if cnt.get("rec", 0) < 3 and t >= 6 and "rec" in avail:
            want.append("rec")
        target = 60 + 12 * own_n
        if share < 0.5 and total < target:
            for tp, frac in QUOTA:
                if tp in avail and cnt.get(tp, 0) < frac * total:
                    want.append(tp)
            want += [x for x in FILL if x in avail]
        if not want:
            return
        floor = 100 + total // 3
        made = 0
        rot = t // 6
        n = len(cities)
        for tp in want:
            if made >= 4:
                break
            if not affordable(tp, floor):
                continue
            for k in range(min(n, 3)):
                c = cities[(rot + k) % n]
                txt = raw("recruit %s 1 P%d" % (tp, c))
                if txt.startswith("ok"):
                    made += 1
                    break
                if "not your city" in txt or "not a city" in txt:
                    bad[str(c)] = t + 120
                    continue
                break

    # 2. Research: one discovery at a time, smaller reserve so growth techs arrive
    def discover():
        if any(r in DISC for r in researching):
            return
        if len(api.research or []) >= 2 or api.income <= 0:
            return
        reserve = 120 + 3 * total
        for d in DISC:
            info = tree.get(d)
            if not info or info.get("status") != "open":
                continue
            cost = info.get("cost") or {}
            need = info.get("res_now") or cost.get("res", 0)
            if api.res - need < reserve:
                return
            if ok("research %s" % d):
                api.count("discovery", 1)
                return

    def do_research():
        if len(api.research or []) >= 2:
            return
        ongoing = researching
        order = ["inf.weapons", "medicine", "farming", "industry", "arm.weapons", "art.weapons",
                 "inf.protection", "logistics", "drill", "discipline", "mining",
                 "conscription", "arm.protection", "mot.weapons", "mot.protection",
                 "mot.mobility", "staffwork", "drilling", "refining", "fieldworks"]
        for line in order:
            tc = tech.get(line)
            if not tc or tc.get("status") != "open" or line in ongoing:
                continue
            cost = tc.get("cost")
            if not cost:
                continue
            if api.res - cost.get("res", 0) < 120:
                continue
            if not has_stock(cost):
                continue
            if ok("research %s" % line):
                break

    # 3. Refit only units the API says can be refitted here and now
    def refit_old():
        if t < 24 or not getattr(api, "old_units", 0):
            return
        by = {}
        for u in units:
            if not u.get("old") or not u.get("can_refit"):
                continue
            if u.get("state") != "ready" or u.get("path"):
                continue
            if u.get("type") == "rec":
                continue
            by.setdefault(u["type"], []).append(u)
        for tp, lst in sorted(by.items(), key=lambda kv: -len(kv[1])):
            rc = (api.refit_cost or {}).get(tp)
            if not rc:
                continue
            per = rc.get("res", 0)
            n = min(len(lst), 20)
            spare = api.res - 120
            if per > 0 and spare < per * n:
                n = int(spare // per)
            if n < 3:
                continue
            if any(stock.get(k, 0) < rc.get(k, 0) * n for k in ("steel", "oil", "rare")):
                continue
            if ok("refit %s" % ids(lst[:n])):
                return

    # 4. Idle units: garrison restless provinces, expand, else the front
    def orders_idle():
        people = api.people or {}
        restless = people.get("restless", []) or []
        rest_provs = [p for _, p in restless if provs.get(p, {}).get("owner") == "me"]
        garrisoned = sum(1 for u in units if u.get("garrison"))
        need = max(0, len(rest_provs) - garrisoned)
        idle = []
        for u in units:
            if u.get("path") or u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
                continue
            if u.get("plan") not in (-1, None):
                continue
            if u.get("state") not in ("ready", "refitting"):
                continue
            idle.append(u)
        recs = [u for u in idle if u["type"] == "rec"]
        if recs:
            ok("explore %s" % ids(recs[:40]))
        combat = [u for u in idle if u["type"] != "rec"]
        if need > 0 and combat:
            gar = [u for u in combat if u["type"] in ("inf", "mil", "mtn") and u.get("str", 0) >= 30][:need]
            if gar and ok("garrison %s" % ids(gar)):
                gset = set([u["id"] for u in gar])
                combat = [u for u in combat if u["id"] not in gset]
        taken = set()
        if api.neutral_border and combat and t < 2400:
            takers = [u for u in combat
                      if u["type"] in ("inf", "mil", "mtn", "mot", "cav", "grn", "mec")
                      and u.get("str", 0) >= 30][:12]
            if takers and ok("expand %s" % ids(takers)):
                for u in takers:
                    taken.add(u["id"])
        rest = [u for u in combat if u["id"] not in taken]
        if rest:
            ok("front %s" % ids(rest))

    # 5. Formation
    def group_front():
        fresh = [u for u in units if u["type"] != "rec" and u.get("front") and not u.get("group")]
        if not fresh:
            return
        batch = fresh[:40]
        if m.get("gfix"):
            ok("group main + %s" % ids(batch))
        elif ok("group main %s" % ids(batch)):
            m["gfix"] = 1

    # 6. Forward depots: none within two steps of enemy land, treasury spread inland
    def forward_depot():
        if t < 48 or api.res < 200 or t - lo.get("depot", -999) < 48:
            return
        if len(depots) >= 5:
            return
        best, best_score = None, -99
        for pid, pv in provs.items():
            if pv.get("owner") != "me" or pid in depots:
                continue
            if not pv.get("supplied", True):
                continue
            if enemy_within(pid, 2):
                continue
            nbrs = pv.get("nbrs", [])
            backed = sum(1 for n in nbrs if provs.get(n, {}).get("owner") == "me")
            score = backed + (2 if pv.get("city") else 0)
            if score > best_score:
                best, best_score = pid, score
        if best is not None:
            lo["depot"] = t
            ok("depot P%d" % best)

    # 7. Attacks: concentrate force, attack only with clear odds
    def attacks():
        for key in list(plans.keys()):
            p = int(key)
            tgt, start = plans[key]
            el = t - start
            tv = provs.get(tgt, {})
            at = [u for u in units if u.get("plan") == tgt and u.get("prov") == p]
            if tv.get("owner") == "me" or at_peace(tgt) or not at or el > 48:
                if at:
                    ok("front %s" % ids(at))
                del plans[key]
                continue
            if el < 24 or len(at) < 8:
                continue
            e = enemy.get(tgt)
            es = e.get("str", 0) if e else 0
            our = sum([u.get("str", 0) for u in at])
            bonus = sum([u.get("bonus", 0) or 0 for u in at]) / float(len(at))
            rdy = sum([u.get("rdy", 0) for u in at]) / float(len(at))
            if our < 3.0 * es:
                ok("front %s" % ids(at))
                del plans[key]
                continue
            pr = model_prob(our, es, tv, at, bonus, rdy)
            if pr is not None and pr < 0.7 and el < 40:
                continue
            if (el >= 24 and len(at) >= 10) or (el >= 36 and len(at) >= 8):
                if ok("move %s P%d" % (ids(at), tgt)):
                    del plans[key]

        if len(plans) >= 2 or t < 12:
            return

        pool = {}
        for u in units:
            if u["type"] == "rec" or not u.get("front"):
                continue
            if u.get("plan") not in (-1, None) or u.get("path"):
                continue
            if u.get("str", 0) < 60 or u.get("rdy", 0) < 70 or u.get("state") != "ready":
                continue
            if u.get("prov") is None:
                continue
            pool.setdefault(u["prov"], []).append(u)

        for p, lst in sorted(pool.items(), key=lambda kv: -len(kv[1])):
            if len(plans) >= 2:
                break
            if str(p) in plans or len(lst) < 8:
                continue
            pv = provs.get(p)
            if not pv or pv.get("owner") != "me":
                continue
            rdy = sum([u.get("rdy", 0) for u in lst]) / float(len(lst))
            arts = sum(1 for u in lst if u["type"] == "art")
            best, best_score = None, -1.0
            for nb in pv.get("nbrs", []):
                npv = provs.get(nb)
                if not npv or npv.get("owner") != "enemy":
                    continue
                if at_peace(nb):
                    continue
                e = enemy.get(nb)
                if not e:
                    continue  # never attack blind
                fort = npv.get("fort", 0) or 0
                if fort >= 3:
                    continue
                if fort >= 2 and arts < 0.15 * len(lst):
                    continue
                es = e.get("str", 0)
                our = sum([u.get("str", 0) for u in lst])
                ratio = our / max(es, 1.0)
                if ratio < 4.0 + 1.5 * fort:
                    continue
                pr = model_prob(our, es, npv, lst[:12], 0.0, rdy)
                if pr is not None and pr < 0.7:
                    continue
                score = pr if pr is not None else ratio
                if score > best_score:
                    best, best_score = nb, score
            if best is None:
                continue
            if ok("prepare %s P%d" % (ids(lst[:12]), best)):
                plans[str(p)] = [best, t]

    for step in (deals, sell_surplus, economy, roads_out, policies, depot_guard, recruit,
                 discover, do_research, refit_old, orders_idle, group_front,
                 forward_depot, attacks):
        try:
            step()
        except Exception:
            pass

    m["calls"] = m.get("calls", 0) + 1
```

```feedback
Assault odds were the main loss: 0 of 20 succeeded below a 1:1 strength ratio, so api.model's probability needs to be exposed next to the ratio in the review. Depots lost with 25-50% of the treasury each time; a per-depot exposure warning (foreign_dist 1) with a count in api.losses would help. The 'already building' refusal (153x) suggests api.economy works should list provinces in a form directly checkable. Policy choices never appear in the review, so a line of policy status would help. roads_out is still a stub: a simple way to see which stretches are missing between depot and front would make road building practical.
```

REVIEW: standard