The last war was limited by money. Upkeep took 1.19M of the 1.50M res earned, research got 81k, and scholars waited for res on 3133 ticks. Matchlock came in 1905 and rifling in 1970.

Causes I see, and the changes:
- 873 development levels were bought, but my land averages about 14 thousand people a province and a level needs 50 thousand to work. Most of those levels probably cost upkeep for a tenth of their yield. Development now needs the people to work it, and infrastructure needs people or a use.
- 68k steel and 40k oil lay idle at the end. Surplus steel, oil and rare is now sold daily while the price is fair.
- Only 8 of 105 assaults on me succeeded, so the army can be leaner. Unit upkeep shares are lower, and in peace a slow trim runs while a discovery is being saved for.
- 195k manpower was unused. Conscription research moves back, and light service comes sooner.
- Assaults at strength ratio 1-2 won 62 of 70, so the attack thresholds are slightly lower.
- No discovery is begun that cannot finish before the end, and the saving reserve is dropped in the last days.

War choice, landings, garrisons, diplomacy and scheduled calls stay as they were.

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
SIDE = set(["galleys", "masonry", "dragoons", "grenadiers", "ships_of_the_line",
            "field_engineering", "ironclads", "dreadnoughts", "submarines", "carriers", "contraception",
            "bombers", "flight", "anti_tank_guns"])
# these seep in from abroad or bring little: last choice inside their age
LATE = set(["hillmen", "castles", "stirrup"])

RES_ORDER = ["farming", "staffwork", "inf.protection", "industry", "art.weapons", "medicine",
             "logistics", "inf.weapons", "discipline", "drill", "hvt.weapons", "hvt.protection", "arm.weapons",
             "conscription", "mining", "drilling",
             "refining", "fieldworks", "art.protection", "grn.weapons", "art.mobility", "inf.mobility",
             "cav.mobility", "grn.protection", "cav.weapons", "atg.weapons"]
SKIP_LINES = ("eng.", "rec.", "shp.", "sub.", "cvn.", "ftr.", "bmr.")

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
TMULT = [1.0, 1.0, 1.0, 1.4, 2.2, 3.2, 4.0]

MAXU = 20000
MAXDEP = 80
END = 57600
HANDS = 50.0      # thousand people that one level of development needs
CALLS_AT = [7000, 14000, 20500, 26000, 32000, 38000, 44000, 50000]

def _ageidx(api):
    try: return AGES.index(api.age)
    except Exception: return 0

def _afford(api, cost):
    if not cost: return False
    st = api.stock
    for k, v in cost.items():
        if st.get(k, 0) < v: return False
    return True

def _dneed(api, m):
    if api.t < 48 or api.t > END - 2500: return 0
    return min(80000, m.get("disc_need", 0) or 0)

def _dweight(api, d):
    yr = api.year or 0
    if d == "sailing": return 0.35 if yr >= 1180 else 1.2
    if d == "navigation": return 0.35 if yr >= 1430 else 1.0
    if d == "galleys" and yr >= 1000: return 0.5
    if d in CRIT: return 0.3
    if d in LATE: return 3.0
    if d in SIDE: return 1.6
    return 1.0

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
        # nothing that cannot be finished and used before the end
        if api.t > 40000 and api.t + h > END - 600: continue
        rank = DISC.index(d) if d in DISC else len(DISC)
        cands.append((h * _dweight(api, d) * (1.0 + 0.008 * rank), d, tr))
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
            if (d in CRIT or d in ("sailing", "navigation")) and rn - res < 15 * gross:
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
    else:
        m["disc_need"] = 0
    return True

def _research(api, m):
    if len(api.research) >= 2: return
    busy = set(r[0] for r in api.research)
    want = _discover(api, busy, m)
    if len(busy) >= 2: return
    if api.t > END - 1500: return
    tl_all = api.tech or {}
    nup = sum(1 for b in busy if b in tl_all)
    if nup >= 1: return
    if want and api.stock.get("res", 0) < 700 + _dneed(api, m): return
    lines = list(RES_ORDER) + sorted(k for k in tl_all.keys() if k not in RES_ORDER)
    for line in lines:
        if line.startswith(SKIP_LINES): continue
        tl = tl_all.get(line)
        if not tl or line in busy or tl.get("status") != "open": continue
        c = tl.get("cost")
        if c and _afford(api, c) and api.stock.get("res", 0) - c.get("res", 0) > 200 + _dneed(api, m):
            r = api.cmd("research " + line)
            if r.startswith("ok"):
                busy.add(line)
                return

