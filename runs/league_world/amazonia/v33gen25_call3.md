Andea and Platina hold their land with one to three units a province, yet my war gate (overreach above 0.35) forbids any war. New gate: a target is allowed if the realm stays clearly below the breaking point (overreach 1) after swallowing it. That admits Andea and Platina now and Granada once a later age lets me administer more. Only a force sized to the target, taken from the nearest units, is massed; the rest keeps guarding Anahuac, and other pacts are renewed. Overwhelming assaults launch sooner. Above 0.82 overreach expansion stops; above 0.93 the war ends. Idle rubber, rare, steel, oil and coal are sold even at low prices, paying for refits, upgrades and development. Natalist and rural policies fill my thin land.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

DISC = ["roads", "crop_rotation", "iron_working", "horse_riding", "irrigation", "siege_engines", "galleys", "masonry",
        "pikes_crossbows", "trebuchet", "gunpowder", "matchlock", "rifling", "banking", "sailing", "steam_power",
        "railways", "navigation", "castles", "stirrup", "hillmen",
        "steel_guns", "machine_guns", "vaccination", "sanitation", "public_schooling",
        "fertiliser", "combustion", "heavy_artillery", "assault_rifles", "tanks", "field_engineering", "dragoons",
        "grenadiers", "anti_tank_guns", "mechanisation", "green_revolution",
        "antibiotics", "rocket_artillery", "heavy_armour", "flight", "jet_engines", "rocketry",
        "ballistic_missiles", "composite_armour", "satellites", "guided_weapons"]

# discoveries that carry the army and the economy forward: studied well before side branches
CRIT = set(["crop_rotation", "pikes_crossbows", "trebuchet", "gunpowder", "matchlock", "rifling", "steam_power",
            "steel_guns", "machine_guns", "heavy_artillery", "assault_rifles", "fertiliser", "mechanisation",
            "heavy_armour"])
# side branches: only when quick, or needed to open the next age
SIDE = set(["galleys", "masonry", "stirrup", "hillmen", "castles", "dragoons", "grenadiers", "ships_of_the_line",
            "field_engineering", "ironclads", "dreadnoughts", "submarines", "carriers", "contraception",
            "bombers", "flight", "anti_tank_guns"])

RES_ORDER = ["farming", "industry", "conscription", "staffwork", "medicine", "inf.protection", "art.weapons",
             "logistics", "discipline", "inf.weapons", "drill", "hvt.weapons", "hvt.protection", "arm.weapons",
             "mining", "drilling",
             "refining", "fieldworks", "art.protection", "grn.weapons", "art.mobility", "inf.mobility",
             "cav.mobility", "grn.protection", "cav.weapons", "atg.weapons"]

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
TMULT = [1.0, 1.0, 1.0, 1.4, 2.2, 3.2, 4.0]

MAXU = 20000
MAXDEP = 80
CORRIDOR_MAX = 6      # free provinces we are ready to cross to reach an enemy
CORRIDOR_WIDE = 6     # contacts with the war target we want before we stop opening more
OVER_HOT = 0.82       # overreach at which we stop taking free land
OVER_STOP = 0.93      # overreach at which a war is ended (at 1.0 the realm breaks)
OVER_PLAN = 0.88      # overreach we accept after swallowing a war target whole

def _ageidx(api):
    try: return AGES.index(api.age)
    except Exception: return 0

def _over(api):
    return (api.people or {}).get("over", 0) or 0

def _afford(api, cost):
    if not cost: return False
    st = api.stock
    for k, v in cost.items():
        if st.get(k, 0) < v: return False
    return True

def _dneed(api, m):
    if api.t < 48: return 0
    return min(80000, m.get("disc_need", 0) or 0)

def _idstr(ids):
    return ",".join(str(i) for i in ids)

def _pact_live(pa, t=None):
    if not pa or pa.get("broken_by"): return False
    en = pa.get("ends")
    if t is not None and en is not None and en <= t: return False
    return True

def _back(api, m, ids):
    # send units back to the line: to the war front while there is a war, else to the whole front
    if not ids: return
    war = m.get("war")
    if war and m.get("vs_ok"):
        r = api.cmd("front %s vs %s" % (_idstr(ids), war))
        if r.startswith("ok"):
            s = set(m.get("vs") or [])
            s.update(ids)
            m["vs"] = list(s)
            return
    api.cmd("front " + _idstr(ids))

def _discover(api, busy, m):
    tree = api.tree or {}
    for b in busy:
        if b in tree:
            m["disc_need"] = 0
            return True
    res = api.stock.get("res", 0)
    gross = (api.budget or {}).get("income", 0) or 0
    cands = []
    for d, tr in tree.items():
        if not tr or tr.get("status") != "open": continue
        if (tr.get("gate") or 0) > 0: continue
        h = tr.get("hours")
        try: h = float(h)
        except Exception: h = 1e6
        rank = DISC.index(d) if d in DISC else len(DISC)
        w = 0.3 if d in CRIT else (1.6 if d in SIDE else 1.0)
        cands.append((h * w * (1.0 + 0.008 * rank), d, tr))
    if not cands:
        m["disc_need"] = 0
        return False
    cands.sort(key=lambda c: c[0])
    need = None
    for _, d, tr in cands[:4]:
        rn = tr.get("res_now")
        if rn is None:
            rn = (tr.get("cost") or {}).get("res", 0)
        if res - rn < 40:
            if need is None or rn < need: need = rn
            if d in CRIT and rn - res < 15 * gross:
                need = rn
                api.count("disc_save_crit")
                break
            continue
        r = api.cmd("research " + d)
        if r.startswith("ok"):
            busy.add(d)
            m["disc_need"] = 0
            api.count("disc_started")
            return True
    if need is not None:
        api.count("disc_wait_res")
        m["disc_need"] = need
    return True

def _research(api, m):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    want = _discover(api, busy, m)
    if len(busy) >= 2: return
    if m.get("refit_due"): return
    tl_all = api.tech or {}
    nup = sum(1 for b in busy if b in tl_all)
    if nup >= 1: return
    early = _ageidx(api) <= 1
    floor = 260 if early else 700
    if want and api.stock.get("res", 0) < floor + _dneed(api, m): return
    lines = list(RES_ORDER) + sorted(k for k in tl_all.keys() if k not in RES_ORDER)
    for line in lines:
        tl = tl_all.get(line)
        if not tl or line in busy or tl.get("status") != "open": continue
        c = tl.get("cost")
        if c and _afford(api, c) and api.stock.get("res", 0) - c.get("res", 0) > (100 if early else 200) + _dneed(api, m):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                busy.add(line)
                return

