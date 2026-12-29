#!/usr/bin/env python3
"""FBQ-797: EE all-sport boosters T1 - NHL extreme alt-total and alt-spread boosters.

Research only. Read-only data access. No bets/orders.
"""
from __future__ import annotations

import json, math, glob, warnings
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')
ET = ZoneInfo('America/New_York')
ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs'
OUT.mkdir(parents=True, exist_ok=True)

NAME_TO_ABBREV = {
 'Anaheim Ducks':'ANA','Arizona Coyotes':'ARI','Boston Bruins':'BOS','Buffalo Sabres':'BUF',
 'Calgary Flames':'CGY','Carolina Hurricanes':'CAR','Chicago Blackhawks':'CHI','Colorado Avalanche':'COL',
 'Columbus Blue Jackets':'CBJ','Dallas Stars':'DAL','Detroit Red Wings':'DET','Edmonton Oilers':'EDM',
 'Florida Panthers':'FLA','Los Angeles Kings':'LAK','Minnesota Wild':'MIN','Montréal Canadiens':'MTL',
 'Montreal Canadiens':'MTL','Nashville Predators':'NSH','New Jersey Devils':'NJD','New York Islanders':'NYI',
 'New York Rangers':'NYR','Ottawa Senators':'OTT','Philadelphia Flyers':'PHI','Pittsburgh Penguins':'PIT',
 'San Jose Sharks':'SJS','Seattle Kraken':'SEA','St Louis Blues':'STL','St. Louis Blues':'STL',
 'Tampa Bay Lightning':'TBL','Toronto Maple Leafs':'TOR','Utah Hockey Club':'UTA','Utah Mammoth':'UTA',
 'Vancouver Canucks':'VAN','Vegas Golden Knights':'VGK','Washington Capitals':'WSH','Winnipeg Jets':'WPG',
}

BANDS = [(0.85,0.90,'85-90'),(0.90,0.95,'90-95'),(0.95,0.98,'95-98'),(0.98,1.01,'98+')]
TARGET_MIN, TARGET_MAX = 0.85, 0.98


def american_to_prob(price):
    if pd.isna(price): return np.nan
    price=float(price)
    if price == 0: return np.nan
    if price > 0: return 100.0/(price+100.0)
    return (-price)/((-price)+100.0)


def kalshi_fee(ask):
    if pd.isna(ask) or ask<=0 or ask>=1: return 0.0
    return math.ceil(7 * ask * (1-ask) * 100) / 100.0


def taker_pnl_per_dollar(ask, hit):
    # returns profit per $1 risked (stake = ask dollars)
    if pd.isna(ask) or ask<=0 or ask>=1: return np.nan
    fee = kalshi_fee(ask)
    profit_if_win = (1.0 - ask) - fee
    return hit * (profit_if_win/ask) - (1-hit) * 1.0


def brier(p,y):
    p=np.asarray(p,float); y=np.asarray(y,float)
    m=np.isfinite(p)&np.isfinite(y)
    return float(np.mean((p[m]-y[m])**2)) if m.any() else np.nan


def logloss(p,y):
    p=np.clip(np.asarray(p,float),1e-6,1-1e-6); y=np.asarray(y,float)
    m=np.isfinite(p)&np.isfinite(y)
    return float(-np.mean(y[m]*np.log(p[m]) + (1-y[m])*np.log(1-p[m]))) if m.any() else np.nan


def bh_fdr(pvals):
    pvals=np.asarray(pvals,dtype=float); n=len(pvals)
    if n==0: return np.array([])
    order=np.argsort(pvals); ranked=pvals[order]
    q=ranked*n/(np.arange(n)+1)
    q=np.minimum.accumulate(q[::-1])[::-1]
    out=np.empty_like(q); out[order]=np.clip(q,0,1); return out


def cluster_boot_mean(vals, clusters, n_boot=2000, seed=42):
    rng=np.random.default_rng(seed)
    vals=np.asarray(vals,float); clusters=np.asarray(clusters)
    uniq=pd.unique(clusters)
    if len(uniq)<3:
        m=float(np.nanmean(vals)) if len(vals) else np.nan
        return m,m,m,len(uniq)
    means=[]
    for _ in range(n_boot):
        samp=rng.choice(uniq,size=len(uniq),replace=True)
        idx=np.concatenate([np.where(clusters==u)[0] for u in samp])
        means.append(float(np.nanmean(vals[idx])))
    return float(np.nanmean(vals)), float(np.quantile(means,0.025)), float(np.quantile(means,0.975)), len(uniq)


