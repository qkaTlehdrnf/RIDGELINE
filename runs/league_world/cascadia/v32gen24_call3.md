The army, not the land, is ruining us: 435 units, 116 of them costly catapults, paid far from the capital behind two quiet pact borders. The new file ties unit upkeep to income (about 40% in peace, more under threat or in war), disbands surplus artillery and spare militia first down to a core of about 180 fighting units, and recruits only below that share. Depots already give their full administrative bonus, so routine openings stop. Savings go to research: cheap galleys next (sea trade, overseas free land), then farming and the road to gunpowder, with money set aside for each next discovery. Mass levy ends once manpower recovers. Infrastructure follows people after steam power. Pacts are renewed; we counterattack only if attacked.

```python
PRIO = ["galleys", "crop_rotation", "iron_working", "irrigation", "roads", "horse_riding", "siege_engines",
        "masonry", "pikes_crossbows", "sailing", "trebuchet", "stirrup", "castles", "hillmen",
        "gunpowder", "banking", "navigation", "matchlock", "steam_power", "rifling", "sanitation",
        "vaccination", "dragoons", "steel_guns", "machine_guns", "fertiliser", "railways", "grenadiers",
        "ships_of_the_line", "public_schooling", "heavy_artillery", "field_engineering",
        "combustion", "tanks", "anti_tank_guns", "ironclads", "flight", "assault_rifles", "antibiotics",
        "green_revolution", "bombers", "dreadnoughts", "submarines", "mechanisation",
        "rocket_artillery", "heavy_armour", "jet_engines", "contraception", "carriers", "rocketry",
        "composite_armour", "satellites", "guided_weapons", "ballistic_missiles"]
PR = {}
for _i in range(len(PRIO)):
    PR[PRIO[_i]] = _i

LINES = ["mining", "farming", "drilling", "conscription", "refining", "inf.weapons", "inf.protection",
         "logistics", "industry", "mil.protection", "medicine", "discipline", "drill", "fieldworks",
         "art.weapons", "mil.weapons", "art.protection", "staffwork", "atg.weapons", "arm.weapons",
         "arm.protection"]

MIX = {"mil": 0.05, "inf": 0.62, "art": 0.10, "mtn": 0.06, "grn": 0.05, "cav": 0.10, "atg": 0.04,
       "arm": 0.05, "mec": 0.05, "hvt": 0.02, "rkt": 0.03}
MIX_THREAT = {"mil": 0.25, "inf": 0.48, "art": 0.14, "mtn": 0.03, "grn": 0.04, "cav": 0.02, "atg": 0.05,
              "arm": 0.03, "mec": 0.03, "hvt": 0.02, "rkt": 0.04, "eng": 0.01}

KEEP_OLD = {"steel": 130, "oil": 40, "rare": 20, "coal": 80, "rubber": 20}
KEEP_GUN = {"steel": 400, "oil": 60, "rare": 30, "coal": 300, "rubber": 40}
KEEP_IND = {"steel": 900, "oil": 400, "rare": 100, "coal": 900, "rubber": 100}
KEEP_LATE = {"steel": 1500, "oil": 1500, "rare": 400, "coal": 1000, "rubber": 500}

BUSY_STATES = ("routing", "shaken", "refitting", "digging")
NOLAND = ("mil", "rec", "art", "atg", "rkt", "eng", "hvt", "arm")
THREAT = 1.25
HARD = {"forest": 1.25, "hill": 1.5, "mountain": 2.0}
CORE = 180


def _ok(r):
    return str(r).startswith("ok")


def _batch(api, verb, ids, tail=""):
    for j in range(0, len(ids), 150):
        api.cmd("%s %s%s" % (verb, ",".join(str(i) for i in ids[j:j + 150]), tail))


def _xy(p):
    return (p.get("x", 0) or 0, p.get("y0", 0) or 0)


def _winter(api):
    try:
        return str((api.season or {}).get("name")) == "winter"
    except Exception:
        return False


def _keep(api):
    a = str(api.age)
    if a in ("ancient", "medieval"):
        return KEEP_OLD
    if a == "gunpowder":
        return KEEP_GUN
    if a == "industrial":
        return KEEP_IND
    return KEEP_LATE


def _trade_income(api):
    """res a day our deposits are worth on the open market"""
    if not api.met:
        return 0.0
    inc = api.income_by or {}
    st = api.stock or {}
    mk = api.market or {}
    tot = 0.0
    for g, keep in _keep(api).items():
        d = float(inc.get(g) or 0)
        if d <= 0 or (st.get(g, 0) or 0) < 0.8 * keep:
            continue
        sp = float((mk.get(g) or {}).get("sell_price") or 0)
        if sp >= 1.2:
            tot += d * sp * 0.9
    return tot


def _is_threat(m):
    return (m.get("threat", 0) or 0) >= THREAT


def _share(api, m, wars):
    """share of gross income the army may cost"""
    if wars:
        return 0.80
    if _is_threat(m):
        return 0.55
    return 0.40


def _threat(api, m):
    pw = api.powers or {}
    fr = api.fronts or {}
    mine = max(1.0, float(m.get("nprov", 0) or 1))
    worst = 0.0
    for f, fi in fr.items():
        if fi.get("relation") == "pact":
            continue
        info = pw.get(f) or {}
        try:
            land = float(info.get("land") or 0)
        except Exception:
            land = 0.0
        worst = max(worst, land / mine)
        try:
            seen = float(fi.get("seen_str") or 0)
            own = float(fi.get("str") or 0)
        except Exception:
            seen, own = 0.0, 0.0
        if seen > 500:
            worst = max(worst, min(4.0, seen / max(own, 100.0)))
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
        if pid in deps or pid in border or not p.get("supplied") or p.get("harsh") or dmin < 10:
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
    far.sort(key=lambda f: -f[0])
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
    m["fard"] = far[0][0] if far else 0
    m["dcand"] = best
    m["rescue"] = rescue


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
        if extra < 5:
            continue
        sp = (mk.get(g) or {}).get("sell_price") or 0
        if sp < 1.2:
            api.count("sell_lowprice")
            continue
        if extra > 6000:
            n = 2500
        elif extra > 1500:
            n = 1000
        else:
            n = extra
        if _ok(api.cmd("sell %s %d" % (g, n))):
            api.count("sell_" + g, n)
        else:
            api.count("sell_fail")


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
            val = {"res": 1.0, "oil": 3.0, "rare": 4.0, "steel": 7.0, "mp": 1.0, "coal": 5.0, "rubber": 3.0}
            gin = 0.0
            for kk, v in tg.items():
                if not str(kk).startswith("P"):
                    gin += val.get(kk, 1.0) * (v or 0)
            gout = 0.0
            badp = False
            for kk, v in yg.items():
                if str(kk).startswith("P"):
                    badp = True
                    continue
                gout += val.get(kk, 1.0) * (v or 0)
            can = True
            for kk, v in yg.items():
                have = api.mp if kk == "mp" else st.get(kk, 0)
                if not str(kk).startswith("P") and (have or 0) < (v or 0):
                    can = False
            tried = m.setdefault("tried", {})
            key = str(o.get("id"))
            if can and not badp and gin > 0 and gin >= gout * 1.1 and "mp" not in yg and key not in tried:
                if len(tried) > 200:
                    tried.clear()
                tried[key] = 1
                api.cmd("accept %s" % o.get("id"))
    pacts = api.pacts or {}
    pending = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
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
            if e is not None and e - t < 90 and t - last.get(f, -999) >= 24:
                last[f] = t
                r = api.cmd("offer %s pact" % f)
                if _ok(r):
                    api.count("pact_renew")
                else:
                    api.count("pact_refused")
            elif f not in access and t - acc.get(f, -9999) >= 480:
                acc[f] = t
                api.cmd("offer %s access" % f)
            continue
        if t - last.get(f, -999) >= 48:
            last[f] = t
            api.cmd("offer %s pact" % f)
            api.count("pact_offer")
            if t - said.get(f, -9999) >= 960:
                said[f] = t
                api.cmd("say %s Cascadia wants lasting peace. We start no wars and renew every pact, but we answer any attack." % f)


def _policies(api, m, wars):
    t = api.t
    if t - m.get("pol_t", -999) < 48:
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
    # our land is empty: births count for more than output until the last century
    if (api.year or 0) >= 1940:
        setp("family", "equality")
    else:
        setp("family", "natalist")
    if (api.income or 0) > 20:
        setp("health", "public")
    mp = api.mp or 0
    if mp < 60 or (wars and mp < 300):
        setp("service", "mass")
    elif wars or _is_threat(m):
        if mp > 800:
            setp("service", "standard")
    elif mp > 1200:
        setp("service", "light")
    elif mp > 250 and pol.get("service") != "light":
        setp("service", "standard")


def _line_ready(api, cost, res, spare):
    """True if a line can be paid for; buys small shortfalls on the market when we are rich"""
    st = api.stock or {}
    mk = api.market or {}
    need = float(cost.get("res", 0) or 0)
    if res < need + spare:
        return False, 0.0
    buys = []
    extra = 0.0
    for k, v in cost.items():
        if k == "res":
            continue
        lack = (v or 0) - (st.get(k, 0) or 0)
        if lack <= 0:
            continue
        info = mk.get(k) or {}
        n = int(lack) + 2
        if not api.met or (info.get("stock") or 0) < 1.2 * n:
            return False, 0.0
        buys.append((k, n))
        extra += n * float(info.get("buy_price") or 13) * 1.1
    if buys and (extra > 500 or res < need + spare + extra + 300):
        return False, 0.0
    paid = 0.0
    for k, n in buys:
        if not _ok(api.cmd("buy %s %d" % (k, n))):
            api.count("buy_fail")
            return False, paid
        paid += n * float((mk.get(k) or {}).get("buy_price") or 13)
        api.count("buy_" + k, n)
    return True, paid


def _best_discovery(api, res, net):
    opts = []
    for d, i in (api.tree or {}).items():
        if i.get("status") != "open" or (i.get("gate") or 0) > 0:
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
        sc = (wait + hrs / 24.0 + 3.0) * (1.0 + 0.09 * PR.get(d, 60))
        opts.append((sc, d, need))
    if not opts:
        return None, 0.0
    opts.sort()
    return opts[0][1], opts[0][2]


def _research(api, m, net):
    rs = list(api.research or [])
    tree = api.tree or {}
    res = float(api.res or 0)
    spent = 0.0
    best, bneed = _best_discovery(api, res, net)
    if api.discovery:
        # put aside what the next discovery will cost beyond what comes in until then
        left = 0.0
        for r in rs:
            if r[0] in tree:
                left = float(r[2] or 0)
        if best:
            m["save"] = max(0.35 * bneed, min(bneed, bneed - 0.5 * max(0.0, net) * left / 24.0))
        else:
            m["save"] = 300
    elif len(rs) < 2:
        if best:
            if res >= bneed + 5:
                if _ok(api.cmd("research " + best)):
                    api.count("disc")
                    spent += bneed
                    res -= bneed
                    rs.append([best, 0, 0])
                    m["save"] = 300
                else:
                    api.count("disc_fail")
                    m["save"] = bneed
            else:
                m["save"] = bneed
        else:
            m["save"] = 0
    if len(rs) >= 2:
        return spent
    if sum(1 for r in rs if r[0] not in tree) >= 1:
        return spent
    save = m.get("save") or 0
    poor = net < 40 and res < save + 800
    if poor and net < 0:
        return spent
    can = set(api.can_raise or [])
    for line in (LINES[:6] if poor else LINES):
        info = (api.tech or {}).get(line)
        if not info or info.get("status") != "open":
            continue
        if "." in line and line.split(".")[0] not in can:
            continue
        ready, paid = _line_ready(api, info.get("cost") or {}, res, save + (40 if poor else 150))
        spent += paid
        res -= paid
        if not ready:
            continue
        if _ok(api.cmd("research " + line)):
            api.count("line")
            spent += (info.get("cost") or {}).get("res", 0) or 0
            break
    return spent


def _econ(api, m, free, wars, net):
    t = api.t
    if t - m.get("ec_t", -999) < 12:
        return 0.0
    m["ec_t"] = t
    floor = 1000 if wars else 150
    eco = api.economy or {}
    works = eco.get("works") or []
    n = len(works)
    top = 4 if free < 2500 else 8
    if n >= top or free < floor or net < 0:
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
    for e in (eco.get("provs") or []):
        if n >= top or free - spent < floor:
            break
        pid = e.get("prov")
        if pid is None or pid in busy or pid in border:
            continue
        p = provs.get(pid) or {}
        if not p.get("supplied"):
            continue
        dev = e.get("dev") or 0
        inf = e.get("infra") or 0
        hands = p.get("dev_hands")
        ppl = float(p.get("people") or 0)
        useful = ppl >= 50.0 * (dev + 1) or (hands is not None and dev + 1 <= hands + 0.3)
        if useful and e.get("can_dev") and dev + 1 <= (e.get("room") or 0):
            c = e.get("dev_cost") or {}
            cr = (c.get("res", 0) or 0) if isinstance(c, dict) else 0
            if cr + floor < free - spent and _ok(api.cmd("develop P%d" % pid)):
                spent += cr
                n += 1
                busy.add(pid)
                api.count("develop")
                continue
        capd = 2 + 1.5 * inf - (0 if e.get("city") else 1)
        if useful and e.get("can_infra") and inf < 3 and dev >= capd - 0.5:
            c = e.get("infra_cost") or {}
            cr = (c.get("res", 0) or 0) if isinstance(c, dict) else 0
            if cr + floor + 50 < free - spent and _ok(api.cmd("build P%d" % pid)):
                spent += cr
                n += 1
                busy.add(pid)
                api.count("build")
    # from steam power on, roads inside a province decide how many people it feeds;
    # and a populous province without any level yet is worth its first one
    known = set(api.known or []) | set(api.practice or [])
    steam = "steam_power" in known or "fertiliser" in known or "green_revolution" in known
    if n < top and free - spent > floor + 100:
        steel = (api.stock or {}).get("steel", 0) or 0
        coal = (api.stock or {}).get("coal", 0) or 0
        rows = []
        for pid, p in provs.items():
            if p.get("owner") != "me" or not p.get("supplied") or pid in busy or pid in border:
                continue
            ppl = float(p.get("people") or 0)
            if ppl >= 6:
                rows.append((-ppl, pid))
        rows.sort()
        for ppl, pid in rows[:60]:
            if n >= top or free - spent < floor + 100:
                break
            p = provs[pid]
            dev = p.get("dev") or 0
            inf = p.get("infra") or 0
            if dev == 0 and -ppl >= 45 and coal >= 8:
                if _ok(api.cmd("develop P%d" % pid)):
                    spent += 50
                    coal -= 8
                    n += 1
                    api.count("develop_new")
                    continue
            if steam and inf < 2 and steel >= 6 * (inf + 1) + 20:
                if _ok(api.cmd("build P%d" % pid)):
                    spent += 30 * (inf + 1)
                    steel -= 6 * (inf + 1)
                    n += 1
                    api.count("build_works")
    return spent


def _depots(api, m, res, save):
    t = api.t
    if t - m.get("dp_t", -999) < 24 or res < 170:
        return 0.0
    deps = api.depots or {}
    for i in deps.values():
        if (i.get("opens_in") or 0) > 0:
            return 0.0
    rc = m.get("rescue")
    if rc is not None and rc not in deps and len(deps) < 60 and t - m.get("resc_t", -999) >= 240:
        m["dp_t"] = t
        m["resc_t"] = t
        m["rescue"] = None
        if _ok(api.cmd("depot P%d" % rc)):
            api.count("depot_rescue")
            return 150.0
        api.count("depot_rescue_fail")
        return 0.0
    # depots add 10 each to what we can administer, but never more than the age's own number:
    # beyond that only land far from every depot is worth another
    base = {"ancient": 80, "medieval": 110, "gunpowder": 150, "industrial": 210, "great-war": 290,
            "modern": 380, "space": 480}.get(str(api.age), 80)
    nprov = m.get("nprov", 0)
    adm = (api.people or {}).get("admin") or 80
    helps = len(deps) * 10 < base and nprov > 0.85 * adm
    remote = (m.get("fard") or 0) > 35 and res - save > 600
    if not (helps or remote) or len(deps) >= 60 or res - save < 250:
        return 0.0
    c = m.get("dcand")
    if c is None:
        return 0.0
    m["dp_t"] = t
    m["dcand"] = None
    if _ok(api.cmd("depot P%d" % c)):
        api.count("depot_open")
        return 150.0
    api.count("depot_fail")
    return 0.0


def _navy(api, m, free, egross, net):
    t = api.t
    if t - m.get("nv_t", -999) < 48 or free < 60 or egross < 40 or net < 3:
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
    most = 5 if str(api.age) in ("ancient", "medieval") else 12
    want = min(most, max(1, (ports + 1) // 2))
    if len(ships) + int(m.get("shp_wait", 0) > t) >= want:
        return 0.0
    uc = (api.unit_costs or {}).get("shp") or {}
    cr = uc.get("res", 0) or 0
    if cr + 50 > free:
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
        m["shp_wait"] = t + int(uc.get("hours", 48) or 48)
        return float(cr)
    api.count("shp_fail")
    return 0.0


def _roads(api, m, free):
    t = api.t
    if t - m.get("rd_t", -999) < 96 or free < 500:
        return 0.0
    known = set(api.known or [])
    if "roads" not in known:
        return 0.0
    m["rd_t"] = t
    st = api.stock or {}
    kind = "rail" if ("railways" in known and free > 3000 and (st.get("steel", 0) or 0) > 200) else "road"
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
    tries = 0
    for a, b2 in tg:
        if n >= 2 or tries >= 4:
            break
        k = "%s:%d:%d" % (kind, a, b2)
        if t < done.get(k, -1):
            continue
        tries += 1
        if _ok(api.cmd("%s P%d P%d" % (kind, a, b2))):
            done[k] = t + 1200
            n += 1
            api.count("road_" + kind)
        else:
            done[k] = t + 9600
    if len(done) > 300:
        for k in list(done.keys())[:80]:
            del done[k]
    return 80.0 * n


def _aff(api, typ, n, st, mp, keep):
    uc = (api.unit_costs or {}).get(typ)
    if not uc:
        return False
    if (st.get("res", 0) or 0) < (uc.get("res", 0) or 0) * n + keep:
        return False
    # a few men stay in the pool so that worn units can recover
    if mp < (uc.get("mp", 0) or 0) * n + 40:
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
    threat = _is_threat(m)
    cities = [c for c in (api.cities or []) if (provs.get(c) or {}).get("supplied")]
    if not cities:
        cities = [api.capital]
    inner = [c for c in cities if c not in border] or cities
    ci = m.get("ci", 0)
    gneed = m.get("gneed", 0)
    nm = counts.get("mil", 0)
    adm = (api.people or {}).get("admin") or 80
    growing = m.get("nprov", 0) < 0.95 * adm
    # a few scouts: only explored land can be taken
    if ("rec" in can and growing and api.unexplored and counts.get("rec", 0) < 3
            and t - m.get("rec_t", -999) >= 480 and _aff(api, "rec", 2, st, mp, 30)):
        m["rec_t"] = t
        if _ok(api.cmd("recruit rec 2")):
            mp -= _pay(api, "rec", 2, st)
            api.count("rec_rec", 2)
    if "mil" in can and nm < gneed and t - m.get("mil_t", -99) >= 24 and (nat > 0 or wars or res > 1500):
        n = min(12, gneed - nm)
        mc = ((api.unit_costs or {}).get("mil") or {}).get("mp", 8) or 8
        n = max(1, min(n, int((mp - 40) / mc)))
        if _aff(api, "mil", n, st, mp, 40):
            city = inner[ci % len(inner)]
            ci += 1
            r = api.cmd("recruit mil %d P%d" % (n, city))
            if not _ok(r):
                r = api.cmd("recruit mil %d" % n)
            if _ok(r):
                m["mil_t"] = t
                mp -= _pay(api, "mil", n, st)
                counts["mil"] = nm + n
                api.count("rec_mil", n)
    m["ci"] = ci
    if gross <= 0:
        return
    rr = st.get("res", 0) or 0
    lim = _share(api, m, wars) - 0.03
    if rr > save + 4000:
        lim += 0.08
    training = float(b.get("upkeep_in_training") or 0)
    if (upu + training) / gross > lim:
        api.count("rc_cap")
        return
    if wars:
        if nat < 0 and rr < -nat * 25:
            api.count("rc_broke")
            return
    elif nat < 0.10 * gross and rr < save + 1500:
        api.count("rc_thin")
        return
    if wars:
        keep = 60
    elif threat:
        keep = 100 + 0.5 * save
    else:
        keep = 60 + save
    line = dict(counts)
    line["mil"] = max(0, counts.get("mil", 0) - gneed)
    combat = max(1, sum(v for k, v in line.items() if k != "rec"))
    tg = {}
    for k, v in (MIX_THREAT if (threat or wars) else MIX).items():
        if k in can:
            tg[k] = v
    if not tg:
        tg = {"inf": 1.0}
    tot = sum(tg.values())
    for k in tg:
        tg[k] = tg[k] / tot
    if threat or wars:
        cd = api.city_dist or {}
        near = sorted(inner, key=lambda c: (cd.get(c) if cd.get(c) is not None else 99))
        inner = near[:6]
    if rr < 600:
        nb, q = 1, 2
    elif rr < 3000:
        nb, q = 3, 4
    else:
        nb, q = 5, 6
    if mp < 120:
        q = 2
    upp = b.get("upkeep_per_unit") or {}
    room = lim * gross - upu - training
    for _ in range(nb):
        if room <= 0:
            break
        best, gap = None, -0.02
        for k, w in tg.items():
            g = w - line.get(k, 0) / float(combat)
            if g > gap and _aff(api, k, q, st, mp, keep):
                best, gap = k, g
        if best is None:
            break
        city = inner[ci % len(inner)]
        ci += 1
        r = api.cmd("recruit %s %d P%d" % (best, q, city))
        if not _ok(r):
            r = api.cmd("recruit %s %d" % (best, q))
            if not _ok(r):
                break
        mp -= _pay(api, best, q, st)
        room -= q * (upp.get(best, 0.09) or 0.09)
        line[best] = line.get(best, 0) + q
        combat += q
        api.count("rec_" + best, q)
    m["ci"] = ci


def _disband(api, m, b, gross, upu, net, res, wars, units):
    """keep the army within its share of income; dear and idle kinds go first"""
    t = api.t
    if t - m.get("db_t", -999) < 24:
        return
    m["db_t"] = t
    threat = _is_threat(m)
    save = m.get("save") or 0
    share = _share(api, m, wars)
    need = 0.0
    core = CORE
    broke = net < 0 and res < -net * (5 if wars else 30)
    if broke:
        need = -net + 0.03 * gross
        core = 120
    if not wars and upu > (share + 0.08) * gross and res < save + 3000:
        need = max(need, upu - share * gross)
    upp = b.get("upkeep_per_unit") or {}
    gneed = m.get("gneed", 0)
    kinds = {}
    for u in units:
        kinds[u["type"]] = kinds.get(u["type"], 0) + 1
    ncombat = sum(v for k, v in kinds.items() if k not in ("mil", "rec"))
    nmil = kinds.get("mil", 0)
    # upkeep per unit really paid, distance included
    nominal = sum((upp.get(k, 0.09) or 0.09) * v for k, v in kinds.items())
    scale = min(3.0, max(1.0, upu / nominal)) if nominal > 0 else 1.0
    ids = []
    for u in units:
        if u["type"] == "rec" and (u.get("rdy") or 0) < 3 and not u.get("supplied") and need > 0:
            ids.append(u["id"])
    if need > 0:
        artmax = int((0.20 if (threat or wars) else 0.15) * ncombat)
        nart = kinds.get("art", 0)
        cands = []
        for u in units:
            ty = u["type"]
            if ty == "rec" or u.get("fighting") or u.get("state") in ("assault", "defending", "routing"):
                continue
            if ty == "art":
                rank = 0
            elif ty == "mil":
                rank = 3 if u.get("garrison") else 1
            elif ty in ("inf", "cav"):
                rank = 2
            else:
                rank = 4
            cands.append((rank, 0 if u.get("old") else 1, u.get("str") or 0, u.get("xp") or 0, u["id"], ty))
        cands.sort()
        capn = max(1, int(len(units) * 0.12))
        tot = 0.0
        for rank, o, s, x, i, ty in cands:
            if tot >= need or len(ids) >= capn:
                break
            if ty == "mil":
                if nmil <= gneed + 6:
                    continue
                nmil -= 1
            else:
                if ncombat <= core:
                    continue
                if ty == "art":
                    if nart <= artmax:
                        continue
                    nart -= 1
                ncombat -= 1
            ids.append(i)
            tot += (upp.get(ty, 0.07) or 0.07) * scale
    if ids:
        _batch(api, "disband", ids)
        api.count("disband", len(ids))


def _refit(api, m, free, wars):
    t = api.t
    if (api.old_units or 0) <= 0 or t - m.get("rf_t", -999) < 24 or free < 150:
        return 0.0
    m["rf_t"] = t
    budget = free - 100
    rc = api.refit_cost or {}
    st = dict(api.stock or {})
    by = {}
    for u in api.units:
        if u.get("old") and u.get("can_refit"):
            by.setdefault(u["type"], []).append(u["id"])
    spent = 0.0
    for ty in ("inf", "cav", "mil", "art", "atg", "arm", "mtn", "grn", "mec", "hvt", "rkt", "eng", "shp"):
        ids = by.get(ty)
        if not ids:
            continue
        c = rc.get(ty) or {}
        cr = c.get("res", 0) or 0
        # a refit costs readiness: small rests go at once, big ones by thirds
        n = len(ids) if (len(ids) <= 40 and not wars) else max(1, (len(ids) + 2) // 3)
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
            for k in ("steel", "oil", "rare"):
                st[k] = (st.get(k, 0) or 0) - (c.get(k, 0) or 0) * len(ids)
            api.count("refit", len(ids))
    return spent


def _counter(api, m, wars, units):
    """In a war others brought to us: take weakly held enemy provinces next door."""
    if not wars:
        return set()
    adm = (api.people or {}).get("admin") or 80
    if m.get("nprov", 0) > 1.3 * adm:
        return set()
    provs = api.provs
    names = api.owner_name or {}
    enemy = api.enemy or {}
    wset = set(wars)
    here = {}
    for u in units:
        if not u.get("front") or u.get("path") or u.get("fighting"):
            continue
        if u["type"] in ("rec", "mil", "art", "rkt", "eng", "atg"):
            continue
        if (u.get("rdy") or 0) < 65 or (u.get("str") or 0) < 60 or u.get("state") in BUSY_STATES:
            continue
        here.setdefault(u["prov"], []).append(u)
    targets = {}
    for pid in here:
        p = provs.get(pid) or {}
        if p.get("owner") != "me":
            continue
        skip = set(p.get("sea") or []) | set(p.get("river") or [])
        for nb in p.get("nbrs", []):
            if nb in skip or names.get(nb) not in wset:
                continue
            q = provs.get(nb)
            if not q or q.get("owner") != "enemy" or not q.get("visible"):
                continue
            targets.setdefault(nb, []).append(pid)
    ranked = []
    for tp, srcs in targets.items():
        e = enemy.get(tp) or {}
        es = float(e.get("str") or 0)
        ours = sum((u.get("str") or 0) for s in srcs for u in here[s])
        q = provs.get(tp) or {}
        hard = HARD.get(str(q.get("terrain")), 1.0)
        need = max(150.0, 2.5 * es * hard * (1.0 + 0.25 * (q.get("fort") or 0)))
        if ours >= need:
            ranked.append((need / max(1.0, ours), tp, need))
    ranked.sort()
    used = set()
    n = 0
    for _, tp, need in ranked:
        if n >= 3:
            break
        ids = []
        tot = 0.0
        for s in targets[tp]:
            for u in here[s]:
                if u["id"] in used or tot >= need * 1.3:
                    continue
                ids.append(u["id"])
                tot += u.get("str") or 0
        if tot < need:
            continue
        if _ok(api.cmd("move %s P%d" % (",".join(str(i) for i in ids), tp))):
            used.update(ids)
            n += 1
            api.count("counter")
    return used


def _settle(api, m, units, wars):
    """Peacetime growth: idle troops take the weakest worthwhile free land, next door or over the water."""
    if wars:
        return set()
    winter = _winter(api)
    t = api.t
    pp = api.people or {}
    adm = pp.get("admin") or 80
    nprov = m.get("nprov", 0)
    if nprov >= 1.0 * adm or len(pp.get("restless") or []) >= 6:
        return set()
    harsh_ok = nprov < 0.90 * adm
    provs = api.provs
    enemy = api.enemy or {}
    pool = []
    going = set()
    for u in units:
        path = u.get("path")
        if path:
            try:
                going.add(path[-1])
            except Exception:
                pass
            continue
        if u["type"] in NOLAND:
            continue
        if u.get("fighting") or u.get("garrison") or u.get("explore") or u.get("state") in BUSY_STATES:
            continue
        if (u.get("rdy") or 0) < 65 or (u.get("str") or 0) < 65:
            continue
        p = provs.get(u["prov"])
        if not p or p.get("owner") != "me":
            continue
        pool.append((u, _xy(p)))
    if len(pool) < 2:
        return set()
    cool = m.setdefault("cq", {})
    for k in list(cool.keys()):
        if cool[k] <= t:
            del cool[k]
    cand = {}
    for pid in (api.neutral_border or []):
        p = provs.get(pid) or {}
        sea = set(p.get("sea") or [])
        river = set(p.get("river") or [])
        for nb in p.get("nbrs", []):
            f = 1.6 if nb in sea else (1.3 if nb in river else 1.0)
            cand[nb] = min(f, cand.get(nb, 9.0))
    if api.transport_speed:
        for nb, zones in (api.overseas or {}).items():
            try:
                z = float(zones or 0)
            except Exception:
                z = 1.0
            if nb not in cand and z <= 3:
                cand[nb] = 1.9
    ranked = []
    for nb, f in cand.items():
        if nb in going or str(nb) in cool or nb in enemy:
            continue
        q = provs.get(nb)
        if not q or q.get("owner") != "neutral":
            continue
        if winter and (q.get("cold") or q.get("freezes")):
            continue
        rich = q.get("steel") or q.get("coal") or q.get("oil") or q.get("rare") or q.get("rubber")
        if q.get("harsh") and not (harsh_ok or rich):
            continue
        loc = q.get("locals")
        try:
            loc = 200.0 if loc is None else float(loc)
        except Exception:
            loc = 200.0
        if 0 < loc < 15:
            loc *= 100.0
        hard = HARD.get(str(q.get("terrain")), 1.0)
        need = max(150.0, 2.0 * loc * hard * f)
        worth = 0.3 + float(q.get("fert") or 0.5)
        worth *= 1.0 + math.sqrt(max(0.0, float(q.get("people") or 0)) / 20.0)
        if q.get("city"):
            worth *= 2.0
        if rich:
            worth *= 2.5
        if q.get("harsh"):
            worth *= 0.3
        ranked.append((need / worth, nb, need, _xy(q)))
    ranked.sort()
    if not ranked:
        api.count("settle_none")
    used = set()
    n = 0
    most = min(6, max(1, int(adm - nprov)))
    for _, tp, need, (x, y) in ranked[:24]:
        if n >= most:
            break
        near = []
        for u, (a, b2) in pool:
            if u["id"] in used:
                continue
            d = (a - x) ** 2 + (b2 - y) ** 2
            if d < 14400:
                near.append((d, u["id"], u.get("str") or 0))
        near.sort()
        ids = []
        tot = 0.0
        for d, uid, s in near:
            if tot >= need:
                break
            ids.append(uid)
            tot += s
        if tot < need or not ids:
            continue
        cool[str(tp)] = t + 240
        if _ok(api.cmd("move %s P%d" % (",".join(str(i) for i in ids), tp))):
            used.update(ids)
            n += 1
            api.count("settle")
        else:
            api.count("settle_fail")
    return used


def _orders(api, m, units, wars, used):
    t = api.t
    nprov = m.get("nprov", 0)
    pp = api.people or {}
    adm = pp.get("admin") or 80
    restless = len(pp.get("restless") or [])
    room = nprov < adm * 1.0 and restless < 6
    winter = _winter(api)
    can_exp = room and not winter and bool(api.neutral_border)
    gneed = m.get("gneed", 0)
    gars = sum(1 for u in units if u.get("garrison"))
    fr, ex, ga, xp, stop = [], [], [], [], []
    unexp = bool(api.unexplored)
    exn = sum(1 for u in units if u.get("expand"))
    # the line keeps most of its men: only a part of the army goes out for land
    exmax = 30 if (wars or _is_threat(m)) else max(40, len(units) // 3)
    again = can_exp and not wars and t - m.get("again_t", -9999) >= 240
    if again:
        m["again_t"] = t
    for u in units:
        uid = u["id"]
        if uid in used:
            continue
        ty = u["type"]
        fit = ty not in NOLAND
        if u.get("expand"):
            if not room:
                stop.append(uid)
            continue
        if u.get("garrison") or u.get("explore"):
            continue
        if u.get("front"):
            if u.get("fighting") or u.get("state") in BUSY_STATES:
                continue
            if ty == "mil" and gars < gneed:
                ga.append(uid)
                gars += 1
            elif (again and fit and exn < exmax and (u.get("str") or 0) >= 65
                  and (u.get("rdy") or 0) >= 60):
                ex.append(uid)
                exn += 1
            continue
        if u.get("path") or u.get("fighting"):
            continue
        if u.get("state") in BUSY_STATES:
            continue
        if ty == "rec":
            if unexp and (u.get("rdy") or 0) >= 20:
                xp.append(uid)
            continue
        if ty == "mil":
            if gars < gneed:
                ga.append(uid)
                gars += 1
            else:
                fr.append(uid)
            continue
        if can_exp and exn < exmax and fit and (u.get("str") or 0) >= 50:
            ex.append(uid)
            exn += 1
        else:
            fr.append(uid)
    if stop:
        _batch(api, "front", stop)
        api.count("exp_stop", len(stop))
    if ga:
        _batch(api, "garrison", ga)
        api.count("gar", len(ga))
    if ex:
        _batch(api, "expand", ex, " x2")
        api.count("expand", len(ex))
    if fr:
        _batch(api, "front", fr)
    if xp:
        _batch(api, "explore", xp)
    if not can_exp:
        api.count("exp_winter" if winter else ("exp_full" if not room else "exp_noland"))


def tick(api):
    m = api.mem
    t = api.t
    b = api.budget or {}
    upu = float(b.get("upkeep_units") or 0)
    upw = float(b.get("upkeep_works") or 0)
    net = b.get("net")
    if net is None:
        net = api.income or 0
    net = float(net)
    try:
        trade = _trade_income(api)
    except Exception:
        trade = 0.0
        api.count("trade_err")
    # gross income rebuilt from net, plus what our deposits fetch on the market
    gross = max(1.0, net + upu + upw, float(b.get("income") or 0)) + trade
    nat = b.get("net_after_training")
    nat = float(net if nat is None else nat) + trade
    net += trade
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
        api.cmd("frontweights 4 0.7")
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
        res -= _research(api, m, net)
    except Exception:
        api.count("research_err")
    save = m.get("save") or 0
    try:
        res -= _depots(api, m, res, save)
    except Exception:
        api.count("depot_err")
    if wars:
        # soldiers first while the war lasts
        try:
            _recruit(api, m, b, gross, upu, nat, res, wars, counts)
            res = min(res, float(api.res or 0))
        except Exception:
            api.count("recruit_err")
    try:
        res -= _refit(api, m, res - (0 if wars else 0.5 * save), wars)
    except Exception:
        api.count("refit_err")
    try:
        # the first warships guard the sea trade and pay for themselves
        res -= _navy(api, m, res - 0.5 * save, gross, net)
    except Exception:
        api.count("navy_err")
    try:
        res -= _econ(api, m, res - save, wars, net)
    except Exception:
        api.count("econ_err")
    try:
        res -= _roads(api, m, res - save)
    except Exception:
        api.count("road_err")
    if not wars:
        try:
            _recruit(api, m, b, gross, upu, nat, res, wars, counts)
        except Exception:
            api.count("recruit_err")
    try:
        _disband(api, m, b, gross, upu, net, float(api.res or 0), wars, units)
    except Exception:
        api.count("disband_err")
    used = set()
    if t % 12 == 0:
        try:
            if wars:
                used = _counter(api, m, wars, units)
            else:
                used = _settle(api, m, units, wars)
        except Exception:
            api.count("counter_err" if wars else "settle_err")
    try:
        _orders(api, m, units, wars, used)
    except Exception:
        api.count("orders_err")
```
