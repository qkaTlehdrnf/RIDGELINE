"""People and rule (v15, world map only).

Population: every land province has people (thousands). They grow towards what the land can feed, which depends on the owner's
discoveries and on how built-up the province is; war kills them. More people give more manpower and somewhat more res.
Each faction chooses standing policies (family, service, settlement, borders, health, rule) that trade births, workers, soldiers and loyalty.

Rule: land a faction takes is not at once part of it. Each province has an integration share for its owner that rises over generations;
until then it yields little and can rise against its owner. A realm larger than its age can administer, and land far from its depots,
loses yield to corruption and grows restless."""
import math
from . import data as D, ages as A

AXES = D.POLICIES


def dt_years(tick=0): return 24.0 * A.CAL_YEARS / A.CAL_HOURS * A.pace(tick)


def fert_eff(pr, era):
    """What the land is worth to a people of that age: rich land is rich from the start, thin land opens up with the plough, the railway and the tractor."""
    f = getattr(pr, "fert", 1.0)
    return f if f >= 1.0 else f + (max(f, getattr(pr, "ftop", 1.0)) - f) * D.FERT_OPEN[min(len(D.FERT_OPEN) - 1, era)]


def init(g):
    n = g.n; sea0 = g.sea0; P = g.provs
    g.pop = [0.0] * n; g.pop0 = [1.0] * n; g.integ = [1.0] * n; g.core = [-1] * n; g.unrest = [0.0] * n
    g.soc_y = [1.0] * n; g.soc_mp = [1.0] * n
    for p in g.players:
        p.policy = {ax: opts[0][0] for ax, opts in AXES.items()}; p.policy_t = {}; p.policy_w = {ax: 1.0 for ax in AXES}
        p.realm = dict(size=0, admin=0, over=0.0); p.pop = 0.0; p.pop_rate = 0.0; p.health_cost = 0.0
    if not g.ages: return
    raw = [0.0] * n; top = [0.0] * n; reg = [0] * n; R = D.POP_REGIONS; nr = len(R); s1 = [0.0] * nr; s2 = [0.0] * nr; last = len(D.FERT_OPEN) - 1
    world = all(getattr(P[i], "lon", None) is not None for i in range(sea0) if P[i].terrain != "water")
    for i in range(sea0):
        pr = P[i]
        if pr.terrain == "water": continue
        v = (D.POP_LAND + pr.mp + D.POP_Y * pr.y) * (D.POP_CITY if pr.city else 1.0) * (D.POP_HARSH if pr.biome else 1.0)
        f = getattr(pr, "fert", 1.0); raw[i] = v * f * (D.POP_JUNGLE if i in g.jungle else 1.0); top[i] = v * fert_eff(pr, last)
        if world:
            for k, r in enumerate(R):
                if r[1](pr.lat, pr.lon): reg[i] = k; break
        s1[reg[i]] += raw[i]; s2[reg[i]] += top[i]
    g.pop1 = [0.0] * n
    if world:                                                # the real map: people of the year 1 and the room of each land from the historical tables
        scale = D.POP_WORLD0 / sum(r[2] for k, r in enumerate(R) if s1[k] > 0)
        for i in range(sea0):
            if raw[i] > 0: k = reg[i]; g.pop[i] = g.pop1[i] = raw[i] / s1[k] * R[k][2] * scale; g.pop0[i] = max(1e-6, top[i] / s2[k] * R[k][3] / D.POP_FULL)
    else:
        k = D.POP_WORLD0 / max(1e-9, sum(raw))
        for i in range(sea0):
            if raw[i] > 0: g.pop[i] = g.pop1[i] = raw[i] * k; g.pop0[i] = g.pop[i] * 1.5 * fert_eff(P[i], last) / getattr(P[i], "fert", 1.0)
    for i in range(sea0):
        if g.owner[i] >= 0: g.core[i] = g.owner[i]
    g.home = list(g.core)                                    # v18: whose homeland a province was in the year 0 (see Game.restore)
    for i in range(sea0):
        if g.owner[i] >= 0: g.players[g.owner[i]].pop += g.pop[i]


def changed(g, q, old, new):
    """A province has a new owner."""
    if not getattr(g, "integ", None) or q >= g.sea0: return
    g.unrest[q] = 0.0
    if D.RULED and new >= 0 and old >= 0 and getattr(g, "home", None) and g.home[q] == old and g.ages and D.NATION_POP24[min(A.era_of(g.players[new]), len(D.NATION_POP24) - 1)]:
        g.unrest[q] = D.RETAKE_UNREST                             # v33: a nation put down in its own land is not a nation reconciled
    if new < 0: g.integ[q] = 1.0; return
    g.integ[q] = D.INTEG_BACK if g.core[q] == new else (D.INTEG_FREE if old < 0 else D.INTEG_TAKEN)


def is_nation(p, era=None):
    """Is this faction in the age of nations (v34: the nation in arms)?"""
    if not D.LEVY: return False
    if era is None: era = A.era_of(p)
    return D.NATION_POP24[min(era, len(D.NATION_POP24) - 1)] > 0


def lock_of(p, ax):
    """Years before this policy area can be changed again."""
    return D.LEVY_LOCK if ax == "service" and is_nation(p) else D.POLICY_LOCK


def _w(p, ax):
    """(option row, weight 0..1 with which it already works)"""
    o = p.policy[ax]
    for row in AXES[ax]:
        if row[0] == o: return row[2], p.policy_w.get(ax, 1.0)
    return {}, 0.0


def mult(p, key):
    """Product over the policy axes of one kind of effect, each phased in."""
    m = 1.0
    for ax in AXES:
        fx, w = _w(p, ax); v = fx.get(key)
        if key == "births" and "births_then" in fx and has(p, D.BIRTHS_THEN): v = fx["births_then"]
        if v is not None: m *= 1.0 + (v - 1.0) * w
    return m


def has(p, t):
    """The discovery, or its practice come from abroad (people only)."""
    return t in p.known or t in getattr(p, "practice", ())


