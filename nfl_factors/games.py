"""Game-level factor table (one row per REG game) with lagged team states, schedule, injuries/size, prices, outcomes."""
import pickle, re
from collections import defaultdict
from pathlib import Path
import numpy as np, pandas as pd
from .teamgames import build as build_tg, RAW, ROOT
from .venues import venue, miles, kickoff_utc, offset_hours, local_hour

LAM = 0.5 ** (1/4)
OFF = dict(off_epa=('epa','n'), off_sr=('sr','n'), expl_off=('expl','n'), proe=('proe_s','proe_n'), pace=('pace_s','pace_n'),
           nohuddle=('nh','n'), trail7_epa=('tr7_s','tr7_n'), trail14_epa=('tr14_s','tr14_n'), trail_proe=('trp_s','trp_n'),
           sack_allowed=('pressure','db'), rz_td=('rz_td','rz_n'), go4=('go','dec4'), pen_rate=('pen','plays_all'),
           giveaway=('giveaway','one'), fum_luck=('fum_rec','fum_all'), off_pass_epa=('pass_epa','pass_n'), off_rush_epa=('rush_epa','rush_n'))
DEF = dict(def_epa=('epa','n'), def_sr=('sr','n'), expl_def=('expl','n'), sack_forced=('pressure','db'), lead7_def_epa=('tr7_s','tr7_n'),
           def_pass_epa=('pass_epa','pass_n'), def_rush_epa=('rush_epa','rush_n'), stuff_def=('stuff','rush_n'),
           adot_allowed=('air_s','air_n'), deep_expl_def=('deep','air_n'), takeaway=('giveaway','one'), proe_allowed=('proe_s','proe_n'))

def schedule():
    g = pd.read_csv(ROOT/'data/raw/nfl_games.csv', low_memory=False)
    g = g[(g.game_type == 'REG')].copy()
    fr = {'STL': 'LA', 'SD': 'LAC', 'OAK': 'LV'}  # PBP uses current franchise codes
    g['home_team'] = g.home_team.replace(fr); g['away_team'] = g.away_team.replace(fr)
    g['kick'] = [kickoff_utc(d, t) for d, t in zip(g.gameday, g.gametime)]
    return g.sort_values(['kick', 'game_id']).reset_index(drop=True)

def team_long(g, T):
    """Per team-game long table: team stats joined with opponent's offensive stats (= own defense)."""
    T = T.copy(); T['one'] = 1.0
    ids = set(g.game_id)
    T = T[T.game_id.isin(ids)]
    opp = {}
    for r in g.itertuples():
        opp[(r.game_id, r.home_team)] = r.away_team; opp[(r.game_id, r.away_team)] = r.home_team
    T['opp'] = [opp.get((a, b)) for a, b in zip(T.game_id, T.team)]
    O = T.set_index(['game_id', 'team'])
    D = T.set_index(['game_id', 'opp'])
    D.index.names = ['game_id', 'team']
    cols = {}
    for k, (a, b) in OFF.items():
        cols[k + '#n'] = O[a]; cols[k + '#d'] = O[b]
    for k, (a, b) in DEF.items():
        cols[k + '#n'] = D[a].reindex(O.index); cols[k + '#d'] = D[b].reindex(O.index)
    L = pd.DataFrame(cols, index=O.index).reset_index()
    return L