def summarize_cell(df, label, cluster_col='gid'):
    if len(df)==0:
        return {'label':label,'n':0}
    y=df['hit'].astype(float).values
    ask=df['ask'].astype(float).values
    devig=df['devig_p'].astype(float).values if 'devig_p' in df else ask
    pnl=np.array([taker_pnl_per_dollar(a,h) for a,h in zip(ask,y)])
    fee=np.array([kalshi_fee(a) for a in ask])
    roi_m,roi_lo,roi_hi,ncl = cluster_boot_mean(pnl, df[cluster_col].values)
    hit_m,hit_lo,hit_hi,_ = cluster_boot_mean(y, df[cluster_col].values)
    # per-date cluster too
    roi_md,roi_lod,roi_hid,ncld = cluster_boot_mean(pnl, df['et_date'].values)
    b_model=brier(1- (1-devig), y) # devig as market prob
    b_ask=brier(ask,y)
    ll_model=logloss(devig,y)
    ll_ask=logloss(ask,y)
    # blowup rate = loss rate
    blowup = 1 - hit_m
    return {
        'label':label,'n':int(len(df)),'games':int(df['gid'].nunique()),'dates':int(df['et_date'].nunique()),
        'hit_rate':hit_m,'hit_ci_lo':hit_lo,'hit_ci_hi':hit_hi,
        'mean_ask':float(np.nanmean(ask)),'mean_devig':float(np.nanmean(devig)),
        'hit_minus_ask_pp':(hit_m-float(np.nanmean(ask)))*100,
        'hit_minus_devig_pp':(hit_m-float(np.nanmean(devig)))*100,
        'mean_fee_per_dollar':float(np.nanmean(fee)),
        'taker_roi_per_dollar':roi_m,'roi_ci_lo_game':roi_lo,'roi_ci_hi_game':roi_hi,'n_game_clusters':ncl,
        'roi_ci_lo_date':roi_lod,'roi_ci_hi_date':roi_hid,'n_date_clusters':ncld,
        'brier_devig':b_model,'brier_ask':b_ask,'logloss_devig':ll_model,'logloss_ask':ll_ask,
        'blowup_rate':blowup,
        'total_pnl_per_1_risked':float(np.nansum(pnl)),
    }


def load_box_scores():
    rows=[]
    for p in glob.glob(str(ROOT/'data/raw/nhl_box/*.json')):
        d=json.load(open(p))
        utc=datetime.fromisoformat(d['startTimeUTC'].replace('Z','+00:00'))
        et=utc.astimezone(ET)
        home=d['homeTeam']['abbrev']; away=d['awayTeam']['abbrev']
        hs=d['homeTeam'].get('score'); as_=d['awayTeam'].get('score')
        if hs is None or as_ is None: continue
        rows.append({
            'gid':str(d['id']),'gameDate':d['gameDate'],'et_date':str(et.date()),
            'utc':d['startTimeUTC'],'home':home,'away':away,
            'home_score':int(hs),'away_score':int(as_),'total_goals':int(hs)+int(as_),
            'margin_home':int(hs)-int(as_)
        })
    return pd.DataFrame(rows).drop_duplicates('gid')


