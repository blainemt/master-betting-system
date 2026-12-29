"""Injury (Friday Out/Doubtful) and size features from snaps (2020+), weekly rosters and injury reports."""
import re, pickle
from collections import defaultdict
import numpy as np, pandas as pd
from .teamgames import RAW, ROOT

OL = {'T', 'G', 'C', 'OT', 'OG', 'OL', 'LT', 'RT', 'LG', 'RG'}; SK = {'WR', 'TE', 'RB', 'FB'}
DB = {'CB', 'S', 'FS', 'SS', 'DB', 'SAF'}; FR = {'DE', 'DT', 'NT', 'LB', 'OLB', 'ILB', 'MLB', 'DL', 'EDGE'}; DLW = {'DE', 'DT', 'NT', 'DL'}
def norm(n):
    n = re.sub(r'[^a-z ]', '', str(n).lower()); n = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', n)
    return ' '.join(n.split())

def load_snaps():
    out = []
    for y in range(2020, 2027):
        p = ROOT/f'data/raw/nfl_v2/snap_counts_{y}.csv'
        if p.exists():
            s = pd.read_csv(p); out.append(s[s.game_type == 'REG'])
    S = pd.concat(out); S['nm'] = S.player.map(norm); return S

def load_inj():
    out = []
    for y in range(2020, 2027):
        p = RAW/f'injuries_{y}.csv'
        if p.exists():
            i = pd.read_csv(p); out.append(i[i.game_type == 'REG'])
    I = pd.concat(out); I['nm'] = I.full_name.map(norm)
    I = I[I.report_status.isin(['Out', 'Doubtful'])]
    return {(r.season, r.week, r.team, r.nm) for r in I.itertuples()}

def load_size():
    sz = {}
    for y in range(2019, 2027):
        p = RAW/f'roster_weekly_{y}.csv'
        if not p.exists(): continue
        r = pd.read_csv(p, usecols=['season', 'team', 'full_name', 'height', 'weight', 'position'], low_memory=False)
        r['nm'] = r.full_name.map(norm)
        for x in r.dropna(subset=['height']).drop_duplicates(['season', 'nm']).itertuples():
            try: h = float(x.height)
            except ValueError:
                m = re.match(r'(\d+)-(\d+)', str(x.height)); h = int(m[1]) * 12 + int(m[2]) if m else np.nan
            sz[(x.season, x.nm)] = (h, float(x.weight) if pd.notna(x.weight) else np.nan)
    return sz

def context():
    cp = RAW/'roster_ctx.pickle'
    if cp.exists(): return pickle.loads(cp.read_bytes())
    ctx = dict(snaps=load_snaps(), inj=load_inj(), size=load_size())
    cp.write_bytes(pickle.dumps(ctx)); return ctx

def injury_size_features(g):
    ctx = context(); S = ctx['snaps']; INJ = ctx['inj']; SZ = ctx['size']
    sched = g[g.season >= 2020]
    by_team = {t: x.sort_values('game_id') for t, x in S.groupby('team')}
    kick = dict(zip(g.game_id, g.kick))
    S = S.assign(kick=S.game_id.map(kick))
    hist = {t: x.sort_values('kick') for t, x in S.groupby('team')}
    out = {}; rosters = {}
    for r in sched.itertuples():
        for t, o in ((r.home_team, r.away_team), (r.away_team, r.home_team)):
            h = hist.get(t)
            if h is None: continue
            prev = h[h.kick < r.kick]
            gids = list(dict.fromkeys(prev.game_id[::-1]))[:3]
            if len(gids) < 3: continue
            p3 = prev[prev.game_id.isin(gids)]
            agg = p3.groupby(['nm', 'position'])[['offense_pct', 'defense_pct']].sum().reset_index()
            agg[['offense_pct', 'defense_pct']] /= 3
            off_st = agg[agg.offense_pct >= .6]; def_st = agg[agg.defense_pct >= .6]
            outk = lambda nm: (r.season, r.week, t, nm) in INJ
            f = {}
            f['inj_ol'] = float(sum(outk(n) for n, pos in zip(off_st.nm, off_st.position) if pos in OL))
            f['inj_skill'] = float(sum(outk(n) for n, pos in zip(off_st.nm, off_st.position) if pos in SK))
            f['inj_db'] = float(sum(outk(n) for n, pos in zip(def_st.nm, def_st.position) if pos in DB))
            f['inj_front'] = float(sum(outk(n) for n, pos in zip(def_st.nm, def_st.position) if pos in FR))
            def wavg(rows, col, idx):
                vals = [(w, SZ.get((r.season, n), SZ.get((r.season - 1, n), (np.nan, np.nan)))[idx]) for n, w in zip(rows.nm, rows[col])]
                vals = [(w, v) for w, v in vals if pd.notna(v) and w > 0]
                return sum(w * v for w, v in vals) / sum(w for w, v in vals) if vals else np.nan
            f['_ol_wt'] = wavg(agg[agg.position.isin(OL)], 'offense_pct', 1)
            f['_dl_wt'] = wavg(agg[agg.position.isin(DLW)], 'defense_pct', 1)
            f['_wr_ht'] = wavg(agg[agg.position == 'WR'], 'offense_pct', 0)
            f['_cb_ht'] = wavg(agg[agg.position == 'CB'], 'defense_pct', 0)
            f['_lb_ht'] = wavg(agg[agg.position.isin({'LB', 'OLB', 'ILB', 'MLB'})], 'defense_pct', 0)
            cbs = agg[agg.position == 'CB'].sort_values('defense_pct', ascending=False)
            f['_cb1_out'] = float(outk(cbs.nm.iloc[0])) if len(cbs) else np.nan
            out[(r.game_id, t)] = f
    for (gid, t), f in list(out.items()):
        row = g[g.game_id == gid].iloc[0]; o = row.away_team if row.home_team == t else row.home_team
        of = out.get((gid, o))
        if of:
            f['ol_weight_edge'] = f['_ol_wt'] - of['_dl_wt']
            f['wr_height_edge'] = f['_wr_ht'] - of['_cb_ht']
            f['opp_cb_ht'] = of['_cb_ht']; f['opp_lb_ht'] = of['_lb_ht']; f['opp_cb1_out'] = of['_cb1_out']
    return out
