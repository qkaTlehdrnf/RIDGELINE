Last war ended in the ancient age with 4 discoveries. The log shows 57 refused "research: all N research slots are busy" commands: upgrade lines filled both slots, so discoveries never started. _research also stopped at the first unknown discovery instead of taking the next open one. This revision keeps one slot for discoveries: a discovery is always started when one is open and affordable, and upgrade lines only take the second slot while a discovery runs or when no open discovery is waiting for resources. Discoveries are checked with api.discovery, which says what the scholars are working on. Everything else (pacts, access, expansion, depots, forts, refits, attack rules) is unchanged, since the record shows the army held its ground well (readiness and contact were sound), and the losses came from the stalled tree and the depot losses.

```python
DISC_ORDER = [
    "iron_working", "roads", "irrigation", "horse_riding", "masonry", "siege_engines",
    "galleys", "pikes_crossbows", "crop_rotation", "stirrup", "hillmen",
    "trebuchet", "castles", "sailing", "banking", "gunpowder", "matchlock",
    "steam_power", "sanitation", "vaccination", "rifling", "field_engineering",
    "steel_guns", "railways", "machine_guns", "combustion", "tanks",
    "anti_tank_guns", "heavy_artillery", "flight", "grenadiers", "dragoons",
    "ironclads", "mechanisation", "assault_rifles", "heavy_armour",
    "rocket_artillery", "navigation", "ships_of_the_line", "submarines",
    "dreadnoughts", "bombers", "jet_engines", "carriers", "composite_armour",
    "rocketry", "satellites", "guided_weapons", "ballistic_missiles",
]

GEN_LINES = ["farming", "conscription", "industry", "medicine", "fieldworks",
             "drill", "discipline", "logistics", "mining", "drilling",
             "refining", "staffwork"]
TYPE_LINE_TYPES = ["inf", "mil", "cav", "art", "eng", "atg", "mtn"]

MIX = {
    "inf": 0.40, "mil": 0.06, "rec": 0.02, "cav": 0.06, "mtn": 0.04,
    "art": 0.12, "eng": 0.06, "arm": 0.04, "mot": 0.03, "atg": 0.05,
    "grn": 0.03, "hvt": 0.02, "mec": 0.03, "rkt": 0.02,
}

RES_KEEP = 300
UPKEEP_CAP = 0.2
RECRUIT_MIN_NET = 6
TRIM_SHARE = 0.6
TRIM_EVERY = 36
TRIM_MAX = 10
PREP_HOURS = 8
MAX_PREP = 1
ATTACK_MULT = 2.0
MIN_ATTACK_STR = 400
PACT_EVERY = 60
PACT_HOURS = 168
ACCESS_EVERY = 480
ECO_EVERY = 12
FORT_EVERY = 48
FORT_MAX = 6
REFIT_KEEP_RES = 400
REFIT_MAX_PER_TICK = 30
BLOCK_HOURS = 48
BASE_NEED = 5.0
DEPOT_EVERY = 48
DEPOT_MAX = 4
DEPOT_MIN_DIST = 3


def _count(api, name):
    try:
        api.count(name)
    except Exception:
        pass


def _steps_to_foreign(api, p):
    cd = api.city_dist if isinstance(api.city_dist, dict) else {}
    return cd.get(p)


def _neighbour_factions(api):
    names = set()
    for p in api.border:
        pr = api.provs.get(p, {})
        for nb in pr.get("nbrs", []):
            o = api.owner_name.get(nb)
            if o:
                names.add(o)
    return names


def _cities(api):
    border = set(api.border)
    out = []
    for p, pr in api.provs.items():
        if pr.get("owner") == "me" and pr.get("city"):
            d = _steps_to_foreign(api, p)
            if d is not None and d < 2:
                continue
            if pr.get("supplied") is False:
                continue
            out.append(p)
    out.sort(key=lambda p: (1 if p in border else 0, 0 if p == api.capital else 1))
    return out


def _reserve(api):
    running = [r[0] for r in api.research]
    for d in DISC_ORDER:
        if d in api.known:
            continue
        if d in running:
            return 0.0
        v = api.tree.get(d)
        if isinstance(v, dict) and v.get("status") == "open":
            return float(v.get("res_now") or 0)
    return 0.0


def _can_give(api, want):
    for k, v in (want or {}).items():
        have = api.mp if k == "mp" else api.stock.get(k, 0)
        if have < v:
            return False
    return True


def _diplo(api, m):
    w = {"res": 1.0, "mp": 1.0, "steel": 0.5, "oil": 1.0, "rare": 1.5,
         "coal": 0.5, "rubber": 1.0}
    for o in list(api.offers_in):
        try:
            kind = o.get("kind")
            oid = o.get("id")
            if kind in ("pact", "alliance"):
                api.cmd("accept %s" % oid)
            elif kind in ("trade", "supply"):
                if not _can_give(api, o.get("you_give")):
                    api.cmd("reject %s" % oid)
                    continue
                give = sum(w.get(k, 1.0) * v for k, v in (o.get("you_give") or {}).items())
                get = sum(w.get(k, 1.0) * v for k, v in (o.get("they_give") or {}).items())
                if get >= give:
                    api.cmd("accept %s" % oid)
                else:
                    api.cmd("reject %s" % oid)
        except Exception:
            pass


def _pact_offers(api, m):
    if api.t - m.get("last_pact", -10000) < PACT_EVERY:
        return
    m["last_pact"] = api.t
    for f in api.met:
        if f in api.pacts:
            continue
        api.cmd("offer %s pact %d" % (f, PACT_HOURS))


def _access(api, m):
    sent = m.setdefault("access_t", {})
    near = _neighbour_factions(api)
    for f in list(api.pacts.keys()):
        if f not in near:
            continue
        if api.t - sent.get(f, -10000) < ACCESS_EVERY:
            continue
        sent[f] = api.t
        api.cmd("offer %s access" % f)


def _research(api, m):
    active = [r[0] for r in api.research]
    disc_running = api.discovery is not None
    waiting = False
    if not disc_running:
        for d in DISC_ORDER:
            if d in api.known:
                continue
            v = api.tree.get(d)
            if not (isinstance(v, dict) and v.get("status") == "open"):
                continue
            need = float(v.get("res_now") or 0)
            if api.res >= need + 40:
                if api.cmd("research " + d).startswith("ok"):
                    return
            waiting = True
            break
    if len(active) >= 2 or api.res < 900:
        return
    if waiting:
        return
    lines = list(GEN_LINES)
    for typ in TYPE_LINE_TYPES:
        for suf in ("weapons", "protection", "mobility"):
            lines.append(typ + "." + suf)
    for line in lines:
        info = api.tech.get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        if all(api.stock.get(k, 0) >= v + 30 for k, v in cost.items()) \
                and api.res >= cost.get("res", 0) + 600:
            if api.cmd("research " + line).startswith("ok"):
                return


def _depots(api, m):
    # Keep more than one depot: the treasury sits in the depots, and losing
    # the only one ends the war (last war: 16209 res lost at once).
    if api.t - m.get("last_depot", -10000) < DEPOT_EVERY:
        return
    m["last_depot"] = api.t
    dep = api.depots if isinstance(api.depots, dict) else {}
    if len(dep) >= DEPOT_MAX:
        return
    if api.res < 150 + RES_KEEP:
        return
    cd = api.city_dist if isinstance(api.city_dist, dict) else {}
    for p in _cities(api):
        if p in dep or p == api.capital:
            continue
        d = cd.get(p)
        if d is not None and d < DEPOT_MIN_DIST:
            continue
        if api.cmd("depot P%d" % p).startswith("ok"):
            _count(api, "depot_ok")
        return


def _economy(api, m):
    if api.t - m.get("last_eco", -10000) < ECO_EVERY:
        return
    eco = api.economy if isinstance(api.economy, dict) else {}
    works = eco.get("works") or []
    if len(works) >= 2:
        return
    spare = api.res - _reserve(api) - 300
    if spare < 250:
        return
    busy = set()
    for w in works:
        try:
            busy.add(w[1])
        except Exception:
            pass
    border = set(api.border)
    for r in eco.get("provs") or []:
        if not isinstance(r, dict):
            continue
        p = r.get("prov")
        if p is None or p in border or p in busy:
            continue
        if r.get("can_dev") and (r.get("dev") or 0) + 1 <= (r.get("room") or 0):
            if api.cmd("develop P%d" % p).startswith("ok"):
                m["last_eco"] = api.t
                _count(api, "develop_ok")
                return
        if r.get("can_infra") and (r.get("infra") or 0) < 2 \
                and (r.get("agg") or 0) >= 1.1:
            if api.cmd("build P%d" % p).startswith("ok"):
                m["last_eco"] = api.t
                _count(api, "build_ok")
                return


def _refit(api, m):
    spare = api.res - REFIT_KEEP_RES - _reserve(api)
    if spare < 150 or api.old_units <= 0:
        return
    cands = [u for u in api.units
             if u.get("old") and u.get("can_refit")
             and not u["fighting"] and not u["path"]
             and u["state"] in ("ready", "shaken")]
    if not cands:
        return
    budget = spare
    stock = dict(api.stock)
    chosen = []
    for u in cands:
        rc = api.refit_cost.get(u["type"], {})
        if rc.get("res", 0) > budget:
            continue
        if any(rc.get(k, 0) > stock.get(k, 0) for k in ("steel", "oil", "rare")):
            continue
        budget -= rc.get("res", 0)
        for k in ("steel", "oil", "rare"):
            stock[k] = stock.get(k, 0) - rc.get(k, 0)
        chosen.append(u["id"])
        if len(chosen) >= REFIT_MAX_PER_TICK:
            break
    if chosen:
        api.cmd("refit " + ",".join(str(i) for i in chosen))


def _recruit(api, m):
    if api.res < 150:
        return
    b = api.budget if isinstance(api.budget, dict) else {}
    net = b.get("net_after_training", b.get("net", api.income))
    if net is None:
        net = api.income
    share = b.get("upkeep_share", 0) or 0
    if share > UPKEEP_CAP or net < RECRUIT_MIN_NET:
        return
    upk = b.get("upkeep_per_unit", {}) or {}
    cities = _cities(api)
    if not cities:
        return
    blk = m.setdefault("block", {})
    mix = {}
    for typ, s in MIX.items():
        if typ in api.costs and blk.get(typ, -1) <= api.t:
            mix[typ] = s
    if not mix:
        return
    S = sum(mix.values())
    counts = {}
    for u in api.units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    total_now = len(api.units)
    res = api.res
    mp = api.mp
    stock = dict(api.stock)
    floor = RES_KEEP + _reserve(api)
    proj = net
    for _ in range(4):
        total = total_now + 1
        best = None
        bd = -1e9
        for typ, s in mix.items():
            rc, mc = api.costs[typ]
            if rc > res - floor or mc > mp:
                continue
            uc = api.unit_costs.get(typ, {})
            if any(uc.get(k, 0) > stock.get(k, 0) for k in ("steel", "oil", "rare")):
                continue
            d = (s / S) * total - counts.get(typ, 0)
            if d > bd:
                bd = d
                best = typ
        if best is None:
            return
        up = float(upk.get(best, 0.05) or 0.05)
        if proj - up < RECRUIT_MIN_NET:
            return
        done = False
        for city in cities[:4]:
            r = api.cmd("recruit %s 1 P%d" % (best, city))
            if r.startswith("ok"):
                done = True
                break
            if any(k in r for k in ("steel", "oil", "rare")):
                blk[best] = api.t + BLOCK_HOURS
                return
        if not done:
            return
        rc, mc = api.costs[best]
        res -= rc
        mp -= mc
        proj -= up
        uc = api.unit_costs.get(best, {})
        for k in ("steel", "oil", "rare"):
            stock[k] = stock.get(k, 0) - uc.get(k, 0)
        counts[best] = counts.get(best, 0) + 1
        total_now += 1


def _fort(api, m):
    if api.t - m.get("last_fort", -10000) < FORT_EVERY:
        return
    m["last_fort"] = api.t
    cap = api.fort_cap or 0
    if cap < 1:
        return
    n = 0
    for p in api.border:
        pr = api.provs.get(p, {})
        if pr.get("owner") != "me" or int(pr.get("fort", 0) or 0) >= cap:
            continue
        here = [u for u in api.units
                if u["prov"] == p and not u["path"] and u.get("dom", 0) == 0]
        if not here:
            continue
        api.cmd("fortify @P%d" % p)
        _count(api, "fortify_ok")
        n += 1
        if n >= FORT_MAX:
            break


def _trim(api, m):
    b = api.budget if isinstance(api.budget, dict) else {}
    share = b.get("upkeep_share", 0) or 0
    net = b.get("net", 0) or 0
    if share < TRIM_SHARE or net >= 0:
        return
    if api.t - m.get("last_trim", -10000) < TRIM_EVERY:
        return
    m["last_trim"] = api.t
    idle = [u for u in api.units
            if not u["path"] and not u["front"] and not u["expand"]
            and not u["explore"] and not u["garrison"] and not u["fighting"]
            and u["type"] in ("mil", "rec", "inf") and u["str"] < 60
            and u.get("dom", 0) == 0]
    if not idle:
        return
    idle.sort(key=lambda u: u["str"])
    ids = [str(u["id"]) for u in idle[:TRIM_MAX]]
    if api.cmd("disband " + ",".join(ids)).startswith("ok"):
        _count(api, "trim_ok")


def _ids(us):
    return ",".join(str(u["id"]) for u in us)


def _assign(api, m):
    idle = [
        u for u in api.units
        if not u["path"] and not u["front"] and not u["expand"]
        and not u["explore"] and not u["fighting"] and u["state"] == "ready"
    ]
    if not idle:
        return
    scouts = [u for u in idle if u["type"] == "rec"]
    rest = [u for u in idle if u["type"] != "rec"]
    if scouts:
        keep = scouts[:max(1, len(scouts) // 2)]
        if api.cmd("explore " + _ids(keep)).startswith("ok"):
            _count(api, "explore_scouts")
    if not rest:
        return
    explorers = [u for u in api.units if u["explore"]]
    if not api.neutral_border and api.unexplored and len(explorers) < 2:
        inf = [u for u in rest if u["type"] == "inf"] or rest
        pick = inf[0]
        if api.cmd("explore %d" % pick["id"]).startswith("ok"):
            _count(api, "explore_inf")
        rest = [u for u in rest if u["id"] != pick["id"]]
    if not rest:
        return
    if api.neutral_border:
        share = max(1, (len(rest) * 3) // 5)
        half = rest[:share]
        if api.cmd("expand " + _ids(half)).startswith("ok"):
            _count(api, "expand_units")
        rest = rest[share:]
    if rest:
        ids = _ids(rest)
        api.cmd("front " + ids)
        if m.get("line_init"):
            api.cmd("group line + " + ids)
        elif api.cmd("group line " + ids).startswith("ok"):
            m["line_init"] = True


def _ratio(api, us, tgt):
    e = api.enemy.get(tgt)
    if not e or not us:
        return 0.0
    att = sum(u["str"] for u in us)
    return att / max(1.0, float(e.get("str", 0) or 0))


def _need(api, tgt):
    pr = api.provs.get(tgt, {})
    fort = int(pr.get("fort", 0) or 0)
    req = BASE_NEED + 0.8 * fort
    t = str(pr.get("terrain", "")).lower()
    if t.startswith(("hill", "mount", "mtn")):
        req += 0.7
    e = api.enemy.get(tgt, {})
    if not e.get("exact"):
        req += 0.5
    margin = 2.5 if fort >= 2 else 2.0
    return req * margin * ATTACK_MULT


def _attack(api, m):
    prep = m.setdefault("prep", {})
    t = api.t
    by_prov = {}
    for u in api.units:
        if u["path"] or u["type"] == "rec" or u.get("dom", 0) != 0:
            continue
        by_prov.setdefault(u["prov"], []).append(u)

    for pid, (tgt, t0) in list(prep.items()):
        if pid not in by_prov or api.provs.get(tgt, {}).get("owner") == "me":
            del prep[pid]
            continue
        if t - t0 >= PREP_HOURS:
            us = [u for u in by_prov[pid] if u["rdy"] >= 70 and not u["fighting"]]
            att = sum(u["str"] for u in us)
            if _ratio(api, us, tgt) >= _need(api, tgt) and att >= MIN_ATTACK_STR:
                if api.cmd("move @P%d P%d" % (pid, tgt)).startswith("ok"):
                    _count(api, "assault_launch")
            else:
                api.cmd("hold @P%d" % pid)
                _count(api, "assault_called_off")
            del prep[pid]

    if len(prep) >= MAX_PREP:
        return
    busy = set(prep.keys()) | set(v[0] for v in prep.values())
    cands = []
    for pid, us in by_prov.items():
        if pid in prep:
            continue
        pr = api.provs.get(pid)
        if not pr:
            continue
        ready = [u for u in us if u["rdy"] >= 70 and u["str"] >= 40
                 and u["state"] in ("ready", "defending") and not u["fighting"]]
        if sum(u["str"] for u in ready) < MIN_ATTACK_STR:
            continue
        for nb in pr.get("nbrs", []):
            if nb not in api.enemy or nb in busy:
                continue
            if api.owner_name.get(nb) in api.pacts:
                continue
            pn = api.provs.get(nb, {})
            if pn.get("owner") == "me":
                continue
            ratio = _ratio(api, ready, nb)
            if ratio >= _need(api, nb):
                cands.append((ratio, pid, nb))
    used = set()
    for ratio, pid, nb in sorted(cands, key=lambda c: c[0], reverse=True):
        if len(prep) >= MAX_PREP:
            break
        if pid in used or nb in used:
            continue
        if api.cmd("prepare @P%d P%d" % (pid, nb)).startswith("ok"):
            prep[pid] = (nb, t)
            used.add(pid)
            used.add(nb)
            _count(api, "prepare_ok")


def tick(api):
    m = api.mem
    for f in (_diplo, _pact_offers, _access, _research, _depots, _recruit, _fort,
              _economy, _refit, _trim, _attack, _assign):
        try:
            f(api, m)
        except Exception:
            pass
```

REVIEW: standard
