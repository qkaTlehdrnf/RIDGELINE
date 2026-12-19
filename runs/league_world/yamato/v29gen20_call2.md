The treasury is no longer in deficit (net +86 a day, 4868 res idle), so the shrink-and-hoard stance now wastes money. Changes: accept road-access offers, which were rejected because their kind is not in the accepted list (Nusantara's offers were rejected twice); stop develop orders in cut-off provinces (48 refusals); spend the idle reserve on refitting the 296 outdated units, including front units that are not in contact, so the front fights with current models; lower the expansion threshold to net 5 while free land remains. Everything else is kept as it is.

```python
UPKEEP = {"inf": 0.09, "mil": 0.03, "mtn": 0.105, "mot": 0.135, "arm": 0.18,
          "art": 0.135, "eng": 0.09, "rec": 0.045, "cav": 0.084, "grn": 0.114,
          "atg": 0.075, "mec": 0.15, "hvt": 0.27, "rkt": 0.165, "shp": 0.3}

EXPAND_TYPES = ("mil", "inf", "cav", "mot", "eng", "mtn", "mec")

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

RES_FLOOR = 150
GARRISON = 6
FLOOR_BORDER = 6
FLOOR_IN = 2
NET_WANT = 3.0
RICH = 800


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


def _net(api):
    b = api.budget or {}
    v = b.get("net")
    if v is None:
        v = api.income or 0
    return float(v)


def _home(api):
    cities = [c for c in (api.cities or [])
              if (api.provs.get(c) or {}).get("owner") == "me"]
    if api.capital in cities:
        return api.capital
    supplied = [c for c in cities if (api.provs.get(c) or {}).get("supplied")]
    pool = supplied or cities
    if not pool:
        return None
    return max(pool, key=lambda c: (api.provs.get(c) or {}).get("people", 0) or 0)


def _contact(api, pid):
    pr = api.provs.get(pid) or {}
    for nb in pr.get("nbrs", []):
        q = api.provs.get(nb) or {}
        if q.get("owner") == "enemy" or nb in api.enemy:
            return True
    return False


def _border(api):
    return set(p for p in _owned_ids(api) if _contact(api, p))


def _planned(u):
    p = u.get("plan", -1)
    return p is not None and p >= 0


def _good_deal(o):
    give = o.get("you_give") or {}
    get = o.get("they_give") or {}
    if give.get("res", 0) > 0:
        return False
    gv = sum(v for k, v in give.items())
    if gv <= 0:
        return False
    return get.get("res", 0) >= 6 * gv


def _diplomacy(api, B):
    for o in list(api.offers_in or []):
        k = o.get("kind")
        oid = o.get("id")
        plain = not (o.get("they_give") or o.get("you_give"))
        if k in ("pact", "alliance", "access") or (plain and k not in ("trade", "supply")):
            _c(api, "accept %s" % oid)
        elif k in ("trade", "supply") and _good_deal(o):
            _c(api, "accept %s" % oid)
        else:
            _c(api, "reject %s" % oid)
    pacts = api.pacts or {}
    last = api.mem.setdefault("pact_t", {})
    for f in (api.met or []):
        if f in pacts:
            continue
        if api.t - last.get(f, -999) < 240:
            continue
        last[f] = api.t
        _c(api, "offer %s pact 240" % f)


def _sell(api, B):
    if api.t % 24 != 0:
        return
    market = api.market or {}
    keep = {"rubber": 5, "rare": 20, "oil": 10, "steel": 40}
    for good, k in keep.items():
        n = int(api.stock.get(good, 0)) - k
        if n < 5:
            continue
        m = market.get(good) or {}
        if (m.get("sell_price") or 0) < 4:
            continue
        _c(api, "sell %s %d" % (good, n))


def _research(api, B):
    if _net(api) < 4:
        return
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
            if api.stock.get("res", 0) < need + 300:
                break
            if _c(api, "research " + d):
                disc_running = True
            break
    max_up = 1 if disc_running else 2
    if len(up_running) >= max_up:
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


def _shrink(api, B):
    net = _net(api)
    if net >= NET_WANT:
        return
    need = (NET_WANT - net) * 1.3
    cap = _home(api)
    per = {}
    for u in api.units:
        if u.get("dom", 0) == 0:
            per[u["prov"]] = per.get(u["prov"], 0) + 1
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] == "rec":
            continue
        if u.get("fighting") or _planned(u) or u.get("path"):
            continue
        if u.get("state") in ("assault", "defending", "routing", "pinned"):
            continue
        p = u["prov"]
        rank = 0 if p not in B else 1
        cands.append((rank, u.get("str", 0), u["id"], u["type"], p))
    cands.sort()
    saved = 0.0
    ids = []
    for rank, s, uid, t, p in cands:
        if saved >= need or len(ids) >= 80:
            break
        floor = FLOOR_BORDER if p in B else FLOOR_IN
        if p == cap:
            floor = max(floor, FLOOR_IN + 2)
        if per.get(p, 0) <= floor:
            continue
        per[p] = per.get(p, 0) - 1
        saved += UPKEEP.get(t, 0.1)
        ids.append(uid)
    for ch in _chunks(ids):
        _c(api, "disband " + ch)
    if ids:
        api.count("disbanded", len(ids))


def _recruit(api, B):
    if _net(api) < 4 or api.stock.get("res", 0) < 200:
        return
    home = _home(api)
    if home is None:
        return
    costs = api.unit_costs or {}
    c = costs.get("mil")
    if not c:
        return
    short = 0
    for p in B:
        n = sum(1 for u in api.units if u.get("dom", 0) == 0 and u["prov"] == p)
        short += max(0, FLOOR_BORDER - n)
    made = 0
    mp = api.mp
    res = api.stock.get("res", 0)
    while made < min(3, short):
        if res - c.get("res", 0) < RES_FLOOR or mp < c.get("mp", 0):
            break
        if not _c(api, "recruit mil P%d" % home):
            break
        res -= c.get("res", 0)
        mp -= c.get("mp", 0)
        made += 1


def _economy(api, B):
    if api.t < 24 or _net(api) < 5:
        return
    res = api.stock.get("res", 0)
    rows = (api.economy or {}).get("provs") or []
    best = None
    for pr in rows:
        pid = pr.get("prov")
        pv = api.provs.get(pid) or {}
        if pid is None or pv.get("owner") != "me" or not pv.get("supplied"):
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
    if res < RICH:
        return
    for pr in rows:
        pid = pr.get("prov")
        pv = api.provs.get(pid) or {}
        if pid is None or pv.get("owner") != "me" or not pv.get("supplied"):
            continue
        if (pr.get("infra", 0) or 0) >= 3 or not pr.get("can_infra"):
            continue
        c = (pr.get("infra_cost") or {}).get("res", 999)
        if res - c >= RICH:
            _c(api, "build P%d" % pid)
            return


def _depots(api, B):
    if api.t < 48 or _net(api) < 4 or api.stock.get("res", 0) < 600:
        return
    have = set()
    for k in (api.depots or {}).keys():
        try:
            have.add(int(k))
        except Exception:
            pass
    if len(have) >= 3:
        return
    dist = api.city_dist or {}
    for c in (api.cities or []):
        if c in have:
            continue
        pr = api.provs.get(c) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        d = dist.get(c)
        if d is not None and d <= 2:
            continue
        if _c(api, "depot P%d" % c):
            return


def _policy(api, B):
    ppl = api.people or {}
    pol = ppl.get("policies") or {}
    can = ppl.get("can_choose") or {}
    if pol.get("health") != "public" and "public" in (can.get("health") or []):
        _c(api, "policy health public")


def _manage(api, B):
    cap = _home(api)
    if cap is None:
        return
    fill = {}
    for u in api.units:
        if u.get("dom", 0) == 0 and u["prov"] in B:
            fill[u["prov"]] = fill.get(u["prov"], 0) + 1
    land_free = bool(api.neutral_border) and _net(api) >= 5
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


def _attack(api, B):
    if _net(api) < 0:
        return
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
        if len(us) < 4:
            continue
        S = sum(u["str"] for u in us)
        best = None
        for nb in pr.get("nbrs", []):
            e = api.enemy.get(nb)
            if not e:
                continue
            owners = api.owner_name or {}
            f = owners.get(nb)
            if f is not None and f in (api.pacts or {}):
                continue
            E = max(e.get("str", 0), 1)
            fort = float((api.provs.get(nb) or {}).get("fort", 0) or 0)
            if S < (4.0 + fort) * E:
                continue
            if best is None or S / E > best[0]:
                best = (S / E, nb)
        if best is None or str(best[1]) in prep:
            continue
        if _c(api, "prepare %s P%d" % (_ids([u["id"] for u in us]), best[1])):
            prep[str(best[1])] = api.t


def _refit(api, B):
    if _net(api) < 10 or api.stock.get("res", 0) < 500:
        return
    if api.t - api.mem.get("refit_t", -999) < 48 or not api.old_units:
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
        if u.get("state") != "ready" or u.get("str", 0) < 60:
            continue
        c = rc.get(u["type"])
        if not c or st.get("res", 0) - c.get("res", 0) < 300:
            continue
        if any(st.get(k, 0) < c.get(k, 0) for k in ("steel", "oil", "rare")):
            continue
        st["res"] = st.get("res", 0) - c.get("res", 0)
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - c.get(k, 0)
        ids.append(u["id"])
    for ch in _chunks(ids):
        _c(api, "refit " + ch)


def tick(api):
    try:
        B = _border(api)
    except Exception:
        B = set()
    for f in (_diplomacy, _sell, _shrink, _research, _recruit, _economy, _depots,
              _policy, _manage, _attack, _refit):
        try:
            f(api, B)
        except Exception:
            api.count("policy_exception", 1)
```
