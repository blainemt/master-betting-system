#!/usr/bin/env python3
"""GB-202 side-first alt-line sweep. Research only. Pre-holdout only (slates < 2026-12-28).
Runs locally as a background Python job. Writes research/creative/work/sweep_results.json,
sweep_ledger.csv and sweep_summary.txt."""
import sys, json, re, glob, os, sqlite3, unicodedata, itertools
sys.path.insert(0, 'research/creative/work')
import pandas as pd, numpy as np
from scipy import stats
os.chdir('/workspace/master-betting')
OUT = 'research/creative/work'

def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return ''
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', '', s); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return ' '.join(s.split())

def cstats(d, cluster='event_id'):
    n = len(d)
    if n == 0: return dict(n=0)
    hit = float(d.win.mean()); pr = float(d.price.mean()); gap = hit - pr
    r = d.win.astype(float) - d.price
    g = r.groupby(d[cluster].astype(str)).sum(); G = len(g)
    se = float(np.sqrt((g ** 2).sum() * G / (G - 1)) / n) if G > 1 else np.nan
    z = gap / se if se and se > 0 else np.nan
    p = float(2 * (1 - stats.norm.cdf(abs(z)))) if pd.notna(z) else np.nan
    hw = 1.96 * np.sqrt(max(hit * (1 - hit), 1e-9) / n)
    return dict(n=int(n), clusters=int(G), hit=hit, price=pr, gap=gap, se=se, lo=gap - 1.96 * se, hi=gap + 1.96 * se, p=p, hit_lo=hit - hw, hit_hi=hit + hw)

def cdiff(a, b, cluster='event_id'):
    if len(a) == 0 or len(b) == 0: return dict(diff=np.nan, p=np.nan)
    ra = a.win.astype(float) - a.price; rb = b.win.astype(float) - b.price
    dd = float(ra.mean() - rb.mean())
    ia = (ra - ra.mean()).groupby(a[cluster].astype(str)).sum() / len(a)
    ib = (rb - rb.mean()).groupby(b[cluster].astype(str)).sum() / len(b)
    infl = ia.sub(-ib, fill_value=0); G = len(infl)
    se = float(np.sqrt((infl ** 2).sum() * G / (G - 1))) if G > 1 else np.nan
    z = dd / se if se and se > 0 else np.nan
    p = float(2 * (1 - stats.norm.cdf(abs(z)))) if pd.notna(z) else np.nan
    return dict(diff=dd, se=se, lo=dd - 1.96 * se, hi=dd + 1.96 * se, p=p, clusters=int(G))

ledger = []
def log(hid, family, sport, market, desc, s=None, d=None, note=''):
    row = dict(id=hid, family=family, sport=sport, market=market, hypothesis=desc, note=note)
    if s: row.update({('stat_' + k): v for k, v in s.items()})
    if d: row.update({('cmp_' + k): v for k, v in d.items()})
    ledger.append(row)

R = {}
# =====================================================================================
# PART 1. Kalshi ladder universe (NBA/NFL/NHL, pregame last snapshot, slates Dec 23-27)
# =====================================================================================
S = pd.read_parquet(f'{OUT}/sides.parquet')
S['win'] = S.win.astype(bool)
S = S[S.league.isin(['nba', 'nfl', 'nhl'])].copy()
S['km'] = np.where(S.mtype.str.startswith('prop'), S.k_main - 0.5, S.k_main)
S['lean_model'] = S.model_mean - S.km
S['lean_base'] = S.b_l10 - S.km
S['lean_book'] = S.book_line - S.km
S['lean_model_book'] = S.model_mean - S.book_line
sd = S.b_sd.replace(0, np.nan)
for c in ['lean_model', 'lean_base', 'lean_book', 'lean_model_book']:
    S[c + '_z'] = S[c] / sd
S['dsgn'] = np.where(S.dir == 'over', 1, -1)
S['kind'] = np.where(S.mtype.str.startswith('prop'), 'prop', 'gameline')
S['shape2'] = np.select([(S.side == 'yes') & (S.k < S.k_main), (S.side == 'no') & (S.k > S.k_main)], ['YES_low', 'NO_high'], 'other')

# ---- game-line model leans from simulation caches (features_asof before game; generated later but trained on history)
sims = {}
for f in glob.glob('data/model_gate_cache/gamelines_*.json'):
    lg = f.split('gamelines_')[1].split('_')[0]
    dd = json.load(open(f))
    for key, gm in dd.get('games', {}).items():
        smp = np.array(gm.get('samples', []), dtype=float)
        if len(smp): sims[(lg, str(gm.get('espn_id')))] = dict(smp=smp, home=gm['home'].get('kalshi'), away=gm['away'].get('kalshi'))