def cap_mult(p, works=None):
    """What the land feeds with this faction's knowledge. works None: all of it; True: only the part that needs works on the spot
    (D.WORKS_TECH); False: only the part that needs none."""
    m = 1.0; pr = getattr(p, "practice", ())
    for t, v in D.POP_CAP_TECH.items():
        if works is not None and (t in D.WORKS_TECH) != works: continue
        if t in p.known or t in pr: m *= v
    return m


def base_rate(p):
    r = D.POP_R; pr = getattr(p, "practice", ())
    for t, v in D.POP_R_TECH.items():
        if t in p.known or t in pr: r += v
    return r


def admin_cap(g, p):
    base = D.ADMIN[A.era_of(p)]; dep = D.ADMIN_DEPOT * sum(1 for d in p.depots if d not in p.depot_build and g.owner[d] == p.id)
    return base + (min(dep, int(base * D.ADMIN_DEPOT_MAX)) if D.SINEWS else dep)                    # v29: depots add at most the age's own number again


def options(p, ax):
    """Options of an axis this faction may choose now."""
    return [o for o, need, fx, word in AXES[ax] if need is None or need in p.known]


def order_policy(g, pid, ax, opt):
    p = g.players[pid]
    if not g.ages: return "policies exist only in the long war"
    if ax not in AXES: return "no such policy area '%s' (%s)" % (ax, ", ".join(AXES))
    row = next((r for r in AXES[ax] if r[0] == opt), None)
    if row is None: return "no such choice '%s' for %s (%s)" % (opt, ax, ", ".join(r[0] for r in AXES[ax]))
    if row[1] is not None and row[1] not in p.known: return "%s %s needs the discovery %s" % (ax, opt, row[1])
    if p.policy[ax] == opt: return "%s is already %s" % (ax, opt)
    t0 = p.policy_t.get(ax)
    lock = lock_of(p, ax)
    if t0 is not None and A.year_f(g.tick) - A.year_f(t0) < lock: return "%s was changed in the year %d and cannot change again before the year %d" % (ax, A.year(t0), A.year(t0) + lock + 1)
    p.policy[ax] = opt; p.policy_t[ax] = g.tick; p.policy_w[ax] = 0.0
    g.event(pid, "policy", "%s policy is now %s; it takes full effect over %d years" % (ax, opt, D.LEVY_PHASE if lock != D.POLICY_LOCK else D.POLICY_PHASE))
    return None


def plague_day(g):
    """v29, the great dying (see D.PLAGUE): once a faction of one world holds land in the other, the peoples of the zone that had been apart die of the newcomers' diseases."""
    if not (D.PLAGUE and g.ages): return
    P = g.provs; S0 = g.sea0; z = g.__dict__.get("_pz")
    if z is None:
        z = g._pz = [next((k for k, (nm, f) in enumerate(D.PLAGUE_ZONES) if P[i].lon is not None and f(P[i].lat, P[i].lon)), -1) for i in range(S0)]
    st = g.__dict__.setdefault("plague", {}); own = g.owner; yr = A.year_f(g.tick)
    if len(st) < len(D.PLAGUE_ZONES):
        seat = {p.id: z[p.capital] for p in g.players if p.alive and p.capital is not None and 0 <= p.capital < S0}
        for i in range(S0):
            o = own[i]
            if o < 0 or o not in seat or seat[o] == z[i] or abs(P[i].lat) >= D.PLAGUE_LAT: continue
            for k in (z[i], seat[o]):
                if k >= 0 and k not in st:
                    st[k] = yr
                    for q in g.players:
                        if q.alive and (q.id == o or seat.get(q.id) == k): g.event(q.id, "news", "the crowd diseases of the Old World have reached %s: its peoples will fall to %d%% of their number over %d years" % (D.PLAGUE_ZONES[k][0], round(D.PLAGUE_LEFT * 100), D.PLAGUE_YEARS))
        zl = g.__dict__.get("_zland") if D.CHART else None       # v30: the sickness travels with the ships, ahead of any conquest (Crosby 1972: smallpox reached Hispaniola in 1518 and the mainland before Cortes took Tenochtitlan)
        if zl:
            for p in g.players:
                if not p.alive or p.sail <= 0 or p.id not in seat: continue
                for sz in g.searange[p.id]:
                    for i in zl.get(sz, ()):
                        if z[i] == seat[p.id] or abs(P[i].lat) >= D.PLAGUE_LAT or own[i] == p.id: continue
                        for k in (z[i], seat[p.id]):
                            if k >= 0 and k not in st:
                                st[k] = yr
                                for q in g.players:
                                    if q.alive and (q.id == p.id or seat.get(q.id) == k): g.event(q.id, "news", "the crowd diseases of the Old World have reached %s with the ships: its peoples will fall to %d%% of their number over %d years" % (D.PLAGUE_ZONES[k][0], round(D.PLAGUE_LEFT * 100), D.PLAGUE_YEARS))
    if not st: return
    dt = dt_years(g.tick); pop = g.pop
    for k, y0 in st.items():
        if yr - y0 >= D.PLAGUE_YEARS: continue
        f = D.PLAGUE_LEFT ** (min(dt, D.PLAGUE_YEARS - (yr - y0)) / D.PLAGUE_YEARS)
        for i in range(S0):
            if z[i] == k: pop[i] *= f


