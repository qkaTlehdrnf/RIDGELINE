Reasoning. War 25 ended with Kongo eliminated at about hour 32100 (year 1250-1350), after the realm grew past its administrative reach: 79 provinces rose against us, the load ran far past what the age could administer, and then depots fell one after another with 100% of the treasury lost at the end. The core military and economic machinery worked (assault success about 54%, research steady), so I keep the policy and make two targeted changes. First, OVER_LIMIT drops from 0.3 to 0.1: expansion stops earlier as overreach builds, which is the trigger for risings and for the "realm too large" breakup. Second, the infrastructure step re-tries a province at the age ceiling only every 720 hours instead of 240. Thousands of "build: already at the top level your age can build" refusals were using up the 30-command cap each tick, so other orders (refits, garrisons, depots) were sometimes dropped. Nothing else changes.

```python
W_EARLY = {"inf": 0.40, "mil": 0.10, "rec": 0.02, "cav": 0.06, "mtn": 0.08,
           "mot": 0.08, "eng": 0.05, "art": 0.06}
W_LATE = {"inf": 0.12, "mtn": 0.05, "mot": 0.06, "mec": 0.07, "arm": 0.14,
          "hvt": 0.07, "art": 0.10, "grn": 0.06, "atg": 0.04, "eng": 0.03,
          "rkt": 0.04, "cav": 0.01, "mil": 0.01}
DISC_ORDER = ["iron_working", "horse_riding", "siege_engines", "masonry", "roads",
              "galleys", "pikes_crossbows", "stirrup", "crop_rotation", "hillmen",
              "trebuchet", "castles", "sailing", "gunpowder", "matchlock", "banking",
              "navigation", "steam_power", "rifling", "steel_guns", "railways",
              "field_engineering", "combustion", "machine_guns", "tanks", "flight",
              "heavy_artillery", "mechanisation", "anti_tank_guns", "heavy_armour",
              "ironclads", "assault_rifles", "rocket_artillery", "dreadnoughts",
              "jet_engines", "composite_armour", "carriers", "rocketry", "satellites",
              "guided_weapons", "ballistic_missiles", "bombers", "submarines",
              "grenadiers", "dragoons", "ships_of_the_line", "light_horse"]
DISC_SET = set(DISC_ORDER)
RESEARCH = ["mining", "logistics", "industry", "conscription", "refining", "drilling",
            "arm.weapons", "mot.mobility", "art.mobility", "farming", "inf.protection",
            "arm.protection", "art.weapons", "inf.weapons", "hvt.weapons",
            "mec.protection", "fieldworks", "medicine", "drill", "discipline",
            "grn.weapons", "atg.weapons"]
TDEF = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}
EXCLUDE_ATTACK = ("rec", "eng")
MIN_RATIO_EXACT = 3.0
MIN_RATIO_ESTIMATE = 3.5
PACT_RATIO = 4.0
PACT_PROB = 0.85
FORT_RATIO = 4.0
MIN_PROB = 0.7
UNSEEN_DEF = 120.0
PREP_WAIT = 30
MAX_WAVES = 2
WAVE_CAP = 60
OVER_LIMIT = 0.1
CMD_CAP = 30
MIN_DEPOTS = 3
MAX_DEPOTS = 6
LETTERS = "abcdefghijklmnopqrstuvwxyz"


def _due(api, key, every):
    k = "due_" + key
    last = api.mem.get(k, -10 ** 9)
    if api.t - last >= every:
        api.mem[k] = api.t
        return True
    return False


def _send(api, line):
    n = api.mem.get("_n", 0)
    if n >= CMD_CAP:
        return None
    api.mem["_n"] = n + 1
    return api.cmd(line)


def _nbs(pr):
    out = []
    for x in pr.get("nbrs", []) or []:
        if isinstance(x, int):
            out.append(x)
        elif isinstance(x, dict):
            if isinstance(x.get("id"), int):
                out.append(x["id"])
        else:
            digits = "".join(ch for ch in str(x) if ch.isdigit())
            if digits:
                out.append(int(digits))
    return out


def _csv(ids):
    return ",".join(str(i) for i in ids)


def _gname(k):
    a = LETTERS[k % 26]
    b = LETTERS[(k // 26) % 26]
    c = LETTERS[(k // 676) % 26]
    return "wv" + a + b + c


def _net(api):
    b = api.budget or {}
    try:
        return float(b.get("net", api.income))
    except Exception:
        return float(api.income or 0)


def _over(api):
    try:
        return float((api.people or {}).get("over", 0) or 0)
    except Exception:
        return 0.0


def _ctx(api):
    provs = api.provs
    mine = []
    mine_set = set()
    for p, pr in provs.items():
        if pr.get("owner") == "me":
            mine.append(p)
            mine_set.add(p)
    owner_name = api.owner_name or {}
    near = set()
    for p in mine:
        for nb in _nbs(provs[p]):
            nm = owner_name.get(nb)
            if nm and nm != api.me:
                near.add(nm)
    by_prov = {}
    for u in api.units:
        by_prov.setdefault(u["prov"], []).append(u)
    return {"mine": mine, "mine_set": mine_set, "near": near, "by_prov": by_prov}


def _fits(api, t, res_left, mp_left, stock, keep):
    c = api.unit_costs.get(t)
    if not c:
        return False
    if res_left - c.get("res", 0) < keep:
        return False
    if mp_left < c.get("mp", 0):
        return False
    for k in ("steel", "oil", "rare"):
        if stock.get(k, 0) < c.get(k, 0):
            return False
    return True


def _recruit_cities(api):
    cs = []
    for city in api.cities or []:
        pr = api.provs.get(city) or {}
        if pr.get("supplied") is False:
            continue
        cs.append(city)
    border = [x for x in cs if x in api.border]
    rest = [x for x in cs if x not in api.border]
    out = border + rest
    if not out:
        out = [api.capital]
    return out[:4]


def _recruit(api, c):
    net = _net(api)
    n_units = len(api.units)
    if net < 25 and api.res < 3000:
        return
    if n_units > 500 and net < 60 and api.res < 4000:
        return
    if n_units > 3000 and net < 150 and api.res < 8000:
        return
    if n_units > 8000 and net < 300 and api.res < 15000:
        return
    weights = W_EARLY if api.t < 96 else W_LATE
    mp_keep = 0 if api.t < 72 else 40
    counts = {}
    for u in api.units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    res_left = api.res
    mp_left = api.mp
    stock = dict(api.stock)
    keep = 120 + 0.8 * n_units
    cities = _recruit_cities(api)
    maxn = 8 if api.res < 50000 else 20
    plan = {}
    for _ in range(maxn):
        best = None
        bv = 1e18
        for t, w in weights.items():
            if t == "rec" and counts.get("rec", 0) >= 2:
                continue
            if not _fits(api, t, res_left, mp_left - mp_keep, stock, keep):
                continue
            v = (counts.get(t, 0) + 1) / w
            if v < bv:
                bv = v
                best = t
        if best is None:
            break
        plan[best] = plan.get(best, 0) + 1
        cost = api.unit_costs[best]
        res_left -= cost.get("res", 0)
        mp_left -= cost.get("mp", 0)
        for k in ("steel", "oil", "rare"):
            stock[k] = stock.get(k, 0) - cost.get(k, 0)
        counts[best] = counts.get(best, 0) + 1
    for t, n in plan.items():
        for city in cities:
            r = _send(api, "recruit %s %d P%d" % (t, n, city))
            if r is not None and str(r).startswith("ok"):
                break


def _discovery(api):
    tree = api.tree or {}
    if api.income < 0 or api.res < 250:
        return False
    for d in DISC_ORDER:
        st = tree.get(d)
        if not st or st.get("status") != "open":
            continue
        need = st.get("res_now")
        if need is None:
            need = (st.get("cost") or {}).get("res", 0)
        if api.res - need < 150:
            return False
        return str(api.cmd("research %s" % d)).startswith("ok")
    return False


def _research(api, c):
    if len(api.research) >= 2:
        return
    if not any(r[0] in DISC_SET for r in api.research):
        if _discovery(api):
            return
    if len(api.research) >= 2 or api.res < 200:
        return
    busy = set(r[0] for r in api.research)
    names = [n for n in RESEARCH if n in api.tech]
    names += sorted(n for n in api.tech if n not in names and n not in DISC_SET)
    for line in names:
        if line in busy:
            continue
        st = api.tech.get(line)
        if not st or st.get("status") in ("dead end", "complete", "researching"):
            continue
        cost = st.get("cost") or {}
        good = True
        for k, v in cost.items():
            if k == "res":
                if api.res - v < 120:
                    good = False
            elif api.stock.get(k, 0) < v:
                good = False
        if good:
            api.cmd("research %s" % line)
            return


def _queued(api):
    q = set()
    for w in (api.economy or {}).get("works") or []:
        try:
            if len(w) >= 2:
                q.add(w[1])
        except Exception:
            pass
    return q


def _economy(api, c):
    if api.res < 800 or api.t < 48 or _net(api) < 30:
        return
    if not _due(api, "econ", 24):
        return
    econ = api.economy or {}
    queued = _queued(api)
    cap = 6 if api.res >= 5000 else 2
    done = 0
    for pr in (econ.get("provs") or [])[:40]:
        if done >= cap:
            break
        if not pr.get("can_dev"):
            continue
        p = pr.get("prov")
        if p is None or p in queued:
            continue
        dev = pr.get("dev", 0) or 0
        if dev >= 6 or dev + 1 > (pr.get("room") or 0):
            continue
        dcost = pr.get("dev_cost") or {}
        dc = dcost.get("res", 0) or 0
        if (dcost.get("coal", 0) or 0) * 3 + 10 > (api.stock or {}).get("coal", 0):
            continue
        if api.res - dc < 600:
            continue
        if str(_send(api, "develop P%d" % p)).startswith("ok"):
            done += 1
            queued.add(p)


def _infra(api, c):
    if api.res < 1500 or api.t < 48 or _net(api) < 20:
        return
    if (api.stock or {}).get("steel", 0) < 6:
        return
    if not _due(api, "infra", 24):
        return
    maxed = api.mem.setdefault("maxed", {})
    queued = _queued(api)
    ids = list(api.border.keys()) if isinstance(api.border, dict) else list(api.border)
    ids = ids + list(api.cities or [])
    seen = set()
    done = 0
    for p in ids:
        if done >= 3:
            break
        if p in seen or p in queued:
            continue
        if api.t - maxed.get(p, -10 ** 9) < 720:
            continue
        seen.add(p)
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if (pr.get("infra") or 0) >= 3:
            maxed[p] = api.t
            continue
        r = _send(api, "build P%d" % p)
        if r is None:
            break
        if "top level" in str(r):
            maxed[p] = api.t
            continue
        if str(r).startswith("ok"):
            done += 1
            queued.add(p)


def _depots(api, c):
    if api.res < 500 or api.t < 60:
        return
    dep = api.depots or {}
    if len(dep) >= MAX_DEPOTS:
        return
    if not _due(api, "depot", 96):
        return
    if len(dep) >= MIN_DEPOTS:
        worst = max(dep.values(), key=lambda d: d.get("load", 0) or 0)
        if (worst.get("load", 0) or 0) < 25:
            return
    border = api.border or {}
    cands = []
    for p in c["mine"]:
        pr = api.provs[p]
        if not pr.get("supplied"):
            continue
        if p in dep or p in border:
            continue
        nbs = _nbs(pr)
        if not nbs:
            continue
        if any(q not in c["mine_set"] or q in border or q in dep for q in nbs):
            continue
        cands.append((0 if pr.get("city") else 1, p))
    if not cands:
        return
    cands.sort()
    _send(api, "depot P%d 1" % cands[0][1])


def _steel_trade(api, c):
    st = api.stock or {}
    if st.get("steel", 0) >= 150:
        return
    give = None
    if st.get("rubber", 0) >= 1000:
        give = "rubber"
    elif st.get("rare", 0) >= 1000:
        give = "rare"
    if give is None:
        return
    n = min(int(st.get(give, 0) // 3), 2000)
    if n < 200:
        return
    if not _due(api, "trade", 48):
        return
    pending = set(o.get("to") for o in (api.offers_out or []))
    for f in list(api.pacts.keys()):
        if f in pending:
            continue
        api.cmd("offer %s trade %d %s for 60 steel" % (f, n, give))
        return


def _upkeep_guard(api, c):
    if _net(api) >= 0 or api.res > 1500:
        return
    cands = []
    for u in api.units:
        if len(cands) >= 15:
            break
        if u["type"] == "rec" or u.get("front") or u.get("path"):
            continue
        if u.get("fighting") or u.get("state") != "ready":
            continue
        if u["prov"] in api.border:
            continue
        cands.append(u["id"])
    if cands:
        _send(api, "disband %s" % _csv(cands))


def _policy(api, c):
    if not _due(api, "pol", 96):
        return
    people = api.people or {}
    pol = people.get("policies") or {}
    if pol.get("rule") != "autonomy":
        _send(api, "policy rule autonomy")
    choose = people.get("can_choose") or {}
    if "public" in (choose.get("health") or []) and pol.get("health") != "public":
        _send(api, "policy health public")


def _garrison(api, c):
    restless = (api.people or {}).get("restless") or []
    if not restless:
        return
    cands = []
    for u in api.units:
        if len(cands) >= 10:
            break
        if u["type"] in EXCLUDE_ATTACK or u.get("path") or u.get("plan", -1) != -1:
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
            continue
        if u.get("fighting") or u.get("state") != "ready":
            continue
        if u["prov"] in api.border:
            continue
        cands.append(u["id"])
    if cands:
        _send(api, "garrison %s" % _csv(cands))


def _orders(api, c):
    expand_ok = _over(api) <= OVER_LIMIT
    n = 0
    for u in api.units:
        if n >= 30:
            break
        if u.get("path") or u.get("plan", -1) != -1:
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison") or u.get("fighting"):
            continue
        if u.get("state") not in ("ready", "digging", "refitting"):
            continue
        if u["type"] == "rec":
            _send(api, "explore %d" % u["id"])
        elif expand_ok:
            _send(api, "expand %d" % u["id"])
        else:
            _send(api, "front %d" % u["id"])
        n += 1


def _refit(api, c):
    if api.old_units <= 0 or api.res < 200 or _net(api) < 10:
        return
    st = dict(api.stock)
    done = 0
    for u in api.units:
        if done >= 20:
            break
        if not u.get("old") or u.get("fighting") or u.get("path"):
            continue
        if u.get("state") != "ready" or not u.get("can_refit"):
            continue
        rc = api.refit_cost.get(u["type"]) or {}
        ok = True
        for k in ("res", "steel", "oil", "rare"):
            margin = 100 if k == "res" else (20 if k == "steel" else 0)
            if st.get(k, 0) - rc.get(k, 0) < margin:
                ok = False
                break
        if not ok:
            continue
        r = _send(api, "refit %d" % u["id"])
        if r is None:
            break
        if str(r).startswith("ok"):
            for k in ("res", "steel", "oil", "rare"):
                st[k] = st.get(k, 0) - rc.get(k, 0)
            done += 1
        else:
            break


def _p_take(api, S, D, fort, tdef, rdy, hs, city):
    mdl = api.model or {}
    lr = math.log((S + 1.0) / (D + 1.0))
    if not mdl or "w" not in mdl:
        z = lr * 1.5 - 0.3
    else:
        vals = {"log_ratio": lr, "terrain_dfn": tdef, "fort": fort,
                "city": city, "bonus": 0.0, "att_rdy": rdy / 100.0,
                "heavy_share": hs, "dirs": 1.0}
        z = mdl["b"]
        for i, f in enumerate(mdl["features"]):
            z += mdl["w"][i] * (vals.get(f, 0.0) - mdl["mean"][i]) / mdl["std"][i]
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _attack(api, c):
    prep = api.mem.setdefault("prep", {})
    broke = api.mem.setdefault("broke", {})
    alive = set(u["id"] for u in api.units)
    for k in list(prep.keys()):
        w = prep[k]
        ids = [i for i in w["ids"] if i in alive]
        if not ids or api.t - w["t0"] > 60:
            del prep[k]
            continue
        w["ids"] = ids
        if api.t - w["t0"] >= PREP_WAIT:
            _send(api, "move %s P%d" % (_csv(ids), w["tgt"]))
            del prep[k]
    if len(prep) >= MAX_WAVES or api.res < 100:
        return

    busy = set()
    for w in prep.values():
        busy |= set(w["ids"])

    by_prov = c["by_prov"]
    mine_set = c["mine_set"]
    provs = api.provs
    adj = {}
    for p in c["mine"]:
        for nb in _nbs(provs[p]):
            if nb in mine_set:
                continue
            pr2 = provs.get(nb)
            if pr2 and pr2.get("owner") == "enemy":
                adj.setdefault(nb, []).append(p)

    best = None
    bkey = None
    for nb, ps in adj.items():
        owner = (api.owner_name or {}).get(nb)
        pacted = bool(owner and owner in api.pacts)
        cand = []
        for p in ps:
            for u in by_prov.get(p, []):
                if u["id"] in busy or u["type"] in EXCLUDE_ATTACK:
                    continue
                if u.get("path") or u.get("plan", -1) != -1:
                    continue
                if u.get("state") not in ("ready", "defending", "digging", "refitting"):
                    continue
                cand.append(u)
        if not cand:
            continue
        S = sum(u.get("str", 0) * (0.4 + 0.6 * u.get("rdy", 50) / 100.0) for u in cand)
        rdy = sum(u.get("rdy", 50) for u in cand) / len(cand)
        hs = sum(1 for u in cand if u["type"] in ("arm", "art", "eng", "hvt", "rkt")) / float(len(cand))
        pr2 = provs[nb]
        en = api.enemy.get(nb, {}) or {}
        exact = bool(en.get("exact"))
        e = en.get("str", 0) or UNSEEN_DEF
        fort = pr2.get("fort") or 0
        tdef = TDEF.get(pr2.get("terrain"), 1.0)
        city = 1 if pr2.get("city") else 0
        D = e * tdef * (1.25 ** fort)
        need = MIN_RATIO_EXACT if exact else MIN_RATIO_ESTIMATE
        if fort >= 2:
            need = max(need, FORT_RATIO)
        if pacted:
            need = max(need, PACT_RATIO)
        if S < need * D:
            continue
        prob = _p_take(api, S, D, fort, tdef, rdy, hs, city)
        if prob < (PACT_PROB if pacted else MIN_PROB):
            continue
        key = (prob, S)
        if bkey is None or key > bkey:
            bkey = key
            best = (nb, cand, pacted, owner)

    if not best:
        return
    nb, cand, pacted, owner = best
    if pacted:
        if api.t - broke.get(owner, -9999) < 26:
            return
        r = api.cmd("break %s" % owner)
        if str(r).startswith("ok"):
            broke[owner] = api.t
        return
    cand = cand[:WAVE_CAP]
    ids = [u["id"] for u in cand]
    k = api.mem.get("wave_n", 0) + 1
    api.mem["wave_n"] = k
    gname = _gname(k)
    _send(api, "group %s %s" % (gname, _csv(ids)))
    _send(api, "hold %s" % _csv(ids))
    _send(api, "prepare %s P%d" % (_csv(ids), nb))
    prep[k] = {"tgt": nb, "t0": api.t, "ids": ids}


def _engineers(api, c):
    n = 0
    for u in api.units:
        if n >= 10:
            break
        if u["type"] != "eng" or u.get("path") or u.get("fighting") or u.get("state") == "digging":
            continue
        p = u["prov"]
        if p in api.border and (api.provs.get(p, {}).get("fort") or 0) < 3:
            _send(api, "fortify %d" % u["id"])
            n += 1


def _diplomacy(api, c):
    offers = list(api.offers_in or [])
    send_now = _due(api, "dip", 12)
    if not offers and not send_now:
        return
    near = c["near"]
    for o in offers:
        oid = o.get("id")
        frm = o.get("frm")
        if o.get("kind") == "pact":
            if frm in near and not o.get("hours"):
                api.cmd("reject %s" % oid)
            else:
                api.cmd("accept %s" % oid)
            continue
        gy = o.get("you_give", {}) or {}
        if set(gy.keys()) <= {"res"} and gy.get("res", 0) <= 0.3 * api.res:
            api.cmd("accept %s" % oid)
        else:
            api.cmd("reject %s" % oid)
    if not send_now:
        return
    sent = api.mem.setdefault("sent", {})
    pending = set(o.get("to") for o in (api.offers_out or []))
    for f in api.met:
        if f in api.pacts or f in pending or f in near:
            continue
        if api.t - sent.get(f + "_pact", -9999) < 120:
            continue
        _send(api, "offer %s pact" % f)
        sent[f + "_pact"] = api.t
        if api.t - sent.get(f + "_say", -9999) >= 240:
            _send(api, "say %s Kongo proposes peace: keep fire off each other, we seek no war with you." % f)
            sent[f + "_say"] = api.t


def tick(api):
    api.mem["_n"] = 0
    try:
        c = _ctx(api)
    except Exception:
        return
    for f in (_policy, _diplomacy, _research, _economy, _infra, _depots, _steel_trade,
              _upkeep_guard, _recruit, _garrison, _orders, _attack, _engineers, _refit):
        try:
            f(api, c)
        except Exception:
            pass
```

```feedback
Build refusals at the age ceiling ("PN is already at the top level your age can build") count against the per-tick command cap, and the cap is shared with recruit, refit and depot orders. A query for the infrastructure ceiling of the current age (for example in api.provs or api.budget) would let orders skip those provinces without spending a command. Also, api.depots loses its whole treasury share in one step when a depot falls; a per-depot weight of the treasury at risk, or a warning before a depot is taken, would help.
```

REVIEW: standard
