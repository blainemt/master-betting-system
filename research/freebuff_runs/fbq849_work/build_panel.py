import json, re, os, math
import pandas as pd, numpy as np
from collections import Counter, defaultdict

ROOT='/workspace/master-betting'
WORK=ROOT+'/research/freebuff_runs/fbq849_work'
legs=pd.read_parquet(WORK+'/legs_parsed.parquet')
combo=pd.read_parquet(WORK+'/combo_meta.parquet')
tick=set(legs.ticker)
rows=[json.loads(l) for l in open(ROOT+'/data/real_kalshi_combos.jsonl') if l.strip()]
per=defaultdict(list)
for r in rows:
    k=r.get('ticker') or r.get('market_ticker')
    if k in tick: per[k].append(r)

def parse_ts(v):
    if v is None: return None
    s=str(v)
    if not s or s=='None': return None
    try:
        t=pd.Timestamp(s)
        if t.tzinfo is None:
            t=t.tz_localize('UTC')
        return t
    except Exception:
        return None

def rec_fill(r):
    """Return dict of original-fill info if row is an original fill record."""
    ev=str(r.get('event') or '')
    if ev in ('close','settlement','missed_legs_final_regrade','leg_grades_update','leg_grades','ev_correction','correction','fill_reconciliation','ticket_dead_unsettled'):
        return None
    if r.get('row_type'): return None
    contracts=r.get('contracts') or (r.get('size') if r.get('size') else None)
    # size is leg count for some records, skip size unless no other
    price=None; src=None
    if r.get('yes_price') is not None:
        price=float(r['yes_price']); src='yes_price'
    elif r.get('fill_yes_price') is not None:
        price=float(r['fill_yes_price']); src='fill_yes_price'
    elif r.get('cost') is not None and r.get('contracts'):
        try:
            price=float(r['cost'])/float(r['contracts']); src='cost/contracts'
        except Exception: pass
    elif r.get('fills'):
        fills=r['fills']; tot=0.0; c=0.0; fee=0.0
        try:
            for f in fills:
                cnt=float(f.get('count_fp') or 0)
                if cnt<=0: continue
                side=f.get('outcome_side') or f.get('side')
                if side=='no':
                    pr=float(f.get('no_price_dollars') or 0)
                else:
                    pr=float(f.get('yes_price_dollars') or 0)
                tot+=cnt*pr; c+=cnt; fee+=float(f.get('fee_cost') or 0)
            if c>0:
                price=tot/c; src='fills'
                contracts=contracts or c
                r=dict(r); r['_fills_c']=c; r['_fills_cost']=tot; r['_fills_fee']=fee
        except Exception: pass
    if price is None or price<=0: return None
    if contracts is not None and float(contracts)<=0:
        contracts=None
    ts=None
    for f in ['fill_ts_utc','placed_at','ts_pt','executed_ts','placed_pt','fill_pt','ledgered_at']:
        ts=parse_ts(r.get(f))
        if ts is not None: break
    if ts is None and r.get('date'):
        ts=parse_ts(str(r.get('date')) + ' 12:00:00')
    if ts is None and r.get('fills'):
        try: ts=parse_ts(r['fills'][0].get('created_time'))
        except Exception: pass
    fee=r.get('fee', r.get('fees'))
    if fee is None and r.get('_fills_fee'): fee=r['_fills_fee']
    cost=r.get('cost', r.get('_fills_cost'))
    stake=r.get('stake', r.get('stake_allin', r.get('total_cost')))
    return dict(src=src, price=price, contracts=(float(contracts) if contracts is not None else np.nan),
                cost=(float(cost) if cost is not None else np.nan),
                fee=(float(fee) if fee is not None else np.nan),
                stake=(float(stake) if stake is not None else np.nan),
                ts=ts, event=ev, side=r.get('side'), row=r)

