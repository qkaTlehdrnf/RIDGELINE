The old file refused every war because overreach (0.257) sat just above its 0.25 limit, and its building list stopped at the richest 150 provinces. So army and purse idled.

Changes: one large and one small victim may be fought at once, chosen by weakest border. That should be Nilotica (35k strength seen, my language family, pact ends t13159) and tiny Abyssinia. Their pacts are left to lapse, raids gather 72 h before, and all other pacts are renewed with dated terms. My assaults above 1:1 almost always won, so raids need less superiority and may be larger. War starts stop at overreach 0.5, raids at 0.75. Surplus goes to development, streets, depots, refits and garrisons. Stranded scouts are disbanded and no longer replaced; recruits appear near the war.

```python
class _A(object):
    CACHE = ("provs", "owner_name", "enemy", "border", "units", "tree", "neutral_border", "unexplored",
             "pacts", "met", "known", "model", "unit_costs", "can_raise", "refit_cost", "depots",
             "people", "capital", "mem", "me", "offers_in", "economy", "budget", "market", "tech",
             "powers", "wars", "cities", "stats")
    def __init__(self, api):
        self.__dict__["_api"] = api
    def __getattr__(self, k):
        v = getattr(self.__dict__["_api"], k)
        if k in _A.CACHE: self.__dict__[k] = v
        return v

DISC = ["iron_working", "siege_engines", "roads", "horse_riding", "masonry", "galleys", "irrigation",
        "crop_rotation", "pikes_crossbows", "trebuchet", "stirrup", "sailing", "hillmen",
        "banking", "gunpowder", "matchlock", "navigation", "grenadiers", "dragoons",
        "steam_power", "rifling", "railways", "steel_guns", "vaccination", "sanitation",
        "public_schooling", "ships_of_the_line", "field_engineering", "ironclads", "castles",
        "machine_guns", "fertiliser", "combustion", "heavy_artillery", "tanks", "anti_tank_guns",
        "flight", "bombers", "dreadnoughts", "submarines",
        "assault_rifles", "mechanisation", "heavy_armour", "rocket_artillery", "antibiotics",
        "green_revolution", "jet_engines", "contraception", "carriers",
        "rocketry", "ballistic_missiles", "satellites", "composite_armour", "guided_weapons"]

RESEARCH = ["farming", "conscription", "logistics", "industry", "inf.weapons", "inf.protection",
            "art.weapons", "drilling", "discipline", "drill", "medicine", "mining", "staffwork",
            "grn.weapons", "refining", "cav.weapons", "art.protection", "atg.weapons", "fieldworks",
            "grn.protection", "cav.protection", "mtn.weapons", "arm.weapons", "atg.protection",
            "inf.mobility", "art.mobility", "eng.protection", "arm.protection",
            "eng.weapons", "mtn.protection", "cav.mobility", "grn.mobility", "mtn.mobility"]

MIX = [("inf", 0.42), ("art", 0.18), ("grn", 0.14), ("atg", 0.06), ("mtn", 0.04),
       ("eng", 0.02), ("arm", 0.08), ("cav", 0.04), ("mil", 0.02)]
MIX_DEF = [("inf", 0.40), ("art", 0.25), ("atg", 0.10), ("eng", 0.05), ("mtn", 0.05), ("mil", 0.15)]
MIX_LOWMP = [("art", 0.35), ("atg", 0.25), ("arm", 0.25), ("mil", 0.15)]
VAL = {"res": 1.0, "mp": 0.5, "steel": 8.0, "oil": 7.0, "rare": 9.0, "coal": 8.0, "rubber": 7.0}
STRIKE_T = ("grn", "inf", "mtn", "art", "eng", "arm", "mot", "mec", "hvt", "rkt", "cav")
EXP_T = ("cav", "inf", "mot", "mtn", "grn", "mec", "mil")
GUNS = ("art", "rkt", "atg")
BADSTATE = ("routing", "shaken", "assault", "pinned", "refitting", "moving", "defending")
MAXRAIDS = 20
FRONTMAX = 150
OVER_START = 0.5     # no new war above this overreach
OVER_RAID = 0.75     # no new raid above this overreach
PACT_H = 720

def _ids(l):
    return ",".join(str(i) for i in l)

def _ok(r):
    return str(r).startswith("ok")

def _tdf(pr):
    c = str(pr.get("terrain", "p"))[:1]
    return {"m": 2.0, "h": 1.5, "f": 1.25}.get(c, 1.0) + (0.25 if pr.get("city") else 0.0)

def _dist(a, b):
    return math.hypot((a.get("x", 0) or 0) - (b.get("x", 0) or 0), (a.get("y0", 0) or 0) - (b.get("y0", 0) or 0))

def _nbrs(pr):
    out = list(pr.get("nbrs", []) or [])
    for s in (pr.get("sea") or []):
        if s not in out: out.append(s)
    return out

def _have(api, k):
    if k == "res": return api.res
    if k == "mp": return api.mp
    return (api.stock or {}).get(k, 0) or 0

def _afford(api, cost, keep):
    if not cost: return False
    for k, v in cost.items():
        if k == "res":
            if api.res - v < keep: return False
        elif k != "mp":
            if _have(api, k) < v: return False
    return True

def _hostile(api, f):
    if not f: return False
    p = (api.pacts or {}).get(f)
    return not (p and not p.get("broken_by"))

def _pact_left(api, f):
    """hours a pact still runs; 0 = none"""
    if _hostile(api, f): return 0
    e = (api.pacts or {}).get(f, {}).get("ends")
    return 99999 if e is None else max(0, e - api.t)

def _power(api, f):
    p = (api.powers or {}).get(f) or {}
    try: return float(p.get("land", 0) or 0)
    except Exception: return 0.0

def _own_n(api):
    return float(api.mem.get("own_now", 0) or 1)

def _over(api):
    return (api.people or {}).get("over", 0) or 0

def _victims(api):
    return api.mem.setdefault("victims", {})

# ---------------------------------------------------------------- knowledge
def _is_disc(api, name):
    return name in (api.tree or {})

def _disc_need(e):
    need = e.get("res_now")
    if need is None:
        c = e.get("cost") or {}
        need = c.get("res", 0) if isinstance(c, dict) else 0
    try: return float(need)
    except Exception: return 0.0

def _discover(api):
    tree = api.tree or {}
    api.mem["disc_need"] = 0
    if not tree: return
    busy = [r[0] for r in (api.research or [])]
    if any(_is_disc(api, b) for b in busy): return
    cands = []
    for d in DISC + [x for x in tree if x not in DISC]:
        e = tree.get(d)
        if not e or e.get("status") != "open" or (e.get("gate") or 0) > 0: continue
        cands.append((d, e))
    if not cands: return
    pick = None
    for d, e in cands:
        if (e.get("seeped") or 0) < 0.6:
            pick = (d, e); break
    if pick is None: pick = cands[0]
    need = _disc_need(pick[1])
    if len(busy) >= 2 or api.res - need < 10:
        api.mem["disc_need"] = need
        api.count("disc_wait")
        return
    if _ok(api.cmd("research " + pick[0])): api.count("disc_start")
    else: api.mem["disc_need"] = need

def _research(api):
    busy = [r[0] for r in (api.research or [])]
    if len(busy) >= 2 or any(not _is_disc(api, b) for b in busy): return
    keep = 120 + (api.mem.get("disc_need", 0) or 0)
    tech = api.tech or {}
    for line in RESEARCH + [x for x in tech if x not in RESEARCH]:
        tl = tech.get(line)
        if not tl or tl.get("status") != "open": continue
        if "." in line and line.split(".")[0] not in (api.stats or {}): continue
        if _afford(api, tl.get("cost"), keep):
            if _ok(api.cmd("research " + line)): return

# ---------------------------------------------------------------- realm
def _policies(api):
    mem = api.mem; t = api.t
    if t - mem.get("pol_t", -999) < 48: return
    mem["pol_t"] = t
    pe = api.people or {}
    pol = pe.get("policies") or {}
    can = pe.get("can_choose") or {}
    known = set(api.known or [])
    def setp(area, ch):
        if pol.get(area) == ch or ch not in (can.get(area) or []): return
        if _ok(api.cmd("policy %s %s" % (area, ch))): api.count("policy_" + ch)
    if "public_schooling" in known: setp("family", "equality")
    elif "crop_rotation" in known: setp("family", "natalist")
    if "sanitation" in known: setp("settle", "mixed")
    else: setp("settle", "rural")
    net = api.income or 0
    if (net > 40 and api.res > 1500) or api.res > 50000: setp("health", "public")
    if mem.get("defend") and api.mp < 400 and net > 20: setp("service", "mass")
    elif api.mp > 3000 and not mem.get("defend"): setp("service", "light")
    elif api.mp < 900 and pol.get("service") == "light": setp("service", "standard")
    if api.year < 1750: setp("rule", "assimilate")
    else: setp("rule", "direct")

def _market(api):
    mem = api.mem
    if api.t - mem.get("mkt_t", -999) < 24 or not api.met: return
    mem["mkt_t"] = api.t
    mk = api.market or {}
    keep = {"oil": 6000, "rubber": 3000, "rare": 2500, "steel": 3500, "coal": 5000}
    for g in ("oil", "rubber", "rare", "steel", "coal"):
        ex = _have(api, g) - keep[g]
        sp = (mk.get(g) or {}).get("sell_price", 0) or 0
        if ex >= 15 and sp >= 2.5:
            if _ok(api.cmd("sell %s %d" % (g, int(min(ex, 600))))): api.count("sell_" + g)
    for g, low in (("coal", 600), ("steel", 600)):
        m = mk.get(g) or {}
        ms = m.get("stock", 0) or 0
        if _have(api, g) < low and ms >= 20 and (m.get("buy_price", 99) or 99) < 14 \
                and api.res > 1500 + (mem.get("disc_need", 0) or 0):
            n = 400 if api.res > 15000 else 80
            if _ok(api.cmd("buy %s %d" % (g, int(min(n, ms * 0.9))))): api.count("buy_" + g)

def _economy(api):
    mem = api.mem; t = api.t
    if t - mem.get("eco_t", -99) < 12: return
    mem["eco_t"] = t
    eco = api.economy or {}
    works = eco.get("works") or []
    r = api.res
    maxw = 100 if r > 50000 else 70 if r > 20000 else 40 if r > 10000 else 20 if r > 5000 else 10 if r > 1500 else 5
    n = len(works)
    if n >= maxw: return
    keep = 150 + (mem.get("disc_need", 0) or 0)
    net = api.income
    if r < keep + 40 or (net is not None and net < 3 and r < 20000): return
    rich = r > 10000
    per = 25 if rich else 45          # thousand people wanted for each level of a town
    res = r; coal = _have(api, "coal"); steel = _have(api, "steel")
    busy = set()
    for w in works:
        try: busy.add(w[1])
        except Exception: pass
    provs = api.provs
    plist = list(eco.get("provs") or [])
    plist.sort(key=lambda p: -((p.get("yield_now", 0) or 0) * (p.get("agg", 1) or 1) + (3 if p.get("city") else 0)))
    listed = set(p.get("prov") for p in plist)
    for p in plist:
        if n >= maxw: return
        pid = p.get("prov")
        if pid is None or pid in busy: continue
        pr = provs.get(pid, {})
        if not pr.get("supplied", True): continue
        dev = p.get("dev", 0) or 0; infra = p.get("infra", 0) or 0
        ppl = pr.get("people")
        hands = ppl is None or ppl >= per * (dev + 1)
        c = p.get("dev_cost")
        if isinstance(c, dict) and hands and dev + 1 <= (p.get("room", 0) or 0) and p.get("can_dev") \
                and res - (c.get("res", 0) or 0) >= keep and coal >= (c.get("coal", 0) or 0):
            if _ok(api.cmd("develop P%d" % pid)):
                api.count("develop"); n += 1; busy.add(pid)
                res -= c.get("res", 0) or 0; coal -= c.get("coal", 0) or 0
                continue
        c = p.get("infra_cost")
        if isinstance(c, dict) and (dev >= 1 or rich) and p.get("can_infra") \
                and res - (c.get("res", 0) or 0) >= keep + 60 and steel - (c.get("steel", 0) or 0) >= 130:
            if _ok(api.cmd("build P%d" % pid)):
                api.count("build"); n += 1; busy.add(pid)
                res -= c.get("res", 0) or 0; steel -= c.get("steel", 0) or 0
    # bare land is not in the list above: first streets, and a first town where people live
    if res < keep + 2000: return
    bare = [(-(pr.get("y", 0) or 0), pid) for pid, pr in provs.items()
            if pr.get("owner") == "me" and pid not in busy and pid not in listed
            and pr.get("supplied", True) and (rich or not pr.get("harsh"))]
    bare.sort()
    k = 0
    for _, pid in bare:
        if n >= maxw or k >= (25 if rich else 4) or res < keep + 1000: return
        pr = provs[pid]
        if not (pr.get("dev") or 0) and (pr.get("people") or 0) >= per and coal >= 60:
            if _ok(api.cmd("develop P%d" % pid)):
                api.count("develop_bare"); n += 1; k += 1; res -= 50; coal -= 8
                continue
        if not (pr.get("infra") or 0) and steel >= 260:
            if _ok(api.cmd("build P%d" % pid)):
                api.count("build_bare"); n += 1; k += 1; res -= 30; steel -= 6

def _depot_ids(api):
    out = []
    for k in (api.depots or {}).keys():
        try: out.append(int(k))
        except Exception: pass
    return out

def _depots(api):
    mem = api.mem; t = api.t
    if t - mem.get("dep_t", -999) < 48: return
    mem["dep_t"] = t
    if api.res < 400 + (mem.get("disc_need", 0) or 0): return
    provs = api.provs
    owns = set(pid for pid, pr in provs.items() if pr.get("owner") == "me")
    deps = _depot_ids(api)
    if not deps: return
    if any((api.depots.get(d) or api.depots.get(str(d)) or {}).get("opens_in", 0) for d in deps): return
    if len(deps) >= min(50, max(2, len(owns) // 11 + 1)): return
    dist = dict((d, 0) for d in deps if d in owns)
    fr = list(dist.keys())
    while fr:
        nf = []
        for p in fr:
            for n in _nbrs(provs.get(p, {})):
                if n in owns and n not in dist:
                    dist[n] = dist[p] + 1; nf.append(n)
        fr = nf
    on = api.owner_name or {}
    danger = set()
    for pid in api.border:
        for n in (provs.get(pid) or {}).get("nbrs", []):
            q = provs.get(n)
            if q and q.get("owner") == "enemy" and _hostile(api, on.get(n)):
                danger.add(pid); break
    best = None; bs = -1
    for pid in owns:
        d = dist.get(pid)
        pr = provs[pid]
        if d is None or d < 3 or pid in danger or not pr.get("supplied", True): continue
        s = d + (4 if pr.get("city") else 0) + (pr.get("y", 0) or 0) * 0.3 - (3 if pr.get("harsh") else 0)
        if s > bs: bs = s; best = pid
    if best is not None:
        api.count("depot_open" if _ok(api.cmd("depot P%d 0.3" % best)) else "depot_fail")

def _roads(api):
    mem = api.mem; t = api.t
    if t - mem.get("rail_t", -999) < 72: return
    mem["rail_t"] = t
    known = set(api.known or [])
    spare = api.res - (mem.get("disc_need", 0) or 0)
    kind = None
    if "railways" in known and spare > 3000 and _have(api, "steel") > 300: kind = "rail"
    elif "roads" in known and spare > 600: kind = "road"
    if not kind: return
    provs = api.provs; on = api.owner_name or {}
    deps = [d for d in _depot_ids(api) if d in provs]
    if not deps: return
    vic = _victims(api)
    rows = []
    for b in api.border:
        pb = provs.get(b) or {}
        if pb.get("owner") != "me" or not pb.get("supplied", True): continue
        hot = any((provs.get(n) or {}).get("owner") == "enemy" and (on.get(n) in vic or _hostile(api, on.get(n)))
                  for n in pb.get("nbrs", []))
        rows.append((0 if hot else 1, b))
    rows.sort()
    done = mem.setdefault("rail_done", {})
    k = 0
    for h, b in rows[:40]:
        if k >= (6 if api.res > 20000 else 3 if api.res > 5000 else 2): break
        dep = min(deps, key=lambda d: _dist(provs[d], provs[b]))
        key = "%s:%d:%d" % (kind, dep, b)
        if dep == b or t - done.get(key, -9999) < 1500: continue
        done[key] = t
        if _ok(api.cmd("%s P%d P%d" % (kind, dep, b))): api.count("road_ok"); k += 1

# ---------------------------------------------------------------- army upkeep
def _refit(api, units):
    mem = api.mem
    if api.t - mem.get("refit_t", -999) < 24: return
    mem["refit_t"] = api.t
    if not api.old_units or api.res < 400: return
    rc = api.refit_cost or {}
    provs = api.provs; stock = api.stock or {}
    budget = (api.res - 300 - (mem.get("disc_need", 0) or 0)) * 0.5
    cap = 400 if api.res > 20000 else 150 if api.res > 5000 else 40
    raiding = set(i for r in (mem.get("raids") or []) for i in r["ids"])
    ids = []; used = {}
    for u in units:
        if not u.get("old") or u.get("fighting") or not u.get("can_refit", True): continue
        if u["rdy"] < 65 or u["id"] in raiding: continue
        if provs.get(u["prov"], {}).get("owner") != "me": continue
        c = rc.get(u["type"]) or {}
        if any((stock.get(k, 0) or 0) < used.get(k, 0) + (c.get(k, 0) or 0) for k in ("steel", "oil", "rare")): continue
        cr = c.get("res", 0) or 0
        if cr > budget: break
        budget -= cr
        for k in ("steel", "oil", "rare"): used[k] = used.get(k, 0) + (c.get(k, 0) or 0)
        ids.append(u["id"])
        if len(ids) >= cap: break
    if ids and _ok(api.cmd("refit " + _ids(ids))): api.count("refit", len(ids))

def _recruit_city(api):
    cities = list(api.cities or [])
    provs = api.provs
    vf = provs.get(api.mem.get("vfront"))
    good = [c for c in cities if provs.get(c, {}).get("supplied", True)]
    if not good: return None
    if vf:
        # near the war, but not in the line itself
        inner = [c for c in good if c not in api.border] or good
        return " P%d" % min(inner, key=lambda c: _dist(provs.get(c, {}), vf))
    if api.capital in good: return ""
    return " P%d" % max(good, key=lambda c: provs.get(c, {}).get("mp", 0) or 0)

def _recruit(api, units):
    mem = api.mem
    suf = _recruit_city(api)
    if suf is None: return
    defend = mem.get("defend")
    counts = {}
    for u in units: counts[u["type"]] = counts.get(u["type"], 0) + 1
    if counts.get("rec", 0) < 4 and len(units) < 2000 and api.res > 20 and api.t % 24 == 0:
        api.cmd("recruit rec" + suf)
    own = _own_n(api)
    ucap = int(max(250, 32 * own, api.res / 50.0))
    ucap = min(ucap, 16000)
    if defend: ucap = int(ucap * 1.3)
    if len(units) >= ucap: api.count("unit_cap"); return
    b = api.budget or {}
    us = b.get("upkeep_share")
    r = api.res
    cap = 0.85 if r > 100000 else 0.75 if r > 40000 else 0.68 if r > 15000 else 0.6 if r > 5000 else 0.5
    if defend: cap = min(0.95, cap + 0.15)
    if us is not None and us > cap: api.count("upkeep_cap"); return
    bnet = b.get("net_after_training")
    if bnet is not None and bnet < 0 and r < -bnet * 400: api.count("upkeep_cap"); return
    # below 15 units a province the army comes first, above that the scholars do
    base = 60 if defend else (200 if len(units) < 15 * own else 1500)
    reserve = base + (mem.get("disc_need", 0) or 0)
    ucosts = api.unit_costs or {}
    can = set(api.can_raise or ucosts.keys())
    mix = MIX_LOWMP if api.mp < 250 else (MIX_DEF if defend else MIX)
    mix = [(ty, s) for ty, s in mix if ty in can] or [("inf", 0.8), ("mil", 0.2)]
    ssum = sum(s for ty, s in mix)
    total = max(1, len(units))
    st = dict(api.stock or {})
    res = r; mp = api.mp
    nmax = 40 if res > 60000 else 24 if res > 15000 else 10 if res > 3000 else 5
    for _ in range(min(nmax, ucap - len(units))):
        best = None; bd = -9
        for typ, share in mix:
            c = ucosts.get(typ)
            if not c: continue
            if res - (c.get("res", 0) or 0) < reserve or mp - (c.get("mp", 0) or 0) < 120: continue
            if any((c.get(k, 0) or 0) > 0 and (st.get(k, 0) or 0) < c[k] + 1 for k in ("steel", "oil", "rare")): continue
            d = share / ssum - counts.get(typ, 0) / float(total)
            if d > bd: bd = d; best = typ
        if not best: return
        if not _ok(api.cmd("recruit " + best + suf)): return
        c = ucosts[best]
        res -= c.get("res", 0) or 0; mp -= c.get("mp", 0) or 0
        for k in ("steel", "oil", "rare"): st[k] = (st.get(k, 0) or 0) - (c.get(k, 0) or 0)
        counts[best] = counts.get(best, 0) + 1
        total += 1

def _strays(api, units, inop):
    """scouts lost abroad without supply only eat; send them home for good"""
    if api.t % 24 != 0 or len(units) < 2000: return
    provs = api.provs
    ids = [u["id"] for u in units if u["type"] == "rec" and not u.get("fighting") and u["rdy"] < 10
           and provs.get(u["prov"], {}).get("owner") != "me"]
    if ids and _ok(api.cmd("disband " + _ids(ids))):
        api.count("stray_scouts", len(ids))
        for i in ids: inop.add(i)

# ---------------------------------------------------------------- diplomacy
def _diplo(api):
    mem = api.mem
    vic = _victims(api)
    for o in list(api.offers_in or []):
        try:
            if o.get("kind") in ("pact", "alliance"):
                api.cmd(("reject %s" if o.get("frm") in vic else "accept %s") % o["id"])
            elif o.get("kind") == "trade":
                gv = o.get("you_give") or {}; gt = o.get("they_give") or {}
                ok = not any(str(k).startswith("P") for k in gv)
                if ok:
                    get = sum(VAL.get(k, 1) * v for k, v in gt.items() if not str(k).startswith("P"))
                    give = sum(VAL.get(k, 1) * v for k, v in gv.items())
                    ok = get >= give and all(_have(api, k) - v >= 100 for k, v in gv.items())
                api.cmd(("accept %s" if ok else "reject %s") % o["id"])
            else:
                api.cmd("reject %s" % o["id"])
        except Exception:
            pass
    pacts = api.pacts or {}
    po = mem.setdefault("pact_off", {})
    outs = set(o.get("to") for o in (api.offers_out or []) if o.get("kind") in ("pact", "alliance"))
    border = set((api.fronts or {}).keys())
    sent = 0
    for f in sorted(api.met or [], key=lambda x: 0 if x in border else 1):
        if sent >= 6: break
        if f in vic or f in outs or api.t - po.get(f, -999) < 24: continue
        p = pacts.get(f)
        if p and not p.get("broken_by") and p.get("kind") != "truce" and (p.get("ends") is None or p["ends"] - api.t > 90): continue
        api.cmd("offer %s pact %d" % (f, PACT_H))
        po[f] = api.t; sent += 1

# ---------------------------------------------------------------- whom to fight
def _border_factions(api):
    provs = api.provs; on = api.owner_name or {}; enemy = api.enemy or {}
    cnt = {}; st = {}; mine = {}; seen = set()
    for pid in api.border:
        pr = provs.get(pid)
        if not pr: continue
        for n in _nbrs(pr):
            if n in seen: continue
            q = provs.get(n)
            f = on.get(n)
            if not q or q.get("owner") != "enemy" or not f: continue
            seen.add(n)
            mine.setdefault(f, pid)
            cnt[f] = cnt.get(f, 0) + 1
            e = enemy.get(n)
            s = e["str"] if e else (50 if q.get("visible") else 300)
            st[f] = st.get(f, 0) + s * _tdf(q) * (1 + 0.25 * (q.get("fort", 0) or 0))
    return cnt, st, mine

def _war_policy(api, units):
    mem = api.mem; t = api.t
    if mem.get("ver") != 4:
        # first call of this file: forget the old bookkeeping of wars
        mem["ver"] = 4
        mem["victims"] = {}; mem["cool"] = {}; mem["badt"] = {}; mem["victim"] = None
        mem["raids"] = []; mem["war_chk"] = -999
    if t - mem.get("own_chk", -999) >= 24 or "own_now" not in mem:
        mem["own_chk"] = t
        own = (api.people or {}).get("provinces")
        if not own: own = sum(1 for p in api.provs.values() if p.get("owner") == "me")
        mem["own_now"] = int(own)
    vic = _victims(api)
    cool = mem.setdefault("cool", {})
    # defensive posture only when land is really being lost
    lost = {}
    for r in ((api.losses or {}).get("recent") or []):
        if r.get("cause") == "assault" and t - r.get("tick", -9999) <= 240:
            lost[r.get("to")] = lost.get(r.get("to"), 0) + 1
    won = sum(1 for x in mem.get("wins", []) if t - x <= 240)
    thr = None
    if lost:
        f = max(lost, key=lambda k: lost[k])
        if lost[f] >= 5 and lost[f] > won + 2: thr = f
    if thr:
        if not mem.get("defend"): api.count("defend_on")
        mem["defend"] = thr; mem["def_t"] = t
        if thr in vic:
            cool[thr] = t
            del vic[thr]
    elif mem.get("defend") and t - mem.get("def_t", t) > 96:
        mem["defend"] = None
    if mem.get("defend") or t - mem.get("war_chk", -999) < 24: return
    mem["war_chk"] = t
    cnt, st, mine = _border_factions(api)
    for v in list(vic.keys()):
        d = vic[v]
        left = _pact_left(api, v)
        if left > 0:
            d["win"] = t                      # the clock starts when the pact is over
            if left > 1000 and cnt.get(v):
                if _ok(api.cmd("break %s" % v)): api.count("break")
        if not cnt.get(v) or t - d.get("win", t) >= 480:
            cool[v] = t
            del vic[v]
            api.cmd("offer %s pact %d" % (v, PACT_H))
            api.count("peace_offer")
    if _over(api) <= OVER_START:
        my = sum(u["str"] for u in units if u["type"] in STRIKE_T)
        own = _own_n(api)
        wars = set(api.wars or [])
        have = set(d.get("size") for d in vic.values())
        best = {}
        for f, c in cnt.items():
            if f in vic or t - cool.get(f, -9999) < 1000: continue
            if 1.5 * st[f] > my or _power(api, f) > 2.0 * own: continue
            size = "small" if (st[f] < 30000 and _power(api, f) <= 40) else "big"
            if size in have: continue
            s = st[f] / float(c) * (0.5 if f in wars else 1.0) * (1 + min(1000, _pact_left(api, f)) / 1000.0)
            if size not in best or s < best[size][0]: best[size] = (s, f)
        if not best and not vic: api.count("no_victim")
        for size, (s, f) in best.items():
            vic[f] = {"size": size, "t": t, "win": t}
            api.count("victim_" + size)
    mem["vfront"] = None
    for v, d in vic.items():
        if v in mine and (d.get("size") == "big" or mem["vfront"] is None): mem["vfront"] = mine[v]

# ---------------------------------------------------------------- raids
def _est(api, n, foe):
    provs = api.provs; enemy = api.enemy or {}; on = api.owner_name or {}
    q = provs.get(n, {})
    e = enemy.get(n)
    if e: s = e["str"] * (1.0 if e.get("exact") else 1.2)
    else: s = 0 if q.get("visible") else 300
    for m in q.get("nbrs", []) or []:
        e2 = enemy.get(m)
        if e2 and on.get(m) == foe: s += 0.12 * e2["str"]
    return s

def _need(q):
    return 1.45 * math.sqrt(_tdf(q) * (1 + 0.25 * (q.get("fort", 0) or 0)))

def _targets(api, foe, taken, only=None):
    provs = api.provs; on = api.owner_name or {}
    badt = api.mem.setdefault("badt", {})
    out = {}
    for pid in ([only] if only is not None else api.border):
        pr = provs.get(pid)
        if not pr or not pr.get("supplied", True): continue
        land = set(pr.get("nbrs", []) or [])
        for n in _nbrs(pr):
            q = provs.get(n)
            if n in taken or not q or q.get("owner") != "enemy" or on.get(n) != foe: continue
            if api.t - badt.get(str(n), -9999) < 144: continue
            mult = _need(q)
            if n in (pr.get("river") or []): mult *= 1.25
            if n not in land: mult *= 1.25
            est = _est(api, n, foe)
            # a raid that goes on from a captured province may be smaller than a fresh one
            k = int(max(5 if only is not None else 10, math.ceil(mult * est * 1.2 / 90.0)))
            stock = pr.get("stock", 0) or 0
            if k > (220 if stock >= 400 else 100) or (only is None and k > 15 and stock < 80): continue
            val = 3 + 2 * (q.get("y", 0) or 0) + (q.get("mp", 0) or 0) + (8 if q.get("city") else 0)
            for g in ("steel", "oil", "rare", "coal", "rubber"): val += 2 * (q.get(g, 0) or 0)
            if q.get("harsh"): val *= 0.6
            sc = val / (k + 6.0) * (1.0 if stock >= 200 else 0.7)
            if n not in out or sc > out[n][0]: out[n] = (sc, n, pid, k, mult)
    return sorted(out.values(), reverse=True)

def _raid_step(api, r, byid, taken):
    """returns True while the raid goes on"""
    mem = api.mem; t = api.t; provs = api.provs
    ids = [i for i in r["ids"] if i in byid]
    r["ids"] = ids
    if not ids: return False
    tgt = r["tgt"]; stage = r["stage"]; foe = r.get("foe")
    vic = _victims(api)
    pr = provs.get(tgt, {})
    if pr.get("owner") == "me":
        api.count("raid_win")
        if foe in vic: vic[foe]["win"] = t
        mem["wins"] = [x for x in mem.get("wins", []) if t - x <= 240] + [t]
        good = [i for i in ids if byid[i]["str"] >= 55 and byid[i]["mor"] >= 35]
        stay = [i for i in ids if i not in good] + good[:2]
        good = good[2:]
        nxt = None
        if len(good) >= 5 and foe in vic and _over(api) <= OVER_RAID:
            for x in _targets(api, foe, taken, tgt):
                if x[3] <= len(good): nxt = x; break
        if nxt:
            api.cmd("front " + _ids(stay))
            r.update({"tgt": nxt[1], "stage": tgt, "ids": good, "phase": "gather", "t0": t, "mult": nxt[4]})
            taken.add(nxt[1])
            api.cmd("move %s P%d" % (_ids(good), tgt))
            api.count("raid_chain")
            return True
        api.cmd("front " + _ids(ids))
        return False
    f = (api.owner_name or {}).get(tgt)
    if foe not in vic or (pr.get("owner") == "enemy" and f != foe):
        api.cmd("front " + _ids(ids)); return False
    ph = r["phase"]
    if ph != "go" and provs.get(stage, {}).get("owner") != "me":
        api.cmd("front " + _ids(ids)); return False
    here = [i for i in ids if byid[i]["prov"] == stage and not byid[i]["path"]]
    if ph in ("gather", "prep"):
        lag = [i for i in ids if byid[i]["prov"] != stage and not byid[i]["path"]
               and byid[i]["state"] not in ("moving", "routing")]
        if lag: api.cmd("move %s P%d" % (_ids(lag), stage))
    if not _hostile(api, foe):
        # massed and waiting for the pact to run out
        if _pact_left(api, foe) > 120:
            api.cmd("front " + _ids(ids)); return False
        r["phase"] = "gather"; r["t0"] = max(r["t0"], t - 72)
        return True
    est = _est(api, tgt, foe)
    if ph == "gather":
        if len(here) >= 0.8 * len(ids) or (t - r["t0"] > 168 and len(here) >= 5):
            if est > 150:
                if not _ok(api.cmd("prepare %s P%d" % (_ids(here), tgt))): api.count("prep_fail")
            r["phase"] = "prep"; r["tp"] = t
        elif t - r["t0"] > 300:
            api.cmd("front " + _ids(ids)); return False
        if r["phase"] == "gather": return True
    if r["phase"] == "prep":
        if not here:
            if t - r["tp"] > 48:
                api.cmd("front " + _ids(ids)); return False
            return True
        late = [i for i in here if byid[i].get("plan", -1) != tgt]
        if late and est > 150 and t > r["tp"]: api.cmd("prepare %s P%d" % (_ids(late), tgt))
        att = sum(byid[i]["str"] for i in here)
        rdy = sum(byid[i]["rdy"] for i in here) / float(len(here))
        bon = max([byid[i].get("bonus", 0) or 0 for i in here])
        if bon > 1.0: bon /= 100.0
        age = t - r["tp"]
        stock = provs.get(stage, {}).get("stock", 0) or 0
        easy = est <= 150 and rdy >= 40
        crush = att >= 2.2 * r["mult"] * est and rdy >= 45 and stock >= 2 * len(here)
        strong = att >= r["mult"] * est and rdy >= 58 and (bon >= 0.3 or age >= 48) and \
            (stock >= 3 * len(here) or age >= 96)
        if easy or crush or strong:
            rng = api.stats or {}
            guns = [i for i in here if byid[i]["type"] in GUNS and ((rng.get(byid[i]["type"]) or {}).get("range", 0) or 0) >= 5.7]
            if len(guns) >= len(here): guns = []
            gs = set(guns)
            go = [i for i in here if i not in gs]
            if _ok(api.cmd("move %s P%d" % (_ids(go), tgt))):
                api.count("raid_launch")
                r["phase"] = "go"; r["tl"] = t; r["go"] = go
                return True
        if age > 132 or att * 2.2 < r["mult"] * est:
            mem.setdefault("badt", {})[str(tgt)] = t
            api.count("raid_dropped")
            api.cmd("front " + _ids(ids)); return False
        return True
    # phase go
    go = [i for i in r.get("go", ids) if i in byid]
    fit = [i for i in go if byid[i]["str"] >= 30 and byid[i]["mor"] >= 20 and byid[i]["state"] != "routing"]
    # an assault that is clearly winning is not called off by the clock
    e = (api.enemy or {}).get(tgt)
    left = (e["str"] if e else 0) or 0
    ours = sum(byid[i]["str"] for i in fit)
    hours = 260 if ours >= 1.5 * left else 110
    if t - r["tl"] > hours or len(fit) < max(2, 0.35 * len(ids)):
        mem.setdefault("badt", {})[str(tgt)] = t
        api.count("raid_fail")
        if provs.get(stage, {}).get("owner") == "me": api.cmd("move %s P%d" % (_ids(ids), stage))
        else: api.cmd("front " + _ids(ids))
        return False
    idle = [i for i in fit if not byid[i]["path"] and byid[i]["prov"] != tgt and not byid[i]["fighting"]]
    if idle: api.cmd("move %s P%d" % (_ids(idle), tgt))
    return True

def _raids(api, units, byid, inop):
    mem = api.mem; t = api.t; provs = api.provs
    raids = mem.get("raids") or []
    vic = _victims(api)
    if mem.get("defend") or not vic:
        for r in raids:
            ids = [i for i in r["ids"] if i in byid]
            if ids: api.cmd("front " + _ids(ids))
            for i in ids: inop.add(i)
        mem["raids"] = []
        return
    taken = set(r["tgt"] for r in raids)
    keep = []
    for r in raids:
        old = list(r["ids"])
        try: alive = _raid_step(api, r, byid, taken)
        except Exception:
            alive = False; api.count("raid_err")
            l = [i for i in old if i in byid]
            if l: api.cmd("front " + _ids(l))
        for i in old: inop.add(i)
        if alive: keep.append(r)
    mem["raids"] = keep
    if len(keep) >= MAXRAIDS or _over(api) > OVER_RAID: return
    used = sum(len(r["ids"]) for r in keep)
    limit = int(0.4 * len(units))
    tg = []
    for foe in vic:
        if _pact_left(api, foe) > 72: continue
        for x in _targets(api, foe, taken): tg.append(x + (foe,))
    if not tg:
        if not keep: api.count("no_target")
        return
    tg.sort(reverse=True)
    pool = [u for u in units if u["id"] not in inop and u["type"] in STRIKE_T
            and u["str"] >= 70 and u["rdy"] >= 55 and u.get("mor", 70) >= 40
            and u["state"] not in BADSTATE and not u["path"]
            and not u["expand"] and not u["explore"] and not u.get("garrison")]
    load = {}
    for r in keep: load[r["stage"]] = load.get(r["stage"], 0) + len(r["ids"])
    started = 0
    for sc, n, stage, k, mult, foe in tg:
        if len(keep) >= MAXRAIDS or started >= 4: break
        if n in taken or used + k > limit or k > len(pool): continue
        if load.get(stage, 0) + k > 240: continue
        sp = provs.get(stage, {})
        dc = {}
        for u in pool:
            p = u["prov"]
            if p not in dc: dc[p] = _dist(provs.get(p, {}), sp)
        pool.sort(key=lambda u: dc[u["prov"]])
        pick = pool[:k]
        # an attack needs foot soldiers too, not only catapults
        if all(u["type"] in GUNS for u in pick): continue
        pool = pool[k:]
        ids = [u["id"] for u in pick]
        api.cmd("move %s P%d" % (_ids(ids), stage))
        keep.append({"tgt": n, "stage": stage, "ids": ids, "phase": "gather", "t0": t, "mult": mult, "foe": foe})
        taken.add(n)
        for i in ids: inop.add(i)
        used += k; started += 1
        load[stage] = load.get(stage, 0) + k
        api.count("raid_start")

# ---------------------------------------------------------------- free land and garrisons
def _expand(api, units, inop):
    mem = api.mem; t = api.t
    if t - mem.get("reexp_t", -999) < 24 or mem.get("defend"): return
    mem["reexp_t"] = t
    if _over(api) > 0.5: return
    provs = api.provs; enemy = api.enemy or {}
    sent = mem.setdefault("exq", {})
    for k in list(sent.keys()):
        if t - sent[k] > 96: del sent[k]
    sc = {}
    for pid in api.neutral_border:
        pr = provs.get(pid) or {}
        for n in pr.get("nbrs", []) or []:
            q = provs.get(n)
            if n in sc or not q or q.get("owner") != "neutral" or n in enemy or str(n) in sent: continue
            s = 3 * (q.get("y", 0) or 0) + (q.get("mp", 0) or 0) + (5 if q.get("city") else 0)
            for g in ("steel", "oil", "rare", "coal", "rubber"): s += 3 * (q.get(g, 0) or 0)
            sc[n] = s - (4 if q.get("harsh") else 0)
    if not sc: return
    pool = [u for u in units if u["id"] not in inop and u["type"] in EXP_T and u["type"] != "mil"
            and u["str"] >= 65 and u["rdy"] >= 50 and u["state"] not in BADSTATE and not u["path"]
            and not u["expand"] and not u["explore"] and not u.get("garrison")]
    room = int(0.1 * len(units)) - sum(1 for u in units if u["expand"])
    for n in sorted(sc, key=lambda x: -sc[x])[:8]:
        q = provs[n]
        loc = q.get("locals") or 0
        try: loc = float(loc)
        except Exception: loc = 2.5
        if loc > 25: loc /= 100.0
        k = int(max(5, math.ceil(2.5 * loc * _tdf(q)) + 1))
        if k > room or k > len(pool): continue
        pool.sort(key=lambda u: _dist(provs.get(u["prov"], {}), q))
        ids = [u["id"] for u in pool[:k]]
        if _ok(api.cmd("expand %s P%d x2" % (_ids(ids), n))):
            pool = pool[k:]; room -= k
            sent[str(n)] = t
            for i in ids: inop.add(i)
            api.count("expand_party")

def _garrison(api, units, inop):
    if api.t % 24 != 0: return
    need = 0
    for pr in api.provs.values():
        if pr.get("owner") != "me": continue
        integ = pr.get("integ")
        if (integ is not None and integ < 0.97) or (pr.get("unrest", 0) or 0) > 0.03:
            need += max(1, int(pr.get("garrison_need") or 1))
    if not need: return
    have = sum(1 for u in units if u.get("garrison"))
    lack = min(int(need * 1.1) + 5, int(0.35 * len(units))) - have
    if lack <= 0: return
    pool = [u for u in units if u["id"] not in inop and u["type"] in ("mil", "inf") and not u.get("garrison")
            and u["str"] >= 40 and not u["expand"] and not u["explore"] and not u["path"]
            and u["state"] not in BADSTATE]
    vf = api.provs.get(api.mem.get("vfront"))
    if vf:
        provs = api.provs
        pool.sort(key=lambda u: (0 if u["type"] == "mil" else 1, _dist(provs.get(u["prov"], {}), vf)))
    else:
        pool.sort(key=lambda u: 0 if u["type"] == "mil" else 1)
    ids = [u["id"] for u in pool[:lack]]
    if ids and _ok(api.cmd("garrison " + _ids(ids))):
        api.count("garrison", len(ids))
        for i in ids: inop.add(i)

def _front_cap(api, units, inop):
    """once: no border province holds more front units than its supplies feed"""
    mem = api.mem
    if mem.get("fcap") == FRONTMAX: return
    for u in units:
        if u["front"] and not u["expand"] and u["id"] not in inop:
            if _ok(api.cmd("front %d max%d" % (u["id"], FRONTMAX))):
                mem["fcap"] = FRONTMAX
                api.count("front_cap")
            else: api.count("front_cap_fail")
            return

def tick(api):
    api = _A(api)
    units = [u for u in api.units if u.get("dom", 0) == 0 and not u.get("at_sea")]
    byid = dict((u["id"], u) for u in units)
    inop = set()
    steps = (("war", lambda: _war_policy(api, units)),
             ("mkt", lambda: _market(api)),
             ("disc", lambda: _discover(api)),
             ("res", lambda: _research(api)),
             ("dip", lambda: _diplo(api)),
             ("pol", lambda: _policies(api)),
             ("dep", lambda: _depots(api)),
             ("eco", lambda: _economy(api)),
             ("road", lambda: _roads(api)),
             ("refit", lambda: _refit(api, units)),
             ("rec", lambda: _recruit(api, units)),
             ("stray", lambda: _strays(api, units, inop)),
             ("raids", lambda: _raids(api, units, byid, inop)),
             ("garr", lambda: _garrison(api, units, inop)),
             ("exp", lambda: _expand(api, units, inop)),
             ("fcap", lambda: _front_cap(api, units, inop)))
    for name, fn in steps:
        try: fn()
        except Exception: api.count("err_" + name)

    front_ids = []; scouts = []
    for u in units:
        if u["id"] in inop: continue
        if u["front"] or u["expand"] or u["explore"] or u.get("garrison") or u["path"]: continue
        if u["state"] in ("moving", "assault", "routing", "refitting"): continue
        (scouts if u["type"] == "rec" else front_ids).append(u["id"])
    if scouts: api.cmd(("explore " if api.unexplored and len(units) < 2000 else "front ") + _ids(scouts))
    if front_ids: api.cmd("front " + _ids(front_ids))
```
