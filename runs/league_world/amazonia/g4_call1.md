Money cannot buy research hours, so the stockpile goes where it pays. Discoveries keep the hours-first order (matchlock, then gunpowder gates, sailing, navigation, steam_power). Changes:
1) Navy: warships in coastal cities, about one per two ports. Without warships, pirates take 75% of sea trade.
2) Refit in batches. Old units that cannot refit are held in the rear, or pulled one step back from the border, refitted, then returned to the front.
3) Supply: front units in unsupplied own provinces (P358, P279) or on foreign land (P340/341) move to the nearest supplied province and stay parked 10 days. Enclaves cut off over 4 days are offered to their neighbour.
4) Up to 200 works at once.
5) Call home if over 10% of land is lost.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

DISC = ["roads", "crop_rotation", "iron_working", "horse_riding", "irrigation", "siege_engines", "masonry",
        "banking", "pikes_crossbows", "trebuchet", "steam_power", "railways", "castles", "hillmen", "stirrup",
        "gunpowder", "matchlock", "rifling", "steel_guns", "vaccination", "sanitation", "public_schooling",
        "fertiliser", "combustion", "machine_guns", "heavy_artillery", "field_engineering", "dragoons",
        "grenadiers", "tanks", "anti_tank_guns", "assault_rifles", "mechanisation", "green_revolution",
        "antibiotics", "rocket_artillery", "heavy_armour", "flight", "galleys", "jet_engines", "rocketry",
        "satellites", "composite_armour", "guided_weapons", "sailing", "navigation"]

RES_ORDER = ["farming", "industry", "conscription", "staffwork", "medicine", "inf.protection", "art.weapons",
             "logistics", "discipline", "inf.weapons", "drill", "mining", "drilling",
             "refining", "fieldworks", "art.protection", "grn.weapons", "art.mobility", "inf.mobility",
             "cav.mobility", "grn.protection", "cav.weapons", "atg.weapons"]

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
TMULT = [1.0, 1.0, 1.0, 1.4, 2.2, 3.2, 4.0]

MAXU = 20000
MAXDEP = 80
RTYPES = ("art", "grn", "inf", "cav", "mtn", "arm", "mil", "mec", "atg", "rkt", "eng")

def _ageidx(api):
    try: return AGES.index(api.age)
    except Exception: return 0

def _afford(api, cost):
    if not cost: return False
    st = api.stock
    for k, v in cost.items():
        if st.get(k, 0) < v: return False
    return True

def _discover(api, busy):
    tree = api.tree or {}
    for b in busy:
        if b in tree: return True
    res = api.stock.get("res", 0)
    cands = []
    for d, tr in tree.items():
        if not tr or tr.get("status") != "open": continue
        h = tr.get("hours")
        try: h = float(h)
        except Exception: h = 1e6
        rank = DISC.index(d) if d in DISC else len(DISC)
        cands.append((h * (1.0 + 0.008 * rank), d, tr))
    if not cands: return False
    cands.sort(key=lambda c: c[0])
    for _, d, tr in cands[:3]:
        rn = tr.get("res_now")
        if rn is None:
            rn = (tr.get("cost") or {}).get("res", 0)
        if res - rn < 100:
            api.count("disc_wait_res")
            return True
        r = api.cmd("research " + d)
        if r.startswith("ok"):
            busy.add(d)
            api.count("disc_started")
            return True
    return True

def _research(api):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    want = _discover(api, busy)
    if len(busy) >= 2: return
    tl_all = api.tech or {}
    nup = sum(1 for b in busy if b in tl_all)
    if nup >= 1: return
    if want and api.stock.get("res", 0) < 700: return
    lines = list(RES_ORDER) + sorted(k for k in tl_all.keys() if k not in RES_ORDER)
    for line in lines:
        tl = tl_all.get(line)
        if not tl or line in busy or tl.get("status") != "open": continue
        c = tl.get("cost")
        if c and _afford(api, c) and api.stock.get("res", 0) - c.get("res", 0) > 200:
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                busy.add(line)
                return

def _market(api, m):
    if api.t % 24 != 18 or not api.met: return
    res = api.stock.get("res", 0)
    if res < 20000: return
    mk = api.market or {}
    for g, lim in (("coal", 15000), ("steel", 3000), ("oil", 1500), ("rare", 500), ("rubber", 600)):
        if api.stock.get(g, 0) >= lim: continue
        d = mk.get(g) or {}
        st = d.get("stock", 0) or 0
        if st < 20: continue
        n = int(min(st * 0.6, lim, res / 40.0))
        if n < 10: continue
        r = api.cmd("buy %s %d" % (g, n))
        if r.startswith("ok"):
            api.count("buy_" + g)
            res = api.stock.get("res", 0)

def _can_build(api, typ, reserve, mpres):
    c = api.unit_costs.get(typ)
    if not c: return False
    st = api.stock
    if st.get("res", 0) - c.get("res", 0) < reserve: return False
    if api.mp < c.get("mp", 0) + mpres: return False
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < c.get(k, 0): return False
    return True

def _neutrals(api, m):
    if api.t - m.get("nt_t", -99) < 6 and "nt" in m: return m["nt"]
    out = []
    for i, pr in api.provs.items():
        if pr.get("owner") == "neutral" and not pr.get("harsh"):
            out.append(i)
    m["nt"] = out; m["nt_t"] = api.t
    return out

def _worst_depot(api):
    best = None
    for p, d in (api.depots or {}).items():
        cap = d.get("capacity", 30) or 30
        r = (d.get("load", 0) or 0) / float(cap)
        if r > 0.85 and (best is None or r > best[0]): best = (r, p)
    return best[1] if best else None