def _market(api, m):
    if api.t % 24 != 18 or not api.met: return
    mk = api.market or {}
    ai = _ageidx(api)
    # goods that lie unused are money, even at the floor price
    if ai <= 1:
        plan = (("rare", 400, 1.2), ("steel", 1500, 1.2), ("oil", 300, 1.2), ("coal", 700, 1.2), ("rubber", 400, 1.2))
    elif ai == 2:
        plan = (("rare", 800, 1.2), ("steel", 2500, 1.2), ("oil", 1000, 1.2), ("coal", 1500, 1.2), ("rubber", 800, 1.2))
    else:
        plan = (("coal", 5000, 1.3), ("rubber", 2500, 1.3))
    for g, keep, low in plan:
        have = api.stock.get(g, 0)
        if have < keep + 20: continue
        d = mk.get(g) or {}
        if (d.get("sell_price", 0) or 0) < low: continue
        n = int(min(1500, have - keep))
        if n < 10: continue
        r = api.cmd("sell %s %d" % (g, n))
        if r.startswith("ok"): api.count("sell_" + g)
    res = api.stock.get("res", 0)
    dn = _dneed(api, m)
    # steel holds up infrastructure, refits and guns: buy it early when short
    if api.stock.get("steel", 0) < 400 and res > 2500 + dn and ai >= 1:
        st = (mk.get("steel") or {}).get("stock", 0) or 0
        n = int(min(st * 0.6, 300, (res - dn) / 60.0))
        if n >= 10:
            r = api.cmd("buy steel %d" % n)
            if r.startswith("ok"):
                api.count("buy_steel_short")
                res = api.stock.get("res", 0)
    if res < 20000 + dn: return
    rich = res > 100000 + dn
    if ai <= 2 and not rich: return
    wants = (("steel", 12000 if rich else 3000), ("rare", 4000 if rich else 500), ("coal", 4000),
             ("oil", 6000 if rich else 1500), ("rubber", 600))
    if ai <= 2: wants = (("steel", 1200), ("coal", 600))
    for g, lim in wants:
        if api.stock.get(g, 0) >= lim: continue
        d = mk.get(g) or {}
        st = d.get("stock", 0) or 0
        if st < 20: continue
        n = int(min(st * (0.9 if rich else 0.6), lim, res / 40.0))
        if n < 10: continue
        r = api.cmd("buy %s %d" % (g, n))
        if r.startswith("ok"):
            api.count("buy_" + g)

