#!/usr/bin/env python3
"""CLA-166 walk-forward: out-of-zone-swing (chase) twin, pitcher induced chase vs opponent team chase.
Reads only parquet/CSV/JSON files. Writes results JSON + extracts beside this script. Research only."""
import pandas as pd, numpy as np, json, os, re, sys, warnings, unicodedata
warnings.filterwarnings('ignore')
from sklearn.linear_model import LogisticRegression
ROOT = '/workspace/master-betting'
W = ROOT + '/research/freebuff_runs/fbq529_work'
OUT = ROOT + '/research/claude_architect/reports/CLA-166_scripts'
RES = {}
# optional argument "centre": subtract the as-of (prior-date, same-season) mean of each chase feature across starts,
# so a season-wide level shift in the twin (2026 called-strike regime) cannot leak into the feature
CENTRE = len(sys.argv) > 1 and sys.argv[1] == 'centre'
SUF = '_c' if CENTRE else ''


def save():
    json.dump(RES, open(OUT + '/results' + SUF + '.json', 'w'), indent=1, default=float)


def lgt(p):
    return np.log(p / (1 - p))


# ---------------- Stage 1: one-day truth check of the identity twin
sc = pd.read_csv(ROOT + '/research/mlb_specialist/samples/sc.csv', low_memory=False, encoding='utf-8-sig')
WH = set(['swinging_strike', 'swinging_strike_blocked', 'foul_tip', 'missed_bunt'])
SW = WH | set(['foul', 'foul_bunt', 'hit_into_play', 'bunt_foul_tip'])
d = sc.description.fillna('')
sc['swing'] = d.isin(SW).astype(int)
sc['called'] = (d == 'called_strike').astype(int)
sc['iz'] = sc.zone.between(1, 9).astype(int)
sc['oz'] = (sc.zone.notna() & (sc.iz == 0)).astype(int)
sc['osw'] = sc.oz * sc.swing
sc['izc'] = sc.iz * sc.called
sc['ozc'] = sc.oz * sc.called
sc['izb'] = sc.iz * (1 - sc.swing) * (1 - sc.called)
R_DAY = sc.izc.sum() / (sc.izc.sum() + sc.izb.sum())
sc['bat_team'] = np.where(sc.inning_topbot == 'Top', sc.away_team, sc.home_team)


def chk(keys, minoz):
    g = sc.groupby(keys)[['swing', 'called', 'iz', 'oz', 'osw', 'izc', 'ozc', 'izb']].sum().reset_index()
    g['tw'] = g.swing - (g.iz - g.izc / R_DAY)
    g = g[g.oz >= minoz]
    e = g.tw - g.osw
    return dict(n=len(g), corr_count=float(np.corrcoef(g.tw, g.osw)[0, 1]),
                corr_rate=float(np.corrcoef(g.tw / g.oz, g.osw / g.oz)[0, 1]),
                mean_err=float(e.mean()), rmse=float(np.sqrt((e ** 2).mean())), mean_true=float(g.osw.mean()),
                mean_oz=float(g.oz.mean()), rate_rmse=float(np.sqrt((((g.tw - g.osw) / g.oz) ** 2).mean())),
                sd_true_rate=float((g.osw / g.oz).std()))


RES['day_check'] = dict(r_inzone_called=float(R_DAY), pitches=int(len(sc)), oz=int(sc.oz.sum()), osw=int(sc.osw.sum()),
                        izb=int(sc.izb.sum()), izc=int(sc.izc.sum()), league_true=float(sc.osw.sum() / sc.oz.sum()),
                        league_twin=float((sc.swing.sum() - (sc.iz.sum() - sc.izc.sum() / R_DAY)) / sc.oz.sum()),
                        pitcher_game_oz30=chk(['game_pk', 'pitcher'], 30), pitcher_game_all=chk(['game_pk', 'pitcher'], 1),
                        team_bat_game=chk(['game_pk', 'bat_team'], 30))
save()
print('stage1', json.dumps(RES['day_check'], default=float), flush=True)