def _market(api, m):
    if api.t % 24 != 18 or not api.met: return
    mk = api.market or {}
    # sell what piles up unused; bigger lots while the price is good
    # (every 'keep' lies above the buying limits below, so nothing is bought and sold in circles)
    for g, keep in (("steel", 6000), ("oil", 3500), ("rare", 1500), ("coal", 5000), ("rubber", 2500)):
        have = api.stock.get(g, 0)
        if have < keep + 200: continue
        d = mk.get(g) or {}
        sp = d.get("sell_price", 0) or 0
        if sp < 1.3: continue
        lot = 1500 if sp > 4 else (800 if sp > 2.5 else 400)
        n = int(min(lot, have - keep))
        r = api.cmd("sell %s %d" % (g, n))
        if r.startswith("ok"): api.count("sell_" + g)
    res = api.stock.get("res", 0)
    dn = _dneed(api, m)
    # steel holds up infrastructure, refits and guns: buy it early when short
    if api.stock.get("steel", 0) < 400 and res > 2500 + dn and _ageidx(api) >= 1:
        st = (mk.get("steel") or {}).get("stock", 0) or 0
        n = int(min(st * 0.6, 300, (res - dn) / 60.0))
        if n >= 10:
            r = api.cmd("buy steel %d" % n)
            if r.startswith("ok"):
                api.count("buy_steel_short")
                res = api.stock.get("res", 0)
    if res < 20000 + dn: return
    rich = res > 100000 + dn
    wants = (("steel", 5000 if rich else 3000), ("rare", 1200 if rich else 500), ("coal", 4000),
             ("oil", 3000 if rich else 1500), ("rubber", 600))
    for g, lim in wants:
        if api.stock.get(g, 0) >= lim: continue
        d = mk.get(g) or {}
        st = d.get("stock", 0) or 0
        if st < 20: continue
        n = int(min(st * (0.9 if rich else 0.6), lim - api.stock.get(g, 0), res / 40.0))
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
    if api.t < 72 or api.t % 12 != 6 or api.t > END - 1500: return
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
    coal = api.stock.get("coal", 0)
    devok = api.t - m.get("nocoal_t", -9999) >= 48
    rsv = 350 + dn
    known = set(api.known or []) | set(api.practice or [])
    # steam, fertiliser and the green revolution reach the land only over its roads
    landworks = bool(known & set(["steam_power", "fertiliser", "green_revolution"]))
    for p in (eco.get("provs") or []):
        pid = p.get("prov")
        listed.add(pid)
        if n >= maxw: break
        if pid in busyp: continue
        if atwar and pid in border: continue
        pr = api.provs.get(pid) or {}
        if not pr.get("supplied", True): continue
        integ = pr.get("integ")
        if integ is not None and integ < 0.4: continue
        ppl = pr.get("people") or 0
        dev = p.get("dev", 0) or 0
        infra = p.get("infra", 0) or 0
        room = p.get("room", 0) or 0
        hands = ppl >= HANDS * (dev + 1)      # people enough to work the next level
        if not hands: api.count("dev_no_hands")
        dc = p.get("dev_cost") or {}
        if devok and hands and dev + 1 <= room and dev < 6 \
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
        useful = (hands and dev + 1 > room) or (landworks and infra < 2 and ppl >= 40) or \
                 (infra < 1 and pid in (api.depots or {}))
        if infra < 3 and useful:
            if _cost_ok(api, p.get("infra_cost"), rsv):
                r = api.cmd("build P%d" % pid)
                if r.startswith("ok"):
                    api.count("build"); n += 1; busyp.add(pid)
                elif "res" in r and "need" in r:
                    return
    if n >= maxw or res < 1500 + dn or api.stock.get("steel", 0) < 40: return
    cands = []
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or i in listed or i in busyp: continue
        if not pr.get("supplied") or pr.get("harsh"): continue
        if atwar and i in border: continue
        ppl = pr.get("people") or 0
        if ppl < (40 if landworks else HANDS): continue
        cands.append((ppl, i))
    cands.sort(key=lambda c: -c[0])
    for _, i in cands[:8]:
        if n >= maxw or api.stock.get("steel", 0) < 30: break
        if api.stock.get("res", 0) < 500 + dn: break
        r = api.cmd("build P%d" % i)
        if r.startswith("ok"):
            api.count("build_new"); n += 1
        else:
            break

