#!/usr/bin/env python3
"""Larger settled samples: model points-NO band rows + Dabble NHL props + Kalshi fav +1.5 spreads; PBP mode attribution."""
import json, sys, collections
sys.path.insert(0, '/workspace/master-betting/research/nhl_specialist')
from cos065_pbp_autopsy import *
import pandas as pd, numpy as np

gf = pd.read_pickle(R + '/nhl/goalie_features_cache/team_goalie_flags.pkl')
gfi = {(int(r.gameId), r.team): r for r in gf.itertuples()}
pg = pd.read_pickle(R + '/nhl/goalie_features_cache/nhl_games.pkl')
pg = pg[pg.gameId.astype(str).str.startswith('2026')].copy()
pg['date'] = pg['date'].astype(str).str[:10]
role = {(int(r.gameId), int(r.playerId)): r for r in pg.itertuples()}

def events_full(G, pid):
    ev = []
    for gl in G['goals']:
        if gl['scorer'] == pid: rr = 'G'
        elif gl['a1'] == pid: rr = 'A1'
        elif gl['a2'] == pid: rr = 'A2'
        else: continue
        ev.append(dict(role=rr, st=strength(gl, gl['team'] == G['home']), ptype=gl['ptype']))
    return ev

def prop_mode(ev, fam, k):
    sel = [e for e in ev if fam=='PTS' or (fam=='GOAL' and e['role']=='G') or (fam=='AST' and e['role'] in ('A1','A2'))]
    n = len(sel)
    if n < k: return None, sel
    dec = sel[k-1]
    if dec['ptype'] == 'OT': m = 'M4_OT'
    elif dec['st'].startswith('eng'): m = 'M3_EN'
    elif dec['st'] == 'pp': m = 'M2_PP'
    else: m = 'M1_discrete'
    return m, sel

out = {}
# ---------- A. model points NO band rows ----------
b = pd.read_csv(R + '/nhl/oos_ptsno_sog_stale_2026-12-23/points_no_band_rows.csv')
b['k'] = (b.line + 0.5).astype(int)
recs = []
for r in b.itertuples():
    gid = int(r.gameId); pid = int(r.playerId)
    G = load(gid)
    ev = events_full(G, pid)
    bust = r.pts > r.line
    m, sel = prop_mode(ev, 'PTS', r.k) if bust else (None, None)
    pr = role.get((gid, pid))
    team = r.team
    gc = gfi.get((gid, team))
    tot = (G['final'][0] or 0) + (G['final'][1] or 0)
    recs.append(dict(date=r.date, gid=gid, pid=pid, team=team, line=r.line, p=r.p_under, pcal=r.p_cal, pts=r.pts, bust=bust, mode=m,
        sec = (sel is not None and any(e['role']=='A2' for e in sel)),
        any_pp = (sel is not None and any(e['st']=='pp' for e in sel)),
        any_en = (sel is not None and any(e['st'].startswith('eng') for e in sel)),
        any_ot = (sel is not None and any(e['ptype']=='OT' for e in sel)),
        opp_backup = bool(gc.opp_backup) if gc is not None else None,
        team_goals = None, total=tot, stale=r.stale,
        pp_prior=None))
A = pd.DataFrame(recs)
# prior PP TOI (lagged): mean pp minutes over player's prior games, and prior team PP rank
pg = pg.sort_values(['playerId','date'])
pg['pp_prior5'] = pg.groupby('playerId')['pp'].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
pg['toi_prior5'] = pg.groupby('playerId')['toi'].transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
pg['pts_prior10'] = pg.groupby('playerId')['pts'].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
# team game total goals prior
tg = pg.groupby(['gameId','team']).agg(date=('date','first')).reset_index()
pri = {(int(r.gameId), int(r.playerId)): r for r in pg.itertuples()}
A['pp_prior5'] = [getattr(pri.get((g_, p_)), 'pp_prior5', np.nan) for g_, p_ in zip(A.gid, A.pid)]
A['pts_prior10'] = [getattr(pri.get((g_, p_)), 'pts_prior10', np.nan) for g_, p_ in zip(A.gid, A.pid)]
A['pp_game'] = [getattr(pri.get((g_, p_)), 'pp', np.nan) for g_, p_ in zip(A.gid, A.pid)]
A.to_pickle(HERE + '/_ptsno_modes.pkl')

