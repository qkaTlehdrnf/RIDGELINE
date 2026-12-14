Units at P581-583 are sitting in Muscovy's land with no supply, no readiness and no morale. A new rescue routine runs every 12 h. It sends any unit with no supplied province of mine next to it, and any unit on land of mine that is cut off, back to the nearest supplied province I own, so they stop surrendering. The stacks at P2081/P2083 (346 and 263 units) have run dry, so I cut the front cap from 150 to 80 per province and campaign size to at most 160. The 50k res was idle. Development was stuck on coal (207, no income), so I now buy coal and steel on the market. Refits run every 12 h with a larger batch and a lower readiness floor. Recruiting is no longer blocked by old models when res is over 30k. Research stays on the gunpowder chain, then navigation.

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

PRIO = {"banking": 0.35, "gunpowder": 0.35, "matchlock": 0.5, "steam_power": 0.4, "rifling": 0.6,
        "railways": 0.6, "navigation": 0.7, "dragoons": 0.9, "grenadiers": 0.9, "vaccination": 0.8,
        "sanitation": 0.8, "steel_guns": 0.7, "public_schooling": 0.9, "machine_guns": 0.6,
        "heavy_artillery": 0.7, "combustion": 0.7, "fertiliser": 0.8, "hillmen": 1.0, "sailing": 1.2}

RESEARCH = ["farming", "conscription", "logistics", "industry", "medicine", "mining", "drilling",
            "inf.weapons", "inf.protection", "art.weapons", "grn.weapons", "discipline", "drill", "staffwork",
            "refining", "cav.weapons", "art.protection", "atg.weapons", "fieldworks",
            "grn.protection", "cav.protection", "mtn.weapons", "arm.weapons", "atg.protection",
            "inf.mobility", "art.mobility", "eng.protection", "arm.protection", "eng.weapons",
            "mtn.protection", "eng.mobility", "cav.mobility"]

MIX_EARLY = [("cav", 0.55), ("inf", 0.40), ("art", 0.05)]
MIX = [("inf", 0.30), ("art", 0.20), ("grn", 0.16), ("atg", 0.08), ("mtn", 0.05),
       ("eng", 0.05), ("arm", 0.08), ("cav", 0.05), ("mil", 0.03)]
MIX_LOWMP = [("art", 0.35), ("atg", 0.25), ("arm", 0.25), ("mil", 0.15)]
VAL = {"res": 1.0, "mp": 1.0, "steel": 0.6, "oil": 0.4, "rare": 4.0, "coal": 1.5, "rubber": 0.8}
STRIKE_T = ("grn", "inf", "mtn", "art", "eng", "arm", "mot", "mec", "hvt", "rkt", "cav")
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
        h = e.get("hours")
        try: h = float(h)
        except Exception: h = 99999.0
        sc = (h + 50.0) * PRIO.get(d, 1.0)
        cands.append((sc, d, e))
    if not cands: return
    cands.sort(key=lambda x: x[0])
    sc, d, e = cands[0]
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
    keep = 120 + (api.mem.get("disc_need", 0) or 0)
    for line in RESEARCH + [l for l in (api.tech or {}) if l not in RESEARCH]:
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
    sv = pol.get("service")
    if t > 8000 and api.mp < 400 and net > 20:
        setp("service", "mass")
    elif api.mp > 3000 and sv == "mass":
        setp("service", "standard")
    elif api.mp > 2500 and sv == "standard" and not api.wars:
        setp("service", "light")
    elif api.mp < 900 and sv == "light":
        setp("service", "standard")

KEEP_G = {"steel": 4000, "oil": 6000, "coal": 3000, "rubber": 3000, "rare": 1500}

def _market(api):
    mem = api.mem
    if api.t - mem.get("mkt_t", -999) < 24: return
    mem["mkt_t"] = api.t
    if not api.met: return
    mk = api.market or {}
    st = api.stock or {}
    for g, keep in KEEP_G.items():
        ex = (st.get(g, 0) or 0) - keep
        m = mk.get(g) or {}
        sp = m.get("sell_price", 0) or 0
        if ex > 200 and sp >= 3:
            n = int(min(ex, 1500))
            if str(api.cmd("sell %s %d" % (g, n))).startswith("ok"):
                api.count("sell_" + g)
    # spend idle res on the goods development and refits need
    if api.res > 12000:
        for g, want in (("coal", 900), ("steel", 1500)):
            have = st.get(g, 0) or 0
            m = mk.get(g) or {}
            bp = m.get("buy_price", 99) or 99
            stock = m.get("stock", 0) or 0
            if have < want and bp <= 14 and stock > 20:
                n = int(min(want - have, stock * 0.5, (api.res - 10000) / (bp * 1.5), 600))
                if n >= 10 and str(api.cmd("buy %s %d" % (g, n))).startswith("ok"):
                    api.count("buy_" + g, n)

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
    hz = _hostile_zone(api)
    for un, pid in rest[:5]:
        if len(g) >= 20: break
        tp = provs[pid]
        best = None; bd = 1e18
        for u in units:
            if u["id"] in inop or u["type"] not in ("mil", "inf", "cav"): continue
            if u["state"] in ("assault", "routing", "pinned", "moving"): continue
            if u["prov"] in hz and u["type"] != "mil": continue
            d = _dist(provs.get(u["prov"], {}), tp) + (0 if u["type"] == "mil" else 15)
            if d < bd: bd = d; best = u
        if best:
            api.cmd("move %d P%d" % (best["id"], pid))
            g[str(pid)] = best["id"]; inop.add(best["id"])
            api.count("garrison")

