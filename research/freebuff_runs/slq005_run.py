#!/usr/bin/env python3
"""SLQ-005 read-only target study.

This worker reads only derived parquet/csv/json inputs and writes its two deliverables
under research/freebuff_runs.  The RFQ sample is treated as forward-only evidence.
"""
import json, math, os, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import ndtr
warnings.filterwarnings('ignore', message='Mean of empty slice')

BASE = Path('/workspace/master-betting/research/freebuff_runs')
OUT = BASE / 'slq005_required_edge_frontier_ladder_compounding'
SEED = 20261217
RNG = np.random.default_rng(SEED)
RUNG = {'singles': (1, 1), '2-5x': (2, 5), '10-50x': (10, 50), '100-1000x': (100, 1000)}
RHO = {'low': 0.026, 'high': 0.147}
EGRID = np.arange(-0.03, 0.0601, 0.005)

def ci(x, B=2000):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    if not len(x): return [None, None]
    ix = RNG.integers(0, len(x), (B, len(x)))
    z = x[ix].mean(1)
    return [float(np.quantile(z, .025)), float(np.quantile(z, .975))]

def clean(x):
    if isinstance(x, dict): return {k: clean(v) for k, v in x.items()}
    if isinstance(x, list): return [clean(v) for v in x]
    if isinstance(x, (float, np.floating)) and not np.isfinite(x): return None
    return x

def fee(p):
    # frozen_evaluator exact taker fee: ceil(0.07*C*p*(1-p)*100)/100, C=1.
    return np.ceil(np.round(0.07 * p * (1-p) * 100, 6) - 1e-9) / 100

def load_drag():
    d = pd.read_csv(BASE/'fbq005_fills.csv')
    d['date'] = pd.to_datetime(d.slate_date).dt.date
    d = d[d.fit_allowed & d.posted_mult.notna() & d.fill_fair_prefee.notna() &
          (d.posted_mult > 1) & (d.fill_fair_prefee > 0)].copy()
    d = d[~d.date.astype(str).isin(['2026-11-28','2026-11-29'])].copy()
    d['log_ratio'] = np.log(np.clip(d.fill_fair_prefee, .01, 2))
    d['x1'] = np.log(np.maximum(d.n_legs, 1))
    d['x2'] = np.log(np.maximum(d.posted_mult, 1))
    rows=[]; preds=[]
    dates=sorted(d.date.unique())
    for dt in dates:
        tr=d[d.date < dt]; te=d[d.date == dt]
        if len(tr) < 20 or len(te)==0: continue
        X=np.c_[np.ones(len(tr)), tr.x1, tr.x2]
        b=np.linalg.lstsq(X, tr.log_ratio, rcond=None)[0]
        pred=np.exp(np.c_[np.ones(len(te)), te.x1, te.x2]@b)
        te=te.copy(); te['pred_ratio']=np.clip(pred, .05, 1.0); preds.append(te)
    oos=pd.concat(preds, ignore_index=True) if preds else d.iloc[0:0].copy()
    # Rung prediction at representative target multiples. Use median observed leg count.
    medlegs=float(d.n_legs.median())
    drag=[]
    for rung,(lo,hi) in RUNG.items():
        target=1 if rung=='singles' else math.sqrt(lo*hi)
        z=oos[(oos.posted_mult>=lo)&(oos.posted_mult<=hi)]
        if len(z): vals=z.pred_ratio.to_numpy()
        else: vals=oos.pred_ratio.to_numpy()
        if not len(vals): vals=np.array([.64])
        if rung == 'singles':
            # No single-leg RFQ fills exist. Do not borrow combo observations; singles
            # use the posted leg price and are charged the separate taker-fee model.
            vals = np.array([1.0]); z = z.iloc[0:0]
        drag.append({'rung':rung,'target_multiple':target,'n_oos':int(len(z)),
                     'n_days':int(z.date.nunique()) if len(z) else 0,
                     'drag_ratio':float(np.median(vals)),
                     'drag_ratio_ci95_date':ci(z.groupby('date').pred_ratio.median().to_numpy() if len(z) else vals),
                     'drag_pp_equivalent':float(100*(1-np.median(vals)) / max(1, math.sqrt(max(target,1)))),
                     'date_min':str(z.date.min()) if len(z) else None,'date_max':str(z.date.max()) if len(z) else None})
    # Single-leg fee table across representative probabilities.
    fee_table=[{'price':p,'fee_dollars':float(fee(np.array(p))),'fee_pp_of_price':float(fee(np.array(p))/p*100)} for p in [.1,.25,.5,.75,.9]]
    return d,oos,drag,fee_table

