Review of the last war: eliminated at about hour 32600, by Maghreb and Kongo. Three things cost the most: 310 provinces rose in unrest (conquered land was left with too few garrisons), 188 provinces were lost to assault, and two depots holding half and all of the treasury fell near the front. Of 99 assaults on defended provinces only 4 succeeded; most failed were small groups against forts of level 2 and up. Upkeep took 314k of 1.1M res. About 2400 develop refusals for lack of coal show that the coal check in the economy routine was not preventing attempts.

Changes: fewer and larger attacks (MIN_RATIO 8, MIN_ATTACKERS 10, P_MIN 0.9, and no attack on a fort-1+ province without 16 attackers); unit cap 1600; at most 2 depots, and any depot within 3 steps of foreign land is closed; a garrison pass every 24 h of up to 40 units, cap 500, so restless land is held; a 48 h ban on develop and build after any refusal. Research, diplomacy and the pact logic stay as before.

```python
RES_KEEP = 150
RES_RESEARCH = 500
MAX_UNITS = 1600
ATTACK_STR = 60
ATTACK_RDY = 85
MAX_PLANS = 2
PREP_HOURS = 30
MIN_RATIO = 8.0
MIN_ATTACKERS = 10
HEAVY_FORT = 1
HEAVY_FORT_ATTACKERS = 16
P_MIN = 0.9
REFIT_BELOW = 35
REFIT_DONE = 85
OFFER_EVERY = 72
PACT_HOURS = 240
MAX_DEPOTS = 2
DEV_RES_FLOOR = 300
MAX_WORKS = 8
MIN_DAYS_LEFT = 25
GARRISON_EVERY = 24
GARRISON_MAX = 500
GARRISON_PICK = 40
POLICY_EVERY = 240
KIND_BAN_H = 24
PACT_BAN_H = 96
ECON_BAN_H = 48

DISC_ORDER = ["iron_working", "horse_riding", "masonry", "roads", "siege_engines",
              "crop_rotation", "pikes_crossbows", "stirrup", "hillmen", "trebuchet",
              "castles", "banking", "gunpowder", "matchlock", "steam_power",
              "rifling", "steel_guns", "field_engineering", "combustion",
              "machine_guns", "tanks", "heavy_artillery", "mechanisation",
              "assault_rifles", "rocket_artillery", "heavy_armour", "anti_tank_guns",
              "satellites", "guided_weapons"]
DISC_SKIP = set(["galleys", "navigation", "sailing", "ships_of_the_line", "ironclads",
                 "dreadnoughts", "submarines", "carriers", "bombers",
                 "ballistic_missiles"])

TECH_ORDER = ["farming", "inf.weapons", "inf.protection", "industry",
              "mining", "conscription", "logistics", "medicine", "drill",
              "discipline", "fieldworks", "staffwork", "art.weapons",
              "arm.weapons", "inf.mobility", "arm.protection"]

WEIGHT = {"inf": 0.18, "mil": 0.04, "rec": 0.02, "cav": 0.08, "mtn": 0.08,
          "mot": 0.14, "arm": 0.18, "art": 0.12, "mec": 0.08, "eng": 0.04,
          "atg": 0.04, "grn": 0.06, "hvt": 0.04, "rkt": 0.03}

OIL_KINDS = ("mot", "arm", "mec", "hvt", "rkt")
LINE_TYPES = ("inf", "mtn", "arm", "mot", "mec", "grn", "hvt", "art", "eng",
              "atg", "cav", "mil")
DOWN = {0: 1.0, 1: 1.0, 2: 1.5, 3: 2.0}
BAD_STATES = ("preparing", "assault", "digging", "pinned", "routing")


def _sig(x):
    if x > 30:
        x = 30.0
    if x < -30:
        x = -30.0
    return 1.0 / (1.0 + math.exp(-x))


def _sel(ids):
    return ",".join(str(i) for i in ids)


def _chunks(xs, n):
    return [xs[i:i + n] for i in range(0, len(xs), n)]


def _num(x, default):
    if isinstance(x, dict):
        return x.get("res", default)
    if isinstance(x, (int, float)):
        return x
    return default


def _ok(r):
    return isinstance(r, str) and r.startswith("ok")


def _can_pay(api, cost):
    # every non-res part of a price must be in stock (res is checked by the caller)
    for k, v in (cost or {}).items():
        if k == "res":
            continue
        if api.stock.get(k, 0) < v:
            return False
    return True


def _pact_on(api, f):
    p = api.pacts.get(f)
    if not p:
        return False
    ends = p.get("ends")
    return ends is None or ends > api.t


def _fort_eff(fort, adj):
    n = float(len(adj)) or 1.0
    art = sum(1 for u in adj if u["type"] == "art") / n
    eng = sum(1 for u in adj if u["type"] == "eng") / n
    return max(0.0, fort * (1.0 - 0.6 * art - 0.4 * eng))


def _can_grow(api):
    bud = api.budget or {}
    dl = bud.get("days_left")
    return dl is None or dl > MIN_DAYS_LEFT


def _diplomacy(api, m):
    for o in api.offers_in:
        if o.get("kind") == "pact":
            api.cmd("accept %d" % o["id"])
    offered = m.setdefault("offered", {})
    for f in api.met:
        if _pact_on(api, f):
            # a dated pact is renewed only in its last 96 hours
            ends = (api.pacts.get(f) or {}).get("ends")
            if ends is None or ends - api.t > 96:
                continue
        if api.t - offered.get(f, -10000) < OFFER_EVERY:
            continue
        offered[f] = api.t
        api.cmd("offer %s pact %d" % (f, PACT_HOURS))


def _policies(api, m):
    if api.t - m.get("pol_t", -10000) < POLICY_EVERY:
        return
    m["pol_t"] = api.t
    people = api.people or {}
    pol = people.get("policies") or {}
    can = people.get("can_choose") or {}
    if "public" in (can.get("health") or []) and pol.get("health") != "public":
        api.cmd("policy health public")
    if "equality" in (can.get("family") or []) and pol.get("family") != "equality":
        api.cmd("policy family equality")


def _foreign_within(api, p, depth):
    # True if foreign land (known) lies within `depth` steps of province p
    seen = set([p])
    frontier = [p]
    for _ in range(depth):
        nxt = []
        for q in frontier:
            for n in api.provs.get(q, {}).get("nbrs", []):
                if n in seen:
                    continue
                seen.add(n)
                o = api.owner_name.get(n)
                if o is not None and o != api.me:
                    return True
                nxt.append(n)
        frontier = nxt
    return False


def _foreign_next_door(api, p):
    return _foreign_within(api, p, 1)


def _pick_city(api):
    # a supplied city of ours away from the border; None means: let the engine use its default city
    fallback = None
    for c in (api.cities or []):
        if fallback is None:
            fallback = c
        pr = api.provs.get(c, {})
        if pr.get("supplied") and not _foreign_next_door(api, c):
            return c
    return fallback


def _depots(api, t):
    if t % 48 != 0:
        return
    d = api.depots or {}
    # treasury must never sit near the border: close depots within 3 steps of foreign land (not the capital)
    for p, v in list(d.items()):
        if p == api.capital:
            continue
        fd = v.get("foreign_dist")
        if fd is not None and fd <= 3:
            api.cmd("depot P%d 0" % p)
    if not d or len(d) >= MAX_DEPOTS:
        return
    if any((v.get("opens_in") or 0) > 0 for v in d.values()):
        return
    hot = False
    for v in d.values():
        cap = v.get("capacity") or 60
        if (v.get("load") or 0) > 0.8 * cap:
            hot = True
    if not hot:
        return
    if api.res < 150 + RES_KEEP + RES_RESEARCH:
        return
    best = None
    bestscore = -1
    checked = 0
    for p, pr in api.provs.items():
        if pr.get("owner") != "me" or p in d or p == api.capital:
            continue
        if not pr.get("supplied"):
            continue
        if _foreign_within(api, p, 4):
            continue
        checked += 1
        if checked > 60:
            break
        path = api.path(api.capital, p)
        if not path:
            continue
        steps = len(path) - 1
        if steps < 3 or steps > 8:
            continue
        score = steps + (2 if pr.get("city") else 0)
        if score > bestscore:
            bestscore = score
            best = p
    if best is not None:
        api.cmd("depot P%d 1" % best)


def _economy(api, m, t):
    if t % 12 != 0:
        return
    if t < m.get("econ_ban", -1):
        return
    econ = api.economy or {}
    works = econ.get("works") or []
    if len(works) >= MAX_WORKS:
        return
    busy_prov = set(w[1] for w in works if len(w) >= 2)
    if api.res < DEV_RES_FLOOR + RES_KEEP:
        return
    for pr in econ.get("provs") or []:
        if len(works) >= MAX_WORKS:
            break
        if pr["prov"] in busy_prov:
            continue
        if (pr.get("room") or 0) <= 0:
            continue
        if pr.get("dev_cost") is None:
            continue
        if not _can_pay(api, pr.get("dev_cost")):
            continue
        cost = _num(pr.get("dev_cost"), 60)
        if api.res - cost < RES_KEEP + 150:
            continue
        r = api.cmd("develop P%d" % pr["prov"])
        if _ok(r):
            busy_prov.add(pr["prov"])
            works = works + [["dev", pr["prov"], 0]]
        else:
            # a refusal bans all economy orders for a while: no more repeats of the same failure
            m["econ_ban"] = t + ECON_BAN_H
            api.count("econ_refused")
            return
    if api.stock.get("steel", 0) >= 80 and api.res >= DEV_RES_FLOOR + RES_KEEP:
        for pr in econ.get("provs") or []:
            if len(works) >= MAX_WORKS:
                break
            if pr["prov"] in busy_prov:
                continue
            if (pr.get("infra") or 0) >= 3:
                continue
            if pr.get("infra_cost") is None:
                continue
            if not _can_pay(api, pr.get("infra_cost")):
                continue
            # the res part of the price must be in hand too (build was refused for lack of res)
            if api.res < _num(pr.get("infra_cost"), 60) + RES_KEEP + 150:
                continue
            if (pr.get("yield_now") or 0) <= 0:
                continue
            r = api.cmd("build P%d" % pr["prov"])
            if _ok(r):
                busy_prov.add(pr["prov"])
                works = works + [["infra", pr["prov"], 0]]
            else:
                m["econ_ban"] = t + ECON_BAN_H
                api.count("econ_refused")
                return


def _afford(api, m, kind, spent):
    if m.get("bad_kind", {}).get(kind, -1) > api.t:
        return False
    uc = api.unit_costs.get(kind)
    if not uc:
        return False
    if api.res < uc.get("res", 0) + RES_KEEP + spent.get("res", 0):
        return False
    if api.mp < uc.get("mp", 0) + spent.get("mp", 0):
        return False
    for k in ("steel", "oil", "rare"):
        if api.stock.get(k, 0) < uc.get(k, 0) + spent.get(k, 0):
            return False
    return True


def _book(api, spent, kind):
    uc = api.unit_costs.get(kind, {})
    for k in ("res", "mp", "steel", "oil", "rare"):
        spent[k] = spent.get(k, 0) + uc.get(k, 0)


def _recruit(api, m, units):
    if not _can_grow(api):
        return
    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    n_units = len(units)
    oil_ok = (api.stock.get("oil", 0) >= 200) or ((api.income_by or {}).get("oil", 0) > 10)
    bad = m.setdefault("bad_kind", {})
    city = _pick_city(api)
    where = (" P%d" % city) if city is not None else ""
    spent = {}
    made = 0
    for _ in range(8):
        if n_units + made >= MAX_UNITS:
            break
        best = None
        if counts.get("rec", 0) < 2 and _afford(api, m, "rec", spent):
            best = "rec"
        else:
            total = n_units + made + 1
            bestdef = -1e9
            for k, w in WEIGHT.items():
                if k in OIL_KINDS and not oil_ok:
                    continue
                if not _afford(api, m, k, spent):
                    continue
                d = w * total - counts.get(k, 0)
                if d > bestdef:
                    bestdef = d
                    best = k
        if best is None:
            break
        r = api.cmd("recruit %s 1%s" % (best, where))
        if not _ok(r):
            bad[best] = api.t + KIND_BAN_H
            api.count("recruit_refused")
            break
        _book(api, spent, best)
        counts[best] = counts.get(best, 0) + 1
        made += 1


def _refit(api, units, skip):
    spent = {}
    picks = []
    for u in units:
        if not u.get("old") or u.get("path") or u["id"] in skip:
            continue
        if u["type"] == "rec":
            continue
        if not u.get("can_refit"):
            continue
        rc = api.refit_cost.get(u["type"]) or {}
        if api.res - spent.get("res", 0) < rc.get("res", 0) + RES_KEEP:
            continue
        ok = True
        for k in ("steel", "oil", "rare"):
            if api.stock.get(k, 0) - spent.get(k, 0) < rc.get(k, 0):
                ok = False
        if not ok:
            continue
        for k in ("res", "steel", "oil", "rare"):
            spent[k] = spent.get(k, 0) + rc.get(k, 0)
        picks.append(u["id"])
        if len(picks) >= 60:
            break
    for ch in _chunks(picks, 20):
        api.cmd("refit %s" % _sel(ch))


def _garrison(api, m, units, busy, refit_set):
    rest = (api.people or {}).get("restless") or []
    if not rest:
        return
    if api.t - m.get("gar_t", -10000) < GARRISON_EVERY:
        return
    m["gar_t"] = api.t
    n_gar = sum(1 for u in units if u.get("garrison"))
    if n_gar >= GARRISON_MAX:
        return
    pick = []
    for u in units:
        if len(pick) >= GARRISON_PICK:
            break
        if u["type"] == "rec" or u.get("garrison") or u.get("path"):
            continue
        if u.get("front") or u.get("expand") or u.get("explore"):
            continue
        if u.get("state") not in ("ready", None):
            continue
        if u["id"] in busy or u["id"] in refit_set:
            continue
        pick.append(u["id"])
    if pick:
        api.cmd("garrison %s" % _sel(pick))


def _plan(api, m, t, free, byid):
    keep = []
    for pl in m["plans"]:
        alive = [i for i in pl["ids"] if i in byid]
        if not alive:
            continue
        if t - pl["t0"] >= PREP_HOURS:
            api.cmd("move %s P%d" % (_sel(alive), pl["T"]))
            continue
        keep.append({"T": pl["T"], "t0": pl["t0"], "ids": alive})
    if len(keep) >= MAX_PLANS:
        m["plans"] = keep
        return

    ban = m.setdefault("ban", {})
    busy_T = set(p["T"] for p in keep)
    used = set(i for p in keep for i in p["ids"])
    byprov = {}
    for u in free:
        if u["id"] in used or u["type"] == "rec" or u.get("garrison"):
            continue
        if u.get("str", 0) < ATTACK_STR or u.get("rdy", 0) < ATTACK_RDY:
            continue
        byprov.setdefault(u["prov"], []).append(u)
    mine = set(p for p, pr in api.provs.items() if pr.get("owner") == "me")

    cands = []
    for T, e in api.enemy.items():
        if T in mine or T in busy_T:
            continue
        if ban.get(T, -1) > t:
            continue
        pr = api.provs.get(T)
        if not pr:
            continue
        owner = api.owner_name.get(T)
        if owner is not None and _pact_on(api, owner):
            continue
        nbrs = pr.get("nbrs", [])
        if not any(n in mine for n in nbrs):
            continue
        adj = []
        for n in nbrs:
            lst = byprov.get(n)
            if lst:
                adj.extend(lst)
        if len(adj) < MIN_ATTACKERS:
            continue
        fort = pr.get("fort", 0) or 0
        if fort >= HEAVY_FORT and len(adj) < HEAVY_FORT_ATTACKERS:
            continue
        att = sum(u.get("str", 0) for u in adj)
        est = e.get("str", 0) or 1
        fe = _fort_eff(fort, adj)
        need = MIN_RATIO * (1.25 ** fe)
        if att < need * est:
            continue
        lr = math.log((att + 1.0) / (est + 1.0))
        tdfn = DOWN.get(pr.get("elev", 0), 1.0)
        city = 1.0 if pr.get("city") else 0.0
        heavy = sum(1 for u in adj if u["type"] in ("arm", "art", "eng", "hvt")) / float(len(adj))
        rdy = sum(u.get("rdy", 0) for u in adj) / float(len(adj)) / 100.0
        dirs = float(len(set(u["prov"] for u in adj)))
        feats = [lr, tdfn, fe, city, 0.0, rdy, heavy, dirs]
        mod = api.model or {}
        if "w" in mod and len(mod.get("w", [])) == 8:
            z = mod["b"]
            for i in range(8):
                z += mod["w"][i] * (feats[i] - mod["mean"][i]) / mod["std"][i]
            p = _sig(z)
        else:
            p = _sig(2.0 * (lr - 0.4 * (tdfn - 1.0) - 0.5 * fe) - 0.5)
        if p >= P_MIN:
            cands.append((p, T, adj))

    cands.sort(key=lambda c: c[0], reverse=True)
    for p, T, adj in cands:
        if len(keep) >= MAX_PLANS:
            break
        adj = [u for u in adj if u["id"] not in used]
        if len(adj) < MIN_ATTACKERS or T in busy_T:
            continue
        ids = [u["id"] for u in adj]
        r = api.cmd("prepare %s P%d" % (_sel(ids), T))
        if not _ok(r):
            is_pact = "pact" in r
            ban[T] = t + (PACT_BAN_H if is_pact else 24)
            api.count("prepare_refused")
            continue
        keep.append({"T": T, "t0": t, "ids": ids})
        used.update(ids)
        busy_T.add(T)
    m["plans"] = keep


def _discover(api):
    tree = api.tree or {}
    best = None
    bestkey = None
    for d, info in tree.items():
        if info.get("status") != "open" or d in DISC_SKIP:
            continue
        need = _num(info.get("res_now"), _num(info.get("cost"), 1e9))
        if api.res - need < RES_RESEARCH:
            continue
        if d in DISC_ORDER:
            key = (0, DISC_ORDER.index(d))
        else:
            key = (1, need)
        if bestkey is None or key < bestkey:
            bestkey = key
            best = d
    if best is None:
        return False
    api.cmd("research %s" % best)
    return True


def _discovery_running(api):
    tree = api.tree or {}
    for r in api.research:
        info = tree.get(r[0]) or {}
        if info.get("status") == "researching" or (r[0] in tree and info.get("status") == "known" and False):
            return True
    return False


def _research(api):
    if len(api.research) >= 2:
        return
    # only one discovery at a time: start one only when none is under way
    if not _discovery_running(api) and _discover(api):
        return
    if len(api.research) >= 2:
        return
    running = set(r[0] for r in api.research)
    has_arm = any(u["type"] == "arm" for u in api.units)
    has_art = any(u["type"] == "art" for u in api.units)
    for line in TECH_ORDER:
        if line in running:
            continue
        if line.startswith("arm.") and not has_arm:
            continue
        if line.startswith("art.") and not has_art:
            continue
        info = api.tech.get(line)
        if not info:
            continue
        if info.get("status") in ("dead end", "complete", "researching"):
            continue
        if info.get("level", 0) >= 3:
            continue
        cost = info.get("cost") or {}
        if api.res < cost.get("res", 0) + RES_RESEARCH:
            continue
        if not _can_pay(api, cost):
            continue
        api.cmd("research %s" % line)
        return


def tick(api):
    m = api.mem
    t = api.t
    units = api.units
    capital = api.capital
    byid = {}
    for u in units:
        byid[u["id"]] = u

    for k in ("refit", "grouped", "plans"):
        if k not in m:
            m[k] = []
    m["grouped"] = [i for i in m["grouped"] if i in byid]
    m["refit"] = [i for i in m["refit"] if i in byid]

    if t % 6 == 0:
        try:
            _diplomacy(api, m)
        except Exception:
            pass
        try:
            _policies(api, m)
        except Exception:
            pass
        try:
            skip0 = set(m["refit"]) | set(i for p in m["plans"] for i in p["ids"])
            _refit(api, units, skip0)
        except Exception:
            pass

    try:
        _recruit(api, m, units)
    except Exception:
        pass

    try:
        _depots(api, t)
    except Exception:
        pass

    try:
        _economy(api, m, t)
    except Exception:
        pass

    try:
        recs = [u["id"] for u in units if u["type"] == "rec" and not u.get("path")
                and not u.get("explore") and not u.get("expand")]
        if recs:
            api.cmd("explore %s" % _sel(recs))
    except Exception:
        pass

    refit_set = set(m["refit"])
    free = [u for u in units if not u.get("path")
            and u.get("state") not in BAD_STATES
            and u["id"] not in refit_set
            and not u.get("garrison")]
    try:
        _plan(api, m, t, free, byid)
    except Exception:
        pass

    busy = set(i for p in m["plans"] for i in p["ids"])

    try:
        refit = [i for i in m["refit"] if i in byid and byid[i].get("str", 100) < REFIT_DONE]
        new = []
        refit_now = set(refit)
        for u in units:
            if u["type"] == "rec" or u.get("str", 100) >= REFIT_BELOW or u.get("garrison"):
                continue
            if u["id"] in refit_now or u["id"] in busy:
                continue
            new.append(u["id"])
        if new:
            api.cmd("move %s P%d" % (_sel(new), capital))
        m["refit"] = refit + new
    except Exception:
        pass

    try:
        _garrison(api, m, units, busy, set(m["refit"]))
    except Exception:
        pass

    try:
        refit_set = set(m["refit"])
        combat = []
        for u in units:
            if u["type"] == "rec":
                continue
            if u.get("path") or u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
                continue
            if u["id"] in refit_set or u["id"] in busy:
                continue
            if u.get("state") not in ("ready", "refitting", None):
                continue
            combat.append(u["id"])
        for ch in _chunks(combat, 30):
            api.cmd("expand %s" % _sel(ch))
    except Exception:
        pass

    try:
        if t % 12 == 0:
            gset = set(m["grouped"])
            core = [u["id"] for u in units if u["type"] in LINE_TYPES
                    and u["id"] not in refit_set and not u.get("garrison")]
            fresh = [i for i in core if i not in gset]
            if fresh:
                if m["grouped"]:
                    api.cmd("group core + %s" % _sel(fresh))
                else:
                    api.cmd("group core %s" % _sel(fresh))
                m["grouped"] = m["grouped"] + fresh
    except Exception:
        pass

    try:
        _research(api)
    except Exception:
        pass

    m["calls"] = m.get("calls", 0) + 1
```

```feedback
The develop and build refusals ("need N coal (have N)", 2417 times) happened even though the policy checked stock before each order, so the coal shown in api.stock or the cost dict may not match what the engine checks. A refusal reason with the exact shortfall and the current stock in the same line would help. api.depots lacked a clear signal for treasury at risk per depot; a field for res held by depots that are within reach of a foreign army would let orders close them in time.
```

REVIEW: full
