TER = {'plain': 1.0, 'forest': 1.25, 'hill': 1.5, 'mountain': 2.0}
PRI = ['farming', 'conscription', 'industry', 'fieldworks', 'inf.protection', 'art.weapons',
       'inf.weapons', 'logistics', 'staffwork', 'discipline', 'medicine', 'drill',
       'mining', 'art.protection', 'grn.weapons', 'mtn.weapons', 'grn.protection',
       'eng.protection']
NOFIGHT = ('art', 'rkt', 'rec')


def _ok(r):
    return isinstance(r, str) and r.startswith('ok')


def _ids(us):
    return ",".join(str(u['id']) for u in us)


def _xy(P, i):
    p = P.get(i) or {}
    return (p.get('x') or 0.0, p.get('y0') or 0.0)


def _dist(P, a, b):
    ax, ay = _xy(P, a)
    bx, by = _xy(P, b)
    return math.hypot(ax - bx, ay - by)


def _sig(z):
    if z > 30:
        return 1.0
    if z < -30:
        return 0.0
    return 1.0 / (1.0 + math.exp(-z))


def _ptake(api, att, dfn, prov, bonus, rdy, heavy, dirs):
    p = api.provs.get(prov) or {}
    terr = TER.get(p.get('terrain'), 1.0)
    fort = p.get('fort') or 0
    city = 1.0 if p.get('city') else 0.0
    pm = None
    md = api.model or {}
    w = md.get('w')
    mu = md.get('mean')
    sd = md.get('std')
    if w and mu and sd and len(w) == 8:
        x = [math.log((att + 1.0) / (dfn + 1.0)), terr, fort, city, bonus / 100.0,
             rdy / 100.0, heavy, dirs]
        z = md.get('b', 0.0)
        for k in range(8):
            z += w[k] * (x[k] - mu[k]) / (sd[k] or 1.0)
        pm = _sig(z)
    eff = (dfn + 1.0) * terr * (1.0 + 0.25 * fort) * (1.0 + 0.25 * city)
    if dirs >= 3:
        eff *= 0.6
    elif dirs == 2:
        eff *= 0.8
    r = att * (1.0 + bonus / 100.0) * (0.4 + 0.6 * rdy / 100.0) / eff
    pr = r * r / (r * r + 2.0)
    if pm is None:
        return pr
    return 0.7 * min(pm, pr) + 0.3 * max(pm, pr)


def _ctx(api, m):
    P = api.provs
    own = [i for i, p in P.items() if p.get('owner') == 'me']
    owns = set(own)
    names = api.owner_name or {}
    pk = api.pacts or {}
    enemy = [i for i, p in P.items() if p.get('owner') == 'enemy']
    hostile = set(i for i in enemy if names.get(i) not in pk)
    ed = {}
    fr = list(enemy)
    for i in fr:
        ed[i] = 0
    d = 0
    while fr and d < 4:
        d += 1
        nx = []
        for i in fr:
            for n in (P.get(i) or {}).get('nbrs') or []:
                if n not in ed and n in P:
                    ed[n] = d
                    nx.append(n)
        fr = nx
    wb = [i for i in own if ed.get(i) == 1]
    hb = [i for i in wb if any(n in hostile for n in P[i].get('nbrs') or [])]
    rear = [i for i in own if ed.get(i, 9) >= 3 and P[i].get('supplied', True)]
    if not rear:
        rear = [i for i in own if ed.get(i, 9) >= 2]
    if not rear:
        rear = [api.capital]
    land = [u for u in api.units if u.get('dom', 0) == 0 and not u.get('at_sea')]
    B = api.budget or {}
    upk = (B.get('upkeep_units') or 0) + (B.get('upkeep_works') or 0)
    reserve = max(50.0, 1.5 * upk)
    role = m['role']
    nfront = sum(1 for r in role.values() if r == 'front')
    need = (int(1.5 * len(hb)) + int(0.4 * (len(wb) - len(hb))) + 2) if wb else 0
    gneed = 0
    for i in own:
        p = P[i]
        un = p.get('unrest') or 0
        if un >= 0.25:
            gn = p.get('garrison_need') or 1
            try:
                gn = int(math.ceil(gn))
            except Exception:
                gn = 1
            gneed += max(1, gn)
    gneed = min(80, gneed)
    return dict(own=own, owns=owns, ed=ed, wb=wb, hb=hb, hostile=hostile, rear=rear,
                rearset=set(rear), land=land, reserve=reserve, contact=bool(wb),
                nfront=nfront, need=need, B=B, gneed=gneed)