def _trim(api, units, inop):
    mem = api.mem
    if api.t - mem.get("trim_t", -999) < 24: return
    mem["trim_t"] = api.t
    us = (api.budget or {}).get("upkeep_share")
    if us is None or us < 0.55 or api.wars: return
    land = [u for u in units if u["type"] != "rec"]
    mils = [u for u in land if u["type"] == "mil"]
    if not land or len(mils) < 0.2 * len(land): return
    border = set(api.border or {})
    garr = set((mem.get("garr") or {}).values())
    hz = _hostile_zone(api)
    ids = []
    for u in mils:
        if u["id"] in inop or u["id"] in garr: continue
        if u["prov"] in border or u["prov"] in hz: continue
        if u.get("fighting") or u["state"] in ("assault", "defending", "routing", "pinned"): continue
        ids.append(u["id"])
        if len(ids) >= 20: break
    if ids and str(api.cmd("disband " + ",".join(map(str, ids)))).startswith("ok"):
        api.count("disband_mil", len(ids))
        for i in ids: inop.add(i)

def _refit(api, units):
    mem = api.mem
    if api.t - mem.get("refit_t", -999) < 12: return
    mem["refit_t"] = api.t
    if not api.old_units or api.res < 400: return
    rc = api.refit_cost or {}
    budget = (api.res - 300 - (mem.get("disc_need", 0) or 0)) * 0.6
    ids = []
    cap = 500 if api.res > 30000 else (200 if api.res > 10000 else 60)
    st = dict(api.stock or {})
    for u in units:
        if not u.get("old") or u.get("fighting") or u.get("dom", 0) != 0: continue
        if not u.get("can_refit", True): continue
        if u["rdy"] < 30: continue
        if api.provs.get(u["prov"], {}).get("owner") != "me": continue
        c = rc.get(u["type"]) or {}
        cr = c.get("res", 0) or 0
        if any(st.get(k, 0) < (c.get(k, 0) or 0) for k in ("steel", "oil", "rare")):
            continue
        if cr > budget: break
        budget -= cr
        for k in ("steel", "oil", "rare"):
            st[k] = st.get(k, 0) - (c.get(k, 0) or 0)
        ids.append(u["id"])
        if len(ids) >= cap: break
    if ids:
        if str(api.cmd("refit " + ",".join(map(str, ids)))).startswith("ok"):
            api.count("refit", len(ids))
        else:
            api.count("refit_fail")