def _depots(api, m):
    m["dep_save"] = False
    if api.t < 24: return
    deps = api.depots or {}
    if not deps or len(deps) >= MAXDEP: return
    for d in deps.values():
        if (d.get("opens_in", 0) or 0) > 0: return
    worst = _worst_depot(api)
    over = (api.people or {}).get("over", 0) or 0
    if worst is None and over <= 0: return
    cost = api.depot_cost or 150
    if api.stock.get("res", 0) < cost + 30:
        if worst is not None: m["dep_save"] = True
        return
    if api.t % 24 != 6: return
    border = api.border or {}
    pts = []
    for p in deps:
        pr = api.provs.get(p)
        if pr: pts.append((p, pr.get("x", 0) or 0, pr.get("y0", 0) or 0))
    best = None
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pr.get("harsh"): continue
        if i in deps or i in border: continue
        risky = False
        for n in pr.get("nbrs", []):
            if n in border or api.provs.get(n, {}).get("owner") == "enemy": risky = True; break
        if risky: continue
        x = pr.get("x", 0) or 0; y = pr.get("y0", 0) or 0
        dmin = 1e9; near = None
        for p, a, b in pts:
            dd = (x - a) ** 2 + (y - b) ** 2
            if dd < dmin: dmin = dd; near = p
        dmin = math.sqrt(dmin) if pts else 100
        if worst is not None and near != worst: continue
        sc = dmin * (1.6 if pr.get("city") else 1.0)
        if best is None or sc > best[0]: best = (sc, i)
    lim = 4 if worst is not None else 10
    if best and best[0] > lim:
        r = api.cmd("depot P%d" % best[1])
        if r.startswith("ok"): api.count("depot_opened")

def _cost_ok(api, c, reserve):
    if c is None: return False
    if isinstance(c, dict):
        for k, v in c.items():
            have = api.stock.get(k, 0)
            if k == "res":
                if have - v < reserve: return False
            elif have < v + 10: return False
        return True
    try:
        return api.stock.get("res", 0) - float(c) >= reserve
    except Exception:
        return False