NBA_ALIAS = {'NYK': 'NY', 'GSW': 'GS', 'SAS': 'SA', 'NOP': 'NO', 'UTA': 'UTAH', 'WAS': 'WSH'}
NHL_ALIAS = {'TB': 'TBL', 'NJ': 'NJD', 'LA': 'LAK', 'SJ': 'SJS'}
nbas = pd.read_parquet(f'{OUT}/nba_sched.parquet').set_index('game_id')
# nhl espn->nhl id mapping via schedules not needed: sims keyed by espn id
def gl_lean(r):
    s = sims.get((r.league, str(r.event_id)))
    if s is None: return np.nan
    smp = s['smp']; h, a = smp[:, 0], smp[:, 1]
    if r.mtype == 'total':
        mt = (h + a)
        return float(np.median(mt) - r.km)
    if r.mtype == 'spread':
        team = r.team
        if r.league == 'nba':
            t2 = NBA_ALIAS.get(team, team); home = nbas.loc[r.event_id].home if r.event_id in nbas.index else None
        else:
            t2 = NHL_ALIAS.get(team, team); home = s['home']
        if home is None: return np.nan
        margin_team = (h - a) if t2 == home else (a - h)
        # market expectation for this team: the strike where YES ~ 50%. Use km of the main rung of this team group
        return float(np.median(margin_team) - r.km)
    return np.nan
gl = S.kind == 'gameline'
S.loc[gl, 'lean_model'] = S[gl].apply(gl_lean, axis=1)
S['lean_model_z'] = np.where(S.kind == 'gameline', S.lean_model / S.groupby(['league', 'mtype']).lean_model.transform('std'), S.lean_model_z)

# market-implied main lean: main rung yes mid vs 0.5 (for spreads per team)
S['lean_mkt'] = S.main_yes_mid - 0.5

BANDS = {'85-95': (0.85, 0.95), '85-99': (0.85, 0.9901), '80-85': (0.80, 0.85), '95-99': (0.95, 0.9901)}
def band(df, b):
    lo, hi = BANDS[b]; return df[(df.price >= lo) & (df.price < hi) & (df.price <= 0.99)]

# ---------- A. shape: YES_low vs NO_high
A = []
for b in BANDS:
    Bb = band(S, b)
    for (lg, mt), d in Bb.groupby(['league', 'mtype']):
        yl = d[d.shape2 == 'YES_low']; nh = d[d.shape2 == 'NO_high']
        row = dict(band=b, league=lg, mtype=mt)
        if len(yl) >= 10: row['yes_low'] = cstats(yl)
        if len(nh) >= 10: row['no_high'] = cstats(nh)
        if len(yl) >= 10 and len(nh) >= 10:
            row['diff_nohigh_minus_yeslow'] = cdiff(nh, yl)
            log(f'A-{b}-{lg}-{mt}', 'shape', lg, mt, f'{b}: NO-high beats YES-low (gap difference)', d=row['diff_nohigh_minus_yeslow'])
        for sh in ['yes_low', 'no_high']:
            if sh in row: log(f'A-{b}-{lg}-{mt}-{sh}', 'shape_calib', lg, mt, f'{b}: {sh} calibrated (hit vs ask)', s=row[sh])
        A.append(row)
    for (lg, kd), d in Bb.groupby(['league', 'kind']):
        yl = d[d.shape2 == 'YES_low']; nh = d[d.shape2 == 'NO_high']
        if len(yl) >= 10 and len(nh) >= 10:
            df = cdiff(nh, yl)
            A.append(dict(band=b, league=lg, mtype='ALL_' + kd, yes_low=cstats(yl), no_high=cstats(nh), diff_nohigh_minus_yeslow=df))
            log(f'A-{b}-{lg}-ALL{kd}', 'shape', lg, 'ALL_' + kd, f'{b}: NO-high beats YES-low, pooled {kd}', d=df)
R['A_shape'] = A

# ---------- B. direction alignment by lean source
Bs = []
LEANS = ['lean_model', 'lean_base', 'lean_book', 'lean_model_book', 'lean_mkt']
for b in ['85-95', '85-99']:
    Bb = band(S, b)
    for lc in LEANS:
        for (lg, kd), d0 in Bb.groupby(['league', 'kind']):
            d = d0[d0[lc].notna() & (d0[lc] != 0)].copy()
            if len(d) < 30: continue
            d['aligned'] = d.dsgn == np.sign(d[lc])
            al = d[d.aligned]; op = d[~d.aligned]
            row = dict(band=b, lean=lc, league=lg, kind=kd, aligned=cstats(al), opposed=cstats(op), price_only=cstats(d))
            if len(al) >= 10 and len(op) >= 10:
                row['diff_aligned_minus_opposed'] = cdiff(al, op)
                log(f'B-{b}-{lc}-{lg}-{kd}', 'direction', lg, kd, f'{b}: alts aligned with {lc} beat opposed alts', d=row['diff_aligned_minus_opposed'])
                row['diff_aligned_minus_priceonly'] = cdiff(al, d)
            # strength split
            z = d[lc + '_z'] if lc + '_z' in d else d[lc]
            if z.notna().sum() > 30:
                q = z.abs()
                cuts = q.quantile([0.5]).iloc[0]
                for lab, m in [('weak', q <= cuts), ('strong', q > cuts)]:
                    aa = d[m & d.aligned]; oo = d[m & ~d.aligned]
                    if len(aa) >= 10 and len(oo) >= 10:
                        dfc = cdiff(aa, oo)
                        row['strength_' + lab] = dict(aligned=cstats(aa), opposed=cstats(oo), diff=dfc, cut=float(cuts))
                        log(f'B-{b}-{lc}-{lg}-{kd}-{lab}', 'direction_strength', lg, kd, f'{b}: {lab} {lc} lean: aligned beat opposed', d=dfc)
            # per market
            pm = {}
            for mt, dm in d.groupby('mtype'):
                aa = dm[dm.aligned]; oo = dm[~dm.aligned]
                if len(aa) >= 10 and len(oo) >= 10:
                    dfc = cdiff(aa, oo)
                    pm[mt] = dict(aligned=cstats(aa), opposed=cstats(oo), diff=dfc)
                    log(f'B-{b}-{lc}-{lg}-{mt}', 'direction_market', lg, mt, f'{b}: aligned with {lc} beat opposed', d=dfc)
            row['by_market'] = pm
            Bs.append(row)