# collect per ticker all candidate original fills
out=[]
for k in sorted(tick):
    cands=[]
    for r in per.get(k,[]):
        d=rec_fill(r)
        if d is not None:
            cands.append(d)
    # choose: prefer candidates with contracts>0 and complete cost/fee; largest contracts; else max stake
    good=[c for c in cands if np.isfinite(c['contracts']) and c['contracts']>0]
    pool=good if good else cands
    # aggregate by fills: if multiple original fill records likely add-ons -> volume-weighted price
    chosen=None
    if pool:
        # if multiple candidates with price, weight by contracts
        w=sum(c['contracts'] for c in pool if np.isfinite(c['contracts']))
        if w>0:
            price=sum(c['price']*c['contracts'] for c in pool if np.isfinite(c['contracts']))/w
            contracts=w
            cost=sum((c['cost'] if np.isfinite(c['cost']) else 0) for c in pool)
            fee=sum((c['fee'] if np.isfinite(c['fee']) else 0) for c in pool)
            stake=sum((c['stake'] if np.isfinite(c['stake']) else 0) for c in pool)
            # earliest ts
            tss=[c['ts'] for c in pool if c['ts'] is not None]
            chosen=dict(price=price, contracts=contracts, cost=cost, fee=fee, stake=stake,
                        ts=min(tss) if tss else None, src='+'.join(sorted(set(c['src'] for c in pool))),
                        n_fill_recs=len(pool), event='|'.join(sorted(set(c['event'] for c in pool))))
        else:
            c=pool[0]
            chosen=dict(price=c['price'], contracts=c['contracts'], cost=c['cost'], fee=c['fee'], stake=c['stake'],
                        ts=c['ts'], src=c['src'], n_fill_recs=1, event=c['event'])
    # fallback timestamps from any row
    ts_any=None
    for r in per.get(k,[]):
        for f in ['fill_ts_utc','placed_at','ts_pt','executed_ts','placed_pt','fill_pt','settled_time']:
            t=parse_ts(r.get(f))
            if t is not None: ts_any=t; break
        if ts_any is not None: break
    out.append(dict(ticker=k,
        fill_price=chosen['price'] if chosen else np.nan,
        fill_src=chosen['src'] if chosen else None,
        fill_contracts=chosen['contracts'] if chosen else np.nan,
        fill_cost=chosen['cost'] if chosen else np.nan,
        fill_fee_actual=chosen['fee'] if chosen else np.nan,
        fill_stake=chosen['stake'] if chosen else np.nan,
        fill_ts=chosen['ts'] if (chosen and chosen['ts'] is not None) else ts_any,
        n_fill_recs=chosen['n_fill_recs'] if chosen else 0,
        fill_event=chosen['event'] if chosen else None,
        has_close=any(str(r.get('event') or '')=='close' for r in per.get(k,[])),
    ))
fill=pd.DataFrame(out)
fill['fill_ts_utc']=pd.to_datetime(fill.fill_ts, utc=True, errors='coerce')
fill['fill_date_et']=fill.fill_ts_utc.dt.tz_convert('America/New_York').dt.date.astype(str)
fill.loc[fill.fill_date_et=='NaT','fill_date_et']=np.nan

panel=combo.merge(fill, on='ticker', how='left')
# Apply ET-date clamp and compute metrics
panel['fill_date_et']=panel['fill_date_et'].replace('NaT', np.nan)
# fill date fallback: game date min if missing
panel['date_et_use']=panel['fill_date_et'].fillna(panel['game_date_min'])
# fee (mandated per-contract ceil cent) on combo price
panel['fee_mandated']=np.ceil(0.07*panel['fill_price']*(1-panel['fill_price'])*100-1e-12)/100
panel['allin_mandated']=panel['fill_price']+panel['fee_mandated']
panel['allin_actual']=np.where(np.isfinite(panel['fill_fee_actual'])&np.isfinite(panel['fill_contracts'])&(panel['fill_contracts']>0),
                               panel['fill_price']+panel['fill_fee_actual']/panel['fill_contracts'], np.nan)
