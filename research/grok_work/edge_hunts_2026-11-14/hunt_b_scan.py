"""Hunt B: category scan of settled Kalshi ladder legs (last pregame quote) + Dabble legs (vs sharp no-vig).
Metric per leg: payoff - price (Kalshi: price = side ask; payoff 1/0, or fair settlement value if DNP 'scalar').
Game-cluster robust z; BH-FDR q=0.10 on discovery (games starting <= Nov 7 PT); confirm on holdout (Nov 8-13 PT).
H_SPREAD (alt-spread NO, ask>=.75) is evaluated separately and NOT counted as a scan survivor (its generating data, Nov 10/12/13, is in our holdout)."""
import json, math, collections, re, sqlite3, statistics as st
from datetime import datetime, timedelta, timezone
PT = timezone(timedelta(hours=-8))  # PST; Oct 21-Nov 1 PDT handled via -7 below
def pt_date(s):
    d = datetime.fromisoformat(s.replace('Z', '+00:00'))
    off = -7 if d < datetime(2026, 11, 1, 9, tzinfo=timezone.utc) else -8
    return (d + timedelta(hours=off)).date().isoformat()
DISC_END, HOLD_END = '2026-11-07', '2026-11-13'
fee = lambda p: math.ceil(7 * p * (1 - p)) / 100 if p and 0 < p < 1 else 0
def pbucket(p): return '<.15' if p < .15 else '.15-.35' if p < .35 else '.35-.65' if p < .65 else '.65-.85' if p < .85 else '.85-.95' if p < .95 else '>=.95'

def kalshi_legs():
    rows = json.load(open('/tmp/hunt_b_last.json')); S = json.load(open('hunt_b_settlements.json'))
    by_ladder = collections.defaultdict(list)
    for r in rows:
        t, lg, eid, start, ser, mk, pn, line, yb, ya, nb, na, yas, nas, fa = r
        if mk == 'COMBO' or line is None or yb is None or ya is None: continue
        part = t.split('-')[2] if t.count('-') >= 2 else ''
        team = re.sub(r'\d+$', '', part) if mk in ('SPREAD',) else ''
        key = (eid, mk, pn if mk.startswith('PROP') else team)
        by_ladder[key].append(r)
    # role: NBA points ladder 50% line per (event, player)
    pts50 = {}
    for (eid, mk, who), L in by_ladder.items():
        if mk in ('PROP:player_points',):
            best = min(L, key=lambda r: abs((r[8] + r[9]) / 2 - .5)); pts50[(eid, who)] = best[7]
    # spread favorite per event: team with highest max yes mid
    fav = {}
    for (eid, mk, who), L in by_ladder.items():
        if mk == 'SPREAD':
            s = max((r[8] + r[9]) / 2 for r in L)
            if eid not in fav or s > fav[eid][1]: fav[eid] = (who, s)
    legs = []
    for (eid, mk, who), L in by_ladder.items():
        L = sorted(L, key=lambda r: r[7])
        if mk == 'SPREAD': L = sorted(L, key=lambda r: -r[7])  # line=-N; sort by N ascending
        mids = [(r[8] + r[9]) / 2 for r in L]
        c50 = min(range(len(L)), key=lambda i: abs(mids[i] - .5))
        for i, r in enumerate(L):
            t, lg, _, start, ser, _, pn, line, yb, ya, nb, na, yas, nas, fa = r
            res = S.get(t)
            if not res or res[0] not in ('yes', 'no', 'scalar'): continue
            if res[0] == 'scalar':
                if res[2] is None: continue
                pay = float(res[2])
            else: pay = 1.0 if res[0] == 'yes' else 0.0
            rel = i - c50; rel = '<=-2' if rel <= -2 else '>=+2' if rel >= 2 else f'{rel:+d}'
            hrs = (datetime.fromisoformat(start) - datetime.fromisoformat(fa)).total_seconds() / 3600
            base = dict(sport=lg, mtype=mk.replace('PROP:player_', ''), rung=rel, game=eid, date=pt_date(start),
                        stale='<1h' if hrs < 1 else '1-3h' if hrs < 3 else '>3h', width='<=.02' if ya - yb <= .021 else '.03-.06' if ya - yb <= .061 else '>.06',
                        dnp=res[0] == 'scalar', ticker=t)
            if mk.startswith('PROP') and lg == 'nba':
                p50 = pts50.get((eid, pn)); base['role'] = 'na' if p50 is None else 'star' if p50 >= 19.5 else 'mid' if p50 >= 11.5 else 'role'
            if mk == 'SPREAD': base['favdog'] = 'fav' if fav.get(eid, (None,))[0] == who else 'dog'
            for side, ask, val in (('YES', ya, pay), ('NO', na, 1 - pay)):
                if ask is None or not (0 < ask < 1): continue
                legs.append(dict(base, side=side, ask=ask, pb=pbucket(ask), y=val, x=val - ask, fee=fee(ask)))
    return legs

def dabble_legs():
    c = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True)
    q = """select leg_key,league,market,selection,line,market_nv,n_books,result,start_utc,shown_at,event_id,model_prob from pick_log
           where venue='Dabble' and result in ('win','loss') and market_nv is not null and shown_at<start_utc order by shown_at"""
    last = {}
    for r in c.execute(q): last[r[0]] = r
    legs = []
    for r in last.values():
        k, lg, mk, sel, line, nv, nb, res, start, sh, eid, mp = r
        if not (0 < nv < 1): continue
        y = 1.0 if res == 'win' else 0.0
        legs.append(dict(sport=lg, mtype=mk.replace('PROP:player_', ''), side=sel, ask=nv, pb=pbucket(nv), y=y, x=y - nv, fee=0,
                         game=eid, date=pt_date(start), books='1' if (nb or 0) <= 1 else '2+',
                         gap=('model>nv+8' if mp is not None and mp - nv >= .08 else 'model<nv-8' if mp is not None and mp - nv <= -.08 else 'within8')))
    return legs