def day(g):
    """Once a day, before the day's yields are worked out."""
    if not g.ages: return
    dt = dt_years(g.tick); P = g.provs; sea0 = g.sea0; own = g.owner; pop = g.pop; pop0 = g.pop0; pop1 = getattr(g, 'pop1', None) or [0.0] * g.n; last = len(D.FERT_OPEN) - 1; dev = g.dev; integ = g.integ; unrest = g.unrest; pos = g.pos
    fought = set(k for k in g.battles if k < sea0); soc_y = g.soc_y; soc_mp = g.soc_mp
    room = g.__dict__.get("feeds")
    if room is None or len(room) != g.n: room = g.feeds = [0.0] * g.n      # v37: what each province feeds today (for famines)
    lost = g.__dict__.get("lost")
    lcap = D.POP_LOCAL_CAP[min(len(D.POP_LOCAL_CAP) - 1, g.local_era)]
    lr = D.POP_LOCAL_R[min(len(D.POP_LOCAL_R) - 1, g.local_era)]
    for i in range(sea0):                                    # peoples under no faction
        if own[i] >= 0 or pop[i] <= 0: continue
        K = max(pop0[i] * D.POP_ROOM0 * lcap * fert_eff(P[i], g.local_era) / fert_eff(P[i], last), pop1[i] * D.POP_KEEP); x = pop[i]
        room[i] = K
        pop[i] = x + lr * dt * x * (1.0 - x / K) if x < K else x - D.POP_FALL * dt * (x - K)
        if lost and lost[i] > 0 and x < K: b_ = min(lost[i], D.POP_RECOVER * dt * x * (1.0 - x / K)); pop[i] += b_; lost[i] -= b_      # v37
        soc_y[i] = soc_mp[i] = 1.0
    ey = D.POP_EXP_Y; em = D.POP_EXP_MP; revolts = []
    mean = sum(pop[i] for i in range(sea0)) / float(max(1, sea0)); g.pop_mean = mean; ea = D.POP_ABS; amin = D.POP_ABS_MIN      # v27: yields follow the people of the province against the world's mean
    for p in g.players:
        if not p.alive: p.pop = 0.0; continue
        for ax in AXES:
            if p.policy_w[ax] < 1.0: p.policy_w[ax] = min(1.0, p.policy_w[ax] + dt / D.POLICY_PHASE)
        era = A.era_of(p); owned = g.owned[p.id]; n = sum(1 for i in owned if i < sea0)
        nat = is_nation(p, era); lx = D.LEVY_EXP; lref = D.LEVY_REF
        if nat and p.policy_w["service"] < 1.0: p.policy_w["service"] = min(1.0, p.policy_w["service"] + dt / D.LEVY_PHASE)
        drawn = 1.0
        if D.LEVY and p.levied and p.pop > 0: drawn = max(0.5, 1.0 - p.levied / 1000.0 / p.pop)      # v34: the men who were raised have left the people (those sent home came back)
        p.levied = 0.0
        cap = admin_cap(g, p); load = float(n); home_ = getattr(g, "home", None)
        if D.RULED and home_ and mean > 0: load = sum(1.0 if (home_[i] == p.id or integ[i] >= 1.0) else max(1.0, pop[i] / mean) for i in owned if i < sea0)      # v33: the weight of the ruled
        over = max(0.0, load / float(cap) - 1.0); p.realm = dict(size=n, load=round(load, 1), admin=cap, over=round(over, 3))
        cm = cap_mult(p) * mult(p, "cap"); cmw = cap_mult(p, True) - 1.0 if D.WORKS else 0.0; cm0 = cap_mult(p, False) * mult(p, "cap"); infra_ = g.infra; r0 = base_rate(p) * mult(p, "births") + (D.HEALTH_R * _w(p, "health")[1] if p.policy["health"] == "public" else 0.0)
        city_r = mult(p, "city_births") if not has(p, "sanitation") else mult(p, "city_births_clean")
        wy = mult(p, "res"); wm = mult(p, "mp"); icm = mult(p, "integ"); urm = mult(p, "unrest"); capd = mult(p, "cap_dev"); capr = mult(p, "cap_rural")
        hops = g.hops[p.id] if p.id < len(g.hops) and g.hops[p.id] else {}; sup = p.supplied; reach = D.REACH[era]
        home = getattr(g, "home", None); mine = 0.0; theirs = 0.0                 # v22 (D.ASSIM): the few do not absorb the many
        if home:
            for i in owned:
                if i >= sea0: continue
                if (home[i] != p.id if D.PEOPLES else home[i] >= 0 and home[i] != p.id) and integ[i] < 1.0: theirs += pop[i]      # v24 (D.PEOPLES): free peoples' land counts too
                else: mine += pop[i]
        assim = min(1.0, mine / (D.ASSIM * theirs)) if theirs > 0 else 1.0; p.realm["assim"] = round(assim, 3)
        cdist = g.cap_dist(p.id) if D.SINEWS else None; creach = D.CAP_REACH[era]
        tot = 0.0; before = p.pop; openb = p.policy["borders"] == "open"; jungle = g.jungle; fever = D.FEVER_CAP if not has(p, D.FEVER_CURE) else 1.0; wild = D.WILD_REMOTE[era]
        for i in sorted(owned):
            if i >= sea0: continue
            d = dev[i]; x = pop[i] * drawn; fe = fert_eff(P[i], era)       # pop0 = the land's room with the knowledge of the year 0 once it is fully opened; thin land not yet opened holds less
            if cmw > 0.0: cm = cm0 * (1.0 + cmw * min(1.0, D.WORKS_MIN + (1.0 - D.WORKS_MIN) * infra_[i] / D.WORKS_FULL))      # v31: the works of the land (see D.WORKS)
            K = max(pop0[i] * D.POP_ROOM0 * cm * ((1.0 + D.POP_DEV_CAP * d) * capd if d > 0 else capr) * (fever if i in jungle else 1.0) * fe / fert_eff(P[i], last), pop1[i] * D.POP_KEEP)
            room[i] = K
            r = r0 / (1.0 + D.POP_DEV_DROP * d) * (city_r if d > 0 else 1.0)
            if i in fought: x *= max(0.0, 1.0 - min(D.POP_BATTLE, 1.0 - (1.0 - D.POP_BATTLE_YEAR) ** dt))
            elif x < K:
                x += r * dt * x * (1.0 - x / K)
                if lost and lost[i] > 0: b_ = min(lost[i], D.POP_RECOVER * dt * x * (1.0 - x / K)); x += b_; lost[i] -= b_      # v37: land emptied by plague or famine fills again
            else: x -= D.POP_FALL * dt * (x - K)
            if openb and x < K:                                   # open borders: people come from crowded land next door that is not yours
                for b in P[i].nbrs:
                    if x >= K: break
                    if b < sea0 and own[b] != p.id and pop[b] > pop0[b] * 0.5:      # never more than the room left here or the crowd there: one long step from a city into thin land overshot the room, the next neighbour's term turned negative and people fell below 0
                        m_ = min(D.MIGRATE * dt * pop[b] * (1.0 - x / K), K - x, pop[b] - pop0[b] * 0.5); pop[b] -= m_; x += m_
            pop[i] = x; tot += x
            # rule: integration, distance, overreach
            ds = min(1.0, hops.get(i, reach) / reach * (wild if (P[i].biome or i in jungle) else 1.0)) if i in sup else 1.0
            ig = integ[i]; nd = need(g, i, p, ig, x); held = (any(u.owner == p.id and u.type != "rec" for u in pos[i]) if nd <= 1 else sum(1 for u in pos[i] if u.owner == p.id and u.type != "rec") >= nd)
            if ig < 1.0 and i not in fought:
                ig = integ[i] = min(1.0, ig + dt / (D.people_years(p.id, home[i]) if D.PEOPLES_GEN and home and home[i] != p.id else D.INTEG_YEARS) * icm / (1.0 + over) * (1.0 - 0.5 * ds) * (assim if home and home[i] != p.id and (D.PEOPLES or home[i] >= 0) else 1.0))
                if ig >= 1.0: g.core[i] = p.id
            if i != p.capital:
                if held and nd > 1 and D.PEOPLES_GEN:              # v28 (D.NATION_HELD): a nation under its full garrison still grows restless
                    u_ = unrest[i] = max(0.0, unrest[i] + dt / D.UNREST_YEARS * ((1.0 - ig) * (0.3 + ds + 2.0 * over) + over * ds) * urm * D.NATION_HELD)
                    if u_ >= 1.0: revolts.append((i, p.id, 1))
                elif held: unrest[i] = max(0.0, unrest[i] - dt / D.UNREST_CALM)
                else:
                    u_ = unrest[i] = max(0.0, unrest[i] + dt / D.UNREST_YEARS * ((1.0 - ig) * (0.3 + ds + 2.0 * over) + over * ds - (D.UNREST_REST if ig >= 1.0 and over <= 0.0 else 0.0)) * urm)
                    if u_ >= 1.0: revolts.append((i, p.id, 0))
            lo = D.INTEG_MIN * (1.0 - min(1.0, cdist[i] / creach)) if cdist is not None and ig < 1.0 and home and home[i] != p.id else D.INTEG_MIN   # v29: far land of another people does not pay for its rule
            f = (lo + (1.0 - lo) * ig) * (1.0 - min(D.CORR_MAX, D.CORR_DIST * ds + D.CORR_OVER * over)); f0 = (D.INTEG_MIN + (1.0 - D.INTEG_MIN) * ig) * (1.0 - min(D.CORR_MAX, D.CORR_DIST * ds + D.CORR_OVER * over))
            if p.policy["rule"] == "autonomy" and ig < 1.0: f *= D.AUTONOMY_YIELD; f0 *= D.AUTONOMY_YIELD
            g_ = max(0.0, x / pop0[i])                          # people now against what the land held in the year 0 at its present worth
            ab = max(amin, (x / mean) ** ea) if mean > 0 else 1.0
            soc_y[i] = g_ ** ey * wy * f * fe ** D.FERT_Y * ab; soc_mp[i] = (x / lref) ** lx * wm * f0 if nat else g_ ** em * wm * f0 * fe ** D.FERT_MP * ab      # v34: in the age of nations manpower follows the people themselves
        p.pop = tot; p.pop_rate = ((tot / before) ** (1.0 / dt) - 1.0) if before > 0 and tot > 0 else 0.0
        p.health_cost = D.HEALTH_COST * tot / 1000.0 if p.policy["health"] == "public" else 0.0
        share = p.n_units * 0.1 / tot if tot > 0 else 0.0
        if nat:
            p.levy_cap = D.LEVY_CAP.get(p.policy["service"], D.LEVY_CAP["standard"]); p.inc_f = max(0.5, 1.0 - D.LEVY_OUT * max(0.0, share - D.LEVY_FREE))
        else: p.levy_cap = None; p.inc_f = 1.0
        p.levy = dict(share=round(share, 4), cap=p.levy_cap, output=round(p.inc_f, 3))
    if getattr(g, "home", None):
        for p in g.players:
            if p.alive and p.realm["over"] >= D.SPLIT_OVER: breakaway(g, p)
            else: p._split_y = A.year_f(g.tick)
    for i, o, nation in revolts:
        if own[i] != o: continue
        if nation:                                               # v28: the nation rises under its garrison, and the garrison there is lost with the province (Dien Bien Phu 1954, Lisbon 1974)
            for u in list(pos[i]):
                if u.owner == o and u.type != "rec": g._die(u, None, quiet=True)
        elif sum(1 for u in pos[i] if u.owner == o and u.type != "rec") >= need(g, i, g.players[o], integ[i], pop[i]): continue
        h = g.home[i] if getattr(g, "home", None) else -1        # v18: a rising in the old homeland of another realm is that realm's: it comes back, or the province goes home
        if h >= 0 and h != o and not g.players[h].alive and g.restore(h, i, o, o):
            pop[i] *= 1.0 - D.POP_REVOLT; continue
        if h >= 0 and h != o and g.players[h].alive and any(own[b] == h for b in P[i].nbrs):
            g._set_owner(i, h); pop[i] *= 1.0 - D.POP_REVOLT; g.land_lost(o, i, "rising", h)
            g.event(o, "revolt", "P%d has risen and gone back to P%d (%s)" % (i, h, g.players[h].faction), key="revolt%d" % i, gap=24)
            g.event(h, "news", "P%d, old land of yours, has risen against P%d and joined you" % (i, o), key="back%d" % i, gap=24); continue
        arms = rise_arms(g, i, o)
        if arms > 0: g.local0[i] = max(g.local0[i], 100.0 * arms)      # v33: a people that has risen as a nation stays one
        g._set_owner(i, -1); g.local[i] = max(g.local0[i] * D.REVOLT_MILITIA, 100.0 * arms); pop[i] *= 1.0 - D.POP_REVOLT
        g.land_lost(o, i, "rising")
        g.event(o, "revolt", "P%d has risen and thrown off your rule" % i, key="revolt%d" % i, gap=24)
        for b in P[i].nbrs:
            if b < sea0 and own[b] == o and integ[b] < 1.0: unrest[b] = min(0.99, unrest[b] + D.REVOLT_SPREAD)


