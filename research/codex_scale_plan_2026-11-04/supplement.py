"""Component CLV proxies, ROI capacity bands and empirical variance.

Exact combo CLV remains unavailable: component marks are not joint combo quotes.
"""
import json
import math
from collections import Counter
import numpy as np
import pandas as pd
from common import HERE, ROOT, load, save, csvout, stamp, cost

def main():
    ladder=pd.read_csv(HERE/'ladder.csv.gz',usecols=['id','ticker','start_utc','yes_bid','yes_ask','fetched_at','yes_ask_size'],low_memory=False)
    ladder['at']=pd.to_datetime(ladder.fetched_at,utc=True,errors='coerce',format='mixed')
    ladder['start']=pd.to_datetime(ladder.start_utc,utc=True,errors='coerce',format='mixed')
    for c in ['yes_bid','yes_ask','yes_ask_size']:ladder[c]=pd.to_numeric(ladder[c],errors='coerce')
    valid=ladder[ladder.yes_bid.between(.001,.999)&ladder.yes_ask.between(.001,.999)&(ladder.yes_bid<=ladder.yes_ask)].copy()
    mins=(valid['start']-valid['at']).dt.total_seconds()/60
    close=valid[mins.between(0,15,inclusive='right')].sort_values('at').drop_duplicates('ticker',keep='last').set_index('ticker')
    ts={t['id']:t for t in load('kalshi_tickets.json')};rows=[]
    for leg in load('kalshi_legs.json.gz'):
        t=ts[leg['ticket']];c=close.loc[leg['ticker']] if leg['ticker'] in close.index else None
        at=stamp(t.get('placed_at'));ask=leg.get('ask')
        row=dict(ticket=leg['ticket'],ticker=leg['ticker'],side=leg['side'],entry_display_ask=ask,placed_at=t.get('placed_at'),
                 close_snapshot_id=None,close_at=None,component_mid_move=None,component_executable_bid_move=None,status='missing qualified close or entry time/price')
        if c is not None and at is not None and ask is not None and c['at'].timestamp()>at:
            mid=(c.yes_bid+c.yes_ask)/2
            selected_mid=mid if leg['side']=='yes' else 1-mid
            executable_bid=c.yes_bid if leg['side']=='yes' else 1-c.yes_ask
            row.update(close_snapshot_id=int(c.id),close_at=str(c['at']),component_mid_move=selected_mid-float(ask),
                       component_executable_bid_move=executable_bid-float(ask),status='display-to-close component proxy; not actual combo CLV')
        rows.append(row)
    csvout('real_leg_clv_proxies.csv',rows)
    known=[r for r in rows if r['component_mid_move'] is not None]
    distinct={(r['ticker'],r['side']):r for r in known}
    save('clv_coverage.json',dict(real_ticket_clv_available=0,real_ticket_count=len(ts),component_appearance_proxies=len(known),
        component_appearances=len(rows),distinct_component_proxies=len(distinct),
        mean_distinct_component_mid_move=float(np.mean([r['component_mid_move'] for r in distinct.values()])) if distinct else None,
        note='Pregame last valid native bid/ask within 15 minutes before actual start, after placement. Entries use saved displayed component asks. No independence/product reconstruction of combo CLV. Dabble actual CLV unavailable for every archived slip.'))
    matched=pd.read_csv(HERE/'matched_model_decisions.csv.gz')
    matched['model_roi']=matched.p/matched.allin-1
    capacity=[]
    for floor in [.01,.03,.05,.10]:
        rs=matched[matched.model_roi>=floor].sort_values('model_roi',ascending=False).drop_duplicates(['ticker','date'])
        for label,group in [('ALL',rs),*list(rs.groupby('league'))]:
            dollars=group.ask*group.depth
            capacity.append(dict(min_asserted_net_roi=floor,league=label,market_days=len(group),
                displayed_one_pass_dollars=float(dollars.sum()),per_nine_observed_event_days=float(dollars.sum()/9),
                median_market_dollars=float(dollars.median()) if len(group) else None,proven_positive_edge_dollars=0))
    csvout('capacity_by_roi.csv',capacity)
    reps=pd.read_csv(HERE/'capacity_representatives.csv.gz');stakefit=[]
    for series,g in reps.groupby('series'):
        for stake in [1000,10000,100000]:
            stakefit.append(dict(series=series,stake=stake,markets=len(g),yes_top_covers_stake_fraction=float((g.yes_dollars>=stake).mean()),
                  no_top_covers_stake_fraction=float((g.no_dollars>=stake).mean()),median_yes_fraction_of_stake=float(np.minimum(g.yes_dollars/stake,1).median())))
    csvout('stake_liquidity_fit.csv',stakefit)
    live=valid[(valid['at']>=valid['start'])&valid.ticker.str.startswith('KXNBAREB-')].sort_values('at')
    save('live_rebound_book_summary.json',dict(rows=len(live),tickers=int(live.ticker.nunique()),
         latest_per_ticker_median_ask=float(live.drop_duplicates('ticker',keep='last').yes_ask.median()) if len(live) else None,
         quoted_under_90_rows=int((live.yes_ask<=.9).sum()),synchronized_fixed_rule_candidates=0,
         note='Live means at/after scheduled start; exact PBP clock, first-state policy, lineup and score linkage absent. No measured rule-specific capacity or ROI.'))
    # Retention uses actual price divided into product of displayed asks, not EV.
    pricing=[]
    old=json.load(__import__('gzip').open(ROOT/'research/codex_parlay_strategy_2026-11-04/tickets.json.gz','rt'))
    legmap={t['id']:t['legs'] for t in old}
    full=load('kalshi_legs.json.gz')
    for t in ts.values():
        if t['payout_retention'] is None:continue
        games=Counter(l['ticker'].split('-')[1] for l in full if l['ticket']==t['id'])
        pricing.append(dict(id=t['id'],legs=t['legs'],retention=t['payout_retention'],max_same_game=max(games.values()),
             allin_multiple=t['contracts']/t['stake'] if t.get('contracts') and t.get('stake') else None,
             stake=t['stake'],pnl=t['pnl']))
    save('parlay_pricing.json',dict(rows=pricing,n=len(pricing),median_retention=float(np.median([r['retention'] for r in pricing])),
        min_max_retention=[min(r['retention'] for r in pricing),max(r['retention'] for r in pricing)],
        max_observed_stake=max(t['stake'] for t in ts.values()),
        note='Acceptance-selected records and nonsynchronized component quotes; no causal maker discount estimate or unfilled RFQ capacity.'))
    # Empirical archived return distributions, with the seven-date block as unit.
    empirical=[]
    for cutoff in [0,.02,.05]:
        rs=matched[(matched.model_edge>=cutoff)&matched.y.isin([0,1])].copy()
        ret=rs.y/rs.allin-1
        empirical.append(dict(population='one-contract own-model matched paper replay',cutoff=cutoff,n=len(rs),dates=int(rs.date.nunique()),
             mean_unweighted_return=float(ret.mean()),return_variance=float(ret.var(ddof=1)),stake_weighted_roi=float((rs.y-rs.allin).sum()/rs.allin.sum())))
    trows=list(ts.values());ret=np.array([t['pnl']/t['stake'] for t in trows])
    empirical.append(dict(population='all actual Kalshi tickets',n=len(trows),mean_unweighted_return=float(ret.mean()),return_variance=float(ret.var(ddof=1)),stake_weighted_roi=sum(t['pnl'] for t in trows)/sum(t['stake'] for t in trows)))
    save('empirical_variance.json',empirical)
    save('supplement_complete.json',dict(complete=True))

if __name__=='__main__':main()