panel['markup']=panel['fill_price']/panel['prod_ask']
panel['markup_allin_mandated']=panel['allin_mandated']/panel['prod_ask']
panel['markup_allin_actual']=panel['allin_actual']/panel['prod_ask']
panel['realized_ratio']=panel['all_hit']/panel['prod_ask']

# legs-level aggregates for singles comparison
leg_rows=[]
for tk, g in legs.groupby('ticker'):
    ask=g.side_ask.values.astype(float)
    hit=(g.outcome=='hit').astype(float).values
    outm=g.outcome.values
    settled_legs=bool(pd.Series(outm).isin(['hit','miss']).all())
    complete_ask=bool(np.isfinite(ask).all())
    if complete_ask:
        fee_l=np.ceil(0.07*ask*(1-ask)*100-1e-12)/100
        allin_l=ask+fee_l
        leg_rows.append(dict(ticker=tk,
            n_legs=len(g),
            singles_ask_sum=float(ask.sum()),
            singles_allin_sum=float(allin_l.sum()),
            singles_fee_sum=float(fee_l.sum()),
            singles_hit_sum=float(hit.sum()) if settled_legs else np.nan,
            singles_roi=(float(hit.sum()-allin_l.sum())/float(allin_l.sum())) if settled_legs else np.nan,
            mean_leg_ask=float(ask.mean()),
            min_leg_ask=float(ask.min()),
            max_leg_ask=float(ask.max()),
            std_leg_ask=float(ask.std()),
            n_distinct_series=int(g.series.nunique()),
            n_prop_legs=int(g.series.isin({'KXNBAPTS','KXNBAREB','KXNBA3PT','KXNBAAST','KXNBAPRA','KXNBASTL','KXNBABLK','KXNBASTOCK','KXNBA2DPROT','KXNBAPTSPROT','KXNBAREBPROT','KXNBA3PTPROT','KXNBAASTPROT','KXNBAPRAPROT','KXNHLPTS','KXNHLGOAL','KXNHLAST','KXNFLPASSYDS','KXNFLRECYDS','KXNFLRSHYDS','KXNFLREC','KXNFLTD','KXNFLPASSCOMP','KXNFLPASSINT','KXNFLPASSTDS','KXNFLRRYDS','KXNFLPASSYDSPROT','KXNFLRECYDSPROT','KXNFLRSHYDSPROT','KXNFLRECPROT','KXNFLTDPROT','KXNFLPASSTDSPROT'}).sum()),
        ))
leg_agg=pd.DataFrame(leg_rows)
panel=panel.merge(leg_agg, on='ticker', how='left')
panel.to_parquet(WORK+'/combo_fill_panel.parquet', index=False)
print('panel rows', len(panel))
print('has fill price', int(panel.fill_price.notna().sum()), 'complete_ask', int(panel.complete_ask.sum()),
      'settled', int(panel.settled.sum()), 'fill+ask+settled', int((panel.fill_price.notna()&panel.complete_ask&panel.settled).sum()))
core=panel[panel.fill_price.notna()&panel.complete_ask&panel.settled].copy()
print('core rows', len(core), 'dates', core.date_et_use.nunique(), 'date range', core.date_et_use.min(), core.date_et_use.max())
print('fill src', panel.fill_src.value_counts(dropna=False).to_dict())
print('price quantiles', core.fill_price.quantile([0,.01,.05,.25,.5,.75,.95,.99,1]).round(5).to_dict())
print('markup quantiles', core.markup.quantile([0,.01,.05,.25,.5,.75,.95,.99,1]).round(4).to_dict())
print('realized_ratio describe', core.realized_ratio.describe().round(4).to_dict())
print('all_hit rate', core.all_hit.mean(), 'prod_ask mean', core.prod_ask.mean())
print('primary class counts core:', core.primary_class.value_counts().to_dict())
print('has_close count', int(core.has_close.sum()))
print('fill_date_et month', pd.to_datetime(core.date_et_use).dt.to_period('M').value_counts().sort_index().to_dict())