def cstat(L):
    n = len(L)
    if n == 0: return None
    m = sum(l['x'] for l in L) / n
    g = collections.defaultdict(float)
    for l in L: g[l['game']] += l['x'] - m
    se = math.sqrt(sum(v * v for v in g.values())) / n if len(g) > 1 else float('nan')
    z = m / se if se and se > 0 else 0.0
    p = math.erfc(abs(z) / math.sqrt(2))
    return dict(n=n, games=len(g), hit=round(sum(l['y'] for l in L) / n, 4), price=round(sum(l['ask'] for l in L) / n, 4),
                effect=round(m, 4), se=round(se, 4), z=round(z, 2), p=p, fee=round(sum(l['fee'] for l in L) / n, 4))

def families(legs, refinements):
    cells = collections.defaultdict(list)
    for l in legs:
        b = (l['sport'], l['mtype'], l['side'])
        cells[b + ('pb=' + l['pb'],)].append(l)
        for f in refinements:
            if f in l: cells[b + (f'{f}={l[f]}',)].append(l)
    return cells

def bh(ps, q):
    m = len(ps); order = sorted(range(m), key=lambda i: ps[i]); passed = set(); kmax = 0
    for rank, i in enumerate(order, 1):
        if ps[i] <= q * rank / m: kmax = rank
    return set(order[:kmax])

def scan(legs, refinements, label, min_n=200, min_games=20, q=.10):
    disc = [l for l in legs if l['date'] <= DISC_END]; hold = [l for l in legs if DISC_END < l['date'] <= HOLD_END]
    D = families(disc, refinements); H = families(hold, refinements)
    keys = [k for k, L in D.items() if len(L) >= min_n and len({l['game'] for l in L}) >= min_games]
    # drop refinement cells whose leg set is identical to an earlier cell (avoid inflating the test count)
    seen = set(); uk = []
    for k in sorted(keys, key=lambda k: (not k[3].startswith('pb='), k)):
        sig = (k[:3], len(D[k]), round(sum(l['x'] for l in D[k]), 6), round(sum(l['ask'] for l in D[k]), 6))
        if sig in seen: continue
        seen.add(sig); uk.append(k)
    keys = uk
    stats = {k: cstat(D[k]) for k in keys}
    ps = [stats[k]['p'] for k in keys]
    passed = bh(ps, q)
    m = len(keys); hm = sum(1 / i for i in range(1, m + 1)) if m else 1
    passed_by = bh(ps, q / hm)
    out = []
    for i, k in enumerate(keys):
        s = stats[k]; h = cstat(H.get(k, []))
        conf = bool(i in passed and h and h['n'] >= 50 and h['effect'] * s['effect'] > 0 and h['p'] / 2 < .05 and abs(s['effect']) >= .02)
        out.append(dict(cell='|'.join(k), disc=s, hold=h, bh=i in passed, by=i in passed_by, confirmed=conf))
    out.sort(key=lambda r: r['disc']['p'])
    return dict(label=label, n_disc_legs=len(disc), n_hold_legs=len(hold), n_disc_games=len({l['game'] for l in disc}),
                n_hold_games=len({l['game'] for l in hold}), tested=m, bh_pass=len(passed), by_pass=len(passed_by),
                confirmed=[r for r in out if r['confirmed']], top=out[:40])

if __name__ == '__main__':
    K = kalshi_legs()
    print('kalshi legs', len(K), collections.Counter(l['sport'] for l in K), 'dates', min(l['date'] for l in K), max(l['date'] for l in K))
    rk = scan(K, ['rung', 'role', 'favdog', 'stale', 'width'], 'kalshi')
    Dl = dabble_legs()
    print('dabble legs', len(Dl), collections.Counter(l['sport'] for l in Dl))
    rd = scan(Dl, ['books', 'gap'], 'dabble', min_n=150, min_games=15)
    # H_SPREAD, kept separate: alt-spread NO, ask>=.75, all Kalshi legs (not the model-filtered pool)
    hs = {}
    for name, f in [('pre_lead_Oct21-Nov9', lambda l: l['date'] <= '2026-11-09'), ('lead_days_Nov10-13', lambda l: '2026-11-10' <= l['date'] <= '2026-11-13')]:
        L = [l for l in K if l['mtype'] == 'SPREAD' and l['side'] == 'NO' and l['ask'] >= .75 and f(l)]
        hs[name] = dict(all=cstat(L), fav=cstat([l for l in L if l.get('favdog') == 'fav']), dog=cstat([l for l in L if l.get('favdog') == 'dog']))
    json.dump(dict(kalshi=rk, dabble=rd, h_spread=hs), open('hunt_b_results.json', 'w'), indent=1, default=str)
    for r in (rk, rd):
        print(r['label'], 'tested', r['tested'], 'BH', r['bh_pass'], 'BY', r['by_pass'], 'confirmed', len(r['confirmed']), 'disc legs/games', r['n_disc_legs'], r['n_disc_games'], 'hold', r['n_hold_legs'], r['n_hold_games'])
        for x in r['top'][:25]:
            h = x['hold'] or {}
            print(f"  {x['cell']:55s} n={x['disc']['n']:6d} g={x['disc']['games']:4d} hit={x['disc']['hit']:.3f} px={x['disc']['price']:.3f} eff={x['disc']['effect']:+.3f} p={x['disc']['p']:.1e} BH={x['bh']} | hold n={h.get('n')} eff={h.get('effect')} p={h.get('p') and round(h['p'],3)} CONF={x['confirmed']}")
    print(json.dumps(hs, indent=1, default=str))
