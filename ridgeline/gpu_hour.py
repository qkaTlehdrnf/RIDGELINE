"""engine.Game._hourly / _unit_hour for ground troops on land as one batched pass (see gpu.py).

Supplies, readiness, prepared-attack build-up, suppression, supply status, frost and fever, replacements, attrition when cut
off, morale, drill and digging. Units served this hour: every active unit (k = 1) and the calm ones of this hour's slice
(k = SLICES), as in engine.py. Where engine.py works unit by unit in id order on a shared stock (a depot's supplies, a
faction's manpower pool), the batch serves units in id order against the stock as it stood at the start of the hour.
Ships, aircraft and troops at sea (Game._hour_x) are few and run as Python on the views.
"""
import torch

from . import data as D

f64 = torch.float64; i64 = torch.int64


def _prefix_ok(group, val, avail, ids):
    """Serve in id order within each group: True where the running total (this one included) fits what the group has."""
    o1 = torch.sort(ids, stable=True)[1]; o2 = torch.sort(group[o1], stable=True)[1]; o = o1[o2]
    g = group[o]; v = val[o]
    cs = torch.cumsum(v, 0)
    st = torch.ones_like(g, dtype=torch.bool); st[1:] = g[1:] != g[:-1]
    idx = torch.arange(g.numel(), device=g.device)
    first = torch.cummax(torch.where(st, idx, torch.zeros_like(idx)), 0)[0]
    before = torch.where(first > 0, cs[first - 1], torch.zeros_like(cs[first]))
    ok_sorted = (cs - before) <= avail[g] + 1e-12
    ok = torch.empty_like(ok_sorted); ok[o] = ok_sorted
    return ok


def hourly(g):
    stock = g.stock; provs = g.provs; hop = g.stock_hop; cold = g.cold; cf = D.COLD_FLOW
    for p in g.players:                                        # supplies flow in (as engine.py)
        fl = D.STOCK_FLOW * p.mult["flow"]; th = g.throttle[p.id]; hb = g.hub[p.id]
        for i, h in g.hops[p.id].items():
            pr = provs[i]; cap = D.STOCK_CAP_CITY if pr.city else D.STOCK_CAP
            if stock[i] < cap: stock[i] = min(cap, stock[i] + fl / (1.0 + hop * h) * (0.5 if pr.biome else 1.0) * th.get(hb.get(i), 1.0) * (cf if i in cold else 1.0))
    S = g.S; c = S.c; dev = g.tdev; n = S.n; S0 = g.sea0; K = D.SLICES; units = g.units
    pt = g.ptabs(); OWN = pt["OWN"]; SUP = pt["SUP"]; STK = pt["STOCK"]
    act = c["act"]; act[:n] = False
    if g.active:
        ids = [i for i in g.active if i in units]
        if ids: act[torch.tensor([units[i]._s for i in ids], dtype=i64, device=dev)] = True
    alive = c["alive"][:n]; aid = c["id"][:n]
    serve = alive & (act[:n] | (aid % K == g.tick % K))
    T = g.stab.tensor(); row = T[c["srow"][:n]]
    dom = row[:, 1].to(i64); prov = c["prov"][:n]
    xs = serve & ((prov >= S0) | (dom != 0))
    Lm = serve & ~xs
    I = torch.nonzero(Lm).squeeze(1)
    ev = dict(env=[], cut=[], nosup=[], fort=[])
    if I.numel():
        _land(g, I, act, row[I], pt, ev)
        g._stale.update(("rdy", "dry", "plan_t", "plan_b", "sup", "supplied", "str", "xp", "mor", "dig"))
        g.stock[:] = pt["STOCK"].tolist(); g.fort[:] = pt["FORT"].tolist()
        g.touch([units[i] for i in ev["env"] + ev["cut"] + ev["nosup"] if i in units])
    for pid, d in ev.get("mp", []): g.players[pid].mp -= d
    for i in sorted(ev["env"]):
        u = units.get(i)
        if u is None: continue
        g.event(u.owner, "lost", "%s#%d at P%d wasted away (%s)" % (u.type, u.id, u.prov, "frost" if u.prov in g.cold else "fever"), key="env", gap=24); g._die(u, None)
    for i in sorted(ev["nosup"]):
        u = units.get(i)
        if u is not None: g.event(u.owner, "nosupply", "%s#%d at P%d is out of supply" % (u.type, u.id, u.prov))
    for i in sorted(ev["cut"]):
        u = units.get(i)
        if u is None: continue
        if u.str > 0: g.event(u.owner, "surrender", "%s#%d at P%d, cut off, laid down its arms" % (u.type, u.id, u.prov))
        g._die(u, None)
    for o, q, lvl in ev["fort"]: g.event(o, "fort", "P%d %s (level %d)" % (q, D.FORT_NAMES[lvl], lvl))
    XS = torch.nonzero(xs).squeeze(1)
    if XS.numel():                                             # ships, aircraft, troops at sea: the Python rules
        ks = torch.where(act[:n][XS], 1, K).tolist(); views = S.views
        g.touch([views[i] for i in XS.tolist()])
        for sl, k in sorted(zip(XS.tolist(), ks), key=lambda x: views[x[0]].id):
            u = views[sl]
            if u.id in units: g._hour_x(u, k)
    g._push()                                                  # who stays active: doing something, not yet in place, or still suppressed
    ids = [units[i]._s for i in g.active if i in units]
    A = torch.tensor(ids, dtype=i64, device=dev) if ids else torch.zeros(0, dtype=i64, device=dev)
    if A.numel():
        kp = c["hasp"][A] | (c["fighting"][A] != 0) | (c["plan_t"][A] >= 0) | ~c["settled"][A] | c["rout"][A] | (c["sup"][A] > 1.0)
        g.active = set(c["id"][A[kp]].tolist())
    else: g.active = set()


