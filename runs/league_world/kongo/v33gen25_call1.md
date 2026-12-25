Kongo holds one province, P2604, with its only depot, and enemy armies stand on every side. Assaulting again can only bleed the last units, so the new orders stop all attacks and preparations. The units dig in where they stand, and the realm sells its idle rubber and rare stock for res. It recruits cheap militia to hold the depot, and it offers pacts to every faction it has met, including the neighbours, so that their fire stops. Accepting any pact offered is safe, because pacts only stop fire. Research favours castles, which lift forts to level 3 in the one province that matters. Economy, infrastructure and refit stay as before.

```python
LETTERS = "abcdefghijklmnopqrstuvwxyz"
HOLD_MAX = 40
RES_KEEP = 200
MIN_DEPOTS = 3
MAX_DEPOTS = 6
DISC_ORDER = ["castles", "trebuchet", "sailing", "hillmen", "gunpowder", "matchlock",
              "banking", "navigation", "steam_power", "rifling", "steel_guns", "railways",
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
CMD_CAP = 30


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


def _net(api):
    b = api.budget or {}
    try:
        return float(b.get("net", api.income))
    except Exception:
        return float(api.income or 0)


def _ctx(api):
    provs = api.provs
    mine = []
    mine_set = set()
    for p, pr in provs.items():
        if pr.get("owner") == "me":
            mine.append(p)
            mine_set.add(p)
    return {"mine": mine, "mine_set": mine_set}


def _recruit_cities(api):
    cs = []
    for city in api.cities or []:
        pr = api.provs.get(city) or {}
        if pr.get("supplied") is False:
            continue
        cs.append(city)
    if not cs:
        cs = [api.capital]
    return cs[:4]


def _recruit(api, c):
    n_units = len(api.units)
    if n_units >= HOLD_MAX or _net(api) < 0:
        return
    kind = "mil" if "mil" in (api.can_raise or []) else "inf"
    cost = (api.unit_costs or {}).get(kind) or {}
    rc = cost.get("res", 0) or 1
    mc = cost.get("mp", 0) or 0
    spare = api.res - RES_KEEP
    if spare < rc:
        return
    n = min(4, int(spare // rc), HOLD_MAX - n_units)
    if mc > 0:
        n = min(n, int(api.mp // mc))
    if n < 1:
        return
    for city in _recruit_cities(api):
        r = _send(api, "recruit %s %d P%d" % (kind, n, city))
        if r is not None and str(r).startswith("ok"):
            return


def _sell(api, c):
    if api.mem.get("sold") is not None or api.t < 24 or not api.met:
        return
    st = api.stock or {}
    for good in ("rubber", "rare"):
        n = int(st.get(good, 0) or 0)
        if n >= 20:
            _send(api, "sell %s %d" % (good, n))
    api.mem["sold"] = api.t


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


def _orders(api, c):
    fc = api.fort_cap or 0
    n = 0
    for u in api.units:
        if n >= 20:
            break
        if u.get("path") or u.get("plan", -1) != -1:
            continue
        if u.get("state") != "ready" or u.get("fighting"):
            continue
        if u["type"] == "rec":
            if not u.get("explore"):
                _send(api, "explore %d" % u["id"])
                n += 1
            continue
        fort = (api.provs.get(u["prov"]) or {}).get("fort") or 0
        if fort < fc:
            _send(api, "fortify %d" % u["id"])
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
    for o in list(api.offers_in or []):
        oid = o.get("id")
        if o.get("kind") == "pact":
            api.cmd("accept %s" % oid)
            continue
        gy = o.get("you_give", {}) or {}
        if set(gy.keys()) <= {"res"} and gy.get("res", 0) <= 0.3 * api.res:
            api.cmd("accept %s" % oid)
        else:
            api.cmd("reject %s" % oid)
    if not _due(api, "dip", 12):
        return
    sent = api.mem.setdefault("sent", {})
    pending = set(o.get("to") for o in (api.offers_out or []))
    for f in api.met:
        if f in api.pacts or f in pending:
            continue
        if api.t - sent.get(f + "_pact", -9999) < 120:
            continue
        _send(api, "offer %s pact" % f)
        sent[f + "_pact"] = api.t
        if api.t - sent.get(f + "_say", -9999) >= 240:
            _send(api, "say %s Kongo holds one province and asks only to be left in peace: keep fire off our land." % f)
            sent[f + "_say"] = api.t


def tick(api):
    api.mem["_n"] = 0
    try:
        c = _ctx(api)
    except Exception:
        return
    for f in (_policy, _diplomacy, _sell, _research, _economy, _infra, _depots,
              _steel_trade, _upkeep_guard, _recruit, _orders, _engineers, _refit):
        try:
            f(api, c)
        except Exception:
            pass
```