def load_game_features():
    d=pd.read_parquet(ROOT/'research/freebuff_runs/fs_nhl_dataset.parquet',
        columns=['gid','date','season','home','team','opp','close_tot','backup','opp_backup',
                 'team_sog_f10','team_sog_a10','opp_team_sog_f10','opp_team_sog_a10',
                 'pens_drawn','opp_pens_drawn','ppg_for','ppg_against','opp_ppg_for','opp_ppg_against',
                 'team_gf10','team_ga10','opp_team_gf10','opp_team_ga10','y_goals','rest','opp_rest',
                 'b2b','opp_b2b','goalie_b2b','opp_goalie_b2b','pdo10','opp_pdo10','pull_secs','opp_pull_secs'])
    g = d[d['home']==1].drop_duplicates('gid').copy()
    tot = d.groupby('gid')['y_goals'].sum().rename('total_goals_ds')
    g=g.merge(tot,on='gid',how='left')
    g['et_date']=pd.to_datetime(g['date']).dt.strftime('%Y-%m-%d')
    for c in ['team_sog_f10','team_sog_a10','opp_team_sog_f10','opp_team_sog_a10','pens_drawn','opp_pens_drawn','ppg_for','ppg_against','opp_ppg_for','opp_ppg_against','team_gf10','team_ga10','opp_team_gf10','opp_team_ga10']:
        g[c]=pd.to_numeric(g[c],errors='coerce')
    g['combined_sog_f10'] = g['team_sog_f10'] + g['opp_team_sog_f10']
    g['combined_sog_a10'] = g['team_sog_a10'] + g['opp_team_sog_a10']
    g['combined_gf10'] = g['team_gf10'] + g['opp_team_gf10']
    g['combined_ga10'] = g['team_ga10'] + g['opp_team_ga10']
    g['combined_pens_drawn'] = g['pens_drawn'] + g['opp_pens_drawn']
    g['pp_regime_home'] = g['pens_drawn'] * g['opp_ppg_against']
    g['pp_regime_away'] = g['opp_pens_drawn'] * g['ppg_against']
    g['combined_pp_regime'] = g['pp_regime_home'] + g['pp_regime_away']
    g['any_backup'] = ((g['backup'].fillna(0)>0) | (g['opp_backup'].fillna(0)>0)).astype(int)
    g['any_goalie_b2b'] = ((g['goalie_b2b'].fillna(0)>0) | (g['opp_goalie_b2b'].fillna(0)>0)).astype(int)
    g['any_b2b'] = ((g['b2b'].fillna(0)>0) | (g['opp_b2b'].fillna(0)>0)).astype(int)
    # extra candidate variables (from local data): combined expected goals proxy and fatigue/physicality
    g['combined_shot_pace'] = g['combined_sog_f10'] + g['combined_sog_a10']  # pace proxy
    g['combined_goal_env'] = g['combined_gf10'] + g['combined_ga10']
    g['pdo_sum'] = pd.to_numeric(g['pdo10'],errors='coerce').fillna(100) + pd.to_numeric(g['opp_pdo10'],errors='coerce').fillna(100)
    return g


def load_alts():
    df=pd.read_parquet(OUT/'fbq797_nhl_alts_raw.parquet')
    df['home_abbrev']=df['home_team'].map(NAME_TO_ABBREV)
    df['away_abbrev']=df['away_team'].map(NAME_TO_ABBREV)
    miss=sorted(set(df[df['home_abbrev'].isna()]['home_team'].dropna().unique().tolist() + df[df['away_abbrev'].isna()]['away_team'].dropna().unique().tolist()))
    if miss:
        print('UNMAPPED TEAMS', miss)
    df=df.dropna(subset=['home_abbrev','away_abbrev','point','price'])
    ct=pd.to_datetime(df['commence_time'], utc=True)
    df['et_date']=ct.dt.tz_convert(ET).dt.strftime('%Y-%m-%d')
    df['imp_prob_raw']=df['price'].apply(american_to_prob)
    return df


