Check-in, year 600. We lost four depots (17-33% of the treasury each), and the only one left, the capital depot at P1347, sits on the front and holds 100% of the purse. Units also pile into two border provinces (P1348: 303 units at 20% strength, morale 0), where they are ground down.

Changes: depots that touch foreign land (exposed, or foreign_dist 1) drop to weight 1 and safe depots rise to weight 3, re-weighted once a day, so the treasury moves off the front. The front order is capped at 40 units per border province, with the rest held in reserve behind the line; the cap is refreshed every 240 h. Research, recruitment, economy and the attack gate stay as they are, since our assaults have failed 0 of 6 and no change there is justified by this war.

```python
RESEARCH = ["farming", "industry", "logistics", "conscription", "drill", "medicine",
            "discipline", "fieldworks", "staffwork", "mining", "inf.weapons",
            "inf.protection", "mot.mobility", "cav.mobility", "mec.protection",
            "art.weapons", "atg.weapons", "arm.weapons", "arm.protection", "art.protection"]
DISC = ["irrigation", "iron_working", "roads", "masonry", "horse_riding", "siege_engines",
        "crop_rotation", "galleys", "pikes_crossbows", "banking", "stirrup", "castles",
        "trebuchet", "sailing", "gunpowder", "vaccination", "public_schooling", "sanitation",
        "steam_power", "matchlock", "rifling", "railways", "fertiliser", "green_revolution",
        "steel_guns", "field_engineering", "grenadiers", "dragoons", "navigation",
        "ships_of_the_line", "ironclads", "combustion", "machine_guns", "tanks", "flight",
        "heavy_artillery", "anti_tank_guns", "hillmen", "bombers", "submarines", "dreadnoughts",
        "mechanisation", "heavy_armour", "rocket_artillery", "assault_rifles", "antibiotics",
        "jet_engines", "carriers", "rocketry", "satellites", "ballistic_missiles",
        "guided_weapons", "composite_armour", "contraception"]
ARMOUR = ("arm", "hvt", "mec")
EXPANDERS = ("cav", "mot", "inf", "mtn")
TDEF = (("plain", 1.0), ("forest", 1.25), ("hill", 1.5), ("mountain", 2.0))
NO_FRONT = ("rec", "eng")
ARMY_PER_PROV = 26
BAD_RETRY = 96
ECO_RETRY = 120
RESERVE = 250
MAX_DEPOTS = 6
FRONT_MAX = 40


def _ids(us):
    return ",".join(str(u["id"]) for u in us)


def _counts(api):
    c = {}
    for u in api.units:
        c[u["type"]] = c.get(u["type"], 0) + 1
    return c


def _land(u):
    return not u.get("at_sea") and u.get("dom", 0) == 0


def _enemy_armour(api):
    n = 0
    for p, e in api.enemy.items():
        ty = e.get("types")
        if isinstance(ty, dict):
            for k, v in ty.items():
                if k in ARMOUR:
                    n += v
        elif isinstance(ty, (list, tuple)):
            n += sum(1 for k in ty if k in ARMOUR)
        elif isinstance(ty, str):
            n += sum(1 for k in ARMOUR if k in ty)
    return n


def _afford(uc, res, mp, st, reserve):
    if not uc:
        return False
    if res < (uc.get("res", 0) or 0) + reserve:
        return False
    if mp < (uc.get("mp", 0) or 0):
        return False
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < (uc.get(k, 0) or 0):
            return False
    return True


def _tdef(terr):
    s = str(terr)
    for k, v in TDEF:
        if s.startswith(k):
            return v
    return 1.0


def _p_take(api, os_, es, tq, bonus, rdy, heavy, dirs):
    mdl = api.model or {}
    if "w" not in mdl or "features" not in mdl:
        return None
    vals = {
        "log_ratio": math.log((os_ + 1.0) / (es + 1.0)),
        "terrain_dfn": _tdef(tq.get("terrain")),
        "fort": float(tq.get("fort") or 0),
        "city": 1.0 if tq.get("city") else 0.0,
        "bonus": bonus / 100.0,
        "att_rdy": rdy / 100.0,
        "heavy_share": heavy,
        "dirs": float(dirs),
    }
    z = mdl["b"]
    for i, n in enumerate(mdl["features"]):
        if n in vals:
            z += mdl["w"][i] * (vals[n] - mdl["mean"][i]) / mdl["std"][i]
    z = max(-30.0, min(30.0, z))
    return 1.0 / (1.0 + math.exp(-z))


def _eval(api, q, attackers):
    if not attackers:
        return None
    e = api.enemy.get(q)
    tq = api.provs.get(q)
    if not e or not tq:
        return None
    es = float(e.get("str") or 0)
    os_ = sum((u.get("str") or 0) * (u.get("rdy") or 0) / 100.0 for u in attackers)
    rdy = sum((u.get("rdy") or 0) for u in attackers) / float(len(attackers))
    bonus = max((u.get("bonus") or 0) for u in attackers)
    heavy = sum(1 for u in attackers if u["type"] in ("art", "eng", "arm")) / float(len(attackers))
    dirs = len(set(u["prov"] for u in attackers))
    fort = float(tq.get("fort") or 0)
    arts = sum(1 for u in attackers if u["type"] == "art")
    p = _p_take(api, os_, es, tq, bonus, rdy, heavy, dirs)
    if p is None:
        z = 0.9 * math.log((os_ + 1.0) / (es + 1.0)) - 1.5 - 0.8 * fort
        p = 1.0 / (1.0 + math.exp(-max(-30.0, min(30.0, z))))
    if fort >= 2 and arts < 3:
        p *= 0.4
    return p, os_, es, arts


def _tree_busy(api):
    for t in (api.tree or {}).values():
        if t and t.get("status") == "researching":
            return True
    return False


def _diplo(api, m):
    # Accept incoming pacts; peace protects the economy we need to research.
    for o in list(api.offers_in):
        if o.get("kind") == "pact":
            try:
                api.cmd("accept %s" % o["id"])
            except Exception:
                pass


def _discover(api, m):
    # The first open discovery in preference order gets a reserve, so recruitment
    # cannot consume the purse before it is affordable.
    m["save"] = 0
    m["disc_started"] = -1
    if api.income <= 0 or _tree_busy(api):
        return
    bad = m.setdefault("bad", {})
    tree = api.tree or {}
    for d in DISC:
        t = tree.get(d)
        if not t or t.get("status") != "open":
            continue
        if api.t - bad.get("d:" + d, -999) < BAD_RETRY:
            continue
        need = (t.get("res_now") or 0) + 40
        if api.res < need:
            m["save"] = need
            return
        if api.cmd("research %s" % d).startswith("ok"):
            m["disc_started"] = api.t
            m["save"] = 0
            return
        bad["d:" + d] = api.t


def _research(api, m):
    if api.income <= 0 or len(api.research) >= 2:
        return
    if m.get("disc_started") == api.t:
        return
    bad = m.setdefault("bad", {})
    active = set(r[0] for r in api.research)
    save = m.get("save", 0)
    for line in RESEARCH:
        if line in active or api.t - bad.get("r:" + line, -999) < BAD_RETRY:
            continue
        t = api.tech.get(line)
        if not t or t.get("status") != "open":
            continue
        cost = t.get("cost")
        if not cost:
            continue
        ok = True
        for k in ("res", "steel", "oil", "rare", "coal", "rubber"):
            need = cost.get(k, 0) or 0
            if k == "res":
                need += 150 + save
            if need and api.stock.get(k, 0) < need:
                ok = False
                break
        if not ok:
            continue
        r = api.cmd("research %s" % line)
        if r.startswith("ok"):
            return
        bad["r:" + line] = api.t


def _people(api, m):
    if api.t - m.get("last_pol", -999) < 96:
        return
    pe = api.people or {}
    ch = pe.get("can_choose") or {}
    pol = pe.get("policies") or {}
    for area, want in (("health", "public"), ("family", "equality")):
        if want in (ch.get(area) or []) and pol.get(area) != want:
            if api.cmd("policy %s %s" % (area, want)).startswith("ok"):
                m["last_pol"] = api.t
                return


def _economy(api, m):
    # Skip provinces whose next level is already being built (last war: 55 refusals
    # from retrying those). Cooldowns still cover other refusals.
    if api.t - m.get("last_eco", -99) < 6:
        return
    bad = m.setdefault("eco_bad", {})
    if len(bad) > 3000:
        bad.clear()
    free = api.res - m.get("save", 0)
    eco = api.economy or {}
    provs = eco.get("provs") or []
    working = set()
    for w in eco.get("works") or []:
        try:
            working.add((str(w[0]), int(w[1])))
        except Exception:
            pass
    st = api.stock
    done = False
    if free >= 400 and st.get("steel", 0) >= 12:
        for p in provs:
            pid = p.get("prov")
            if pid is None or ("infra", int(pid)) in working:
                continue
            inf = p.get("infra", 0) or 0
            if inf >= 3 or not p.get("can_infra"):
                continue
            if st.get("steel", 0) < 6 * (inf + 1):
                continue
            key = "i%s" % pid
            if api.t - bad.get(key, -999) < ECO_RETRY:
                continue
            if api.cmd("build P%d" % pid).startswith("ok"):
                done = True
                break
            bad[key] = api.t
    if not done and free >= 600 and st.get("coal", 0) >= 16:
        for p in provs:
            pid = p.get("prov")
            if pid is None or ("dev", int(pid)) in working:
                continue
            dev = p.get("dev", 0) or 0
            room = p.get("room", 0) or 0
            if dev >= 6 or dev + 1 > room or not p.get("can_dev"):
                continue
            if st.get("coal", 0) < 8 * (dev + 1):
                continue
            key = "d%s" % pid
            if api.t - bad.get(key, -999) < ECO_RETRY:
                continue
            if api.cmd("develop P%d" % pid).startswith("ok"):
                done = True
                break
            bad[key] = api.t
    if done:
        m["last_eco"] = api.t


def _depots(api, m):
    # Spread the treasury: one depot lost took the whole purse. The discovery reserve
    # must not block this (last war it did, and only the capital depot ever stood).
    if api.t - m.get("last_dep", -999) < 24 or api.res < 150:
        return
    deps = set()
    for k in (api.depots or {}).keys():
        try:
            deps.add(int(k))
        except Exception:
            pass
    cap = int(api.capital)
    if cap in deps and not m.get("cap_w"):
        m["cap_w"] = True
        api.cmd("depot P%d 2" % cap)
    if len(deps) >= MAX_DEPOTS:
        return
    cd = api.city_dist or {}
    best = None
    for c in api.cities or []:
        c = int(c)
        if c in deps:
            continue
        pr = api.provs.get(c) or {}
        if not pr.get("supplied"):
            continue
        fd = cd.get(c, cd.get(str(c)))
        if fd is not None and fd <= 2:
            continue
        score = 99 if fd is None else fd
        if best is None or score > best[0]:
            best = (score, c)
    if best and api.cmd("depot P%d 1" % best[1]).startswith("ok"):
        m["last_dep"] = api.t


def _depot_weights(api, m):
    # Treasury stays off the front: a depot touching foreign land gets weight 1,
    # a depot well inside our land gets weight 3. Re-weighted once a day.
    if api.t - m.get("last_w", -999) < 24:
        return
    deps = api.depots or {}
    if len(deps) < 2:
        return
    for k, d in deps.items():
        try:
            pid = int(k)
        except Exception:
            continue
        exposed = bool(d.get("exposed")) or d.get("foreign_dist") == 1
        want = 1 if exposed else 3
        if (d.get("weight") or 0) != want:
            api.cmd("depot P%d %d" % (pid, want))
    m["last_w"] = api.t


def _recruit(api, m):
    if api.t - m.get("last_rec", -99) < 1:
        return
    cities = [int(c) for c in (api.cities or [])]
    if not cities:
        return
    # The capital may be lost: recruit in the capital if it still is a city, else in any other city.
    site = int(api.capital) if int(api.capital) in cities else cities[0]
    bud = api.budget or {}
    net = bud.get("net", 0) or 0
    dl = bud.get("days_left")
    up = bud.get("upkeep_share") or 0
    if net < 0 and dl is not None and dl < 60:
        return
    # Upkeep took 57% of all res last war; stop adding units once it dominates income,
    # unless the purse is large.
    if up > 0.40 and net < 20 and api.res < 20000:
        return
    own = sum(1 for p in api.provs.values() if p.get("owner") == "me")
    cap = ARMY_PER_PROV * max(1, own)
    if len(api.units) >= cap:
        return
    save = m.get("save", 0)
    near = bool(api.border) and bool(api.enemy)
    reserve = RESERVE + (save // 2 if near else save)
    if net < 5 and api.res < 400:
        return
    can = set(api.can_raise or [])
    c = _counts(api)
    nb = len(api.neutral_border)
    armour = _enemy_armour(api)
    exp_want = min(24, 6 + nb // 3)
    res = api.res
    mp = api.mp
    st = dict(api.stock)
    done = 0
    for _ in range(12):
        inf_n = sum(c.get(k, 0) for k in ("inf", "mtn", "mil", "grn"))
        exp_n = c.get("cav", 0) + c.get("mot", 0)
        rich = st.get("steel", 0) >= 120 and st.get("oil", 0) >= 60
        if c.get("rec", 0) < 3 and api.unexplored:
            choice = "rec"
        elif nb and exp_n < exp_want:
            if c.get("cav", 0) < 12 or st.get("oil", 0) < 40:
                choice = "cav"
            else:
                choice = "mot"
        elif c.get("eng", 0) < max(1, inf_n // 15):
            choice = "eng"
        elif armour > 0 and c.get("atg", 0) < max(2, inf_n // 8):
            choice = "atg"
        elif c.get("art", 0) < max(4, inf_n // 5):
            choice = "art"
        elif rich and c.get("mec", 0) < max(4, inf_n // 4):
            choice = "mec"
        elif armour > 0 and c.get("arm", 0) < max(2, inf_n // 8):
            choice = "arm"
        elif c.get("grn", 0) < max(2, inf_n // 6):
            choice = "grn"
        else:
            choice = "inf"
        if choice not in can:
            choice = "inf"
        uc = api.unit_costs.get(choice)
        if not _afford(uc, res, mp, st, reserve):
            if choice != "inf" and _afford(api.unit_costs.get("inf"), res, mp, st, reserve):
                choice = "inf"
                uc = api.unit_costs.get("inf")
            else:
                break
        if not api.cmd("recruit %s P%d" % (choice, site)).startswith("ok"):
            break
        c[choice] = c.get(choice, 0) + 1
        res -= (uc.get("res", 0) or 0)
        mp -= (uc.get("mp", 0) or 0)
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - (uc.get(k, 0) or 0)
        done += 1
    if done:
        m["last_rec"] = api.t


def _refit(api, m):
    if not api.old_units or api.t - m.get("last_refit", -99) < 6:
        return
    rc = api.refit_cost or {}
    st = dict(api.stock)
    res = api.res - 300 - m.get("save", 0)
    take = []
    for u in api.units:
        if not u.get("old") or not u.get("can_refit") or not _land(u):
            continue
        if u.get("path") or u.get("state") not in ("ready", "refitting"):
            continue
        cst = rc.get(u["type"]) or {}
        r_need = cst.get("res", 0) or 0
        if res - r_need < 0:
            continue
        ok = True
        for k in ("steel", "oil", "rare"):
            if st.get(k, 0) - (cst.get(k, 0) or 0) < 0:
                ok = False
                break
        if not ok:
            continue
        take.append(u)
        res -= r_need
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - (cst.get(k, 0) or 0)
        if len(take) >= 80:
            break
    if take and api.cmd("refit %s" % _ids(take)).startswith("ok"):
        m["last_refit"] = api.t


def _deploy(api, m):
    units = api.units
    border = api.border
    scouts = [u for u in units if u["type"] == "rec" and not u.get("explore")
              and not u.get("path") and _land(u)]
    if scouts and api.unexplored:
        api.cmd("explore %s" % _ids(scouts[:3]))
    nb = list(api.neutral_border)
    if nb:
        want = min(24, len(nb) + 6)
        cur = [u for u in units if u.get("expand")]
        if len(cur) < want:
            cand = [u for u in units if u["type"] in EXPANDERS and _land(u)
                    and not u.get("expand") and not u.get("explore")
                    and not u.get("path") and u.get("state") == "ready"
                    and (u.get("str") or 0) >= 40
                    and u.get("plan", -1) in (-1, None)
                    and (not u.get("front") or u["prov"] not in border)]
            cand.sort(key=lambda u: (0 if u["type"] == "cav" else 1, -(u.get("str") or 0)))
            pick = cand[: want - len(cur)]
            if pick:
                api.cmd("expand %s" % _ids(pick))
    idle = [u for u in units if _land(u) and not u.get("path") and not u.get("front")
            and not u.get("expand") and not u.get("explore")
            and u["type"] not in NO_FRONT
            and u.get("state") in ("ready", "refitting")
            and u.get("plan", -1) in (-1, None)]
    if nb:
        idle = [u for u in idle if u["type"] not in EXPANDERS]
    if idle:
        api.cmd("front " + _ids(idle))


def _front_cap(api, m):
    # Keep the border from filling with one blob: at most FRONT_MAX front units per
    # border province, the rest wait one step behind the line as a reserve.
    if api.t - m.get("last_cap", -999) < 240:
        return
    fu = [u for u in api.units if u.get("front") and _land(u)]
    if len(fu) < 2 * FRONT_MAX:
        return
    m["last_cap"] = api.t
    api.cmd("front %s max%d" % (_ids(fu), FRONT_MAX))


def _engineers(api, m):
    border = api.border
    ft = m.setdefault("fort_t", {})
    if len(ft) > 3000:
        ft.clear()
    want = min(3, api.fort_cap or 1)
    for u in api.units:
        if u["type"] != "eng" or u.get("path") or u.get("state") == "digging" or not _land(u):
            continue
        uid = str(u["id"])
        if api.t - ft.get(uid, -999) < BAD_RETRY:
            continue
        if u["prov"] in border:
            if (api.provs.get(u["prov"], {}).get("fort") or 0) < want:
                api.cmd("fortify %d" % u["id"])
                ft[uid] = api.t
        else:
            best = None
            for pid in border:
                f = api.provs.get(pid, {}).get("fort") or 0
                if f >= want:
                    continue
                if best is None or f < best[0]:
                    best = (f, pid)
            if best:
                api.cmd("move %d P%d" % (u["id"], best[1]))
                ft[uid] = api.t


def _attack(api, m):
    t = api.t
    prep = m.setdefault("prep", {})
    units = api.units
    pacts = api.pacts or {}
    for key in list(prep.keys()):
        tgt = int(key)
        waited = t - prep[key]
        pl = [u for u in units if u.get("plan") == tgt]
        if not pl:
            if waited > 2:
                del prep[key]
            continue
        ev = _eval(api, tgt, pl)
        if ev is None:
            continue
        p = ev[0]
        mean_rdy = sum((u.get("rdy") or 0) for u in pl) / float(len(pl))
        bonus = max((u.get("bonus") or 0) for u in pl)
        ratio_ok = ev[1] >= 3.0 * max(1.0, ev[2])
        if waited >= 6 and p >= 0.8 and ratio_ok and len(pl) >= 6 and mean_rdy >= 65 and (bonus >= 20 or waited >= 12):
            api.cmd("move %s P%d" % (_ids(pl), tgt))
            del prep[key]
        elif waited >= 30 or (p < 0.5 and waited >= 6) or mean_rdy < 45:
            api.cmd("hold %s" % _ids(pl))
            del prep[key]
    if len(prep) >= 2:
        return
    avail = {}
    for u in units:
        if not _land(u) or u["type"] in NO_FRONT or u.get("expand") or u.get("explore") or u.get("path"):
            continue
        if u.get("plan", -1) not in (-1, None):
            continue
        if (u.get("str") or 0) < 60 or (u.get("rdy") or 0) < 65:
            continue
        if u.get("state") != "ready" or u.get("dry"):
            continue
        avail.setdefault(u["prov"], []).append(u)
    best = None
    for pid in list(api.border.keys()):
        p0 = api.provs.get(pid)
        if not p0:
            continue
        for q in p0.get("nbrs", []):
            if str(q) in prep:
                continue
            tq = api.provs.get(q)
            if not tq or tq.get("owner") != "enemy":
                continue
            if api.owner_name.get(q) in pacts:
                continue
            # Attack only on enemy strength we have seen exactly (next to our units).
            if not (api.enemy.get(q) or {}).get("exact"):
                continue
            cand = []
            seen = set()
            for r in tq.get("nbrs", []):
                for u in avail.get(r, []):
                    if u["id"] not in seen:
                        seen.add(u["id"])
                        cand.append(u)
            if len(cand) < 6:
                continue
            fort = tq.get("fort") or 0
            arts = sum(1 for u in cand if u["type"] == "art")
            if fort >= 3 and arts < 4:
                continue
            ev = _eval(api, q, cand)
            if ev is None:
                continue
            p = ev[0]
            if p < 0.8 or ev[1] < 3.0 * max(1.0, ev[2]):
                continue
            if best is None or p > best[0]:
                best = (p, q, cand)
    if best:
        _, q, cand = best
        if api.cmd("prepare %s P%d" % (_ids(cand), q)).startswith("ok"):
            prep[str(q)] = t


def tick(api):
    m = api.mem
    m["n"] = m.get("n", 0) + 1
    for fn in (_diplo, _discover, _research, _people, _economy, _depots, _depot_weights,
               _recruit, _refit, _deploy, _front_cap, _engineers, _attack):
        try:
            fn(api, m)
        except Exception:
            pass
```