def summ(df, label):
    res = {}
    for lo, hi, band in [(0.8, 0.9, '0.80-0.899'), (0.9, 1.01, '>=0.90'), (0.8, 1.01, '>=0.80')]:
        s = df[(df.p >= lo) & (df.p < hi)]
        bu = s[s.bust]
        d = dict(n=len(s), busts=int(s.bust.sum()), bust_rate=round(float(s.bust.mean()),4) if len(s) else None, mean_p=round(float(s.p.mean()),4) if len(s) else None)
        if len(bu):
            d['modes'] = {k: int(v) for k, v in bu['mode'].value_counts().items()}
            d['mode_share'] = {k: round(float(v)/len(bu),4) for k, v in bu['mode'].value_counts().items()}
            d['involved'] = {k: round(float(bu[k].mean()),4) for k in ('sec','any_pp','any_en','any_ot')}
            d['opp_backup_share_bust'] = round(float(bu.opp_backup.fillna(False).mean()),4)
            d['opp_backup_share_all'] = round(float(s.opp_backup.fillna(False).mean()),4)
            d['total_ge8_share_bust'] = round(float((bu.total>=8).mean()),4)
            d['total_ge8_share_all'] = round(float((s.total>=8).mean()),4)
        res[band] = d
    out[label] = res
summ(A, 'ptsNO_all')
for ln in (0.5, 1.5, 2.5): summ(A[A.line==ln], f'ptsNO_line{ln}')

# feature splits on >=0.80 rows
def split(df, col, bins, labels):
    x = df.copy(); x['bin'] = pd.cut(x[col], bins=bins, labels=labels)
    t = x.groupby('bin', observed=True).agg(n=('bust','size'), bust=('bust','mean'), p=('p','mean'))
    return {str(k): dict(n=int(v.n), bust=round(float(v.bust),4), mean_p=round(float(v.p),4)) for k, v in t.iterrows()}
out['ptsNO_splits'] = dict(
    opp_backup={str(k): dict(n=int(v.n), bust=round(float(v.bust),4), mean_p=round(float(v.p),4)) for k, v in A.groupby(A.opp_backup.fillna(False)).agg(n=('bust','size'), bust=('bust','mean'), p=('p','mean')).iterrows()},
    pp_prior5=split(A, 'pp_prior5', [-0.01, 0.5, 1.5, 2.5, 3.5, 20], ['0-0.5','0.5-1.5','1.5-2.5','2.5-3.5','>3.5']),
    pts_prior10=split(A, 'pts_prior10', [-0.01, 0.3, 0.5, 0.7, 0.9, 5], ['<0.3','0.3-0.5','0.5-0.7','0.7-0.9','>0.9']),
)
# realized PP jump (diagnostic only, not pregame): pp_game - pp_prior5 among busts
bb = A[A.bust]
out['ptsNO_pp_jump_diag'] = dict(bust_pp_jump_ge1=round(float(((bb.pp_game - bb.pp_prior5) >= 1.0).mean()),4),
                                 hit_pp_jump_ge1=round(float(((A[~A.bust].pp_game - A[~A.bust].pp_prior5) >= 1.0).mean()),4))

# ---------- B. Dabble ----------
d = pd.read_pickle(R + '/matchup_features/scratch_calib_nhl_dabble.pkl')
d['mk'] = d.market.str.replace('PROP:player_','')
dab = {}
for pk in ('venue_implied','cal_p'):
    for sel in ('under','over'):
        for lo, hi, band in [(0.8,0.9,'0.80-0.899'),(0.9,1.01,'>=0.90'),(0.8,1.01,'>=0.80')]:
            s = d[(d[pk]>=lo)&(d[pk]<hi)&(d.selection==sel)]
            if len(s)==0: continue
            dab[f'{pk}|{sel}|{band}'] = dict(n=len(s), busts=int((s.result=='loss').sum()), bust_rate=round(float((s.result=='loss').mean()),4), mean_p=round(float(s[pk].mean()),4),
                by_market={m: [len(h), int((h.result=='loss').sum())] for m, h in s.groupby('mk')})
dab['rows_total'] = len(d); dab['dates'] = [str(d.pt_date.min()), str(d.pt_date.max())]
out['dabble'] = dab
json.dump(out, open(HERE + '/_large_sample.json','w'), indent=1, default=str)
print(json.dumps({k: out[k] for k in out if k.startswith('ptsNO_all') or k in ('ptsNO_splits','ptsNO_pp_jump_diag')}, indent=0)[:4000])
for k in ('ptsNO_line0.5','ptsNO_line1.5','ptsNO_line2.5'): print(k, json.dumps(out[k]))
print(json.dumps(dab, indent=0)[:3000])