def _economy(api):
    mem = api.mem; t = api.t
    if t < 200 or t - mem.get("eco_t", -99) < 12: return
    mem["eco_t"] = t
    eco = api.economy or {}
    works = eco.get("works") or []
    if api.res > 150000: maxw = 60
    elif api.res > 50000: maxw = 40
    elif api.res > 20000: maxw = 24
    elif api.res > 5000: maxw = 12
    elif api.res > 1500: maxw = 5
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
    keep = 180 + (mem.get("disc_need", 0) or 0)
    for p in plist[:100]:
        if n >= maxw: return
        pid = p.get("prov")
        if pid is None or pid in busy: continue
        if not api.provs.get(pid, {}).get("supplied", True): continue
        dev = p.get("dev", 0) or 0
        room = p.get("room", 0) or 0
        c = p.get("dev_cost")
        if isinstance(c, dict) and dev + 1 <= room and dev < 6 and p.get("can_dev"):
            if _afford(api, c, keep):
                if str(api.cmd("develop P%d" % pid)).startswith("ok"):
                    api.count("develop"); n += 1; busy.add(pid); continue
        infra = p.get("infra", 0) or 0
        c = p.get("infra_cost")
        if isinstance(c, dict) and infra < 3 and dev >= 1 and dev + 1 > room and p.get("can_infra"):
            if _afford(api, c, keep):
                if str(api.cmd("build P%d" % pid)).startswith("ok"):
                    api.count("build"); n += 1; busy.add(pid)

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
    if len(deps) >= min(30, max(2, len(own) // 20)): return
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
    on = api.owner_name or {}
    for pid in api.border:
        pr = provs.get(pid) or {}
        hostile = False
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy" and _hostile(api, on.get(n)):
                hostile = True; break
        if not hostile: continue
        danger.add(pid)
        for n in pr.get("nbrs", []):
            danger.add(n)
    for p in api.enemy:
        danger.add(p)
    best = None; bs = -1
    for pid in own:
        d = dist.get(pid)
        if d is None or d < 5 or pid in danger: continue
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
    if t < 300 or t - mem.get("rail_t", -999) < 72: return
    mem["rail_t"] = t
    known = set(api.known or [])
    if "railways" in known:
        kind = "rail"
        if api.res < 3000 or (api.stock or {}).get("steel", 0) < 200: kind = "road" if api.res > 1500 else None
    elif "roads" in known:
        kind = "road" if api.res > 1500 else None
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
    kmax = 5 if api.res > 30000 else 2
    k = 0
    for b in bl[:12]:
        if k >= kmax: break
        pb = provs[b]
        dep = min(deps, key=lambda d: _dist(provs[d], pb))
        if dep == b: continue
        key = "%s:%d:%d" % (kind, dep, b)
        if t - done.get(key, -9999) < 2000: continue
        done[key] = t
        r = str(api.cmd("%s P%d P%d" % (kind, dep, b)))
        if r.startswith("ok"): api.count("rail_ok"); k += 1
        else: api.count("rail_fail")

def _recruit(api, units):
    net = api.income_by.get("res", api.income) if api.income_by else api.income
    counts = {}
    for u in units: counts[u["type"]] = counts.get(u["type"], 0) + 1
    nrec = counts.get("rec", 0)
    want = 6 if api.t < 600 else 4
    if nrec < want and api.res > 8:
        api.cmd("recruit rec")
        if api.t < 48: return
    b = api.budget or {}
    us = b.get("upkeep_share")
    if api.res > 300000: cap = 1.2
    elif api.res > 60000: cap = 1.0
    elif api.res > 15000: cap = 0.8
    elif api.res > 5000: cap = 0.68
    else: cap = 0.6
    if api.t > 150 and us is not None and us > cap:
        api.count("upkeep_cap"); return
    bnet = b.get("net_after_training")
    if bnet is not None and bnet < 0 and api.res < -bnet * 400:
        api.count("upkeep_cap"); return
    if net is not None and api.t > 100 and net < 10 and api.res < 300: return
    if (api.old_units or 0) > 300 and api.res < 30000:
        api.count("rec_wait_refit"); return
    reserve = 60 if api.t > 300 else 8
    if api.t > 400: reserve = 200
    reserve += (api.mem.get("disc_need", 0) or 0)
    mpfloor = 30 if api.t < 300 else 120
    if api.t < 500 and api.neutral_border: mix = MIX_EARLY
    elif api.mp < 250: mix = MIX_LOWMP
    else: mix = MIX
    can = set(api.can_raise or api.unit_costs.keys())
    mix = [(ty, s) for ty, s in mix if ty in can]
    if not mix: mix = [("inf", 0.8), ("mil", 0.2)]
    total = max(1, len(units) - nrec)
    st = dict(api.stock or {})
    res = api.res; mp = api.mp
    nmax = 24 if api.res > 60000 else (12 if api.res > 15000 else 6)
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

def _victim_locked(api, f):
    m = api.mem
    if f in (m.get("avoid") or []): return False
    return f and f == m.get("victim") and api.t - m.get("victim_t", -9999) < 700

def _diplo(api):
    mem = api.mem
    po = mem.setdefault("pact_off", {})
    for o in list(api.offers_in or []):
        try:
            if o.get("kind") in ("pact", "alliance"):
                if _victim_locked(api, o.get("frm")):
                    api.cmd("reject %s" % o["id"])
                else:
                    api.cmd("accept %s" % o["id"])
            elif o.get("kind") == "trade":
                if any(str(k).startswith("P") for k in (o.get("you_give") or {})):
                    api.cmd("reject %s" % o["id"]); continue
                get = sum(VAL.get(k, 1) * v for k, v in (o.get("they_give") or {}).items())
                give = sum(VAL.get(k, 1) * v for k, v in (o.get("you_give") or {}).items())
                ok = get >= give * 1.0
                if o.get("frm") in (mem.get("avoid") or []) and give < 1500: ok = True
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
        if _victim_locked(api, f): continue
        if f == mem.get("victim") and f not in (mem.get("avoid") or []): continue
        p = pacts.get(f)
        if p and not p.get("broken_by") and p.get("kind") != "truce" and (p.get("ends") is None or p.get("ends") - api.t > 48): continue
        if f in outs or api.t - po.get(f, -999) < 96: continue
        api.cmd("offer %s pact" % f)
        if f not in mem.setdefault("said", {}):
            api.cmd("say %s Maghreb offers lasting peace and trades spare oil for res, coal or steel." % f)
            mem["said"][f] = api.t
        po[f] = api.t
        sent += 1

def _peace(api):
    mem = api.mem
    fr = api.fronts or {}
    avoid = []
    for f in (api.wars or []):
        d = fr.get(f) or {}
        mine = d.get("str", 0) or 0
        theirs = d.get("seen_str", 0) or 0
        if theirs > 0.8 * mine and theirs > 20000:
            avoid.append(f)
    old = mem.get("avoid") or []
    for f in old:
        if f in (api.wars or []) and f not in avoid and api.t - mem.get("avoid_t", {}).get(f, 0) < 600:
            avoid.append(f)
    at = mem.setdefault("avoid_t", {})
    for f in avoid:
        if f not in old: at[f] = api.t
    mem["avoid"] = avoid
    if mem.get("victim") in avoid:
        mem["victim"] = None
    if mem.get("foe") in avoid:
        mem["foe"] = None
    gt = mem.setdefault("gift_t", {})
    outs = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") == "pact")
    for f in avoid:
        if api.t - gt.get(f, -999) < 96: continue
        gt[f] = api.t
        oil = (api.stock or {}).get("oil", 0) or 0
        if oil > 2500:
            api.cmd("give %s 300 oil" % f)
        if f not in outs:
            api.cmd("offer %s pact" % f)
        api.cmd("say %s Maghreb stops all attacks on you and sends oil. Let us make peace and keep it." % f)
        api.count("peace_" + f)

def _dist(a, b):
    return math.hypot((a.get("x", 0) or 0) - (b.get("x", 0) or 0), (a.get("y0", 0) or 0) - (b.get("y0", 0) or 0))

def _hostile(api, f):
    if not f: return False
    p = (api.pacts or {}).get(f)
    return not (p and not p.get("broken_by"))

def _pwin(api, att, dstr, q, bonus, rdy, heavy):
    m = api.model or {}
    w = m.get("w"); mu = m.get("mean"); sd = m.get("std")
    if not w or not mu or not sd: return 0.5 if att > 3 * dstr else 0.2
    x = [math.log((att + 1.0) / (dstr + 1.0)), _tdf(q), q.get("fort", 0) or 0,
         1.0 if q.get("city") else 0.0, bonus, rdy, heavy, 1.0]
    z = m.get("b", 0)
    for i in range(min(len(w), len(x))):
        z += w[i] * (x[i] - mu[i]) / (sd[i] or 1)
    return 1.0 / (1.0 + math.exp(-max(-30, min(30, z))))

def _border_factions(api, pacted):
    provs = api.provs; on = api.owner_name or {}
    cnt = {}; st = {}; fort = {}
    for pid in api.border:
        pr = provs.get(pid)
        if not pr or not pr.get("supplied", True): continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy": continue
            f = on.get(n)
            if not f: continue
            h = _hostile(api, f)
            if pacted and h: continue
            if not pacted and not h: continue
            cnt[f] = cnt.get(f, 0) + 1
            e = api.enemy.get(n)
            st[f] = st.get(f, 0) + (e["str"] if e else 150)
            fort[f] = fort.get(f, 0) + (q.get("fort", 0) or 0)
    return cnt, st, fort

def _mystr(api, units):
    return sum(u["str"] for u in units if u["type"] in STRIKE_T)

def _pick_foe(api, units):
    cnt, st, fort = _border_factions(api, False)
    ms = _mystr(api, units)
    avoid = api.mem.get("avoid") or []
    best = None; bs = -1
    for f, c in cnt.items():
        if f in avoid: continue
        if st[f] > 0.6 * ms: continue
        sc = c / (1.0 + st[f] * (1 + 0.5 * fort[f] / c) / (100.0 * c))
        if sc > bs: bs = sc; best = f
    return best

def _choose_victim(api, units):
    cnt, st, fort = _border_factions(api, True)
    mystr = _mystr(api, units)
    best = None; bs = 1e18
    for f, c in cnt.items():
        if 3 * st[f] > mystr: continue
        per = st[f] / float(c) * (1 + 0.6 * fort[f] / float(c))
        if per < bs: bs = per; best = f
    return best

def _new_target(api, foe, near, bad):
    provs = api.provs; on = api.owner_name or {}
    best = None; bs = 1e18
    for pid in api.border:
        pr = provs.get(pid)
        if not pr or not pr.get("supplied", True): continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or on.get(n) != foe or n in bad: continue
            fort = q.get("fort", 0) or 0
            if fort >= 3: continue
            e = api.enemy.get(n)
            est = e["str"] if e else 200
            cost = (est + 50) * _tdf(q) * (1 + 1.5 * fort) * (1.6 if q.get("harsh") else 1.0)
            if fort >= 2: cost *= 3
            if n in (pr.get("river") or []): cost *= 1.5
            cost -= 15 * (q.get("y", 0) or 0)
            if near: cost += 2.0 * _dist(q, near)
            if pr.get("harsh"): cost += 100
            if cost < bs: bs = cost; best = (n, pid)
    return best

def _end_camp(api, ids):
    if ids: api.cmd("front " + ",".join(map(str, ids)))
    api.mem["camp"] = None; api.mem["camp_end"] = api.t

def _campaign(api, units, byid, inop):
    mem = api.mem; provs = api.provs; t = api.t
    c = mem.get("camp")
    if c:
        ids = [i for i in c["ids"] if i in byid]
        c["ids"] = ids
        tgt = c["tgt"]; stage = c["stage"]
        pr = provs.get(tgt, {})
        f = (api.owner_name or {}).get(tgt)
        if f and f in (mem.get("avoid") or []) and pr.get("owner") != "me":
            api.count("camp_abort_avoid")
            _end_camp(api, ids); return
        if pr.get("owner") == "me":
            api.count("camp_win")
            keep = [i for i in ids if byid[i]["str"] >= 50 and byid[i]["mor"] >= 30]
            weak = [i for i in ids if i not in keep]
            if weak: api.cmd("front " + ",".join(map(str, weak)))
            mem["last_win"] = t
            nt = _new_target(api, mem.get("foe"), pr, set(mem.get("bad", [])))
            if nt and len(keep) >= 8:
                c.update({"tgt": nt[0], "stage": nt[1], "ids": keep, "phase": "gather", "t0": t, "fails": 0})
                api.cmd("move %s P%d" % (",".join(map(str, keep)), nt[1]))
            else:
                _end_camp(api, keep)
            for i in ids: inop.add(i)
            return
        if len(ids) < 4 or pr.get("owner") == "neutral" or (f and not _hostile(api, f)):
            _end_camp(api, ids); return
        for i in ids: inop.add(i)
        rec = c.get("rec")
        if rec in byid:
            inop.add(rec)
            if byid[rec]["prov"] != stage and not byid[rec]["path"]:
                api.cmd("move %d P%d" % (rec, stage))
        ph = c["phase"]
        here = [i for i in ids if byid[i]["prov"] == stage and not byid[i]["path"]]
        if ph == "gather":
            for i in ids:
                u = byid[i]
                if u["prov"] != stage and not u["path"] and u["state"] not in ("moving", "routing"):
                    api.cmd("move %d P%d" % (i, stage))
            if len(here) >= 0.75 * len(ids) or t - c["t0"] > 120:
                if here:
                    r = api.cmd("prepare %s P%d" % (",".join(map(str, here)), tgt))
                    if str(r).startswith("ok"):
                        c["phase"] = "prep"; c["tp"] = t
                    elif t - c["t0"] > 160:
                        mem.setdefault("bad", []).append(tgt)
                        _end_camp(api, ids)
            return
        if ph == "rest":
            if t - c["tr"] > 72:
                c["phase"] = "gather"; c["t0"] = t
            return
        if ph == "prep":
            late = [i for i in here if byid[i].get("plan", -1) != tgt]
            if late: api.cmd("prepare %s P%d" % (",".join(map(str, late)), tgt))
            for i in ids:
                u = byid[i]
                if u["prov"] != stage and not u["path"] and u["state"] not in ("moving", "routing"):
                    api.cmd("move %d P%d" % (i, stage))
            pl = [byid[i] for i in here]
            if not pl: return
            e = api.enemy.get(tgt)
            dstr = e["str"] if e else (0 if pr.get("visible") else 150)
            movers = [u for u in pl if u["type"] not in ("art", "rkt", "atg")]
            if not movers: return
            att = sum(u["str"] for u in pl)
            rdy = sum(u["rdy"] for u in movers) / (100.0 * len(movers))
            bon = max([u.get("bonus", 0) or 0 for u in movers] + [0])
            if bon > 1.0: bon /= 100.0
            heavy = sum(1 for u in pl if u["type"] in ("art", "eng", "arm")) / float(len(pl))
            p = _pwin(api, att, dstr, pr, bon, rdy, heavy)
            age = t - c["tp"]
            strong = att >= 3 * dstr and rdy >= 0.6
            dry = (provs.get(stage, {}).get("stock", 1) or 0) <= 0
            go = (dstr == 0 and pr.get("visible")) or \
                 (strong and bon >= 0.4 and p >= 0.5) or \
                 (strong and age > 60 and p >= 0.6) or \
                 (age > 48 and att > 5 * dstr and rdy >= 0.6)
            if go:
                api.count("camp_launch")
                api.cmd("move %s P%d" % (",".join(str(u["id"]) for u in movers), tgt))
                arts = [u["id"] for u in pl if u["type"] in ("art", "rkt", "atg")]
                if arts: api.cmd("hold " + ",".join(map(str, arts)))
                c["phase"] = "go"; c["tl"] = t
                return
            if age > 150 or (dry and age > 72):
                mem.setdefault("bad", []).append(tgt)
                _end_camp(api, ids)
            return
        if ph == "go":
            live = [i for i in ids if byid[i]["str"] >= 35 and byid[i]["prov"] != stage]
            if t - c["tl"] > 60 or (t - c["tl"] > 12 and not live):
                api.count("camp_fail")
                api.cmd("move %s P%d" % (",".join(map(str, ids)), stage))
                c["fails"] = c.get("fails", 0) + 1
                if c["fails"] >= 2:
                    mem.setdefault("bad", []).append(tgt)
                    _end_camp(api, ids)
                else:
                    c["phase"] = "rest"; c["tr"] = t
        return
    foe = mem.get("foe")
    if not foe or not _hostile(api, foe) or foe in (mem.get("avoid") or []): return
    if t - mem.get("camp_end", -999) < 18: return
    nt = _new_target(api, foe, None, set(mem.get("bad", [])))
    if not nt:
        mem["foe_fail"] = mem.get("foe_fail", 0) + 1
        return
    tgt, stage = nt
    sp = api.provs.get(stage, {})
    fighters = [u for u in units if u["id"] not in inop and u["type"] in STRIKE_T
                and u.get("dom", 0) == 0
                and u["str"] >= 75 and u["rdy"] >= 60 and u.get("mor", 70) >= 45
                and u["state"] not in ("routing", "shaken", "assault", "pinned", "refitting")
                and not u["expand"] and not u["explore"]]
    kmax = 160
    k = int(min(kmax, max(16, 0.25 * len(units))))
    def dd(u):
        return _dist(api.provs.get(u["prov"], {}), sp)
    fighters.sort(key=dd)
    pick = fighters[:k]
    if len(pick) < 12: return
    ids = [u["id"] for u in pick]
    api.cmd("move %s P%d" % (",".join(map(str, ids)), stage))
    api.cmd("group strike %s" % ",".join(map(str, ids)))
    recs = [u for u in units if u["type"] == "rec" and u["id"] not in inop]
    rec = None
    if recs:
        recs.sort(key=dd); rec = recs[0]["id"]
        api.cmd("move %d P%d" % (rec, stage))
    mem["camp"] = {"tgt": tgt, "stage": stage, "ids": ids, "phase": "gather", "t0": t, "rec": rec, "fails": 0}
    api.count("camp_start")
    for i in ids: inop.add(i)
    if rec: inop.add(rec)

def _rescue(api, units, inop):
    # bring back units standing with no supplied land of ours next to them, or on cut-off land
    mem = api.mem
    if api.t - mem.get("resc_t", -999) < 12: return
    mem["resc_t"] = api.t
    provs = api.provs
    safe = []
    sset = set()
    for pid, pr in provs.items():
        if pr.get("owner") == "me" and pr.get("supplied", True):
            safe.append((pid, pr)); sset.add(pid)
    if not safe: return
    groups = {}
    for u in units:
        if u["id"] in inop or u["type"] == "rec": continue
        if u["path"] or u["state"] in ("assault", "moving"): continue
        p = u["prov"]
        pr = provs.get(p)
        if pr is None: continue
        if p in sset: continue
        if pr.get("owner") != "me":
            if any(n in sset for n in (pr.get("nbrs") or [])): continue
        groups.setdefault(p, []).append(u["id"])
    for p, ids in groups.items():
        pr = provs.get(p, {})
        best = None; bd = 1e18
        for q, qp in safe:
            d = _dist(pr, qp)
            if d < bd: bd = d; best = q
        if best is not None:
            api.cmd("move %s P%d" % (",".join(map(str, ids)), best))
            api.count("rescue", len(ids))
            for i in ids: inop.add(i)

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

def _war_policy(api, units):
    mem = api.mem; t = api.t
    own = 0
    for pr in api.provs.values():
        if pr.get("owner") == "me": own += 1
    mem["own_now"] = own
    if own > mem.get("own_max", 0):
        mem["own_max"] = own; mem["own_t"] = t
    if t < 300 or t - mem.get("war_chk", -999) < 24: return
    mem["war_chk"] = t
    stalled = t - mem.get("own_t", 0) > 150
    v = mem.get("victim")
    if v and _hostile(api, v):
        cnt, st, fort = _border_factions(api, False)
        if cnt.get(v, 0) > 0 and t - mem.get("last_win", mem.get("victim_t", t)) < 500:
            mem["foe"] = v
            return
        if t - mem.get("victim_t", t) > 300:
            api.cmd("offer %s pact" % v)
            api.count("peace_offer")
            mem["victim"] = None
    if not stalled: return
    if mem.get("avoid"):
        api.count("no_break_avoid"); return
    if _pick_foe(api, units): return
    if api.neutral_border and t < 1500: return
    nv = _choose_victim(api, units)
    if nv:
        api.cmd("break %s" % nv)
        api.count("break")
        mem["victim"] = nv; mem["victim_t"] = t; mem["foe"] = nv
        mem["foe_t"] = t; mem["last_win"] = t; mem["bad"] = []; mem["foe_fail"] = 0
    else:
        api.count("no_victim")

def _calls(api):
    mem = api.mem
    if (api.calls_left or 0) <= 0 or mem.get("called_last"): return
    why = None
    om = mem.get("own_max", 0) or 0
    on = mem.get("own_now", om) or 0
    if api.t > 9500 and om > 0 and on < 0.85 * om:
        why = "Emergency: provinces fell to %d from peak %d. Wars %s." % (on, om, ",".join(api.wars or []))
    elif api.t >= 20200:
        why = "Review at year ~1800: research pace, age vs rivals, wars, spend reserves."
    if not why: return
    mem["called_last"] = True
    try:
        api.call_home(why + " res %d net %s age %s known %d old %s" % (int(api.res), str(api.income), str(api.age), len(api.known or []), str(api.old_units)))
    except Exception:
        pass

def _sea_home(api):
    mem = api.mem
    if api.t - mem.get("sea_t", -999) < 12: return
    mem["sea_t"] = api.t
    stray = [u for u in api.units if u.get("dom", 0) == 0 and u.get("at_sea") and not u.get("path")]
    if not stray: return
    provs = api.provs
    own = [(pid, pr) for pid, pr in provs.items() if pr.get("owner") == "me" and pr.get("coast") and pr.get("supplied", True)]
    if not own: own = [(api.capital, provs.get(api.capital, {}))]
    byz = {}
    for u in stray:
        byz.setdefault(u["prov"], []).append(u["id"])
    for z, ids in byz.items():
        sz = (api.sea or {}).get(z) or {}
        best = None; bd = 1e18
        for pid, pr in own:
            d = _dist(sz, pr)
            if z in (pr.get("coast") or []): d -= 1000
            if d < bd: bd = d; best = pid
        if best is not None:
            api.cmd("move %s P%d" % (",".join(map(str, ids)), best))
            api.count("sea_home", len(ids))

def tick(api):
    mem = api.mem
    units = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea")]
    byid = dict((u["id"], u) for u in units)
    provs = api.provs
    t = api.t
    try: _peace(api)
    except Exception: api.count("peace_err")
    try: _discover(api)
    except Exception: api.count("disc_err")
    try: _research(api)
    except Exception: api.count("res_err")
    try: _diplo(api)
    except Exception: pass
    try: _trade(api)
    except Exception: pass
    try: _market(api)
    except Exception: api.count("mkt_err")
    try: _policies(api)
    except Exception: api.count("pol_err")
    try: _depots(api)
    except Exception: api.count("dep_err")
    try: _economy(api)
    except Exception: api.count("eco_err")
    try: _rails(api, units)
    except Exception: api.count("rail_err")
    try: _refit(api, units)
    except Exception: api.count("refit_err")
    try: _recruit(api, units)
    except Exception: api.count("rec_err")
    try: _war_policy(api, units)
    except Exception: pass
    try: _calls(api)
    except Exception: pass
    try: _sea_home(api)
    except Exception: api.count("sea_err")

    avoid = mem.get("avoid") or []
    if t >= 150:
        foe = mem.get("foe")
        if not foe or not _hostile(api, foe) or foe in avoid or mem.get("foe_fail", 0) > 8 or \
                t - max(mem.get("last_win", 0), mem.get("foe_t", 0)) > 360:
            if foe and foe == mem.get("victim") and _hostile(api, foe) and foe not in avoid:
                nf = foe
            else:
                nf = _pick_foe(api, units)
            if nf != foe:
                mem["foe"] = nf; mem["foe_t"] = t; mem["bad"] = []; mem["last_win"] = t
            else:
                mem["foe_t"] = t
            mem["foe_fail"] = 0

    inop = set()
    ops = mem.setdefault("ops", {})
    for tgt in list(ops.keys()):
        o = ops[tgt]
        ids = [i for i in o["ids"] if i in byid]
        if not ids or provs.get(tgt, {}).get("owner") == "me" or t - o["start"] > 36:
            if ids: api.cmd("front " + ",".join(map(str, ids)))
            del ops[tgt]
        else:
            o["ids"] = ids
            for i in ids: inop.add(i)

    if t >= 150:
        try: _campaign(api, units, byid, inop)
        except Exception: mem["camp"] = None

    try: _rescue(api, units, inop)
    except Exception: api.count("rescue_err")

    # cap units per border province so the front is not starved; reissue rarely
    if t - mem.get("fmax2_t", -9999) >= 240:
        fu = [u["id"] for u in units if u["front"] and not u["expand"]]
        if fu:
            api.cmd("front %d max80" % fu[0])
            mem["fmax2_t"] = t

    # stop prepares/advances against factions we are trying to make peace with
    if avoid and t % 24 == 0:
        on = api.owner_name or {}
        stop = [u["id"] for u in units if u["id"] not in inop and (u.get("plan", -1) or -1) > 0
                and on.get(u.get("plan")) in avoid]
        if stop:
            api.cmd("front " + ",".join(map(str, stop[:400])))
            api.count("stop_avoid", len(stop))
            for i in stop: inop.add(i)

    if t >= 200 and t % 24 == 0:
        try: _garrison(api, units, byid, inop)
        except Exception: api.count("garr_err")
    else:
        for k, uid in (mem.get("garr") or {}).items():
            inop.add(uid)

    try: _trim(api, units, inop)
    except Exception: api.count("trim_err")

    exp_ids = []; front_ids = []; scout_ids = []
    neutral = bool(api.neutral_border)
    ncav_explore = sum(1 for u in units if u["explore"] and u["type"] != "rec")
    for u in units:
        if u["id"] in inop: continue
        if u["front"] or u["expand"] or u["explore"] or u["path"]: continue
        if u["state"] in ("moving", "assault", "preparing", "routing", "refitting"): continue
        if u["type"] == "rec": scout_ids.append(u["id"])
        elif neutral and u["type"] in EXP_T:
            if u["type"] == "cav" and t < 1200 and ncav_explore < 8 and api.unexplored:
                api.cmd("explore %d" % u["id"]); ncav_explore += 1
            else:
                exp_ids.append(u["id"])
        else: front_ids.append(u["id"])
    if scout_ids:
        api.cmd(("explore " if api.unexplored else "front ") + ",".join(map(str, scout_ids)))
    if exp_ids: _expand_cmd(api, exp_ids)
    if front_ids: api.cmd("front " + ",".join(map(str, front_ids)))

    if neutral and t - mem.get("reexp_t", -999) >= 24:
        mem["reexp_t"] = t
        hz = _hostile_zone(api)
        cand = [u["id"] for u in units if u["front"] and not u["expand"] and u["id"] not in inop
                and u["type"] in EXP_T and u["str"] >= 60 and u["prov"] not in hz
                and u["state"] not in ("moving", "assault", "routing", "pinned")]
        frac = 0.9 if t < 1200 else 0.4
        cand = cand[:int(len(cand) * frac) + 1] if cand else []
        if cand: _expand_cmd(api, cand)

    if t < 72: return
    on = api.owner_name or {}
    foe = mem.get("foe")
    cnt = {}; avail = {}
    for u in units:
        cnt[u["prov"]] = cnt.get(u["prov"], 0) + 1
        if u["id"] in inop or u["type"] in ("rec", "mil", "art", "atg"): continue
        if u["str"] < 80 or u["rdy"] < 60 or u["state"] in ("routing", "shaken", "moving", "assault", "pinned"): continue
        if provs.get(u["prov"], {}).get("owner") != "me": continue
        avail.setdefault(u["prov"], []).append(u)
    sent = 0
    for pid in api.border:
        if sent >= 6: break
        pr = provs.get(pid)
        if not pr or pid not in avail or cnt.get(pid, 0) < 2: continue
        for n in pr.get("nbrs", []):
            q = provs.get(n)
            if not q or q.get("owner") != "enemy" or not q.get("visible") or n in ops: continue
            f = on.get(n)
            if not _hostile(api, f) or f in avoid or (foe and f != foe): continue
            e = api.enemy.get(n)
            if e and e.get("n", 0) > 0: continue
            if not avail[pid]: break
            u = avail[pid].pop()
            api.cmd("move %d P%d" % (u["id"], n))
            ops[n] = {"ids": [u["id"]], "start": t}
            api.count("free_grab")
            cnt[pid] -= 1; sent += 1
            break
```
