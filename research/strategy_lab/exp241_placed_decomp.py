#!/usr/bin/env python3
"""Exp 241 (IDEA-311 + V-311a): decompose placed-leg e vs the matching snapshots.db ladder cells (NBA, then NHL). Spec exp241_SPEC_placed_decomp.md (hash in exp241_SHA256.txt).
PAPER, read-only: snapshots.db mode=ro; Kalshi public unauthenticated GETs only (batch /markets?tickers=). Intermediate ladder files stay untracked (exp241_data/).
  python3 exp241_placed_decomp.py extract | prewarm | score"""
import os, sys, json, gzip, sqlite3, datetime, collections, hashlib, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
import exp233_placed_veto as P
M, F, L = X.M, X.F, X.L
D = os.path.join(H, 'exp241_data'); DB = A9.DB; PT = A9.PT; E237 = os.path.join(H, 'exp237_backfill'); M_START = None
API = 'https://api.elections.kalshi.com'
BUCKETS = [('0-3', 0, 3), ('3-6', 3, 6), ('6-12', 6, 12), ('12-24', 12, 24), ('24+', 24, 1e9)]
BANDS = [('.50-.80', 0.50, 0.80), ('.80-.86', 0.80, 0.86), ('.86-.92', 0.86, 0.92), ('.92-.99', 0.92, 0.99)]
class Reg: n = 0
def bucket(lead):
    for nm, lo, hi in BUCKETS:
        if lo <= lead < hi: return nm
def band(a):
    for nm, lo, hi in BANDS:
        if lo - 1e-9 <= a < hi - 1e-9 or (hi >= 0.99 and lo <= a <= hi + 1e-9): return nm
def rung(t):
    try: return int(t.split('-')[-1])
    except ValueError: return None
def pkey(t):
    p = t.split('-'); return (p[0], p[1], p[2]) if len(p) == 4 else None
def lpath(lg): return os.path.join(D, f'ladder_{lg}.json.gz')
def extract():
    os.makedirs(D, exist_ok=True); T = A9.T; c = sqlite3.connect(DB, uri=True, timeout=60)
    for lg in ('nba', 'nhl'):
        ladder = {}; code2start = {}; minrung = {}; n = 0; ts = {}
        q = f"select ticker,series,start_utc,yes_bid,yes_ask,no_bid,no_ask,fetched_at from kalshi_ladder_snapshot where league='{lg}' and start_utc >= '2026-10-21' and start_utc < '2026-12-03T00:00'"
        for tk, se, st, yb, ya, nb, na, fa in c.execute(q):
            n += 1
            if not st or not fa: continue
            p = tk.split('-')
            if len(p) >= 2: code2start.setdefault(p[1], st)
            k = pkey(tk); rg = rung(tk)
            if k and rg is not None and rg < minrung.get(k, 10 ** 9): minrung[k] = rg
            if st not in ts: ts[st] = T(st)
            lead = (ts[st] - T(fa)) / 3600.0
            if lead <= 0: continue
            b = bucket(lead)
            for side, bid, ask in (('yes', yb, ya), ('no', nb, na)):
                if ask is None or bid is None or ask < 0.5 or ask > 0.99 or not (0 < bid < ask): continue
                key = (tk, side, b)
                if key not in ladder or lead < ladder[key][0]: ladder[key] = (round(lead, 3), float(ask), float(bid))
        rows = [[k[0], k[1], k[2], v[0], v[1], v[2]] for k, v in ladder.items()]
        with gzip.open(lpath(lg), 'wt') as f: json.dump(dict(rows_scanned=n, code2start=code2start, minrung=[[list(k), v] for k, v in minrung.items()], ladder=rows), f)
        print(lg, 'rows', n, 'ladder entries', len(rows), 'games', len(code2start), flush=True)
    hs = [f"{hashlib.sha256(open(lpath(lg), 'rb').read()).hexdigest()}  exp241_data/ladder_{lg}.json.gz  {os.path.getsize(lpath(lg))} bytes" for lg in ('nba', 'nhl')]; open(os.path.join(D, 'HASHES.txt'), 'w').write('\n'.join(hs) + '\n'); print(hs)
def load_ladder(lg):
    d = json.load(gzip.open(lpath(lg), 'rt')); d['minrung'] = {tuple(k): v for k, v in d['minrung']}; return d
