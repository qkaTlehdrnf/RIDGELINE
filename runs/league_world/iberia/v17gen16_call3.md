The check-in asks me to pull outnumbered stacks back from the border. The current file has no retreat rule, so units at P1185, P1264 and similar provinces stay in contact. I'm adding a pullback step: when visible enemy strength across a province is at least 1.5 times ours, and at least 800, the units move to the own neighbour with the least enemy strength around it. The attack rules stay as they are: assaults only with local superiority, and pacts are still accepted and honoured.

```python
PREF_TECH = [
    "farming", "mining", "industry", "arm.weapons", "art.weapons",
    "mot.mobility", "logistics", "medicine", "conscription",
    "arm.protection", "drill", "discipline", "staffwork", "fieldworks",
    "mil.protection", "inf.weapons", "mot.protection", "mot.weapons",
    "refining", "drilling",
]

DISC_PREF = [
    "siege_engines", "masonry", "galleys", "horse_riding", "iron_working",
    "roads", "irrigation", "pikes_crossbows", "stirrup", "hillmen",
    "trebuchet", "castles", "crop_rotation", "sailing", "gunpowder",
    "matchlock", "grenadiers", "dragoons", "banking", "steam_power",
    "sanitation", "vaccination", "public_schooling", "rifling",
    "steel_guns", "field_engineering", "combustion", "machine_guns",
    "tanks", "flight", "heavy_artillery", "fertiliser", "navigation",
    "ships_of_the_line", "ironclads", "anti_tank_guns", "mechanisation",
    "assault_rifles", "heavy_armour", "rocket_artillery", "jet_engines",
    "green_revolution", "antibiotics", "contraception", "carriers",
    "dreadnoughts", "submarines", "bombers", "rocketry", "satellites",
    "ballistic_missiles", "guided_weapons", "composite_armour",
]

WANT_POLICY = [("health", "public"), ("family", "equality")]

_FEAT_W = [1.1911, -0.275, -0.3529, 0.0081, 0.7296, 0.8341, -0.6001, 1.1763]
_FEAT_B = -1.2756
_FEAT_MEAN = [0.7328, 1.3633, 0.9561, 0.1624, 0.0369, 0.1156, 0.6737, 2.1411]
_FEAT_STD = [1.6387, 0.3925, 1.2109, 0.3688, 0.1131, 0.2127, 0.3452, 1.4387]


def _ints(seq):
    out = []
    for x in seq or []:
        try:
            out.append(int(x))
        except Exception:
            pass
    return out


def _terr_dfn(pr):
    t = str(pr.get("terrain", "")).lower()
    if "mount" in t or t == "m":
        return 2.0
    if "hill" in t or t == "h":
        return 1.5
    if "forest" in t or t == "f":
        return 1.25
    return 1.0


def _gname(t):
    return "g" + "".join(chr(97 + int(c)) for c in str(t))


def _mix(api):
    oil_ok = api.stock.get("oil", 0) >= 80 or api.income_by.get("oil", 0) >= 3
    if oil_ok:
        return {"inf": 0.22, "grn": 0.10, "art": 0.14, "arm": 0.14,
                "mot": 0.06, "atg": 0.07, "eng": 0.06, "mec": 0.04,
                "cav": 0.05, "mtn": 0.05, "rkt": 0.03, "hvt": 0.03,
                "mil": 0.02}
    return {"inf": 0.34, "grn": 0.14, "art": 0.16, "atg": 0.10,
            "eng": 0.07, "cav": 0.12, "mtn": 0.05, "mil": 0.02}


def _p_take(api, A, D, tp, prepared):
    n = len(prepared)
    if n == 0:
        return 0.0
    heavy = sum(1 for u in prepared if u.get("type") in ("art", "eng", "arm", "rkt", "hvt"))
    x = [
        math.log((A + 1.0) / (D + 1.0)),
        _terr_dfn(tp),
        float(tp.get("fort", 0) or 0),
        1.0 if tp.get("city") else 0.0,
        max(u.get("bonus", 0) for u in prepared) / 100.0,
        sum(u.get("rdy", 0) for u in prepared) / n / 100.0,
        heavy / float(n),
        1.0,
    ]
    model = api.model or {}
    w = model.get("w", _FEAT_W) if model else _FEAT_W
    b = model.get("b", _FEAT_B) if model else _FEAT_B
    mean = model.get("mean", _FEAT_MEAN) if model else _FEAT_MEAN
    std = model.get("std", _FEAT_STD) if model else _FEAT_STD
    try:
        z = b + sum(w[i] * (x[i] - mean[i]) / std[i] for i in range(len(x)))
    except Exception:
        z = _FEAT_B + sum(_FEAT_W[i] * (x[i] - _FEAT_MEAN[i]) / _FEAT_STD[i]
                          for i in range(len(x)))
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _border_factions(api):
    s = set()
    for pid, pr in api.provs.items():
        if pr.get("owner") != "me":
            continue
        for n in _ints(pr.get("nbrs", [])):
            f = api.owner_name.get(n)
            if f:
                s.add(f)
    return s


def _diplo(api, mem):
    for o in list(api.offers_in or []):
        try:
            kind = o.get("kind")
            if kind == "pact":
                api.cmd("accept %s" % o["id"])
            elif kind == "trade":
                give = o.get("they_give", {}) or {}
                pay = o.get("you_give", {}) or {}
                if "mp" in pay:
                    continue
                if any(api.stock.get(k, 0) < v for k, v in pay.items()):
                    continue
                strategic = any(k in give for k in ("oil", "coal", "steel", "rare"))
                if strategic or sum(give.values()) >= sum(pay.values()):
                    api.cmd("accept %s" % o["id"])
        except Exception:
            pass
    if api.t - mem.get("last_pact", -999) < 96:
        return
    pacts = api.pacts or {}
    pending = set(o.get("to") for o in list(api.offers_out or []))
    border = _border_factions(api)
    n = 0
    for f in api.met:
        if n >= 2:
            break
        if f in pacts or f in pending or f in border:
            continue
        api.cmd("offer %s pact 120" % f)
        n += 1
    mem["last_pact"] = api.t


def _trade(api, mem):
    if api.t - mem.get("last_trade", -999) < 48:
        return
    st = api.stock
    if st.get("rubber", 0) < 120:
        return
    want = "oil" if st.get("oil", 0) <= st.get("coal", 0) else "coal"
    if st.get(want, 0) >= 60:
        return
    pending = set(o.get("to") for o in list(api.offers_out or []))
    order = list((api.pacts or {}).keys()) + [f for f in api.met if f not in (api.pacts or {})]
    for f in order:
        if f in pending:
            continue
        if str(api.cmd("offer %s trade 40 rubber for 15 %s" % (f, want))).startswith("ok"):
            mem["last_trade"] = api.t
            return


def _depots(api, mem):
    if api.t - mem.get("last_dep", -999) < 72:
        return
    if api.res < 250:
        return
    deps = api.depots or {}
    if len(deps) >= 4:
        return
    cd = api.city_dist or {}
    best = None
    for c in (api.cities or []):
        if c in deps:
            continue
        pr = api.provs.get(c) or {}
        if not pr.get("supplied"):
            continue
        d = cd.get(c)
        if d is not None and d <= 2:
            continue
        key = 99 if d is None else d
        if best is None or key > best[0]:
            best = (key, c)
    if best is None:
        return
    if str(api.cmd("depot P%d" % best[1])).startswith("ok"):
        mem["last_dep"] = api.t


def _research(api, mem):
    busy = [r[0] for r in api.research]
    slots = 2 - len(busy)
    spent = {}

    def can_pay(cost, reserve_res):
        for k, v in cost.items():
            reserve = reserve_res if k == "res" else 0
            if api.stock.get(k, 0) - spent.get(k, 0) < v + reserve:
                return False
        return True

    def book(cost):
        for k, v in cost.items():
            spent[k] = spent.get(k, 0) + v

    tree = api.tree or {}
    for d in DISC_PREF:
        if slots <= 0:
            break
        info = tree.get(d)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        if not can_pay(cost, 100):
            continue
        if str(api.cmd("research " + d)).startswith("ok"):
            slots -= 1
            book(cost)

    for line in PREF_TECH:
        if slots <= 0:
            break
        info = api.tech.get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        if not can_pay(cost, 100):
            continue
        if str(api.cmd("research " + line)).startswith("ok"):
            slots -= 1
            book(cost)


def _economy(api, mem):
    if api.t - mem.get("last_econ", -999) < 12:
        return
    if api.res < 350:
        return
    econ = api.economy or {}
    works = list(econ.get("works", []) or [])
    if len(works) >= 2:
        return
    busy = set()
    for w in works:
        try:
            busy.add(int(w[1]))
        except Exception:
            pass
    provs = list(econ.get("provs", []) or [])
    border = api.border or {}
    provs.sort(key=lambda r: r.get("yield_now", 0), reverse=True)
    for pr in provs:
        pid = pr.get("prov")
        if pid is None or pid in border or pid in busy:
            continue
        if not pr.get("can_dev") or not pr.get("dev_cost"):
            continue
        if pr.get("dev", 0) + 1 > pr.get("room", 0):
            continue
        if str(api.cmd("develop P%d" % pid)).startswith("ok"):
            mem["last_econ"] = api.t
            return
    for pr in provs:
        pid = pr.get("prov")
        if pid is None or pid in border or pid in busy:
            continue
        if not pr.get("can_infra") or not pr.get("infra_cost"):
            continue
        if pr.get("infra", 0) >= 3:
            continue
        if str(api.cmd("build P%d" % pid)).startswith("ok"):
            mem["last_econ"] = api.t
            return


def _policy(api, mem):
    if api.t - mem.get("last_policy", -999) < 24:
        return
    people = api.people or {}
    can = people.get("can_choose", {}) or {}
    pol = people.get("policies", {}) or {}
    done = mem.setdefault("pol_done", {})
    for area, choice in WANT_POLICY:
        if done.get(area):
            continue
        if pol.get(area) == choice:
            done[area] = True
            continue
        if choice in (can.get(area, []) or []):
            if str(api.cmd("policy %s %s" % (area, choice))).startswith("ok"):
                done[area] = True
                mem["last_policy"] = api.t
                return


def _refit(api, mem):
    if api.t < mem.get("refit_off", -1):
        return
    if api.res < 500:
        return
    limit = 40
    spent = {}
    for u in api.units:
        if limit <= 0:
            break
        if not u.get("old") or not u.get("can_refit"):
            continue
        rc = api.refit_cost.get(u["type"]) or {}
        if api.res - spent.get("res", 0) - rc.get("res", 0) < 300:
            continue
        ok = True
        for k in ("steel", "oil", "rare"):
            if api.stock.get(k, 0) - spent.get(k, 0) < rc.get(k, 0):
                ok = False
        if not ok:
            continue
        r = str(api.cmd("refit %d" % u["id"]))
        if r.startswith("ok"):
            limit -= 1
            for k in ("res", "steel", "oil", "rare"):
                spent[k] = spent.get(k, 0) + rc.get(k, 0)
        elif "res" in r:
            mem["refit_off"] = api.t + 48
            return


def _affordable(api, uc, spent):
    if api.res - spent.get("res", 0) < uc.get("res", 0) + 80:
        return False
    if api.mp - spent.get("mp", 0) < uc.get("mp", 0) + 25:
        return False
    for k in ("steel", "oil", "rare"):
        if api.stock.get(k, 0) - spent.get(k, 0) < uc.get(k, 0):
            return False
    return True


def _recruit(api, mem):
    units = api.units
    cnt = {}
    for u in units:
        cnt[u["type"]] = cnt.get(u["type"], 0) + 1
    total = len(units)
    b = api.budget or {}
    net = b.get("net", api.income)
    if total >= 120 and net <= 0:
        return
    if total >= 120 and (b.get("upkeep_share", 0) or 0) > 0.5:
        return
    own = sum(1 for p in api.provs.values() if p.get("owner") == "me")
    if total >= max(120, 30 * own):
        return
    spent = {}
    if api.res > 1500:
        picks = 12
    elif api.res > 300:
        picks = 5
    else:
        picks = 1
    mix = _mix(api)

    if cnt.get("rec", 0) < 2 and total >= 4:
        uc = api.unit_costs.get("rec")
        if uc and _affordable(api, uc, spent):
            if str(api.cmd("recruit rec 1 P%d" % api.capital)).startswith("ok"):
                for k in ("res", "mp", "steel", "oil", "rare"):
                    spent[k] = spent.get(k, 0) + uc.get(k, 0)
                cnt["rec"] = cnt.get("rec", 0) + 1

    for _ in range(picks):
        best = None
        best_def = -1e9
        for t, w in mix.items():
            uc = api.unit_costs.get(t)
            if not uc or not _affordable(api, uc, spent):
                continue
            deficit = w * (total + 1) - cnt.get(t, 0)
            if deficit > best_def:
                best_def = deficit
                best = (t, uc)
        if best is None:
            break
        t, uc = best
        if not str(api.cmd("recruit %s 1 P%d" % (t, api.capital))).startswith("ok"):
            break
        for k in ("res", "mp", "steel", "oil", "rare"):
            spent[k] = spent.get(k, 0) + uc.get(k, 0)
        cnt[t] = cnt.get(t, 0) + 1
        total += 1


def _pullback(api, mem):
    # defensive shift: stacks outnumbered 1.5:1 by visible enemy strength
    # across their border fall back to the own neighbour with least threat
    if api.t - mem.get("last_pull", -999) < 12:
        return
    mem["last_pull"] = api.t
    by = {}
    for u in api.units:
        if u.get("at_sea") or u.get("dom", 0) != 0:
            continue
        by.setdefault(u["prov"], []).append(u)
    for pid, us in by.items():
        pr = api.provs.get(pid) or {}
        if pr.get("owner") != "me":
            continue
        ours = sum(float(u.get("str", 0) or 0) for u in us)
        nbrs = _ints(pr.get("nbrs", []))
        enemy = 0.0
        for n in nbrs:
            tp = api.provs.get(n) or {}
            if tp.get("owner") == "me":
                continue
            e = api.enemy.get(n)
            if e:
                enemy += float(e.get("str", 0) or 0)
        if enemy < 800 or enemy < 1.5 * ours:
            continue
        best = None
        for n in nbrs:
            tp = api.provs.get(n) or {}
            if tp.get("owner") != "me":
                continue
            threat = 0.0
            for m in _ints(tp.get("nbrs", [])):
                threat += float((api.enemy.get(m) or {}).get("str", 0) or 0)
            if best is None or threat < best[0]:
                best = (threat, n)
        if best is None or best[0] >= enemy:
            continue
        ids = [str(u["id"]) for u in us if not u.get("path") and u.get("state") != "routing"]
        if ids:
            api.count("pullback")
            api.cmd("move %s P%d" % (",".join(ids), best[1]))


def _attack(api, mem):
    pend = mem.setdefault("pend", {})
    cool = mem.setdefault("cool", {})
    pacts = api.pacts or {}

    elig = {}
    for u in api.units:
        if u.get("at_sea") or u.get("path") or u.get("dry"):
            continue
        if u.get("state") in ("routing", "shaken", "pinned", "digging",
                              "refitting", "moving", "assault"):
            continue
        if u.get("str", 0) < 60 or u.get("rdy", 0) < 60:
            continue
        elig.setdefault(u["prov"], []).append(u)

    targets = {}
    for pid, pr in api.provs.items():
        if pr.get("owner") != "me":
            continue
        for tg in _ints(pr.get("nbrs", [])):
            tp = api.provs.get(tg)
            if not tp or tp.get("owner") != "enemy" or tg not in api.enemy:
                continue
            if api.owner_name.get(tg) in pacts:
                continue
            if cool.get(tg, -1) > api.t:
                continue
            e0 = api.enemy.get(tg) or {}
            if float(e0.get("str", 0) or 0) > 1500:
                continue
            targets.setdefault(tg, set()).add(pid)

    cands = []
    for tg, srcs in targets.items():
        tp = api.provs[tg]
        e = api.enemy.get(tg) or {}
        ehp = float(e.get("str", 0) or 0)
        fort = float(tp.get("fort", 0) or 0)
        need = max(400.0, 4.0 * ehp * (1.0 + 0.4 * fort) * _terr_dfn(tp))
        pool = []
        for s in srcs:
            for u in elig.get(s, []):
                if u.get("plan", -1) in (-1, None, tg):
                    pool.append(u)
        A = float(sum(u.get("str", 0) for u in pool))
        if len(pool) < 5 or A < 0.8 * need:
            continue
        cands.append((tg in pend, A / need, tg, pool, need, ehp, tp))
    cands.sort(key=lambda c: (c[0], c[1]), reverse=True)

    for inpend, ratio, tg, pool, need, ehp, tp in cands:
        prep = [u for u in pool if u.get("plan") == tg]
        A_p = float(sum(u.get("str", 0) for u in prep))
        if A_p >= need and len(prep) >= 5:
            p = _p_take(api, A_p, ehp, tp, prep)
            waited = api.t - pend.get(tg, api.t)
            sel = ",".join(str(u["id"]) for u in prep)
            if p >= 0.5 or (waited >= 12 and p >= 0.3) or waited >= 30:
                api.cmd("group %s %s" % (_gname(api.t), sel))
                api.cmd("move %s P%d" % (sel, tg))
                pend.pop(tg, None)
                return
            if waited >= 72:
                api.cmd("hold %s" % sel)
                pend.pop(tg, None)
                cool[tg] = api.t + 48
                return
            return
        todo = [u for u in pool if u.get("plan") != tg]
        if todo:
            sel = ",".join(str(u["id"]) for u in todo)
            api.cmd("prepare %s P%d" % (sel, tg))
            pend.setdefault(tg, api.t)
            return
    return


def _fortify(api, mem):
    if api.t - mem.get("last_fort", -999) < 48:
        return
    mem["last_fort"] = api.t
    border = api.border or {}
    ids = []
    for u in api.units:
        if u.get("at_sea") or u.get("dom", 0) != 0:
            continue
        if u.get("prov") not in border:
            continue
        if u.get("path") or u.get("state") in ("moving", "assault", "routing", "pinned", "refitting"):
            continue
        if u.get("str", 0) < 40:
            continue
        ids.append(u["id"])
    if not ids:
        return
    for i in range(0, min(len(ids), 300), 60):
        sel = ",".join(str(x) for x in ids[i:i + 60])
        api.cmd("fortify %s" % sel)


def _orders(api, mem):
    neutral = len(api.neutral_border) > 0
    for u in api.units:
        if u.get("at_sea") or u.get("dom", 0) != 0:
            continue
        if u.get("path") or u.get("front") or u.get("expand") or u.get("explore"):
            continue
        if u.get("state") in ("moving", "assault", "routing", "pinned",
                              "digging", "refitting", "preparing"):
            continue
        if u.get("plan", -1) not in (-1, None):
            continue
        uid = u["id"]
        t = u["type"]
        if t == "rec":
            api.cmd("explore %d" % uid)
            continue
        if u.get("str", 100) < 40:
            if u.get("prov") != api.capital:
                api.cmd("move %d P%d" % (uid, api.capital))
            continue
        if neutral and t != "art":
            if str(api.cmd("expand %d" % uid)).startswith("ok"):
                continue
        api.cmd("front %d" % uid)


def tick(api):
    mem = api.mem
    mem["calls"] = mem.get("calls", 0) + 1
    for f in (_diplo, _trade, _depots, _economy, _policy, _research, _refit, _recruit, _pullback, _attack, _fortify, _orders):
        try:
            f(api, mem)
        except Exception:
            pass
```