"""IDEA-2026-12-08-276: is the shipped teammate-out feature (models/v2/nba/v3_features.py missing_minutes/usage) earning its
keep on live NBA rows? Flag = a rotation teammate (as-of season avg >= 20 min over >= 3 prior games) listed 'Out' in the
latest ESPN injury snapshot (data/raw/nba_v2/injuries) whose timestamp is before the row's forecast time.
Injury snapshots start 2026-11-25 -> under 14 days of rows: labelled TOO SHORT."""
import json, glob, os, numpy as np, pandas as pd
from p2_core import prep, predict, run, table
from p2_b2b import wf_b1, bias
D = '/workspace/master-betting/research/matchup_features'
snaps = []
for f in sorted(glob.glob('/workspace/master-betting/data/raw/nba_v2/injuries/*.json')):
    try: d = json.load(open(f))
    except Exception: continue
    ts = pd.Timestamp(d['timestamp']); outs = set()
    for t in d.get('injuries', []):
        for i in t.get('injuries', []):
            if str(i.get('status', '')).lower() == 'out': outs.add(i['athlete']['displayName'])
    snaps.append((ts, outs))
snaps.sort(key=lambda z: z[0]); stimes = pd.Series([s[0] for s in snaps])
pg = pd.read_pickle(f'{D}/scratch_player_games.pkl')
x = prep(pd.read_pickle(f'{D}/scratch_calib_nba_dabble.pkl')); x['event_id'] = x.event_id.astype(str)
x['shown'] = pd.to_datetime(x.shown_at, utc=True, format='ISO8601')
x = x[x.shown >= stimes.iloc[0]].copy()
# player's team as-of and rotation (>=20 mpg) teammates as-of
rows = []
G = pg.groupby('team')
for (nm, dt), h in x.groupby(['player', 'pt_date']):
    me = pg[(pg.name == nm) & (pg.date < dt)]
    if me.empty: continue
    tm = me.sort_values('date').team.iloc[-1]
    tg = G.get_group(tm); tg = tg[tg.date < dt]
    s = tg.groupby('name')['min'].agg(['mean', 'count']); rot = set(s[(s['mean'] >= 20) & (s['count'] >= 3)].index) - {nm}
    shown = h.shown.min(); k = stimes[stimes < shown]
    if k.empty: continue
    outs = snaps[k.index[-1]][1]; lost = rot & outs
    rows.append((nm, dt, tm, len(lost), float(s.loc[list(lost), 'mean'].sum()) if lost else 0.0))
F = pd.DataFrame(rows, columns=['player', 'pt_date', 'team', 'n_rot_out', 'min_out'])
x = x.merge(F, on=['player', 'pt_date'], how='inner')
x['tm_out'] = (x.n_rot_out > 0).astype(int)
x['p_wf'] = wf_b1(x)
res = dict(label='TOO SHORT (<14 days: injury snapshots begin 2026-11-25)', rows=int(len(x)), days=int(x.pt_date.nunique()),
           date_range=[x.pt_date.min(), x.pt_date.max()], rows_teammate_out=int(x.tm_out.sum()))
for nm, m in (('teammate_out', x.tm_out == 1), ('no_teammate_out', x.tm_out == 0)):
    for side in ('over', 'under'):
        h = x[m & (x.selection == side)]; hw = h[h.p_wf.notna()]
        res[f'{nm}|{side}'] = dict(raw=bias(h.y.values.astype(float), h.p0.values, h.event_id.values),
                                   b1_wf=bias(hw.y.values.astype(float), hw.p_wf.values, hw.event_id.values) if len(hw) >= 15 else None)
x['x_out'] = x.sgn * x.tm_out; x['x_outmin'] = x.sgn * x.min_out.clip(0, 80) / 30
days = sorted(x.pt_date.unique()); P = {k: [] for k in ('B1', 'F_out', 'F_outmin')}; Y = []; Gs = []
from p2_core import boot, brier, ll
for i, dd in enumerate(days):
    if i < 4: continue
    tr = x[x.pt_date < dd]; te = x[x.pt_date == dd]
    P['B1'].append(predict(tr, te, [])[0]); P['F_out'].append(predict(tr, te, ['x_out'])[0]); P['F_outmin'].append(predict(tr, te, ['x_outmin'])[0])
    Y.append(te.y.values.astype(float)); Gs.append(te.event_id.values)
y = np.concatenate(Y); g = np.concatenate(Gs); P = {k: np.concatenate(v) for k, v in P.items()}
res['walk_forward'] = dict(n=int(len(y)), games=int(len(np.unique(g))), test_days=f'{days[4]}..{days[-1]}',
                           B1=dict(brier=round(brier(P['B1'], y), 5), ll=round(ll(P['B1'], y), 5)),
                           F_out=dict(brier=round(brier(P['F_out'], y), 5), ll=round(ll(P['F_out'], y), 5), vs_B1=boot(P['B1'], P['F_out'], y, g)),
                           F_outmin=dict(brier=round(brier(P['F_outmin'], y), 5), ll=round(ll(P['F_outmin'], y), 5), vs_B1=boot(P['B1'], P['F_outmin'], y, g)))
json.dump(res, open(f'{D}/phase2_idea276_teammate_out.json', 'w'), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
