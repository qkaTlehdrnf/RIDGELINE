I'm keeping the current file and patching it in four places. Research isn't actually stuck: masonry has 62 h left. Once it finishes we have six ancient discoveries, which should open the medieval age, and the orders will start the next discovery on their own.

1. **Wasted build orders.** Infrastructure is already at the highest level the ancient age allows, and 455 build orders were refused for that reason. The new file skips building where the age limit is reached and remembers each refused province for 600 h.
2. **Unspent res.** The money piled up because we have almost no coal (6 in stock, none coming in), so towns could not be developed. The new file buys coal on the open market when res is above 1500 and puts it into development. Development may now use more of the spare res, while keeping a reserve.
3. **Stranded units.** Units standing unsupplied on foreign land for more than 72 h are disbanded, which returns half their manpower. The orders already try every 12 h to recall them, and that hasn't worked.
4. **Peace and size.** The pacts with our neighbours stay, and the army stays at about 1000 units.

No calls home are left for this war, so this file runs to the end unless I step in at a later 100-year check-in.

```python
def _tdf(pr):
    c = str(pr.get("terrain", "p"))[:1]
    return {"m": 2.0, "h": 1.5, "f": 1.25}.get(c, 1.0)

def _have(api, k):
    if k == "res": return api.res
    if k == "mp": return api.mp
    return (api.stock or {}).get(k, 0)

def _afford(api, cost, keep):
    if not cost: return False
    for k, v in cost.items():
        if k == "res":
            if api.res - v < keep: return False
        elif k != "mp":
            if _have(api, k) < v: return False
    return True

DISC = ["iron_working", "irrigation", "roads", "masonry", "siege_engines", "horse_riding", "galleys",
        "crop_rotation", "pikes_crossbows", "trebuchet", "stirrup", "hillmen", "castles", "sailing",
        "banking", "gunpowder", "matchlock", "dragoons", "grenadiers", "navigation", "ships_of_the_line",
        "steam_power", "rifling", "railways", "steel_guns", "vaccination", "sanitation",
        "field_engineering", "public_schooling", "ironclads",
        "machine_guns", "combustion", "heavy_artillery", "fertiliser", "tanks", "anti_tank_guns",
        "flight", "bombers", "dreadnoughts", "submarines",
        "assault_rifles", "mechanisation", "heavy_armour", "rocket_artillery", "antibiotics",
        "green_revolution", "jet_engines", "contraception", "carriers",
        "rocketry", "ballistic_missiles", "satellites", "composite_armour", "guided_weapons"]

RESEARCH = ["farming", "conscription", "logistics", "industry", "medicine", "mining", "drilling",
            "inf.weapons", "inf.protection", "art.weapons", "grn.weapons", "discipline", "drill", "staffwork",
            "refining", "cav.weapons", "art.protection", "atg.weapons", "fieldworks",
            "grn.protection", "cav.protection", "mtn.weapons", "arm.weapons", "atg.protection",
            "inf.mobility", "art.mobility", "eng.protection", "arm.protection", "cav.mobility"]

MIX = [("inf", 0.30), ("art", 0.20), ("grn", 0.16), ("atg", 0.08), ("mtn", 0.05),
       ("eng", 0.05), ("arm", 0.08), ("cav", 0.05), ("mil", 0.03)]
MIX_LOWMP = [("art", 0.35), ("atg", 0.25), ("arm", 0.25), ("mil", 0.15)]
VAL = {"res": 1.0, "mp": 1.0, "steel": 0.6, "oil": 0.4, "rare": 4.0, "coal": 1.5, "rubber": 0.8}
EXP_T = ("cav", "inf", "mot", "mtn", "mil", "grn", "mec")

def _is_disc(api, name):
    return name in (api.tree or {})

def _disc_need(e):
    need = e.get("res_now")
    if need is None:
        c = e.get("cost") or {}
        need = c.get("res", 0) if isinstance(c, dict) else 0
    try: return float(need)
    except Exception: return None

def _discover(api):
    tree = api.tree or {}
    api.mem["disc_need"] = 0
    if not tree: return
    busy = [r[0] for r in (api.research or [])]
    if any(_is_disc(api, b) for b in busy):
        api.count("disc_running"); return
    cands = []
    for d, e in tree.items():
        if not e or e.get("status") != "open": continue
        if (e.get("gate") or 0) > 0: continue
        pri = DISC.index(d) if d in DISC else 99
        h = e.get("hours") or 1e9
        try: h = float(h)
        except Exception: h = 1e9
        cands.append((h * (1 + 0.01 * pri), d, e))
    if not cands: return
    cands.sort(key=lambda x: x[0])
    _, d, e = cands[0]
    need = _disc_need(e) or 0
    if len(busy) >= 2:
        api.mem["disc_need"] = need; return
    if api.res - need < 10:
        api.mem["disc_need"] = need
        api.count("disc_wait")
        return
    r = str(api.cmd("research " + d))
    if r.startswith("ok"):
        api.count("disc_start")
    else:
        api.mem["disc_need"] = need

def _research(api):
    busy = [r[0] for r in (api.research or [])]
    if len(busy) >= 2: return
    if sum(1 for b in busy if not _is_disc(api, b)) >= 1: return
    if api.t < 100: return
    if not any(_is_disc(api, b) for b in busy) and (api.mem.get("disc_need", 0) or 0) > 0 and api.res < 2000:
        api.count("upg_wait_disc"); return
    keep = 250 + (api.mem.get("disc_need", 0) or 0)
    for line in RESEARCH:
        tl = api.tech.get(line)
        if not tl or tl.get("status") != "open" or line in busy: continue
        if _afford(api, tl.get("cost"), keep):
            if str(api.cmd("research " + line)).startswith("ok"):
                return

def _policies(api):
    mem = api.mem; t = api.t
    if t - mem.get("pol_t", -999) < 48: return
    mem["pol_t"] = t
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    def setp(area, ch):
        if pol.get(area) == ch: return
        if ch not in (can.get(area) or []): return
        if str(api.cmd("policy %s %s" % (area, ch))).startswith("ok"):
            api.count("policy_" + area + "_" + ch)
    setp("family", "equality")
    net = api.income or 0
    if (net > 40 and api.res > 1500) or api.res > 50000:
        setp("health", "public")
    if api.mp > 2500 and pol.get("service") == "standard":
        setp("service", "light")
    elif api.mp < 500 and pol.get("service") == "light":
        setp("service", "standard")

def _garrison(api, units, byid, inop):
    mem = api.mem
    g = mem.setdefault("garr", {})
    provs = api.provs
    for k in list(g.keys()):
        pid = int(k); uid = g[k]
        pr = provs.get(pid, {})
        if uid not in byid or pr.get("owner") != "me" or (pr.get("unrest", 0) or 0) < 0.08:
            del g[k]
            if uid in byid: api.cmd("front %d" % uid)
            continue
        inop.add(uid)
        u = byid[uid]
        if u["prov"] != pid and not u["path"] and u["state"] not in ("moving", "routing"):
            api.cmd("move %d P%d" % (uid, pid))
    if len(g) >= 20: return
    occ = set(u["prov"] for u in units if u["type"] != "rec")
    rest = []
    for pid, pr in provs.items():
        if pr.get("owner") != "me": continue
        un = pr.get("unrest", 0) or 0
        if un >= 0.3 and pid not in occ and str(pid) not in g and pid != api.capital:
            rest.append((un, pid))
    rest.sort(reverse=True)
    for un, pid in rest[:5]:
        if len(g) >= 20: break
        tp = provs[pid]
        best = None; bd = 1e18
        for u in units:
            if u["id"] in inop or u["type"] not in ("mil", "inf", "cav"): continue
            if u["state"] in ("assault", "routing", "pinned", "moving"): continue
            d = _dist(provs.get(u["prov"], {}), tp) + (0 if u["type"] == "mil" else 15)
            if d < bd: bd = d; best = u
        if best:
            api.cmd("move %d P%d" % (best["id"], pid))
            g[str(pid)] = best["id"]; inop.add(best["id"])
            api.count("garrison")

def _refit(api, units):
    mem = api.mem
    if api.t - mem.get("refit_t", -999) < 24: return
    mem["refit_t"] = api.t
    if not api.old_units or api.res < 900: return
    rc = api.refit_cost or {}
    budget = (api.res - 600 - (mem.get("disc_need", 0) or 0)) * 0.3
    ids = []
    cap = 120 if api.res > 50000 else 40
    for u in units:
        if not u.get("old") or u.get("fighting") or u.get("dom", 0) != 0: continue
        if not u.get("can_refit", True): continue
        if u["rdy"] < 65: continue
        if api.provs.get(u["prov"], {}).get("owner") != "me": continue
        c = rc.get(u["type"]) or {}
        cr = c.get("res", 0) or 0
        if any((api.stock or {}).get(k, 0) < (c.get(k, 0) or 0) * (len(ids) + 1) for k in ("steel", "oil", "rare")):
            continue
        if cr > budget: break
        budget -= cr
        ids.append(u["id"])
        if len(ids) >= cap: break
    if ids:
        if str(api.cmd("refit " + ",".join(map(str, ids)))).startswith("ok"):
            api.count("refit", len(ids))

def _try_build(api, pid):
    nb = api.mem.setdefault("nobuild", {})
    if api.t - nb.get(str(pid), -99999) < 600: return False
    r = str(api.cmd("build P%d" % pid))
    if r.startswith("ok"): return True
    if "top level" in r or "already" in r:
        nb[str(pid)] = api.t
    return False

def _economy(api):
    mem = api.mem; t = api.t
    if t < 200 or t - mem.get("eco_t", -99) < 12: return
    mem["eco_t"] = t
    eco = api.economy or {}
    works = eco.get("works") or []
    if api.res > 150000: maxw = 60
    elif api.res > 50000: maxw = 36
    elif api.res > 5000: maxw = 20
    elif api.res > 2500: maxw = 12
    elif api.res > 1200: maxw = 6
    else: maxw = 3
    if len(works) >= maxw: return
    net = api.income
    if api.res < 220 + (mem.get("disc_need", 0) or 0) or (net is not None and net < 3 and api.res < 20000): return
    busy = set()
    for w in works:
        try: busy.add(w[1])
        except Exception: pass
    plist = list(eco.get("provs") or [])
    def sc(p):
        return (p.get("yield_now", 0) or 0) * (p.get("agg", 1) or 1) + (3 if p.get("city") else 0)
    plist.sort(key=lambda p: -sc(p))
    n = len(works)
    keep = 400 + (mem.get("disc_need", 0) or 0)
    for p in plist[:100]:
        if n >= maxw: return
        pid = p.get("prov")
        if pid is None or pid in busy: continue
        if not api.provs.get(pid, {}).get("supplied", True): continue
        dev = p.get("dev", 0) or 0
        room = p.get("room", 0) or 0
        c = p.get("dev_cost")
        if isinstance(c, dict) and dev + 1 <= room and dev < 6:
            if _afford(api, c, keep):
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    api.count("develop"); n += 1; busy.add(pid); continue
            else:
                mem["coal_want"] = max(mem.get("coal_want", 0), (c.get("coal", 0) or 0))
        infra = p.get("infra", 0) or 0
        c = p.get("infra_cost")
        if isinstance(c, dict) and infra < 3 and dev >= 1 and dev + 1 > room and p.get("can_infra"):
            if _afford(api, c, keep):
                if _try_build(api, pid):
                    api.count("build"); n += 1; busy.add(pid)
    if n < maxw and api.res > 2500:
        cand = []
        for pid, pr in api.provs.items():
            if pr.get("owner") != "me" or pid in busy or not pr.get("supplied", True): continue
            if pr.get("harsh"): continue
            cand.append(((pr.get("y", 0) or 0), pid))
        cand.sort(reverse=True)
        tries = 0
        for y, pid in cand:
            if n >= maxw or tries >= 6: break
            nb = mem.get("nobuild", {})
            if t - nb.get(str(pid), -99999) < 600: continue
            tries += 1
            if _try_build(api, pid):
                api.count("build2"); n += 1; busy.add(pid)

def _own_nbrs(pr):
    out = list(pr.get("nbrs", []) or [])
    for s in (pr.get("sea") or []):
        if s not in out: out.append(s)
    return out

def _depot_ids(api):
    out = []
    for k in (api.depots or {}).keys():
        try: out.append(int(k))
        except Exception: pass
    return out

def _depots(api):
    mem = api.mem; t = api.t
    if t < 200 or t - mem.get("dep_t", -999) < 48: return
    mem["dep_t"] = t
    if api.res < 600: return
    provs = api.provs
    own = [pid for pid, pr in provs.items() if pr.get("owner") == "me"]
    deps = _depot_ids(api)
    if not deps: return
    if any((api.depots.get(d) or api.depots.get(str(d)) or {}).get("opens_in", 0) for d in deps): return
    if len(deps) >= min(30, max(2, len(own) // 28)): return
    owns = set(own)
    dist = {}
    fr = []
    for d in deps:
        if d in owns:
            dist[d] = 0; fr.append(d)
    while fr:
        nf = []
        for p in fr:
            for n in _own_nbrs(provs.get(p, {})):
                if n in owns and n not in dist:
                    dist[n] = dist[p] + 1; nf.append(n)
        fr = nf
    danger = set()
    for p in api.enemy:
        danger.add(p)
        for n in provs.get(p, {}).get("nbrs", []): danger.add(n)
    best = None; bs = -1
    for pid in own:
        d = dist.get(pid)
        if d is None or d < 6 or pid in danger: continue
        pr = provs[pid]
        if not pr.get("supplied", True) or pr.get("harsh"): continue
        s = d + (4 if pr.get("city") else 0) + (pr.get("y", 0) or 0) * 0.3
        if s > bs: bs = s; best = pid
    if best is not None:
        r = str(api.cmd("depot P%d 0.4" % best))
        if r.startswith("ok"): api.count("depot_open")
        else: api.count("depot_fail")

def _rails(api, units):
    mem = api.mem; t = api.t
    if t < 300 or t - mem.get("rail_t", -999) < 48: return
    mem["rail_t"] = t
    known = set(api.known or [])
    if "railways" in known:
        kind = "rail"
        if api.res < 3000 or (api.stock or {}).get("steel", 0) < 200: kind = "road" if api.res > 800 else None
    elif "roads" in known:
        kind = "road" if api.res > 800 else None
    else:
        kind = None
    if not kind: return
    provs = api.provs
    cnt = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
    bl = [b for b in api.border if provs.get(b, {}).get("owner") == "me" and provs.get(b, {}).get("supplied", True)]
    bl.sort(key=lambda b: -cnt.get(b, 0))
    deps = [d for d in _depot_ids(api) if d in provs]
    if not deps: return
    done = mem.setdefault("rail_done", {})
    kmax = 6 if api.res > 30000 else 4
    k = 0
    for b in bl[:20]:
        if k >= kmax: break
        pb = provs[b]
        dep = min(deps, key=lambda d: _dist(provs[d], pb))
        if dep == b: continue
        key = "%s:%d:%d" % (kind, dep, b)
        if t - done.get(key, -9999) < 1500: continue
        done[key] = t
        r = str(api.cmd("%s P%d P%d" % (kind, dep, b)))
        if r.startswith("ok"): api.count("rail_ok"); k += 1
        else: api.count("rail_fail")

def _recruit(api, units):
    net = api.income_by.get("res", api.income) if api.income_by else api.income
    counts = {}
    for u in units: counts[u["type"]] = counts.get(u["type"], 0) + 1
    nrec = counts.get("rec", 0)
    want = 4
    if nrec < want and api.res > 8 + (api.mem.get("disc_need", 0) or 0):
        api.cmd("recruit rec")
    ucap = 1000 if api.res < 30000 else 1600
    if len(units) >= ucap:
        api.count("unit_cap"); return
    b = api.budget or {}
    us = b.get("upkeep_share")
    if api.res > 300000: cap = 1.2
    elif api.res > 60000: cap = 1.0
    elif api.res > 15000: cap = 0.8
    elif api.res > 5000: cap = 0.55
    else: cap = 0.45
    if us is not None and us > cap:
        api.count("upkeep_cap"); return
    bnet = b.get("net_after_training")
    if bnet is not None and bnet < 0 and api.res < -bnet * 400:
        api.count("upkeep_cap"); return
    if net is not None and net < 10 and api.res < 300: return
    reserve = 800 + (api.mem.get("disc_need", 0) or 0)
    mpfloor = 120
    if api.mp < 250: mix = MIX_LOWMP
    else: mix = MIX
    can = set(api.can_raise or api.unit_costs.keys())
    can.discard("mil")
    mix = [(ty, s) for ty, s in mix if ty in can]
    if not mix: mix = [("inf", 1.0)]
    total = max(1, len(units) - nrec)
    st = dict(api.stock or {})
    res = api.res; mp = api.mp
    nmax = 24 if api.res > 60000 else (12 if api.res > 15000 else 4)
    for _ in range(nmax):
        best = None; bd = -9
        for typ, share in mix:
            c = api.unit_costs.get(typ)
            if not c: continue
            if res - c.get("res", 0) < reserve or mp - c.get("mp", 0) < mpfloor: continue
            if any(st.get(k, 0) < (c.get(k, 0) or 0) + 1 for k in ("steel", "oil", "rare") if (c.get(k, 0) or 0) > 0): continue
            d = share - counts.get(typ, 0) / float(total)
            if d > bd: bd = d; best = typ
        if not best: return
        if not str(api.cmd("recruit " + best)).startswith("ok"): return
        c = api.unit_costs.get(best) or {}
        res -= c.get("res", 0) or 0; mp -= c.get("mp", 0) or 0
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - (c.get(k, 0) or 0)
        counts[best] = counts.get(best, 0) + 1
        total += 1

def _trade(api):
    mem = api.mem
    if api.t - mem.get("trade_t", -999) < 24: return
    if any(o.get("kind") == "trade" for o in (api.offers_out or [])): return
    partners = [f for f, p in (api.pacts or {}).items() if not p.get("broken_by")]
    if not partners: return
    oil = api.stock.get("oil", 0); st = api.stock.get("steel", 0)
    what = None
    j = mem.get("trade_k", 0); mem["trade_k"] = j + 1
    if oil > 400:
        opts = [("oil", 150, 60, "res"), ("oil", 150, 25, "coal"), ("oil", 120, 30, "rubber")]
        what = opts[j % 3]
    elif st > 400: what = ("steel", 150, 65, "res")
    elif api.res > 50000 and st < 100:
        what = ("res", 400, 150, "steel")
    if not what: return
    i = mem.get("trade_i", 0) % len(partners)
    mem["trade_i"] = i + 1
    mem["trade_t"] = api.t
    api.cmd("offer %s trade %d %s for %d %s" % (partners[i], what[1], what[0], what[2], what[3]))

def _market(api):
    mem = api.mem
    if api.t - mem.get("mkt_t", -999) < 24: return
    mem["mkt_t"] = api.t
    if not api.met or not api.market: return
    oil = (api.stock or {}).get("oil", 0)
    if oil > 800:
        m = api.market.get("oil") or {}
        if (m.get("sell_price") or 0) >= 4:
            if str(api.cmd("sell oil %d" % int(min(150, oil - 600)))).startswith("ok"):
                api.count("sell_oil")
    # buy coal so development can proceed
    coal = (api.stock or {}).get("coal", 0)
    need = max(48, mem.get("coal_want", 0) * 3)
    mem["coal_want"] = 0
    if coal < need and api.res > 1500 + (mem.get("disc_need", 0) or 0):
        m = api.market.get("coal") or {}
        stk = m.get("stock", 0) or 0
        bp = m.get("buy_price") or 99
        if stk >= 5 and bp <= 14:
            n = int(min(stk - 1, need - coal, 80, (api.res - 1200) / max(1.0, bp)))
            if n >= 4 and str(api.cmd("buy coal %d" % n)).startswith("ok"):
                api.count("buy_coal", n)

def _diplo(api):
    mem = api.mem
    po = mem.setdefault("pact_off", {})
    for o in list(api.offers_in or []):
        try:
            if o.get("kind") in ("pact", "alliance"):
                api.cmd("accept %s" % o["id"])
            elif o.get("kind") == "trade":
                if any(str(k).startswith("P") for k in (o.get("you_give") or {})):
                    api.cmd("reject %s" % o["id"]); continue
                get = sum(VAL.get(k, 1) * v for k, v in (o.get("they_give") or {}).items())
                give = sum(VAL.get(k, 1) * v for k, v in (o.get("you_give") or {}).items())
                ok = get >= give * 1.0
                for k, v in (o.get("you_give") or {}).items():
                    have = _have(api, k)
                    if have - v < 150: ok = False
                api.cmd(("accept %s" if ok else "reject %s") % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
        except Exception:
            pass
    pacts = api.pacts or {}
    outs = set(o.get("to") for o in (api.offers_out or []))
    sent = 0
    for f in (api.met or []):
        if f == api.me or sent >= 5: continue
        p = pacts.get(f)
        if p and not p.get("broken_by") and p.get("kind") != "truce" and (p.get("ends") is None or p.get("ends") - api.t > 48): continue
        if f in outs or api.t - po.get(f, -999) < 96: continue
        api.cmd("offer %s pact" % f)
        if f not in mem.setdefault("said", {}):
            api.cmd("say %s Maghreb offers lasting peace and trades spare oil for res, coal or steel." % f)
            mem["said"][f] = api.t
        po[f] = api.t
        sent += 1

def _dist(a, b):
    return math.hypot((a.get("x", 0) or 0) - (b.get("x", 0) or 0), (a.get("y0", 0) or 0) - (b.get("y0", 0) or 0))

def _hostile(api, f):
    if not f: return False
    p = (api.pacts or {}).get(f)
    return not (p and not p.get("broken_by"))

def _neutral_targets(api, k):
    provs = api.provs; sc = {}
    for pid in api.neutral_border:
        pr = provs.get(pid)
        if not pr: continue
        for n in pr.get("nbrs", []):
            if n in sc: continue
            q = provs.get(n)
            if not q or q.get("owner") != "neutral" or n in api.enemy: continue
            s = 3 * (q.get("y", 0) or 0) + (q.get("mp", 0) or 0) + 2 * ((q.get("steel", 0) or 0) + (q.get("oil", 0) or 0)) + 5 * (q.get("rare", 0) or 0)
            s += 3 * ((q.get("coal", 0) or 0) + (q.get("rubber", 0) or 0))
            if q.get("city"): s += 5
            if q.get("harsh"): s -= 6
            sc[n] = s
    return [n for n, s in sorted(sc.items(), key=lambda x: -x[1])[:k]]

def _hostile_zone(api):
    provs = api.provs; on = api.owner_name or {}
    z = set()
    for pid in api.border:
        pr = provs.get(pid)
        if not pr: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy" and _hostile(api, on.get(n)):
                z.add(pid); break
    for p in api.enemy:
        z.add(p)
        for n in provs.get(p, {}).get("nbrs", []): z.add(n)
    return z

def _expand_cmd(api, ids):
    if not ids: return
    tg = _neutral_targets(api, 12)
    if tg and len(ids) >= 3:
        chunks = len(tg) + 1
        sz = max(2, len(ids) // chunks)
        i = 0
        for n in tg:
            part = ids[i:i + sz]
            if not part: break
            api.cmd("expand %s P%d x2.5" % (",".join(map(str, part)), n))
            i += sz
        if ids[i:]: api.cmd("expand %s x2.5" % ",".join(map(str, ids[i:])))
    else:
        api.cmd("expand %s x2.5" % ",".join(map(str, ids)))

def _recall_stranded(api, units, inop):
    mem = api.mem
    if api.t - mem.get("strand_t", -999) < 12: return
    mem["strand_t"] = api.t
    provs = api.provs
    seen = mem.setdefault("strand_seen", {})
    alive = set()
    ids = []; dis = []
    for u in units:
        if u["id"] in inop or u["type"] == "rec" or u.get("explore") or u.get("expand"): continue
        pr = provs.get(u["prov"], {})
        if pr.get("owner") == "me": continue
        if pr.get("owner") == "neutral" and u.get("supplied", True): continue
        if u["state"] in ("assault",): continue
        k = str(u["id"]); alive.add(k)
        if k not in seen: seen[k] = api.t
        if api.t - seen[k] > 72 and not u.get("fighting"):
            dis.append(u["id"]); continue
        if u["path"]: continue
        ids.append(u["id"])
    for k in list(seen.keys()):
        if k not in alive: del seen[k]
    if dis:
        r = str(api.cmd("disband " + ",".join(map(str, dis[:60]))))
        if r.startswith("ok"): api.count("disband_stranded", len(dis))
        for i in dis: inop.add(i)
    if ids:
        api.cmd("move %s P%d" % (",".join(map(str, ids[:60])), api.capital))
        api.count("recall", len(ids))
        for i in ids: inop.add(i)

def _wind_down(api, units):
    mem = api.mem
    if mem.get("v3_peace"): return
    mem["v3_peace"] = api.t
    c = mem.get("camp")
    ids = []
    if c: ids = [i for i in c.get("ids", [])]
    mem["camp"] = None
    mem["ops"] = {}
    v = mem.get("victim")
    if v:
        api.cmd("offer %s pact" % v)
    mem["victim"] = None
    mem["foe"] = None
    for u in units:
        if api.provs.get(u["prov"], {}).get("owner") != "me" and not u.get("expand") and not u.get("explore") and u["type"] != "rec":
            ids.append(u["id"])
    ids = sorted(set(ids))
    for k in range(0, len(ids), 100):
        api.cmd("front " + ",".join(map(str, ids[k:k + 100])))
    api.count("wind_down", len(ids))

def tick(api):
    mem = api.mem
    units = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea")]
    byid = dict((u["id"], u) for u in units)
    t = api.t
    try: _wind_down(api, units)
    except Exception: api.count("wd_err")
    try: _discover(api)
    except Exception: api.count("disc_err")
    try: _research(api)
    except Exception: api.count("res_err")
    try: _diplo(api)
    except Exception: pass
    try: _trade(api)
    except Exception: pass
    try: _economy(api)
    except Exception: api.count("eco_err")
    try: _market(api)
    except Exception: api.count("mkt_err")
    try: _policies(api)
    except Exception: api.count("pol_err")
    try: _depots(api)
    except Exception: api.count("dep_err")
    try: _rails(api, units)
    except Exception: api.count("rail_err")
    try: _refit(api, units)
    except Exception: api.count("refit_err")
    try: _recruit(api, units)
    except Exception: api.count("rec_err")

    inop = set()
    try: _recall_stranded(api, units, inop)
    except Exception: api.count("recall_err")

    if t % 24 == 0:
        try: _garrison(api, units, byid, inop)
        except Exception: api.count("garr_err")
    else:
        for k, uid in (mem.get("garr") or {}).items():
            inop.add(uid)

    exp_ids = []; front_ids = []; scout_ids = []
    neutral = bool(api.neutral_border)
    for u in units:
        if u["id"] in inop: continue
        if u["front"] or u["expand"] or u["explore"] or u["path"]: continue
        if u["state"] in ("moving", "assault", "preparing", "routing", "refitting"): continue
        if u["type"] == "rec": scout_ids.append(u["id"])
        elif neutral and u["type"] in EXP_T: exp_ids.append(u["id"])
        else: front_ids.append(u["id"])
    if scout_ids:
        api.cmd(("explore " if api.unexplored else "front ") + ",".join(map(str, scout_ids)))
    if exp_ids: _expand_cmd(api, exp_ids)
    if front_ids:
        for k in range(0, len(front_ids), 100):
            api.cmd("front " + ",".join(map(str, front_ids[k:k + 100])))

    if neutral and t - mem.get("reexp_t", -999) >= 48:
        mem["reexp_t"] = t
        hz = _hostile_zone(api)
        cand = [u["id"] for u in units if u["front"] and not u["expand"] and u["id"] not in inop
                and u["type"] in EXP_T and u["str"] >= 60 and u["prov"] not in hz
                and u["state"] not in ("moving", "assault", "routing", "pinned")]
        cand = cand[:min(60, int(len(cand) * 0.3) + 1)] if cand else []
        if cand: _expand_cmd(api, cand)
```