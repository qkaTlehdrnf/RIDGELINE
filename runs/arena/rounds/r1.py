TER = {'plain': 1.0, 'forest': 1.25, 'hill': 1.5, 'mountain': 2.0}
PRI = ['farming', 'inf.weapons', 'art.weapons', 'industry', 'conscription', 'logistics',
       'staffwork', 'inf.protection', 'discipline', 'medicine', 'grn.weapons', 'drill',
       'art.protection', 'mining', 'fieldworks', 'mtn.weapons', 'grn.protection']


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
        eff *= 0.55
    elif dirs == 2:
        eff *= 0.75
    r = att * (1.0 + bonus / 100.0) * (0.4 + 0.6 * rdy / 100.0) / eff
    pr = r * r / (r * r + 2.0)
    if pm is None:
        return pr
    return 0.6 * min(pm, pr) + 0.4 * max(pm, pr)


def _ctx(api, m):
    P = api.provs
    own = [i for i, p in P.items() if p.get('owner') == 'me']
    owns = set(own)
    enemy = [i for i, p in P.items() if p.get('owner') == 'enemy']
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
    rear = [i for i in own if ed.get(i, 9) >= 3 and P[i].get('supplied', True)]
    if not rear:
        rear = [i for i in own if ed.get(i, 9) >= 2]
    if not rear:
        rear = [api.capital]
    land = [u for u in api.units if u.get('dom', 0) == 0 and not u.get('at_sea')]
    B = api.budget or {}
    upk = (B.get('upkeep_units') or 0) + (B.get('upkeep_works') or 0)
    reserve = max(80.0, 2.5 * upk)
    role = m['role']
    nfront = sum(1 for r in role.values() if r == 'front')
    need = int(1.4 * len(wb)) + 2 if wb else 0
    return dict(own=own, owns=owns, ed=ed, wb=wb, rear=rear, rearset=set(rear), land=land,
                reserve=reserve, contact=bool(wb), nfront=nfront, need=need, B=B)


def _assign(api, m, ctx):
    role = m['role']
    alive = set()
    for u in ctx['land']:
        k = str(u['id'])
        alive.add(k)
        if k in role:
            continue
        ty = u['type']
        if ty == 'rec':
            nexp = sum(1 for r in role.values() if r == 'explore')
            if nexp < 2 and api.unexplored:
                role[k] = 'explore'
                api.cmd("explore %d" % u['id'])
            else:
                role[k] = 'scout'
        elif ty == 'mil':
            role[k] = 'gar'
            api.cmd("garrison %d" % u['id'])
        elif ty in ('art', 'rkt'):
            role[k] = 'strike'
        elif not ctx['contact'] and api.neutral_border:
            role[k] = 'expand'
            api.cmd("expand %d" % u['id'])
        elif ctx['nfront'] < ctx['need']:
            role[k] = 'front'
            api.cmd("front %d" % u['id'])
            ctx['nfront'] += 1
        else:
            role[k] = 'strike'
            api.cmd("group strike + %d" % u['id'])
    for k in list(role.keys()):
        if k not in alive:
            del role[k]
            m['dest'].pop(k, None)
            m['dt'].pop(k, None)
            m['stg'].pop(k, None)


def _declare(api, m, tg):
    f = (api.owner_name or {}).get(tg)
    if f and f not in (api.wars or []) and f not in (api.pacts or {}) \
            and api.t - m.get('decl_t', -999) > 24:
        api.cmd("declare " + f)
        m['decl_t'] = api.t


