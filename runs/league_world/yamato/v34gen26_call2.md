Yamato is down to one province (P1608), one depot and 2 units, with 1014 res at +14 a day. Its neighbours are pact partners, and the haedong pact ends at t9714, so keeping pacts alive is the main defence. This file stops all offence and disbanding, renews dated pacts in their last 96 hours, accepts pacts and road access, and keeps a small garrison (up to 6 units) that digs in where it stands. It moves only weak units back home, saves res for castles and other defensive discoveries, and develops the home province when the purse allows.

```python
UPKEEP = {"inf": 0.09, "mil": 0.03, "eng": 0.09}
MIX = {"inf": 0.5, "mil": 0.3, "eng": 0.2}
TARGET = 6
RES_FLOOR = 150
UPG = ["fieldworks", "inf.protection", "discipline", "medicine", "drill", "conscription", "farming"]
RESEARCH = ["castles", "crop_rotation", "pikes_crossbows", "banking", "gunpowder"]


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


def _owned(api):
    return [p for p, pr in api.provs.items() if pr.get("owner") == "me"]


def _home(api):
    cap = api.capital
    if cap is not None and (api.provs.get(cap) or {}).get("owner") == "me":
        return cap
    cities = [c for c in (api.cities or []) if (api.provs.get(c) or {}).get("owner") == "me"]
    if not cities:
        return None
    return max(cities, key=lambda c: (api.provs.get(c) or {}).get("people", 0) or 0)


def _planned(u):
    p = u.get("plan", -1)
    return p is not None and p >= 0


def _diplomacy(api):
    for o in list(api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance") or "access" in str(o):
            _c(api, "accept %s" % o["id"])
        else:
            _c(api, "reject %s" % o["id"])
    pacts = api.pacts or {}
    renew = api.mem.setdefault("renew_t", {})
    new = api.mem.setdefault("new_t", {})
    acc = api.mem.setdefault("acc_t", {})
    # renew a dated pact in its last 96 hours
    for f, p in pacts.items():
        ends = (p or {}).get("ends")
        if ends is None or ends - api.t > 96:
            continue
        if api.t - renew.get(f, -999) < 24:
            continue
        renew[f] = api.t
        _c(api, "offer %s pact 240" % f)
    owners = api.owner_name or {}
    nb_f = set()
    for pid in _owned(api):
        for nb in (api.provs[pid].get("nbrs") or []):
            f = owners.get(nb)
            if f:
                nb_f.add(f)
    for f in (api.met or []):
        if f in pacts or f not in nb_f:
            continue
        if api.t - new.get(f, -999) < 120:
            continue
        new[f] = api.t
        _c(api, "offer %s pact 240" % f)
    access = set((api.economy or {}).get("access") or [])
    for f in pacts:
        if f in access or api.t - acc.get(f, -999) < 240:
            continue
        acc[f] = api.t
        _c(api, "offer %s access" % f)


def _research(api):
    running = [r[0] for r in (api.research or [])]
    disc_running = any(n not in UPG for n in running)
    if not disc_running:
        tree = api.tree or {}
        for d in RESEARCH:
            t = tree.get(d)
            if not t or t.get("status") != "open":
                continue
            need = t.get("res_now")
            if need is None:
                need = (t.get("cost") or {}).get("res", 0)
            if api.stock.get("res", 0) < need + RES_FLOOR:
                break
            if _c(api, "research " + d):
                break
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
        if _c(api, "research " + line):
            running.append(line)


def _recruit(api):
    costs = api.unit_costs or {}
    if not costs or api.income < 3:
        return
    if (api.budget or {}).get("days_left") is not None:
        return
    if len(api.units) >= TARGET:
        return
    home = _home(api)
    if home is None:
        return
    can = set(api.can_raise or [])
    count = {}
    for u in api.units:
        count[u["type"]] = count.get(u["type"], 0) + 1
    res = api.stock.get("res", 0)
    mp = api.mp
    made = 0
    while made < 2 and len(api.units) + made < TARGET:
        best = None
        for t, share in MIX.items():
            c = costs.get(t)
            if t not in can or not c:
                continue
            if res - c.get("res", 0) < RES_FLOOR or mp < c.get("mp", 0):
                continue
            if any(api.stock.get(k, 0) < c.get(k, 0) for k in ("steel", "oil", "rare")):
                continue
            score = count.get(t, 0) / share
            if best is None or score < best[0]:
                best = (score, t, c)
        if best is None:
            break
        _, t, c = best
        if not _c(api, "recruit %s P%d" % (t, home)):
            break
        res -= c.get("res", 0)
        mp -= c.get("mp", 0)
        count[t] = count.get(t, 0) + 1
        made += 1


def _rest(api):
    home = _home(api)
    if home is None:
        return
    ids = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("path") or _planned(u):
            continue
        if u.get("str", 0) >= 35 or u["prov"] == home:
            continue
        if (api.provs.get(u["prov"]) or {}).get("owner") != "me":
            continue
        ids.append(u["id"])
    for ch in _chunks(ids):
        _c(api, "move %s P%d" % (ch, home))


def _dig(api):
    if api.t - api.mem.get("dig_t", -999) < 48:
        return
    api.mem["dig_t"] = api.t
    ids = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("path") or _planned(u):
            continue
        if u.get("state") != "ready":
            continue
        if (api.provs.get(u["prov"]) or {}).get("owner") != "me":
            continue
        ids.append(u["id"])
    for ch in _chunks(ids):
        _c(api, "fortify " + ch)


def _economy(api):
    if api.t < 24 or api.income < 6:
        return
    res = api.stock.get("res", 0)
    if res < 300:
        return
    eco = api.economy or {}
    rows = eco.get("provs") or []
    busy = set()
    for w in eco.get("works") or []:
        try:
            busy.add(int(w[1]))
        except Exception:
            pass
    for pr in rows:
        pid = pr.get("prov")
        if pid is None or pid in busy or (api.provs.get(pid) or {}).get("owner") != "me":
            continue
        dev = pr.get("dev", 0) or 0
        if pr.get("can_dev") and dev + 1 <= (pr.get("room", 0) or 0) and dev < 6:
            c = (pr.get("dev_cost") or {}).get("res", 999)
            if res - c >= 200:
                _c(api, "develop P%d" % pid)
                return
    if res < 800:
        return
    for pr in rows:
        pid = pr.get("prov")
        if pid is None or pid in busy or (api.provs.get(pid) or {}).get("owner") != "me":
            continue
        if (pr.get("infra", 0) or 0) >= 3 or not pr.get("can_infra"):
            continue
        c = (pr.get("infra_cost") or {}).get("res", 999)
        if res - c >= 800:
            _c(api, "build P%d" % pid)
            return


def _policy(api):
    ppl = api.people or {}
    pol = ppl.get("policies") or {}
    can = ppl.get("can_choose") or {}
    if pol.get("health") != "public" and "public" in (can.get("health") or []):
        _c(api, "policy health public")


def tick(api):
    for f in (_diplomacy, _research, _recruit, _rest, _dig, _economy, _policy):
        try:
            f(api)
        except Exception:
            api.count("policy_exception", 1)
```
