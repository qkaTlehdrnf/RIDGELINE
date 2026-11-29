"""The combat hour of engine.Game._combat as one batched pass over the device columns (see gpu.py).

Steps: hot buckets (a bucket with two sides in it or within two buckets of another side) -> every unit there is in contact;
target choice (Game._fire_plan / Game._xok rules, nearest first, at most TARGETS); fire (Game._combat): power, ground,
river, armour, cover and forts, suppression, experience, formations; damage lands at once with the same random draw per
target as the CPU engine; then the Python rules of engine.py handle what follows (assault records, deaths, retreats).
"""
import torch

from . import data as D

f64 = torch.float64; i64 = torch.int64


def _seg_first(keys):
    """For sorted keys: index of the first element of each element's run."""
    n = keys.numel()
    st = torch.ones(n, dtype=torch.bool, device=keys.device); st[1:] = keys[1:] != keys[:-1]
    idx = torch.arange(n, device=keys.device)
    return torch.cummax(torch.where(st, idx, torch.zeros_like(idx)), 0)[0]


def combat(g):
    S = g.S; c = S.c; dev = g.tdev; n = S.n; B = D.BUCKET; S0 = g.sea0; P = len(g.players)
    units = g.units; views = S.views
    g._warm = set(); g.battles = {}
    alive = c["alive"][:n]
    # reset last hour's combat flags (all of them: every unit that had any was in last hour's hot set)
    c["fighting"][:n] = 0; c["contact"][:n] = False
    T = g.stab.tensor()
    L = torch.nonzero(alive).squeeze(1)                     # live slots
    if L.numel() == 0: g._hot = []; g.contacts = []; return
    X = c["x"][L]; Y = c["y"][L]; O = c["owner"][L]
    BX = torch.floor(X / B).to(i64); BY = torch.floor(Y / B).to(i64)
    key = (BX + 4096) * 8192 + (BY + 4096)
    sk, order = torch.sort(key, stable=True)
    uk, inv_cnt = torch.unique_consecutive(sk, return_counts=True)
    start = torch.cumsum(inv_cnt, 0) - inv_cnt
    seg = torch.repeat_interleave(torch.arange(uk.numel(), device=dev), inv_cnt)
    so = O[order]
    omin = torch.full((uk.numel(),), 1 << 30, dtype=i64, device=dev).scatter_reduce(0, seg, so, "amin")
    omax = torch.full((uk.numel(),), -1, dtype=i64, device=dev).scatter_reduce(0, seg, so, "amax")
    mono = torch.where(omin == omax, omin, torch.full_like(omin, -2))
    off = torch.tensor(_offs(), dtype=i64, device=dev)
    ukx = uk // 8192; uky = uk % 8192
    nk = (ukx[:, None] + off[None, :, 0]) * 8192 + (uky[:, None] + off[None, :, 1])           # (buckets, 25)
    pos = torch.searchsorted(uk, nk).clamp(max=uk.numel() - 1); found = uk[pos] == nk
    hotb = (mono == -2) | (found & (mono[pos] != mono[:, None])).any(1)
    hot_unit = torch.zeros(L.numel(), dtype=torch.bool, device=dev); hot_unit[order] = hotb[seg]
    H = L[hot_unit]                                          # hot slots
    c["contact"][H] = True
    if H.numel() == 0: _finish_empty(g, H); return
    # ---- per hot unit
    hk = key[hot_unit]
    sr = c["srow"][H]; t = T[sr]
    RNG = t[:, 0]; DOM = t[:, 1].to(i64); VA = t[:, 2]; VS = t[:, 3]; VG = t[:, 4]
    HX = c["x"][H]; HY = c["y"][H]; HO = c["owner"][H]; PV = c["prov"][H]; PL = c["plan_t"][H]; BA = c["base"][H]
    PA = c["hasp"][H]; RO = c["rout"][H]; IDS = c["id"][H]
    OWN = torch.tensor(g.owner, dtype=i64, device=dev)
    ASS = torch.zeros((g.n, P), dtype=torch.bool, device=dev); DIRS = torch.zeros((g.n, P), dtype=i64, device=dev)
    if g.assaults:
        ks = list(g.assaults.keys()); kt = torch.tensor(ks, dtype=i64, device=dev); ASS[kt[:, 0], kt[:, 1]] = True
        DIRS[kt[:, 0], kt[:, 1]] = torch.tensor([g.assaults[k_]["dirs"] for k_ in ks], dtype=i64, device=dev)
    PEACE = torch.zeros((P, P), dtype=torch.bool, device=dev)
    if g.peace: kt = torch.tensor(list(g.peace), dtype=i64, device=dev); PEACE[kt[:, 0], kt[:, 1]] = True
    WAR = torch.tensor([[g.war(a, b) for b in range(P)] for a in range(P)], dtype=torch.bool, device=dev)
    sea = PV >= S0
    ok_s = ~RO & ~(sea & (DOM == 0)) & ~(~sea & (DOM == 2) & ~PA & (PV == BA) & (VA < 0.5))
    UX = torch.where(sea, torch.clamp(DOM, min=1), DOM)
    R = torch.where(RNG <= B, 1, 2); R2 = RNG * RNG
    foreign = OWN[PV] != HO
    mode1 = PA | foreign
    AL = (DOM != 0) | sea | PA | foreign
    # neighbours of each shooter within its reach, through the bucket table of the hot units
    hs, horder = torch.sort(hk, stable=True)
    huk, hcnt = torch.unique_consecutive(hs, return_counts=True); hstart = torch.cumsum(hcnt, 0) - hcnt
    hseg = torch.repeat_interleave(torch.arange(huk.numel(), device=dev), hcnt)
    hso = HO[horder]
    hmin = torch.full((huk.numel(),), 1 << 30, dtype=i64, device=dev).scatter_reduce(0, hseg, hso, "amin")
    hmax = torch.full((huk.numel(),), -1, dtype=i64, device=dev).scatter_reduce(0, hseg, hso, "amax")
    s_idx = torch.nonzero(ok_s).squeeze(1)
    pairs = None
    if s_idx.numel():
        hbx = hk[s_idx] // 8192; hby = hk[s_idx] % 8192
        nk2 = (hbx[:, None] + off[None, :, 0]) * 8192 + (hby[:, None] + off[None, :, 1])
        inR = (off[None, :, 0].abs() <= R[s_idx, None]) & (off[None, :, 1].abs() <= R[s_idx, None])
        p2 = torch.searchsorted(huk, nk2).clamp(max=huk.numel() - 1)
        hit = (huk[p2] == nk2) & inR & ~((hmin[p2] == hmax[p2]) & (hmin[p2] == HO[s_idx, None]))
        cnm = torch.where(hit, hcnt[p2], 0); stm = torch.where(hit, hstart[p2], 0)
        HX32 = HX.float(); HY32 = HY.float(); R2_32 = R2.float()      # distances for choosing targets in single precision (cheap on any GPU)
        per = cnm.sum(1); cum = torch.cumsum(per, 0).tolist(); LIM = 1_500_000; a0 = 0; base = 0; got_s = []; got_t = []
        while a0 < len(cum):                                 # shooters in chunks, so that the candidate pairs fit in memory
            a1 = a0
            while a1 < len(cum) and cum[a1] - base <= LIM: a1 += 1
            a1 = max(a1, a0 + 1); base = cum[a1 - 1]
            r = _pick(s_idx[a0:a1], cnm[a0:a1].reshape(-1), stm[a0:a1].reshape(-1), off.shape[0], horder, HO, PEACE, HX32, HY32, R2_32, DOM, sea, PA, PV, BA, VA, VS, VG, WAR, PL, ASS, mode1, UX, AL, IDS, dev)
            if r is not None: got_s.append(r[0]); got_t.append(r[1])
            a0 = a1
        if got_s: pairs = (torch.cat(got_s), torch.cat(got_t))
    if pairs is None: _finish_empty(g, H); return
    s, tt = pairs
    # ---- fire: everything below is per shooter (s) or per pair (s, tt), indices into H
    ns = torch.zeros(H.numel(), dtype=i64, device=dev).scatter_add_(0, s, torch.ones_like(s))
    shooters = torch.nonzero(ns).squeeze(1)
    nb = ns[s].to(f64)
    adv = PA                                                 # an advancing unit fires with its attack value and has no cover
    fsl = H[shooters]
    c["fighting"][fsl] = torch.where(adv[shooters], 1, 2); c["hours"][fsl] += 1
    atk = t[:, 8]; dfn = t[:, 7]
    base = torch.where(adv, atk, torch.maximum(atk, D.HOLD_FIRE * dfn))
    # formations: at least FORM_MIN units of the group in the same province (counted over all live units)
    gp = c["grp"][H]; form = torch.ones(H.numel(), dtype=f64, device=dev); gfire = None
    if g._gids:
        Lg = L[c["grp"][L] > 0]
        if Lg.numel():
            gk_all = c["grp"][Lg] * (g.n + 1) + c["prov"][Lg]
            ug, ucn = torch.unique(gk_all, return_counts=True)
            sh_g = gp[s.unique()]
            gk = gp * (g.n + 1) + PV
            pos_g = torch.searchsorted(ug, gk).clamp(max=ug.numel() - 1)
            cnt = torch.where((ug[pos_g] == gk) & (gp > 0), ucn[pos_g], 0)
            FXP = torch.zeros(len(g._gids) + 1, dtype=f64, device=dev)
            inv = {v: k_ for k_, v in g._gids.items()}
            FXP[1:] = torch.tensor([g.players[inv[i][0]].fxp.get(inv[i][1], 0.0) for i in range(1, len(g._gids) + 1)], dtype=f64, device=dev)
            fm = (cnt >= D.FORM_MIN) & (ns > 0)
            form = torch.where(fm, 1.0 + D.FORM_ATK * FXP[gp] / 100.0, form)
            gfire = torch.zeros(len(g._gids) + 1, dtype=i64, device=dev).scatter_add_(0, gp[fm], torch.ones_like(gp[fm]))
    xp = c["xp"][H]
    xp = torch.where(ns > 0, torch.clamp(xp + torch.where(adv, D.XP_ASSAULT, D.XP_DEFEND) * (1.2 - xp / 100.0), max=100.0), xp)
    c["xp"][fsl] = xp[shooters]
    strn = c["str"][H]; rdy = c["rdy"][H]; mor = c["mor"][H]; sup = c["sup"][H]
    m0 = base * strn * 0.01 * torch.where(c["supplied"][H], 1.0, D.UNSUPPLIED_MULT) * (1.0 - D.RDY_ATK + D.RDY_ATK * rdy * 0.01) \
        * torch.where(c["dry"][H], D.DRY_MULT, 1.0) * (D.XP_ATK0 + D.XP_ATK * xp * 0.01) * (1.0 - D.MOR_ATK + D.MOR_ATK * mor * 0.01) \
        * (1.0 - D.SUP_FIRE * sup * 0.01) * form
    up = PV[s]; tp = PV[tt]; tc = c["tc"][H]
    # ground (Game._ground): the shooter type's base rough/high values, a sea crossing, the height difference
    gm = torch.ones(s.numel(), dtype=f64, device=dev)
    gm = torch.where(g.PROUGH[tp], gm * g.TROUGH[tc[s]], gm); gm = torch.where(g.PHIGH[tp], gm * g.THIGH[tc[s]], gm)
    nbu = g.NB[up]; isn = nbu == tp[:, None]
    gm = torch.where((isn & g.ESEA[up]).any(1), gm * D.AMPHIB, gm)
    e0 = g.PELEV[up]; e1 = g.PELEV[tp]
    gm = gm * torch.where(e0 > e1, torch.pow(torch.tensor(D.DOWNHILL, dtype=f64, device=dev), e0 - e1), torch.pow(torch.tensor(D.UPHILL, dtype=f64, device=dev), e1 - e0))
    pw = m0[s] / nb * gm
    pw = torch.where(PL[s] == tp, pw * (1.0 + c["plan_b"][H][s] * 0.01), pw)
    cold = torch.zeros(g.n, dtype=torch.bool, device=dev)
    if g.cold: cold[torch.tensor(sorted(g.cold), dtype=i64, device=dev)] = True
    riv = (isn & g.ERIV[up]).any(1) & ~(cold[up] & cold[tp])
    pw = torch.where(adv[s] & riv, pw * D.RIVER_ATK, pw)
    tt_t = t[tt]; h = tt_t[:, 5]; td = tt_t[:, 1].to(i64); tdf = tt_t[:, 7].clone()
    ap1 = t[s][:, 6] - 1.0
    pw = torch.where(h != 0, pw * (1.0 + h * ap1), pw)
    xg = (UX[s] != 0) | (td != 0) | (tp >= S0)
    tosea = (td == 0) & (tp >= S0)
    td = torch.where(xg & tosea, 1, td); tdf = torch.where(xg & tosea, tdf * D.AT_SEA_DFN, tdf)
    vm = torch.where(td == 2, VA[s], torch.where(td == 1, VS[s], VG[s]))
    pw = torch.where(xg, pw * vm, pw)
    warp = xg & (td == 0) & (UX[s] != 0)
    # cover for a target standing on land: terrain, its own fort, less when attacked from several sides
    stand = ~PA[tt] & (td == 0) & (tp < S0)
    cov = g.PDFN[tp]
    fl = torch.tensor([int(v + 1e-6) for v in g.fort], dtype=f64, device=dev)
    pierce = t[s][:, 10]
    cov = torch.where(OWN[tp] == HO[tt], cov * (1.0 + D.FORT_DFN * fl[tp] * (1.0 - pierce)), cov)
    dr = DIRS[tp, HO[s]]
    fc = torch.where(dr > 2, D.FLANK_COVER[1], D.FLANK_COVER[0])
    cov = torch.where((cov > 1.0) & ASS[tp, HO[s]] & (dr > 1), 1.0 + (cov - 1.0) * fc, cov)
    pw = torch.where(stand, pw / cov, pw)
    # targets join the fight
    tgt = torch.unique(tt)
    fz = c["fighting"][H[tgt]] == 0
    c["fighting"][H[tgt]] = torch.where(fz, torch.where(PA[tgt], 1, 2), c["fighting"][H[tgt]])
    txp = xp[tt]
    hit = pw * D.DMG_K * 14.0 / torch.clamp(tdf, min=0.05) / (D.XP_DFN0 + D.XP_DFN * txp / 100.0)
    dmg = torch.zeros(H.numel(), dtype=f64, device=dev).scatter_add_(0, tt, hit)
    heavy = t[s][:, 9]
    supadd = torch.zeros(H.numel(), dtype=f64, device=dev).scatter_add_(0, tt, hit * D.SUP_K * heavy)
    c["sup"][H[tgt]] = torch.clamp(sup[tgt] + supadd[tgt], max=100.0)
    kby = torch.full((H.numel(),), -1, dtype=i64, device=dev).scatter_reduce(0, tt, s, "amax")
    # ---- back to the Python side: who fought, assaults, wars begun, contacts, damage
    act = torch.cat([H[shooters], H[tgt]])
    hd = torch.nonzero(dmg > 0).squeeze(1)
    asl = adv[s] & (OWN[tp] == HO[tt]) & (UX[s] == 0)
    sel = torch.nonzero(asl).squeeze(1)
    cp = torch.nonzero(up != tp).squeeze(1)
    out = dict(
        act=c["id"][act].tolist(),
        dmg=list(zip(c["id"][H[hd]].tolist(), dmg[hd].tolist(), c["id"][H[kby[hd]]].tolist())),
        fights=list(zip(tp[sel].tolist(), HO[s[sel]].tolist(), c["id"][H[s[sel]]].tolist(), c["id"][H[tt[sel]]].tolist(), pw[sel].tolist())),
        wars=sorted(set(zip(HO[s[warp]].tolist(), HO[tt[warp]].tolist()))),
        con=sorted(set(zip(torch.minimum(up[cp], tp[cp]).tolist(), torch.maximum(up[cp], tp[cp]).tolist()))),
        gfire=gfire.tolist() if gfire is not None else None)
    # damage lands at once, with the CPU engine's random draw per target (in id order)
    D_ = sorted(out["dmg"]); rng = g.rng
    draws = [rng.uniform(0.8, 1.2) for _ in D_]
    hit_ids = torch.tensor([x[0] for x in D_], dtype=i64, device=dev)
    slot_of = {u.id: u._s for u in (units[i] for i, _, _ in D_)}
    tsl = torch.tensor([slot_of[x[0]] for x in D_], dtype=i64, device=dev)
    xd = torch.tensor([x[1] for x in D_], dtype=f64, device=dev) * torch.tensor(draws, dtype=f64, device=dev)
    c["str"][tsl] -= xd
    tg = c["grp"][tsl]
    if gfire is not None:
        inv = {v: k_ for k_, v in g._gids.items()}
        fxp_now = {}
        for gi, nfire in enumerate(out["gfire"]):
            if gi and nfire:
                pid, name = inv[gi]; fx = g.players[pid].fxp; fx[name] = min(100.0, fx.get(name, 0.0) + D.FORM_GAIN * min(1.0, nfire / 10.0))
        FXP2 = torch.zeros(len(g._gids) + 1, dtype=f64, device=dev)
        FXP2[1:] = torch.tensor([g.players[inv[i][0]].fxp.get(inv[i][1], 0.0) for i in range(1, len(g._gids) + 1)], dtype=f64, device=dev)
        fstead = torch.where(tg > 0, 1.0 - D.FORM_MOR * FXP2[tg] / 100.0, 1.0)
    else: fstead = 1.0
    steady = (1.0 - D.MOR_VET * c["xp"][tsl] / 100.0) * fstead
    c["mor"][tsl] = torch.clamp(c["mor"][tsl] - xd * D.MOR_DMG * steady, min=0.0)
    # views: bring every column the pass changed up to date for the Python rules that follow
    g._stale.update(("fighting", "contact", "hours", "xp", "sup", "str", "mor"))
    g.active.update(out["act"])
    hitu = set(); near = set(); kill = set(); fu = set()     # the views the Python rules below read
    for tid, _, kid in D_:
        tu = units.get(tid)
        if tu is not None: hitu.add(tu); near.update(g.pos[tu.prov])         # a unit destroyed shakes the others beside it
        ku = units.get(kid)
        if ku is not None: kill.add(ku)
    for _, _, aid, did, _ in out["fights"]: fu.add(units[aid]); fu.add(units[did])
    kview = {kid: units[kid] for _, _, kid in D_}
    g.touch(hitu | fu, ("str", "mor", "xp", "rdy", "plan_b", "plan_t", "supplied", "fighting", "sup"))
    g.touch(kill, ("xp", "mor")); g.touch(near - hitu, ("mor", "xp"))
    g._hot = [S.views[i] for i in H.tolist()]
    g.contacts = [list(x) for x in out["con"]]
    for a, b in out["wars"]:
        if (a, b) not in g._warm: g._warm.add((a, b)); g.set_war(a, b)
    _assaults(g, out["fights"])
    for tid, _, kid in D_:
        tu = units.get(tid)
        if tu is None: continue
        if tu.str <= 0:
            k = kview[kid]                                   # (the killer may itself have gone down this hour: the kill still counts for its side)
            if k.id in units: k.xp = min(100.0, k.xp + D.XP_KILL); k.mor = min(100.0, k.mor + D.MOR_KILL)
            g._die(tu, k.owner, shock=True)
        elif (tu.str < D.RETREAT_AT or tu.mor < D.MOR_BREAK) and not tu.rout: g._retreat(tu)


