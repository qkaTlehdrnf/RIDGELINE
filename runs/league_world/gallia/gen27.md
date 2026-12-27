Reasoning: In the last war the army never grew. 629 of 1183 recruit orders were refused with "PN is not your city", and the army ended at zero units. The city helper falls back to the capital whenever api.cities is empty, and a single refusal then blocks all recruiting for 24 hours. I keep the policy and fix only that: recruit picks from the cities I hold (api.cities plus my own province with the city flag), skips any city that refused in the last 96 hours, and stops retrying the whole army after one refusal. Nothing else changes, since the research, depot, pact and attack logic was not the cause of the collapse. Risk: if no city is listed at all, nothing is recruited, which is no worse than before.

```python
def tick(api):
    for part in (_economy, _depots, _pacts, _discover, _recruit, _scouts,
                 _research, _refit, _policies, _upkeep, _garrison,
                 _assign, _attack):
        try:
            part(api)
        except Exception:
            pass


WEIGHTS = {
    "inf": 0.16, "cav": 0.06, "mtn": 0.05, "eng": 0.05, "art": 0.14,
    "atg": 0.08, "arm": 0.14, "mec": 0.10, "grn": 0.07, "mot": 0.07,
    "hvt": 0.04,
}
DISC_ORDER = [
    "iron_working", "siege_engines", "horse_riding", "masonry", "roads",
    "pikes_crossbows", "hillmen", "stirrup", "trebuchet", "castles",
    "crop_rotation", "galleys", "sailing", "gunpowder", "matchlock",
    "banking", "grenadiers", "dragoons", "steam_power", "railways",
    "rifling", "steel_guns", "field_engineering", "combustion",
    "machine_guns", "tanks", "anti_tank_guns", "flight", "heavy_artillery",
    "mechanisation", "heavy_armour", "rocket_artillery", "assault_rifles",
    "composite_armour",
]
RESEARCH_ORDER = [
    "farming", "conscription", "inf.weapons", "cav.weapons", "arm.weapons",
    "atg.weapons", "art.weapons", "inf.protection", "arm.protection",
    "mec.protection", "medicine", "mining", "drilling", "logistics",
    "drill", "discipline", "industry", "fieldworks", "staffwork",
    "refining", "mot.mobility", "mtn.protection",
]
TERR = {"plain": 1.0, "forest": 1.25, "hill": 1.5, "mountain": 2.0}
MAX_FORT_TARGET = 0
MIN_RATIO = 4.5
MIN_P = 0.8
MIN_UNITS = 8
MAX_CHOSEN = 24
GROUP_SIZE = 8
DISC_MARGIN = 60
SEEP_PREFER = 0.25
GARRISON = 150
GARRISON_MAX = 12
MAX_DEPOTS = 4
DEPOT_MIN_RES = 150
DEPOT_MIN_DEPTH = 3
UPKEEP_DAYS = 20
CITY_BLOCK = 96
LN2 = 0.6931471805599453


def _exp(x):
    # exp by range reduction and squaring; plain arithmetic only
    if x > 30.0:
        x = 30.0
    if x < -30.0:
        x = -30.0
    y = x / 256.0
    s = 1.0 + y + y * y / 2.0 + y * y * y / 6.0 + y * y * y * y / 24.0
    for _ in range(8):
        s = s * s
    return s


def _ln(x):
    # natural log by halving into [1, 2) and an atanh series
    if x <= 0:
        return -30.0
    k = 0.0
    while x > 2.0:
        x = x / 2.0
        k += 1.0
    while x < 1.0:
        x = x * 2.0
        k -= 1.0
    y = (x - 1.0) / (x + 1.0)
    s = y
    t = y
    n = 1.0
    for _ in range(12):
        t = t * y * y
        n += 2.0
        s += t / n
    return 2.0 * s + k * LN2


def _sig(z):
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + _exp(-z))


def _num(x):
    if isinstance(x, dict):
        x = x.get("res", 0)
    return x if isinstance(x, (int, float)) else 0


def _net(api):
    return (api.budget or {}).get("net", 0)


def _plan_ids(api):
    return set((api.mem.get("plan") or {}).get("ids", []))


def _disc_busy(api):
    # Only one discovery may be worked on at a time; upgrade lines use the other slot.
    return any(r and r[0] not in RESEARCH_ORDER for r in (api.research or []))


def _upgrades_running(api):
    return sum(1 for r in (api.research or []) if r and r[0] in RESEARCH_ORDER)


def _target(api):
    # Discoveries that neighbours already hold (seeped) are cheaper: take them first.
    tree = api.tree or {}
    cands = []
    for i, d in enumerate(DISC_ORDER):
        info = tree.get(d)
        if not info or info.get("status") != "open":
            continue
        seep = info.get("seeped") or 0
        key = -seep if seep >= SEEP_PREFER else 1
        cands.append((key, i, d, info))
    if not cands:
        return None, 0
    cands.sort(key=lambda c: (c[0], c[1]))
    _, _, d, info = cands[0]
    need = max(_num(info.get("res_now")), _num(info.get("cost")))
    return d, need + DISC_MARGIN


def _economy(api):
    api.mem["net_res"] = api.income_by.get("res", 0)
    if api.t % 24 != 0:
        return
    _, need = _target(api)
    floor = 300 + need
    if api.stock.get("res", 0) < floor + 50:
        return
    provs = (api.economy or {}).get("provs", []) or []
    best_dev, best_inf = None, None
    for e in provs:
        pid = e.get("prov")
        pr = api.provs.get(pid, {})
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        y = e.get("yield_now", 0) or 0
        dc = _num(e.get("dev_cost"))
        if 0 < dc <= api.stock.get("res", 0) - floor and e.get("dev", 0) < 6:
            sc = y / dc
            if best_dev is None or sc > best_dev[0]:
                best_dev = (sc, pid)
        ic = _num(e.get("infra_cost"))
        if 0 < ic and e.get("infra", 0) < 3 and api.stock.get("steel", 0) >= ic:
            if best_inf is None or y > best_inf[0]:
                best_inf = (y, pid)
    if best_dev:
        api.cmd("develop P%d" % best_dev[1])
    if best_inf and api.t % 48 == 0:
        api.cmd("build P%d" % best_inf[1])


def _depth(api):
    # steps inside my land from the nearest land that is not mine (1 = border)
    depth = {}
    frontier = []
    for pid, pr in api.provs.items():
        if pr.get("owner") != "me":
            continue
        for n in pr.get("nbrs", []):
            if (api.provs.get(n) or {}).get("owner") != "me":
                depth[pid] = 1
                frontier.append(pid)
                break
    while frontier:
        nxt = []
        for pid in frontier:
            for n in (api.provs.get(pid) or {}).get("nbrs", []):
                if n in depth or (api.provs.get(n) or {}).get("owner") != "me":
                    continue
                depth[n] = depth[pid] + 1
                nxt.append(n)
        frontier = nxt
    return depth


def _depots(api):
    if api.t % 48 != 0:
        return
    depth = _depth(api)
    dep = api.depots or {}
    cap = api.capital
    # Depots on the front carry little of the treasury.
    for pid, d in dep.items():
        if pid == cap:
            continue
        if depth.get(pid, 0) <= 1 and (d.get("weight") or 0) > 0.2:
            api.cmd("depot P%d 0.2" % pid)
    if api.stock.get("res", 0) < DEPOT_MIN_RES or len(dep) >= MAX_DEPOTS:
        return
    best = None
    for pid, d in depth.items():
        # Inland enough that one fall does not take the whole treasury.
        if pid in dep or d < DEPOT_MIN_DEPTH:
            continue
        pr = api.provs.get(pid) or {}
        if not pr.get("supplied"):
            continue
        sc = 2 * d + (3 if pr.get("city") else 0)
        if best is None or sc > best[0]:
            best = (sc, pid)
    if best:
        api.cmd("depot P%d 1" % best[1])


def _border_factions(api):
    out = set()
    for pid, pr in api.provs.items():
        if pr.get("owner") != "me":
            continue
        for n in pr.get("nbrs", []):
            npr = api.provs.get(n)
            if npr and npr.get("owner") == "enemy":
                who = api.owner_name.get(n)
                if who:
                    out.add(who)
    return out


def _pacts(api):
    if api.t % 6 != 0:
        return
    border = _border_factions(api)
    for o in api.offers_in:
        if o.get("kind") != "pact":
            continue
        if o.get("frm") in border:
            api.cmd("reject %s" % o["id"])
        else:
            api.cmd("accept %s" % o["id"])
    if api.t % 96 != 0:
        return
    for f in api.met:
        if f in api.pacts or f in border:
            continue
        api.cmd("offer %s pact 240" % f)


def _counts(api):
    c = {}
    for u in api.units:
        c[u["type"]] = c.get(u["type"], 0) + 1
    return c


def _afford(api, c, reserve=0):
    # Check every strategic resource a cost names (coal and rubber too), not only steel, oil and rare.
    if not c:
        return False
    st = api.stock
    for k in ("steel", "oil", "rare", "coal", "rubber"):
        if st.get(k, 0) < c.get(k, 0):
            return False
    if st.get("res", 0) < c.get("res", 0) + reserve:
        return False
    return api.mp >= c.get("mp", 0)


def _city(api):
    # Recruit only works in cities I hold. Use api.cities, plus my own provinces with the city
    # flag (the capital first); skip any city that refused a recruit in the last CITY_BLOCK hours.
    bad = api.mem.get("bad_city") or {}
    cands = []
    if api.capital is not None:
        cands.append(api.capital)
    for c in (api.cities or []):
        if c not in cands:
            cands.append(c)
    for pid, pr in api.provs.items():
        if pr.get("owner") == "me" and pr.get("city") and pid not in cands:
            cands.append(pid)
    for c in cands:
        if bad.get(str(c), -1) <= api.t:
            return c
    return None


def _recruit_in_city(api, typ, n=1):
    # One order; a refusal blocks only that city for a while, not the whole army.
    city = _city(api)
    if city is None:
        return False
    r = api.cmd("recruit %s %d P%d" % (typ, n, city))
    if r.startswith("ok"):
        return True
    api.mem.setdefault("bad_city", {})[str(city)] = api.t + CITY_BLOCK
    return False


def _discover(api):
    if api.t % 12 != 6 or _disc_busy(api):
        return
    if api.income_by.get("res", 0) <= 0 or _net(api) <= 0:
        return
    d, need = _target(api)
    if d is None:
        return
    if api.stock.get("res", 0) >= need:
        api.cmd("research %s" % d)


def _recruit(api):
    inc = api.income_by.get("res", 0)
    if inc < 4:
        return
    b = api.budget or {}
    # Recruit only while the army's upkeep, including units already in training,
    # leaves a positive margin of income at every army size.
    nat = b.get("net_after_training", b.get("net", 0))
    total = len(api.units)
    if total >= 8 and nat < max(1.0, 0.3 * inc):
        return
    d, need = _target(api)
    if total >= GARRISON:
        reserve = 120 + (need if d else 0)
    else:
        reserve = 40
    counts = _counts(api)
    ranked = []
    for typ, w in WEIGHTS.items():
        deficit = w * (total + 1) - counts.get(typ, 0)
        ranked.append((deficit, typ))
    ranked.sort(reverse=True)
    for _, typ in ranked:
        if _afford(api, api.unit_costs.get(typ), reserve=reserve):
            _recruit_in_city(api, typ)
            return


def _scouts(api):
    if api.t % 12 != 0 or not api.unexplored:
        return
    if _counts(api).get("rec", 0) >= 2:
        return
    if _afford(api, api.unit_costs.get("rec"), reserve=40):
        _recruit_in_city(api, "rec")


def _research(api):
    if api.t % 12 != 0 or len(api.research) >= 2 or _upgrades_running(api) >= 2:
        return
    if _net(api) <= 0:
        return
    _, need = _target(api)
    counts = _counts(api)
    for line in RESEARCH_ORDER:
        info = api.tech.get(line)
        if not info or info.get("status") != "open":
            continue
        prefix = line.split(".")[0]
        if "." in line and prefix not in counts:
            continue
        if _afford(api, info.get("cost"), reserve=100 + need):
            r = api.cmd("research %s" % line)
            if r.startswith("ok"):
                break


def _refit(api):
    if api.t % 12 != 5 or api.old_units <= 0:
        return
    groups = {}
    for u in api.units:
        if not u.get("old") or u["path"] or u["fighting"]:
            continue
        if u["state"] != "ready" or not u["supplied"]:
            continue
        groups.setdefault(u["type"], []).append(u["id"])
    for typ, ids in groups.items():
        rc = api.refit_cost.get(typ) or {}
        k = len(ids)
        for what in ("res", "steel", "oil", "rare"):
            need = rc.get(what, 0)
            if need <= 0:
                continue
            avail = api.stock.get(what, 0) - (40 if what == "res" else 0)
            k = min(k, int(max(0, avail) // need))
        if k > 0:
            r = api.cmd("refit %s" % ",".join(str(i) for i in ids[:k]))
            if r.startswith("ok"):
                return


def _policies(api):
    if api.t % 96 != 36:
        return
    p = api.people or {}
    if (p.get("policies") or {}).get("health") == "public":
        return
    if "public" not in ((p.get("can_choose") or {}).get("health") or []):
        return
    if api.income_by.get("res", 0) < 3 * _num(p.get("health_cost", 0)):
        return
    api.cmd("policy health public")


def _upkeep(api):
    # Bankruptcy is near: send the weakest idle units home (50% manpower back).
    if api.t % 24 != 12:
        return
    b = api.budget or {}
    days = b.get("days_left")
    if b.get("net", 0) >= 0 or days is None or days > UPKEEP_DAYS:
        return
    held = _plan_ids(api)
    weak = [u for u in api.units
            if u["type"] != "rec" and u["id"] not in held
            and not u["fighting"] and not u["path"] and u["str"] < 40]
    weak.sort(key=lambda u: u["str"])
    ids = [str(u["id"]) for u in weak[:8]]
    if ids:
        api.cmd("disband %s" % ",".join(ids))


def _garrison(api):
    if api.t % 24 != 12:
        return
    rest = (api.people or {}).get("restless") or []
    have = [u["id"] for u in api.units if u.get("garrison")]
    api.mem["garr"] = have
    need = min(GARRISON_MAX, len(rest)) - len(have)
    if need <= 0:
        return
    held = _plan_ids(api)
    cand = []
    for u in api.units:
        if u.get("garrison") or u["id"] in held or u["type"] == "rec":
            continue
        if u["path"] or u["fighting"] or u["state"] not in ("ready", "refitting"):
            continue
        cand.append(u)
    cand.sort(key=lambda u: u["str"])
    ids = [u["id"] for u in cand[:need]]
    if not ids:
        return
    r = api.cmd("garrison %s" % ",".join(str(i) for i in ids))
    if r.startswith("ok"):
        api.mem["garr"] = have + ids


def _pools(api, held):
    pools = {}
    for u in api.units:
        if u["id"] in held or u["path"] or u["type"] == "rec" or u.get("garrison"):
            continue
        if u["state"] not in ("ready", "refitting"):
            continue
        if u["str"] < 50 or u["rdy"] < 50 or u["dry"]:
            continue
        pools.setdefault(u["prov"], []).append(u)
    return pools


def _assign(api):
    held = _plan_ids(api) | set(api.mem.get("garr") or [])
    scouts, combat = [], []
    for u in api.units:
        if u["id"] in held or u["path"] or u["front"] or u["expand"] or u["explore"] or u.get("garrison"):
            continue
        if u["state"] not in ("ready", "refitting"):
            continue
        (scouts if u["type"] == "rec" else combat).append(u["id"])
    if scouts and api.unexplored:
        api.cmd("explore %s" % ",".join(str(i) for i in scouts))
    for i in range(0, len(combat), GROUP_SIZE):
        sel = ",".join(str(x) for x in combat[i:i + GROUP_SIZE])
        if api.neutral_border:
            api.cmd("expand %s" % sel)
        else:
            api.cmd("front %s" % sel)


def _p_take(api, ssum, es, tgt_pr, chosen, ndirs):
    m = api.model or {}
    feats = m.get("features")
    if not feats:
        return 0.6 if ssum >= 3.0 * max(1.0, es) else 0.0
    heavy = sum(1 for u in chosen if u["type"] in ("art", "eng", "arm")) / float(len(chosen))
    avg_rdy = sum(u["rdy"] for u in chosen) / float(len(chosen)) / 100.0
    x = {
        "log_ratio": _ln((ssum + 1.0) / (es + 1.0)),
        "terrain_dfn": TERR.get(tgt_pr.get("terrain"), 1.0),
        "fort": float(tgt_pr.get("fort") or 0),
        "city": 1.0 if tgt_pr.get("city") else 0.0,
        "bonus": 0.0,
        "att_rdy": avg_rdy,
        "heavy_share": heavy,
        "dirs": float(ndirs),
    }
    z = m.get("b", 0.0)
    for i, f in enumerate(feats):
        sd = m["std"][i] or 1.0
        z += m["w"][i] * (x.get(f, 0.0) - m["mean"][i]) / sd
    return _sig(z)


def _attack(api):
    t = api.t
    plan = api.mem.get("plan")

    if plan:
        alive = [u for u in api.units if u["id"] in plan["ids"]]
        tgt = plan["tgt"]
        pr = api.provs.get(tgt, {})
        if not alive or t - plan["t0"] > 48 or pr.get("owner") == "me":
            api.mem["plan"] = None
            return
        if not plan.get("go"):
            avg_rdy = sum(u["rdy"] for u in alive) / len(alive)
            waited = t - plan["t0"]
            if (waited >= 12 and avg_rdy >= 70) or (waited >= 18 and avg_rdy >= 55):
                ids = ",".join(str(u["id"]) for u in alive)
                r = api.cmd("move %s P%d" % (ids, tgt))
                if r.startswith("ok"):
                    api.count("attack_launched", 1)
                api.mem["plan"] = None
        return

    if t % 6 != 0 or api.stock.get("res", 0) < 80:
        return

    pools = _pools(api, set(api.mem.get("garr") or []))
    best = None
    for pid, pr in api.provs.items():
        if pr.get("owner") != "enemy":
            continue
        if api.owner_name.get(pid) in api.pacts:
            continue
        e = api.enemy.get(pid)
        if not e:
            continue
        es = e.get("str", 0)
        if (pr.get("fort") or 0) > MAX_FORT_TARGET:
            continue
        srcs = [s for s in pr.get("nbrs", []) if s in pools]
        if not srcs:
            continue
        cand = []
        for s in srcs:
            us = sorted(pools[s], key=lambda u: -u["str"])
            cand.extend(us[:max(0, len(us) - 3)])
        cand.sort(key=lambda u: -u["str"])
        chosen = cand[:MAX_CHOSEN]
        if len(chosen) < MIN_UNITS:
            continue
        ssum = sum(u["str"] for u in chosen)
        ratio = MIN_RATIO if e.get("exact") else MIN_RATIO * 1.5
        if ssum < ratio * max(1.0, es):
            continue
        p = _p_take(api, ssum, es, pr, chosen, len(srcs))
        if p < MIN_P:
            continue
        score = p * min(ssum / max(1.0, es), 6.0)
        if best is None or score > best[0]:
            best = (score, pid, chosen)

    if best is None:
        return
    _, tgt, chosen = best
    ids = ",".join(str(u["id"]) for u in chosen)
    s = "".join("abcdefghij"[int(c)] for c in str(t))
    api.cmd("group k%s %s" % (s, ids))
    r = api.cmd("prepare %s P%d" % (ids, tgt))
    if r.startswith("ok"):
        api.count("attack_planned", 1)
        api.mem["plan"] = {
            "ids": [u["id"] for u in chosen],
            "tgt": tgt,
            "t0": t,
            "go": False,
        }
```

```letters
none
```

```feedback
Recruit refusals dominated the last war ("PN is not your city", 629 times) and api.cities gave no clear answer about which provinces count as a city for recruit. Please list in api.cities exactly the provinces where recruit is accepted, or say in the briefing what makes a province a city. A per-city refusal reason would also help; the current last_refusal text does not say which city or why.
```

REVIEW: standard