def _land(g, I, act, row, pt, ev):
    S = g.S; c = S.c; dev = g.tdev; K = D.SLICES; P = len(g.players)
    OWN = pt["OWN"]; SUP = pt["SUP"]; SR = pt["SR"]; STK = pt["STOCK"]; INF = pt["INFRA"]; FORT = pt["FORT"]; LK = pt["LK"]; COLD = pt["COLD"]; VIS = pt["VIS"]
    pl = g.players
    HEAL = torch.tensor([p.mult["heal"] for p in pl], dtype=f64, device=dev); PLANM = torch.tensor([p.mult["plan"] for p in pl], dtype=f64, device=dev)
    REST = torch.tensor([p.mult["rest"] for p in pl], dtype=f64, device=dev); HARDY = torch.tensor([p.hardy for p in pl], device=dev)
    TROP = torch.tensor([p.tropic for p in pl], device=dev); NOFUEL = torch.tensor([bool(p.nofuel) for p in pl], device=dev)
    SAIL = torch.tensor([p.sail > 0 for p in pl], device=dev); FCAP = torch.tensor([float(p.fort_cap) for p in pl], dtype=f64, device=dev)
    MP = torch.tensor([p.mp for p in pl], dtype=f64, device=dev)
    k = torch.where(act[I], 1.0, float(K)).to(f64); k1 = act[I]
    o = c["owner"][I]; pr = c["prov"][I]; f = c["fighting"][I]; hasp = c["hasp"][I]; nxt = c["nxt"][I]; con = c["contact"][I]; rout = c["rout"][I]
    ids = c["id"][I]
    nb = g.NB[pr]; nbv = nb >= 0; nbc = nb.clamp(min=0)
    own_here = OWN[pr] == o; sup_here = SUP[o, pr]
    rail = (INF[pr] >= 1.0) | (((nb == nxt[:, None]) & nbv & (LK[pr] > 0)).any(1) & hasp)
    use = torch.where(f == 1, D.USE_ASSAULT, torch.where(f == 2, D.USE_DEFEND, torch.where(hasp, D.USE_IDLE, torch.where(con, D.USE_CONTACT, D.USE_IDLE)))).to(f64)
    dr_move = torch.where(con | rout | ~own_here | ~sup_here, D.RDY_MOVE, torch.where(rail, D.RDY_RAIL, D.RDY_MARCH))
    dr = torch.where(f == 1, D.RDY_ASSAULT, torch.where(f == 2, D.RDY_DEFEND, torch.where(hasp, dr_move, torch.where(con, D.RDY_CONTACT, D.RDY_REST)))).to(f64)
    use = use * k
    # the depot that feeds it: where it stands if that is its own, else the best stocked adjacent province of its own
    cand = nbv & (OWN[nbc] == o[:, None]) & (STK[nbc] > 0)
    sc = torch.where(cand, STK[nbc], torch.full_like(STK[nbc], -1.0))
    best = torch.argmax(sc, 1); bestv = sc.gather(1, best[:, None]).squeeze(1)
    dep = torch.where(own_here, pr, torch.where(bestv > 0, nbc.gather(1, best[:, None]).squeeze(1), torch.full_like(pr, -1)))
    hasd = dep >= 0
    ok = torch.zeros_like(hasd)
    if hasd.any():
        di = torch.nonzero(hasd).squeeze(1)
        ok[di] = _prefix_ok(dep[di], use[di], STK, ids[di])
        took = torch.zeros_like(STK).scatter_add_(0, dep[di][ok[di]], use[di][ok[di]])
        STK -= took
    dry = ~ok
    dr = torch.where(dry, torch.clamp(dr, max=0.0) - 0.3, dr)
    dr = torch.where(NOFUEL[o] & (dr > 0) & (row[:, 15] != 0), 0.0, dr)
    rdy = torch.clamp(c["rdy"][I] + dr * k, 0.0, 100.0)
    # a prepared attack builds up while the units wait in place
    plt = c["plan_t"][I]; plb = c["plan_b"][I]; hp = plt >= 0; plc = plt.clamp(min=0)
    plb = torch.where(hp & (f == 1), torch.clamp(plb - D.PLAN_DECAY, min=0.0), plb)
    wait = hp & (f != 1) & ~hasp & ~dry
    done = wait & (OWN[plc] == o)
    recs = torch.zeros((g.n, P), dtype=i64, device=dev)
    LR = torch.nonzero(c["alive"][:S.n] & (c["tc"][:S.n] == g.TREC)).squeeze(1)
    if LR.numel(): recs.index_put_((c["prov"][LR], c["owner"][LR]), torch.ones_like(LR), accumulate=True)
    nbp = g.NB[plc]; nbpv = nbp >= 0
    recnear = (nbpv & (recs[nbp.clamp(min=0), o[:, None].expand_as(nbp)] > 0)).any(1)
    cap = torch.where(VIS[o, plc] & recnear, float(D.PLAN_MAX_EXACT), float(D.PLAN_MAX))
    grow = wait & ~done
    plb = torch.where(grow, torch.minimum(cap, plb + D.PLAN_RATE * PLANM[o]), plb)
    plb = torch.where(done, 0.0, plb); plt = torch.where(done, -1, plt)
    sup = c["sup"][I]
    sup = torch.where(sup != 0, torch.where(k1 & (sup > 1.0), sup * D.SUP_DECAY, 0.0), sup)
    home = own_here & sup_here
    near = home | (nbv & SUP[o[:, None].expand_as(nbc), nbc]).any(1)
    cz = g.COAST[pr]; czv = cz >= 0
    seaf = ~near & SAIL[o] & (czv & SR[o[:, None].expand_as(cz), cz.clamp(min=0)]).any(1)
    near = near | seaf
    was = c["supplied"][I]
    strn = c["str"][I].clone(); xp = c["xp"][I].clone(); mor = c["mor"][I].clone()
    loss = torch.where(COLD[pr], D.FROST * torch.where(HARDY[o], D.HARDY, 1.0), 0.0) + torch.where(g.JUNG[pr] & ~TROP[o], D.FEVER / HEAL[o], 0.0)
    loss = torch.where(home, 0.0, loss)
    strn = strn - loss * k
    envd = (loss > 0) & (strn <= 0)
    live = ~envd
    calm = (f == 0) & ~con
    # replacements from the manpower pool (they arrive green and dilute the unit's experience)
    rq = live & home & calm & (strn < 100)
    gain = torch.minimum(100.0 - strn, D.REINFORCE * k * HEAL[o]); need = gain * row[:, 17] / 100.0
    got = torch.zeros_like(rq)
    if rq.any():
        ri = torch.nonzero(rq).squeeze(1)
        got[ri] = _prefix_ok(o[ri], need[ri], MP, ids[ri])
        spent = torch.zeros(P, dtype=f64, device=dev).scatter_add_(0, o[ri][got[ri]], need[ri][got[ri]])
        ev["mp"] = [(i, v) for i, v in enumerate(spent.tolist()) if v]
        xp = torch.where(got, (xp * strn + D.XP_REPL * gain) / (strn + gain), xp); strn = torch.where(got, strn + gain, strn)
    cutm = live & ~(home & calm & (strn < 100)) & ~near
    # (engine.py: the attrition branch is the 'elif' of the replacement test, which looks at strength before replacements)
    strn = torch.where(cutm, strn - D.ATTRITION * k, strn); mor = torch.where(cutm, mor - D.MOR_CUT * k, mor)
    cutd = cutm & ((strn <= 0) | (mor <= 0))
    live = live & ~cutd
    nr = live & near
    mor = torch.where(nr & (f == 0) & con, torch.clamp(mor + D.MOR_CONTACT * k, max=100.0), mor)
    mor = torch.where(nr & (f == 0) & ~con & ~dry, torch.clamp(mor + D.MOR_REST * k * REST[o], max=100.0), mor)
    drill = nr & home & calm & ~hasp & (xp < D.XP_TRAIN_CAP)
    xp = torch.where(drill, torch.clamp(xp + D.XP_TRAIN * k, max=float(D.XP_TRAIN_CAP)), xp)
    mor = torch.where(live & dry, torch.clamp(mor - D.MOR_DRY * k, min=0.0), mor)
    # digging in
    dig = c["dig"][I]
    dg = live & dig & ~hasp & (f != 1) & own_here
    lvl = torch.floor(FORT[pr] + 1e-6)
    stop = dg & (lvl >= FCAP[o])
    dig = torch.where(stop, False, dig)
    work = dg & ~stop
    if work.any():
        wi = torch.nonzero(work).squeeze(1)
        add = k[wi] * row[wi, 19] * (strn[wi] / 100.0) / (D.FORT_HOURS * (lvl[wi] + 1))
        tot = torch.zeros_like(FORT).scatter_add_(0, pr[wi], add)
        capq = torch.full_like(FORT, 1e9).scatter_reduce(0, pr[wi], FCAP[o[wi]], "amin")
        before = torch.floor(FORT + 1e-6)
        q = torch.nonzero(tot > 0).squeeze(1)
        FORT[q] = torch.minimum(capq[q], FORT[q] + tot[q])
        after = torch.floor(FORT + 1e-6)
        up = torch.nonzero(after > before).squeeze(1)
        if up.numel(): ev["fort"] = [(OWN[x].item(), x.item(), int(after[x].item())) for x in up]
    # write back
    c["rdy"][I] = rdy; c["dry"][I] = dry; c["plan_t"][I] = plt; c["plan_b"][I] = plb; c["sup"][I] = sup
    c["supplied"][I] = near; c["str"][I] = strn; c["xp"][I] = xp; c["mor"][I] = mor; c["dig"][I] = dig
    ev["env"] = ids[envd].tolist(); ev["cut"] = ids[cutd].tolist(); ev["nosup"] = ids[cutm & was].tolist()
