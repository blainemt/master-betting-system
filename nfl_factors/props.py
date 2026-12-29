"""Prop panel (R2 modal contracts, NFL) joined to factor features. Reads the R2 cache read-only."""
import glob, os, pickle
from collections import defaultdict
import numpy as np, pandas as pd
from .teamgames import RAW, ROOT, pbp_paths
from .games import build as build_games, LAM

def r2_rows():
    fs = sorted(glob.glob(str(ROOT/'research/edge_lab/cache/r2-sport-nfl-*.pickle')), key=os.path.getmtime)
    rows, cov, ctx = pickle.loads(open(fs[-1], 'rb').read())
    return [r for r in rows if r.get('graded', True) and r.get('actual') is not None], fs[-1]

def weekly():
    W = pd.concat([pd.read_csv(ROOT/f'data/raw/nfl_week_{y}.csv', low_memory=False) for y in range(2020, 2027)])
    W = W[W.season_type == 'REG']
    W['team_carries'] = W.groupby(['game_id', 'team']).carries.transform('sum')
    W['carry_share'] = W.carries / W.team_carries.replace(0, np.nan)
    return W

def ftn_blitz():
    """Per (game_id, defteam) blitz share from FTN free charting joined to PBP dropbacks."""
    out = []
    srcs = {}
    import json
    for j in (ROOT/'data/raw/nfl_v2/sources').glob('*.json'):
        d = json.loads(j.read_text()); u = d.get('url', '')
        if 'ftn_charting_' in u: srcs[int(u[-8:-4])] = ROOT/d['body'] if not os.path.isabs(d['body']) else d['body']
    paths = pbp_paths()
    for y, fp in sorted(srcs.items()):
        if y not in paths: continue
        F = pd.read_csv(fp, usecols=['nflverse_game_id', 'nflverse_play_id', 'n_blitzers'])
        P = pd.read_csv(paths[y], usecols=['game_id', 'play_id', 'defteam', 'qb_dropback', 'season_type'], low_memory=False)
        P = P[(P.season_type == 'REG') & (P.qb_dropback == 1)]
        M = P.merge(F, left_on=['game_id', 'play_id'], right_on=['nflverse_game_id', 'nflverse_play_id'])
        M['bl'] = (M.n_blitzers > 0).astype(float)
        out.append(M.groupby(['game_id', 'defteam']).bl.agg(['sum', 'count']).reset_index())
    return pd.concat(out)

def manzone_prior():
    """Per season s: opp man rate (season s) and player yards/target man-minus-zone (season s); used for s+1."""
    man = {}; split = {}
    paths = pbp_paths()
    for y in range(2020, 2025):
        p = RAW/f'participation_{y}.csv'
        if not p.exists() or y not in paths: continue
        A = pd.read_csv(p, usecols=['nflverse_game_id', 'play_id', 'defense_man_zone_type'])
        P = pd.read_csv(paths[y], usecols=['game_id', 'play_id', 'defteam', 'pass_attempt', 'receiver_player_id', 'yards_gained', 'season_type', 'sack'], low_memory=False)
        P = P[(P.season_type == 'REG') & (P.pass_attempt == 1) & (P.sack != 1)]
        M = P.merge(A, left_on=['game_id', 'play_id'], right_on=['nflverse_game_id', 'play_id'])
        M = M[M.defense_man_zone_type.isin(['MAN_COVERAGE', 'ZONE_COVERAGE'])]
        if not len(M): continue
        M['man'] = (M.defense_man_zone_type == 'MAN_COVERAGE').astype(float)
        for t, x in M.groupby('defteam'): man[y, t] = x.man.mean()
        T = M[M.receiver_player_id.notna()]
        for pid, x in T.groupby('receiver_player_id'):
            a = x[x.man == 1].yards_gained; b = x[x.man == 0].yards_gained
            if len(a) and len(b):
                split[y, pid] = (a.sum() / (len(a) + 10) * (len(a) + 10) / max(len(a), 1) - b.mean()) * (len(a) / (len(a) + 10))
    return man, split