def _economy(api, m):
    if api.t < 72 or api.t % 12 != 6: return
    res = api.stock.get("res", 0)
    if res < 450: return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = min(200, 4 + int(res // 2000))
    if len(works) >= maxw: return
    busyp = set(w[1] for w in works)
    border = api.border or {}
    atwar = bool(api.wars)
    n = len(works)
    listed = set()
    coal = api.stock.get("coal", 0)
    devok = api.t - m.get("nocoal_t", -9999) >= 48
    for p in (eco.get("provs") or []):
        pid = p.get("prov")
        listed.add(pid)
        if n >= maxw: break
        if pid in busyp: continue
        if atwar and pid in border: continue
        pr = api.provs.get(pid) or {}
        if not pr.get("supplied", True): continue
        dc = p.get("dev_cost") or {}
        if devok and (p.get("dev", 0) or 0) + 1 <= (p.get("room", 0) or 0) and (p.get("dev", 0) or 0) < 6 \
                and coal >= (dc.get("coal", 0) if isinstance(dc, dict) else 0) + 10:
            if _cost_ok(api, p.get("dev_cost"), 350):
                r = api.cmd("develop P%d" % pid)
                if r.startswith("ok"):
                    api.count("develop"); n += 1; busyp.add(pid)
                    coal = api.stock.get("coal", 0)
                    continue
                elif "coal" in r:
                    m["nocoal_t"] = api.t; devok = False
        if (p.get("infra", 0) or 0) < 3:
            if _cost_ok(api, p.get("infra_cost"), 350):
                r = api.cmd("build P%d" % pid)
                if r.startswith("ok"):
                    api.count("build"); n += 1; busyp.add(pid)
    if n >= maxw or res < 1500 or api.stock.get("steel", 0) < 40: return
    cands = []
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or i in listed or i in busyp: continue
        if not pr.get("supplied") or pr.get("harsh"): continue
        if atwar and i in border: continue
        cands.append(((pr.get("y", 0) or 0) + (3 if pr.get("city") else 0), i))
    cands.sort(key=lambda c: -c[0])
    for _, i in cands[:16]:
        if n >= maxw or api.stock.get("steel", 0) < 30: break
        r = api.cmd("build P%d" % i)
        if r.startswith("ok"):
            api.count("build_new"); n += 1
        else:
            break

def _roads(api, m):
    if api.t < 200 or api.t % 48 != 42: return
    known = set(api.known or [])
    if "roads" not in known: return
    if api.stock.get("res", 0) < 2500: return
    rail = "railways" in known and api.stock.get("steel", 0) > 300 and api.stock.get("res", 0) > 6000
    kind = "rail" if rail else "road"
    cap = api.capital
    built = set()
    for a, b, lv in (api.links or []):
        if lv >= (2 if rail else 1):
            built.add((a, b)); built.add((b, a))
    fail = m.setdefault("rfail", {})
    tg = [d for d in (api.depots or {}) if d != cap]
    tg += sorted((api.border or {}).keys())
    if not tg: return
    i0 = m.get("road_i", 0)
    done = 0
    tries = 0
    for k in range(len(tg)):
        if done >= 4 or tries >= 12: break
        p = tg[(i0 + k) % len(tg)]
        if (cap, p) in built: continue
        key = "%s%d" % (kind, p)
        if api.t - fail.get(key, -99999) < 3000: continue
        tries += 1
        r = api.cmd("%s P%d P%d" % (kind, cap, p))
        if r.startswith("ok"):
            done += 1; api.count("road_" + kind)
        else:
            fail[key] = api.t
    m["road_i"] = i0 + 4
    if len(fail) > 3000:
        for kk in list(fail.keys())[:1000]: del fail[kk]

def _policies(api, m):
    if api.t % 24 != 12: return
    pe = api.people or {}
    pol = pe.get("policies") or {}
    cc = pe.get("can_choose") or {}
    want = [("family", "equality"), ("health", "public"), ("settle", "urban")]
    nu = max(1, len(api.units))
    if api.mp < 5000 + 5 * nu or m.get("war"):
        want.append(("service", "standard"))
    elif not api.wars and api.mp > 60000 + 30 * nu and api.t > 3000:
        want.append(("service", "light"))
    known = set(api.known or [])
    for area, ch in want:
        if pol.get(area) == ch: continue
        if ch not in (cc.get(area) or []): continue
        if area == "settle" and "sanitation" not in known: continue
        r = api.cmd("policy %s %s" % (area, ch))
        if r.startswith("ok"): api.count("policy_" + area)

def _target(api, expanding):
    nb = len(api.border or {})
    base = 260 * nb + 150
    if expanding: base += 400
    if api.t > 6000:
        bank = api.stock.get("res", 0)
        extra = min(bank / 250.0, api.mp / 25.0, 8000)
        base += int(extra)
    return max(60, min(MAXU, base))

def _recruit(api, m, neut):
    t = api.t
    if m.get("dep_save"): return
    can = set(api.can_raise or [])
    gm = m.get("gmil", 0) or 0
    if gm > 0 and "mil" in can:
        k = 0
        while k < min(gm, 150) and _can_build(api, "mil", 200, 50):
            r = api.cmd("recruit mil 1")
            if not r.startswith("ok"): break
            k += 1
        m["gmil"] = gm - k
        if k: api.count("rec_garrison_mil", k)
    b = api.budget or {}
    gross = b.get("income", 0) or 0
    uu = b.get("upkeep_units", 0) or 0
    net = b.get("net", api.income) or 0
    nu = len(api.units)
    border = api.border or {}
    floor = 20 + 6 * len(border)
    expanding = (api.neutral_border or len(neut) > 0) and t < 20000
    tgt = _target(api, expanding)
    if api.wars or m.get("war"): tgt = min(MAXU, int(tgt * 1.3))
    tgt += m.get("ngar", 0) or 0
    if nu >= tgt and nu >= floor:
        api.count("rec_target_block"); return
    bank = api.stock.get("res", 0)
    share = 0.50 if expanding else 0.35
    if api.wars or m.get("war"): share += 0.10
    if bank > 100000: share = 0.75
    if nu >= floor:
        if t > 48 and net <= 2 and bank < 50000: return
        if uu > share * gross: api.count("rec_upkeep_block"); return
    nrec = 0
    for u in api.units:
        if u["type"] == "rec": nrec += 1
    armour_seen = m.get("armour", False)
    if not armour_seen:
        for e in api.enemy.values():
            ty = e.get("types") or {}
            if isinstance(ty, dict) and (ty.get("arm", 0) or ty.get("hvt", 0) or ty.get("mec", 0)):
                armour_seen = True; m["armour"] = True; break
    reserve = 30 + (150 if t > 200 else 0)
    mpres = 20 + 0.05 * nu
    built = 0
    cap = 12
    if bank > 20000: cap = 40
    if bank > 200000: cap = 80
    steel = api.stock.get("steel", 0)
    reccap = 12 if t < 300 else 16
    est = uu
    while built < cap:
        if nu + built >= floor and (est > share * gross or nu + built >= tgt): break
        rc = m.get("rc", 0)
        if nrec < reccap and (api.unexplored or nrec < 6):
            typ = "rec"
        elif expanding and not m.get("war"):
            typ = "cav" if rc % 4 != 3 else "inf"
            if "mot" in can and rc % 4 == 1: typ = "mot"
        else:
            k = rc % 10
            if armour_seen and k == 9 and "atg" in can: typ = "atg"
            elif k in (1, 4, 7) and "art" in can: typ = "art"
            elif k == 5 and "rkt" in can: typ = "rkt"
            elif k == 5 and "art" in can: typ = "art"
            elif k == 3 and "arm" in can and api.stock.get("oil", 0) > 100: typ = "arm"
            elif k == 8 and "grn" in can and steel > 80: typ = "grn"
            elif k == 6 and "mtn" in can: typ = "mtn"
            else: typ = "inf"
        if typ not in can: typ = "inf"
        if not _can_build(api, typ, reserve, mpres):
            if typ != "inf" and _can_build(api, "inf", reserve, mpres): typ = "inf"
            else: break
        r = api.cmd("recruit %s 1" % typ)
        if not r.startswith("ok"): break
        m["rc"] = m.get("rc", 0) + 1
        if typ == "rec": nrec += 1
        built += 1
        est += 0.1
        api.count("recruited")

def _navy(api, m):
    t = api.t
    if t % 24 != 6 or t - m.get("navy_t", -9999) < 120: return
    if "shp" not in (api.can_raise or []): return
    if api.stock.get("res", 0) < 5000: return
    st = (api.budget or {}).get("sea_trade") or {}
    ports = 0
    if isinstance(st, dict): ports = st.get("ports", 0) or 0
    nship = 0
    for u in api.units:
        if u["type"] in ("shp", "sub", "cvn"): nship += 1
    want = min(150, max(8, int(ports) // 2 + 6))
    if nship >= want: return
    cities = []
    for c in (api.cities or []):
        pr = api.provs.get(c) or {}
        if pr.get("coast") and pr.get("supplied"): cities.append(c)
    if not cities: return
    k = 0
    i0 = m.get("navy_i", 0)
    for j in range(min(want - nship, 30)):
        c = cities[(i0 + j) % len(cities)]
        r = api.cmd("recruit shp 1 P%d" % c)
        if r.startswith("ok"): k += 1
    m["navy_i"] = i0 + 30
    m["navy_t"] = t
    if k: api.count("ships_ordered", k)

def _garrison(api, m, inatk):
    if api.t % 24 != 18 or api.t < 200: return
    cap = api.capital
    need = 0
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or i == cap: continue
        ig = pr.get("integ")
        un = pr.get("unrest") or 0
        if (ig is not None and ig < 0.9) or un > 0.12: need += 1
    G = min(5000, need)
    have = 0
    for u in api.units:
        if u.get("garrison"): have += 1
    m["ngar"] = have
    if have >= G:
        m["gmil"] = 0
        return
    border = api.border or {}
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison"): continue
        if u["id"] in inatk: continue
        if u["type"] not in ("mil", "inf", "cav", "mtn", "mot"): continue
        if not u.get("front") or u.get("expand"): continue
        if u["prov"] in border or u.get("fighting"): continue
        if u["state"] in ("assault", "moving", "preparing", "refitting", "routing", "shaken"): continue
        pri = (0 if u["type"] == "mil" else 1, u.get("xp", 0) or 0, -(u.get("str", 0) or 0))
        cands.append((pri, u["id"]))
    cands.sort()
    want = min(G - have, 400)
    ids = [i for _, i in cands[:want]]
    if ids:
        r = api.cmd("garrison " + ",".join(str(i) for i in ids))
        if r.startswith("ok"): api.count("garrisoned", len(ids))
    short = (G - have) - len(ids)
    m["gmil"] = max(0, short)

def _trim(api, m, inatk, neut):
    if api.t % 24 != 18 or api.t < 2000: return
    if api.wars or m.get("war"): return
    nu = len(api.units)
    expanding = bool(api.neutral_border or neut) and api.t < 20000
    tgt = _target(api, expanding) + (m.get("ngar", 0) or 0)
    if nu <= 1.5 * tgt: return
    excess = min(300, nu - int(1.2 * tgt))
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison"): continue
        if u["id"] in inatk or u.get("fighting") or u["type"] == "rec": continue
        if u["state"] in ("assault", "moving", "preparing", "refitting"): continue
        pri = (0 if u["type"] == "mil" else 1, 0 if u.get("old") else 1, u.get("mark", 0) or 0,
               u.get("xp", 0) or 0, u["str"])
        cands.append((pri, u["id"]))
    cands.sort()
    ids = [i for _, i in cands[:excess]]
    if ids:
        r = api.cmd("disband " + ",".join(str(i) for i in ids))
        if r.startswith("ok"): api.count("disbanded", len(ids))

def _rear_nbr(api, p, border):
    pr = api.provs.get(p) or {}
    for n in pr.get("nbrs", []):
        q = api.provs.get(n) or {}
        if q.get("owner") == "me" and q.get("supplied") and n not in border and not q.get("harsh"):
            return n
    return None

def _refit(api, m, inatk, uby):
    t = api.t
    rf = m.setdefault("rf", {})
    rfno = m.setdefault("rfno", {})
    back = []
    for k in list(rf.keys()):
        u = uby.get(int(k))
        if u is None:
            del rf[k]; continue
        if u["state"] == "refitting": continue
        if not u.get("old") or t - rf[k] > 96:
            if u.get("old"):
                rfno[k] = t; api.count("refit_giveup")
            back.append(u["id"]); del rf[k]
    if back:
        api.cmd("front " + ",".join(str(i) for i in back))
    for k in list(rfno.keys()):
        if t - rfno[k] > 600: del rfno[k]
    res = api.stock.get("res", 0)
    if res < 400: return
    border = api.border or {}
    provs = api.provs
    ok_ids = []
    blk = []
    for u in api.units:
        if not u.get("old") or u["id"] in inatk: continue
        if u["type"] not in RTYPES: continue
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("can_refit"):
            ok_ids.append(u["id"]); continue
        k = str(u["id"])
        if k in rf or k in rfno: continue
        if u.get("fighting") or u["path"]: continue
        if u["state"] in ("routing", "shaken", "refitting", "assault", "preparing", "moving"): continue
        if u.get("garrison") or u.get("expand") or u.get("explore"): continue
        pr = provs.get(u["prov"]) or {}
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        blk.append(u)
    if ok_ids:
        lim = min(4000, 40 + int(res // 500))
        ok_ids = ok_ids[:lim]
        for j in range(0, len(ok_ids), 400):
            r = api.cmd("refit " + ",".join(str(i) for i in ok_ids[j:j + 400]))
            if r.startswith("ok"): api.count("refit_ok")
    if t % 12 != 0 or not blk or len(rf) >= 1500: return
    room = min(300, 1500 - len(rf))
    atwar = bool(api.wars) or bool(m.get("war"))
    moves = {}; holds = []
    used = 0
    for u in blk:
        if used >= room: break
        p = u["prov"]
        if p in border:
            if atwar: continue
            d = _rear_nbr(api, p, border)
            if d is None: continue
            moves.setdefault(d, []).append(u["id"]); used += 1
        else:
            holds.append(u["id"]); used += 1
    for d, ids in moves.items():
        r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), d))
        if r.startswith("ok"):
            for i in ids: rf[str(i)] = t
            api.count("refit_moved", len(ids))
    if holds:
        r = api.cmd("hold " + ",".join(str(i) for i in holds))
        if r.startswith("ok"):
            for i in holds: rf[str(i)] = t
            api.count("refit_held", len(holds))

def _dest(api, src, badp):
    seen = set([src]); fr = [src]
    for d in range(12):
        nx = []
        for q in fr:
            for n in (api.provs.get(q) or {}).get("nbrs", []):
                if n in seen: continue
                seen.add(n)
                pr = api.provs.get(n)
                if not pr: continue
                if pr.get("owner") == "me" and pr.get("supplied") and not pr.get("harsh") and n not in badp:
                    return n
                nx.append(n)
        fr = nx
        if not fr: break
    return None

def _supply_fix(api, m, inatk):
    t = api.t
    provs = api.provs
    park = m.setdefault("park", {})
    for k in list(park.keys()):
        if t - park[k] > 240: del park[k]
    uns = m.setdefault("unsup", {})
    badown = set()
    for i, pr in provs.items():
        if pr.get("owner") == "me" and not pr.get("supplied") and i != api.capital:
            badown.add(i)
            if str(i) not in uns: uns[str(i)] = t
    for k in list(uns.keys()):
        if int(k) not in badown: del uns[k]
    groups = {}
    dcache = {}
    n = 0
    for u in api.units:
        if n >= 600: break
        if u.get("dom", 0) != 0 or u.get("at_sea") or u["id"] in inatk: continue
        if u["type"] == "rec" or u["path"] or u.get("expand") or u.get("explore"): continue
        if u["state"] in ("assault", "routing", "refitting", "preparing"): continue
        if str(u["id"]) in park: continue
        p = u["prov"]
        pr = provs.get(p) or {}
        if p in badown:
            pass
        elif pr.get("owner") != "me" and u.get("front") and not u.get("fighting"):
            pass
        else:
            continue
        if p not in dcache: dcache[p] = _dest(api, p, badown)
        d = dcache[p]
        if d is None:
            continue
        groups.setdefault(d, []).append(u["id"]); n += 1
    for d, ids in groups.items():
        r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), d))
        if r.startswith("ok"):
            for i in ids: park[str(i)] = t
            api.count("evac", len(ids))
    if t % 72 == 0 and uns:
        own = api.owner_name or {}
        deps = api.depots or {}
        mine = set([api.me, "amazonia"])
        met = set(api.met or [])
        for k, t0 in list(uns.items()):
            p = int(k)
            if t - t0 < 96 or p in deps: continue
            pr = provs.get(p) or {}
            cnt = {}
            for nb in pr.get("nbrs", []):
                f = own.get(nb)
                if f and f not in mine: cnt[f] = cnt.get(f, 0) + 1
            if not cnt: continue
            f = max(cnt, key=lambda x: cnt[x])
            if f not in met: continue
            r = api.cmd("offer %s trade P%d for 1 res" % (f, p))
            if r.startswith("ok"): api.count("handover_offer")
    hold = set()
    for k in park: hold.add(int(k))
    return hold