def build_total_legs(alts, box, gf):
    t=alts[alts['market']=='alternate_totals'].copy()
    t=t[t['outcome'].isin(['Over','Under'])]
    t=t.merge(box[['et_date','home','away','gid','total_goals','home_score','away_score','margin_home']], 
              left_on=['et_date','home_abbrev','away_abbrev'], right_on=['et_date','home','away'], how='left')
    missing_join=t['gid'].isna().mean()
    t=t.dropna(subset=['gid','total_goals']).copy()
    feat_cols=['gid','season','close_tot','backup','opp_backup','team_sog_f10','team_sog_a10','opp_team_sog_f10','opp_team_sog_a10',
               'pens_drawn','opp_pens_drawn','ppg_for','ppg_against','opp_ppg_for','opp_ppg_against',
               'team_gf10','team_ga10','opp_team_gf10','opp_team_ga10','combined_sog_f10','combined_sog_a10',
               'combined_gf10','combined_ga10','combined_pens_drawn','combined_pp_regime','any_backup','any_goalie_b2b','any_b2b',
               'combined_shot_pace','combined_goal_env','pdo_sum']
    t=t.merge(gf[feat_cols], on='gid', how='left')
    # outcome
    t['hit'] = np.where(t['outcome']=='Over', t['total_goals'] > t['point'], t['total_goals'] < t['point']).astype(float)
    push = (t['total_goals'] == t['point'])
    t=t[~push].copy()
    # devig within event/book/point
    pair = t.pivot_table(index=['event_id','bookmaker','point','et_date','home_abbrev','away_abbrev','gid'], columns='outcome', values='imp_prob_raw', aggfunc='mean').reset_index()
    pair=pair.rename(columns={'Over':'imp_over_raw','Under':'imp_under_raw'})
    pair['overround']=pair['imp_over_raw']+pair['imp_under_raw']
    pair['p_over_devig']=pair['imp_over_raw']/pair['overround']
    pair['p_under_devig']=pair['imp_under_raw']/pair['overround']
    t=t.merge(pair[['event_id','bookmaker','point','et_date','home_abbrev','away_abbrev','gid','p_over_devig','p_under_devig','overround']], on=['event_id','bookmaker','point','et_date','home_abbrev','away_abbrev','gid'], how='left')
    t['devig_p'] = np.where(t['outcome']=='Over', t['p_over_devig'], t['p_under_devig'])
    t['market_name']= 'total_' + t['outcome'].str.lower() + '_' + t['point'].astype(str)
    t['line']=t['point']
    t['side']=t['outcome'].str.lower()
    t['ask']=t['imp_prob_raw']  # real-vig book implied prob (includes vig) as ask proxy for book price
    t['price_source']='oddsapi_close_alts_realvig'
    t['join_missing_rate']=missing_join
    # loss cause descriptors
    t['went_ot'] = 0  # not available from box; approximate not possible
    t['empty_net_proxy'] = ((t['total_goals'] >= t['point']+1) & (t['side']=='under')).astype(int)  # descriptive only
    return t


def build_spread_legs(alts, box, gf):
    s=alts[alts['market']=='alternate_spreads'].copy()
    s=s.dropna(subset=['home_abbrev','away_abbrev','point','price'])
    s=s.merge(box[['et_date','home','away','gid','total_goals','home_score','away_score','margin_home']], 
              left_on=['et_date','home_abbrev','away_abbrev'], right_on=['et_date','home','away'], how='left')
    missing_join=s['gid'].isna().mean()
    s=s.dropna(subset=['gid']).copy()
    feat_cols=['gid','season','close_tot','backup','opp_backup','team_sog_f10','team_sog_a10','opp_team_sog_f10','opp_team_sog_a10',
               'pens_drawn','opp_pens_drawn','ppg_for','ppg_against','opp_ppg_for','opp_ppg_against',
               'team_gf10','team_ga10','opp_team_gf10','opp_team_ga10','combined_sog_f10','combined_sog_a10',
               'combined_gf10','combined_ga10','combined_pens_drawn','combined_pp_regime','any_backup','any_goalie_b2b','any_b2b',
               'combined_shot_pace','combined_goal_env','pdo_sum']
    s=s.merge(gf[feat_cols], on='gid', how='left')
    # determine which team the outcome refers to
    s['outcome_abbrev']=s['outcome'].map(NAME_TO_ABBREV)
    # if unmapped, try direct abbrev match
    s.loc[s['outcome_abbrev'].isna() & s['outcome'].isin(NAME_TO_ABBREV.values()), 'outcome_abbrev'] = s.loc[s['outcome_abbrev'].isna() & s['outcome'].isin(NAME_TO_ABBREV.values()), 'outcome']
    s=s.dropna(subset=['outcome_abbrev']).copy()
    # team margin from perspective of outcome team
    s['team_is_home'] = (s['outcome_abbrev']==s['home'])
    s['team_margin'] = np.where(s['team_is_home'], s['margin_home'], -s['margin_home'])
    # cover: team_margin + point > 0? For point +2.5, covers if margin > -2.5 i.e. margin >= -2.
    # For point -1.5, covers if margin > 1.5 i.e. margin >=2.
    s['hit'] = (s['team_margin'] + s['point'] > 0).astype(float)
    push=(s['team_margin'] + s['point'] == 0)
    s=s[~push].copy()
    # devig: pair by opposite outcome same abs? Hard because two different teams. Use overround per event/book/abs(point) pair.
    # For each event/book/point, there are two rows (team A +point, team B -point) that are complements? actually +2.5 for team A and -2.5 for team B are same market?
    # Example: NYI +2.5 price -425, OTT -2.5 price 285. Different markets. Complement of NYI +2.5 is OTT -2.5? NYI covers +2.5 unless OTT wins by 3+. OTT covers -2.5 if wins by 3+. Yes complements.
    # So pair (event,book,abs(point), home/away side) with point sign.
    s['abs_point']=s['point'].abs()
    # identify pair key: for a given abs point, +abs_point and -abs_point on opposite teams are complements.
    s['pair_side']=np.where(s['point']>0,'dog_plus','fav_minus')
    # merge complement
    comp=s[['event_id','bookmaker','abs_point','et_date','home','away','gid','outcome_abbrev','point','imp_prob_raw']].copy()
    comp['comp_point']=-comp['point']
    comp=comp.rename(columns={'outcome_abbrev':'comp_team','point':'point_comp','imp_prob_raw':'imp_comp_raw','comp_point':'point'})
    s=s.merge(comp[['event_id','bookmaker','abs_point','et_date','home','away','gid','point','imp_comp_raw']], on=['event_id','bookmaker','abs_point','et_date','home','away','gid','point'], how='left')
    s['overround']=s['imp_prob_raw']+s['imp_comp_raw']
    s['devig_p']=s['imp_prob_raw']/s['overround']
    s.loc[s['overround'].isna() | (s['overround']<=0),'devig_p']=np.nan
    s['market_name']='spread_' + s['point'].astype(str)
    s['line']=s['point']
    s['side']='cushion' if False else np.where(s['point']>0,'plus','minus')
    s['ask']=s['imp_prob_raw']
    s['price_source']='oddsapi_close_alts_realvig'
    s['join_missing_rate']=missing_join
    return s


