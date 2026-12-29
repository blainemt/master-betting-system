#!/usr/bin/env python3
"""Exp 239: Scout #247 NBA threes tails on the Oct 21-Dec 2 NBA ladder snapshots. Spec exp239_SPEC_nba_threes_tails.md (hash in exp239_SHA256.txt). PAPER, read-only on data/snapshots.db (mode=ro).
  python3 exp239_nba_threes_tails.py extract   read-only pass: last snapshot per NBA prop ticker with 0 < lead <= 6h -> exp239_data/neartip6h_nba.json (no outcomes)
  python3 exp239_nba_threes_tails.py prewarm   public GETs (sharded) for missing NBA prop results -> shared append-only pools/results_public_cache.jsonl
  python3 exp239_nba_threes_tails.py score     hit-mid / e tables and verdicts -> exp239_nba_threes_tails_results.json / .md"""
import os, sys, json, sqlite3, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
M, F = X.M, X.F
D = os.path.join(H, 'exp239_data'); SNAP = os.path.join(D, 'neartip6h_nba.json'); DB = 'file:/workspace/master-betting/data/snapshots.db?mode=ro'
C229 = os.path.join(H, 'exp229_data', 'event_results.jsonl'); C230 = os.path.join(H, 'exp230_data', 'event_results_extra.jsonl'); PUB = os.path.join(H, 'pools', 'results_public_cache.jsonl')
PT = datetime.timezone(datetime.timedelta(hours=-8)); M_START = 4008
SER = {'KXNBA3PT': 'threes', 'KXNBAPTS': 'points', 'KXNBAREB': 'rebounds', 'KXNBAAST': 'assists'}
def T(s): return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
class Reg: n = 0
def extract():
    os.makedirs(D, exist_ok=True); c = sqlite3.connect(DB, uri=True, timeout=30); last = {}; n = 0; ts = {}
    q = "select ticker,series,kalshi_event,start_utc,yes_bid,yes_ask,no_bid,no_ask,fetched_at from kalshi_ladder_snapshot where league='nba' and series in ('KXNBA3PT','KXNBAPTS','KXNBAREB','KXNBAAST') and start_utc >= '2026-10-21' and start_utc < '2026-12-03T00:00'"
    for tk, se, ke, st, yb, ya, nb, na, fa in c.execute(q):
        n += 1
        if not st or not fa: continue
        if st not in ts: ts[st] = T(st)
        lead = (ts[st] - T(fa)) / 3600.0
        if lead <= 0 or lead > 6: continue
        if tk not in last or lead < last[tk]['lead_h']: last[tk] = dict(ticker=tk, series=se, kalshi_event=ke, start_utc=st, yes_bid=yb, yes_ask=ya, no_bid=nb, no_ask=na, fetched_at=fa, lead_h=round(lead, 4))
    json.dump(dict(rows_scanned=n, n_tickers=len(last), legs=list(last.values())), open(SNAP, 'w')); print('rows', n, 'tickers', len(last))
def load_results():
    res = {}; scal = set()
    for p in (C229, C230):
        if os.path.exists(p):
            for l in open(p):
                if not l.strip(): continue
                j = json.loads(l)
                for t, m in (j.get('markets') or {}).items():
                    if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): res[t] = m['result']
                    elif m.get('result') == 'scalar': scal.add(t)
    if os.path.exists(PUB):
        for l in open(PUB):
            try: t = json.loads(l); res.setdefault(t['ticker'], t['result'])
            except Exception: pass
    return res, scal
def candidates():
    d = json.load(open(SNAP)); out = []
    for r in d['legs']:
        for side, b, a in (('yes', r['yes_bid'], r['yes_ask']), ('no', r['no_bid'], r['no_ask'])):
            if b is None or a is None: continue
            a, b = float(a), float(b)
            if not (0 < b < a < 1): continue
            mid = (a + b) / 2
            if not (0.80 - 1e-9 <= mid < 0.99): continue
            out.append(dict(ticker=r['ticker'], side=side, series=r['series'], stat=SER[r['series']], start_utc=r['start_utc'], lead=r['lead_h'], ask=a, bid=b, mid=mid))
    return out, d
def prewarm():
    sh, ns = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 1)
    legs, d = candidates(); tk = sorted({x['ticker'] for x in legs}); res, _ = load_results(); need = [t for i, t in enumerate(tk) if t not in res and i % ns == sh]
    print('shard', sh, 'candidate tickers', len(tk), 'missing results', len(need), flush=True); r2, cp = F.results(); n = F.settle_public(need, r2, cp, max_get=50000); print('shard', sh, 'GETs', n, flush=True)
