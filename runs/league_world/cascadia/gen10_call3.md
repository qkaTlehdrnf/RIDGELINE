We are second, behind kongo. We have 421k res sitting idle, and score is decided first by territory yield. Recruiting has stopped because upkeep share is above 0.85, and the front units are dry with readiness 0.

Changes:
1. **Economy:** keep 10% of the bank as reserve and spend the rest. Allow far more development and infrastructure works at once, and allow infrastructure on any developed province so the development cap rises.
2. **Supply:** build railways instead of roads. About 2,269 road orders were refused as "already built".
3. **Depots:** allow up to 24 depots instead of 12, and open new ones when existing depots are overloaded or the front runs dry.
4. **Reviews:** add a scheduled review at hour 52000.

Everything else stays as it was.

```python
def _tdfn(t):
    c = str(t or "p")[0]
    if c == "m": return 2.0
    if c == "h": return 1.5
    if c == "f": return 1.25
    return 1.0

def _sig(x):
    if x < -30: return 0.0
    if x > 30: return 1.0
    return 1.0 / (1.0 + math.exp(-x))

RESEARCH = ["industry", "conscription", "farming", "logistics", "inf.weapons", "art.weapons",
            "mining", "medicine", "discipline", "staffwork", "drill", "grn.weapons",
            "inf.protection", "fieldworks", "refining", "art.protection", "atg.weapons",
            "cav.weapons", "drilling", "arm.weapons", "inf.mobility", "grn.protection",
            "atg.protection", "arm.protection", "cav.protection", "mtn.weapons",
            "rkt.weapons", "mec.weapons", "mec.protection", "rkt.protection", "hvt.weapons"]

def _open_discs(api):
    out = []
    for d, info in (api.tree or {}).items():
        if info.get("status") != "open":
            continue
        need = info.get("res_now") or (info.get("cost") or {}).get("res", 0) or 0
        out.append((need, d, info))
    out.sort(key=lambda x: x[0])
    return out

def _research(api):
    if len(api.research) >= 2:
        return
    busy = set(r[0] for r in api.research)
    st = api.stock or {}
    res = st.get("res", api.res)
    tree = api.tree or {}
    disc_busy = sum(1 for b in busy if b in tree)
    n = len(api.research)
    reserve = 200 if api.t < 1500 else 500
    opened = False
    for need, d, info in _open_discs(api):
        if n >= 2:
            break
        if d in busy:
            continue
        opened = True
        if res - need < reserve:
            break
        if str(api.cmd("research " + d)).startswith("ok"):
            busy.add(d); n += 1; res -= need; disc_busy += 1
            api.count("disc_" + str(info.get("age", "?"))[:6])
    if n >= 2:
        return
    if opened and disc_busy == 0:
        return
    for line in RESEARCH:
        if n >= 2:
            break
        info = api.tech.get(line)
        if not info or line in busy or info.get("status") != "open":
            continue
        cost = info.get("cost") or {}
        ok = True
        for k, v in cost.items():
            have = res if k == "res" else st.get(k, 0)
            if have < v + (reserve + 200 if k == "res" else 0):
                ok = False
                break
        if not ok:
            continue
        if str(api.cmd("research " + line)).startswith("ok"):
            busy.add(line); n += 1
            res -= cost.get("res", 0)
            if opened:
                break

def _cost(c, key):
    if isinstance(c, dict):
        return c.get(key, 0) or 0
    if key == "res":
        try:
            return float(c or 0)
        except Exception:
            return 0
    return 0

def _econ(api):
    m = api.mem
    t = api.t
    if t - m.get("econ_t", -999) < 12:
        return
    m["econ_t"] = t
    eco = api.economy or {}
    st = dict(api.stock or {})
    if "res" not in st:
        st["res"] = api.res
    works = eco.get("works") or []
    busyp = set()
    ndev = 0
    ninf = 0
    for w in works:
        try:
            busyp.add(w[1])
            if w[0] == "dev":
                ndev += 1
            elif w[0] == "infra":
                ninf += 1
        except Exception:
            pass
    border = api.border or {}
    provs = api.provs
    plist = eco.get("provs") or []
    cand = []
    for e in plist:
        pid = e.get("prov")
        if pid is None or pid in busyp or pid in border:
            continue
        p = provs.get(pid) or {}
        if p and not p.get("supplied", True):
            continue
        cand.append(e)
    res = st.get("res", 0)
    coal = st.get("coal", 0)
    reserve = max(900, res * 0.10)
    maxdev = min(70, 4 + int(max(0, res - reserve) / 1500))
    maxinf = 6 if res < 20000 else 30
    if res > reserve + 200 and ndev < maxdev:
        scored = []
        for e in cand:
            if (e.get("room", 0) or 0) <= (e.get("dev", 0) or 0):
                continue
            c = e.get("dev_cost")
            cr = _cost(c, "res"); cc = _cost(c, "coal")
            if cr <= 0:
                continue
            agg = e.get("agg", 1.0) or 1.0
            base = e.get("base", 1.0) or 1.0
            gain = (base * 0.3 + 0.8) * agg
            if e.get("city"):
                gain *= 1.3
            if e.get("prov") == api.capital:
                gain *= 1.3
            scored.append((gain / (cr + 3 * cc), e["prov"], cr, cc))
        scored.sort(key=lambda s: -s[0])
        for sc, pid, cr, cc in scored:
            if ndev >= maxdev:
                break
            if res - cr < reserve or coal - cc < 30:
                continue
            r = api.cmd("develop P%d" % pid)
            if str(r).startswith("ok"):
                res -= cr; coal -= cc; ndev += 1
                api.count("develop")
            else:
                api.count("develop_fail")
                break
    steel = st.get("steel", 0)
    mindev = 2 if res < 20000 else 1
    if res > reserve + 300 and steel > 40 and ninf < maxinf:
        scored = []
        for e in cand:
            if (e.get("dev", 0) or 0) < mindev:
                continue
            if (e.get("infra", 0) or 0) >= 3:
                continue
            c = e.get("infra_cost")
            cr = _cost(c, "res"); cs = _cost(c, "steel")
            if cr <= 0:
                continue
            full = 1.5 if (e.get("dev", 0) or 0) >= (e.get("room", 0) or 0) else 1.0
            scored.append(((e.get("dev", 0) or 0) * (e.get("agg", 1) or 1) * full, e["prov"], cr, cs))
        scored.sort(key=lambda s: -s[0])
        for sc, pid, cr, cs in scored:
            if ninf >= maxinf:
                break
            if res - cr < reserve or steel - cs < 1500:
                continue
            r = api.cmd("build P%d" % pid)
            if str(r).startswith("ok"):
                res -= cr; steel -= cs; ninf += 1
                api.count("build")
            else:
                break

def _dry_front(api):
    provs = api.provs
    border = api.border or {}
    unitprov = {}
    for u in api.units:
        if u.get("dom", 0) == 0 and not u.get("at_sea"):
            unitprov[u["prov"]] = unitprov.get(u["prov"], 0) + 1
    out = []
    for pid in border:
        p = provs.get(pid)
        if not p or p.get("owner") != "me":
            continue
        if unitprov.get(pid, 0) < 20:
            continue
        cap = 1320 if p.get("city") else 660
        if (p.get("stock", 0) or 0) < cap * 0.2:
            out.append((unitprov[pid], pid))
    out.sort(reverse=True)
    return [p for n, p in out]

def _roads(api, dry):
    m = api.mem
    if api.t - m.get("road_t", -999) < 72:
        return
    m["road_t"] = api.t
    known = api.known or []
    if "roads" not in known:
        return
    st = api.stock or {}
    if st.get("res", api.res) < 3000:
        return
    kind = "rail" if ("railways" in known and st.get("steel", 0) > 2000) else "road"
    deps = [d for d, i in (api.depots or {}).items() if (i.get("opens_in") or 0) <= 0]
    provs = api.provs
    done = 0
    for pid in dry[:8]:
        p = provs.get(pid)
        if not p:
            continue
        x = p.get("x", 0) or 0; y = p.get("y0", 0) or 0
        best, bd = None, 1e9
        for d in deps:
            q = provs.get(d)
            if not q:
                continue
            dd = ((q.get("x", 0) or 0) - x) ** 2 + ((q.get("y0", 0) or 0) - y) ** 2
            if dd < bd:
                best, bd = d, dd
        if best is None or best == pid:
            continue
        r = api.cmd("%s P%d P%d" % (kind, pid, best))
        if not str(r).startswith("ok"):
            r = api.cmd("%s P%d P%d" % (kind, best, pid))
        if str(r).startswith("ok"):
            api.count("road_ok")
            done += 1
        else:
            api.count("road_fail")
        if done >= 5:
            break

def _depots(api, dry):
    m = api.mem
    t = api.t
    if t - m.get("dep_t", -999) < 48:
        return
    m["dep_t"] = t
    deps = api.depots or {}
    if not deps or len(deps) >= 24:
        return
    over = False
    for d, info in deps.items():
        if (info.get("opens_in") or 0) > 0:
            return
        cap = info.get("capacity") or 30
        if (info.get("load") or 0) > cap * 1.0:
            over = True
    if not over and len(dry) < 4:
        return
    st = api.stock or {}
    if st.get("res", api.res) < 700:
        return
    provs = api.provs
    dpos = []
    for d in deps:
        p = provs.get(d)
        if p:
            dpos.append((p.get("x", 0) or 0, p.get("y0", 0) or 0))
    if not dpos:
        return
    dryp = []
    for d in dry:
        p = provs.get(d)
        if p:
            dryp.append((p.get("x", 0) or 0, p.get("y0", 0) or 0))
    border = api.border or {}
    best, bs = None, -1
    for pid, p in provs.items():
        if p.get("owner") != "me" or not p.get("supplied") or pid in deps or pid in border:
            continue
        if p.get("harsh"):
            continue
        bad = False
        for nb in p.get("nbrs", []):
            q = provs.get(nb)
            if q is None or q.get("owner") == "enemy":
                bad = True
                break
        if bad:
            continue
        x = p.get("x", 0) or 0; y = p.get("y0", 0) or 0
        dmin = math.sqrt(min((x - a) ** 2 + (y - b) ** 2 for a, b in dpos))
        if len(dry) >= 4:
            if dmin < 10:
                continue
            near = sum(1 for a, b in dryp if (x - a) ** 2 + (y - b) ** 2 < 400)
            if near == 0:
                continue
            sc = near * 10 + dmin * 0.2 + (5 if p.get("city") else 0)
        else:
            if dmin < 18:
                continue
            sc = dmin * (2.0 if p.get("city") else 1.0)
        if sc > bs:
            best, bs = pid, sc
    if best is not None:
        r = api.cmd("depot P%d" % best)
        api.count("depot_open" if str(r).startswith("ok") else "depot_fail")

def _active_pact(pacts, f):
    pk = pacts.get(f)
    return bool(pk) and not pk.get("broken_by")

def _diplo(api):
    m = api.mem
    t = api.t
    if t - m.get("dip_t", -999) < 24:
        return
    m["dip_t"] = t
    met = list(api.met or [])
    pacts = api.pacts or {}
    cnt = {}
    for p, f in (api.owner_name or {}).items():
        cnt[f] = cnt.get(f, 0) + 1
    target = m.get("target")
    if target and (target not in met or _active_pact(pacts, target)):
        target = None
    if not target and t >= 400:
        best = None
        for f in met:
            c = cnt.get(f, 0)
            if c <= 0 or _active_pact(pacts, f):
                continue
            if best is None or c < cnt.get(best, 0):
                best = f
        target = best
    m["target"] = target
    st = api.stock or {}
    val = {"res": 1.0, "oil": 0.3, "rare": 0.6, "steel": 4.0, "mp": 3.0, "coal": 3.0, "rubber": 0.6}
    for k in ("oil", "rare", "coal", "rubber"):
        if st.get(k, 0) > 5000:
            val[k] = 0.15
    for o in (api.offers_in or []):
        if o.get("kind") == "pact":
            if o.get("frm") != target:
                api.cmd("accept %s" % o.get("id"))
            else:
                api.cmd("reject %s" % o.get("id"))
        elif o.get("kind") == "trade":
            tg = o.get("they_give") or {}
            yg = o.get("you_give") or {}
            gin = sum(val.get(k, 1) * v for k, v in tg.items())
            gout = sum(val.get(k, 1) * v for k, v in yg.items())
            can = all(st.get(k, api.mp if k == "mp" else 0) >= v for k, v in yg.items())
            if can and gin >= gout and "mp" not in yg and "steel" not in yg:
                if "coal" in yg and st.get("coal", 0) - yg.get("coal", 0) < 3000:
                    continue
                api.cmd("accept %s" % o.get("id"))
    pending = set(o.get("to") for o in (api.offers_out or []))
    last = m.setdefault("pact_ask", {})
    for f in met:
        if f == target or f in pending:
            continue
        if _active_pact(pacts, f):
            continue
        if t - last.get(f, -999) < 96:
            continue
        last[f] = t
        api.cmd("offer %s pact" % f)
        api.cmd("say %s Cascadia offers lasting peace: no attacks either way. Pact offered; we will keep it." % f)
    if t - m.get("trade_t", -999) >= 48:
        m["trade_t"] = t
        partners = [f for f in met if _active_pact(pacts, f) and f not in pending]
        k = m.get("tk", 0)
        m["tk"] = k + 1
        goods = []
        for g, keep, lot, price in (("rubber", 2000, 1500, 250), ("coal", 4000, 1500, 250),
                                    ("rare", 2000, 1000, 250), ("oil", 2500, 1000, 200)):
            if st.get(g, 0) - lot > keep:
                goods.append((g, lot, price))
        for i, f in enumerate(partners[:4]):
            if st.get("res", 0) < 4000 and goods:
                g, lot, price = goods[(i + k) % len(goods)]
                api.cmd("offer %s trade %d %s for %d res" % (f, lot, g, price))
                api.count("sell_offer")
            elif st.get("steel", 0) < 1000 and st.get("oil", 0) > 3000:
                api.cmd("offer %s trade 1000 oil for 120 steel" % f)

def _affordable(api, typ, n, st, mp, reserve=40):
    uc = (api.unit_costs or {}).get(typ)
    if not uc:
        return False
    if st.get("res", 0) < uc.get("res", 0) * n + reserve:
        return False
    if mp < uc.get("mp", 0) * n + 5:
        return False
    for k in ("steel", "oil", "rare"):
        if st.get(k, 0) < uc.get(k, 0) * n:
            return False
    return True

def _spend(api, typ, n, st):
    uc = (api.unit_costs or {}).get(typ) or {}
    for k in ("res", "steel", "oil", "rare"):
        st[k] = st.get(k, 0) - uc.get(k, 0) * n
    return uc.get("mp", 0) * n

def _recruit(api, counts, armour_seen, threat):
    m = api.mem
    cap = api.capital
    st = dict(api.stock or {})
    if "res" not in st:
        st["res"] = api.res
    mp = api.mp
    b = api.budget or {}
    gross = b.get("income") or 0
    upu = b.get("upkeep_units") or 0
    share = b.get("upkeep_share") or 0
    if share > 0.85:
        api.count("recruit_stop_upkeep")
        return
    can = set(api.can_raise or [])
    capmil = sum(1 for u in api.units if u.get("type") == "mil" and u.get("prov") == cap)
    if threat and capmil < 30 and _affordable(api, "mil", 2, st, mp):
        if str(api.cmd("recruit mil 2 P%d" % cap)).startswith("ok"):
            mp -= _spend(api, "mil", 2, st)
    inc = (api.income_by or {}).get("res", api.income) or 0
    bank = st.get("res", 0)
    if inc < 0 and bank < 1500:
        return
    if inc < 1 and bank < 400:
        return
    lim = 0.70 if api.t < 2000 else 0.55
    if gross > 0 and upu / float(gross) > lim and bank < 30000 and not threat:
        api.count("recruit_capped")
        return
    cities = m.get("cities")
    if not cities or api.t % 48 < 6:
        cities = [cap]
        for pid, p in api.provs.items():
            if p.get("city") and p.get("owner") == "me" and p.get("supplied") and pid != cap:
                if pid not in api.border:
                    cities.append(pid)
        m["cities"] = cities[:12]
        cities = m["cities"]
    target = {"inf": 0.40, "art": 0.20, "grn": 0.10, "cav": 0.10, "eng": 0.05,
              "atg": 0.10 if armour_seen else 0.04, "arm": 0.08, "mec": 0.05,
              "mtn": 0.03, "rkt": 0.05, "hvt": 0.03}
    if mp < 150:
        target = {"art": 0.35, "atg": 0.2, "arm": 0.2, "rkt": 0.1, "hvt": 0.1, "inf": 0.05}
    target = dict((k, v) for k, v in target.items() if k in can)
    if not target:
        target = {"inf": 1.0}
    rres = 0
    if len(api.research or []) < 2:
        od = _open_discs(api)
        if od:
            rres = od[0][0] * 1.0
    combat = max(1, sum(v for k, v in counts.items() if k != "rec"))
    cnt = dict(counts)
    reserve = (150 if bank < 3000 else bank * 0.05) + rres
    nbatch = 1 if bank < 300 else (3 if bank < 1500 else (6 if bank < 5000 else 12))
    ci = m.get("ci", 0)
    for _ in range(nbatch):
        best, gap = None, -9
        for k, w in target.items():
            g = w - cnt.get(k, 0) / float(combat)
            if g > gap and _affordable(api, k, 2, st, mp, reserve):
                best, gap = k, g
        if best is None:
            break
        city = cities[ci % len(cities)]
        ci += 1
        r = api.cmd("recruit %s 2 P%d" % (best, city))
        if not str(r).startswith("ok"):
            r = api.cmd("recruit %s 2" % best)
            if not str(r).startswith("ok"):
                break
        mp -= _spend(api, best, 2, st)
        cnt[best] = cnt.get(best, 0) + 2
        combat += 2
    m["ci"] = ci

def _refit(api):
    m = api.mem
    if (api.old_units or 0) <= 0:
        return
    if api.t - m.get("refit_t", -999) < 72:
        return
    st = api.stock or {}
    if st.get("res", api.res) < 2000:
        return
    m["refit_t"] = api.t
    oldc = {}
    for u in api.units:
        if u.get("old"):
            oldc[u["type"]] = oldc.get(u["type"], 0) + 1
    budget = st.get("res", api.res) - 1500
    for ty in ("art", "inf", "grn", "atg", "arm", "cav", "eng", "mtn", "mec", "hvt", "rkt"):
        n = oldc.get(ty, 0)
        if n <= 0:
            continue
        rc = (api.refit_cost or {}).get(ty) or {}
        c = (rc.get("res", 0) or 0) * n
        if c > budget:
            continue
        if str(api.cmd("refit old:%s" % ty)).startswith("ok"):
            budget -= c
            api.count("refit")

def _release(api, ids, byid):
    for i in ids:
        u = byid.get(i)
        if not u:
            continue
        if u["type"] == "rec":
            api.cmd("explore %d" % i)
        else:
            api.cmd("front %d" % i)

def _bpct(b):
    b = b or 0
    if b <= 1.0:
        b *= 100.0
    return b

def _calls(api, nprov):
    m = api.mem
    if (api.calls_left or 0) <= 0:
        return
    peak = max(m.get("peak", 0), nprov)
    m["peak"] = peak
    done = m.setdefault("called", {})
    for mark in (14400, 30000, 45000, 52000):
        k = str(mark)
        if api.t >= mark and not done.get(k):
            done[k] = 1
            why = ("Scheduled review year %s: provinces %d (peak %d), units %d, age %s, income %.0f, res %.0f, upkeep share %s."
                   % (api.year, nprov, peak, len(api.units), api.age, api.income or 0, api.res,
                      str((api.budget or {}).get("upkeep_share"))))
            api.call_home(why[:400])
            return
    if peak > 100 and nprov < peak * 0.7 and not done.get("loss"):
        done["loss"] = 1
        api.call_home(("Emergency: provinces fell from %d to %d in year %s." % (peak, nprov, api.year))[:400])

def tick(api):
    m = api.mem
    if "init" not in m:
        m["init"] = 1
        m["garrison"] = []
        m["attacks"] = {}
        m["rec_q"] = 0
        m["fortd"] = {}
    t = api.t
    provs = api.provs
    cap = api.capital
    units = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea")]
    byid = {}
    counts = {}
    for u in units:
        byid[u["id"]] = u
        counts[u["type"]] = counts.get(u["type"], 0) + 1
    if counts.get("rec", 0) >= m.get("rec_q", 0):
        m["rec_q"] = 0
    fortd = m.setdefault("fortd", {})
    if t % 240 == 0:
        for k in list(fortd.keys()):
            if k not in byid:
                del fortd[k]

    enemy = api.enemy or {}
    armour_seen = m.get("armour", False)
    if not armour_seen:
        for e in enemy.values():
            ty = e.get("types") or {}
            try:
                for k in (ty.keys() if hasattr(ty, "keys") else ty):
                    if str(k) in ("arm", "hvt", "mec"):
                        armour_seen = True
                        m["armour"] = True
            except Exception:
                pass

    capp = provs.get(cap, {})
    threat = False
    for nb in capp.get("nbrs", []) + [cap]:
        if nb in enemy:
            threat = True

    try:
        nprov = sum(1 for p in provs.values() if p.get("owner") == "me")
        if t % 24 == 0:
            _calls(api, nprov)
    except Exception:
        pass
    try:
        _diplo(api)
    except Exception:
        api.count("diplo_err")
    dry = []
    if t % 24 == 0:
        try:
            dry = _dry_front(api)
            m["ndry"] = len(dry)
        except Exception:
            api.count("dry_err")
    try:
        if dry:
            _depots(api, dry)
            _roads(api, dry)
        elif t % 48 == 0:
            _depots(api, [])
    except Exception:
        api.count("logi_err")
    try:
        _research(api)
    except Exception:
        api.count("research_err")
    try:
        _econ(api)
    except Exception:
        api.count("econ_err")
    try:
        _recruit(api, counts, armour_seen, threat)
    except Exception:
        api.count("recruit_err")
    try:
        _refit(api)
    except Exception:
        pass

    gar = [g for g in m["garrison"] if g in byid]
    attackers = set()
    for a in m["attacks"].values():
        for i in a["ids"]:
            attackers.add(i)
    gset = set(gar)
    for u in units:
        uid = u["id"]
        if uid in gset or uid in attackers:
            continue
        if u["front"] or u["expand"] or u["explore"] or u["path"]:
            continue
        if u["state"] in ("routing", "shaken", "refitting", "digging"):
            continue
        typ = u["type"]
        if typ == "rec":
            if api.unexplored:
                api.cmd("explore %d" % uid)
            continue
        if len(gar) < 4 and typ in ("inf", "mil", "eng", "atg", "grn") and u["prov"] == cap:
            gar.append(uid); gset.add(uid)
            api.cmd("fortify %d" % uid)
            continue
        if typ == "mil":
            if u["prov"] == cap:
                if not fortd.get(uid):
                    fortd[uid] = 1
                    api.cmd("fortify %d" % uid)
            else:
                api.cmd("front %d" % uid)
            continue
        if api.neutral_border and typ not in ("art", "atg", "rkt"):
            api.cmd("expand %d" % uid)
        else:
            api.cmd("front %d" % uid)
    m["garrison"] = gar

    for tgt in list(m["attacks"].keys()):
        a = m["attacks"][tgt]
        ids = [i for i in a["ids"] if i in byid]
        a["ids"] = ids
        owner = provs.get(tgt, {}).get("owner")
        age = t - a["t0"]
        fighters = [i for i in ids if byid[i]["type"] != "rec"]
        if not fighters or owner == "me" or age > 220 or (a["phase"] == "go" and t - a.get("tg", t) > 72):
            if owner == "me":
                api.count("grab_ok" if a.get("grab") else "attack_ok")
            _release(api, ids, byid)
            del m["attacks"][tgt]
            continue
        if a["phase"] == "prep":
            e = enemy.get(tgt)
            astr = sum(byid[i]["str"] for i in fighters)
            if e:
                dstr = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.3)
                fneed = 2.0 + 0.8 * (a.get("fort", 0) or 0)
                if (astr + 1.0) / (dstr + 1.0) < fneed:
                    _release(api, ids, byid)
                    del m["attacks"][tgt]
                    continue
            lost = [i for i in fighters if byid[i].get("plan") != tgt and not byid[i]["path"]]
            if lost:
                api.cmd("prepare %s P%d" % (",".join(str(i) for i in lost), tgt))
            bs = [_bpct(byid[i].get("bonus", 0)) for i in fighters]
            avgb = sum(bs) / float(len(bs))
            rdy = sum(byid[i]["rdy"] for i in fighters) / float(len(fighters))
            if (avgb >= 45 and rdy >= 60) or (avgb >= 65 and rdy >= 50) or (age >= 130 and avgb >= 35 and rdy >= 55):
                api.cmd("move %s P%d" % (",".join(str(i) for i in fighters), tgt))
                a["phase"] = "go"
                a["tg"] = t
                api.count("attack_launch")
            elif age >= 170:
                _release(api, ids, byid)
                del m["attacks"][tgt]
                continue

    maxa = min(24, 4 + len(units) // 120)
    if len(m["attacks"]) >= maxa:
        return

    model = api.model or {}
    w = model.get("w"); mean = model.get("mean"); std = model.get("std"); b0 = model.get("b", 0)
    busy = attackers | gset
    byprov = {}
    for u in units:
        if u["id"] in busy or u["type"] in ("rec", "mil"):
            continue
        if u["str"] < 80 or u["rdy"] < 60 or u["state"] in ("routing", "shaken", "pinned", "refitting"):
            continue
        byprov.setdefault(u["prov"], []).append(u)
    recs = [u for u in units if u["type"] == "rec" and u["id"] not in attackers and u["str"] > 40]
    caps = set((api.enemy_capitals or {}).values())
    target = m.get("target")
    names = api.owner_name or {}
    pacts = api.pacts or {}
    cands_all = []
    for tgt, e in enemy.items():
        if tgt in m["attacks"]:
            continue
        tp = provs.get(tgt)
        if not tp or tp.get("owner") == "me":
            continue
        own = names.get(tgt)
        if own and _active_pact(pacts, own):
            continue
        fort = tp.get("fort", 0) or 0
        per = 40 if fort < 2 else 150
        cands = []
        dirs = 0
        srcs = []
        for nb in tp.get("nbrs", []):
            pn = provs.get(nb)
            if not pn or pn.get("owner") != "me" or nb == cap:
                continue
            lst = byprov.get(nb)
            if lst:
                lst2 = sorted(lst, key=lambda u: 0 if u["type"] in ("art", "eng", "grn") else 1)
                cands.extend(lst2[:per])
                dirs += 1
                srcs.append(nb)
        if len(cands) < 5:
            continue
        astr = sum(u["str"] for u in cands)
        dstr = (e.get("str", 0) or 0) * (1.0 if e.get("exact") else 1.4)
        ratio = (astr + 1.0) / (dstr + 1.0)
        heavy = sum(1 for u in cands if u["type"] in ("art", "eng", "arm", "rkt", "hvt")) / float(len(cands))
        need = 2.4 + 1.0 * fort
        if tgt in (tp.get("river") or []) or any(s in (tp.get("river") or []) for s in srcs):
            need += 0.6
        if ratio < need:
            continue
        if fort >= 2 and heavy < 0.2:
            continue
        rdy = sum(u["rdy"] for u in cands) / float(len(cands)) / 100.0
        x = [math.log(ratio), _tdfn(tp.get("terrain")), fort,
             1 if tp.get("city") else 0, 0.5, max(rdy, 0.7), heavy, dirs]
        if w and mean and std:
            z = b0
            for i in range(min(len(w), len(x))):
                s = std[i] if std[i] else 1
                z += w[i] * (x[i] - mean[i]) / s
            p = _sig(z)
        else:
            p = 0.7 if ratio > 3 else 0.5
        if tgt in caps:
            p += 0.25
        score = p + 0.02 * (tp.get("y", 0) or 0) + (0.05 if tp.get("city") else 0)
        if target and own == target:
            score += 0.3
        if p >= 0.5:
            cands_all.append((score, tgt, cands, srcs, fort))
    cands_all.sort(key=lambda c: -c[0])
    used = set()
    for score, tgt, cands, srcs, fort in cands_all:
        if len(m["attacks"]) >= maxa:
            break
        cs = [u for u in cands if u["id"] not in used]
        if len(cs) < 5:
            continue
        ids = [u["id"] for u in cs]
        r = api.cmd("prepare %s P%d" % (",".join(str(i) for i in ids), tgt))
        if not str(r).startswith("ok"):
            continue
        for i in ids:
            used.add(i)
        if recs and srcs:
            rc = recs.pop(0)
            api.cmd("move %d P%d" % (rc["id"], srcs[0]))
            ids.append(rc["id"])
        m["attacks"][tgt] = {"ids": ids, "t0": t, "phase": "prep", "fort": fort}
        api.count("prep_f%d" % min(3, fort))

    grabs = 0
    for tgt, tp in provs.items():
        if grabs >= 6:
            break
        if tp.get("owner") != "enemy" or not tp.get("visible") or tgt in enemy or tgt in m["attacks"]:
            continue
        own = names.get(tgt)
        if own and _active_pact(pacts, own):
            continue
        if (tp.get("fort", 0) or 0) >= 2:
            continue
        pick = []
        for nb in tp.get("nbrs", []):
            pn = provs.get(nb)
            if not pn or pn.get("owner") != "me" or nb == cap:
                continue
            for u in byprov.get(nb, []):
                if u["id"] in used:
                    continue
                if len(byprov.get(nb, [])) < 4:
                    break
                pick.append(u["id"])
                if len(pick) >= 3:
                    break
            if len(pick) >= 3:
                break
        if len(pick) < 2:
            continue
        r = api.cmd("move %s P%d" % (",".join(str(i) for i in pick), tgt))
        if not str(r).startswith("ok"):
            continue
        for i in pick:
            used.add(i)
        m["attacks"][tgt] = {"ids": pick, "t0": t, "phase": "go", "tg": t, "grab": 1}
        grabs += 1
        api.count("grab_launch")
```