def _assign(api, m, ctx):
    role = m['role']
    alive = set()
    nexp = sum(1 for r in role.values() if r == 'explore')
    nexpd = sum(1 for r in role.values() if r == 'expand')
    for u in ctx['land']:
        k = str(u['id'])
        alive.add(k)
        if k in role:
            continue
        ty = u['type']
        if ty == 'rec':
            if nexp < 3 and api.unexplored:
                role[k] = 'explore'
                nexp += 1
                api.cmd("explore %d" % u['id'])
            else:
                role[k] = 'scout'
        elif ty == 'mil':
            role[k] = 'gar'
            api.cmd("garrison %d" % u['id'])
        elif ty in ('art', 'rkt'):
            role[k] = 'art'
        elif not ctx['contact'] and api.neutral_border:
            role[k] = 'expand'
            nexpd += 1
            api.cmd("expand %d x2" % u['id'])
        elif ctx['nfront'] < ctx['need']:
            role[k] = 'front'
            ctx['nfront'] += 1
            api.cmd("front %d" % u['id'])
        elif api.neutral_border and nexpd < 12:
            role[k] = 'expand'
            nexpd += 1
            api.cmd("expand %d x2" % u['id'])
        else:
            role[k] = 'strike'
    asg = m.setdefault('aspot', {})
    for k in list(role.keys()):
        if k not in alive:
            del role[k]
            m['dest'].pop(k, None)
            m['dt'].pop(k, None)
            asg.pop(k, None)


def _declare(api, m, tg):
    f = (api.owner_name or {}).get(tg)
    if f and f not in (api.wars or []) and f not in (api.pacts or {}) \
            and api.t - m.get('decl_t', -999) > 24:
        api.cmd("declare " + f)
        m['decl_t'] = api.t


