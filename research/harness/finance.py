"""Offline settlement only. Exact captured asks; no RFQ/order/network code."""
from decimal import Decimal, ROUND_CEILING
import math
import numpy as np
from .core import block_ci, wilson


def kalshi_fee(price,contracts=1,*,multiplier=None,role='taker',effective='2026-07-07'):
 """Official July 7 schedule: round TOTAL position cost + fee to centicent.

 Caller must supply the effective series multiplier; never infer maker fills.
 Pre-July schedules round fees to cents. No settlement fee in this schedule.
 """
 if role not in ('maker','taker'):raise ValueError('invalid role')
 if multiplier is None:multiplier=1. if role=='taker' else 0.
 p=Decimal(str(price));n=Decimal(str(contracts));m=Decimal(str(multiplier))
 if not 0<p<1 or n<=0 or n!=n.to_integral_value() or m<0:raise ValueError('invalid trade')
 coef=Decimal('.07' if role=='taker' else '.0175')
 fee=m*coef*n*p*(1-p)
 if effective>='2026-07-07':
  total=n*p+fee
  return float(total.quantize(Decimal('.0001'),rounding=ROUND_CEILING)-n*p)
 return float(fee.quantize(Decimal('.01'),rounding=ROUND_CEILING))


def kalshi_settle(*,ask,size,contracts,y,multiplier=1.):
 if size is None or size<contracts:raise ValueError('insufficient/unrecorded ask size')
 if not 0<=y<=1:raise ValueError('settlement must be in dollars per contract')
 fee=kalshi_fee(ask,contracts,multiplier=multiplier)
 cost=contracts*ask+fee;cash=contracts*y
 return {'contracts':contracts,'cost':cost,'fee':fee,'cash_return':cash,'net':cash-cost,'roi':(cash-cost)/cost}


def dabble_settle(outcomes,*,stake,payout_table,void_adjusted_table=None):
 """Saved slip table wins. Keys are number of losses, values GROSS returns.

 A void requires an explicitly saved adjusted table. Never infer a boost,
 shield, same-game reduction, or a 16-leg all-in payout from standard prices.
 """
 if stake<=0:raise ValueError('positive stake required')
 if any(x not in (0,1,None) for x in outcomes):raise ValueError('invalid leg outcome')
 table=void_adjusted_table if None in outcomes else payout_table
 if table is None:raise ValueError('missing observed payout/void adjustment')
 table={int(k):float(v) for k,v in table.items()}
 if any(k<0 or v<0 or not math.isfinite(v) for k,v in table.items()):raise ValueError('invalid payout table')
 losses=sum(x==0 for x in outcomes if x is not None)
 gross=stake*table.get(losses,0.)
 return {'stake':stake,'wins':sum(x==1 for x in outcomes),'losses':losses,'voids':sum(x is None for x in outcomes),
         'hit':int(losses==0),'cash_return':gross,'net':gross-stake,'roi':gross/stake-1}


def pnl_summary(rows):
 if not rows:return {'n':0,'net':None,'roi':None,'roi_date_ci95':[None,None]}
 net=np.array([r['net'] for r in rows]);cost=np.array([r.get('cost',r.get('stake')) for r in rows]);dates=[r['date'] for r in rows]
 # Ratio of sums CI using paired block sums, not mean of ticket ROIs.
 import pandas as pd
 a=pd.DataFrame({'net':net,'cost':cost,'date':dates}).groupby('date')[['net','cost']].sum()
 rng=np.random.default_rng(4401);b=[]
 if len(a)>=2:
  x=a.to_numpy()
  for _ in range(1000):
   t=x[rng.integers(0,len(x),len(x))].sum(0);b.append(t[0]/t[1])
 ci=list(map(float,np.quantile(b,[.025,.975]))) if b else [None,None]
 curve=np.r_[0,np.cumsum(net)];dd=np.maximum.accumulate(curve)-curve
 return {'n':len(rows),'net':float(net.sum()),'cost':float(cost.sum()),'roi':float(net.sum()/cost.sum()),
         'roi_date_ci95':ci,'max_drawdown_dollars':float(dd.max())}