R['B_direction'] = Bs

# ---------- C. lean quality: does the lean pick the main-line side?
C = []
g = S.drop_duplicates('grp').copy()
g['over_main'] = np.where(g.mtype.str.startswith('prop'), g.actual >= g.k_main, g.actual > g.km)
for (lg, mt), d0 in g.groupby(['league', 'mtype']):
    for lc in LEANS:
        d = d0[d0[lc].notna() & (d0[lc] != 0)]
        if len(d) < 20: continue
        acc = float(((d[lc] > 0) == d.over_main).mean())
        se = np.sqrt(acc * (1 - acc) / len(d))
        mk = float(((d.main_yes_mid > 0.5) == d.over_main).mean())
        C.append(dict(league=lg, mtype=mt, lean=lc, n=int(len(d)), acc=acc, lo=acc - 1.96 * se, hi=acc + 1.96 * se, market_fav_acc=mk))
R['C_lean_quality'] = C

# ---------- D. distance from main line x lean strength (aligned only), and optimal distance
D = []
Bb = band(S, '85-95').copy()
Bb['adist'] = Bb.dist_rungs.abs()
Bb['distb'] = pd.cut(Bb.adist, [-0.1, 1, 2, 3, 99], labels=['<=1', '2', '3', '4+'])
for lc in ['lean_model', 'lean_base']:
    for (lg, kd), d0 in Bb.groupby(['league', 'kind']):
        d = d0[d0[lc].notna() & (d0[lc] != 0)].copy()
        if len(d) < 40: continue
        d['aligned'] = d.dsgn == np.sign(d[lc])
        z = d[lc + '_z'].abs()
        med = z.median()
        d['strength'] = np.where(z > med, 'strong', 'weak')
        for (st, db, al), dd in d.groupby(['strength', 'distb', 'aligned'], observed=True):
            if len(dd) < 10: continue
            s = cstats(dd)
            D.append(dict(lean=lc, league=lg, kind=kd, strength=st, dist=str(db), aligned=bool(al), **s))
            log(f'D-{lc}-{lg}-{kd}-{st}-{db}-{"al" if al else "op"}', 'distance', lg, kd, f'85-95: {st} {lc}, dist {db}, {"aligned" if al else "opposed"} calibrated', s=s)
R['D_distance'] = D

# ---------- E. model edge on aligned alts: model prob for the alt vs ask
E = []
# compute model probability for each alt from forecasts? forecasts have prob only at their own line. Use empirical: model pmf not stored.
# Use model_mean vs threshold with baseline sd -> normal approx as proxy "model alt prob"
from math import erf, sqrt
def ncdf(x): return 0.5 * (1 + erf(x / sqrt(2)))
P = S[S.mtype.str.startswith('prop') & S.model_mean.notna() & S.b_sd.notna()].copy()
thr_line = P.k - 0.5
zsc = (thr_line - P.model_mean) / P.b_sd.clip(lower=0.5)
p_over = 1 - zsc.map(ncdf)
P['model_alt_p'] = np.where(P.side == 'yes', p_over, 1 - p_over)
P['edge'] = P.model_alt_p - P.price
Pb = band(P, '85-95')
for lg, d0 in Pb.groupby('league'):
    d = d0[d0.lean_model.notna() & (d0.lean_model != 0)].copy()
    d['aligned'] = d.dsgn == np.sign(d.lean_model)
    for lab, m in [('edge>=0.03', d.edge >= 0.03), ('edge 0..0.03', (d.edge >= 0) & (d.edge < 0.03)), ('edge<0', d.edge < 0)]:
        for al in [True, False]:
            dd = d[m & (d.aligned == al)]
            if len(dd) < 10: continue
            s = cstats(dd)
            E.append(dict(league=lg, edge=lab, aligned=al, **s))
            log(f'E-{lg}-{lab}-{"al" if al else "op"}', 'model_edge', lg, 'props', f'85-95: {lab}, {"aligned" if al else "opposed"}: hit vs ask', s=s)
    # model alt prob calibration overall
    for lab, m in [('model_alt>=ask', d.model_alt_p >= d.price), ('model_alt<ask', d.model_alt_p < d.price)]:
        dd = d[m]
        if len(dd) >= 10:
            s = cstats(dd); E.append(dict(league=lg, edge=lab, aligned=None, **s))