def _strike(api, m, ctx):
    P = api.provs
    t = api.t
    role = m['role']
    dest = m['dest']
    dt = m['dt']
    land = ctx['land']
    rear = ctx['rear']
    owns = ctx['owns']
    S = []
    for u in land:
        k = str(u['id'])
        r = role.get(k)
        if r == 'strike':
            if u['str'] < 40 and not u.get('fighting') and u.get('state') != 'assault':
                dst = min(rear, key=lambda q: _dist(P, u['prov'], q))
                if u['prov'] != dst:
                    api.cmd("move %d P%d" % (u['id'], dst))
                    dest[k] = dst
                    dt[k] = t
                role[k] = 'mend'
            else:
                S.append(u)
        elif r == 'mend':
            if u['str'] >= 85 and (u.get('rdy') or 0) >= 55:
                role[k] = 'strike'
                dest.pop(k, None)
            elif not u.get('path') and u['prov'] not in ctx['rearset'] and t - dt.get(k, 0) > 24:
                dst = min(rear, key=lambda q: _dist(P, u['prov'], q))
                api.cmd("move %d P%d" % (u['id'], dst))
                dest[k] = dst
                dt[k] = t
    scouts = [u for u in land if role.get(str(u['id'])) == 'scout']

    # emergency: a depot, capital or city of mine under heavy assault
    em = None
    for b in api.battles or []:
        if b.get('role') != 'defend':
            continue
        pv = b.get('prov')
        if pv in (api.depots or {}) or pv == api.capital or (P.get(pv) or {}).get('city'):
            th = (b.get('theirs') or {}).get('str', 0) or 0
            mids = set(b.get('mine') or [])
            ms = sum(u['str'] for u in land if u['id'] in mids)
            if th > 0.7 * ms:
                em = pv
                break
    if em is not None and m.get('ph') != 'go':
        mv = []
        for u in S:
            k = str(u['id'])
            if u['prov'] != em and dest.get(k) != em:
                mv.append(u)
                dest[k] = em
                dt[k] = t
        if mv:
            api.cmd("move %s P%d" % (_ids(mv), em))
            api.count('emergency')
        m['tg'] = None
        m['ph'] = None
        return

    tg = m.get('tg')
    goset = set(m.get('go') or [])
    if tg is not None:
        pt = P.get(tg) or {}
        if pt.get('owner') == 'me':
            api.count('captured')
            tg = None
        elif m.get('ph') != 'go' and t - m.get('ph_t', t) > 200:
            m['bad'][str(tg)] = t + 150
            tg = None
        elif not any(n in owns for n in pt.get('nbrs') or []):
            tg = None
        if tg is None:
            m['tg'] = None
            m['ph'] = None
            m['go'] = []
            goset = set()

    ready = [u for u in S if u['str'] >= 50 and u.get('state') not in ('routing', 'shaken')]
    fighters = [u for u in ready if u['type'] not in ('art', 'rkt', 'rec')]
    arts = [u for u in ready if u['type'] in ('art', 'rkt')]

    if tg is None and len(fighters) < 4:
        park = [u for u in S if not u.get('front') and not u.get('path') and not u.get('fighting')]
        if park:
            api.cmd("front " + _ids(park))
        return

    if tg is None:
        cx = sum(_xy(P, u['prov'])[0] for u in fighters) / len(fighters)
        cy = sum(_xy(P, u['prov'])[1] for u in fighters) / len(fighters)
        att = sum(u['str'] for u in fighters) + 0.5 * sum(u['str'] for u in arts)
        heavy = len(arts) / float(len(arts) + len(fighters))
        deps = api.enemy_depots or {}
        caps = set((api.enemy_capitals or {}).values())
        EN = api.enemy or {}
        cand = set()
        for i in ctx['wb']:
            for n in P[i].get('nbrs') or []:
                if (P.get(n) or {}).get('owner') == 'enemy':
                    cand.add(n)
        best = None
        bs = 0.0
        for n in cand:
            if m['bad'].get(str(n), -1) > t:
                continue
            pn = P.get(n) or {}
            stg = [q for q in pn.get('nbrs') or [] if q in owns]
            if not stg:
                continue
            f = (api.owner_name or {}).get(n)
            pk = (api.pacts or {}).get(f) if f else None
            if pk:
                continue
            dirs = min(3, len(stg), max(1, len(fighters) // 3))
            dfn = (EN.get(n) or {}).get('str', 0) or 0
            reinf = sum((EN.get(q) or {}).get('str', 0) or 0 for q in pn.get('nbrs') or [] if q != n)
            p = _ptake(api, att, dfn + 0.3 * reinf, n, 45, 70, heavy, dirs)
            val = (pn.get('y') or 1) + 2 + (10 if pn.get('city') else 0) \
                + (60 if n in deps else 0) + (30 if n in caps else 0)
            nx, ny = _xy(P, n)
            dd = math.hypot(nx - cx, ny - cy)
            sc = p * val / (1.0 + dd / 25.0)
            if p >= 0.35 and sc > bs:
                bs = sc
                best = n
        if best is None:
            park = [u for u in S if not u.get('front') and not u.get('path') and not u.get('fighting')]
            if park:
                api.cmd("front " + _ids(park))
            return
        tg = best
        m['tg'] = tg
        m['ph'] = 'gather'
        m['ph_t'] = t
        m['stg'] = {}
        m['prep_t'] = None
        m['go'] = []
        m['pfail'] = 0
        goset = set()
        api.count('new_target')
        _declare(api, m, tg)

    pn = P.get(tg) or {}
    stg = [q for q in pn.get('nbrs') or [] if q in owns]
    if not stg:
        m['tg'] = None
        return
    if fighters:
        cx = sum(_xy(P, u['prov'])[0] for u in fighters) / len(fighters)
        cy = sum(_xy(P, u['prov'])[1] for u in fighters) / len(fighters)
        stg.sort(key=lambda q: math.hypot(_xy(P, q)[0] - cx, _xy(P, q)[1] - cy))
    kk = max(1, min(3, len(stg), len(fighters) // 3))
    stg = stg[:kk]
    sm = m['stg']
    idx = 0
    for u in sorted(ready, key=lambda v: v['id']):
        k = str(u['id'])
        if sm.get(k) not in stg:
            sm[k] = stg[idx % kk]
        idx += 1
    if scouts:
        sm[str(scouts[0]['id'])] = stg[0]

    mv = {}
    prep = {}
    holdl = []
    at = []
    for u in ready + scouts[:1]:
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
                m['pfail'] = m.get('pfail', 0) + 1
                api.count('prep_refused')
        if m.get('prep_t') is None:
            m['prep_t'] = t
        if m.get('pfail', 0) > 25:
            m['bad'][str(tg)] = t + 100
            m['tg'] = None
            return

    EN = api.enemy or {}
    dfn = (EN.get(tg) or {}).get('str', 0) or 0
    af = [u for u in at if u['type'] not in ('art', 'rkt', 'rec') and u.get('plan') == tg
          and u['id'] not in goset]

    if m.get('ph') == 'gather' and m.get('prep_t') is not None:
        if len(af) >= 3 or (dfn <= 0 and len(af) >= 1):
            waited = t - m['prep_t']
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
            frac = (len(af) + len(aa)) / float(max(1, len(ready)))
            go = False
            if dfn <= 0 and waited >= 3:
                go = True
            elif p >= 0.8 and waited >= 12 and rdy >= 40:
                go = True
            elif p >= 0.6 and (bon >= 40 or waited >= 60) and frac >= 0.6 and rdy >= 45:
                go = True
            if go:
                api.cmd("move %s P%d" % (_ids(af), tg))
                m['ph'] = 'go'
                m['go'] = [u['id'] for u in af]
                m['go_t'] = t
                api.count('launch')
                return
            if waited > 160:
                m['bad'][str(tg)] = t + 150
                m['tg'] = None
                api.count('gave_up')
                return

    if m.get('ph') == 'go':
        gs = [u for u in land if u['id'] in goset]
        live = [u for u in gs if u['str'] >= 20]
        lstr = sum(u['str'] for u in live)
        el = t - m.get('go_t', t)
        if not live or (lstr < 0.6 * dfn and el > 6) or el > 96:
            back = [u for u in live if u.get('path') or u['prov'] == tg]
            if back:
                api.cmd("move %s P%d" % (_ids(back), stg[0]))
                for u in back:
                    dest[str(u['id'])] = stg[0]
                    dt[str(u['id'])] = t
            m['bad'][str(tg)] = t + 72
            m['tg'] = None
            m['ph'] = None
            m['go'] = []
            api.count('abort')
            return
        if af:
            api.cmd("move %s P%d" % (_ids(af), tg))
            m['go'] = list(goset) + [u['id'] for u in af]


def _recruit(api, m, ctx):
    P = api.provs
    t = api.t
    cr = list(api.can_raise or (api.costs or {}).keys())
    uc = api.unit_costs or {}
    land = ctx['land']
    cnt = {}
    for u in land:
        cnt[u['type']] = cnt.get(u['type'], 0) + 1
    role = m['role']
    stock = dict(api.stock or {})
    res = api.res
    mp = api.mp
    reserve = ctx['reserve']
    mpres = 10 + (0.6 * len(land) if ctx['contact'] else 0)
    restless = (api.people or {}).get('restless') or []
    ngar = sum(1 for r in role.values() if r == 'gar')
    nrec = cnt.get('rec', 0)
    cities = [c for c in (api.cities or []) if (P.get(c) or {}).get('supplied', True)]
    city = api.capital
    if ctx['contact'] and cities and ctx['wb']:
        cd = api.city_dist or {}
        ok = [c for c in cities if (cd.get(c) or 9) >= 2]
        if ok:
            wx = sum(_xy(P, i)[0] for i in ctx['wb']) / len(ctx['wb'])
            wy = sum(_xy(P, i)[1] for i in ctx['wb']) / len(ctx['wb'])
            city = min(ok, key=lambda c: math.hypot(_xy(P, c)[0] - wx, _xy(P, c)[1] - wy))
    war = ctx['contact'] or t >= 720
    w = {}
    if war:
        w = {'inf': 4.0, 'art': 2.0, 'grn': 1.5, 'mtn': 1.0, 'eng': 0.3}
        rough = [i for i in ctx['own'] if (P[i].get('terrain') in ('hill', 'mountain'))]
        if ctx['own'] and len(rough) > 0.35 * len(ctx['own']):
            w['mtn'] = 3.0
            w['inf'] = 2.0
        armour = False
        for e in (api.enemy or {}).values():
            s = str(e.get('types'))
            if 'arm' in s or 'hvt' in s or 'mec' in s:
                armour = True
                break
        if armour:
            w['atg'] = 1.5
    else:
        w = {'inf': 1.0}
        if t >= 360:
            w['art'] = 0.3
    n = 0
    tot = float(sum(cnt.get(k, 0) for k in w) or 1)
    while n < 6:
        ty = None
        if nrec < 2 and 'rec' in cr and t < 2000:
            ty = 'rec'
        elif ngar < min(len(restless), 12) and 'mil' in cr:
            ty = 'mil'
        else:
            sw = sum(v for k, v in w.items() if k in cr) or 1.0
            bd = -9.0
            for k, v in w.items():
                if k not in cr or k not in uc:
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
        c = uc[ty]
        if res - (c.get('res') or 0) < reserve or mp - (c.get('mp') or 0) < mpres:
            break
        r = api.cmd("recruit %s 1 P%d" % (ty, city))
        if not _ok(r) and city != api.capital:
            city = api.capital
            r = api.cmd("recruit %s 1 P%d" % (ty, city))
        if not _ok(r):
            break
        n += 1
        res -= c.get('res') or 0
        mp -= c.get('mp') or 0
        for g in ('steel', 'oil', 'rare'):
            stock[g] = stock.get(g, 0) - (c.get(g) or 0)
        cnt[ty] = cnt.get(ty, 0) + 1
        tot += 1
        if ty == 'rec':
            nrec += 1
        if ty == 'mil':
            ngar += 1


def _economy(api, m, ctx):
    P = api.provs
    t = api.t
    if t > 6500:
        return
    E = api.economy or {}
    works = E.get('works') or []
    cap = 2 + min(4, t // 600)
    if len(works) >= cap:
        return
    res = api.res
    reserve = ctx['reserve'] + 40
    busy = set(w[1] for w in works)
    nw = len(works)
    listed = set()
    for r in E.get('provs') or []:
        pid = r.get('prov')
        listed.add(pid)
        if nw >= cap:
            break
        if pid in busy:
            continue
        pp = P.get(pid) or {}
        if pp.get('owner') != 'me' or not pp.get('supplied', True):
            continue
        if ctx['ed'].get(pid, 9) <= 1:
            continue
        room = r.get('room') or 0
        if r.get('can_dev') and r.get('dev', 0) + 1 <= room:
            c = r.get('dev_cost') or {}
            if res - (c.get('res') or 0) < reserve:
                continue
            if _ok(api.cmd("develop P%d" % pid)):
                nw += 1
                res -= c.get('res') or 0
        elif r.get('can_infra') and r.get('dev', 0) + 1 > room and (r.get('infra') or 0) < 3:
            c = r.get('infra_cost') or {}
            if res - (c.get('res') or 0) < reserve:
                continue
            if _ok(api.cmd("build P%d" % pid)):
                nw += 1
                res -= c.get('res') or 0
    if nw < cap and res > reserve + 80:
        cands = [i for i in ctx['own'] if i not in listed and i not in busy
                 and P[i].get('supplied', True) and ctx['ed'].get(i, 9) >= 2]
        cands.sort(key=lambda i: -(P[i].get('y') or 0))
        for i in cands[:2]:
            if _ok(api.cmd("develop P%d" % i)):
                break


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


def _depots(api, m, ctx):
    P = api.provs
    D = api.depots or {}
    if not D or len(D) >= 4 or api.res < ctx['reserve'] + 200:
        return
    if any((d.get('opens_in') or 0) > 0 for d in D.values()):
        return
    F = ctx['wb'] or list(api.border or {})
    if not F:
        return
    over = any((d.get('load') or 0) > (d.get('capacity') or 1e9) for d in D.values())
    far = [f for f in F if min(_dist(P, f, d) for d in D) > 30]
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
    if min(_dist(P, best, d) for d in D) < 15:
        return
    if _ok(api.cmd("depot P%d" % best)):
        api.count('depot_opened')


def _refit(api, m, ctx):
    if api.res < ctx['reserve'] + 200:
        return
    goset = set(m.get('go') or [])
    rc = api.refit_cost or {}
    old = [u for u in ctx['land'] if u.get('old') and u.get('can_refit') and u['id'] not in goset
           and not u.get('fighting') and (u.get('plan') in (None, -1))]
    budget = api.res - ctx['reserve'] - 150
    pick = []
    for u in old:
        c = (rc.get(u['type']) or {}).get('res') or 10
        if c > budget:
            break
        budget -= c
        pick.append(u)
        if len(pick) >= 12:
            break
    if pick:
        api.cmd("refit " + _ids(pick))


def _misc(api, m, ctx):
    t = api.t
    role = m['role']
    own_n = len(ctx['own'])
    m['peak'] = max(m.get('peak', 0), own_n)
    conv = 0
    for u in ctx['land']:
        k = str(u['id'])
        r = role.get(k)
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
        elif r == 'expand' and ctx['contact'] and ctx['nfront'] < ctx['need'] and conv < 6:
            role[k] = 'front'
            ctx['nfront'] += 1
            conv += 1
            api.cmd("front %d" % u['id'])
    if ctx['contact'] and ctx['nfront'] > 1.6 * ctx['need'] + 2:
        fr = [u for u in ctx['land'] if role.get(str(u['id'])) == 'front' and u['str'] > 80
              and not u.get('fighting')]
        fr.sort(key=lambda u: -u['str'])
        for u in fr[:5]:
            role[str(u['id'])] = 'strike'
    if t > 500 and own_n < 0.6 * m['peak'] and not m.get('called') \
            and (api.calls_left or 0) > 0:
        if api.call_home("Land fell from %d to %d provinces at t%d; strike/front balance may need rework."
                         % (m['peak'], own_n, t)):
            m['called'] = True


def tick(api):
    m = api.mem
    if 'role' not in m:
        m['role'] = {}
        m['dest'] = {}
        m['dt'] = {}
        m['stg'] = {}
        m['bad'] = {}
        m['tg'] = None
        m['ph'] = None
        m['go'] = []
        m['peak'] = 0
    t = api.t
    try:
        ctx = _ctx(api, m)
    except Exception:
        api.count('err_ctx')
        return
    plan = ((_assign, 1, 0), (_strike, 2, 0), (_recruit, 4, 1), (_economy, 24, 2),
            (_research, 12, 3), (_depots, 48, 5), (_refit, 48, 7), (_misc, 24, 9))
    for fn, every, off in plan:
        if t % every == off % every:
            try:
                fn(api, m, ctx)
            except Exception:
                api.count('err_' + fn.__name__)
