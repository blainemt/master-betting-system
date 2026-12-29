import os, json, re
from collections import defaultdict
import numpy as np
import pandas as pd
from build_consensus_and_panel import ROOT, WORK, et_date_from_utc

def build_team_lookup_from_games(df, teams_col_ticker=True):
    pass

def main():
    q = pd.read_parquet(WORK+'team_quotes_pre.parquet')
    q['snapshot_dt'] = pd.to_datetime(q['snapshot_ts_utc'], utc=True)
    q['et_date'] = q['game_start_utc'].map(et_date_from_utc)
    q = q[q['et_date'].notna() & (q['et_date'] <= '2026-12-26')].copy()
    q = q[q['sport'].isin(['NBA','NFL','NHL'])].copy()
    # parse ticker suffix
    suf = q['ticker'].str.split('-').str[-1]
    q['ticker_team'] = suf.str.extract(r'^([A-Z]+)')[0]
    q['ticker_suffix'] = suf

    # last pregame snapshot per ticker/side within 0<min<=120
    base = q[(q['pregame']==True) & (q['minutes_to_tip']>0) & (q['minutes_to_tip']<=120)].copy()
    base = base.sort_values('snapshot_dt')
    entry = base.drop_duplicates(['ticker','side'], keep='last').copy()
    n0 = len(entry)
    entry = entry[(entry['ask_valid']==True) & ((entry['yes_ask']-entry['yes_bid']) <= 0.05 + 1e-9) & (entry['ask'] >= 0.80 - 1e-9)].copy()
    print('entry last quote rows', n0, 'after valid/spread/ask>=.80', len(entry))
    # verify ask column matches side quote
    side_ask = np.where(entry['side']=='yes', entry['yes_ask'], entry['no_ask'])
    print('ask vs side quote max diff', np.nanmax(np.abs(entry['ask'].values - side_ask)))

    # game -> teams from GAME tickers in base (any time)
    gteams = defaultdict(set)
    for gk, tt in zip(base.loc[base['series'].str.endswith('GAME'), 'game_key'], base.loc[base['series'].str.endswith('GAME'), 'ticker_team']):
        if isinstance(tt,str) and tt: gteams[gk].add(tt)
    bad = [k for k,v in gteams.items() if len(v)!=2]
    print('game teams sets', len(gteams), 'bad', len(bad), bad[:3])

    # market type
    def mtype(s):
        if s.endswith('GAME'): return 'GAME'
        if s.endswith('SPREAD'): return 'SPREAD'
        if s.endswith('TOTAL'): return 'TOTAL'
        return 'OTHER'
    entry['market'] = entry['series'].map(mtype)
    entry['opp_team'] = [list(gteams.get(g,set())-{t})[0] if len(gteams.get(g,set())-{t})==1 else None
                         for g,t in zip(entry['game_key'], entry['ticker_team'])]
    entry['game_team_a'] = entry['game_key'].map(lambda g: sorted(gteams.get(g,[]))[0] if len(gteams.get(g,[]))==2 else None)
    entry['game_team_b'] = entry['game_key'].map(lambda g: sorted(gteams.get(g,[]))[1] if len(gteams.get(g,[]))==2 else None)

    # ---- score lookups ----
    nba_s = pd.read_parquet(WORK+'nba_box_scores.parquet')
    nba_lookup = {}
    for gid, g in nba_s.groupby('game_id'):
        d = {}
        for _, r in g.iterrows():
            if pd.notna(r.team_score): d[r.team] = float(r.team_score)
        if len(d) == 2: nba_lookup[str(gid)] = d
    nhl = pd.read_parquet(WORK+'nhl_box_games.parquet')
    nhl_lookup = {}
    for (d, gid), g in nhl.groupby(['et_date','game_id']):
        dd = {r.team: float(r.team_score) for _, r in g.iterrows() if pd.notna(r.team_score)}
        if len(dd) == 2:
            nhl_lookup[(d, frozenset(dd.keys()))] = dd
            nhl_lookup[('ANY', frozenset(dd.keys()), gid)] = dd
    nfl = pd.read_parquet(WORK+'nfl_completed.parquet')
    nfl_by_pair = defaultdict(list)
    nfl_fallback_by_pair = defaultdict(list)
    for _, r in nfl.iterrows():
        d = {r.away_code: float(r.away_score), r.home_code: float(r.home_score)}
        nfl_by_pair[frozenset(d.keys())].append((r.et_date, d))
        nfl_fallback_by_pair[frozenset(d.keys())].append((r.et_date, r))

    def get_scores(sport, et_date, a, b, game_id=None):
        pair = frozenset([a,b]) if a and b else None
        if sport == 'NBA':
            return nba_lookup.get(str(game_id)) if game_id is not None else None
        if sport == 'NHL':
            d = nhl_lookup.get((et_date, pair)) if pair else None
            if d is None and game_id is not None:
                d = nhl_lookup.get(('ANY', pair, str(game_id))) if pair else None
            if d is None and pair:
                # try date +/-1
                for delta in [-1,1]:
                    dt = (pd.Timestamp(et_date) + pd.Timedelta(days=delta)).date().isoformat()
                    d = nhl_lookup.get((dt, pair))
                    if d is not None: break
            return d
        if sport == 'NFL':
            if not pair: return None
            cands = nfl_by_pair.get(pair, [])
            if not cands: return None
            # choose nearest date
            target = pd.Timestamp(et_date)
            best = min(cands, key=lambda x: abs((pd.Timestamp(x[0])-target).days))
            return best[1] if abs((pd.Timestamp(best[0])-target).days) <= 1 else None
        return None

    # ---- consensus games ----
    cg = pd.read_parquet(WORK+'consensus_games.parquet')
    cg = cg[cg['et_date'].notna() & (cg['et_date'] <= '2026-12-26')].copy()
    cg_key = {}
    for _, r in cg.iterrows():
        if pd.isna(r.home_code) or pd.isna(r.away_code): continue
        cg_key[(r.sport, r.et_date, frozenset([r.home_code, r.away_code]))] = r
    print('consensus keyed', len(cg_key))

    # build per-game metadata
    games = entry[['sport','game_key','game_id','game_start_utc','et_date','series']].drop_duplicates('game_key').copy()
    # some games may appear across series; ensure one per game_key
    rows_game = []
    for _, r in games.iterrows():
        sport = r.sport; et = r.et_date; gk = r.game_key
        teams = gteams.get(gk, set())
        a = sorted(teams)[0] if len(teams)==2 else None
        b = sorted(teams)[1] if len(teams)==2 else None
        sc = get_scores(sport, et, a, b, r.game_id)
        c = cg_key.get((sport, et, frozenset([a,b]))) if a and b else None
        d = {'sport':sport,'game_key':gk,'game_id':str(r.game_id),'et_date':et,'game_start_utc':r.game_start_utc,
             'team_a':a,'team_b':b,'score_a': np.nan,'score_b':np.nan}
        if sc and a in sc and b in sc:
            d['score_a'] = sc[a]; d['score_b'] = sc[b]
            d['total_score'] = sc[a]+sc[b]
            d['margin_a'] = sc[a]-sc[b]
        if c is not None:
            d['consensus_found'] = 1
            for col in ['close_home_spread','open_home_spread','spread_move','close_total','open_total','total_move','close_p_home','open_p_home','p_move_home','close_odds_home','close_odds_away']:
                d[col] = c.get(col, np.nan)
            home_code = c.home_code; away_code = c.away_code
            d['home_team'] = home_code; d['away_team'] = away_code
            d['close_home_spread'] = c.close_home_spread
            if pd.notna(c.close_home_spread) and c.close_home_spread != 0:
                fav = home_code if c.close_home_spread < 0 else away_code
                dog = away_code if fav == home_code else home_code
            elif pd.notna(c.close_p_home):
                fav = home_code if c.close_p_home >= 0.5 else away_code
                dog = away_code if fav == home_code else home_code
            else:
                fav = None; dog = None
            d['fav_team'] = fav; d['dog_team'] = dog
            d['fav_spread_abs'] = abs(c.close_home_spread) if pd.notna(c.close_home_spread) else np.nan
        else:
            d['consensus_found'] = 0
            d['home_team'] = None; d['away_team'] = None
            fav = None; dog = None
            d['fav_team'] = None; d['dog_team'] = None; d['fav_spread_abs'] = np.nan
            # fallback for NFL using nfl_games close lines (no open/movement)
            if sport == 'NFL' and a and b:
                cands = nfl_fallback_by_pair.get(frozenset([a,b]), [])
                if cands:
                    target = pd.Timestamp(et)
                    fb = min(cands, key=lambda x: abs((pd.Timestamp(x[0])-target).days))[1]
                    home_code = fb.home_code; away_code = fb.away_code
                    close_hs = -float(fb.spread_line) if pd.notna(fb.spread_line) else np.nan
                    d['home_team'] = home_code; d['away_team'] = away_code
                    d['close_home_spread'] = close_hs
                    d['close_total'] = float(fb.total_line) if pd.notna(fb.total_line) else np.nan
                    d['open_home_spread'] = np.nan; d['open_total'] = np.nan
                    d['spread_move'] = np.nan; d['total_move'] = np.nan
                    d['close_p_home'] = np.nan; d['open_p_home'] = np.nan; d['p_move_home'] = np.nan
                    if pd.notna(close_hs) and close_hs != 0:
                        fav = home_code if close_hs < 0 else away_code
                        dog = away_code if fav == home_code else home_code
                        d['fav_team'] = fav; d['dog_team'] = dog
                        d['fav_spread_abs'] = abs(close_hs)
                        d['consensus_found'] = -1
        rows_game.append(d)
    gdf = pd.DataFrame(rows_game)
    # fallback favorite using Kalshi GAME entry quotes
    g = entry[entry['market']=='GAME'].copy()
    if len(g):
        # for each game/team, best mid from yes rows named team (yes_sub_title team)
        g['mid_yes'] = (g['yes_bid']+g['yes_ask'])/2.0
        for gk, sub in g.groupby('game_key'):
            if pd.isna(gdf.loc[gdf.game_key==gk,'fav_team'].iloc[0]) if (gdf.game_key==gk).any() else True:
                # pick team with higher yes mid among side yes rows (or infer)
                s = sub[sub['side']=='yes']
                if len(s)>=2:
                    s = s.sort_values('mid_yes', ascending=False)
                    fav = s.iloc[0]['ticker_team']; dog = s.iloc[1]['ticker_team']
                    idx = gdf.index[gdf.game_key==gk]
                    if len(idx):
                        gdf.loc[idx,'fav_team'] = fav; gdf.loc[idx,'dog_team'] = dog
                        gdf.loc[idx,'fav_team_fallback'] = 1
    gdf.to_parquet(WORK+'panel_games.parquet', index=False)
    print('panel_games', len(gdf), 'scores missing', gdf['score_a'].isna().sum(), 'consensus missing', (gdf.consensus_found==0).sum(), 'fav missing', gdf.fav_team.isna().sum())
    print(gdf.groupby('sport').agg(games=('game_key','size'), scores=('score_a',lambda x:x.notna().sum()), cons=('consensus_found','sum'), fav=('fav_team',lambda x:x.notna().sum())).to_string())
    if (gdf.score_a.isna()).any():
        print('missing scores sample', gdf[gdf.score_a.isna()][['sport','game_key','game_id','et_date','team_a','team_b']].head(10).to_string())
    if (gdf.consensus_found==0).any():
        print('missing consensus games:\n', gdf[gdf.consensus_found==0][['sport','game_key','et_date','team_a','team_b','game_start_utc']].to_string())

    # map game meta to entries
    meta = gdf.set_index('game_key')
    ent = entry[entry['game_key'].isin(meta.index)].copy()
    ent = ent.join(meta[[c for c in meta.columns if c not in ent.columns or c in ['sport']]], on='game_key', rsuffix='_g')
    # avoid duplicate sport col
    if 'sport_g' in ent.columns: ent['sport'] = ent['sport_g']
    # canonical team for leg
    ent['leg_team'] = np.where(ent['market'].isin(['GAME','SPREAD']),
        np.where(ent['side']=='yes', ent['ticker_team'], ent['opp_team']), None)
    ent['opp_leg_team'] = np.where(ent['market'].isin(['GAME','SPREAD']),
        np.where(ent['side']=='yes', ent['opp_team'], ent['ticker_team']), None)
    # line
    ent['line_num'] = ent['line']
    ent['handicap'] = np.where(ent['market']=='SPREAD',
        np.where(ent['side']=='yes', -ent['line'], ent['line']), np.nan)
    # canonicalize GAME duplicates by (game_key, leg_team) min ask; total duplicates by game_key,line,side_effective
    ent['canon_outcome'] = np.where(ent['market']=='GAME', ent['leg_team'],
        np.where(ent['market']=='TOTAL', ent['side']+':'+ent['line'].astype(str), ent['leg_team']+':'+ent['handicap'].astype(str)))
    # For GAME: choose min ask among equivalent; for others keep all (but dedupe identical ticker/side already)
    before = len(ent)
    ent = ent.sort_values('ask')
    ent = ent.drop_duplicates(['game_key','series','canon_outcome'], keep='first').copy()
    print('canonical dedupe', before, '->', len(ent))

    # scores per leg
    def score_of(row, team):
        if pd.isna(row.score_a): return np.nan
        if team == row.team_a: return row.score_a
        if team == row.team_b: return row.score_b
        return np.nan
    ent['leg_score'] = [score_of(r, t) for r,t in zip(ent.itertuples(), ent['leg_team'])]
    ent['opp_score'] = [score_of(r, t) for r,t in zip(ent.itertuples(), ent['opp_leg_team'])]
    ent['margin_leg'] = ent['leg_score'] - ent['opp_score']
    # settlement
    hit = np.full(len(ent), np.nan)
    mg = ent['market'].astype(str).values
    team_margin = ent['margin_leg'].values
    handicap = ent['handicap'].values
    total_score = ent['total_score'].values
    line_num = ent['line'].values
    side = ent['side'].values
    for i in range(len(ent)):
        if pd.isna(total_score[i]): continue
        if mg[i] == 'GAME':
            if not pd.isna(team_margin[i]): hit[i] = 1.0 if team_margin[i] > 0 else 0.0
        elif mg[i] == 'SPREAD':
            if not pd.isna(team_margin[i]) and not pd.isna(handicap[i]):
                hit[i] = 1.0 if (team_margin[i] + handicap[i]) > 0 else 0.0
        elif mg[i] == 'TOTAL':
            if side[i] == 'yes':
                hit[i] = 1.0 if total_score[i] > line_num[i] else 0.0
            else:
                hit[i] = 1.0 if total_score[i] < line_num[i] else 0.0
    ent['hit'] = hit
    # classification
    ent['fav_ml'] = (ent['market']=='GAME') & (ent['leg_team']==ent['fav_team'])
    ent['fav_spread_alt'] = (ent['market']=='SPREAD') & (ent['leg_team']==ent['fav_team']) & (ent['handicap'].isin([-1.5,-2.5,1.5]))
    ent['dog_ml'] = (ent['market']=='GAME') & (ent['leg_team']==ent['dog_team'])
    ent['dog_spread_alt'] = (ent['market']=='SPREAD') & (ent['leg_team']==ent['dog_team'])
    cushion = np.where(ent['sport'].isin(['NBA','NFL']), 12.5, 2.5)
    ent['is_armB'] = (ent['market']=='SPREAD') & (ent['leg_team']==ent['dog_team']) & (np.abs(ent['handicap']-cushion)<1e-6)
    ent['is_armB_big'] = (ent['market']=='SPREAD') & (ent['leg_team']==ent['dog_team']) & (
        ((ent['sport'].isin(['NBA','NFL'])) & (ent['handicap']>=10.5)) |
        ((ent['sport']=='NHL') & (ent['handicap']>=2.5))
    )
    # Arm A total alt floor/ceiling
    margin_tot = ent['sport'].map({'NBA':8.0,'NFL':7.0,'NHL':1.5}).fillna(8.0)
    is_over = ent['market']=='TOTAL'
    # side yes = over, side no = under
    ent['tot_line_diff'] = ent['line'] - ent['close_total']
    ent['armA_total'] = is_over & (
        ((ent['side']=='yes') & (ent['line'] <= ent['close_total'] - margin_tot)) |
        ((ent['side']=='no') & (ent['line'] >= ent['close_total'] + margin_tot))
    )
    ent['armA'] = ent['fav_ml'] | ent['fav_spread_alt'] | ent['armA_total']
    ent['armB'] = ent['is_armB']
    # totals out of alt for comparison: any TOTAL ask>=.80
    ent['is_total'] = ent['market']=='TOTAL'
    ent['is_spread'] = ent['market']=='SPREAD'
    ent.to_parquet(WORK+'panel_legs.parquet', index=False)
    print('panel legs saved', len(ent), 'hit missing', ent.hit.isna().sum())
    print('ask bands:', pd.cut(ent.ask, [0.8,0.85,0.9,0.95,1.01], right=False).value_counts().sort_index().to_dict())
    print(ent.groupby(['sport','market']).size().to_string())
    for col in ['fav_ml','fav_spread_alt','armA_total','is_armB','is_armB_big','dog_spread_alt','is_spread','is_total']:
        print('\n',col, 'total', int(ent[col].sum()))
        if ent[col].sum():
            s=ent[ent[col]]
            print(s.groupby(['sport']).agg(n=('hit','size')).to_string())
            print('hit', round(s.hit.mean(),4), 'avg ask', round(s.ask.mean(),4), 'hit_minus_ask', round((s.hit-s.ask).mean(),4))

if __name__ == '__main__':
    main()