def breakaway(g, p):
    """v20 (D.SPLIT_OVER): once a generation a realm far beyond what it can administer loses the most distant fallen homeland it holds: that realm comes back."""
    y = A.year_f(g.tick); y0 = getattr(p, "_split_y", None)
    if y0 is None: p._split_y = y; return False
    if y - y0 < D.SPLIT_YEARS: return False
    p._split_y = y
    hops = g.hops[p.id] if p.id < len(g.hops) and g.hops[p.id] else {}; home = g.home; sea0 = g.sea0; pos = g.pos
    thin = lambda i: sum(1 for u in pos[i] if u.type != "rec") < D.SPLIT_HOLD and not any(u.owner != p.id and u.type != "rec" for u in pos[i])
    far = {}
    for i in g.owned[p.id]:
        if i >= sea0 or i == p.capital or i in p.depots: continue
        h = home[i]
        if h < 0 or h == p.id or g.players[h].alive or not thin(i): continue
        d = hops.get(i, 999)
        if h not in far or (d, -i) > far[h][0]: far[h] = ((d, -i), i)
    if not far: return False
    h, (key, seat) = max(far.items(), key=lambda kv: (kv[1][0], -kv[0]))
    seen = {seat}; todo = [seat]; got = [seat]                  # the thinly held homeland joined to the seat goes over with its garrisons
    while todo and len(got) < D.RESTORE_MAX:
        a = todo.pop(0)
        for b in g.provs[a].nbrs:
            if b in seen or b >= sea0 or home[b] != h or g.owner[b] != p.id or b == p.capital or b in p.depots: continue
            seen.add(b)
            if thin(b): got.append(b); todo.append(b)
    for b in got:
        for u in list(pos[b]):
            if u.owner == p.id and u.type != "rec": g._die(u, None, quiet=True)
    if not g.restore(h, seat, p.id, p.id): return False
    g.event(p.id, "revolt", "your realm is too large to hold together (overreach %.1f): the governors of the old land of %s have made themselves its kings, and the garrisons there went with them" % (p.realm["over"], g.players[h].faction))
    return True


