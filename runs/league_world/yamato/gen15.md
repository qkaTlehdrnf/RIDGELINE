**Review of war 15:** We finished 15th of 31 with 11 provinces. We started with 6 provinces and 1,076 units, so upkeep ran income negative (-44/day at day 5). Disbanding was capped at 12 units per 48 hours, which was far too slow to fix that. Research stalled until about year 971 and the purse ended with 1.38M res unspent. Steel was the real bottleneck: we held 314 steel, while units needing steel could not be raised.

**Changes:**
- **Faster early disband:** start when upkeep share exceeds 0.85, check every 12 h, and release up to 60 units per pass.
- **Tighter army:** army cap of 80 + 30 per province, and recruit only while upkeep share stays under 0.6.
- **Use the hoard:** when res exceeds RICH, buy steel and rare on the market, and recruit up to 8 units per tick instead of 3.
- **More parallel building:** allow up to 5 economy works at once instead of 3.

Everything else is kept as it was.

```python
UPKEEP = {"inf": 0.09, "mil": 0.03, "mtn": 0.105, "mot": 0.135, "arm": 0.18,
          "art": 0.135, "eng": 0.09, "rec": 0.045, "cav": 0.084, "grn": 0.114,
          "atg": 0.075, "mec": 0.15, "hvt": 0.27, "rkt": 0.165, "shp": 0.3}

LAND_TYPES = ("inf", "mil", "mtn", "mot", "arm", "art", "eng", "cav", "grn",
              "atg", "mec", "hvt", "rkt")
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

UPG = ["farming", "conscription", "mining", "drilling", "logistics", "medicine",
       "drill", "discipline", "fieldworks", "inf.protection", "inf.weapons",
       "industry", "art.weapons", "atg.weapons", "mot.mobility", "arm.protection",
       "arm.weapons"]

RES_FLOOR = 120
GARRISON = 5          # units kept in each border province; surplus goes to the rear
SEA_PARTY = 6         # units sent per overseas target
MAX_SEA_TARGETS = 3
UPKEEP_MAX = 0.6      # stop recruiting when upkeep would take more than this share of income
DISBAND_AT = 0.85     # start disbanding idle interior units above this share
DISBAND_MAX = 60      # units released per disband pass
ARMY_PER_PROV = 30    # army cap: 80 + this many units per province we hold
RICH = 2000           # above this much res in the bank the army cap is lifted to 500
SUPPLY_BAN = 240      # hours to ignore supply offers from a faction that could not pay


def _terr_dfn(t):
    t = str(t)
    if "mount" in t:
        return 2.0
    if "hill" in t:
        return 1.5
    if "forest" in t:
        return 1.25
    return 1.0


def _planned(u):
    p = u.get("plan", -1)
    return p is not None and p >= 0


def _ids(lst):
    return ",".join(str(i) for i in lst)


def _chunks(lst, n=50):
    out = []
    for i in range(0, len(lst), n):
        out.append(_ids(lst[i:i + n]))
    return out


def _gname(pid):
    # group names must be letters only: map each digit to a letter
    return "g" + "".join("abcdefghij"[int(c)] for c in str(pid))


def _stock(api, q):
    return (api.provs.get(q) or {}).get("stock", 0)


def _owned_ids(api):
    return [p for p, pr in api.provs.items() if pr.get("owner") == "me"]


def _owned(api):
    return len(_owned_ids(api))


def _coastal(api, pid):
    return bool((api.provs.get(pid) or {}).get("coast"))


def _contact(api, pid):
    pr = api.provs.get(pid)
    if not pr:
        return False
    for nb in pr.get("nbrs", []):
        q = api.provs.get(nb)
        if q and q.get("owner") == "enemy":
            return True
        if nb in api.enemy:
            return True
    return False


def _border(api):
    return set(p for p in _owned_ids(api) if _contact(api, p))


def _can_pay(api, what):
    st = api.stock or {}
    return all(st.get(k, 0) >= v for k, v in (what or {}).items())


def _upkeep_ratio(api):
    b = api.budget or {}
    s = b.get("upkeep_share")
    if s is None:
        return 0.0 if (api.income or 0) > 0 else 1.0
    return float(s)


def _take_prob(api, S, E, nb, us):
    m = api.model
    if not m or "w" not in m:
        return None
    n = float(len(us) or 1)
    heavy = sum(1 for u in us if u["type"] in ("art", "eng", "arm")) / n
    rdy = sum(u.get("rdy", 50) for u in us) / n / 100.0
    bonus = max([u.get("bonus", 0) for u in us] + [0])
    if bonus > 1:
        bonus /= 100.0
    nbp = api.provs.get(nb, {})
    feats = [
        math.log((S + 1.0) / (E + 1.0)),
        _terr_dfn(nbp.get("terrain", "")),
        float(nbp.get("fort", 0) or 0),
        1.0 if nbp.get("city") else 0.0,
        bonus,
        rdy,
        heavy,
        1.0,
    ]
    z = m["b"]
    for i, x in enumerate(feats):
        z += m["w"][i] * (x - m["mean"][i]) / m["std"][i]
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _diplomacy(api, B):
    sup_ban = api.mem.setdefault("sup_ban", {})
    for o in list(api.offers_in or []):
        try:
            k = o.get("kind")
            f = o.get("frm")
            if k in ("pact", "alliance"):
                api.cmd("accept %s" % o["id"])
            elif k == "trade":
                give = sum((o.get("you_give") or {}).values())
                get = sum((o.get("they_give") or {}).values())
                ok = give <= get and _can_pay(api, o.get("you_give"))
                api.cmd(("accept %s" if ok else "reject %s") % o["id"])
            elif k == "supply":
                if api.t - sup_ban.get(f, -999) < SUPPLY_BAN:
                    api.cmd("reject %s" % o["id"])
                    continue
                gv = o.get("they_give") or {}
                pay = o.get("you_give") or {}
                strat = sum(v for kk, v in gv.items() if kk != "res")
                res_out = pay.get("res", 0)
                only_res = sum(pay.values()) == res_out
                ok = strat > 0 and only_res and res_out <= 3 * strat and _can_pay(api, pay)
                r = api.cmd(("accept %s" if ok else "reject %s") % o["id"])
                if ok and "pay" in str(r):
                    sup_ban[f] = api.t
        except Exception:
            pass
    pacts = api.pacts or {}
    last = api.mem.setdefault("pact_offer", {})
    nb_owner = set()
    owners = api.owner_name or {}
    for pid in _owned_ids(api):
        for nb in api.provs[pid].get("nbrs", []):
            f = owners.get(nb)
            if f:
                nb_owner.add(f)
    for f in (api.met or []):
        if f in pacts or f not in nb_owner:
            continue
        if api.t - last.get(f, -999) < 240:
            continue
        land = (api.powers or {}).get(f, {}).get("land", 0) or 0
        if land <= _owned(api):
            continue
        last[f] = api.t
        api.cmd("offer %s pact 240" % f)
    if api.stock.get("steel", 0) > 200 and api.stock.get("res", 0) < 150 and api.met:
        if api.t - api.mem.get("trade_t", -999) >= 192:
            cands = [f for f in api.met if f in pacts] or list(api.met)
            api.cmd("offer %s trade 100 steel for 100 res" % cands[0])
            api.mem["trade_t"] = api.t


def _buy(api, B):
    # steel was zero all of war 11: ask met factions with steel deposits to sell some
    if api.t - api.mem.get("buy_t", -999) < 72:
        return
    if api.stock.get("steel", 0) >= 60 or api.stock.get("res", 0) < 150:
        return
    busy = set(o.get("to") for o in (api.offers_out or []))
    for f in (api.met or []):
        if f in busy:
            continue
        dep = ((api.powers or {}).get(f) or {}).get("deposits") or {}
        if (dep.get("steel", 0) or 0) <= 0:
            continue
        api.cmd("offer %s supply 10 steel for 20 res 240" % f)
        api.mem["buy_t"] = api.t
        return


def _market_buy(api, B):
    # war 15 ended with 1.4M res and 314 steel: spend idle res on the open market
    if api.t - api.mem.get("mkt_t", -999) < 24:
        return
    res = api.stock.get("res", 0)
    if res < RICH:
        return
    mk = api.market or {}
    for good, want in (("steel", 150), ("rare", 60)):
        m = mk.get(good) or {}
        have = api.stock.get(good, 0)
        if have >= want:
            continue
        price = m.get("buy_price") or m.get("price") or 12.0
        n = int(min(want - have, (res * 0.25) / max(float(price), 1.0)))
        if n < 10:
            continue
        api.mem["mkt_t"] = api.t
        api.cmd("buy %s %d" % (good, n))
        return


def _research(api, B):
    running = [r[0] for r in (api.research or [])]
    if len(running) >= 2:
        return
    tree = api.tree or {}
    for d in TREE:
        if len(running) >= 2:
            break
        t = tree.get(d)
        if not t or t.get("status") != "open":
            continue
        need = t.get("res_now")
        if need is None:
            need = (t.get("cost") or {}).get("res", 0)
        if api.stock.get("res", 0) < need + RES_FLOOR:
            break
        if api.cmd("research " + d).startswith("ok"):
            running.append(d)
    if len(running) >= 2 or api.income < 6:
        return
    tech = api.tech or {}
    for line in UPG:
        if len(running) >= 2:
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
        if api.cmd("research " + line).startswith("ok"):
            running.append(line)


def _mix(api):
    can = set(api.can_raise or [])
    if "mec" in can or "arm" in can or "hvt" in can:
        base = MIX_LATE
    elif "grn" in can or "mot" in can or "mtn" in can:
        base = MIX_MID
    else:
        base = MIX_EARLY
    return dict((t, w) for t, w in base.items() if t in can)


def _scouts(api, B):
    # a few runners to explore the coasts: overseas land is only known once seen
    if "rec" not in (api.can_raise or []):
        return
    n = sum(1 for u in api.units if u["type"] == "rec")
    if n >= 3 or api.t - api.mem.get("rec_t", -999) < 24:
        return
    c = (api.unit_costs or {}).get("rec") or {}
    if api.stock.get("res", 0) - c.get("res", 0) < RES_FLOOR:
        return
    api.mem["rec_t"] = api.t
    api.cmd("recruit rec P%d" % api.capital)


def _disband(api, B):
    # war 15 started with 1076 units and 6 provinces: upkeep ran the purse negative.
    # release idle interior units in bulk while upkeep takes most of the income.
    if api.t - api.mem.get("dis_t", -999) < 12:
        return
    if _upkeep_ratio(api) < DISBAND_AT:
        return
    if len(api.units) <= 2 * _owned(api) + 20:
        return
    ids = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] == "rec":
            continue
        if u["prov"] in B or u.get("path") or _planned(u):
            continue
        if u.get("expand") or u.get("explore") or u.get("garrison") or u.get("front"):
            continue
        if u.get("state") != "ready" or u.get("fighting"):
            continue
        ids.append(u["id"])
        if len(ids) >= DISBAND_MAX:
            break
    if ids:
        api.mem["dis_t"] = api.t
        for ch in _chunks(ids):
            api.cmd("disband " + ch)
        api.count("disbanded", len(ids))


def _recruit(api, B):
    costs = api.unit_costs or {}
    if not costs or api.income < 4:
        return
    if _upkeep_ratio(api) > UPKEEP_MAX:
        return
    cap = min(500, 80 + ARMY_PER_PROV * _owned(api))
    if api.stock.get("res", 0) > RICH:
        cap = 500                      # idle money is wasted: raise the army ceiling
    if len(api.units) >= cap:
        return
    if B:
        ks = [api.provs[p].get("stock", 0) for p in B if p in api.provs]
        if ks and sum(ks) / float(len(ks)) < 30:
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
    limit = 8 if res > RICH else 3
    made = 0
    while made < limit:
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
        if not api.cmd("recruit %s P%d" % (t, api.capital)).startswith("ok"):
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
    if made:
        api.count("recruited", made)


def _ships(api, B):
    # a small navy holds the sea zones our transports use
    if "shp" not in (api.can_raise or []):
        return
    if api.t - api.mem.get("ship_t", -999) < 48 or api.income < 8:
        return
    if _upkeep_ratio(api) > UPKEEP_MAX:
        return
    have = sum(1 for u in api.units if u.get("dom", 0) == 1)
    want = min(12, 3 + _owned(api) // 2)
    if have >= want:
        return
    c = (api.unit_costs or {}).get("shp") or {}
    if not c:
        return
    if api.stock.get("res", 0) - c.get("res", 0) < RES_FLOOR + 100:
        return
    if api.mp < c.get("mp", 0):
        return
    if any(api.stock.get(k, 0) < c.get(k, 0) for k in ("steel", "oil", "rare")):
        return
    port = None
    if _coastal(api, api.capital):
        port = api.capital
    else:
        for p in _owned_ids(api):
            if _coastal(api, p) and (api.provs[p].get("city") or 0):
                port = p
                break
    if port is None:
        return
    api.mem["ship_t"] = api.t
    if api.cmd("recruit shp P%d" % port).startswith("ok"):
        api.count("ships", 1)


def _sea_expand(api, B):
    # overseas free coast: send party-sized groups by sea (troops cross on their own)
    if not api.transport_speed:
        return
    if api.t - api.mem.get("sea_t", -999) < 24:
        return
    api.mem["sea_t"] = api.t
    sent = api.mem.setdefault("sea_tg", {})
    for pid in list(sent.keys()):
        if api.t - sent[pid] > 120 or (api.provs.get(pid) or {}).get("owner") == "me":
            sent.pop(pid, None)
    if len(sent) >= MAX_SEA_TARGETS:
        return
    busy = sum(1 for u in api.units if u.get("expand") and u.get("dom", 0) == 0)
    if busy >= SEA_PARTY * MAX_SEA_TARGETS:
        return
    pool = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("path") or _planned(u):
            continue
        if u.get("expand") or u.get("explore") or u["type"] not in EXPAND_TYPES:
            continue
        if u.get("str", 0) < 40 or u["prov"] in B:
            continue
        if u.get("state") in ("routing", "moving", "refitting", "digging", "assault"):
            continue
        pool.append(u["id"])
    if len(pool) < SEA_PARTY:
        return
    owners = api.owner_name or {}
    cands = []
    for pid in (api.overseas or {}):
        pr = api.provs.get(pid) or {}
        if pr.get("owner") in ("me", "enemy") or pid in owners or pid in sent:
            continue
        cands.append(((api.overseas or {}).get(pid, 99), pid))
    cands.sort()
    for dist, pid in cands:
        if len(sent) >= MAX_SEA_TARGETS or len(pool) < SEA_PARTY:
            break
        ids = pool[:SEA_PARTY]
        if api.cmd("expand %s P%d" % (_ids(ids), pid)).startswith("ok"):
            pool = pool[SEA_PARTY:]
            sent[pid] = api.t


def _economy(api, B):
    if api.t < 24 or api.income < 6:
        return
    econ = api.economy or {}
    works = econ.get("works") or []
    if len(works) >= 5:              # war 15 idled 1.4M res: allow more parallel works
        return
    res = api.stock.get("res", 0)
    cand = []
    for pr in econ.get("provs") or []:
        pid = pr.get("prov")
        if pid is None or api.provs.get(pid, {}).get("owner") != "me":
            continue
        dev = pr.get("dev", 0) or 0
        if pr.get("can_dev") and dev + 1 <= (pr.get("room", 0) or 0) and dev < 6:
            c = (pr.get("dev_cost") or {}).get("res", 999)
            if res - c >= 200:
                cand.append(((pr.get("yield_now", 0) or 0), "develop", pid))
        if pr.get("can_infra") and pid in B and (pr.get("infra", 0) or 0) < 2:
            c = (pr.get("infra_cost") or {}).get("res", 999)
            if res - c >= 300:
                cand.append((0.5 * (pr.get("yield_now", 0) or 0), "build", pid))
    if not cand:
        return
    cand.sort(reverse=True)
    _, verb, pid = cand[0]
    api.cmd("%s P%d" % (verb, pid))


def _depots(api, B):
    if api.t < 48 or api.t - api.mem.get("dep_t", -999) < 72:
        return
    dep = api.depots or {}
    if len(dep) >= 3 or api.stock.get("res", 0) < 500:
        return
    cap = api.capital
    best = None
    tried = 0
    for pid in sorted(B):
        if pid in dep:
            continue
        pr = api.provs.get(pid, {})
        if not pr.get("supplied", True):
            continue
        tried += 1
        if tried > 8:
            break
        d = len(api.path(cap, pid) or [])
        if d < 3:
            continue
        if best is None or d > best[0]:
            best = (d, pid)
    if best and api.cmd("depot P%d 1" % best[1]).startswith("ok"):
        api.cmd("depot P%d 3" % cap)
        api.mem["dep_t"] = api.t


def _policies(api, B):
    if api.t - api.mem.get("pol_t", -999) < 96:
        return
    ppl = api.people or {}
    pol = ppl.get("policies") or {}
    can = ppl.get("can_choose") or {}
    if pol.get("health") == "none" and "public" in (can.get("health") or []):
        api.mem["pol_t"] = api.t
        api.cmd("policy health public")
        return
    if pol.get("family") == "custom" and "equality" in (can.get("family") or []) \
            and api.income >= 20:
        api.mem["pol_t"] = api.t
        api.cmd("policy family equality")


def _manage(api, B):
    cap = api.capital
    fill = {}
    for u in api.units:
        if u.get("dom", 0) == 0 and u["prov"] in B:
            fill[u["prov"]] = fill.get(u["prov"], 0) + 1
    land_free = bool(api.neutral_border)
    rec_ids, expand_ids, rest_ids = [], [], []
    garrison = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("path") or _planned(u):
            continue
        if u.get("state") in ("routing", "moving", "refitting", "assault", "digging"):
            continue
        if u["type"] == "rec":
            if not u.get("explore"):
                rec_ids.append(u["id"])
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
        can_take = land_free and s >= 30 and u["type"] in EXPAND_TYPES
        if inB and fill.get(p, 0) <= GARRISON:
            continue                   # garrison stays
        if can_take:
            if inB:
                fill[p] = fill.get(p, 0) - 1
            expand_ids.append(u["id"])
            continue
        if inB:
            # surplus at the border goes to the rear, where it can refit
            if p != cap:
                fill[p] = fill.get(p, 0) - 1
                rest_ids.append(u["id"])
            continue
        if not B:
            continue
        open_ = [q for q in B if fill.get(q, 0) < GARRISON]
        if not open_:
            continue
        dest = max(open_, key=lambda q: (100 if _stock(api, q) >= 60 else 0) - fill.get(q, 0))
        fill[dest] = fill.get(dest, 0) + 1
        garrison.setdefault(dest, []).append(u["id"])
    if rec_ids:
        api.cmd("explore " + _ids(rec_ids[:12]))
    for ch in _chunks(rest_ids):
        api.cmd("move %s P%d" % (ch, cap))
    for ch in _chunks(expand_ids):
        api.cmd("expand " + ch)
    for dest, lst in garrison.items():
        for ch in _chunks(lst):
            api.cmd("move %s P%d" % (ch, dest))


def _attack(api, B):
    prep = api.mem.setdefault("prep", {})
    by_t = {}
    for u in api.units:
        if _planned(u) and not u.get("path"):
            by_t.setdefault(u["plan"], []).append(u)
    for tgt, us in by_t.items():
        ids = _ids([u["id"] for u in us])
        t0 = prep.get(str(tgt), api.t)
        b = max(u.get("bonus", 0) for u in us)
        if b > 1:
            b /= 100.0
        S = sum(u["str"] for u in us)
        E = (api.enemy.get(tgt) or {}).get("str", 0)
        if b >= 0.3 or api.t - t0 >= 12:
            if E and S < 1.6 * E:
                api.cmd("hold " + ids)
            else:
                api.cmd("move %s P%d" % (ids, tgt))
            prep.pop(str(tgt), None)

    occ = {}
    for u in api.units:
        if u.get("path") or _planned(u) or u.get("dom", 0) != 0:
            continue
        if u["prov"] not in B:
            continue
        if u["str"] < 45 or u.get("state") in ("routing", "shaken", "moving", "digging"):
            continue
        occ.setdefault(u["prov"], []).append(u)

    for pid, us in occ.items():
        if len(us) < 3 or any(u.get("dry") for u in us):
            continue
        S = sum(u["str"] for u in us)
        if S < 150:
            continue
        if sum(u.get("rdy", 50) for u in us) / float(len(us)) < 45:
            continue
        pr = api.provs.get(pid, {})
        if pr.get("stock", 0) < 40:
            continue
        best = None
        for nb in pr.get("nbrs", []):
            e = api.enemy.get(nb)
            if not e:
                continue
            E = max(e.get("str", 0), 1)
            nbp = api.provs.get(nb, {})
            fort = float(nbp.get("fort", 0) or 0)
            if fort >= 2 and S < 2.5 * E:
                continue
            if S < (1.6 + fort) * E:
                continue
            p = _take_prob(api, S, E, nb, us)
            if p is None:
                p = 1.0
            if p < 0.4:
                continue
            if best is None or p > best[0]:
                best = (p, nb)
        if best is None or str(best[1]) in prep:
            continue
        api.cmd("prepare %s P%d" % (_ids([u["id"] for u in us]), best[1]))
        prep[str(best[1])] = api.t
        api.count("prepared", 1)


def _fortify(api, B):
    # while free land is reachable the surplus marches out instead of digging in
    if api.neutral_border:
        return
    ids = []
    for u in api.units:
        if u["prov"] not in B or u.get("path") or _planned(u):
            continue
        if u.get("state") != "ready" or u.get("fighting"):
            continue
        if u.get("str", 0) < 60 or u.get("fort_lv") or u.get("f_set"):
            continue
        ids.append(u["id"])
        if len(ids) >= 20:
            break
    if ids:
        api.cmd("fortify " + _ids(ids))


def _groups(api, B):
    if api.t - api.mem.get("grp_t", -999) < 48:
        return
    api.mem["grp_t"] = api.t
    gn = api.mem.setdefault("gn", {})
    byp = {}
    for u in api.units:
        if u["prov"] in B and not u.get("path") and u.get("state") not in ("moving", "routing"):
            byp.setdefault(u["prov"], []).append(u)
    for pid, us in byp.items():
        if len(us) < 3:
            continue
        name = _gname(pid)
        members = gn.setdefault(name, [])
        new = [u["id"] for u in us if u["id"] not in members]
        if not new:
            continue
        if members:
            if not api.cmd("group %s + %s" % (name, _ids(new))).startswith("ok"):
                api.cmd("group %s %s" % (name, _ids(new)))
        else:
            api.cmd("group %s %s" % (name, _ids(new)))
        members.extend(new)


def _refit(api, B):
    if api.t - api.mem.get("refit_t", -999) < 96:
        return
    if not api.old_units:
        return
    api.mem["refit_t"] = api.t
    rc = api.refit_cost or {}
    st = dict(api.stock)
    ids = []
    for u in api.units:
        if len(ids) >= 40:
            break
        if not u.get("old") or u.get("path") or _planned(u):
            continue
        if u["prov"] in B or u.get("state") != "ready" or u.get("str", 0) < 60:
            continue
        c = rc.get(u["type"])
        if not c:
            continue
        if st.get("res", 0) - c.get("res", 0) < 400:
            continue
        if any(st.get(k, 0) < c.get(k, 0) for k in ("steel", "oil", "rare")):
            continue
        st["res"] = st.get("res", 0) - c.get("res", 0)
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - c.get(k, 0)
        ids.append(u["id"])
    for ch in _chunks(ids):
        api.cmd("refit " + ch)


def tick(api):
    try:
        B = _border(api)
    except Exception:
        B = set()
    for f in (_diplomacy, _buy, _market_buy, _research, _scouts, _disband, _recruit,
              _ships, _economy, _depots, _policies, _sea_expand, _manage, _attack,
              _fortify, _groups, _refit):
        try:
            f(api, B)
        except Exception:
            pass
```

```feedback
Upkeep on a large starting army was the main failure: disband accepted only 12 units per 48 hours, so an army of over a thousand bled the purse for years. A bulk disband call, or a 'disband all idle interior' option, would help. Market buying works only through api.cmd; a documented api.market_buy would be clearer. The 'expand selector matches nothing' refusal (41 times) was not explained; an error hint would help. Research stayed blocked by steel and res for long stretches; a budget preview of when a discovery becomes affordable would help.
```

REVIEW: standard