def ewma_states(g, L):
    """State BEFORE each team-game. Season seed: prior final shrunk 50% to league, weight 4 games."""
    order = []
    for r in g.itertuples():
        order.append((r.game_id, r.home_team, r.season)); order.append((r.game_id, r.away_team, r.season))
    keys = sorted({k[:-2] for k in L.columns if k.endswith('#n')})
    Li = L.set_index(['game_id', 'team'])
    # league per-season pooled means and mean per-game denominators
    sea = dict(zip(g.game_id, g.season)); L['season'] = L.game_id.map(sea)
    lg = {}
    for s, x in L.groupby('season'):
        for k in keys:
            n, d = x[k + '#n'].sum(), x[k + '#d'].sum()
            lg[s, k] = (n / d if d else np.nan, x[k + '#d'].mean())
    state = {}; cur = {}; out = {}
    for gid, team, s in order:
        if cur.get(team) != s:
            prev = state.get(team, {}); new = {}
            for k in keys:
                if (s - 1, k) in lg and k in prev and prev[k][1] > 0:
                    val = prev[k][0] / prev[k][1]; L0, dbar = lg[s - 1, k]
                    D = 4 * dbar; new[k] = [(0.5 * val + 0.5 * L0) * D, D]
            state[team] = new; cur[team] = s
        st = state[team]
        out[(gid, team)] = {k: (st[k][0] / st[k][1] if k in st and st[k][1] > 0 else np.nan) for k in keys}
        if (gid, team) in Li.index:
            row = Li.loc[(gid, team)]
            for k in keys:
                n, d = row[k + '#n'], row[k + '#d']
                if pd.isna(n) or pd.isna(d):
                    continue
                a = st.setdefault(k, [0.0, 0.0]); a[0] = LAM * a[0] + n; a[1] = LAM * a[1] + d
    S = pd.DataFrame.from_dict(out, orient='index'); S.index.names = ['game_id', 'team']
    return S

ART = re.compile(r'turf|astro|matrix|a_turf|sportturf|fieldturf', re.I)

def schedule_features(g, weather):
    rows = {}
    last = {}; qb_starts = defaultdict(int); last_qb = {}; meet = {}; coach_prev = {}; coach_season = {}
    home_venue = {}; home_surf = {}
    for s, x in g.groupby('season'):
        for t, y in x[x.location == 'Home'].groupby('home_team'):
            home_venue[s, t] = y.stadium_id.mode().iloc[0]
            home_surf[s, t] = bool(ART.search(str(y.surface.mode().iloc[0]))) if y.surface.notna().any() else None
    lastc = {}
    for r in g.itertuples():
        lastc[(r.season, r.home_team)] = r.home_coach; lastc[(r.season, r.away_team)] = r.away_coach
    prev_coach = {(s + 1, t): c for (s, t), c in lastc.items()}
    rec = defaultdict(list)  # season-to-date results per (season, team): (pf, pa)
    for r in g.itertuples():
        ko = r.kick; v = venue(r.stadium_id)
        for side, t, o, rest in (('home', r.home_team, r.away_team, r.home_rest), ('away', r.away_team, r.home_team, r.away_rest)):
            f = {}
            f['rest'] = float(np.clip(rest, 3, 14)) if pd.notna(rest) else np.nan
            f['short'] = float(rest <= 5) if pd.notna(rest) else np.nan
            f['bye'] = float(rest >= 13) if pd.notna(rest) else np.nan
            pl = last.get(t)
            same = pl is not None and pl['season'] == r.season
            f['mini_bye'] = float(same and pl['weekday'] == 'Thursday' and 9 <= rest <= 11) if pd.notna(rest) else np.nan
            f['prev_ot'] = float(pl['ot']) if same else 0.0
            f['prev_margin'] = float(np.clip(pl['margin'], -28, 28)) if same else np.nan
            hv = venue(home_venue.get((r.season, t)) or home_venue.get((r.season - 1, t)))
            if v and hv:
                f['travel'] = float(np.log1p(miles(v, hv)))
                f['tz_shift'] = offset_hours(v[2], ko) - offset_hours(hv[2], ko)
                f['body_clock'] = local_hour(hv[2], ko)
            else:
                f['travel'] = f['tz_shift'] = f['body_clock'] = np.nan
            hs = home_surf.get((r.season, t), home_surf.get((r.season - 1, t)))
            vs = bool(ART.search(str(r.surface))) if pd.notna(r.surface) else None
            f['surf_mismatch'] = float(hs != vs) if (hs is not None and vs is not None) else np.nan
            qb = getattr(r, side + '_qb_id')
            f['qb_starts'] = float(np.log1p(qb_starts[qb])) if pd.notna(qb) else np.nan
            f['qb_change'] = float(same and r.week >= 2 and pd.notna(qb) and last_qb.get(t) is not None and qb != last_qb.get(t)) if same else np.nan
            m = meet.get(frozenset((t, o)))
            f['revenge'] = float(m is not None and (ko - m[0]).days <= 400 and m[1] == o)
            coach = getattr(r, side + '_coach'); pc = prev_coach.get((r.season, t))
            f['new_coach_early'] = float(coach != pc and r.week <= 6) if pc is not None else np.nan
            res = rec[r.season, t]; n = len(res)
            if n:
                w = sum(pf > pa for pf, pa in res) + 0.5 * sum(pf == pa for pf, pa in res)
                close = [(pf, pa) for pf, pa in res if abs(pf - pa) <= 8]
                f['onescore_luck'] = (sum(pf > pa for pf, pa in close) - 0.5 * len(close)) / n
                PF = sum(a for a, b in res); PA = sum(b for a, b in res)
                f['pyth_resid'] = w / n - (PF ** 2.37 / (PF ** 2.37 + PA ** 2.37) if PF + PA > 0 else 0.5)
                f['tank'] = float(r.week >= 13 and w / n <= 0.30)
            else:
                f['onescore_luck'] = f['pyth_resid'] = np.nan; f['tank'] = 0.0
            rows[(r.game_id, t)] = f
        # updates after game (only if played)
        if pd.notna(r.home_score):
            for side, t, o, pf, pa in (('home', r.home_team, r.away_team, r.home_score, r.away_score), ('away', r.away_team, r.home_team, r.away_score, r.home_score)):
                last[t] = dict(season=r.season, weekday=r.weekday, ot=r.overtime == 1, margin=pf - pa)
                qb = getattr(r, side + '_qb_id')
                if pd.notna(qb):
                    qb_starts[qb] += 1; last_qb[t] = qb
                rec[r.season, t].append((pf, pa))
            if r.home_score != r.away_score:
                meet[frozenset((r.home_team, r.away_team))] = (r.kick, r.home_team if r.home_score > r.away_score else r.away_team)
            else:
                meet[frozenset((r.home_team, r.away_team))] = (r.kick, None)
    # revenge: the stored winner m[1]==o means opponent won previous meeting
    return rows

