"""engine.Game._capture and _locals as one batched pass (see gpu.py).

Which provinces have foreign ground troops in them; on free land with its people still in arms, an hour of fighting the
local militia; elsewhere, a single side with a unit at the key point (within CAP_R) and nobody else's fighting troops in
the province takes it. What a change of hands does (forts, depots, cities, rails, morale, events) is the Python rule code of
engine.py, run for the provinces that fell.
"""
import torch

from . import data as D
from . import ages as A

f64 = torch.float64; i64 = torch.int64


def capture(g):
    S = g.S; c = S.c; dev = g.tdev; n = S.n; S0 = g.sea0; units = g.units; views = S.views; P = len(g.players)
    if not g.active: return
    g._push()
    ids = [i for i in g.active if i in units]
    if not ids: return
    pt = g.ptabs(); OWN = pt["OWN"]
    T = g.stab.tensor()
    I = torch.tensor([units[i]._s for i in ids], dtype=i64, device=dev)
    dom = T[c["srow"][I]][:, 1]
    pv = c["prov"][I]
    cm = (OWN[pv] != c["owner"][I]) & (pv < S0) & (dom == 0)
    if not cm.any(): return
    cand = torch.unique(pv[cm])
    isc = torch.zeros(g.n, dtype=torch.bool, device=dev); isc[cand] = True
    L = torch.nonzero(c["alive"][:n]).squeeze(1)
    U = L[isc[c["prov"][L]]]                                   # every unit standing in a candidate province
    if U.numel() == 0: return
    row = T[c["srow"][U]]; udom = row[:, 1]; uo = c["owner"][U]; up = c["prov"][U]
    PEACE = torch.zeros((P + 1, P + 1), dtype=torch.bool, device=dev)
    if g.peace: kt = torch.tensor(list(g.peace), dtype=i64, device=dev); PEACE[kt[:, 0], kt[:, 1]] = True
    oq = OWN[up]; oq_ = torch.where(oq < 0, P, oq)
    fighter = ~c["rout"][U] & (c["tc"][U] != g.TREC) & (udom == 0)
    qual = fighter & ~PEACE[uo, oq_]
    # sides per province
    key = up * (P + 1) + uo
    uk = torch.unique(key[qual])
    nside = torch.zeros(g.n, dtype=i64, device=dev).scatter_add_(0, uk // (P + 1), torch.ones_like(uk))
    side1 = torch.full((g.n,), -1, dtype=i64, device=dev).scatter_reduce(0, uk // (P + 1), uk % (P + 1), "amax")
    LOC = torch.tensor(g.local, dtype=f64, device=dev)
    loc_q = (OWN < 0) & (LOC > 0) & (nside > 0) & isc
    # an hour against the local militia
    lq = torch.nonzero(loc_q).squeeze(1)
    if lq.numel():
        isl = torch.zeros(g.n, dtype=torch.bool, device=dev); isl[lq] = True
        fm = fighter & isl[up]
        F = U[fm]; fp = up[fm]; fr = row[fm]
        fire = fr[:, 8] * fr[:, 4] * c["str"][F] * 0.01 * (1.0 - D.RDY_ATK + D.RDY_ATK * c["rdy"][F] * 0.01) * torch.where(c["supplied"][F], 1.0, D.UNSUPPLIED_MULT)
        fsum = torch.zeros(g.n, dtype=f64, device=dev).scatter_add_(0, fp, fire)
        cnt = torch.zeros(g.n, dtype=f64, device=dev).scatter_add_(0, fp, torch.ones_like(fire))
        pw = A.POW[g.local_era] if g.ages else 1.0; k = D.DMG_K * 14.0
        back = D.LOCAL_ATK * pw * LOC * 0.01 * k / torch.clamp(cnt, min=1.0)
        newL = torch.clamp(LOC - fsum * k / torch.clamp(D.LOCAL_DFN * pw * g.PDFN, min=0.05), min=0.0)
        c["contact"][F] = True; c["fighting"][F] = 1; c["hours"][F] += 1
        # the same random draw per unit as engine.py: provinces in order, units in the order they stand there
        fl = sorted(zip(fp.tolist(), F.tolist()), key=lambda x: x[0])
        order = {}
        for q in sorted(set(x[0] for x in fl)):
            for u in g.pos[q]:
                if not u.rout and u.type != "rec" and not u.st["dom"]: order.setdefault(q, []).append(u._s)
        sl = [s_ for q in sorted(order) for s_ in order[q]]
        draws = [g.rng.uniform(0.8, 1.2) for _ in sl]
        SL = torch.tensor(sl, dtype=i64, device=dev)
        dfn_u = T[c["srow"][SL]][:, 7]
        c["str"][SL] -= back[c["prov"][SL]] / torch.clamp(dfn_u, min=0.05) * torch.tensor(draws, dtype=f64, device=dev)
        dead = SL[c["str"][SL] <= 5.0]
        lql = lq.tolist(); nl = newL[lq].tolist()
        for q, v in zip(lql, nl): g.local[q] = v
        g._stale.update(("contact", "fighting", "hours", "str"))
        g.active.update(c["id"][SL].tolist())
        g._hot.extend(views[s_] for s_ in sl)
        for s_ in dead.tolist():
            u = views[s_]
            if u.id in units: g._die(u, None)
        for q, v in zip(lql, nl):
            if v <= 0.0:
                for o in sorted(set(views[s_].owner for s_ in order.get(q, ()))): g.event(o, "locals", "the people of P%d are subdued" % q, key="locals", gap=12)
    # a single side at the key point takes the province
    one = isc & (nside == 1) & ~loc_q & (side1 != OWN)
    if not one.any(): return
    r2 = D.CAP_R ** 2
    at = qual & (uo == side1[up]) & one[up] & ((c["x"][U] - g.PCX[up]) ** 2 + (c["y"][U] - g.PCY[up]) ** 2 <= r2)
    took = torch.zeros(g.n, dtype=torch.bool, device=dev); took[up[at]] = True
    qs = torch.nonzero(took).squeeze(1).tolist()
    if not qs: return
    sides = side1[torch.tensor(qs, dtype=i64, device=dev)].tolist()
    for q, side in zip(qs, sides):
        if g.owner[q] == side: continue
        g.touch(list(g.pos[q]) + [u for b in g.provs[q].nbrs for u in g.pos[b]], ("mor", "xp"))
        _take(g, q, side)


def _take(g, q, side):
    """The rest of engine.Game._capture for one province that fell."""
    pr = g.provs[q]
    old = g.owner[q]; g._set_owner(q, side)
    for u in list(g.pos[q]):
        if u.st["dom"] == 2 and u.owner != side and u.base == q and not u.path and (u.owner, side) not in g.peace: g._die(u, side)
    g.fort[q] = float(g.fort_level(q) // 2)
    g.stock[q] *= 0.25
    if g.dev[q] > 0 or g.infra[q] > 0:
        g.dev[q] *= D.DEV_SACK; g.infra[q] *= D.INFRA_SACK; g._roads(q)
    for b_ in g.lk[q]:
        if g.lk[q][b_] == 2: g.lk[q][b_] = g.lk[b_][q] = 1
    if g.lk[q]: g._roads(q)
    if old >= 0 and (side, old) in g.access: g._access_end(side, old)
    g.event(side, "took", "P%d" % q)
    if old >= 0:
        g.event(old, "lostprov", "P%d" % q)
        for b in pr.nbrs:
            if g.owner[b] == old:
                for u in g.pos[b]:
                    if u.owner == old: u.mor = max(0.0, u.mor - D.MOR_FLANK * (1.0 - D.MOR_VET * u.xp / 100.0)); g.active.add(u.id)
        for u in g.pos[q]:
            if u.owner == side: u.mor = min(100.0, u.mor + D.MOR_WIN)
