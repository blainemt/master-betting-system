"""Item 3 add-on: NHL points-under calibration term on the logged Kalshi KXNHLPTS legs (data/real_kalshi_combos.jsonl,
unique tickers, outcome from box scores) and the Cagnoni Dec 8 leg. Each leg date d: B1 and term fit on Dabble NHL rows with
game date < d (no look-ahead). Kalshi N+ NO = points under N-0.5; YES = over."""
import json, numpy as np, pandas as pd
from p2_core import prep, predict, brier, ll, boot
from p3_terms import TERMS, apply
from p3_data import nhl_all
D = '/workspace/master-betting/research/matchup_features'
g = pd.read_pickle(f'{D}/scratch_nhl_games.pkl')
rows = {}
for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
    try: d = json.loads(l)
    except Exception: continue
    for L in d.get('legs') or []:
        if isinstance(L, dict) and L.get('market') == 'KXNHLPTS' and L.get('model_p') is not None and L.get('ticker') not in rows:
            rows[L['ticker']] = dict(ticker=L['ticker'], player=L.get('leg'), side=L.get('side'), line=L.get('line'), ask=L.get('ask'), model_p=float(L['model_p']))
k = pd.DataFrame(rows.values())
k['date'] = pd.to_datetime(k.ticker.str.split('-').str[1].str[:7], format='%y%b%d').dt.strftime('%Y-%m-%d')
k['need'] = k.line.str.replace('+', '', regex=False).astype(float)  # NO on N+ == points under N-0.5
k = k.merge(g[['name', 'date', 'pts']].rename(columns={'name': 'player'}), on=['player', 'date'], how='left')
k['selection'] = np.where(k.side == 'no', 'under', 'over'); k['market'] = 'PROP:player_points'
k['model_prob'] = np.where(k.side == 'no', k.model_p, k.model_p)  # model_p is for the side taken
k['pt_date'] = k.date
x = nhl_all(); cols = list(TERMS['nhl_points_under_cal'](x).columns)
for c in cols: x[c] = TERMS['nhl_points_under_cal'](x)[c].values
kk = prep(k.assign(y=0))
for c in cols: kk[c] = TERMS['nhl_points_under_cal'](kk)[c].values
kk['p_b1'] = np.nan; kk['p_term'] = np.nan
for dt in sorted(kk.date.unique()):
    tr = x[x.pt_date < dt]; m = kk.date == dt
    if len(tr) < 500: continue
    kk.loc[m, 'p_b1'] = predict(tr, kk[m], [])[0]; kk.loc[m, 'p_term'] = predict(tr, kk[m], cols)[0]
s = kk[kk.pts.notna() & kk.p_b1.notna()].copy()
s['y'] = np.where(s.side == 'no', (s.pts < s.need).astype(int), (s.pts >= s.need).astype(int))
out = {'note': 'model_p, ask and probabilities are for the side taken; all N+ lines; settled = box score on disk'}
for side, h in list(s.groupby('side')) + [('all', s)]:
    yy = h.y.values.astype(float); ev = h.ticker.str.split('-').str[1].values
    out[side] = dict(n=int(len(h)), hit=round(float(yy.mean()), 4), model_p=round(float(h.model_p.mean()), 4), ask=round(float(h.ask.mean()), 4),
                     b1_p=round(float(h.p_b1.mean()), 4), term_p=round(float(h.p_term.mean()), 4),
                     brier=dict(raw=round(brier(h.model_p.values, yy), 5), ask=round(brier(h.ask.values, yy), 5), b1=round(brier(h.p_b1.values, yy), 5), term=round(brier(h.p_term.values, yy), 5)),
                     ll=dict(raw=round(ll(h.model_p.values, yy), 5), ask=round(ll(h.ask.values, yy), 5), b1=round(ll(h.p_b1.values, yy), 5), term=round(ll(h.p_term.values, yy), 5)),
                     term_vs_b1=boot(h.p_b1.values, h.p_term.values, yy, ev) if len(h) >= 30 else None)
# Cagnoni Dec 8 with frozen params
fz = json.load(open(f'{D}/phase3_frozen_terms.json'))['nhl_points_under_cal']
c = prep(pd.DataFrame([dict(model_prob=0.7548003514874122, selection='under', market='PROP:player_points', y=0, pt_date='2026-12-08')]))
out['cagnoni_2026-12-08'] = dict(model_p=0.7548, kalshi_no_ask=0.57,
                                 b1_frozen=round(float(1 / (1 + np.exp(-(fz['b1_params']['icpt'] + fz['b1_params']['logit_model'] * c.lp.values[0])))), 4),
                                 term_frozen=round(float(apply(fz['params'], c, 'nhl_points_under_cal')[0]), 4))
json.dump(out, open(f'{D}/phase3_kalshi_pts_term.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