# ---------------- Stage 2: load aggregates, team mapping, twin
YS = (2023, 2024, 2025, 2026)
pg = pd.concat([pd.read_parquet(W + '/sc_agg/pg_%d.parquet' % y).assign(season=y) for y in YS], ignore_index=True)
games = pd.concat([pd.read_parquet(W + '/games_%d.parquet' % y) for y in YS], ignore_index=True)
games = games[(games.game_type == 'R')].drop_duplicates('game_pk')
box = pd.concat([pd.read_parquet(W + '/box_starters_%d.parquet' % y).assign(season=y) for y in YS], ignore_index=True)
pg = pg.merge(games[['game_pk', 'official_date', 'away_id', 'home_id', 'away_sp_id', 'home_sp_id']], on='game_pk', how='inner')
pg['date'] = pg.official_date.astype(str)
r = R_DAY
pg['osw_hat'] = pg.swing - (pg.iz_pitch - pg.iz_called / r)
pg = pg.sort_values(['pitcher', 'date', 'game_pk']).reset_index(drop=True)
team = np.full(len(pg), -1, dtype=np.int64)
av = pg.away_id.values
hv = pg.home_id.values
for pid, idx in pg.groupby('pitcher').indices.items():
    a = av[idx]
    h = hv[idx]
    n = len(idx)
    for j in range(n):
        ca = 0
        ch = 0
        for t in range(max(0, j - 6), min(n, j + 7)):
            if t == j:
                continue
            if a[j] == a[t] or a[j] == h[t]:
                ca += 1
            if h[j] == a[t] or h[j] == h[t]:
                ch += 1
        team[idx[j]] = a[j] if ca > ch else (h[j] if ch > ca else -1)
kn = np.where(pg.pitcher == pg.away_sp_id, pg.away_id, np.where(pg.pitcher == pg.home_sp_id, pg.home_id, -1))
m = (kn > 0)
fin = np.where(m, kn, team)
RES['team_map'] = dict(rows=int(len(pg)), starters_known=int(m.sum()), adj_agree_on_known=float((team[m] == kn[m]).mean()),
                       adj_unresolved_on_known=float((team[m] == -1).mean()), unresolved_share_rows=float((fin == -1).mean()),
                       unresolved_share_pitches=float(pg.pitches[fin == -1].sum() / pg.pitches.sum()))
pg['team'] = fin
pg['bat_team'] = np.where(pg.team == pg.away_id, pg.home_id, np.where(pg.team == pg.home_id, pg.away_id, -1))
COLS = ['pa', 'k', 'bb', 'swing', 'whiff', 'pitches', 'iz_pitch', 'oz_pitch', 'osw_hat', 'called', 'iz_called']
lgs = pg.groupby('season')[COLS].sum()
LG = {}
for y in YS:
    s = lgs.loc[y]
    LG[y] = dict(k=s.k / s.pa, bb=s.bb / s.pa, wh=s.whiff / s.swing, zone=s.iz_pitch / s.pitches, ch=s.osw_hat / s.oz_pitch,
                 sw=s.swing / s.pitches)
RES['league_by_season'] = dict((str(y), LG[y]) for y in YS)
sens = {}
for y in YS:
    s = lgs.loc[y]
    sens[str(y)] = dict(('r=%.3f' % rr, float((s.swing - (s.iz_pitch - s.iz_called / rr)) / s.oz_pitch)) for rr in (r - 0.04, r, r + 0.04))
RES['league_by_season_sens'] = sens
RES['oz_called_rate_by_season'] = dict((str(y), float(pg[pg.season == y].oz_called.sum() / pg[pg.season == y].oz_pitch.sum())) for y in YS)
RES['iz_called_share_by_season'] = dict((str(y), float(lgs.loc[y].iz_called / lgs.loc[y].iz_pitch)) for y in YS)


def asof(df, ent, cols, w1, w2=0.0):
    dd = df.groupby(ent + ['season', 'date'], as_index=False)[cols].sum().sort_values(ent + ['season', 'date']).reset_index(drop=True)
    cs = dd.groupby(ent + ['season'])[cols].cumsum() - dd[cols]
    tot = dd.groupby(ent + ['season'], as_index=False)[cols].sum()
    out = dd[ent + ['season', 'date']].copy()
    acc = cs[cols].values.astype(float).copy()
    for lag, w in ((1, w1), (2, w2)):
        if w == 0:
            continue
        t = tot.copy()
        t['season'] = t['season'] + lag
        mm = out[ent + ['season']].merge(t, on=ent + ['season'], how='left')[cols].fillna(0).values
        acc = acc + w * mm
    for i, c in enumerate(cols):
        out[c] = acc[:, i]
    return out


