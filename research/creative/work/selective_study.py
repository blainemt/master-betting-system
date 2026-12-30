#!/usr/bin/env python3
"""Selective main-line side accuracy study (target 75%+). Research only.
Fit on pre-holdout slates (< 2026-12-28) with walk-forward selection; confirm once on holdout (Dec 28-29).
Outputs: research/creative/work/selective_*.{json,txt,csv}, frozen rules selective_rules_frozen.json
"""
import pandas as pd, numpy as np, duckdb, json, glob, os, re, unicodedata, sys
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier

W = 'research/creative/work'
LEDGER = 'research/creative/multiple_testing_ledger_gb202.csv'
rng = np.random.default_rng(7)

def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return ''
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', '', s); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return ' '.join(s.split())

# ======================= 1. pre-holdout groups NBA/NFL/NHL =======================
G = pd.read_parquet(f'{W}/lean_groups.parquet')
G['sport'] = G.league
G['market'] = G.mtype

# ======================= 2. context features: rest, travel, pace, matchup =======================
def team_games(sport):
    if sport == 'nba':
        s = pd.read_parquet(f'{W}/nba_sched.parquet')
    elif sport == 'nhl':
        s = pd.read_parquet(f'{W}/nhl_sched.parquet')
    else:
        s = pd.read_parquet(f'{W}/nfl_games.parquet').rename(columns={'gameday': 'game_date'})
    s = s[s.home_score.notna()].copy()
    s['gd'] = pd.to_datetime(s.game_date)
    hc = 'home' if 'home' in s else 'home_team'; ac = 'away' if 'away' in s else 'away_team'
    rows = []
    for _, r in s.iterrows():
        rows.append(dict(team=r[hc], gd=r.gd, pf=r.home_score, pa=r.away_score, home=1))
        rows.append(dict(team=r[ac], gd=r.gd, pf=r.away_score, pa=r.home_score, home=0))
    t = pd.DataFrame(rows).sort_values('gd')
    return t