def _callhome(api, m):
    if api.t % 24 != 0: return
    n = (api.people or {}).get("provinces")
    if not n:
        n = 0
        for pr in api.provs.values():
            if pr.get("owner") == "me": n += 1
    ref = m.get("own_ref", 0) or 0
    if n > ref:
        m["own_ref"] = n; return
    if (api.calls_left or 0) >= 2 and n < 0.9 * ref and not m.get("ch_own"):
        why = "Lost over 10%% of land: %d provinces of peak %d. At war with: %s" % (n, ref, ",".join(str(w) for w in (api.wars or [])))
        if api.call_home(why[:400]):
            m["ch_own"] = True

def _pact_live(pa):
    return bool(pa) and not pa.get("broken_by")

def _diplo(api, m):
    t = api.t
    met = list(api.met or [])
    pacts = api.pacts or {}
    war = m.get("war")
    for o in api.offers_in or []:
        if o.get("kind") == "pact":
            if o.get("frm") == war: api.cmd("reject %s" % o["id"])
            else: api.cmd("accept %s" % o["id"])
        elif o.get("kind") == "trade":
            yg = o.get("you_give") or {}
            tg = o.get("they_give") or {}
            ok = True
            val_give = 0.0
            rich = api.stock.get("res", 0) > 20000
            for k, v in yg.items():
                if isinstance(k, str) and k[:1] == "P": ok = False; continue
                if k == "mp": ok = False
                elif k == "res":
                    if not rich or v > max(3000, api.stock.get("res", 0) * 0.02): ok = False
                    val_give += v * 0.2
                    continue
                elif api.stock.get(k, 0) < v + 400: ok = False
                val_give += v
            val_get = sum(v * (2.5 if k == "res" else 1.0) for k, v in tg.items() if isinstance(v, (int, float)))
            if ok and val_get >= val_give * 0.4: api.cmd("accept %s" % o["id"])
            else: api.cmd("reject %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])
    if t % 24 == 6:
        outp = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "pact")
        for f in met:
            if f == war or f in outp: continue
            if f in m.get("targets_recent", []) and t - m.get("war_end", -9999) < 1500: continue
            pa = pacts.get(f)
            if _pact_live(pa) and pa.get("kind") != "truce":
                en = pa.get("ends")
                if en is None or en - t > 90: continue
            api.cmd("offer %s pact" % f)
    if t % 48 == 30 and met:
        outt = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
        res = api.stock.get("res", 0)
        for f in met:
            if f in outt or f == war: continue
            done = False
            for k in ("rubber", "rare", "oil", "steel"):
                lim = 300 if k == "rare" else 600
                if k == "rubber": lim = 2000
                if api.stock.get(k, 0) > lim + 200:
                    n = 150 if k == "rare" else 250
                    api.cmd("offer %s trade %d %s for %d res" % (f, n, k, 90 if k == "rare" else 100))
                    done = True
                    break
            if done: continue
            if res > 8000:
                pay = 600
                if res > 50000: pay = 3000
                if res > 300000: pay = 15000
                if res > 1000000: pay = 40000
                for k in ("coal", "steel", "oil", "rare"):
                    if api.stock.get(k, 0) < (3000 if k == "coal" else 800):
                        amt = 100 if res < 100000 else 250
                        api.cmd("offer %s trade %d res for %d %s" % (f, pay, amt, k))
                        break
    gr = m.setdefault("greeted", [])
    for f in met:
        if f not in gr:
            gr.append(f)
            api.cmd("say %s Amazonia seeks peace and fair trade with its neighbours." % f)

