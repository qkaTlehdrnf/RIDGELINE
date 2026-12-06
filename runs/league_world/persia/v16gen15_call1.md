The war is effectively lost: two provinces, no units, 123 res, and enemy stacks of tens of thousands of strength on both. Refusing a fight doesn't help, so the file should keep Persia alive and cheap:

- **Peace:** accept every pact or alliance offer, with no hour limit. Reject everything else.
- **Attacks:** none. Units stay on the front to defend.
- **Spending:** recruit only cheap defenders (inf, mil), within a small unit cap and a res reserve. No depots, trades, or research beyond castles once res is plentiful.

```python
RES_RESERVE = 40
MAX_UNITS = 60
DEF_MIX = {"inf": 0.7, "mil": 0.3}
DISC_PRIO = ["castles", "masonry", "iron_working", "crop_rotation", "irrigation", "roads"]


def _ids(lst):
    return ",".join(str(u["id"]) for u in lst)


def _solvent(api):
    b = api.budget or {}
    share = b.get("upkeep_share", 0) or 0
    days = b.get("days_left")
    if share > 0.6:
        return False
    if days is not None and days < 60:
        return False
    return True


def _diplomacy(api):
    # Survival first: take any peace offered, refuse everything else.
    for o in list(api.offers_in or []):
        if o.get("kind") in ("pact", "alliance"):
            api.cmd("accept %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])


def _affordable(api, typ):
    uc = api.unit_costs.get(typ)
    if not uc:
        return False
    if api.stock.get("res", 0) < uc.get("res", 0) + RES_RESERVE:
        return False
    if api.mp < uc.get("mp", 0):
        return False
    return True


def _recruit(api):
    if api.no_fuel:
        return
    if api.res < RES_RESERVE or api.income < 5:
        return
    if not _solvent(api):
        api.count("recruit_held_upkeep")
        return
    units = api.units or []
    total = len(units)
    if total >= MAX_UNITS:
        return
    cnt = {}
    for u in units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    for _ in range(2):
        if total >= MAX_UNITS:
            break
        best, bd = None, -1e9
        size = total + 1
        for typ, wt in DEF_MIX.items():
            if not _affordable(api, typ):
                continue
            d = wt * size - cnt.get(typ, 0)
            if d > bd:
                best, bd = typ, d
        if best is None:
            break
        r = api.cmd("recruit %s P%d" % (best, api.capital))
        if not r.startswith("ok"):
            break
        cnt[best] = cnt.get(best, 0) + 1
        total += 1


def _assign(api):
    idle = []
    for u in api.units or []:
        if u.get("path"):
            continue
        if u.get("state") not in ("ready", "refitting"):
            continue
        if u.get("front"):
            continue
        if u["type"] == "rec":
            continue
        idle.append(u)
    if idle:
        api.cmd("front " + _ids(idle))


def _refit(api):
    rc = api.refit_cost
    if not rc:
        return
    cands = []
    for u in api.units or []:
        if not u.get("old"):
            continue
        if u.get("state") != "ready" or u.get("path"):
            continue
        if u.get("rdy", 0) < 50 or not u.get("supplied"):
            continue
        if u.get("prov") not in (api.capital, ) and not api.provs.get(u.get("prov"), {}).get("owner") == "me":
            continue
        cands.append(u)
    budget = dict(api.stock)
    chosen = []
    for u in cands[:10]:
        c = rc.get(u["type"])
        if not c:
            continue
        ok = True
        for k, v in c.items():
            need = v + (RES_RESERVE if k == "res" else 0)
            if budget.get(k, 0) < need:
                ok = False
                break
        if not ok:
            continue
        for k, v in c.items():
            budget[k] = budget.get(k, 0) - v
        chosen.append(u)
    if chosen:
        api.cmd("refit " + _ids(chosen))


def _discover(api):
    # Only spend big on discoveries once the treasury is comfortable.
    if api.res < 600 or len(api.units or []) < 20:
        return
    tree = api.tree or {}
    running = [r[0] for r in (api.research or [])]
    if len(running) >= 1:
        return
    for d in DISC_PRIO:
        info = tree.get(d)
        if not info or info.get("status") != "open":
            continue
        need = info.get("res_now") or 0
        if api.stock.get("res", 0) < need + 200:
            return
        api.cmd("research " + d)
        return


def _economy(api):
    if api.res < 400:
        return
    eco = api.economy or {}
    if len(eco.get("works") or []) >= 2:
        return
    for r in eco.get("provs") or []:
        if r.get("can_dev") and r.get("dev", 0) + 1 <= r.get("room", 0):
            if api.cmd("develop P%d" % r["prov"]).startswith("ok"):
                return


def tick(api):
    for fn in (_diplomacy, _recruit, _assign, _refit, _discover, _economy):
        try:
            fn(api)
        except Exception:
            pass
```