R['E_model_edge'] = E

# ---------- F. fragility (NBA props)
F = []
L = S[(S.league == 'nba') & (S.kind == 'prop')].copy()
L['mins'] = pd.to_numeric(L.minutes, errors='coerce').fillna(0)
L['collapse'] = L.mins < 15
L['role_risk'] = np.where(L.min_l5.isna(), 0.1, np.clip((28 - L.min_l5) / 28, 0, 1))
L['vol_risk'] = np.clip(L.min_sd.fillna(L.min_sd.median()) / 12, 0, 1)
L['bench_risk'] = 1 - L.start_rate.fillna(0.5)
L['missed_risk'] = (L.team_games_since.fillna(0) >= 2).astype(float)
L['fragility'] = 0.5 * L.role_risk + 0.2 * L.vol_risk + 0.2 * L.bench_risk + 0.1 * L.missed_risk
Lb = band(L, '85-95')
Lb = Lb[Lb.shape2.isin(['YES_low', 'NO_high'])].copy()
pg = L.drop_duplicates(['event_id', 'pn'])
F.append(dict(collapse_by_role={k: dict(n=int(len(v)), collapse=float(v.collapse.mean())) for k, v in pg.assign(role=np.where(pg.min_l5.isna(), 'unknown', np.where(pg.min_l5 >= 28, 'secure', np.where(pg.min_l5 >= 20, 'rotation', 'low_role')))).groupby('role')}))
lm = Lb[Lb.collapse]
F.append(dict(when_collapse={sh: cstats(v) for sh, v in lm.groupby('shape2')}))
F.append(dict(when_played15={sh: cstats(v) for sh, v in Lb[~Lb.collapse].groupby('shape2')}))
miss = Lb[~Lb.win]
F.append(dict(miss_share_collapse={sh: float(v.collapse.mean()) for sh, v in miss.groupby('shape2')}))
Lb['fb'] = pd.qcut(Lb.fragility, 3, labels=['low', 'mid', 'high'], duplicates='drop')
for (sh, fb), v in Lb.groupby(['shape2', 'fb'], observed=True):
    s = cstats(v); F.append(dict(shape=sh, frag=str(fb), **s))
# selection rules: top-K per slate, one per player
Lb['frag_exposure'] = np.where(Lb.shape2 == 'YES_low', Lb.fragility, 0.0)
rules = {}
for K in [3, 5, 10, 20]:
    for rule, col, asc in [('price_only', 'price', False), ('low_fragility_yeslow', 'frag_exposure', True), ('no_high_only', None, None)]:
        picks = []
        for slate, d in Lb.groupby('slate'):
            if rule == 'no_high_only':
                d = d[d.shape2 == 'NO_high'].sort_values('price', ascending=False)
            elif rule == 'low_fragility_yeslow':
                d = d.sort_values(['frag_exposure', 'price'], ascending=[True, False])
            else:
                d = d.sort_values('price', ascending=False)
            d = d.drop_duplicates(['event_id', 'pn'])
            picks.append(d.head(K))
        Pk = pd.concat(picks)
        s = cstats(Pk); s['yes_low_share'] = float((Pk.shape2 == 'YES_low').mean())
        rules[f'K{K}_{rule}'] = s
        log(f'F-K{K}-{rule}', 'fragility_selection', 'nba', 'props', f'85-95 top-{K}/slate by {rule}', s=s)
F.append(dict(selection_rules=rules))
R['F_fragility'] = F

# ---------- G. ladder-up: lowest vs highest rung above floor within same player/market/side
Gs = []
for floor in [0.85, 0.90]:
    d0 = S[(S.price >= floor) & (S.price <= 0.98) & (S.kind == 'prop')]
    for (lg, side), ds in d0.groupby(['league', 'side']):
        lo = ds.sort_values('k').groupby('grp').head(1).set_index('grp')
        hi = ds.sort_values('k').groupby('grp').tail(1).set_index('grp')
        m = lo.join(hi, lsuffix='_lo', rsuffix='_hi')
        m = m[m.k_lo != m.k_hi]
        if len(m) < 10: continue
        pdiff = ((m.win_hi.astype(float) - m.price_hi) - (m.win_lo.astype(float) - m.price_lo))
        gg = pdiff.groupby(m.event_id_lo.astype(str)).sum(); Gn = len(gg)
        se = float(np.sqrt((gg ** 2).sum() * Gn / (Gn - 1)) / len(m)) if Gn > 1 else np.nan
        zz = pdiff.mean() / se if se and se > 0 else np.nan
        row = dict(floor=floor, league=lg, side=side, groups=int(len(m)), low_hit=float(m.win_lo.mean()), low_price=float(m.price_lo.mean()),
                   high_hit=float(m.win_hi.mean()), high_price=float(m.price_hi.mean()), paired_gap_diff_high_minus_low=float(pdiff.mean()), se=se,
                   p=float(2 * (1 - stats.norm.cdf(abs(zz)))) if pd.notna(zz) else np.nan)
        if lg == 'nba':
            for sec in [True, False]:
                mm = m[(m.min_l5_lo >= 28) == sec]
                if len(mm) >= 10:
                    pdd = ((mm.win_hi.astype(float) - mm.price_hi) - (mm.win_lo.astype(float) - mm.price_lo))
                    row[f'secure_{sec}'] = dict(groups=int(len(mm)), low_hit=float(mm.win_lo.mean()), high_hit=float(mm.win_hi.mean()), paired=float(pdd.mean()))
        Gs.append(row)
        log(f'G-{floor}-{lg}-{side}', 'ladder_up', lg, 'props', f'floor {floor} {side}: highest rung above floor beats lowest rung (paired gap diff)', d=dict(diff=row['paired_gap_diff_high_minus_low'], p=row['p']))