def rise_arms(g, i, ruler):
    """v33 (D.RISE_ARMS): units' worth of men the people of province i put in the field when they rise against faction number `ruler`: in the age of nations
    1 for every D.NATION_POP24 thousand people (what the ruler needed to hold them), at most D.RISE_MAX; 0 where the old rule holds."""
    if not D.RULED or ruler < 0 or not getattr(g, "home", None) or not g.ages or not D.PEOPLES: return 0
    k = D.NATION_POP24[min(A.era_of(g.players[ruler]), len(D.NATION_POP24) - 1)]
    if not k or g.home[i] == ruler: return 0
    return min(D.RISE_MAX, int(g.pop[i] / k))


def need(g, i, p, ig=None, people=None):
    """Units (other than scouts) it takes to hold province i down for faction p: 1, or in the age of nations (D.NATION_POP) more by its people
    where the land was another realm's homeland and is not yet integrated."""
    T = D.NATION_POP24 if D.PEOPLES else D.NATION_POP
    k = T[min(A.era_of(p), len(T) - 1)] if g.ages else 0
    if not k: return 1
    h = g.home[i] if getattr(g, "home", None) else -1
    if h == p.id or (h < 0 and not (D.PEOPLES and getattr(g, "home", None))): return 1
    if (g.integ[i] if ig is None else ig) >= 1.0: return 1
    return 1 + int((g.pop[i] if people is None else people) / k)


def view(g, pid):
    """What a faction knows about its own people and realm."""
    p = g.players[pid]; sea0 = g.sea0
    if not g.ages: return None
    own = [i for i in g.owned[pid] if i < sea0]; n = len(own)
    yn = A.year_f(g.tick)
    return dict(people=int(p.pop * 1000), levy=p.levy or dict(share=0.0, cap=None, output=1.0), growth_per_year=round(p.pop_rate, 4), policies=dict(p.policy), plague={D.PLAGUE_ZONES[k][0]: int(y) for k, y in g.__dict__.get('plague', {}).items()},
                phase={ax: round(p.policy_w[ax], 2) for ax in AXES if p.policy_w[ax] < 1.0},
                can_choose={ax: [o for o in options(p, ax) if o != p.policy[ax]] for ax in AXES if p.policy_t.get(ax) is None or yn - A.year_f(p.policy_t[ax]) >= lock_of(p, ax)},
                health_cost=round(p.health_cost, 1), world_mean=round(getattr(g, 'pop_mean', 0.0), 1), provinces=n, load=p.realm.get("load", n), admin=p.realm["admin"], over=p.realm["over"], assim=p.realm.get("assim", 1.0),
                integrated=sum(1 for i in own if g.integ[i] >= 1.0), restless=sorted(((round(g.unrest[i], 2), i) for i in own if g.unrest[i] >= 0.5), reverse=True)[:12],
                ruler=dict(p.__dict__.get('ruler') or dict(since=0, reigns=1, failed=0, last_failed=None), law=p.policy.get('succession')) if D.STRIFE else None,
                pestilence=dict(active=[dict(year=x['y0'], at=x['at'], provinces=x['hit'], here=sum(1 for i in x['front'] if g.owner[i] == pid)) for x in (g.__dict__.get('epid') or {}).get('active', [])],
                                past=list((g.__dict__.get('epid') or {}).get('past', []))[-6:]) if D.EPID else None,
                famines=list(g.__dict__.get('famines', []))[-8:] if D.FAMINE else None,
                commands=({str(d): c for d, c in commands(g, p).items()} if D.GENERALS else None))


# ---- v37, the three scourges: strife, pestilence and dearth (see D.STRIFE, D.EPID, D.FAMINE) ----

