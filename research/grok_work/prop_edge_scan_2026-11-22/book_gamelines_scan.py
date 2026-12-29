#!/usr/bin/env python3
"""Game lines at books, all sports we have results for, both sides: moneylines, spreads (by size), totals; plus blowout-tail
shape (fav margin minus closing spread) and a test of Kalshi NFL deep alt spreads against the empirical NFL residual distribution.
Read-only sources: data/game_lines.db (NFL nflverse closes 2006-2026; NBA/NHL DraftKings 2026), data/cbb/closing_lines.parquet +
games.parquet (CBB), CFB ESPN odds+scores from the Drive cold archive (games.jsonl restored to /workspace/cfb_restore_2026-11-22,
outside the repo). Discovery = older seasons; confirmation = most recent two seasons (NBA/NHL: games >= 2026-11-13)."""
import sqlite3, json, collections, math, os, sys
import pandas as pd
from common import *
ROOT = '/workspace/master-betting'

def am2dec(a):
    if a is None or (isinstance(a, float) and math.isnan(a)) or a == 0: return None
    return 1 + (a / 100 if a > 0 else 100 / -a)

def load_gl(sport, src_filter):
    c = sqlite3.connect(f'file:{ROOT}/data/game_lines.db?mode=ro', uri=True)
    res = {k: (h, a) for k, h, a in c.execute('select event_key,home_score,away_score from game_results where sport=? and home_score is not null', (sport,))}
    G = collections.defaultdict(dict); meta = {}
    for (ek, season, gd, mk, line, hp, ap, op, up, is_open, is_close, book) in c.execute(
            'select event_key,season,game_date,market,line,home_price,away_price,over_price,under_price,is_open,is_close,book_or_source from game_lines where sport=?', (sport,)):
        if not src_filter(book, mk, is_open, is_close): continue
        G[ek][mk] = (line, hp, ap, op, up); meta[ek] = (season, gd)
    out = []
    for ek, m in G.items():
        if ek not in res: continue
        hs, as_ = res[ek]; season, gd = meta[ek]
        out.append(dict(sport=sport, season=season, date=gd, game=ek, hs=hs, as_=as_,
                        hline=m.get('spread', (None,))[0], hsp=m.get('spread', (0, None))[1], asp=m.get('spread', (0, 0, None))[2],
                        hml=m.get('moneyline', (0, None))[1], aml=m.get('moneyline', (0, 0, None))[2],
                        tot=m.get('total', (None,))[0], op=m.get('total', (0, 0, 0, None))[3], up=m.get('total', (0, 0, 0, 0, None))[4]))
    return out

def load_cbb():
    cl = pd.read_parquet(f'{ROOT}/data/cbb/closing_lines.parquet'); g = pd.read_parquet(f'{ROOT}/data/cbb/games.parquet')
    g = g[g.final == True] if 'final' in g else g
    m = cl.merge(g[['game_id', 'home_score', 'away_score', 'start_utc']], on='game_id')
    out = []
    for r in m.itertuples():
        if pd.isna(r.home_score): continue
        out.append(dict(sport='CBB', season=int(r.season), date=str(r.start_utc)[:10], game=str(r.game_id), hs=r.home_score, as_=r.away_score,
                        hline=r.home_spread, hsp=r.home_spread_odds, asp=r.away_spread_odds, hml=r.home_ml, aml=r.away_ml,
                        tot=r.total, op=r.over_odds, up=r.under_odds))
    return out

def load_cfb():
    p = '/workspace/cfb_restore_2026-11-22/data/raw/cfb/games.jsonl'; out = []
    if not os.path.exists(p): return out
    for l in open(p):
        x = json.loads(l)
        if not x.get('completed') or not x.get('odds'): continue
        t = {('h' if tm['home'] else 'a'): tm for tm in x['teams']}
        if 'h' not in t or 'a' not in t or t['h'].get('score') in (None, '') or t['a'].get('score') in (None, ''): continue
        o = sorted(x['odds'], key=lambda o: o.get('provider', {}).get('priority', 9))[0]
        ht, at = o.get('homeTeamOdds', {}), o.get('awayTeamOdds', {})
        out.append(dict(sport='CFB', season=x['season'], date=x['date'], game=x['event'], hs=float(t['h']['score']), as_=float(t['a']['score']),
                        hline=o.get('spread'), hsp=ht.get('spreadOdds'), asp=at.get('spreadOdds'), hml=ht.get('moneyLine'), aml=at.get('moneyLine'),
                        tot=o.get('overUnder'), op=o.get('overOdds'), up=o.get('underOdds'), fbs_mismatch=(t['h'].get('fbs') != t['a'].get('fbs')),
                        neutral=x.get('neutral')))
    return out

