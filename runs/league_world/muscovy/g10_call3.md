Reasoning: The step-in asks to pull idle rear units into the border stacks facing the largest enemy concentrations, so no front stack is outnumbered 3 to 1. The current file leaves about 407 units in rear provinces: the front order is capped at 40 per province, and units over the cap wait behind the border. I add a concentrate step. Every 24 h, idle rear units (not on a border province, not garrisoning, exploring or expanding) are moved to the border provinces next to the largest visible enemy stacks. Load is spread in proportion to the enemy seen, and each stack stays within 80% of what its supply feeds (minimum 12). Units moved this tick are not re-fronted until they arrive. Everything else is unchanged.

```python
# Muscovy standing orders (v23): step-in. Rear units are concentrated into the
# border stacks facing the largest enemy concentrations, each kept within what
# its supply feeds; front cap raised, re-issued every 48 h; fewer, surer
# assaults; treasury weighted to the capital; forward depots kept light;
# manpower-aware recruiting.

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
UPGRADES = ["inf.weapons", "medicine", "farming", "industry", "arm.weapons", "art.weapons",
            "inf.protection", "logistics", "drill", "discipline", "mining",
            "conscription", "arm.protection", "mot.weapons", "mot.protection",
            "mot.mobility", "staffwork", "drilling", "refining", "fieldworks"]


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
    cap = api.capital
    moved_now = set()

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
        if api.mp < c.get("mp", 0) * 1.05:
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

    # 0b. Sell surplus to partners, one offer per partner per day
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

    # 0d. Population policy: public health once sanitation allows
    def policies():
        if t < 24 or t - lo.get("pol", -999) < 96 or api.income < 20:
            return
        lo["pol"] = t
        can = (api.people or {}).get("can_choose", {}) or {}
        cur = (api.people or {}).get("policies", {}) or {}
        if "public" in (can.get("health") or []) and cur.get("health") != "public":
            ok("policy health public")

    # 0e. Treasury safety: the capital holds most of the purse; forward depots
    # stay light; any depot near enemy land is dropped to a sliver.
    def depot_guard():
        if t < 24:
            return
        if t - lo.get("dguard", -999) < 12:
            return
        for pid, d in list(depots.items()):
            fd = d.get("foreign_dist")
            w = d.get("weight", 1) or 1
            if fd in (1, 2, 3) and pid != cap and w > 0.05:
                lo["dguard"] = t
                if ok("depot P%d 0.05" % pid):
                    return
        if cap in depots and (depots[cap].get("weight", 1) or 1) < 5:
            lo["dguard"] = t
            ok("depot P%d 5" % cap)

    # 0f. Emergency: if the treasury is down to a single depot, ask the author
    # to look at it (at most once per 2400 hours).
    def emergency():
        if t < 2000 or own_n <= 0:
            return
        if len(depots) <= 1 and api.calls_left > 0 and t - lo.get("called", -99999) > 2400:
            lo["called"] = t
            api.call_home("only one depot left holds the treasury; front and supply need review")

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
        floor = 150 + total // 2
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

    # 2. Research: discoveries first; upgrades only into a slot no discovery wants
    def research_step():
        if len(api.research or []) >= 2 or api.income <= 0:
            return
        disc_running = any(r in DISC for r in researching)
        if not disc_running:
            reserve = 150 + 3 * total
            for d in DISC:
                info = tree.get(d)
                if not info or info.get("status") != "open":
                    continue
                cost = info.get("cost") or {}
                need = info.get("res_now") or cost.get("res", 0)
                if api.res - need < reserve:
                    break
                if ok("research %s" % d):
                    api.count("discovery", 1)
                    return
        if disc_running or len(api.research or []) >= 1:
            return
        for line in UPGRADES:
            tc = tech.get(line)
            if not tc or tc.get("status") != "open" or line in researching:
                continue
            cost = tc.get("cost")
            if not cost:
                continue
            if api.res - cost.get("res", 0) < 150:
                continue
            if not has_stock(cost):
                continue
            if ok("research %s" % line):
                return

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
            spare = api.res - 150
            if per > 0 and spare < per * n:
                n = int(spare // per)
            if n < 3:
                continue
            if any(stock.get(k, 0) < rc.get(k, 0) * n for k in ("steel", "oil", "rare")):
                continue
            if ok("refit %s" % ids(lst[:n])):
                return

    # 4a. Step-in: idle rear units are concentrated into the border stacks facing
    # the largest enemy concentrations, each stack kept within what its supply feeds.
    def concentrate():
        if t < 24 or t - lo.get("conc", -999) < 24:
            return
        lo["conc"] = t
        border_set = set(api.border.keys()) if api.border else set()
        targets = []
        for pid, pv in provs.items():
            if pv.get("owner") != "me" or pid not in border_set:
                continue
            if pv.get("supplied") is False:
                continue
            seen_str = 0.0
            for nb in pv.get("nbrs", []) or []:
                if provs.get(nb, {}).get("owner") != "enemy" or at_peace(nb):
                    continue
                e = enemy.get(nb)
                if e:
                    seen_str += e.get("str", 0) or 0
            if seen_str > 0:
                targets.append((pid, seen_str, pv.get("holds", 0) or 0))
        if not targets:
            return
        here = {}
        for u in units:
            here[u.get("prov")] = here.get(u.get("prov"), 0) + 1
        rear = []
        for u in units:
            if u["type"] == "rec" or u.get("prov") in border_set or u.get("prov") is None:
                continue
            if u.get("path") or u.get("at_sea") or u.get("garrison") or u.get("expand") or u.get("explore"):
                continue
            if u.get("state") != "ready" or u.get("plan") not in (-1, None):
                continue
            if u["id"] in moved_now:
                continue
            rear.append(u)
        rear.sort(key=lambda u: -(u.get("str", 0) or 0))
        stacks = {}
        for u in rear:
            best, best_v = None, -1.0
            for pid, seen_str, holds in targets:
                limit = max(12.0, 0.8 * holds)
                load = here.get(pid, 0) + len(stacks.get(pid, []))
                if load >= limit:
                    continue
                v = seen_str / (1.0 + load)
                if v > best_v:
                    best, best_v = pid, v
            if best is None:
                continue
            stacks.setdefault(best, []).append(u)
        for pid, lst in stacks.items():
            if ok("move %s P%d" % (ids(lst), pid)):
                for u in lst:
                    moved_now.add(u["id"])
                api.count("concentrate", len(lst))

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
            if u["id"] in moved_now:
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

    # 4b. Front order: cap units per border province so the step-in can feed the
    # big stacks; re-issued every 48 h so the limit tracks the border.
    def front_cap():
        if t < 24 or m.get("fmax_t", -999) > t - 48:
            return
        m["fmax_t"] = t
        ok("front inf,mil,mtn,cav,art,mot,grn,mec,arm,hvt,atg,eng max40")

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

    # 6. Forward depots: at most 3 besides the capital, none within 4 steps of enemy land
    def forward_depot():
        if t < 48 or api.res < 300 or t - lo.get("depot", -999) < 48:
            return
        if len(depots) >= 4:
            return
        best, best_score = None, -99
        for pid, pv in provs.items():
            if pv.get("owner") != "me" or pid in depots:
                continue
            if not pv.get("supplied", True):
                continue
            if enemy_within(pid, 4):
                continue
            nbrs = pv.get("nbrs", [])
            backed = sum(1 for n in nbrs if provs.get(n, {}).get("owner") == "me")
            score = backed + (2 if pv.get("city") else 0)
            if score > best_score:
                best, best_score = pid, score
        if best is not None:
            lo["depot"] = t
            if ok("depot P%d" % best):
                ok("depot P%d 0.2" % best)

    # 7. Attacks: only with overwhelming odds; never into forts of level 2 or more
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
            if el < 24 or len(at) < 12:
                continue
            e = enemy.get(tgt)
            es = e.get("str", 0) if e else 0
            our = sum([u.get("str", 0) for u in at])
            bonus = sum([u.get("bonus", 0) or 0 for u in at]) / float(len(at))
            rdy = sum([u.get("rdy", 0) for u in at]) / float(len(at))
            if our < 6.0 * es:
                ok("front %s" % ids(at))
                del plans[key]
                continue
            pr = model_prob(our, es, tv, at, bonus, rdy)
            if pr is not None and pr < 0.85 and el < 40:
                continue
            if ok("move %s P%d" % (ids(at), tgt)):
                del plans[key]

        if len(plans) >= 1 or t < 12:
            return

        pool = {}
        for u in units:
            if u["type"] == "rec" or not u.get("front"):
                continue
            if u.get("plan") not in (-1, None) or u.get("path"):
                continue
            if u.get("str", 0) < 60 or u.get("rdy", 0) < 80 or u.get("state") != "ready":
                continue
            if u.get("prov") is None:
                continue
            pool.setdefault(u["prov"], []).append(u)

        for p, lst in sorted(pool.items(), key=lambda kv: -len(kv[1])):
            if len(plans) >= 1:
                break
            if str(p) in plans or len(lst) < 14:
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
                if fort >= 2:
                    continue
                es = e.get("str", 0)
                our = sum([u.get("str", 0) for u in lst])
                ratio = our / max(es, 1.0)
                if ratio < 8.0 + 2.0 * fort:
                    continue
                pr = model_prob(our, es, npv, lst[:12], 0.0, rdy)
                if pr is not None and pr < 0.85:
                    continue
                score = pr if pr is not None else ratio
                if score > best_score:
                    best, best_score = nb, score
            if best is None:
                continue
            if ok("prepare %s P%d" % (ids(lst[:12]), best)):
                plans[str(p)] = [best, t]

    for step in (deals, sell_surplus, economy, policies, depot_guard, emergency, recruit,
                 research_step, refit_old, concentrate, orders_idle, front_cap, group_front,
                 forward_depot, attacks):
        try:
            step()
        except Exception:
            pass

    m["calls"] = m.get("calls", 0) + 1
```
