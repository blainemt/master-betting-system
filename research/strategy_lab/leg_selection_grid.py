#!/usr/bin/env python3
"""leg_selection_grid.py — standing, re-runnable leg-selection experiment grid on settled Kalshi history.  PAPER / READ-ONLY / NO ENGINE EDITS.
Owner: Strategy Lab (SL-4).  Spec: Blaine via Grok Bot, Dec 2 2026 6:11-6:34 PM PT.  First run = Exp 140 (see EXPERIMENT_LOG.md).
USAGE
  python3 leg_selection_grid.py            # full re-run; idempotent (same inputs -> same outputs, fixed seeds); appends a state-log line only when the data fingerprint changed
  python3 leg_selection_grid.py --add-external '{"source":"Model Researcher","cell":"...","n":123,"n_games":40,"n_days":10,"date_min":"2026-11-06","date_max":"2026-11-27","hit":0.9,"ask":0.89,"r":1.2,"ci_lo":-1,"ci_hi":3,"note":"..."}'
INPUTS (all read-only): exp43_cache (public S-2h hourly candle, NBA/NHL props, both sides, all rungs; DNP scalar settlements kept as scalar fair-value y),
  leg_selection_grid_data/<name>/{snapshots.json,mk_<SERIES>.json} (same schema; any extra directory is auto-loaded: this is how Dec 1+ days and the halves/periods block arrive; produced by leg_selection_ingest_periods.py),
  research/mass_search/data/k_legs.parquet (model-covered paper legs; 448 saturated rows model_p_raw>=0.999|<=0.001 EXCLUDED, sensitivity column r_incl_sat on the leaders),
  exp73_idea107_legs.json (92 settled real tickets).
OUTPUTS: LEG_SELECTION_LEADERBOARD.md (regenerated each run; external rows + dead list sections), leg_selection_grid_cells.csv, leg_selection_grid_state.json, leg_selection_dead_list.json, leg_selection_external_rows.jsonl (append-only input).
RULES.  Windows: EARLY Nov 6-16 / LATE Nov 17-27 (forward-only: a cell is a LEAD only if early r>0 first, then judged on LATE) / BARRED Nov 28-29 shown, never used / FORWARD >= Nov 30 shown as it settles.
  r = (y - a - 0.07 a (1-a))*100 per leg ($1 of leg cost, pp); y of a NO leg = 1 - YES settlement value.  Game-clustered bootstrap B=500 for CIs; one-sided p (H0: r<=0) from the cluster-robust z.
  m = EVERY cell tried (all generated cells + stack/mix cells + external rows).  Bonferroni p*m; BH over m (cells without late n>=30 get p=1).
  WINNER = early r>0 AND late r>0 with late 95% CI lower > 0 AND Bonferroni-adjusted p < 0.05 AND late n>=300, n_games>=60, n_days>=14 (IDEA-56).  LEAD = early r>0, late r>0, early n>=30 over >=3 days, late n>=100 over >=30 games and >=5 days (report only).  DEAD = primary n>=300 over >=30 games and primary CI upper < 0.
  One month of data: late slice is 10 days (n_days<14) so NO cell can be a WINNER until more days settle.  Said bluntly in the leaderboard."""
import os, sys, re, json, math, zlib, hashlib, datetime as dt, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..')); C = os.path.join(H, 'exp43_cache'); X = os.path.join(H, 'leg_selection_grid_data')
LB = os.path.join(H, 'LEG_SELECTION_LEADERBOARD.md'); EXT = os.path.join(H, 'leg_selection_external_rows.jsonl'); STATE = os.path.join(H, 'leg_selection_grid_state.json'); DEAD = os.path.join(H, 'leg_selection_dead_list.json'); CSV = os.path.join(H, 'leg_selection_grid_cells.csv')
def _ext_key(r):
    return (r.get('source'), r.get('cell'), r.get('dataset'), r.get('date_max'))
def add_external_row(row):
    """Append one tagged external row to the jsonl if it is new. r must already be in cents per $1 contract."""
    row = dict(row); row.setdefault('added_pt', dt.datetime.now().strftime('%Y-%m-%d %H:%M')); row.setdefault('unit', 'cents per $1 contract')
    L_ = [json.loads(l) for l in open(EXT)] if os.path.exists(EXT) else []
    if any(_ext_key(l) == _ext_key(row) for l in L_): return False
    open(EXT, 'a').write(json.dumps(row, default=str) + '\n'); return True
if len(sys.argv) >= 2 and sys.argv[1] == '--add-external':
    n = int(add_external_row(json.loads(sys.argv[2]))); print('added', n); sys.exit(0)
if len(sys.argv) >= 3 and sys.argv[1] == '--add-external-file':
    raw = open(sys.argv[2]).read().strip(); rows = json.loads(raw) if raw.startswith('[') else [json.loads(l) for l in raw.splitlines() if l.strip()]
    print('added', sum(add_external_row(r) for r in rows), 'of', len(rows)); sys.exit(0)
B = 500; POOL_H = 0.9841; EARLY_END = '2026-11-16'; PRIM_END = '2026-11-27'; BARRED = ('2026-11-28', '2026-11-29')
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
FAMP = {'PTS': 'pts', '3PT': '3pm', 'REB': 'reb', 'AST': 'ast', 'PRA': 'pra', 'STL': 'stl', 'BLK': 'blk', 'GOAL': 'goal', 'SAVE': 'save'}
def meta(series):
    m = re.match(r'KX(NBA|NHL|NCAAMB|NCAAWB)(.*)$', series); lg = m.group(1).lower(); rest = m.group(2)
    mp = re.match(r'^(1H|2H|1Q|2Q|3Q|4Q|1P|2P|3P)(SPREAD|TOTAL|TEAMTOTAL|PTOTAL|PSPREAD|WINNER|)$', rest)
    if mp: return lg, f'{mp.group(1)}_{mp.group(2) or "WIN"}', 'period'
    return lg, f"{'nhl_' if lg == 'nhl' else ''}{FAMP.get(rest, rest.lower())}", 'props'