def bets(g, conf_rule):
    """Expand one game into bet rows (both sides of every market)."""
    rows = []; margin = g['hs'] - g['as_']; conf = conf_rule(g)
    base = dict(sport=g['sport'], game=g['game'], conf=conf)
    dh, da = am2dec(g['hml']), am2dec(g['aml'])
    if dh and da:
        ph, pa = 1 / dh, 1 / da; s = ph + pa; ph, pa = ph / s, pa / s
        if margin != 0:
            for side, d, p, win in (('home', dh, ph, margin > 0), ('away', da, pa, margin < 0)):
                rows.append(dict(base, mk='ML', side=side, role='fav' if p >= .5 else 'dog', band=band(p) or 'x', pnl=(d - 1) if win else -1.0, cost=1.0, p=p, hit=int(win)))
    if g['hline'] is not None and not (isinstance(g['hline'], float) and math.isnan(g['hline'])):
        L = g['hline']; cov = margin + L
        if cov != 0:
            sz = abs(L); szb = '0-3' if sz <= 3 else '3.5-7' if sz <= 7 else '7.5-14' if sz <= 14 else '14.5-21' if sz <= 21 else '21+'
            for side, price, win in (('home', g['hsp'], cov > 0), ('away', g['asp'], cov < 0)):
                d = am2dec(price) or am2dec(-110)
                role = 'pk' if L == 0 else ('fav' if (L < 0) == (side == 'home') else 'dog')
                rows.append(dict(base, mk='SPREAD', side=side, role=role, band=szb, pnl=(d - 1) if win else -1.0, cost=1.0, hit=int(win)))
    if g['tot'] is not None and not (isinstance(g['tot'], float) and math.isnan(g['tot'])):
        T = g['hs'] + g['as_']
        if T != g['tot']:
            for side, price, win in (('over', g['op'], T > g['tot']), ('under', g['up'], T < g['tot'])):
                d = am2dec(price) or am2dec(-110)
                rows.append(dict(base, mk='TOTAL', side=side, role=side, band='all', pnl=(d - 1) if win else -1.0, cost=1.0, hit=int(win)))
    return rows