PA = asof(pg, ['pitcher'], COLS, 0.5, 0.25)
tb = pg[pg.bat_team > 0]
TA = asof(tb, ['bat_team'], COLS, 0.35)
TH = asof(tb, ['bat_team', 'p_throws'], COLS, 0.35)
st = box[box.gamesStarted == 1].merge(games[['game_pk', 'official_date', 'away_id', 'home_id']], on='game_pk', how='inner')
st['date'] = st.official_date.astype(str)
st['pitcher'] = st.pitcher_id.astype('int64')
st['opp'] = np.where(st.side == 'away', st.home_id, st.away_id)
st['home'] = (st.side == 'home').astype(int)
st = st.drop_duplicates(['game_pk', 'pitcher'])
st['n'] = 1
st['bf'] = st.battersFaced
BF = asof(st, ['pitcher'], ['bf', 'n'], 0.5, 0.25).rename(columns={'bf': 'bf_c', 'n': 'n_c'})
ph = pg.drop_duplicates(['pitcher', 'season'])[['pitcher', 'season', 'p_throws']]
Pp = PA.rename(columns=dict((c, 'p_' + c) for c in COLS))
To = TA.rename(columns=dict((c, 'o_' + c) for c in COLS)).rename(columns={'bat_team': 'opp'})
Th = TH.rename(columns=dict((c, 'h_' + c) for c in COLS)).rename(columns={'bat_team': 'opp'})
S = st.merge(Pp, on=['pitcher', 'season', 'date'], how='inner')
S = S.merge(BF, on=['pitcher', 'season', 'date'], how='left')
S = S.merge(To, on=['opp', 'season', 'date'], how='inner')
S = S.merge(ph, on=['pitcher', 'season'], how='left')
S = S.merge(Th, on=['opp', 'season', 'date', 'p_throws'], how='left')


def shr(x, n, l, m_):
    return (x + m_ * l) / (n + m_)


def lgv(col):
    return S.season.map(lambda y: LG[max(2023, y - 1)][col]).values


def dev(x, n, key, m_):
    l = lgv(key)
    p = np.clip(shr(x.values, n.values, l, m_), 0.005, 0.995)
    return lgt(p) - lgt(l)


S['f_pk'] = dev(S.p_k, S.p_pa, 'k', 150)
S['f_pbb'] = dev(S.p_bb, S.p_pa, 'bb', 200)
S['f_pwh'] = dev(S.p_whiff, S.p_swing, 'wh', 300)
S['f_pzone'] = dev(S.p_iz_pitch, S.p_pitches, 'zone', 500)
S['f_pch'] = dev(S.p_osw_hat, S.p_oz_pitch, 'ch', 400)
S['exp_bf'] = (S.bf_c.fillna(0) + 4 * 22.5) / (S.n_c.fillna(0) + 4)
S['f_ok'] = dev(S.o_k, S.o_pa, 'k', 600)
S['f_obb'] = dev(S.o_bb, S.o_pa, 'bb', 600)
S['f_owh'] = dev(S.o_whiff, S.o_swing, 'wh', 1500)
S['f_oswing'] = dev(S.o_swing, S.o_pitches, 'sw', 3000)
S['f_och'] = dev(S.o_osw_hat, S.o_oz_pitch, 'ch', 1500)
S['f_och_h'] = dev(S.h_osw_hat.fillna(0), S.h_oz_pitch.fillna(0), 'ch', 1500)
RES['feature_mean_by_season_raw'] = dict((str(y), dict(f_pch=float(S[S.season == y].f_pch.mean()), f_och=float(S[S.season == y].f_och.mean()))) for y in YS)
if CENTRE:
    for c_ in ('f_pch', 'f_och', 'f_och_h'):
        g_ = S.groupby(['season', 'date'])[c_].agg(['sum', 'size']).reset_index().sort_values(['season', 'date'])
        g_['cs'] = g_.groupby('season')['sum'].cumsum() - g_['sum']
        g_['cn'] = g_.groupby('season')['size'].cumsum() - g_['size']
        g_['mu'] = g_.cs / (g_.cn + 60.0)
        S = S.merge(g_[['season', 'date', 'mu']], on=['season', 'date'], how='left')
        S[c_] = S[c_] - S['mu']
        S = S.drop(columns='mu')
    RES['feature_mean_by_season_centred'] = dict((str(y), dict(f_pch=float(S[S.season == y].f_pch.mean()), f_och=float(S[S.season == y].f_och.mean()))) for y in YS)