TG = {s: team_games(s) for s in ['nba', 'nhl', 'nfl']}
ALIAS = {'NY': 'NYK', 'GS': 'GSW', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS', 'TB': 'TBL', 'NJ': 'NJD', 'LA': 'LAK', 'SJ': 'SJS'}

def team_feats(sport, team, gd):
    t = TG[sport]
    h = t[(t.team == team) & (t.gd < gd)]
    if len(h) == 0: return {}
    last = h.gd.iloc[-1]
    rest = (gd - last).days
    l10 = h.tail(10)
    return dict(rest=rest, b2b=int(rest <= 1) if sport != 'nfl' else 0, pace=float((l10.pf + l10.pa).mean()),
                off=float(l10.pf.mean()), deff=float(l10.pa.mean()), games_l7=int((h.gd >= gd - pd.Timedelta(days=7)).sum()))

# player team for props
feat_rows = []
for r in G.itertuples():
    gd = pd.Timestamp(r.gdate)
    code = r.game_code[7:]
    out = {}
    if r.is_prop:
        team = r.pteam
        if isinstance(team, str):
            team = ALIAS.get(team, team)
            f = team_feats(r.league, team, gd)
            out.update({f'p_{k}': v for k, v in f.items()})
    else:
        pass
    feat_rows.append(out)
G = pd.concat([G.reset_index(drop=True), pd.DataFrame(feat_rows)], axis=1)

# game-level rest/pace for game lines: both teams
gl_rows = []
for r in G.itertuples():
    out = {}
    if not r.is_prop:
        gd = pd.Timestamp(r.gdate)
        code = r.game_code[7:]
        t = TG[r.league]
        day = t[t.gd == gd]
        # identify teams by matching codes in game code
        teams = []
        for tm in day.team.unique():
            c = tm
            if code.startswith(c) or code.endswith(c): teams.append(tm)
        if len(teams) >= 2:
            fs = [team_feats(r.league, tm, gd) for tm in teams[:2]]
            if all(fs):
                out['g_rest_diff'] = fs[0].get('rest', np.nan) - fs[1].get('rest', np.nan)
                out['g_pace'] = np.nanmean([fs[0].get('pace', np.nan), fs[1].get('pace', np.nan)])
                out['g_b2b_any'] = max(fs[0].get('b2b', 0), fs[1].get('b2b', 0))
    gl_rows.append(out)
G = pd.concat([G.reset_index(drop=True), pd.DataFrame(gl_rows)], axis=1)

# ======================= 3. NCAAB groups =======================
N = pd.read_parquet(f'{W}/lean_groups_ncaab.parquet')
N = N[N.slate < '2026-12-28'].copy()
NC = pd.DataFrame(dict(grp=N.grp, sport='ncaab', market=N.series.str.replace('KXNCAAMB', '').str.lower(), slate=N.slate,
                       event_id=N.game_code, main_yes_mid=N.yes_mid, over_win=N.outcome.astype(float), is_prop=False,
                       model_mean=N.model_line, L_model=N.L_model, L_book=N.L_book, km=N.k))
NC['mkt_dir'] = np.sign(NC.main_yes_mid - 0.5)
NC['b_sd'] = np.nan

keep = ['grp', 'sport', 'market', 'slate', 'event_id', 'main_yes_mid', 'mkt_dir', 'over_win', 'is_prop', 'km', 'model_mean', 'b_sd',
        'L_model', 'L_base', 'L_book', 'L_book_sharpw', 'L_book_move', 'L_kalshi_move', 'L_role', 'L_role_ret',
        'bk_close_line', 'bk_close_sharp_line', 'bk_close_nv', 'p_rest', 'p_b2b', 'p_pace', 'p_off', 'p_deff', 'p_games_l7',
        'g_rest_diff', 'g_pace', 'g_b2b_any', 'team_games_since', 'min_sd', 'start_rate']
for c in keep:
    if c not in G: G[c] = np.nan
A = pd.concat([G[keep], NC], ignore_index=True)
A['out'] = np.where(A.over_win == 1, 1, -1)
A = A[(A.mkt_dir != 0) & A.over_win.notna()].copy()
A['fav_ok'] = (A.mkt_dir == A.out).astype(int)
A['fav_strength'] = (A.main_yes_mid - 0.5).abs()
# sharp vs soft disagreement
A['sharp_soft'] = A.bk_close_sharp_line - A.bk_close_line
# model vs line in SDs
A['model_sd'] = A.L_model / A.b_sd.replace(0, np.nan)
print('groups', len(A), A.groupby('sport').size().to_dict(), flush=True)

# ======================= 4. feature matrix (signed toward OVER) and confidence models =======================
SIGNED = ['L_model', 'L_base', 'L_book', 'L_book_sharpw', 'L_book_move', 'L_kalshi_move', 'L_role', 'sharp_soft', 'model_sd']
UNSIGNED = ['fav_strength', 'p_rest', 'p_b2b', 'p_pace', 'p_deff', 'p_games_l7', 'g_pace', 'g_b2b_any', 'team_games_since', 'min_sd', 'start_rate', 'bk_close_nv']
for c in SIGNED + UNSIGNED:
    if c not in A: A[c] = np.nan

def design(d):
    X = pd.DataFrame(index=d.index)
    # orient signed features toward the market favorite's side
    for c in SIGNED:
        X[c + '_fav'] = d[c] * d.mkt_dir
        X[c + '_missing'] = d[c].isna().astype(int)
    for c in UNSIGNED:
        X[c] = d[c]
    X['mkt_signed'] = d.main_yes_mid - 0.5
    X['is_prop'] = d.is_prop.astype(int)
    for m in sorted(A.market.unique()):
        X['mk_' + m] = (d.market == m).astype(int)
    return X.astype(float)

def fit_predict(train, test, kind):
    Xtr = design(train); Xte = design(test)
    ytr = train.fav_ok.values
    if kind == 'logit':
        mu = Xtr.mean(); sd = Xtr.std().replace(0, 1)
        m = LogisticRegression(C=0.3, max_iter=2000).fit(((Xtr - mu) / sd).fillna(0), ytr)
        return m.predict_proba(((Xte - mu) / sd).fillna(0))[:, 1]
    Xtr2 = Xtr.fillna(Xtr.median()).fillna(0.0); Xte2 = Xte.fillna(Xtr.median()).fillna(0.0)
    keepc = [c for c in Xtr2.columns if Xtr2[c].nunique() > 1]
    m = HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=200, min_samples_leaf=40, l2_regularization=1.0, random_state=0)
    m.fit(Xtr2[keepc], ytr)
    return m.predict_proba(Xte2[keepc])[:, 1]

def wilson(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    p = k / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)

def cluster_ci(d, col='fav_ok', cluster='event_id'):
    n = len(d)
    if n == 0: return (np.nan, np.nan, np.nan)
    p = d[col].mean()
    gs = (d[col] - p).groupby(d[cluster]).sum(); Gc = len(gs)
    se = np.sqrt((gs ** 2).sum() * Gc / (Gc - 1)) / n if Gc > 1 else np.nan
    return (p, p - 1.96 * se, p + 1.96 * se)