def _adjacency(api):
    own = api.owner_name or {}
    border = api.border or {}
    adj = {}
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            f = own.get(n)
            if f and f != api.me:
                adj[f] = adj.get(f, 0) + 1
    sea = {}
    if api.transport_speed:
        for p in (api.overseas or {}):
            f = own.get(p)
            if f and f != api.me:
                sea[f] = sea.get(f, 0) + 1
    return adj, sea

def _war(api, m, byprov):
    t = api.t
    if t < 3000 or t % 24 != 0: return
    own = api.owner_name or {}
    border = api.border or {}
    adj, sea = _adjacency(api)
    es = {}
    for p, e in api.enemy.items():
        f = own.get(p)
        if f: es[f] = es.get(f, 0) + (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
    war = m.get("war")
    if war:
        a = adj.get(war, 0) + sea.get(war, 0)
        if a == 0:
            api.count("war_won_or_ended")
            m["war"] = None; m["war_end"] = t; return
        if t - m.get("war_chk", t) >= 2000:
            if m.get("war_prog", 0) == 0:
                api.count("war_stalled")
                m["war"] = None; m["war_end"] = t
                api.cmd("offer %s pact" % war)
                return
            m["war_chk"] = t; m["war_prog"] = 0
        return
    if t - m.get("war_end", -9999) < 240: return
    if api.stock.get("res", 0) < 3000: return
    brd = []; total = 0.0
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] == "rec" or u.get("garrison"): continue
        total += u["str"]
        if u["prov"] in border: brd.append(u.get("rdy", 0))
    if brd and sum(brd) / len(brd) < 45:
        api.count("war_wait_rdy"); return
    mine = total * 0.5
    best = None
    for f in set(list(adj.keys()) + list(sea.keys())):
        a = adj.get(f, 0); s = sea.get(f, 0)
        if a + s < 1: continue
        e = es.get(f, 0)
        pw = (api.powers or {}).get(f) or {}
        land = pw.get("land", 0) or 0
        mult = _tm_for(api, f)
        if a == 0 and mult < 2.0: continue
        if mine * mult < 3.0 * (e + 1): continue
        sc = (land + 5 * a + 2 * s) / (e + 50.0) * mult
        if best is None or sc > best[0]: best = (sc, f, a + s)
    if not best: return
    f = best[1]
    pa = (api.pacts or {}).get(f)
    if _pact_live(pa):
        api.cmd("break %s" % f)
    tr = m.setdefault("targets_recent", [])
    if f not in tr: tr.append(f)
    m["war"] = f; m["war_t"] = t; m["war_chk"] = t; m["war_prog"] = 0
    api.count("war_started")