def pick_consensus_book(df, book_order=None):
    # for each game/market/side/line pick one row: prefer pinnacle-like not present; use median ask across books as consensus, but keep real vig.
    # easier: compute per (gid,line,side,market_name) median ask and median devig across books; keep one representative row per game.
    if book_order is None:
        book_order=['pinnacle','draftkings','fanduel','betmgm','circasports','williamhill_us','betrivers','bovada']
    # mark book rank
    rank={b:i for i,b in enumerate(book_order)}
    df=df.copy()
    df['book_rank']=df['bookmaker'].map(rank).fillna(99)
    # consensus: median ask/devig across books for same game/line/side
    grp=['gid','et_date','season','market','outcome','point','line','side','market_name','home','away','total_goals','home_score','away_score','margin_home','hit']
    feat_cols=[c for c in ['close_tot','backup','opp_backup','team_sog_f10','team_sog_a10','opp_team_sog_f10','opp_team_sog_a10',
               'pens_drawn','opp_pens_drawn','ppg_for','ppg_against','opp_ppg_for','opp_ppg_against',
               'team_gf10','team_ga10','opp_team_gf10','opp_team_ga10','combined_sog_f10','combined_sog_a10',
               'combined_gf10','combined_ga10','combined_pens_drawn','combined_pp_regime','any_backup','any_goalie_b2b','any_b2b',
               'combined_shot_pace','combined_goal_env','pdo_sum','devig_p','ask','overround','imp_prob_raw'] if c in df.columns]
    # aggregate
    agg={c:'first' for c in feat_cols if c not in ['devig_p','ask','overround','imp_prob_raw']}
    agg.update({'devig_p':'median','ask':'median','overround':'median','imp_prob_raw':'median','bookmaker':'count'})
    # keep only needed group cols present
    grp=[c for c in grp if c in df.columns]
    out=df.groupby(grp, dropna=False).agg(agg).reset_index().rename(columns={'bookmaker':'n_books'})
    out['price_source']='oddsapi_close_alts_consensus_median_realvig'
    return out


def build_dataset():
    box=load_box_scores()
    gf=load_game_features()
    alts=load_alts()
    totals=build_total_legs(alts, box, gf)
    spreads=build_spread_legs(alts, box, gf)
    totals_c=pick_consensus_book(totals)
    spreads_c=pick_consensus_book(spreads)
    totals_c['family']='total'
    spreads_c['family']='spread'
    # tag extreme candidates
    return totals_c, spreads_c, box, gf