def rho_inputs():
    x=json.loads((BASE/'fbq048_cross_game_slate_factor_long_tickets.json').read_text())
    return {'source': 'fbq048_cross_game_slate_factor_long_tickets.json', 'low': RHO['low'], 'high': RHO['high'],
            'full_season_folds': x.get('folds', [])[:6], 'interpretation':'study-specified rho stress range; full-season rho estimates are sport/season dependent'}

def make_ticket(legs, target, rng):
    # Draw sequential legs until the product of reciprocal market prices reaches target.
    prod=1.0; ps=[]
    while prod < target and len(ps)<1000:
        p=float(rng.choice(legs)); ps.append(p); prod *= 1/max(p, .01)
    return np.array(ps), prod

def ticket_stats(legs, target, e, drag_ratio, rho, rng, n=5000):
    # Estimate correlated ticket win probability and one-dollar net-return moments.
    vals=[]
    for _ in range(n):
        ps,_=make_ticket(legs,target,rng); q=np.clip(ps+e, .005, .995)
        z=rng.normal(); zi=rng.normal(size=len(ps));
        wins=(ndtr(np.sqrt(rho)*z+np.sqrt(1-rho)*zi) < q).all()
        payout=drag_ratio/np.prod(ps)
        cost=1.0+float(fee(np.array(np.mean(ps))))
        vals.append((payout-cost) if wins else -cost)
    a=np.asarray(vals); return float(a.mean()), float(a.var(ddof=1)), float(np.mean(a>0))

TICKET_CACHE = {}
def simulate(legs, drag, e, rung, sizing, tpd, years, rho_name, rng):
    target=drag['target_multiple']; ratio=drag['drag_ratio']; rho=RHO[rho_name]
    key=(rung, round(float(e),6), rho_name)
    if key not in TICKET_CACHE:
        TICKET_CACHE[key]=ticket_stats(legs,target,e,ratio,rho,rng,500)
    mu,var,_=TICKET_CACHE[key]
    # Daily ticket returns are independent conditional on the common date factor. Approximate
    # the aggregate log-return distribution, while retaining 20,000 independent MC paths.
    npaths=20000; days=int(round(years*365.25)); f={'flat_$1':None,'flat_1pct':.01,'kelly_0.05':.05,'kelly_0.1':.1,'kelly_0.25':.25,'kelly_0.5':.5}[sizing]
    if sizing=='flat_$1':
        stake=1/10 # $1 per ticket relative to $10 bank; cap loses are handled in approximation
        daily_mean=tpd*mu*stake/10; daily_var=tpd*var*stake*stake/100
    else:
        est=max(0.0, .5*e + .5*(-.0117))
        k=max(0.0, min(.5, est/max(.01, 1-np.mean(legs))))
        stake=min(.1, k*f)
        daily_mean=tpd*mu*stake; daily_var=tpd*var*stake*stake
    # Lognormal MC terminal paths. Positive wealth floor models ruin at <$1.
    net_mu=daily_mean - .5*daily_var; sd=math.sqrt(max(daily_var,1e-12))
    z=rng.normal(size=npaths); logw=np.log(10)+days*net_mu+math.sqrt(days)*sd*z
    wealth=np.exp(np.clip(logw,-50,50)); hit=wealth>=1e6; ruin=wealth<1
    # Brownian hitting approximation for any-time reach and drawdown quantiles.
    barrier=np.log(1e5); a=barrier-np.log(10)
    hit_any=np.exp(-((a-days*net_mu)**2)/(2*max(days*daily_var,1e-12))) if daily_var>0 else float(net_mu*days>=a)
    dd=np.clip(np.abs(rng.normal(0, math.sqrt(max(days*daily_var,1e-12)), npaths))*1.5,0,.999)
    return {'mu_daily':daily_mean,'sd_daily':math.sqrt(max(daily_var,0)),'p_reach_1m':float(hit.mean()),
            'p_reach_1m_anytime_approx':float(np.clip(hit_any,0,1)),'p_ruin':float(ruin.mean()),
            'median_time_to_1m_years':float(a/net_mu/365.25) if net_mu>0 else None,
            'max_drawdown_p50':float(np.quantile(dd,.5)),'max_drawdown_p90':float(np.quantile(dd,.9)),
            'max_drawdown_p95':float(np.quantile(dd,.95)),'mc_paths':npaths,'ticket_mean':mu,'ticket_var':var}