S['f_x'] = S.f_pch * S.f_och
S['f_xh'] = S.f_pch * S.f_och_h
S['ch_sum'] = S.f_pch + S.f_och
S['K'] = S.strikeOuts
S['OUTS'] = S.outs
S['BB'] = S.baseOnBalls
S['H'] = S.hits
S['ER'] = S.earnedRuns
S = S.sort_values(['date', 'game_pk']).reset_index(drop=True)
S.to_parquet(OUT + '/starts_feat' + SUF + '.parquet', index=False)
RES['starts'] = dict(n=int(len(S)), by_season=dict((str(k), int(v)) for k, v in S.groupby('season').size().items()),
                     sd=dict(f_pch=float(S.f_pch.std()), f_och=float(S.f_och.std()), f_x=float(S.f_x.std()), f_pk=float(S.f_pk.std()), f_ok=float(S.f_ok.std())),
                     corr=dict(pch_pk=float(S.f_pch.corr(S.f_pk)), pch_pwh=float(S.f_pch.corr(S.f_pwh)), pch_pzone=float(S.f_pch.corr(S.f_pzone)),
                               och_ok=float(S.f_och.corr(S.f_ok)), och_oswing=float(S.f_och.corr(S.f_oswing)), och_owh=float(S.f_och.corr(S.f_owh)),
                               och_obb=float(S.f_och.corr(S.f_obb)), och_ochh=float(S.f_och.corr(S.f_och_h))))
ps = pg.groupby(['pitcher', 'season'])[COLS].sum().reset_index()
ps = ps[ps.oz_pitch >= 600]
ps['ch'] = ps.osw_hat / ps.oz_pitch
ps['kr'] = ps.k / ps.pa
b_ = ps.copy()
b_['season'] = b_.season - 1
j = ps.merge(b_, on=['pitcher', 'season'], suffixes=('', '_n'))
ts = tb.groupby(['bat_team', 'season'])[COLS].sum().reset_index()
ts['ch'] = ts.osw_hat / ts.oz_pitch
ts['kr'] = ts.k / ts.pa
b_ = ts.copy()
b_['season'] = b_.season - 1
jt = ts.merge(b_, on=['bat_team', 'season'], suffixes=('', '_n'))
RES['persistence'] = dict(pitcher_yoy_n=int(len(j)), pitcher_yoy_chase=float(j.ch.corr(j.ch_n)), pitcher_yoy_k=float(j.kr.corr(j.kr_n)),
                          pitcher_season_sd=float(ps.ch.std()), team_yoy_n=int(len(jt)), team_yoy_chase=float(jt.ch.corr(jt.ch_n)),
                          team_yoy_k=float(jt.kr.corr(jt.kr_n)), team_season_sd=float(ts.ch.std()), team_season_min=float(ts.ch.min()),
                          team_season_max=float(ts.ch.max()))
save()
print('stage2', json.dumps(dict((k, RES[k]) for k in ('team_map', 'league_by_season', 'starts', 'persistence', 'league_by_season_sens',
                                                       'oz_called_rate_by_season', 'iz_called_share_by_season')), default=float), flush=True)

# ---------------- Stage 3: walk-forward ladders
B0 = ['f_pk', 'f_pbb', 'exp_bf', 'f_ok', 'f_obb', 'home']
PD_ = ['f_pwh', 'f_pzone', 'f_owh', 'f_oswing']
C = ['f_pch', 'f_och']
I = ['f_x']
ARMS = {'B0': B0, 'B0C': B0 + C, 'B0CI': B0 + C + I, 'B1': B0 + PD_, 'B1C': B0 + PD_ + C, 'B1CI': B0 + PD_ + C + I,
        'B0CIh': B0 + ['f_pch', 'f_och_h', 'f_xh']}