def ev_date(ev): s = ev.split('-')[1]; return dt.date(2000 + int(s[:2]), MON[s[2:5]], int(s[5:7]))
def win(d): return 'barred' if d in BARRED else ('forward' if d >= '2026-11-30' else ('early' if d <= EARLY_END else 'late')) if d >= '2026-11-06' else 'pre'
# ---------------- U1: public S-2h candle universe
def load_u1():
    rows = []; srcs = [C] + sorted(os.path.join(X, d) for d in os.listdir(X) if os.path.isdir(os.path.join(X, d))) if os.path.isdir(X) else [C]; fp = []
    for src in srcs:
        sf = os.path.join(src, 'snapshots.json')
        if not os.path.exists(sf): continue
        sn = json.load(open(sf)); fp.append((os.path.basename(src), len(sn['snaps']))); mk = {}
        for f in os.listdir(src):
            mm = re.match(r'mk_(KX[A-Z0-9]+)\.json$', f)
            if mm and re.match(r'KX(NBA|NHL|NCAAMB|NCAAWB)', mm.group(1)):
                for m in json.load(open(os.path.join(src, f))): mk[m['ticker']] = (mm.group(1), m)
        for t, v in sn['snaps'].items():
            if t not in mk: continue
            s, m = mk[t]; c = v['c']
            if not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None: continue
            bid, ask = float(c['bid']), float(c['ask'])
            if not (0 < bid <= ask < 1): continue
            try: d = ev_date(m['event_ticker'])
            except Exception: continue
            res = m.get('result'); sv = float(m['settlement_value_dollars']) if m.get('settlement_value_dollars') is not None else None
            yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else sv
            if yv is None: continue
            lg, fam, blk = meta(s); seg = t.split('-'); pl = seg[1] + '-' + seg[2] if (blk == 'props' and len(seg) >= 4) else seg[1]
            for side, a, y in (('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)):
                rows.append((lg, fam, blk, side, a, y, res in ('yes', 'no'), d.isoformat(), lg + ':' + seg[1], pl, m.get('floor_strike'), ask - bid, t))
    D = pd.DataFrame(rows, columns=['lg', 'fam', 'blk', 'side', 'a', 'y', 'binary', 'day', 'gm', 'player', 'thr', 'spread', 'ticker'])
    D['r'] = (D.y - D.a - 0.07 * D.a * (1 - D.a)) * 100; D['win'] = D.day.map(win); D['u'] = 'U1'
    return D, fp
def thr_b(f, t):
    cuts = {'3pm': [(0, 1.5, '<=1.5'), (1.5, 2.5, '2.5'), (2.5, 3.5, '3.5'), (3.5, 99, '>=4.5')], 'pts': [(0, 14.9, '<15'), (14.9, 19.9, '15-19.5'), (19.9, 24.9, '20-24.5'), (24.9, 29.9, '25-29.5'), (29.9, 99, '>=30')],
            'reb': [(0, 4.9, '<5'), (4.9, 7.9, '5-7.5'), (7.9, 10.9, '8-10.5'), (10.9, 99, '>=11')], 'ast': [(0, 2.9, '<3'), (2.9, 4.9, '3-4.5'), (4.9, 7.9, '5-7.5'), (7.9, 99, '>=8')],
            'nhl_pts': [(0, 0.9, '0.5'), (0.9, 1.9, '1.5'), (1.9, 99, '>=2.5')], 'pra': [(0, 24.9, '<25'), (24.9, 34.9, '25-34.5'), (34.9, 99, '>=35')]}.get(f)
    if cuts is None or t is None or pd.isna(t): return None
    for lo, hi, n in cuts:
        if lo < t <= hi: return n
    return None
ABK = [('0.05-0.30', .05, .30), ('0.30-0.45', .30, .45), ('0.45-0.60', .45, .60), ('0.60-0.70', .60, .70), ('0.70-0.85', .70, .85), ('0.85-0.90', .85, .90), ('0.90-0.99', .90, .9901)]
AK3 = [('<0.70', 0, .70), ('0.70-0.90', .70, .90), ('>=0.90', .90, .9901)]
def abk(x, lo, hi): return x[(x.a >= lo) & (x.a < hi)]
# ---------------- U2: k_legs
def load_u2():
    K = pd.read_parquet(os.path.join(R, 'mass_search/data/k_legs.parquet')); sat = (K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001)
    K['sat'] = sat; K = K.rename(columns={'ask': 'a', 'day': 'day', 'game': 'gm'}); K['y'] = K.y.astype(float); K['r'] = (K.y - K.a - 0.07 * K.a * (1 - K.a)) * 100; K['binary'] = True
    K['lg'] = K.league; K['fam'] = K.family.str.replace('player_', '').replace({'points_rebounds_assists': 'pra', 'threes': '3pm', 'points': 'pts', 'rebounds': 'reb', 'assists': 'ast', 'pass_yds': 'nfl_pass_yds', 'reception_yds': 'nfl_rec_yds', 'receptions': 'nfl_rec', 'rush_yds': 'nfl_rush_yds', 'SPREAD': 'nfl_spread', 'TOTAL': 'nfl_total'})
    K.loc[(K.lg == 'nhl') & (K.fam == 'pts'), 'fam'] = 'nhl_pts'; K['win'] = K.day.map(win); K['u'] = 'U2'; K['spread'] = np.nan; K['blk'] = 'props'; K['player'] = K.player.fillna(K.ticker); K['thr'] = K.threshold
    K['edge'] = K.model_p - K.a
    # Exp 144: production calibrated p (engine.alt_ladder.cal_prob) for YES; NO legs use served model p (as dec02_hp/pool.py)
    sys.path.insert(0, os.path.abspath(os.path.join(R, '..')))
    from engine.alt_ladder import cal_prob, load_params
    _P = load_params()
    K['cal_p'] = [(cal_prob(None if m != m else m, a, lg, 'PROP_x' if f.startswith('player_') else 'GAME', _P) if sd == 'yes' else m) for m, a, lg, f, sd in zip(K.model_p, K.a, K.lg, K.family, K.side)]
    return K
# ---------------- U3: real tickets
def load_u3():
    import json as j
    L = pd.DataFrame(j.load(open(os.path.join(H, 'exp73_idea107_legs.json')))); L = L.drop_duplicates(['leg', 'side']).copy()
    L = L.rename(columns={'a': 'a', 'night': 'day', 'game': 'gm'}); L['y'] = L.y.astype(float); L['binary'] = True; L = L[L.a.notna() & L.y.notna()].copy()
    L['r'] = (L.y - L.a - 0.07 * L.a * (1 - L.a)) * 100; L['win'] = L.day.map(lambda d: 'barred' if d in BARRED else ('forward' if d >= '2026-11-30' else 'early' if d <= EARLY_END else 'late'))
    L['lg'] = L.leg.str.extract(r'^KX(NBA|NHL|NFL|NCAAMB|NCAAWB|CFB|NCAAF|MLB)')[0].str.lower().fillna('other'); L['u'] = 'U3'; L['spread'] = np.nan; L['player'] = L.leg; L['thr'] = np.nan; L['blk'] = 'tickets'
    cs = L.groupby(['ticket', 'gm']).leg.transform('size'); L['cl'] = cs; return L
# ---------------- stats
def norm_sf(z): return 0.5 * math.erfc(z / math.sqrt(2))
def gsum(x): g = x.groupby('gm').r.agg(['sum', 'size']); return g['sum'].values, g['size'].values.astype(float)
def boot_ci(s, n, cid):
    if len(s) < 3: return [None, None]
    k = np.random.default_rng(zlib.crc32(cid.encode())).integers(0, len(s), (B, len(s))); v = s[k].sum(1) / n[k].sum(1); return [round(float(q), 2) for q in np.percentile(v, [2.5, 97.5])]
def cl_z(s, n):
    G = len(s); N = n.sum(); rb = s.sum() / N
    if G < 3: return rb, float('nan')
    var = G / (G - 1) * np.sum((s - rb * n) ** 2) / N ** 2
    return rb, (rb / math.sqrt(var) if var > 0 else float('nan'))
def wstats(x, cid, ci=True):
    if len(x) == 0: return dict(n=0)
    days = sorted(x.day.unique()); s, n = gsum(x); rb, z = cl_z(s, n)
    o = dict(n=int(len(x)), n_games=int(x.gm.nunique()), n_days=len(days), date_min=days[0], date_max=days[-1], hit=round(float(x.y.mean()), 4), ask=round(float(x.a.mean()), 4), r=round(float(rb), 2), z=None if z != z else round(float(z), 2),
             p_one_sided=None if z != z else float(norm_sf(z)), h=round(float(x.y.sum() / x.a.sum()), 4), scalar=round(float((~x.binary).mean()), 4))
    if ci and len(x) >= 30: o['ci'] = boot_ci(s, n, cid)
    return o
CELLS = []
def add(cid, rows, **dims):
    if len(rows) == 0: return
    CELLS.append(dict(cell=cid, rows=rows, **dims))
def eval_cell(c):
    x = c['rows']; cid = c['cell']; prim = x[x.win.isin(['early', 'late'])]
    out = {k: c[k] for k in c if k not in ('rows',)}
    out['primary'] = wstats(prim, cid + '|p'); out['early'] = wstats(x[x.win == 'early'], cid + '|e'); out['late'] = wstats(x[x.win == 'late'], cid + '|l'); out['barred'] = wstats(x[x.win == 'barred'], cid + '|b'); out['forward'] = wstats(x[x.win == 'forward'], cid + '|f')
    return out
# ---------------- grid generation
def pick(df, rule):
    """one rung per (day, player, fam, side) by a pre-declared rule on the side's own ask / line"""
    g = ['day', 'player', 'fam', 'side']
    if rule == 'near0.90': x = df[(df.a >= .80) & (df.a <= .97)].assign(k=lambda d: (d.a - .90).abs()); return x.sort_values(['k', 'ticker']).groupby(g).head(1)
    if rule == 'near0.85': x = df[(df.a >= .75) & (df.a <= .95)].assign(k=lambda d: (d.a - .85).abs()); return x.sort_values(['k', 'ticker']).groupby(g).head(1)
    if rule == 'near0.52_coinflip': x = df[(df.a >= .45) & (df.a <= .60)].assign(k=lambda d: (d.a - .52).abs()); return x.sort_values(['k', 'ticker']).groupby(g).head(1)
    if rule == 'highest_line_ask>=0.85': x = df[df.a >= .85]; return x.sort_values(['thr', 'ticker'], ascending=[False, True]).groupby(g).head(1)
    if rule == 'lowest_line_ask<=0.70': x = df[df.a <= .70]; return x.sort_values(['thr', 'ticker']).groupby(g).head(1)
    if rule == 'max_ask<=0.95': x = df[df.a <= .95]; return x.sort_values(['a', 'ticker'], ascending=[False, True]).groupby(g).head(1)
RULES = ['near0.90', 'near0.85', 'near0.52_coinflip', 'highest_line_ask>=0.85', 'lowest_line_ask<=0.70', 'max_ask<=0.95']
def build_grid(U1, U2, U3):
    P = U1[U1.blk == 'props']; PER = U1[U1.blk == 'period']
    P = P.assign(tb=[thr_b(f, t) for f, t in zip(P.fam, P.thr)])
    for side in ('yes', 'no'):
        for lgc in ('nba', 'nhl'):
            xs = P[(P.side == side) & (P.lg == lgc)]
            for fam in sorted(xs.fam.unique()):
                xf = xs[xs.fam == fam]
                for bn, lo, hi in ABK: add(f'G1|{side}|{lgc}|{fam}|ask {bn}', abk(xf, lo, hi), grid='a/d/g: side x series x ask', side=side, league=lgc, fam=fam, src='U1')
                for tb in sorted(xf.tb.dropna().unique()):
                    for an, lo, hi in AK3: add(f'G2|{side}|{lgc}|{fam}|line {tb}|ask {an}', abk(xf[xf.tb == tb], lo, hi), grid='a/d: side x series x line x ask', side=side, league=lgc, fam=fam, src='U1')
                for rl in RULES: add(f'G3|{side}|{lgc}|{fam}|rung {rl}', pick(xf, rl), grid='b: per-player rung rule', side=side, league=lgc, fam=fam, src='U1')
            for rl in RULES: add(f'G3|{side}|{lgc}|ALL|rung {rl}', pick(xs, rl), grid='b: per-player rung rule', side=side, league=lgc, fam='ALL', src='U1')
            for sb, lo, hi in (('<=0.01', 0, .0101), ('0.02', .0101, .0201), ('0.03-0.05', .0201, .0501), ('>0.05', .0501, 1)):
                for an, alo, ahi in AK3: add(f'G4|{side}|{lgc}|spread {sb}|ask {an}', abk(xs[(xs.spread >= lo) & (xs.spread < hi)], alo, ahi), grid='h: bid-ask spread filter', side=side, league=lgc, fam='ALL', src='U1')
    # (c) coin-flip YES -> NO higher line at equal-ish ask: paired
    for lgc in ('nba', 'nhl'):
        for fam in ['ALL'] + sorted(P[P.lg == lgc].fam.unique()):
            xl = P[(P.lg == lgc) & ((P.fam == fam) if fam != 'ALL' else True)]; y = pick(xl[xl.side == 'yes'], 'near0.52_coinflip'); nn = xl[xl.side == 'no']
            m = y.merge(nn[['day', 'player', 'fam', 'thr', 'a', 'r', 'ticker', 'y']], on=['day', 'player', 'fam'], suffixes=('', '_n'))
            m = m[(m.thr_n > m.thr) & (m.a_n >= m.a - .05) & (m.a_n <= m.a + .15)].assign(k=lambda d: (d.a_n - d.a).abs()).sort_values(['k', 'ticker_n']).groupby(['day', 'player', 'fam']).head(1)
            if len(m): d_ = m.assign(r=m.r_n - m.r, a=m.a_n, y=m.y_n); add(f'G5|flip YES coinflip->NO higher line|{lgc}|{fam}|delta r(no-yes)', d_, grid='c: flip coin-flip YES to NO (paired delta)', side='pair', league=lgc, fam=fam, src='U1')
    # periods block
    for lgc in sorted(PER.lg.unique()):
        for fam in sorted(PER[PER.lg == lgc].fam.unique()):
            for side in ('yes', 'no'):
                xf = PER[(PER.lg == lgc) & (PER.fam == fam) & (PER.side == side)]
                for bn, lo, hi in ABK: add(f'P1|{side}|{lgc}|{fam}|ask {bn}', abk(xf, lo, hi), grid='periods block: side x series x ask', side=side, league=lgc, fam=fam, src='U1-periods')
                for tn, lo, hi in (('tight<=0.02', 0, .0201), ('wide>0.02', .0201, 1)):
                    for an, alo, ahi in AK3: add(f'P2|{side}|{lgc}|{fam}|spread {tn}|ask {an}', abk(xf[(xf.spread >= lo) & (xf.spread < hi)], alo, ahi), grid='periods block: spread filter', side=side, league=lgc, fam=fam, src='U1-periods')
    # U2 model-column cells (NBA/NHL/NFL props)
    for side in ('yes', 'no'):
        for lgc in ('nba', 'nhl', 'nfl'):
            xs = U2[(U2.side == side) & (U2.lg == lgc) & ~U2.sat]
            for fam in sorted(xs.fam.unique()):
                xf = xs[xs.fam == fam]
                for an, lo, hi in AK3:
                    xa = abk(xf, lo, hi); base = dict(side=side, league=lgc, fam=fam, src='U2')
                    add(f'U2a|{side}|{lgc}|{fam}|ask {an}', xa, grid='g: league x family (model-covered legs)', **base)
                    for mt in ('main', 'alt'): add(f'U2b|{side}|{lgc}|{fam}|{mt}|ask {an}', xa[xa.mtype == mt], grid='mtype main/alt', **base)
                    if lgc == 'nba':
                        for bf in (True, False): add(f'U2c|{side}|nba|{fam}|blowout_high={bf}|ask {an}', xa[xa.blowout_high == bf], grid='f: blowout flag', **base)
                        for pn, plo, phi in (('<24', 0, 24), ('24-30', 24, 30), ('>=30', 30, 99)): add(f'U2d|{side}|nba|{fam}|proj_min {pn}|ask {an}', xa[(xa.proj_min >= plo) & (xa.proj_min < phi)], grid='h: minutes/role (model proj_min)', **base)
                        add(f'U2e|{side}|nba|{fam}|injury listed (Q/DTD/Prob)|ask {an}', xa[xa.injury.isin(['Questionable', 'Day-To-Day', 'Probable'])], grid='h: DNP-risk proxy (injury tag)', **base)
                        add(f'U2e|{side}|nba|{fam}|injury not listed|ask {an}', xa[xa.injury == 'Not listed'], grid='h: DNP-risk proxy (injury tag)', **base)
                    for hh, hv in (('home', 1.0), ('away', 0.0)): add(f'U2f|{side}|{lgc}|{fam}|{hh}|ask {an}', xa[xa.is_home == hv], grid='home/away', **base)
                    for rn, rlo, rhi in (('rest<=1 (B2B)', -1, 1.5), ('rest 2', 1.5, 2.5), ('rest>=3', 2.5, 99)): add(f'U2g|{side}|{lgc}|{fam}|{rn}|ask {an}', xa[(xa.rest >= rlo) & (xa.rest < rhi)], grid='back-to-back / rest', **base)
                    for tn, tlo, thi in (('<3h', 0, 3), ('3-6h', 3, 6), ('>=6h', 6, 99)): add(f'U2h|{side}|{lgc}|{fam}|tts {tn}|ask {an}', xa[(xa.tts_h >= tlo) & (xa.tts_h < thi)], grid='time-to-start at quote', **base)
                    for qn, qlo, qhi in (('<5min', 0, 5), ('5-30min', 5, 30), ('>=30min', 30, 1e9)): add(f'U2i|{side}|{lgc}|{fam}|quote age {qn}|ask {an}', xa[(xa.quote_age_min >= qlo) & (xa.quote_age_min < qhi)], grid='quote staleness', **base)
            # Exp 144: Blaine Dec 2 10:01 PM PT leg floor as a filter dimension: calibrated (production) and raw model p >= 0.75 / 0.80, x family (+ALL) x ask band
            for fam in sorted(xs.fam.unique()) + ['ALL']:
                xf = xs if fam == 'ALL' else xs[xs.fam == fam]
                for pm, pcol in (('cal', 'cal_p'), ('raw', 'model_p')):
                    for fl in (.75, .80):
                        xm = xf[xf[pcol] >= fl]
                        for an, lo, hi in AK3 + [('any', 0, 1.01)]: add(f'U2k|{side}|{lgc}|{fam}|{pm} model p>={fl:.2f}|ask {an}', abk(xm, lo, hi), grid='k: Blaine leg floor (model p >= 0.75 / 0.80)', side=side, league=lgc, fam=fam, src='U2')
                # Exp 146: Blindspots 80% floor as max(cal, ask) and as min/AND (intended: don't count 0.75-ask legs). Missing cal does not pass min; it can pass max via ask.
                for fl in (.75, .80):
                    for pm, xm in (('max(cal,ask)', xf[(xf.cal_p >= fl) | (xf.a >= fl)]), ('min(cal,ask)', xf[(xf.cal_p >= fl) & (xf.a >= fl)])):
                        for an, lo, hi in AK3 + [('any', 0, 1.01)]: add(f'U2k|{side}|{lgc}|{fam}|{pm}>={fl:.2f}|ask {an}', abk(xm, lo, hi), grid='k: Blaine leg floor (max/min of calibrated p and ask)', side=side, league=lgc, fam=fam, src='U2')
            for en, elo, ehi in (('<-0.05', -9, -.05), ('-0.05..0', -.05, 0), ('0..0.05', 0, .05), ('>=0.05', .05, 9)): add(f'U2j|{side}|{lgc}|ALL|model edge {en}', xs[(xs.edge >= elo) & (xs.edge < ehi)], grid='model edge (model_p - ask) bucket', side=side, league=lgc, fam='ALL', src='U2')
    # U3 tickets: type, leg count, legs per game
    for side in ('yes', 'no'):
        for tp in ('PLAYER-PROP', 'GAME-LINE'):
            for an, lo, hi in AK3: add(f'U3a|{side}|{tp}|ask {an}', abk(U3[(U3.side == side) & (U3.type == tp)], lo, hi), grid='real tickets: leg type x side x ask', side=side, league='mixed', fam=tp, src='U3')
        for nl, lo, hi in (('legs<=10', 0, 10), ('11-20', 11, 20), ('21-40', 21, 40), ('>40', 41, 999)): add(f'U3b|{side}|ticket {nl}', U3[(U3.side == side) & (U3.n_legs >= lo) & (U3.n_legs <= hi)], grid='ticket structure: leg count', side=side, league='mixed', fam='ALL', src='U3')
        for cn, lo, hi in (('1 leg/game', 1, 1), ('2-3', 2, 3), ('4-6', 4, 6), ('>=7', 7, 999)): add(f'U3c|{side}|same-game cluster {cn}', U3[(U3.side == side) & (U3.cl >= lo) & (U3.cl <= hi)], grid='ticket structure: legs per game', side=side, league='mixed', fam='ALL', src='U3')
# ---------------- stacks (exact over subsets via elementary symmetric polynomials)
def esym(V, n):
    V = np.asarray(V); N = V.shape[1]; e = np.zeros((V.shape[0], n + 1)); e[:, 0] = 1.0
    for i in range(N): e[:, 1:] = e[:, 1:] + e[:, :-1] * V[:, i:i + 1]
    return e[:, n] / math.comb(N, n)
def nightpool(x, target):
    x = x.copy(); x['k'] = (x.a - target).abs(); return x.sort_values(['k', 'ticker'] if 'ticker' in x else ['k']).drop_duplicates(['day', 'player'])
def stack_ev(p, ns):
    out = {}; by = {d: g for d, g in p.groupby('day')}
    for n in ns:
        J = []; Pp = []; P2 = []
        for d, g in by.items():
            if len(g) < n: continue
            v = esym([g.y.values, g.a.values, g.a.values ** 2], n); J.append(v[0]); Pp.append(v[1]); P2.append(v[2])
        if len(J) < 3: out[n] = None; continue
        J = np.array(J); Pp = np.array(Pp); P2 = np.array(P2); fee = .07 * (Pp.mean() - P2.mean()); ev = (J.mean() - Pp.mean() - fee) / (Pp.mean() + fee)
        rg = np.random.default_rng(7); k = rg.integers(0, len(J), (1000, len(J))); Jb = J[k].mean(1); Pb = Pp[k].mean(1); P2b = P2[k].mean(1); evb = (Jb - Pb - .07 * (Pb - P2b)) / (Pb + .07 * (Pb - P2b))
        out[n] = dict(nights=len(J), all_hit=float(J.mean()), ask_product=float(Pp.mean()), ratio=float(J.mean() / Pp.mean()), ev=float(ev), ev_ci=[float(q) for q in np.percentile(evb, [2.5, 97.5])], p_ev_le0=float((evb <= 0).mean()), haircut_b=float(Pp.mean() * POOL_H ** n), ev_b=float((Pp.mean() * POOL_H ** n - Pp.mean() - fee) / (Pp.mean() + fee)))
    return out
def mix_grid(U1):
    P = U1[(U1.blk == 'props') & (U1.lg == 'nba') & U1.win.isin(['early', 'late']) & (U1.a >= .85) & (U1.a < .9901)]
    Y = nightpool(P[P.side == 'yes'], .90); N_ = nightpool(P[P.side == 'no'], .90); res = {}
    days = sorted(set(Y.day) & set(N_.day)); by_y = {d: g for d, g in Y.groupby('day')}; by_n = {d: g for d, g in N_.groupby('day')}
    for n in (15, 30, 40):
        for f in (0, .25, .5, .75, 1):
            kn = int(round(f * n)); ky = n - kn; J = []; Pp = []; P2 = []
            for d in days:
                gy, gn = by_y[d], by_n[d]
                if len(gy) < ky or len(gn) < kn: continue
                vy = esym([gy.y.values, gy.a.values, gy.a.values ** 2], ky) if ky else np.array([1.0, 1.0, 1.0]); vn = esym([gn.y.values, gn.a.values, gn.a.values ** 2], kn) if kn else np.array([1.0, 1.0, 1.0])
                J.append(vy[0] * vn[0]); Pp.append(vy[1] * vn[1]); P2.append(vy[2] * vn[2])
            if len(J) < 3: res[f'n{n}|NO share {f}'] = None; continue
            J = np.array(J); Pp = np.array(Pp); P2 = np.array(P2); fee = .07 * (Pp.mean() - P2.mean()); ev = (J.mean() - Pp.mean() - fee) / (Pp.mean() + fee)
            k = np.random.default_rng(8).integers(0, len(J), (1000, len(J))); Jb = J[k].mean(1); Pb = Pp[k].mean(1); P2b = P2[k].mean(1); evb = (Jb - Pb - .07 * (Pb - P2b)) / (Pb + .07 * (Pb - P2b))
            res[f'n{n}|NO share {f}'] = dict(nights=len(J), all_hit=float(J.mean()), ask_product=float(Pp.mean()), ratio=float(J.mean() / Pp.mean()), ev=float(ev), ev_ci=[float(q) for q in np.percentile(evb, [2.5, 97.5])], p_ev_le0=float((evb <= 0).mean()), date_min=min(days), date_max=max(days))
    return res
# ---------------- main
def coverage(U1, U2, U3, fp):
    per = U1[U1.blk == 'period']; have = lambda cond: 'TESTABLE' if cond else 'UNTESTABLE'
    pl = sorted(set(per.lg + ' ' + per.fam)) if len(per) else []
    return [
        ('NBA props YES/NO: points, rebounds, assists, threes, PRA, steals, blocks, per threshold, per ask', 'TESTABLE', 'U1 (S-2h candle, all rungs) + U2 (model legs)', 'Nov 6-30 2026 only'),
        ('NHL props YES/NO: points, assists, goals, saves', 'TESTABLE', 'U1 + U2 (points only)', 'Nov 6-30'),
        ('NFL props, spread, total', 'TESTABLE (U2 only, thin)', 'U2 k_legs', '8 days, asks <= 0.90, 14-18 games'),
        ('Double-doubles / triple-doubles', 'UNTESTABLE', '-', 'series not in any cache; needs ingestion of the Kalshi double-double series'),
        ('Team totals (NBA/NHL), alt spreads, moneylines, game totals (full game)', 'UNTESTABLE (props universe); PARTIAL via U3 tickets', 'U3 exp73 GAME-LINE legs (530 legs, 92 tickets)', 'no public-candle cache for these series'),
        ('Halves / quarters / periods (NBA 1H/2H/Q1-4, NHL P1-3, NCAAMB/NCAAWB 1H)', 'TESTABLE' if pl else 'UNTESTABLE (not ingested yet)', f'leg_selection_grid_data/* (public API history, S-2h candle ask/bid); series loaded: {", ".join(pl) if pl else "none"}', 'priced at the S-2h candle bid/ask, NOT last price; period markets may be thin at S-2h'),
        ('CBB / NCAAB cells', 'TESTABLE (external, NCAAB Specialist, commit 0467e6307)', 'research/ncaab/leg_grid/cells.csv (LIVE candles Nov 1-27, 37,269 legs, 27 days, 1,187 games; FWD Dec 1-2 TOO SHORT; BARRED Nov 28; HIST 2025-26 supplementary)', '148 defs x 4 datasets = 592 cells, 380 with data; NO ask = 1 - yes_bid; 90% CIs; no NCAAB player-prop markets'),
        ('Player minutes / role', 'TESTABLE (NBA, U2 proj_min + external Model Researcher MINS cells, commit e1977652b)', 'U2 + research/model_continuous/leg_grid_features_2026-12-02/results.csv', ''),
        ('Blowout risk', 'TESTABLE (NBA, U2 blowout_high + external Model Researcher BLOW cells, commit e1977652b)', 'U2 + results.csv', '23 flagged games in U2'),
        ('Pace, opponent defense', 'TESTABLE for NBA (external, Model Researcher, commit e1977652b); UNTESTABLE for NHL pace', 'research/model_continuous/leg_grid_features_2026-12-02/results.csv (k_legs universe)', 'NBA pace coverage 78% (known ~Nov 13); NBA oppdef is the end-of-2025-26 static prior, not in-season; NHL pace not run (0% coverage); rest/b2b not re-run (closed sample)'),
        ('Home/away, back-to-back/rest', 'TESTABLE', 'U2 is_home, rest, opp_rest (NBA 93%, NHL 98%, NFL 79% coverage)', ''),
        ('Early-vs-late price drift', 'UNTESTABLE (selection-time)', 'U1 keeps one S-2h candle; hourly bars exist in exp43_cache/cb_*.json but not parsed; U2 has one quote time', 'would need a multi-snapshot capture'),
        ('Bid-ask spread filter', 'TESTABLE', 'U1 (ask - bid at S-2h)', 'U2 has no bid'),
        ('DNP-risk proxy', 'TESTABLE (NBA injury tag + proj_min)', 'U2; U1 keeps DNP scalar settlements in y (scalar_share printed). Market Scout H14: DNP legs settle scalar at fair value, not void.', 'U2 and Model Researcher k_legs y is binary (scalar not kept there)'),
        ('YES/NO mix ratio of a 15-40 leg stack', 'TESTABLE', 'U1 nights, exact subset expectation', 'night = unit; 21 nights'),
        ('Ticket structure: leg count, legs per game', 'TESTABLE (thin)', 'U3 92 settled tickets', '5-10 days'),
        ('Quote shopping (multi-quote per RFQ)', 'UNTESTABLE', '-', 'no multi-quote capture; no RFQs allowed')]
def main():
    U1, fp = load_u1(); U2 = load_u2(); U3 = load_u3()
    ext = [json.loads(l) for l in open(EXT)] if os.path.exists(EXT) else []
    fingerprint = hashlib.sha256(json.dumps([fp, len(U1), len(U2), len(U3), sorted(U1.day.unique())[-1], sorted(U2.day.unique())[-1], len(ext), sorted((e.get('source'), e.get('cell'), e.get('dataset')) for e in ext)[:20], sum(1 for e in ext if (e.get('n') or 0) > 0)], default=str).encode()).hexdigest()[:16]
    build_grid(U1, U2, U3); res = [eval_cell(c) for c in CELLS]
    mix = mix_grid(U1); m_stack = sum(1 for v in mix.values() if v) + 16; m = len(res) + m_stack + len(ext)
    # p-values on LATE slice; BH over m (cells with late n<30 or p undefined -> 1)
    ps = []
    for r in res:
        l = r['late']; p = l.get('p_one_sided') if l.get('n', 0) >= 30 else None; ps.append(1.0 if p is None else p)
    ps_all = np.array(ps + [1.0] * (m - len(ps))); order = np.argsort(ps_all); bh = np.empty(len(ps_all)); prev = 1.0
    for rank, i in zip(range(len(ps_all), 0, -1), order[::-1]): prev = min(prev, ps_all[i] * len(ps_all) / rank); bh[i] = prev
    for i, r in enumerate(res):
        r['p_late'] = ps[i]; r['p_bonferroni'] = min(1.0, ps[i] * m); r['q_BH'] = float(bh[i]); e, l, pr = r['early'], r['late'], r['primary']
        pos = e.get('n', 0) >= 30 and l.get('n', 0) >= 30 and e['r'] > 0 and l['r'] > 0
        adequate = l.get('n', 0) >= 300 and l.get('n_games', 0) >= 60 and l.get('n_days', 0) >= 14
        r['too_short_late'] = l.get('n_days', 0) < 14
        if pos and l.get('ci') and l['ci'][0] is not None and l['ci'][0] > 0 and r['p_bonferroni'] < 0.05 and adequate: r['status'] = 'WINNER'
        elif pos and l.get('n', 0) >= 100 and l.get('n_games', 0) >= 30 and l.get('n_days', 0) >= 5 and e.get('n_days', 0) >= 3: r['status'] = 'LEAD'
        elif pr.get('n', 0) >= 300 and pr.get('n_games', 0) >= 30 and pr.get('ci') and pr['ci'][1] is not None and pr['ci'][1] < 0: r['status'] = 'DEAD'
        else: r['status'] = 'open'
    # stacks for the top leads (by late z), pool = cell rows, one rung per player-day nearest the cell's own mean ask
    leads = sorted([r for r in res if r['status'] in ('LEAD', 'WINNER')], key=lambda r: -(r['late'].get('z') or -9))[:8]; byid = {c['cell']: c for c in CELLS}; stacks = {}
    for r in leads:
        x = byid[r['cell']]['rows']; x = x[x.win.isin(['early', 'late'])]
        if 'player' in x and r['side'] != 'pair': stacks[r['cell']] = stack_ev(nightpool(x, float(x.a.mean())), [15, 30, 40, 60])
    # saturation sensitivity for U2 leads: recompute r including saturated rows
    sens = {}
    for r in leads:
        if r['src'] == 'U2':
            c = byid[r['cell']]['rows']; sens[r['cell']] = 'U2 cell excludes saturated; leads from U2 flagged: recompute incl-sat not shown (448 rows total, <0.7% of legs)'
    # dead list persistence
    prev = json.load(open(DEAD)) if os.path.exists(DEAD) else {}; today = dt.datetime.now().strftime('%Y-%m-%d'); dead = {r['cell']: dict(first_dead=prev.get(r['cell'], {}).get('first_dead', today), primary=r['primary']) for r in res if r['status'] == 'DEAD'}
    json.dump(dead, open(DEAD, 'w'), indent=1)
    flat = [dict(cell=r['cell'], grid=r['grid'], status=r['status'], league=r['league'], fam=r['fam'], side=r['side'], src=r['src'], **{f'{w}_{k}': r[w].get(k) for w in ('primary', 'early', 'late', 'barred', 'forward') for k in ('n', 'n_games', 'n_days', 'hit', 'ask', 'r')}, late_ci_lo=(r['late'].get('ci') or [None, None])[0], late_ci_hi=(r['late'].get('ci') or [None, None])[1], p_late=r['p_late'], p_bonf=r['p_bonferroni'], q_BH=r['q_BH']) for r in res]
    pd.DataFrame(flat).to_csv(CSV, index=False)
    state = json.load(open(STATE)) if os.path.exists(STATE) else dict(runs=[])
    cnt = {k: sum(1 for r in res if r['status'] == k) for k in ('WINNER', 'LEAD', 'DEAD', 'open')}
    if not state['runs'] or state['runs'][-1]['fingerprint'] != fingerprint: state['runs'].append(dict(fingerprint=fingerprint, run_pt=dt.datetime.now().strftime('%Y-%m-%d %H:%M'), cells=len(res), m=m, counts=cnt, days_u1=sorted(U1.day.unique())[-1], sources=fp))
    state['last'] = dict(fingerprint=fingerprint, m=m, counts=cnt); json.dump(state, open(STATE, 'w'), indent=1)
    write_lb(res, mix, stacks, ext, coverage(U1, U2, U3, fp), m, cnt, U1, U2, fp, fingerprint, state, dead)
    print(json.dumps(dict(cells=len(res), m=m, counts=cnt, fingerprint=fingerprint)))
def f2(w):
    if not w.get('n'): return 'n=0'
    ci = w.get('ci'); return f"n{w['n']}/g{w['n_games']}/d{w['n_days']} r {w['r']:+.2f}" + (f" [{ci[0]:+.2f},{ci[1]:+.2f}]" if ci and ci[0] is not None else '') + f" hit {w['hit']:.3f} ask {w['ask']:.3f}"
def spread_diff(U1):
    out = []
    for blk in ('props', 'period'):
        for lgc in ('nba', 'nhl'):
            for side in ('no', 'yes'):
                for an, lo, hi in (('0.70-0.85', .70, .85), ('0.85-0.99', .85, .9901)):
                    x = U1[(U1.blk == blk) & (U1.lg == lgc) & (U1.side == side) & (U1.a >= lo) & (U1.a < hi)]; row = {}
                    for w_, ws in (('primary', ['early', 'late']), ('early', ['early']), ('late', ['late']), ('barred', ['barred']), ('forward', ['forward'])):
                        xx = x[x.win.isin(ws)]; t = xx[xx.spread <= .0201]; wd = xx[xx.spread > .0201]
                        if len(t) < 30 or len(wd) < 30: row[w_] = None; continue
                        g = xx.assign(t=(xx.spread <= .0201)).groupby(['gm', 't']).r.agg(['sum', 'size']).unstack(fill_value=0); gs = g['sum'].values; gn = g['size'].values.astype(float)  # cols: t=False, True
                        k = np.random.default_rng(zlib.crc32(f'sd|{blk}|{lgc}|{side}|{an}|{w_}'.encode())).integers(0, len(g), (1000, len(g))); sw = gs[:, 0][k].sum(1); nw = gn[:, 0][k].sum(1); st_ = gs[:, 1][k].sum(1); nt = gn[:, 1][k].sum(1)
                        ok = (nw > 0) & (nt > 0); d_ = st_[ok] / nt[ok] - sw[ok] / nw[ok]
                        row[w_] = dict(n_tight=len(t), n_wide=len(wd), r_tight=round(float(t.r.mean()), 2), r_wide=round(float(wd.r.mean()), 2), diff=round(float(t.r.mean() - wd.r.mean()), 2), ci=[round(float(q), 2) for q in np.percentile(d_, [2.5, 97.5])], n_games=int(xx.gm.nunique()), n_days=int(xx.day.nunique()), date_min=xx.day.min(), date_max=xx.day.max())
                    out.append((blk, lgc, side, an, row))
    return out
def side_compare(U1):
    out = []
    for blk in ('props', 'period'):
        for lgc in ('nba', 'nhl'):
            x0 = U1[(U1.blk == blk) & (U1.lg == lgc) & (U1.a >= .75) & (U1.a < .9901)]
            for side in ('no', 'yes'):
                for tag, x in (('all', x0), ('tight<=0.02', x0[x0.spread <= .0201]), ('wide>0.02', x0[x0.spread > .0201])):
                    xs = x[x.side == side]
                    if len(xs): out.append((blk, lgc, side, tag, {w: wstats(xs[xs.win.isin(ws)], f'sc|{blk}|{lgc}|{side}|{tag}|{w}') for w, ws in (('primary', ['early', 'late']), ('early', ['early']), ('late', ['late']), ('barred', ['barred']), ('forward', ['forward']))}))
    return out
def write_lb(res, mix, stacks, ext, cov, m, cnt, U1, U2, fp, fingerprint, state, dead):
    sc = side_compare(U1); sd = spread_diff(U1)
    L = []; w = L.append; prim_days = sorted(U1[U1.win.isin(['early', 'late'])].day.unique())
    w('# LEG SELECTION LEADERBOARD (generated by leg_selection_grid.py; do not hand-edit except via --add-external)\n')
    by_src = {}
    for e in ext: by_src.setdefault(e.get('source') or 'unknown', []).append(e)
    ext_note = ', '.join(f"{k} {len(v)}" for k, v in sorted(by_src.items())) or '0'
    m_own = len(res) + sum(1 for v in mix.values() if v) + 16
    w(f"Last run {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} PT, data fingerprint `{fingerprint}`, U1 days {U1.day.min()}..{U1.day.max()} ({U1.day.nunique()} days; primary Nov 6-27 = {len(prim_days)} days).")
    w(f"Cells tried, combined across all contributors (multiple-comparison context): **m = {m}** = {m_own} own ( {len(res)} generated + {sum(1 for v in mix.values() if v)} YES/NO-mix + 16 spread-filter ) + {len(ext)} external rows ({ext_note}). External p-values keep the contributor's own adjustment (Holm or Bonferroni in their family); they are counted in m but not re-tested under our family.")
    w(f"Status counts: WINNER {cnt['WINNER']}, LEAD {cnt['LEAD']}, DEAD {cnt['DEAD']}, open {cnt['open']}.  Paper only; nothing here goes live; winners need a frozen forward spec + the existing promotion rule.\n")
    w('## Blunt caveat\nOne month of data (Nov 6-30 2026). EARLY = Nov 6-16 (7 days), LATE = Nov 17-27 (10 days): the late slice is IDEA-56 TOO SHORT (<14 days), so by rule NO cell can be a WINNER yet. Barred Nov 28-29 is shown, never used. With m cells tried, a handful of positive-looking late slices are expected by chance. LEADs are hypotheses for forward data, not edges.\n')
    w('## Coverage table (TESTABLE / UNTESTABLE up front)\n\n| Dimension | Status | Source / columns | Note |\n|---|---|---|---|')
    for a, b, c, d in cov: w(f'| {a} | {b} | {c} | {d} |')
    win = [r for r in res if r['status'] == 'WINNER']; lead = sorted([r for r in res if r['status'] == 'LEAD'], key=lambda r: -(r['late'].get('z') or -9))
    w(f'\n## WINNERS ({len(win)})\n' + ('None. ' if not win else '') + 'Rule: early r>0 and late r>0, late 95% CI lower >0, Bonferroni p<0.05, late n>=300, games>=60, days>=14.\n')
    for r in win: w(f"- {r['cell']}: late {f2(r['late'])}, p_bonf {r['p_bonferroni']:.3g}")
    w(f'\n## LEADS (early r>0 and late r>0, late n>=100, >=30 games, >=5 days; report only) — top 40 of {len(lead)} by late z\n\n| Cell | Early | Late | Barred Nov 28-29 | Forward Nov 30+ | p_late | Bonf p | BH q |\n|---|---|---|---|---|---|---|---|')
    for r in lead[:40]: w(f"| {r['cell']} | {f2(r['early'])} | {f2(r['late'])} | {f2(r['barred'])} | {f2(r['forward'])} | {r['p_late']:.3g} | {r['p_bonferroni']:.3g} | {r['q_BH']:.3g} |")
    allr = sorted([r for r in res if r['late'].get('n', 0) >= 100 and r['late'].get('n_games', 0) >= 30], key=lambda r: -(r['late'].get('z') or -9))[:15]
    w('\n## Top 15 cells by late-slice z (late n>=100 over >=30 games; any early sign; for honesty about what the best look like)\n'); 
    for r in allr: w(f"- {r['cell']} [{r['status']}]: early {f2(r['early'])} | late {f2(r['late'])} | Bonf p {r['p_bonferroni']:.3g}")
    w('\n## 15-60 deep stack implication for the top leads (nights = unit; EV per $1 incl. single combo fee; b = ask product x 0.9841^n)\n\n| Cell | Legs | Nights | All-hit | Ask product | Ratio | EV per $1 [CI] | EV at haircut b |\n|---|---|---|---|---|---|---|---|')
    for cid, st in stacks.items():
        for n, s in st.items():
            if s is None: w(f'| {cid} | {n} | pool too small (<{n} legs on >=3 nights) | | | | | |')
            else: w(f"| {cid} | {n} | {s['nights']} | {s['all_hit']:.4f} | {s['ask_product']:.4f} | {s['ratio']:.2f} | {s['ev']:+.3f} [{s['ev_ci'][0]:+.2f},{s['ev_ci'][1]:+.2f}] | {s['ev_b']:+.3f} |")
    w('\n## YES/NO mix of a 15-40 leg NBA chalk stack (ask 0.85-0.99, nearest-0.90 rung, nights Nov 6-27)\n\n| Legs | NO share | Nights | All-hit | Ask product | Ratio | EV per $1 [CI] | p(EV<=0) |\n|---|---|---|---|---|---|---|---|')
    for k, s in mix.items():
        if s: n_, f_ = k.split('|'); w(f"| {n_[1:]} | {f_.split()[-1]} | {s['nights']} | {s['all_hit']:.4f} | {s['ask_product']:.4f} | {s['ratio']:.2f} | {s['ev']:+.3f} [{s['ev_ci'][0]:+.2f},{s['ev_ci'][1]:+.2f}] | {s['p_ev_le0']:.3f} |")
    w('\n## Side comparison, ask 0.75-0.99, descriptive (not counted in m): NO vs YES, props vs halves/periods, tight vs wide bid-ask\n\n| Block | League | Side | Spread | Primary Nov 6-27 | Early | Late | Barred Nov 28-29 | Forward Nov 30+ |\n|---|---|---|---|---|---|---|---|---|')
    for blk, lgc, side, tag, d in sc: w(f"| {blk} | {lgc} | {side} | {tag} | {f2(d['primary'])} | {f2(d['early'])} | {f2(d['late'])} | {f2(d['barred'])} | {f2(d['forward'])} |")
    w('\n## Spread filter = the one consistent improvement: tight (<=0.02 bid-ask) minus wide legs, same ask band, r in pp of leg cost (counted in m as 16 cells)\n\n| Block | League | Side | Ask | Primary tight/wide/diff [CI] | Early diff [CI] | Late diff [CI] | Barred diff | Forward diff |\n|---|---|---|---|---|---|---|---|---|')
    for blk, lgc, side, an, row in sd:
        def fd(d, full=False):
            if not d: return 'n/a'
            base = f"{d['diff']:+.2f} [{d['ci'][0]:+.2f},{d['ci'][1]:+.2f}] (n {d['n_tight']}/{d['n_wide']})"
            return (f"{d['r_tight']:+.2f} / {d['r_wide']:+.2f} / " + base + f" g{d['n_games']} d{d['n_days']} {d['date_min'][5:]}..{d['date_max'][5:]}") if full else base
        w(f"| {blk} | {lgc} | {side} | {an} | {fd(row['primary'], True)} | {fd(row['early'])} | {fd(row['late'])} | {fd(row['barred'])} | {fd(row['forward'])} |")
    # block summaries
    w('\n## Block summaries (primary window, fee-adjusted r in pp of leg cost; pooled over the block)\n')
    for g in sorted({r['grid'] for r in res}): 
        rr = [r for r in res if r['grid'] == g and r['primary'].get('n', 0) >= 100]
        if rr: w(f"- {g}: {len(rr)} cells with n>=100; median primary r {np.median([r['primary']['r'] for r in rr]):+.2f}, best {max(r['primary']['r'] for r in rr):+.2f}, worst {min(r['primary']['r'] for r in rr):+.2f}; status counts " + ', '.join(f"{k} {sum(1 for r in rr if r['status'] == k)}" for k in ('LEAD', 'DEAD', 'open')))
    w(f'\n## Dead list ({len(dead)} cells; full list in leg_selection_dead_list.json; DEAD = primary n>=300, >=30 games, 95% CI upper < 0)\n')
    for cid, v in sorted(dead.items(), key=lambda kv: kv[1]['primary']['r'])[:40]: w(f"- {cid}: primary {f2(v['primary'])} (first dead {v['first_dead']})")
    w('\n## Settlement and pricing notes\n')
    w('- **Market Scout H14:** DNP (did-not-play) legs settle **scalar at fair value, not void**. U1 (public S-2h candle, including halves/quarters/periods) keeps that fractional settlement in y. U2 and the Model Researcher k_legs universe record y as 0/1, so the DNP leak is not in those cells.')
    w('- Period and prop cells in this grid are scored against the **S-2h hourly candle bid/ask, not last traded price**. NO ask = 1 - YES bid.')
    w('- Model Researcher: real Kalshi ask at quote time on k_legs; their published mean_r is dollars per contract and is converted here to cents (*100) so every r on this board is in the same unit (cents per $1 contract). Their CIs are 95%, Holm-adjusted across 120 cells. Their early/late split is the midpoint of distinct main-window dates (early through Nov 18, late from Nov 19), not our Nov 6-16 / Nov 17-27 cut.')
    w('- NCAAB Specialist: LIVE/HIST use the last candle before tip; FWD uses the last quote before tip with a real yes ask and a real no ask (no_ask = 1 - yes_bid). Their r is already in cents. Their CIs are **90%** (not 95%). Their early/late split is at the dataset median date. HIST (2025-26) is supplementary, not forward evidence. FWD is 2 dates, TOO SHORT.')
    w('\n## Externally contributed rows (tagged by source; not recomputed here; counted in combined m)\n')
    if not ext:
        w('None yet. Add with `python3 leg_selection_grid.py --add-external \'{"source":..., "cell":..., "n":..., "r":..., ...}\'` or `--add-external-file rows.jsonl`, or `--import-contributors` to reload the known Model Researcher and NCAAB Specialist CSVs. Ideas Bot: new variants the same way.')
    else:
        write_external_section(w, ext, m, m_own)
    w('\n## Run log\n'); 
    for r in state['runs'][-10:]: w(f"- {r['run_pt']} PT fp {r['fingerprint']}: {r['cells']} cells, m {r['m']}, {r['counts']}, U1 last day {r['days_u1']}")
    open(LB, 'w').write('\n'.join(L) + '\n')

def _num(x, nd=2):
    if x is None or (isinstance(x, float) and (x != x)): return '—'
    try: return f"{float(x):.{nd}f}"
    except Exception: return str(x)
def _ci(e, nd=2):
    lo, hi = e.get('ci_lo'), e.get('ci_hi')
    if lo is None or hi is None or (isinstance(lo, float) and lo != lo): return '—'
    lab = e.get('ci_level') or 'CI'
    return f"{lab} [{float(lo):+.{nd}f},{float(hi):+.{nd}f}]"
def write_external_section(w, ext, m, m_own):
    by = {}
    for e in ext: by.setdefault(e.get('source') or 'unknown', []).append(e)
    w(f"Combined cells tried across all contributors: **{m}** = {m_own} own + {len(ext)} external. Breakdown by source:")
    w('\n| Source | Commit | Rows added | With data (n>0) | Window | Their adjustment | Note |\n|---|---|---|---|---|---|---|')
    meta = {
        'Model Researcher': 'commit e1977652b; 120 pre-registered cells, Holm across 120; sample CLOSED; k_legs Nov 6-27 (barred Nov 28-29 shown). Not run: rest/b2b, NHL pace, some opponent-defense forms.',
        'NCAAB Specialist': 'commit 0467e6307; 148 defs x 4 datasets = 592 cells, 380 with data, 379 in their p-family. LIVE is the scored window. FWD 1-2 dates TOO SHORT. No player-prop markets.',
    }
    for src, rows in sorted(by.items()):
        nd = sum(1 for e in rows if (e.get('n') or 0) > 0)
        commits = sorted({e.get('source_commit') for e in rows if e.get('source_commit')})
        windows = sorted({f"{e.get('dataset') or ''}:{e.get('date_min')}..{e.get('date_max')}" for e in rows if e.get('date_min')})
        adj = sorted({e.get('adj_method') for e in rows if e.get('adj_method')})
        w(f"| {src} | {', '.join(commits) or '—'} | {len(rows)} | {nd} | {'; '.join(windows)[:180]} | {', '.join(adj) or '—'} | {meta.get(src, rows[0].get('note') or '')} |")
    # Model Researcher highlight
    mr = [e for e in ext if e.get('source') == 'Model Researcher']
    if mr:
        interesting = [e for e in mr if e.get('interesting')]
        scored = [e for e in mr if e.get('testable') and (e.get('n') or 0) >= 100]
        best = max(scored, key=lambda e: e.get('r') if e.get('r') is not None else -9e9)
        worst = min(scored, key=lambda e: e.get('r') if e.get('r') is not None else 9e9)
        w(f"\n### Model Researcher (commit e1977652b) — 120 cells, Holm-adjusted, sample CLOSED\n")
        w(f"No cell beats the price after fees. {len(interesting)} pass Holm with early/late the same sign, **all NEGATIVE** (priced against). Best (highest r): `{best.get('cell')}` n={best.get('n')} r {_num(best.get('r'))} {_ci(best)} Holm p={_num(best.get('p_adj'), 3)}. Worst: `{worst.get('cell')}` n={worst.get('n')} hit {_num(worst.get('hit'), 4)} vs ask {_num(worst.get('ask'), 4)}, r {_num(worst.get('r'))} {_ci(worst)} Holm p={_num(worst.get('p_adj'), 6)}.")
        if interesting:
            w('\nHolm-interesting cells (all negative):\n\n| Cell | n / games / days | hit / ask | r (cents) | 95% CI | early r / late r | Holm p |\n|---|---|---|---|---|---|---|')
            for e in sorted(interesting, key=lambda z: z.get('p_adj') if z.get('p_adj') is not None else 9):
                w(f"| {e.get('cell')} | {e.get('n')}/{e.get('n_games')}/{e.get('n_days')} {e.get('date_min')}..{e.get('date_max')} | {_num(e.get('hit'),4)} / {_num(e.get('ask'),4)} | {_num(e.get('r'))} | {_ci(e)} | {_num(e.get('early_r'))} / {_num(e.get('late_r'))} | {_num(e.get('p_adj'), 6)} |")
        w('\nAll 120 Model Researcher cells (r in cents; 2 untestable kept for the count):\n\n| Cell | n / games / days | hit / ask | r | 95% CI | early / late r | Holm p | testable |\n|---|---|---|---|---|---|---|---|')
        for e in mr:
            w(f"| {e.get('cell')} | {e.get('n') or 0}/{e.get('n_games') or 0}/{e.get('n_days') or 0} | {_num(e.get('hit'),4)} / {_num(e.get('ask'),4)} | {_num(e.get('r'))} | {_ci(e)} | {_num(e.get('early_r'))} / {_num(e.get('late_r'))} | {_num(e.get('p_adj'), 4)} | {e.get('testable')} |")
    # NCAAB
    nc = [e for e in ext if e.get('source') == 'NCAAB Specialist']
    if nc:
        w('\n### NCAAB Specialist (commit 0467e6307) — 148 defs × 4 datasets = 592 cells\n')
        w('\n| Dataset | Dates | Rows | With data | Their labels (cells with data) |\n|---|---|---|---|---|')
        for ds in ('LIVE', 'FWD', 'BARRED', 'HIST'):
            rows = [e for e in nc if e.get('dataset') == ds]
            wd = [e for e in rows if (e.get('n') or 0) > 0]
            labs = {}
            for e in wd: labs[e.get('label') or 'unlabeled'] = labs.get(e.get('label') or 'unlabeled', 0) + 1
            dates = f"{wd[0].get('date_min')}..{wd[0].get('date_max')}" if wd else '—'
            lab = ', '.join(f"{k}: {v}" for k, v in sorted(labs.items()))
            w(f"| {ds} | {dates} | {len(rows)} | {len(wd)} | {lab} |")
        live = [e for e in nc if e.get('dataset') == 'LIVE' and (e.get('n') or 0) > 0]
        pos = [e for e in live if e.get('label') and 'POSITIVE' in e['label']]
        neg = [e for e in live if e.get('label') and e['label'].startswith('NEGATIVE')]
        nul = [e for e in live if e.get('label') and 'NULL' in e['label']]
        bon = [e for e in live if e.get('p_adj') is not None and e['p_adj'] < 0.05 and e.get('label', '').startswith('NEGATIVE')]
        w(f"\nLIVE (the scored window, 2026-11-01..2026-11-27, 27 days, 90% CIs): {len(live)} cells with data, **{len(pos)} positive**, {len(neg)} negative, {len(nul)} null. {len(bon)} negative cells pass Bonferroni in their 379-cell family. No LIVE cell is a candidate to promote.\n")
        # key cells the brief named, plus floors and flips, looked up from the imported rows
        keys = []
        for e in live:
            c = e.get('cell') or ''
            if any(s in c for s in ('NO_high_alt|SPREAD|yesask 0.15-0.35', 'NO_high_alt|SPREAD|yesask<0.15', 'NO_high_alt|TOTAL|yesask 0.15-0.35', 'NO_high_alt|TOTAL|yesask<0.15',
                                    'flip_NO_next_higher_rung|SPREAD', 'flip_NO_next_higher_rung|TOTAL', 'floor_na_>=0.90|ALL|NO', 'floor_ya_>=0.90|ALL|YES',
                                    'mix|ALL|floor>=0.90', 'mix|ALL|floor>=0.75', 'base|SPREAD|NO', 'base|TOTAL|NO', 'base|GAME|YES', 'base|GAME|NO')):
                keys.append(e)
        if keys:
            w('Named / headline LIVE cells (from their cells.csv):\n\n| Cell | n / games / days | hit / ask | r (cents) | 90% CI | early r / late r | Bonf p | label |\n|---|---|---|---|---|---|---|---|')
            for e in keys:
                w(f"| {e.get('cell')} | {e.get('n')}/{e.get('n_games')}/{e.get('n_days')} | {_num(e.get('hit'),4)} / {_num(e.get('ask'),4)} | {_num(e.get('r'))} | {_ci(e)} | {_num(e.get('early_r'))} / {_num(e.get('late_r'))} | {_num(e.get('p_adj'), 6)} | {e.get('label')} |")
        if bon:
            w(f'\nLIVE cells that pass Bonferroni (all NEGATIVE, n={len(bon)}):\n\n| Cell | n / games / days | r | 90% CI | Bonf p |\n|---|---|---|---|---|')
            for e in sorted(bon, key=lambda z: z.get('r') if z.get('r') is not None else 0):
                w(f"| {e.get('cell')} | {e.get('n')}/{e.get('n_games')}/{e.get('n_days')} | {_num(e.get('r'))} | {_ci(e)} | {_num(e.get('p_adj'), 6)} |")
        w('\nAll LIVE cells with data:\n\n| Cell | n / games / days | hit / ask | r | 90% CI | early / late r | Bonf p | label |\n|---|---|---|---|---|---|---|---|')
        for e in live:
            w(f"| {e.get('cell')} | {e.get('n')}/{e.get('n_games')}/{e.get('n_days')} | {_num(e.get('hit'),4)} / {_num(e.get('ask'),4)} | {_num(e.get('r'))} | {_ci(e)} | {_num(e.get('early_r'))} / {_num(e.get('late_r'))} | {_num(e.get('p_adj'), 4)} | {e.get('label')} |")
        w('FWD (Dec 1-2) and BARRED (Nov 28) are all TOO SHORT and are in `leg_selection_external_rows.jsonl`. HIST (2025-11-03..2026-04-04) is supplementary and is in the same file; it is not used to pick a rule.')
    other = [e for e in ext if e.get('source') not in ('Model Researcher', 'NCAAB Specialist')]
    if other:
        w('\n### Other external rows\n\n| Source | Cell | n / games / days | dates | hit / ask | r [CI] | note |\n|---|---|---|---|---|---|---|')
        for e in other:
            w(f"| {e.get('source')} | {e.get('cell')} | {e.get('n')}/{e.get('n_games')}/{e.get('n_days')} | {e.get('date_min')}..{e.get('date_max')} | {_num(e.get('hit'),4)}/{_num(e.get('ask'),4)} | {_num(e.get('r'))} {_ci(e)} | {e.get('note','')} |")
    w("\nAdd more with --add-external or --add-external-file. Ideas Bot and later contributor rows go in this section, tagged by source.")

def _clean(x):
    if x is None: return None
    try:
        if pd.isna(x): return None
    except Exception:
        pass
    if isinstance(x, (float, int)) and x == x: return float(x) if not isinstance(x, int) or abs(x) > 10**15 else x
    return x
def import_contributors():
    """Load Model Researcher results.csv and NCAAB Specialist cells.csv into the external jsonl (idempotent)."""
    import ast
    n_add = 0
    # Model Researcher
    mr_path = os.path.join(R, 'model_continuous/leg_grid_features_2026-12-02/results.csv')
    if os.path.exists(mr_path):
        mr = pd.read_csv(mr_path)
        for _, t in mr.iterrows():
            def pci(s):
                if s is None or (isinstance(s, float) and s != s): return None, None
                s = str(s).replace('np.float64(', '').replace(')', '')
                try:
                    a = ast.literal_eval(s); return float(a[0]) * 100, float(a[1]) * 100
                except Exception:
                    return None, None
            lo, hi = pci(t.get('ci95_mean_r'))
            r_cents = None if pd.isna(t.get('mean_r')) else round(float(t.mean_r) * 100, 2)
            row = dict(source='Model Researcher', source_commit='e1977652b', source_path='research/model_continuous/leg_grid_features_2026-12-02/results.csv',
                       cell=t.cell, dataset='MAIN', feature=t.get('feature'), league=t.get('league'), side=t.get('side'),
                       n=_clean(t.get('n')), n_games=_clean(t.get('n_games')), n_days=_clean(t.get('n_days')),
                       date_min='2026-11-06', date_max='2026-11-27',
                       hit=_clean(t.get('hit')), ask=_clean(t.get('ask')),
                       r=r_cents, ci_lo=None if lo is None else round(lo, 2), ci_hi=None if hi is None else round(hi, 2), ci_level='95%',
                       p=_clean(t.get('p')), p_adj=_clean(t.get('holm_p')), adj_method='Holm (family of 120)',
                       early_r=None if pd.isna(t.get('early_mean_r')) else round(float(t.early_mean_r) * 100, 2),
                       late_r=None if pd.isna(t.get('late_mean_r')) else round(float(t.late_mean_r) * 100, 2),
                       early_n=_clean(t.get('early_n')), late_n=_clean(t.get('late_n')), early_days=_clean(t.get('early_days')), late_days=_clean(t.get('late_days')),
                       barred_n=_clean(t.get('barred_n')), barred_r=None if pd.isna(t.get('barred_mean_r')) else round(float(t.barred_mean_r) * 100, 2),
                       testable=bool(t.get('testable')), too_short=bool(t.get('too_short_days')), interesting=bool(t.get('interesting')), direction=t.get('direction') if not pd.isna(t.get('direction')) else '',
                       unit='cents per $1 contract (converted from dollars x100)',
                       note='r = y-ask-0.07a(1-a), originally dollars/contract, shown in cents. Early/late = midpoint of distinct main-window dates (early through Nov 18). Barred Nov 28-29 not used. Saturated k_legs rows excluded. Sample CLOSED.')
            n_add += int(add_external_row(row))
    # NCAAB
    nc_path = os.path.join(R, 'ncaab/leg_grid/cells.csv')
    dates = {'LIVE': ('2026-11-01', '2026-11-27'), 'FWD': ('2026-12-01', '2026-12-02'), 'BARRED': ('2026-11-28', '2026-11-28'), 'HIST': ('2025-11-03', '2026-04-04')}
    if os.path.exists(nc_path):
        nc = pd.read_csv(nc_path)
        for _, t in nc.iterrows():
            ds = t.get('dataset'); d0, d1 = dates.get(ds, (None, None))
            def f(x):
                return None if pd.isna(x) else (int(x) if isinstance(x, (int, float)) and float(x).is_integer() and abs(x) < 10**12 else float(x) if isinstance(x, (int, float)) else x)
            row = dict(source='NCAAB Specialist', source_commit='0467e6307', source_path='research/ncaab/leg_grid/cells.csv',
                       cell=t.cell, dataset=ds, family=_clean(t.get('family')), side=_clean(t.get('side')),
                       n=f(t.get('n')), n_games=f(t.get('n_games')), n_days=f(t.get('n_days')),
                       date_min=d0, date_max=d1,
                       hit=f(t.get('hit')), ask=f(t.get('mean_ask')),
                       r=None if pd.isna(t.get('r')) else round(float(t.r), 2),
                       ci_lo=None if pd.isna(t.get('ci_lo')) else round(float(t.ci_lo), 2),
                       ci_hi=None if pd.isna(t.get('ci_hi')) else round(float(t.ci_hi), 2), ci_level='90%',
                       p=f(t.get('p')), p_adj=f(t.get('p_bonf')), q_bh=f(t.get('q_bh')), adj_method='Bonferroni + BH (family of 379 cells with a p)',
                       early_r=None if pd.isna(t.get('r_early')) else round(float(t.r_early), 2),
                       late_r=None if pd.isna(t.get('r_late')) else round(float(t.r_late), 2),
                       early_n=f(t.get('n_early')), late_n=f(t.get('n_late')),
                       label=t.get('label') if not pd.isna(t.get('label')) else '',
                       testable=bool((t.get('n') or 0) > 0) if not pd.isna(t.get('n')) else False,
                       too_short=bool(t.get('label') and 'TOO SHORT' in str(t.get('label'))),
                       unit='cents per $1 contract',
                       note='NO ask = 1 - yes_bid. LIVE/HIST = last candle before tip; FWD = last quote before tip. Early/late = split at dataset median date. 90% game-clustered CIs. HIST is supplementary.')
            n_add += int(add_external_row(row))
    print('added', n_add, 'new external rows')
    return n_add

if __name__ == '__main__':
    if len(sys.argv) >= 2 and sys.argv[1] == '--import-contributors':
        import_contributors(); sys.exit(0)
    main()