def _grab_empty(api, m, byprov, busy):
    war = m.get("war")
    if not war or api.t - m.get("war_t", 0) < 30: return
    own = api.owner_name or {}
    border = api.border or {}
    sent = 0
    seen = set()
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            if n in seen or own.get(n) != war or n in api.enemy: continue
            seen.add(n)
            here = [u for u in byprov.get(p, []) if u["id"] not in busy and u.get("dom", 0) == 0
                    and not u.get("garrison")
                    and u["type"] not in ("rec", "mil") and u["str"] >= 60 and not u["path"]
                    and u["state"] not in ("routing", "shaken", "refitting")]
            if len(here) < 6: continue
            here.sort(key=lambda u: -u["str"])
            ids = [u["id"] for u in here[:4]]
            r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), n))
            if r.startswith("ok"):
                busy.update(ids); sent += 1
                api.count("grab_empty")
            if sent >= 16: return

TDF = {"m": 2.0, "h": 1.5, "f": 1.25}

def _eff_def(pr, d_str, art_share):
    ter = pr.get("terrain", "plain") or "plain"
    tdf = TDF.get(ter[0], 1.0)
    fort = pr.get("fort", 0) or 0
    fort_eff = fort * (1 - 0.6 * art_share)
    return tdf, fort, d_str * tdf * (1 + 0.25 * fort_eff) * (1.25 if pr.get("city") else 1.0)

def _tm_for(api, ow):
    pw = (api.powers or {}).get(ow) or {}
    if (pw.get("land", 0) or 0) >= 800: return 1.0
    return TMULT[_ageidx(api)]

