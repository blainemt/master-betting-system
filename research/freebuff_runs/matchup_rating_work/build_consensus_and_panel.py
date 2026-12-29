import os, json, glob, re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = '/workspace/master-betting/'
WORK = ROOT + 'research/freebuff_runs/matchup_rating_work/'
ET = ZoneInfo('America/New_York')

# ---------- canonical Kalshi team codes ----------
NBA_BOX_TO_KALSHI = {'GS':'GSW','NO':'NOP','NY':'NYK','SA':'SAS','WSH':'WAS','UTAH':'UTA'}
NHL_BOX_TO_KALSHI = {'LAK':'LA','NJD':'NJ','SJS':'SJ','TBL':'TB'}
NFL_TO_KALSHI = {'JAX':'JAC','LA':'LAR'}
# NFL full names -> nfl abbrev
NFL_FULL = {
 'Arizona Cardinals':'ARI','Atlanta Falcons':'ATL','Baltimore Ravens':'BAL','Buffalo Bills':'BUF',
 'Carolina Panthers':'CAR','Chicago Bears':'CHI','Cincinnati Bengals':'CIN','Cleveland Browns':'CLE',
 'Dallas Cowboys':'DAL','Denver Broncos':'DEN','Detroit Lions':'DET','Green Bay Packers':'GB',
 'Houston Texans':'HOU','Indianapolis Colts':'IND','Jacksonville Jaguars':'JAX','Kansas City Chiefs':'KC',
 'Las Vegas Raiders':'LV','Los Angeles Chargers':'LAC','Los Angeles Rams':'LA','Miami Dolphins':'MIA',
 'Minnesota Vikings':'MIN','New England Patriots':'NE','New Orleans Saints':'NO','New York Giants':'NYG',
 'New York Jets':'NYJ','Philadelphia Eagles':'PHI','Pittsburgh Steelers':'PIT','San Francisco 49ers':'SF',
 'Seattle Seahawks':'SEA','Tampa Bay Buccaneers':'TB','Tennessee Titans':'TEN','Washington Commanders':'WAS',
}

def et_date_from_utc(s):
    if s is None or (isinstance(s,float) and np.isnan(s)): return None
    if isinstance(s, pd.Timestamp): dt = s.to_pydatetime()
    else:
        x = str(s).strip().replace('Z','+00:00')
        try: dt = datetime.fromisoformat(x)
        except Exception:
            try: dt = pd.to_datetime(x, utc=True).to_pydatetime()
            except Exception: return None
    if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ET).date().isoformat()

# ---------- build team full-name maps from raw boxes ----------
def build_nba_name_map():
    m = {}
    for f in glob.glob(ROOT+'data/raw/nba_box/*.json'):
        o = json.load(open(f))
        for p in o.get('players',[]):
            t = p.get('team',{})
            dn = t.get('displayName'); ab = t.get('abbreviation')
            if dn and ab:
                k = NBA_BOX_TO_KALSHI.get(ab, ab)
                m[dn] = k
    m['Los Angeles Clippers'] = 'LAC'
    m['LA Clippers'] = 'LAC'
    # all 30 explicit fallback
    fallback = {
     'Atlanta Hawks':'ATL','Boston Celtics':'BOS','Brooklyn Nets':'BKN','Charlotte Hornets':'CHA',
     'Chicago Bulls':'CHI','Cleveland Cavaliers':'CLE','Dallas Mavericks':'DAL','Denver Nuggets':'DEN',
     'Detroit Pistons':'DET','Golden State Warriors':'GSW','Houston Rockets':'HOU','Indiana Pacers':'IND',
     'Los Angeles Clippers':'LAC','Los Angeles Lakers':'LAL','Memphis Grizzlies':'MEM','Miami Heat':'MIA',
     'Milwaukee Bucks':'MIL','Minnesota Timberwolves':'MIN','New Orleans Pelicans':'NOP','New York Knicks':'NYK',
     'Oklahoma City Thunder':'OKC','Orlando Magic':'ORL','Philadelphia 76ers':'PHI','Phoenix Suns':'PHX',
     'Portland Trail Blazers':'POR','Sacramento Kings':'SAC','San Antonio Spurs':'SAS','Toronto Raptors':'TOR',
     'Utah Jazz':'UTA','Washington Wizards':'WAS'}
    m.update(fallback)
    return m