R['G_ladder_up'] = Gs

# ---------- H. PROT
H = []
for b in ['85-95']:
    Bb = band(S, b)
    for (lg, prot, side), d in Bb[Bb.kind == 'prop'].groupby(['league', 'prot', 'side']):
        if len(d) < 10: continue
        s = cstats(d); H.append(dict(band=b, league=lg, prot=bool(prot), side=side, **s))
R['H_prot_ladder'] = H
S.to_parquet(f'{OUT}/sides_with_gl.parquet')

# =====================================================================================
# PART 2. Placed legs Oct 21 - Dec 27 (distinct ticker+side), all sports
# =====================================================================================
PL = pd.read_parquet(f'{OUT}/placed_distinct.parquet')
PL = PL[PL.sport.isin(['nba', 'nhl', 'nfl', 'cbb', 'cfb', 'mlb'])].copy()
PL['win'] = PL.win.astype(bool)
PL['mins'] = pd.to_numeric(PL.act_min, errors='coerce')
I = []
for b in ['85-95', '85-99']:
    Bb = band(PL, b)
    for (sp, mt), d in Bb.groupby(['sport', 'mtype']):
        y = d[d.side == 'yes']; n = d[d.side == 'no']
        if len(y) < 15 or len(n) < 15: continue
        df = cdiff(n, y)
        I.append(dict(band=b, sport=sp, mtype=mt, yes=cstats(y), no=cstats(n), diff_no_minus_yes=df))
        log(f'I-{b}-{sp}-{mt}', 'placed_side', sp, mt, f'placed {b}: NO side beats YES side', d=df)
    for (sp, pr, sd_), d in Bb[Bb.mtype.str.startswith('prop')].groupby(['sport', 'prot', 'side']):
        if len(d) < 15: continue
        s = cstats(d); I.append(dict(band=b, sport=sp, prot=bool(pr), side=sd_, **s))
        log(f'I-{b}-{sp}-prot{int(pr)}-{sd_}', 'placed_prot', sp, 'props', f'placed {b}: prot={pr} side={sd_} calibrated', s=s)
R['I_placed'] = I

# miss causes on placed NBA props
J = {}
B = band(PL, '85-95')
B = B[(B.sport == 'nba') & B.mtype.str.startswith('prop')].copy()
B['dnp_'] = B.act_dnp.fillna(False).astype(bool) | (B.mins == 0)
B['lowmin'] = B.mins < 15
def cause(r):
    if r.win: return 'hit'
    if r.dnp_: return 'dnp'
    if r.lowmin: return 'low_minutes'
    if bool(r.blowout20) if pd.notna(r.blowout20) else False: return 'blowout'
    if pd.notna(r.game_margin) and abs(r.game_margin) >= 20: return 'blowout'
    return 'variance'
B['cause'] = B.apply(cause, axis=1)
J['counts'] = B.groupby(['side', 'cause']).size().unstack(fill_value=0).to_dict()
mm = B[~B.win]
J['miss_share'] = (mm.groupby(['side', 'cause']).size() / mm.groupby('side').size()).unstack().to_dict()
lm = B[B.lowmin | B.dnp_]
J['when_dnp_or_lowmin'] = {sd_: cstats(v) for sd_, v in lm.groupby('side')}
J['when_played'] = {sd_: cstats(v) for sd_, v in B[~(B.lowmin | B.dnp_)].groupby('side')}
R['J_placed_miss_causes'] = J

