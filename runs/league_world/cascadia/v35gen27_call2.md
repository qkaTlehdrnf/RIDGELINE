The army is idle because the settling code refuses every freezing province in winter, runs few parties, and puts targets on long cooldowns. My changes:
- **Settling:** winter attacks are allowed with larger parties (not over sea links). Up to 14 parties run at once, oversized while spearmen are idle, with longer time limits. Old cooldowns are cleared once.
- **Borders under pact:** they no longer tie down most of the army.
- **Recruiting:** none while many line units stand idle in peace.
- **Disbanding:** if no free land has been attackable for 30 days and income is negative, the surplus goes home gradually, down to 60.
- **Scouts:** one runner at a time, rarely, now that two neighbours are met.
- **Development:** still only where people can work it; some steel is kept for upgrades.

```python
PRIO = ["iron_working", "irrigation", "roads", "galleys", "siege_engines", "masonry", "horse_riding",
        "crop_rotation", "pikes_crossbows", "trebuchet", "sailing", "hillmen", "castles", "stirrup",
        "gunpowder", "banking", "matchlock", "steam_power", "rifling", "navigation", "steel_guns",
        "machine_guns", "railways", "vaccination", "sanitation", "fertiliser", "heavy_artillery",
        "public_schooling", "combustion", "tanks", "assault_rifles", "grenadiers", "dragoons",
        "anti_tank_guns", "antibiotics", "green_revolution", "mechanisation", "rocket_artillery",
        "heavy_armour", "field_engineering", "ships_of_the_line", "flight", "ironclads", "jet_engines",
        "bombers", "dreadnoughts", "submarines", "contraception", "carriers", "rocketry",
        "composite_armour", "satellites", "guided_weapons", "ballistic_missiles"]
PR = {}
for _i in range(len(PRIO)):
    PR[PRIO[_i]] = _i

# side branches: taken when a gate leaves nothing better, or when they are nearly free
SIDE = ("masonry", "horse_riding", "hillmen", "castles", "stirrup", "grenadiers", "dragoons",
        "field_engineering", "ships_of_the_line", "ironclads", "dreadnoughts", "submarines",
        "flight", "bombers", "jet_engines", "carriers", "contraception")

LINES = ["mining", "farming", "industry", "inf.weapons", "art.weapons", "inf.protection", "mil.protection",
         "logistics", "conscription", "medicine", "discipline", "drill", "arm.weapons",
         "hvt.weapons", "mec.weapons", "rkt.weapons", "arm.protection", "mec.protection", "hvt.protection",
         "fieldworks", "art.protection", "mil.weapons", "drilling", "refining", "staffwork", "atg.weapons"]

MIX = {"mil": 0.25, "inf": 0.42, "art": 0.17, "mtn": 0.04, "grn": 0.06, "cav": 0.05, "eng": 0.01}
MIX_THREAT = {"mil": 0.35, "inf": 0.34, "art": 0.20, "mtn": 0.03, "grn": 0.05, "cav": 0.02, "eng": 0.01}
MIX_SETTLE = {"inf": 0.85, "mtn": 0.05, "cav": 0.10}
MIX_MODERN = {"mil": 0.04, "inf": 0.24, "art": 0.14, "mtn": 0.03, "grn": 0.04, "atg": 0.05,
              "arm": 0.14, "mec": 0.14, "hvt": 0.09, "rkt": 0.09}

KEEP_ANCIENT = {"steel": 110, "oil": 0, "rare": 0, "coal": 100, "rubber": 0}
KEEP_EARLY = {"steel": 600, "oil": 60, "rare": 30, "coal": 300, "rubber": 30}
KEEP_LATE = {"steel": 20000, "oil": 8000, "rare": 2000, "coal": 6000, "rubber": 1200}

# share of the people each service policy lets bear arms in the age of nations
LEVY = {"light": 0.01, "standard": 0.02, "mass": 0.06, "total": 0.13}

LATE_AGES = ("industrial", "great-war", "modern", "space")
BUSY_STATES = ("routing", "shaken", "refitting", "digging")
THREAT = 1.25
SHOOTERS = ("art", "rkt")
STAYERS = ("rec", "mil", "art", "rkt", "eng", "atg")
GOODS = ("steel", "oil", "rare", "coal", "rubber")


def _ok(r):
    return str(r).startswith("ok")


def _batch(api, verb, ids, tail=""):
    for j in range(0, len(ids), 150):
        api.cmd("%s %s%s" % (verb, ",".join(str(i) for i in ids[j:j + 150]), tail))


def _move(api, ids, pid):
    ok = False
    for j in range(0, len(ids), 150):
        if _ok(api.cmd("move %s P%d" % (",".join(str(i) for i in ids[j:j + 150]), pid))):
            ok = True
    return ok


def _xy(p):
    return (p.get("x", 0) or 0, p.get("y0", 0) or 0)


def _dist(p, q):
    a, b = _xy(p)
    c, d = _xy(q)
    return math.sqrt((a - c) ** 2 + (b - d) ** 2)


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


def _all_pacted(api):
    """True when every realm on our border is bound by a pact."""
    for f in (api.fronts or {}):
        if not _pact_on(api, f):
            return False
    return True


def _land(api, f):
    return _num(((api.powers or {}).get(f) or {}).get("land"))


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


def _threat(api, m):
    fr = api.fronts or {}
    mine = max(1.0, _num(m.get("nprov"), 1.0))
    worst = 0.0
    for f, fi in fr.items():
        worst = max(worst, _land(api, f) / mine)
        seen = _num(fi.get("seen_str"))
        own = _num(fi.get("str"))
        if seen > 500:
            worst = max(worst, min(4.0, seen / max(own, 100.0)))
    m["threat"] = worst


def _trade_income(api, m):
    """Res a day that selling the daily yield of our deposits brings for good."""
    inc = api.income_by or {}
    mk = api.market or {}
    tot = 0.0
    if api.met:
        for g in GOODS:
            d = _num(inc.get(g))
            if d > 0:
                tot += d * _num((mk.get(g) or {}).get("sell_price"))
    old = m.get("trade")
    new = 0.8 * tot
    m["trade"] = new if old is None else 0.8 * old + 0.2 * new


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
    early = str(api.age) not in LATE_AGES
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
        unrest = p.get("unrest") or 0
        if pid != cap:
            if early:
                # unrest takes generations here: a guard only where it has really grown
                if unrest > 0.35:
                    gneed += 1
            elif integ < 0.97 or unrest > 0.15:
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
    m["cap"] = int(max(300.0, 1.6 * hold))
    m["fmax"] = int(max(60.0, min(240.0, 0.9 * hold / nb_n))) if nb_n else 200


def _scouts(api, m, units):
    """Runners go east and south until other realms are met: contact opens the market."""
    t = api.t
    met = len(api.met or [])
    if met >= 4:
        return
    provs = api.provs
    cap = provs.get(api.capital) or {}
    recs = [u for u in units if u["type"] == "rec"]
    # runners die abroad: once two realms are met, send one now and then, no more
    if met == 0:
        want, gap = 3, 24
    elif met == 1:
        want, gap = 2, 96
    else:
        want, gap = 1, 960
    if len(recs) < want and t - m.get("rc_t", -999) >= gap and m.get("rc_n", 0) < 45:
        if _aff(api, "rec", 1, dict(api.stock or {}, res=api.res or 0), api.mp or 0, 0):
            cs = [c for c in (api.cities or []) if (provs.get(c) or {}).get("supplied")]
            cs.sort(key=lambda c: -_xy(provs[c])[0])
            r = api.cmd("recruit rec 1 P%d" % (cs[0] if cs else api.capital))
            if not _ok(r):
                r = api.cmd("recruit rec 1")
            if _ok(r):
                m["rc_t"] = t
                m["rc_n"] = m.get("rc_n", 0) + 1
                api.count("rec_rec")
    if not recs:
        return
    # which way is south on the map
    south = 1.0
    hi, lo = None, None
    for p in provs.values():
        la = p.get("lat")
        if la is None:
            continue
        if hi is None or la > hi[0]:
            hi = (la, _xy(p)[1])
        if lo is None or la < lo[0]:
            lo = (la, _xy(p)[1])
    if hi and lo and lo[1] < hi[1]:
        south = -1.0
    if met == 0:
        dirs = [(1.0, 0.0), (1.0, 0.35), (1.0, 0.9)]
    else:
        dirs = [(1.0, 0.9), (0.5, 1.0), (1.0, 0.0)]
    sd = m.setdefault("sdir", {})
    front = [f for f in (api.unexplored or []) if f in provs]
    for u in recs:
        k = str(u["id"])
        if k not in sd:
            m["sdn"] = m.get("sdn", -1) + 1
            sd[k] = m["sdn"]
        if len(u.get("path") or []) > 1:
            continue
        here = provs.get(u["prov"])
        if not here:
            continue
        # cut off abroad a runner lasts as long as its morale: leave home with full morale
        if here.get("owner") == "me" and (u.get("mor") or 0) < 90:
            continue
        dx, dy = dirs[sd[k] % len(dirs)]
        ln = math.sqrt(dx * dx + dy * dy)
        dx, dy = dx / ln, south * dy / ln
        x, y = _xy(here)
        rank = []
        for f in front:
            q = provs[f]
            a, b = _xy(q)
            fwd = (a - x) * dx + (b - y) * dy
            side = abs((a - x) * dy - (b - y) * dx)
            sc = fwd - 0.7 * side - (6.0 if q.get("harsh") else 0.0)
            if fwd <= 0:
                sc -= 20.0
            rank.append((-sc, f))
        rank.sort()
        for _, f in rank[:4]:
            goal = None
            for nb in provs[f].get("nbrs", []):
                if nb not in provs:
                    goal = nb
                    break
            if goal is not None and _ok(api.cmd("move %d P%d" % (u["id"], goal))):
                api.count("scout")
                break
            if f != u["prov"] and _ok(api.cmd("move %d P%d" % (u["id"], f))):
                api.count("scout")
                break


def _locals(p):
    v = p.get("locals")
    if v is None:
        return 200.0
    v = _num(v, 200.0)
    if 0 < v < 15:
        v *= 100.0
    return v


def _settle(api, m, units, wars, used, res):
    """Take free land with parties that gather next door and go in together. Returns the ids in parties."""
    t = api.t
    provs = api.provs
    byid = {}
    for u in units:
        byid[u["id"]] = u
    if not m.get("cool_reset"):
        m["cool_reset"] = 1
        m["pcool"] = {}
    m.setdefault("cand_t", t)
    cool = m.setdefault("pcool", {})
    keep = []
    for p in m.get("pty", []):
        ids = [i for i in p["ids"] if i in byid and i not in used]
        tp, src = p["tp"], p["src"]
        q = provs.get(tp) or {}
        if not ids:
            cool[str(tp)] = t + 480
            api.count("party_dead")
            continue
        if q.get("owner") == "me":
            api.count("settled")
            continue
        s = provs.get(src) or {}
        if q.get("owner") != "neutral" or s.get("owner") != "me":
            home = src if s.get("owner") == "me" else api.capital
            _move(api, ids, home)
            api.count("party_void")
            continue
        p["ids"] = ids
        tot = sum((byid[i].get("str") or 0) for i in ids)
        if p["st"] == "gather":
            away = [i for i in ids if byid[i]["prov"] != src]
            stray = [i for i in away if not byid[i].get("path")]
            if stray:
                _move(api, stray, src)
            moving = [i for i in ids if byid[i].get("path")]
            rdy = sum((byid[i].get("rdy") or 0) for i in ids) / len(ids)
            if not away and not moving and rdy >= 75:
                if _move(api, ids, tp):
                    p["st"] = "go"
                    p["t"] = t
                    p["s0"] = tot
                    api.count("party_go")
                else:
                    cool[str(tp)] = t + 480
                    api.count("party_refused")
                    continue
            elif t - p["t"] > 600:
                cool[str(tp)] = t + 240
                api.count("party_late")
                continue
        else:
            weak = tot < 0.5 * p.get("s0", tot)
            if weak or t - p["t"] > 480:
                _move(api, ids, src)
                cool[str(tp)] = t + 480
                api.count("party_weak" if weak else "party_slow")
                continue
            lag = [i for i in ids if byid[i]["prov"] != tp and not byid[i].get("path")
                   and not byid[i].get("fighting")]
            if lag:
                _move(api, lag, tp)
        keep.append(p)
    m["pty"] = keep
    if keep:
        m["cand_t"] = t
    inp = set()
    taken = set()
    for p in keep:
        inp.update(p["ids"])
        taken.add(p["tp"])
    if wars or _loadfrac(api, m) >= 1.0 or not api.neutral_border:
        return inp
    if len((api.people or {}).get("restless") or []) >= 6:
        return inp
    fr = api.fronts or {}
    calm = _all_pacted(api)
    if fr and not calm and (m.get("threat", 0) or 0) >= 2.0:
        return inp
    if res < 12:
        return inp
    maxp = 1 if res < 40 else min(14, 3 + len(units) // 12)
    if len(keep) >= maxp:
        return inp
    free = []
    ncombat = 0
    for u in units:
        if u["type"] in STAYERS:
            continue
        ncombat += 1
        if u["id"] in inp or u["id"] in used or u.get("fighting"):
            continue
        if u.get("path") or u.get("state") in BUSY_STATES:
            continue
        if (u.get("str") or 0) < 70 or (u.get("rdy") or 0) < 60:
            continue
        if (provs.get(u["prov"]) or {}).get("owner") != "me":
            continue
        free.append(u)
    if fr:
        # a border without a pact keeps most of the army; one with a pact only a guard
        left = int((0.75 if calm else 0.4) * ncombat) - len(inp)
        if left <= 0:
            return inp
        free = free[:left]
    if len(free) < 3:
        return inp
    winter = str((api.season or {}).get("name")) == "winter"
    cx = sum(_xy(provs[u["prov"]])[0] for u in free) / len(free)
    cy = sum(_xy(provs[u["prov"]])[1] for u in free) / len(free)
    cands = {}
    for src in api.neutral_border:
        s = provs.get(src) or {}
        if s.get("owner") != "me" or not s.get("supplied"):
            continue
        sea = set(s.get("sea") or [])
        river = set(s.get("river") or [])
        for nb in s.get("nbrs", []):
            q = provs.get(nb)
            if not q or q.get("owner") != "neutral" or nb in taken or t < cool.get(str(nb), -1):
                continue
            frozen = bool(q.get("cold")) or (winter and bool(q.get("freezes")))
            # no supply crosses a frozen sea link: such a landing would starve
            if frozen and nb in sea:
                continue
            hard = {"forest": 1.25, "hill": 1.5, "mountain": 2.0}.get(str(q.get("terrain")), 1.0)
            if nb in sea or (nb in river and not frozen):
                hard *= 1.5
            if frozen:
                hard *= 1.3
            need = int(math.ceil(2.5 * _locals(q) * hard / 100.0)) + 1
            need = max(2, need)
            if need > len(free):
                continue
            dep = 0.0
            for g in GOODS:
                dep += _num(q.get(g))
            val = 1.0 + 6.0 * dep + (3.0 if q.get("city") else 0.0) + 0.3 * _num(q.get("y"))
            val += min(6.0, _num(q.get("people")) / 10.0)
            if q.get("harsh"):
                val *= 0.35
            x, y = _xy(s)
            dd = math.sqrt((x - cx) ** 2 + (y - cy) ** 2)
            sc = val / ((need + 2.0) * (20.0 + dd))
            old = cands.get(nb)
            if old is None or sc > old[0]:
                cands[nb] = (sc, src, need)
    if cands:
        m["cand_t"] = t
    order = sorted(cands.items(), key=lambda kv: -kv[1][0])
    for tp, (sc, src, need) in order:
        if len(keep) >= maxp or len(free) < 2:
            break
        if need > len(free):
            continue
        # idle men cost the same as men who march: go in heavier while there are plenty
        if len(free) > 30:
            need = min(len(free), int(math.ceil(need * 1.5)))
        s = provs[src]
        free.sort(key=lambda u: _dist(provs[u["prov"]], s))
        ids = [u["id"] for u in free[:need]]
        go = [u["id"] for u in free[:need] if u["prov"] != src]
        if go and not _move(api, go, src):
            cool[str(tp)] = t + 240
            api.count("party_noway")
            continue
        stay = [i for i in ids if i not in go]
        if stay:
            _batch(api, "hold", stay)
        free = free[need:]
        keep.append({"ids": ids, "tp": tp, "src": src, "st": "gather", "t": t})
        inp.update(ids)
        api.count("party")
    if len(cool) > 300:
        for k in list(cool.keys()):
            if cool[k] < t:
                del cool[k]
    return inp


def _aim(api, m):
    """Choose one clearly weaker neighbour, let its pact run out, attack while it goes well."""
    t = api.t
    fr = api.fronts or {}
    cool = m.setdefault("cool", {})
    n = m.get("nprov", 0)
    lf = _loadfrac(api, m)
    tgt = m.get("tgt")
    if tgt:
        fi = fr.get(tgt)
        why = None
        if fi is None:
            why = "gone"
        elif lf > 1.25:
            why = "full"
        elif _num(fi.get("str")) < 1.1 * _num(fi.get("seen_str")):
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
    if t < 2400 or lf > 1.05:
        return
    if len((api.people or {}).get("restless") or []) >= 8:
        return
    # no war of choice while a bigger realm is already at our throat
    for f in (api.wars or []):
        if f in fr and _land(api, f) > n:
            return
    rich = (api.res or 0) > 6000
    best, bs = None, (1.7 if rich else 2.3)
    for f, fi in fr.items():
        if t < cool.get(f, -1):
            continue
        own = _num(fi.get("str"))
        if own < 2500:
            continue
        if _land(api, f) > 1.3 * n:
            continue
        pk = (api.pacts or {}).get(f)
        if _pact_on(api, f):
            e = pk.get("ends")
            if e is None or e - t > 1200:
                continue
        r = own / (_num(fi.get("seen_str")) + 200.0)
        if r > bs:
            best, bs = f, r
    if best:
        m["tgt"] = best
        m["tgt_t"] = t
        m["tgt_w"] = None
        api.count("aim")


def _market(api, m):
    t = api.t
    if t - m.get("mk_t", -999) < 24 or not api.met:
        return
    m["mk_t"] = t
    st = api.stock or {}
    mk = api.market or {}
    age = str(api.age)
    early = age not in LATE_AGES
    ancient = early and age not in ("medieval", "gunpowder")
    if not early:
        keeps = KEEP_LATE
    elif ancient:
        keeps = KEEP_ANCIENT
    else:
        keeps = KEEP_EARLY
    # a poor treasury needs the money more than the stores
    poor = (api.res or 0) < 1500 + (m.get("save") or 0)
    for g, keep in keeps.items():
        if poor and not ancient:
            keep = keep * 0.25
        extra = int((st.get(g, 0) or 0) - keep)
        if extra < (8 if early else 30):
            continue
        sp = (mk.get(g) or {}).get("sell_price") or 0
        if sp < 1.2:
            continue
        if extra > 6000:
            n = 2500
        elif extra > 1500:
            n = 1000
        else:
            n = extra
        if _ok(api.cmd("sell %s %d" % (g, n))):
            api.count("sell_" + g, n)
    # idle money buys what builds and re-equips
    free = (api.res or 0) - (m.get("save") or 0)
    if ancient:
        want = {"coal": 100, "steel": 80}
    elif early:
        want = {"coal": 250}
    else:
        want = {"steel": 2500, "coal": 800, "oil": 1500, "rare": 300}
    if early and "pikes_crossbows" in (api.known or []):
        want["steel"] = 550
    if not early and free > 20000:
        want = {"steel": 10000, "coal": 3000, "oil": 4000, "rare": 1000}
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
    late = t >= 2000
    mine = max(1.0, _num(m.get("nprov"), 1.0))

    def strong(f):
        return t >= 28800 or _land(api, f) >= 0.9 * mine

    for o in (api.offers_in or []):
        k = o.get("kind")
        if k in ("pact", "alliance"):
            h = o.get("hours")
            frm = o.get("frm")
            if frm == tgt:
                api.cmd("reject %s" % o.get("id"))
            elif late and (h is None or h > 500) and not strong(frm):
                api.cmd("reject %s" % o.get("id"))
            elif _ok(api.cmd("accept %s" % o.get("id"))):
                if h is None or h > 500:
                    api.count("pact_long_in")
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
    alt = m.setdefault("alt", {})
    access = set((api.economy or {}).get("access") or [])

    def offer(f):
        # with the strong: a long pact, every second try a short one in case they refuse long ones
        k = alt.get(f, 0)
        alt[f] = k + 1
        if late and strong(f) and k % 2 == 0:
            tail = ""
        else:
            tail = " 240" if late else " 192"
        return _ok(api.cmd("offer %s pact%s" % (f, tail)))

    for f in (api.met or []):
        if f in pending or f == tgt:
            continue
        if _pact_on(api, f):
            e = (pacts.get(f) or {}).get("ends")
            if e is not None and e - t < 94 and t - last.get(f, -999) >= 24:
                last[f] = t
                if offer(f):
                    api.count("pact_renew")
                else:
                    api.count("pact_refused")
            elif f not in access and t - acc.get(f, -9999) >= 480:
                acc[f] = t
                api.cmd("offer %s access" % f)
            continue
        if t - last.get(f, -999) >= 48:
            last[f] = t
            if offer(f):
                api.count("pact_offer")
            if t - said.get(f, -9999) >= 1920:
                said[f] = t
                api.cmd("say %s Cascadia offers a pact that both of us can renew, long or short as you prefer. We never break a pact before its last hour." % f)


def _policies(api, m, wars):
    t = api.t
    if t - m.get("pol_t", -999) < (24 if wars else 96):
        return
    m["pol_t"] = t
    pp = api.people or {}
    can = pp.get("can_choose") or {}
    pol = pp.get("policies") or {}
    known = set(api.known or [])

    def setp(area, ch):
        if ch in (can.get(area) or []) and pol.get(area) != ch:
            if _ok(api.cmd("policy %s %s" % (area, ch))):
                api.count("pol_" + ch)

    setp("borders", "open")
    setp("settle", "rural")
    if "contraception" not in known and ("equality" in (can.get("family") or []) or pol.get("family") == "equality"):
        setp("family", "equality")
    else:
        setp("family", "natalist")
    if "public" in (can.get("health") or []) and (api.income or 0) + (m.get("trade") or 0) > 40:
        setp("health", "public")
    mp = api.mp or 0
    res = api.res or 0
    short = m.get("nline", 0) < 0.8 * m.get("cap", 300)
    if _nation(api):
        # the policy now caps the army by the number of people: choose it by what we want to field
        share = _share(api)
        danger = bool(wars) or (m.get("threat", 0) or 0) >= THREAT
        want = "light"
        if short and (danger or res > 15000):
            want = "mass"
        elif short and (m.get("tgt") or res > 4000):
            want = "standard"
        # never a cap below (or close to) the army that already stands
        if want == "light" and share > 0.8 * LEVY["light"]:
            want = "standard"
        if want == "standard" and share > 0.9 * LEVY["standard"]:
            want = "mass"
        if want == "mass" and danger and share > 0.85 * LEVY["mass"]:
            want = "total"
        if want == "total" and "total" not in (can.get("service") or []):
            want = "mass"
        # leave the nation in arms only when the danger is over and the army fits
        if pol.get("service") == "total" and (danger or share > 0.8 * LEVY["mass"]):
            return
        setp("service", want)
        return
    if mp > 4000 or (mp > 1000 and not short) or (mp > 800 and not wars and not m.get("tgt")):
        setp("service", "light")
    elif mp < 300 and short and (wars or m.get("tgt") or res > 4000):
        setp("service", "mass")
    elif 300 <= mp <= 700 and pol.get("service") == "light" and short:
        setp("service", "standard")


def _need(i):
    need = i.get("res_now")
    if need is None:
        c = i.get("cost") or {}
        need = c.get("res", 0) if isinstance(c, dict) else 0
    return _num(need)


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
            need = _need(i)
            hrs = _num(i.get("hours"), 5000.0)
            wait = min(5000.0, max(0.0, need - res) / max(1.0, net))
            sc = (wait + hrs / 24.0 + 1.0) * (1.0 + 0.05 * PR.get(d, 60))
            if d in SIDE:
                sc *= 6.0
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
    if not m["save"] and str(api.age) not in LATE_AGES:
        # income is thin in the early ages: put the price of the next discoveries aside
        nxt = 0.0
        for d, i in tree.items():
            if i.get("status") == "open" and (i.get("gate") or 0) <= 0 and d != api.discovery:
                nxt = max(nxt, _need(i))
        m["save"] = nxt * (1.0 if str(api.age) in ("medieval", "gunpowder") else 3.0)
    if len(rs) >= 2:
        return spent
    if any(r[0] not in tree for r in rs):
        return spent
    save = m.get("save") or 0
    # while the scholars work, the price of their next discovery is put aside
    buf = 200 if len(api.known or []) >= 5 else 100
    st = api.stock or {}
    for line in LINES:
        info = (api.tech or {}).get(line)
        if not info or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        ok = True
        for k, v in cost.items():
            if k == "res":
                if res < (v or 0) + save + buf:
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
    floor = 600 if wars else 150
    eco = api.economy or {}
    works = eco.get("works") or []
    n = len(works)
    top = int(4 + min(56, max(0.0, free) / 300.0))
    if n >= top or free < floor + 50:
        return 0.0
    rich = free > 4000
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
        lvl = dev + 1
        people_ok = ppl >= 50 * lvl
        # the part of the next level that has hands to work it; the rest is worth a tenth
        hands = max(0.0, min(1.0, ppl / 50.0 - dev))
        worth = hands + 0.1 * (1.0 - hands)
        if lvl <= room and e.get("dev_cost", 1) is not None:
            gain = (0.30 * y + 0.8) * agg * share * worth - 0.12 * (2 * dev + 1)
            if gain > 0.1:
                pay = 50.0 * lvl / gain
                # a level that pays back within the coming decades is worth idle money
                if people_ok or pay < 400:
                    jobs.append((pay, "develop", pid, 50.0 * lvl, 8.0 * lvl, 0.0))
        if inf < 3 and not p.get("harsh"):
            blocked = people_ok and lvl > room
            if blocked:
                jobs.append((60.0 + 25.0 * inf, "build", pid, 30.0 * (inf + 1), 0.0, 6.0 * (inf + 1)))
            elif steam and inf < 2 and (ppl >= 30 or rich):
                # roads carry steam power and fertiliser to the fields: fullest land first
                jobs.append((130.0 + 60.0 * inf + max(0.0, 30.0 - ppl), "build", pid,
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


def _depots(api, m, res):
    """A depot that reconnects cut-off land comes first; all others wait for the scholars."""
    t = api.t
    if t - m.get("dp_t", -999) < 24 or res < 170:
        return 0.0
    deps = api.depots or {}
    for i in deps.values():
        if (i.get("opens_in") or 0) > 0:
            return 0.0
    rc = m.get("rescue")
    if rc is not None and rc not in deps and len(deps) < 60 and (m.get("nuns", 0) or 0) >= 2:
        m["dp_t"] = t
        m["rescue"] = None
        if _ok(api.cmd("depot P%d" % rc)):
            api.count("depot_rescue")
            return 150.0
        api.count("depot_rescue_fail")
        return 0.0
    if res - (m.get("save") or 0) < 250:
        return 0.0
    nprov = m.get("nprov", 0)
    lf = _loadfrac(api, m)
    if len(api.known or []) < 5 and res < 3000:
        lim = 1 + nprov // 25
    else:
        lim = 2 + nprov // 8
    if lf > 0.85:
        lim += 3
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
    if t - m.get("rd_t", -999) < 96 or free < 300:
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


def _idle(api, m):
    """Line units that stand at home in no party, not on the front order and not on the march."""
    inp = set()
    for p in m.get("pty", []):
        inp.update(p["ids"])
    n = 0
    for u in _landunits(api):
        if u["type"] in STAYERS or u["id"] in inp or u.get("path") or u.get("fighting"):
            continue
        if u.get("front") or u.get("garrison"):
            continue
        n += 1
    return n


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
    alone = not api.fronts and not wars
    threat = (m.get("threat", 0) or 0) >= THREAT or bool(m.get("tgt"))
    cities = [c for c in (api.cities or []) if (provs.get(c) or {}).get("supplied")]
    if not cities:
        cities = [api.capital]
    inner = [c for c in cities if c not in border] or cities
    ci = m.get("ci", 0)
    gneed = m.get("gneed", 0)
    nm = counts.get("mil", 0)
    if "mil" in can and nm < gneed and t - m.get("mil_t", -99) >= 24 and (nat > 0 or wars or res > 1500):
        n = min(12 + gneed // 20, gneed - nm)
        kp = 10 if alone else 40
        if not _aff(api, "mil", n, st, mp, kp):
            n = min(4, n)
        if not _aff(api, "mil", n, st, mp, kp):
            n = 1
        if _aff(api, "mil", n, st, mp, kp):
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
    # no new men while the ones we have stand about at home
    if not wars and _idle(api, m) >= 20:
        api.count("rc_idle")
        return
    # nobody next door and no free land left to take: there is nothing for more men to do
    if alone and t - m.get("cand_t", t) > 480 and len(api.units or []) >= 40:
        api.count("rc_nojob")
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
        lim = 0.58
    else:
        lim = 0.42
    if not alone:
        if rr > save + 1500:
            lim += 0.08
        # a large bank carries a larger army for a few hundred days
        if rr > save + 4000:
            lim += 0.10 + min(1.5, (rr - save - 4000.0) / (200.0 * gross))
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
        keep = 150 + 0.7 * save
    else:
        keep = 150 + save
    modern = "mec" in can or "arm" in can
    if modern:
        mix = MIX_MODERN
    elif alone:
        mix = MIX_SETTLE
    else:
        mix = MIX_THREAT if threat else MIX
    tg = {}
    for k, v in mix.items():
        if k in can:
            tg[k] = v
    if not tg:
        tg = {"inf": 1.0}
    if _nation(api) and "inf" in tg and "mil" in tg:
        # heads are counted now: no place under the cap for weak levies
        tg["inf"] += 0.8 * tg["mil"]
        tg["mil"] *= 0.2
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
    least = 40 if (api.fronts or wars) else 12
    hi = 0.90 if (threat or t < 5000) else 0.72
    lo = 0.75 if (threat or t < 5000) else 0.60
    need = 0.0
    share = 0.15
    days = 5 if wars else 15
    if net < 0 and res < -net * days:
        need = -net + 0.03 * gross
    elif (net < 0 and not wars and not m.get("tgt") and t - m.get("cand_t", t) > 720
          and res < save + 6000 and _idle(api, m) >= 20):
        # the free land in reach is taken: the surplus goes home a few at a time
        need = -net
        least = 60
        share = 0.05
        api.count("db_surplus")
    elif t >= 720 and not wars and gross > 0 and upu > hi * gross and res < save + 1500:
        # while there is land to take the bank may carry the army for a while
        if t - m.get("cand_t", t) > 240 or res < save + 300:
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
    inp = set()
    for p in m.get("pty", []):
        inp.update(p["ids"])
    nmil = 0
    ncombat = 0
    cands = []
    for u in units:
        ty = u["type"]
        if ty == "rec":
            continue
        if ty == "mil":
            nmil += 1
        else:
            ncombat += 1
        if u.get("fighting") or u.get("state") in ("assault", "defending", "routing"):
            continue
        if u["prov"] == api.capital and ty == "mil":
            continue
        if ty == "mil":
            rank = 4 if u.get("garrison") else 1
        elif ty in ("inf", "cav"):
            rank = 2
        else:
            rank = 3
        if u["id"] in inp:
            rank = 5
        cands.append((rank, 0 if u.get("old") else 1, u.get("str") or 0, u["id"], ty))
    cands.sort()
    ids = []
    tot = 0.0
    capn = max(1, int(len(units) * share))
    for rank, o, s, i, ty in cands:
        if tot >= need or len(ids) >= capn:
            break
        if ty == "mil":
            if rank == 4 and nmil <= gneed:
                continue
            nmil -= 1
        else:
            if ncombat <= least:
                continue
            ncombat -= 1
        ids.append(i)
        tot += (upp.get(ty, 0.07) or 0.07) + 0.04
    if ids:
        _batch(api, "disband", ids)
        api.count("disband", len(ids))


def _refit(api, m, free):
    t = api.t
    # inside the ancient age a new model is worth a few percent: not worth a third of the price
    if str(api.age) not in LATE_AGES and str(api.age) not in ("medieval", "gunpowder"):
        return 0.0
    if (api.old_units or 0) <= 0 or t - m.get("rf_t", -999) < 72 or free < 500:
        return 0.0
    m["rf_t"] = t
    budget = free - 300
    rc = api.refit_cost or {}
    st = dict(api.stock or {})
    inp = set()
    for p in m.get("pty", []):
        inp.update(p["ids"])
    by = {}
    for u in api.units:
        if u.get("old") and u.get("can_refit") and u["id"] not in inp:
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
    if not foes or _loadfrac(api, m) > 1.35:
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
        if p.get("owner") != "me" or (p.get("stock") or 0) < 100:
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
        hard = {"forest": 1.25, "hill": 1.5, "mountain": 2.0}.get(str(q.get("terrain")), 1.0)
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
        if not _move(api, ids, tp):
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


def _orders(api, m, units, wars, used, inp):
    provs = api.provs
    gneed = m.get("gneed", 0)
    alone = not api.fronts and not wars
    fr, ga, xp = [], [], []
    unexp = bool(api.unexplored) and len(api.met or []) >= 4
    fired = m.get("atk") or {}
    # guards whose province has calmed down go where the unrest has grown
    if gneed > 0 and api.t % 240 == 0:
        idle = []
        for u in units:
            if u.get("garrison") and not u.get("path") and not u.get("fighting"):
                p = provs.get(u["prov"]) or {}
                if (p.get("unrest") or 0) < 0.03 and str(api.age) not in LATE_AGES:
                    idle.append(u["id"])
        if idle:
            _batch(api, "garrison", idle)
            api.count("gar_again", len(idle))
    gars = sum(1 for u in units if u.get("garrison"))
    for u in units:
        uid = u["id"]
        if uid in used or uid in inp:
            continue
        ty = u["type"]
        if u.get("garrison") or u.get("explore"):
            continue
        if u.get("front") and not u.get("expand"):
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
        if ty == "mil" and gars < gneed:
            ga.append(uid)
            gars += 1
            continue
        if alone:
            # no foreign border yet: wait where they stand for the next party
            continue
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
        return ("%s year %s: prov %d (peak %d), met %d, admin %s, load %s, depots %d, units %d (line %d, cap %d), age %s, known %d, net %s, gross+trade %.0f, trade %.0f, unit upkeep %.0f, res %.0f, target %s, wars %s, restless %d, threat %.1f, unsup %d, service %s"
                % (tag, api.year, nprov, peak, len(api.met or []), pp.get("admin"), pp.get("load"),
                   len(api.depots or {}),
                   len(api.units or []), m.get("nline", 0), m.get("cap", 0), api.age, len(api.known or []),
                   b.get("net"), gross, m.get("trade") or 0, upu,
                   api.res or 0, m.get("tgt"), ",".join(wars), len(pp.get("restless") or []),
                   m.get("threat", 0) or 0, m.get("nuns", 0) or 0,
                   (pp.get("policies") or {}).get("service")))[:400]

    for mark in (20208, 40008):
        if t >= mark and not done.get("s%d" % mark):
            done["s%d" % mark] = 1
            api.call_home(summ("Scheduled review"))
            return
    lost = 0
    for rec in ((api.losses or {}).get("recent") or []):
        try:
            if t - (rec.get("tick") or 0) < 240 and rec.get("cause") == "assault":
                lost += 1
        except Exception:
            pass
    if lost >= 6 and t - done.get("war", -99999) > 3600:
        done["war"] = t
        api.call_home(summ("Invaded: %d provinces lost to assault in 10 days." % lost))
        return
    if peak > 60 and nprov < 0.85 * peak and t - done.get("drop", -99999) > 6000:
        done["drop"] = t
        api.call_home(summ("Land falling"))


def _landunits(api):
    return [u for u in (api.units or []) if (u.get("dom") or 0) == 0 and not u.get("at_sea")]


def tick(api):
    m = api.mem
    t = api.t
    b = api.budget or {}
    upu = float(b.get("upkeep_units") or 0)
    upw = float(b.get("upkeep_works") or 0)
    if "trade" not in m or t % 24 == 0:
        try:
            _trade_income(api, m)
        except Exception:
            m.setdefault("trade", 0.0)
            api.count("trade_err")
    trade = float(m.get("trade") or 0)
    supply = _num(b.get("supply_cost"))
    net = b.get("net")
    if net is None:
        net = api.income or 0
    net = float(net)
    # gross income rebuilt from net, whatever budget.income means; market sales are income too
    gross = max(1.0, net + upu + upw, float(b.get("income") or 0)) + trade
    nat = b.get("net_after_training")
    nat = float(net if nat is None else nat) + trade - supply
    # a short fight for free land is no reason to send men home: count supplies at rest
    calm = min(supply, 0.05 * len(api.units or []))
    netrest = net + trade - calm
    net = net + trade - supply
    res = float(api.res or 0)
    wars = list(api.wars or [])
    units = _landunits(api)
    if "init" not in m:
        m["init"] = 1
        api.cmd("frontweights 4 0.5")
    m.setdefault("cand_t", t)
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
    try:
        _scouts(api, m, units)
    except Exception:
        api.count("scout_err")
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
    if t > 0:
        try:
            _disband(api, m, b, gross, upu, net if wars else netrest, float(api.res or 0), wars, units, counts)
        except Exception:
            api.count("disband_err")
    used = set()
    if t % 12 == 0:
        try:
            foes = set(f for f in wars if not _pact_on(api, f))
            tgt = m.get("tgt")
            if tgt and not _pact_on(api, tgt):
                foes.add(tgt)
            used = _attack(api, m, foes, units)
        except Exception:
            api.count("attack_err")
    inp = set()
    for p in m.get("pty", []):
        inp.update(p["ids"])
    try:
        inp = _settle(api, m, units, wars, used, float(api.res or 0))
    except Exception:
        api.count("settle_err")
    try:
        _orders(api, m, units, wars, used, inp)
    except Exception:
        api.count("orders_err")
    try:
        _calls(api, m, wars, b, gross, upu)
    except Exception:
        api.count("call_err")
```