def ewma_by_team(df, team_col, num, den, sched):
    """Lagged EWMA per team over that team's games (seeded like games.ewma_states)."""
    ko = dict(zip(sched.game_id, sched.kick)); sea = dict(zip(sched.game_id, sched.season))
    df = df.assign(kick=df.game_id.map(ko), season=df.game_id.map(sea)).dropna(subset=['kick']).sort_values('kick')
    lg = df.groupby('season').apply(lambda x: (x[num].sum() / x[den].sum(), x[den].mean())).to_dict()
    st = {}; cur = {}; out = {}
    games_by_team = defaultdict(list)
    for r in sched.itertuples():
        games_by_team[r.home_team].append((r.kick, r.game_id, r.season)); games_by_team[r.away_team].append((r.kick, r.game_id, r.season))
    obs = {(r.game_id, getattr(r, team_col)): (getattr(r, num), getattr(r, den)) for r in df.itertuples()}
    for t, gl in games_by_team.items():
        for kick, gid, s in sorted(gl):
            if cur.get(t) != s:
                if t in st and st[t][1] > 0 and (s - 1) in lg:
                    v = st[t][0] / st[t][1]; L0, dbar = lg[s - 1]; D = 4 * dbar; st[t] = [(0.5 * v + 0.5 * L0) * D, D]
                else:
                    st[t] = [0.0, 0.0]
                cur[t] = s
            out[(gid, t)] = st[t][0] / st[t][1] if st[t][1] > 0 else np.nan
            if (gid, t) in obs:
                n, d = obs[(gid, t)]; st[t][0] = LAM * st[t][0] + n; st[t][1] = LAM * st[t][1] + d
    return out