def _roads(api, m):
    if api.t < 200 or api.t % 48 != 42 or api.t > END - 1500: return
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
        if api.t - fail.get(key, -99999) < 6000: continue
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
    lv = pe.get("levy") or {}
    lcap = lv.get("cap")
    if lcap:
        # age of nations: the service policy caps the army; step up as the cap binds, never back down
        share = lv.get("share", 0) or 0
        cur = pol.get("service")
        if cur == "light" and share > 0.6 * lcap: want.append(("service", "standard"))
        elif cur == "standard" and share > 0.75 * lcap: want.append(("service", "mass"))
    elif api.mp < 3000 + 3 * nu:
        want.append(("service", "standard"))
    elif api.mp > 10000 + 10 * nu and api.t > 3000:
        want.append(("service", "light"))
    rest = len(pe.get("restless") or [])
    if pol.get("rule") != "autonomy" and (_ageidx(api) >= 2 or rest >= 4):
        want.append(("rule", "autonomy"))
    known = set(api.known or [])
    for area, ch in want:
        if pol.get(area) == ch: continue
        if ch not in (cc.get(area) or []): continue
        if area == "settle" and "sanitation" not in known: continue
        r = api.cmd("policy %s %s" % (area, ch))
        if r.startswith("ok"): api.count("policy_" + area + "_" + ch)

def _levy_room(api):
    # how many more units the service policy allows; large when there is no cap yet
    pe = api.people or {}
    lv = pe.get("levy") or {}
    cap = lv.get("cap")
    if not cap: return 100000
    share = lv.get("share", 0) or 0
    ppl = pe.get("people", 0) or 0
    if ppl <= 0: return 100000
    intr = 0
    try: intr = int((api.budget or {}).get("in_training", 0) or 0)
    except Exception: intr = 0
    return int((cap - share) * ppl / 100.0) - intr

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
    room = _levy_room(api)
    if room <= 0:
        api.count("rec_levy_block"); return
    can = set(api.can_raise or [])
    dn = _dneed(api, m)
    gm = m.get("gmil", 0) or 0
    if gm > 0 and "mil" in can and len(api.units) < MAXU + 3000:
        c = api.unit_costs.get("mil") or {}
        cr = max(1.0, float(c.get("res", 4) or 4))
        cm = max(1.0, float(c.get("mp", 5) or 5))
        n = int(min(gm, 500, room, (api.stock.get("res", 0) - 200 - dn) / cr, (api.mp - 50) / cm))
        k = 0
        if n >= 1:
            r = api.cmd("recruit mil %d" % n)
            if r.startswith("ok"): k = n
        m["gmil"] = gm - k
        room -= k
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
    war = bool(api.wars) or bool(m.get("war"))
    if war: tgt = min(MAXU, int(tgt * 1.3))
    tgt = min(MAXU + 1500, tgt + (m.get("ngar", 0) or 0))
    if nu >= tgt and nu >= floor:
        api.count("rec_target_block"); return
    bank = api.stock.get("res", 0)
    share = 0.34 if expanding else 0.23
    if _ageidx(api) >= 3: share = max(share, 0.31)
    if war: share += 0.10
    if dn > 0: share -= 0.10
    if bank > 30000 + dn: share = max(share, 0.45)
    if bank > 100000 + dn: share = 0.60
    if bank > 500000 + dn: share = 0.90
    if nu >= floor:
        if t > 48 and net <= max(2, 0.08 * gross) and bank < 30000 + dn: api.count("rec_net_block"); return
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
    reserve = 30 + (150 if t > 200 else 0) + dn
    if nu < floor: reserve = 30      # a bare border comes before the scholars
    mpres = 20 + 0.05 * nu
    built = 0
    cap = 12
    if _ageidx(api) >= 3 and bank > 4000 + dn: cap = 24
    if bank > 20000 + dn: cap = 40
    if bank > 200000: cap = 80
    cap = min(cap, room)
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
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u.get("garrison"): continue
        if u["id"] in inatk: continue
        if u["type"] not in ("mil", "inf", "cav", "mtn", "mot"): continue
        if not u.get("front") or u.get("expand"): continue
        if u["prov"] in border or u.get("fighting"): continue
        if u["state"] in ("assault", "moving", "preparing", "refitting", "routing", "shaken"): continue
        pri = (0 if u["type"] == "mil" else (1 if u["type"] == "cav" else 2), u.get("xp", 0) or 0,
               -(u.get("str", 0) or 0))
        cands.append((pri, u["id"]))
    cands.sort()
    want = min(G - have, 1500)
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
    ngar = m.get("ngar", 0) or 0
    tgt = _target(api, expanding) + ngar
    b = api.budget or {}
    net = b.get("net", api.income) or 0
    gross = b.get("income", 0) or 0
    bank = api.stock.get("res", 0)
    lean = 16 * len(api.border or {}) + ngar + 100
    if net < 0 and bank < 20000:
        excess = min(300, max(nu - tgt, int(nu * 0.03)))
        api.count("trim_broke")
    elif _dneed(api, m) > 0 and net < 0.12 * gross and nu > lean:
        # the army eats what the scholars wait for: shrink it slowly, never below a held border
        excess = min(40, max(1, int(nu * 0.01)), nu - lean)
        api.count("trim_saving")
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
        r = api.cmd("disband " + ",".join(str(i) for i in ids))
        if r.startswith("ok"): api.count("disbanded", len(ids))

