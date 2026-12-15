The treasury is empty and net income is about -39 a day. Upkeep from roughly 760 units is what drains it, and the economy is too weak to carry that army. Units lay down arms when they cannot be paid. I stop attacking, since no assault was ever taken. I disband surplus units, old models first and rear units next, until the upkeep saved covers the deficit. Recruiting resumes only with a positive net and a reserve. Discoveries and upgrades wait until there is money to spare. Pacts are accepted to keep the peace and reduce the war.

```python
RESERVE = 150
ARMY_CAP = 300
DISC_ORDER = [
    "roads", "irrigation", "iron_working", "horse_riding", "masonry",
    "siege_engines", "galleys", "crop_rotation", "stirrup", "pikes_crossbows",
    "sailing", "castles", "banking", "gunpowder", "matchlock",
]


def _count(api, name, n=1):
    try:
        api.count(name, n)
    except Exception:
        pass


def _sel(ids):
    return ",".join(str(i) for i in ids)


def _is_land(u):
    return u.get("dom", 0) == 0 and not u.get("at_sea")


def _can_pay(api, give):
    for k, v in give.items():
        if k == "res":
            if api.res < v:
                return False
        elif k == "mp":
            if api.mp < v:
                return False
        elif api.stock.get(k, 0) < v:
            return False
    return True


def _diplomacy(api, mem):
    for o in list(api.offers_in):
        if o.get("kind") == "pact":
            api.cmd("accept %d" % o["id"])
            continue
        give = o.get("you_give", {}) or {}
        recv = o.get("they_give", {}) or {}
        if give.get("res", 0) <= 150 and any(k != "res" for k in recv) and _can_pay(api, give):
            api.cmd("accept %d" % o["id"])
        else:
            api.cmd("reject %d" % o["id"])
    pt = mem.setdefault("pact_t", {})
    sent = [o.get("to") for o in api.offers_out]
    for f in api.met:
        if f in api.pacts or f in sent or f in api.wars:
            continue
        if api.t - pt.get(f, -999) < 240:
            continue
        pt[f] = api.t
        api.cmd("offer %s pact" % f)


def _retrench(api, mem):
    b = api.budget or {}
    net = b.get("net", 0) or 0
    if net >= 0 and api.res >= RESERVE:
        return
    if api.t - mem.get("ret_t", -999) < 12:
        return
    mem["ret_t"] = api.t
    need = max(0.0, -net) + 2.0
    if api.res < RESERVE:
        need += 5.0
    upk = b.get("upkeep_per_unit", {}) or {}
    wave_ids = set()
    for w in mem.get("waves", {}).values():
        wave_ids.update(w["ids"])
    border = api.border or {}
    cands = []
    for u in api.units:
        if not _is_land(u) or u["type"] == "rec" or u["id"] in wave_ids:
            continue
        if u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("state") not in ("ready", "shaken"):
            continue
        rank = (0 if u.get("old") else 2) + (1 if u["prov"] in border else 0)
        cands.append((rank, u))
    cands.sort(key=lambda x: x[0])
    ids = []
    saved = 0.0
    for rank, u in cands:
        if saved >= need or len(ids) >= 200:
            break
        ids.append(u["id"])
        saved += float(upk.get(u["type"], 0.05) or 0.05)
    if ids:
        api.cmd("disband %s" % _sel(ids))
        _count(api, "retrench", len(ids))


def _research(api):
    if api.res < 300:
        return
    tree = api.tree or {}
    if any(v.get("status") == "researching" for v in tree.values()):
        return
    for d in DISC_ORDER:
        v = tree.get(d)
        if not v or v.get("status") != "open":
            continue
        need = v.get("res_now")
        if need is None:
            need = (v.get("cost") or {}).get("res", 0)
        if api.res >= need + RESERVE and api.cmd("research %s" % d).startswith("ok"):
            return


def _economy(api):
    b = api.budget or {}
    if (b.get("net", 0) or 0) < 10 or api.res < 600:
        return
    for r in (api.economy or {}).get("provs", []) or []:
        if r.get("can_dev") and r.get("dev", 0) + 1 <= r.get("room", 0):
            if api.cmd("develop P%d" % r["prov"]).startswith("ok"):
                return


def _recruit(api):
    b = api.budget or {}
    net = b.get("net", 0) or 0
    total = len(api.units)
    if api.res < 250 or net < 3 or total >= ARMY_CAP:
        return
    cnt = {}
    for u in api.units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    mix = [("inf", 0.6), ("mil", 0.4)]
    for _ in range(2):
        best = None
        bd = -1e9
        for typ, s in mix:
            c = api.costs.get(typ)
            if not c or api.res - c[0] < RESERVE or api.mp < c[1]:
                continue
            d = s * (total + 1) - cnt.get(typ, 0)
            if d > bd:
                best = typ
                bd = d
        if best is None:
            break
        if not api.cmd("recruit %s P%d" % (best, api.capital)).startswith("ok"):
            break
        cnt[best] = cnt.get(best, 0) + 1
        total += 1


def _orders(api):
    scouts = []
    idle = []
    for u in api.units:
        if not _is_land(u):
            continue
        if u["type"] == "rec":
            if not u.get("path") and not u.get("explore"):
                scouts.append(u["id"])
            continue
        if u.get("path") or u.get("plan", -1) >= 0:
            continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"):
            continue
        idle.append(u["id"])
    if scouts:
        api.cmd("explore %s" % _sel(scouts))
    if idle:
        if api.border:
            api.cmd("front %s" % _sel(idle))
        else:
            api.cmd("garrison %s" % _sel(idle))


def tick(api):
    mem = api.mem
    for fn in (
        lambda: _diplomacy(api, mem),
        lambda: _retrench(api, mem),
        lambda: _economy(api),
        lambda: _research(api),
        lambda: _recruit(api),
        lambda: _orders(api),
    ):
        try:
            fn()
        except Exception:
            _count(api, "err")
    mem["calls"] = mem.get("calls", 0) + 1
```