def build_nhl_name_map():
    m = {}
    for f in glob.glob(ROOT+'data/raw/nhl_box/*.json'):
        o = json.load(open(f))
        for side in ['homeTeam','awayTeam']:
            t = o.get(side,{})
            pl = (t.get('placeName') or {}).get('default','')
            cn = (t.get('commonName') or {}).get('default','')
            full = (pl.strip()+' '+cn.strip()).strip()
            ab = t.get('abbrev')
            if full and ab:
                m[full] = NHL_BOX_TO_KALSHI.get(ab, ab)
    m.update({'St Louis Blues':'STL','St. Louis Blues':'STL','Montreal Canadiens':'MTL','Montréal Canadiens':'MTL',
              'Utah Mammoth':'UTA','Utah Hockey Club':'UTA','Arizona Coyotes':'UTA','Vegas Golden Knights':'VGK','Tampa Bay Lightning':'TB','New Jersey Devils':'NJ',
              'San Jose Sharks':'SJ','Los Angeles Kings':'LA','Washington Capitals':'WSH','New York Islanders':'NYI',
              'New York Rangers':'NYR'})
    # explicit all 32
    fallback = {
     'Anaheim Ducks':'ANA','Boston Bruins':'BOS','Buffalo Sabres':'BUF','Calgary Flames':'CGY',
     'Carolina Hurricanes':'CAR','Chicago Blackhawks':'CHI','Colorado Avalanche':'COL','Columbus Blue Jackets':'CBJ',
     'Dallas Stars':'DAL','Detroit Red Wings':'DET','Edmonton Oilers':'EDM','Florida Panthers':'FLA',
     'Los Angeles Kings':'LA','Minnesota Wild':'MIN','Montréal Canadiens':'MTL','Montreal Canadiens':'MTL',
     'Nashville Predators':'NSH','New Jersey Devils':'NJ','New York Islanders':'NYI','New York Rangers':'NYR',
     'Ottawa Senators':'OTT','Philadelphia Flyers':'PHI','Pittsburgh Penguins':'PIT','San Jose Sharks':'SJ',
     'Seattle Kraken':'SEA','St Louis Blues':'STL','St. Louis Blues':'STL','Tampa Bay Lightning':'TB',
     'Toronto Maple Leafs':'TOR','Utah Mammoth':'UTA','Utah Hockey Club':'UTA','Arizona Coyotes':'UTA','Vancouver Canucks':'VAN','Vegas Golden Knights':'VGK',
     'Washington Capitals':'WSH','Winnipeg Jets':'WPG'}
    m.update(fallback)
    return m

NBA_NAME_MAP = build_nba_name_map()
NHL_NAME_MAP = build_nhl_name_map()
NFL_NAME_MAP = {k: NFL_TO_KALSHI.get(v,v) for k,v in NFL_FULL.items()}
NAME_MAPS = {'NBA': NBA_NAME_MAP, 'NHL': NHL_NAME_MAP, 'NFL': NFL_NAME_MAP}

# ---------- consensus pivot ----------
def american_to_prob(x):
    x = float(x)
    if np.isnan(x) or x == 0: return np.nan
    if x > 0: return 100.0/(x+100.0)
    return (-x)/((-x)+100.0)

def build_consensus_games():
    rows = []
    for sport_l in ['nba','nfl','nhl']:
        sport = sport_l.upper()
        df = pd.read_parquet(WORK+f'consensus_{sport_l}.parquet')
        if df.empty: continue
        df['home_code'] = df['home_team'].map(NAME_MAPS[sport])
        df['away_code'] = df['away_team'].map(NAME_MAPS[sport])
        ev_meta = df[['event_id','commence_time','home_team','away_team','home_code','away_code']].drop_duplicates('event_id').set_index('event_id')
        for eid, g in df.groupby('event_id'):
            meta = ev_meta.loc[eid]
            out = {'sport': sport, 'event_id': str(eid), 'commence_time': meta['commence_time'],
                   'et_date': et_date_from_utc(meta['commence_time']),
                   'home_team': meta['home_team'], 'away_team': meta['away_team'],
                   'home_code': meta['home_code'], 'away_code': meta['away_code']}
            # h2h
            h = g[g.market=='h2h']
            for phase in ['close','open']:
                hp = h[h.outcome==meta['home_team']]
                ap = h[h.outcome==meta['away_team']]
                po = hp[f'{phase}_price'].iloc[0] if len(hp) else np.nan
                pa = ap[f'{phase}_price'].iloc[0] if len(ap) else np.nan
                ih, ia = american_to_prob(po), american_to_prob(pa)
                p_home = ih/(ih+ia) if (not np.isnan(ih) and not np.isnan(ia) and (ih+ia)>0) else np.nan
                out[f'{phase}_p_home'] = p_home
                out[f'{phase}_odds_home'] = po
                out[f'{phase}_odds_away'] = pa
            # spreads
            sp = g[g.market=='spreads']
            for phase in ['close','open']:
                hs = sp[sp.outcome==meta['home_team']]
                as_ = sp[sp.outcome==meta['away_team']]
                out[f'{phase}_home_spread'] = hs[f'{phase}_point'].iloc[0] if len(hs) else np.nan
                out[f'{phase}_away_spread'] = as_[f'{phase}_point'].iloc[0] if len(as_) else np.nan
            # totals
            to = g[g.market=='totals']
            for phase in ['close','open']:
                ov = to[to.outcome.str.lower()=='over'] if 'outcome' in to else to.iloc[0:0]
                out[f'{phase}_total'] = ov[f'{phase}_point'].iloc[0] if len(ov) else (to[f'{phase}_point'].iloc[0] if len(to) else np.nan)
            out['n_books'] = int(g['n_books'].max()) if len(g) else 0
            rows.append(out)
    cg = pd.DataFrame(rows)
    for phase in ['close','open']:
        cg[f'spread_move_{phase}'] = np.nan
    cg['spread_move'] = -(cg['close_home_spread'] - cg['open_home_spread'])  # positive = home line moved toward home (more favored)
    cg['total_move'] = cg['close_total'] - cg['open_total']
    cg['p_move_home'] = cg['close_p_home'] - cg['open_p_home']
    cg.to_parquet(WORK+'consensus_games.parquet', index=False)
    print('consensus_games rows', len(cg))
    for sport in ['NBA','NFL','NHL']:
        s = cg[cg.sport==sport]
        print(sport, len(s), 'dates', s.et_date.min(), s.et_date.max(), 'missing close_spread', s.close_home_spread.isna().sum(), 'missing close_p', s.close_p_home.isna().sum(), 'missing close_total', s.close_total.isna().sum(), 'missing codes', s.home_code.isna().sum())
    return cg

if __name__ == '__main__':
    build_consensus_games()