def _hrng(g):
    r = g.__dict__.get("hrng")
    if r is None:
        import random
        r = g.hrng = random.Random(g.seed * 104729 + 37)      # a stream of its own, so that switching these rules off leaves the rest of the war as it was
    return r


def scourges_day(g):
    """Once a day, after the people have grown (SOC.day)."""
    if not g.ages or not getattr(g, "home", None): return
    dt = dt_years(g.tick)
    if D.STRIFE: strife_day(g, dt)
    if D.EPID: epid_day(g, dt)
    if D.FAMINE: famine_day(g, dt)
    if D.GENERALS: generals_day(g, dt)


def strife_day(g, dt):
    """A reign ends at random; the succession may fail (D.REIGN, D.DEPOSED)."""
    rng = _hrng(g); yr = A.year_f(g.tick)
    for p in g.players:
        if not p.alive: continue
        law = p.policy.get("succession", "elective"); ru = p.__dict__.setdefault("ruler", dict(since=yr, reigns=1, failed=0, last_failed=None))
        if rng.random() >= 1.0 - math.exp(-dt / D.REIGN[law]): continue
        ru["since"] = yr; ru["reigns"] += 1
        if rng.random() >= D.DEPOSED[law] * D.STRIFE_AGE[min(len(D.STRIFE_AGE) - 1, A.era_of(p))]:
            g.event(p.id, "news", "your ruler has died and the %s succession passed in peace" % law); continue
        ru["failed"] += 1; ru["last_failed"] = int(yr)
        n = 0
        for i in g.owned[p.id]:
            if i < g.sea0 and i != p.capital and g.integ[i] < 1.0: g.unrest[i] = min(0.99, g.unrest[i] + D.STRIFE_UNREST); n += 1
        g.event(p.id, "revolt", "the succession has failed (%s law): rivals fight over the throne; unrest +%g in your %d unintegrated provinces" % (law, D.STRIFE_UNREST, n))
        ratio = p.realm.get("load", 0) / float(max(1, p.realm.get("admin", 1)))
        if rng.random() < min(0.9, D.STRIFE_SPLIT * (ratio - D.STRIFE_FROM)): strife_split(g, p)


def strife_split(g, p, at=None, why=None):
    """A failed succession in a large realm: the region of its farthest seat of power goes its own way with the army there (or, with `at`, the region of that seat)."""
    P = g.provs; own = g.owner; sea0 = g.sea0; cap = p.capital; pos = g.pos
    seats = [d for d in p.depots if d != cap and own[d] == p.id and d not in p.depot_build and d < sea0]
    if not seats or cap is None: return False
    d2 = lambda a, b: (P[a].cx - P[b].cx) ** 2 + (P[a].cy - P[b].cy) ** 2
    land = [i for i in g.owned[p.id] if i < sea0 and i != cap]
    near = {}
    for i in land: near.setdefault(min([cap] + seats, key=lambda s: (d2(i, s), s)), []).append(i)
    cands = [s for s in seats if len(near.get(s, ())) >= D.STRIFE_MIN and (at is None or s == at)]
    if not cands: return False
    seat = max(cands, key=lambda s: (d2(s, cap), -s))
    reg = sorted(near[seat], key=lambda i: (d2(i, seat), i))[:max(D.STRIFE_MIN, int(D.STRIFE_SHARE * len(land)))]
    home = g.home; cnt = {}
    for i in reg:
        h = home[i]
        if h >= 0 and h != p.id and not g.players[h].alive: cnt[h] = cnt.get(h, 0) + 1
    armed = 0.0
    for i in reg:
        s_ = 0.0
        for u in list(pos[i]):
            if u.owner == p.id and u.type != "rec": s_ += u.str; g._die(u, None, quiet=True)
        armed += s_; g.__dict__.setdefault("_strife_arms", {})[i] = s_
    h = max(cnt, key=lambda k: (cnt[k], -k)) if cnt else -1
    back = False
    if h >= 0 and 2 * cnt[h] >= len(reg):                   # the governor restores the old realm of that land (Egypt under the Ptolemies, Persia under the Sasanians)
        s0 = next((i for i in reg if home[i] == h and not any(u.type != "rec" for u in pos[i])), None)
        if s0 is not None: back = g.restore(h, s0, p.id, p.id)
    arms = g.__dict__.pop("_strife_arms", {}); left = 0
    for i in reg:
        if own[i] != p.id: continue
        g._set_owner(i, -1); g.local0[i] = max(g.local0[i], arms.get(i, 0.0)); g.local[i] = max(g.local0[i] * D.REVOLT_MILITIA, arms.get(i, 0.0))
        g.unrest[i] = 0.0; g.land_lost(p.id, i, "strife"); left += 1
    g._own_dirty = True
    g.event(p.id, "revolt", (why or "civil war") + ": the governor of P%d and the army there (%d units' worth) have broken away with %d provinces%s" % (seat, round(armed / 100.0), len(reg), (" and restored %s" % g.players[h].faction) if back else ""))
    for q in g.players:
        if q.alive and q.id != p.id and (seat in q.visible or p.id in q.known_caps): g.event(q.id, "news", "civil war in %s: the region of P%d has broken away" % (p.faction, seat), key="strife%d" % p.id)
    return True


def _zone_of(g):
    z = g.__dict__.get("_pz")
    if z is None:
        P = g.provs; z = g._pz = [next((k for k, (nm, f) in enumerate(D.PLAGUE_ZONES) if P[i].lon is not None and f(P[i].lat, P[i].lon)), -1) for i in range(g.sea0)]
    return z


def _epid_ok(g, i, yr, st):
    if g.pop[i] <= 0 or g.provs[i].terrain == "water" or st["imm"][i] > yr - D.EPID_IMMUNE: return False
    if D.PLAGUE:
        k = _zone_of(g)[i]
        if k >= 0 and k not in g.__dict__.get("plague", {}): return False     # apart from the Old World until the great dying reaches it
    return True


def _cure(g, p, tbl):
    m = 1.0
    for t, v in tbl.items():
        if has(p, t): m *= v
    return m