MK = {'K': list(range(2, 13)), 'OUTS': [9, 12, 15, 18, 21], 'BB': [1, 2, 3, 4, 5], 'H': list(range(2, 10)), 'ER': list(range(1, 7))}
rows = []
coefs = []
for test in (2024, 2025, 2026):
    tr = S[S.season < test]
    te = S[S.season == test]
    q5 = np.quantile(tr.ch_sum, [.2, .4, .6, .8])
    pt = np.quantile(tr.f_pch, [1 / 3, 2 / 3])
    ot = np.quantile(tr.f_och, [1 / 3, 2 / 3])
    star = np.quantile(tr.f_pk, .75)
    xq = np.quantile(tr.f_x, [.1, .9])
    sc_ = dict((a, (tr[f].mean(), tr[f].std().replace(0, 1))) for a, f in ARMS.items())
    for mk, rg in MK.items():
        for rr in rg:
            ytr = (tr[mk] >= rr).astype(int).values
            yte = (te[mk] >= rr).astype(int).values
            if ytr.min() == ytr.max():
                continue
            o = {}
            for a, f in ARMS.items():
                mu, sd = sc_[a]
                mdl = LogisticRegression(C=50, max_iter=400).fit(((tr[f] - mu) / sd).values, ytr)
                o[a] = mdl.predict_proba(((te[f] - mu) / sd).values)[:, 1]
                if a in ('B0CI', 'B1CI', 'B0C'):
                    cf = dict(zip(f, mdl.coef_[0]))
                    rec = dict(test=test, market=mk, rung=rr, arm=a)
                    for k_ in ('f_pch', 'f_och', 'f_x', 'f_pk', 'f_ok', 'f_pwh', 'f_owh'):
                        if k_ in cf:
                            rec[k_] = float(cf[k_])
                    coefs.append(rec)
            fr = dict(market=mk, rung=rr, season=test, date=te.date.values, game_pk=te.game_pk.values, pitcher=te.pitcher.values, y=yte)
            fr.update(o)
            fr.update(dict(f_pch=te.f_pch.values, f_och=te.f_och.values, f_x=te.f_x.values, ch_sum=te.ch_sum.values, f_pk=te.f_pk.values,
                           q5=np.searchsorted(q5, te.ch_sum.values), pb=np.searchsorted(pt, te.f_pch.values),
                           ob=np.searchsorted(ot, te.f_och.values), star=(te.f_pk.values >= star).astype(int),
                           xb=np.searchsorted(xq, te.f_x.values)))
            rows.append(pd.DataFrame(fr))
R = pd.concat(rows, ignore_index=True)
R.to_parquet(OUT + '/wf_rows' + SUF + '.parquet', index=False)
pd.DataFrame(coefs).to_json(OUT + '/wf_coefs' + SUF + '.jsonl', orient='records', lines=True)


def cl(dv, dates):
    dv = np.asarray(dv, dtype=float)
    g = pd.DataFrame({'d': dv, 'k': dates}).groupby('k').d.agg(['sum', 'size'])
    N = len(dv)
    G = len(g)
    if N == 0:
        return float('nan'), float('nan')
    mean = dv.sum() / N
    if G < 3:
        return float(mean), float('nan')
    se = np.sqrt(G / (G - 1.0) * (((g['sum'] - mean * g['size']) ** 2).sum())) / N
    return float(mean), float(se)


def zz(m_, s_):
    return float(m_ / s_) if (s_ == s_ and s_ > 0) else None


def br(y, p):
    return (np.asarray(p, dtype=float) - np.asarray(y, dtype=float)) ** 2