# placed legs vs model lean (NBA props) incl. misses against lean
PW = pd.read_parquet(f'{OUT}/placed_with_lean.parquet')
PW['win'] = PW.win.astype(bool)
K = {}
Bx = band(PW, '85-95')
Bx = Bx[(Bx.sport == 'nba') & Bx.lean.notna() & (Bx.lean != 0)].copy()
Bx['dir'] = np.where(Bx.side == 'yes', 1, -1)
Bx['aligned'] = Bx.dir == np.sign(Bx.lean)
K['aligned'] = cstats(Bx[Bx.aligned]); K['opposed'] = cstats(Bx[~Bx.aligned]); K['diff'] = cdiff(Bx[Bx.aligned], Bx[~Bx.aligned])
log('K-placed-aligned', 'placed_direction', 'nba', 'props', 'placed 85-95: legs aligned with model main-line lean beat opposed legs', d=K['diff'])
ms = Bx[~Bx.win]
K['misses'] = int(len(ms)); K['misses_opposed'] = int((~ms.aligned).sum())
K['legs'] = int(len(Bx)); K['legs_opposed'] = int((~Bx.aligned).sum())
# baseline lean for placed legs: b? not available; use model only
R['K_placed_lean'] = K

# =====================================================================================
# PART 3. NCAAB settled Kalshi legs Nov 1 - Dec 16 with model p (spreads, totals, ML)
# =====================================================================================
import duckdb
nc = duckdb.connect().sql("select * from 'research/ncaab/calibration/oos_legs.parquet' where date < '2026-12-28' and y is not null and a is not null").df()
nc['side'] = nc.side.str.lower()
nc['win'] = nc.y.astype(int) == 1
nc['price'] = nc.a
nc['event_id'] = nc.game_id.astype(str)
def strike(t):
    m = re.search(r'-(\d+)$', t); return float(m.group(1)) if m else np.nan
nc['k'] = nc.ticker.map(strike)
nc['team'] = nc.ticker.str.split('-').str[2].str.extract(r'^([A-Z]+)')[0]
N = {}
# main line per game/family: rung with yes mid closest to 0.5
nc['yes_mid'] = (nc.ya + (1 - nc.na)) / 2
nc['p_yes_mkt'] = nc.yes_mid
grpcols = ['game_id', 'family'] + (['team'] if False else [])
nc['grp'] = np.where(nc.family == 'SPREAD', nc.game_id.astype(str) + '|' + nc.team.fillna(''), nc.game_id.astype(str) + '|' + nc.family)
nc['d50'] = (nc.yes_mid - 0.5).abs()
mn = nc.sort_values('d50').groupby('grp').head(1)[['grp', 'k', 'p_yes', 'yes_mid']].rename(columns={'k': 'k_main', 'p_yes': 'model_main_pyes', 'yes_mid': 'main_mid'})
nc = nc.merge(mn, on='grp', how='left')
nc['shape2'] = np.select([(nc.side == 'yes') & (nc.k < nc.k_main), (nc.side == 'no') & (nc.k > nc.k_main)], ['YES_low', 'NO_high'], 'other')
# model lean on main line: for totals YES=over; for spreads YES = team covers the strike (team wins by >= k)
nc['lean_model'] = nc.model_main_pyes - 0.5
nc['lean_mkt'] = nc.main_mid - 0.5
nc['dsgn'] = np.where(nc.side == 'yes', 1, -1)
NN = []
for b in ['85-95', '85-99']:
    Bb = band(nc, b)
    for fam, d in Bb.groupby('family'):
        yl = d[d.shape2 == 'YES_low']; nh = d[d.shape2 == 'NO_high']
        row = dict(band=b, family=fam)
        if len(yl) >= 10: row['yes_low'] = cstats(yl)
        if len(nh) >= 10: row['no_high'] = cstats(nh)
        if len(yl) >= 10 and len(nh) >= 10:
            row['diff'] = cdiff(nh, yl); log(f'N-{b}-{fam}-shape', 'ncaab_shape', 'ncaab', fam, f'{b}: NO-high beats YES-low', d=row['diff'])
        for lc in ['lean_model', 'lean_mkt']:
            dd = d[d[lc].notna() & (d[lc] != 0)].copy()
            dd['aligned'] = dd.dsgn == np.sign(dd[lc])
            al = dd[dd.aligned]; op = dd[~dd.aligned]
            if len(al) >= 10 and len(op) >= 10:
                dfc = cdiff(al, op)
                row[lc] = dict(aligned=cstats(al), opposed=cstats(op), diff=dfc)
                log(f'N-{b}-{fam}-{lc}', 'ncaab_direction', 'ncaab', fam, f'{b}: aligned with {lc} beats opposed', d=dfc)
                # strength
                q = dd[lc].abs(); cut = q.median()
                for lab, m in [('weak', q <= cut), ('strong', q > cut)]:
                    aa = dd[m & dd.aligned]; oo = dd[m & ~dd.aligned]
                    if len(aa) >= 10 and len(oo) >= 10:
                        dfc2 = cdiff(aa, oo); row[lc][lab] = dict(aligned=cstats(aa), opposed=cstats(oo), diff=dfc2)
                        log(f'N-{b}-{fam}-{lc}-{lab}', 'ncaab_direction_strength', 'ncaab', fam, f'{b}: {lab} {lc}: aligned beats opposed', d=dfc2)
        # model edge: model p for the leg vs ask, aligned only
        dd = d[d.lean_model.notna()].copy()
        dd['aligned'] = dd.dsgn == np.sign(dd.lean_model)
        for lab, m in [('model>=ask', dd.p >= dd.price), ('model<ask', dd.p < dd.price)]:
            for al in [True, False]:
                x = dd[m & (dd.aligned == al)]
                if len(x) >= 10:
                    s = cstats(x); row[f'{lc_ if (lc_:=lc) else ""}{lab}_{"al" if al else "op"}'] = s
        NN.append(row)
    # moneyline
    ml = Bb[Bb.family == 'GAME']