def main():
    nfl = load_gl('NFL', lambda b, mk, o, c: b == 'nflverse' and (c == 1 or mk == 'moneyline'))
    nba = load_gl('NBA', lambda b, mk, o, c: b == 'DraftKings' and o == 0 and c == 0)
    nhl = load_gl('NHL', lambda b, mk, o, c: b == 'DraftKings' and o == 0 and c == 0)
    cbb = load_cbb(); cfb = load_cfb()
    nfl = [g for g in nfl if g['season'] >= 2006]
    R = {'NFL': (nfl, lambda g: g['season'] >= 2024), 'CFB': (cfb, lambda g: g['season'] >= 2025), 'CBB': (cbb, lambda g: g['season'] >= 2026),
         'NBA': (nba, lambda g: g['date'] >= SPLIT), 'NHL': (nhl, lambda g: g['date'] >= SPLIT)}
    lines = []; P = lambda s: (print(s), lines.append(s))
    P('# Book game lines, both sides (ROI at listed price; spreads/totals at -110 when price missing; pushes dropped)')
    for sp, (gs, cr) in R.items():
        P(f'- {sp}: {len(gs)} graded games, seasons {min(g["season"] for g in gs) if gs else "-"}-{max(g["season"] for g in gs) if gs else "-"}')
    allres = []
    for sp, (gs, cr) in R.items():
        B = [b for g in gs for b in bets(g, cr)]
        sl = collections.defaultdict(list)
        for b in B:
            sl[(sp, b['mk'], b['role'], 'ALL')].append(b); sl[(sp, b['mk'], b['role'], b['band'])].append(b)
            sl[(sp, b['mk'], b['side'], 'ALL')].append(b)
        for k, xs in sl.items():
            if len(xs) < 80: continue
            S = {nm: cluster_stats(z, lambda r: r['pnl'], lambda r: r['cost']) for nm, z in (('all', xs), ('disc', [z for z in xs if not z['conf']]), ('conf', [z for z in xs if z['conf']]))}
            allres.append(dict(key=k, S=S, hit=sum(z['hit'] for z in xs) / len(xs)))
    fam = [x for x in allres if x['S']['disc'] and x['S']['disc']['n'] >= 80]
    rej = bh([x['S']['disc']['p'] for x in fam], 0.10)
    f = lambda s: '—' if not s else f"n={s['n']} ROI {100*s['roi']:+.1f}% [{100*s['roi_lo']:+.1f},{100*s['roi_hi']:+.1f}] p={s['p']:.3f}"
    P(f'\nfamily {len(fam)} slices, BH q=0.10 rejections {sum(rej)}')
    for x, rj in sorted(zip(fam, rej), key=lambda t: t[0]['S']['disc']['p']):
        C, D = x['S']['conf'], x['S']['disc']
        same = C and C['n'] >= 30 and (C['mean'] > 0) == (D['mean'] > 0)
        v = ('SURVIVOR' if D['mean'] > 0 else 'AVOID(confirmed)') if rj and same and (C['lo'] > 0 or C['hi'] < 0) else \
            (('LEAD' if D['mean'] > 0 else 'AVOID(lead)') if (rj and same) or (D['p'] < .05 and same and C['p'] < .10) else 'null')
        x['verdict'] = v
        if v != 'null' or D['p'] < 0.05 or x['key'][3] == 'ALL':
            P(f"{v} {x['key']} hit {x['hit']:.3f} | DISC {f(D)} | CONF {f(C)} | ALL {f(x['S']['all'])}")
    # blowout tails: favourite margin minus |closing spread|
    P('\n# Blowout tails: resid = favourite margin - |spread| (positive = favourite beat the number). Empirical vs Normal(0, sd of resid)')
    tails = {}
    for sp, (gs, cr) in R.items():
        rs = []
        for g in gs:
            L = g['hline']
            if L is None or (isinstance(L, float) and math.isnan(L)) or L == 0: continue
            fm = (g['hs'] - g['as_']) if L < 0 else (g['as_'] - g['hs'])
            rs.append(dict(r=fm - abs(L), sz=abs(L), conf=cr(g), game=g['game'], mism=g.get('fbs_mismatch')))
        if len(rs) < 100: continue
        mu = sum(x['r'] for x in rs) / len(rs); sd = math.sqrt(sum((x['r'] - mu) ** 2 for x in rs) / len(rs))
        tails[sp] = dict(n=len(rs), mean=mu, sd=sd)
        P(f"- {sp}: n={len(rs)} mean resid {mu:+.2f} sd {sd:.2f}")
        for d in (7, 10, 14, 21, 28):
            for lab, sub in (('all', rs), ('|spread|<=7', [x for x in rs if x['sz'] <= 7]), ('|spread|>7', [x for x in rs if x['sz'] > 7]), ('|spread|>=14', [x for x in rs if x['sz'] >= 14])):
                if len(sub) < 50: continue
                up = sum(x['r'] > d for x in sub) / len(sub); dn = sum(x['r'] < -d for x in sub) / len(sub)
                nz = 1 - norm_cdf(d / sd)
                upd = [x for x in sub if not x['conf']]; upc = [x for x in sub if x['conf']]
                fr = lambda s: (sum(x['r'] > d for x in s) / len(s)) if s else float('nan')
                P(f"    d={d:>2} {lab:<12} n={len(sub):>5}  P(fav beats spread by >{d}) {up:.3f} [disc {fr(upd):.3f} / conf {fr(upc):.3f}]  P(dog beats by >{d}) {dn:.3f}  Normal {nz:.3f}")
        if sp == 'CFB':
            mm = [x for x in rs if x['mism']]; nm = [x for x in rs if not x['mism']]
            for d in (14, 21):
                P(f"    CFB FBS-vs-FCS mismatch d={d}: P(fav>{d}) {sum(x['r']>d for x in mm)/max(len(mm),1):.3f} n={len(mm)} vs same-division {sum(x['r']>d for x in nm)/max(len(nm),1):.3f} n={len(nm)}")
    # Kalshi NFL deep alt spreads vs empirical NFL residual distribution (2006-2025, walk-free: all history precedes Kalshi data)
    P('\n# Kalshi NFL alt spreads priced vs empirical NFL margin-residual tail (2006-2025 closes)')
    sys.argv = [sys.argv[0]]
    import kalshi_altlines_scan as K
    hist = [g for g in nfl if g['season'] <= 2025 and g['hline'] not in (None, 0)]
    def p_emp(team_med, t):
        # team expected margin = team_med; P(team margin > t) using games with similar |spread| (+-3), residual pooled symmetric
        sz = abs(team_med); res = []
        for g in hist:
            L = g['hline']
            if abs(abs(L) - sz) > 3: continue
            fm = (g['hs'] - g['as_']) if L < 0 else (g['as_'] - g['hs'])
            res.append(fm - abs(L))
        k = t - team_med if team_med >= 0 else -( -t + team_med) if False else t - team_med
        # residual relative to the team's own expectation: fav residual r -> team margin = team_med + r (fav); dog: margin = team_med - r
        if team_med >= 0: return sum(r > k for r in res) / len(res), len(res)
        return sum(-r > k for r in res) / len(res), len(res)
    R2 = K.load('nfl'); G = collections.defaultdict(list)
    for r in R2: G[r['game']].append(r)
    evs = []
    for g, rs in G.items():
        sp = [r for r in rs if r['mk'] == 'SPREAD']; code = g[7:]
        teams = sorted({K.team_of(r['tk']) for r in sp}); home = next((t for t in teams if code.endswith(t)), None)
        if not sp or not home: continue
        m = K.median_from([((-r['line']), r['mid']) if K.team_of(r['tk']) == home else (r['line'], 1 - r['mid']) for r in sp])
        if m is None: continue
        for r in sp:
            tm = m if K.team_of(r['tk']) == home else -m; t = -r['line']
            pe, n = p_emp(tm, t)
            for side, ask, pr, hit in (('YES', r['ya'], pe, r['hit']), ('NO', r['na'], 1 - pe, 1 - r['hit'])):
                evs.append(dict(game=g, start=r['start'], side=side, ask=ask, p=pr, edge=pr - ask - FEE(ask), hit=hit, depth=t - tm))
    for thr in (0.0, 0.03, 0.05):
        for lab, sub in (('all rungs', evs), ('deep |depth|>=7', [e for e in evs if abs(e['depth']) >= 7])):
            s = [e for e in sub if e['edge'] > thr]
            if len(s) < 20: continue
            for nm, z in (('all', s), ('disc', [e for e in s if e['start'] < SPLIT]), ('conf', [e for e in s if e['start'] >= SPLIT])):
                st = cluster_stats(z, lambda e: e['hit'] - e['ask'] - FEE(e['ask']), lambda e: e['ask'] + FEE(e['ask']))
                if st: P(f"  edge>{thr:.2f} {lab:<16} {nm:<4} n={st['n']} g={st['games']} YES-share {sum(e['side']=='YES' for e in z)/len(z):.2f} mean model edge {100*sum(e['edge'] for e in z)/len(z):+.1f}c  realized ROI {100*st['roi']:+.1f}% [{100*st['roi_lo']:+.1f},{100*st['roi_hi']:+.1f}]")
    open(os.path.join(HERE, 'book_gamelines_scan.md'), 'w').write('\n'.join(lines) + '\n')
    json.dump(dict(slices=[dict(key=list(x['key']), verdict=x.get('verdict', 'n/a'), hit=x['hit'], S=x['S']) for x in allres], tails=tails),
              open(os.path.join(HERE, 'book_gamelines_scan.json'), 'w'), default=float)
if __name__ == '__main__': main()
