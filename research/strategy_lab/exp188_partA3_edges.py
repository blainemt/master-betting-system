"""Exp 188 Part A3: measured per-leg edges over ask (U1 Kalshi S-2h asks; U2 model-covered paper legs with model_p >= .80). Spec exp188_SPEC_exploratory.md (hash-locked first). Read-only."""
import sys, json, numpy as np, pandas as pd
SD = '/workspace/master-betting/research/strategy_lab'; SEED = 243; B = 2000
OUT = dict(spec_sha256=open(f'{SD}/exp188_SHA256_spec.txt').read().split()[0])
def boot(df, col):
    g = df.groupby('gm'); S = g[col].sum().values; N = g[col].size().values; rng = np.random.default_rng(SEED); n = len(S)
    if n < 2: return None
    o = np.empty(B)
    for i in range(B):
        k = rng.integers(n, size=n); o[i] = S[k].sum() / N[k].sum()
    return [round(float(np.percentile(o, 2.5)), 3), round(float(np.percentile(o, 97.5)), 3)]
def stats(df):
    if len(df) == 0: return dict(n=0)
    df = df.assign(gross=(df.y - df.a) * 100)
    return dict(n=int(len(df)), n_games=int(df.gm.nunique()), n_days=int(df.day.nunique()), date_min=df.day.min(), date_max=df.day.max(), mean_ask=round(float(df.a.mean()), 4), hit=round(float(df.y.mean()), 4),
                gross_pp=round(float(df.gross.mean()), 3), gross_CI95=boot(df, 'gross'), r_after_fee_pp=round(float(df.r.mean()), 3), r_CI95=boot(df, 'r'), flag='TOO SHORT (n_days<14)' if df.day.nunique() < 14 else 'ok')
BANDS = [('.60-.80', .60, .80), ('.80-.90', .80, .90), ('.90-.99', .90, .9901)]
D = pd.read_pickle('/workspace/exp188_work/u1_D.pkl'); D = D[(D.blk == 'props')]
FAM = {'reb': ['reb'], 'ast': ['ast'], '3pm': ['3pm'], 'pts': ['pts'], 'nhl_all': ['nhl_goal', 'nhl_pts', 'nhl_ast', 'nhl_save']}
U1 = {}
for fk, fs in FAM.items():
    for side in ('yes', 'no'):
        for lab, lo, hi in BANDS:
            x = D[D.fam.isin(fs) & (D.side == side) & (D.a >= lo) & (D.a < hi)]
            U1[f'{fk}|{side}|{lab}'] = stats(x)
OUT['U1_over_ask'] = U1
K = pd.read_parquet('/workspace/master-betting/research/mass_search/data/k_legs.parquet'); K = K[K.league.isin(['nba', 'nhl'])]
K = K.rename(columns={'ask': 'a', 'game': 'gm'}); K['y'] = K.y.astype(float); K['r'] = (K.y - K.a - 0.07 * K.a * (1 - K.a)) * 100
fm = {'player_points': 'pts', 'player_rebounds': 'reb', 'player_assists': 'ast', 'player_threes': '3pm'}
K = K[K.family.isin(fm) & (K.model_p >= 0.80) & (K.model_p_raw < 0.999)]; K['fam'] = K.family.map(fm)
U2 = {}
for fk in ('reb', 'ast', '3pm', 'pts'):
    for side in ('yes', 'no'):
        for lab, lo, hi in BANDS[1:]:
            x = K[(K.fam == fk) & (K.side == side) & (K.a >= lo) & (K.a < hi) & (K.league == 'nba')]
            s = stats(x)
            if len(x): s['mean_model_p'] = round(float(x.model_p.mean()), 4); s['hit_minus_model_p_pp'] = round(float((x.y - x.model_p).mean() * 100), 3)
            U2[f'{fk}|{side}|{lab}'] = s
OUT['U2_model_p_ge_80_over_ask'] = U2
OUT['U2_window'] = [K.day.min(), K.day.max(), int(K.day.nunique())]
json.dump(OUT, open(f'{SD}/exp188_partA3_edges_results.json', 'w'), indent=1, default=str)
for k, v in list(U1.items()) + list(U2.items()):
    if v.get('n', 0) >= 100: print(k, v['n'], v['n_games'], v['hit'], v['mean_ask'], v['gross_pp'], v['gross_CI95'], v['r_after_fee_pp'], v['r_CI95'])