def _pick(s_idx, cn, st0, K, horder, HO, PEACE, HX, HY, R2, DOM, sea, PA, PV, BA, VA, VS, VG, WAR, PL, ASS, mode1, UX, AL, IDS, dev):
    """Targets of these shooters: every candidate in reach, the fire rules, nearest first (ties by id), at most TARGETS each."""
    tot = int(cn.sum())
    if tot:
        shooter = s_idx.repeat_interleave(K)
        rep = torch.repeat_interleave(torch.arange(cn.numel(), device=dev), cn)
        within = torch.arange(tot, device=dev) - (torch.cumsum(cn, 0) - cn)[rep]
        s = shooter[rep]; tt = horder[st0[rep] + within]
        os_ = HO[s]; ot = HO[tt]
        m = (ot != os_) & ~PEACE[ot, os_]
        d2 = (HX[tt] - HX[s]) ** 2 + (HY[tt] - HY[s]) ** 2
        m &= d2 <= R2[s]
        s, tt, d2, os_, ot = s[m], tt[m], d2[m], os_[m], ot[m]
        dt = DOM[tt]; seat = sea[tt]
        tdx = torch.where((dt == 0) & seat, 1, dt)
        fx = (dt == 2) & ~PA[tt] & (PV[tt] == BA[tt])
        ds = DOM[s]
        fx |= (ds == 2) & (tdx != 2) & ~PA[s] & (PV[s] == BA[s])
        w = torch.where(tdx == 2, VA[s], torch.where(tdx == 1, VS[s], VG[s])); fx |= w <= 0.0
        fx |= ~WAR[os_, ot]
        fx |= (tdx == 0) & (ds != 0) & (PL[s] != PV[tt]) & ~ASS[PV[tt], os_]
        xok = ~fx
        m1 = mode1[s]
        keep1 = m1 & (~((UX[s] != 0) | (dt != 0) | seat) | xok)
        alt = AL[tt]
        keep2a = ~m1 & alt & (~((dt != 0) | seat) | xok)
        cand = ASS[PV[s], ot] | (PL[tt] == PV[s]) | (PV[tt] == PL[s]) | ASS[PV[tt], os_]
        m = keep1 | keep2a | (~m1 & ~alt & cand)
        s, tt, d2 = s[m], tt[m], d2[m]
        if s.numel():
            o1 = torch.sort(IDS[tt], stable=True)[1]; s, tt, d2 = s[o1], tt[o1], d2[o1]
            o2 = torch.sort(d2, stable=True)[1]; s, tt = s[o2], tt[o2]
            o3 = torch.sort(s, stable=True)[1]; s, tt = s[o3], tt[o3]
            rk = torch.arange(s.numel(), device=dev) - _seg_first(s)
            k = rk < D.TARGETS; return s[k], tt[k]
    return None