def build(force=False):
    cp = RAW/'props_table.pickle'
    if cp.exists() and not force: return pickle.loads(cp.read_bytes())
    rows, src = r2_rows(); G = build_games(); Gi = G.set_index('game_id')
    W = weekly(); from .games import schedule
    sched = schedule()
    ko = dict(zip(sched.game_id, sched.kick))
    W['kick'] = W.game_id.map(ko)
    W = W.dropna(subset=['kick']).sort_values('kick')
    byp = {pid: x for pid, x in W.groupby('player_id')}
    byteam = {t: x for t, x in W.groupby('team')}
    from .roster import context, norm
    ctx = context(); INJ = ctx['inj']; SZ = ctx['size']
    bl = ftn_blitz(); blitz = ewma_by_team(bl, 'defteam', 'sum', 'count', sched)
    man, split = manzone_prior()
    names = {}
    for y in range(2019, 2027):
        p = RAW/f'roster_weekly_{y}.csv'
        if p.exists():
            r = pd.read_csv(p, usecols=['season', 'gsis_id', 'full_name', 'height', 'position'], low_memory=False)
            for x in r.dropna(subset=['gsis_id']).drop_duplicates(['season', 'gsis_id']).itertuples():
                names[x.season, x.gsis_id] = (norm(x.full_name), float(x.height) if str(x.height).replace('.', '').isdigit() else np.nan, x.position)
    dome_home = {}
    for (s, t), x in sched[sched.location == 'Home'].groupby(['season', 'home_team']):
        dome_home[s, t] = float(x.roof.isin(['dome', 'closed']).mean() > 0.5)
    out = []
    for r in rows:
        gid, team = r['gid'], r.get('team')
        if gid not in Gi.index or team is None: continue
        g = Gi.loc[gid]; side = 'h' if g.home == team else 'a' if g.away == team else None
        if side is None: continue
        o = 'a' if side == 'h' else 'h'; opp = g.away if side == 'h' else g.home
        kick = g.kick; season = g.season
        f = {}
        ph = byp.get(r['pid']); ph = ph[ph.kick < kick] if ph is not None else None
        pos = ph.position.iloc[-1] if ph is not None and len(ph) else r.get('prior_position')
        # player aDOT EWMA
        if ph is not None and len(ph):
            w = LAM ** np.arange(len(ph))[::-1]
            ta = (w * ph.targets.fillna(0)).sum()
            f['adot'] = (w * ph.receiving_air_yards.fillna(0)).sum() / ta if ta > 0 else np.nan
        else: f['adot'] = np.nan
        # vacated share
        th = byteam.get(team); th = th[th.kick < kick] if th is not None else None
        if th is not None and len(th):
            gids = list(dict.fromkeys(th.game_id[::-1]))[:3]
            p3 = th[th.game_id.isin(gids)]
            col = 'carry_share' if r['market'] == 'player_rush_yds' else 'target_share'
            sh = p3.groupby('player_id')[col].sum() / len(gids)
            wk = g.week
            def is_out(pid):
                nm = names.get((season, pid), (None,))[0]
                return nm is not None and (season, wk, team, nm) in INJ
            outs = [pid for pid in sh.index if pid != r['pid'] and is_out(pid)]
            vac = float(sh[outs].sum()) if outs else 0.0
            own = float(sh.get(r['pid'], 0.0))
            f['p_vacate'] = vac * own / max(1 - vac, 0.05) if len(gids) == 3 else np.nan
        else: f['p_vacate'] = np.nan
        nmh = names.get((season, r['pid']))
        ht = nmh[1] if nmh else np.nan
        f['p_height'] = (ht - g[f'{side}_opp_cb_ht']) if pos == 'WR' else (ht - g[f'{side}_opp_lb_ht']) if pos == 'TE' else np.nan
        f['p_cb1'] = g[f'{side}_opp_cb1_out'] if pos == 'WR' else np.nan
        f['p_olout'] = g[f'{side}_inj_ol']
        f['p_short'] = g[f'{side}_short']; f['p_wind'] = g['wind_x']
        f['p_domecold'] = float(dome_home.get((season, team), dome_home.get((season - 1, team), np.nan)) == 1 and g.roof in ('outdoors', 'open') and pd.notna(g.temp) and g.temp <= 40) if pd.notna(dome_home.get((season, team), np.nan)) else np.nan
        f['p_tz'] = abs(g[f'{side}_tz_shift']) if pd.notna(g[f'{side}_tz_shift']) else np.nan
        f['p_clock'] = float(side == 'a' and g['a_body_clock'] <= 10.5) if pd.notna(g['a_body_clock']) else np.nan
        f['p_pace'] = g[f'{side}_pace'] + g[f'{o}_pace']
        f['p_proe'] = g[f'{side}_proe'] + g[f'{o}_proe_allowed']
        f['p_funnel'] = g[f'{o}_def_pass_epa'] - g[f'{o}_def_rush_epa']
        f['p_pressadot'] = g[f'{o}_sack_forced'] * f['adot']
        f['p_deep'] = f['adot'] * g[f'{o}_deep_expl_def']
        f['p_stuff'] = g[f'{o}_stuff_def']
        f['p_trailproe'] = g[f'{side}_trail_proe']
        f['p_go4'] = g[f'{side}_go4']
        f['p_blitz'] = blitz.get((gid, opp), np.nan) if pos in ('RB', 'TE') else np.nan
        sp = split.get((season - 1, r['pid'])); mr = man.get((season - 1, opp))
        f['p_manzone'] = mr * sp if (sp is not None and mr is not None and pos in ('WR', 'TE')) else np.nan
        f['p_div'] = g['div']; f['p_alt'] = g['altitude']; f['p_turf'] = g['turf']
        f['p_qbexp'] = g[f'{side}_qb_starts']
        out.append(dict(event_id=r['event_id'], gid=gid, pid=r['pid'], market=r['market'], season=r['season'], line=r['line'],
                        actual=r['actual'], market_p=r['market_p'], quotes=r['quotes'], pos=pos, home=float(side == 'h'),
                        spread_team=(g.spread_line if side == 'h' else -g.spread_line), total_line=g.total_line, **f))
    P = pd.DataFrame(out); res = (P, src)
    cp.write_bytes(pickle.dumps(res)); return res
