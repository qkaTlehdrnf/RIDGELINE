"""Run: python tests/test_core.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ridgeline import data as D
D.NEWS = False        # v36 is tested on its own (test_v36_news_by_rider); the older tests give orders that take effect at once
D.STRIFE = D.EPID = D.FAMINE = D.GENERALS = False      # v37 is tested on its own (test_v37_*); the older tests count people and land without random scourges
from ridgeline.engine import Game, small_game
from ridgeline.iface import Session, PolicyApi
from ridgeline.match import run_match
from ridgeline.mapgen import gen_map
from ridgeline import render


def test_random_asymmetric_start():
    gm = lambda s: gen_map(s, 126, 78, 22, 14, players=2)
    a, b = gm(1), gm(2)
    assert a.cell != b.cell and a.capitals != b.capitals, "different seeds give different maps"
    assert gm(1).cell == a.cell and gm(1).start_units == a.start_units, "same seed reproduces"
    diff = sum(1 for s in range(12) for m in [gm(s)] if len(m.start_provs[0]) != len(m.start_provs[1])
               or len(m.start_units[0]) != len(m.start_units[1]))
    assert diff >= 8, "starts should usually be unequal (%d/12)" % diff


def test_territory_income_and_supply():
    g = small_game(3); p = g.players[0]
    for u in list(g.units.values()): g._die(u, None)
    own = [i for i in range(g.n) if g.owner[i] == 0]
    g.step(); base = p.income
    assert abs(base - sum(g.prod[i] for i in own)) < 1e-6 and base > 0, "income = yield of supplied provinces"
    # walk a unit into a neutral neighbour: income rises
    cap = p.capital; tgt = next(b for i in own for b in g.provs[i].nbrs if g.owner[b] == -1)
    src = next(i for i in own if tgt in g.provs[i].nbrs)
    u = g.spawn(0, "inf", src); g.order_move(0, [u.id], tgt)
    for _ in range(80): g.step()
    assert g.owner[tgt] == 0 and p.income > base - 1e-6 and abs(p.income - sum(g.prod[i] for i in p.supplied)) < 1e-6
    # cut it off: give every province between it and the capital to nobody
    for i in own:
        if i != cap: g.owner[i] = -1
    g._own_dirty = True; g.step(); g.step()
    if cap not in g.provs[tgt].nbrs:
        assert tgt not in p.supplied and abs(p.income - g.prod[cap]) < 1e-6, "cut-off provinces pay nothing"
        s0 = u.str
        for _ in range(10): g.step()
        if not any(b in p.supplied for b in g.provs[u.prov].nbrs): assert u.str < s0, "out-of-supply attrition"


def test_battle_and_capture():
    g = small_game(3)
    for u in list(g.units.values()): g._die(u, None)
    a = g.players[0].capital; b = g.provs[a].nbrs[0]; g.owner[b] = 1; g._own_dirty = True
    d = g.spawn(1, "inf", b); att = [g.spawn(0, "inf", a) for _ in range(3)]
    assert g.order_move(0, [u.id for u in att], b) is None
    for _ in range(400): g.step()
    assert g.owner[b] == 0 and all(u.prov == b for u in att if u.id in g.units), "attackers advance after winning"


def test_forts_and_manpower():
    g = small_game(3); p = g.players[0]
    for u in list(g.units.values()): g._die(u, None)
    a = p.capital; b = next(x for x in g.provs[a].nbrs); g.owner[b] = 1; g._own_dirty = True
    d = [g.spawn(1, "inf", b) for _ in range(2)]; eng = g.spawn(1, "eng", b)
    assert g.order_fortify(1, [u.id for u in d] + [eng.id]) is None
    mc = D.MOR_CUT; D.MOR_CUT = 0.4                      # these diggers stand cut off from their depots: under v34 they would lay down their arms before the works are done
    for _ in range(200): g.step()
    D.MOR_CUT = mc
    assert g.fort_level(b) >= 2, "engineers and infantry dig in over time (level %d)" % g.fort_level(b)
    # the same attack hurts a fortified defender less
    def loss(fort):
        h = small_game(3)
        for u in list(h.units.values()): h._die(u, None)
        h.owner[b] = 1; h.fort[b] = fort; dd = h.spawn(1, "inf", b); at = [h.spawn(0, "inf", a) for _ in range(3)]
        h.order_move(0, [u.id for u in at], b)
        for _ in range(30): h.step()
        return 100 - dd.str
    assert loss(3.0) < loss(0.0) * 0.7, (loss(3.0), loss(0.0))
    # manpower: recruiting needs it, and it is spent
    p.res = 1000; p.mp = 5
    assert "manpower" in g.order_recruit(0, "inf")
    p.mp = 100; assert g.order_recruit(0, "inf") is None and p.mp == 100 - p.stats["inf"]["mp"]


def test_fog_and_estimates():
    g = small_game(5); s = Session(g, 0); p = g.players[0]
    ecap = g.players[1].capital
    assert ecap not in p.visible and not p.known_caps, "enemy capital starts unknown"
    assert "enemy capital not found" in s.act("move all enemy")
    far = [i for i in range(g.n) if g.owner[i] == 1]
    assert all(g.estimate(0, i) is None for i in far if i not in p.visible)


def test_delta_commands_policy():
    g = small_game(1); s = Session(g, 0)
    full = s.obs("full"); assert full.startswith("t0 res")
    r = s.act("recruit inf\nbogus 1\nmove all P999\nhold all")
    assert "ok 2" in r and "E2 bogus" in r and "E3 move" in r, r
    g.step(); d = s.obs(); assert d.count("\n") <= 2, d
    assert "installed" in s.set_policy("p", "def tick(api):\n    api.mem['n'] = api.mem.get('n', 0) + 1\n", 1)
    assert "error" in s.set_policy("bad", "import os\ndef tick(api): pass")
    for _ in range(5): s.pre_tick(); g.step()
    assert s.policies["p"]["mem"]["n"] == 5


def test_render_protocol_and_determinism():
    g = small_game(2); sc = render.scene(g); fr = render.frame(g)
    assert len(sc["cells"]) == sc["gw"] * sc["gh"] and len(fr["owner"]) == len(sc["provs"]) == len(fr["fort"]) and len(fr["units"][0]) == 19 and len(fr["stock"]) == len(fr["owner"])
    terr = [p["terrain"] for p in sc["provs"]]
    assert len(terr) >= 280 and terr.count("water") >= 20 and terr.count("mountain") >= 10, "big map with sea and mountains"
    D2 = dict(factions=('aurum', 'sable'), size='small')
    a = run_match(seed=2, max_ticks=600, **D2); b = run_match(seed=2, max_ticks=600, **D2)
    a.pop('policy_ms'); b.pop('policy_ms')          # wall-clock timing, not game state
    assert a == b, (a, b)


def test_preparation_frontage_and_battle_log():
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
    from scenario import run
    kw = dict(att={"inf": 9, "art": 3, "arm": 3}, dfd={"inf": 5}, fort=2, terrain="plain")
    worn = run(rdy=30, prep=0, **kw); log = []; planned = run(rdy=100, prep=48, log=log, **kw)
    assert planned[0] and planned[2] < worn[2] / 2, ("a rested, planned 3:1 attack takes the trench far more cheaply", worn, planned)
    assert not run(att={"inf": 10}, dfd={"inf": 5}, fort=2, terrain="hill", rdy=30)[0], "a worn 2:1 rush at a hill trench fails"
    # frontage: doubling the infantry on one direction adds little; a second direction adds a lot
    one = run(att={"inf": 12}, dfd={"inf": 6}, fort=1, terrain="hill", hours=150)
    two = run(att={"inf": 12}, dfd={"inf": 6}, fort=1, terrain="hill", hours=150, dirs=2)
    assert two[3] < one[3] or (two[0] and two[1] < one[1]), (one, two)
    ep = log[-1]
    assert ep["won"] == 1 and ep["att_bonus"] >= 40 and ep["att_rdy"] >= 90 and ep["fort"] == 2 and ep["att_types"]["art"] == 3, ep


def test_three_factions_big_map_four_heights():
    g = Game(seed=4); m = g.map
    land = [p for p in g.provs if p.terrain != "water"]
    assert len(g.players) == 3 and len(set(m.capitals)) == 3 and len(g.provs) == 88 * 56 and len(land) > 3000
    assert sorted(set(p.elev for p in land)) == [0, 1, 2, 3], "four height levels"
    assert all(p.elev == 3 for p in land if p.terrain == "mountain") and any(p.elev == 1 for p in land if p.terrain == "plain")
    lo = next(p for p in land if p.elev == 0 and any(g.provs[b].elev == 3 for b in p.nbrs)); hi = next(b for b in lo.nbrs if g.provs[b].elev == 3)
    u = g.spawn(0, "inf", lo.id); up = g._atk(u, lo.id, hi); u2 = g.spawn(0, "inf", hi); down = g._atk(u2, hi, lo.id)
    assert down > up * 1.5, "three levels of height difference matter a lot"
    s = Session(g, 0); b = s.brief()
    assert "P1 (sable)" in b and "P2 (cinder)" in b and len(b) < 60000, len(b)
    assert g.sight_from(hi, 1 + 3) > g.sight_from(hi, 1), "height adds sight"
    # capitulation: when a capital falls the faction is out and its land passes to the captor
    cap = g.players[2].capital
    for x in list(g.pos[cap]): g._die(x, None)
    g.owner[cap] = 0; g._own_dirty = True; g._check_end()
    assert not g.players[2].alive and g.owner.count(2) == 0 and not any(x.owner == 2 for x in g.units.values()) and not g.over
    api = PolicyApi(s, {}); assert api.players == 3 and all(v["who"] != 2 for v in api.provs.values())


def test_commander_trials_strategies_without_touching_the_war():
    from ridgeline import wargame
    g = small_game(3); ss = [Session(g, 0), Session(g, 1)]
    basic = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "policies", "basic.py")).read()
    for s in ss: s.set_policy("main", basic)
    for _ in range(500):
        for s in ss: s.pre_tick()
        g.step()
    s = ss[0]; before = (g.tick, list(g.owner), sorted((u.id, u.prov, round(u.str, 3)) for u in g.units.values()), g.rng.getstate())
    b, _ = wargame.belief_game(s)
    hidden = [u for u in g.units.values() if u.owner == 1 and u.prov not in s.p.visible]
    assert hidden and not any(b.pos[u.prov] for u in hidden), "the forecast holds no enemy unit the commander cannot see"
    assert sum(1 for u in b.units.values() if u.owner == 0) == sum(1 for u in g.units.values() if u.owner == 0)
    assert "stored" in s.set_candidate("turtle", "def tick(api):\n    api.cmd('fortify all')\n")
    r = s.act("trial 48 current turtle evolved nosuch")
    assert r.count("provinces") == 3 and "nosuch: unknown" in r and "turtle: provinces +" in r, r
    assert before == (g.tick, list(g.owner), sorted((u.id, u.prov, round(u.str, 3)) for u in g.units.values()), g.rng.getstate()), "the real war is untouched"
    assert "adopted turtle" in s.act("adopt turtle") and s.sources["main"][0].startswith("def tick")


def test_units_move_freely_and_key_point_decides_ownership():
    import ridgeline.data as D
    g = small_game(3)
    for u in list(g.units.values()): g._die(u, None)
    a = g.players[0].capital; b = next(n for n in g.provs[a].nbrs if g.provs[n].terrain != "water")
    for i in range(g.n): g.owner[i] = -1
    g.owner[a] = 0; g.owner[b] = 1; g._own_dirty = True; g.players[1].capital = b; g.players[1].mp = g.players[0].mp = 1e6
    A = g.provs[a]; Bp = g.provs[b]
    us = [g.spawn(0, "inf", a) for _ in range(12)]
    assert len(set((round(u.x, 2), round(u.y, 2)) for u in us)) == 12, "a group takes up room: no two units on one spot"
    scout = us[0]; g.order_move(0, [scout.id], b); seen = set()
    for _ in range(60):
        g.step(); seen.add((round(scout.x, 1), round(scout.y, 1)))
        if scout.prov == b and g.owner[b] == 1:
            d = ((scout.x - Bp.cx) ** 2 + (scout.y - Bp.cy) ** 2) ** 0.5
            assert d > D.CAP_R, "being inside the province is not enough"
        if g.owner[b] == 0: break
    assert len(seen) > 8 and g.owner[b] == 0 and ((scout.x - Bp.cx) ** 2 + (scout.y - Bp.cy) ** 2) ** 0.5 <= D.CAP_R, "taken at the key point"
    # artillery outranges infantry: it hurts a defender on the next key point without being hit back
    g.owner[b] = 1; g._own_dirty = True; g.order_move(0, [scout.id], a)
    for _ in range(40): g.step()
    for u in us: g._die(u, None)
    d = g.spawn(1, "inf", b); art = g.spawn(0, "art", a); art.x = Bp.cx + (A.cx - Bp.cx) * 0.9 * D.RANGE["art"] / max(D.RANGE["art"], ((A.cx - Bp.cx) ** 2 + (A.cy - Bp.cy) ** 2) ** 0.5)
    art.y = Bp.cy + (A.cy - Bp.cy) * 0.9 * D.RANGE["art"] / max(D.RANGE["art"], ((A.cx - Bp.cx) ** 2 + (A.cy - Bp.cy) ** 2) ** 0.5); art.ox = art.x - A.cx; art.oy = art.y - A.cy
    s0 = d.str; g._combat()
    assert d.str == s0 and not art.fighting, "a front where nobody advances or prepares stays quiet"
    g.order_prepare(0, [art.id], b); g._combat()
    assert d.str < s0 and art.str == 100 and art.fighting == 2 and d.fighting == 2, (d.str, art.str)



def test_fog_is_per_faction_and_scouts_explore_but_cannot_capture():
    import re
    from ridgeline.wargame import belief_game
    g = Game(seed=5, gmap=gen_map(5, 252, 156, 44, 28, 3)); ss = [Session(g, i) for i in range(3)]
    land = sum(1 for pr in g.provs if pr.terrain != "water")
    for s in ss: s.brief()
    def audit():
        for s in ss:
            p = s.p; ex = p.explored; api = PolicyApi(s, {})
            assert p.visible <= ex and set(api.provs) <= ex
            assert all(i in p.visible for i in api.enemy)
            for e in g.players:                                     # another side's capital is known only once seen
                if e.id != s.pid and e.capital not in ex: assert e.id not in p.known_caps
            txt = s.brief() + "\n" + s.obs("full") + "\n" + s.query("enemy") + "\n" + s.query("front") + "\n" + s.query("near P%d 6" % p.capital)
            ids = set(int(x) for x in re.findall(r"\bP(\d+)", txt)) - {0, 1, 2}        # P0..P2 also name the players
            ok = set(ex)
            for i in ex: ok.update(g.provs[i].nbrs)                 # neighbours of known land are named, nothing more
            assert ids <= ok, sorted(ids - ok)[:5]
            for i in range(g.n):                                    # hidden enemy units appear nowhere
                if i not in p.visible and any(u.owner != s.pid for u in g.pos[i]):
                    assert g.estimate(s.pid, i) is None
            far = next(i for i in range(g.n) if i not in ok and g.provs[i].terrain != "water")
            assert "unexplored" in s.act("move all P%d" % far) and "unexplored" in s.query("prov %d" % far)
            assert api.path(p.capital, far) is None
            bg, _ = belief_game(s)                                  # the staff wargame holds no hidden enemy either
            assert all(u.owner == s.pid or u.prov in p.visible for u in bg.units.values())
    audit()
    assert all(len(s.p.explored) < land // 3 for s in ss)          # at the start each side knows only its own corner
    a = ss[0]; cap = a.p.capital
    assert "ok" in a.act("recruit rec 2"); n0 = len(a.p.explored)
    for _ in range(40): [s.pre_tick() for s in ss]; g.step()
    recs = [u for u in g.units.values() if u.owner == 0 and u.type == "rec"]; assert len(recs) >= 2
    assert recs[0].st["spd"] > max(v["spd"] for k, v in a.p.stats.items() if k != "rec" and not v["dom"])       # the fastest unit on the ground
    out = a.act("expand rec"); assert "explore" in out and recs[0].id in a.explore and recs[0].id not in a.expand
    own0 = g.owner.count(0); crossed = set()
    for _ in range(120):
        [s.pre_tick() for s in ss]; g.step()
        for u in recs:
            if u.id in g.units and g.owner[u.prov] != 0: crossed.add(u.prov)
    assert len(a.p.explored) > n0 + 40, (n0, len(a.p.explored))    # they opened up the map ...
    assert crossed and all(g.owner[i] != 0 for i in crossed) and g.owner.count(0) == own0      # ... without taking any of it
    audit()
    tgt = max((i for i in a.p.explored if g.owner[i] == -1 and g.provs[i].terrain != "water" and i in crossed), key=lambda i: g.provs[i].y)
    assert "ok" in a.act("expand inf P%d" % tgt)                   # the commander picks the land: infantry takes it
    for _ in range(200):
        [s.pre_tick() for s in ss]; g.step()
        if g.owner[tgt] == 0: break
    assert g.owner[tgt] == 0
    audit()


def test_unit_state_experience_morale_suppression_formations():
    from ridgeline import data as D
    g = small_game(seed=3, max_ticks=10 ** 6)
    for u in list(g.units.values()): g._die(u, None)
    a = g.players[0].capital; b = next(x for x in g.provs[a].nbrs if g.provs[x].terrain == "plain" or True)
    for i in range(g.n): g.owner[i] = -1
    rear = next(x for x in g.provs[b].nbrs if x != a and x not in g.provs[a].nbrs)
    g.owner[a] = 0; g.owner[b] = 1; g.owner[rear] = 1; g._own_dirty = True; g.players[1].capital = rear; g.players[0].mp = g.players[1].mp = 1e6; g._supply()
    green = g.spawn(0, "inf", a); vet = g.spawn(0, "inf", a); vet.xp = 85.0
    assert g._atk(vet, a, b) > g._atk(green, a, b) * 1.25                         # experience tells
    shaky = g.spawn(0, "inf", a); shaky.mor = 20.0
    assert g._atk(shaky, a, b) < g._atk(green, a, b)                              # so does morale
    assert g.state(shaky) == "shaken" and g.state(green) == "ready"
    # replacements dilute experience
    vet.str = 40.0
    for _ in range(120): g.step()
    assert vet.str > 60 and vet.xp < 70, (vet.str, vet.xp)
    assert green.xp > 10                                                          # drill at home, slowly
    # a fight: experience grows, morale falls with losses, fire suppresses, a unit whose morale goes runs with men left
    s = Session(g, 0); ids = [g.spawn(0, "inf", a).id for _ in range(8)]
    assert s.act("group storm %s" % ",".join(map(str, ids))).startswith("ok")
    dfd = [g.spawn(1, "inf", b) for _ in range(3)]; coward = g.spawn(1, "inf", b); coward.mor = 16.0
    x0 = [g.units[i].xp for i in ids]; m0 = [d.mor for d in dfd]
    g.order_move(0, ids, b); seen_sup = False; ran = False
    for _ in range(60):
        g.step(); seen_sup = seen_sup or any(d.sup > 5 for d in dfd if d.id in g.units)
        ran = ran or (coward.id in g.units and coward.rout and coward.str > D.RETREAT_AT)
        if g.owner[b] == 0: break
    live = [g.units[i] for i in ids if i in g.units]
    assert live and all(u.hours > 0 for u in live) and sum(u.xp for u in live) / len(live) > sum(x0) / len(x0)
    assert seen_sup, 'no suppression seen'
    assert ran, 'the shaky unit never broke'
    assert any(d.id not in g.units or d.mor < m for d, m in zip(dfd, m0))
    # the formation that fought together has formation experience; newcomers dilute it
    fx = g.players[0].fxp.get("storm", 0); assert fx > 0, g.players[0].fxp
    more = [g.spawn(0, "inf", a).id for _ in range(len(live))]
    s.act("group storm + %s" % ",".join(map(str, more)))
    assert abs(g.players[0].fxp["storm"] - fx / 2) < fx * 0.15
    assert PolicyApi(s, {}).formations["storm"] > 0 and all(k in PolicyApi(s, {}).units[0] for k in ("xp", "mor", "sup", "state"))
    # cut off and broken: surrender
    lone = g.spawn(1, "inf", b) if g.owner[b] == 1 else None


def test_world_map_thirty_factions_and_indexes():
    from ridgeline.worldgen import gen_world
    from ridgeline import data as D
    m = gen_world(2, scale=0.5); land = [p for p in m.provs if p.terrain != "water"]
    assert len(m.capitals) == len(set(m.capitals)) == len(D.WORLD) == 31
    assert sum(1 for p in land if p.biome == "desert") > 20 and sum(1 for p in land if p.biome == "tundra") > 20
    assert sum(1 for p in land if p.terrain == "mountain") > 20 and any(p.sea for p in land)
    seen = {land[0].id}; q = [land[0].id]
    for x in q:
        for y in m.provs[x].nbrs:
            if y not in seen: seen.add(y); q.append(y)
    assert len(seen) == len(land)                                   # every land mass can be reached (sea links)
    assert all(len(x) >= 2 for x in m.start_provs) and all(m.provs[c].city for c in m.capitals)
    g = Game("world", seed=2, gmap=m, max_ticks=400); n = len(g.players); assert n == 31
    ss = [Session(g, i) for i in range(n)]; basic = open(os.path.join(os.path.dirname(__file__), "..", "policies", "basic.py")).read()
    for s in ss: assert "installed" in s.set_policy("main", basic)
    assert "REAL WORLD" in ss[7].brief() and "EXPERIENCE" in ss[7].brief()
    n0 = len(g.units)
    for _ in range(120):
        for s in ss: s.pre_tick()
        g.step()
    assert all("main" in s.policies and not s.policies["main"]["err"] for s in ss), [s.policies.get("main", {}).get("err") for s in ss]
    # the indexes agree with the plain state
    assert sum(len(d) for d in g.punits) == len(g.units) == sum(len(l) for l in g.grid.values()) == sum(len(x) for x in g.pos)
    for pid in range(n):
        assert g.owned[pid] == set(i for i in range(g.n) if g.owner[i] == pid)
        assert g.players[pid].n_units == len(g.punits[pid]) and abs(g.players[pid].upkeep - sum(u.st["upkeep"] for u in g.punits[pid].values())) < 1e-6
    for u in g.units.values(): assert u.bk == (int(u.x / D.BUCKET), int(u.y / D.BUCKET)) and u in g.pos[u.prov]
    for p in g.players:                                             # incremental vision equals vision from scratch
        vis = set()
        for i in g.owned[p.id]: vis.add(i); vis.update(g.provs[i].nbrs)
        for u in g.punits[p.id].values(): vis.update(g.sight_from(u.prov, u.st["sight"] + g.provs[u.prov].elev))
        assert vis == p.visible, p.faction
    assert len(g.units) > n0 * 0.5 and len(g.battle_log) > 0 and sum(g.owner.count(i) for i in range(n)) > sum(len(x) for x in m.start_provs)


def test_resources_new_units_and_blind_upgrades():
    from ridgeline import data as D
    from ridgeline.wargame import belief_game
    g = small_game(seed=4, max_ticks=10 ** 6); s = Session(g, 0); p = g.players[0]
    assert len(D.UNITS) == 19 and sum(1 for pr in g.provs if pr.steel) > 5 and sum(1 for pr in g.provs if pr.oil) > 3
    # several resources: deposits pay only while supplied, and units need them
    g.step(); own = [i for i in p.supplied]
    assert abs(p.inc["steel"] - sum(g.provs[i].steel for i in own)) < 1e-9
    p.res = 1e5; p.mp = 1e5; p.bank.update(steel=0.0, oil=0.0, rare=0.0)
    assert "steel" in s.act("recruit hvt") and s.act("recruit inf").startswith("ok")
    p.bank.update(steel=500.0, oil=500.0, rare=50.0); st0 = p.bank["steel"]
    assert s.act("recruit hvt").startswith("ok") and p.bank["steel"] == st0 - p.stats["hvt"]["steel"]
    # armour: soft weapons do little to it, anti-tank guns a lot
    assert D.UNITS["atg"]["ap"] > 2 and D.UNITS["inf"]["ap"] < 1 and D.UNITS["hvt"]["hard"] == 1.0
    # upgrades: the faction sees lines, levels, costs; never the hidden depth or size
    api = PolicyApi(s, {}); assert len(api.tech) == 19 * 3 + len(D.TECH_GENERAL)
    seen = s.brief() + s.query("tech") + repr(api.tech) + repr(s.obs_json())
    assert "_depth" not in seen and "_size" not in seen and all(t["status"] == "open" and t["level"] == 0 for t in api.tech.values())
    assert all(set(t) == {"level", "status", "cost", "hours"} for t in api.tech.values())
    deep = next(l for l in g.tech_lines() if p._depth[l] >= 2 and l.endswith(".weapons")); dud = next(l for l in g.tech_lines() if p._depth[l] == 0)
    code = deep.split(".")[0]; a0 = p.stats[code]["atk"]; u = g.spawn(0, code, p.capital); r0 = p.res
    assert s.act("research %s" % deep).startswith("ok") and s.act("research %s" % dud).startswith("ok") and p.res < r0
    assert "busy" in s.act("research %s" % next(l for l in D.TECH_GENERAL if l != dud)) and "being researched" in s.act("research %s" % deep)
    for _ in range(D.TECH_HOURS + 1): g.step()
    assert p.tech.get(deep) == 1 and abs(p.stats[code]["atk"] / a0 - 1 - p._size[deep][0]) < 0.01 and u.st["atk"] == a0   # the unit in the field is still the old model
    api = PolicyApi(s, {}); mine = next(x for x in api.units if x["id"] == u.id)
    assert mine["old"] and mine["mark"] == 1 and api.marks[code] == 2 and api.old_units >= 1 and "old models" in s.obs("full")
    new = g.spawn(0, code, p.capital); assert new.st["atk"] == p.stats[code]["atk"] and new.st["mark"] == 2     # new recruits are the new model
    c = g.refit_cost(0, code); p.res = 0
    assert "need" in s.act("refit %d" % u.id) and u.st["atk"] == a0                                              # refit is not free
    p.res = 10000.0; [p.bank.__setitem__(k, 10000.0) for k in p.bank]; rd = u.rdy
    assert s.act("refit old:%s" % code).startswith("ok") and u.st is p.stats[code] and abs(10000.0 - p.res - c["res"] * sum(1 for x in g.punits[0].values() if x.type == code and x.id != new.id)) < 1e-6
    assert u.rdy <= rd and "already" in s.act("refit %d" % u.id)
    assert dud in p.dead and "dead end" in s.act("research %s" % dud) and g.tech_status(0, dud)[1] == "dead end"
    log = PolicyApi(s, {}).tech_log; assert [x["ok"] for x in sorted(log, key=lambda x: x["line"] != deep)] == [True, False]
    assert "BREAKTHROUGH" in s.obs("full") + s.query("tech") and "DEAD END" in s.query("tech")
    assert g.players[1].stats[code]["atk"] != p.stats[code]["atk"] or g.players[1].faction != p.faction      # nobody else gained from it
    assert g.players[0]._depth != g.players[1]._depth                                                       # every faction has its own table
    assert Game(("aurum", "sable"), seed=4, gmap=g.map).players[0]._depth == p._depth                       # ... fixed by the seed
    # a staff wargame cannot be used to peek: it rolls its own research dice and never touches the real stats
    bg, _ = belief_game(s); bp = bg.players[0]
    assert bp._depth != p._depth and bp.stats[code] is not p.stats[code] and bp.stats[code]["atk"] == p.stats[code]["atk"]
    for l in g.tech_lines():
        if bg.tech_status(0, l)[1] == "open" and len(bp.research) < D.TECH_SLOTS: bp.res = 1e6; bp.bank.update(steel=1e6, oil=1e6, rare=1e6); bg.order_research(0, l)
    assert all(tw.st["mark"] == g.units[i].st["mark"] and tw.st is not g.units[i].st for i, tw in bg.units.items() if tw.owner == 0) if "bg" in dir() else True
    a1 = {c: dict(v) for c, v in p.stats.items()}
    for _ in range(D.TECH_HOURS * 2 + 2): bg.step()
    assert a1 == p.stats and len(p.tech_log) == 2
    # the enemy's upgrades are not visible
    e = Session(g, 1); assert deep not in repr(PolicyApi(e, {}).tech_log) and all(t["level"] == 0 for t in PolicyApi(e, {}).tech.values())
    # general lines work too
    gen = next((l for l in D.TECH_GENERAL if p._depth[l] >= 1 and l in ("farming", "mining", "drilling", "refining", "conscription")), None)
    if gen:
        key = dict(farming="res", mining="steel", drilling="oil", refining="rare", conscription="mp")[gen]
        assert s.act("research %s" % gen).startswith("ok")
        for _ in range(D.TECH_HOURS + 1): g.step()
        assert p.mult[key] > 1.0

def test_refit_and_diplomacy_are_mechanics_only():
    from ridgeline import data as D
    from ridgeline.iface import PolicyApi
    g = Game(seed=11); a, b, c = (Session(g, i) for i in range(3)); pa, pb = g.players[0], g.players[1]
    na, nb = pa.faction, pb.faction
    assert "have not come across" in a.act("say %s hello" % nb)                 # strangers cannot be reached
    cb = pb.capital; pa.known_owner[cb] = 1                                      # a's scouts find b's land
    assert a.act("say %s peace for steel?" % nb).startswith("ok") and pb.mail[-1]["text"] == "peace for steel?"
    assert na in PolicyApi(b, {}).met and PolicyApi(b, {}).inbox[-1]["frm"] == na and PolicyApi(c, {}).inbox == []
    pa.res = 500.0; r0 = pb.res
    assert a.act("give %s 200 res" % nb).startswith("ok") and pa.res == 300.0 and pb.res == r0 + 200
    assert "need" in a.act("give %s 9999 res" % nb)
    # trade
    pa.bank["steel"] = 50.0; pb.bank["oil"] = 40.0; oa = pa.bank["oil"]; sb = pb.bank["steel"]
    assert "offer" in a.act("offer %s trade 30 steel for 20 oil" % nb)
    o = PolicyApi(b, {}).offers_in[0]; assert o["they_give"] == {"steel": 30} and o["you_give"] == {"oil": 20} and o["frm"] == na
    assert PolicyApi(c, {}).offers_in == [] and "no such offer" in c.act("accept %d" % o["id"])        # nobody else sees or takes it
    assert b.act("accept %d" % o["id"]).startswith("ok") and pa.bank["oil"] == oa + 20 and pb.bank["steel"] == sb + 30 and pa.bank["steel"] == 20
    # pact: no fire, no capture, no prepared attack; break gives notice
    a.act("offer %s pact" % nb); oid = PolicyApi(b, {}).offers_in[0]["id"]; assert b.act("accept %d" % oid).startswith("ok")
    assert nb in PolicyApi(a, {}).pacts and (0, 1) in g.peace and PolicyApi(c, {}).pacts == {}
    tgt = next(i for i in g.owned[1] if any(g.owner[n] == 1 for n in g.provs[i].nbrs) and not g.pos[i])
    u = g.spawn(0, "inf", tgt); u.x, u.y = g.provs[tgt].cx, g.provs[tgt].cy; d = g.spawn(1, "inf", tgt); s0 = (u.str, d.str)
    for _ in range(12): g.step()
    assert g.owner[tgt] == 1 and d.str == s0[1] and not u.fighting and not d.fighting and not g.enemy_at(tgt, 1)
    assert "pact" in a.act("prepare %d P%d" % (u.id, g.provs[tgt].nbrs[0])) or g.owner[g.provs[tgt].nbrs[0]] != 1
    t0 = g.tick; assert a.act("break %s" % nb).startswith("ok") and g.pacts[(0, 1)]["ends"] == t0 + D.PACT_NOTICE
    assert any(k == "pact" and "BROKE" in x for _, k, x in pb.events)
    mc = D.MOR_CUT; D.MOR_CUT = 0.4                      # the intruder waits out the notice cut off from supply: under v34 it would lay down its arms first
    for _ in range(D.PACT_NOTICE + 12): g.step()
    D.MOR_CUT = mc
    assert (0, 1) not in g.peace and (d.id not in g.units or d.str < s0[1] or g.owner[tgt] == 0)
    assert any(e["kind"] == "break" for e in g.dip_log)

def test_depots_are_the_factions_choice():
    from ridgeline import data as D
    from ridgeline.wargame import belief_game
    g = Game("world", seed=1); s = Session(g, 0); p = g.players[0]; g.step()
    cap = p.capital; assert list(p.depots) == [cap] and p.depots[cap] == 1.0, "everything in one place is only where a faction starts"
    assert "DEPOTS:" in s.brief() and "depot P" in s.brief()
    far = max(p.supplied, key=lambda i: (g.hops[0][i], i)); h0 = g.hops[0][far]; f0 = g.stock_flow(0, far); assert h0 >= 2
    p.res = 1000.0; p.bank["steel"] = 500.0; r0 = p.res
    assert s.act("depot P%d 1" % far).startswith("ok") and p.res == r0 - D.DEPOT_COST and far in p.depot_build
    for _ in range(D.DEPOT_HOURS + 2): g.step()
    assert far not in p.depot_build and g.hops[0][far] == 0 and g.stock_flow(0, far) > f0, "a second depot shortens the supply line"
    assert 0 < p.depots[far] < 0.1 and abs(sum(p.depots.values()) - 1) < 1e-6, "the treasury is carried there at a limited rate"
    for _ in range(40): g.step()
    assert abs(p.depots[far] - 0.5) < 0.01 and "P%d 50%%" % far in s.query("depots")
    api = PolicyApi(s, {}); assert api.depots[far]["share"] == 0.5 and api.depots[cap]["output"] <= 1.0 and api.depot_cost == D.DEPOT_COST
    b = belief_game(s)[0] if isinstance(belief_game(s), tuple) else belief_game(s); assert b.players[0].depots == p.depots
    # the capital falls: the faction lives on from its other depot, and the captor gets only what was kept in the capital
    p.res = 1000.0; p.bank["steel"] = 500.0; w = g.players[1]; w0 = w.res; ws = w.bank["steel"]
    for x in list(g.pos[cap]): g._die(x, None)
    g.owner[cap] = 1; g._own_dirty = True; g._check_end()
    assert p.alive and p.capital == far and list(p.depots) == [far] and abs(p.res - 500) < 6 and abs(w.res - w0 - 500) < 6 and abs(w.bank["steel"] - ws - 250) < 3
    assert "need at least one" in s.act("depot P%d 0" % far)
    for x in list(g.pos[far]): g._die(x, None)
    g.owner[far] = 1; g._own_dirty = True; g._check_end()
    assert not p.alive and g.owner.count(0) == 0, "a faction with no depot left is out"
    # one depot can only push so much: a wide empire on a single depot is served slower than the same land on two
    g = Game("world", seed=1); g.step(); p = g.players[0]; cap = p.capital; seen = {cap}; q = [cap]
    for a in q:
        for b_ in g.provs[a].nbrs:
            if b_ not in seen and g.provs[b_].terrain != "water" and len(seen) < 400: seen.add(b_); q.append(b_)
    for i in seen: g.owner[i] = 0
    g._own_dirty = True; g.sdirty[0] = True; g.step()
    assert g.throttle[0][cap] < 0.6 and g.load[0][cap] > D.HUB_LOAD_CITY
    t1 = g.throttle[0][cap]; p.res = 1e4; mid = q[-1]
    assert g.order_depot(0, mid) is None
    for _ in range(D.DEPOT_HOURS + 2): g.step()
    assert g.throttle[0][cap] > t1 * 1.2, "a second depot takes load off the first"
    # an open-ended pact is possible again: how long peace lasts is the factions' choice
    g.players[0].met.add(1); g.players[1].met.add(0)
    e, oid = g.order_offer(0, 1, "pact"); assert e is None and (g.offers[oid]["hours"] == 0) == (not g.ages)


def test_v9_cities_roads_and_access():
    g = small_game(5); p = g.players[0]; q = g.players[1]; cap = p.capital
    for u in list(g.units.values()): g._die(u, None)
    p.res = 5000; p.bank["coal"] = 500; p.bank["steel"] = 500; g.step()
    y0 = g.prod[cap]; d0 = g.dev[cap]
    assert d0 == D.DEV_START_CAPITAL and y0 > g.provs[cap].y, "a capital starts developed and yields more than bare land"
    assert g.order_develop(0, cap) is None and g.order_develop(0, cap) is not None, "one work of a kind per province at a time"
    for _ in range(D.DEV_HOURS + 24): g.step()
    assert g.dev[cap] >= d0 + 1 and g.prod[cap] > y0 and p.maint > 0, "development raises yield and costs upkeep"
    # choke: pile development on a province without roads and each level is worth less
    g.dev[cap] = 6.0; g._wealth(); choked = g.prod[cap]; g.infra[cap] = 3.0; g._wealth()
    assert g.prod[cap] > choked * 1.2 and g.room(cap) > 6.0, "roads make room for a big city"
    # roads shorten supply and movement, for anyone
    nb = next(b for b in g.provs[cap].nbrs if g.owner[b] == 0); u = g.spawn(0, "inf", cap); c0 = g.move_cost(u, nb); h0 = g.hops[0][nb]
    assert g.order_develop(0, nb, "infra") is None
    for _ in range(D.INFRA_HOURS + 2): g.step()
    assert g.infra[nb] == 1.0 and g.move_cost(u, nb) < c0 and g.hops[0][nb] < h0
    # a neighbour's market counts only once the two open their roads
    g.met(0); p.met.add(1); q.met.add(0)
    edge = next((a, b) for a in g.owned[0] for b in g.provs[a].nbrs if g.owner[b] == 1) if any(g.owner[b] == 1 for a in g.owned[0] for b in g.provs[a].nbrs) else None
    if edge is None:                                         # make the two touch
        a = next(i for i in g.owned[0] if i != cap); b = next(x for x in g.provs[a].nbrs if x != cap); g._set_owner(b, 1); edge = (a, b)
    a, b = edge; g.dev[b] = 4.0; m0 = g.market(a)
    e, oid = g.order_offer(0, 1, "access"); assert e is None and g.order_answer(1, oid, True) is None and (0, 1) in g.access
    assert g.market(a) > m0, "the partner's city is now part of this province's market"
    assert g.order_revoke(1, 0) is None and (0, 1) not in g.access and abs(g.market(a) - m0) < 1e-9
    # a city taken by force is damaged
    g.dev[b] = 4.0; g.infra[b] = 2.0
    for x in list(g.pos[b]): g._die(x, None)
    w = g.spawn(0, "inf", a); g.order_move(0, [w.id], b)
    for _ in range(200):
        g.step()
        if g.owner[b] == 0: break
    assert g.owner[b] == 0 and g.dev[b] < 4.0 * D.DEV_SACK + 0.2 and g.infra[b] <= 2.0 * D.INFRA_SACK + 1e-6


def test_v8_resources_relations_and_climate():
    from ridgeline import data as D
    g = Game("world", seed=1); g.step(); n = len(g.players); names = [p.faction for p in g.players]
    assert "haedong" in names and g.provs[g.players[names.index("haedong")].capital].name == "Hanseong"
    # strategic resources lie in fields: most factions start without some kinds, and the oil is where the oil is
    have = [{k for k in D.STRAT if any(getattr(g.provs[i], k) for i in g.owned[p.id])} for p in g.players]
    assert sum(1 for h in have if len(h) < 5) > n * 0.8 and "oil" in have[names.index("persia")] and "oil" not in have[names.index("yamato")]
    # an upgrade needs more kinds of resource the further it goes; the price is public, the result is not
    c1, c3 = g.tech_cost("arm.weapons", 1), g.tech_cost("arm.weapons", 3)
    assert set(c1) == {"res", "steel"} and set(c3) == {"res", "steel", "coal", "rare"}
    a, b = g.players[0], g.players[1]; a.bank = dict.fromkeys(D.STRAT, 0.0); a.res = 5000.0; a.bank["steel"] = 500.0
    assert g.order_research(0, "inf.weapons") is None and "need" in g.order_research(0, "inf.mobility") and "cannot raise" in g.order_research(0, "arm.weapons")
    sa, sb = Session(g, 0), Session(g, 1); a.met.add(1); b.met.add(0)
    assert "coal" in sa.brief() and "SEASONS AND CLIMATE" in sa.brief() and "_depth" not in sa.brief()
    # a standing delivery runs every day until someone cuts it off, and the neighbours hear who did
    b.bank["oil"] = 100.0; a.res = 1000.0
    assert sa.act("offer %s supply 20 res for 5 oil" % b.faction).startswith("ok"); oid = max(g.offers)
    assert sb.act("accept %d" % oid).startswith("ok") and oid in g.deals
    o0 = a.bank["oil"]
    for _ in range(48): g.step()
    assert a.bank["oil"] >= o0 + 9 and PolicyApi(sa, {}).deals[0]["they_give"] == {"oil": 5}
    g.players[2].met.add(1); assert sb.act("cancel %d" % oid).startswith("ok") and not g.deals
    assert any(k == "news" and "cut off" in x for _, k, x in g.players[2].events) and any(k == "deal" for _, k, x in a.events)
    # land can change hands by agreement (the price of peace, a sale): a truce follows; a depot province cannot be given
    mine = next(i for i in g.owned[0] if i not in a.depots)
    assert "depot" in sa.act("offer %s trade P%d for 10 res" % (b.faction, a.capital))
    assert sa.act("offer %s trade P%d for 10 res" % (b.faction, mine)).startswith("ok"); r0 = a.res
    assert sb.act("accept %d" % max(g.offers)).startswith("ok") and g.owner[mine] == 1 and a.res == r0 + 10 and g.pacts[(0, 1)].get("truce")
    # an alliance is a pact in which each side sees what the other sees
    assert sa.act("offer %s alliance" % b.faction).startswith("ok") and sb.act("accept %d" % max(g.offers)).startswith("ok")
    g.step(); far = next(i for i in g.owned[1] if i not in g.ownvis[0] and all(x not in g.owned[0] for x in g.provs[i].nbrs))
    for _ in range(25): g.step()
    assert (0, 1) in g.allies and far in a.visible and PolicyApi(sa, {}).pacts[b.faction]["kind"] == "alliance"
    pw = PolicyApi(sa, {}).powers; assert pw[b.faction]["relation"] == "alliance" and pw[b.faction]["land"] > 0 and pw[a.faction]["me"]
    # engines burn oil; without it they fight at reduced power
    from ridgeline import ages as A
    st = A.model(a, "arm", 1); st["mark"] = 1; a.stats["arm"] = st; a.marks["arm"] = [st]; g.spawn(0, "arm", a.capital)      # (the year 0 has no engines: hand it a tank)
    a.bank["oil"] = 0.0; a.inc["oil"] = 0.0
    for i in list(g.owned[0]):
        g.provs[i].oil = 0
    for _ in range(26): g.step()
    assert a.fuel > 0 and a.nofuel and "NO-FUEL" in sa.obs("full").split("\n")[0]
    # winter: the north freezes, moving there is slower, and an army far from home melts away unless it knows winter
    north = next(i for i, pr in enumerate(g.provs) if pr.terrain == "plain" and pr.lat > 50 and not pr.biome); south = next(i for i, pr in enumerate(g.provs) if pr.terrain == "plain" and -40 > pr.lat)
    u = g.spawn(0, "inf", north); c0 = g.move_cost(u, north)
    assert north not in g.cold and g.season_at(g.tick, 50) == 0
    g.tick = 24 * D.SEASON_DAYS * 3; g._seasons()
    assert north in g.cold and south not in g.cold and g.move_cost(u, north) == c0 * D.COLD_MOVE and g.season_at(g.tick, -30) == 1
    soft = next(p for p in g.players if not p.hardy and p.alive); hard = next(p for p in g.players if p.hardy)
    x = g.spawn(soft.id, "inf", north); y = g.spawn(hard.id, "inf", north); g.owner[north] = -1
    s0 = (x.str, y.str); g._unit_hour(x, 10); g._unit_hour(y, 10)
    assert s0[0] - x.str > (s0[1] - y.str) + 0.5 > 0.5, "frost hurts, and hurts strangers to winter more"
    jung = next(iter(g.jungle)); eu = next(p for p in g.players if not p.tropic); tr = next(p for p in g.players if p.tropic)
    x = g.spawn(eu.id, "inf", jung); y = g.spawn(tr.id, "inf", jung); g.owner[jung] = -1; s0 = (x.str, y.str); g._unit_hour(x, 10); g._unit_hour(y, 10)
    assert x.str < y.str, "fever"


def test_v13_roads_and_railways():
    from ridgeline.worldgen import gen_world
    from ridgeline import ages as A
    g = Game(factions=tuple(w[0] for w in D.WORLD), seed=1, gmap=gen_world(1, scale=1.0), max_ticks=600)
    p = g.players[26]; s = Session(g, 26); cap = p.capital
    prev = {cap: cap}; q = [cap]
    for x in q:
        for y in g.provs[x].nbrs:
            if y not in prev and y < g.sea0 and g.owner[y] == 26 and y not in g.provs[x].sea: prev[y] = x; q.append(y)
    far = q[-1]
    assert "discovery roads" in s.act("road P%d P%d" % (cap, far))
    A.finish(g, p, "roads"); p.res = 5000.0; p.bank["steel"] = 500.0
    h0 = g.hops[26][far]; assert "stretches started" in s.act("road P%d P%d" % (cap, far))
    for _ in range(100): g.step()
    assert sum(len(x) for x in g.lk) >= 2 and g.hops[26][far] < h0 and p.maint > 0
    assert "discovery railways" in s.act("rail P%d P%d" % (cap, far))
    A.finish(g, p, "railways"); assert s.act("rail P%d P%d" % (cap, far)).startswith("ok")
    for _ in range(140): g.step()
    assert any(l == 2 for x in g.lk for l in x.values())
    u = next(x for x in g.punits[26].values() if x.st["dom"] == 0); b = next(iter(g.lk[cap]))
    assert g.link_speed(u, cap, b) in (D.RAIL_MOVE, D.ROAD_MOVE) and "rail P" in s.query("roads")
    assert all((min(a, b_), max(a, b_)) in p.known_link for a in g.owned[26] for b_ in g.lk[a])
    other = g.players[0]; assert not other.known_link                      # fog: nobody else has seen them


def test_v11_ages_sea_air_and_budget():
    from ridgeline import data as D, ages as A
    g = Game("world", seed=1); names = [p.faction for p in g.players]; H = names.index("haedong"); Y = names.index("yamato"); a, b = g.players[H], g.players[Y]
    # the year 0: spearmen, levies, runners; everything else has to be discovered, in order
    assert set(a.stats) == {"inf", "mil", "rec"} and all(u.type in a.stats for u in g.punits[H].values()) and g.sea0 < g.n
    assert "not discovered" in g.order_recruit(H, "arm") and "locked" in g.order_research(H, "tanks") and a.fort_cap == 1
    sa = Session(g, H); br = sa.brief(); assert "AGES" in br and "THE TREE" in br and "CAPITAL" in br and "_q" not in br and "QUALITY" not in br
    a.res = 1e6; b.res = 1e6; a.mp = b.mp = 1e5
    for p in (a, b): p.bank = dict.fromkeys(D.STRAT, 1e5)
    assert sa.act("research galleys").startswith("ok")
    for _ in range(int(A.HOURS[0] / A.SPEED_MIN) + 25): g.step()             # (a small people next to a great one works slower)
    assert "galleys" in a.known and "shp" in a.stats and a.sail > 0
    # v16: an age rests on the one before; sailing stays locked until 60% of the ancient discoveries are known
    tv = PolicyApi(sa, {}).tree["sailing"]; assert tv["status"] == "locked" and tv["gate"] == A.gate(a, "sailing") > 0 and "more discoveries of the ancient age" in g.order_research(H, "sailing")
    for p in (a, b):
        for t in ("iron_working", "roads", "masonry", "irrigation"):
            if t not in p.known: A.finish(g, p, t)
    assert PolicyApi(sa, {}).tree["sailing"]["status"] == "open" and g.dev_top(H) == D.DEV_AGE[0]
    # the hidden quality of a model never shows before it exists
    api = PolicyApi(sa, {}); assert "art" not in api.stats and api.budget["net"] == round(a.income - a.upkeep - a.maint, 1) and api.sea and api.year >= 0
    def give(p, ts):
        for t in ts:
            give(p, [r for r in A.TREE[t][1] if r not in p.known])
            if t not in p.known: A.finish(g, p, t)
    give(a, ["dreadnoughts", "bombers", "ballistic_missiles"]); give(b, ["dreadnoughts"]); g._sea_update()
    assert sa.act("recruit shp 4").startswith("ok") and Session(g, Y).act("recruit shp 2").startswith("ok")
    for _ in range(100): g.step()
    mine = [u for u in g.punits[H].values() if u.type == "shp"]; theirs = [u for u in g.punits[Y].values() if u.type == "shp"]
    assert len(mine) == 4 and len(theirs) == 2 and all(u.prov >= g.sea0 for u in mine + theirs)
    a.explored.update(range(g.n)); g.order_move(H, [u.id for u in mine], theirs[0].prov)
    for _ in range(60): g.step()
    assert len([u for u in g.punits[Y].values() if u.type == "shp"]) == 2          # not at war: fleets do not fire
    assert sa.act("declare yamato").startswith("ok") or g.war(H, Y)
    for _ in range(150): g.step()
    assert len([u for u in g.punits[Y].values() if u.type == "shp"]) < 2 and theirs[0].prov in g.blockade[Y] | set([theirs[0].prov])
    # troops go by sea; a missile needs the discovery and a target in sight
    inf = [u.id for u in g.punits[H].values() if u.type == "inf"][:10]; tgt = next(i for i in g.owned[Y] if g.provs[i].coast)
    assert g.order_move(H, inf, tgt) is None and any(x >= g.sea0 for x in g.units[inf[0]].path)
    a.visible.add(tgt); assert g.order_strike(H, tgt) is None and len(g.strikes) == 1


def test_v14_locals_join_and_prepared_landing():
    from ridgeline import data as D, ages as A
    g = Game("world", seed=1); names = [p.faction for p in g.players]; H = names.index("haedong"); a = g.players[H]
    free = [i for i in range(g.sea0) if g.owner[i] < 0 and g.provs[i].terrain != "water"]
    assert free and all(g.local[i] > 0 for i in free) and all(g.local[i] == 0 for i in g.owned[H])       # land nobody owns is held by its own people
    for _ in range(24 * 60): g.step()
    assert g.join and sum(1 for i in free if g.owner[i] >= 0) > 0                                         # ... and joins its neighbours by and by
    q = next(i for i in free if g.owner[i] >= 0); assert g.local[q] == 0.0 and q not in g.join
    # land cut off from every depot and left without a garrison goes over to whoever holds the land around it
    g2 = Game("world", seed=1); pa = g2.players[H]; g2._supply()
    far = next(i for i in sorted(g2.owned[H]) if i not in pa.depots and all(b >= g2.sea0 or g2.owner[b] == H for b in g2.provs[i].nbrs) and not g2.provs[i].coast)
    other = (H + 1) % len(g2.players)
    for b in g2.provs[far].nbrs:
        g2._set_owner(b, other)
    for u in list(g2.pos[far]): u.type = "rec"
    g2._supply(); assert far not in pa.supplied
    days = int(D.LOCAL_CUT * A.CAL_HOURS / A.CAL_YEARS / 24.0) + 2
    for _ in range(days): g2._locals_day()
    assert g2.owner[far] != H and far not in g2.cut
    # a landing prepared in a port goes over as one wave, keeps its bonus and is supplied on the beach
    A.finish(g, a, "galleys"); g._sea_update(); a.explored.update(range(g.n)); sa = Session(g, H); ov = PolicyApi(sa, {}).overseas
    tgt, port = next((i, q) for i in sorted(ov) if g.owner[i] >= 0 and not any(g.owner[b] == H for b in g.provs[i].nbrs)
                     for q in sorted(g.owned[H]) if set(g.provs[q].coast) & set(g.provs[i].coast))
    g.set_war(H, g.owner[tgt]); ids = [u.id for u in g.punits[H].values() if u.type == "inf"][:30]; g.order_move(H, ids, port)
    for _ in range(300): g.step()
    ids = [i for i in ids if i in g.units and g.units[i].prov == port]; assert len(ids) >= 10 and g.order_prepare(H, ids, tgt) is None
    for _ in range(30): g.step()
    assert g.units[ids[0]].plan_b >= 25 and g.order_move(H, ids, tgt) is None
    us = [g.units[i] for i in ids]; assert all(u.prov >= g.sea0 and u.plan_t == tgt and u.path == [u.prov, tgt] for u in us)
    for _ in range(150): g.step()
    us = [g.units[i] for i in ids if i in g.units]; assert len(us) >= len(ids) * 0.4 and sum(u.prov == tgt for u in us) >= len(us) * 0.9 and all(u.supplied for u in us if u.prov == tgt)       # (the coast it lands on is thickly peopled since v16: some fall)


def test_v15_people_policies_and_rule():
    from ridgeline import data as D, ages as A, society as SOC
    g = Game("world", seed=1); names = [p.faction for p in g.players]; H = names.index("haedong"); a = g.players[H]; s = Session(g, H)
    w0 = sum(g.pop); assert abs(w0 - D.POP_WORLD0) < 1.0 and all(g.integ[i] == 1.0 for i in g.owned[H])
    for _ in range(24 * 20): g.step()
    assert sum(g.pop) > w0 and a.pop > 0 and PolicyApi(s, {}).people["people"] == int(a.pop * 1000)                    # people grow where there is room
    assert "E" in s.act("policy family equality") and s.act("policy service mass").startswith("ok") and "E" in s.act("policy service light")      # needs a discovery / locked after a change
    m0 = SOC.mult(a, "mp")
    for _ in range(24 * 4): g.step()
    assert SOC.mult(a, "mp") > m0 and a.policy["service"] == "mass"                                                  # a choice works in gradually
    other = (H + 1) % len(g.players); q = next(i for i in sorted(g.owned[other]) if i < g.sea0 and i != g.players[other].capital)
    g._set_owner(q, H); assert g.integ[q] == D.INTEG_TAKEN                                                           # taken land is not yet yours
    g._set_owner(q, other); assert g.integ[q] == D.INTEG_BACK
    q = next(i for i in sorted(g.owned[H]) if i != a.capital and i not in a.depots); g.integ[q] = 0.0; g.unrest[q] = 0.999
    for u in list(g.pos[q]): u.type = "rec"
    SOC.day(g); assert g.owner[q] == -1 and g.local[q] > 0                                                           # unheld, unintegrated land rises
    g._wealth(); q2 = next(i for i in sorted(g.owned[H]) if g.provs[i].y > 0 and i != a.capital); y0 = g.prod[q2]
    D.ADMIN = tuple(1 for _ in D.ADMIN)
    try: SOC.day(g); g._wealth(); assert g.prod[q2] < y0 and a.realm["over"] > 0                                      # a realm beyond what its age can administer loses yield
    finally: D.ADMIN = (80, 110, 150, 210, 290, 380, 480)


def test_v15_disband_cities_and_refit_reason():
    from ridgeline.iface import PolicyApi
    g = Game(seed=5, max_ticks=50); s = Session(g, 0); p = g.players[0]
    u = next(iter(g.punits[0].values())); n0 = p.n_units; up0 = p.upkeep; mp0 = p.mp; l0 = p.losses
    r = s.act("disband %d" % u.id); assert r.startswith("ok (1 disbanded"), r
    assert p.n_units == n0 - 1 and p.losses == l0 and u.id not in g.units
    assert abs(p.upkeep - (up0 - u.st["upkeep"])) < 1e-6 and p.mp > mp0
    api = PolicyApi(s, {})
    assert api.cities and all(g.provs[i].city and g.owner[i] == 0 for i in api.cities)
    assert all("can_refit" in row for row in api.units) and not any(row["can_refit"] for row in api.units)      # nothing is outdated at the start
    v = next(iter(g.punits[0].values())); assert g.refit_block(0, v) == "is already the current model"
    g2 = Game("world", seed=1, max_ticks=24 * 30); s2 = Session(g2, 0); p2 = g2.players[0]
    mine = [i for i in g2.owned[0] if i < g2.sea0 and i != p2.capital]
    for i in mine: g2.integ[i] = 0.05                  # newly taken land: it stays at risk for the length of the test
    us = [u.id for u in g2.punits[0].values() if u.type != "rec" and not u.st["dom"]][:12]
    for u in [u for u in g2.punits[0].values() if u.id not in us]: assert g2.order_disband(0, u.id) is None      # nobody else holds the land
    assert s2.act("garrison " + ",".join(str(i) for i in us)).startswith("ok"), "garrison refused"
    for _ in range(24 * 12):
        s2.pre_tick(); g2.step()
    held = set((g2.units[i].path[-1] if g2.units[i].path else g2.units[i].prov) for i in us if i in g2.units)
    assert len(held) >= min(len(us), len(mine)) - 2, (len(held), len(us), len(mine))        # one to a province, not a heap
    assert s2.act("hold %d" % us[0]).startswith("ok") and us[0] not in s2.garrison


def test_front_limit_per_border_province():
    g = Game("world", seed=1, max_ticks=24 * 40); s = Session(g, 0)
    us = [u.id for u in g.punits[0].values() if u.type != "rec" and not u.st["dom"] and u.prov < g.sea0]
    assert s.act("front land max3").startswith("ok"), "front with a limit refused"
    assert s.front_cap == 3 and s.act("front land maxx").startswith("E")
    for _ in range(24 * 20):
        s.pre_tick(); g.step()
    bd = s.border(); n = {}
    for i in s.front:
        u = g.units[i]
        if not u.path and u.prov in bd and i not in s.resting: n[u.prov] = n.get(u.prov, 0) + 1
    assert n and max(n.values()) <= 3 + 1, sorted(n.values())[-5:]          # +1: a unit may be passing through
    assert s.act("front land max0").startswith("ok") and s.front_cap == 0


def test_refusal_code_losses_and_depot_exposure():
    from ridgeline.iface import PolicyApi
    g = Game("world", seed=1, max_ticks=50); s = Session(g, 0); p = g.players[0]
    assert s.last_refusal is None and s.act("recruit zzz").startswith("E")
    assert s.last_refusal["verb"] == "recruit" and s.last_refusal["code"] == "unknown_unit_zzz"
    q = next(i for i in g.owned[0] if i < g.sea0 and i != p.capital)
    g.land_lost(0, q, "rising"); g.land_lost(0, q, "assault", 1)
    api = PolicyApi(s, {})
    assert api.losses["by_cause"] == {"rising": 1, "assault": 1} and api.losses["by_taker"] == {g.players[1].faction: 1}
    assert api.losses["recent"][-1] == dict(tick=g.tick, prov=q, cause="assault", to=g.players[1].faction)
    assert set(api.city_dist) == set(api.cities) and all("exposed" in v for v in api.depots.values())
    assert api.refusals and api.last_refusal["text"]


def test_practice_seeps_for_people_only():
    """v17: what feeds and heals people comes from a met holder as practice: no age gate, people only, never a discovery."""
    from ridgeline import society as S, ages as A
    g = Game("world", seed=1, max_ticks=10)
    if not g.ages: return
    a, b = g.players[0], g.players[1]
    a.met = set([1]); a._met_t = -99; g.met(0)
    b.known.add("antibiotics"); b.known_t["antibiotics"] = -10 ** 7
    r0 = S.base_rate(a); era0 = A.era_of(a)
    for _ in range(4000):
        A.leak(g)
        if "antibiotics" in getattr(a, "practice", ()): break
    assert "antibiotics" in a.practice and "antibiotics" not in a.known and A.era_of(a) == era0
    assert abs(S.base_rate(a) - r0 - D.POP_R_TECH["antibiotics"]) < 1e-9


def test_unescorted_transports_lose_men():
    """v17: troops at sea away from their own coast lose strength unless a warship of theirs is in the zone."""
    g = Game("world", seed=1, max_ticks=10)
    if g.sea0 >= g.n: return
    assert abs(D.SEA_UNESCORTED - 0.15) < 1e-9                                  # the briefing states this figure
    p = g.players[0]; u = next(x for x in g.punits[0].values() if x.st["dom"] == 0)
    z = next(z for z in range(g.sea0, g.n) if not any(g.owner[c] == 0 for c in g.provs[z].coast)); g.searange[0][z] = 3
    u.prov = z; u.path = []; u.str = 100.0; u.rdy = 50.0; g.shipz = {}
    g._hour_x(u, 1); assert abs(u.str - (100.0 - D.SEA_UNESCORTED)) < 1e-9
    g.shipz = {z: set([0])}; g._hour_x(u, 1); assert abs(u.str - (100.0 - D.SEA_UNESCORTED)) < 1e-9


def test_people_take_up_practice_themselves():
    """v17: a people works out the practices in D.POP_OWN by itself some years after its faction enters the age, and only then."""
    from ridgeline import ages as A
    g = Game("world", seed=1, max_ticks=10)
    if not g.ages: return
    a = g.players[0]; g.tick = 2400; dy = A.year_f(g.tick) - A.year_f(g.tick - 24); n = int(D.POP_OWN["vaccination"] / dy) + 2
    for _ in range(n): A.leak(g)
    assert "vaccination" not in getattr(a, "practice", ())                     # an ancient people does not
    a.known.add("steam_power"); a.known_t["steam_power"] = 0
    for _ in range(n): A.leak(g)
    assert "vaccination" in a.practice and "vaccination" not in a.known and "sanitation" not in a.practice and "antibiotics" not in a.practice


def test_people_follow_history_and_sea_trade():
    from ridgeline import data as D, ages as A, society as SOC
    g = Game("world", seed=1, max_ticks=200); names = [p.faction for p in g.players]; P = g.provs
    reg = lambda nm: [i for i in range(g.sea0) if P[i].terrain != "water" and next(r[0] for r in D.POP_REGIONS if r[1](P[i].lat, P[i].lon)) == nm]
    tot = lambda nm: sum(g.pop[i] for i in reg(nm))
    assert abs(sum(g.pop) - D.POP_WORLD0) < 1.0 and abs(tot("india") / tot("north_am") - 75000.0 / 800.0) < 1.0 and tot("china") > 10 * tot("inner_asia")      # Maddison's year 1
    assert abs(sum(g.pop0[i] for i in reg("north_am")) * D.POP_FULL - 313000.0) < 1.0                                # the land's room is its year-2000 people / POP_FULL
    S = names.index("siberia"); thin = next(i for i in g.map.start_provs[S] if P[i].fert < 0.5)
    assert SOC.fert_eff(P[thin], 6) == P[thin].ftop <= 0.35 and any(P[i].fert < 1.0 and P[i].ftop == 1.0 for i in range(g.sea0))      # taiga never becomes farmland; steppe and prairie do
    # sea trade: an open coast earns more once you sail; pirates take most of it until warships guard the harbours; an enemy warship off the coast closes it
    Y = names.index("yamato"); H = names.index("haedong"); y = g.players[Y]; h = g.players[H]
    for _ in range(25): g.step()
    assert y.sea_trade["income"] == 0.0
    for p in (y, h): p.known.add("galleys"); p.sail, p.sea_reach = A.SAIL["sail1"]
    y.met = set(range(len(g.players))); y._met_t = -99; y.explored.update(range(g.n)); g._sea_update(); i0 = y.income
    for _ in range(24): g.step()
    st = y.sea_trade; assert st["income"] > 0 and st["kept"] == D.SEA_PIRACY and st["partners"] >= 1 and abs(y.income - i0 - st["income"]) < 0.2 * i0
    r0 = st["rate"]; city = next(i for i in g.owned[Y] if P[i].city and P[i].coast)
    for _ in range(3): u = g.spawn(Y, "inf", city); u.st = dict(u.st, dom=1)
    g._sea_trade(); assert y.sea_trade["kept"] == 1.0 and abs(y.sea_trade["rate"] - r0 / D.SEA_PIRACY) < 1e-9


def test_v18_fallen_realm_comes_back():
    from ridgeline import ages as A
    g = Game("world", seed=1); assert sum(1 for h in g.home if h >= 0) == sum(len(g.owned[p.id]) for p in g.players)
    a, b = 26, 25; p = g.players[a]; q = g.players[b]; hp = sorted(g.owned[a])
    for i in hp: g._set_owner(i, b)
    p._fell_to = b; g._check_end(); assert not p.alive and q.alive
    assert not g.restore(a, sorted(g.owned[b] - set(hp))[0], b, b)                  # not its homeland
    for i in hp:
        for u in list(g.pos[i]): g._die(u, None)
    A.finish(g, q, "roads"); g.unrest[hp[3]] = 1.0; g.integ[hp[3]] = 0.1
    for _ in range(48): g.step()                                                     # the rising in one homeland province brings the realm back
    assert p.alive and g.owner[hp[3]] == a and p.capital in hp and len(g.owned[a]) >= 30 and "roads" in p.known and g.war(a, b) and len(g.punits[a]) >= len(g.owned[a])
    assert any("restored" in x for t_, k, x in q.events if k == "fall")
    lost = [i for i in hp if g.owner[i] == b]                                        # a living home realm gets back a bordering homeland province that rises
    if lost:
        i = [i for i in lost if any(g.owner[n] == a for n in g.provs[i].nbrs)][0]
        for u in list(g.pos[i]): g._die(u, None)
        g.unrest[i] = 1.0; g.integ[i] = 0.1
        for _ in range(48): g.step()
        assert g.owner[i] == a


def test_v18_pacts_last_a_generation():
    from ridgeline import ages as A
    g = Game("world", seed=1); g.players[0].met.add(1); g.players[1].met.add(0)
    for hours in (0, 10 ** 6):
        err, i = g.order_offer(0, 1, "pact", hours); assert not err, err
        cap = max(2 * D.PACT_RENEW, int(A.tick_of(A.year_f(g.tick) + D.PACT_YEARS)) - g.tick); assert g.offers[i]["hours"] == cap
    err, i = g.order_offer(0, 1, "pact", 50); assert not err and g.offers[i]["hours"] == 50


def test_uneven_calendar():
    from ridgeline import ages as A, society
    try:
        A.set_calendar(57600); A.set_curve(A.CIV)
        assert A.year(0) == 0 and A.year(57600) == 2000 and abs(A.year_f(A.tick_of(1500)) - 1500) < 1
        assert A.pace(100) > 3 and A.pace(57000) < 0.3 and A.year(4000) > A.year(57600) - A.year(53600)       # the early hours cover more years
        assert society.dt_years(100) > 2 * society.dt_years(57000)
        g = Game("world", seed=1, max_ticks=40); p = g.players[0]
        h0 = A.hours(p, "iron_working", 0); c0 = A.cost(g, 0, "iron_working")["res"]
        A.set_curve(None); assert A.hours(p, "iron_working", 0) > 3 * h0 and A.cost(g, 0, "iron_working")["res"] > 3 * c0 and A.pace(5) == 1.0
    finally:
        A.set_curve(None); A.set_calendar(9216)


def test_v16_fertility_research_pace_and_market():
    from ridgeline import data as D, ages as A, society
    from ridgeline.iface import Session, PolicyApi
    try:
        A.set_calendar(57600)
        g = Game("world", seed=1, max_ticks=100); names = [p.faction for p in g.players]; Z = names.index("zhongyuan"); S = names.index("siberia")
        fz = [g.provs[i].fert for i in g.map.start_provs[Z]]; fs = [g.provs[i].fert for i in g.map.start_provs[S]]
        assert len(fz) == len(fs) and sum(fz) / len(fz) > 1.3 and sum(fs) / len(fs) < 0.6 and g.players[Z].pop > 3 * g.players[S].pop      # same size of start, very different land
        thin = next(i for i in g.map.start_provs[S] if g.provs[i].fert < 0.5)
        assert society.fert_eff(g.provs[thin], 0) == g.provs[thin].fert and society.fert_eff(g.provs[thin], 5) == g.provs[thin].ftop < 0.5 and society.fert_eff(g.provs[g.players[Z].capital], 0) >= 1.0
        # a discovery takes generations; the two slots bring an ordinary faction to the next age about when history did
        assert abs(sum(1 for t in A.TREE.values() if t[0] == 0) * A.YEARS[0] / D.DISC_SLOTS / A.SPEED_MAX - 500) < 150 and A.HOURS[0] == int(round(A.YEARS[0] * 28.8))
        for _ in range(30): g.step()
        p = g.players[Z]; assert A.SPEED_MIN <= p.rspeed <= A.SPEED_MAX
        p.res = 1e5; assert g.order_research(Z, "iron_working") is None; h = p.research[0][2]; p.rspeed = 1.3; g.step(); assert abs(h - p.research[0][2] - 1.3) < 1e-6
        sz = Session(g, Z); assert "research_speed" in sz.budget_view() and "fert" in PolicyApi(sz, {}).provs[p.capital]
        # the open market: only what was sold can be bought, the price falls as it fills, the merchants keep their cut
        p.met = set(); p._met_t = g.tick; assert not sz.act("sell coal 10").startswith("ok")
        p.met = {S}; g.players[S].met = {Z}; g.players[S]._met_t = g.tick; p.bank["coal"] = 500.0; r0 = p.res; p0 = g.market_price("coal")
        assert not sz.act("buy coal 10").startswith("ok") and sz.act("sell coal 400").startswith("ok") and p.bank["coal"] == 100 and g.mkt["coal"] == 400
        got = p.res - r0; assert g.market_price("coal") < p0 and 0 < got < 400 * p0 * (1 - D.MARKET_CUT)
        ss = Session(g, S); q = g.players[S]; q.res = 1e6; r1 = q.res; assert ss.act("buy coal 400").startswith("ok") and q.bank["coal"] >= 400 and g.mkt["coal"] == 0
        assert r1 - q.res > got and PolicyApi(ss, {}).market["coal"]["stock"] == 0 and sz.budget_view()["traded"]["sold"] > 0
    finally:
        A.set_calendar(9216)


def test_v19_age_of_nations():
    from ridgeline import ages as A, society as SOC
    g = Game("world", seed=1); a, b = 26, 25; q = g.players[b]; hp = sorted(g.owned[a]); i = [x for x in hp if x != g.players[a].capital][0]
    g._set_owner(i, b); g.integ[i] = 0.1
    assert SOC.need(g, i, q) == 1                                                   # an old empire: one unit holds any province
    q.era = 3 if hasattr(q, "era") else None
    for n in list(A.TREE):
        if A.TREE[n][0] <= 2: A.finish(g, q, n)
    for n in [n for n in A.TREE if A.TREE[n][0] == 3][:1]: A.finish(g, q, n)
    if A.era_of(q) >= 3:
        g.pop[i] = (D.NATION_POP24 if D.PEOPLES else D.NATION_POP)[A.era_of(q)] * 3.5; assert SOC.need(g, i, q) == 4       # a nation: by its people
        g.integ[i] = 1.0; assert SOC.need(g, i, q) == 1                             # integrated land
        own = sorted(g.owned[b] - set(hp))[0]; g.integ[own] = 0.1; assert SOC.need(g, own, q) == 1   # its own homeland


def test_v21_ripe_ideas():
    from ridgeline import ages as A
    name = next(n for n, v in A.TREE.items() if v[0] == 3)
    e1 = A.tick_of(1890); e2 = A.tick_of(1980)
    assert A.ripe(name, e1) == 1.0
    assert abs(A.ripe(name, e2) - 3.0) < 0.1
    assert A.ripe(next(n for n, v in A.TREE.items() if v[0] == 0), A.tick_of(1500)) == A.RIPE_MAX
    last = next(n for n, v in A.TREE.items() if v[0] == len(A.ERAS) - 1)
    assert A.ripe(last, A.tick_of(1999)) == 1.0


def test_v20_realm_too_large_breaks():
    from ridgeline import ages as A, society as SOC
    g = Game("world", seed=1); a, b = 26, 25; p = g.players[a]; q = g.players[b]; hp = sorted(g.owned[a])
    for i in hp: g._set_owner(i, b)
    p._fell_to = b; g._check_end(); assert not p.alive
    for i in hp:
        for u in list(g.pos[i]): g._die(u, None)
    q.realm["over"] = 0.5; q._split_y = A.year_f(g.tick) - 31
    assert not (q.realm["over"] >= D.SPLIT_OVER)                                   # within what it can hold: nothing happens (society.day only calls breakaway past the limit)
    q.realm["over"] = 2.0; q._split_y = A.year_f(g.tick) - 5
    assert not SOC.breakaway(g, q) and not p.alive                                  # not yet a generation
    q._split_y = A.year_f(g.tick) - 31
    assert SOC.breakaway(g, q) and p.alive and len(g.owned[a]) >= 30 and g.war(a, b)
    assert not SOC.breakaway(g, q)                                                  # and then not again for a generation


def test_v22_few_do_not_absorb_the_many():
    from ridgeline import society as SOC
    ruled = D.RULED; D.RULED = False                                                # v33 would make a people fifty times its ruler's rise at once; this test is about the pace of absorption alone
    try:
        g = Game("world", seed=1); a, b = 26, 25; q = g.players[b]; hp = sorted(g.owned[a])
        for i in hp: g._set_owner(i, b)
        assert all(g.integ[i] < 1.0 for i in hp)
        for i in hp: g.pop[i] *= 50.0                                                   # a small people over a very large one
        before = [g.integ[i] for i in hp]; g.tick += 24; SOC.day(g); slow = max(g.integ[i] - x for i, x in zip(hp, before))
        assert q.realm["assim"] < 0.2 and SOC.view(g, b)["assim"] == q.realm["assim"]
        for i in hp: g.pop[i] /= 5000.0                                                 # ... and over a small one
        before = [g.integ[i] for i in hp]; g.tick += 24; SOC.day(g); fast = max(g.integ[i] - x for i, x in zip(hp, before))
        assert q.realm["assim"] == 1.0 and fast > 4 * slow > 0
    finally: D.RULED = ruled
    assert D.POP_R + D.POP_R_TECH["crop_rotation"] + D.POP_R_TECH["banking"] < 0.0046   # Maddison: under 0.46% a year before 1820


def test_v25_a_people_is_absorbed_over_generations():
    from ridgeline import society as SOC
    if not D.PEOPLES_GEN: return
    g = Game("world", seed=1); a, b = 26, 25; q = g.players[b]; hp = sorted(g.owned[a]); i = [x for x in hp if x != g.players[a].capital][0]
    g._set_owner(i, b); g.integ[i] = 0.1; own = [x for x in sorted(g.owned[b]) if x not in hp and x != q.capital and g.home[x] == b][0]; g.integ[own] = 0.1
    free = next((x for x in range(g.sea0) if g.home[x] < 0 and g.owner[x] < 0), None)
    if free is not None: g._set_owner(free, b); g.integ[free] = 0.1
    g.tick += 24; SOC.day(g); d_foreign = g.integ[i] - 0.1; d_own = g.integ[own] - 0.1
    assert d_own > 0 and 0 <= d_foreign < d_own * D.INTEG_YEARS / D.INTEG_YEARS_PEOPLE * 1.5      # another people's land: ten generations, not two
    if free is not None: assert g.integ[free] - 0.1 < d_own * 0.6                             # free peoples' land too (v24)


def test_v26_a_town_is_its_people():
    g = Game("world", seed=1); p = g.players[25]; i = p.capital
    g.dev[i] = 2.0; g.pop[i] = D.DEV_PEOPLE * 2.0; assert abs(g.dev_eff(i) - min(2.0, g.room(i))) < 1e-9      # enough people: the town is worth what it was
    g.pop[i] = D.DEV_PEOPLE * 0.5; assert abs(g.dev_eff(i) - (0.5 + 1.5 * D.DEV_CHOKE_PEOPLE)) < 1e-9             # a town without people
    g._wealth(); thin = g.prod[i]; g.pop[i] = D.DEV_PEOPLE * 2.0; g._wealth(); assert g.prod[i] > thin
    assert small_game().dev_eff(0) <= D.DEV_MAX                                                                 # no long calendar: no limit


def test_v27_a_ruler_draws_on_people():
    from ridgeline import society as SOC
    g = Game("world", seed=1); p = g.players[25]; own = [i for i in sorted(g.owned[25]) if i != p.capital][:2]; a, b = own
    g.tick += 24; SOC.day(g); m = g.pop_mean; assert m > 0 and SOC.view(g, 25)["world_mean"] == round(m, 1)
    g.pop[a] = m * 4.0; g.pop[b] = m / 4.0; g.tick += 24; SOC.day(g)
    assert g.soc_y[a] > g.soc_y[b] and g.soc_mp[a] > g.soc_mp[b]


def test_v28_no_garrison_holds_a_nation_for_ever():
    from ridgeline import ages as A, society as SOC
    if not D.PEOPLES_GEN: return
    g = Game("world", seed=1); a, b = 26, 25; q = g.players[b]; hp = sorted(g.owned[a]); i = [x for x in hp if x != g.players[a].capital][0]
    g._set_owner(i, b); g.integ[i] = 0.1
    for n in list(A.TREE):
        if A.TREE[n][0] <= 3: A.finish(g, q, n)
    assert A.era_of(q) >= 3; g.pop[i] = D.NATION_POP24[A.era_of(q)] * 1.5; nd = SOC.need(g, i, q); assert nd == 2
    for u in list(g.pos[i]): g._die(u, None)
    for _ in range(nd): g.spawn(b, "inf", i)
    g.unrest[i] = 0.3; g.tick += 24; SOC.day(g); assert g.unrest[i] > 0.3                         # a nation under its full garrison
    own = [x for x in sorted(g.owned[b]) if g.home[x] == b and x != q.capital and any(u.owner == b for u in g.pos[x])][0]
    g.unrest[own] = 0.3; g.tick += 24; SOC.day(g); assert g.unrest[own] < 0.3                     # its own land calms as before
    g.unrest[i] = 0.9999; g.tick += 24 * 400; SOC.day(g); assert g.owner[i] != b and not any(u.owner == b and u.type != "rec" for u in g.pos[i])   # and in the end it rises, garrison or not


def test_v23_tournament():
    from ridgeline import ages as A
    g = Game("world", seed=1); a, b = 26, 25; p = g.players[a]; q = g.players[b]; assert A.TOURN == 0.0 or __import__("os").environ.get("RL_TOURN")   # off unless asked for
    assert A.military("pikes_crossbows") and not A.military("crop_rotation")
    A.daily(g); assert p.arms == 0.0
    prov = sorted(g.owned[b])[0]; p.income = 100.0; q.income = 60.0
    g.battles = {prov: dict(att=[], frm=[], side=a)}; A.daily(g); assert p.arms == 1.0 and q.arms == 1.0
    g.battles = {}; g.tick += 24 * 30; A.daily(g); assert 0.0 <= p.arms < 1.0
    p.arms = 0.0; q.income = 10.0; g.battles = {prov: dict(att=[], frm=[], side=a)}; A.daily(g); assert p.arms == 0.0 and q.arms == 1.0   # a far poorer foe teaches nothing


def test_v30_coasts_in_reach_of_shipping_are_charted():
    if not D.CHART: return
    g = Game("world", seed=1); names = [x[0] for x in D.WORLD]; a = names.index("iberia"); p = g.players[a]; S0 = g.sea0; P = g.provs
    am = [i for i in range(S0) if P[i].lon is not None and P[i].lon < -30 and P[i].lat < 60 and P[i].coast]
    g.tick = 24; g.vdirty[a] = True; g._vision(); assert not any(i in p.explored for i in am)          # no ships: the far shore is unknown
    p.sail = 2.5; p.sea_reach = 10; p.ocean = True; g._sea_update(); g.tick = 48; g._vision()
    seen = [i for i in am if i in p.explored]; assert seen, "ocean-going shipping charts the far shore"
    assert all(any(z in g.searange[a] for z in P[i].coast) for i in seen)                               # only coast on zones its shipping uses
    assert not any(i in p.visible for i in seen) and all(i in p.known_owner for i in seen)              # charted, ruler known, armies not seen
    b = names.index("muscovy"); assert not any(i in g.players[b].explored for i in am)                 # and only for the faction whose ships go there
    from ridgeline import society as SOC
    if D.PLAGUE: g.plague = {}; SOC.plague_day(g); assert 0 in g.plague                              # the sickness travels with the ships, ahead of any conquest


def test_v29_sinews_sea_and_the_great_dying():
    from ridgeline import ages as A, society as SOC
    if not D.SINEWS: return
    g = Game("world", seed=1); a = 10; p = g.players[a]; S0 = g.sea0; cd = g.cap_dist(a)
    assert cd[p.capital] == 0 and all(cd[i] <= 8 for i in g.owned[a] if i < S0)                 # the homeland is near its capital
    far = max((i for i in range(S0) if cd[i] < 9999), key=lambda i: cd[i]); assert cd[far] > D.CAP_REACH[0]
    g.tick += 24; g._economy() if hasattr(g, "_economy") else None
    u = g.spawn(a, "inf", sorted(g.owned[a])[0]); base = u.st["upkeep"]
    def far_up():
        return sum(x.st["upkeep"] * min(1.0, g.cap_dist(a)[x.prov] / D.CAP_REACH[A.era_of(p)]) for x in g.punits[a].values()) * D.FAR_UPKEEP
    f0 = far_up(); g.pos[u.prov].remove(u); u.prov = far; g.pos[far].append(u); assert abs(far_up() - f0 - base * D.FAR_UPKEEP) < base * D.FAR_UPKEEP * 0.5   # a unit at the far end costs up to (1 + FAR_UPKEEP) x
    d0 = list(cd); p.sail = 1.5; p.ocean = True; d1 = g.cap_dist(a); assert all(x <= y for x, y in zip(d1, d0)) and sum(d1[:S0]) < sum(d0[:S0]) * 0.8   # by water the world is nearer
    b = 6; q = g.players[b]; base_ = SOC.admin_cap(g, q); q.depots.update({i: 1.0 for i in sorted(g.owned[b])}); assert SOC.admin_cap(g, q) <= D.ADMIN[A.era_of(q)] * (1 + D.ADMIN_DEPOT_MAX)
    z = [i for i in range(S0) if g.provs[i].lon is not None and g.provs[i].lon < -30 and abs(g.provs[i].lat) < 50 and g.owner[i] != b]; i = z[0]; old = [k for k in range(S0) if g.provs[k].lon is not None and 0 < g.provs[k].lon < 40 and g.provs[k].lat > 40][0]
    pa, po = g.pop[i], g.pop[old]; SOC.plague_day(g); assert not g.__dict__.get("plague") and g.pop[i] == pa                 # no contact, no dying
    g._set_owner(i, a); SOC.plague_day(g); assert 0 in g.plague and g.pop[i] < pa and g.pop[old] == po
    while A.year_f(g.tick) - g.plague[0] < D.PLAGUE_YEARS + 5: g.tick += 24; SOC.plague_day(g)
    assert pa * D.PLAGUE_LEFT * 0.8 <= g.pop[i] <= pa * D.PLAGUE_LEFT * 1.25, (g.pop[i] / pa)

def test_v31_works_of_the_land():
    if not D.WORKS: return
    from ridgeline import society as SOC
    g = Game("world", seed=1); names = [x[0] for x in D.WORLD]; a = names.index("germania"); p = g.players[a]; S0 = g.sea0
    own = sorted(i for i in g.owned[a] if i < S0 and i != p.capital and i not in g.jungle)[:2]; i, j = own
    g.pop[j] = g.pop[i]; g.pop0[j] = g.pop0[i]; g.pop1[j] = g.pop1[i]; g.dev[i] = g.dev[j] = 0.0; g.provs[j].fert = g.provs[i].fert; g.provs[j].ftop = g.provs[i].ftop
    p.known = set(p.known) | set(D.WORKS_TECH); g.infra[i] = 0.0; g.infra[j] = D.WORKS_FULL
    assert SOC.cap_mult(p, True) > 2.0 and abs(SOC.cap_mult(p, True) * SOC.cap_mult(p, False) - SOC.cap_mult(p)) < 1e-9
    g.pop[i] = g.pop[j] = g.pop0[i] * D.POP_ROOM0 * SOC.cap_mult(p, False) * (1.0 + (SOC.cap_mult(p, True) - 1.0) * (D.WORKS_MIN + 1.0) / 2.0)      # above what the land feeds without works, below what it feeds with them
    x = g.pop[i]; SOC.day(g)
    assert g.pop[i] < x < g.pop[j], "steam and fertiliser feed more people only where the works stand"


def test_v31_tongue_and_custom():
    if not D.CULTURE_ON: return
    n = [x[0] for x in D.WORLD]; f = lambda a, b: D.people_years(n.index(a), n.index(b))
    assert all(k in D.CULTURE for k in n)
    assert f("germania", "albion") == D.CULTURE_YEARS[0] and f("germania", "gallia") == D.CULTURE_YEARS[1] and f("germania", "zhongyuan") == D.CULTURE_YEARS[2]
    assert f("haedong", "zhongyuan") == D.CULTURE_YEARS[1] and D.people_years(n.index("germania"), -1) == D.INTEG_YEARS_PEOPLE
    assert D.CULTURE_YEARS[0] < D.CULTURE_YEARS[1] < D.CULTURE_YEARS[2] < 1000                          # slower, never impossible


def test_v32_the_people_build():
    if not D.WORKS_OWN: return
    g = Game("world", seed=1); names = [x[0] for x in D.WORLD]; a = names.index("germania"); p = g.players[a]; S0 = g.sea0
    own = sorted(i for i in g.owned[a] if i < S0 and i != p.capital and i in p.supplied and g.dev[i] <= 0)[:3]; i, j, k = own
    for q in own: g.infra[q] = 0.0; g.integ[q] = 1.0
    g.integ[j] = 0.25; g.provs[k].y *= 0.2; g._wealth(); top = g.dev_top(a, "infra")
    for _ in range(20): g._econ_day()
    assert 0.0 < g.infra[j] < g.infra[i] <= top, (g.infra[i], g.infra[j])                                 # settled land builds first; never past the age
    assert 0.0 < g.infra[k] <= D.WORKS_OWN_SHARE * g.prod[k] / D.INFRA_KEEP * 1.3 < g.infra[i], (g.infra[k], g.prod[k])   # poor land builds only what its yield keeps up

def test_v32_births_fall_with_the_pill():
    from ridgeline import society as SOC
    g = Game("world", seed=1); p = g.players[0]; p.policy["family"] = "equality"; p.policy_w["family"] = 1.0
    p.known = set(p.known) - {D.BIRTHS_THEN}; a = SOC.mult(p, "births"); p.known = set(p.known) | {D.BIRTHS_THEN}; b = SOC.mult(p, "births")
    assert 0.5 < b < a < 1.0, (a, b)


def test_v33_the_weight_of_the_ruled():
    from ridgeline import society as SOC
    from ridgeline import ages as A
    g = Game("world", seed=1); p = g.players[0]
    free = [i for i in range(g.sea0) if g.owner[i] < 0 and g.pop[i] > 0]; mean = sum(g.pop[i] for i in range(g.sea0)) / float(g.sea0)
    i = max(free, key=lambda k: g.pop[k]); assert g.pop[i] > 2.0 * mean
    n0 = sum(1 for k in g.owned[p.id] if k < g.sea0); g._set_owner(i, p.id); g.integ[i] = 0.1
    old = D.RULED
    try:
        D.RULED = True; SOC.day(g); a = p.realm["load"]; g.integ[i] = 0.1
        D.RULED = False; SOC.day(g); b = p.realm["load"]
    finally: D.RULED = old
    assert b == n0 + 1 and a > b + 1.0, (a, b, n0)           # a crowded foreign province weighs more than one
    D.RULED = True; p.known = set(p.known)
    assert SOC.rise_arms(g, i, p.id) == 0                     # ancient ruler: the old rule
    era = A.era_of
    try:
        A.era_of = lambda q: 4; g.pop[i] = 3000.0
        assert SOC.rise_arms(g, i, p.id) == min(D.RISE_MAX, int(3000.0 / D.NATION_POP24[4])) > 1
        assert SOC.rise_arms(g, p.capital, p.id) == 0          # its own people
    finally: A.era_of = era


def test_v34_the_world_wars():
    from ridgeline import society as SOC
    from ridgeline import ages as A
    g = Game("world", seed=1); p = g.players[0]; cap = p.capital
    for _ in range(30): g.step()
    # every unit is a hundred men taken from the people; a disbanded one goes home
    SOC.day(g); pop0 = p.pop; p.res = 1e6; p.mp = 1e6
    assert g.order_recruit(p.id, "inf") is None and p.levied == 100.0
    g.order_disband(p.id, next(iter(g.punits[p.id])))
    assert p.levied <= 0.0
    p.levied = 5000.0; SOC.day(g); assert p.pop < pop0 and p.levied == 0.0
    # supplies cost res; the treasury may go into debt up to the limit, and nothing can be bought in debt
    assert p.levy_cap is None and p.inc_f == 1.0            # ancient: no cap, no cost
    p.res = 0.0; g._econ_day(); lim = g.debt_limit(p); assert lim > 0
    for u in g.punits[p.id].values(): u.fighting = 0
    b0 = p.spent.get("supply", 0.0)
    for _ in range(24): g.step()
    assert p.spent["supply"] > b0 and p.res >= -lim - 1e-6
    p.res = -1.0; assert "need" in (g.order_recruit(p.id, "inf") or "")
    # supply by cart and by lorry, the nation in arms
    era = A.era_of
    try:
        A.era_of = lambda q: 0; g._econ_day(); h0 = g.hop_of(p.id); f0 = g.stock_flow(p.id, cap)
        A.era_of = lambda q: 5; g._econ_day(); h5 = g.hop_of(p.id)
        A.era_of = lambda q: 3; g._econ_day(); h3 = g.hop_of(p.id)
        assert h0 == g.stock_hop and h3 == D.STOCK_HOP_AGE[3] and h5 == D.STOCK_HOP_AGE[5] and h0 < h5 < h3      # v35: before railways the old step
        SOC.day(g); assert p.levy_cap == D.LEVY_CAP[p.policy["service"]]
        i = max((k for k in g.owned[p.id] if k < g.sea0), key=lambda k: g.pop[k]); m1 = g.soc_mp[i]; g.pop[i] *= 2.0; SOC.day(g)
        assert 1.7 < g.soc_mp[i] / m1 < 2.0                   # manpower nearly in proportion to the people
        p.res = 1e6; p.mp = 1e6; n = p.n_units; p.n_units = int(p.levy_cap * p.pop * 10.0) + 1
        assert "service policy" in (g.order_recruit(p.id, "inf") or ""); SOC.day(g); assert p.inc_f < 1.0 or p.levy["share"] <= D.LEVY_FREE
        p.n_units = n
        assert SOC.lock_of(p, "service") == D.LEVY_LOCK and SOC.lock_of(p, "family") == D.POLICY_LOCK
    finally: A.era_of = era
    assert D.RDY_ASSAULT <= -3.0 and D.MOR_CUT >= 1.0 and 0 < D.MOR_CUT_HELD < 1


def test_v36_news_by_rider():
    """Before the telegraph the capital sees far places late and its orders reach them late; from the industrial age on, at once."""
    from ridgeline import ages as A
    D.NEWS = True
    era = A.era_of
    try:
        g = Game("world", seed=1); pid = 10; p = g.players[pid]; s = Session(g, pid); cd = g.cap_dist(pid)
        A.era_of = lambda q: 0
        assert s.news_step() == D.NEWS_STEP[0] > 0 and s.news_delay(p.capital) == 0
        far = max((i for i in g.owned[pid] if i < g.sea0), key=lambda i: cd[i]); d = s.news_delay(far); assert d == int(cd[far] * D.NEWS_STEP[0] + 0.5) >= 24
        # reports: the row of a far province is the one that left at least d hours ago
        api = PolicyApi(s, {}); assert api.provs[far]["news_delay"] == d and api.provs[far]["news_age"] == 0 and api.provs[p.capital]["news_delay"] == 0
        s0 = api.provs[far]["stock"]; g.stock[far] = s0 + 111.0; g.tick += 6
        api = PolicyApi(s, {}); assert api.provs[far]["stock"] == s0 and api.provs[far]["news_age"] == 6
        g.stock[p.capital] += 5.0; assert PolicyApi(s, {}).provs[p.capital]["stock"] == g.stock[p.capital]          # near the court: as it is
        g.tick += d + 6; PolicyApi(s, {}); g.tick += d + 6; api = PolicyApi(s, {})
        assert api.provs[far]["stock"] == s0 + 111.0 and api.provs[far]["news_age"] >= d
        # orders: a far unit moves only when the rider has arrived; a unit at the capital moves at once
        us = [u for u in g.punits[pid].values() if u.prov == p.capital and not u.st["dom"]]; u1, u2 = us[0], us[1]
        u2.prov = far; g.pos[p.capital].remove(u2); g.pos[far].append(u2)
        t1 = next(b for b in g.provs[p.capital].nbrs if b < g.sea0 and g.owner[b] == pid); t2 = next(b for b in g.provs[far].nbrs if b < g.sea0)
        assert s.act("move %d P%d" % (u1.id, t1)).startswith("ok") and u1.path
        assert s.act("move %d P%d" % (u2.id, t2)).startswith("ok") and not u2.path and len(s.road) == 1
        assert s.act("move %d P%d" % (u2.id, t2)).startswith("ok") and len(s.road) == 1            # not sent twice
        due = s.road[0][0]; assert due == g.tick + d
        g.tick = due - 1; s._arrive(); assert not u2.path
        g.tick = due; s._arrive(); assert u2.path and not s.road and not s.road_set
        # one order for units at different distances is split by distance
        u1.path = []; u2.path = []
        assert s.act("hold %d,%d" % (u1.id, u2.id)).startswith("ok") and len(s.road) == 1 and str(u2.id) in s.road[0][2] and str(u1.id) not in s.road[0][2].split()[1].split(",")
        # the telegraph: at once everywhere
        A.era_of = lambda q: 3
        assert s.news_step() == 0 and s.news_delay(far) == 0
        s.road[:] = []; s.road_set.clear(); assert s.act("move %d P%d" % (u2.id, t2)).startswith("ok") and u2.path and not s.road
        api = PolicyApi(s, {}); assert api.news["step_hours"] == 0 and "news_age" not in api.provs[far] and not s.news
        assert "THE NEWS TRAVELS" in s.brief()
        D.NEWS = False; A.era_of = lambda q: 0; assert s.news_step() == 0
    finally: A.era_of = era; D.NEWS = False



def test_v37_strife_succession_and_split():
    from ridgeline import society as SOC
    old = (D.STRIFE, dict(D.DEPOSED), dict(D.REIGN))
    try:
        D.STRIFE = True
        g = Game("world", seed=1); p = max(g.players, key=lambda q: len(g.owned[q.id])); pid = p.id; s = Session(g, pid)
        assert "succession" in D.POLICIES and p.policy["succession"] == "elective" and s.act("policy succession primogeniture").startswith("ok")
        for k in D.REIGN: D.REIGN[k] = 1e-6; D.DEPOSED[k] = 1.0
        p.realm = dict(size=40, load=0.0, admin=80, over=0.0)          # small for its age: no split
        n0 = len(g.owned[pid]); SOC.strife_day(g, 1.0)
        assert p.ruler["failed"] == 1 and len(g.owned[pid]) == n0
        land = sorted((i for i in g.owned[pid] if i < g.sea0 and i != p.capital), key=lambda i: -((g.provs[i].cx - g.provs[p.capital].cx) ** 2 + (g.provs[i].cy - g.provs[p.capital].cy) ** 2))
        far = land[0]; p.depots = {p.capital: 0.5, far: 0.5}; p.depot_want = dict(p.depots)
        u = g.spawn(pid, "inf", far); assert u is not None
        assert SOC.strife_split(g, p)
        g._check_end()
        assert g.owner[far] != pid and far not in p.depots and p.alive and len(g.owned[pid]) < n0
        assert g.owner[far] >= 0 or g.local[far] >= 100.0                    # the army there went with the governor (or restored a fallen realm)
        assert any(c == "strife" for (c, _n) in p.lost_land)
        api = PolicyApi(s, {}); assert api.people["ruler"]["failed"] == 1 and api.people["ruler"]["law"] == "primogeniture"
    finally:
        D.STRIFE, d_, r_ = old; D.DEPOSED.clear(); D.DEPOSED.update(d_); D.REIGN.clear(); D.REIGN.update(r_)


def test_v37_pestilence_spreads_and_medicine_cuts_it():
    from ridgeline import society as SOC
    old = (D.EPID, D.EPID_RATE)
    try:
        D.EPID = True; D.EPID_RATE = 1e6
        g = Game("world", seed=2); SOC.day(g); w0 = sum(g.pop)
        SOC.epid_day(g, 1.0); st = g.epid; assert st["active"]
        for _ in range(5): SOC.epid_day(g, 1.0)
        pan = st["active"][0] if st["active"] else None
        hit = sum(1 for x in st["imm"] if x > -1e8); assert hit >= 5 and sum(g.pop) < w0           # a wave spreads and kills
        z = SOC._zone_of(g); assert all(z[i] < 0 for i in range(g.sea0) if st["imm"][i] > -1e8)      # the Americas and Oceania stay apart
        a = g.players[0]; b = g.players[1]; a.known.add("vaccination"); a.known.add("sanitation")
        pa = dict(kill=0.4, front={}, dead={}, hit=0); ia = next(i for i in g.owned[a.id] if i < g.sea0); ib = next(i for i in g.owned[b.id] if i < g.sea0)
        st["imm"][ia] = st["imm"][ib] = -1e9; g.pop[ia] = g.pop[ib] = 500.0; SOC._infect(g, ia, pa, 0.0, st); SOC._infect(g, ib, pa, 0.0, st)
        assert abs((500.0 - g.pop[ia]) / (500.0 - g.pop[ib]) - 0.25) < 1e-6                 # inoculation and sanitation: a quarter of the toll
        assert "pestilence" in PolicyApi(Session(g, 0), {}).people
    finally:
        D.EPID, D.EPID_RATE = old


def test_v37_famine_where_land_is_full_and_granaries():
    from ridgeline import society as SOC
    old = (D.FAMINE, D.FAMINE_RATE)
    try:
        D.FAMINE = True; D.FAMINE_RATE = 1e6
        out = []
        for stores in ("none", "granaries"):
            g = Game("world", seed=3); SOC.day(g); p = g.players[0]; p.policy["stores"] = stores
            full = [i for i in g.owned[p.id] if i < g.sea0 and i != p.capital][:3]; empty = [i for i in g.owned[p.id] if i < g.sea0 and i not in full and i != p.capital][:2]
            for i in full: g.pop[i] = g.feeds[i]
            for i in empty: g.pop[i] = g.feeds[i] * 0.3
            b = {i: g.pop[i] for i in full + empty}; SOC.famine_day(g, 1.0)
            assert all(g.pop[i] == b[i] for i in empty)                                   # land with room does not starve
            out.append([1.0 - g.pop[i] / b[i] for i in full])
        assert all(x > 0 for x in out[0]) and all(abs(y / x - D.FAMINE_STORES) < 1e-6 for x, y in zip(*out))
        assert g.famines and g.lost[full[0]] > 0
    finally:
        D.FAMINE, D.FAMINE_RATE = old


def test_v38_far_command_rises_and_rotation():
    from ridgeline import society as SOC
    old = (D.GENERALS, D.GEN_RATE, D.GEN_FAR)
    try:
        D.GENERALS = True; D.GEN_FAR = 3.0                     # a start realm is small; a far command is tested nearer home
        g = Game("world", seed=1); p = max(g.players, key=lambda q: len(g.owned[q.id])); pid = p.id; s = Session(g, pid)
        cd = g.cap_dist(pid); land = [i for i in g.owned[pid] if i < g.sea0 and i != p.capital]
        far = max(land, key=lambda i: (cd[i], i)); assert cd[far] >= D.GEN_FAR, cd[far]
        p.depots = {p.capital: 0.5, far: 0.5}; p.depot_want = dict(p.depots)
        n = sum(1 for u in g.punits[pid].values() if u.type != "rec" and u.st["dom"] == 0)
        for _ in range(n): g.spawn(pid, "inf", far)
        c = SOC.commands(g, p)[far]; assert c["share"] >= 0.45 and c["tenure"] == 0 and c["risk"] == 0
        SOC.generals_day(g, 20.0); c = SOC.commands(g, p)[far]; assert c["tenure"] >= 20 and c["risk"] > 0
        assert s.act("rotate P%d" % far).startswith("ok") and SOC.commands(g, p)[far]["tenure"] == 0
        assert "commands" in PolicyApi(s, {}).people
        D.GEN_RATE = 1e6; p.cmd_t[far] = 50.0; n0 = len(g.owned[pid]); SOC.generals_day(g, 1.0)
        assert p.ruler.get("generals") == 1 and (len(g.owned[pid]) < n0 or p.ruler["failed"] == 1)
    finally:
        D.GENERALS, D.GEN_RATE, D.GEN_FAR = old

if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): f(); print("ok", k)