def _refit(api, m, inatk):
    res = api.stock.get("res", 0) - _dneed(api, m)
    if res < 400: return
    if api.t % 12 != 0 and res < 20000: return
    lim = min(2000, 40 + int(res // 2000))
    ids = []
    for u in api.units:
        if not u.get("old") or u.get("fighting") or u["id"] in inatk: continue
        if u["type"] not in ("art", "grn", "inf", "cav", "mtn", "arm", "mil", "mec", "atg", "rkt", "hvt", "mot"): continue
        if u.get("can_refit") is False: continue
        if u["state"] in ("routing", "shaken", "refitting", "moving", "assault", "preparing"): continue
        ids.append(u["id"])
        if len(ids) >= lim: break
    if ids:
        r = api.cmd("refit " + ",".join(str(i) for i in ids))
        if r.startswith("ok"): api.count("refit_ok")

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
        big = res > 100000
        for f in met:
            if f in outt or f == war: continue
            done = False
            # plenty of coal and little steel: swap one for the other
            if api.stock.get("coal", 0) > 3000 and api.stock.get("steel", 0) < 500 and not big:
                api.cmd("offer %s trade 400 coal for 100 steel" % f)
                continue
            if not big:
                for k in ("rubber", "rare", "oil", "steel"):
                    lim = 300 if k == "rare" else 600
                    if k == "rubber": lim = 2000
                    if api.stock.get(k, 0) > lim + 200:
                        n = 150 if k == "rare" else 250
                        api.cmd("offer %s trade %d %s for %d res" % (f, n, k, 200 if k == "rare" else 250))
                        done = True
                        break
            if done: continue
            if res > 8000 + _dneed(api, m):
                pay = 600
                if res > 50000: pay = 3000
                if res > 300000: pay = 15000
                if res > 1000000: pay = 40000
                if big:
                    lims = (("steel", 5000), ("rare", 1200), ("coal", 3000), ("oil", 3000))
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
    if t < 1500 or t % 24 != 0: return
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
        # a war with no land front must show a landing soon, or give up its place
        patience = 1100 if adj.get(war, 0) > 0 else 700
        if t - m.get("war_chk", t) >= patience:
            if m.get("war_prog", 0) == 0:
                api.count("war_stalled" if adj.get(war, 0) > 0 else "war_stalled_sea")
                m["war"] = None; m["war_end"] = t
                m.setdefault("stalled", {})[war] = t
                api.cmd("offer %s pact" % war)
                return
            m["war_chk"] = t; m["war_prog"] = 0
        return
    if t - m.get("war_end", -9999) < 72: return
    if api.stock.get("res", 0) < 2000: return
    pe = api.people or {}
    nprov = pe.get("provinces", 0) or 0
    if (pe.get("over", 0) or 0) > 0.6 or len(pe.get("restless") or []) > max(40, 0.15 * nprov):
        api.count("war_wait_over"); return
    b = api.budget or {}
    if (b.get("net", api.income) or 0) < 0 and api.stock.get("res", 0) < 20000:
        api.count("war_wait_net"); return
    brd = []; total = 0.0
    for u in api.units:
        if u.get("dom", 0) != 0 or u["type"] == "rec" or u.get("garrison"): continue
        total += u["str"]
        if u["prov"] in border: brd.append(u.get("rdy", 0))
    if brd and sum(brd) / len(brd) < 45:
        api.count("war_wait_rdy"); return
    mine = total * 0.6
    stalled = m.get("stalled") or {}
    best = None
    for f in set(list(adj.keys()) + list(sea.keys())):
        a = adj.get(f, 0); s = sea.get(f, 0)
        if a + s < 1: continue
        if t - stalled.get(f, -99999) < 4000: continue
        e = es.get(f, 0)
        pw = (api.powers or {}).get(f) or {}
        land = pw.get("land", 0) or 0
        mult = _tm_for(api, f)
        if a == 0 and mult < 2.0: continue
        if mine * mult < 1.25 * (e + 1): continue
        sc = (land + 5 * a + 2 * s) / (e + 50.0) * mult
        # armies of a faction seen only across water are mostly unknown: do not mistake that for weakness
        if a == 0: sc *= 0.3
        if best is None or sc > best[0]: best = (sc, f, a + s)
    if not best:
        api.count("war_no_target"); return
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
    if _pact_live((api.pacts or {}).get(war)): return
    own = api.owner_name or {}
    border = api.border or {}
    sent = 0
    seen = set()
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            if n in seen or own.get(n) != war or n in api.enemy: continue
            here = [u for u in byprov.get(p, []) if u["id"] not in busy and u.get("dom", 0) == 0
                    and not u.get("garrison")
                    and u["type"] not in ("rec", "mil") and u["str"] >= 60 and not u["path"]
                    and u.get("rdy", 0) >= 35
                    and u["state"] not in ("routing", "shaken", "refitting")]
            if len(here) < 6: continue
            seen.add(n)
            here.sort(key=lambda u: -u["str"])
            ids = [u["id"] for u in here[:4]]
            r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), n))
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
        if not ow or ow == api.me or _pact_live(pacts.get(ow)): continue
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
                if a_str < 1.5 * (ed + 1): ok = False
            if ok:
                api.cmd("move %s P%d" % (",".join(str(i) for i in ids), tgi))
                a["launch"] = t
                api.count("assault_launched")
            else:
                api.count("assault_called_off")
                if ids: api.cmd("front " + ",".join(str(i) for i in ids))
                del atks[tg]
    maxa = min(40, 4 + len(api.units) // 200)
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
        if a_eff < 1.75 * (ed + 1): continue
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
        val = (pr.get("y", 0) or 0) + 3 * (1 if pr.get("city") else 0) + (pr.get("steel", 0) or 0) \
              + (pr.get("oil", 0) or 0) + (pr.get("rare", 0) or 0)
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
            api.count("sea_won"); m["war_prog"] = m.get("war_prog", 0) + (0 if o.get("neu") else 1)
        if not done:
            ph = o["ph"]
            if ph == "gather":
                arr = [i for i in ids if uby[i]["prov"] == o["st"] and not uby[i]["path"]]
                if len(arr) >= 0.8 * len(ids) or (t - o["t"] > 160 and len(arr) >= max(6, 0.5 * len(ids))):
                    if o.get("neu"):
                        r = api.cmd("move %s P%d" % (",".join(str(i) for i in arr), tgi))
                    else:
                        r = api.cmd("prepare %s P%d" % (",".join(str(i) for i in arr), tgi))
                    if r.startswith("ok"):
                        sarr = set(arr)
                        rest = [i for i in ids if i not in sarr]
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
        r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), stg))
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
        sc.append((v - 0.004 * d + (0 if adj else 0.5), i))
    sc.sort(key=lambda s: -s[0])
    return [i for _, i in sc[:k]]