def hfa_and_ref(g, team_pen):
    hfa = {}; ref_pts = {}; ref_pen = {}
    done = g[g.home_score.notna() & g.spread_line.notna()]
    lgpen = {}
    gp = done.assign(pen=done.game_id.map(team_pen))
    for s in sorted(g.season.unique()):
        past = done[(done.season >= s - 3) & (done.season < s) & (done.location == 'Home')]
        res = (past.result - past.spread_line).groupby(past.home_team).agg(['sum', 'count'])
        for t, row in res.iterrows():
            hfa[s, t] = row['sum'] / (row['count'] + 16)
        p2 = gp[(gp.season >= s - 2) & (gp.season < s)]
        if len(p2):
            dev = (p2.total - p2.total_line).groupby(p2.referee).agg(['sum', 'count'])
            for ref, row in dev.iterrows():
                ref_pts[s, ref] = row['sum'] / (row['count'] + 16)
            L = p2.pen.mean()
            pv = (p2.pen - L).groupby(p2.referee).agg(['sum', 'count'])
            for ref, row in pv.iterrows():
                ref_pen[s, ref] = row['sum'] / (row['count'] + 16)
    return hfa, ref_pts, ref_pen

def kicker_feature(g, K):
    """kick40 for team's most recent kicker before the game (shrunk, prior 2 seasons + to date)."""
    K = K[K.dist >= 40].copy()
    ko = dict(zip(g.game_id, g.kick)); sea = dict(zip(g.game_id, g.season))
    K['kick'] = K.game_id.map(ko); K['season'] = K.game_id.map(sea); K = K.dropna(subset=['kick']).sort_values('kick')
    lg = K.groupby('season').made.mean().to_dict()
    hist = defaultdict(list); lastk = {}; out = {}
    Kg = {gid: x for gid, x in K.groupby('game_id')}
    Kall = build_tg()['kicks']; Kall = Kall.assign(kick=Kall.game_id.map(ko)).dropna(subset=['kick'])
    lastkick_by_game = {(gid, t): x.kicker.mode().iloc[0] for (gid, t), x in Kall.groupby(['game_id', 'team']) if x.kicker.notna().any()}
    for r in g.itertuples():
        for t in (r.home_team, r.away_team):
            k = lastk.get(t)
            if k is not None:
                h = [(s, m) for s, m in hist[k] if s >= r.season - 2]
                L = lg.get(r.season - 1, lg.get(r.season, .7))
                out[(r.game_id, t)] = (sum(m for s, m in h) + 20 * L) / (len(h) + 20)
            else:
                out[(r.game_id, t)] = np.nan
        x = Kg.get(r.game_id)
        if x is not None:
            for kk in x.itertuples():
                hist[kk.kicker].append((r.season, kk.made))
        for t in (r.home_team, r.away_team):
            if (r.game_id, t) in lastkick_by_game:
                lastk[t] = lastkick_by_game[(r.game_id, t)]
    return out

