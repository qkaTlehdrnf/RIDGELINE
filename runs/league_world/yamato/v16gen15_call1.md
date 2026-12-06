The current file overbuilds and overextends: 955 units against 6 provinces, upkeep above income, and an empty treasury. The rewrite caps the army by province count, disbands interior units whenever net income goes negative, recruits only with a positive surplus, drops sea and expand orders, and puts research behind a reserve.

```python
UPKEEP = {"inf": 0.09, "mil": 0.03, "mtn": 0.105, "mot": 0.135, "arm": 0.18,
          "art": 0.135, "eng": 0.09, "rec": 0.045, "cav": 0.084, "grn": 0.114,
          "atg": 0.075, "mec": 0.15, "hvt": 0.27, "rkt": 0.165, "shp": 0.3}

# recruit mix in the ancient/medieval ages (what can_raise allows)
MIX = {"inf": 0.50, "mil": 0.20, "cav": 0.20, "art": 0.10}

TREE = ["irrigation", "roads", "iron_working", "masonry", "horse_riding",
        "siege_engines", "galleys", "stirrup", "pikes_crossbows", "trebuchet",
        "crop_rotation", "banking", "sailing", "hillmen", "castles", "gunpowder",
        "matchlock", "navigation", "steam_power", "railways", "sanitation",
        "vaccination", "public_schooling", "rifling", "steel_guns", "fertiliser"]

UPG = ["farming", "conscription", "mining", "logistics", "medicine", "discipline"]

RES_FLOOR = 150       # never spend the last of the purse
RESEARCH_RESERVE = 200
NET_FLOOR = 8         # recruit only while the daily net stays above this
ARMY_PER_PROV = 6     # target army: 24 + this per province held
ARMY_BASE = 24
ARMY_MAX = 300


def _net(api):
    b = api.budget or {}
    n = b.get("net")
    if n is None:
        n = api.income or 0
    return float(n)


def _owned_ids(api):
    return [p for p, pr in api.provs.items() if pr.get("owner") == "me"]


def _owned(api):
    return len(_owned_ids(api))


def _ids(lst):
    return ",".join(str(i) for i in lst)


def _chunks(lst, n=50):
    return [_ids(lst[i:i + n]) for i in range(0, len(lst), n)]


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


def _border(api):
    out = set()
    for p in _owned_ids(api):
        pr = api.provs.get(p, {})
        for nb in pr.get("nbrs", []):
            q = api.provs.get(nb) or {}
            if q.get("owner") == "enemy" or nb in api.enemy:
                out.add(p)
                break
    return out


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
    feats = [math.log((S + 1.0) / (E + 1.0)), _terr_dfn(nbp.get("terrain", "")),
             float(nbp.get("fort", 0) or 0), 1.0 if nbp.get("city") else 0.0,
             bonus, rdy, heavy, 1.0]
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
                st = api.stock or {}
                can = all(st.get(kk, 0) >= v for kk, v in (o.get("you_give") or {}).items())
                ok = give <= get and can
                api.cmd(("accept %s" if ok else "reject %s") % o["id"])
            elif k == "supply":
                # a standing delivery is only worth it if it is paid in strategic goods we can spare
                if api.t - sup_ban.get(f, -999) < 240:
                    api.cmd("reject %s" % o["id"])
                    continue
                gv = o.get("they_give") or {}
                pay = o.get("you_give") or {}
                strat = sum(v for kk, v in gv.items() if kk != "res")
                only_res = sum(pay.values()) == pay.get("res", 0)
                ok = strat > 0 and only_res and pay.get("res", 0) <= 2 * strat \
                    and (api.stock or {}).get("res", 0) >= 300
                api.cmd(("accept %s" if ok else "reject %s") % o["id"])
        except Exception:
            pass
    # propose peace to neighbours we can actually see
    pacts = api.pacts or {}
    last = api.mem.setdefault("pact_offer", {})
    owners = api.owner_name or {}
    nb_owner = set()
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
        last[f] = api.t
        api.cmd("offer %s pact 240" % f)


def _research(api, B):
    # one project at a time, and only out of a real surplus
    running = [r[0] for r in (api.research or [])]
    if len(running) >= 1:
        return
    if _net(api) < 2:
        return
    tree = api.tree or {}
    res = (api.stock or {}).get("res", 0)
    for d in TREE:
        t = tree.get(d)
        if not t or t.get("status") != "open":
            continue
        need = t.get("res_now")
        if need is None:
            need = (t.get("cost") or {}).get("res", 0)
        if res < need + RESEARCH_RESERVE:
            return
        if api.cmd("research " + d).startswith("ok"):
            return
    tech = api.tech or {}
    for line in UPG:
        t = tech.get(line)
        if not t or t.get("status") != "open":
            continue
        c = t.get("cost")
        if not c:
            continue
        if res - c.get("res", 0) < RESEARCH_RESERVE:
            continue
        if not all((api.stock or {}).get(k, 0) >= v for k, v in c.items() if k != "res"):
            continue
        if api.cmd("research " + line).startswith("ok"):
            return


def _disband(api, B):
    # upkeep above income is the failure mode of war 15: release interior units until net is positive
    if api.t - api.mem.get("dis_t", -999) < 12:
        return
    net = _net(api)
    res = (api.stock or {}).get("res", 0)
    if net >= 0 and res >= 150:
        return
    deficit = max(0.0, -net)
    want = int(deficit / 0.09) + 5 + int(max(0, 150 - res) / 10)
    want = min(150, want)
    if want <= 0:
        return
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0:
            continue
        if u.get("path") or _planned(u) or u.get("fighting"):
            continue
        if u.get("state") != "ready":
            continue
        if u.get("explore") or u.get("expand"):
            continue
        if u["prov"] in B:
            continue            # border garrisons stay
        cands.append((u.get("str", 0), u["id"]))
    if len(cands) < 10 and net < -30 and B:
        # desperate: thin out border provinces above 4 units
        fill = {}
        for u in api.units:
            if u.get("dom", 0) == 0 and u["prov"] in B:
                fill[u["prov"]] = fill.get(u["prov"], 0) + 1
        for u in api.units:
            if u.get("dom", 0) != 0 or u.get("path") or _planned(u) or u.get("fighting"):
                continue
            if u.get("state") != "ready" or u["prov"] not in B:
                continue
            if fill.get(u["prov"], 0) > 4:
                fill[u["prov"]] -= 1
                cands.append((u.get("str", 0), u["id"]))
    if not cands:
        return
    cands.sort()
    ids = [i for _, i in cands[:want]]
    api.mem["dis_t"] = api.t
    for ch in _chunks(ids):
        api.cmd("disband " + ch)
    api.count("disbanded", len(ids))


def _recruit(api, B):
    if api.t - api.mem.get("rec_t", -999) < 12:
        return
    costs = api.unit_costs or {}
    if not costs:
        return
    net = _net(api)
    res = (api.stock or {}).get("res", 0)
    if net < NET_FLOOR or res < 250:
        return
    target = min(ARMY_MAX, ARMY_BASE + ARMY_PER_PROV * _owned(api))
    if len(api.units) >= target:
        return
    can = set(api.can_raise or [])
    mix = dict((t, w) for t, w in MIX.items() if t in can)
    if not mix:
        return
    count = {}
    for u in api.units:
        count[u["type"]] = count.get(u["type"], 0) + 1
    total = len(api.units) + 1
    mp = api.mp or 0
    made = 0
    while made < 2:
        best = None
        for t, share in mix.items():
            c = costs.get(t)
            if not c:
                continue
            if res - c.get("res", 0) < RES_FLOOR or mp < c.get("mp", 0):
                continue
            if net - UPKEEP.get(t, 0.1) < NET_FLOOR:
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
        net -= UPKEEP.get(t, 0.1)
        count[t] = count.get(t, 0) + 1
        total += 1
        made += 1
    if made:
        api.mem["rec_t"] = api.t
        api.count("recruited", made)


def _scouts(api, B):
    if "rec" not in (api.can_raise or []):
        return
    if any(u["type"] == "rec" for u in api.units):
        return
    if api.t - api.mem.get("scout_t", -999) < 96:
        return
    c = (api.unit_costs or {}).get("rec") or {}
    if (api.stock or {}).get("res", 0) - c.get("res", 0) < 300:
        return
    api.mem["scout_t"] = api.t
    api.cmd("recruit rec P%d" % api.capital)


def _manage(api, B):
    # one scout explores; every other unit on the border stands in the front order
    rec_ids = [u["id"] for u in api.units if u["type"] == "rec" and not u.get("explore")]
    if rec_ids:
        api.cmd("explore " + _ids(rec_ids[:1]))
    ids = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] == "rec":
            continue
        if u.get("path") or _planned(u) or u.get("front") or u.get("expand") or u.get("explore"):
            continue
        if u["prov"] not in B:
            continue
        if u.get("state") in ("routing", "moving", "assault"):
            continue
        ids.append(u["id"])
    for ch in _chunks(ids):
        api.cmd("front " + ch)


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
            if E and S < 2.0 * E:
                api.cmd("hold " + ids)
            else:
                api.cmd("move %s P%d" % (ids, tgt))
            prep.pop(str(tgt), None)

    occ = {}
    for u in api.units:
        if u.get("path") or _planned(u) or u.get("dom", 0) != 0:
            continue
        if u["prov"] not in B or u["str"] < 45:
            continue
        if u.get("state") in ("routing", "shaken", "moving", "digging"):
            continue
        occ.setdefault(u["prov"], []).append(u)

    for pid, us in occ.items():
        if len(us) < 3 or any(u.get("dry") for u in us):
            continue
        S = sum(u["str"] for u in us)
        if S < 150:
            continue
        if sum(u.get("rdy", 50) for u in us) / float(len(us)) < 50:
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
            if S < (2.5 + fort) * E:
                continue
            p = _take_prob(api, S, E, nb, us)
            if p is None:
                p = 1.0
            if p < 0.6:
                continue
            if best is None or p > best[0]:
                best = (p, nb)
        if best is None or str(best[1]) in prep:
            continue
        api.cmd("prepare %s P%d" % (_ids([u["id"] for u in us]), best[1]))
        prep[str(best[1])] = api.t
        api.count("prepared", 1)


def tick(api):
    try:
        B = _border(api)
    except Exception:
        B = set()
    for f in (_diplomacy, _disband, _recruit, _research, _scouts, _manage, _attack):
        try:
            f(api, B)
        except Exception:
            pass
```