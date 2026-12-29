"""Exact-strike as-of price audit and top-of-book capacity. Offline only.

No assumption that quoted depth replenishes or that a limit-price touch fills.
Run with OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1.
"""
import json
import re
import unicodedata
from collections import Counter
import numpy as np
import pandas as pd
from common import HERE, ROOT, save, csvout, cost

KEY=['league','event_id','market','name','strike']

def norm(s):
    s=unicodedata.normalize('NFKD',str(s or '')).encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z0-9]','',re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s))

def read(name):
    return pd.read_csv(HERE/name,keep_default_na=False,dtype={'event_id':str,'player':str,'player_norm':str,'source_event_id':str},low_memory=False)

def times(s):return pd.to_datetime(s,utc=True,errors='coerce',format='mixed')

def prep(df,timecol):
    df['league']=df.league.str.lower();df['name']=df.player.map(norm)
    df['strike']=pd.to_numeric(df.line,errors='coerce').round(4)
    df['at']=times(df[timecol])
    return df.dropna(subset=['at','strike'])

def summary(frame,price='allin',y='y',edge='model_edge'):
    if frame.empty:return {'n':0}
    valid=frame[frame[y].isin([0,1])].copy()
    if valid.empty:return {'n':len(frame),'graded':0}
    valid['gain']=valid[y]-valid[price]
    groups=valid.groupby('date').agg(gain=('gain','sum'),outlay=(price,'sum'))
    rng=np.random.default_rng(20261104)
    idx=rng.integers(0,len(groups),size=(3000,len(groups)))
    roi=groups.gain.to_numpy()[idx].sum(axis=1)/groups.outlay.to_numpy()[idx].sum(axis=1)
    return dict(n=len(frame),graded=len(valid),wins=int(valid[y].sum()),games=int(valid.event_id.nunique()),dates=len(groups),
                outlay=float(valid[price].sum()),pnl=float(valid.gain.sum()),roi=float(valid.gain.sum()/valid[price].sum()),
                date_bootstrap95=np.quantile(roi,[.025,.975]).tolist() if len(groups)>1 else None,
                mean_model_edge=float(valid[edge].mean()) if edge in valid else None,
                mean_close_move=float(valid.close_move.mean()) if 'close_move' in valid and valid.close_move.notna().any() else None)

