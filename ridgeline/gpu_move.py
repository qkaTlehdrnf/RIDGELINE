"""engine.Game._move as one batched pass (see gpu.py): every active unit walks towards its next key point, in a straight
line, at the speed of the ground it stands on (roads and railways, landing and loading, rivers without a bridge), and
crosses into the next province when it steps over the border. Positions are computed on the device; what changes the
province lists (entering a province, reaching a waypoint, arriving) is done by the Python rules for those units only.
"""
import torch

from . import data as D

f64 = torch.float64; i64 = torch.int64


def move(g):
    S = g.S; c = S.c; dev = g.tdev; n = S.n; S0 = g.sea0; units = g.units; views = S.views
    if not g.active: return
    ids = [i for i in g.active if i in units]
    if not ids: return
    I = torch.tensor([units[i]._s for i in ids], dtype=i64, device=dev)
    pt = g.ptabs(); OWN = pt["OWN"]; INF = pt["INFRA"]; LK = pt["LK"]; COLD = pt["COLD"]
    T = g.stab.tensor(); row = T[c["srow"][I]]
    dom = row[:, 1].to(i64); spd = row[:, 13]; climb = row[:, 14]
    hasp = c["hasp"][I]; settled = c["settled"][I]
    sel = ~(settled & ~hasp)
    pr = c["prov"][I]; nxt = c["nxt"][I]; nxt2 = c["nxt2"][I]; f = c["fighting"][I]; rout = c["rout"][I]; o = c["owner"][I]; con = c["contact"][I]
    halt = hasp & (f == 1) & ~rout & (dom == 0) & (pr < S0)
    sel = sel & ~halt
    beach = sel & hasp & (nxt == pr) & (nxt >= S0) & (nxt2 >= 0) & (nxt2 < S0) & (dom == 0)
    nxt = torch.where(beach, nxt2, nxt)
    nxt = torch.where(hasp, nxt, pr)                         # (no path: it walks back to its own key point)
    nb2 = g.NB2[pr]
    bad = sel & hasp & (nxt != pr) & ~(nb2 == nxt[:, None]).any(1)
    sel = sel & ~bad
    gc = nxt.clamp(min=0)
    x = c["x"][I]; y = c["y"][I]
    tx = g.PCX[gc] + c["ox"][I]; ty = g.PCY[gc] + c["oy"][I]
    dx = tx - x; dy = ty - y; d = torch.sqrt(dx * dx + dy * dy)
    close = sel & (d < 0.02)
    mv = sel & ~close
    # stepped over the border this hour?
    cx = torch.floor(x).to(i64); cy = torch.floor(y).to(i64)
    inm = (cx >= 0) & (cx < g.GW) & (cy >= 0) & (cy < g.GH)
    ci = (cy.clamp(0, g.GH - 1) * g.GW + cx.clamp(0, g.GW - 1))
    cellv = g.CELL[ci]
    hit = cellv == nxt
    if g.SCELL is not None: hit = hit | ((nxt >= S0) & (g.SCELL[ci] == nxt))
    cross = mv & hasp & (nxt != pr) & inm & hit
    here = torch.where(cross, nxt, pr)
    # speed on this ground (Game.move_cost, link_speed, landing, river)
    P = len(g.players)
    SAILV = torch.tensor([max(0.5, float(p.sail)) for p in g.players], dtype=f64, device=dev)
    hc = here.clamp(min=0)
    land_cost = g.PCOST[hc] / spd * torch.where(g.PHIGH[hc], climb, 1.0) * torch.where(COLD[hc], D.COLD_MOVE, 1.0) / (1.0 + D.INFRA_MOVE * INF[hc])
    sea_cost = D.SEA_COST / torch.where(dom != 0, spd, SAILV[o])
    mc = torch.where(dom == 2, D.AIR_COST / spd, torch.where(here >= S0, sea_cost, land_cost))
    step = D.SPAN / mc
    nbh = g.NB[hc]; slot = (nbh == nxt[:, None]) & (nbh >= 0)
    lvl = (torch.where(slot, LK[hc], 0)).amax(1)
    ACC = torch.zeros((P + 1, P + 1), dtype=torch.bool, device=dev)
    if g.access: kt = torch.tensor(list(g.access), dtype=i64, device=dev); ACC[kt[:, 0], kt[:, 1]] = True
    ACC[torch.arange(P, device=dev), torch.arange(P, device=dev)] = True
    oa = OWN[hc]; ob = OWN[nxt.clamp(min=0)]
    oa_ = torch.where(oa < 0, P, oa); ob_ = torch.where(ob < 0, P, ob)
    rides = ACC[o, oa_] & ACC[o, ob_]
    lsp = torch.where((lvl == 2) & ~con & ~rout & rides, D.RAIL_MOVE, D.ROAD_MOVE)
    linked = (nxt != here) & (lvl > 0) & (dom == 0)
    step = torch.where(linked, step * lsp, step)
    landing = (dom == 0) & ((here >= S0) != (nxt >= S0))
    rivr = (slot & g.ERIV[hc]).any(1) & ~(COLD[hc] & COLD[nxt.clamp(min=0)])
    br = ((oa == o) & (ob == o) & (INF[hc] >= D.RIVER_BRIDGE) & (INF[nxt.clamp(min=0)] >= D.RIVER_BRIDGE)) | ((lvl > 0) & rides)
    step = torch.where(landing, step * 0.5, torch.where((nxt != here) & rivr & (dom == 0) & ~br, step * D.RIVER_MOVE, step))
    reach = mv & (step >= d)
    walk = mv & ~reach
    sd = torch.where(d > 0, step / d, torch.zeros_like(d))
    nx = torch.where(reach, tx, torch.where(walk, x + dx * sd, x)); ny = torch.where(reach, ty, torch.where(walk, y + dy * sd, y))
    c["x"][I] = nx; c["y"][I] = ny
    # the Python rules for the units where something happened
    E = (beach | bad | close | cross | reach)
    ei = torch.nonzero(E).squeeze(1)
    if ei.numel():
        rows = torch.stack([I[ei], beach[ei].long(), bad[ei].long(), close[ei].long(), cross[ei].long(), reach[ei].long(), hasp[ei].long(), nxt[ei]], 1).tolist()
        g._stale.update(("x", "y"))
        g.touch([views[r[0]] for r in rows])
        for sl, be, ba, cl, cr, re, hp, nx_ in sorted(rows, key=lambda r: views[r[0]].id):
            u = views[sl]
            if u.id not in units: continue
            if be: u.path.pop(0)
            if ba: u.path = []; continue
            if cl:
                if hp:
                    u.path.pop(0)
                    if not u.path: g._arrived(u)
                else: u.settled = True
                g._dirty.add(u); continue
            if cr: g._enter(u, nx_)
            if re:
                if u.prov != nx_: g._enter(u, nx_)
                if hp:
                    u.path.pop(0)
                    if not u.path: g._arrived(u)
                else: u.settled = True
            g._dirty.add(u)
    else:
        g._stale.update(("x", "y"))