def build(force=False):
    cp = RAW/'games_table.pickle'
    if cp.exists() and not force:
        return pickle.loads(cp.read_bytes())
    tg = build_tg(); T = tg['team']; g = schedule()
    L = team_long(g, T); S = ewma_states(g, L)
    sf = schedule_features(g, tg['weather'])
    team_pen = T.groupby('game_id').pen.sum().to_dict()
    hfa, ref_pts, ref_pen = hfa_and_ref(g, team_pen)
    kick = kicker_feature(g, tg['kicks'])
    from .roster import injury_size_features
    inj = injury_size_features(g)
    rows = []
    for r in g.itertuples():
        d = dict(game_id=r.game_id, season=r.season, week=r.week, kick=r.kick, home=r.home_team, away=r.away_team,
                 spread_line=r.spread_line, total_line=r.total_line, result=r.result, total=r.total,
                 home_spread_odds=r.home_spread_odds, away_spread_odds=r.away_spread_odds, over_odds=r.over_odds, under_odds=r.under_odds,
                 home_ml=r.home_moneyline, away_ml=r.away_moneyline, home_score=r.home_score, away_score=r.away_score,
                 roof=r.roof, surface=r.surface, temp=r.temp, wind=r.wind, div=float(r.div_game), referee=r.referee,
                 location=r.location, weekday=r.weekday, gametime=r.gametime, stadium_id=r.stadium_id)
        for side, t in (('h', r.home_team), ('a', r.away_team)):
            st = S.loc[(r.game_id, t)].to_dict() if (r.game_id, t) in S.index else {}
            for k, v in st.items(): d[f'{side}_{k}'] = v
            for k, v in sf[(r.game_id, t)].items(): d[f'{side}_{k}'] = v
            d[f'{side}_kick40'] = kick.get((r.game_id, t), np.nan)
            for k, v in inj.get((r.game_id, t), {}).items(): d[f'{side}_{k}'] = v
        d['h_to_margin'] = d.get('h_takeaway', np.nan) - d.get('h_giveaway', np.nan)
        d['a_to_margin'] = d.get('a_takeaway', np.nan) - d.get('a_giveaway', np.nan)
        d['hfa_resid'] = hfa.get((r.season, r.home_team), 0.0) if r.location == 'Home' else 0.0
        d['ref_pts'] = ref_pts.get((r.season, r.referee), np.nan) if pd.notna(r.referee) else np.nan
        d['ref_pen'] = ref_pen.get((r.season, r.referee), np.nan) if pd.notna(r.referee) else np.nan
        w = str(tg['weather'].get(r.game_id, '')).lower()
        outdoor = r.roof in ('outdoors', 'open')
        d['dome'] = float(r.roof in ('dome', 'closed'))
        d['wind_x'] = float(min(r.wind, 30)) if (outdoor and pd.notna(r.wind)) else (0.0 if not outdoor else np.nan)
        d['cold'] = float(r.temp <= 32) if (outdoor and pd.notna(r.temp)) else (0.0 if not outdoor else np.nan)
        d['precip'] = float(bool(re.search(r'rain|snow|shower|sleet|drizzle', w))) if (outdoor and w) else (0.0 if not outdoor else np.nan)
        d['altitude'] = float(str(r.stadium_id).startswith('DEN'))
        d['turf'] = float(bool(ART.search(str(r.surface)))) if pd.notna(r.surface) else np.nan
        d['intl'] = float(r.location == 'Neutral')
        d['prime'] = float(str(r.gametime) >= '19:00')
        d['thursday'] = float(r.weekday == 'Thursday')
        rows.append(d)
    G = pd.DataFrame(rows)
    cp.write_bytes(pickle.dumps(G)); return G
