"""Supplement to item 1b: Kalshi NHL player-points legs we actually logged (data/real_kalshi_combos.jsonl, read-only),
deduped by ticker; outcome from box scores; role features as-of. Shows model_p vs ask vs hit for the Cagnoni-type leg."""
import json, numpy as np, pandas as pd
from p2_role_nhl import asof, g
D = '/workspace/master-betting/research/matchup_features'
rows = {}
for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
    try: d = json.loads(l)
    except Exception: continue
    for L in d.get('legs') or []:
        if not isinstance(L, dict) or L.get('market') != 'KXNHLPTS' or L.get('model_p') is None: continue
        t = L.get('ticker')
        if t and t not in rows: rows[t] = dict(ticker=t, player=L.get('leg'), side=L.get('side'), line=L.get('line'), ask=L.get('ask'), model_p=L.get('model_p'),
                                             tip=L.get('tip'), slate=d.get('slate_date'))
k = pd.DataFrame(rows.values())
k['date'] = pd.to_datetime(k.ticker.str.split('-').str[1].str[:7], format='%y%b%d').dt.strftime('%Y-%m-%d')  # ticker date (ET)
k['need'] = k.line.str.replace('+', '', regex=False).astype(float)
pts = g[['name', 'date', 'pts']].rename(columns={'name': 'player'})
k = k.merge(pts, on=['player', 'date'], how='left')
k = k[k.pts.notna()].copy()
k['yes'] = (k.pts >= k.need).astype(int); k['hit'] = np.where(k.side == 'no', 1 - k.yes, k.yes)
F = pd.DataFrame([r for r in (asof(a, b) for a, b in k[['player', 'date']].drop_duplicates().itertuples(index=False)) if r]).rename(columns={'pt_date': 'date'})
k = k.merge(F, on=['player', 'date'], how='left')
out = dict(n=int(len(k)), by_side={})
for s, h in k.groupby('side'):
    out['by_side'][s] = dict(n=int(len(h)), hit=round(h.hit.mean(), 4), model_p=round(h.model_p.mean(), 4), ask=round(h.ask.mean(), 4))
no = k[k.side == 'no']
for nm, m in {'toi_z>0.25 (role up)': no.toi_z > .25, 'toi_z<=0.25': no.toi_z <= .25, 'pp_z>0': no.pp_z > 0, 'pp_z<=0': no.pp_z <= 0}.items():
    h = no[m]; out[nm] = dict(n=int(len(h)), hit=round(h.hit.mean(), 4) if len(h) else None, model_p=round(h.model_p.mean(), 4) if len(h) else None, ask=round(h.ask.mean(), 4) if len(h) else None)
json.dump(out, open(f'{D}/phase2_kalshi_nhl_points.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
