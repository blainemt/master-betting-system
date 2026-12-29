#!/usr/bin/env python3
"""Exp 240 (IDEA-310 + V-310a): NBA YES lean split-sample holdout (Oct 21-Nov 10 vs Nov 11-Dec 1), rung position, and NHL low-rung YES check. Spec exp240_SPEC_nba_yes_lean.md (hash in exp240_SHA256.txt).
PAPER, read-only (snapshots.db mode=ro). Large outputs untracked.
  python3 exp240_nba_yes_lean.py extract_nhl | prewarm [SHARD NSHARDS] | score"""
import os, sys, json, sqlite3, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
M, F = X.M, X.F
D = os.path.join(H, 'exp240_data'); NHL = os.path.join(D, 'neartip6h_nhl.json'); NBA = A9.SNAP; DB = A9.DB; PT = A9.PT; M_START = 4018
H1_END = '2026-11-10'; STATS = {'KXNBAPTS': 'points', 'KXNBAREB': 'rebounds', 'KXNBAAST': 'assists', 'KXNBA3PT': 'threes'}
class Reg: n = 0
def extract_nhl():
    os.makedirs(D, exist_ok=True); c = sqlite3.connect(DB, uri=True, timeout=30); last = {}; n = 0; ts = {}
    q = "select ticker,series,kalshi_event,start_utc,yes_bid,yes_ask,no_bid,no_ask,fetched_at from kalshi_ladder_snapshot where league='nhl' and series in ('KXNHLPTS','KXNHLSOG') and start_utc >= '2026-10-21' and start_utc < '2026-12-03T00:00'"
    for tk, se, ke, st, yb, ya, nb, na, fa in c.execute(q):
        n += 1
        if not st or not fa: continue
        if st not in ts: ts[st] = A9.T(st)
        lead = (ts[st] - A9.T(fa)) / 3600.0
        if lead <= 0 or lead > 6: continue
        if tk not in last or lead < last[tk]['lead_h']: last[tk] = dict(ticker=tk, series=se, kalshi_event=ke, start_utc=st, yes_bid=yb, yes_ask=ya, no_bid=nb, no_ask=na, fetched_at=fa, lead_h=round(lead, 4))
    json.dump(dict(rows_scanned=n, n_tickers=len(last), series_counts=dict(collections.Counter(v['series'] for v in last.values())), legs=list(last.values())), open(NHL, 'w')); print('rows', n, 'tickers', len(last), collections.Counter(v['series'] for v in last.values()))
def rung(t):
    try: return int(t.split('-')[-1])
    except ValueError: return None
def pkey(t, se):
    p = t.split('-'); return (se, p[1], p[2]) if len(p) == 4 else None
def universe(path, series_ok):
    d = json.load(open(path)); allr = {}
    for r in d['legs']:
        k = pkey(r['ticker'], r['series']); rg = rung(r['ticker'])
        if k and rg is not None: allr[k] = min(allr.get(k, 10 ** 9), rg)
    out = []
    for r in d['legs']:
        if r['series'] not in series_ok: continue
        b, a = r['yes_bid'], r['yes_ask']
        if b is None or a is None: continue
        a, b = float(a), float(b)
        if not (0 < b < a < 1): continue
        mid = (a + b) / 2
        if not (0.80 - 1e-9 <= mid < 0.99): continue
        rg = rung(r['ticker']); k = pkey(r['ticker'], r['series'])
        if rg is None or k is None: continue
        out.append(dict(ticker=r['ticker'], side='yes', series=r['series'], start_utc=r['start_utc'], ask=a, bid=b, mid=mid, rung=rg, pos='LOWEST' if rg == allr[k] else 'HIGHER'))
    return out, d
def prewarm():
    sh, ns = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 1)
    U1, _ = universe(NBA, STATS); tk = {x['ticker'] for x in U1}
    if os.path.exists(NHL): U2, _ = universe(NHL, ('KXNHLPTS', 'KXNHLSOG')); tk |= {x['ticker'] for x in U2}
    tk = sorted(tk); res, _ = A9.load_results(); need = [t for i, t in enumerate(tk) if t not in res and i % ns == sh]
    print('shard', sh, 'tickers', len(tk), 'missing', len(need), flush=True); r2, cp = F.results(); n = F.settle_public(need, r2, cp, max_get=50000); print('shard', sh, 'GETs', n, flush=True)