def _attacks(api, m, byprov, uby, busy):
    atks = m.setdefault("atk", {})
    t = api.t
    provs = api.provs
    pacts = api.pacts or {}
    own = api.owner_name or {}
    for tg, a in list(atks.items()):
        tgi = int(tg)
        pr = provs.get(tgi)
        ids = [i for i in a["ids"] if i in uby]
        took = pr and pr.get("owner") == "me"
        if took: m["war_prog"] = m.get("war_prog", 0) + 1; api.count("assault_won")
        done = took or len(ids) < 3 or _pact_live(pacts.get(own.get(tgi)))
        if a.get("launch") is not None:
            el = t - a["launch"]
            if el > 72: done = True
            elif el >= 18:
                avs = sum(uby[i]["str"] for i in ids) / max(1, len(ids))
                if avs < 35: done = True
        elif t - a["start"] > 120: done = True
        if done:
            if ids: api.cmd("front " + ",".join(str(i) for i in ids))
            del atks[tg]; continue
        busy.update(ids)
        if a.get("launch") is None:
            pool = [uby[i] for i in ids]
            n = float(len(pool))
            avgb = sum(u.get("bonus", 0) for u in pool) / n
            avgr = sum(u.get("rdy", 0) for u in pool) / n
            ready = (avgb >= 45 and avgr >= 55) or (t - a["start"] >= 90 and avgr >= 45 and avgb >= 30)
            if not ready: continue
            e = api.enemy.get(tgi)
            ok = True
            if e and pr:
                art = sum(1 for u in pool if u["type"] in ("art", "rkt")) / n
                d = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
                _, fort, ed = _eff_def(pr, d, art)
                a_str = sum(u["str"] * (0.4 + 0.6 * u["rdy"] / 100.0) for u in pool)
                a_str *= (1 + avgb / 100.0) * _tm_for(api, own.get(tgi))
                if a_str < 2.0 * (ed + 1): ok = False
            if ok:
                api.cmd("move %s P%d" % (",".join(str(i) for i in ids), tgi))
                a["launch"] = t
                api.count("assault_launched")
            else:
                api.count("assault_called_off")
                if ids: api.cmd("front " + ",".join(str(i) for i in ids))
                del atks[tg]
    maxa = min(30, 3 + len(api.units) // 250)
    if len(atks) >= maxa: return
    mdl = api.model or {}
    cands = []
    caps = set(api.enemy_capitals.values()) if api.enemy_capitals else set()
    war = m.get("war")
    for p, e in api.enemy.items():
        pr = provs.get(p)
        if not pr or str(p) in atks: continue
        ow = own.get(p)
        if ow is None or _pact_live(pacts.get(ow)): continue
        fort = pr.get("fort", 0) or 0
        adj = [n for n in pr.get("nbrs", []) if provs.get(n, {}).get("owner") == "me"]
        if not adj: continue
        pool = []; dirs = 0; elev_pen = 0
        for n in adj:
            here = byprov.get(n, [])
            us = [u for u in here if u["id"] not in busy and u["type"] not in ("rec", "mil")
                  and u.get("dom", 0) == 0 and not u.get("garrison")
                  and u["str"] >= 60 and u.get("rdy", 0) >= 45 and u.get("mor", 70) >= 35
                  and u["state"] not in ("routing", "shaken", "refitting")]
            if not us: continue
            us.sort(key=lambda u: -u["str"])
            keep = max(1, len(here) // 5)
            take = us[keep:keep + 150]
            if take:
                dirs += 1
                elev_pen += max(0, (pr.get("elev", 0) or 0) - (provs.get(n, {}).get("elev", 0) or 0))
            pool += take
        if len(pool) < 6: continue
        tm = _tm_for(api, ow)
        d_str = e.get("str", 0) or 0
        if not e.get("exact"): d_str *= 1.3
        art = sum(1 for u in pool if u["type"] in ("art", "rkt")) / float(len(pool))
        if fort >= 3 and art < 0.15 and tm < 1.5: continue
        tdf, fort, ed = _eff_def(pr, d_str, art)
        rdy = sum(u["rdy"] for u in pool) / (100.0 * len(pool))
        a_eff = sum(u["str"] for u in pool) * (0.4 + 0.6 * rdy) * 1.45 * tm
        if elev_pen and dirs: a_eff *= 0.9 ** (elev_pen / float(dirs))
        if a_eff < 2.5 * (ed + 1): continue
        score = 0.6
        if mdl.get("w"):
            heavy = sum(1 for u in pool if u["type"] in ("art", "eng", "arm")) / float(len(pool))
            a_str = sum(u["str"] for u in pool) * tm
            x = [math.log((a_str + 1) / (d_str + 1)), tdf, fort, 1 if pr.get("city") else 0,
                 0.45, 0.7, heavy, dirs]
            z = mdl["b"]
            for i in range(len(x)):
                z += mdl["w"][i] * (x[i] - mdl["mean"][i]) / (mdl["std"][i] or 1)
            score = _sig(z)
            if score < 0.40: continue
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + pr.get("steel", 0) + pr.get("oil", 0) + pr.get("rare", 0)
        if p in caps: val += 50
        if p in (api.enemy_depots or {}): val += 30
        if ow == war: val += 20
        cands.append((score + 0.02 * val + 0.12 * dirs, p, pool))
    cands.sort(key=lambda c: -c[0])
    for sc, p, pool in cands:
        if len(atks) >= maxa: break
        ids = [u["id"] for u in pool if u["id"] not in busy]
        if len(ids) < 6: continue
        r = api.cmd("prepare %s P%d" % (",".join(str(i) for i in ids), p))
        if r.startswith("ok"):
            atks[str(p)] = {"ids": ids, "start": api.t, "launch": None}
            busy.update(ids)
            api.count("assault_prepared")

def _sea_ops(api, m, byprov, uby, busy):
    t = api.t
    if t < 3000 or not api.transport_speed: return
    ops = m.setdefault("sea", {})
    provs = api.provs
    pacts = api.pacts or {}
    own = api.owner_name or {}
    for tg, o in list(ops.items()):
        tgi = int(tg)
        pr = provs.get(tgi) or {}
        ids = [i for i in o["ids"] if i in uby]
        done = pr.get("owner") == "me" or len(ids) < 3 or t - o["t"] > 420
        ow = own.get(tgi)
        if ow and _pact_live(pacts.get(ow)): done = True
        if pr.get("owner") == "me":
            api.count("sea_won"); m["war_prog"] = m.get("war_prog", 0) + 1
        if not done:
            ph = o["ph"]
            if ph == "gather":
                arr = [i for i in ids if uby[i]["prov"] == o["st"] and not uby[i]["path"]]
                if len(arr) >= 0.8 * len(ids) or (t - o["t"] > 160 and len(arr) >= 6):
                    if o.get("neu"):
                        r = api.cmd("move %s P%d" % (",".join(str(i) for i in arr), tgi))
                    else:
                        r = api.cmd("prepare %s P%d" % (",".join(str(i) for i in arr), tgi))
                    if r.startswith("ok"):
                        rest = [i for i in ids if i not in set(arr)]
                        if rest: api.cmd("front " + ",".join(str(i) for i in rest))
                        o["ids"] = arr; ids = arr
                        o["ph"] = "go" if o.get("neu") else "prep"; o["pt"] = t
                        api.count("sea_staged")
                    else:
                        done = True; api.count("sea_prep_fail")
                elif t - o["t"] > 240:
                    done = True
            elif ph == "prep":
                avgb = sum(uby[i].get("bonus", 0) for i in ids) / float(len(ids))
                if avgb >= 40 or t - o["pt"] >= 60:
                    r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), tgi))
                    o["ph"] = "go"; o["pt"] = t
                    api.count("sea_launched")
            else:
                if t - o["pt"] > 150: done = True
        if done:
            if ids: api.cmd("front " + ",".join(str(i) for i in ids))
            del ops[tg]; continue
        busy.update(ids)
    if t % 24 != 12 or len(ops) >= 8: return
    ov = api.overseas or {}
    if not ov: return
    sea = api.sea or {}
    war = m.get("war")
    zmap = {}
    for i, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        for z in pr.get("coast") or []:
            zmap.setdefault(z, []).append(i)
    if not zmap: return
    cands = []
    for p in ov:
        if str(p) in ops or str(p) in m.get("atk", {}): continue
        pr = provs.get(p)
        if not pr: continue
        ow = own.get(p)
        neu = False
        if ow:
            if ow == api.me or _pact_live(pacts.get(ow)): continue
            tm = _tm_for(api, ow)
            if tm < 2.0 and ow != war: continue
            e = api.enemy.get(p)
            d = ((e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)) if e else 150.0
        elif pr.get("owner") == "neutral":
            if pr.get("harsh"): continue
            neu = True; tm = TMULT[_ageidx(api)]
            d = float(pr.get("locals", 2) or 2)
            if d < 10: d *= 100.0
        else:
            continue
        st = None
        for z in pr.get("coast") or []:
            zs = sea.get(z) or {}
            if zs.get("closed"): continue
            for c in zmap.get(z, []):
                sc = len(byprov.get(c, []))
                if st is None or sc > st[0]: st = (sc, c)
        if st is None: continue
        _, _, ed = _eff_def(pr, d, 0.1)
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + (20 if ow == war and ow else 0) \
              + (5 if ow else 0) - ed / 200.0
        if p in (api.enemy_depots or {}): val += 30
        n = int(3.0 * ed / (60.0 * tm * 0.7)) + 6
        n = max(8, min(80, n))
        cands.append((val, p, st[1], n, neu))
    if not cands: return
    cands.sort(key=lambda c: -c[0])
    border = api.border or {}
    pool = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea") and u["id"] not in busy
            and u["type"] not in ("rec", "mil") and u.get("front") and not u.get("expand")
            and not u.get("garrison")
            and u["str"] >= 70 and u.get("rdy", 0) >= 40 and u["prov"] not in border
            and u["state"] not in ("routing", "shaken", "refitting", "assault", "moving")]
    if len(pool) < 10: return
    used = set()
    for val, p, stg, n, neu in cands:
        if len(ops) >= 8: break
        sp = provs.get(stg) or {}
        sx = sp.get("x", 0) or 0; sy = sp.get("y0", 0) or 0
        av = [u for u in pool if u["id"] not in used]
        if len(av) < n: break
        av.sort(key=lambda u: ((provs.get(u["prov"], {}).get("x", 0) or 0) - sx) ** 2 +
                ((provs.get(u["prov"], {}).get("y0", 0) or 0) - sy) ** 2)
        ids = [u["id"] for u in av[:n]]
        r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), stg))
        if r.startswith("ok"):
            used.update(ids); busy.update(ids)
            ops[str(p)] = {"ids": ids, "st": stg, "ph": "gather", "t": t, "neu": neu}
            api.count("sea_op")

