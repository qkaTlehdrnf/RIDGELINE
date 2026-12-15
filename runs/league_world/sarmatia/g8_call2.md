Reasoning: The step-in decision is to stop offensive moves and pull exposed units back until supply and treasury recover. The current file ignores that: it keeps preparing assaults, and it never opens a second depot because the depot is never "hot" (load 24/60). So the whole treasury (3365 res, 1851 steel, 1479 oil) sits in one depot. This file pauses offense for 30 days and resumes it only with at least 2 depots and 1000 res. It retreats border units that face more than twice their strength, and keeps retreated units out of the front order while they sit at the depot. A second depot is opened whenever only one stands. Everything else is kept from the current file.

```python
DISC_ORDER = [
    "iron_working", "roads", "irrigation", "horse_riding", "masonry", "siege_engines",
    "pikes_crossbows", "crop_rotation", "stirrup", "galleys", "hillmen",
    "trebuchet", "castles", "sailing", "gunpowder", "banking", "matchlock",
    "steam_power", "rifling", "field_engineering", "steel_guns", "railways",
    "machine_guns", "combustion", "tanks", "anti_tank_guns", "heavy_artillery",
    "flight", "grenadiers", "dragoons", "ironclads", "mechanisation",
    "assault_rifles", "heavy_armour", "rocket_artillery", "navigation",
    "ships_of_the_line", "submarines", "dreadnoughts", "bombers", "jet_engines",
    "carriers", "composite_armour", "rocketry", "satellites", "guided_weapons",
    "ballistic_missiles",
]

GEN_LINES = ["farming", "conscription", "industry", "medicine", "staffwork",
             "fieldworks", "drill", "discipline", "logistics", "mining",
             "drilling", "refining"]
TYPE_LINE_TYPES = ["inf", "art", "arm", "cav", "mot", "mec", "hvt", "mil",
                   "grn", "eng", "atg", "mtn", "rec"]

MIX = {
    "inf": 0.26, "mil": 0.04, "rec": 0.01, "cav": 0.05, "mtn": 0.04,
    "art": 0.12, "eng": 0.05, "arm": 0.06, "mot": 0.04, "atg": 0.05,
    "grn": 0.04, "hvt": 0.03, "mec": 0.04, "rkt": 0.02,
}

RES_KEEP = 400
UPKEEP_CAP = 0.25
RECRUIT_MIN_NET = 4
TRIM_SHARE = 0.6
TRIM_EVERY = 36
TRIM_MAX = 10
PREP_HOURS = 8
MAX_PREP = 2
MIN_ATTACK_STR = 300
PACT_EVERY = 60
PACT_HOURS = 168
ACCESS_EVERY = 480
DEPOT_EVERY = 24
MAX_DEPOTS = 4
DEPOT_MIN_FOREIGN = 8
DEPOT_WEIGHT = 0.1
ECO_EVERY = 12
REFIT_KEEP_RES = 300
REFIT_MAX_PER_TICK = 40
BLOCK_HOURS = 48
BASE_NEED = 5.0
PAUSE_HOURS = 720
MIN_DEPOTS_SAFE = 2
RETREAT_RATIO = 2.0
OFFENSE_MIN_RES = 1000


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


def _depot_prov(api):
    if not api.depots:
        return None
    return max(api.depots.items(), key=lambda kv: kv[1].get("share", 0) or 0)[0]


def _offense_ok(api, m):
    # Step-in: no new offensive moves for PAUSE_HOURS, and then only with a
    # second depot and a treasury that can carry a war.
    if "pause_until" not in m:
        m["pause_until"] = api.t + PAUSE_HOURS
    if api.t < m["pause_until"]:
        return False
    return len(api.depots) >= MIN_DEPOTS_SAFE and api.res >= OFFENSE_MIN_RES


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
    near = _neighbour_factions(api)
    for o in list(api.offers_in):
        try:
            kind = o.get("kind")
            oid = o.get("id")
            frm = o.get("frm")
            if kind == "pact":
                hours = o.get("hours")
                if frm in near and (hours is None or hours > 168):
                    api.cmd("reject %s" % oid)
                else:
                    api.cmd("accept %s" % oid)
            elif kind == "alliance":
                if frm in near:
                    api.cmd("reject %s" % oid)
                else:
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
    near = _neighbour_factions(api)
    for f in api.met:
        if f in api.pacts or f in near:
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
    if len(active) >= 2:
        return
    disc_running = any(d in api.tree for d in active)
    if not disc_running:
        nxt = None
        for d in DISC_ORDER:
            if d in api.known:
                continue
            v = api.tree.get(d)
            if isinstance(v, dict) and v.get("status") == "open":
                nxt = d
                break
        if nxt is not None:
            need = float(api.tree[nxt].get("res_now") or 0)
            if api.res >= need + 40:
                api.cmd("research " + nxt)
            return
    if any(a not in api.tree for a in active):
        return
    # upgrades only from a clear surplus
    if api.res < 600:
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
                and api.res >= cost.get("res", 0) + 400:
            if api.cmd("research " + line).startswith("ok"):
                return


def _economy(api, m):
    if api.t - m.get("last_eco", -10000) < ECO_EVERY:
        return
    eco = api.economy if isinstance(api.economy, dict) else {}
    works = eco.get("works") or []
    if len(works) >= 2:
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
        if r.get("can_dev") and (r.get("dev") or 0) + 1 <= (r.get("room") or 0) and api.res >= 250:
            if api.cmd("develop P%d" % p).startswith("ok"):
                m["last_eco"] = api.t
                _count(api, "develop_ok")
                return
        if r.get("can_infra") and (r.get("infra") or 0) < 2 \
                and (r.get("agg") or 0) >= 1.1 and api.res >= 250:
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


def _depots(api, m):
    # Depots hold the treasury and are the first thing lost when a front
    # breaks. Keep the purse in the capital depot, and always keep a second
    # depot well inside our own land; add more only when the existing ones are hot.
    if len(api.depots) <= 1 and api.t >= 48 and not m.get("alarm_sent") \
            and api.calls_left > 0:
        m["alarm_sent"] = True
        api.call_home("Down to %d depot(s) at hour %d; treasury at risk, please review."
                      % (len(api.depots), api.t))
        return
    if api.t - m.get("last_depot", -10000) < DEPOT_EVERY:
        return
    if api.res < 200 or len(api.depots) >= MAX_DEPOTS:
        return
    hot = len(api.depots) < MIN_DEPOTS_SAFE
    for d in api.depots.values():
        cap = d.get("capacity", 0) or 0
        if cap and (d.get("load", 0) or 0) >= 0.5 * cap:
            hot = True
            break
    if not hot:
        return
    m["last_depot"] = api.t
    border = set(api.border)
    cands = []
    for p, pr in api.provs.items():
        if p in api.depots or p in border:
            continue
        if pr.get("owner") != "me" or not pr.get("supplied"):
            continue
        d = _steps_to_foreign(api, p)
        if d is not None and d < DEPOT_MIN_FOREIGN:
            continue
        cands.append(p)
    if not cands:
        return

    def interior(p):
        nbs = api.provs.get(p, {}).get("nbrs", [])
        return sum(1 for nb in nbs if api.provs.get(nb, {}).get("owner") == "me")

    cands.sort(key=lambda p: -interior(p))
    for p in cands[:6]:
        near = 99
        for d in api.depots:
            dp = api.path(d, p)
            if dp:
                near = min(near, len(dp))
        if near >= 4:
            if api.cmd("depot P%d %s" % (p, DEPOT_WEIGHT)).startswith("ok"):
                _count(api, "depot_opened")
            return


def _recruit(api, m):
    if api.res < 150:
        return
    b = api.budget if isinstance(api.budget, dict) else {}
    net = b.get("net_after_training", b.get("net", api.income))
    if net is None:
        net = api.income
    share = b.get("upkeep_share", 0) or 0
    if share > UPKEEP_CAP:
        return
    if net < RECRUIT_MIN_NET:
        return
    upk = b.get("upkeep_per_unit", {}) or {}
    cities = _cities(api)
    if not cities:
        return
    blk = m.setdefault("block", {})
    mix = {}
    for typ, s in MIX.items():
        if typ in api.costs and s > 0 and blk.get(typ, -1) <= api.t:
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


def _retreat(api, m):
    # While offense is paused, pull back border provinces that face more than
    # RETREAT_RATIO times their own strength to the depot province.
    if _offense_ok(api, m):
        return
    dep = _depot_prov(api)
    if dep is None:
        return
    for pid in list(api.border):
        if pid == dep:
            continue
        pr = api.provs.get(pid, {})
        if pr.get("owner") != "me":
            continue
        ours = [u for u in api.units if u["prov"] == pid and not u["path"]
                and u.get("dom", 0) == 0 and u["type"] != "rec"]
        if not ours:
            continue
        mine = sum(u["str"] for u in ours)
        seen = 0.0
        for nb in pr.get("nbrs", []):
            e = api.enemy.get(nb)
            if e:
                seen += float(e.get("str", 0) or 0)
        if seen > RETREAT_RATIO * max(1.0, mine):
            if api.cmd("move @P%d P%d" % (pid, dep)).startswith("ok"):
                _count(api, "retreat_ok")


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
    if not _offense_ok(api, m):
        # units resting at the depot after a pull-back stay there, out of the front order
        dep = _depot_prov(api)
        rest = [u for u in rest if u["prov"] != dep]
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
    return req * margin


def _attack(api, m):
    prep = m.setdefault("prep", {})
    if not _offense_ok(api, m):
        for pid in list(prep.keys()):
            api.cmd("hold @P%d" % pid)
        prep.clear()
        return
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
    for f in (_diplo, _pact_offers, _access, _research, _economy, _refit,
              _depots, _recruit, _trim, _retreat, _attack, _assign):
        try:
            f(api, m)
        except Exception:
            pass
```
