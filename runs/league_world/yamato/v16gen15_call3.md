**Reasoning:** The record shows a faction stuck at 7 provinces, with zero strategic income (no deposits in its land), units cut off and surrendering, and research stalled in the ancient age. The current file runs only one research slot and recruits heavily. Net income now is positive (+31/day), so the main fixes are:

- Run both research slots, starting with cheap, mostly seeped discoveries (iron_working, roads, irrigation, horse_riding, masonry).
- Keep the army proportional to owned provinces and stop recruiting when net income is thin.
- Pull unsupplied units home and avoid attacks on pact partners, which the engine refuses.
- Develop and build the provinces that carry deposits first, to restore steel/oil/coal flow.
- Limit expansion to healthy units so they are not spread thin.

```python
UPKEEP = {"inf": 0.09, "mil": 0.03, "mtn": 0.105, "mot": 0.135, "arm": 0.18,
          "art": 0.135, "eng": 0.09, "rec": 0.045, "cav": 0.084, "grn": 0.114,
          "atg": 0.075, "mec": 0.15, "hvt": 0.27, "rkt": 0.165, "shp": 0.3}

MIX = {"inf": 0.45, "mil": 0.20, "cav": 0.20, "art": 0.15}

TREE = ["iron_working", "roads", "irrigation", "horse_riding", "masonry",
        "siege_engines", "galleys", "crop_rotation", "stirrup", "pikes_crossbows",
        "trebuchet", "banking", "hillmen", "sailing", "castles", "gunpowder",
        "matchlock", "navigation", "steam_power", "railways", "sanitation",
        "vaccination", "public_schooling", "rifling", "steel_guns", "fertiliser"]

UPG = ["farming", "conscription", "mining", "logistics", "medicine", "discipline"]

RES_FLOOR = 150
RESEARCH_RESERVE = 150
NET_FLOOR = 5
ARMY_BASE = 10
ARMY_PER_PROV = 3
ARMY_MAX = 80
DEP_KEYS = ("steel", "oil", "rare", "coal", "rubber")


def _net(api):
    b = api.budget or {}
    n = b.get("net")
    if n is None:
        n = api.income or 0
    return float(n)


def _res(api):
    return float((api.stock or {}).get("res", 0) or 0)


def _afford(api, cost, floor=0):
    st = api.stock or {}
    for k, v in (cost or {}).items():
        if not v:
            continue
        if k == "res":
            if st.get("res", 0) - v < floor:
                return False
        elif st.get(k, 0) < v:
            return False
    return True


def _owned_ids(api):
    return [p for p, pr in api.provs.items() if pr.get("owner") == "me"]


def _ids(lst):
    return ",".join(str(i) for i in lst)


def _chunks(lst, n=40):
    return [_ids(lst[i:i + n]) for i in range(0, len(lst), n)]


def _own_ground(u):
    return u.get("dom", 0) == 0 and not u.get("at_sea")


def _planned(u):
    p = u.get("plan", -1)
    return p is not None and p >= 0


def _terr_dfn(t):
    t = str(t)
    if "mount" in t:
        return 2.0
    if "hill" in t:
        return 1.5
    if "forest" in t:
        return 1.25
    return 1.0


def _border(api):
    out = set()
    for p in _owned_ids(api):
        pr = api.provs.get(p, {})
        for nb in pr.get("nbrs", []):
            q = api.provs.get(nb) or {}
            if q.get("owner") == "enemy" or nb in (api.enemy or {}):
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
    for o in list(api.offers_in or []):
        try:
            k = o.get("kind")
            if k in ("pact", "alliance"):
                api.cmd("accept %s" % o["id"])
            elif k == "trade":
                give = sum((o.get("you_give") or {}).values())
                get = sum((o.get("they_give") or {}).values())
                ok = give <= get and _afford(api, o.get("you_give"))
                api.cmd(("accept %s" if ok else "reject %s") % o["id"])
            elif k == "supply":
                api.cmd("reject %s" % o["id"])
        except Exception:
            pass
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


def _economy(api, B):
    if api.t - api.mem.get("eco_t", -999) < 12:
        return
    api.mem["eco_t"] = api.t
    if _net(api) < 2:
        return
    rows = list((api.economy or {}).get("provs") or [])

    def dep(p):
        pr = api.provs.get(p, {})
        return sum((pr.get(k, 0) or 0) for k in DEP_KEYS)

    # Deposit-bearing provinces first: they are the only source of steel, oil, rare, coal, rubber.
    rows.sort(key=lambda r: -dep(r.get("prov")))
    n = 0
    for r in rows:
        if n >= 3:
            break
        if not r.get("can_dev"):
            continue
        if r.get("dev", 0) + 1 > r.get("room", 0):
            continue
        if not _afford(api, r.get("dev_cost"), RES_FLOOR):
            continue
        if api.cmd("develop P%d" % r["prov"]).startswith("ok"):
            n += 1
    for r in rows:
        if n >= 4:
            break
        if not r.get("can_infra") or r.get("infra", 0) >= 2:
            continue
        if not _afford(api, r.get("infra_cost"), RES_FLOOR):
            continue
        if api.cmd("build P%d" % r["prov"]).startswith("ok"):
            n += 1


def _disband(api, B):
    if api.t - api.mem.get("dis_t", -999) < 12:
        return
    net = _net(api)
    res = _res(api)
    if net >= 0 and res >= 150:
        return
    want = min(30, int(max(0.0, -net) / 0.09) + 2)
    if want <= 0:
        return
    cands = []
    for u in api.units:
        if not _own_ground(u) or u["type"] == "rec":
            continue
        if u.get("path") or _planned(u) or u.get("fighting"):
            continue
        if u.get("state") != "ready":
            continue
        if u.get("explore") or u.get("garrison") or u.get("expand"):
            continue
        front = 1 if (u.get("front") or u["prov"] in B) else 0
        cands.append((front, u.get("str", 0), u["id"]))
    if not cands:
        return
    cands.sort()
    ids = [i for _, _, i in cands[:want]]
    if not ids:
        return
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
    res = _res(api)
    if net < NET_FLOOR or res < 300:
        return
    target = min(ARMY_MAX, ARMY_BASE + ARMY_PER_PROV * len(_owned_ids(api)))
    if len(api.units) >= target:
        return
    can = set(api.can_raise or [])
    mix = {t: w for t, w in MIX.items() if t in can}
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
            cost = {"res": c.get("res", 0), "steel": c.get("steel", 0),
                    "oil": c.get("oil", 0), "rare": c.get("rare", 0)}
            if not _afford(api, cost, RES_FLOOR):
                continue
            if mp < c.get("mp", 0):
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
        mp -= c.get("mp", 0)
        net -= UPKEEP.get(t, 0.1)
        count[t] = count.get(t, 0) + 1
        total += 1
        made += 1
    if made:
        api.mem["rec_t"] = api.t
        api.count("recruited", made)


def _research(api, B):
    tree = api.tree or {}
    tech = api.tech or {}
    # Two slots: keep both busy with discoveries and upgrades.
    for _ in range(2 - len(api.research or [])):
        if _net(api) < 1:
            return
        started = False
        for d in TREE:
            t = tree.get(d)
            if not t or t.get("status") != "open":
                continue
            need = t.get("res_now")
            if need is None:
                need = (t.get("cost") or {}).get("res", 0)
            if _res(api) < (need or 0) + RESEARCH_RESERVE:
                break
            if api.cmd("research " + d).startswith("ok"):
                started = True
                break
        if started:
            continue
        for line in UPG:
            t = tech.get(line)
            if not t or t.get("status") != "open":
                continue
            c = t.get("cost")
            if not c:
                continue
            if not _afford(api, c, RESEARCH_RESERVE):
                continue
            if api.cmd("research " + line).startswith("ok"):
                started = True
                break
        if not started:
            return


def _manage(api, B):
    rec_ids = [u["id"] for u in api.units if u["type"] == "rec" and not u.get("explore")]
    if rec_ids:
        api.cmd("explore " + _ids(rec_ids[:1]))

    # Pull units out of cut-off provinces back to the capital's supply.
    home = []
    for u in api.units:
        if not _own_ground(u) or u["type"] == "rec":
            continue
        if u.get("path") or u.get("fighting") or _planned(u):
            continue
        if u.get("state") in ("routing", "moving", "assault"):
            continue
        pr = api.provs.get(u["prov"]) or {}
        if pr.get("owner") == "me" and pr.get("supplied") is False and u["prov"] != api.capital:
            home.append(u["id"])
    for ch in _chunks(home[:60]):
        api.cmd("move %s P%d" % (ch, api.capital))

    ids = []
    for u in api.units:
        if not _own_ground(u) or u["type"] == "rec":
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

    if api.neutral_border:
        busy = sum(1 for u in api.units if u.get("expand"))
        if busy < 6:
            pool = []
            for u in api.units:
                if not _own_ground(u) or u["type"] == "rec":
                    continue
                if u.get("path") or _planned(u) or u.get("fighting") or u.get("front"):
                    continue
                if u.get("expand") or u.get("explore") or u.get("garrison"):
                    continue
                if u.get("state") != "ready" or u.get("str", 0) < 60:
                    continue
                if u["prov"] in B:
                    continue
                pool.append(u["id"])
            if pool:
                api.cmd("expand " + _ids(pool[:3]))


def _attack(api, B):
    prep = api.mem.setdefault("prep", {})
    pacts = api.pacts or {}
    owners = api.owner_name or {}
    by_t = {}
    for u in api.units:
        if _planned(u) and not u.get("path"):
            by_t.setdefault(u["plan"], []).append(u)
    for tgt, us in by_t.items():
        ids = _ids([u["id"] for u in us])
        if not ids:
            continue
        t0 = prep.get(str(tgt), api.t)
        b = max(u.get("bonus", 0) for u in us)
        if b > 1:
            b /= 100.0
        S = sum(u.get("str", 0) for u in us)
        E = (api.enemy.get(tgt) or {}).get("str", 0)
        if b >= 0.3 or api.t - t0 >= 12:
            if E and S < 2.5 * E:
                api.cmd("hold " + ids)
            else:
                api.cmd("move %s P%d" % (ids, tgt))
            prep.pop(str(tgt), None)

    occ = {}
    for u in api.units:
        if u.get("path") or _planned(u) or not _own_ground(u):
            continue
        if u["prov"] not in B or u.get("str", 0) < 60:
            continue
        if u.get("state") in ("routing", "shaken", "moving", "digging"):
            continue
        occ.setdefault(u["prov"], []).append(u)

    for pid, us in occ.items():
        if len(us) < 3 or any(u.get("dry") for u in us):
            continue
        S = sum(u.get("str", 0) for u in us)
        if S < 150:
            continue
        if sum(u.get("rdy", 50) for u in us) / float(len(us)) < 60:
            continue
        pr = api.provs.get(pid, {})
        if (pr.get("stock", 0) or 0) < 40:
            continue
        best = None
        for nb in pr.get("nbrs", []):
            # Pact partners cannot be prepared against; skip them.
            if owners.get(nb) in pacts:
                continue
            e = (api.enemy or {}).get(nb)
            if not e:
                continue
            E = max(e.get("str", 0), 1)
            nbp = api.provs.get(nb, {})
            fort = float(nbp.get("fort", 0) or 0)
            if S < (3.0 + fort) * E:
                continue
            p = _take_prob(api, S, E, nb, us)
            if p is None:
                p = 1.0
            if p < 0.7:
                continue
            if best is None or p > best[0]:
                best = (p, nb)
        if best is None or str(best[1]) in prep:
            continue
        ids = _ids([u["id"] for u in us])
        if not ids:
            continue
        api.cmd("prepare %s P%d" % (ids, best[1]))
        prep[str(best[1])] = api.t
        api.count("prepared", 1)


def tick(api):
    try:
        B = _border(api)
    except Exception:
        B = set()
    for f in (_diplomacy, _economy, _disband, _recruit, _research, _manage, _attack):
        try:
            f(api, B)
        except Exception:
            pass
```