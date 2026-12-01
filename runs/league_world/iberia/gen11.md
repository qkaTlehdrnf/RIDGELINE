**Review of the last war (gen 11 policy):** Iberia finished 14th of 31 with 86 provinces. Upkeep consumed about 91% of the 1.07M res earned, while the army grew to 5,418 units and 5,306 sat on the front. Several commands were wasted: `develop` was refused 14,700 times on provinces already at the top level, `refit` 5,714 times for units off supplied land, and `group` 107 times because the names contained digits. Steel piled up unused (46k), and the health policy was never adopted.

**Changes in this rewrite:**
- Stop recruiting when upkeep exceeds half of income or net income is not positive.
- Develop and build only where the API reports the next level as affordable and available.
- Refit only units in provinces that are both owned and supplied.
- Use letters-only group names.
- Adopt `health public` once it is offered (cheap, improves growth).
- Keep the diplomacy, research, attack, and front logic otherwise unchanged. Attack thresholds are not forced; the agent still decides when to assault.

```python
PREF_TECH = [
    "farming", "mining", "industry", "arm.weapons", "art.weapons",
    "mot.mobility", "logistics", "medicine", "conscription",
    "arm.protection", "drill", "discipline", "staffwork", "fieldworks",
    "mil.protection", "inf.weapons", "mot.protection", "mot.weapons",
    "refining", "drilling",
]

# Discoveries in rough historical order: they open kinds and new models.
DISC_PREF = [
    "iron_working", "horse_riding", "siege_engines", "masonry", "roads",
    "galleys", "pikes_crossbows", "stirrup", "hillmen", "trebuchet",
    "castles", "crop_rotation", "sailing", "gunpowder", "matchlock",
    "banking", "steam_power", "rifling", "steel_guns", "field_engineering",
    "combustion", "machine_guns", "tanks", "flight", "heavy_artillery",
    "mechanisation", "assault_rifles", "heavy_armour", "rocket_artillery",
    "jet_engines", "rocketry", "satellites", "composite_armour",
]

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
    # group names: letters only (digits were refused)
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
    if len(econ.get("works", []) or []) >= 2:
        return
    provs = list(econ.get("provs", []) or [])
    border = api.border or {}
    provs.sort(key=lambda r: r.get("yield_now", 0), reverse=True)
    # develop only where a next level exists, is within room, and is payable now
    for pr in provs:
        pid = pr.get("prov")
        if pid is None or pid in border:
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
        if pid is None or pid in border:
            continue
        if not pr.get("can_infra") or not pr.get("infra_cost"):
            continue
        if pr.get("infra", 0) >= 3:
            continue
        if str(api.cmd("build P%d" % pid)).startswith("ok"):
            mem["last_econ"] = api.t
            return


def _policy(api, mem):
    if api.t - mem.get("last_policy", -999) < 480:
        return
    people = api.people or {}
    can = people.get("can_choose", {}) or {}
    pol = people.get("policies", {}) or {}
    if pol.get("health") != "public" and "public" in (can.get("health", []) or []):
        if str(api.cmd("policy health public")).startswith("ok"):
            mem["last_policy"] = api.t


def _refit(api, mem):
    if api.res < 300:
        return
    done = 0
    spent = {}
    for u in api.units:
        if done >= 40:
            break
        if not u.get("old"):
            continue
        if not u.get("supplied") or u.get("fighting") or u.get("path"):
            continue
        pr = api.provs.get(u.get("prov"), {}) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        if u.get("state") not in ("ready", "defending", "digging"):
            continue
        if u.get("rdy", 0) < 30 or u.get("str", 0) < 40:
            continue
        rc = api.refit_cost.get(u["type"]) or {}
        if api.res - spent.get("res", 0) - rc.get("res", 0) < 200:
            continue
        ok = True
        for k in ("steel", "oil", "rare"):
            if api.stock.get(k, 0) - spent.get(k, 0) < rc.get(k, 0):
                ok = False
        if not ok:
            continue
        if str(api.cmd("refit %d" % u["id"])).startswith("ok"):
            done += 1
            for k in ("res", "steel", "oil", "rare"):
                spent[k] = spent.get(k, 0) + rc.get(k, 0)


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
    # upkeep governor: no new units while upkeep eats half the income or net is not positive
    b = api.budget or {}
    net = b.get("net", api.income)
    share = b.get("upkeep_share", 0) or 0
    if total >= 150 and (share > 0.5 or net <= 0):
        return
    spent = {}
    picks = 5 if api.res > 300 else 1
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


def _attack(api, mem):
    pend = mem.setdefault("pend", {})
    cool = mem.setdefault("cool", {})
    pacts = api.pacts or {}

    elig = {}
    for u in api.units:
        if u.get("path") or u.get("dry"):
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
            targets.setdefault(tg, set()).add(pid)

    cands = []
    for tg, srcs in targets.items():
        tp = api.provs[tg]
        e = api.enemy.get(tg) or {}
        ehp = float(e.get("str", 0) or 0)
        fort = float(tp.get("fort", 0) or 0)
        need = max(400.0, 3.0 * ehp * (1.0 + 0.4 * fort) * _terr_dfn(tp))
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


def _orders(api, mem):
    neutral = len(api.neutral_border) > 0
    for u in api.units:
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
    for f in (_diplo, _trade, _economy, _policy, _research, _refit, _recruit, _attack, _orders):
        try:
            f(api, mem)
        except Exception:
            pass
```

```feedback
Most wasted commands came from no way to see a refusal reason before sending. Please add to api.economy or api.provs an explicit "next level available" flag (the 14,700 'already at the top level' refusals were avoidable), and make "supplied" on units mean the same thing as the refit rule (5,714 refusals for units my check had passed). Group names: the rule is undocumented; digits were refused (107 times), so say which characters are allowed. Upkeep forecast would help: api.budget gives share and net, but not how many units could be supported before net turns negative. A disband command would let an overgrown army shrink instead of being carried at 91% upkeep. api.policy_options (what each area changes in numbers) would help choose policies without guessing.
```

REVIEW: standard