def _infect(g, i, pan, yr, st):
    st["imm"][i] = yr; pop = g.pop; o = g.owner[i]; mean = getattr(g, "pop_mean", 0.0) or 1.0
    lo, hi = D.EPID_CROWD_LIM; c = min(hi, max(lo, (pop[i] / mean) ** D.EPID_CROWD))
    m = min(0.9, pan["kill"] * c)
    if o >= 0:
        p = g.players[o]; m *= _cure(g, p, D.EPID_CURE) * (D.EPID_HEALTH if p.policy.get("health") == "public" else 1.0)
        tol = pan["dead"]; tol[o] = tol.get(o, 0.0) + pop[i] * m
    _lose(g, i, pop[i] * m); pop[i] *= 1.0 - m; pan["front"][i] = D.EPID_DUR; pan["hit"] += 1


def epid_day(g, dt):
    """Pandemics of the Old World (D.EPID)."""
    rng = _hrng(g); yr = A.year_f(g.tick); P = g.provs; sea0 = g.sea0; own = g.owner
    st = g.__dict__.get("epid")
    if st is None: st = g.epid = dict(active=[], imm=[-1e9] * sea0, past=[])
    if rng.random() < 1.0 - math.exp(-D.EPID_RATE * dt):
        cand = [i for i in range(sea0) if P[i].city and _epid_ok(g, i, yr, st)]
        if cand:
            w = [g.pop[i] ** 2 for i in cand]; tot = sum(w); r = rng.random() * tot; s0 = cand[-1]
            for i, x in zip(cand, w):
                r -= x
                if r <= 0: s0 = i; break
            pan = dict(y0=int(yr), kill=D.EPID_KILL[0] + (D.EPID_KILL[1] - D.EPID_KILL[0]) * rng.random() ** 2, front={}, dead={}, hit=0, at=s0)
            _infect(g, s0, pan, yr, st); st["active"].append(pan)
            for q in g.players:
                if q.alive and (s0 in q.visible or own[s0] == q.id): g.event(q.id, "news", "a great pestilence has broken out at P%d" % s0)
    if not st["active"]: return
    steps = max(1, int(math.ceil(max(D.EPID_LAND, D.EPID_SEA) * dt)))
    pl = 1.0 - math.exp(-D.EPID_LAND * dt / steps); ps = 1.0 - math.exp(-D.EPID_SEA * dt / steps); hop = dt / steps
    for pan in list(st["active"]):
        for _ in range(steps):
            fr = pan["front"]; new = []
            for i in sorted(fr):
                for b in P[i].nbrs:
                    if b >= sea0 or b in fr or not _epid_ok(g, b, yr, st): continue
                    q = pl
                    if own[b] >= 0 and own[b] != own[i] and g.players[own[b]].policy.get("borders") == "closed": q *= D.EPID_CLOSED
                    if rng.random() < q: new.append(b)
                if P[i].coast and rng.random() < ps:        # by ship to a coast within EPID_HOPS sea zones
                    zs = set(P[i].coast); edge = list(zs)
                    for _h in range(D.EPID_HOPS - 1):
                        edge = [y for z in edge for y in P[z].nbrs if y >= sea0 and y not in zs]; zs.update(edge)
                    coast = sorted(set(c for z in zs for c in P[z].coast if c != i))
                    if coast:
                        b = coast[rng.randrange(len(coast))]
                        if b not in fr and _epid_ok(g, b, yr, st) and not (own[b] >= 0 and own[b] != own[i] and g.players[own[b]].policy.get("borders") == "closed" and rng.random() >= D.EPID_CLOSED): new.append(b)
            for i in list(fr):
                fr[i] -= hop
                if fr[i] <= 0: del fr[i]
            for b in new:
                if st["imm"][b] <= yr - D.EPID_IMMUNE: _infect(g, b, pan, yr, st)
            if not fr: break
        for o, v in sorted(pan["dead"].items()):
            if v >= 1.0 and g.players[o].alive: g.event(o, "news", "the pestilence that broke out at P%d in %d has killed %dk of your people so far" % (pan["at"], pan["y0"], round(v)), key="epid%d" % pan["y0"], gap=24 * 30)
        if not pan["front"]:
            st["active"].remove(pan); st["past"].append(dict(year=pan["y0"], at=pan["at"], provinces=pan["hit"], dead=int(sum(pan["dead"].values())))); del st["past"][:-20]


def _lose(g, i, x):
    l = g.__dict__.get("lost")
    if l is None or len(l) != g.n: l = g.lost = [0.0] * g.n
    l[i] += x


def _region_of(g):
    r = g.__dict__.get("_preg")
    if r is None:
        P = g.provs; R = D.POP_REGIONS
        r = g._preg = [next((k for k, reg in enumerate(R) if P[i].lon is not None and reg[1](P[i].lat, P[i].lon)), len(R) - 1) for i in range(g.sea0)]
    return r


def famine_day(g, dt):
    """Bad harvests over a whole region (D.FAMINE)."""
    rng = _hrng(g); yr = A.year_f(g.tick); P = g.provs; sea0 = g.sea0; own = g.owner; pop = g.pop; room = g.__dict__.get("feeds")
    if room is None: return
    reg = _region_of(g); odds = D.FAMINE_RATE
    for a, b, x in D.FAMINE_COLD:
        if a <= yr < b: odds *= x
    st = g.__dict__.setdefault("famines", [])
    for k, R in enumerate(D.POP_REGIONS):
        if rng.random() >= 1.0 - math.exp(-odds * dt): continue
        s = rng.uniform(0.5, 1.0); dead = {}; tot = 0.0
        for i in range(sea0):
            if reg[i] != k or pop[i] <= 0 or room[i] <= 0 or P[i].terrain == "water": continue
            c = pop[i] / room[i]
            if c <= D.FAMINE_FROM: continue
            m = D.FAMINE_KILL * s * min(1.0, (c - D.FAMINE_FROM) / (1.0 - D.FAMINE_FROM)); o = own[i]
            if o >= 0:
                p = g.players[o]
                for t, v in D.FAMINE_CURE.items():
                    if has(p, t) and (t != "railways" or g.infra[i] >= D.FAMINE_RAIL): m *= v
                if p.policy.get("stores") == "granaries": m *= D.FAMINE_STORES
                if i != p.capital: g.unrest[i] = min(0.99, g.unrest[i] + D.FAMINE_UNREST * m / D.FAMINE_KILL)
                dead[o] = dead.get(o, 0.0) + pop[i] * m
            tot += pop[i] * m; _lose(g, i, pop[i] * m); pop[i] *= 1.0 - m
        if tot > 0: st.append(dict(year=int(yr), region=R[0], dead=int(tot))); del st[:-30]
        for o, v in sorted(dead.items()):
            if v >= 1.0: g.event(o, "news", "bad harvests in %s: famine has killed %dk of your people" % (R[0], round(v)), key="famine%d" % k, gap=24)