def _far_targets(api, neut, k):
    cap = api.provs.get(api.capital) or {}
    cx = cap.get("x", 0) or 0; cy = cap.get("y0", 0) or 0
    nb = set(api.neutral_border or [])
    sc = []
    for i in neut:
        pr = api.provs.get(i)
        if not pr: continue
        adj = False
        for n in pr.get("nbrs", []):
            if n in nb: adj = True; break
        v = (pr.get("y", 0) or 0) + 2 * (1 if pr.get("city") else 0) + (pr.get("mp", 0) or 0) * 0.3
        v += 0.5 * (pr.get("steel", 0) + pr.get("oil", 0) + pr.get("rare", 0) + (pr.get("coal", 0) or 0) + (pr.get("rubber", 0) or 0))
        d = math.sqrt(((pr.get("x", 0) or 0) - cx) ** 2 + ((pr.get("y0", 0) or 0) - cy) ** 2)
        sc.append((v - 0.004 * d + (0 if adj else 0.5), i))
    sc.sort(key=lambda s: -s[0])
    return [i for _, i in sc[:k]]

def tick(api):
    m = api.mem
    byprov = {}; uby = {}
    for u in api.units:
        byprov.setdefault(u["prov"], []).append(u); uby[u["id"]] = u
    try:
        _callhome(api, m)
    except Exception:
        api.count("call_err")
    try:
        _war(api, m, byprov)
    except Exception:
        api.count("war_err")
    try:
        _diplo(api, m)
    except Exception:
        api.count("diplo_err")
    try:
        _research(api)
    except Exception:
        api.count("res_err")
    try:
        _market(api, m)
    except Exception:
        api.count("mkt_err")
    try:
        _policies(api, m)
    except Exception:
        api.count("pol_err")
    try:
        _depots(api, m)
    except Exception:
        m["dep_save"] = False
        api.count("dep_err")
    try:
        if not m.get("dep_save"): _economy(api, m)
    except Exception:
        api.count("eco_err")
    try:
        _roads(api, m)
    except Exception:
        api.count("road_err")
    neut = _neutrals(api, m)
    try:
        _recruit(api, m, neut)
    except Exception:
        api.count("rec_err")
    try:
        _navy(api, m)
    except Exception:
        api.count("navy_err")
    inatk = set()
    for a in m.get("atk", {}).values(): inatk.update(a["ids"])
    for a in m.get("sea", {}).values(): inatk.update(a["ids"])
    try:
        _garrison(api, m, inatk)
    except Exception:
        api.count("gar_err")
    try:
        _trim(api, m, inatk, neut)
    except Exception:
        api.count("trim_err")
    try:
        _refit(api, m, inatk, uby)
    except Exception:
        api.count("refit_err")
    hold_ids = set()
    try:
        hold_ids = _supply_fix(api, m, inatk)
    except Exception:
        api.count("supfix_err")
    for k in m.get("rf", {}):
        hold_ids.add(int(k))
    expanding = bool(api.neutral_border or neut)
    exp_ids = []; front_ids = []; explore_ids = []
    any_front = None
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("front") and not u.get("expand") and any_front is None: any_front = u["id"]
        if u["id"] in inatk or u["id"] in hold_ids: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u["path"] or u.get("plan", -1) != -1: continue
        if u["state"] == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: explore_ids.append(u["id"])
            continue
        if expanding and u["type"] in ("cav", "inf", "mot", "mtn") and not m.get("war"):
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if explore_ids: api.cmd("explore " + ",".join(str(i) for i in explore_ids))
    if exp_ids:
        if neut and len(exp_ids) >= 3:
            tg = _far_targets(api, neut, max(1, len(exp_ids) // 4))
            j = 0
            for p in tg:
                grp = exp_ids[j:j + 2]
                if len(grp) < 2: break
                r = api.cmd("expand %s P%d" % (",".join(str(i) for i in grp), p))
                if r.startswith("ok"): j += 2
            exp_ids = exp_ids[j:]
        if exp_ids: api.cmd("expand " + ",".join(str(i) for i in exp_ids))
    fmax = 200 if (m.get("war") or api.wars) else 120
    if api.t < 1500: fmax = 0
    if front_ids:
        r = api.cmd("front %s max%d" % (",".join(str(i) for i in front_ids), fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    elif m.get("fmax") != fmax and any_front is not None:
        r = api.cmd("front %d max%d" % (any_front, fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    busy = set(inatk) | hold_ids
    if api.t >= 150 and api.enemy:
        try:
            _attacks(api, m, byprov, uby, busy)
        except Exception:
            api.count("atk_err")
    try:
        _sea_ops(api, m, byprov, uby, busy)
    except Exception:
        api.count("sea_err")
    try:
        _grab_empty(api, m, byprov, busy)
    except Exception:
        api.count("grab_err")
```