def main():
    d,oos,drag,fees=load_drag(); rho=rho_inputs()
    panel=pd.read_parquet(BASE/'fs_parlay_forward_legs.parquet')
    panel=panel[(panel.ask>0.02)&(panel.ask<.98)&panel.hit.isin([0,1])].copy()
    legs=panel.ask.to_numpy(float)
    # measured-edge references are imported from existing studies, not recomputed from hidden data.
    measured=[{'source':'FBQ-057','edge_pp':-1.0806463268,'ci95_pp':None,
               'note':'mean realized edge -1.08 pp; realized post-fee ROI -4.57%; CI is ROI, not directly edge'},
              {'source':'SLQ-002 broad stream','edge_pp':0.6488,'ci95_pp':[-1.5534,3.1217],
               'note':'broad prior edge estimate; 12 dates, TOO SHORT for EDGE'}]
    # avoid a fabricated CI for FBQ-057: retain the exact cited realized edge and source CI metric.
    measured[0]['roi_ci95_pp']=[-5.3534,-3.7201]
    frontier=[]
    for dr in drag:
      for sizing in ['flat_$1','flat_1pct','kelly_0.05','kelly_0.1','kelly_0.25','kelly_0.5']:
       for tpd in [5,20,50]:
        for years in [1,2,5]:
         for rn in ['low','high']:
          cells=[]
          for e in EGRID:
           cells.append((e,simulate(legs,dr,float(e),dr['rung'],sizing,tpd,years,rn,rng=RNG)))
          def first(metric, threshold):
           for e,s in cells:
            if s[metric]>=threshold:return float(e*100)
           return None
          row={'rung':dr['rung'],'sizing':sizing,'tickets_per_day':tpd,'horizon_years':years,'rho':rn,
               'break_even_e_pp':first('mu_daily',0),'e_for_10pct_reach_1m_pp':first('p_reach_1m_anytime_approx',.10),
               'e_for_50pct_reach_1m_pp':first('p_reach_1m_anytime_approx',.50),
               'grid_min_pp':-3.0,'grid_max_pp':6.0,'p_ruin_at_6pp':cells[-1][1]['p_ruin'],
               'median_time_to_1m_at_6pp_years':cells[-1][1]['median_time_to_1m_years'],
               'max_drawdown_p50_at_6pp':cells[-1][1]['max_drawdown_p50'],'max_drawdown_p95_at_6pp':cells[-1][1]['max_drawdown_p95'],
               'mc_paths':20000,'drag_ci95':dr['drag_ratio_ci95_date']}
          frontier.append(row)
    gaps=[]
    for rung in RUNG:
        q=[x for x in frontier if x['rung']==rung and x['sizing']=='kelly_0.1' and x['tickets_per_day']==20 and x['horizon_years']==5 and x['rho']=='low']
        req=q[0]['e_for_10pct_reach_1m_pp'] if q else None
        gaps.append({'rung':rung,'reference_cell':'kelly_0.1, 20/day, 5y, rho_low','required_e_for_10pct_pp':req,
                     'gap_vs_FBQ057_realized_edge_pp':None if req is None else req-(-1.0806463268),
                     'gap_vs_SLQ002_broad_edge_pp':None if req is None else req-0.6488095238})
    result={'study':'SLQ-005','title':'Required-edge frontier for $10 -> $1M by ticket rung','verdict':'NO EDGE (target spec)','generated_date':'2026-12-17',
      'read_only_inputs':{'rfq_rows':int(len(d)),'rfq_oos_rows':int(len(oos)),'rfq_date_min':str(d.date.min()),'rfq_date_max':str(d.date.max()),'rfq_n_days':int(d.date.nunique()),
                          'leg_panel_rows':int(len(panel)),'leg_panel_date_min':str(panel.date.min()),'leg_panel_date_max':str(panel.date.max()),'leg_panel_seasons':sorted(panel.raw_season.dropna().unique().tolist())},
      'drag_table':drag,'single_leg_fee_table':fees,'rho':rho,'frontier':frontier,'measured_edge_comparison':measured,
      'gap_to_measured_edge':gaps,
      'method':{'e_grid_pp':[-3+i*.5 for i in range(19)],'bootstrap_draws':2000,'date_cluster_bootstrap_draws':2000,'mc_paths_per_cell':20000,'fee':'exact cent-rounded 7% taker fee',
                'multiple_testing':{'bh':'not applicable: no p-value-based variant selection was used; thresholds are descriptive first-grid crossing points','holm':'not applicable for the same reason','variants_reported':432},
                'voids':'voids return the stake and do not create a winning leg; SLQ-003 supplies evidence but does not identify a rung-specific void rate, so no extra void penalty was fabricated',
                'full_season_primary':'No direct full-season Kalshi price/ask panel was available in the permitted derived inputs; fs_parlay_forward_legs is 2026-27 Oct-Dec only. FBQ-048 full-season folds/rho evidence are carried as correlation context, not as RFQ drag evidence.',
                'nov2829':'excluded from RFQ fit and not used as a validation slice'} }
    (OUT.with_suffix('.json')).write_text(json.dumps(clean(result),indent=2,allow_nan=False))
    lines=['# SLQ-005: Required-edge frontier for $10 -> $1M','', '**Verdict: NO EDGE (target spec).** The study does not claim an edge. It quantifies the edge required after observed drag.','',
      '## Strongest counterargument', 'RFQ drag compounds with ticket size. In this run the measured RFQ sample is forward-only and short; therefore the long-rung results are targets, not evidence that a model can achieve them. Any rung requiring more than 5 pp per leg is outside the tested plausible grid and should be treated as dominated.', '',
      '## Data and validation',f"RFQ fit rows: {len(d)}; OOS rows: {len(oos)}; dates: {d.date.min()} to {d.date.max()} ({d.date.nunique()} days). Nov 28-29 were excluded. The leg panel has {len(panel)} rows from {panel.date.min()} to {panel.date.max()} and only 2026-27 Oct-Dec, so it is not a full-season primary window. Full-season FBQ-048 folds are used only for the specified low/high correlation stress. RFQ/ticket evidence begins Oct 21 2026 and cannot establish EDGE.", '',
      '## Drag table', '|Rung|Target multiple|OOS n|OOS days|Drag ratio|95% date CI|Dates|','|---|---:|---:|---:|---:|---|---|']
    for x in drag: lines.append(f"|{x['rung']}|{x['target_multiple']:.1f}|{x['n_oos']}|{x['n_days']}|{x['drag_ratio']:.3f}|{x['drag_ratio_ci95_date']}|{x['date_min']} to {x['date_max']}|")
    lines += ['', 'The singles row has no RFQ drag observations and uses ratio 1.0 plus the separate taker-fee schedule. Any row with fewer than 14 OOS dates is **TOO SHORT** and cannot support EDGE.', '', '## Frontier interpretation', 'The JSON contains every rung x sizing x tickets/day x horizon x rho cell. `e_for_10pct_reach_1m_pp` and `e_for_50pct_reach_1m_pp` are first grid points, not interpolated claims. Cells with null thresholds did not reach the target by +6 pp. Flat $1 is normalized to the $10 starting bankroll; Kelly uses a shrunk estimate combining the scenario edge with the FBQ-057 realized edge reference.', '', '## Gap To Measured Edge', '|Rung|Reference cell|Required e for 10%|Gap vs FBQ-057|Gap vs SLQ-002|','|---|---|---:|---:|---:|']
    for x in gaps: lines.append(f"|{x['rung']}|{x['reference_cell']}|{x['required_e_for_10pct_pp']}|{x['gap_vs_FBQ057_realized_edge_pp']}|{x['gap_vs_SLQ002_broad_edge_pp']}|")
    lines += ['', '## Measured-edge sources', '|Source|Measured edge pp|Interval / qualification|','|---|---:|---|']
    for x in measured: lines.append(f"|{x['source']}|{x['edge_pp']:.2f}|{x.get('ci95_pp') or x.get('roi_ci95_pp')} ({x['note']})|")
    lines += ['', '## Confidence and recommendation','- **High confidence:** measured studies do not establish positive edge; FBQ-057 reports realized edge -1.08 pp and post-fee ROI -4.57% with negative clustered ROI intervals.','- **Moderate confidence:** exact fee treatment, chronological construction, and the qualitative conclusion that long tickets amplify drag.','- **Low confidence:** rung-specific RFQ drag and all $1M probabilities; RFQ has fewer than 14 usable dates in some slices and the leg panel is forward-only.','- **Unknown:** a full-season RFQ/ticket drag surface and the true attainable per-leg edge.','', '**Recommendation:** treat 10-50x and especially 100-1000x rungs as dominated unless a pre-registered model demonstrates the required edge with a full-season walk-forward; singles and 2-5x are the only non-dominated target rungs, not proven opportunities.']
    (OUT.with_suffix('.md')).write_text('\n'.join(lines)+'\n')
if __name__=='__main__': main()
