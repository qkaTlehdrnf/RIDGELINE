The treasury is no longer draining (4341 res, +15 a day), so the purse fix is moot. The real fault is one stack: 351 units in P1681 against a feed of 250, starving at zero stock (inflow 10/h against burn 14/h), facing haedong, a pact partner. The file kept recruiting into that overload. This revision: (1) stops recruiting while any province holds more units than its supply feeds; (2) disbands the surplus above a province's holds, weakest first, up to 80 per pass, which also cuts upkeep; (3) keeps the rest unchanged (expansion, pacts, economy, refits, trim). Expansion stays the main lever for score. Untested.

```python
UPKEEP = {"inf": 0.09, "mil": 0.03, "mtn": 0.105, "mot": 0.135, "arm": 0.18,
          "art": 0.135, "eng": 0.09, "rec": 0.045, "cav": 0.084, "grn": 0.114,
          "atg": 0.075, "mec": 0.15, "hvt": 0.27, "rkt": 0.165, "shp": 0.3}

EXPAND_TYPES = ("mil", "inf", "cav", "mot", "eng", "mtn", "mec")

MIX_EARLY = {"inf": 0.40, "mil": 0.30, "cav": 0.10, "art": 0.08, "eng": 0.07, "atg": 0.05}
MIX_MID = {"inf": 0.30, "mil": 0.10, "grn": 0.12, "art": 0.15, "cav": 0.05,
           "mtn": 0.08, "mot": 0.12, "eng": 0.05, "atg": 0.03}
MIX_LATE = {"inf": 0.15, "mec": 0.15, "arm": 0.15, "hvt": 0.07, "art": 0.12,
            "mot": 0.05, "atg": 0.08, "grn": 0.07, "mtn": 0.05, "rkt": 0.04, "eng": 0.02}

TREE = ["galleys", "roads", "iron_working", "sailing", "horse_riding", "masonry",
        "irrigation", "crop_rotation", "siege_engines", "pikes_crossbows", "stirrup",
        "castles", "trebuchet", "hillmen", "banking", "public_schooling", "vaccination",
        "gunpowder", "matchlock", "steam_power", "sanitation", "navigation",
        "ships_of_the_line", "rifling", "grenadiers", "railways", "steel_guns",
        "field_engineering", "ironclads", "combustion", "fertiliser", "machine_guns",
        "tanks", "flight", "heavy_artillery", "anti_tank_guns", "dreadnoughts",
        "submarines", "bombers", "mechanisation", "heavy_armour", "assault_rifles",
        "antibiotics", "rocket_artillery", "carriers", "jet_engines", "green_revolution",
        "contraception", "rocketry", "satellites", "ballistic_missiles",
        "guided_weapons", "composite_armour", "dragoons"]
TREE_SET = set(TREE)

UPG = ["farming", "conscription", "mining", "logistics", "medicine", "drill",
       "discipline", "fieldworks", "inf.protection", "inf.weapons", "art.weapons"]

RES_FLOOR = 120
GARRISON = 5
ARMY_PER_PROV = 30
RICH = 2000
NET_FLOOR = 2.0
TRIM_MAX = 60
SURPLUS_MAX = 80
PACT_EVERY = 240
KEEP_STRAT = {"steel": 30, "coal": 60, "oil": 0, "rare": 0, "rubber": 0}


def _c(api, line):
    try:
        r = api.cmd(line)
    except Exception:
        api.count("cmd_exception", 1)
        return False
    if str(r).startswith("ok"):
        return True
    api.count("refused", 1)
    return False


def _ids(lst):
    return ",".join(str(i) for i in lst)


def _chunks(lst, n=40):
    return [_ids(lst[i:i + n]) for i in range(0, len(lst), n)]


def _owned_ids(api):
    return [p for p, pr in api.provs.items() if pr.get("owner") == "me"]


def _contact(api, pid):
    pr = api.provs.get(pid) or {}
    for nb in pr.get("nbrs", []):
        q = api.provs.get(nb) or {}
        if q.get("owner") == "enemy" or nb in api.enemy:
            return True
    return False


def _border(api):
    return set(p for p in _owned_ids(api) if _contact(api, p))


def _upkeep_ratio(api):
    b = api.budget or {}
    s = b.get("upkeep_share")
    if s is None:
        return 0.0 if (api.income or 0) > 0 else 1.0
    return float(s)


def _planned(u):
    p = u.get("plan", -1)
    return p is not None and p >= 0


def _counts(api):
    n = {}
    for u in api.units:
        if u.get("dom", 0) == 0:
            n[u["prov"]] = n.get(u["prov"], 0) + 1
    return n


def _overloaded(api):
    # {province: units standing there beyond what its supply feeds in contact}
    out = {}
    for p, k in _counts(api).items():
        h = (api.provs.get(p) or {}).get("holds")
        if h is None or h < 1:
            continue
        if k > h:
            out[p] = int(k - int(h))
    return out


def _sell(api, B):
    st = api.stock or {}
    for good, keep in KEEP_STRAT.items():
        n = int(st.get(good, 0) or 0) - keep
        if n >= 1:
            if _c(api, "sell %s %d" % (good, n)):
                api.count("sold_" + good, n)


def _diplomacy(api, B):
    for o in list(api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance"):
            _c(api, "accept %s" % o["id"])
        else:
            _c(api, "reject %s" % o["id"])
    pacts = api.pacts or {}
    last = api.mem.setdefault("pact_t", {})
    for f in (api.met or []):
        if f in pacts:
            continue
        if api.t - last.get(f, -999) < PACT_EVERY:
            continue
        last[f] = api.t
        _c(api, "offer %s pact 240" % f)


def _research(api, B):
    running = [r[0] for r in (api.research or [])]
    disc_running = any(n in TREE_SET for n in running)
    up_running = [n for n in running if n not in TREE_SET]
    if not disc_running:
        tree = api.tree or {}
        for d in TREE:
            t = tree.get(d)
            if not t or t.get("status") != "open":
                continue
            need = t.get("res_now")
            if need is None:
                need = (t.get("cost") or {}).get("res", 0)
            if api.stock.get("res", 0) < need + RES_FLOOR:
                break
            if _c(api, "research " + d):
                disc_running = True
            break
    max_up = 1 if disc_running else 2
    if len(up_running) >= max_up or api.income < 6:
        return
    tech = api.tech or {}
    for line in UPG:
        if len(up_running) >= max_up:
            break
        if line in running:
            continue
        t = tech.get(line)
        if not t or t.get("status") != "open":
            continue
        c = t.get("cost")
        if not c:
            continue
        if api.stock.get("res", 0) - c.get("res", 0) < 300:
            continue
        if not all(api.stock.get(k, 0) >= v for k, v in c.items() if k != "res"):
            continue
        if _c(api, "research " + line):
            up_running.append(line)


def _mix(api):
    can = set(api.can_raise or [])
    if "mec" in can or "arm" in can or "hvt" in can:
        base = MIX_LATE
    elif "grn" in can or "mot" in can or "mtn" in can:
        base = MIX_MID
    else:
        base = MIX_EARLY
    return dict((t, w) for t, w in base.items() if t in can)


def _recruit(api, B):
    costs = api.unit_costs or {}
    if not costs or api.income < 4:
        return
    if _upkeep_ratio(api) > 0.6:
        return
    if _overloaded(api):
        # no new mouths while some province already holds more than its supply feeds
        return
    cap = min(500, 80 + ARMY_PER_PROV * len(_owned_ids(api)))
    if api.stock.get("res", 0) > RICH:
        cap = 500
    if len(api.units) >= cap:
        return
    mix = _mix(api)
    if not mix:
        return
    count = {}
    for u in api.units:
        count[u["type"]] = count.get(u["type"], 0) + 1
    total = len(api.units) + 1
    res = api.stock.get("res", 0)
    steel = api.stock.get("steel", 0)
    oil = api.stock.get("oil", 0)
    rare = api.stock.get("rare", 0)
    mp = api.mp
    inc = api.income
    made = 0
    while made < (6 if res > RICH else 2):
        best = None
        for t, share in mix.items():
            c = costs.get(t)
            if not c:
                continue
            if res - c.get("res", 0) < RES_FLOOR or mp < c.get("mp", 0):
                continue
            if steel < c.get("steel", 0) or oil < c.get("oil", 0) or rare < c.get("rare", 0):
                continue
            if inc - UPKEEP.get(t, 0.1) < 4:
                continue
            deficit = share * total - count.get(t, 0)
            if best is None or deficit > best[0]:
                best = (deficit, t, c)
        if best is None or best[0] <= 0:
            break
        _, t, c = best
        if not _c(api, "recruit %s P%d" % (t, api.capital)):
            break
        res -= c.get("res", 0)
        mp -= c.get("mp", 0)
        steel -= c.get("steel", 0)
        oil -= c.get("oil", 0)
        rare -= c.get("rare", 0)
        inc -= UPKEEP.get(t, 0.1)
        count[t] = count.get(t, 0) + 1
        total += 1
        made += 1


def _economy(api, B):
    if api.t < 24 or api.income < 6:
        return
    res = api.stock.get("res", 0)
    rows = (api.economy or {}).get("provs") or []
    best = None
    for pr in rows:
        pid = pr.get("prov")
        if pid is None or (api.provs.get(pid) or {}).get("owner") != "me":
            continue
        dev = pr.get("dev", 0) or 0
        if pr.get("can_dev") and dev + 1 <= (pr.get("room", 0) or 0) and dev < 6:
            c = (pr.get("dev_cost") or {}).get("res", 999)
            if res - c >= 200:
                y = pr.get("yield_now", 0) or 0
                if best is None or y > best[0]:
                    best = (y, pid)
    if best:
        _c(api, "develop P%d" % best[1])
        return
    if res < 800:
        return
    for pr in rows:
        pid = pr.get("prov")
        if pid is None or (api.provs.get(pid) or {}).get("owner") != "me":
            continue
        if (pr.get("infra", 0) or 0) >= 3 or not pr.get("can_infra"):
            continue
        c = (pr.get("infra_cost") or {}).get("res", 999)
        if res - c >= 800:
            _c(api, "build P%d" % pid)
            return


def _policy(api, B):
    ppl = api.people or {}
    pol = ppl.get("policies") or {}
    can = ppl.get("can_choose") or {}
    if pol.get("health") != "public" and "public" in (can.get("health") or []):
        _c(api, "policy health public")


def _manage(api, B):
    cap = api.capital
    fill = {}
    for u in api.units:
        if u.get("dom", 0) == 0 and u["prov"] in B:
            fill[u["prov"]] = fill.get(u["prov"], 0) + 1
    land_free = bool(api.neutral_border)
    expand_ids, rest_ids = [], []
    garrison = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("path") or _planned(u):
            continue
        if u.get("state") in ("routing", "moving", "refitting", "assault", "digging"):
            continue
        if u["type"] == "rec":
            if not u.get("explore"):
                _c(api, "explore %d" % u["id"])
            continue
        if u.get("explore") or u.get("expand"):
            continue
        p = u["prov"]
        s = u.get("str", 0)
        inB = p in B
        if s < 35:
            if p != cap and inB:
                rest_ids.append(u["id"])
            continue
        if land_free and s >= 30 and u["type"] in EXPAND_TYPES:
            if inB:
                fill[p] = fill.get(p, 0) - 1
            expand_ids.append(u["id"])
            continue
        if inB and fill.get(p, 0) <= GARRISON:
            continue
        if inB:
            if p != cap:
                fill[p] = fill.get(p, 0) - 1
                rest_ids.append(u["id"])
            continue
        if not B:
            continue
        open_ = [q for q in B if fill.get(q, 0) < GARRISON]
        if not open_:
            continue
        dest = max(open_, key=lambda q: -fill.get(q, 0))
        fill[dest] = fill.get(dest, 0) + 1
        garrison.setdefault(dest, []).append(u["id"])
    for ch in _chunks(rest_ids):
        _c(api, "move %s P%d" % (ch, cap))
    for ch in _chunks(expand_ids):
        _c(api, "expand " + ch)
    for dest, lst in garrison.items():
        for ch in _chunks(lst):
            _c(api, "move %s P%d" % (ch, dest))


def _relieve(api, B):
    # disband units standing beyond what a province's supply feeds (they only starve and cost upkeep)
    over = _overloaded(api)
    if not over:
        return
    ids = []
    for p, extra in sorted(over.items(), key=lambda kv: -kv[1]):
        cands = [u for u in api.units if u["prov"] == p and u.get("dom", 0) == 0
                 and not u.get("path") and not _planned(u)
                 and u.get("state") == "ready" and not u.get("expand") and not u.get("explore")]
        cands.sort(key=lambda u: u.get("str", 0))
        for u in cands[:extra]:
            ids.append(u["id"])
            if len(ids) >= SURPLUS_MAX:
                break
        if len(ids) >= SURPLUS_MAX:
            break
    if ids:
        api.count("surplus_disbanded", len(ids))
        for ch in _chunks(ids):
            _c(api, "disband " + ch)


def _at_war_with(api, nb):
    owners = api.owner_name or {}
    f = owners.get(nb)
    if f is None:
        return True
    return f not in (api.pacts or {})


def _attack(api, B):
    prep = api.mem.setdefault("prep", {})
    by_t = {}
    for u in api.units:
        if _planned(u) and not u.get("path"):
            by_t.setdefault(u["plan"], []).append(u)
    for tgt, us in by_t.items():
        t0 = prep.get(str(tgt), api.t)
        b = max(u.get("bonus", 0) for u in us)
        if b > 1:
            b /= 100.0
        if b >= 0.3 or api.t - t0 >= 12:
            _c(api, "move %s P%d" % (_ids([u["id"] for u in us]), tgt))
            prep.pop(str(tgt), None)
    for pid in B:
        pr = api.provs.get(pid) or {}
        us = [u for u in api.units if u["prov"] == pid and u.get("dom", 0) == 0
              and not u.get("path") and not _planned(u)
              and u.get("str", 0) >= 45 and u.get("state") == "ready"]
        if len(us) < 3:
            continue
        S = sum(u["str"] for u in us)
        best = None
        for nb in pr.get("nbrs", []):
            e = api.enemy.get(nb)
            if not e:
                continue
            if not _at_war_with(api, nb):
                continue
            E = max(e.get("str", 0), 1)
            fort = float((api.provs.get(nb) or {}).get("fort", 0) or 0)
            if S < (2.0 + fort) * E:
                continue
            if best is None or S / E > best[0]:
                best = (S / E, nb)
        if best is None or str(best[1]) in prep:
            continue
        if _c(api, "prepare %s P%d" % (_ids([u["id"] for u in us]), best[1])):
            prep[str(best[1])] = api.t


def _refit(api, B):
    if api.t - api.mem.get("refit_t", -999) < 96 or not api.old_units:
        return
    api.mem["refit_t"] = api.t
    rc = api.refit_cost or {}
    st = dict(api.stock)
    ids = []
    for u in api.units:
        if len(ids) >= 30:
            break
        if not u.get("old") or u.get("path") or _planned(u):
            continue
        if u["prov"] in B or u.get("state") != "ready" or u.get("str", 0) < 60:
            continue
        c = rc.get(u["type"])
        if not c or st.get("res", 0) - c.get("res", 0) < 400:
            continue
        if any(st.get(k, 0) < c.get(k, 0) for k in ("steel", "oil", "rare")):
            continue
        st["res"] = st.get("res", 0) - c.get("res", 0)
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - c.get(k, 0)
        ids.append(u["id"])
    for ch in _chunks(ids):
        _c(api, "refit " + ch)


def _trim(api, B):
    inc = api.income or 0
    if inc >= NET_FLOOR:
        return
    need = min(TRIM_MAX, int((NET_FLOOR - inc) / 0.09) + 2)
    fill = {}
    for u in api.units:
        if u.get("dom", 0) == 0:
            fill[u["prov"]] = fill.get(u["prov"], 0) + 1
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("path") or _planned(u):
            continue
        if u["type"] == "rec" or u.get("expand") or u.get("explore"):
            continue
        if u.get("state") != "ready":
            continue
        cands.append((1 if u["prov"] in B else 0, -UPKEEP.get(u["type"], 0.1),
                      u.get("str", 0), u["id"], u["prov"]))
    cands.sort()
    ids = []
    for inb, _, _, uid, p in cands:
        if len(ids) >= need:
            break
        if fill.get(p, 0) <= ARMY_PER_PROV:
            continue
        fill[p] -= 1
        ids.append(uid)
    if ids:
        api.count("disbanded", len(ids))
        for ch in _chunks(ids):
            _c(api, "disband " + ch)


def tick(api):
    try:
        B = _border(api)
    except Exception:
        B = set()
    for f in (_sell, _diplomacy, _research, _recruit, _economy, _policy, _manage,
              _relieve, _attack, _refit, _trim):
        try:
            f(api, B)
        except Exception:
            api.count("policy_exception", 1)
```