def _can_build(api, typ, reserve, mpres):
    c = api.unit_costs.get(typ)
    if not c: return False
    st = api.stock
    if st.get("res", 0) - c.get("res", 0) < reserve: return False
    if api.mp < c.get("mp", 0) + mpres: return False
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < (c.get(k, 0) or 0): return False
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
    pe = api.people or {}
    near_full = (pe.get("load", 0) or 0) >= 0.97 * (pe.get("admin", 0) or 1e9)
    if worst is None and (pe.get("over", 0) or 0) <= 0 and not near_full: return
    cost = api.depot_cost or 150
    if isinstance(cost, dict): cost = cost.get("res", 150)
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
    if m.get("refit_due"): return
    early = _ageidx(api) <= 1
    res = api.stock.get("res", 0)
    dn = _dneed(api, m)
    if res < (230 if early else 450) + dn: return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = min(80, 6 + int(max(0, res - dn) // 400))
    if len(works) >= maxw: return
    busyp = set(w[1] for w in works)
    border = api.border or {}
    atwar = bool(api.wars)
    n = len(works)
    listed = set()
    coal = api.stock.get("coal", 0)
    devok = api.t - m.get("nocoal_t", -9999) >= 48
    rsv = (120 if early else 350) + dn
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
                and (pr.get("dev_hands") is None or (p.get("dev", 0) or 0) + 1 <= pr.get("dev_hands") + 0.5) \
                and coal >= (dc.get("coal", 0) if isinstance(dc, dict) else 0) + 10:
            if _cost_ok(api, p.get("dev_cost"), rsv):
                r = api.cmd("develop P%d" % pid)
                if r.startswith("ok"):
                    api.count("develop"); n += 1; busyp.add(pid)
                    coal = api.stock.get("coal", 0)
                    continue
                elif "coal" in r:
                    m["nocoal_t"] = api.t; devok = False
                elif "need" in r:
                    return
        if (p.get("infra", 0) or 0) < 3:
            if _cost_ok(api, p.get("infra_cost"), rsv):
                r = api.cmd("build P%d" % pid)
                if r.startswith("ok"):
                    api.count("build"); n += 1; busyp.add(pid)
                elif "res" in r and "need" in r:
                    return
    if n >= maxw or res < (900 if early else 1500) + dn or api.stock.get("steel", 0) < 40: return
    cands = []
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or i in listed or i in busyp: continue
        if not pr.get("supplied") or pr.get("harsh"): continue
        if atwar and i in border: continue
        # upkeep of streets on poor land eats what the land gives
        if early and (pr.get("yield_now") or pr.get("y", 0) or 0) < 1.5 and not pr.get("city"): continue
        cands.append(((pr.get("y", 0) or 0) + (3 if pr.get("city") else 0), i))
    cands.sort(key=lambda c: -c[0])
    for _, i in cands[:16]:
        if n >= maxw or api.stock.get("steel", 0) < 30: break
        if api.stock.get("res", 0) < rsv + 100: break
        r = api.cmd("build P%d" % i)
        if r.startswith("ok"):
            api.count("build_new"); n += 1
        else:
            break

def _roads(api, m):
    if api.t < 200 or api.t % 48 != 42: return
    known = set(api.known or [])
    if "roads" not in known: return
    if api.stock.get("res", 0) < (1300 if _ageidx(api) <= 1 else 2500) + _dneed(api, m): return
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
    known = set(api.known or [])
    want = [("health", "public")]
    # thin land: more births first, women at work once there are schools
    if "public_schooling" in known: want.append(("family", "equality"))
    else: want.append(("family", "natalist"))
    if "sanitation" in known: want.append(("settle", "urban"))
    else: want.append(("settle", "rural"))
    nu = max(1, len(api.units))
    if api.mp < 5000 + 5 * nu or m.get("war"):
        want.append(("service", "standard"))
    elif not api.wars and api.mp > 60000 + 30 * nu and api.t > 3000:
        want.append(("service", "light"))
    rest = len(pe.get("restless") or [])
    if pol.get("rule") != "autonomy" and (_ageidx(api) >= 2 or rest >= 12):
        want.append(("rule", "autonomy"))
    for area, ch in want:
        if pol.get(area) == ch: continue
        if ch not in (cc.get(area) or []): continue
        r = api.cmd("policy %s %s" % (area, ch))
        if r.startswith("ok"): api.count("policy_" + area + "_" + ch)

def _target(api, expanding):
    nb = len(api.border or {})
    base = 220 * nb + 150
    if expanding: base += 400
    if api.t > 6000:
        bank = api.stock.get("res", 0)
        extra = min(bank / 300.0, api.mp / 30.0, 6000)
        base += int(extra)
    return max(60, min(MAXU, base))

def _recruit(api, m, neut):
    t = api.t
    if m.get("dep_save"): return
    can = set(api.can_raise or [])
    dn = _dneed(api, m)
    gm = m.get("gmil", 0) or 0
    if gm > 0 and "mil" in can and len(api.units) < MAXU + 3000:
        c = api.unit_costs.get("mil") or {}
        cr = max(1.0, float(c.get("res", 4) or 4))
        cm = max(1.0, float(c.get("mp", 5) or 5))
        n = int(min(gm, 500, (api.stock.get("res", 0) - 100 - dn) / cr, (api.mp - 50) / cm))
        k = 0
        if n >= 1:
            r = api.cmd("recruit mil %d" % n)
            if r.startswith("ok"): k = n
        m["gmil"] = gm - k
        if k: api.count("rec_garrison_mil", k)
    if m.get("refit_due"): return
    b = api.budget or {}
    gross = b.get("income", 0) or 0
    uu = b.get("upkeep_units", 0) or 0
    net = b.get("net", api.income) or 0
    nu = len(api.units)
    border = api.border or {}
    floor = 20 + 6 * len(border)
    war = bool(api.wars or m.get("war"))
    expanding = (api.neutral_border or len(neut) > 0) and t < 20000 and not m.get("hot")
    tgt = _target(api, expanding)
    if war: tgt = min(MAXU, int(tgt * 1.3))
    tgt = min(MAXU + 1500, tgt + (m.get("ngar", 0) or 0))
    if nu >= tgt and nu >= floor:
        api.count("rec_target_block"); return
    bank = api.stock.get("res", 0)
    share = 0.36 if expanding else 0.26
    if war: share += 0.14
    if dn > 0: share -= 0.10
    if bank > 100000 + dn: share = 0.60
    if bank > 500000 + dn: share = 0.90
    if nu >= floor:
        if t > 48 and net <= max(2, 0.08 * gross) and bank < 50000: api.count("rec_net_block"); return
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
    reserve = 30 + (100 if t > 200 else 0) + dn
    mpres = 20 + 0.05 * nu
    built = 0
    cap = 12
    if bank > 20000: cap = 40
    if bank > 200000: cap = 80
    steel = api.stock.get("steel", 0)
    reccap = 12 if t < 300 else 16
    est = uu
    # a rich treasury buys the strongest machines first
    elite = [x for x in ("hvt", "arm", "rkt", "mec") if x in can] if bank > 40000 + dn else []
    while built < cap:
        if nu + built >= floor and (est > share * gross or nu + built >= tgt): break
        rc = m.get("rc", 0)
        typ = None
        if nrec < reccap and (api.unexplored or nrec < 6):
            typ = "rec"
        elif elite and rc % 5 != 4:
            pick = elite[(rc % 5) % len(elite)]
            for x in [pick] + elite:
                if api.stock.get("steel", 0) > 300 and _can_build(api, x, reserve, mpres):
                    typ = x; break
        if typ is None:
            if expanding and not m.get("war"):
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
        if typ in ("hvt", "arm", "mec", "rkt"): api.count("rec_elite")

def _ships(api, m):
    t = api.t
    if t % 24 != 0: return
    if "shp" not in set(api.can_raise or []): return
    if t - m.get("shp_t", -9999) < 72: return
    st = (api.budget or {}).get("sea_trade") or {}
    try: ports = int(st.get("ports", 0) or 0)
    except Exception: ports = 0
    coast = []
    for c in (api.cities or []):
        pr = api.provs.get(c) or {}
        if pr.get("coast") and pr.get("supplied"): coast.append(c)
    if not coast: return
    want = min(150, max(3, ports // 2 + 1))
    have = sum(1 for u in api.units if u["type"] == "shp")
    if have >= want: return
    if api.stock.get("res", 0) < 800 + _dneed(api, m) // 2: return
    k = 0
    while have + k < want and k < 8:
        if not _can_build(api, "shp", 300 + _dneed(api, m) // 2, 50): break
        c = coast[k % len(coast)]
        r = api.cmd("recruit shp 1 P%d" % c)
        if not r.startswith("ok"): break
        k += 1
    if k:
        m["shp_t"] = t
        api.count("rec_shp", k)

def _garrison(api, m, inatk, byprov):
    if api.t % 12 != 6 or api.t < 200: return
    cap = api.capital
    need = 0
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or i == cap: continue
        ig = pr.get("integ")
        un = pr.get("unrest") or 0
        if (ig is not None and ig < 0.9) or un > 0.12:
            gn = pr.get("garrison_need") or 1
            try: gn = int(gn)
            except Exception: gn = 1
            need += max(1, min(20, gn))
    G = min(9000, need)
    have = 0
    for u in api.units:
        if u.get("garrison"): have += 1
    m["ngar"] = have
    if have >= G:
        m["gmil"] = 0
        return
    api.count("garrison_short_days")
    border = api.border or {}
    left = {}
    vs = set(m.get("vs") or [])
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison"): continue
        if u["id"] in inatk: continue
        if u["type"] not in ("mil", "inf", "cav", "mtn", "mot"): continue
        if u["id"] in vs: continue
        if not u.get("front") or u.get("expand") or u.get("fighting"): continue
        if u["state"] in ("assault", "moving", "preparing", "refitting", "routing", "shaken"): continue
        inb = u["prov"] in border
        if inb and u["type"] != "mil": continue
        pri = (1 if inb else 0, 0 if u["type"] == "mil" else (1 if u["type"] == "cav" else 2), u.get("xp", 0) or 0,
               -(u.get("str", 0) or 0))
        cands.append((pri, u["id"], u["prov"] if inb else None))
    cands.sort(key=lambda c: (c[0], c[1]))
    want = min(G - have, 1500)
    ids = []
    for _, i, p in cands:
        if len(ids) >= want: break
        if p is not None:
            # militia may leave a border province that stays well manned
            if p not in left: left[p] = len(byprov.get(p, [])) - 10
            if left[p] <= 0: continue
            left[p] -= 1
        ids.append(i)
    if ids:
        r = api.cmd("garrison " + _idstr(ids))
        if r.startswith("ok"): api.count("garrisoned", len(ids))
    m["gmil"] = max(0, (G - have) - len(ids))

def _trim(api, m, inatk, neut):
    if api.t % 24 != 18 or api.t < 2000: return
    nu = len(api.units)
    # late: starving foot and horse in the rear make room for machines
    if nu > 0.9 * MAXU and "hvt" in (api.can_raise or []) and api.stock.get("steel", 0) > 1500 \
            and api.stock.get("res", 0) > 100000:
        border = api.border or {}
        weak = []
        for u in api.units:
            if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison") or u.get("fighting"): continue
            if u["type"] not in ("mil", "cav", "inf") or u["id"] in inatk or u["prov"] in border: continue
            if u["state"] in ("assault", "moving", "preparing", "refitting"): continue
            if u.get("rdy", 0) > 25: continue
            weak.append(((0 if u["type"] == "mil" else (1 if u["type"] == "cav" else 2), u["str"]), u["id"]))
        weak.sort()
        ids = [i for _, i in weak[:150]]
        if ids:
            r = api.cmd("disband " + _idstr(ids))
            if r.startswith("ok"): api.count("swapped_out", len(ids))
        return
    if api.wars or m.get("war"): return
    expanding = bool(api.neutral_border or neut) and api.t < 20000
    tgt = _target(api, expanding) + (m.get("ngar", 0) or 0)
    b = api.budget or {}
    net = b.get("net", api.income) or 0
    bank = api.stock.get("res", 0)
    if net < 0 and bank < 20000:
        excess = min(300, max(nu - tgt, int(nu * 0.03)))
        api.count("trim_broke")
    else:
        if nu <= 1.5 * tgt: return
        excess = min(300, nu - int(1.2 * tgt))
    if excess <= 0: return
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
        r = api.cmd("disband " + _idstr(ids))
        if r.startswith("ok"): api.count("disbanded", len(ids))

FIGHTERS = ("art", "grn", "inf", "cav", "mtn", "arm", "mec", "atg", "rkt", "hvt", "mot")

def _refit(api, m, inatk):
    # returns the ids sent to refit this tick; m["refit_due"] keeps other spending back while a war waits for arms
    war = m.get("war")
    old = 0
    pick = []
    for u in api.units:
        if not u.get("old") or u.get("dom", 0) != 0: continue
        if u["type"] in FIGHTERS: old += 1
        elif not (u["type"] == "mil"): continue
        if u.get("fighting") or u["id"] in inatk or u.get("at_sea") or u["path"]: continue
        if u["state"] in ("routing", "shaken", "refitting", "moving", "assault", "preparing"): continue
        pick.append((1 if u["type"] == "mil" else 0, u["id"], u["type"]))
    poor = api.stock.get("res", 0) < 3000
    m["refit_due"] = bool(war and old >= 15 and poor and _ageidx(api) <= 1)
    if not pick: return set()
    if api.t % 12 != 0 and api.stock.get("res", 0) < 20000: return set()
    if m["refit_due"]:
        left = api.stock.get("res", 0) - 40.0
    else:
        left = api.stock.get("res", 0) - _dneed(api, m) - 200.0
    if left < 20: return set()
    lim = min(2000, 150 + int(left // 2000))
    stock = dict(api.stock)
    costs = api.refit_cost or {}
    pick.sort()
    ids = []
    for _, i, ty in pick:
        if len(ids) >= lim: break
        c = costs.get(ty)
        if not isinstance(c, dict): c = {"res": 4}
        rc = float(c.get("res", 0) or 0)
        if left - rc < 0: break
        short = False
        for k in ("steel", "oil", "rare"):
            if (c.get(k, 0) or 0) > stock.get(k, 0): short = True
        if short: continue
        left -= rc
        for k in ("steel", "oil", "rare"):
            stock[k] = stock.get(k, 0) - (c.get(k, 0) or 0)
        ids.append(i)
    # leave out what the engine would refuse for its place
    ok = set(u["id"] for u in api.units if (api.provs.get(u["prov"]) or {}).get("owner") == "me"
             and (api.provs.get(u["prov"]) or {}).get("supplied"))
    ids = [i for i in ids if i in ok]
    if ids:
        r = api.cmd("refit " + _idstr(ids))
        if r.startswith("ok"):
            api.count("refit_ok")
            return set(ids)
    return set()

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
            # the open market pays several res a unit: goods are not given away below that in the early ages
            fair = 1.0 if _ageidx(api) > 2 else 8.0
            if ok and val_get >= val_give * 0.4 * fair: api.cmd("accept %s" % o["id"])
            else: api.cmd("reject %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])
    if t % 24 == 6:
        outp = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "pact")
        for f in met:
            if f == war or f in outp: continue
            pa = pacts.get(f)
            if _pact_live(pa, t) and pa.get("kind") != "truce":
                en = pa.get("ends")
                if en is None or en - t > 90: continue
            api.cmd("offer %s pact" % f)
    if t % 48 == 30 and met:
        outt = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
        res = api.stock.get("res", 0)
        big = res > 100000
        for f in met:
            if f in outt or f == war: continue
            # plenty of coal and little steel: swap one for the other
            if api.stock.get("coal", 0) > 3000 and api.stock.get("steel", 0) < 500 and not big:
                api.cmd("offer %s trade 400 coal for 100 steel" % f)
                continue
            if _ageidx(api) >= 3 and res > 8000 + _dneed(api, m):
                pay = 600
                if res > 50000: pay = 3000
                if res > 300000: pay = 15000
                if res > 1000000: pay = 40000
                if big:
                    lims = (("steel", 8000), ("rare", 3000), ("coal", 3000), ("oil", 3000))
                else:
                    lims = (("coal", 3000), ("steel", 800), ("oil", 800), ("rare", 800))
                for k, lm in lims:
                    if api.stock.get(k, 0) < lm:
                        amt = 100 if not big else 250
                        api.cmd("offer %s trade %d res for %d %s" % (f, pay, amt, k))
                        break
    gr = m.setdefault("greeted", [])
    for f in met:
        if f not in gr:
            gr.append(f)
            api.cmd("say %s Amazonia greets you and is open to fair trade." % f)

def _adjacency(api):
    own = api.owner_name or {}
    border = api.border or {}
    adj = {}
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            f = own.get(n)
            if f and (api.provs.get(n) or {}).get("owner") == "enemy":
                adj[f] = adj.get(f, 0) + 1
    sea = {}
    if api.transport_speed:
        for p in (api.overseas or {}):
            f = own.get(p)
            if f and (api.provs.get(p) or {}).get("owner") == "enemy":
                sea[f] = sea.get(f, 0) + 1
    return adj, sea

def _through_free(api):
    # walk outwards from our land over free provinces; who do we meet, how far, and by which way
    provs = api.provs
    own = api.owner_name or {}
    dist = {}; prev = {}; queue = []
    for i, pr in provs.items():
        if pr.get("owner") == "me" and pr.get("supplied"):
            dist[i] = 0; queue.append(i)
    reach = {}
    k = 0
    while k < len(queue):
        p = queue[k]; k += 1
        d = dist[p]
        for n in provs[p].get("nbrs", []):
            pr = provs.get(n)
            if not pr: continue
            ow = pr.get("owner")
            if ow == "enemy":
                f = own.get(n)
                if f and d > 0: reach.setdefault(f, []).append((d, p))
            elif ow == "neutral" and n not in dist and d < CORRIDOR_MAX:
                dist[n] = d + 1; prev[n] = p; queue.append(n)
    return reach, prev, dist

def _begin_war(api, m, f):
    t = api.t
    pa = (api.pacts or {}).get(f)
    if _pact_live(pa, t):
        en = pa.get("ends")
        # a pact about to end is simply not renewed; one with long to run has to be ended openly
        if en is None or en - t > 300:
            api.cmd("break %s" % f)
    m["war"] = f; m["war_t"] = t; m["war_chk"] = t; m["war_prog"] = 0
    m["war_land"] = (api.people or {}).get("provinces", 0) or 0
    m["vs"] = []; m["vs_ok"] = False; m["mass_t"] = -9999
    api.count("war_started")

def _end_war(api, m):
    m["war"] = None; m["war_end"] = api.t; m["vs_ok"] = False

def _war(api, m, byprov):
    t = api.t
    if t < 1500 or t % 24 != 0: return
    own = api.owner_name or {}
    border = api.border or {}
    adj, sea = _adjacency(api)
    reach, _, _ = _through_free(api)
    war = m.get("war")
    pe = api.people or {}
    nprov = pe.get("provinces", 0) or 0
    over = pe.get("over", 0) or 0
    if war:
        if adj.get(war, 0) + sea.get(war, 0) == 0 and war not in reach:
            api.count("war_won_or_ended")
            _end_war(api, m); return
        left_land = ((api.powers or {}).get(war) or {}).get("land", 0) or 0
        if over > OVER_STOP and left_land > 4:
            # a realm twice too large breaks up: stop before that
            api.count("war_ended_over")
            _end_war(api, m)
            api.cmd("offer %s pact" % war)
            return
        pa = (api.pacts or {}).get(war)
        if _pact_live(pa, t):
            # the clock of the war runs only once the pact is over
            m["war_chk"] = t; m["war_land"] = nprov
            return
        patience = 900 if adj.get(war, 0) > 0 else 700
        if t - m.get("war_chk", t) >= patience:
            if m.get("war_prog", 0) == 0 and nprov <= m.get("war_land", 0):
                api.count("war_stalled" if adj.get(war, 0) > 0 else "war_stalled_far")
                _end_war(api, m)
                m.setdefault("stalled", {})[war] = t
                api.cmd("offer %s pact" % war)
                return
            m["war_chk"] = t; m["war_prog"] = 0; m["war_land"] = nprov
        return
    if t - m.get("war_end", -9999) < 48: return
    if _ageidx(api) >= 2 and api.stock.get("res", 0) < 1000: return
    if len(pe.get("restless") or []) > max(8, 0.12 * nprov):
        api.count("war_wait_restless"); return
    b = api.budget or {}
    if (b.get("net", api.income) or 0) < 0 and api.stock.get("res", 0) < 3000:
        api.count("war_wait_net"); return
    es = {}
    for p, e in api.enemy.items():
        f = own.get(p)
        if f: es[f] = es.get(f, 0) + (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
    brd = []; total = 0.0
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] in ("rec", "mil") or u.get("garrison"): continue
        total += u["str"]
        if u["prov"] in border: brd.append(u.get("rdy", 0))
    if total < 12000:
        api.count("war_wait_army"); return
    if brd and sum(brd) / len(brd) < 40:
        api.count("war_wait_rdy"); return
    mine = total * 0.8
    load = float(pe.get("load", 0) or 0)
    admin = float(pe.get("admin", 0) or 0)
    stalled = m.get("stalled") or {}
    best = None
    toolarge = False
    for f in set(list(adj.keys()) + list(sea.keys()) + list(reach.keys())):
        a = adj.get(f, 0); s = sea.get(f, 0)
        far = min(d for d, _ in reach[f]) if f in reach else 99
        if t - stalled.get(f, -99999) < 3000: continue
        pw = (api.powers or {}).get(f) or {}
        land = pw.get("land", 0) or 0
        # their whole land must fit into what we can rule without breaking
        if admin > 0 and (load + 1.1 * land) / admin - 1.0 > OVER_PLAN:
            toolarge = True; continue
        # what we have not seen is not nothing: count some men for every province they hold
        e = max(es.get(f, 0), 250.0 * land)
        mult = _tm_for(api, f)
        byland = a > 0 or far <= CORRIDOR_MAX
        if not byland and mult < 2.0: continue
        if mine * mult < 1.5 * (e + 1): continue
        sc = (land + 5 * a + 2 * s) / (e + 1000.0) * mult
        # armies of a faction seen only across water are mostly unknown: do not mistake that for weakness
        if not byland: sc *= 0.3
        elif a == 0: sc *= 1.0 - 0.08 * far
        if best is None or sc > best[0]: best = (sc, f)
    if not best:
        api.count("war_too_large" if toolarge else "war_no_target"); return
    _begin_war(api, m, best[1])

def _corridor(api, m, busy, uby):
    # open ways over free land to the war target, one province after another
    ops = m.setdefault("cor", {})
    t = api.t
    provs = api.provs
    war = m.get("war")
    for tg, o in list(ops.items()):
        pr = provs.get(int(tg)) or {}
        ids = [i for i in o["ids"] if i in uby]
        won = pr.get("owner") == "me"
        done = won or not war or len(ids) < 2 or t - o["t"] > 264 or pr.get("owner") == "enemy"
        if not done and sum(uby[i]["str"] for i in ids) / float(len(ids)) < 45: done = True
        if done:
            api.count("corridor_won" if won else "corridor_failed")
            _back(api, m, ids)
            del ops[tg]
            continue
        busy.update(ids)
    if not war or t % 12 != 0 or len(ops) >= 6: return
    adj, _ = _adjacency(api)
    if adj.get(war, 0) >= CORRIDOR_WIDE: return
    reach, prev, dist = _through_free(api)
    ends = sorted(set(reach.get(war) or []))
    if not ends: return
    steps = []
    for d, p in ends[:12]:
        while dist.get(p, 0) > 1: p = prev[p]
        if p not in steps and str(p) not in ops: steps.append(p)
    if not steps: return
    pool = []
    for u in api.units:
        if u["type"] not in ("inf", "cav", "mtn", "art", "mot") or u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u["id"] in busy or u.get("garrison") or u.get("fighting") or u["path"]: continue
        if u["str"] < 70 or u.get("rdy", 0) < 45: continue
        if u["state"] in ("routing", "shaken", "refitting", "assault", "preparing", "moving"): continue
        if (provs.get(u["prov"]) or {}).get("owner") != "me": continue
        pool.append(u)
    for p in steps:
        if len(ops) >= 6: break
        pr = provs.get(p) or {}
        loc = float(pr.get("locals", 2) or 0)
        if loc < 10: loc *= 100.0
        e = api.enemy.get(p)
        if e: loc += (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
        _, _, ed = _eff_def(pr, loc, 0.0)
        n = max(8, min(50, int(3.0 * ed / 65.0) + 2))
        av = [u for u in pool if u["id"] not in busy]
        if len(av) < n: break
        sx = pr.get("x", 0) or 0; sy = pr.get("y0", 0) or 0
        av.sort(key=lambda u: ((provs[u["prov"]].get("x", 0) or 0) - sx) ** 2 +
                ((provs[u["prov"]].get("y0", 0) or 0) - sy) ** 2)
        ids = [u["id"] for u in av[:n]]
        r = api.cmd("move %s P%d" % (_idstr(ids), p))
        if r.startswith("ok"):
            ops[str(p)] = {"ids": ids, "t": t}
            busy.update(ids)
            api.count("corridor_sent")
        else:
            api.count("corridor_refused")

def _rescue(api, m, busy):
    # spent units without supply on foreign soil walk home before they melt away
    t = api.t
    if t % 12 != 0: return
    log = m.setdefault("resc", {})
    for k in list(log.keys()):
        if t - log[k] > 240: del log[k]
    provs = api.provs
    lost = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u["id"] in busy or u["type"] == "rec": continue
        pr = provs.get(u["prov"]) or {}
        if pr.get("owner") == "me" and pr.get("supplied"): continue
        if u.get("rdy", 0) > 20 or u.get("fighting") or str(u["id"]) in log: continue
        lost.setdefault(u["prov"], []).append(u["id"])
    if not lost: return
    homes = [(i, pr.get("x", 0) or 0, pr.get("y0", 0) or 0) for i, pr in provs.items()
             if pr.get("owner") == "me" and pr.get("supplied") and not pr.get("harsh")]
    if not homes: return
    for p, ids in lost.items():
        pr = provs.get(p) or {}
        x = pr.get("x", 0) or 0; y = pr.get("y0", 0) or 0
        homes.sort(key=lambda h: (h[1] - x) ** 2 + (h[2] - y) ** 2)
        for h in homes[:3]:
            r = api.cmd("move %s P%d" % (_idstr(ids), h[0]))
            if r.startswith("ok"):
                api.count("rescued", len(ids))
                busy.update(ids)
                break
        for i in ids: log[str(i)] = t

def _mass(api, m, busy):
    # bring a force fit for the war target to its border, the nearest units first; the others guard the pact borders
    t = api.t
    war = m.get("war")
    if not war:
        vs = m.get("vs") or []
        if vs:
            s = set(vs)
            ids = [u["id"] for u in api.units if u["id"] in s and u["id"] not in busy and not u.get("garrison")]
            if ids: api.cmd("front " + _idstr(ids))
            m["vs"] = []
        return
    if t - m.get("mass_t", -9999) < 12: return
    adj, _ = _adjacency(api)
    if adj.get(war, 0) < 1:
        m["vs_ok"] = False
        return
    m["mass_t"] = t
    own = api.owner_name or {}
    sx = 0.0; sy = 0.0; k = 0
    for p, f in own.items():
        if f != war: continue
        pr = api.provs.get(p)
        if not pr: continue
        sx += pr.get("x", 0) or 0; sy += pr.get("y0", 0) or 0; k += 1
    if k: sx /= k; sy /= k
    seen = 0.0
    for p, e in api.enemy.items():
        if own.get(p) == war: seen += (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
    land = ((api.powers or {}).get(war) or {}).get("land", 0) or k
    fighters = 0
    vs = set(m.get("vs") or [])
    alive = set()
    cands = []
    for u in api.units:
        i = u["id"]
        if u["type"] in FIGHTERS and u.get("dom", 0) == 0 and not u.get("garrison"): fighters += 1
        if i in vs: alive.add(i); continue
        if u["type"] not in FIGHTERS or u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("garrison") or i in busy or u.get("fighting"): continue
        if u["state"] in ("refitting", "routing", "shaken", "assault", "preparing"): continue
        pr = api.provs.get(u["prov"]) or {}
        d = ((pr.get("x", 0) or 0) - sx) ** 2 + ((pr.get("y0", 0) or 0) - sy) ** 2
        cands.append((d, i))
    want = max(220, int(12 * land + 4.0 * seen / 100.0))
    want = min(want, int(0.85 * fighters))
    more = want - len(alive)
    if more > 0 and cands:
        cands.sort()
        ids = [i for _, i in cands[:more]]
        r = api.cmd("front %s vs %s" % (_idstr(ids), war))
        if r.startswith("ok"):
            m["vs_ok"] = True
            alive.update(ids)
            api.count("massed", len(ids))
        else:
            api.count("mass_refused")
    m["vs"] = list(alive)

def _grab_empty(api, m, byprov, busy):
    war = m.get("war")
    if not war or _pact_live((api.pacts or {}).get(war), api.t): return
    own = api.owner_name or {}
    border = api.border or {}
    sent = 0
    seen = set()
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            if n in seen or own.get(n) != war or n in api.enemy: continue
            if (api.provs.get(n) or {}).get("owner") == "me": continue
            here = [u for u in byprov.get(p, []) if u["id"] not in busy and u.get("dom", 0) == 0
                    and not u.get("garrison")
                    and u["type"] not in ("rec", "mil") and u["str"] >= 60 and not u["path"]
                    and u.get("rdy", 0) >= 35
                    and u["state"] not in ("routing", "shaken", "refitting")]
            if len(here) < 6: continue
            seen.add(n)
            here.sort(key=lambda u: -u["str"])
            ids = [u["id"] for u in here[:4]]
            r = api.cmd("move %s P%d" % (_idstr(ids), n))
            if r.startswith("ok"):
                busy.update(ids); sent += 1
                api.count("grab_empty")
            if sent >= 16: return

def _strikes(api, m):
    if not api.missiles: return
    st = api.stock
    dn = _dneed(api, m)
    n = int(min(20, (st.get("res", 0) - 10000 - dn) / 260.0, (st.get("oil", 0) - 200) / 40.0,
                (st.get("rare", 0) - 20) / 12.0))
    if n < 1: return
    own = api.owner_name or {}
    pacts = api.pacts or {}
    war = m.get("war")
    atks = m.get("atk", {})
    seaops = m.get("sea", {})
    cands = []
    for p, e in api.enemy.items():
        ow = own.get(p)
        if not ow or ow == api.me or _pact_live(pacts.get(ow), api.t): continue
        a = str(p) in atks or str(p) in seaops
        if not a and ow != war: continue
        pr = api.provs.get(p) or {}
        s = e.get("str", 0) or 0
        if s < (200 if a else 600): continue
        if not a:
            near = False
            for q in pr.get("nbrs", []):
                if api.provs.get(q, {}).get("owner") == "me": near = True; break
            if not near: continue
        v = s * (0.5 ** (pr.get("fort", 0) or 0)) * (3.0 if a else 1.0)
        cands.append((v, p))
    cands.sort(key=lambda c: -c[0])
    for v, p in cands[:n]:
        r = api.cmd("strike P%d" % p)
        if r.startswith("ok"): api.count("strike")
        else:
            api.count("strike_refused")
            break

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

def _war_cap(api, war):
    if not war: return None
    own = api.owner_name or {}
    for c in (api.enemy_capitals or {}).values():
        if own.get(c) == war: return api.provs.get(c)
    return None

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
        done = took or len(ids) < 3 or _pact_live(pacts.get(own.get(tgi)), t)
        if a.get("launch") is not None:
            el = t - a["launch"]
            if el > 96: done = True
            elif el >= 18:
                avs = sum(uby[i]["str"] for i in ids) / max(1, len(ids))
                if avs < 35: done = True
        elif t - a["start"] > 120: done = True
        if done:
            _back(api, m, ids)
            del atks[tg]; continue
        busy.update(ids)
        if a.get("launch") is None:
            pool = [uby[i] for i in ids]
            n = float(len(pool))
            avgb = sum(u.get("bonus", 0) for u in pool) / n
            avgr = sum(u.get("rdy", 0) for u in pool) / n
            ratio = None
            e = api.enemy.get(tgi)
            if e and pr:
                art = sum(1 for u in pool if u["type"] in ("art", "rkt")) / n
                d = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
                _, fort, ed = _eff_def(pr, d, art)
                a_str = sum(u["str"] * (0.4 + 0.6 * u["rdy"] / 100.0) for u in pool)
                a_str *= (1 + avgb / 100.0) * _tm_for(api, own.get(tgi))
                ratio = a_str / (ed + 1.0)
            ready = (avgb >= 45 and avgr >= 55) or (t - a["start"] >= 90 and avgr >= 45 and avgb >= 30)
            # a handful of defenders under a crushing force: no need for the full plan
            if not ready and avgb >= 15 and avgr >= 50 and ratio is not None and ratio >= 4.0:
                ready = True; api.count("assault_quick")
            if not ready: continue
            if ratio is None or ratio >= 1.7:
                api.cmd("move %s P%d" % (_idstr(ids), tgi))
                a["launch"] = t
                api.count("assault_launched")
            else:
                api.count("assault_called_off")
                _back(api, m, ids)
                del atks[tg]
    maxa = min(40, 4 + len(api.units) // 150)
    if len(atks) >= maxa: return
    mdl = api.model or {}
    cands = []
    caps = set(api.enemy_capitals.values()) if api.enemy_capitals else set()
    war = m.get("war")
    wc = _war_cap(api, war)
    for p, e in api.enemy.items():
        pr = provs.get(p)
        if not pr or str(p) in atks or pr.get("owner") == "me": continue
        ow = own.get(p)
        if ow is None or _pact_live(pacts.get(ow), t): continue
        # one war at a time: others are struck only if they are already fighting us
        if war and ow != war and ow not in (api.wars or []): continue
        if ow != war and m.get("hot"): continue
        fort = pr.get("fort", 0) or 0
        adj = [n for n in pr.get("nbrs", []) if provs.get(n, {}).get("owner") == "me"]
        if not adj: continue
        pool = []; dirs = 0; elev_pen = 0
        for n in adj:
            here = byprov.get(n, [])
            us = [u for u in here if u["id"] not in busy and u["type"] not in ("rec", "mil")
                  and u.get("dom", 0) == 0 and not u.get("garrison") and not u["path"]
                  and u["str"] >= 60 and u.get("rdy", 0) >= 45 and u.get("mor", 70) >= 35
                  and u["state"] not in ("routing", "shaken", "refitting")]
            if not us: continue
            us.sort(key=lambda u: -u["str"])
            keep = max(1, len(here) // 8)
            take = us[:max(0, min(150, len(us) - max(0, keep - (len(here) - len(us)))))]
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
        if a_eff < 2.0 * (ed + 1): continue
        # send what makes the assault safe, and leave the rest for the next one
        nn = int(math.ceil(len(pool) * 5.0 * (ed + 1) / a_eff))
        nn = max(12, nn)
        if nn < len(pool):
            pool.sort(key=lambda u: -(u["str"] * (0.4 + 0.006 * u["rdy"])))
            pool = pool[:nn]
            dirs = max(1, len(set(u["prov"] for u in pool)))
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
            if score < 0.30: continue
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + (pr.get("steel", 0) or 0) \
              + (pr.get("oil", 0) or 0) + (pr.get("rare", 0) or 0)
        if p in caps: val += 50
        if p in (api.enemy_depots or {}): val += 30
        if ow == war: val += 20
        sc = score + 0.02 * val + 0.12 * dirs
        if wc and ow == war:
            dist = math.sqrt(((pr.get("x", 0) or 0) - (wc.get("x", 0) or 0)) ** 2 +
                             ((pr.get("y0", 0) or 0) - (wc.get("y0", 0) or 0)) ** 2)
            sc -= 0.008 * dist
        cands.append((sc, p, pool))
    cands.sort(key=lambda c: -c[0])
    for sc, p, pool in cands:
        if len(atks) >= maxa: break
        ids = [u["id"] for u in pool if u["id"] not in busy]
        # a force already drawn on by a better target waits for the next look
        if len(ids) < 6 or len(ids) < 0.8 * len(pool): continue
        r = api.cmd("prepare %s P%d" % (_idstr(ids), p))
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
        if ow and _pact_live(pacts.get(ow), t): done = True
        if pr.get("owner") == "me":
            api.count("sea_won"); m["war_prog"] = m.get("war_prog", 0) + (0 if o.get("neu") else 1)
        if not done:
            ph = o["ph"]
            if ph == "gather":
                arr = [i for i in ids if uby[i]["prov"] == o["st"] and not uby[i]["path"]]
                if len(arr) >= 0.8 * len(ids) or (t - o["t"] > 160 and len(arr) >= max(6, 0.5 * len(ids))):
                    if o.get("neu"):
                        r = api.cmd("move %s P%d" % (_idstr(arr), tgi))
                    else:
                        r = api.cmd("prepare %s P%d" % (_idstr(arr), tgi))
                    if r.startswith("ok"):
                        sarr = set(arr)
                        rest = [i for i in ids if i not in sarr]
                        if rest: api.cmd("front " + _idstr(rest))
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
                    api.cmd("move %s P%d" % (_idstr(ids), tgi))
                    o["ph"] = "go"; o["pt"] = t
                    api.count("sea_launched")
            else:
                if t - o["pt"] > 150: done = True
        if done:
            if ids: api.cmd("front " + _idstr(ids))
            del ops[tg]; continue
        busy.update(ids)
    late = _ageidx(api) >= 4
    maxops = 16 if late else 8
    if t % 24 != 12 or len(ops) >= maxops: return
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
        if str(p) in ops or str(p) in m.get("atk", {}) or str(p) in m.get("cor", {}): continue
        pr = provs.get(p)
        if not pr: continue
        ow = own.get(p)
        neu = False
        if ow:
            if pr.get("owner") == "me" or _pact_live(pacts.get(ow), t): continue
            tm = _tm_for(api, ow)
            if ow != war and (tm < 2.0 or m.get("hot")): continue
            e = api.enemy.get(p)
            d = ((e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)) if e else 150.0
        elif pr.get("owner") == "neutral":
            if pr.get("harsh") or m.get("hot"): continue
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
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + (40 if ow == war and ow else 0) \
              + (5 if ow else 0) - ed / 200.0
        if p in (api.enemy_depots or {}): val += 30
        n = int(3.0 * ed / (60.0 * tm * 0.7)) + 6
        top = 160 if late else 80
        if n > 2 * top: continue
        n = max(8, min(top, n))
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
    tried = 0
    for val, p, stg, n, neu in cands:
        if len(ops) >= maxops or tried >= 20: break
        av = [u for u in pool if u["id"] not in used]
        if len(av) < 8: break
        if len(av) < n: continue
        tried += 1
        sp = provs.get(stg) or {}
        sx = sp.get("x", 0) or 0; sy = sp.get("y0", 0) or 0
        av.sort(key=lambda u: ((provs.get(u["prov"], {}).get("x", 0) or 0) - sx) ** 2 +
                ((provs.get(u["prov"], {}).get("y0", 0) or 0) - sy) ** 2)
        ids = [u["id"] for u in av[:n]]
        r = api.cmd("move %s P%d" % (_idstr(ids), stg))
        if r.startswith("ok"):
            used.update(ids); busy.update(ids)
            ops[str(p)] = {"ids": ids, "st": stg, "ph": "gather", "t": t, "neu": neu}
            api.count("sea_op" if neu else "sea_op_enemy")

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
        v += 0.5 * ((pr.get("steel", 0) or 0) + (pr.get("oil", 0) or 0) + (pr.get("rare", 0) or 0)
                    + (pr.get("coal", 0) or 0) + (pr.get("rubber", 0) or 0))
        d = math.sqrt(((pr.get("x", 0) or 0) - cx) ** 2 + ((pr.get("y0", 0) or 0) - cy) ** 2)
        # land next to ours can be fed; parties sent far beyond it starve
        sc.append((v - 0.03 * d + (2.0 if adj else 0), i))
    sc.sort(key=lambda s: -s[0])
    return [i for _, i in sc[:k]]

def tick(api):
    m = api.mem
    m["hot"] = _over(api) > OVER_HOT
    byprov = {}; uby = {}
    for u in api.units:
        byprov.setdefault(u["prov"], []).append(u); uby[u["id"]] = u
    try:
        _war(api, m, byprov)
    except Exception:
        api.count("war_err")
    try:
        _diplo(api, m)
    except Exception:
        api.count("diplo_err")
    inatk = set()
    for a in m.get("atk", {}).values(): inatk.update(a["ids"])
    for a in m.get("sea", {}).values(): inatk.update(a["ids"])
    for a in m.get("cor", {}).values(): inatk.update(a["ids"])
    # arms for the coming war are paid before anything else
    refitting = set()
    try:
        refitting = _refit(api, m, inatk) or set()
    except Exception:
        m["refit_due"] = False
        api.count("refit_err")
    try:
        _research(api, m)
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
        if not m.get("dep_save"): _ships(api, m)
    except Exception:
        api.count("shp_err")
    try:
        _recruit(api, m, neut)
    except Exception:
        api.count("rec_err")
    # corridor parties and rescued units are marked in inatk, so no later order pulls them away this tick
    held = inatk | refitting
    try:
        _corridor(api, m, held, uby)
    except Exception:
        api.count("cor_err")
    try:
        _rescue(api, m, held)
    except Exception:
        api.count("resc_err")
    inatk = held - refitting
    try:
        _garrison(api, m, inatk | refitting, byprov)
    except Exception:
        api.count("gar_err")
    try:
        _trim(api, m, inatk | refitting, neut)
    except Exception:
        api.count("trim_err")
    try:
        _mass(api, m, inatk | refitting)
    except Exception:
        api.count("mass_err")
    hot = m.get("hot")
    expanding = bool(api.neutral_border or neut) and not hot
    exp_ids = []; front_ids = []; explore_ids = []; vs_ids = []
    vs = set(m.get("vs") or []) if m.get("war") and m.get("vs_ok") else set()
    any_front = None
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("front") and not u.get("expand") and any_front is None and u["type"] == "mil": any_front = u["id"]
        if u["id"] in inatk or u["id"] in refitting: continue
        if hot and u.get("expand") and not u.get("fighting") and u["type"] != "rec":
            # the realm is as large as it can be ruled: parties come home
            front_ids.append(u["id"]); continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u["path"] or u.get("plan", -1) != -1: continue
        if u["state"] == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: explore_ids.append(u["id"])
            continue
        if u["id"] in vs:
            vs_ids.append(u["id"])
        elif expanding and u["type"] in ("cav", "inf", "mot", "mtn") and not m.get("war"):
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if explore_ids: api.cmd("explore " + _idstr(explore_ids))
    if exp_ids:
        if neut and len(exp_ids) >= 3:
            tg = _far_targets(api, neut, max(1, len(exp_ids) // 4))
            j = 0
            for p in tg:
                grp = exp_ids[j:j + 2]
                if len(grp) < 2: break
                r = api.cmd("expand %s P%d" % (_idstr(grp), p))
                if r.startswith("ok"): j += 2
            exp_ids = exp_ids[j:]
        if exp_ids: api.cmd("expand " + _idstr(exp_ids))
    fmax = 110 if m.get("war") else (70 if api.wars else 40)
    if _ageidx(api) >= 4: fmax = 150 if (m.get("war") or api.wars) else 80
    if api.t < 1500: fmax = 0
    if vs_ids: _back(api, m, vs_ids)
    if front_ids:
        r = api.cmd("front %s max%d" % (_idstr(front_ids), fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    elif m.get("fmax") != fmax and any_front is not None:
        r = api.cmd("front %d max%d" % (any_front, fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    busy = set(inatk) | refitting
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
        _strikes(api, m)
    except Exception:
        api.count("strike_err")
    try:
        _grab_empty(api, m, byprov, busy)
    except Exception:
        api.count("grab_err")
```