def main():
    ladder=read('ladder.csv.gz');total=len(ladder)
    for col in ['yes_bid','yes_ask','no_bid','no_ask','yes_bid_size','yes_ask_size','no_bid_size','no_ask_size','volume','threshold']:
        ladder[col]=pd.to_numeric(ladder[col],errors='coerce')
    ladder=prep(ladder,'fetched_at');ladder['start']=times(ladder.start_utc)
    ladder['date']=ladder['start'].dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    ladder['minutes_before']=(ladder['start']-ladder['at']).dt.total_seconds()/60
    ladder['spread']=ladder.yes_ask-ladder.yes_bid
    valid=(ladder.yes_bid>0)&(ladder.yes_ask<1)&(ladder.spread>=0)&ladder.status.isin(['active','open'])
    book=ladder[valid].copy()
    # The two ask sides are complements of the opposite bids. Never invent size.
    book['no_ask_size']=book.no_ask_size.fillna(book.yes_bid_size)
    book['no_bid_size']=book.no_bid_size.fillna(book.yes_ask_size)
    pre=book[book.minutes_before>0].copy()
    # Fixed-window representative snapshot: last capture 15-120 minutes before tip.
    windows=pre[pre.minutes_before.between(15,120)].sort_values('at').drop_duplicates(['ticker','date'],keep='last').copy()
    windows['yes_dollars']=windows.yes_ask*windows.yes_ask_size
    windows['no_dollars']=windows.no_ask*windows.no_ask_size
    windows['both_dollars']=windows.yes_dollars+windows.no_dollars
    per_series=[]
    for series,rs in windows.groupby('series'):
        daily=rs.groupby('date').both_dollars.sum()
        per_series.append(dict(series=series,markets=len(rs),days=len(daily),median_yes_dollars=float(rs.yes_dollars.median()),
            p90_yes_dollars=float(rs.yes_dollars.quantile(.9)),median_no_dollars=float(rs.no_dollars.median()),
            median_spread=float(rs.spread.median()),mean_daily_two_side_displayed_dollars=float(daily.mean()),
            max_daily_two_side_displayed_dollars=float(daily.max()),sized_fraction=float(rs.yes_ask_size.notna().mean())))
    csvout('capacity_by_series.csv',per_series)
    windows[['id','ticker','series','event_id','date','at','start','yes_bid','yes_ask','no_bid','no_ask','yes_ask_size','no_ask_size','yes_dollars','no_dollars','spread']].to_csv(HERE/'capacity_representatives.csv.gz',index=False)
    # Observed cumulative-contract-volume changes are turnover, not accessible edge.
    vols=ladder[(ladder.minutes_before>0)&ladder.volume.notna()].sort_values('at').copy()
    vg=vols.groupby(['ticker','date']).agg(first=('volume','first'),last=('volume','last'),n=('volume','size'))
    vg['delta']=(vg['last']-vg['first']).clip(lower=0)
    volume_daily=vg.reset_index().groupby('date').agg(contracts_observed=('delta','sum'),markets=('ticker','count'))
    volume_daily.to_csv(HERE/'observed_volume_daily.csv')
    inv=dict(total_ladder_rows=total,parseable_rows=len(ladder),valid_two_sided_rows=len(book),pregame_rows=len(pre),live_rows=int((book.minutes_before<=0).sum()),
             unique_tickers=int(ladder.ticker.nunique()),representative_markets=len(windows),series=len(per_series),days=int(windows.date.nunique()),
             first=str(ladder['at'].min()),last=str(ladder['at'].max()),median_spread=float(windows.spread.median()),
             median_yes_depth_dollars=float(windows.yes_dollars.median()),p90_yes_depth_dollars=float(windows.yes_dollars.quantile(.9)),
             median_no_depth_dollars=float(windows.no_dollars.median()),mean_daily_displayed_two_side_dollars=float(windows.groupby('date').both_dollars.sum().mean()),
             mean_observed_contracts_per_day=float(volume_daily.contracts_observed.mean()),full_depth_available=False,
             interpretation='Representative top levels, not a replenishment or fill estimate. YES and NO are alternative purchases, not double guaranteed capacity.')
    save('liquidity_summary.json',inv)
    print('liquidity',inv,flush=True)
    # First eligible own-model decision per exact event/name/stat/strike/side.
    picks=prep(read('picks.csv.gz'),'shown_at');picks['start']=times(picks.event_start)
    picks['p']=pd.to_numeric(picks.model_prob,errors='coerce')
    def own(r):
        try:meta=json.loads(r.entry_snapshot_json or '{}')
        except (ValueError,TypeError):return False
        return r.ranking_source not in ['paper_leads','paper:pinnacle_vs_dabble'] and isinstance(meta,dict) and meta.get('prob_source') in [None,'model']
    picks=picks[(picks['at']<picks.start)&picks.p.between(.001,.999)&~picks['flags'].str.contains('placed_in_game',regex=False)].copy()
    picks=picks[picks.apply(own,axis=1)]
    picks=picks[picks.market.str.startswith('PROP:')|picks.market.eq('TOTAL')].copy()
    picks['side']=picks.selection.str.lower().map({'over':'yes','more':'yes','yes':'yes','under':'no','less':'no','no':'no'})
    picks=picks[picks.side.notna()].copy()
    right=pre[pre.market.str.startswith('PROP:')|pre.market.eq('TOTAL')][KEY+['at','id','ticker','series','yes_bid','yes_ask','no_ask','yes_ask_size','no_ask_size']].rename(columns={'at':'quote_at','id':'snapshot_id'})
    merged=pd.merge_asof(picks.sort_values('at'),right.sort_values('quote_at'),left_on='at',right_on='quote_at',by=KEY,direction='backward',tolerance=pd.Timedelta(seconds=60))
    unmatched=int(merged.snapshot_id.isna().sum());matched=merged[merged.snapshot_id.notna()].copy()
    matched=matched.sort_values('at').drop_duplicates(KEY+['side'])
    matched['ask']=np.where(matched.side.eq('yes'),matched.yes_ask,matched.no_ask)
    matched['depth']=np.where(matched.side.eq('yes'),matched.yes_ask_size,matched.no_ask_size)
    matched=matched[matched.ask.between(.001,.999)&(matched.depth>0)].copy()
    matched['allin']=matched.ask.map(cost)
    matched['model_edge']=matched.p-matched.allin
    matched['y']=matched.result.map({'win':1,'loss':0})
    matched['date']=matched.start.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    closes=pre[pre.minutes_before.between(0,15,inclusive='right')].sort_values('at').drop_duplicates('ticker',keep='last')[['ticker','yes_bid','yes_ask','at']].rename(columns={'yes_bid':'close_bid','yes_ask':'close_ask','at':'close_at'})
    matched=matched.merge(closes,on='ticker',how='left')
    matched['close_mid']=(matched.close_bid+matched.close_ask)/2
    matched['close_move']=np.where(matched.side.eq('yes'),matched.close_mid-matched.ask,1-matched.close_mid-matched.ask)
    matched.loc[matched.close_at<=matched['at'],'close_move']=np.nan
    cols=['id','snapshot_id','ticker','event_id','league','market','player','line','selection','side','at','quote_at','start','date','p','ask','allin','model_edge','depth','y','close_move']
    matched[cols].to_csv(HERE/'matched_model_decisions.csv.gz',index=False)
    rows=[];capacity=[]
    for cutoff in [0,.01,.02,.05,.10]:
        rs=matched[matched.model_edge>=cutoff].copy()
        rows.append(dict(min_edge_per_contract=cutoff,**summary(rs)))
        # One selected side per market/day; avoid buying both sides or counting repeats.
        rs=rs.sort_values('model_edge',ascending=False).drop_duplicates(['ticker','date'])
        daily=(rs.ask*rs.depth).groupby(rs.date).sum()
        capacity.append(dict(min_model_edge=cutoff,markets=len(rs),days=len(daily),displayed_one_pass_dollars=float((rs.ask*rs.depth).sum()),
            dollars_per_observed_day=float(daily.sum()/max(1,windows.date.nunique())),median_market_dollars=float((rs.ask*rs.depth).median()) if len(rs) else None,
            validated_positive_edge_capacity=0))
    save('model_edge_summary.json',dict(unmatched_displays=unmatched,matched_unique=len(matched),quoted_freshness_seconds=60,rows=rows,capacity=capacity,
         note='Retrospective archived model versions; descriptive date bootstrap, no new blind holdout. Raw asserted edge is not proven edge. One contract counterfactual, exact quote <= decision within 60s.'))
    bytype=[]
    for k,rs in matched[matched.model_edge>=.02].groupby(['league','market','side']):bytype.append(dict(league=k[0],market=k[1],side=k[2],**summary(rs)))
    save('model_edge_types.json',bytype)
    print('model_matches',len(matched),rows,flush=True)
    # Maker improvement and subsequent-price touch. Touch is explicitly not a fill.
    # Fixed first window quote per ticker; next capture within 30m, still pregame.
    first=pre[pre.minutes_before.between(15,120)].sort_values('at').drop_duplicates('ticker',keep='first').copy()
    future=pre[['ticker','at','yes_ask','yes_bid']].rename(columns={'at':'next_at','yes_ask':'next_ask','yes_bid':'next_bid'})
    maker=pd.merge_asof(first.sort_values('at'),future.sort_values('next_at'),left_on='at',right_on='next_at',by='ticker',allow_exact_matches=False,direction='forward',tolerance=pd.Timedelta(minutes=30))
    maker['limit']=(maker.yes_bid+.01).round(4)
    maker=maker[(maker.limit<maker.yes_ask)&(maker.limit<1)&maker.next_at.notna()].copy()
    maker['touch']=maker.next_ask<=maker.limit
    maker['saving']=maker.yes_ask.map(cost)-maker.limit # zero maker fee scenario for NBA/NHL props
    maker['next_mid']=(maker.next_bid+maker.next_ask)/2
    maker['markout']=maker.next_mid-maker.limit
    makerout=dict(offered=len(maker),next_quote_touches=int(maker.touch.sum()),touch_rate=float(maker.touch.mean()) if len(maker) else None,
        mean_improvement_per_contract=float(maker.saving.mean()),median_improvement_per_contract=float(maker.saving.median()),
        touched_mean_next_mid_minus_limit=float(maker.loc[maker.touch,'markout'].mean()) if maker.touch.any() else None,
        next_capture_median_seconds=float((maker.next_at-maker['at']).dt.total_seconds().median()),fill_count_identified=False,
        note='One cent above bid, only strictly noncrossing offers; first following capture within 30 minutes. A later ask touch is an adverse-selection diagnostic, never a simulated fill. Fees vary by series.')
    save('maker_summary.json',makerout)
    maker[['id','ticker','series','event_id','at','yes_bid','yes_ask','limit','next_at','next_ask','next_bid','touch','saving','markout']].to_csv(HERE/'maker_observations.csv.gz',index=False)
    # Same exact prop/total strike, opposing sportsbook price, quotes <= book time.
    # Both source quote ages <=30s. Settlement rules and limits remain unverified.
    lines=prep(read('lines.csv.gz'),'fetched_at')
    lines=lines[(lines.source.ne('Kalshi'))&~lines.source.isin(['Dabble','Underdog'])&lines.selection.isin(['over','under'])].copy()
    lines['price']=pd.to_numeric(lines.price,errors='coerce')
    lines=lines[(lines.price>=100)|(lines.price<=-100)].copy()
    lines['implied']=np.where(lines.price>0,100/(lines.price+100),-lines.price/(-lines.price+100))
    lines['opposite_side']=np.where(lines.selection.eq('under'),'yes','no')
    arb=pd.merge_asof(lines.sort_values('at'),right.sort_values('quote_at'),left_on='at',right_on='quote_at',by=KEY,direction='backward',tolerance=pd.Timedelta(seconds=30))
    arb=arb[arb.ticker.notna()].copy()
    arb['ask']=np.where(arb.opposite_side.eq('yes'),arb.yes_ask,arb.no_ask)
    arb['depth']=np.where(arb.opposite_side.eq('yes'),arb.yes_ask_size,arb.no_ask_size)
    arb=arb[arb.ask.between(.001,.999)&(arb.depth>0)].copy()
    arb['combined_cost']=arb.ask.map(cost)+arb.implied
    arb['gross_locked_roi']=1/arb.combined_cost-1
    arb['date']=arb['at'].dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    candidates=arb[arb.gross_locked_roi>0].sort_values('at').drop_duplicates(['ticker','opposite_side','source','date'])
    save('arb_summary.json',dict(matched_rows=len(arb),candidates=len(candidates),markets=int(candidates.ticker.nunique()),dates=int(candidates.date.nunique()),
         median_candidate_roi=float(candidates.gross_locked_roi.median()) if len(candidates) else None,max_candidate_roi=float(candidates.gross_locked_roi.max()) if len(candidates) else None,
         executable_arbitrages_verified=0,note='Timestamp-matched apparent covers only. Different DNP/push/settlement rules, unknown sportsbook limits and non-atomic fills prevent an arbitrage claim.'))
    candidates[KEY+['id','snapshot_id','ticker','source','selection','price','at','quote_at','ask','depth','combined_cost','gross_locked_roi']].to_csv(HERE/'arb_candidates.csv.gz',index=False)
    # News rows repeat detector checks. Collapse by event/book/player/stat/side.
    news=read('news_lag.csv.gz');news['seconds']=pd.to_numeric(news.seconds,errors='coerce')
    moved=news[news.seconds.notna()].sort_values('seconds').drop_duplicates(['news_event_id','book','player','market','selection'])
    firstnews=moved.sort_values('seconds').drop_duplicates('news_event_id')
    save('news_summary.json',dict(check_rows=len(news),distinct_news=int(news.news_event_id.nunique()),moved_check_rows=int(news.seconds.notna().sum()),
         moved_unique_book_cells=len(moved),news_with_move=len(firstnews),median_first_detected_move_seconds=float(firstnews.seconds.median()),
         first_detected_move_p10_p90_seconds=firstnews.seconds.quantile([.1,.9]).tolist(),
         kalshi_moved_cells=int(moved.book.str.contains('Kalshi',case=False).sum()),estimated_executable_edge=None,identified_capacity=0,
         note='Detector lag uses sampling clocks and repeated/censored checks. It is not a tradable post-news stale window or evidence that Kalshi lagged an accessible news feed.'))
    # Auditable game-line inventory: retrospective closes cannot be pregame predictors.
    games=read('game_lines.csv.gz');games['family']=games.source.str.split(':').str[0]
    inventory=games.groupby(['sport','market','closing_status']).agg(rows=('event_key','size'),events=('event_key','nunique')).reset_index()
    inventory.to_csv(HERE/'game_line_inventory.csv',index=False)
    save('analysis_complete.json',dict(complete=True,model_rows=len(matched),maker_rows=len(maker),arb_candidates=len(candidates)))

if __name__=='__main__':main()