def _run(api, m, ctx, op, byid):
    P = api.provs
    t = api.t
    owns = ctx['owns']
    dest = m['dest']
    dt = m['dt']
    tg = op['tg']
    pt = P.get(tg) or {}
    if pt.get('owner') == 'me':
        api.count('captured')
        return False
    if tg not in ctx['hostile']:
        return False
    goset = set(op['go'])
    units = [byid[i] for i in op['u'] if i in byid]
    units = [u for u in units if u['str'] >= 20]
    op['u'] = [u['id'] for u in units]
    fighters = [u for u in units if u['type'] not in NOFIGHT]
    if not fighters:
        return False
    stg = [q for q in pt.get('nbrs') or [] if q in owns]
    if not stg:
        return False
    if op['ph'] != 'go' and t - op['t0'] > 260:
        m['bad'][str(tg)] = t + 150
        api.count('gave_up')
        return False
    cx = sum(_xy(P, u['prov'])[0] for u in fighters) / len(fighters)
    cy = sum(_xy(P, u['prov'])[1] for u in fighters) / len(fighters)
    stg.sort(key=lambda q: math.hypot(_xy(P, q)[0] - cx, _xy(P, q)[1] - cy))
    kk = max(1, min(3, len(stg), len(fighters) // 3))
    stg = stg[:kk]
    sm = op['stg']
    idx = 0
    for u in sorted(units, key=lambda v: v['id']):
        k = str(u['id'])
        if u['type'] == 'rec':
            sm[k] = stg[0]
        elif sm.get(k) not in stg:
            sm[k] = stg[idx % kk]
            idx += 1
    mv = {}
    prep = {}
    holdl = []
    at = []
    for u in units:
        if u['id'] in goset:
            continue
        k = str(u['id'])
        s = sm.get(k)
        if s is None:
            continue
        if u['prov'] != s:
            if dest.get(k) != s or (not u.get('path') and t - dt.get(k, 0) > 12):
                mv.setdefault(s, []).append(u)
        else:
            at.append(u)
            if u['type'] != 'rec' and u.get('plan') != tg:
                if u.get('front'):
                    holdl.append(u)
                prep.setdefault(s, []).append(u)
    for s, us in mv.items():
        api.cmd("move %s P%d" % (_ids(us), s))
        for u in us:
            dest[str(u['id'])] = s
            dt[str(u['id'])] = t
    if holdl:
        api.cmd("hold " + _ids(holdl))
    if prep:
        _declare(api, m, tg)
        for s, us in prep.items():
            r = api.cmd("prepare %s P%d" % (_ids(us), tg))
            if not _ok(r):
                op['pfail'] = op.get('pfail', 0) + 1
                api.count('prep_refused')
        if op.get('prep_t') is None:
            op['prep_t'] = t
        if op.get('pfail', 0) > 25:
            m['bad'][str(tg)] = t + 100
            return False

    EN = api.enemy or {}
    dfn = (EN.get(tg) or {}).get('str', 0) or 0
    af = [u for u in at if u['type'] not in NOFIGHT and u.get('plan') == tg
          and u['id'] not in goset]

    if op['ph'] == 'gather' and op.get('prep_t') is not None:
        if len(af) >= 3 or (dfn <= 0 and len(af) >= 1):
            waited = t - op['prep_t']
            bon = sum(u.get('bonus') or 0 for u in af) / len(af)
            if max(u.get('bonus') or 0 for u in af) <= 0.75 and waited >= 6:
                bon *= 100.0
            rdy = sum(u.get('rdy') or 0 for u in af) / len(af)
            aa = [u for u in at if u['type'] in ('art', 'rkt')]
            att = sum(u['str'] for u in af) + 0.5 * sum(u['str'] for u in aa)
            hv = len(aa) + sum(1 for u in af if u['type'] in ('eng', 'arm', 'hvt'))
            heavy = hv / float(len(af) + len(aa))
            dirs = len(set(u['prov'] for u in af))
            p = _ptake(api, att, dfn, tg, bon, rdy, heavy, dirs)
            frac = len(af) / float(max(1, len(fighters)))
            go = False
            if dfn <= 0 and waited >= 3:
                go = True
            elif p >= 0.75 and waited >= 8 and rdy >= 50:
                go = True
            elif p >= 0.6 and bon >= 30 and frac >= 0.5 and rdy >= 50:
                go = True
            elif waited >= 48 and p >= 0.5 and frac >= 0.7 and rdy >= 50:
                go = True
            if go:
                api.cmd("move %s P%d" % (_ids(af), tg))
                op['ph'] = 'go'
                op['go'] = [u['id'] for u in af]
                op['go_t'] = t
                api.count('launch')
                return True
            if waited > 160:
                m['bad'][str(tg)] = t + 200
                api.count('gave_up')
                return False

    if op['ph'] == 'go':
        live = [u for u in units if u['id'] in goset]
        lstr = sum(u['str'] for u in live)
        el = t - (op.get('go_t') or t)
        lim = 144 if lstr >= 1.5 * dfn else 72
        if not live or (lstr < 0.8 * dfn and el > 6) or el > lim:
            back = [u for u in live if u.get('path') or u['prov'] == tg]
            if back:
                api.cmd("move %s P%d" % (_ids(back), stg[0]))
                for u in back:
                    dest[str(u['id'])] = stg[0]
                    dt[str(u['id'])] = t
            m['bad'][str(tg)] = t + 120
            api.count('abort')
            return False
        if af:
            api.cmd("move %s P%d" % (_ids(af), tg))
            op['go'] = list(goset) + [u['id'] for u in af]
    return True


def _new_op(api, m, ctx, free, freeart, scouts, tgs):
    P = api.provs
    t = api.t
    owns = ctx['owns']
    EN = api.enemy or {}
    deps = api.enemy_depots or {}
    caps = set((api.enemy_capitals or {}).values())
    hostile = ctx['hostile']
    pos = dict((u['id'], _xy(P, u['prov'])) for u in free)
    cand = set()
    for i in ctx['hb']:
        for n in P[i].get('nbrs') or []:
            if n in hostile and n not in tgs and m['bad'].get(str(n), -1) <= t:
                cand.add(n)
    best = None
    bs = 0.0
    bgrp = None
    for n in cand:
        pn = P.get(n) or {}
        stg = [q for q in pn.get('nbrs') or [] if q in owns]
        if not stg:
            continue
        dfn = (EN.get(n) or {}).get('str', 0) or 0
        reinf = sum((EN.get(q) or {}).get('str', 0) or 0 for q in pn.get('nbrs') or [] if q != n)
        de = dfn + 0.25 * reinf
        terr = TER.get(pn.get('terrain'), 1.0)
        fort = pn.get('fort') or 0
        eff = (de + 1.0) * terr * (1.0 + 0.25 * fort) * (1.25 if pn.get('city') else 1.0)
        want = 3.0 * eff + 100.0
        nx, ny = _xy(P, n)
        dl = sorted((math.hypot(pos[u['id']][0] - nx, pos[u['id']][1] - ny), u['id'], u) for u in free)
        grp = []
        att = 0.0
        sd = 0.0
        for dd, _, u in dl:
            if len(grp) >= 500:
                break
            if dd > 160 and len(grp) >= 5:
                break
            grp.append(u)
            att += u['str']
            sd += dd
            if att >= want and len(grp) >= 5:
                break
        if len(grp) < 5:
            continue
        dirs = min(3, len(stg), max(1, len(grp) // 4))
        p = _ptake(api, att, de, n, 40, 65, 0.25, dirs)
        if p < 0.55:
            continue
        val = (pn.get('y') or 1) + 2 + (10 if pn.get('city') else 0) \
            + (60 if n in deps else 0) + (30 if n in caps else 0)
        sc = p * val / (1.0 + (sd / len(grp)) / 25.0)
        if sc > bs:
            bs = sc
            best = n
            bgrp = grp
    if best is None:
        return None
    ids = [u['id'] for u in bgrp]
    na = max(2, len(bgrp) // 2)
    ar = sorted(freeart, key=lambda u: _dist(P, u['prov'], best))
    for u in ar[:na]:
        if _dist(P, u['prov'], best) <= 80:
            ids.append(u['id'])
    if scouts:
        sc = min(scouts, key=lambda u: _dist(P, u['prov'], best))
        if _dist(P, sc['prov'], best) <= 50:
            ids.append(sc['id'])
    api.count('new_target')
    _declare(api, m, best)
    return dict(tg=best, u=ids, ph='gather', t0=t, prep_t=None, go=[], go_t=None,
                pfail=0, stg={})


def _ops(api, m, ctx):
    P = api.provs
    t = api.t
    role = m['role']
    land = ctx['land']
    dest = m['dest']
    dt = m['dt']
    rear = ctx['rear']
    byid = dict((u['id'], u) for u in land)
    inop = set()
    for op in m['ops']:
        inop.update(op['u'])
    for u in land:
        k = str(u['id'])
        r = role.get(k)
        if r == 'strike' and u['id'] not in inop and u['str'] < 45 and not u.get('fighting') \
                and u.get('state') != 'assault':
            dst = min(rear, key=lambda q: _dist(P, u['prov'], q))
            if u['prov'] != dst:
                api.cmd("move %d P%d" % (u['id'], dst))
                dest[k] = dst
                dt[k] = t
            role[k] = 'mend'
        elif r == 'mend':
            if u['str'] >= 85 and (u.get('rdy') or 0) >= 55:
                role[k] = 'strike'
                dest.pop(k, None)
            elif not u.get('path') and u['prov'] not in ctx['rearset'] and t - dt.get(k, 0) > 24:
                dst = min(rear, key=lambda q: _dist(P, u['prov'], q))
                api.cmd("move %d P%d" % (u['id'], dst))
                dest[k] = dst
                dt[k] = t
    keep = []
    for op in m['ops']:
        try:
            alive = _run(api, m, ctx, op, byid)
        except Exception:
            api.count('err_op')
            alive = False
        if alive:
            keep.append(op)
    m['ops'] = keep
    used = set()
    tgs = set()
    for op in keep:
        used.update(op['u'])
        tgs.add(op['tg'])
    strike = [u for u in land if role.get(str(u['id'])) == 'strike' and u['id'] not in used]
    free = [u for u in strike if u['str'] >= 70 and (u.get('rdy') or 0) >= 50
            and not u.get('fighting')
            and u.get('state') not in ('routing', 'shaken') and u['type'] not in NOFIGHT]
    tries = 0
    while ctx['hb'] and len(m['ops']) < min(20, 2 + len(free) // 15) and len(free) >= 8 \
            and tries < 5:
        tries += 1
        freeart = [u for u in land if role.get(str(u['id'])) == 'art' and u['id'] not in used
                   and u['str'] >= 50 and not u.get('fighting')]
        scouts = [u for u in land if role.get(str(u['id'])) == 'scout' and u['id'] not in used]
        op = _new_op(api, m, ctx, free, freeart, scouts, tgs)
        if not op:
            break
        m['ops'].append(op)
        used.update(op['u'])
        tgs.add(op['tg'])
        free = [u for u in free if u['id'] not in used]
    park = [u for u in strike if u['id'] not in used and not u.get('front') and not u.get('path')
            and not u.get('fighting')]
    if park:
        api.cmd("front " + _ids(park))


def _arty(api, m, ctx):
    P = api.provs
    t = api.t
    role = m['role']
    dest = m['dest']
    dt = m['dt']
    used = set()
    for op in m['ops']:
        used.update(op['u'])
    arts = [u for u in ctx['land'] if role.get(str(u['id'])) == 'art' and u['id'] not in used
            and not u.get('fighting') and u.get('state') not in ('routing', 'shaken')]
    if not arts:
        return
    hb = ctx['hb'] or ctx['wb']
    if not hb:
        return
    EN = api.enemy or {}
    ed = ctx['ed']
    owns = ctx['owns']
    spots = {}
    for b in hb:
        th = 1.0 + (1.0 if P[b].get('city') else 0.0)
        for n in P[b].get('nbrs') or []:
            if n in EN:
                th += (EN[n].get('str') or 0) / 100.0
        sp = None
        for q in P[b].get('nbrs') or []:
            if q in owns and ed.get(q) == 2 and (P.get(q) or {}).get('supplied', True):
                sp = q
                break
        if sp is None:
            sp = b
        spots[sp] = spots.get(sp, 0.0) + th
    tot = sum(spots.values()) or 1.0
    cap = dict((s, max(1, int(len(arts) * w / tot + 0.99))) for s, w in spots.items())
    asg = m.setdefault('aspot', {})
    cnt = {}
    pend = []
    for u in arts:
        s = asg.get(str(u['id']))
        if s in cap and cnt.get(s, 0) < cap[s]:
            cnt[s] = cnt.get(s, 0) + 1
        else:
            pend.append(u)
    for u in pend:
        opts = [s for s in cap if cnt.get(s, 0) < cap[s]] or list(cap)
        s = min(opts, key=lambda q: _dist(P, u['prov'], q))
        asg[str(u['id'])] = s
        cnt[s] = cnt.get(s, 0) + 1
    mv = {}
    for u in arts:
        k = str(u['id'])
        s = asg[k]
        if u['prov'] != s and (dest.get(k) != s or (not u.get('path') and t - dt.get(k, 0) > 24)):
            mv.setdefault(s, []).append(u)
    for s, us in mv.items():
        api.cmd("move %s P%d" % (_ids(us), s))
        for u in us:
            dest[str(u['id'])] = s
            dt[str(u['id'])] = t


def _rescue(api, m, ctx):
    # Bring home any land unit standing on ground we do not own (e.g. provinces traded away).
    P = api.provs
    t = api.t
    owns = ctx['owns']
    if not owns:
        return
    dest = m['dest']
    dt = m['dt']
    asg = m.setdefault('aspot', {})
    used = set()
    for op in m['ops']:
        used.update(op.get('go') or [])
    mv = {}
    for u in ctx['land']:
        if u['prov'] in owns or u.get('fighting') or u['id'] in used:
            continue
        k = str(u['id'])
        if u.get('path') and dest.get(k) in owns and t - dt.get(k, 0) <= 24:
            continue
        nb = [q for q in (P.get(u['prov']) or {}).get('nbrs') or [] if q in owns]
        cand = nb or ctx['own']
        dst = min(cand, key=lambda q: _dist(P, u['prov'], q))
        mv.setdefault(dst, []).append(u)
        asg.pop(k, None)
    for s, us in mv.items():
        api.cmd("move %s P%d" % (_ids(us), s))
        api.count('rescue')
        for u in us:
            dest[str(u['id'])] = s
            dt[str(u['id'])] = t


def _recruit(api, m, ctx):
    P = api.provs
    t = api.t
    cr = set(api.can_raise or list((api.costs or {}).keys()))
    uc = api.unit_costs or {}
    land = ctx['land']
    role = m['role']
    cnt = {}
    for u in land:
        cnt[u['type']] = cnt.get(u['type'], 0) + 1
    stock = dict(api.stock or {})
    res = api.res
    mp = api.mp
    B = ctx['B']
    nat = B.get('net_after_training')
    upu = B.get('upkeep_per_unit') or {}
    reserve = ctx['reserve'] + (m.get('save') or 0)
    mpres = 8 + (0.08 * len(land) if ctx['contact'] else 0)
    gneed = ctx.get('gneed', 0)
    ngar = sum(1 for r in role.values() if r == 'gar')
    nrec = cnt.get('rec', 0)
    cities = [c for c in (api.cities or []) if (P.get(c) or {}).get('supplied', True)]
    cd = api.city_dist or {}
    if ctx['contact']:
        safe = [c for c in cities if (cd.get(c) or 9) >= 2]
        if safe and ctx['wb']:
            wx = sum(_xy(P, i)[0] for i in ctx['wb']) / len(ctx['wb'])
            wy = sum(_xy(P, i)[1] for i in ctx['wb']) / len(ctx['wb'])
            safe.sort(key=lambda c: math.hypot(_xy(P, c)[0] - wx, _xy(P, c)[1] - wy))
    else:
        safe = list(cities)
    if not safe:
        safe = [api.capital]
    safe = safe[:6]
    war = ctx['contact'] or t >= 600
    if war:
        w = {'inf': 3.2, 'art': 2.2, 'grn': 1.0, 'mtn': 0.8, 'eng': 0.8}
        rough = [i for i in ctx['own'] if P[i].get('terrain') in ('hill', 'mountain')]
        if ctx['own'] and len(rough) > 0.35 * len(ctx['own']):
            w['mtn'] = 3.0
            w['inf'] = 1.6
        for e in (api.enemy or {}).values():
            s = str(e.get('types'))
            if 'arm' in s or 'hvt' in s or 'mec' in s:
                w['atg'] = 1.5
                break
    else:
        w = {'inf': 3.0, 'cav': 1.0}
        if t >= 240:
            w['art'] = 0.8
    if mp < mpres + 60 and res > reserve + 300:
        w['art'] = w.get('art', 0) * 2 + 1.0
    tot = float(sum(cnt.get(k, 0) for k in w) or 1)
    ci = m.get('ci', 0)
    skip = set()
    n = 0
    loops = 0
    rich = res > 3 * reserve + 300
    while n < 30 and loops < 50:
        loops += 1
        ty = None
        if nrec < 3 and 'rec' in cr and t < 2500 and 'rec' not in skip:
            ty = 'rec'
        elif ngar < gneed and 'mil' in cr and 'mil' not in skip:
            ty = 'mil'
        else:
            sw = sum(v for k, v in w.items() if k in cr) or 1.0
            bd = -9.0
            for k, v in w.items():
                if k not in cr or k not in uc or k in skip:
                    continue
                c = uc[k]
                if any(stock.get(g, 0) < (c.get(g) or 0) for g in ('steel', 'oil', 'rare')):
                    continue
                d = v / sw - cnt.get(k, 0) / tot
                if d > bd:
                    bd = d
                    ty = k
        if ty is None or ty not in uc:
            break
        if nat is not None and nat < 0.0 and ty not in ('rec', 'mil') and not rich:
            break
        c = uc[ty]
        if res - (c.get('res') or 0) < reserve or mp - (c.get('mp') or 0) < mpres:
            skip.add(ty)
            continue
        city = safe[ci % len(safe)]
        ci += 1
        r = api.cmd("recruit %s 1 P%d" % (ty, city))
        if not _ok(r) and city != api.capital:
            r = api.cmd("recruit %s 1 P%d" % (ty, api.capital))
        if not _ok(r):
            skip.add(ty)
            continue
        n += 1
        res -= c.get('res') or 0
        mp -= c.get('mp') or 0
        if nat is not None:
            nat -= upu.get(ty) or 0.1
        for g in ('steel', 'oil', 'rare'):
            stock[g] = stock.get(g, 0) - (c.get(g) or 0)
        cnt[ty] = cnt.get(ty, 0) + 1
        tot += 1
        if ty == 'rec':
            nrec += 1
        if ty == 'mil':
            ngar += 1
            api.count('mil_raised')
        rich = res > 3 * reserve + 300
    m['ci'] = ci


def _market(api, m, ctx):
    mk = api.market or {}
    if not mk or not api.met:
        return
    stock = api.stock or {}
    res = api.res
    spare = res - ctx['reserve'] - 150
    rich = res > 5000
    goods = (('coal', 24, 20), ('steel', 30, 20))
    if rich:
        goods = (('steel', 250, 40), ('coal', 200, 40), ('oil', 200, 30), ('rare', 200, 30))
    for g, lo, n in goods:
        q = mk.get(g) or {}
        bp = q.get('buy_price') or q.get('price')
        avail = q.get('stock')
        if avail is not None and avail < n:
            continue
        if bp and stock.get(g, 0) < lo and bp * n < 0.25 * max(0, spare):
            api.cmd("buy %s %d" % (g, n))
            spare -= bp * n
    if not rich:
        for g in ('oil', 'rare', 'rubber', 'coal', 'steel'):
            if stock.get(g, 0) > 400:
                api.cmd("sell %s %d" % (g, 100))


def _economy(api, m, ctx):
    P = api.provs
    t = api.t
    m['save'] = 0
    days = (9216 - t) / 24.0
    if days < 10:
        return
    E = api.economy or {}
    works = E.get('works') or []
    res = api.res
    cap = 3 + min(9, t // 200)
    lim = min(120.0, 0.7 * days)
    if res > 4000:
        cap += 6
        lim = min(240.0, 0.9 * days)
    if len(works) >= cap:
        try:
            _market(api, m, ctx)
        except Exception:
            api.count('err_market')
        return
    reserve = ctx['reserve']
    stock = dict(api.stock or {})
    busy = set(w[1] for w in works)
    opts = []
    listed = set()
    for r in E.get('provs') or []:
        pid = r.get('prov')
        listed.add(pid)
        if pid in busy:
            continue
        pp = P.get(pid) or {}
        if pp.get('owner') != 'me' or not pp.get('supplied', True):
            continue
        if ctx['ed'].get(pid, 9) <= 1:
            continue
        d = r.get('dev') or 0
        room = r.get('room') or 0
        base = r.get('base') or pp.get('y') or 1
        agg = r.get('agg') or 1.0
        c = r.get('dev_cost')
        if c and d + 1 <= room:
            gain = (base * 0.3 + 0.8) * agg - 0.12 * (2 * d + 1)
            cost = (c.get('res') or 0) + 3 * (c.get('coal') or 0)
            if gain > 0:
                opts.append((cost / gain, 'develop', pid, c))
        ic = r.get('infra_cost')
        if ic and (r.get('infra') or 0) < 3 and d >= 1 and d + 1 > room:
            gain = (base * 0.3 + 0.8) * agg * 0.6 - 0.15
            cost = (ic.get('res') or 0) + 3 * (ic.get('steel') or 0) + 50 * (d + 1)
            if gain > 0:
                opts.append((cost / gain, 'build', pid, ic))
    for i in ctx['own']:
        if i in listed or i in busy:
            continue
        pp = P[i]
        if not pp.get('supplied', True) or ctx['ed'].get(i, 9) <= 1:
            continue
        base = pp.get('y') or 0
        gain = base * 0.3 + 0.8 - 0.12
        if gain > 0:
            opts.append(((50 + 24) / gain, 'develop', i, {'res': 50, 'coal': 8}))
    opts.sort(key=lambda o: o[0])
    nw = len(works)
    for pb, verb, pid, c in opts:
        if nw >= cap or pb > lim:
            break
        cr = c.get('res') or 0
        if any(stock.get(g, 0) < (v or 0) for g, v in c.items() if g != 'res'):
            continue
        if res - cr < reserve:
            if pb < 50 and not m['save']:
                m['save'] = cr
            continue
        if _ok(api.cmd("%s P%d" % (verb, pid))):
            nw += 1
            res -= cr
            for g, v in c.items():
                if g != 'res':
                    stock[g] = stock.get(g, 0) - (v or 0)
    try:
        _market(api, m, ctx)
    except Exception:
        api.count('err_market')


def _research(api, m, ctx):
    R = api.research or []
    if len(R) >= 2:
        return
    busy = set(x[0] for x in R)
    T = api.tech or {}
    stock = api.stock or {}
    n = len(R)
    for line in PRI:
        tc = T.get(line)
        if not tc or tc.get('status') != 'open' or line in busy:
            continue
        c = tc.get('cost') or {}
        if api.res - (c.get('res') or 0) < ctx['reserve'] + 30:
            continue
        if any(stock.get(k, 0) < v for k, v in c.items() if k != 'res'):
            continue
        if _ok(api.cmd("research " + line)):
            n += 1
            if n >= 2:
                break


def _diplo(api, m, ctx):
    # Honour existing pacts to their end, but do not renew them.
    # Trades are no longer accepted: they cost us provinces and we have ample res.
    if not m.get('told_end'):
        for f in (api.pacts or {}):
            if f != api.me:
                api.cmd("say %s We will honour our pact until its end, but we will not renew it." % f)
        m['told_end'] = True


def _depots(api, m, ctx):
    P = api.provs
    D = api.depots or {}
    rich = api.res > 3000
    mxd = 14 if rich else 5
    if not D or len(D) >= mxd or api.res < ctx['reserve'] + 200:
        return
    if any((d.get('opens_in') or 0) > 0 for d in D.values()):
        return
    F = ctx['wb'] or list(api.border or {})
    if not F:
        return
    dry = [f for f in F if not (P.get(f) or {}).get('supplied', True)]
    over = any((d.get('load') or 0) > (d.get('capacity') or 1e9) for d in D.values())
    far = [f for f in F if min(_dist(P, f, d) for d in D) > (25 if rich else 30)]
    if dry:
        base = dry
    else:
        if len(far) < max(2, len(F) // 3) and not over:
            return
        base = far or F
    cx = sum(_xy(P, i)[0] for i in base) / len(base)
    cy = sum(_xy(P, i)[1] for i in base) / len(base)
    cands = [i for i in ctx['own'] if i not in D and P[i].get('supplied', True)
             and ctx['ed'].get(i, 9) >= 2]
    if not cands:
        return
    best = min(cands, key=lambda i: math.hypot(_xy(P, i)[0] - cx, _xy(P, i)[1] - cy)
               - (8 if P[i].get('city') else 0))
    if min(_dist(P, best, d) for d in D) < (12 if dry else 15):
        return
    if _ok(api.cmd("depot P%d" % best)):
        api.count('depot_opened')


def _refit(api, m, ctx):
    if api.res < ctx['reserve'] + 200:
        return
    used = set()
    for op in m['ops']:
        used.update(op['u'])
    rc = api.refit_cost or {}
    stock = dict(api.stock or {})
    old = [u for u in ctx['land'] if u.get('old') and u.get('can_refit') and u['id'] not in used
           and not u.get('fighting') and (u.get('plan') in (None, -1))]
    budget = api.res - ctx['reserve'] - 150
    mxp = 40 if api.res > 3000 else 12
    pick = []
    for u in old:
        cc = rc.get(u['type']) or {}
        c = cc.get('res') or 10
        if c > budget:
            break
        if any(stock.get(g, 0) < (cc.get(g) or 0) for g in ('steel', 'oil', 'rare')):
            continue
        budget -= c
        for g in ('steel', 'oil', 'rare'):
            stock[g] = stock.get(g, 0) - (cc.get(g) or 0)
        pick.append(u)
        if len(pick) >= mxp:
            break
    if pick:
        api.cmd("refit " + _ids(pick))


def _misc(api, m, ctx):
    t = api.t
    role = m['role']
    own_n = len(ctx['own'])
    m['peak'] = max(m.get('peak', 0), own_n)
    conv = 0
    fid = None
    for u in ctx['land']:
        k = str(u['id'])
        r = role.get(k)
        if r == 'front' and fid is None:
            fid = u['id']
        if r == 'explore' and not u.get('explore'):
            role[k] = 'scout'
        elif r == 'expand' and not u.get('expand'):
            if ctx['nfront'] < ctx['need']:
                role[k] = 'front'
                ctx['nfront'] += 1
                if not u.get('front'):
                    api.cmd("front %d" % u['id'])
            else:
                role[k] = 'strike'
        elif r == 'expand' and ctx['contact'] and ctx['nfront'] < ctx['need'] and conv < 8:
            role[k] = 'front'
            ctx['nfront'] += 1
            conv += 1
            api.cmd("front %d" % u['id'])
        elif r == 'gar' and not u.get('garrison') and not u.get('path'):
            api.cmd("garrison %d" % u['id'])
    if fid is not None and t - m.get('maxt', -999) >= 72:
        m['maxt'] = t
        nf = sum(1 for u in ctx['land'] if u.get('front'))
        nb = max(1, len(ctx['wb'] or list(api.border or {})))
        mx = max(8, int(2.5 * nf / nb))
        if mx != m.get('maxv'):
            if _ok(api.cmd("front %d max%d" % (fid, mx))):
                m['maxv'] = mx
    if ctx['contact'] and ctx['nfront'] > 1.4 * ctx['need'] + 2:
        fr = [u for u in ctx['land'] if role.get(str(u['id'])) == 'front' and u['str'] > 80
              and not u.get('fighting') and u['type'] not in NOFIGHT]
        fr.sort(key=lambda u: -u['str'])
        nmv = int(ctx['nfront'] - 1.4 * ctx['need'] - 2)
        for u in fr[:max(25, min(80, nmv))]:
            role[str(u['id'])] = 'strike'
    ngar = sum(1 for r in role.values() if r == 'gar')
    if ngar < ctx.get('gneed', 0):
        used = set()
        for op in m['ops']:
            used.update(op['u'])
        st = [u for u in ctx['land'] if role.get(str(u['id'])) == 'strike'
              and u['id'] not in used and not u.get('fighting')
              and u['type'] not in NOFIGHT]
        for u in st[:min(6, ctx['gneed'] - ngar)]:
            role[str(u['id'])] = 'gar'
            api.cmd("garrison %d" % u['id'])
            api.count('to_garrison')
    if t > 500 and own_n < 0.8 * m['peak'] and not m.get('called') \
            and (api.calls_left or 0) > 0:
        lo = api.losses or {}
        bc = lo.get('by_cause') or {}
        if api.call_home("Land fell from %d to %d provinces at t%d; losses by cause %s; gneed %d."
                         % (m['peak'], own_n, t, str(bc)[:150], ctx.get('gneed', 0))):
            m['called'] = True


def tick(api):
    m = api.mem
    if 'role' not in m:
        m['role'] = {}
        m['dest'] = {}
        m['dt'] = {}
        m['bad'] = {}
        m['ops'] = []
        m['peak'] = 0
        m['save'] = 0
    m.setdefault('ops', [])
    if api.t >= 4320 and not m.get('told_end'):
        m['told_end'] = True
    t = api.t
    try:
        ctx = _ctx(api, m)
    except Exception:
        api.count('err_ctx')
        return
    plan = ((_assign, 1, 0), (_ops, 2, 0), (_rescue, 3, 1), (_recruit, 1, 0), (_economy, 4, 2),
            (_research, 6, 3), (_arty, 6, 4), (_diplo, 6, 5), (_depots, 24, 5),
            (_refit, 12, 7), (_misc, 24, 9))
    for fn, every, off in plan:
        if t % every == off % every:
            try:
                fn(api, m, ctx)
            except Exception:
                api.count('err_' + fn.__name__)