def placed_raw():
    lk = json.load(open(os.path.join(E237, 'lacking_tickets.json')))['tickets']; combos = json.load(open(os.path.join(E237, 'raw', 'combo_legs.json'))); cache = json.load(open(os.path.join(E237, 'raw', 'candle_asks.json'))); legs = {}
    for t in sorted(lk, key=lambda t: lk[t].get('placed_at') or ''):
        c = combos.get(t, {})
        if c.get('status') != 'ok': continue
        for l in c['legs']:
            k = (l['market_ticker'], l['side']); r = cache.get(f"{t}|{l['market_ticker']}|{l['side']}", {}); e = legs.setdefault(k, dict(ticker=k[0], side=k[1], ask=None, placed_at=None))
            if e['ask'] is None and r.get('ask') is not None: e['ask'] = r['ask']; e['placed_at'] = lk[t]['placed_at']
    return [x for x in legs.values() if x['ask'] is not None and 0 < x['ask'] < 1]
def tickers_needed():
    tk = {x['ticker'] for x in placed_raw()}
    tk |= {x['ticker'] for x in P.collect()[0]}
    for lg in ('nba', 'nhl'):
        if os.path.exists(lpath(lg)): tk |= {r[0] for r in load_ladder(lg)['ladder']}
    return sorted(tk)
def gj(path, tries=4):
    for a in range(tries):
        try:
            with urllib.request.urlopen(API + path, timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            time.sleep(2 * (a + 1))
        except Exception: time.sleep(2 * (a + 1))
    return None
def prewarm():
    tk = tickers_needed(); res, scal = A9.load_results(); need = [t for t in tk if t not in res and t not in scal]; print('tickers', len(tk), 'missing', len(need), flush=True); r2, cp = F.results()
    batches = [need[i:i + 40] for i in range(0, len(need), 40)]
    def one(b):
        d = gj('/trade-api/v2/markets?limit=200&tickers=' + ','.join(b)); got = {m['ticker']: m for m in (d or {}).get('markets', []) or []}
        miss = [t for t in b if t not in got]
        if miss:
            d2 = gj('/trade-api/v2/historical/markets?limit=200&tickers=' + ','.join(miss))
            for m in (d2 or {}).get('markets', []) or []: got[m['ticker']] = m
        return got
    n = 0
    with ThreadPoolExecutor(6) as ex:
        for got in ex.map(one, batches):
            for t, m in got.items():
                n += 1
                if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): open(cp, 'a').write(json.dumps(dict(ticker=t, result=m['result'], fetched_at=F.now_pt())) + '\n')
    print('fetched markets', n, flush=True)
def C(label, S):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]; m, ci = X.boot_mean([x['e'] for x in S], g)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), e_ask_c=X.pp(m), e_CI95_game_c=[X.pp(ci[0]), X.pp(ci[1])])
def effect(label, a, b, games):
    Reg.n += 1; d = np.asarray(a) - np.asarray(b); m, ci = X.boot_mean(d, games); return dict(label=label, diff_c=X.pp(m), CI95_game_c=[X.pp(ci[0]), X.pp(ci[1])], excludes_0=bool(ci[0] > 0 or ci[1] < 0))