def boot(v, cl): m, ci = X.boot_mean(v, cl); return X.pp(m), [X.pp(ci[0]), X.pp(ci[1])]
def cell(S, label):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]
    e, eg = boot([x['e'] for x in S], g); _, ed = boot([x['e'] for x in S], dd); hm, hmg = boot([x['y'] - x['mid'] for x in S], g); _, hmd = boot([x['y'] - x['mid'] for x in S], dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), mid=round(float(np.mean([x['mid'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4),
                spread_c=round(float(np.mean([100 * (x['ask'] - x['bid']) for x in S])), 2), hit_minus_mid_pp=hm, hit_minus_mid_CI95_game_pp=hmg, hit_minus_mid_CI95_date_pp=hmd, e_ask_c=e, e_CI95_game_c=eg, e_CI95_date_c=ed)
def rung(t):
    try: return int(t.split('-')[-1])
    except ValueError: return None
def player(t):
    p = t.split('-'); return (p[1], p[2]) if len(p) == 4 else None
def score():
    Reg.n = 0; legs, d = candidates(); res, scal = load_results(); c = collections.Counter(candidate_sides=len(legs)); S = []
    for x in legs:
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): c['no_yes_no_result_scalar_or_unknown'] += 1; continue
        x['y'] = 1.0 if r == x['side'] else 0.0; x['e'] = X.e_leg(x['y'], x['ask']); st = datetime.datetime.fromtimestamp(T(x['start_utc']), PT); x['legdate'] = st.astimezone(PT).strftime('%Y-%m-%d'); x['game'] = M.gk(x['ticker']); x['rung'] = rung(x['ticker']); S.append(x)
    c['settled_sides'] = len(S); out = dict(spec='exp239_SPEC_nba_threes_tails.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), counts=dict(c), snapshot_rows_scanned=d['rows_scanned'], snapshot_tickers_last_le6h=d['n_tickers'], m_start=M_START)
    top = {}
    for x in S:
        if x['stat'] == 'threes' and x['side'] == 'no' and x['rung'] is not None:
            p = player(x['ticker']); top[p] = max(top.get(p, 0), x['rung'])
    cells = {}
    cells['THREE_YES_low_rung_1'] = cell([x for x in S if x['stat'] == 'threes' and x['side'] == 'yes' and x['rung'] == 1], 'threes YES low rung (1+)')
    cells['THREE_NO_high_rung'] = cell([x for x in S if x['stat'] == 'threes' and x['side'] == 'no'], 'threes NO (scout: all rungs)')
    for st in ('points', 'rebounds', 'assists'):
        for sd in ('yes', 'no'): cells[f'CTL_{st}_{sd}'] = cell([x for x in S if x['stat'] == st and x['side'] == sd], f'control {st} {sd.upper()}')
    prim = list(cells); out['primary_cells'] = cells
    sens = dict(THREE_YES_rung_le2=cell([x for x in S if x['stat'] == 'threes' and x['side'] == 'yes' and x['rung'] is not None and x['rung'] <= 2], 'sensitivity threes YES rung <=2'),
                THREE_NO_highest_rung_for_player=cell([x for x in S if x['stat'] == 'threes' and x['side'] == 'no' and x['rung'] is not None and x['rung'] == top.get(player(x['ticker']))], 'sensitivity threes NO on highest rung for that player'))
    out['sensitivity_cells'] = sens
    out['all_rungs_threes_yes'] = cell([x for x in S if x['stat'] == 'threes' and x['side'] == 'yes'], 'descriptive threes YES all rungs'); Reg.n -= 1
    ys = cells['THREE_YES_low_rung_1']; no = cells['THREE_NO_high_rung']
    kill = bool((ys.get('n') and ys['hit_minus_mid_pp'] <= 0) or (no.get('n') and no['hit_minus_mid_pp'] <= 0))
    def shrink(c):
        if not c.get('n'): return dict(game=None, date=None)
        return dict(game_lower_CI_pp=c['hit_minus_mid_CI95_game_pp'][0], date_lower_CI_pp=c['hit_minus_mid_CI95_date_pp'][0], lower_CI_exceeds_plus1pp_game=bool(c['hit_minus_mid_CI95_game_pp'][0] > 1), lower_CI_exceeds_plus1pp_date=bool(c['hit_minus_mid_CI95_date_pp'][0] > 1))
    out['verdict'] = dict(rule='KILL if either threes side has hit minus mid point estimate <= 0', verdict='KILLED' if kill else 'SUPPORTED-AS-CANDIDATE', yes_hit_minus_mid=ys.get('hit_minus_mid_pp'), no_hit_minus_mid=no.get('hit_minus_mid_pp'),
                          shrunk_check=dict(threes_YES=shrink(ys), threes_NO=shrink(no)))
    out['m'] = dict(m_start=M_START, cells=Reg.n, m_new=M_START + Reg.n)
    json.dump(out, open(os.path.join(H, 'exp239_nba_threes_tails_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 239 ({out['run_at']}) Scout #247 NBA threes tails, Oct 21-Dec 2 ladder snapshots, last snapshot 0<lead<=6h", f"counts {out['counts']}; snapshot tickers {d['n_tickers']}", '']
    for k, c_ in list(cells.items()) + list(sens.items()) + [('desc', out['all_rungs_threes_yes'])]:
        if not c_.get('n'): t.append(f"- {c_['label']}: n=0"); continue
        t.append(f"- {c_['label']}: n {c_['n']} games {c_['n_games']} dates {c_['date_min']}..{c_['date_max']} n_days {c_['n_days']} {c_['flag'] if 'TOO' in c_['flag'] else ''} hit {c_['hit']*100:.1f}% mid {c_['mid']*100:.1f} ask {c_['ask']*100:.1f}c | hit-mid {c_['hit_minus_mid_pp']:+.2f}pp game {c_['hit_minus_mid_CI95_game_pp']} date {c_['hit_minus_mid_CI95_date_pp']} | e {c_['e_ask_c']:+.2f}c game {c_['e_CI95_game_c']} date {c_['e_CI95_date_c']}")
    t += ['', f"VERDICT {json.dumps(out['verdict'])}", f"m {out['m']}"]
    open(os.path.join(H, 'exp239_nba_threes_tails_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'extract': extract()
    elif c == 'prewarm': prewarm()
    elif c == 'score': score()
    else: print(__doc__)
