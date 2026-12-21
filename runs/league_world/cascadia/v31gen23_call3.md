Reasoning: The realm is at peace, every pact holds, the front is quiet and well supplied, and research is limited by time, not money. The weak spot is the purse: 74k res sits idle while income is only +27/day. The new file keeps everything else the same and puts the hoard to work on the land. It allows up to 20 works at once when rich (it was 8). It skips cut-off provinces, which were the cause of the 90 refused develop and build orders. It also develops supplied provinces still at development 0 where their people can work a level, and it buys coal when stocks run low so development does not stall. Recruiting, diplomacy and the garrison logic are unchanged.

```python
PRIO = ["irrigation", "roads", "masonry", "galleys", "iron_working", "horse_riding", "siege_engines",
        "crop_rotation", "castles", "sailing", "pikes_crossbows", "trebuchet", "stirrup", "hillmen",
        "banking", "navigation", "gunpowder", "matchlock", "dragoons", "grenadiers", "ships_of_the_line",
        "steam_power", "rifling", "vaccination", "sanitation", "public_schooling", "railways", "steel_guns",
        "field_engineering", "ironclads", "fertiliser", "machine_guns", "combustion", "heavy_artillery",
        "tanks", "anti_tank_guns", "flight", "dreadnoughts", "submarines", "bombers", "assault_rifles",
        "antibiotics", "green_revolution", "mechanisation", "rocket_artillery", "heavy_armour",
        "jet_engines", "contraception", "carriers", "rocketry", "composite_armour", "satellites",
        "guided_weapons", "ballistic_missiles"]
PR = {}
for _i in range(len(PRIO)):
    PR[PRIO[_i]] = _i

LINES = ["farming", "industry", "conscription", "logistics", "mining", "medicine",
         "inf.protection", "inf.weapons", "art.weapons", "fieldworks", "discipline", "drill",
         "art.protection", "drilling", "refining", "staffwork", "atg.weapons", "arm.weapons",
         "arm.protection"]

MIX = {"inf": 0.45, "art": 0.18, "mtn": 0.06, "grn": 0.08, "cav": 0.05, "atg": 0.06,
       "arm": 0.08, "mec": 0.04, "hvt": 0.03, "rkt": 0.04, "eng": 0.03}
MIX_THREAT = {"inf": 0.42, "art": 0.26, "mtn": 0.06, "grn": 0.05, "cav": 0.02, "atg": 0.07,
              "arm": 0.05, "mec": 0.03, "hvt": 0.03, "rkt": 0.05, "eng": 0.04}

KEEP = {"steel": 3000, "oil": 3000, "rare": 1500, "coal": 2000, "rubber": 1500}
KEEP_ANCIENT = {"steel": 300, "oil": 150, "rare": 40, "coal": 80, "rubber": 40}
KEEP_MEDIEVAL = {"steel": 700, "oil": 200, "rare": 80, "coal": 250, "rubber": 80}

BUSY_STATES = ("routing", "shaken", "refitting", "digging")

MAXWORKS = 8


def _ok(r):
    return str(r).startswith("ok")


def _keep(api):
    age = api.age
    if age is None or age == "ancient":
        return KEEP_ANCIENT
    if age == "medieval":
        return KEEP_MEDIEVAL
    return KEEP


def _batch(api, verb, ids):
    for j in range(0, len(ids), 150):
        api.cmd("%s %s" % (verb, ",".join(str(i) for i in ids[j:j + 150])))


def _xy(p):
    return (p.get("x", 0) or 0, p.get("y0", 0) or 0)


def _threat(api, m):
    pw = api.powers or {}
    fr = api.fronts or {}
    mine = max(1.0, float(m.get("nprov", 0) or 1))
    worst = 0.0
    for f in fr:
        info = pw.get(f) or {}
        try:
            land = float(info.get("land") or 0)
        except Exception:
            land = 0.0
        worst = max(worst, land / mine)
    m["threat"] = worst


def _scan(api, m):
    provs = api.provs
    deps = api.depots or {}
    dpos = []
    for d in deps:
        p = provs.get(d)
        if p:
            dpos.append((d, _xy(p)))
    border = api.border or {}
    cap = api.capital
    nprov = 0
    gneed = 0
    far = []
    uns = []
    best, bs = None, -1.0
    for pid, p in provs.items():
        if p.get("owner") != "me":
            continue
        nprov += 1
        if not p.get("supplied"):
            uns.append(pid)
        integ = p.get("integ")
        if integ is None:
            integ = 1.0
        if pid != cap and (integ < 0.97 or (p.get("unrest") or 0) > 0.15):
            gn = p.get("garrison_need") or 1
            gneed += min(gn, 6)
        if not dpos:
            continue
        x, y = _xy(p)
        dmin, dn = 1e18, None
        for d, (a, b2) in dpos:
            dd = (a - x) ** 2 + (b2 - y) ** 2
            if dd < dmin:
                dmin, dn = dd, d
        dmin = math.sqrt(dmin)
        if p.get("supplied"):
            far.append((dmin, pid, dn))
        if pid in deps or pid in border or not p.get("supplied") or p.get("harsh") or dmin < 11:
            continue
        bad = False
        for nb in p.get("nbrs", []):
            q = provs.get(nb)
            if q is not None and q.get("owner") == "enemy":
                bad = True
                break
        if bad:
            continue
        sc = dmin * (1.5 if p.get("city") else 1.0)
        if sc > bs:
            best, bs = pid, sc
    far.sort(reverse=True)
    rescue = None
    for pid in uns[:30]:
        p = provs.get(pid) or {}
        sea = set(p.get("sea") or [])
        for nb in p.get("nbrs", []):
            if nb in sea or nb in deps:
                continue
            q = provs.get(nb)
            if q and q.get("owner") == "me" and q.get("supplied"):
                rescue = nb
                break
        if rescue is not None:
            break
    m["nprov"] = nprov
    m["nuns"] = len(uns)
    m["gneed"] = min(gneed, 400)
    m["far"] = [[f[1], f[2]] for f in far[:4]]
    m["dcand"] = best
    m["rescue"] = rescue


def _first(api, m, units):
    b = api.budget or {}
    gross = float(b.get("income") or 0)
    upu = float(b.get("upkeep_units") or 0)
    if upu <= 1.3 * max(gross, 1.0):
        return
    caps = {"mil": 50, "rec": 5}
    have = {}
    order = sorted(units, key=lambda u: -(u.get("str") or 0))
    drop = []
    for u in order:
        ty = u["type"]
        key = ty if ty in caps else "combat"
        lim = caps.get(key, 110)
        have[key] = have.get(key, 0) + 1
        if have[key] > lim and u["prov"] != api.capital:
            drop.append(u["id"])
    if drop:
        _batch(api, "disband", drop)
        api.count("first_disband", len(drop))


def _market(api, m):
    t = api.t
    if t - m.get("mk_t", -999) < 24 or not api.met:
        return
    m["mk_t"] = t
    st = api.stock or {}
    mk = api.market or {}
    for g, keep in _keep(api).items():
        have = st.get(g, 0) or 0
        extra = int(have - keep)
        if extra < 30:
            continue
        info = mk.get(g) or {}
        sp = info.get("sell_price") or 0
        if sp < 1.2:
            api.count("sell_lowprice")
            continue
        if extra > 6000:
            n = 2500
        elif extra > 1500:
            n = 1000
        else:
            n = min(extra, 400)
        if _ok(api.cmd("sell %s %d" % (g, n))):
            api.count("sell_" + g, n)


def _diplo(api, m):
    t = api.t
    if t - m.get("dip_t", -999) < 24:
        return
    m["dip_t"] = t
    st = api.stock or {}
    for o in (api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance"):
            api.cmd("accept %s" % o.get("id"))
        elif k == "trade":
            tg = o.get("they_give") or {}
            yg = o.get("you_give") or {}
            val = {"res": 1.0, "oil": 0.6, "rare": 2.0, "steel": 3.0, "mp": 3.0, "coal": 3.0, "rubber": 1.0}
            gin = 0.0
            for kk, v in tg.items():
                if not str(kk).startswith("P"):
                    gin += val.get(kk, 1.0) * (v or 0)
            gout = 0.0
            badp = False
            for kk, v in yg.items():
                if str(kk).startswith("P"):
                    badp = True
                gout += val.get(kk, 1.0) * (v or 0)
            can = True
            for kk, v in yg.items():
                have = api.mp if kk == "mp" else st.get(kk, 0)
                if (have or 0) < (v or 0):
                    can = False
            if can and not badp and gin >= gout * 1.1 and "mp" not in yg:
                api.cmd("accept %s" % o.get("id"))
    pacts = api.pacts or {}
    pending = set(o.get("to") for o in (api.offers_out or []))
    last = m.setdefault("pk", {})
    said = m.setdefault("said", {})
    acc = m.setdefault("acc", {})
    access = set((api.economy or {}).get("access") or [])
    for f in (api.met or []):
        if f in pending:
            continue
        pk = pacts.get(f)
        if pk and not pk.get("broken_by"):
            e = pk.get("ends")
            if e is not None and e - t < 80 and t - last.get(f, -999) >= 24:
                last[f] = t
                r = api.cmd("offer %s pact" % f)
                if _ok(r):
                    api.count("pact_renew")
                else:
                    last[f] = t + 48
                    api.count("pact_refused")
            elif f not in access and t - acc.get(f, -9999) >= 480:
                acc[f] = t
                api.cmd("offer %s access" % f)
            continue
        if t - last.get(f, -999) >= 48:
            last[f] = t
            api.cmd("offer %s pact" % f)
            api.count("pact_offer")
            if t - said.get(f, -9999) >= 480:
                said[f] = t
                api.cmd("say %s Cascadia wants lasting peace with all. We never attack; we renew every pact and keep it. Open roads and trade welcome." % f)


def _policies(api, m, wars):
    t = api.t
    if t - m.get("pol_t", -999) < 96:
        return
    m["pol_t"] = t
    pp = api.people or {}
    can = pp.get("can_choose") or {}
    pol = pp.get("policies") or {}

    def setp(area, ch):
        if ch in (can.get(area) or []) and pol.get(area) != ch:
            if _ok(api.cmd("policy %s %s" % (area, ch))):
                api.count("pol_" + ch)

    setp("borders", "open")
    setp("settle", "rural")
    if "equality" in (can.get("family") or []) or pol.get("family") == "equality":
        setp("family", "equality")
    else:
        setp("family", "natalist")
    if "public" in (can.get("health") or []) and (api.income or 0) > 80:
        setp("health", "public")
    mp = api.mp or 0
    threat = m.get("threat", 0) or 0
    if wars:
        if mp < 150:
            setp("service", "mass")
        else:
            setp("service", "standard")
    elif threat >= 1.8:
        if mp < 300:
            setp("service", "standard")
    elif mp > 600:
        setp("service", "light")


def _research(api, m, net):
    rs = list(api.research or [])
    tree = api.tree or {}
    res = float(api.res or 0)
    spent = 0.0
    m["save"] = 0
    if not api.discovery and len(rs) < 2:
        best, bs, bneed = None, 1e18, 0
        for d, i in tree.items():
            if i.get("status") != "open":
                continue
            need = i.get("res_now")
            if need is None:
                c = i.get("cost") or {}
                need = c.get("res", 0) if isinstance(c, dict) else 0
            need = float(need or 0)
            try:
                hrs = float(i.get("hours") or 0)
            except Exception:
                hrs = 5000.0
            wait = max(0.0, need - res) / max(1.0, net)
            sc = (wait + hrs / 24.0 + 1.0) * (1.0 + 0.03 * PR.get(d, 60))
            if sc < bs:
                best, bs, bneed = d, sc, need
        if best:
            if res >= bneed + 5:
                if _ok(api.cmd("research " + best)):
                    api.count("disc")
                    spent += bneed
                    res -= bneed
                    rs.append([best, 0, 0])
                else:
                    api.count("disc_fail")
                    m["save"] = bneed
            else:
                m["save"] = bneed
    if len(rs) >= 2:
        return spent
    nlines = sum(1 for r in rs if r[0] not in tree)
    if nlines >= 1:
        return spent
    save = m.get("save") or 0
    st = api.stock or {}
    for line in LINES:
        info = (api.tech or {}).get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        ok = True
        for k, v in cost.items():
            if k == "res":
                if res < (v or 0) + save + 300:
                    ok = False
            elif (st.get(k, 0) or 0) < (v or 0):
                ok = False
            if not ok:
                break
        if not ok:
            continue
        if _ok(api.cmd("research " + line)):
            api.count("line")
            spent += cost.get("res", 0) or 0
            break
    return spent


def _econ(api, m, free):
    t = api.t
    if t - m.get("ec_t", -999) < 6:
        return 0.0
    m["ec_t"] = t
    eco = api.economy or {}
    works = eco.get("works") or []
    n = len(works)
    maxw = MAXWORKS
    if free > 20000:
        maxw = 20
    elif free > 5000:
        maxw = 14
    if n >= maxw or free < 150:
        return 0.0
    busy = set()
    for w in works:
        try:
            busy.add(w[1])
        except Exception:
            pass
    border = api.border or {}
    provs = api.provs
    spent = 0.0
    rich = free > 3000
    listed = set()
    st = api.stock or {}
    coal = float(st.get("coal", 0) or 0)
    for e in (eco.get("provs") or []):
        pid = e.get("prov")
        if pid is not None:
            listed.add(pid)
    for e in (eco.get("provs") or []):
        if n >= maxw or free - spent < 150:
            break
        pid = e.get("prov")
        if pid is None or pid in busy or pid in border:
            continue
        if not (provs.get(pid) or {}).get("supplied"):
            continue
        dev = e.get("dev") or 0
        inf = e.get("infra") or 0
        if e.get("can_dev") and dev + 1 <= (e.get("room") or 0):
            c = e.get("dev_cost") or {}
            cr = (c.get("res", 0) or 0) if isinstance(c, dict) else 0
            cc = (c.get("coal", 0) or 0) if isinstance(c, dict) else 0
            if cr + 150 < free - spent and cc <= coal and _ok(api.cmd("develop P%d" % pid)):
                spent += cr
                coal -= cc
                n += 1
                api.count("develop")
                continue
        capd = 2 + 1.5 * inf - (0 if e.get("city") else 1)
        want_inf = dev >= capd - 0.5 or (rich and dev >= 1 and inf < 2)
        if e.get("can_infra") and inf < 3 and want_inf:
            c = e.get("infra_cost") or {}
            cr = (c.get("res", 0) or 0) if isinstance(c, dict) else 0
            if cr + 200 < free - spent and _ok(api.cmd("build P%d" % pid)):
                spent += cr
                n += 1
                api.count("build")
    if rich and n < maxw and coal >= 8:
        cands = []
        for pid, p in provs.items():
            if p.get("owner") != "me" or pid in listed or pid in busy or pid in border:
                continue
            if not p.get("supplied") or p.get("harsh"):
                continue
            dh = p.get("dev_hands")
            try:
                dh = float(dh or 0)
            except Exception:
                dh = 0.0
            if dh < 1.0:
                continue
            cands.append((-(float(p.get("people") or 0)), pid))
        cands.sort()
        for _, pid in cands[:6]:
            if n >= maxw or coal < 8 or free - spent < 400:
                break
            if _ok(api.cmd("develop P%d" % pid)):
                spent += 50
                coal -= 8
                n += 1
                api.count("develop_new")
    if coal < 120 and free - spent > 3000 and t - m.get("coal_t", -999) >= 48:
        m["coal_t"] = t
        mk = (api.market or {}).get("coal") or {}
        stk = mk.get("stock") or 0
        if stk > 200:
            nb = int(min(200, stk // 3))
            if nb > 0 and _ok(api.cmd("buy coal %d" % nb)):
                spent += nb * (mk.get("buy_price") or 12)
                api.count("buy_coal", nb)
    return spent


def _depots(api, m, free):
    t = api.t
    if t - m.get("dp_t", -999) < 24 or free < 170:
        return 0.0
    deps = api.depots or {}
    for i in deps.values():
        if (i.get("opens_in") or 0) > 0:
            return 0.0
    rc = m.get("rescue")
    if rc is not None and rc not in deps and len(deps) < 48:
        m["dp_t"] = t
        m["rescue"] = None
        if _ok(api.cmd("depot P%d" % rc)):
            api.count("depot_rescue")
            return 150.0
        api.count("depot_rescue_fail")
        return 0.0
    nprov = m.get("nprov", 0)
    if len(deps) >= min(40, 2 + nprov // 8):
        return 0.0
    c = m.get("dcand")
    if c is None:
        return 0.0
    m["dp_t"] = t
    if _ok(api.cmd("depot P%d" % c)):
        api.count("depot_open")
        m["dcand"] = None
        return 150.0
    api.count("depot_fail")
    m["dcand"] = None
    return 0.0


def _navy(api, m, free):
    t = api.t
    if t - m.get("nv_t", -999) < 48 or free < 300:
        return 0.0
    if "shp" not in (api.can_raise or []):
        return 0.0
    m["nv_t"] = t
    ships = [u for u in (api.units or []) if (u.get("dom") or 0) == 1]
    sea = (api.budget or {}).get("sea_trade") or {}
    ports = sea.get("ports") if isinstance(sea, dict) else 0
    try:
        ports = int(ports or 0)
    except Exception:
        try:
            ports = len(ports)
        except Exception:
            ports = 0
    want = min(12, max(2, (ports + 1) // 2))
    if len(ships) >= want:
        return 0.0
    uc = (api.unit_costs or {}).get("shp") or {}
    cr = uc.get("res", 0) or 0
    if cr + 250 > free:
        return 0.0
    st = api.stock or {}
    for k in ("steel", "oil", "rare"):
        if (st.get(k, 0) or 0) < (uc.get(k, 0) or 0):
            return 0.0
    provs = api.provs
    cands = []
    for c in (api.cities or []):
        p = provs.get(c) or {}
        if p.get("supplied") and p.get("coast"):
            cands.append(c)
    if not cands:
        return 0.0
    city = api.capital if api.capital in cands else cands[len(ships) % len(cands)]
    if _ok(api.cmd("recruit shp 1 P%d" % city)):
        api.count("rec_shp")
        return float(cr)
    api.count("shp_fail")
    return 0.0


def _roads(api, m, free):
    t = api.t
    rich = free > 3000
    if t - m.get("rd_t", -999) < (48 if rich else 96) or free < 300:
        return 0.0
    known = set(api.known or [])
    if "roads" not in known:
        return 0.0
    m["rd_t"] = t
    st = api.stock or {}
    kind = "rail" if ("railways" in known and free > 4000 and (st.get("steel", 0) or 0) > 200) else "road"
    cap = api.capital
    done = m.setdefault("rdone", {})
    tg = []
    for d, i in (api.depots or {}).items():
        if d != cap and (i.get("opens_in") or 0) <= 0:
            tg.append((cap, d))
    for f in (m.get("far") or []):
        if f[1] is not None and f[1] != f[0]:
            tg.append((f[1], f[0]))
    n = 0
    lim = 4 if rich else 2
    for a, b2 in tg:
        if n >= lim:
            break
        k = "%s:%d:%d" % (kind, a, b2)
        if t - done.get(k, -99999) < 2400:
            continue
        done[k] = t
        if _ok(api.cmd("%s P%d P%d" % (kind, a, b2))):
            n += 1
            api.count("road_" + kind)
    if len(done) > 200:
        for k in list(done.keys())[:80]:
            del done[k]
    return 80.0 * n


def _aff(api, typ, n, st, mp, keep):
    uc = (api.unit_costs or {}).get(typ)
    if not uc:
        return False
    if (st.get("res", 0) or 0) < (uc.get("res", 0) or 0) * n + keep:
        return False
    if mp < (uc.get("mp", 0) or 0) * n + 5:
        return False
    for k in ("steel", "oil", "rare"):
        if (st.get(k, 0) or 0) < (uc.get(k, 0) or 0) * n:
            return False
    return True


def _pay(api, typ, n, st):
    uc = (api.unit_costs or {}).get(typ) or {}
    for k in ("res", "steel", "oil", "rare"):
        st[k] = (st.get(k, 0) or 0) - (uc.get(k, 0) or 0) * n
    return (uc.get("mp", 0) or 0) * n


def _recruit(api, m, b, gross, upu, nat, res, wars, counts):
    t = api.t
    can = set(api.can_raise or [])
    st = dict(api.stock or {})
    st["res"] = res
    mp = api.mp or 0
    save = m.get("save") or 0
    provs = api.provs
    border = api.border or {}
    threat = (m.get("threat", 0) or 0) >= 1.8
    cities = [c for c in (api.cities or []) if (provs.get(c) or {}).get("supplied")]
    if not cities:
        cities = [api.capital]
    inner = [c for c in cities if c not in border] or cities
    ci = m.get("ci", 0)
    gneed = m.get("gneed", 0)
    nm = counts.get("mil", 0)
    if "mil" in can and nm < gneed and t - m.get("mil_t", -99) >= 24 and (nat > 0 or wars):
        n = min(12, gneed - nm)
        if _aff(api, "mil", n, st, mp, 40):
            city = inner[ci % len(inner)]
            ci += 1
            r = api.cmd("recruit mil %d P%d" % (n, city))
            if not _ok(r):
                r = api.cmd("recruit mil %d" % n)
            if _ok(r):
                m["mil_t"] = t
                mp -= _pay(api, "mil", n, st)
                api.count("rec_mil", n)
    m["ci"] = ci
    if gross <= 0:
        return
    if wars:
        lim = 0.65 if threat else 0.60
    else:
        lim = 0.55 if threat else 0.34
    if upu / gross > lim:
        api.count("rc_cap")
        return
    if not wars:
        if threat:
            if nat < 0.10 * gross:
                return
        elif nat < 0.25 * gross:
            return
    if threat:
        api.count("rc_threat")
    keep = 150 + (0 if wars else save + (0.15 if threat else 0.25) * (st.get("res", 0) or 0))
    combat = max(1, sum(v for k, v in counts.items() if k not in ("rec", "mil")))
    tg = {}
    for k, v in (MIX_THREAT if (threat or wars) else MIX).items():
        if k in can:
            tg[k] = v
    if not tg:
        tg = {"inf": 1.0}
    rr = st.get("res", 0) or 0
    nb = 1 if rr < 600 else (3 if rr < 3000 else 6)
    for _ in range(nb):
        best, gap = None, -9.0
        for k, w in tg.items():
            g = w - counts.get(k, 0) / float(combat)
            if g > gap and _aff(api, k, 2, st, mp, keep):
                best, gap = k, g
        if best is None:
            break
        city = inner[ci % len(inner)]
        ci += 1
        r = api.cmd("recruit %s 2 P%d" % (best, city))
        if not _ok(r):
            r = api.cmd("recruit %s 2" % best)
            if not _ok(r):
                break
        mp -= _pay(api, best, 2, st)
        counts[best] = counts.get(best, 0) + 2
        combat += 2
        api.count("rec_" + best, 2)
    m["ci"] = ci


def _disband(api, m, b, gross, upu, net, res, wars, units):
    t = api.t
    if t - m.get("db_t", -999) < 24:
        return
    m["db_t"] = t
    threat = (m.get("threat", 0) or 0) >= 1.8
    if threat:
        hi, lo = 0.85, 0.65
    else:
        hi, lo = 0.5, 0.4
    need = 0.0
    if net < 0 and res < -net * 15:
        need = -net + 0.05 * gross
    elif t >= 480 and not wars and gross > 0 and upu > hi * gross:
        need = upu - lo * gross
    if need <= 0:
        return
    upp = b.get("upkeep_per_unit") or {}
    gneed = m.get("gneed", 0)
    nmil = 0
    nrec = 0
    ncombat = 0
    cands = []
    for u in units:
        ty = u["type"]
        if ty == "mil":
            nmil += 1
        elif ty == "rec":
            nrec += 1
        else:
            ncombat += 1
        if u.get("fighting") or u.get("state") in ("assault", "defending", "routing"):
            continue
        if u["prov"] == api.capital and ty == "mil":
            continue
        if ty == "rec":
            rank = 0
        elif ty == "mil":
            rank = 4 if u.get("garrison") else 1
        elif ty in ("inf", "cav"):
            rank = 2
        else:
            rank = 3
        cands.append((rank, 0 if u.get("old") else 1, u.get("str") or 0, u["id"], ty))
    cands.sort()
    ids = []
    tot = 0.0
    capn = max(1, int(len(units) * 0.3))
    floor = 20 if threat else 16
    for rank, o, s, i, ty in cands:
        if tot >= need or len(ids) >= capn:
            break
        if ty == "rec":
            if nrec <= 4:
                continue
            nrec -= 1
        elif ty == "mil":
            if rank == 4 and nmil <= gneed:
                continue
            nmil -= 1
        else:
            if ncombat <= floor:
                continue
            ncombat -= 1
        ids.append(i)
        tot += upp.get(ty, 0.07) or 0.07
    if ids:
        _batch(api, "disband", ids)
        api.count("disband", len(ids))


def _refit(api, m, free):
    t = api.t
    if (api.old_units or 0) <= 0 or t - m.get("rf_t", -999) < 96 or free < 1000:
        return 0.0
    m["rf_t"] = t
    budget = free - 700
    rc = api.refit_cost or {}
    st = api.stock or {}
    by = {}
    for u in api.units:
        if u.get("old") and u.get("can_refit"):
            by.setdefault(u["type"], []).append(u["id"])
    spent = 0.0
    for ty in ("inf", "art", "atg", "arm", "mtn", "grn", "cav", "mec", "hvt", "rkt", "eng", "mil", "shp"):
        ids = by.get(ty)
        if not ids:
            continue
        c = rc.get(ty) or {}
        cr = c.get("res", 0) or 0
        n = len(ids)
        if cr > 0:
            n = min(n, int((budget - spent) / cr))
        for k in ("steel", "oil", "rare"):
            ck = c.get(k, 0) or 0
            if ck > 0:
                n = min(n, int((st.get(k, 0) or 0) / ck))
        if n <= 0:
            continue
        ids = ids[:min(n, 150)]
        if _ok(api.cmd("refit %s" % ",".join(str(i) for i in ids))):
            spent += cr * len(ids)
            api.count("refit", len(ids))
    return spent


def _orders(api, m, units):
    nprov = m.get("nprov", 0)
    pp = api.people or {}
    adm = pp.get("admin") or 80
    restless = len(pp.get("restless") or [])
    room = nprov < adm * 1.0 and restless < 6
    can_exp = room and bool(api.neutral_border)
    gneed = m.get("gneed", 0)
    gars = sum(1 for u in units if u.get("garrison"))
    fr, ex, ga, xp, stop = [], [], [], [], []
    unexp = bool(api.unexplored)
    for u in units:
        uid = u["id"]
        ty = u["type"]
        if u.get("expand"):
            if not room:
                stop.append(uid)
            continue
        if u.get("garrison") or u.get("explore"):
            continue
        if u.get("front"):
            if ty == "mil" and gars < gneed and not u.get("fighting") and u.get("state") not in BUSY_STATES:
                ga.append(uid)
                gars += 1
            continue
        if u.get("path"):
            continue
        if u.get("state") in BUSY_STATES:
            continue
        if ty == "rec":
            if unexp:
                xp.append(uid)
            continue
        if ty == "mil":
            if gars < gneed:
                ga.append(uid)
                gars += 1
            else:
                fr.append(uid)
            continue
        if can_exp and ty not in ("art", "atg", "rkt", "eng", "hvt", "arm"):
            ex.append(uid)
        else:
            fr.append(uid)
    if stop:
        _batch(api, "front", stop)
        api.count("exp_stop", len(stop))
    if ga:
        _batch(api, "garrison", ga)
        api.count("gar", len(ga))
    if ex:
        _batch(api, "expand", ex)
    if fr:
        _batch(api, "front", fr)
    if xp:
        _batch(api, "explore", xp)
    if not can_exp:
        api.count("exp_capped")


def _calls(api, m, wars, b):
    t = api.t
    if t % 24 != 0 or (api.calls_left or 0) <= 0:
        return
    nprov = m.get("nprov", 0)
    peak = max(m.get("peak", 0), nprov)
    m["peak"] = peak
    done = m.setdefault("called", {})
    pp = api.people or {}

    def summ(tag):
        return ("%s year %s: prov %d (peak %d), admin %s, depots %d, units %d, age %s, income %.0f, res %.0f, upkeep share %s, wars %s, restless %d, threat %.1f, unsup %d"
                % (tag, api.year, nprov, peak, pp.get("admin"), len(api.depots or {}), len(api.units or []), api.age, api.income or 0,
                   api.res or 0, str(b.get("upkeep_share")), ",".join(wars), len(pp.get("restless") or []), m.get("threat", 0) or 0,
                   m.get("nuns", 0) or 0))[:400]

    for mark in (2400, 9000, 16000, 24000, 33000, 44000, 52000):
        k = str(mark)
        if t >= mark and not done.get(k):
            for mk2 in (2400, 9000, 16000, 24000, 33000, 44000, 52000):
                if mk2 <= t:
                    done[str(mk2)] = 1
            api.call_home(summ("Scheduled review"))
            return
    lost = 0
    for rec in ((api.losses or {}).get("recent") or []):
        try:
            if t - (rec.get("tick") or 0) < 240 and rec.get("cause") == "assault":
                lost += 1
        except Exception:
            pass
    if lost >= 4 and t - done.get("war", -99999) > 2400:
        done["war"] = t
        api.call_home(summ("Invaded: %d provinces lost to assault in 10 days." % lost))
        return
    if peak > 60 and nprov < 0.85 * peak and t - done.get("drop", -99999) > 4800:
        done["drop"] = t
        api.call_home(summ("Land falling"))


def tick(api):
    m = api.mem
    t = api.t
    b = api.budget or {}
    gross = float(b.get("income") or 0)
    upu = float(b.get("upkeep_units") or 0)
    net = b.get("net")
    if net is None:
        net = api.income or 0
    net = float(net)
    nat = b.get("net_after_training")
    nat = float(net if nat is None else nat)
    res = float(api.res or 0)
    wars = list(api.wars or [])
    units = [u for u in (api.units or []) if (u.get("dom") or 0) == 0 and not u.get("at_sea")]
    counts = {}
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    if "nprov" not in m or t % 24 == 0:
        try:
            _scan(api, m)
        except Exception:
            api.count("scan_err")
        try:
            _threat(api, m)
        except Exception:
            api.count("threat_err")
    if "init" not in m:
        m["init"] = 1
        try:
            _first(api, m, units)
            units = [u for u in (api.units or []) if (u.get("dom") or 0) == 0 and not u.get("at_sea")]
        except Exception:
            api.count("first_err")
    try:
        _market(api, m)
    except Exception:
        api.count("market_err")
    try:
        _diplo(api, m)
    except Exception:
        api.count("diplo_err")
    try:
        _policies(api, m, wars)
    except Exception:
        api.count("policy_err")
    try:
        res -= _depots(api, m, res)
    except Exception:
        api.count("depot_err")
    try:
        res -= _research(api, m, net)
    except Exception:
        api.count("research_err")
    save = m.get("save") or 0
    try:
        res -= _navy(api, m, res - save)
    except Exception:
        api.count("navy_err")
    try:
        res -= _econ(api, m, res - save)
    except Exception:
        api.count("econ_err")
    try:
        res -= _roads(api, m, res - save)
    except Exception:
        api.count("road_err")
    try:
        res -= _refit(api, m, res - save)
    except Exception:
        api.count("refit_err")
    try:
        _recruit(api, m, b, gross, upu, nat, res, wars, counts)
    except Exception:
        api.count("recruit_err")
    if t > 0:
        try:
            _disband(api, m, b, gross, upu, net, float(api.res or 0), wars, units)
        except Exception:
            api.count("disband_err")
    try:
        _orders(api, m, units)
    except Exception:
        api.count("orders_err")
    try:
        _calls(api, m, wars, b)
    except Exception:
        api.count("call_err")
```
