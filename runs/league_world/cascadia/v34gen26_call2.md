Anahuac shows a 743-unit stack at P1683, so attacking p2 with 289 units would be suicidal: I keep that pact and the P1611 line. The idle rear goes elsewhere:
- Up to 12 free-land campaigns at once (was 5; 64 of 70 succeeded), allowed slightly past the administrative limit.
- Laurentia looks thinly held. Its pact is left to lapse, never broken; then up to 70% of the line masses on that border, fed by a new forward depot, and attacks only at good odds.

The bank and more steel are kept for discoveries: the medieval age raises what we can administer, and developing nearly empty land does not pay. Extra depots raise the limit too. My last call is saved for an emergency or the industrial age.

```python
PRIO = ["iron_working", "irrigation", "roads", "siege_engines", "galleys", "horse_riding", "masonry",
        "crop_rotation", "pikes_crossbows", "trebuchet", "sailing", "stirrup", "hillmen", "castles",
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

LINES = ["mining", "farming", "inf.weapons", "inf.protection", "industry", "art.weapons",
         "logistics", "medicine", "discipline", "conscription", "mil.protection", "drill", "arm.weapons",
         "hvt.weapons", "mec.weapons", "rkt.weapons", "arm.protection", "mec.protection", "hvt.protection",
         "fieldworks", "art.protection", "mil.weapons", "drilling", "refining", "staffwork", "atg.weapons"]

MIX = {"mil": 0.05, "inf": 0.60, "art": 0.18, "mtn": 0.05, "grn": 0.06, "cav": 0.05, "eng": 0.01}
MIX_THREAT = {"mil": 0.25, "inf": 0.42, "art": 0.22, "mtn": 0.03, "grn": 0.05, "cav": 0.02, "eng": 0.01}
MIX_MODERN = {"mil": 0.04, "inf": 0.24, "art": 0.14, "mtn": 0.03, "grn": 0.04, "atg": 0.05,
              "arm": 0.14, "mec": 0.14, "hvt": 0.09, "rkt": 0.09}

GOODS = ("steel", "coal", "oil", "rare", "rubber")
# what stays in the store; everything above it is sold
KEEP_ANCIENT = {"steel": 300, "oil": 30, "rare": 20, "coal": 60, "rubber": 20}
KEEP_EARLY = {"steel": 400, "oil": 40, "rare": 25, "coal": 90, "rubber": 30}
KEEP_LATE = {"steel": 2500, "oil": 1500, "rare": 400, "coal": 1200, "rubber": 400}

# provinces each age can administer without depots; depots add 10 each, at most as much again
ADMIN = {"ancient": 80, "medieval": 110, "gunpowder": 150, "industrial": 210, "great-war": 290,
         "modern": 380, "space": 480}

# share of the people each service policy lets bear arms in the age of nations
LEVY = {"light": 0.01, "standard": 0.02, "mass": 0.06, "total": 0.13}

BUSY_STATES = ("routing", "shaken", "refitting", "digging")
THREAT = 1.25
SHOOTERS = ("art", "rkt")
STAYERS = ("rec", "mil", "art", "rkt", "eng", "atg")
HARD = {"forest": 1.25, "hill": 1.5, "mountain": 2.0}
MAX_CAMPS = 12
CAMP_LOAD = 1.08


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


def _early(api):
    return str(api.age) in ("ancient", "medieval", "gunpowder")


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


def _nation(api):
    """True once the share of the people under arms is capped (industrial age on)."""
    lv = (api.people or {}).get("levy") or {}
    return lv.get("cap") is not None


def _share(api, extra=0):
    heads = _num((api.people or {}).get("people"))
    if heads <= 0:
        return 0.0
    return (len(api.units or []) + extra) * 100.0 / heads


def _sales(api):
    """What the daily output of our deposits is worth on the open market."""
    if not api.met or not _early(api):
        return 0.0
    inc = api.income_by or {}
    mk = api.market or {}
    tot = 0.0
    for g in GOODS:
        tot += max(0.0, _num(inc.get(g))) * _num((mk.get(g) or {}).get("sell_price"))
    return tot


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
    if not _nation(api):
        # one levy calms a province in days and moves on: a quarter of the number is enough
        gneed = (gneed + 3) // 4
    m["nprov"] = nprov
    m["nuns"] = len(uns)
    m["gneed"] = int(min(gneed, max(400, 0.4 * len(api.units or []))))
    m["far"] = [[f[1], f[2]] for f in far[:4]]
    m["dcand"] = best
    m["rescue"] = rescue
    # how many line units the border can feed, and how many one border province should hold
    m["cap"] = int(max(300.0, 1.6 * hold))
    m["fmax"] = int(max(60.0, min(240.0, 0.9 * hold / nb_n))) if nb_n else 200


def _aim(api, m):
    """Choose one clearly weaker neighbour, let its pact run out, attack while it goes well."""
    t = api.t
    fr = api.fronts or {}
    cool = m.setdefault("cool", {})
    n = m.get("nprov", 0)
    lf = _loadfrac(api, m)
    # the whole line can be brought to one border, so it is the line that is weighed
    army = 0.0
    for u in (api.units or []):
        if (u.get("dom") or 0) == 0 and u["type"] not in ("mil", "rec"):
            army += _num(u.get("str"))
    tgt = m.get("tgt")
    if tgt:
        fi = fr.get(tgt)
        why = None
        if fi is None:
            why = "gone"
        elif lf > 1.15:
            why = "full"
        elif 0.7 * army < 1.3 * _num(fi.get("seen_str")):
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
            cool[tgt] = t + (600 if why == "gone" else 3600)
            m["tgt"] = None
        return
    if t < 3000 or lf > 0.92 or army < 6000:
        return
    if len((api.people or {}).get("restless") or []) >= 8:
        return
    names = {}
    for f in (api.owner_name or {}).values():
        names[f] = names.get(f, 0) + 1
    best, bs = None, 2.0
    for f, fi in fr.items():
        if t < cool.get(f, -1):
            continue
        pk = (api.pacts or {}).get(f)
        if _pact_on(api, f):
            e = pk.get("ends")
            if e is None or e - t > 1200:
                continue
        # at least a unit and a half behind every province of theirs that we know
        guess = max(2.0 * _num(fi.get("seen_str")), 150.0 * names.get(f, 0)) + 500.0
        r = 0.7 * army / guess
        if r > bs:
            best, bs = f, r
    if best:
        m["tgt"] = best
        m["tgt_t"] = t
        m["tgt_w"] = None
        m["tdep"] = None
        api.count("aim")


def _market(api, m):
    t = api.t
    if t - m.get("mk_t", -999) < 24 or not api.met:
        return
    m["mk_t"] = t
    st = api.stock or {}
    mk = api.market or {}
    known = api.known or []
    res = _num(api.res)
    early = _early(api)
    if not early:
        table = KEEP_LATE
    elif len(known) >= 5:
        table = KEEP_EARLY
    else:
        table = KEEP_ANCIENT
    for g, keep in table.items():
        sp = _num((mk.get(g) or {}).get("sell_price"))
        if sp < 1.2:
            continue
        # a glutted market can wait, unless the purse is empty
        if sp < 3 and res > 400:
            keep = max(keep, 800)
        extra = int(_num(st.get(g)) - keep)
        if extra < 8:
            continue
        n = min(extra, 1000)
        if _ok(api.cmd("sell %s %d" % (g, n))):
            api.count("sell_" + g, n)
        else:
            api.count("sell_fail")
    # idle money buys what builds and re-equips; always less than what the table above keeps
    free = _num(api.res) - (m.get("save") or 0)
    if early:
        want = {"coal": 40}
        if "pikes_crossbows" in known:
            want["steel"] = 250
    else:
        want = {"steel": 1200, "coal": 500, "oil": 600, "rare": 150}
        if free > 20000:
            want = {"steel": 2400, "coal": 1100, "oil": 1400, "rare": 350}
    for g in ("steel", "coal", "oil", "rare"):
        if g not in want or free < 1500:
            continue
        lack = want[g] - _num(st.get(g))
        info = mk.get(g) or {}
        have = _num(info.get("stock"))
        price = _num(info.get("buy_price"), 14.0) or 14.0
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
    late = t >= 2000
    for o in (api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance"):
            if o.get("frm") == tgt:
                api.cmd("reject %s" % o.get("id"))
            else:
                api.cmd("accept %s" % o.get("id"))
        elif k == "trade":
            tg = o.get("they_give") or {}
            yg = o.get("you_give") or {}
            val = {"res": 1.0, "oil": 4.0, "rare": 4.0, "steel": 6.0, "mp": 0.5, "coal": 4.0, "rubber": 3.0}
            gin = 0.0
            for kk, v in tg.items():
                if not str(kk).startswith("P"):
                    gin += val.get(kk, 1.0) * (v or 0)
            gout = 0.0
            bad = False
            for kk, v in yg.items():
                if str(kk).startswith("P"):
                    bad = True
                    continue
                gout += val.get(kk, 1.0) * (v or 0)
                if kk == "mp":
                    if (api.mp or 0) < (v or 0) + 800:
                        bad = True
                elif (st.get(kk, 0) or 0) < (v or 0):
                    bad = True
            tried = m.setdefault("tried", {})
            key = str(o.get("id"))
            if not bad and gin >= gout * 1.1 and key not in tried:
                if len(tried) > 200:
                    tried.clear()
                tried[key] = 1
                api.cmd("accept %s" % o.get("id"))
    pacts = api.pacts or {}
    pending = set(o.get("to") for o in (api.offers_out or []))
    last = m.setdefault("pk", {})
    said = m.setdefault("said", {})
    acc = m.setdefault("acc", {})
    access = set((api.economy or {}).get("access") or [])
    tail = " 240" if late else ""
    for f in (api.met or []):
        if f in pending or f == tgt:
            continue
        if _pact_on(api, f):
            e = (pacts.get(f) or {}).get("ends")
            if e is not None and e - t < 90 and t - last.get(f, -999) >= 24:
                last[f] = t
                if _ok(api.cmd("offer %s pact%s" % (f, tail))):
                    api.count("pact_renew")
                else:
                    api.count("pact_refused")
            elif f not in access and t - acc.get(f, -9999) >= 960:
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
    res = api.res or 0
    short = m.get("nline", 0) < 0.8 * m.get("cap", 300)
    if _nation(api):
        # the policy now caps the army by the number of people: choose it by what we want to field
        share = _share(api)
        want = "light"
        if short and (wars or res > 15000):
            want = "mass"
        elif short and (m.get("tgt") or res > 4000):
            want = "standard"
        # never a cap below (or close to) the army that already stands
        if want == "light" and share > 0.8 * LEVY["light"]:
            want = "standard"
        if want == "standard" and share > 0.9 * LEVY["standard"]:
            want = "mass"
        if pol.get("service") != "total":
            setp("service", want)
        return
    if mp > 1000:
        # men are plentiful, money is not
        setp("service", "light")
    elif mp < 300 and short and (wars or m.get("tgt") or res > 4000):
        setp("service", "mass")
    elif mp < 500 and pol.get("service") == "light" and short:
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
    for line in LINES:
        info = (api.tech or {}).get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        ok = True
        for k, v in cost.items():
            if k == "res":
                if res < (v or 0) + save + 100:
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
    floor = 600 if wars else 300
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
        ppl = _num(p.get("people"))
        city = 1 if p.get("city") else 0
        room = 2 + 1.5 * inf - (1 - city)
        y = _num(p.get("y"))
        agg = _num(e.get("agg") or p.get("agg"), 1.0) or 1.0
        integ = p.get("integ")
        share = 0.25 + 0.75 * (1.0 if integ is None else integ)
        # few people draw little from the land, whatever is built on it
        share *= max(0.1, min(2.0, math.sqrt(max(0.0, ppl) / mean)))
        lvl = dev + 1
        people_ok = ppl >= 50 * lvl
        # the part of the next level that has hands to work it; the rest is worth a tenth
        hands = max(0.0, min(1.0, ppl / 50.0 - dev))
        worth = hands + 0.1 * (1.0 - hands)
        if lvl <= room and e.get("dev_cost", 1) is not None:
            gain = (0.30 * y + 0.8) * agg * share * worth - 0.12 * (2 * dev + 1)
            if gain > 0.05:
                pay = 90.0 * lvl / gain
                if pay < 600:
                    jobs.append((pay, "develop", pid, 50.0 * lvl, 8.0 * lvl, 0.0))
        if inf < 3 and not p.get("harsh"):
            blocked = people_ok and lvl > room
            if blocked:
                jobs.append((60.0 + 25.0 * inf, "build", pid, 30.0 * (inf + 1), 0.0, 6.0 * (inf + 1)))
            elif steam and inf < 2 and ppl >= 30:
                # roads carry steam power and fertiliser to the fields: fullest land first
                jobs.append((130.0 + 60.0 * inf, "build", pid,
                             30.0 * (inf + 1), 0.0, 6.0 * (inf + 1)))
    jobs.sort()
    spent = 0.0
    fails = 0
    for pay, verb, pid, cr, cc, cs in jobs:
        if n >= top or fails >= 6 or free - spent < floor:
            break
        if pid in busy:
            continue
        if cr + floor > free - spent or cc > coal or cs > steel:
            continue
        if _ok(api.cmd("%s P%d" % (verb, pid))):
            busy.add(pid)
            spent += cr
            coal -= cc
            steel -= cs
            n += 1
            api.count(verb)
        else:
            fails += 1
            api.count(verb + "_fail")
    return spent


def _forward_depot(api, m):
    """A province of ours close behind the border with the chosen target, if no depot is near it."""
    tgt = m.get("tgt")
    fi = (api.fronts or {}).get(tgt) if tgt else None
    if not fi:
        return None
    provs = api.provs
    dpos = [_xy(provs[d]) for d in (api.depots or {}) if d in provs]
    best, bs = None, -1.0
    for b in (fi.get("provs") or []):
        p = provs.get(b)
        if not p or not p.get("supplied"):
            continue
        x, y = _xy(p)
        near = min([math.sqrt((x - a) ** 2 + (y - c) ** 2) for a, c in dpos] or [99.0])
        if near < 9:
            return None
        pick = b
        for nb in p.get("nbrs", []):
            q = provs.get(nb) or {}
            if q.get("owner") != "me" or not q.get("supplied") or q.get("harsh") or nb in (p.get("sea") or []):
                continue
            if any((provs.get(z) or {}).get("owner") == "enemy" for z in q.get("nbrs", [])):
                continue
            pick = nb
            if q.get("city"):
                break
        if near > bs:
            best, bs = pick, near
    return best


def _depots(api, m, free):
    t = api.t
    if t - m.get("dp_t", -999) < 24 or free < 170:
        return 0.0
    deps = api.depots or {}
    for i in deps.values():
        if (i.get("opens_in") or 0) > 0:
            return 0.0
    rc = m.get("rescue")
    if rc is not None and rc not in deps and len(deps) < 60 and m.get("nuns", 0) >= 2:
        m["dp_t"] = t
        m["rescue"] = None
        if _ok(api.cmd("depot P%d" % rc)):
            api.count("depot_rescue")
            return 150.0
        api.count("depot_rescue_fail")
        return 0.0
    # troops massed against the target must be fed from close by
    if m.get("tgt") and len(deps) < 58 and t - (m.get("tdep") or -9999) >= 480 and free >= 300:
        f = _forward_depot(api, m)
        if f is not None and f not in deps:
            m["dp_t"] = t
            m["tdep"] = t
            if _ok(api.cmd("depot P%d" % f)):
                api.count("depot_forward")
                return 150.0
            api.count("depot_forward_fail")
            return 0.0
    if free < 700 + (m.get("save") or 0):
        return 0.0
    nprov = m.get("nprov", 0)
    lim = 2 + nprov // 18
    if _loadfrac(api, m) > 0.7:
        # each depot lets us administer ten more provinces, up to the number of the age itself
        lim = max(lim, ADMIN.get(str(api.age), 80) // 10)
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
    if t - m.get("nv_t", -999) < 48 or free < 500:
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
    gross = _num(m.get("gross"))
    want = min(12, (ports + 1) // 2, int(gross / 12.0))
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
    if t - m.get("rd_t", -999) < 96 or free < 900:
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
    for a, b2 in tg:
        if n >= 1 or tries >= 4:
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
    return 150.0 * n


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


def _scouts(api, m, res, counts):
    """A few runners: they find deposits, free land and trading partners."""
    t = api.t
    if t - m.get("sc_t", -999) < 72 or res < 60 or not api.unexplored:
        return 0.0
    if "rec" not in (api.can_raise or []) or counts.get("rec", 0) >= 3 or m.get("sc_n", 0) >= 24:
        return 0.0
    m["sc_t"] = t
    n = 3 - counts.get("rec", 0)
    if _ok(api.cmd("recruit rec %d P%d" % (n, api.capital))):
        m["sc_n"] = m.get("sc_n", 0) + n
        api.count("rec_rec", n)
        return 5.0 * n
    return 0.0


def _recruit(api, m, b, gross, upu, nat, res, wars, counts):
    t = api.t
    if _nation(api):
        pol = ((api.people or {}).get("policies") or {}).get("service") or "standard"
        if _share(api, int(b.get("in_training") or 0) + 4) > LEVY.get(pol, 0.02):
            api.count("rc_levy_cap")
            return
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
    gneed = m.get("gneed", 0)
    nm = counts.get("mil", 0)
    if "mil" in can and nm < gneed and t - m.get("mil_t", -99) >= 48 and (nat > 0 or wars or res > 600):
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
        lim = 0.50
    else:
        lim = 0.40
    if rr > save + 1500:
        lim += 0.08
    # a large bank carries a larger army for a few hundred days
    if rr > save + 4000:
        lim += 0.10 + min(0.6, (rr - save - 4000.0) / (400.0 * gross))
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
    mix = MIX_MODERN if modern else (MIX_THREAT if wars else MIX)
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
    if rr < 600:
        nb, q = 1, 2
    elif rr < 3000:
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


def _disband(api, m, b, gross, upu, net, res, wars, units, counts):
    t = api.t
    if t - m.get("db_t", -999) < 24:
        return
    m["db_t"] = t
    threat = (m.get("threat", 0) or 0) >= THREAT or bool(m.get("tgt"))
    save = m.get("save") or 0
    gneed = m.get("gneed", 0)
    upp = b.get("upkeep_per_unit") or {}
    hi = 0.90 if (threat or t < 5000) else 0.72
    lo = 0.75 if (threat or t < 5000) else 0.60
    need = 0.0
    days = 5 if wars else 15
    if net < 0 and res < -net * days:
        need = -net + 0.03 * gross
    elif t >= 480 and not wars and gross > 0 and upu > hi * gross and res < save + 1000:
        need = upu - lo * gross
    if need <= 0:
        # more militia than the border can feed only eats the stores of the rest
        nline = m.get("nline", 0)
        over = int(nline - 1.25 * m.get("cap", 300))
        spare = counts.get("mil", 0) - gneed
        n = min(over, spare, max(5, len(units) // 20))
        if t >= 480 and n > 0:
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
    capn = max(3, int(len(units) * 0.15))
    for rank, o, s, i, ty in cands:
        if tot >= need or len(ids) >= capn:
            break
        if ty == "rec":
            if nrec <= 2:
                continue
            nrec -= 1
        elif ty == "mil":
            if rank == 4 and nmil <= gneed:
                continue
            nmil -= 1
        else:
            if ncombat <= 16:
                continue
            ncombat -= 1
        ids.append(i)
        # a soldier sent home saves his stores as well as his pay
        tot += (upp.get(ty, 0.07) or 0.07) + 0.04
    if ids:
        _batch(api, "disband", ids)
        api.count("disband", len(ids))


def _refit(api, m, free):
    t = api.t
    if (api.old_units or 0) <= 0 or t - m.get("rf_t", -999) < 72 or free < 300:
        return 0.0
    m["rf_t"] = t
    budget = free - 150
    rc = api.refit_cost or {}
    st = dict(api.stock or {})
    by = {}
    for u in api.units:
        if u.get("old") and u.get("can_refit"):
            by.setdefault(u["type"], []).append(u["id"])
    spent = 0.0
    for ty in ("art", "inf", "arm", "hvt", "mec", "rkt", "mtn", "grn", "atg", "cav", "mil", "eng", "shp"):
        ids = by.get(ty)
        if not ids:
            continue
        c = rc.get(ty) or {}
        cr = c.get("res", 0) or 0
        n = max(1, (len(ids) + 1) // 2)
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


def _attack(api, m, foes, units):
    """Take weakly held provinces next door from factions at war with us or from the chosen target."""
    if not foes or _loadfrac(api, m) > 1.2:
        return set()
    provs = api.provs
    names = api.owner_name or {}
    enemy = api.enemy or {}
    here = {}
    guns = {}
    for u in units:
        if not u.get("front") or u.get("path") or u.get("fighting"):
            continue
        if (u.get("rdy") or 0) < 70 or (u.get("str") or 0) < 60 or u.get("state") in BUSY_STATES:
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
        if p.get("owner") != "me" or (p.get("stock") or 0) < 50:
            continue
        water = set(p.get("sea") or []) | set(p.get("river") or [])
        for nb in p.get("nbrs", []):
            if names.get(nb) not in foes:
                continue
            q = provs.get(nb)
            if not q or q.get("owner") != "enemy" or not q.get("visible"):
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
        hard = HARD.get(str(q.get("terrain")), 1.0)
        if wet.get(tp):
            hard *= 1.6
        need = max(150.0, 2.5 * es * hard * (1.0 + 0.25 * (q.get("fort") or 0)))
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


def _locals(p):
    """Strength of the local militia on the scale of units (100 = one full unit)."""
    v = p.get("locals")
    if v is None:
        return 250.0
    v = _num(v, 2.5)
    if v <= 0:
        return 0.0
    return v * 100.0 if v < 12 else v


def _landval(api, p, mean):
    """Rough res a day a free province is worth to us; deposits count at market price."""
    mk = api.market or {}
    ppl = max(0.0, _num(p.get("people"), 2.0))
    v = 0.08 + 0.15 * _num(p.get("y")) * max(0.1, min(1.5, math.sqrt(ppl / mean)))
    if p.get("city"):
        v += 0.4
    for g in GOODS:
        d = _num(p.get(g))
        if d > 0:
            pr = _num((mk.get(g) or {}).get("sell_price"), 5.0) or 5.0
            v += min(3.0, d) * max(2.0, pr)
    if p.get("harsh"):
        v *= 0.6
    return v


def _camp_need(p, river):
    hard = HARD.get(str(p.get("terrain")), 1.0)
    if p.get("city"):
        hard += 0.25
    if river:
        hard *= 1.3
    if p.get("cold"):
        hard *= 1.1
    return max(180.0, 2.8 * _locals(p) * hard)


def _campaigns(api, m, units, wars):
    """Take free land in organised parties: gather next door, prepare, storm, rest if spent."""
    t = api.t
    provs = api.provs
    camps = m.setdefault("camps", [])
    cool = m.setdefault("xcool", {})
    byid = {}
    for u in units:
        byid[u["id"]] = u
    keep = []
    taken = set()
    for c in camps:
        tgt, stage = c["tgt"], c["stage"]
        us = [byid[i] for i in c["ids"] if i in byid]
        c["ids"] = [u["id"] for u in us]
        q = provs.get(tgt) or {}
        if q.get("owner") == "me":
            api.count("camp_won")
            continue
        sp = provs.get(stage) or {}
        if not us or q.get("owner") != "neutral" or sp.get("owner") != "me" or wars \
                or t - c["t0"] > 720 or c.get("tries", 0) >= 4:
            api.count("camp_dropped")
            cool[str(tgt)] = t + 960
            back = [u["id"] for u in us if (provs.get(u["prov"]) or {}).get("owner") != "me"]
            if back and sp.get("owner") == "me":
                _batch(api, "move", back, " P%d" % stage)
                taken.update(back)
            continue
        keep.append(c)
        taken.update(c["ids"])
        n = float(len(us))
        mstr = sum(_num(u.get("str")) for u in us) / n
        mrdy = sum(_num(u.get("rdy")) for u in us) / n
        if c["ph"] == 0:
            there = [u for u in us if u["prov"] == stage and not u.get("path")]
            away = [u["id"] for u in us if u["prov"] != stage and not u.get("path")
                    and u.get("state") not in ("routing", "shaken")]
            if away:
                _batch(api, "move", away, " P%d" % stage)
            if len(there) < len(us) and t - c["pt"] < 240:
                continue
            if not there:
                continue
            if not c.get("prep"):
                c["prep"] = t
                _batch(api, "prepare", [u["id"] for u in there], " P%d" % tgt)
                continue
            if t - c["prep"] < 36 or mrdy < 80 or mstr < 75:
                continue
            _batch(api, "move", [u["id"] for u in there], " P%d" % tgt)
            api.count("camp_storm")
            c["ph"] = 1
            c["at"] = t
        else:
            if t - c["at"] >= 12 and (mrdy < 22 or mstr < 45):
                _batch(api, "move", c["ids"], " P%d" % stage)
                api.count("camp_rest")
                c["ph"] = 0
                c["pt"] = t
                c["prep"] = 0
                c["tries"] = c.get("tries", 0) + 1
                continue
            idle = [u["id"] for u in us if u["prov"] != tgt and not u.get("path")
                    and not u.get("fighting") and u.get("state") not in ("routing", "shaken")]
            if idle:
                _batch(api, "move", idle, " P%d" % tgt)
    m["camps"] = keep
    camps = keep
    for k in list(cool.keys()):
        if cool[k] < t:
            del cool[k]
    restless = len((api.people or {}).get("restless") or [])
    if t % 24 != 0 or wars or len(camps) >= MAX_CAMPS or restless >= 6 or _loadfrac(api, m) > CAMP_LOAD:
        return taken

    massed = set(m.get("vs") or [])
    free = []
    for u in units:
        if u["id"] in taken or u["id"] in massed or u["type"] in ("mil", "rec", "atg", "hvt"):
            continue
        if u.get("path") or u.get("fighting") or u.get("garrison") or u.get("explore"):
            continue
        if _num(u.get("str")) < 75 or _num(u.get("rdy")) < 50 or u.get("state") in ("routing", "shaken", "refitting"):
            continue
        p = provs.get(u["prov"])
        if p:
            free.append((u, _xy(p)))
    total = sum(_num(u.get("str")) for u, _ in free)
    if total < 180:
        return taken

    # worth of every free province, and a share of what lies behind it
    mean = max(1.0, _num((api.people or {}).get("world_mean"), 60.0))
    pot = {}
    for pid, p in provs.items():
        if p.get("owner") == "neutral":
            pot[pid] = _landval(api, p, mean)
    own_val = dict(pot)
    for _ in range(5):
        new = {}
        for pid in pot:
            best = pot[pid]
            for nb in provs[pid].get("nbrs", []):
                v = pot.get(nb)
                if v is not None and own_val[pid] + 0.6 * v > best and v > pot[pid]:
                    best = own_val[pid] + 0.6 * v
            new[pid] = best
        pot = new

    busy = set(c["tgt"] for c in camps)
    enemy = api.enemy or {}
    cands = {}
    for s in (api.neutral_border or []):
        sp = provs.get(s) or {}
        if sp.get("owner") != "me" or not sp.get("supplied"):
            continue
        sea = set(sp.get("sea") or [])
        river = set(sp.get("river") or [])
        for nb in sp.get("nbrs", []):
            if nb not in pot or nb in sea or nb in busy or str(nb) in cool or nb in enemy:
                continue
            q = provs[nb]
            if q.get("harsh") and q.get("cold"):
                continue
            need = _camp_need(q, nb in river)
            old = cands.get(nb)
            if old is None or need < old[0]:
                cands[nb] = (need, s)
    ranked = []
    for nb, (need, s) in cands.items():
        # land that is ringed by ours is easy to hold and feed
        ring = sum(1 for x in provs[nb].get("nbrs", []) if (provs.get(x) or {}).get("owner") == "me")
        ranked.append((-(pot[nb] + 0.04 * ring) / (need + 150.0), nb, need, s))
    ranked.sort()
    for _, nb, need, s in ranked:
        if len(camps) >= MAX_CAMPS or total < 180:
            break
        if total < need:
            continue
        sx, sy = _xy(provs[s])
        free.sort(key=lambda f: (f[1][0] - sx) ** 2 + (f[1][1] - sy) ** 2)
        ids = []
        got = 0.0
        for u, _xy0 in free:
            if got >= need:
                break
            ids.append(u["id"])
            got += _num(u.get("str"))
        if got < need:
            continue
        sel = set(ids)
        go = [u["id"] for u, _p in free if u["id"] in sel and u["prov"] != s]
        stay = [u["id"] for u, _p in free if u["id"] in sel and u["prov"] == s]
        if go:
            _batch(api, "move", go, " P%d" % s)
        if stay:
            _batch(api, "hold", stay)
        free = [f for f in free if f[0]["id"] not in sel]
        total -= got
        camps.append({"tgt": nb, "stage": s, "ids": ids, "t0": t, "pt": t, "ph": 0,
                      "prep": 0, "at": 0, "tries": 0})
        taken.update(ids)
        api.count("camp")
    return taken


def _mass(api, m, units, used):
    """Bring most of the free line to the border of the chosen target; send it back when that is over."""
    tgt = m.get("tgt")
    alive = set(u["id"] for u in units)
    vs = [i for i in (m.get("vs") or []) if i in alive]
    if not tgt or tgt not in (api.fronts or {}):
        if vs and not tgt:
            ids = [i for i in vs if i not in used]
            if ids:
                _batch(api, "hold", ids)
            vs = []
        m["vs"] = vs
        return set(vs)
    if _pact_on(api, tgt):
        e = ((api.pacts or {}).get(tgt) or {}).get("ends")
        if e is None or e - api.t > 120:
            m["vs"] = vs
            return set(vs)
    line = [u for u in units if u["type"] not in ("mil", "rec")]
    top = int(0.7 * len(line))
    have = set(vs)
    go = []
    for u in line:
        uid = u["id"]
        if uid in used or u.get("front") or u.get("garrison") or u.get("explore") or u.get("expand"):
            continue
        if u.get("path") or u.get("fighting") or u.get("state") in BUSY_STATES:
            continue
        if uid not in have:
            if len(have) >= top or _num(u.get("str")) < 60:
                continue
            have.add(uid)
        go.append(uid)
    if go:
        _batch(api, "front", go, " vs %s" % tgt)
        api.count("mass", len(go))
    m["vs"] = list(have)
    return have


def _orders(api, m, units, wars, used):
    provs = api.provs
    gneed = m.get("gneed", 0)
    gars = sum(1 for u in units if u.get("garrison"))
    fr, ga, xp = [], [], []
    unexp = bool(api.unexplored)
    # in peace the line troops wait where they are for the next campaign
    line_up = bool(wars) or not api.neutral_border or _loadfrac(api, m) > CAMP_LOAD
    fired = m.get("atk") or {}
    for u in units:
        uid = u["id"]
        if uid in used:
            continue
        ty = u["type"]
        if u.get("expand"):
            if wars:
                fr.append(uid)
            continue
        if u.get("garrison") or u.get("explore"):
            continue
        if u.get("front"):
            if ty == "mil" and gars < gneed and not u.get("fighting") and u.get("state") not in BUSY_STATES:
                ga.append(uid)
                gars += 1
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
        if ty == "mil":
            if gars < gneed:
                ga.append(uid)
                gars += 1
            else:
                fr.append(uid)
            continue
        if line_up:
            fr.append(uid)
    tail = " max%d" % m.get("fmax", 200)
    if ga:
        _batch(api, "garrison", ga)
        api.count("gar", len(ga))
    if fr:
        _batch(api, "front", fr, tail)
    if xp:
        _batch(api, "explore", xp)


def _calls(api, m, wars, b, gross, upu):
    t = api.t
    if t % 24 != 0 or (api.calls_left or 0) <= 0:
        return
    nprov = m.get("nprov", 0)
    peak = max(m.get("peak", 0), nprov)
    m["peak"] = peak
    done = m.setdefault("called", {})
    pp = api.people or {}

    def summ(tag):
        return ("%s year %s: prov %d (peak %d), admin %s, load %s, depots %d, units %d (line %d, cap %d), age %s, net %s, gross %.0f, unit upkeep %.0f, res %.0f, target %s, wars %s, restless %d, threat %.1f, unsup %d, service %s"
                % (tag, api.year, nprov, peak, pp.get("admin"), pp.get("load"), len(api.depots or {}),
                   len(api.units or []), m.get("nline", 0), m.get("cap", 0), api.age, b.get("net"), gross, upu,
                   api.res or 0, m.get("tgt"), ",".join(wars), len(pp.get("restless") or []),
                   m.get("threat", 0) or 0, m.get("nuns", 0) or 0,
                   (pp.get("policies") or {}).get("service")))[:400]

    # one call is left: it is kept for the age of nations unless something goes badly wrong first
    if t >= 20400 and not done.get("20400"):
        done["20400"] = 1
        api.call_home(summ("Scheduled review"))
        return
    lost = 0
    for rec in ((api.losses or {}).get("recent") or []):
        try:
            if t - (rec.get("tick") or 0) < 240 and rec.get("cause") == "assault":
                lost += 1
        except Exception:
            pass
    if lost >= 8 and t - done.get("war", -99999) > 3600:
        done["war"] = t
        api.call_home(summ("Invaded: %d provinces lost to assault in 10 days." % lost))
        return
    if peak > 60 and nprov < 0.8 * peak and t - done.get("drop", -99999) > 6000:
        done["drop"] = t
        api.call_home(summ("Land falling"))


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
    nat = b.get("net_after_training")
    nat = float(net if nat is None else nat)
    # what the deposits sell for is income too; what the troops eat is a cost
    try:
        sales = _sales(api)
    except Exception:
        sales = 0.0
        api.count("sales_err")
    eaten = _num(b.get("supply_cost"))
    gross = max(1.0, net + upu + upw, float(b.get("income") or 0)) + sales
    net += sales - eaten
    nat += sales - eaten
    m["gross"] = gross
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
        m["nline"] = max(0, len(units) - counts.get("rec", 0) - min(counts.get("mil", 0), m.get("gneed", 0)))
        try:
            _aim(api, m)
        except Exception:
            api.count("aim_err")
    if "init" not in m:
        m["init"] = 1
        api.cmd("frontweights 4 0.5")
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
        res -= _scouts(api, m, res, counts)
    except Exception:
        api.count("scout_err")
    try:
        res -= _research(api, m, net)
    except Exception:
        api.count("research_err")
    try:
        res -= _depots(api, m, res)
    except Exception:
        api.count("depot_err")
    save = m.get("save") or 0
    if wars:
        # soldiers first while the war lasts
        try:
            _recruit(api, m, b, gross, upu, nat, res, wars, counts)
            res = min(res, float(api.res or 0))
        except Exception:
            api.count("recruit_err")
    try:
        res -= _refit(api, m, res - (0 if wars else save))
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
        _disband(api, m, b, gross, upu, net, float(api.res or 0), wars, units, counts)
    except Exception:
        api.count("disband_err")
    # a war of our own choosing does not stop the taking of free land; one forced on us does
    tgt = m.get("tgt")
    forced = [f for f in wars if f != tgt and not _pact_on(api, f)]
    used = set()
    try:
        used |= _campaigns(api, m, units, forced)
    except Exception:
        api.count("camp_err")
        for c in (m.get("camps") or []):
            used.update(c.get("ids") or [])
    if t % 12 == 0:
        try:
            foes = set(f for f in wars if not _pact_on(api, f))
            if tgt and not _pact_on(api, tgt):
                foes.add(tgt)
            if foes:
                line = [u for u in units if u["id"] not in used]
                used |= _attack(api, m, foes, line)
        except Exception:
            api.count("attack_err")
    try:
        used |= _mass(api, m, units, used)
    except Exception:
        api.count("mass_err")
    try:
        _orders(api, m, units, forced, used)
    except Exception:
        api.count("orders_err")
    try:
        _calls(api, m, wars, b, gross, upu)
    except Exception:
        api.count("call_err")
```