N['rows'] = NN
# distance for NCAAB
R['N_ncaab'] = N

# =====================================================================================
# PART 4. NCAAF / MLB / NFL / NHL / NBA historical game lines from closing lines (shape & lean proxies)
# =====================================================================================
Hc = sqlite3.connect('file:data/game_lines.db?mode=ro', uri=True); Hc.execute('PRAGMA query_only=ON')
gl_rows = pd.read_sql_query("select sport, game_date, event_key, home, away, market, line, is_close from game_lines where market in ('spread','total') and game_date < '2026-12-28'", Hc)
res = pd.read_sql_query("select sport, event_key, home_score, away_score from game_results", Hc)
Hc.close()
R['hist_gamelines_coverage'] = gl_rows.groupby(['sport', 'market']).size().to_dict().__repr__()

# =====================================================================================
# PART 5. Book alt ladders (sportsbook alternate lines) NBA props Dec 16-27: direction on book prices
# =====================================================================================
c = duckdb.connect()
bk = c.sql("""select event_id, commence_time, bookmaker, market, outcome, player, point, price
 from 'data/odds_api_historical/event_odds/sport=nba/kind=close/*.parquet'
 where market in ('player_points_alternate','player_rebounds_alternate','player_assists_alternate','player_threes_alternate',
                  'player_points','player_rebounds','player_assists','player_threes')""").df()
bk['pn'] = bk.player.map(norm)
bk['base_market'] = bk.market.str.replace('_alternate', '')
bk['gd'] = (pd.to_datetime(bk.commence_time, utc=True) - pd.Timedelta(hours=8)).dt.tz_localize(None).dt.normalize()
def amer_prob(o):
    o = float(o)
    return 100 / (o + 100) if o > 0 else -o / (-o + 100)
bk['imp'] = bk.price.map(amer_prob)
# consensus implied prob per player/market/point/outcome across books (median), then normalize over/under pairs
cons = bk.groupby(['event_id', 'gd', 'pn', 'base_market', 'point', 'outcome']).imp.median().unstack('outcome').dropna()
cons['nv_over'] = cons['Over'] / (cons['Over'] + cons['Under'])
cons = cons.reset_index()
# main line: point where nv_over closest to 0.5 among main market rows
mainpts = bk[bk.market == bk.base_market].groupby(['event_id', 'pn', 'base_market']).point.median().rename('main_point').reset_index()
cons = cons.merge(mainpts, on=['event_id', 'pn', 'base_market'], how='left')
# outcomes from NBA box
nba = pd.read_parquet(f'{OUT}/nba_box.parquet')
nba['gd'] = pd.to_datetime(nba.game_date)
BM = {'player_points': 'points', 'player_rebounds': 'rebounds', 'player_assists': 'assists', 'player_threes': 'threes'}
# map odds event -> nothing; join by date + player name
box = nba[['gd', 'pn', 'points', 'rebounds', 'assists', 'threes', 'minutes', 'played', 'game_id']].copy()
cons = cons.merge(box, on=['gd', 'pn'], how='left')
cons = cons[cons.game_id.notna() & cons.main_point.notna()].copy()
rowsB = []
for r in cons.itertuples():
    st = r._asdict() if hasattr(r, '_asdict') else None
for side in ['over', 'under']:
    t = cons.copy()
    t['side'] = side
    act = t.apply(lambda r: r[BM[r.base_market]], axis=1)
    played = t.played.astype(bool)
    t['actual'] = np.where(played, act, 0.0)
    if side == 'over':
        t['win'] = t.actual > t.point; t['price'] = t.nv_over
        t['shape2'] = np.where(t.point < t.main_point, 'YES_low', 'other')
    else:
        t['win'] = t.actual <= t.point; t['price'] = 1 - t.nv_over
        t['shape2'] = np.where(t.point > t.main_point, 'NO_high', 'other')
    t['dir'] = side
    rowsB.append(t)