# walk-forward within pre-holdout, per sport
A['conf_logit'] = np.nan; A['conf_gbm'] = np.nan; A['conf_fav'] = A.fav_strength
for sp in A.sport.unique():
    d = A[A.sport == sp]
    slates = sorted(d.slate.unique())
    start = 1 if len(slates) <= 4 else max(3, len(slates) // 3)
    for j in range(start, len(slates)):
        tr = d[d.slate.isin(slates[:j])]; te = d[d.slate == slates[j]]
        if len(tr) < 80 or tr.fav_ok.nunique() < 2: continue
        for kind in ['logit', 'gbm']:
            A.loc[te.index, 'conf_' + kind] = fit_predict(tr, te, kind)
print('wf coverage', A.groupby('sport')[['conf_logit', 'conf_gbm']].apply(lambda x: x.notna().mean().round(2)).to_string(), flush=True)

# ======================= 5. accuracy vs coverage curves =======================
def curve(d, conf, covs=(1.0, 0.75, 0.5, 0.35, 0.25, 0.15, 0.10, 0.05)):
    x = d[d[conf].notna()].sort_values(conf, ascending=False)
    out = []
    for cv in covs:
        k = max(1, int(round(len(x) * cv)))
        s = x.head(k)
        p, lo, hi = cluster_ci(s)
        nsl = s.slate.nunique()
        out.append(dict(coverage=cv, n=k, per_slate=round(k / max(nsl, 1), 1), acc=p, lo=lo, hi=hi))
    return out

def acc_at(d, conf, target):
    """largest coverage (and its accuracy) where accuracy >= target, scanning coverage grid."""
    x = d[d[conf].notna()].sort_values(conf, ascending=False)
    best = None
    for cv in np.arange(0.02, 1.001, 0.02):
        k = max(1, int(round(len(x) * cv)))
        s = x.head(k)
        if s.fav_ok.mean() >= target:
            best = (cv, k, s.fav_ok.mean(), s)
    return best

lines = []
curves = {}
for sp in ['nba', 'nfl', 'nhl', 'ncaab']:
    for scope, d in [('ALL', A[A.sport == sp])] + [(m, A[(A.sport == sp) & (A.market == m)]) for m in sorted(A[A.sport == sp].market.unique())]:
        for conf in ['conf_fav', 'conf_logit', 'conf_gbm']:
            c = curve(d, conf)
            if not c or d[conf].notna().sum() < 20: continue
            curves[f'{sp}|{scope}|{conf}'] = c
            lines.append(f'{sp} {scope} {conf}: ' + ' | '.join(f"{int(r['coverage']*100)}%: acc={r['acc']:.3f} [{r['lo']:.3f},{r['hi']:.3f}] n={r['n']} ({r['per_slate']}/slate)" for r in c))

# ======================= 6. rule selection: market x threshold on confidence, chosen walk-forward =======================
# Candidate selective rules: for each sport, market, confidence source, coverage. Evaluate on walk-forward predictions.
rules = []
for sp in ['nba', 'nfl', 'nhl', 'ncaab']:
    for m in sorted(A[A.sport == sp].market.unique()):
        d = A[(A.sport == sp) & (A.market == m)]
        for conf in ['conf_fav', 'conf_logit', 'conf_gbm']:
            x = d[d[conf].notna()].sort_values(conf, ascending=False)
            if len(x) < 30: continue
            for cv in [1.0, 0.75, 0.5, 0.35, 0.25, 0.15, 0.10]:
                k = max(1, int(round(len(x) * cv)))
                s = x.head(k)
                if k < 15: continue
                p, lo, hi = cluster_ci(s)
                rules.append(dict(sport=sp, market=m, conf=conf, coverage=cv, n=k, per_slate=k / max(s.slate.nunique(), 1), acc=p, lo=lo, hi=hi,
                                  thr=float(x[conf].iloc[k - 1]), fav_acc_all=d.fav_ok.mean()))
RU = pd.DataFrame(rules)
# p-value for acc > 0.75? report CI lower bound instead
RU.to_csv(f'{W}/selective_rules_prehodout.csv', index=False)

with open(f'{W}/selective_summary_prehodout.txt', 'w') as f:
    f.write('=== accuracy vs coverage (walk-forward confidence on pre-holdout) ===\n' + '\n'.join(lines) + '\n')
    f.write('\n=== selective rules with acc >= 0.75 (pre-holdout walk-forward), sorted by n ===\n')
    f.write(RU[RU.acc >= 0.75].sort_values('n', ascending=False).round(3).to_string() + '\n')
    f.write('\n=== selective rules with lower CI >= 0.70 ===\n')
    f.write(RU[RU.lo >= 0.70].sort_values('n', ascending=False).round(3).to_string() + '\n')
A.to_parquet(f'{W}/selective_groups_prehodout.parquet')
print('prehodout done; rules', len(RU), 'rules>=75%', int((RU.acc >= 0.75).sum()), flush=True)
