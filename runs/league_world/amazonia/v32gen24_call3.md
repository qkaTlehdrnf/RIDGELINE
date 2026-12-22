The army idles because the war check waits for overreach below 0.5 (it is 0.645). The real danger line is 1.0: 440 provinces at my present capacity. Granada (65) and Andea (2) fit just under it, so both pacts now lapse; all others are still renewed, and only chosen enemies are attacked. New wars are allowed only if the projected realm stays below that line, and storming stops near it.

Heavy and light assaults run on a much broader front, gathered from the reserve before the pact ends. Idle rear infantry fills missing garrisons. Once garrisons cover the unintegrated land, rule changes from autonomy to assimilation (full tribute, faster integration), returning to autonomy in the industrial age. Expansion parties stop while overreach is high.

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
        "satellites", "composite_armour", "guided_weapons"]

CRIT = set(["crop_rotation", "pikes_crossbows", "trebuchet", "gunpowder", "matchlock", "rifling", "steam_power",
            "steel_guns", "machine_guns", "heavy_artillery", "assault_rifles", "fertiliser", "mechanisation"])
SIDE = set(["galleys", "masonry", "stirrup", "hillmen", "castles", "dragoons", "grenadiers", "ships_of_the_line",
            "field_engineering", "ironclads", "dreadnoughts", "submarines", "carriers", "contraception",
            "bombers", "flight", "anti_tank_guns"])

RES_ORDER = ["farming", "industry", "conscription", "staffwork", "medicine", "inf.weapons", "inf.protection",
             "art.weapons", "logistics", "discipline", "drill", "mining", "drilling",
             "refining", "fieldworks", "art.protection", "grn.weapons", "art.mobility", "inf.mobility",
             "cav.mobility", "grn.protection", "cav.weapons", "atg.weapons"]

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
TMULT = [1.0, 1.0, 1.0, 1.2, 1.5, 1.8, 2.0]
# depots beyond a tenth of this number add nothing to what the realm can administer
ADMIN = [80, 110, 150, 210, 290, 380, 480]

# stocks worth holding, by age; everything above is sold
KEEP = {"steel": [350, 700, 900, 1500, 2500, 3000, 3000],
        "coal": [300, 400, 500, 1500, 2500, 2500, 2500],
        "oil": [0, 0, 100, 1000, 3000, 4000, 4000],
        "rubber": [0, 0, 50, 300, 1000, 2000, 2000],
        "rare": [30, 60, 60, 200, 500, 1500, 1500]}

MAXU = 20000
MAXDEP = 80
# a realm of twice what it can administer breaks up: stay below this multiple
REALM_LIM = 1.97

def _ageidx(api):
    try: return AGES.index(api.age)
    except Exception: return 0

def _live(api, f):
    pa = (api.pacts or {}).get(f)
    if not pa or pa.get("broken_by"): return False
    en = pa.get("ends")
    return en is None or en > api.t

def _hostile(m):
    # factions whose pacts are left to lapse
    s = set(m.get("also") or [])
    if m.get("war"): s.add(m["war"])
    return s

def _realm_room(api):
    # provinces that can still be added before the realm is in danger of breaking
    pe = api.people or {}
    adm = pe.get("admin", 0) or 0
    if not adm: return 9999
    return REALM_LIM * adm - (pe.get("provinces", 0) or 0)

def _csv(ids):
    return ",".join(str(i) for i in ids)

def _afford(api, cost):
    if not cost: return False
    st = api.stock
    for k, v in cost.items():
        if st.get(k, 0) < v: return False
    return True

def _dneed(api, m):
    if api.t < 48: return 0
    return min(80000, m.get("disc_need", 0) or 0)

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
        if res - rn < 100:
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
    tl_all = api.tech or {}
    nup = sum(1 for b in busy if b in tl_all)
    if nup >= 1: return
    if want and api.stock.get("res", 0) < 700 + _dneed(api, m): return
    lines = list(RES_ORDER) + sorted(k for k in tl_all.keys() if k not in RES_ORDER)
    for line in lines:
        tl = tl_all.get(line)
        if not tl or line in busy or tl.get("status") != "open": continue
        c = tl.get("cost")
        if c and _afford(api, c) and api.stock.get("res", 0) - c.get("res", 0) > 200 + _dneed(api, m):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                busy.add(line)
                return

def _market(api, m):
    if not api.met: return
    if api.t % 24 != 18 and m.get("mk2"): return
    m["mk2"] = 1
    mk = api.market or {}
    ai = _ageidx(api)
    dn = _dneed(api, m)
    rich = api.stock.get("res", 0) > 15000 + dn
    for g in ("oil", "steel", "rubber", "coal", "rare"):
        keep = KEEP[g][ai]
        # with a full purse goods are worth more in store than sold cheaply
        if rich: keep = 3 * keep + 100
        have = api.stock.get(g, 0)
        if have < keep + 10: continue
        price = (mk.get(g) or {}).get("sell_price", 0) or 0
        if price < 1.3: continue
        lot = 800 if price > 5 else (300 if price > 2.5 else 100)
        n = int(min(lot, have - keep))
        if n < 5: continue
        r = api.cmd("sell %s %d" % (g, n))
        if r.startswith("ok"): api.count("sold_" + g, n)
        else: api.count("sell_refused")
    res = api.stock.get("res", 0)
    if ai >= 1 and api.stock.get("steel", 0) < 300 and res > 2500 + dn:
        st = (mk.get("steel") or {}).get("stock", 0) or 0
        n = int(min(st * 0.6, 300, (res - dn) / 60.0))
        if n >= 10:
            r = api.cmd("buy steel %d" % n)
            if r.startswith("ok"):
                api.count("buy_steel_short")
                res = api.stock.get("res", 0)
    if res < 12000 + dn: return
    for g in ("coal", "steel", "oil", "rare", "rubber"):
        lim = KEEP[g][ai]
        if g == "coal": lim = max(lim, 800)
        if api.stock.get(g, 0) >= 0.7 * lim: continue
        st = (mk.get(g) or {}).get("stock", 0) or 0
        if st < 20: continue
        n = int(min(st * 0.6, 0.9 * lim - api.stock.get(g, 0), res / 40.0))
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
    full = (pe.get("provinces", 0) or 0) > 0.92 * (pe.get("admin", 0) or 1e9)
    if len(deps) >= ADMIN[_ageidx(api)] // 10 + 1: full = False
    res = api.stock.get("res", 0)
    front = bool(m.get("war")) and res > 3000
    if worst is None and not full and not front: return
    cost = api.depot_cost or 150
    if isinstance(cost, dict): cost = cost.get("res", 150)
    if res < cost + 30:
        if worst is not None: m["dep_save"] = True
        return
    if api.t % 24 != 6: return
    border = api.border or {}
    pts = []
    for p in deps:
        pr = api.provs.get(p)
        if pr: pts.append((p, pr.get("x", 0) or 0, pr.get("y0", 0) or 0))
    best = None; fbest = None
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pr.get("harsh"): continue
        if i in deps or i in border: continue
        near_b = False; risky = False
        for n in pr.get("nbrs", []):
            if n in border: near_b = True
            if api.provs.get(n, {}).get("owner") == "enemy": risky = True; break
        if risky: continue
        x = pr.get("x", 0) or 0; y = pr.get("y0", 0) or 0
        dmin = 1e9; near = None
        for p, a, b in pts:
            dd = (x - a) ** 2 + (y - b) ** 2
            if dd < dmin: dmin = dd; near = p
        dmin = math.sqrt(dmin) if pts else 100
        sc = dmin * (1.6 if pr.get("city") else 1.0)
        if near_b:
            # one step behind the line: feeds the front
            if front and dmin > 10 and (fbest is None or sc > fbest[0]): fbest = (sc, i)
            continue
        if worst is not None and near != worst: continue
        if best is None or sc > best[0]: best = (sc, i)
    if fbest:
        r = api.cmd("depot P%d" % fbest[1])
        if r.startswith("ok"):
            api.count("depot_front"); return
    if worst is None and not full: return
    lim = 4 if worst is not None else 8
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