def ll(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cmp(df, a, b='B0'):
    y = df.y.values
    m1, s1 = cl(br(y, df[a].values) - br(y, df[b].values), df.date.values)
    m2, s2 = cl(ll(y, df[a].values) - ll(y, df[b].values), df.date.values)
    return dict(n=int(len(df)), brier_base=float(br(y, df[b].values).mean()) if len(df) else None, d_brier=m1, se_brier=s1,
                z_brier=zz(m1, s1), d_logloss=m2, se_logloss=s2, z_ll=zz(m2, s2))


T = {}
for mk in MK:
    dd = R[R.market == mk]
    T[mk] = dict((a + '_vs_B0', cmp(dd, a)) for a in ('B0C', 'B0CI', 'B1', 'B0CIh'))
    T[mk]['B1C_vs_B1'] = cmp(dd, 'B1C', 'B1')
    T[mk]['B1CI_vs_B1'] = cmp(dd, 'B1CI', 'B1')
    for y in (2024, 2025, 2026):
        T[mk]['B0CI_vs_B0_%d' % y] = cmp(dd[dd.season == y], 'B0CI')
        T[mk]['B1CI_vs_B1_%d' % y] = cmp(dd[dd.season == y], 'B1CI', 'B1')
RES['overall'] = T


def lock(df, arm, side):
    p = df[arm].values
    y = df.y.values
    if side == 'floor':
        msk = p >= 0.90
        hit = y[msk]
        pr = p[msk]
    else:
        msk = p <= 0.10
        hit = 1 - y[msk]
        pr = 1 - p[msk]
    if msk.sum() == 0:
        return dict(n=0)
    mres, se = cl(hit - pr, df.date.values[msk])
    return dict(n=int(msk.sum()), pred=float(pr.mean()), hit=float(hit.mean()), resid=mres, se=se, brier=float(((pr - hit) ** 2).mean()))


L = {}
for mk in MK:
    dd = R[R.market == mk]
    L[mk] = {}
    for side in ('floor', 'ceiling'):
        L[mk][side] = dict((a, lock(dd, a, side)) for a in ARMS)
        base = (dd.B0 >= 0.9) if side == 'floor' else (dd.B0 <= 0.1)
        N = int(base.sum())
        if N > 0:
            ob = dict((a, cmp(dd[base], a)) for a in ('B0C', 'B0CI', 'B1', 'B1CI'))
            ob['B1CI_vs_B1'] = cmp(dd[base], 'B1CI', 'B1')
            L[mk][side]['on_B0_set'] = ob
            eq = {}
            for a in ARMS:
                conf = dd[a].values if side == 'floor' else 1 - dd[a].values
                hitv = dd.y.values if side == 'floor' else 1 - dd.y.values
                ix = np.argsort(-conf)[:N]
                eq[a] = dict(n=N, hit=float(hitv[ix].mean()), pred=float(conf[ix].mean()))
            L[mk][side]['equal_count_topN'] = eq
RES['lock'] = L


def buck(df, side, col, arm='B0'):
    out = []
    for b, g in df.groupby(col):
        y = g.y.values if side == 'floor' else 1 - g.y.values
        p = g[arm].values if side == 'floor' else 1 - g[arm].values
        mres, se = cl(y - p, g.date.values)
        out.append(dict(bin=int(b), n=int(len(g)), pred=float(p.mean()), hit=float(y.mean()), resid=mres, se=se, z=zz(mres, se)))
    return out


BK = {}
for mk in MK:
    dd = R[R.market == mk]
    BK[mk] = {}
    for side in ('floor', 'ceiling'):
        base = dd[(dd.B0 >= 0.9)] if side == 'floor' else dd[(dd.B0 <= 0.1)]
        if len(base) == 0:
            continue
        base = base.assign(cell=base.pb * 3 + base.ob, hh=((base.pb == 2) & (base.ob == 2)).astype(int), llc=((base.pb == 0) & (base.ob == 0)).astype(int))
        BK[mk][side] = dict(q5_chsum=buck(base, side, 'q5'), pitcher_tercile=buck(base, side, 'pb'), opp_tercile=buck(base, side, 'ob'),
                            cell_p3o=buck(base, side, 'cell'), x_tail=buck(base, side, 'xb'),
                            by_season_hh=dict((str(y), buck(base[base.season == y], side, 'hh')) for y in (2024, 2025, 2026)),
                            by_season_ll=dict((str(y), buck(base[base.season == y], side, 'llc')) for y in (2024, 2025, 2026)))
RES['buckets'] = BK
dd = R[(R.market == 'K')]
sf = dd[(dd.star == 1) & (dd.B0 >= 0.9)]
RES['star_floors_K'] = dict(all=dict((a, lock(dd[dd.star == 1], a, 'floor')) for a in ARMS), q5=buck(sf, 'floor', 'q5'),
                            opp_tercile=buck(sf, 'floor', 'ob'), pitcher_tercile=buck(sf, 'floor', 'pb'),
                            by_rung=dict((str(int(rr)), buck(sf[sf.rung == rr], 'floor', 'ob')) for rr in sorted(sf.rung.unique())))
rt = dd[dd.rung.isin([8, 9, 10])]
rtd = {}
for rr in (8, 9, 10):
    x = rt[rt.rung == rr]
    x = x.assign(cell=x.pb * 3 + x.ob)
    rtd[str(rr)] = dict(q5=buck(x, 'floor', 'q5'), cell=buck(x, 'floor', 'cell'), cmp_B0CI=cmp(x, 'B0CI'), cmp_B1CI_vs_B1=cmp(x, 'B1CI', 'B1'))
RES['right_tail_K'] = rtd
RES['per_rung_K'] = dict((str(rr), dict(base_rate=float(dd[dd.rung == rr].y.mean()), B0CI=cmp(dd[dd.rung == rr], 'B0CI'),
                                        B1CI_vs_B1=cmp(dd[dd.rung == rr], 'B1CI', 'B1'))) for rr in MK['K'])
save()
print('stage3 done', flush=True)


# ---------------- Stage 4: real Kalshi strikeout legs (2026)
def nm(s):
    return re.sub('[^a-z]', '', unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower())


kq = pd.read_parquet(W + '/kalshi_k_quotes.parquet')
kq = kq[kq.game_pk.notna()].copy()
kq['game_pk'] = kq.game_pk.astype('int64')
kq['nm'] = kq.title.str.split(':').str[0].map(nm)
kq['rung'] = (kq.floor_strike + 0.5).round().astype(int)
S26 = S[S.season == 2026].copy()
S26['nm'] = S26.name.map(nm)
K = kq.merge(S26[['game_pk', 'nm', 'pitcher', 'date', 'f_pch', 'f_och', 'f_x', 'ch_sum', 'f_pk', 'f_ok', 'f_pwh', 'f_och_h']], on=['game_pk', 'nm'], how='inner')
K = K[K.result.isin(['yes', 'no']) & K.yes_bid_pre.notna() & K.yes_ask_pre.notna()].copy()
K['y'] = (K.result == 'yes').astype(int)
K['mid'] = (K.yes_bid_pre + K.yes_ask_pre) / 2
K['w'] = K.yes_ask_pre - K.yes_bid_pre
RES['kalshi'] = dict(quotes=int(len(kq)), matched=int(len(K)), width_le5=int((K.w <= 0.05).sum()), quote_after_tip=int((K.quote_ts > K.tip_ts).sum()))
K = K[(K.w <= 0.05) & (K.mid > 0.005) & (K.mid < 0.995) & (K.quote_ts <= K.tip_ts)].copy()
K = K.merge(R[(R.market == 'K') & (R.season == 2026)][['game_pk', 'pitcher', 'rung', 'B0', 'B0CI', 'B1', 'B1CI']], on=['game_pk', 'pitcher', 'rung'], how='left')
P26 = S[S.season < 2026]
tq = np.quantile(P26.ch_sum, [1 / 3, 2 / 3])
pq_ = np.quantile(P26.f_pch, [1 / 3, 2 / 3])
oq_ = np.quantile(P26.f_och, [1 / 3, 2 / 3])
K['tb'] = np.searchsorted(tq, K.ch_sum.values)
K['pb'] = np.searchsorted(pq_, K.f_pch.values)
K['ob'] = np.searchsorted(oq_, K.f_och.values)
K['cell'] = K.pb * 3 + K.ob
K.to_parquet(OUT + '/kalshi_k_legs_2026' + SUF + '.parquet', index=False)


def kb(df, side, col):
    out = []
    for b, g in df.groupby(col):
        if side == 'yes':
            hit = g.y.values
            ask = g.yes_ask_pre.values
            mid = g.mid.values
        else:
            hit = 1 - g.y.values
            ask = 1 - g.yes_bid_pre.values
            mid = 1 - g.mid.values
        m1, s1 = cl(hit - mid, g.date.values)
        m2, s2 = cl(hit - ask, g.date.values)
        out.append(dict(bin=int(b), n=int(len(g)), dates=int(g.date.nunique()), ask=float(ask.mean()), mid=float(mid.mean()),
                        hit=float(hit.mean()), hit_minus_mid=m1, se=s1, z=zz(m1, s1), hit_minus_ask=m2))
    return out


fl = K[K.yes_ask_pre >= 0.90]
ce = K[(1 - K.yes_bid_pre) >= 0.90]
KK = dict(n_legs=int(len(K)), dates=int(K.date.nunique()), date_min=str(K.date.min()), date_max=str(K.date.max()),
          floors=dict(all=kb(fl.assign(a=0), 'yes', 'a'), chsum_tercile=kb(fl, 'yes', 'tb'), pitcher_tercile=kb(fl, 'yes', 'pb'),
                      opp_tercile=kb(fl, 'yes', 'ob'), cell=kb(fl, 'yes', 'cell'), by_rung=kb(fl, 'yes', 'rung')),
          ceilings=dict(all=kb(ce.assign(a=0), 'no', 'a'), chsum_tercile=kb(ce, 'no', 'tb'), pitcher_tercile=kb(ce, 'no', 'pb'),
                        opp_tercile=kb(ce, 'no', 'ob'), cell=kb(ce, 'no', 'cell'), by_rung=kb(ce, 'no', 'rung')),
          all_legs=dict(chsum_tercile=kb(K, 'yes', 'tb')))


def offlogit(y, off, X, clv):
    X = np.column_stack([np.ones(len(y)), X])
    b = np.zeros(X.shape[1])
    for _ in range(60):
        p = 1 / (1 + np.exp(-(off + X @ b)))
        Wt = p * (1 - p)
        H = X.T @ (X * Wt[:, None])
        g = X.T @ (y - p)
        stp = np.linalg.solve(H, g)
        b += stp
        if np.abs(stp).max() < 1e-9:
            break
    p = 1 / (1 + np.exp(-(off + X @ b)))
    s = (y - p)[:, None] * X
    Sg = pd.DataFrame(s).groupby(np.asarray(clv)).sum().values
    Hi = np.linalg.inv(H)
    V = Hi @ (Sg.T @ Sg) @ Hi
    return b, np.sqrt(np.diag(V))


sl = {}
for nmset, df in (('all', K), ('floors', fl), ('ceilings', ce)):
    sl[nmset] = {}
    for f in ('f_pch', 'f_och', 'f_x', 'ch_sum', 'f_och_h', 'f_pk', 'f_ok', 'f_pwh'):
        z = (df[f] - P26[f].mean()) / P26[f].std()
        try:
            b, se = offlogit(df.y.values.astype(float), lgt(df.mid.values), z.values, df.date.values)
            sl[nmset][f] = dict(n=int(len(df)), beta_per_sd=float(b[1]), se=float(se[1]), z=float(b[1] / se[1]), intercept=float(b[0]), se_int=float(se[0]))
        except Exception as e:
            sl[nmset][f] = dict(error=str(e))
KK['offset_slopes'] = sl
ds = sorted(K.date.unique())
cut = ds[len(ds) // 2]
A = K[K.date < cut]
Bt = K[K.date >= cut]
wf = {}
for f in (['f_pch', 'f_och', 'f_x'], ['ch_sum'], ['f_pch'], ['f_och']):
    mu = P26[f].mean()
    sd = P26[f].std()
    b, se = offlogit(A.y.values.astype(float), lgt(A.mid.values), ((A[f] - mu) / sd).values, A.date.values)
    padj = 1 / (1 + np.exp(-(lgt(Bt.mid.values) + b[0] + ((Bt[f] - mu) / sd).values @ b[1:])))
    for nmset, msk in (('all', np.ones(len(Bt), bool)), ('floors', (Bt.yes_ask_pre >= 0.9).values), ('ceilings', ((1 - Bt.yes_bid_pre) >= 0.9).values)):
        m_, s_ = cl(br(Bt.y.values[msk], padj[msk]) - br(Bt.y.values[msk], Bt.mid.values[msk]), Bt.date.values[msk])
        wf['+'.join(f) + '|' + nmset] = dict(n=int(msk.sum()), brier_mid=float(br(Bt.y.values[msk], Bt.mid.values[msk]).mean()), d_brier=m_, se=s_, coef=[float(x) for x in b])
KK['wf_2026_split'] = dict(cut=str(cut), res=wf)
Km = K[K.B0.notna()]
KK['model_vs_mid'] = dict(n=int(len(Km)), brier_mid=float(br(Km.y, Km.mid).mean()), brier_B0=float(br(Km.y, Km.B0).mean()),
                          brier_B0CI=float(br(Km.y, Km.B0CI).mean()), brier_B1=float(br(Km.y, Km.B1).mean()), brier_B1CI=float(br(Km.y, Km.B1CI).mean()))
RES['kalshi'].update(KK)
save()
print('stage4 done', flush=True)