def _offs():
    return [(dx, dy) for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2)]


def _finish_empty(g, H):
    g._stale.update(("fighting", "contact"))
    g._hot = [g.S.views[i] for i in H.tolist()]
    g.contacts = []


def _assaults(g, fights):
    """engine.Game._combat's assault bookkeeping, from the (province, side, attacker, defender, power) pairs of this hour."""
    units = g.units; provs = g.provs; F = {}
    for q, side, aid, did, pw in fights:
        f = F.get((q, side))
        if f is None: f = F[(q, side)] = ({}, {}, [0.0])
        f[0][aid] = units[aid]; f[1][did] = units[did]; f[2][0] += pw
    for (prov, side), (att, dfd, pw) in sorted(F.items()):
        att = list(att.values()); dfd = list(dfd.values()); t = provs[prov]; lvl = g.fort_level(prov)
        dirs = set((u.prov if u.prov != prov else u.last) for u in att)
        g.battles[prov] = dict(att=[u.id for u in att], frm=sorted(d for d in dirs if d != prov), side=side)
        ep = g.assaults.get((prov, side))
        if ep is not None:
            if len(dirs) > ep["dirs"]: ep["dirs"] = len(dirs)
            if not ep["entered"] and any(u.prov == prov for u in att): ep["entered"] = 1
        if ep is None:
            ac = {}
            for u in att: ac[u.type] = ac.get(u.type, 0) + 1
            dc = {}
            for o in dfd: dc[o.type] = dc.get(o.type, 0) + 1
            ep = g.assaults[(prov, side)] = dict(
                t=g.tick, side=side, prov=prov, terrain=t.terrain, city=int(t.city), fort=lvl, dirs=len(dirs),
                att_n=len(att), att_str=round(sum(max(0.0, u.str) for u in att)), att_rdy=round(sum(u.rdy for u in att) / len(att)),
                att_bonus=round(sum(u.plan_b for u in att if u.plan_t == prov) / len(att)), att_types=ac,
                att_stock=round(min(g.stock[d] if d >= 0 else 0 for d in (g.depot(u) for u in att))),
                def_n=len(dfd), def_str=round(sum(max(0.0, o.str) for o in dfd)), def_rdy=round(sum(o.rdy for o in dfd) / len(dfd)),
                def_types=dc, def_supplied=int(all(o.supplied for o in dfd)), power=round(pw[0], 1), resist=0.0,
                sea=int(any(d in t.sea for d in dirs)), a0=0.0, d0=0.0, ids={}, dids={},
                aimed=sum(1 for u in att if prov in u.path and u.type != "rec"), entered=int(any(u.prov == prov for u in att)))
            if ep["aimed"]: g.set_war(side, dfd[0].owner)
        ep["last"] = g.tick
        for u in att:
            if u.id not in ep["ids"]: ep["ids"][u.id] = (max(0.0, u.str), u.type, u.rdy, u.plan_b if u.plan_t == prov else 0.0, u.xp, u.mor)
        for o in dfd:
            if o.id not in ep["dids"]: ep["dids"][o.id] = (max(0.0, o.str), o.type, o.rdy, 0.0, o.xp, o.mor)
        ep["dirs"] = max(ep["dirs"], len(dirs))
        g.event(dfd[0].owner, "battle", "P%d attacked from %s" % (prov, ",".join("P%d" % d for d in sorted(dirs))), key=("b", prov), gap=72)
        g.event(side, "battle", "attacking P%d" % prov, key=("a", prov), gap=72)