def _call_home(api, m):
    done = m.setdefault("called", [])
    for h in CALLS_AT:
        if api.t >= h and h not in done:
            done.append(h)
            if (api.calls_left or 0) > 0:
                pe = api.people or {}
                lv = pe.get("levy") or {}
                b = api.budget or {}
                why = "Scheduled check at hour %d, year %s, age %s: provinces %s, over %.2f, restless %d, income %.0f, upkeep units %.0f works %.0f, net %.0f, war %s, units %d, levy share %s cap %s, discovery %s, saving for %.0f." % (
                    api.t, api.year, api.age, pe.get("provinces"), pe.get("over", 0) or 0,
                    len(pe.get("restless") or []), b.get("income", 0) or 0, b.get("upkeep_units", 0) or 0,
                    b.get("upkeep_works", 0) or 0, b.get("net", 0) or 0, m.get("war"),
                    len(api.units), lv.get("share"), lv.get("cap"), api.discovery, m.get("disc_need", 0) or 0)
                if api.call_home(why[:400]): api.count("call_home")
            return

def _safe(api, name, fn, *args):
    try:
        fn(*args)
    except Exception:
        api.count(name)

def tick(api):
    m = api.mem
    byprov = {}; uby = {}
    for u in api.units:
        byprov.setdefault(u["prov"], []).append(u); uby[u["id"]] = u
    _safe(api, "war_err", _war, api, m, byprov)
    _safe(api, "diplo_err", _diplo, api, m)
    _safe(api, "mkt_err", _market, api, m)
    _safe(api, "res_err", _research, api, m)
    _safe(api, "pol_err", _policies, api, m)
    try:
        _depots(api, m)
    except Exception:
        m["dep_save"] = False
        api.count("dep_err")
    if not m.get("dep_save"): _safe(api, "eco_err", _economy, api, m)
    _safe(api, "road_err", _roads, api, m)
    neut = _neutrals(api, m)
    if not m.get("dep_save"): _safe(api, "shp_err", _ships, api, m)
    _safe(api, "rec_err", _recruit, api, m, neut)
    inatk = set()
    for a in m.get("atk", {}).values(): inatk.update(a["ids"])
    for a in m.get("sea", {}).values(): inatk.update(a["ids"])
    _safe(api, "gar_err", _garrison, api, m, inatk)
    _safe(api, "trim_err", _trim, api, m, inatk, neut)
    _safe(api, "refit_err", _refit, api, m, inatk)
    expanding = bool(api.neutral_border or neut)
    exp_ids = []; front_ids = []; explore_ids = []
    any_front = None
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
        if u.get("front") and not u.get("expand") and any_front is None: any_front = u["id"]
        if u["id"] in inatk: continue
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
    fmax = 70 if (m.get("war") or api.wars) else 40
    if _ageidx(api) >= 4: fmax = 110 if (m.get("war") or api.wars) else 80
    if api.t < 1500: fmax = 0
    if front_ids:
        r = api.cmd("front %s max%d" % (",".join(str(i) for i in front_ids), fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    elif m.get("fmax") != fmax and any_front is not None:
        r = api.cmd("front %d max%d" % (any_front, fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    busy = set(inatk)
    if api.t >= 150 and api.enemy:
        _safe(api, "atk_err", _attacks, api, m, byprov, uby, busy)
    _safe(api, "sea_err", _sea_ops, api, m, byprov, uby, busy)
    _safe(api, "strike_err", _strikes, api, m)
    _safe(api, "grab_err", _grab_empty, api, m, byprov, busy)
    _safe(api, "call_err", _call_home, api, m)
```

```feedback
The review gives upkeep as one total for the whole war. Splitting it into units, distance, development, infrastructure and roads would have shown much sooner whether my towns or my army were eating the income. A line such as "development levels standing beyond the people who can work them: N, costing X res a day" would help too, as would a command to give up a level of development or infrastructure. api.economy rows could carry people and dev_hands, and the expected net gain of the next level. For discoveries, please show in the review the hours the discovery slot stood empty and why (no res, gate, nothing open), and the price paid for each. It is also unclear whether res_now rises as the calendar slows; stating the price a discovery would have in the next calendar band would make saving decisions much easier.
```
REVIEW: standard