def decomp(lg, name, placed_all, res, scal):
    d = load_ladder(lg); code2start = d['code2start']; minrung = d['minrung']; pre = 'KXNBA' if lg == 'nba' else 'KXNHL'; T = A9.T; out = dict(league=lg)
    cells = collections.defaultdict(lambda: [0.0, 0.0, 0])   # key -> sum e, sum hit, n
    def add(key, e, y): c = cells[key]; c[0] += e; c[1] += y; c[2] += 1
    def rp(tk):
        k = pkey(tk); 
        if not k or k not in minrung: return 'n/a'
        return 'LOWEST' if rung(tk) == minrung[k] else 'HIGHER'
    lad = 0; ladd_miss = 0; s0n = [0.0, 0]
    for tk, side, b, lead, ask, bid in d['ladder']:
        r = res.get(tk)
        if r not in ('yes', 'no'): ladd_miss += 1; continue
        y = 1.0 if r == side else 0.0; e = X.e_leg(y, ask); se = tk.split('-')[0]; bn = band(ask)
        if bn is None: continue
        lad += 1; rpn = rp(tk)
        add(('S1', se, side, b), e, y); add(('S2', se, side, rpn, b), e, y); add(('S3', se, side, rpn, bn, b), e, y)
        add(('cellrp', se, side, rpn, b), e, y)
        if b == '0-3': s0n[0] += e; s0n[1] += 1
    S0 = s0n[0] / s0n[1]
    cm = lambda key: (cells[key][0] / cells[key][2]) if cells[key][2] else None
    cn = lambda key: cells[key][2]
    PL = []; cnt = collections.Counter(); sc = datetime.datetime.fromtimestamp
    for x in placed_all:
        if not x['ticker'].startswith(pre): continue
        cnt['placed_' + lg + '_priced'] += 1
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): cnt['unsettled_or_scalar'] += 1; continue
        y = 1.0 if r == x['side'] else 0.0; st = code2start.get(x['ticker'].split('-')[1])
        if st is None: cnt['no_start_in_db_window'] += 1; continue
        lead = (T(st) - T(x['placed_at'])) / 3600.0
        if lead <= 0: cnt['placed_after_tip'] += 1; continue
        bn = band(x['ask'])
        if bn is None: cnt['ask_outside_.50-.99'] += 1; continue
        se = x['ticker'].split('-')[0]; b = bucket(lead); rpn = rp(x['ticker'])
        k3 = ('S3', se, x['side'], rpn, bn, '0-3'); k4 = ('S3', se, x['side'], rpn, bn, b)
        if cn(k3) < 20 or cn(k4) < 20: cnt['dropped_ladder_cell_lt20'] += 1; continue
        z = dict(x); z.update(y=y, e=X.e_leg(y, x['ask']), game=M.gk(x['ticker']), legdate=L.tkdate(x['ticker']), lead=lead, leadb=b, series=se, rpos=rpn, band=bn)
        z['s1'] = cm(('S1', se, x['side'], '0-3')); z['s2'] = cm(('S2', se, x['side'], rpn, '0-3')); z['s3'] = cm(k3); z['s4'] = cm(k4)
        if z['s1'] is None or z['s2'] is None: cnt['dropped_coarse_cell_empty'] += 1; continue
        PL.append(z)
    out['counts'] = dict(cnt, ladder_entries_settled_ask_50_99=lad, ladder_entries_unsettled_or_scalar=ladd_miss, matched_M=len(PL))
    out['S0_ladder_baseline_c'] = X.pp(S0 / 100 * 100 / 100) if False else round(S0 * 100, 2)
    if not PL: out['note'] = 'no matched placed legs'; return out
    g = [z['game'] for z in PL]; P_ = [z['e'] for z in PL]; s = {k: [z[k] for z in PL] for k in ('s1', 's2', 's3', 's4')}; s0 = [S0] * len(PL)
    out['M_cell'] = C(f'{name} placed matched M', PL); out['M_lead_hours_mean'] = round(float(np.mean([z['lead'] for z in PL])), 2); out['M_lead_bucket_counts'] = dict(collections.Counter(z['leadb'] for z in PL))
    out['means_c'] = dict(P=X.pp(np.mean(P_)), S0=X.pp(S0), S1=X.pp(np.mean(s['s1'])), S2=X.pp(np.mean(s['s2'])), S3=X.pp(np.mean(s['s3'])), S4=X.pp(np.mean(s['s4'])))
    out['effects'] = {'stat_side_mix S1-S0': effect(f'{name} S1-S0', s['s1'], s0, g), 'rung_mix S2-S1': effect(f'{name} S2-S1', s['s2'], s['s1'], g), 'ask_band_mix S3-S2': effect(f'{name} S3-S2', s['s3'], s['s2'], g),
                      'lead_time S4-S3': effect(f'{name} S4-S3', s['s4'], s['s3'], g), 'within_cell_selection P-S4': effect(f'{name} P-S4', P_, s['s4'], g), 'total P-S0': effect(f'{name} P-S0', P_, s0, g)}
    cg = collections.defaultdict(list)
    for z in PL: cg[(z['series'], z['side'], z['rpos'], z['leadb'])].append(z)
    tab = []
    for k, v in sorted(cg.items(), key=lambda kv: -len(kv[1])):
        if len(v) < 30: continue
        Reg.n += 1; lc = cm(('cellrp',) + k[:3] + (k[3],)); tab.append(dict(series=k[0], side=k[1], rung_pos=k[2], lead_bucket=k[3], n_placed=len(v), games=len({z['game'] for z in v}), placed_e_c=X.pp(np.mean([z['e'] for z in v])), ladder_S4_e_c=X.pp(np.mean([z['s4'] for z in v])), ladder_cell_all_asks_e_c=None if lc is None else X.pp(lc), ladder_n=cn(('cellrp',) + k[:3] + (k[3],)), placed_mean_ask=round(float(np.mean([z['ask'] for z in v])), 3)))
    out['cell_table'] = tab
    return out
