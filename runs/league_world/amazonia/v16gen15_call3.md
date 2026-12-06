Research is not actually stuck. Trebuchet and castles are running; the slots, not money, are the limit, and galleys, hillmen and stirrup come next. The real faults are three:

- **Supply loop.** Expand units march toward free land beyond Granada and run out of supply. The recall brings them home, then they get re-ordered to expand and walk straight back out. Fix: units recalled are put on the front for 600 h. Expansion is only ordered when free land actually touches my border.
- **Coal bottleneck.** Develop orders were refused 2,014 times for lack of coal, so the res pile cannot be spent. Fix: buy coal from partners with res via trade offers, and accept fair resource offers now that I am rich. After a coal refusal, develop attempts pause for a day.
- **Useless road commands.** 2,283 road orders were refused because the road already existed. Fix: stop retrying a stretch that was already refused.

```python
def _sig(z):
    if z < -30: return 0.0
    if z > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-z))

DISC = ["roads", "iron_working", "irrigation", "masonry", "horse_riding", "siege_engines", "crop_rotation",
        "trebuchet", "castles", "hillmen", "stirrup", "galleys", "pikes_crossbows",
        "banking", "steam_power", "railways",
        "gunpowder", "matchlock", "rifling", "steel_guns", "vaccination", "sanitation", "public_schooling",
        "fertiliser", "combustion", "machine_guns", "heavy_artillery", "field_engineering", "dragoons",
        "grenadiers", "tanks", "anti_tank_guns", "assault_rifles", "mechanisation", "green_revolution",
        "antibiotics", "rocket_artillery", "heavy_armour", "flight", "sailing", "jet_engines", "rocketry",
        "satellites", "composite_armour", "guided_weapons", "navigation"]

RES_ORDER = ["farming", "industry", "conscription", "staffwork", "medicine", "inf.protection", "art.weapons",
             "logistics", "discipline", "inf.weapons", "drill", "mining", "drilling",
             "refining", "fieldworks", "art.protection", "grn.weapons", "art.mobility", "inf.mobility",
             "cav.mobility", "grn.protection", "cav.weapons", "atg.weapons"]

AGES = ["ancient", "medieval", "gunpowder", "industrial", "great-war", "modern", "space"]
TMULT = [1.0, 1.0, 1.0, 1.3, 1.8, 2.2, 2.5]

MAXU = 30000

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
    res = api.stock.get("res", 0)
    names = list(DISC) + sorted(k for k in tree.keys() if k not in DISC)
    want = False
    api.mem["save_res"] = 0
    for d in names:
        tr = tree.get(d)
        if not tr or d in busy or tr.get("status") != "open": continue
        want = True
        rn = tr.get("res_now")
        if rn is None:
            rn = (tr.get("cost") or {}).get("res", 0)
        if res < rn + 5:
            api.count("disc_wait_res")
            api.mem["save_res"] = rn + 20
            return want
        r = api.cmd("research " + d)
        if r.startswith("ok"):
            busy.add(d); res -= rn
            api.count("disc_started")
            if len(busy) >= 2: return want
    return want

def _research(api):
    if len(api.research) >= 2:
        api.mem["save_res"] = 0
        return
    busy = set(r[0] for r in api.research)
    want = _discover(api, busy)
    if len(busy) >= 2: return
    tl_all = api.tech or {}
    nup = sum(1 for b in busy if b in tl_all)
    if want and nup >= 1: return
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

KEEP = {"steel": 600, "oil": 300, "rubber": 200, "rare": 80}

def _sell(api, m):
    if api.t % 24 != 12 or not api.met: return
    mk = api.market or {}
    for g, keep in KEEP.items():
        have = api.stock.get(g, 0)
        ex = int(have - keep)
        if ex < 20: continue
        d = mk.get(g) or {}
        sp = d.get("sell_price", 0) or 0
        if sp and sp < 3: continue
        n = min(ex, 250)
        r = api.cmd("sell %s %d" % (g, n))
        if r.startswith("ok"): api.count("sell_" + g)

def _market(api, m):
    if not api.met: return
    mk = api.market or {}
    res = api.stock.get("res", 0)
    if api.t % 12 == 6 and res > 3000 and api.stock.get("coal", 0) < 1500:
        d = mk.get("coal") or {}
        st = d.get("stock", 0) or 0
        bp = d.get("buy_price", 99) or 99
        if st >= 10 and bp < 30:
            n = int(min(st * 0.6, 800, (res - 2500) / max(bp, 1.0)))
            if n >= 5:
                r = api.cmd("buy coal %d" % n)
                if r.startswith("ok"): api.count("buy_coal")
    if api.t % 24 != 18: return
    res = api.stock.get("res", 0)
    if res < 20000: return
    for g, lim in (("steel", 1500), ("oil", 800), ("rare", 300), ("rubber", 400)):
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

def _coal_deals(api, m):
    # buy coal from partners with surplus res
    if api.t % 96 != 30: return
    if api.stock.get("res", 0) < 15000 or api.stock.get("coal", 0) > 3000: return
    outs = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "trade")
    for f in api.met or []:
        if f in outs: continue
        r = api.cmd("offer %s trade 500 res for 100 coal" % f)
        if r.startswith("ok"): api.count("coal_offer")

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

def _overloaded(api):
    for d in (api.depots or {}).values():
        cap = d.get("capacity", 30) or 30
        if (d.get("load", 0) or 0) > 0.85 * cap: return True
    return False

def _depots(api, m):
    m["dep_save"] = False
    if api.t < 24: return
    deps = api.depots or {}
    if not deps or len(deps) >= 22: return
    for d in deps.values():
        if (d.get("opens_in", 0) or 0) > 0: return
    if not _overloaded(api): return
    cost = api.depot_cost or 150
    if m.get("save_res"): return
    if api.stock.get("res", 0) < cost + 30:
        m["dep_save"] = True
        return
    if api.t % 24 != 6: return
    border = api.border or {}
    pts = []
    for p in deps:
        pr = api.provs.get(p)
        if pr: pts.append((pr.get("x", 0) or 0, pr.get("y0", 0) or 0))
    best = None
    for i, pr in api.provs.items():
        if pr.get("owner") != "me" or not pr.get("supplied") or pr.get("harsh"): continue
        if i in deps or i in border: continue
        risky = False
        for n in pr.get("nbrs", []):
            if n in border or api.provs.get(n, {}).get("owner") == "enemy": risky = True; break
        if risky: continue
        x = pr.get("x", 0) or 0; y = pr.get("y0", 0) or 0
        dmin = min(math.sqrt((x - a) ** 2 + (y - b) ** 2) for a, b in pts) if pts else 100
        sc = dmin * (1.6 if pr.get("city") else 1.0)
        if best is None or sc > best[0]: best = (sc, i)
    if best and best[0] > 10:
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
    if m.get("save_res"): return
    res = api.stock.get("res", 0)
    if res < 450: return
    eco = api.economy or {}
    works = eco.get("works") or []
    maxw = min(80, 4 + int(res // 1500))
    if len(works) >= maxw: return
    busyp = set(w[1] for w in works)
    border = api.border or {}
    atwar = bool(api.wars)
    n = len(works)
    listed = set()
    coal = api.stock.get("coal", 0)
    dev_ok = api.t >= m.get("dev_block", -1)
    for p in (eco.get("provs") or []):
        pid = p.get("prov")
        listed.add(pid)
        if n >= maxw: break
        if pid in busyp: continue
        if atwar and pid in border: continue
        pr = api.provs.get(pid) or {}
        if not pr.get("supplied", True): continue
        dc = p.get("dev_cost") or {}
        if dev_ok and (p.get("dev", 0) or 0) + 1 <= (p.get("room", 0) or 0) and (p.get("dev", 0) or 0) < 6 \
                and coal >= (dc.get("coal", 0) if isinstance(dc, dict) else 0) + 2:
            if _cost_ok(api, p.get("dev_cost"), 350):
                r = api.cmd("develop P%d" % pid)
                if r.startswith("ok"):
                    api.count("develop"); n += 1; busyp.add(pid)
                    coal = api.stock.get("coal", 0)
                    continue
                elif "coal" in r:
                    dev_ok = False; m["dev_block"] = api.t + 24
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
    skip = m.setdefault("road_skip", {})
    tg = [d for d in (api.depots or {}) if d != cap]
    tg += sorted((api.border or {}).keys())
    if not tg: return
    i0 = m.get("road_i", 0)
    done = 0; tries = 0
    for k in range(len(tg)):
        if done >= 4 or tries >= 8: break
        p = tg[(i0 + k) % len(tg)]
        if (cap, p) in built: continue
        if skip.get(kind + str(p), -1) > api.t: continue
        tries += 1
        r = api.cmd("%s P%d P%d" % (kind, cap, p))
        if r.startswith("ok"):
            done += 1; api.count("road_" + kind)
        else:
            skip[kind + str(p)] = api.t + 1500
    m["road_i"] = i0 + 4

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
    base = 60 * nb + 300
    if expanding: base += 300
    if api.t > 6000:
        bank = api.stock.get("res", 0)
        extra = min(bank / 250.0, api.mp / 25.0, 25000)
        base += int(extra)
    return max(60, min(MAXU, base))

def _recruit(api, m, neut):
    t = api.t
    if m.get("dep_save"): return
    if m.get("save_res"):
        api.count("rec_save_research"); return
    if (api.old_units or 0) > 50 and api.stock.get("res", 0) < 1500:
        api.count("rec_save_refit"); return
    b = api.budget or {}
    gross = b.get("income", 0) or 0
    uu = b.get("upkeep_units", 0) or 0
    net = b.get("net", api.income) or 0
    nu = len(api.units)
    border = api.border or {}
    floor = 20 + 6 * len(border)
    expanding = bool(api.neutral_border) and t < 20000
    tgt = _target(api, expanding)
    if api.wars or m.get("war"): tgt = min(MAXU, int(tgt * 1.3))
    if nu >= tgt and nu >= floor:
        api.count("rec_target_block"); return
    bank = api.stock.get("res", 0)
    share = 0.45 if expanding else 0.35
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
    can = set(api.can_raise or [])
    reserve = 300
    mpres = 20 + 0.05 * nu
    built = 0
    cap = 8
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

def _trim(api, m, inatk, neut):
    if api.t % 24 != 18 or api.t < 2000: return
    if api.wars or m.get("war"): return
    nu = len(api.units)
    expanding = bool(api.neutral_border) and api.t < 20000
    tgt = _target(api, expanding)
    if nu <= 1.6 * tgt: return
    excess = min(200, nu - int(1.3 * tgt))
    cands = []
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea"): continue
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
    res = api.stock.get("res", 0)
    if m.get("save_res"): return
    if res < 200: return
    if api.t % 12 != 0 and res < 20000: return
    rc = (api.refit_cost or {}).get("inf") or {}
    per = max(1.0, rc.get("res", 3) or 3)
    lim = int(min(2000, max(0, (res - 150) / per)))
    if lim < 1: return
    ids = []
    for u in api.units:
        if not u.get("old") or u.get("fighting") or u["id"] in inatk: continue
        if u["type"] not in ("art", "grn", "inf", "cav", "mtn", "arm", "mil", "mec", "atg", "rkt"): continue
        if not u.get("can_refit"): continue
        if u["state"] in ("routing", "shaken", "refitting", "moving", "assault", "preparing"): continue
        ids.append(u["id"])
        if len(ids) >= lim: break
    if ids:
        r = api.cmd("refit " + ",".join(str(i) for i in ids))
        if r.startswith("ok"): api.count("refit_ok")

def _recall(api, m, inatk):
    if api.t % 6 != 0: return
    own = [(i, pr) for i, pr in api.provs.items() if pr.get("owner") == "me" and pr.get("supplied")]
    if not own: return
    nox = m.setdefault("noexp", {})
    groups = {}
    for u in api.units:
        if u.get("dom", 0) != 0 or u.get("at_sea") or u["id"] in inatk: continue
        if u.get("supplied", True) or u["type"] == "rec": continue
        pr = api.provs.get(u["prov"]) or {}
        ow = pr.get("owner")
        if ow == "me": continue
        if (u.get("expand") or u.get("explore")) and ow == "neutral":
            continue  # taking free land, fine
        if u["path"] and not (u.get("expand") or u.get("front")) and str(u["id"]) in nox:
            continue  # already heading home
        groups.setdefault(u["prov"], []).append(u["id"])
    for p, ids in groups.items():
        pr = api.provs.get(p) or {}
        x = pr.get("x", 0) or 0; y = pr.get("y0", 0) or 0
        best = None
        for i, q in own:
            d = ((q.get("x", 0) or 0) - x) ** 2 + ((q.get("y0", 0) or 0) - y) ** 2
            if best is None or d < best[0]: best = (d, i)
        if best:
            r = api.cmd("move %s P%d" % (",".join(str(i) for i in ids), best[1]))
            if r.startswith("ok"):
                api.count("recalled", len(ids))
                for i in ids: nox[str(i)] = api.t + 600
    if api.t % 96 == 0:
        for k in [k for k, v in nox.items() if v < api.t]: del nox[k]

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
            res = api.stock.get("res", 0)
            for k, v in yg.items():
                if isinstance(k, str) and k[:1] == "P": ok = False; continue
                if k == "mp": ok = False
                elif k == "res":
                    if res < 5000 or v > max(3000, res * 0.05): ok = False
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
    gr = m.setdefault("greeted", [])
    for f in met:
        if f not in gr:
            gr.append(f)
            api.cmd("say %s Amazonia seeks peace and fair trade with its neighbours." % f)

def _war(api, m, byprov):
    t = api.t
    if t < 3000 or t % 24 != 0: return
    own = api.owner_name or {}
    border = api.border or {}
    adj = {}
    for p in border:
        pr = api.provs.get(p) or {}
        for n in pr.get("nbrs", []):
            f = own.get(n)
            if f and f != api.me:
                adj[f] = adj.get(f, 0) + 1
    es = {}
    for p, e in api.enemy.items():
        f = own.get(p)
        if f: es[f] = es.get(f, 0) + (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
    war = m.get("war")
    if war:
        a = adj.get(war, 0)
        if a == 0:
            api.count("war_won_or_ended")
            m["war"] = None; m["war_end"] = t; return
        if t - m.get("war_chk", t) >= 2000:
            if m.get("war_prog", 0) == 0:
                api.count("war_stalled")
                m["war"] = None; m["war_end"] = t
                api.cmd("offer %s pact" % war)
                return
            m["war_chk"] = t; m["war_adj"] = a; m["war_prog"] = 0
        return
    if t - m.get("war_end", -9999) < 240: return
    if api.stock.get("res", 0) < 3000: return
    if api.army(0).get("rdy", 0) < 45: api.count("war_wait_rdy"); return
    mine = 0.0
    for p in border:
        for u in byprov.get(p, []):
            if u.get("dom", 0) == 0 and u["type"] not in ("rec",):
                mine += u["str"]
    tm = TMULT[_ageidx(api)]
    best = None
    for f, a in adj.items():
        if a < 2: continue
        e = es.get(f, 0)
        pw = (api.powers or {}).get(f) or {}
        land = pw.get("land", 0) or 0
        mult = tm if land < 300 else 1.0
        if mine * mult < 3.0 * (e + 1): continue
        sc = (land + 5 * a) / (e + 50.0)
        if best is None or sc > best[0]: best = (sc, f, a)
    if not best: return
    f = best[1]
    pa = (api.pacts or {}).get(f)
    if _pact_live(pa):
        api.cmd("break %s" % f)
    tr = m.setdefault("targets_recent", [])
    if f not in tr: tr.append(f)
    m["war"] = f; m["war_t"] = t; m["war_chk"] = t; m["war_adj"] = best[2]; m["war_prog"] = 0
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
    if (pw.get("land", 0) or 0) >= 300: return 1.0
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
                  and u.get("dom", 0) == 0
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

def _near_neutral(api):
    nb = set(api.neutral_border or [])
    l1 = set()
    for p in nb:
        for n in (api.provs.get(p) or {}).get("nbrs", []):
            q = api.provs.get(n)
            if q and q.get("owner") == "neutral" and not q.get("harsh"): l1.add(n)
    l2 = set(l1)
    for p in l1:
        for n in (api.provs.get(p) or {}).get("nbrs", []):
            q = api.provs.get(n)
            if q and q.get("owner") == "neutral" and not q.get("harsh"): l2.add(n)
    return l1, l2

def _far_targets(api, neut, k):
    cap = api.provs.get(api.capital) or {}
    cx = cap.get("x", 0) or 0; cy = cap.get("y0", 0) or 0
    l1, l2 = _near_neutral(api)
    sc = []
    for i in l2:
        pr = api.provs.get(i)
        if not pr: continue
        v = (pr.get("y", 0) or 0) + 2 * (1 if pr.get("city") else 0) + (pr.get("mp", 0) or 0) * 0.3
        v += 0.5 * (pr.get("steel", 0) + pr.get("oil", 0) + pr.get("rare", 0) + (pr.get("coal", 0) or 0) + (pr.get("rubber", 0) or 0))
        d = math.sqrt(((pr.get("x", 0) or 0) - cx) ** 2 + ((pr.get("y0", 0) or 0) - cy) ** 2)
        sc.append((v - 0.004 * d + (0.3 if i in l1 else 0), i))
    sc.sort(key=lambda s: -s[0])
    return [i for _, i in sc[:k]]

def tick(api):
    m = api.mem
    byprov = {}; uby = {}
    for u in api.units:
        byprov.setdefault(u["prov"], []).append(u); uby[u["id"]] = u
    for nm, fn in (("war", lambda: _war(api, m, byprov)), ("diplo", lambda: _diplo(api, m)),
                   ("sell", lambda: _sell(api, m)), ("res", lambda: _research(api)),
                   ("mkt", lambda: _market(api, m)), ("coal", lambda: _coal_deals(api, m)),
                   ("pol", lambda: _policies(api, m))):
        try:
            fn()
        except Exception:
            api.count(nm + "_err")
    try:
        _depots(api, m)
    except Exception:
        m["dep_save"] = False
    try:
        if not m.get("dep_save"): _economy(api, m)
    except Exception:
        api.count("eco_err")
    try:
        _roads(api, m)
    except Exception:
        api.count("road_err")
    neut = _neutrals(api, m)
    inatk = set()
    for a in m.get("atk", {}).values(): inatk.update(a["ids"])
    try:
        _refit(api, m, inatk)
    except Exception:
        api.count("refit_err")
    try:
        _recruit(api, m, neut)
    except Exception:
        api.count("rec_err")
    try:
        _trim(api, m, inatk, neut)
    except Exception:
        api.count("trim_err")
    try:
        _recall(api, m, inatk)
    except Exception:
        api.count("recall_err")
    nox = m.get("noexp", {})
    expanding = bool(api.neutral_border)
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
        if expanding and u["type"] in ("cav", "inf", "mot", "mtn") and not m.get("war") \
                and nox.get(str(u["id"]), -1) < api.t:
            exp_ids.append(u["id"])
        else:
            front_ids.append(u["id"])
    if explore_ids: api.cmd("explore " + ",".join(str(i) for i in explore_ids))
    if exp_ids:
        if neut and len(exp_ids) >= 3:
            tg = []
            try:
                tg = _far_targets(api, neut, max(1, len(exp_ids) // 4))
            except Exception:
                api.count("far_err")
            j = 0
            for p in tg:
                grp = exp_ids[j:j + 2]
                if len(grp) < 2: break
                r = api.cmd("expand %s P%d" % (",".join(str(i) for i in grp), p))
                if r.startswith("ok"): j += 2
            exp_ids = exp_ids[j:]
        if exp_ids: api.cmd("expand " + ",".join(str(i) for i in exp_ids))
    fmax = 200 if (m.get("war") or api.wars) else 120
    if front_ids:
        r = api.cmd("front %s max%d" % (",".join(str(i) for i in front_ids), fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    elif m.get("fmax") != fmax and any_front is not None:
        r = api.cmd("front %d max%d" % (any_front, fmax))
        if r.startswith("ok"): m["fmax"] = fmax
    busy = set(inatk)
    if api.t >= 150 and api.enemy:
        try:
            _attacks(api, m, byprov, uby, busy)
        except Exception:
            api.count("atk_err")
    try:
        _grab_empty(api, m, byprov, busy)
    except Exception:
        api.count("grab_err")
```