# ---- v38, the guardian's dilemma (see D.GENERALS) ----

def commands(g, p):
    """The faction's field commands: its land units grouped by the nearest seat of power (depot), with how far that seat lies from the capital.
    Returns {depot: dict(units, share, steps, tenure, risk)}; the capital's own command is never at risk."""
    P = g.provs; cap = p.capital; own = g.owner; sea0 = g.sea0
    if cap is None or cap < 0: return {}
    seats = [d for d in p.depots if d != cap and own[d] == p.id and d not in p.depot_build and d < sea0]
    if not seats: return {}
    d2 = lambda a, b: (P[a].cx - P[b].cx) ** 2 + (P[a].cy - P[b].cy) ** 2
    near = {}; tot = 0
    for u in g.punits[p.id].values():
        if u.type == "rec" or u.st["dom"] != 0 or u.prov >= sea0: continue
        tot += 1; s_ = min([cap] + seats, key=lambda s: (d2(u.prov, s), s))
        if s_ != cap: near[s_] = near.get(s_, 0) + 1
    cd = g.cap_dist(p.id) or {}; ten = p.__dict__.setdefault("cmd_t", {}); era = min(len(D.GEN_AGE) - 1, A.era_of(p)) if g.ages else 0
    out = {}
    for s_ in seats:
        n = near.get(s_, 0); sh = n / float(tot) if tot else 0.0; st = cd[s_] if s_ < len(cd) else 0
        far = st >= D.GEN_FAR and sh >= D.GEN_MIN
        t = ten.get(s_, 0.0) if far else 0.0
        out[s_] = dict(units=n, share=round(sh, 3), steps=round(st, 1), tenure=round(t, 1),
                       risk=round(D.GEN_RATE * sh / D.GEN_REF * min(1.0, t / D.GEN_TENURE) * D.GEN_AGE[era], 4) if far else 0.0)
    return out


def generals_day(g, dt):
    """A commander far from the court who holds a large share of the army for long may turn it against the ruler (D.GENERALS)."""
    rng = _hrng(g)
    for p in g.players:
        if not p.alive: continue
        cm = commands(g, p); ten = p.__dict__.setdefault("cmd_t", {})
        for d in list(ten):
            if d not in cm: del ten[d]
        for d in sorted(cm):
            c = cm[d]
            if c["steps"] >= D.GEN_FAR and c["share"] >= D.GEN_MIN: ten[d] = ten.get(d, 0.0) + dt
            else: ten[d] = 0.0; continue
            if c["risk"] <= 0 or rng.random() >= 1.0 - math.exp(-c["risk"] * dt): continue
            ten[d] = 0.0; ru = p.__dict__.setdefault("ruler", dict(since=A.year_f(g.tick), reigns=1, failed=0, last_failed=None))
            ru["generals"] = ru.get("generals", 0) + 1
            if rng.random() < D.GEN_USURP:                   # he marches on the capital and takes the throne: the realm holds, the land is astir
                ru["since"] = A.year_f(g.tick); ru["reigns"] += 1; ru["failed"] += 1; ru["last_failed"] = int(A.year_f(g.tick)); n = 0
                for i in g.owned[p.id]:
                    if i < g.sea0 and i != p.capital and g.integ[i] < 1.0: g.unrest[i] = min(0.99, g.unrest[i] + D.STRIFE_UNREST); n += 1
                g.event(p.id, "revolt", "the commander at P%d (%d units, %d%% of your army) has marched on the capital and made himself ruler; unrest +%g in %d unintegrated provinces" % (d, c["units"], round(c["share"] * 100), D.STRIFE_UNREST, n))
            elif not strife_split(g, p, d, "a general's revolt"):
                g.event(p.id, "revolt", "the commander at P%d rose and was put down; his army is scattered" % d)
                for u in [u for u in g.punits[p.id].values() if u.type != "rec" and u.st["dom"] == 0 and u.prov < g.sea0]:
                    if rng.random() < 0.3 and min([p.capital] + [x for x in cm], key=lambda s: ((g.provs[u.prov].cx - g.provs[s].cx) ** 2 + (g.provs[u.prov].cy - g.provs[s].cy) ** 2, s)) == d: g._die(u, None, quiet=True)
            break


def rotate(g, pid, d):
    """Recall the commander at depot d and send a new one (the Song rotation of generals): his tenure starts again, his troops do not yet know him."""
    p = g.players[pid]
    if d not in p.depots or d == p.capital: return "P%d is not one of your seats of power (depots) outside the capital" % d
    p.__dict__.setdefault("cmd_t", {})[d] = 0.0; P = g.provs; seats = [p.capital] + [x for x in p.depots if x != p.capital]; n = 0
    for u in g.punits[pid].values():
        if u.type == "rec" or u.st["dom"] != 0 or u.prov >= g.sea0: continue
        if min(seats, key=lambda s: ((P[u.prov].cx - P[s].cx) ** 2 + (P[u.prov].cy - P[s].cy) ** 2, s)) == d:
            u.rdy = max(0.0, u.rdy - D.GEN_ROTATE_RDY); u.mor = max(0.0, u.mor - D.GEN_ROTATE_MOR); n += 1
    g.event(pid, "policy", "a new commander takes over at P%d; %d units must get to know him" % (d, n))
    return None