def shares(S, label):
    tot_m = sum(1 for x in S if x['y'] == 0); tot_def = -sum(x['e'] for x in S); o = dict(label=label, n_legs=len(S), misses=tot_m, e_sum_c=round(100 * sum(x['e'] for x in S), 1))
    for nm, pres in (('NFL', ('KXNFL',)), ('CFB', ('KXNCAAF',)), ('NFL+CFB', ('KXNFL', 'KXNCAAF'))):
        Reg.n += 1; sub = [x for x in S if x['ticker'].startswith(pres)]
        o[nm] = dict(n_legs=len(sub), share_of_legs=round(len(sub) / len(S), 4), misses=sum(1 for x in sub if x['y'] == 0), share_of_misses=round(sum(1 for x in sub if x['y'] == 0) / tot_m, 4) if tot_m else None, e_sum_c=round(100 * sum(x['e'] for x in sub), 1), share_of_e_deficit=round(-sum(x['e'] for x in sub) / tot_def, 4) if tot_def > 0 else None, mean_e_c=X.pp(np.mean([x['e'] for x in sub])) if sub else None)
    return o
def score():
    Reg.n = 0; res, scal = A9.load_results(); placed = placed_raw(); out = dict(spec='exp241_SPEC_placed_decomp.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), n_placed_priced_legs=len(placed))
    out['NBA'] = decomp('nba', 'NBA', placed, res, scal); out['V311a_NHL'] = decomp('nhl', 'NHL', placed, res, scal)
    S37 = []
    for x in placed:
        r = res.get(x['ticker'])
        if r in ('yes', 'no'): y = 1.0 if r == x['side'] else 0.0; S37.append(dict(ticker=x['ticker'], side=x['side'], ask=x['ask'], y=y, e=X.e_leg(y, x['ask'])))
    out['shares_exp237'] = shares(S37, 'Exp 237 priced settled placed legs')
    legs, diag = P.collect(); G, nget = P.grade(legs); u = {(x['ticker'], x['side']): x for x in S37}
    for x in G: u[(x['ticker'], x['side'])] = dict(ticker=x['ticker'], side=x['side'], ask=x['ask'], y=x['y'], e=x['e'])
    out['shares_union_exp237_exp233'] = shares(list(u.values()), 'Union Exp 237 + Exp 233 placed legs (all dates)')
    G33 = [x for x in G]; out['exp233_descriptive'] = {lg: C(f'Exp 233 placed {lg} legs (Nov 30-Dec 8, descriptive)', [x for x in G33 if x['ticker'].startswith(pre)]) for lg, pre in (('nba', 'KXNBA'), ('nhl', 'KXNHL'))}
    out['m'] = dict(cells=Reg.n)
    json.dump(out, open(os.path.join(H, 'exp241_placed_decomp_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 241 ({out['run_at']}) placed-leg decomposition; cells counted {Reg.n}", '']
    for nm in ('NBA', 'V311a_NHL'):
        o = out[nm]; t += [f"## {nm}", f"counts {o['counts']}", f"S0 baseline {o.get('S0_ladder_baseline_c')}c; means {o.get('means_c')}; M lead mean {o.get('M_lead_hours_mean')}h buckets {o.get('M_lead_bucket_counts')}", f"M cell {o.get('M_cell')}"]
        for k, v in (o.get('effects') or {}).items(): t.append(f"- {k}: {v['diff_c']:+.2f}c {v['CI95_game_c']} excludes0={v['excludes_0']}")
        for r in o.get('cell_table') or []: t.append(f"  cell {r}")
    t += ['', f"shares exp237: {json.dumps(out['shares_exp237'])}", f"shares union: {json.dumps(out['shares_union_exp237_exp233'])}", f"exp233 descriptive: {json.dumps(out['exp233_descriptive'])}"]
    open(os.path.join(H, 'exp241_placed_decomp_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t)[:6000])
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    {'extract': extract, 'prewarm': prewarm, 'score': score}.get(c, lambda: print(__doc__))()
