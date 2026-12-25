The review shows no war was ever started: `_aim` refused above 92% of administrable land, and we stand at 103%. Mild overreach costs only a few percent of yield, so conquest may now run to 150%, below the break-up point at 200%.

Target: Laurentia (155 provinces, 216 units, our 593). Its pact lapses at t6384 and is not renewed; other pacts are.

Upkeep: guns outnumber the infantry they support, so surplus old guns are disbanded daily, returning men for infantry. Spare coal is sold when cash is short, and needless depots stop.

New land starts at unrest 0.6, so each winning party leaves a garrison and spare guns help hold it. A final enemy depot is spared while its land would overload us. Mass service ends with the war.

```python
PRIO = ["crop_rotation", "pikes_crossbows", "irrigation", "iron_working", "roads", "siege_engines", "galleys",
        "horse_riding", "trebuchet", "masonry", "sailing", "stirrup", "hillmen", "castles",
        "gunpowder", "banking", "matchlock", "navigation", "steam_power", "rifling", "dragoons",
        "grenadiers", "ships_of_the_line", "steel_guns", "vaccination", "sanitation", "railways",
        "public_schooling", "field_engineering", "machine_guns", "fertiliser", "heavy_artillery",
        "combustion", "tanks", "anti_tank_guns", "assault_rifles", "antibiotics", "green_revolution",
        "mechanisation", "rocket_artillery", "heavy_armour", "flight", "ironclads", "jet_engines",
        "bombers", "dreadnoughts", "submarines", "contraception", "carriers", "rocketry",
        "composite_armour", "satellites", "guided_weapons", "ballistic_missiles"]
PR = {}
for _i in range(len(PRIO)):
    PR[PRIO[_i]] = _i

LINES = ["drilling", "refining", "conscription", "inf.weapons", "art.weapons", "inf.protection", "industry",
         "mining", "farming", "medicine", "logistics", "discipline", "drill", "staffwork", "art.protection",
         "mil.protection", "arm.weapons", "hvt.weapons", "mec.weapons", "rkt.weapons", "arm.protection",
         "mec.protection", "hvt.protection", "fieldworks", "mil.weapons", "atg.weapons"]
LINES_POOR = ["drilling", "refining", "conscription", "inf.weapons"]

MIX = {"mil": 0.10, "inf": 0.45, "art": 0.30, "mtn": 0.04, "grn": 0.06, "cav": 0.04, "eng": 0.01}
MIX_THREAT = {"mil": 0.12, "inf": 0.46, "art": 0.31, "mtn": 0.03, "grn": 0.05, "cav": 0.02, "eng": 0.01}
MIX_MODERN = {"mil": 0.04, "inf": 0.24, "art": 0.14, "mtn": 0.03, "grn": 0.04, "atg": 0.05,
              "arm": 0.14, "mec": 0.14, "hvt": 0.09, "rkt": 0.09}

# what is kept back from the market, by age (enough for the upgrade lines)
KEEP = {"ancient": {"steel": 120, "oil": 80, "rare": 40, "coal": 130, "rubber": 40},
        "medieval": {"steel": 250, "oil": 80, "rare": 40, "coal": 130, "rubber": 40},
        "gunpowder": {"steel": 500, "oil": 100, "rare": 50, "coal": 400, "rubber": 50}}
KEEP_LATE = {"steel": 8000, "oil": 4000, "rare": 1500, "coal": 3000, "rubber": 1200}

# armies of the neighbours as the review of year 900 showed them (units)
SEEN_UNITS = {"laurentia": 216, "anahuac": 644, "granada": 490, "andea": 11, "amazonia": 1826}

BUSY_STATES = ("routing", "shaken", "refitting", "digging")
THREAT = 1.25
SHOOTERS = ("art", "rkt")
STAYERS = ("rec", "mil", "art", "rkt", "eng", "atg")
POOR = 40.0          # gross income a day under which only the essentials are bought
FORCE = 120          # largest line army paid from the bank to settle free land
WAR_START = 1.20     # no new war above this share of what can be administered
WAR_FULL = 1.50      # no new assaults above this share (a realm breaks up at 2.0)
PLAN_HOURS = 48      # hours a war party prepares before it goes in


def _ok(r):
    return str(r).startswith("ok")


def _batch(api, verb, ids, tail=""):
    for j in range(0, len(ids), 150):
        api.cmd("%s %s%s" % (verb, ",".join(str(i) for i in ids[j:j + 150]), tail))


def _xy(p):
    return (p.get("x", 0) or 0, p.get("y0", 0) or 0)


def _num(x, d=0.0):
    try:
        return float(x)
    except Exception:
        return d


def _pact_on(api, f):
    pk = (api.pacts or {}).get(f)
    if not pk or pk.get("broken_by"):
        return False
    e = pk.get("ends")
    return e is None or e > api.t


def _loadfrac(api, m):
    pp = api.people or {}
    adm = _num(pp.get("admin"), 80.0) or 80.0
    load = max(_num(pp.get("load")), _num(m.get("nprov")))
    return load / adm


def _spare_seat(api, m, tp, f):
    """True when taking this seat could drop a whole realm on us that we cannot administer."""
    if tp not in (api.enemy_depots or {}) and tp not in set((api.enemy_capitals or {}).values()):
        return False
    adm = _num((api.people or {}).get("admin"), 80.0) or 80.0
    land = _num(((api.powers or {}).get(f) or {}).get("land"), 40.0)
    return _loadfrac(api, m) + land / adm > 1.95


def _threat(api, m):
    pw = api.powers or {}
    fr = api.fronts or {}
    mine = max(1.0, _num(m.get("nprov"), 1.0))
    worst = 0.0
    for f, fi in fr.items():
        info = pw.get(f) or {}
        worst = max(worst, _num(info.get("land")) / mine)
        seen = _num(fi.get("seen_str"))
        own = _num(fi.get("str"))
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
    hold = 0.0
    nb_n = 0
    best, bs = None, -1.0
    for pid, p in provs.items():
        if p.get("owner") != "me":
            continue
        nprov += 1
        if not p.get("supplied"):
            uns.append(pid)
        elif pid in border:
            hold += _num(p.get("holds"))
            nb_n += 1
        integ = p.get("integ")
        if integ is None:
            integ = 1.0
        if pid != cap and (integ < 0.97 or (p.get("unrest") or 0) > 0.15):
            gneed += min(p.get("garrison_need") or 1, 20)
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
    m["gneed"] = int(min(gneed, max(400, 0.4 * len(api.units or []))))
    m["far"] = [[f[1], f[2]] for f in far[:4]]
    m["dcand"] = best
    m["rescue"] = rescue
    # how many line units the border can feed, and how many one border province should hold
    m["cap"] = int(max(600.0, 1.6 * hold))
    m["fmax"] = int(max(60.0, min(240.0, 0.9 * hold / nb_n))) if nb_n else 200


def _strike(api):
    """Strength of everything that can be sent on an assault."""
    s = 0.0
    for u in (api.units or []):
        if (u.get("dom") or 0) == 0 and (u["type"] not in STAYERS or u["type"] in SHOOTERS):
            s += u.get("str") or 0
    return s


def _estimate(api, f):
    """Rough strength of a neighbour's whole army."""
    names = api.owner_name or {}
    enemy = api.enemy or {}
    land = _num(((api.powers or {}).get(f) or {}).get("land"), 40.0)
    n, tot = 0, 0.0
    for pid, who in names.items():
        if who != f:
            continue
        p = api.provs.get(pid)
        if p and p.get("visible"):
            n += 1
            tot += _num((enemy.get(pid) or {}).get("str"))
    est = 0.6 * land * tot / n if n else 0.0
    return max(est, 75.0 * SEEN_UNITS.get(f, 600))


def _aim(api, m):
    """Choose one clearly weaker neighbour, let its pact run out, attack while it goes well."""
    t = api.t
    fr = api.fronts or {}
    cool = m.setdefault("cool", {})
    n = m.get("nprov", 0)
    lf = _loadfrac(api, m)
    tgt = m.get("tgt")
    power = _strike(api)
    if tgt:
        fi = fr.get(tgt)
        why = None
        if fi is None:
            why = "gone"
        elif lf > WAR_FULL + 0.05:
            why = "full"
        elif power < 0.8 * _num(fi.get("seen_str")) or power < 4000:
            why = "strong"
        elif _pact_on(api, tgt):
            if t - m.get("tgt_t", t) > 1500:
                why = "pact"
        else:
            if m.get("tgt_w") is None:
                m["tgt_w"] = t
                m["tgt_n"] = n
            elif n >= m.get("tgt_n", 0) + 3:
                m["tgt_w"] = t
                m["tgt_n"] = n
            elif t - m["tgt_w"] > 1440:
                why = "stuck"
        if why:
            api.count("aim_end_" + why)
            cool[tgt] = t + (600 if why == "gone" else 2400)
            m["tgt"] = None
        return
    if lf > WAR_START or power < 8000:
        return
    if len(api.wars or []) > 1:
        return
    if len((api.people or {}).get("restless") or []) >= 8:
        return
    best, bs = None, 0.9 * power
    for f, fi in fr.items():
        if t < cool.get(f, -1):
            continue
        if power < 1.3 * _num(fi.get("seen_str")):
            continue
        pk = (api.pacts or {}).get(f)
        if _pact_on(api, f):
            e = pk.get("ends")
            if e is None or e - t > 1200:
                continue
        est = _estimate(api, f)
        if est < bs:
            best, bs = f, est
    if best:
        m["tgt"] = best
        m["tgt_t"] = t
        m["tgt_w"] = None
        api.count("aim")
        api.count("aim_" + best)


def _market(api, m):
    t = api.t
    if t - m.get("mk_t", -999) < 24 or not api.met:
        return
    m["mk_t"] = t
    st = api.stock or {}
    mk = api.market or {}
    age = str(api.age)
    early = age in KEEP
    broke = _num(api.res) < 600
    got = 0.0
    for g, keep in (KEEP[age] if early else KEEP_LATE).items():
        sp = (mk.get(g) or {}).get("sell_price") or 0
        # steel and coal have uses of their own: not for a song, unless the purse is empty
        low = 3.0 if early and g in ("steel", "coal") else 1.2
        if early and g == "coal" and broke and sp < low:
            low = 1.2
            keep = max(keep, 450)
        extra = int((st.get(g, 0) or 0) - keep)
        if extra < (10 if early else 50):
            continue
        if sp < low:
            continue
        if extra > 6000:
            n = 2500
        elif extra > 1500:
            n = 1000
        else:
            n = extra
        if g == "coal" and broke:
            n = min(n, 150)
        if _ok(api.cmd("sell %s %d" % (g, n))):
            api.count("sell_" + g, n)
            # a one-off sale of old stocks is not income
            if not (g == "coal" and broke):
                got += n * sp
    # what the market brings in a day, smoothed: it is income like any other
    old = m.get("trade")
    m["trade"] = got if old is None else 0.85 * old + 0.15 * got
    # idle money buys what builds and re-equips
    free = _num(api.res) - (m.get("save") or 0)
    if early:
        want = {"coal": 100, "steel": 110}
        if "pikes_crossbows" in (api.known or []):
            want["steel"] = 220 if age != "gunpowder" else 400
    else:
        want = {"steel": 2500, "coal": 800, "oil": 1500, "rare": 300}
    for g in ("steel", "coal", "oil", "rare"):
        if g not in want or free < 1500:
            continue
        lack = want[g] - (st.get(g, 0) or 0)
        info = mk.get(g) or {}
        have = info.get("stock") or 0
        price = info.get("buy_price") or 14
        n = int(min(lack, 0.5 * have, 0.2 * free / max(price, 1.0)))
        if n < 10:
            continue
        if _ok(api.cmd("buy %s %d" % (g, n))):
            free -= n * price
            api.count("buy_" + g, n)


def _diplo(api, m):
    t = api.t
    if t - m.get("dip_t", -999) < 24:
        return
    m["dip_t"] = t
    st = api.stock or {}
    tgt = m.get("tgt")
    late = t >= 7000
    for o in (api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance"):
            h = o.get("hours")
            if o.get("frm") == tgt or (late and (h is None or h > 500)):
                api.cmd("reject %s" % o.get("id"))
            else:
                api.cmd("accept %s" % o.get("id"))
        elif k == "trade":
            tg = o.get("they_give") or {}
            yg = o.get("you_give") or {}
            val = {"res": 1.0, "oil": 1.5, "rare": 2.0, "steel": 4.0, "mp": 3.0, "coal": 3.0, "rubber": 1.0}
            gin = 0.0
            for kk, v in tg.items():
                if not str(kk).startswith("P"):
                    gin += val.get(kk, 1.0) * (v or 0)
            gout = 0.0
            bad = "mp" in yg
            for kk, v in yg.items():
                if str(kk).startswith("P"):
                    bad = True
                    continue
                gout += val.get(kk, 1.0) * (v or 0)
                if (st.get(kk, 0) or 0) < (v or 0):
                    bad = True
            tried = m.setdefault("tried", {})
            key = str(o.get("id"))
            if not bad and gin > 0 and gin >= gout * 1.1 and key not in tried:
                if len(tried) > 200:
                    tried.clear()
                tried[key] = 1
                api.cmd("accept %s" % o.get("id"))
    pacts = api.pacts or {}
    pending = set()
    trading = set()
    for o in (api.offers_out or []):
        if o.get("kind") in ("trade", "supply"):
            trading.add(o.get("to"))
        elif o.get("kind") in ("pact", "alliance"):
            pending.add(o.get("to"))
    last = m.setdefault("pk", {})
    said = m.setdefault("said", {})
    acc = m.setdefault("acc", {})
    hire = m.setdefault("hire", {})
    access = set((api.economy or {}).get("access") or [])
    free = _num(api.res) - (m.get("save") or 0)
    tail = " 240"
    for f in (api.met or []):
        if f == tgt:
            continue
        # money is plentiful and men are not: ask the neighbours for recruits
        if (free > 2500 and (api.mp or 0) < 400 and f not in trading and _pact_on(api, f)
                and t - hire.get(f, -9999) >= 168):
            hire[f] = t
            if _ok(api.cmd("offer %s trade 750 res for 150 mp" % f)):
                api.count("hire_offer")
                free -= 750
        if f in pending:
            continue
        if _pact_on(api, f):
            e = (pacts.get(f) or {}).get("ends")
            if e is not None and e - t < 90 and t - last.get(f, -999) >= 24:
                last[f] = t
                if _ok(api.cmd("offer %s pact%s" % (f, tail))):
                    api.count("pact_renew")
                else:
                    api.count("pact_refused")
            elif f not in access and t - acc.get(f, -9999) >= 480:
                acc[f] = t
                api.cmd("offer %s access" % f)
            continue
        if t - last.get(f, -999) >= 48:
            last[f] = t
            api.cmd("offer %s pact%s" % (f, tail))
            api.count("pact_offer")
            if t - said.get(f, -9999) >= 1920:
                said[f] = t
                api.cmd("say %s Cascadia offers a short pact that both of us can renew. We never break a pact before its last hour." % f)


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
    short = m.get("nline", 0) < 0.8 * m.get("cap", 300)
    poor = m.get("gross", 0) < POOR
    fight = bool(wars or m.get("tgt"))
    if mp > 4000 or (mp > 1000 and (not short or (poor and not wars))):
        setp("service", "light")
    elif mp < 300 and short and (fight or (api.res or 0) > 4000):
        setp("service", "mass")
    elif pol.get("service") == "mass" and not fight:
        setp("service", "standard")
    elif 300 <= mp <= (500 if poor else 3000) and pol.get("service") == "light" and short:
        setp("service", "standard")


def _research(api, m, net):
    rs = list(api.research or [])
    tree = api.tree or {}
    res = float(api.res or 0)
    spent = 0.0
    m["save"] = 0
    if not api.discovery and len(rs) < 2:
        best, bs, bneed = None, 1e18, 0
        for d, i in tree.items():
            if i.get("status") != "open" or (i.get("gate") or 0) > 0:
                continue
            need = i.get("res_now")
            if need is None:
                c = i.get("cost") or {}
                need = c.get("res", 0) if isinstance(c, dict) else 0
            need = _num(need)
            hrs = _num(i.get("hours"), 5000.0)
            wait = max(0.0, need - res) / max(1.0, net)
            sc = (wait + hrs / 24.0 + 1.0) * (1.0 + 0.07 * PR.get(d, 60))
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
    if any(r[0] not in tree for r in rs):
        return spent
    save = m.get("save") or 0
    st = api.stock or {}
    # a realm living off its savings buys only the lines that pay at once
    rich = (m.get("gross", 0) >= POOR and net >= 0) or res > save + 1500
    for line in (LINES if rich else LINES_POOR):
        info = (api.tech or {}).get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        ok = True
        for k, v in cost.items():
            if k == "res":
                if res < (v or 0) + save + (200 if net >= 0 else 500):
                    ok = False
            elif (st.get(k, 0) or 0) < (v or 0):
                ok = False
            if not ok:
                break
        if ok and _ok(api.cmd("research " + line)):
            api.count("line")
            spent += cost.get("res", 0) or 0
            break
    return spent


def _econ(api, m, free, wars):
    t = api.t
    if t - m.get("ec_t", -999) < 12:
        return 0.0
    m["ec_t"] = t
    floor = 450 if wars else 150
    eco = api.economy or {}
    works = eco.get("works") or []
    n = len(works)
    top = int(4 + min(56, max(0.0, free) / 300.0))
    if n >= top or free < floor + 50:
        return 0.0
    busy = set()
    for w in works:
        try:
            busy.add(w[1])
        except Exception:
            pass
    rows = {}
    for e in (eco.get("provs") or []):
        rows[e.get("prov")] = e
    border = api.border or {}
    st = api.stock or {}
    coal = _num(st.get("coal"))
    steel = _num(st.get("steel"))
    known = set(api.known or [])
    steam = "steam_power" in known
    mean = max(1.0, _num((api.people or {}).get("world_mean"), 60.0))
    jobs = []
    for pid, p in api.provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or pid in busy:
            continue
        if wars and pid in border:
            continue
        e = rows.get(pid) or {}
        dev = int(e.get("dev") or p.get("dev") or 0)
        inf = int(e.get("infra") or p.get("infra") or 0)
        ppl = p.get("people") or 0
        city = 1 if p.get("city") else 0
        room = 2 + 1.5 * inf - (1 - city)
        y = _num(p.get("y"))
        agg = _num(e.get("agg") or p.get("agg"), 1.0) or 1.0
        integ = p.get("integ")
        share = 0.25 + 0.75 * (1.0 if integ is None else integ)
        share *= max(0.1, math.sqrt(max(0.0, ppl) / mean))
        lvl = dev + 1
        people_ok = ppl >= 50 * lvl
        if people_ok and lvl <= room and e.get("dev_cost", 1) is not None:
            gain = (0.30 * y + 0.8) * agg * share - 0.12 * (2 * dev + 1)
            if gain > 0.1:
                jobs.append((50.0 * lvl / gain, "develop", pid, 50.0 * lvl, 8.0 * lvl, 0.0))
        if inf < 3 and not p.get("harsh"):
            blocked = people_ok and lvl > room
            if blocked:
                jobs.append((60.0 + 25.0 * inf, "build", pid, 30.0 * (inf + 1), 0.0, 6.0 * (inf + 1)))
            elif steam and inf < 2 and ppl >= 30:
                jobs.append((130.0 + 60.0 * inf, "build", pid, 30.0 * (inf + 1), 0.0, 6.0 * (inf + 1)))
    jobs.sort()
    spent = 0.0
    fails = 0
    for pay, verb, pid, cr, cc, cs in jobs:
        if n >= top or fails >= 6 or free - spent < floor:
            break
        if cr + floor > free - spent or cc > coal or cs > steel:
            continue
        if _ok(api.cmd("%s P%d" % (verb, pid))):
            spent += cr
            coal -= cc
            steel -= cs
            n += 1
            api.count(verb)
        else:
            fails += 1
            api.count(verb + "_fail")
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
    if rc is not None and rc not in deps and len(deps) < 60:
        m["dp_t"] = t
        m["rescue"] = None
        if _ok(api.cmd("depot P%d" % rc)):
            api.count("depot_rescue")
            return 150.0
        api.count("depot_rescue_fail")
        return 0.0
    if free < 700 + (m.get("save") or 0):
        return 0.0
    # depots beyond the age's limit add nothing to what can be administered: only distance counts then
    lim = 2 + m.get("nprov", 0) // 13
    if len(deps) >= min(56, lim):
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


def _navy(api, m, free):
    t = api.t
    if t - m.get("nv_t", -999) < 48 or free < 300 or m.get("gross", 0) < POOR:
        return 0.0
    if "shp" not in (api.can_raise or []):
        return 0.0
    # while men are scarce and the age is young, soldiers come before ships
    if str(api.age) in ("ancient", "medieval") and (api.mp or 0) < 300:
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
    cands = []
    for c in (api.cities or []):
        p = api.provs.get(c) or {}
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
    if t - m.get("rd_t", -999) < 96 or free < 300 or m.get("gross", 0) < POOR:
        return 0.0
    known = set(api.known or [])
    if "roads" not in known:
        return 0.0
    m["rd_t"] = t
    st = api.stock or {}
    kind = "rail" if ("railways" in known and free > 3000 and (st.get("steel", 0) or 0) > 300) else "road"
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
    before = _num(api.res)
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
    return max(80.0 * n, before - _num(api.res))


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


def _settlers(api, m, b, nat, res, counts):
    """Scouts, and line infantry paid from the bank while there is free land to take."""
    t = api.t
    if t - m.get("st_t", -999) < 24:
        return
    m["st_t"] = t
    can = set(api.can_raise or [])
    st = dict(api.stock or {})
    st["res"] = res
    mp = api.mp or 0
    city = api.capital
    if "rec" in can and api.unexplored and counts.get("rec", 0) < 4 and m.get("recs", 0) < 20:
        n = min(2, 4 - counts.get("rec", 0))
        if _aff(api, "rec", n, st, mp, 60) and _ok(api.cmd("recruit rec %d P%d" % (n, city))):
            m["recs"] = m.get("recs", 0) + n
            mp -= _pay(api, "rec", n, st)
            api.count("rec_rec", n)
    ntar = m.get("ntar", 0)
    if ntar <= 0 or "inf" not in can or _loadfrac(api, m) > 0.90:
        return
    line = sum(v for k, v in counts.items() if k not in ("rec", "mil")) + int(_num(b.get("in_training")))
    want = min(FORCE, 40 + 6 * ntar)
    n = min(15, want - line)
    if n <= 0:
        return
    # the bank must carry the larger army for 80 days and still pay the scholars
    per = _num((b.get("upkeep_per_unit") or {}).get("inf"), 0.09) or 0.09
    deficit = max(0.0, -(nat - 1.5 * per * n))
    keep = max(300.0, _num(m.get("save"))) + 80.0 * deficit
    while n >= 3 and not _aff(api, "inf", n, st, mp, keep):
        n -= 3
    if n < 3:
        api.count("settle_poor")
        return
    if _ok(api.cmd("recruit inf %d P%d" % (n, city))):
        api.count("rec_settle", n)


def _recruit(api, m, b, gross, upu, nat, res, wars, counts):
    t = api.t
    can = set(api.can_raise or [])
    st = dict(api.stock or {})
    st["res"] = res
    mp = api.mp or 0
    save = m.get("save") or 0
    provs = api.provs
    border = api.border or {}
    threat = (m.get("threat", 0) or 0) >= THREAT or bool(m.get("tgt"))
    cities = [c for c in (api.cities or []) if (provs.get(c) or {}).get("supplied")]
    if not cities:
        cities = [api.capital]
    inner = [c for c in cities if c not in border] or cities
    ci = m.get("ci", 0)
    # guns on garrison duty do the work of militia
    gneed = max(0, m.get("gneed", 0) - m.get("gart", 0))
    nm = counts.get("mil", 0)
    if "mil" in can and nm < gneed and t - m.get("mil_t", -99) >= 24 and (nat > 0 or wars or res > 300):
        n = min(12 + gneed // 20, gneed - nm)
        if not _aff(api, "mil", n, st, mp, 40):
            n = min(4, n)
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
    training = float(b.get("upkeep_in_training") or 0)
    line = dict(counts)
    line["mil"] = max(0, counts.get("mil", 0) - gneed)
    combat = max(1, sum(v for k, v in line.items() if k != "rec"))
    # never more men than the border can feed
    if combat + int(b.get("in_training") or 0) >= m.get("cap", 300):
        api.count("rc_fed_cap")
        return
    rr = st.get("res", 0) or 0
    if wars:
        lim = 0.80
    elif threat:
        lim = 0.62
    else:
        lim = 0.42
    if rr > save + 1500:
        lim += 0.08
    # a large bank carries a larger army for a few hundred days
    if rr > save + 4000:
        lim += 0.10 + min(0.8, (rr - save - 4000.0) / (300.0 * gross))
    if (upu + training) / gross > lim:
        api.count("rc_cap")
        return
    if wars:
        if nat < 0 and rr < -nat * 25:
            api.count("rc_broke")
            return
    elif nat < 0.10 * gross and rr < save + 1500:
        return
    if wars:
        keep = 60
    elif threat:
        keep = 150 + 0.5 * save
    else:
        keep = 150 + save
    modern = "mec" in can or "arm" in can
    mix = MIX_MODERN if modern else (MIX_THREAT if threat else MIX)
    tg = {}
    for k, v in mix.items():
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
    if rr < 600 or mp < 60:
        nb, q = 2, 2
    elif rr < 3000 or mp < 400:
        nb, q = 3, 4
    else:
        nb, q = 5, 8
    upp = b.get("upkeep_per_unit") or {}
    room = lim * gross - upu - training
    for _ in range(nb):
        if room <= 0:
            break
        best, gap = None, -9.0
        for k, w in tg.items():
            g = w - line.get(k, 0) / float(combat)
            if g > gap and _aff(api, k, q, st, mp, keep):
                best, gap = k, g
        # without steel a modern army would become all militia: better to wait
        if best is None or gap < -0.35:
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


def _trim(api, m, net, units, counts, used):
    """Guns beyond what the infantry can escort go home: they cost the most upkeep, and half
    their men come back to the pool to be raised as infantry."""
    if api.t % 24 != 0 or (net >= 0 and (api.mp or 0) >= 150):
        return
    foot = sum(counts.get(k, 0) for k in ("inf", "cav", "mtn", "grn", "mot", "mec", "arm", "hvt"))
    extra = counts.get("art", 0) - m.get("gart", 0) - int(max(120, 1.05 * foot))
    if extra <= 0:
        return
    c = [(0 if u.get("old") else 1, u.get("str") or 0, u["id"]) for u in units
         if u["type"] == "art" and u["id"] not in used and not u.get("garrison")
         and not u.get("fighting") and u.get("state") not in ("assault", "defending", "routing")]
    c.sort()
    ids = [a[2] for a in c[:min(extra, 30)]]
    if ids:
        _batch(api, "disband", ids)
        used.update(ids)
        api.count("trim_art", len(ids))


def _disband(api, m, b, gross, upu, net, res, wars, units, counts, used):
    t = api.t
    if t - m.get("db_t", -999) < 24:
        return
    m["db_t"] = t
    threat = (m.get("threat", 0) or 0) >= THREAT or bool(m.get("tgt"))
    save = m.get("save") or 0
    gneed = m.get("gneed", 0)
    upp = b.get("upkeep_per_unit") or {}
    hi = 0.90 if threat else 0.72
    lo = 0.75 if threat else 0.60
    settling = m.get("ntar", 0) > 0 or bool(m.get("claim"))
    if settling:
        rich = max(200.0, -net * 40.0)
    else:
        rich = 1500.0
    need = 0.0
    days = 5 if wars else 12
    if net < 0 and res < -net * days:
        need = -net + 0.03 * gross
    elif not wars and not m.get("tgt") and gross > 0 and upu > hi * gross and res < save + rich:
        need = upu - lo * gross
    if need <= 0:
        # more militia than the border can feed only eats the stores of the rest
        nline = m.get("nline", 0)
        over = int(nline - 1.25 * m.get("cap", 300))
        spare = counts.get("mil", 0) - gneed
        n = min(over, spare, max(5, len(units) // 20))
        if n > 0:
            c = [((u.get("str") or 0), u["id"]) for u in units
                 if u["type"] == "mil" and not u.get("garrison") and not u.get("fighting")
                 and u["prov"] != api.capital]
            c.sort()
            ids = [i for _, i in c[:n]]
            if ids:
                _batch(api, "disband", ids)
                api.count("disband_over", len(ids))
        return
    nmil = 0
    nrec = 0
    ncombat = 0
    foot = counts.get("inf", 0) + counts.get("cav", 0)
    many_guns = counts.get("art", 0) > 0.7 * foot
    cands = []
    for u in units:
        ty = u["type"]
        if ty == "mil":
            nmil += 1
        elif ty == "rec":
            nrec += 1
        else:
            ncombat += 1
        if u["id"] in used:
            continue
        if u.get("fighting") or u.get("state") in ("assault", "defending", "routing"):
            continue
        if u["prov"] == api.capital and ty == "mil":
            continue
        if ty == "rec":
            rank = 0
        elif u.get("garrison"):
            rank = 5
        elif ty == "art" and many_guns:
            rank = 1
        elif ty == "mil":
            rank = 2
        elif ty in ("inf", "cav"):
            rank = 3
        else:
            rank = 4
        cands.append((rank, 0 if u.get("old") else 1, u.get("str") or 0, u["id"], ty))
    cands.sort()
    ids = []
    tot = 0.0
    capn = max(1, int(len(units) * 0.10))
    for rank, o, s, i, ty in cands:
        if tot >= need or len(ids) >= capn:
            break
        if ty == "rec":
            if nrec <= 4:
                continue
            nrec -= 1
        elif ty == "mil":
            if nmil <= gneed:
                continue
            nmil -= 1
        else:
            if ncombat <= 40 or rank == 5:
                continue
            ncombat -= 1
        ids.append(i)
        tot += upp.get(ty, 0.07) or 0.07
    if ids:
        _batch(api, "disband", ids)
        used.update(ids)
        api.count("disband", len(ids))


def _refit(api, m, free, used):
    t = api.t
    if (api.old_units or 0) <= 0 or t - m.get("rf_t", -999) < 24 or free < 500:
        return 0.0
    m["rf_t"] = t
    budget = free - 300
    rc = api.refit_cost or {}
    st = dict(api.stock or {})
    by = {}
    for u in api.units:
        if u.get("old") and u.get("can_refit") and u["id"] not in used:
            by.setdefault(u["type"], []).append(u["id"])
    spent = 0.0
    for ty in ("inf", "art", "arm", "hvt", "mec", "rkt", "mtn", "grn", "atg", "cav", "mil", "eng", "shp"):
        ids = by.get(ty)
        if not ids:
            continue
        c = rc.get(ty) or {}
        cr = c.get("res", 0) or 0
        n = max(min(len(ids), 20), (len(ids) + 1) // 2)
        if cr > 0:
            n = min(n, int((budget - spent) / cr))
        for k in ("steel", "oil", "rare"):
            ck = c.get(k, 0) or 0
            if ck > 0:
                n = min(n, int((st.get(k, 0) or 0) / ck))
        if n <= 0:
            continue
        ids = ids[:min(n, 300)]
        done = 0
        for j in range(0, len(ids), 150):
            part = ids[j:j + 150]
            if _ok(api.cmd("refit %s" % ",".join(str(i) for i in part))):
                done += len(part)
        if done:
            spent += cr * done
            for k in ("steel", "oil", "rare"):
                st[k] = (st.get(k, 0) or 0) - (c.get(k, 0) or 0) * done
            api.count("refit", done)
    return spent


def _hard(q, wet):
    h = {"forest": 1.25, "hill": 1.5, "mountain": 2.0}.get(str(q.get("terrain")), 1.0)
    if q.get("city"):
        h += 0.25
    h *= 1.0 + 0.25 * (q.get("fort") or 0)
    if wet:
        h *= 1.5
    return h


def _pick(pool, sx, sy, need, guns_max):
    """Nearest units first until the strength is there; guns only up to a share of it."""
    order = sorted(pool, key=lambda a: (a[0] - sx) ** 2 + (a[1] - sy) ** 2)
    tot = 0.0
    gun = 0.0
    pick = []
    for a in order:
        if tot >= need:
            break
        if a[4]:
            if gun + a[3] > guns_max * need:
                continue
            gun += a[3]
        pick.append(a)
        tot += a[3]
    return pick, tot


def _claim(api, m, units, wars):
    """Take free provinces, and those of the chosen target, with parties that gather first
    and then go in together. War parties also plan the attack before they go."""
    t = api.t
    provs = api.provs
    enemy = api.enemy or {}
    names = api.owner_name or {}
    tgt = m.get("tgt")
    hot = bool(tgt) and not _pact_on(api, tgt)
    cl = m.setdefault("claim", {})
    cool = m.setdefault("ccool", {})
    by = {}
    for u in units:
        by[u["id"]] = u
    reserved = set()
    home = []
    for k in list(cl.keys()):
        c = cl[k]
        tp = int(k)
        q = provs.get(tp) or {}
        war = c.get("war")
        ids = [i for i in c["ids"] if i in by]
        c["ids"] = ids
        if q.get("owner") == "me":
            api.count("war_won" if war else "claim_won")
            if war:
                # conquered land is close to rising: one of the party, a gun if there is one, stays on guard
                there = [i for i in ids if by[i]["prov"] == tp and not by[i].get("fighting")]
                there.sort(key=lambda i: (0 if by[i]["type"] in SHOOTERS else 1, by[i].get("str") or 0))
                if there and _ok(api.cmd("garrison %d" % there[0])):
                    reserved.add(there[0])
                    api.count("gar_party")
            del cl[k]
            continue
        force = sum((by[i].get("str") or 0) for i in ids)
        if war:
            bad = (q.get("owner") == "enemy" and names.get(tp) != war) or _pact_on(api, war)
            if not c["go"] and (war != tgt or (provs.get(c["src"]) or {}).get("owner") != "me"):
                bad = True
        else:
            bad = q.get("owner") != "neutral"
        if bad or force < 0.35 * c["need"] or t - c["t"] > 720:
            api.count("war_lost" if war else "claim_lost")
            cool[k] = t + (240 if war else 720)
            home += ids
            del cl[k]
            continue
        reserved.update(ids)
        if not c["go"]:
            at = [i for i in ids if by[i]["prov"] == c["src"] and not by[i].get("path")]
            sat = sum((by[i].get("str") or 0) for i in at)
            full = len(at) == len(ids) or (t - c["t"] >= 192 and sat >= 0.7 * c["need"])
            if full and war:
                es = _num((enemy.get(tp) or {}).get("str"))
                if c.get("pr") is None:
                    c["pr"] = t
                    if es > 0:
                        api.cmd("prepare %s P%d" % (",".join(str(i) for i in at), tp))
                        continue
                # nobody to plan against: go at once
                if es > 0 and t - c["pr"] < PLAN_HOURS:
                    continue
                # the garrison may have grown while we planned
                if sat < 1.8 * es * c.get("hard", 1.0):
                    api.count("war_off")
                    cool[k] = t + 240
                    reserved.difference_update(ids)
                    home += ids
                    del cl[k]
                    continue
            if full:
                if _ok(api.cmd("move %s P%d" % (",".join(str(i) for i in at), tp))):
                    c["go"] = 1
                    c["mv"] = t
                    ats = set(at)
                    for i in ids:
                        if i not in ats:
                            reserved.discard(i)
                    c["ids"] = at
                    if war:
                        api.count("war_go")
                else:
                    api.count("claim_nogo")
                    cool[k] = t + 1440
                    reserved.difference_update(ids)
                    home += ids
                    del cl[k]
            elif t - c["mv"] >= 48:
                c["mv"] = t
                late = [i for i in ids if by[i]["prov"] != c["src"] and not by[i].get("path")]
                if late:
                    _batch(api, "move", late, " P%d" % c["src"])
        elif t - c["mv"] >= 24:
            c["mv"] = t
            idle = [i for i in ids if not by[i].get("path") and not by[i].get("fighting")]
            if idle:
                _batch(api, "move", idle, " P%d" % tp)
    if home:
        _batch(api, "front", home, " max%d" % m.get("fmax", 200))
    if t % 12 != 0:
        return reserved

    room = _loadfrac(api, m)
    restless = len((api.people or {}).get("restless") or [])
    pool = []
    for u in units:
        gun = u["type"] in SHOOTERS
        if u["id"] in reserved or (u["type"] in STAYERS and not gun) or u.get("path") or u.get("fighting"):
            continue
        if u.get("garrison"):
            continue
        if u["type"] in ("arm", "hvt") and not hot:
            continue
        if u.get("state") in ("routing", "shaken", "refitting"):
            continue
        if (u.get("str") or 0) < 70 or (u.get("rdy") or 0) < 55:
            continue
        p = provs.get(u["prov"])
        if p:
            x, y = _xy(p)
            pool.append((x, y, u["id"], u.get("str") or 0, gun))

    # the chosen target first
    if hot and room < WAR_FULL and restless < 40:
        deps = api.enemy_depots or {}
        caps = set((api.enemy_capitals or {}).values())
        seat = None
        for pid in caps:
            if names.get(pid) == tgt and pid in provs:
                seat = _xy(provs[pid])
        cand = {}
        for pid, p in provs.items():
            if p.get("owner") != "me" or not p.get("supplied"):
                continue
            water = set(p.get("sea") or []) | set(p.get("river") or [])
            for nb in p.get("nbrs", []):
                if names.get(nb) != tgt or str(nb) in cl or t < cool.get(str(nb), -1):
                    continue
                q = provs.get(nb)
                if not q or q.get("owner") != "enemy" or _spare_seat(api, m, nb, tgt):
                    continue
                w = 1 if nb in water else 0
                key = (w, -_num(p.get("stock")), pid)
                if nb not in cand or key < cand[nb]:
                    cand[nb] = key
        goals = []
        for nb, (w, _, src) in cand.items():
            q = provs[nb]
            hard = _hard(q, w)
            es = _num((enemy.get(nb) or {}).get("str"))
            need = max(300.0, 3.0 * es * hard)
            val = 1.0
            if q.get("city"):
                val += 0.7
            if nb in deps or nb in caps:
                val += 3.0
            for g in ("steel", "coal", "rare", "oil", "rubber"):
                val += 0.3 * min(3.0, _num(q.get(g)))
            if q.get("harsh"):
                val *= 0.5
            if seat:
                x, y = _xy(q)
                d = math.sqrt((x - seat[0]) ** 2 + (y - seat[1]) ** 2)
                val *= 1.0 + 20.0 / (20.0 + d)
            goals.append((-val / math.sqrt(need), nb, src, need, hard))
        goals.sort()
        nwar = sum(1 for c in cl.values() if c.get("war"))
        for _, nb, src, need, hard in goals[:40]:
            if nwar >= 10 or not pool:
                break
            sx, sy = _xy(provs[src])
            pick, tot = _pick(pool, sx, sy, need, 0.45)
            if tot < need or all(a[4] for a in pick):
                continue
            ids = [a[2] for a in pick]
            away = [i for i in ids if by[i]["prov"] != src]
            if away and not _ok(api.cmd("move %s P%d" % (",".join(str(i) for i in away), src))):
                cool[str(nb)] = t + 240
                api.count("war_nopath")
                continue
            here = [i for i in ids if by[i]["prov"] == src]
            if here:
                _batch(api, "hold", here)
            cl[str(nb)] = {"t": t, "mv": t, "ids": ids, "need": need, "src": src, "go": 0,
                           "war": tgt, "hard": hard}
            reserved.update(ids)
            got = set(ids)
            pool = [a for a in pool if a[2] not in got]
            nwar += 1
            api.count("war_party")

    # what free land is there to take
    foreign = [w for w in wars if w != tgt]
    if room > 0.95 or restless >= 15 or foreign:
        m["ntar"] = 0
        return reserved
    mean = max(1.0, _num((api.people or {}).get("world_mean"), 60.0))
    srcs = {}
    for pid, p in provs.items():
        if p.get("owner") != "me" or not p.get("supplied"):
            continue
        water = set(p.get("sea") or []) | set(p.get("river") or [])
        for nb in p.get("nbrs", []):
            q = provs.get(nb)
            if not q or q.get("owner") != "neutral" or nb in enemy or str(nb) in cl:
                continue
            if t < cool.get(str(nb), -1):
                continue
            wet = 1 if nb in water else 0
            old = srcs.get(nb)
            if old is None or wet < old[0]:
                srcs[nb] = (wet, pid)
    # the militia may be given in units or in strength points
    top = 0.0
    for nb in srcs:
        top = max(top, _num(provs[nb].get("locals")))
    scale = 100.0 if 0 < top <= 15 else 1.0
    ranked = []
    for nb, (wet, src) in srcs.items():
        q = provs[nb]
        dep = 0.0
        for g in ("steel", "coal", "rare", "oil", "rubber"):
            dep += _num(q.get(g))
        if q.get("harsh") and dep <= 0:
            continue
        loc = q.get("locals")
        loc = 250.0 if loc is None else _num(loc) * scale
        cover = {"forest": 1.25, "hill": 1.5, "mountain": 2.0}.get(str(q.get("terrain")), 1.0)
        need = max(120.0, 2.4 * loc * math.sqrt(cover) * (1.35 if wet else 1.0))
        ppl = _num(q.get("people"), 2.0)
        val = 0.15 + _num(q.get("y")) * max(0.1, math.sqrt(max(0.0, ppl) / mean)) + 2.0 * dep
        if q.get("city"):
            val += 0.5
        ranked.append((-val / math.sqrt(need), nb, src, need))
    ranked.sort()
    m["ntar"] = len(ranked)
    pool = [a for a in pool if not a[4]]
    adm = _num((api.people or {}).get("admin"), 80.0) or 80.0
    most = min(25, int(0.95 * adm - room * adm))
    for _, nb, src, need in ranked[:60]:
        if not pool or len(cl) >= most:
            break
        sx, sy = _xy(provs[src])
        pick, tot = _pick(pool, sx, sy, need, 0.0)
        if tot < need:
            continue
        ids = [a[2] for a in pick]
        away = [i for i in ids if by[i]["prov"] != src]
        if away and not _ok(api.cmd("move %s P%d" % (",".join(str(i) for i in away), src))):
            cool[str(nb)] = t + 480
            api.count("claim_nopath")
            continue
        cl[str(nb)] = {"t": t, "mv": t, "ids": ids, "need": need, "src": src, "go": 0}
        reserved.update(ids)
        got = set(ids)
        pool = [a for a in pool if a[2] not in got]
        api.count("claim")
    if len(cool) > 400:
        for k in list(cool.keys()):
            if cool[k] < t:
                del cool[k]
    return reserved


def _attack(api, m, foes, units):
    """Take weakly held provinces next door from factions at war with us or from the chosen target."""
    if not foes or _loadfrac(api, m) > WAR_FULL:
        return set()
    if len((api.people or {}).get("restless") or []) >= 40:
        return set()
    provs = api.provs
    names = api.owner_name or {}
    enemy = api.enemy or {}
    cl = m.get("claim") or {}
    here = {}
    guns = {}
    for u in units:
        if not u.get("front") or u.get("path") or u.get("fighting"):
            continue
        if (u.get("rdy") or 0) < 65 or (u.get("str") or 0) < 60 or u.get("state") in BUSY_STATES:
            continue
        ty = u["type"]
        if ty in SHOOTERS:
            guns.setdefault(u["prov"], []).append(u["id"])
        elif ty not in STAYERS:
            here.setdefault(u["prov"], []).append(u)
    targets = {}
    wet = {}
    for pid in here:
        p = provs.get(pid) or {}
        if p.get("owner") != "me" or (p.get("stock") or 0) < 100:
            continue
        water = set(p.get("sea") or []) | set(p.get("river") or [])
        for nb in p.get("nbrs", []):
            if names.get(nb) not in foes or str(nb) in cl:
                continue
            q = provs.get(nb)
            if not q or q.get("owner") != "enemy" or not q.get("visible"):
                continue
            if _spare_seat(api, m, nb, names.get(nb)):
                continue
            targets.setdefault(nb, []).append(pid)
            if nb not in water:
                wet[nb] = False
            else:
                wet.setdefault(nb, True)
    ranked = []
    for tp, srcs in targets.items():
        es = _num((enemy.get(tp) or {}).get("str"))
        ours = sum((u.get("str") or 0) for s in srcs for u in here[s])
        q = provs.get(tp) or {}
        need = max(150.0, 2.7 * es * _hard(q, wet.get(tp)))
        if ours >= need:
            val = 1.0 + (1.0 if q.get("city") else 0.0) + (2.0 if tp in (api.enemy_depots or {}) else 0.0)
            ranked.append((need / max(1.0, ours) / val, tp, need))
    ranked.sort()
    used = set()
    fired = m.setdefault("atk", {})
    for k in list(fired.keys()):
        if api.t - fired[k] > 96:
            del fired[k]
    n = 0
    top = 3 + min(9, len(units) // 300)
    for _, tp, need in ranked:
        if n >= top:
            break
        ids = []
        tot = 0.0
        for s in sorted(targets[tp], key=lambda s: -len(here[s])):
            for u in here[s]:
                if u["id"] in used:
                    continue
                if tot >= need * 1.4:
                    break
                ids.append(u["id"])
                tot += u.get("str") or 0
        if tot < need:
            continue
        ok = False
        for j in range(0, len(ids), 150):
            if _ok(api.cmd("move %s P%d" % (",".join(str(i) for i in ids[j:j + 150]), tp))):
                ok = True
        if not ok:
            continue
        used.update(ids)
        n += 1
        api.count("attack")
        if _num((enemy.get(tp) or {}).get("str")) > 0:
            gl = []
            for s in targets[tp]:
                gl += [i for i in guns.get(s, []) if i not in used]
            gl = gl[:60]
            if gl and _ok(api.cmd("prepare %s P%d" % (",".join(str(i) for i in gl), tp))):
                used.update(gl)
                fired[str(tp)] = api.t
    return used


def _orders(api, m, units, wars, used):
    provs = api.provs
    gneed = m.get("gneed", 0)
    gars = sum(1 for u in units if u.get("garrison"))
    fr, ga, xp = [], [], []
    unexp = bool(api.unexplored)
    fired = m.get("atk") or {}
    spare_guns = []
    nguns = 0
    freed = []
    for u in units:
        uid = u["id"]
        ty = u["type"]
        if ty == "art" and not u.get("garrison"):
            nguns += 1
        if uid in used:
            continue
        if u.get("garrison"):
            # guns go back to the line once the militia can do the work alone
            if ty == "art" and gars - len(freed) > gneed + 10 and not u.get("path"):
                freed.append(uid)
            continue
        if u.get("expand") or u.get("explore"):
            continue
        if u.get("front"):
            if u.get("fighting") or u.get("state") in BUSY_STATES:
                continue
            if ty == "mil" and gars < gneed:
                ga.append(uid)
                gars += 1
            elif ty == "art":
                spare_guns.append(uid)
            continue
        if u.get("path") or u.get("state") in BUSY_STATES:
            continue
        plan = u.get("plan")
        if plan is not None and plan >= 0 and str(plan) in fired:
            if (provs.get(plan) or {}).get("owner") == "enemy":
                continue
        if ty == "rec":
            if unexp:
                xp.append(uid)
            continue
        if ty == "mil" and gars < gneed:
            ga.append(uid)
            gars += 1
            continue
        fr.append(uid)
    # too few militia for the new land: guns the infantry cannot use stand guard
    lack = min(gneed - gars, nguns - 110, 15)
    if lack > 0 and spare_guns:
        ga += spare_guns[:lack]
        api.count("gar_guns", min(lack, len(spare_guns)))
    fr += freed
    if ga:
        _batch(api, "garrison", ga)
        api.count("gar", len(ga))
    if fr:
        _batch(api, "front", fr, " max%d" % m.get("fmax", 200))
    if xp:
        _batch(api, "explore", xp)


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
    # gross income rebuilt from net, whatever budget.income means
    gross = max(1.0, net + upu + upw, float(b.get("income") or 0))
    nat = b.get("net_after_training")
    nat = float(net if nat is None else nat)
    # sales on the open market are most of what this realm earns
    trade = 0.9 * _num(m.get("trade"))
    gross += trade
    net += trade
    nat += trade
    m["gross"] = gross
    res = float(api.res or 0)
    wars = list(api.wars or [])
    units = [u for u in (api.units or []) if (u.get("dom") or 0) == 0 and not u.get("at_sea")]
    counts = {}
    gart = 0
    for u in units:
        counts[u["type"]] = counts.get(u["type"], 0) + 1
        if u["type"] == "art" and u.get("garrison"):
            gart += 1
    m["gart"] = gart
    if "v900" not in m:
        m["v900"] = 1
        m["cool"] = {}
        m["tgt"] = None
        api.cmd("frontweights 4 0.5")
    if "nprov" not in m or t % 24 == 0 or "aimed" not in m:
        try:
            _scan(api, m)
        except Exception:
            api.count("scan_err")
        try:
            _threat(api, m)
        except Exception:
            api.count("threat_err")
        m["nline"] = max(0, len(units) - counts.get("rec", 0) - min(counts.get("mil", 0), m.get("gneed", 0)))
        try:
            _aim(api, m)
        except Exception:
            api.count("aim_err")
        m["aimed"] = 1
    used = set()
    try:
        used = _claim(api, m, units, wars)
    except Exception:
        api.count("claim_err")
        for c in (m.get("claim") or {}).values():
            used.update(c.get("ids") or [])
    try:
        _market(api, m)
        res = float(api.res or 0)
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
        res -= _depots(api, m, res)
    except Exception:
        api.count("depot_err")
    try:
        _trim(api, m, net, units, counts, used)
    except Exception:
        api.count("trim_err")
    if wars:
        # soldiers first while the war lasts
        try:
            _recruit(api, m, b, gross, upu, nat, res, wars, counts)
            res = min(res, float(api.res or 0))
        except Exception:
            api.count("recruit_err")
    else:
        try:
            _settlers(api, m, b, nat, res, counts)
            res = min(res, float(api.res or 0))
        except Exception:
            api.count("settle_err")
    try:
        res -= _refit(api, m, res - (0 if wars else save), used)
    except Exception:
        api.count("refit_err")
    try:
        res -= _econ(api, m, res - save, wars)
    except Exception:
        api.count("econ_err")
    try:
        res -= _navy(api, m, res - save)
    except Exception:
        api.count("navy_err")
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
        _disband(api, m, b, gross, upu, net, float(api.res or 0), wars, units, counts, used)
    except Exception:
        api.count("disband_err")
    if t % 12 == 0:
        try:
            foes = set(f for f in wars if not _pact_on(api, f))
            tgt = m.get("tgt")
            if tgt and not _pact_on(api, tgt):
                foes.add(tgt)
            used = used | _attack(api, m, foes, [u for u in units if u["id"] not in used])
        except Exception:
            api.count("attack_err")
    try:
        _orders(api, m, units, wars, used)
    except Exception:
        api.count("orders_err")
```