BK = pd.concat(rowsB, ignore_index=True)
BK['league'] = 'nba'; BK['mtype'] = BK.base_market
# model means
f = pd.read_parquet(f'{OUT}/forecasts.parquet')
f['pn'] = f.player.map(norm); f['st'] = pd.to_datetime(f.start_utc, utc=True, format='ISO8601')
f['lock'] = pd.to_datetime(f.locked_at, utc=True, format='ISO8601')
f = f[(f.lock < f.st) & f.model.str.endswith('_v2')]
f['gd'] = (f.st - pd.Timedelta(hours=8)).dt.tz_localize(None).dt.normalize()
FM = {'nba_points_v2': 'player_points', 'nba_rebounds_v2': 'player_rebounds', 'nba_assists_v2': 'player_assists', 'nba_threes_v2': 'player_threes'}
f['base_market'] = f.model.map(FM)
fm = f.dropna(subset=['base_market']).sort_values('lock').groupby(['gd', 'pn', 'base_market']).tail(1)[['gd', 'pn', 'base_market', 'mean']]
BK = BK.merge(fm, on=['gd', 'pn', 'base_market'], how='left')
BK['lean_model'] = BK['mean'] - BK.main_point
BK['dsgn'] = np.where(BK.dir == 'over', 1, -1)
BK.to_parquet(f'{OUT}/book_alt_nba.parquet')
BB = []
for b in ['85-95', '85-99']:
    Bb = band(BK, b)
    for mk_, d in Bb.groupby('base_market'):
        yl = d[d.shape2 == 'YES_low']; nh = d[d.shape2 == 'NO_high']
        row = dict(band=b, market=mk_)
        if len(yl) >= 10: row['yes_low'] = cstats(yl, 'game_id')
        if len(nh) >= 10: row['no_high'] = cstats(nh, 'game_id')
        if len(yl) >= 10 and len(nh) >= 10:
            row['diff'] = cdiff(nh, yl, 'game_id'); log(f'BK-{b}-{mk_}-shape', 'book_shape', 'nba', mk_, f'book alts {b}: under-high beats over-low', d=row['diff'])
        dd = d[d.lean_model.notna() & (d.lean_model != 0) & d.shape2.isin(['YES_low', 'NO_high'])].copy()
        dd['aligned'] = dd.dsgn == np.sign(dd.lean_model)
        al = dd[dd.aligned]; op = dd[~dd.aligned]
        if len(al) >= 10 and len(op) >= 10:
            dfc = cdiff(al, op, 'game_id'); row['lean_model'] = dict(aligned=cstats(al, 'game_id'), opposed=cstats(op, 'game_id'), diff=dfc)
            log(f'BK-{b}-{mk_}-lean', 'book_direction', 'nba', mk_, f'book alts {b}: aligned with model lean beats opposed', d=dfc)
        BB.append(row)
    d = Bb[Bb.shape2.isin(['YES_low', 'NO_high'])]
    yl = d[d.shape2 == 'YES_low']; nh = d[d.shape2 == 'NO_high']
    dfp = cdiff(nh, yl, 'game_id')
    BB.append(dict(band=b, market='ALL', yes_low=cstats(yl, 'game_id'), no_high=cstats(nh, 'game_id'), diff=dfp))
    dd = d[d.lean_model.notna() & (d.lean_model != 0)].copy()
    dd['aligned'] = dd.dsgn == np.sign(dd.lean_model)
    dfa = cdiff(dd[dd.aligned], dd[~dd.aligned], 'game_id')
    BB.append(dict(band=b, market='ALL_lean', aligned=cstats(dd[dd.aligned], 'game_id'), opposed=cstats(dd[~dd.aligned], 'game_id'), diff=dfa))
    log(f'BK-{b}-ALL-shape', 'book_shape', 'nba', 'ALL', f'book alts {b}: under-high beats over-low (pooled)', d=dfp)
    log(f'BK-{b}-ALL-lean', 'book_direction', 'nba', 'ALL', f'book alts {b}: aligned with model lean beats opposed (pooled)', d=dfa)
    # collapse: DNP or <15 min
    dd2 = d.copy(); dd2['mins'] = pd.to_numeric(dd2.minutes, errors='coerce').fillna(0)
    col = dd2[(~dd2.played.astype(bool)) | (dd2.mins < 15)]
    BB.append(dict(band=b, market='ALL_collapse', **{sh: cstats(v, 'game_id') for sh, v in col.groupby('shape2')}))
R['BK_book_alts'] = BB

# =====================================================================================
# Multiple testing: BH on comparison p-values
# =====================================================================================
LG = pd.DataFrame(ledger)
pv = LG['cmp_p'] if 'cmp_p' in LG else pd.Series(dtype=float)
m = pv.notna()
ps = pv[m].values
order = np.argsort(ps); ranks = np.empty(len(ps)); ranks[order] = np.arange(1, len(ps) + 1)
bh = ps * len(ps) / ranks
# enforce monotonicity
bh_sorted = np.minimum.accumulate(bh[order][::-1])[::-1]
bh2 = np.empty(len(ps)); bh2[order] = bh_sorted
LG['bh_q'] = np.nan
LG.loc[m, 'bh_q'] = np.minimum(bh2, 1)
LG['bonferroni_p'] = np.minimum(pv * m.sum(), 1)
LG.to_csv('research/creative/multiple_testing_ledger_gb202.csv', index=False)
R['n_tests_with_p'] = int(m.sum())
json.dump(R, open(f'{OUT}/sweep_results.json', 'w'), indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
print('done', len(LG), 'ledger rows;', int(m.sum()), 'with p')