def boot(v, cl): m, ci = X.boot_mean(v, cl); return X.pp(m), [X.pp(ci[0]), X.pp(ci[1])]
def cell(S, label):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]
    e, eg = boot([x['e'] for x in S], g); _, ed = boot([x['e'] for x in S], dd); hm, hmg = boot([x['y'] - x['mid'] for x in S], g); _, hmd = boot([x['y'] - x['mid'] for x in S], dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), mid=round(float(np.mean([x['mid'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4),
                hit_minus_mid_pp=hm, hit_minus_mid_CI95_game_pp=hmg, hit_minus_mid_CI95_date_pp=hmd, e_ask_c=e, e_CI95_game_c=eg, e_CI95_date_c=ed)
def settle(U, res):
    S = []; miss = 0
    for x in U:
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): miss += 1; continue
        x = dict(x); x['y'] = 1.0 if r == 'yes' else 0.0; x['e'] = X.e_leg(x['y'], x['ask']); st = datetime.datetime.fromtimestamp(A9.T(x['start_utc']), PT); x['legdate'] = st.strftime('%Y-%m-%d'); x['game'] = M.gk(x['ticker']); x['half'] = 'H1' if x['legdate'] <= H1_END else 'H2'; S.append(x)
    return S, miss
def halves(S, label):
    return {'ALL': cell(S, f'{label} ALL'), 'H1': cell([x for x in S if x['half'] == 'H1'], f'{label} H1 (Oct 21-Nov 10)'), 'H2': cell([x for x in S if x['half'] == 'H2'], f'{label} H2 (Nov 11-Dec 1)')}
def holds(h):
    a, b = h['H1'], h['H2']
    if not a.get('n') or not b.get('n'): return False
    return bool(a['hit_minus_mid_pp'] > 0 and b['hit_minus_mid_pp'] > 0 and b['hit_minus_mid_CI95_game_pp'][0] > 0 and b['hit_minus_mid_CI95_date_pp'][0] > 0)
def score():
    Reg.n = 0; res, scal = A9.load_results(); out = dict(spec='exp240_SPEC_nba_yes_lean.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), m_start=M_START)
    U, d = universe(NBA, STATS); S, miss = settle(U, res); out['nba_counts'] = dict(candidate_yes_legs=len(U), settled=len(S), unsettled_or_scalar=miss, of_which_scalar=sum(1 for x in U if x['ticker'] in scal))
    R = {}; R['pooled'] = halves(S, 'NBA YES pooled (pts/reb/ast/3pt)')
    R['by_stat'] = {st: halves([x for x in S if STATS[x['series']] == st], f'NBA YES {st}') for st in ('points', 'rebounds', 'assists', 'threes')}
    R['by_position'] = {pos: halves([x for x in S if x['pos'] == pos], f'NBA YES {pos} rung') for pos in ('LOWEST', 'HIGHER')}
    R['by_stat_position'] = {f'{st}|{pos}': cell([x for x in S if STATS[x['series']] == st and x['pos'] == pos], f'NBA YES {st} {pos}') for st in ('points', 'rebounds', 'assists', 'threes') for pos in ('LOWEST', 'HIGHER')}
    out['nba'] = R; out['nba_pass'] = holds(R['pooled'])
    N = {}
    if os.path.exists(NHL):
        U2, d2 = universe(NHL, ('KXNHLPTS', 'KXNHLSOG')); S2, miss2 = settle(U2, res); out['nhl_counts'] = dict(extract_series_counts=d2['series_counts'], candidate_yes_legs=len(U2), settled=len(S2), unsettled_or_scalar=miss2)
        for se in ('KXNHLPTS', 'KXNHLSOG'):
            N[se] = {pos: halves([x for x in S2 if x['series'] == se and x['pos'] == pos], f'NHL {se} YES {pos}') for pos in ('LOWEST', 'HIGHER')}
        out['nhl'] = N; out['nhl_low_rung_holds'] = {se: holds(N[se]['LOWEST']) for se in N}
    out['verdict'] = dict(rule='PASS iff pooled NBA YES hit-mid >0 in H1 and H2 and H2 CI lower >0 on game and date clusters', NBA_YES=('PASS: freeze forward ledger' if out['nba_pass'] else 'NOT SUPPORTED: freeze nothing'), V310a_NHL_low_rung=out.get('nhl_low_rung_holds'))
    out['m'] = dict(m_start=M_START, cells=Reg.n, m_new=M_START + Reg.n)
    json.dump(out, open(os.path.join(H, 'exp240_nba_yes_lean_results.json'), 'w'), indent=1, default=float)
    def ln(c):
        if not c.get('n'): return f"{c['label']}: n=0"
        return f"{c['label']}: n {c['n']} games {c['n_games']} dates {c['date_min']}..{c['date_max']} n_days {c['n_days']}{' TOO SHORT' if c['n_days']<14 else ''} hit {c['hit']*100:.1f}% mid {c['mid']*100:.1f} ask {c['ask']*100:.1f}c | hit-mid {c['hit_minus_mid_pp']:+.2f}pp game {c['hit_minus_mid_CI95_game_pp']} date {c['hit_minus_mid_CI95_date_pp']} | e {c['e_ask_c']:+.2f}c game {c['e_CI95_game_c']} date {c['e_CI95_date_c']}"
    t = [f"# Exp 240 ({out['run_at']}) NBA YES lean split holdout; m {out['m']}", f"NBA counts {out['nba_counts']}", f"NHL counts {out.get('nhl_counts')}", f"VERDICT {out['verdict']}", '']
    for k, h in R['pooled'].items(): t.append('- ' + ln(h))
    for st, h in R['by_stat'].items(): t += ['- ' + ln(v) for v in h.values()]
    for pos, h in R['by_position'].items(): t += ['- ' + ln(v) for v in h.values()]
    t += ['- ' + ln(v) for v in R['by_stat_position'].values()]
    for se, h in N.items():
        for pos, hh in h.items(): t += ['- ' + ln(v) for v in hh.values()]
    open(os.path.join(H, 'exp240_nba_yes_lean_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    {'extract_nhl': extract_nhl, 'prewarm': prewarm, 'score': score}.get(c, lambda: print(__doc__))()