def _frontworks(api, m):
    # yards and stores behind the fighting line: shorter supply steps, faster marches
    if api.t % 24 != 12 or not m.get("war"): return
    if api.stock.get("res", 0) < 2000 + _dneed(api, m) or api.stock.get("steel", 0) < 60: return
    border = api.border or {}
    near = []
    for p in border:
        near.append(p)
        for n in (api.provs.get(p) or {}).get("nbrs", []): near.append(n)
    seen = set(); k = 0
    for p in near:
        if p in seen or k >= 5: continue
        seen.add(p)
        pr = api.provs.get(p) or {}
        if pr.get("owner") != "me" or not pr.get("supplied") or (pr.get("infra", 0) or 0) > 0: continue
        r = api.cmd("build P%d" % p)
        if r.startswith("ok"):
            k += 1; api.count("build_front")

def _economy(api, m):
    if api.t < 72 or api.t % 12 != 6: return
    res = api.stock.get("res", 0)
    dn = _dneed(api, m)
    if res < 450 + dn: return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = min(80, 4 + int(max(0, res - dn) // 2000))
    if len(works) >= maxw: return
    busyp = set(w[1] for w in works)
    border = api.border or {}
    atwar = bool(api.wars)
    n = len(works)
    listed = set()
    rsv = 350 + dn
    late = _ageidx(api) >= 3
    infra_ok = late or res > 4000 + dn
    # with a full purse a level that is only half worked still pays
    hand = 0.5 if res > 8000 + dn else 0.9
    for p in (eco.get("provs") or []):
        pid = p.get("prov")
        listed.add(pid)
        if n >= maxw: break
        if pid in busyp: continue
        if atwar and pid in border: continue
        pr = api.provs.get(pid) or {}
        if not pr.get("supplied", True): continue
        dev = p.get("dev", 0) or 0
        hands = (pr.get("people") or 0) / 50.0
        if dev + 1 <= (p.get("room", 0) or 0) and dev < 6 and hands >= dev + hand:
            if _cost_ok(api, p.get("dev_cost"), rsv):
                r = api.cmd("develop P%d" % pid)
                if r.startswith("ok"):
                    api.count("develop"); n += 1; busyp.add(pid)
                    continue
        if infra_ok and (p.get("infra", 0) or 0) < 3 and (late or hands >= 0.5):
            if _cost_ok(api, p.get("infra_cost"), rsv):
                r = api.cmd("build P%d" % pid)
                if r.startswith("ok"):
                    api.count("build"); n += 1; busyp.add(pid)
    if n >= maxw or res < 1500 + dn: return
    cands = []
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or i in listed or i in busyp: continue
        if not pr.get("supplied") or pr.get("harsh"): continue
        if atwar and i in border: continue
        cands.append(((pr.get("y", 0) or 0) + (3 if pr.get("city") else 0), i, (pr.get("people") or 0) / 50.0))
    cands.sort(key=lambda c: -c[0])
    k = 0
    for _, i, hands in cands:
        if n >= maxw or k >= 8: break
        if hands >= hand:
            r = api.cmd("develop P%d" % i)
        elif late and api.stock.get("steel", 0) >= 40:
            r = api.cmd("build P%d" % i)
        else:
            continue
        k += 1
        if r.startswith("ok"):
            api.count("work_new"); n += 1
        else:
            break

def _roads(api, m):
    if api.t < 200 or api.t % 48 != 42: return
    known = set(api.known or [])
    if "roads" not in known: return
    if api.stock.get("res", 0) < 2500 + _dneed(api, m): return
    rail = "railways" in known and api.stock.get("steel", 0) > 300 and api.stock.get("res", 0) > 6000
    kind = "rail" if rail else "road"
    cap = api.capital
    built = set()
    for a, b, lv in (api.links or []):
        if lv >= (2 if rail else 1):
            built.add((a, b)); built.add((b, a))
    fail = m.setdefault("rfail", {})
    bord = sorted((api.border or {}).keys())
    tg = [d for d in (api.depots or {}) if d != cap] + bord
    if not tg: return
    i0 = m.get("road_i", 0)
    order = [tg[(i0 + k) % len(tg)] for k in range(len(tg))]
    if m.get("war"): order = bord + order
    done = 0
    tries = 0
    for p in order:
        if done >= 3 or tries >= 8: break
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
    bank = api.stock.get("res", 0)
    if api.mp < nu and bank > 5000:
        # men, not money, are what the army lacks
        want.append(("service", "mass"))
    elif api.mp > 60000 + 30 * nu and not api.wars and not m.get("war"):
        want.append(("service", "light"))
    elif api.mp > 10 * nu or bank < 500:
        want.append(("service", "standard"))
    rest = len(pe.get("restless") or [])
    ai = _ageidx(api)
    gneed = m.get("gneed", 0) or 0
    if ai >= 3 or rest >= 15:
        want.append(("rule", "autonomy"))
    elif gneed > 0 and rest < 4 and (m.get("ngar", 0) or 0) >= 0.95 * gneed:
        # before the age of nations one unit holds a province down: with every one
        # garrisoned, assimilation costs nothing and ends the halved tribute
        want.append(("rule", "assimilate"))
    known = set(api.known or [])
    for area, ch in want:
        if pol.get(area) == ch: continue
        if ch not in (cc.get(area) or []): continue
        if area == "settle" and "sanitation" not in known: continue
        r = api.cmd("policy %s %s" % (area, ch))
        if r.startswith("ok"): api.count("policy_" + area + "_" + ch)

def _target(api, expanding):
    nb = len(api.border or {})
    base = 220 * nb + 150
    if expanding: base += 400
    if api.t > 3800:
        bank = api.stock.get("res", 0)
        extra = min(bank / 300.0, api.mp / 30.0, 6000)
        base += int(extra)
    return max(60, min(MAXU, base))

def _mpres(api, m):
    # manpower kept back so that worn units can be refilled
    nu = len(api.units)
    if m.get("war") or api.wars: return 150 + 0.1 * nu
    return 20 + 0.05 * nu

def _front_city(api, m):
    if api.t - m.get("fc_t", -999) < 24:
        c = m.get("fc")
        if c is None or c in (api.cities or []): return c
    m["fc_t"] = api.t; m["fc"] = None
    if not m.get("war"): return None
    pts = []
    for p in (api.border or {}):
        q = api.provs.get(p)
        if q: pts.append((q.get("x", 0) or 0, q.get("y0", 0) or 0))
    if not pts: return None
    dist = api.city_dist or {}
    best = None
    for c in (api.cities or []):
        q = api.provs.get(c) or {}
        if not q.get("supplied") or dist.get(c) == 1: continue
        x = q.get("x", 0) or 0; y = q.get("y0", 0) or 0
        d = min((x - a) ** 2 + (y - b) ** 2 for a, b in pts)
        if best is None or d < best[0]: best = (d, c)
    if best: m["fc"] = best[1]
    return m["fc"]

def _recruit(api, m, neut):
    t = api.t
    if m.get("dep_save"): return
    can = set(api.can_raise or [])
    dn = _dneed(api, m)
    mpres = _mpres(api, m)
    gm = m.get("gmil", 0) or 0
    if gm > 0 and "mil" in can:
        c = api.unit_costs.get("mil") or {}
        cr = max(1.0, float(c.get("res", 4) or 4))
        cm = max(1.0, float(c.get("mp", 5) or 5))
        n = int(min(gm, 500, (api.stock.get("res", 0) - 200 - dn) / cr, (api.mp - mpres) / cm))
        k = 0
        if n >= 1:
            r = api.cmd("recruit mil %d" % n)
            if r.startswith("ok"): k = n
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
    war = api.wars or m.get("war")
    if war: tgt = min(MAXU, int(tgt * 1.3))
    tgt += m.get("ngar", 0) or 0
    if nu >= tgt and nu >= floor:
        api.count("rec_target_block"); return
    bank = api.stock.get("res", 0)
    share = 0.36 if expanding else 0.28
    if war: share += 0.12
    if dn > 0: share -= 0.08
    # the market pays part of the army: goods sold do not show in the land income
    if bank > 1500 + dn: share += 0.15
    if bank > 15000 + dn: share = 0.90
    if nu >= floor:
        if t > 48 and net <= max(2, 0.08 * gross) and bank < 4000 + dn: api.count("rec_net_block"); return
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
    reserve = 180 + dn
    built = 0
    cap = 12
    if bank > 20000: cap = 40
    if bank > 200000: cap = 80
    steel = api.stock.get("steel", 0)
    early = _ageidx(api) <= 2
    city = _front_city(api, m)
    est = uu
    while built < cap:
        if nu + built >= floor and (est > share * gross or nu + built >= tgt): break
        rc = m.get("rc", 0)
        k = rc % 10
        if (api.unexplored and nrec < 6) or nrec < 2:
            typ = "rec"
        elif armour_seen and k == 9 and "atg" in can: typ = "atg"
        elif k in (1, 4, 7) and "art" in can: typ = "art"
        elif early and k in (2, 9) and "art" in can: typ = "art"
        elif k == 5 and "rkt" in can: typ = "rkt"
        elif k == 3 and "arm" in can and api.stock.get("oil", 0) > 100: typ = "arm"
        elif k == 8 and "grn" in can and steel > 80: typ = "grn"
        elif k == 6 and "mtn" in can: typ = "mtn"
        else: typ = "inf"
        if typ not in can: typ = "inf"
        if not _can_build(api, typ, reserve, mpres):
            if typ != "inf" and _can_build(api, "inf", reserve, mpres): typ = "inf"
            else: break
        r = ""
        if city is not None:
            r = api.cmd("recruit %s 1 P%d" % (typ, city))
            if not r.startswith("ok"): city = None
        if not r.startswith("ok"):
            r = api.cmd("recruit %s 1" % typ)
        if not r.startswith("ok"): break
        m["rc"] = m.get("rc", 0) + 1
        if typ == "rec": nrec += 1
        built += 1
        est += 0.1
        api.count("recruited")

def _demob(api, m, inatk):
    # militia that guards nothing gives men back to refill the fighting units
    if api.t % 24 != 12 or not m.get("war"): return
    if api.mp > 400 or (m.get("gmil", 0) or 0) > 0: return
    border = api.border or {}
    c = []
    for u in api.units:
        if u["type"] != "mil" or u.get("garrison") or u["id"] in inatk: continue
        if u.get("fighting") or u["path"] or u["prov"] in border: continue
        if u["state"] in ("assault", "moving", "preparing", "refitting", "routing", "shaken"): continue
        c.append((-u["str"], u["id"]))
    spare = 80
    if len(c) <= spare: return
    c.sort()
    ids = [i for _, i in c[:min(40, len(c) - spare)]]
    r = api.cmd("disband " + _csv(ids))
    if r.startswith("ok"): api.count("mil_disbanded", len(ids))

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

def _garrison(api, m, inatk):
    if api.t % 24 != 18 or api.t < 200: return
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
            need += max(1, min(12, gn))
    G = min(12000, need)
    m["gneed"] = G
    have = 0
    for u in api.units:
        if u.get("garrison"): have += 1
    m["ngar"] = have
    if have >= G:
        m["gmil"] = 0
        return
    api.count("garrison_short_days")
    border = api.border or {}
    # a large army can spare foot from the rear for the garrisons even in war
    tight = bool(m.get("war")) and len(api.units) < 1200
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison"): continue
        if u["id"] in inatk or u.get("fighting"): continue
        if u["type"] not in ("mil", "inf", "cav", "mtn", "mot"): continue
        if not u.get("front") or u.get("expand"): continue
        if u["type"] != "mil" and (u["prov"] in border or tight): continue
        if u["state"] in ("assault", "moving", "preparing", "refitting", "routing", "shaken"): continue
        pri = (0 if u["type"] == "mil" else 1, 1 if u["prov"] in border else 0, u.get("xp", 0) or 0)
        cands.append((pri, u["id"]))
    cands.sort()
    want = min(G - have, 1500)
    ids = [i for _, i in cands[:want]]
    if ids:
        r = api.cmd("garrison " + _csv(ids))
        if r.startswith("ok"): api.count("garrisoned", len(ids))
    m["gmil"] = max(0, (G - have) - len(ids))

def _trim(api, m, inatk, neut):
    if api.t % 24 != 18 or api.t < 2000: return
    if api.wars or m.get("war"): return
    nu = len(api.units)
    expanding = bool(api.neutral_border or neut) and api.t < 20000
    tgt = _target(api, expanding) + (m.get("ngar", 0) or 0)
    b = api.budget or {}
    net = b.get("net", api.income) or 0
    bank = api.stock.get("res", 0)
    if net < 0 and bank < 1000:
        excess = min(300, max(nu - tgt, int(nu * 0.03)))
        api.count("trim_broke")
    else:
        if nu <= 1.5 * tgt or bank > 5000: return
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
        r = api.cmd("disband " + _csv(ids))
        if r.startswith("ok"): api.count("disbanded", len(ids))

def _refit(api, m, inatk):
    res = api.stock.get("res", 0)
    if res < 60: return
    rc = api.refit_cost or {}
    border = api.border or {}
    war = bool(m.get("war") or api.wars)
    fight = []; rest = []
    nb = 0
    for u in api.units:
        if not u.get("old") or u.get("fighting") or u["id"] in inatk: continue
        if u.get("dom", 0) != 0 or u["type"] == "rec": continue
        if u.get("can_refit") is False: continue
        if u["state"] in ("routing", "shaken", "refitting", "moving", "assault", "preparing"): continue
        if war and u["type"] != "mil":
            # a refit takes 30 readiness: the line does it a few at a time, and only when rested
            rd = u.get("rdy", 0) or 0
            if u["prov"] in border:
                if rd < 90 or nb >= 25: continue
                nb += 1
            elif rd < 70: continue
        (rest if u["type"] == "mil" else fight).append(u)
    # the striking arm comes before scholars, militia after them
    for lst, purse in ((fight, res - 40), (rest, res - _dneed(api, m) - 500)):
        if not lst: continue
        have = dict(api.stock)
        ids = []
        for u in lst:
            c = rc.get(u["type"]) or {}
            pr = c.get("res", 4) or 0
            if purse < pr: break
            short = False
            for k in ("steel", "oil", "rare"):
                if have.get(k, 0) < (c.get(k, 0) or 0): short = True
            if short: continue
            for k in ("steel", "oil", "rare"):
                have[k] = have.get(k, 0) - (c.get(k, 0) or 0)
            purse -= pr
            ids.append(u["id"])
            if len(ids) >= 2000: break
        if ids:
            r = api.cmd("refit " + _csv(ids))
            if r.startswith("ok"): api.count("refitted", len(ids))
            else: api.count("refit_refused")
            return

def _worth(api, k, v):
    if k == "res": return float(v)
    p = ((api.market or {}).get(k) or {}).get("sell_price")
    if p is None: p = 4.0
    return float(v) * p

def _diplo(api, m):
    t = api.t
    met = list(api.met or [])
    foes = _hostile(m)
    ai = _ageidx(api)
    for o in api.offers_in or []:
        if o.get("kind") == "pact":
            if o.get("frm") in foes: api.cmd("reject %s" % o["id"])
            else: api.cmd("accept %s" % o["id"])
        elif o.get("kind") == "trade":
            ok = True
            give = 0.0; get = 0.0
            for k, v in (o.get("you_give") or {}).items():
                if not isinstance(v, (int, float)) or k == "mp" or k not in ("res", "steel", "oil", "rare", "coal", "rubber"):
                    ok = False; break
                if api.stock.get(k, 0) < v + 30: ok = False; break
                give += _worth(api, k, v)
            for k, v in (o.get("they_give") or {}).items():
                if not isinstance(v, (int, float)): continue
                if k == "mp":
                    get += (4.0 if api.mp < len(api.units) else 1.0) * v
                    continue
                if k not in ("res", "steel", "oil", "rare", "coal", "rubber"): continue
                # what I am short of is worth more to me than its sale price
                w = 1.3 if (k in KEEP and api.stock.get(k, 0) < KEEP[k][ai]) else 1.0
                get += w * _worth(api, k, v)
            if ok and get >= give:
                r = api.cmd("accept %s" % o["id"])
                if r.startswith("ok"): api.count("trade_accepted")
            else:
                api.cmd("reject %s" % o["id"])
        else:
            api.cmd("reject %s" % o["id"])
    if t % 24 == 6:
        outp = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "pact")
        for f in met:
            if f in foes or f in outp: continue
            pa = (api.pacts or {}).get(f)
            if _live(api, f) and pa.get("kind") != "truce":
                en = pa.get("ends")
                if en is None or en - t > 90: continue
            # 192 h keeps each pact short enough to lapse when I choose
            api.cmd("offer %s pact 192" % f)
    # idle money for the men I lack
    if t % 96 == 0 and api.mp < 500 and api.stock.get("res", 0) > 8000 + _dneed(api, m):
        outt = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
        for f in met:
            if f in foes or f in outt or not _live(api, f): continue
            r = api.cmd("offer %s trade 400 res for 100 mp" % f)
            if r.startswith("ok"): api.count("mp_offers")
    gr = m.setdefault("greeted", [])
    for f in met:
        if f not in gr:
            gr.append(f)
            api.cmd("say %s Amazonia greets you and is open to fair trade." % f)

def _adjacency(api):
    own = api.owner_name or {}
    mine = api.me
    adj = {}
    for n, f in own.items():
        if not f or f == mine: continue
        pr = api.provs.get(n) or {}
        if pr.get("owner") == "me": continue
        for p in pr.get("nbrs", []):
            if (api.provs.get(p) or {}).get("owner") == "me":
                adj[f] = adj.get(f, 0) + 1
                break
    sea = {}
    if api.transport_speed:
        for p in (api.overseas or {}):
            f = own.get(p)
            if f and f != mine:
                sea[f] = sea.get(f, 0) + 1
    return adj, sea

def _end_war(api, m):
    m["war"] = None; m["war_end"] = api.t
    ids = [u["id"] for u in api.units if u.get("front") and not u.get("expand") and u["type"] not in ("mil", "rec")]
    if ids: api.cmd("front " + _csv(ids))

def _war(api, m):
    t = api.t
    if not m.get("plan900"):
        # year 900: the pacts with Granada and with what is left of Andea are not renewed
        m["plan900"] = 1
        m["also"] = ["andea"]
        if not m.get("war"):
            m["war"] = "granada"; m["war_t"] = t; m["war_chk"] = t; m["war_prog"] = 0
            api.count("war_started")
            m["w2"] = 1
            return
    if t < 1500 or (t % 24 != 0 and m.get("w2")): return
    m["w2"] = 1
    own = api.owner_name or {}
    adj, sea = _adjacency(api)
    es = {}
    for p, e in api.enemy.items():
        f = own.get(p)
        if f: es[f] = es.get(f, 0) + (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
    war = m.get("war")
    if war:
        if adj.get(war, 0) + sea.get(war, 0) == 0:
            api.count("war_won_or_ended")
            _end_war(api, m); return
        if _live(api, war):
            m["war_chk"] = t
            return
        if t - m.get("war_chk", t) >= 1000:
            if m.get("war_prog", 0) == 0:
                api.count("war_stalled")
                _end_war(api, m)
                m.setdefault("stalled", {})[war] = t
                api.cmd("offer %s pact 192" % war)
                return
            m["war_chk"] = t; m["war_prog"] = 0
        return
    if t - m.get("war_end", -9999) < 72: return
    pe = api.people or {}
    nprov = pe.get("provinces", 0) or 0
    if len(pe.get("restless") or []) > max(40, 0.15 * nprov):
        api.count("war_wait_restless"); return
    if (api.income or 0) < 0 and api.stock.get("res", 0) < 500:
        api.count("war_wait_net"); return
    room = _realm_room(api)
    mine = 0.0; rd = 0.0; k = 0
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] in ("rec", "mil") or u.get("garrison"): continue
        mine += u["str"]; rd += u.get("rdy", 0) or 0; k += 1
    if k < 40 or rd / k < 60:
        api.count("war_wait_army"); return
    stalled = m.get("stalled") or {}
    best = None; big = False
    for f in set(list(adj.keys()) + list(sea.keys())):
        a = adj.get(f, 0); s = sea.get(f, 0)
        if t - stalled.get(f, -99999) < 3000: continue
        land = ((api.powers or {}).get(f) or {}).get("land", 0) or 0
        if land > room:
            # its land would push the realm past the point where it breaks up
            big = True; continue
        e = max(es.get(f, 0), 500.0 * land)
        mult = _tm_for(api, f)
        if a == 0 and mult < 1.5: continue
        if mine * mult < 1.3 * (e + 1): continue
        sc = (land + 5 * a + 2 * s) / (e + 50.0) * mult
        if best is None or sc > best[0]: best = (sc, f)
    if not best:
        api.count("war_wait_over" if big else "war_no_target"); return
    # the pact is not broken, only no longer renewed
    m["war"] = best[1]; m["war_t"] = t; m["war_chk"] = t; m["war_prog"] = 0
    api.count("war_started")

def _grab_empty(api, m, byprov, busy):
    foes = set(f for f in _hostile(m) if not _live(api, f))
    if not foes or _realm_room(api) < 1: return
    own = api.owner_name or {}
    border = api.border or {}
    sent = 0
    seen = set()
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            if n in seen or own.get(n) not in foes or n in api.enemy: continue
            if not (api.provs.get(n) or {}).get("visible"): continue
            seen.add(n)
            here = [u for u in byprov.get(p, []) if u["id"] not in busy and u.get("dom", 0) == 0
                    and not u.get("garrison")
                    and u["type"] not in ("rec", "mil") and u["str"] >= 60 and not u["path"]
                    and u["state"] not in ("routing", "shaken", "refitting")]
            if len(here) < 3: continue
            here.sort(key=lambda u: -u["str"])
            ids = [u["id"] for u in here[:6]]
            r = api.cmd("move %s P%d" % (_csv(ids), n))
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

def _max_heavy(api):
    # a broad front: many prepared assaults at once, as the army allows
    return min(20, 3 + len(api.units) // 300)

def _free(u, busy):
    return (u["id"] not in busy and u.get("dom", 0) == 0 and not u.get("at_sea") and not u.get("garrison")
            and u["type"] not in ("rec", "mil") and u["str"] >= 60 and not u.get("fighting") and not u["path"]
            and u["state"] not in ("routing", "shaken", "refitting", "assault", "moving", "preparing"))

def _near(api, pool, stg):
    sp = api.provs.get(stg) or {}
    sx = sp.get("x", 0) or 0; sy = sp.get("y0", 0) or 0
    out = []
    for u in pool:
        q = api.provs.get(u["prov"]) or {}
        out.append((((q.get("x", 0) or 0) - sx) ** 2 + ((q.get("y0", 0) or 0) - sy) ** 2, u["id"]))
    out.sort()
    return out

def _claims(api, m, uby, busy):
    # explicit parties into free land next door, where the expand order stands idle
    t = api.t
    cl = m.setdefault("claim", {})
    cf = m.setdefault("cfail", {})
    provs = api.provs
    for tg, c in list(cl.items()):
        p = int(tg)
        pr = provs.get(p) or {}
        ids = [i for i in c["ids"] if i in uby]
        took = pr.get("owner") == "me"
        weak = bool(ids) and sum(uby[i]["str"] for i in ids) / float(len(ids)) < 40
        if took or pr.get("owner") == "enemy" or len(ids) < 2 or weak or t - c["t"] > 240:
            if took: api.count("claim_won")
            else:
                cf[tg] = t; api.count("claim_failed")
            if ids: api.cmd("front " + _csv(ids))
            del cl[tg]; continue
        c["ids"] = ids
        busy.update(ids)
        idle = [i for i in ids if not uby[i]["path"] and uby[i]["prov"] != p and not uby[i].get("fighting")]
        if idle: api.cmd("move %s P%d" % (_csv(idle), p))
    if t % 12 != 0: return
    if ((api.people or {}).get("over", 0) or 0) > 0.15: return
    maxc = 6 if m.get("war") else 12
    if len(cl) >= maxc: return
    cands = []
    for p, pr in provs.items():
        if pr.get("owner") != "neutral" or str(p) in cl or p in api.enemy: continue
        if t - cf.get(str(p), -9999) < 400: continue
        adj = [n for n in pr.get("nbrs", []) if (provs.get(n) or {}).get("owner") == "me"]
        if not adj: continue
        v = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + 0.3 * (pr.get("mp", 0) or 0)
        for k in ("steel", "oil", "rare", "coal", "rubber"): v += 0.5 * (pr.get(k, 0) or 0)
        v += 0.2 * len(adj) - (3 if pr.get("harsh") else 0)
        cands.append((v, p, adj[0]))
    if not cands:
        api.count("claim_none_left"); return
    cands.sort(key=lambda c: -c[0])
    border = api.border or {}
    war = m.get("war")
    # in war the parties come from the rear, not from the line
    pool = [u for u in api.units if _free(u, busy) and (u.get("rdy", 0) or 0) >= 55
            and not (war and u["prov"] in border)]
    new = 0
    for v, p, st in cands:
        if len(cl) >= maxc or new >= 5: break
        pr = provs[p]
        d = float(pr.get("locals", 2) or 0)
        if d < 10: d *= 100.0
        tdf, _, _ = _eff_def(pr, d, 0)
        n = max(3, min(24, int(2.6 * d * tdf / 100.0) + 2))
        av = _near(api, [u for u in pool if u["id"] not in busy], st)
        if len(av) < n: continue
        ids = [i for _, i in av[:n]]
        r = api.cmd("move %s P%d" % (_csv(ids), p))
        if r.startswith("ok"):
            cl[str(p)] = {"ids": ids, "t": t}
            busy.update(ids); new += 1
            api.count("claim_sent")
        else:
            cf[str(p)] = t; api.count("claim_refused")

def _back(api, m, ids):
    if not ids: return
    war = m.get("war")
    if war:
        r = api.cmd("front %s vs %s" % (_csv(ids), war))
        if r.startswith("ok"): return
    api.cmd("front " + _csv(ids))

def _stock_ok(api, provs_from):
    s = [((api.provs.get(p) or {}).get("stock", 0) or 0) for p in provs_from]
    return not s or sum(s) / float(len(s)) >= 120

def _press(api, m, ids, tgi, byprov, uby, busy):
    # keep a running assault alive: worn units out, stragglers on, fresh units in
    pr = api.provs.get(tgi) or {}
    worn = [i for i in ids if uby[i]["str"] < 35]
    if worn:
        _back(api, m, worn)
        ws = set(worn)
        ids = [i for i in ids if i not in ws]
        api.count("rotated_out", len(worn))
    idle = [i for i in ids if not uby[i]["path"] and uby[i]["prov"] != tgi and not uby[i].get("fighting")
            and uby[i]["state"] not in ("routing", "shaken", "refitting")]
    if idle: api.cmd("move %s P%d" % (_csv(idle), tgi))
    if api.t % 24 == 0:
        e = api.enemy.get(tgi) or {}
        d = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
        _, _, ed = _eff_def(pr, d, 0.2)
        have = sum(uby[i]["str"] for i in ids)
        lack = 3.0 * ed - have
        if lack > 0 and len(ids) < 220:
            fresh = []
            for n in pr.get("nbrs", []):
                if (api.provs.get(n) or {}).get("owner") != "me": continue
                here = byprov.get(n, [])
                us = [u for u in here if _free(u, busy) and u["str"] >= 70 and (u.get("rdy", 0) or 0) >= 55]
                us.sort(key=lambda u: -(u["str"] + (u.get("rdy", 0) or 0)))
                fresh += us[:max(0, len(us) - len(here) // 5 - 1)]
            add = [u["id"] for u in fresh[:min(40, int(lack / 90.0) + 1)]]
            if add:
                r = api.cmd("move %s P%d" % (_csv(add), tgi))
                if r.startswith("ok"):
                    ids = ids + add
                    busy.update(add)
                    api.count("reinforced", len(add))
    return ids

def _attacks(api, m, byprov, uby, busy):
    atks = m.setdefault("atk", {})
    t = api.t
    provs = api.provs
    own = api.owner_name or {}
    for tg, a in list(atks.items()):
        tgi = int(tg)
        pr = provs.get(tgi)
        ids = [i for i in a["ids"] if i in uby]
        took = pr and pr.get("owner") == "me"
        if took: m["war_prog"] = m.get("war_prog", 0) + 1; api.count("assault_won")
        done = took or len(ids) < 3 or _live(api, own.get(tgi))
        if a.get("launch") is not None and not done:
            el = t - a["launch"]
            ids = _press(api, m, ids, tgi, byprov, uby, busy)
            if len(ids) < 3 or el > 420:
                done = True; api.count("assault_given_up")
            elif el >= 48 and t % 24 == 0:
                e = api.enemy.get(tgi) or {}
                s = sum(uby[i]["str"] for i in ids)
                if s < 0.8 * (e.get("str", 0) or 0):
                    done = True; api.count("assault_broken")
        elif not done and t - a["start"] > 140: done = True
        if done:
            _back(api, m, ids)
            del atks[tg]; continue
        a["ids"] = ids
        busy.update(ids)
        if a.get("launch") is None:
            pool = [uby[i] for i in ids]
            n = float(len(pool))
            avgb = sum(u.get("bonus", 0) for u in pool) / n
            avgr = sum(u.get("rdy", 0) for u in pool) / n
            wait = t - a["start"]
            ready = (avgb >= 45 and avgr >= 65) or (wait >= 90 and avgr >= 45 and avgb >= 30)
            if not ready: continue
            if wait < 78 and not _stock_ok(api, set(u["prov"] for u in pool)):
                api.count("wait_stock"); continue
            e = api.enemy.get(tgi)
            ok = True
            if e and pr:
                art = sum(1 for u in pool if u["type"] in ("art", "rkt")) / n
                d = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
                _, fort, ed = _eff_def(pr, d, art)
                a_str = sum(u["str"] * (0.4 + 0.6 * u["rdy"] / 100.0) for u in pool)
                a_str *= (1 + avgb / 100.0) * _tm_for(api, own.get(tgi))
                if a_str < 1.7 * (ed + 1): ok = False
            if ok:
                api.cmd("move %s P%d" % (_csv(ids), tgi))
                a["launch"] = t
                api.count("assault_launched")
            else:
                api.count("assault_called_off")
                _back(api, m, ids)
                del atks[tg]
    nland = sum(1 for o in m.get("sea", {}).values() if o.get("land"))
    maxh = _max_heavy(api)
    heavy_n = nland + sum(1 for a in atks.values() if not a.get("light"))
    light_n = sum(1 for a in atks.values() if a.get("light"))
    maxl = 8 + len(api.units) // 250
    mdl = api.model or {}
    cands = []
    caps = set(api.enemy_capitals.values()) if api.enemy_capitals else set()
    war = m.get("war")
    # only chosen enemies and those who fight me: a pact that lapsed by chance opens no front
    foes = _hostile(m) | set(api.wars or [])
    full = _realm_room(api) < 1
    for p, e in api.enemy.items():
        pr = provs.get(p)
        if not pr or str(p) in atks or str(p) in m.get("sea", {}): continue
        ow = own.get(p)
        if ow is None or ow == api.me or ow not in foes or _live(api, ow): continue
        if full and p not in caps and p not in (api.enemy_depots or {}): continue
        fort = pr.get("fort", 0) or 0
        adj = [n for n in pr.get("nbrs", []) if provs.get(n, {}).get("owner") == "me"]
        if not adj: continue
        ranked = []; dirs = 0; elev_pen = 0
        for n in adj:
            here = byprov.get(n, [])
            us = [u for u in here if u["id"] not in busy and u["type"] not in ("rec", "mil")
                  and u.get("dom", 0) == 0 and not u.get("garrison")
                  and u["str"] >= 60 and u.get("rdy", 0) >= 50 and u.get("mor", 70) >= 35
                  and u["state"] not in ("routing", "shaken", "refitting")]
            if not us: continue
            us.sort(key=lambda u: -(u["str"] + 0.5 * u.get("rdy", 0)))
            # militia standing there count as the guard that stays behind
            stay = len(here) - len(us)
            keep = max(0, max(1, len(here) // 5) - stay)
            take = us[:max(0, len(us) - keep)]
            if take:
                dirs += 1
                elev_pen += max(0, (pr.get("elev", 0) or 0) - (provs.get(n, {}).get("elev", 0) or 0))
            # guns and foot in turn, from every side alike
            ka = 0; kf = 0
            for u in take:
                if u["type"] in ("art", "rkt"):
                    ranked.append((ka, u["id"], u)); ka += 1
                else:
                    ranked.append((kf, u["id"], u)); kf += 1
        if len(ranked) < 6: continue
        ranked.sort(key=lambda c: (c[0], c[1]))
        tm = _tm_for(api, ow)
        d_str = e.get("str", 0) or 0
        if not e.get("exact"): d_str *= 1.3
        _, _, ed0 = _eff_def(pr, d_str, 0.2)
        light = ed0 < 900
        want = max(1000.0, 4.0 * ed0 / tm)
        pool = []; s = 0.0
        for _, _, u in ranked:
            pool.append(u); s += u["str"] * (0.4 + 0.6 * u.get("rdy", 0) / 100.0)
            if len(pool) >= 6 and (s >= want or len(pool) >= 180): break
        art = sum(1 for u in pool if u["type"] in ("art", "rkt")) / float(len(pool))
        if fort >= 3 and art < 0.15 and tm < 1.5: continue
        tdf, fort, ed = _eff_def(pr, d_str, art)
        a_eff = s * 1.45 * tm
        if elev_pen and dirs: a_eff *= 0.9 ** (elev_pen / float(dirs))
        if a_eff < 2.2 * (ed + 1): continue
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
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + (pr.get("steel", 0) or 0) + (pr.get("oil", 0) or 0) + (pr.get("rare", 0) or 0)
        if p in caps: val += 50
        if p in (api.enemy_depots or {}): val += 30
        if ow == war: val += 20
        # a storm without preparation where the odds are overwhelming
        rush = light and s * tm >= 3.0 * (ed + 1)
        cands.append((score + 0.02 * val + 0.12 * dirs, p, pool, light, rush))
    cands.sort(key=lambda c: -c[0])
    for sc, p, pool, light, rush in cands:
        if light and light_n >= maxl: continue
        if not light and heavy_n >= maxh: continue
        ids = [u["id"] for u in pool if u["id"] not in busy]
        if len(ids) < 6 or len(ids) < 0.7 * len(pool): continue
        r = api.cmd("%s %s P%d" % ("move" if rush else "prepare", _csv(ids), p))
        if r.startswith("ok"):
            atks[str(p)] = {"ids": ids, "start": t, "launch": t if rush else None, "light": light}
            busy.update(ids)
            if light: light_n += 1
            else: heavy_n += 1
            api.count("assault_rush" if rush else "assault_prepared")

def _ops_run(api, m, byprov, uby, busy):
    # masses gathered in one province, prepared there and launched together (over land or sea)
    t = api.t
    ops = m.setdefault("sea", {})
    provs = api.provs
    own = api.owner_name or {}
    war = m.get("war")
    for tg, o in list(ops.items()):
        tgi = int(tg)
        pr = provs.get(tgi) or {}
        ids = [i for i in o["ids"] if i in uby]
        ow = own.get(tgi)
        live = bool(ow) and ow != api.me and _live(api, ow)
        won = pr.get("owner") == "me"
        if live and ow == war and o["ph"] == "gather": o["t"] = t
        done = won or len(ids) < 3 or t - o["t"] > 900
        if live and not (ow == war and o["ph"] == "gather"): done = True
        if (provs.get(o["st"]) or {}).get("owner") != "me" and o["ph"] != "go": done = True
        if won:
            api.count("op_won"); m["war_prog"] = m.get("war_prog", 0) + (0 if o.get("neu") else 1)
        if not done:
            ph = o["ph"]
            if ph == "gather":
                arr = [i for i in ids if uby[i]["prov"] == o["st"] and not uby[i]["path"]]
                if live: pass
                elif len(arr) >= 0.8 * len(ids) or (t - o["t"] > 160 and len(arr) >= 0.5 * len(ids) and len(arr) >= 6):
                    verb = "move" if o.get("neu") else "prepare"
                    r = api.cmd("%s %s P%d" % (verb, _csv(arr), tgi))
                    if r.startswith("ok"):
                        aset = set(arr)
                        _back(api, m, [i for i in ids if i not in aset])
                        o["ids"] = arr; ids = arr
                        o["ph"] = "go" if o.get("neu") else "prep"; o["pt"] = t
                        api.count("op_staged")
                    else:
                        done = True; api.count("op_prep_fail")
                elif t - o["t"] > 240:
                    done = True
            elif ph == "prep":
                k = float(len(ids))
                avgb = sum(uby[i].get("bonus", 0) for i in ids) / k
                avgr = sum(uby[i].get("rdy", 0) for i in ids) / k
                wait = t - o["pt"]
                if ((avgb >= 45 and avgr >= 65) and (wait >= 72 or _stock_ok(api, [o["st"]]))) or wait >= 96:
                    e = api.enemy.get(tgi) or {}
                    d = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.15)
                    _, _, ed = _eff_def(pr, d, 0.1)
                    a = sum(uby[i]["str"] for i in ids) * (0.4 + 0.006 * avgr) * (1 + avgb / 100.0) * _tm_for(api, ow)
                    if a < 1.4 * ed:
                        done = True; api.count("op_called_off")
                    else:
                        api.cmd("move %s P%d" % (_csv(ids), tgi))
                        o["ph"] = "go"; o["pt"] = t
                        api.count("op_launched")
            else:
                if o.get("land"):
                    ids = _press(api, m, ids, tgi, byprov, uby, busy)
                    s = sum(uby[i]["str"] for i in ids)
                    e = api.enemy.get(tgi) or {}
                    lost = t - o["pt"] > 48 and s < 0.8 * (e.get("str", 0) or 0)
                    if len(ids) < 3 or t - o["pt"] > 420 or lost:
                        done = True; api.count("op_failed")
                else:
                    avs = sum(uby[i]["str"] for i in ids) / float(len(ids))
                    if t - o["pt"] > 300 or avs < 35:
                        done = True; api.count("op_failed")
        if done:
            _back(api, m, ids)
            del ops[tg]; continue
        o["ids"] = ids
        busy.update(ids)

def _land_ops(api, m, uby, busy):
    t = api.t
    war = m.get("war")
    if not war or t % 12 != 0: return
    pa = (api.pacts or {}).get(war)
    if _live(api, war):
        en = pa.get("ends")
        if en is None or en - t > 100: return
    ops = m.setdefault("sea", {})
    nl = sum(1 for o in ops.values() if o.get("land"))
    nl += sum(1 for a in m.get("atk", {}).values() if not a.get("light"))
    maxl = _max_heavy(api)
    if nl >= maxl: return
    full = _realm_room(api) < 1
    provs = api.provs
    own = api.owner_name or {}
    cp = None
    for q in (api.enemy_capitals or {}).values():
        if own.get(q) == war: cp = provs.get(q)
    tm = _tm_for(api, war)
    used = {}
    for o in ops.values(): used[o["st"]] = used.get(o["st"], 0) + len(o["ids"])
    cands = []
    for p, f in own.items():
        if f != war or str(p) in ops or str(p) in m.get("atk", {}): continue
        pr = provs.get(p)
        if not pr or pr.get("owner") == "me": continue
        if full and pr is not cp and p not in (api.enemy_depots or {}): continue
        adj = [n for n in pr.get("nbrs", []) if (provs.get(n) or {}).get("owner") == "me"
               and (provs.get(n) or {}).get("supplied")]
        if not adj: continue
        e = api.enemy.get(p)
        d = ((e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)) if e else 200.0
        _, _, ed = _eff_def(pr, d, 0.1)
        river = set(pr.get("river") or [])
        sea = set(pr.get("sea") or [])
        def cost(n):
            q = provs.get(n) or {}
            return ((1 if n in river else 0) + (1 if n in sea else 0)
                    + 0.5 * max(0, (pr.get("elev", 0) or 0) - (q.get("elev", 0) or 0))
                    + (1 if q.get("harsh") else 0) + used.get(n, 0) / 100.0
                    + (0.5 if (q.get("stock", 0) or 0) < 60 else 0))
        st = min(adj, key=cost)
        ed *= 1.0 + 0.3 * cost(st)
        n = int(2.2 * ed / (100.0 * tm)) + 6
        v = (pr.get("y", 0) or 0) + (4 if pr.get("city") else 0) + 1.5 * len(adj) - ed / 400.0
        if p in (api.enemy_depots or {}): v += 30
        if cp:
            v -= 0.25 * math.sqrt(((pr.get("x", 0) or 0) - (cp.get("x", 0) or 0)) ** 2 +
                                  ((pr.get("y0", 0) or 0) - (cp.get("y0", 0) or 0)) ** 2)
            if pr is cp: v += 50
        cands.append((v, p, st, max(12, n)))
    if not cands: return
    cands.sort(key=lambda c: -c[0])
    pool = [u for u in api.units if _free(u, busy) and (u.get("rdy", 0) or 0) >= 50]
    for v, p, st, n in cands:
        if nl >= maxl: break
        if n > 190: continue
        # one province feeds only so many: do not pile every column onto the same stage
        if used.get(st, 0) + n > 240: continue
        av = _near(api, [u for u in pool if u["id"] not in busy], st)
        if len(av) < n:
            api.count("op_too_few"); continue
        ids = [i for _, i in av[:n]]
        away = [i for i in ids if uby[i]["prov"] != st]
        here = [i for i in ids if uby[i]["prov"] == st]
        r = api.cmd("move %s P%d" % (_csv(away), st)) if away else "ok"
        if r.startswith("ok"):
            if here: api.cmd("hold " + _csv(here))
            busy.update(ids)
            ops[str(p)] = {"ids": ids, "st": st, "ph": "gather", "t": t, "neu": False, "land": True}
            used[st] = used.get(st, 0) + n
            nl += 1
            api.count("op_land")

def _sea_ops(api, m, byprov, uby, busy):
    t = api.t
    if t < 3000 or not api.transport_speed: return
    ops = m.setdefault("sea", {})
    nsea = sum(1 for o in ops.values() if not o.get("land"))
    if t % 24 != 12 or nsea >= 8 or _realm_room(api) < 1: return
    provs = api.provs
    own = api.owner_name or {}
    ov = api.overseas or {}
    if not ov: return
    sea = api.sea or {}
    war = m.get("war")
    over = (api.people or {}).get("over", 0) or 0
    zmap = {}
    for i, pr in provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied"): continue
        for z in pr.get("coast") or []:
            zmap.setdefault(z, []).append(i)
    if not zmap: return
    cands = []
    for p in ov:
        if str(p) in ops or str(p) in m.get("atk", {}) or str(p) in m.get("claim", {}): continue
        pr = provs.get(p)
        if not pr: continue
        ow = own.get(p)
        neu = False
        if ow:
            if ow != war or _live(api, ow): continue
            tm = _tm_for(api, ow)
            e = api.enemy.get(p)
            d = ((e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)) if e else 500.0
        elif pr.get("owner") == "neutral":
            if pr.get("harsh") or over > 0.15 or p in api.enemy: continue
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
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + (20 if ow else 0) - ed / 200.0
        if p in (api.enemy_depots or {}): val += 30
        n = int(3.0 * ed / (100.0 * tm * 0.7)) + 6
        # a landing that would need more than this is left alone
        if n > 120: continue
        n = max(8, n)
        cands.append((val, p, st[1], n, neu))
    if not cands: return
    cands.sort(key=lambda c: -c[0])
    pool = [u for u in api.units if _free(u, busy) and (u.get("rdy", 0) or 0) >= 50]
    k = 0
    for val, p, stg, n, neu in cands:
        if nsea >= 8 or k >= 3: break
        av = _near(api, [u for u in pool if u["id"] not in busy], stg)
        if len(av) < n: break
        ids = [i for _, i in av[:n]]
        away = [i for i in ids if uby[i]["prov"] != stg]
        r = api.cmd("move %s P%d" % (_csv(away), stg)) if away else "ok"
        if r.startswith("ok"):
            here = [i for i in ids if uby[i]["prov"] == stg]
            if here: api.cmd("hold " + _csv(here))
            busy.update(ids)
            ops[str(p)] = {"ids": ids, "st": stg, "ph": "gather", "t": t, "neu": neu}
            k += 1; nsea += 1
            api.count("op_sea")

def _stop_expand(api, m):
    # free land taken now would use up the room kept for the enemy's provinces
    if api.t % 24 != 0 and m.get("se"): return
    m["se"] = 1
    if ((api.people or {}).get("over", 0) or 0) < 0.4: return
    ids = [u["id"] for u in api.units if u.get("expand")]
    if ids:
        r = api.cmd("front " + _csv(ids))
        if r.startswith("ok"): api.count("expand_stopped", len(ids))

def _held(m):
    s = set()
    for key in ("atk", "sea", "claim"):
        for a in m.get(key, {}).values(): s.update(a["ids"])
    return s

def tick(api):
    m = api.mem
    byprov = {}; uby = {}
    for u in api.units:
        byprov.setdefault(u["prov"], []).append(u); uby[u["id"]] = u
    try:
        _war(api, m)
    except Exception:
        api.count("war_err")
    try:
        _diplo(api, m)
    except Exception:
        api.count("diplo_err")
    try:
        _market(api, m)
    except Exception:
        api.count("mkt_err")
    try:
        _refit(api, m, _held(m))
    except Exception:
        api.count("refit_err")
    try:
        _research(api, m)
    except Exception:
        api.count("res_err")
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
        _frontworks(api, m)
    except Exception:
        api.count("fwork_err")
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
    inatk = _held(m)
    try:
        _stop_expand(api, m)
    except Exception:
        api.count("exp_err")
    try:
        _garrison(api, m, inatk)
    except Exception:
        api.count("gar_err")
    try:
        _demob(api, m, inatk)
    except Exception:
        api.count("demob_err")
    try:
        _trim(api, m, inatk, neut)
    except Exception:
        api.count("trim_err")
    explore_ids = []; front_ids = []
    any_front = None
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("front") and not u.get("expand") and u["type"] != "mil" and any_front is None: any_front = u["id"]
        if u["id"] in inatk: continue
        if u.get("front") or u.get("expand") or u.get("explore") or u.get("garrison"): continue
        if u["path"] or u.get("plan", -1) != -1: continue
        if u["state"] == "refitting": continue
        if u["type"] == "rec":
            if api.unexplored: explore_ids.append(u["id"])
            continue
        front_ids.append(u["id"])
    if explore_ids: api.cmd("explore " + _csv(explore_ids))
    # the line stays thin enough for its stores to fill; the rest waits one step behind
    fmax = 50 if (m.get("war") or api.wars) else 40
    if front_ids:
        r = api.cmd("front %s max%d" % (_csv(front_ids), fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    elif m.get("fmax") != fmax and any_front is not None:
        r = api.cmd("front %d max%d" % (any_front, fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    busy = set(inatk)
    try:
        _ops_run(api, m, byprov, uby, busy)
    except Exception:
        api.count("oprun_err")
    try:
        _claims(api, m, uby, busy)
    except Exception:
        api.count("claim_err")
    if api.enemy:
        try:
            _attacks(api, m, byprov, uby, busy)
        except Exception:
            api.count("atk_err")
    try:
        _land_ops(api, m, uby, busy)
    except Exception:
        api.count("landop_err")
    try:
        _sea_ops(api, m, byprov, uby, busy)
    except Exception:
        api.count("sea_err")
    try:
        _grab_empty(api, m, byprov, busy)
    except Exception:
        api.count("grab_err")
```
