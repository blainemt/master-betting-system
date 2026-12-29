#!/usr/bin/env python3
"""AFL-6 worker: ticket structure, same-player / cross-ticket exposure caps, pregame gate,
RFQ-aware multi-leg economics, $1 rollover vs multi-ticket allocation.
Research/paper only. Hard cutoff: every row must have date <= 2026-12-26."""
import sys, argparse, json, math, os, re, time, traceback, warnings
from pathlib import Path
import numpy as np
import pandas as pd
warnings.filterwarnings('ignore')

IN = Path(os.environ.get('AGENT37_INPUT_DIR', '.'))
OUT = Path(os.environ.get('AGENT37_OUTPUT_DIR', '.'))
MAXD = '2026-12-26'
FEE = 0.07
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']
BANDS = [0, 50, 100, 250, 500, 1000, 1e12]

def find(name):
    hits = sorted(IN.rglob(name))
    if not hits:
        raise FileNotFoundError(name)
    return hits[0]

def fee(p):
    p = np.asarray(p, float)
    return FEE * p * (1 - p)

def roi_net(hit, ask):
    cost = ask + fee(ask)
    return (hit - cost) / cost

def team_codes_from_game(g):
    s = re.sub(r'^\d\d[A-Z]{3}\d\d', '', g or '')
    return re.sub(r'^\d{4}', '', s)

def cluster_mean_t(x, clusters):
    x = np.asarray(x, float); c = np.asarray(clusters)
    ok = np.isfinite(x)
    x = x[ok]; c = c[ok]
    n = len(x)
    base = {'n': int(n), 'mean': float(np.mean(x)) if n else None, 't': None, 'se': None, 'p': None,
            'clusters': int(len(set(c.tolist()))) if n else 0}
    if n < 3: return base
    m = x.mean()
    s = pd.DataFrame({'r': x - m, 'c': c}).groupby('c').r.sum().values
    G = len(s)
    if G < 2: return base
    var = (s ** 2).sum() * G / (G - 1) / n ** 2
    se = math.sqrt(var) if var > 0 else 0.0
    if se <= 1e-12 or np.std(x) <= 1e-12:
        base.update({'degenerate': True}); return base
    t = m / se
    from scipy import stats
    p = 2 * stats.t.sf(abs(t), df=G - 1)
    base.update({'t': float(t), 'se': float(se), 'p': float(p), 'clusters': int(G)})
    return base

def _truthy(v):
    if v is None: return False
    if isinstance(v, float) and np.isnan(v): return False
    return bool(v)

def load():
    T = pd.read_parquet(find('ticket_legs.parquet'))
    assert T.game_date.notna().all() and str(T.game_date.max()) <= MAXD, 'cutoff violation ticket_legs'
    sd = T.slate_date_ticket.dropna().astype(str)
    assert len(sd) == 0 or sd.max() <= MAXD, 'cutoff violation slate_date_ticket'
    T = T[T.sport.isin(CORE)].copy()
    T = T[T.outcome.isin(['hit', 'miss'])].copy()
    T['hit'] = (T.outcome == 'hit').astype(int)
    T['ask'] = pd.to_numeric(T.ask, errors='coerce')
    T = T[T.ask.notna() & (T.ask > 0) & (T.ask <= 1)].copy()
    T['game_key'] = T.sport + ':' + T.game.fillna('')
    T['leg_key'] = T.market_ticker + '|' + T.side
    def leg_team(r):
        ts = team_codes_from_game(r.game)
        if r.is_prop and isinstance(r.pcode, str):
            for L in (3, 2, 4):
                if ts.startswith(r.pcode[:L]) or ts.endswith(r.pcode[:L]):
                    return r.sport + ':' + r.pcode[:L]
            return r.sport + ':' + r.pcode[:3]
        if isinstance(r.team, str) and r.team: return r.sport + ':' + r.team
        return None
    T['leg_team'] = T.apply(leg_team, axis=1)
    T['player_key'] = np.where(T.is_prop & T.pcode.notna(), T.sport + ':' + T.pcode.fillna(''), None)
    pg = T.placed_in_game.map(_truthy)
    T['in_game'] = (T.timing == 'in_game') | pg | T.leg_live_placement.map(_truthy) | T.ticket_live_ingame_flag.map(_truthy)
    T['timing_known'] = T.timing != 'unknown'
    T['nba_prot_yes'] = (T.sport == 'NBA') & T.prot.map(_truthy) & (T.side == 'yes')
    T['nba_pts_yes'] = (T.sport == 'NBA') & T.base_series.fillna('').str.startswith('KXNBAPTS') & (T.side == 'yes')
    T['roi'] = roi_net(T.hit.values, T.ask.values)
    T['brier'] = (T.hit - T.ask) ** 2
    T['slate'] = T.groupby('combo').game_date.transform('min')
    assert str(T.game_date.max()) <= MAXD
    return T

def rfq_table():
    m = pd.read_parquet(find('rfq_mult_rows.parquet'))
    m = m[m.slate_date.astype(str) <= MAXD].copy()
    r = m.filled_allin_mult / m.posted_mult
    ok = np.isfinite(r) & (r > 0)
    m = m[ok].copy()
    m['ratio'] = r[ok].values
    m['band'] = np.digitize(m.posted_mult.values, BANDS[1:-1], right=True)
    return m

BLAB = ['<50x', '50-100x', '100-250x', '250-500x', '500-1000x', '1000x+']

class Haircut:
    def __init__(self, m, ratios=None):
        rr = m.ratio.values if ratios is None else np.asarray(ratios, float)
        self.overall = float(np.median(rr))
        self.med = {}
        b = m.band.values
        for i in range(6):
            s = rr[b == i]
            self.med[i] = float(np.median(s)) if len(s) else self.overall
    def __call__(self, mult):
        mult = np.asarray(mult, float)
        idx = np.digitize(mult, BANDS[1:-1], right=True)
        flat = idx.ravel()
        out = np.array([self.med[int(i)] for i in flat]).reshape(mult.shape)
        return out

def haircut_info(m):
    h = Haircut(m)
    return {'n': int(len(m)), 'overall_median_ratio': h.overall, 'bands': BLAB,
            'median_ratio_by_band': {BLAB[i]: h.med[i] for i in range(6)},
            'n_by_band': {BLAB[i]: int((m.band == i).sum()) for i in range(6)},
            'max_slate_date': str(m.slate_date.max())}

def boot_haircuts(m, B=300, seed=7):
    rng = np.random.default_rng(seed)
    out = []
    groups = [np.where(m.band.values == i)[0] for i in range(6)]
    rr = m.ratio.values
    for b in range(B):
        new = rr.copy()
        for g in groups:
            if len(g):
                new[g] = rr[rng.choice(g, len(g), replace=True)]
        out.append(Haircut(m, new))
    return out

def anchor_game(g):
    return g.game_key.value_counts().index[0]

def ticket_groups(T):
    return {c: g.drop_duplicates('leg_key').sort_values('leg_idx') for c, g in T.groupby('combo')}

def summarize_tickets(R, hc, boots=None):
    if R is None or len(R) == 0:
        return {'tickets': 0}
    R = R[np.isfinite(R.mult) & (R.mult > 0)].copy()
    if len(R) == 0:
        return {'tickets': 0}
    h = hc(R.mult.values)
    won = R.won.astype(float).values
    mv = R.mult.values
    posted_ret = won * mv - 1
    fill_ret = won * mv * h - 1
    q = 1.0 / (mv * h)
    # fee sensitivity A: fee deducted from payout, fee = 0.07*q*(1-q) per $1 payout
    fill_fee_ret = won * (mv * h - fee(q)) - 1
    # fee sensitivity B: fee charged on cost
    cost_fee = 1 + fee(q) / q
    fill_costfee_ret = won * mv * h / cost_fee - 1
    s = {'tickets': int(len(R)), 'dates': int(R.date.nunique()), 'games_anchor': int(R.anchor.nunique()),
         'mean_legs': float(R.n_legs.mean()), 'win_rate': float(won.mean()), 'indep_implied': float(R.indep.mean()),
         'ratio_realized_to_indep': float(won.mean() / R.indep.mean()) if R.indep.mean() > 0 else None,
         'median_mult': float(np.median(mv)), 'mean_mult': float(mv.mean()), 'mean_haircut': float(np.mean(h)),
         'ev_posted': float(posted_ret.mean()), 'ev_after_rfq': float(fill_ret.mean()),
         'ev_after_rfq_plus_payout_fee': float(fill_fee_ret.mean()), 'ev_after_rfq_plus_cost_fee': float(fill_costfee_ret.mean())}
    e1 = cluster_mean_t(won - R.indep.values, R.date.values)
    e2 = cluster_mean_t(won - R.indep.values, R.anchor.values)
    s['realized_minus_indep'] = e1['mean']; s['calib_t_date'] = e1['t']; s['calib_p_date'] = e1['p']
    s['calib_t_game'] = e2['t']; s['calib_p_game'] = e2['p']
    f1 = cluster_mean_t(fill_ret, R.date.values); f2 = cluster_mean_t(fill_ret, R.anchor.values)
    s['ev_rfq_t_date'] = f1['t']; s['ev_rfq_p_date'] = f1['p']; s['ev_rfq_t_game'] = f2['t']; s['ev_rfq_p_game'] = f2['p']
    s['ev_rfq_degenerate'] = bool(f1.get('degenerate') or f2.get('degenerate'))
    pay = won * mv * h
    s['wins'] = int(won.sum())
    s['top_payout_share'] = float(pay.max() / pay.sum()) if pay.sum() > 0 else None
    if len(pay) > 1 and pay.sum() > 0:
        s['ev_after_rfq_ex_top_payout'] = float((pay.sum() - pay.max()) / (len(pay) - 1) - 1)
    s['payout_fill_median'] = float(np.median(pay))
    denom = float(np.mean(won * mv))
    s['breakeven_flat_fill_ratio'] = float(1.0 / denom) if denom > 0 else None
    dh = float(np.mean(won * mv * h))
    s['breakeven_scale_on_curve'] = float(1.0 / dh) if dh > 0 else None
    if boots is not None:
        evs = np.array([float(np.mean(won * mv * bh(mv)) - 1) for bh in boots])
        s['boot_ev_rfq_p05'] = float(np.quantile(evs, 0.05)); s['boot_ev_rfq_p50'] = float(np.quantile(evs, 0.5))
        s['boot_ev_rfq_p95'] = float(np.quantile(evs, 0.95)); s['boot_share_positive'] = float((evs > 0).mean())
    return s
def _none(x):
    return x is None or (isinstance(x, float) and np.isnan(x))

def pool_legs(T, pool):
    D = T.drop_duplicates(['leg_key', 'game_date']).copy()
    if pool == 'hp80':
        D = D[D.ask >= 0.80]
    elif pool == 'hp90':
        D = D[D.ask >= 0.90]
    elif pool == 'pregame_hp80':
        D = D[(D.ask >= 0.80) & ~D.in_game]
    elif pool == 'ex_ncaab_hp80':
        D = D[(D.ask >= 0.80) & (D.sport != 'NCAAB')]
    return D

def build_ticket(order, gk, pk, tk, K, mg, mp, mt):
    keep = []
    cg = {}; cp = {}; ct = {}
    for i in order:
        g = gk[i]
        if cg.get(g, 0) >= mg: continue
        p = pk[i]
        if p is not None and cp.get(p, 0) >= mp: continue
        t = tk[i]
        if t is not None and ct.get(t, 0) >= mt: continue
        keep.append(i)
        cg[g] = cg.get(g, 0) + 1
        if p is not None: cp[p] = cp.get(p, 0) + 1
        if t is not None: ct[t] = ct.get(t, 0) + 1
        if len(keep) == K: return keep
    return None

def simulate_grid(T, K, pools, policies, n_sims=120, seed=11):
    res = {}
    for pool in pools:
        D = pool_legs(T, pool)
        slates = []
        for date, S in D.groupby('game_date'):
            S = S.reset_index(drop=True)
            slates.append((date, S.game_key.tolist(), [None if _none(x) else x for x in S.player_key.tolist()],
                           [None if _none(x) else x for x in S.leg_team.tolist()], S.hit.values, S.ask.values))
        for policy in policies:
            for (mg, mp, mt) in GRID:
                rng = np.random.default_rng(seed + K * 1000 + mg * 100 + mp * 10 + mt)
                rows = []
                for date, gk, pk, tk, hit, ask in slates:
                    n = len(gk)
                    if n < K: continue
                    tickets = []
                    if policy == 'random':
                        for s in range(n_sims):
                            k = build_ticket(rng.permutation(n), gk, pk, tk, K, mg, mp, mt)
                            if k is not None: tickets.append(k)
                    else:
                        avail = np.ones(n, bool)
                        base_order = np.argsort(-ask, kind='stable')
                        for s in range(10):
                            order = [i for i in base_order if avail[i]]
                            if len(order) < K: break
                            k = build_ticket(order, gk, pk, tk, K, mg, mp, mt)
                            if k is None: break
                            tickets.append(k)
                            for i in k: avail[i] = False
                    for k in tickets:
                        imp = float(np.prod(ask[k]))
                        rows.append({'date': date, 'anchor': gk[k[0]], 'n_legs': K, 'won': bool(hit[k].sum() == K), 'indep': imp,
                                     'mult': 1 / imp if imp > 0 else np.nan, 'asks': tuple(float(a) for a in ask[k]),
                                     'n_games': len(set(gk[i] for i in k))})
                res[(pool, policy, mg, mp, mt)] = pd.DataFrame(rows)
    return res

def edge_threshold(asks_list, mult, h):
    """Uniform additive per-leg edge d (hit prob = ask + d) so that, assuming independence,
    mean(prod(min(1, ask_i + d)) * mult * h) = 1. Negative d: legs may underperform the ask and still break even."""
    if len(asks_list) == 0: return None
    A = [np.asarray(a, float) for a in asks_list]
    mh = np.asarray(mult, float) * np.asarray(h, float)
    def ev(d):
        vals = np.array([np.prod(np.minimum(1.0, a + d)) for a in A])
        return float(np.mean(vals * mh) - 1)
    lo, hi = -0.6, 0.6
    if ev(hi) < 0: return None
    if ev(lo) > 0: return float(lo)
    for _ in range(36):
        mid = (lo + hi) / 2
        if ev(mid) < 0: lo = mid
        else: hi = mid
    return float((lo + hi) / 2)

def track2(T, hc, boots, shard):
    K = KS[shard - 8]
def pick_anchor(S, K, max_game=1, max_player=1, rank='highest_ask', rng=None):
    S = S.reset_index(drop=True)
    n = len(S)
    if rank == 'highest_ask':
        order = np.argsort(-S.ask.values, kind='stable')
    else:
        order = rng.permutation(n)
    gk = S.game_key.tolist()
    pk = [None if _none(x) else x for x in S.player_key.tolist()]
    tk = [None] * n
    k = build_ticket(order, gk, pk, tk, K, max_game, max_player, 99)
    return None if k is None else S.iloc[k]


# ================= AFL-7 common =================
from scipy import stats
from sklearn.isotonic import IsotonicRegression

EDGES=np.array([0,1.1,2,3,5,10,20,50,100,250,np.inf],float)
# Bins are left-closed. Index 0 is below 1.1x and is only a fallback.
FINE=[1.1,2,3,5,10,20,50,100,250]
FLAB=['1.1-2x','2-3x','3-5x','5-10x','10-20x','20-50x','50-100x','100-250x','250x+']
LEDGER=[]
SHARD=-1

def clean_json(o):
 if isinstance(o,dict):return {str(k):clean_json(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean_json(v) for v in o]
 if isinstance(o,np.ndarray):return clean_json(o.tolist())
 if isinstance(o,(np.integer,)):return int(o)
 if isinstance(o,(np.bool_,)):return bool(o)
 if isinstance(o,(float,np.floating)):
  return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o

def save(name,obj):
 with open(OUT/name,'w') as f:json.dump(clean_json(obj),f,indent=1,default=str)

def bin_idx(m):
 m=np.asarray(m,float)
 return np.clip(np.searchsorted(np.array(FINE),m,side='right')-1,0,8)

def pava_dec(y,w):
 vals=[];weights=[];counts=[]
 for yy,ww in zip(y,w):
  vals.append(float(yy));weights.append(float(ww));counts.append(1)
  while len(vals)>1 and vals[-2]<vals[-1]:
   w2=weights[-2]+weights[-1]
   v=(vals[-2]*weights[-2]+vals[-1]*weights[-1])/w2
   c=counts[-2]+counts[-1]
   vals[-2:]=[v];weights[-2:]=[w2];counts[-2:]=[c]
 return np.repeat(vals,counts)

class Curve:
 def __init__(self,d,weights=None):
  d=d.reset_index(drop=True)
  x=d.posted_mult.values.astype(float);y=d.ratio.values.astype(float)
  w=np.ones(len(d)) if weights is None else np.asarray(weights,float)
  ok=w>0
  x=x[ok];y=y[ok];w=w[ok]
  b=bin_idx(x)
  self.med=np.full(9,np.nan);self.mean=np.full(9,np.nan);self.n=np.zeros(9);self.center=np.full(9,np.nan)
  for i in range(9):
   z=b==i
   if z.any():
    order=np.argsort(y[z]);yy=y[z][order];ww=w[z][order]
    cw=np.cumsum(ww);half=cw[-1]/2
    j=np.searchsorted(cw,half,side='left')
    if abs(cw[j]-half)<1e-10 and j+1<len(yy):self.med[i]=(yy[j]+yy[j+1])/2
    else:self.med[i]=yy[j]
    self.mean[i]=np.average(y[z],weights=w[z]);self.n[i]=w[z].sum()
    self.center[i]=np.exp(np.average(np.log(x[z]),weights=w[z]))
  lx=np.log(x)
  X=np.column_stack([np.ones(len(x)),lx])
  sw=np.sqrt(w)
  self.lin=np.linalg.lstsq(X*sw[:,None],y*sw,rcond=None)[0]
  valid=np.isfinite(self.med)
  BX=np.column_stack([np.ones(valid.sum()),np.log(self.center[valid])])
  bw=np.sqrt(np.sqrt(self.n[valid]))
  self.log=np.linalg.lstsq(BX*bw[:,None],np.log(self.med[valid])*bw,rcond=None)[0]
  if self.log[1]>0:self.log=np.array([np.log(np.median(y)),0.])
  # Monotonic parametric fit: nonnegative slope is constrained to a flat curve.
  if self.lin[1]>0:self.lin=np.array([np.average(y,weights=w),0.])
  self.iso_x=self.center[np.isfinite(self.med)]
  self.iso_y=pava_dec(self.med[np.isfinite(self.med)],self.n[np.isfinite(self.med)])

 def __call__(self,m,model='empirical'):
  m=np.asarray(m,float)
  if model=='empirical':
   out=self.med[bin_idx(m)].copy()
   miss=~np.isfinite(out)
   if miss.any():out[miss]=np.interp(np.log(np.maximum(m[miss],1)),np.log(self.iso_x),self.iso_y)
   return out
  if model=='isotonic':return np.interp(np.log(np.maximum(m,1)),np.log(self.iso_x),self.iso_y)
  if model=='loglinear':return np.clip(self.lin[0]+self.lin[1]*np.log(np.maximum(m,1)),.01,1.5)
  if model=='loglog':return np.clip(np.exp(self.log[0]+self.log[1]*np.log(np.maximum(m,1))),.01,1.5)
  raise ValueError(model)

MODELS=['empirical','isotonic','loglinear','loglog']

def rfq_data():
 A=pd.read_parquet(find('rfq_fills.parquet'))
 B=pd.read_parquet(find('rfq_quotes.parquet'))
 return A,B

def combined(A,B):
 return pd.concat([A,B[~B.overlaps_fill].copy()],ignore_index=True,sort=False)

def bootstrap_weights(d,B=5000,seed=37):
 dates,inv=np.unique(d.date.astype(str).values,return_inverse=True)
 rng=np.random.default_rng(seed)
 for _ in range(B):
  c=rng.multinomial(len(dates),np.ones(len(dates))/len(dates))
  yield c[inv]

def ci(a):
 a=np.asarray(a,float);a=a[np.isfinite(a)]
 if len(a)==0:return [None,None]
 return [float(np.quantile(a,.025)),float(np.quantile(a,.975))]

def add_fee_to_allin(paymult):
 # Sensitivity only: charge another taker fee on top of an already all-in price.
 paymult=np.asarray(paymult,float)
 q=1/paymult
 return paymult/(1+.07*(1-q))

def allin_from_quote(g):
 g=np.asarray(g,float);p=1/g
 return 1/(p+.07*p*(1-p))

def test_values(effect,influence,clusters):
 inf=np.asarray(influence,float);c=pd.Series(np.asarray(clusters)).astype(str)
 ok=np.isfinite(inf)
 inf=inf[ok];c=c[ok]
 if len(inf)<3:return {'t':None,'p':None,'se':None,'clusters':int(c.nunique())}
 s=pd.Series(inf).groupby(c.values).sum().values
 G=len(s)
 if G<2:return {'t':None,'p':None,'se':None,'clusters':int(G)}
 se=float(np.sqrt((s*s).sum()*G/(G-1)))
 if se<=1e-12:return {'t':None,'p':None,'se':None,'clusters':int(G)}
 t=float(effect/se)
 return {'t':t,'p':float(2*stats.t.sf(abs(t),G-1)),'se':se,'clusters':int(G)}

def record(track,family,hyp,effect,inf,dates,games,level=None,kind='diagnostic',shadow=False,
           ex_top=None,ex_top3=None,primary=False,extra=None,unique_games=None):
 dates=np.asarray(dates).astype(str);games=np.asarray(games).astype(str)
 tg=test_values(effect,inf,games);td=test_values(effect,inf,dates)
 ps=[tg['p'],td['p']]
 p=max(ps) if all(v is not None for v in ps) else None
 ng=int(unique_games if unique_games is not None else len(set(games)))
 row=dict(version='AFL-7',track=track,shard=SHARD,family=family,hypothesis=hyp,kind=kind,
   effect=float(effect) if effect is not None else None,level_effect=level,
   t_game=tg['t'],t_date=td['t'],p_game=ps[0],p_date=ps[1],p_conservative=p,
   n=int(len(dates)),games=ng,dates=int(len(set(dates))),shadow=bool(shadow),primary=bool(primary),
   ev_ex_top_payout=ex_top,ev_ex_top3_payout=ex_top3)
 if extra:row.update(extra)
 LEDGER.append(row)
 return row

def mean_test(track,family,hyp,y,dates,games,**kw):
 y=np.asarray(y,float)
 if len(y)==0:return None
 m=float(y.mean())
 return record(track,family,hyp,m,(y-m)/len(y),dates,games,**kw)

def diff_test(track,family,hyp,y,a,b,dates,games,**kw):
 y=np.asarray(y,float);a=np.asarray(a,bool);b=np.asarray(b,bool)
 if a.sum()<2 or b.sum()<2:return None
 ma=y[a].mean();mb=y[b].mean()
 inf=np.zeros(len(y))
 inf[a]+=(y[a]-ma)/a.sum()
 inf[b]-=(y[b]-mb)/b.sum()
 use=a|b
 return record(track,family,hyp,float(ma-mb),inf[use],np.asarray(dates)[use],np.asarray(games)[use],**kw)

def kept_test(track,family,hyp,y,keep,dates,games,**kw):
 y=np.asarray(y,float);keep=np.asarray(keep,bool)
 if keep.sum()<2 or len(y)<3:return None
 ma=y[keep].mean();mb=y.mean()
 inf=-(y-mb)/len(y)
 inf[keep]+=(y[keep]-ma)/keep.sum()
 return record(track,family,hyp,float(ma-mb),inf,dates,games,**kw)

def ticket_record(date,p):
 asks=p.ask.values.astype(float)
 imp=float(np.prod(asks))
 return dict(date=str(date),anchor=str(p.game_key.iloc[0]),n_legs=int(len(p)),
   won=bool(p.hit.sum()==len(p)),indep=imp,mult=1/imp,asks=tuple(float(a) for a in asks),
   games=tuple(sorted(set(p.game_key.astype(str)))),sports=','.join(sorted(set(p.sport))))

def daily_tickets(D,K,minask=.80):
 rows=[]
 for d,S in D.groupby('game_date',sort=True):
  S=S[S.ask>=minask]
  if K==1:
   if len(S)==0:continue
   p=S.sort_values(['ask','leg_key'],ascending=[False,True]).iloc[[0]]
  else:
   if len(S)<K:continue
   p=pick_anchor(S,K,rank='highest_ask')
   if p is None:continue
  rows.append(ticket_record(d,p))
 return pd.DataFrame(rows)

def grid_tickets(D,K,teamcap=1,max_tickets=10):
 rows=[]
 for date,S in D.groupby('game_date',sort=True):
  S=S.reset_index(drop=True)
  gk=S.game_key.tolist()
  pk=[None if _none(x) else x for x in S.player_key.tolist()]
  tk=[None if _none(x) else x for x in S.leg_team.tolist()]
  ask=S.ask.values
  avail=np.ones(len(S),bool);base=np.argsort(-ask,kind='stable')
  for _ in range(max_tickets):
   order=[i for i in base if avail[i]]
   if len(order)<K:break
   k=build_ticket(order,gk,pk,tk,K,1,1,teamcap)
   if k is None:break
   rows.append(ticket_record(date,S.iloc[k]))
   for i in k:avail[i]=False
 return pd.DataFrame(rows)

def price(R,curve,model='empirical'):
 if R is None or len(R)==0:return np.array([])
 m=R.mult.values.astype(float)
 if np.all(R.n_legs.values==1):
  a=R.indep.values.astype(float)
  return 1/(a+.07*a*(1-a))
 return m*curve(m,model)

def payout(R,curve,model='empirical'):
 return R.won.values.astype(float)*price(R,curve,model)

def all_games(R):
 if 'games' in R:
  return len(set(g for gs in R.games for g in gs))
 return int(R.anchor.nunique())

def excl(pay,k):
 pay=np.asarray(pay,float)
 if len(pay)<=k:return None
 idx=np.argsort(-pay,kind='stable')[:k]
 keep=np.ones(len(pay),bool);keep[idx]=False
 return float(pay[keep].mean()-1)

def date_boot_mean(y,dates,B=5000,seed=71):
 y=np.asarray(y,float)
 if len(y)==0:return [None,None]
 df=pd.DataFrame({'y':y,'d':np.asarray(dates).astype(str)}).groupby('d').y.agg(['sum','count'])
 s=df['sum'].values;n=df['count'].values
 rng=np.random.default_rng(seed)
 out=[]
 for start in range(0,B,1000):
  z=min(1000,B-start)
  ix=rng.integers(0,len(s),size=(z,len(s)))
  out.extend((s[ix].sum(1)/n[ix].sum(1)).tolist())
 return ci(out)

def basic(R,pay):
 if R is None or len(R)==0:return {'tickets':0}
 pay=np.asarray(pay,float);ret=pay-1
 tg=test_values(ret.mean(),(ret-ret.mean())/len(ret),R.anchor.values)
 td=test_values(ret.mean(),(ret-ret.mean())/len(ret),R.date.values)
 return dict(tickets=int(len(R)),dates=int(R.date.nunique()),games=all_games(R),
   mean_legs=float(R.n_legs.mean()),win_rate=float(R.won.mean()),
   median_posted_mult=float(R.mult.median()),ev_posted=float((R.won.astype(float)*R.mult-1).mean()),
   ev=float(ret.mean()),pnl=float(ret.sum()),t_game=tg['t'],t_date=td['t'],
   ex_top1=excl(pay,1),ex_top3=excl(pay,3),
   top_payout_share=float(pay.max()/pay.sum()) if pay.sum()>0 else None)

def filter_c(D):
 return D[(~D.in_game)&(D.ask>=.85)&(~D.nba_prot_yes)&(~D.nba_pts_yes)].copy()

def family(r):
 s=str(r.base_series or r.series or '')
 sp=r.sport
 for pre in ['KXNCAAMB','KXNCAAB','KXNCAAF','KXNBA','KXNFL','KXNHL','KXMLB']:
  if s.startswith(pre):s=s[len(pre):];break
 s=s.replace('PROT','')
 if 'SPREAD' in s:return 'Spread'
 if s.endswith('GAME') or s in ('1H','1Q','ML'):return 'ML'
 if 'TOTAL' in s:return 'Total'
 if 'SOG' in s or 'SHOT' in s:return 'SOG'
 if 'GOAL' in s:return 'Goals'
 if sp=='NFL':
  if 'PASS' in s:return 'Passing'
  if 'RSH' in s or 'RUSH' in s:return 'Rushing'
  if 'REC' in s:return 'Receiving'
 if s=='PTS':return 'NHL Points' if sp=='NHL' else 'PTS'
 if s in ('REB','AST','PRA'):return s
 if s in ('3PT','3PM'):return '3PM'
 return 'Other'

def context(T):
 J=pd.read_parquet(find('game_context.parquet'))
 mp=json.load(open(find('team_mapping.json')))['aliases']
 cols=['game_key','home_code','away_code','home_spread','abs_spread','total_line','final_margin','close_kind','event_id']
 D=T.merge(J[cols],on='game_key',how='left',validate='many_to_one')
 def cn(sp,c):
  if not isinstance(c,str):return None
  return mp.get(sp,{}).get(c,c)
 sides=[];teams=[]
 for r in D.itertuples():
  h=r.home_code if isinstance(r.home_code,str) else None
  a=r.away_code if isinstance(r.away_code,str) else None
  team=None
  if h and a:
   candidates=[]
   if bool(r.is_prop) and isinstance(r.pcode,str):
    for code in sorted([h,a],key=len,reverse=True):
     variants={code,cn(r.sport,code)}|{k for k,v in mp.get(r.sport,{}).items() if v==cn(r.sport,code)}
     if any(r.pcode.startswith(v) for v in variants if v):candidates.append(code)
    if len(candidates)==1:team=candidates[0]
   if team is None and isinstance(r.team,str):
    for code in [h,a]:
     if cn(r.sport,r.team)==cn(r.sport,code):team=code
   if team is None and not bool(r.is_prop):
    pp=str(r.market_ticker).split('-')
    if len(pp)>2:
     suf=re.sub(r'\d+(\.\d+)?$','',pp[2])
     for code in [h,a]:
      if suf==code:team=code
  side='unknown'
  if team is not None and pd.notna(r.home_spread):
   ts=r.home_spread if team==h else -r.home_spread
   side='favorite' if ts<0 else 'underdog' if ts>0 else 'pickem'
  sides.append(side);teams.append(cn(r.sport,team))
 D['fav_side']=sides;D['mapped_team']=teams
 D['family']=[family(r) for r in D.itertuples()]
 D['bust']=1-D.hit
 D['excess_bust']=D.bust-(1-D.ask)
 D['ask_band']=pd.cut(D.ask,[0,.80,.85,.90,.95,1.00001],right=False,labels=['<0.80','0.80-0.85','0.85-0.90','0.90-0.95','0.95+']).astype(str)
 return D

def pregame(T,confirmed=False):
 # Exclude any occurrence placed in game. If a leg also has a pregame occurrence,
 # retain the first pregame occurrence only when the first occurrence itself is pregame,
 # matching AFL-6 deduplication.
 D=T.drop_duplicates(['leg_key','game_date']).copy()
 D=D[~D.in_game].copy()
 if confirmed:D=D[D.timing=='pregame'].copy()
 assert not D.in_game.any()
 return D

# ================= TRACK 1 =================
def fee_analysis():
 F=pd.read_parquet(find('combo_fee_fills.parquet'))
 A,B=rfq_data()
 F['formula']=.07*F.contracts*F.price*(1-F.price)
 F['coef']=F.fee/(F.contracts*F.price*(1-F.price))
 F['gross']=1/F.price
 F['allin']=F.contracts/(F.contracts*F.price+F.fee)
 F['bin']=bin_idx(F.gross)
 rows=[]
 for i,l in enumerate(FLAB):
  z=F[F.bin==i]
  rows.append(dict(bin=l,n=len(z),fee_total=float(z.fee.sum()),formula_total=float(z.formula.sum()),
    median_fee_fraction_of_allin=float((z.fee/(z.contracts*z.price+z.fee)).median()) if len(z) else None,
    median_coefficient=float(z.coef.median()) if len(z) else None))
 M=F.groupby('combo').agg(contracts=('contracts','sum'),fee=('fee','sum'))
 M['cost']=(F.contracts*F.price).groupby(F.combo).sum()
 M['actual_allin']=M.contracts/(M.cost+M.fee)
 M['gross']=M.contracts/M.cost
 J=A.set_index('key').join(M,how='inner')
 rel=(J.filled_mult/J.actual_allin-1).abs()
 return dict(unique_fills=len(F),combos=int(F.combo.nunique()),taker_fills=int(F.is_taker.sum()),
   total_fee=float(F.fee.sum()),total_formula=float(F.formula.sum()),
   max_abs_fee_error=float((F.fee-F.formula).abs().max()),
   median_abs_fee_error=float((F.fee-F.formula).abs().median()),
   matched_receipts=len(J),receipts_matching_allin_1pct=int((rel<=.01).sum()),
   receipts_matching_gross_1pct=int(((J.filled_mult/J.gross-1).abs()<=.01).sum()),
   median_abs_relative_error_allin=float(rel.median()),
   by_bin=rows,
   conclusion='Kalshi combo fills are taker fills charged 0.07 * contracts * price * (1-price). All-in multipliers already include this fee; quoted pre-fee multipliers require one conversion. Charging the fee again double counts it.')

def track1(T,s):
 A,B=rfq_data()
 names={0:'actual_fills',1:'quote_only',2:'combined_fills_quotes',3:'explicit_posted_fills',4:'short_2_to_5_legs',
        5:'afl6_original',6:'reconstructed_posted_fills',7:'exclude_ncaab_fills',8:'walk_forward_fills'}
 name=names[s]
 if s==0:d=A.copy()
 elif s==1:d=B.copy()
 elif s==2:d=combined(A,B)
 elif s==3:d=A[A.posted_source=='posted_mult'].copy()
 elif s==4:
  d=combined(A,B);d=d[d.n_legs.between(2,5)].copy()
 elif s==5:
  d=rfq_table().copy();d['date']=d.slate_date.astype(str)
 elif s==6:d=A[A.posted_source!='posted_mult'].copy()
 elif s==7:d=A[~A.sports.str.split('+').map(lambda x:'NCAAB' in x)].copy()
 else:d=A.copy()
 d=d.reset_index(drop=True)
 curve=Curve(d)
 D=pregame(T)
 tickets={K:daily_tickets(D,K) for K in [1,2,3,4,5]}
 # Bootstrap each shard with 5,000 date-cluster draws.
 Bcount=5000
 boot_bins={m:[] for m in MODELS}
 boot_ev={K:{m:[] for m in MODELS} for K in range(2,6)}
 boot_low=[]
 lowmask=(d.posted_mult>=1.1)&(d.posted_mult<5)
 for w in bootstrap_weights(d,Bcount,seed=100+s):
  c=Curve(d,w)
  for m in MODELS:
   # Evaluate fitted curves at representative bin centers.
   pts=np.where(np.isfinite(curve.center),curve.center,np.array([1.5,2.5,4,7,14,32,70,150,500.]))
   boot_bins[m].append(c(pts,m))
  for K in range(2,6):
   R=tickets[K]
   won=R.won.values.astype(float);mult=R.mult.values
   for m in MODELS:
    boot_ev[K][m].append(float(np.mean(won*mult*c(mult,m))-1))
  z=lowmask&(w>0)
  if z.any():
   yy=d.ratio.values[z];ww=w[z];o=np.argsort(yy)
   yy=yy[o];cw=np.cumsum(ww[o]);boot_low.append(float(yy[np.searchsorted(cw,cw[-1]/2)]))
  else:boot_low.append(np.nan)

 pts=np.where(np.isfinite(curve.center),curve.center,np.array([1.5,2.5,4,7,14,32,70,150,500.]))
 bins=[]
 bi=bin_idx(d.posted_mult)
 for i,l in enumerate(FLAB):
  z=d[bi==i]
  row=dict(bin=l,n=int(len(z)),dates=int(z.date.nunique()),center=float(pts[i]),
    median=float(z.ratio.median()) if len(z) else None,mean=float(z.ratio.mean()) if len(z) else None,
    p25=float(z.ratio.quantile(.25)) if len(z) else None,p75=float(z.ratio.quantile(.75)) if len(z) else None)
  for m in MODELS:
   arr=np.array(boot_bins[m])[:,i]
   row[m]=float(curve(np.array([pts[i]]),m)[0])
   row[m+'_ci95']=ci(arr)
  bins.append(row)
  if len(z)>=3:
   # Descriptive test: ratio differs from 1.
   ids=z.key.astype(str).values if 'key' in z else np.arange(len(z)).astype(str)
   mean_test('T1','rfq_curve',f'{name} | {l} | mean fill ratio - 1',z.ratio.values-1,z.date.values,ids,
             kind='pricing_diagnostic',shadow=(s==7 and False))

 low=d[lowmask]
 lowci=ci(boot_low)
 out=dict(dataset=name,n=len(d),dates=int(d.date.nunique()),bootstrap_draws=Bcount,bins=bins,
   coefficients={'loglinear':curve.lin.tolist(),'loglog':curve.log.tolist()},
   low_multiplier={'range':'1.1-5x','n':len(low),'dates':int(low.date.nunique()),
      'median':float(low.ratio.median()) if len(low) else None,'mean':float(low.ratio.mean()) if len(low) else None,
      'median_ci95':lowci},rollovers={})

 for K,R in tickets.items():
  won=R.won.values.astype(float);mult=R.mult.values.astype(float)
  pay=payout(R,curve)
  e=basic(R,pay)
  e['min_posted_mult']=float(mult.min());e['max_posted_mult']=float(mult.max())
  e['date_bootstrap_ci95']=date_boot_mean(pay-1,R.date.values)
  if K==1:
   e['pricing']='single-leg Kalshi taker fee; no combo RFQ'
   e['breakeven_fill_ratio']=float(1/np.mean(won*mult)) if np.mean(won*mult)>0 else None
  else:
   be=float(len(R)/np.sum(won*mult)) if np.sum(won*mult)>0 else None
   e['breakeven_fill_ratio']=be
   e['models']={}
   for m in MODELS:
    pp=payout(R,curve,m)
    arr=np.asarray(boot_ev[K][m])
    e['models'][m]=dict(ev=float(pp.mean()-1),mean_ratio=float(np.mean(curve(mult,m))),
       rfq_bootstrap_ci95=ci(arr),bootstrap_share_positive=float(np.mean(arr>0)),
       ex_top1=excl(pp,1),ex_top3=excl(pp,3),
       ev_if_extra_fee_double_count=float(np.mean(won*add_fee_to_allin(price(R,curve,m)))-1))
   e['ev_at_low_ci_lower']=float(np.mean(won*mult)*lowci[0]-1) if lowci[0] is not None else None
   e['ev_at_low_ci_upper']=float(np.mean(won*mult)*lowci[1]-1) if lowci[1] is not None else None
   e['breakeven_vs_low_ci']=('below_ci' if be is not None and lowci[0] is not None and be<lowci[0] else
       'above_ci' if be is not None and lowci[1] is not None and be>lowci[1] else 'within_ci')
   e['share_filled_multiplier_below_1']=float(np.mean(price(R,curve)<1))
   e['breakeven_scale_on_empirical_curve']=float(len(R)/pay.sum()) if pay.sum()>0 else None
   if s==8:
    wf=[];used=[]
    for j,r in R.iterrows():
     past=d[d.date<r.date]
     if len(past)<10:continue
     c=Curve(past)
     wf.append(float(r.won)*r.mult*float(c(np.array([r.mult]),'empirical')[0]))
     used.append(j)
    RW=R.loc[used].reset_index(drop=True)
    e['walk_forward']=basic(RW,np.array(wf)) if len(RW) else {'tickets':0}
  out['rollovers'][str(K)]=e
  models=['single'] if K==1 else MODELS
  for m in models:
   pp=pay if m=='single' else payout(R,curve,m)
   mean_test('T1','rollover_repricing',f'{name} | K={K} | {m} | net ROI',pp-1,R.date,R.anchor,
      level=float(pp.mean()-1),kind='strategy',primary=(s==0 and m in ('single','empirical')),
      ex_top=excl(pp,1),ex_top3=excl(pp,3),unique_games=all_games(R))
  if s==8 and K>1 and e.get('walk_forward',{}).get('tickets',0):
   pp=np.array(wf)
   mean_test('T1','rollover_walkforward',f'walk_forward | K={K} | empirical | net ROI',pp-1,RW.date,RW.anchor,
      level=float(pp.mean()-1),kind='strategy',ex_top=excl(pp,1),ex_top3=excl(pp,3),unique_games=all_games(RW))
 if s in (0,6):out['fees']=fee_analysis()
 return out

def anchor_game(g):
    return g.game_key.value_counts().index[0]

def ticket_groups(T):
    return {c: g.drop_duplicates('leg_key').sort_values('leg_idx') for c, g in T.groupby('combo')}

def summarize_tickets(R, hc, boots=None):
    if R is None or len(R) == 0:
        return {'tickets': 0}
    R = R[np.isfinite(R.mult) & (R.mult > 0)].copy()
    if len(R) == 0:
        return {'tickets': 0}
    h = hc(R.mult.values)
    won = R.won.astype(float).values
    mv = R.mult.values
    posted_ret = won * mv - 1
    fill_ret = won * mv * h - 1
    q = 1.0 / (mv * h)
    # fee sensitivity A: fee deducted from payout, fee = 0.07*q*(1-q) per $1 payout
    fill_fee_ret = won * (mv * h - fee(q)) - 1
    # fee sensitivity B: fee charged on cost
    cost_fee = 1 + fee(q) / q
    fill_costfee_ret = won * mv * h / cost_fee - 1
    s = {'tickets': int(len(R)), 'dates': int(R.date.nunique()), 'games_anchor': int(R.anchor.nunique()),
         'mean_legs': float(R.n_legs.mean()), 'win_rate': float(won.mean()), 'indep_implied': float(R.indep.mean()),
         'ratio_realized_to_indep': float(won.mean() / R.indep.mean()) if R.indep.mean() > 0 else None,
         'median_mult': float(np.median(mv)), 'mean_mult': float(mv.mean()), 'mean_haircut': float(np.mean(h)),
         'ev_posted': float(posted_ret.mean()), 'ev_after_rfq': float(fill_ret.mean()),
         'ev_after_rfq_plus_payout_fee': float(fill_fee_ret.mean()), 'ev_after_rfq_plus_cost_fee': float(fill_costfee_ret.mean())}
    e1 = cluster_mean_t(won - R.indep.values, R.date.values)
    e2 = cluster_mean_t(won - R.indep.values, R.anchor.values)
    s['realized_minus_indep'] = e1['mean']; s['calib_t_date'] = e1['t']; s['calib_p_date'] = e1['p']
    s['calib_t_game'] = e2['t']; s['calib_p_game'] = e2['p']
    f1 = cluster_mean_t(fill_ret, R.date.values); f2 = cluster_mean_t(fill_ret, R.anchor.values)
    s['ev_rfq_t_date'] = f1['t']; s['ev_rfq_p_date'] = f1['p']; s['ev_rfq_t_game'] = f2['t']; s['ev_rfq_p_game'] = f2['p']
    s['ev_rfq_degenerate'] = bool(f1.get('degenerate') or f2.get('degenerate'))
    pay = won * mv * h
    s['wins'] = int(won.sum())
    s['top_payout_share'] = float(pay.max() / pay.sum()) if pay.sum() > 0 else None
    if len(pay) > 1 and pay.sum() > 0:
        s['ev_after_rfq_ex_top_payout'] = float((pay.sum() - pay.max()) / (len(pay) - 1) - 1)
    s['payout_fill_median'] = float(np.median(pay))
    denom = float(np.mean(won * mv))
    s['breakeven_flat_fill_ratio'] = float(1.0 / denom) if denom > 0 else None
    dh = float(np.mean(won * mv * h))
    s['breakeven_scale_on_curve'] = float(1.0 / dh) if dh > 0 else None
    if boots is not None:
        evs = np.array([float(np.mean(won * mv * bh(mv)) - 1) for bh in boots])
        s['boot_ev_rfq_p05'] = float(np.quantile(evs, 0.05)); s['boot_ev_rfq_p50'] = float(np.quantile(evs, 0.5))
        s['boot_ev_rfq_p95'] = float(np.quantile(evs, 0.95)); s['boot_share_positive'] = float((evs > 0).mean())
    return s

# ======================= TRACK 1 =======================
def apply_player_cap(g, mode):
    if mode == 'uncapped':
        return g
    is_p = g.player_key.notna().values
    if mode == 'max1_first':
        seen = set(); keep = []
        for p, ip in zip(g.player_key.tolist(), is_p):
            if ip and p in seen:
                keep.append(False); continue
            if ip: seen.add(p)
            keep.append(True)
        return g[np.array(keep, bool)]
    if mode in ('max1_highest_ask', 'max1_lowest_ask'):
        asc = mode == 'max1_lowest_ask'
        gp = g[is_p].sort_values(['ask', 'leg_idx'], ascending=[asc, True]).drop_duplicates('player_key')
        return pd.concat([gp, g[~is_p]]).sort_values('leg_idx')
    raise ValueError(mode)

def eval_ticket_set(groups, mode=None, transform=None):
    rows = []
    for combo, g in groups.items():
        k = apply_player_cap(g, mode) if mode else (transform(g) if transform else g)
        if len(k) < 2 or k.ask.isna().any():
            continue
        imp = float(np.prod(k.ask.values))
        rows.append({'combo': combo, 'date': g.slate.iloc[0], 'anchor': anchor_game(k), 'n_legs': len(k), 'n_orig': len(g),
                     'won': bool(k.hit.sum() == len(k)), 'indep': imp, 'mult': 1 / imp if imp > 0 else np.nan,
                     'n_bust': int(len(k) - k.hit.sum()), 'sports': ','.join(sorted(set(k.sport))),
                     'any_in_game': bool(k.in_game.any())})
    return pd.DataFrame(rows)

# ================= TRACK 2 =================
def stress_summary(R,pay):
 e=basic(R,pay)
 if len(R)==0:return e
 ret=np.asarray(pay,float)-1
 dates=sorted(R.date.unique())
 mid=len(dates)//2
 h1=set(dates[:mid]);h2=set(dates[mid:])
 for lab,hs in [('first_half',h1),('second_half',h2)]:
  z=R.date.isin(hs).values
  e[lab]=basic(R[z].reset_index(drop=True),np.asarray(pay)[z])
  if z.any():
   e[lab]['start']=min(hs);e[lab]['end']=max(hs)
 lo={}
 for d in dates:
  z=(R.date!=d).values
  if z.any():lo[str(d)]=float(ret[z].mean())
 e['lodo']={'min':min(lo.values()) if lo else None,'max':max(lo.values()) if lo else None,
   'positive_folds':int(sum(v>0 for v in lo.values())),'folds':len(lo),'by_date':lo}
 e['date_bootstrap_ci95']=date_boot_mean(ret,R.date.values,5000)
 fwd=set(sorted(ALL_DATES)[8:])
 z=R.date.isin(fwd).values
 e['forward']=basic(R[z].reset_index(drop=True),np.asarray(pay)[z])
 return e

def stress_ticket(T,R,name,curve,old,base=None,primary=True):
 if len(R)==0:return {'tickets':0}
 R=R.reset_index(drop=True)
 pay=payout(R,curve)
 e=stress_summary(R,pay)
 sens={}
 scenarios={'fine_empirical':('curve','empirical'),'isotonic':('curve','isotonic'),
            'loglinear':('curve','loglinear'),'loglog':('curve','loglog'),'afl6_coarse':('old',None)}
 for sn,(typ,m) in scenarios.items():
  pp=R.won.values.astype(float)*R.mult.values*(old(R.mult.values) if typ=='old' else curve(R.mult.values,m))
  sens[sn]=dict(ev=float(pp.mean()-1),ex_top1=excl(pp,1),ex_top3=excl(pp,3))
 pp=R.won.values.astype(float)*add_fee_to_allin(price(R,curve))
 sens['extra_fee_double_count']=dict(ev=float(pp.mean()-1),ex_top1=excl(pp,1),ex_top3=excl(pp,3))
 for ratio in [.80,.85,.90,.95,1.0]:
  pp=R.won.values.astype(float)*R.mult.values*ratio
  sens[f'flat_{ratio:.2f}']=dict(ev=float(pp.mean()-1),ex_top1=excl(pp,1),ex_top3=excl(pp,3))
 e['rfq_sensitivity']=sens
 bands=[]
 bi=bin_idx(R.mult.values)
 for i,l in enumerate(FLAB):
  z=bi==i
  if z.any():
   bands.append(dict(bin=l,tickets=int(z.sum()),ev=float(pay[z].mean()-1),
      mean_ratio=float(curve(R.mult.values[z]).mean())))
 e['by_rfq_band']=bands

 A,B=rfq_data()
 # 5,000 date-clustered RFQ bootstrap draws, separate from outcome bootstrap.
 evs=[]
 won=R.won.values.astype(float);mult=R.mult.values.astype(float)
 for w in bootstrap_weights(A,5000,seed=200+SHARD):
  c=Curve(A,w)
  evs.append(float(np.mean(won*mult*c(mult))-1))
 e['rfq_bootstrap_ci95']=ci(evs)

 def log_level(label,RR,pp,fam,prim=False):
  if len(RR)==0:return
  mean_test('T2',fam,f'{name} | {label}',np.asarray(pp)-1,RR.date,RR.anchor,
    level=float(np.mean(pp)-1),kind='strategy',primary=prim,ex_top=excl(pp,1),ex_top3=excl(pp,3),
    unique_games=all_games(RR),shadow=bool(RR.sports.map(lambda x:set(str(x).split(','))=={'NCAAB'}).all()))
 log_level('net ROI',R,pay,'T2_primary' if primary else 'T2_timing_sensitivity',primary)
 dates=sorted(R.date.unique());mid=len(dates)//2
 for lab,hs in [('first_half',set(dates[:mid])),('second_half',set(dates[mid:]))]:
  z=R.date.isin(hs).values
  log_level(lab,R[z],pay[z],'T2_stress')
 for k in [1,3]:
  idx=np.argsort(-pay,kind='stable')[:k];z=np.ones(len(R),bool);z[idx]=False
  log_level(f'exclude_top_{k}',R[z],pay[z],'T2_stress')
 for sn,(typ,m) in scenarios.items():
  if sn=='fine_empirical':continue
  pp=won*mult*(old(mult) if typ=='old' else curve(mult,m))
  log_level(sn,R,pp,'T2_stress')
 pp=won*add_fee_to_allin(price(R,curve))
 log_level('extra_fee_double_count',R,pp,'T2_stress')
 for ratio in [.80,.85,.90,.95,1.0]:
  log_level(f'flat_ratio_{ratio:.2f}',R,won*mult*ratio,'T2_stress')

 if base is not None and len(base):
  bb=base.copy();bb['base_ret']=payout(bb,curve)-1
  rr=R.copy();rr['ret']=pay-1
  M=rr.merge(bb[['combo','base_ret']],on='combo',how='inner')
  delta=M.ret.values-M.base_ret.values
  e['paired_improvement']=dict(n=len(M),delta=float(delta.mean()),ci95=date_boot_mean(delta,M.date.values))
  row=mean_test('T2','T2_primary' if primary else 'T2_timing_sensitivity',f'{name} | paired improvement vs baseline',
     delta,M.date,M.anchor,level=float(M.ret.mean()),kind='improvement',primary=primary,
     ex_top=excl(M.ret.values+1,1),ex_top3=excl(M.ret.values+1,3),unique_games=all_games(M))
  e['paired_improvement'].update(t_game=row['t_game'],t_date=row['t_date'])
  # Skip-as-cash comparison: removed tickets contribute zero return.
  allb=bb[['combo','date','anchor','base_ret','games']].copy()
  mapped=rr.set_index('combo').ret
  allb['new_ret']=allb.combo.map(mapped).fillna(0.)
  dd=(allb.new_ret-allb.base_ret).values
  row=mean_test('T2','T2_stress',f'{name} | improvement with removed tickets as cash',dd,allb.date,allb.anchor,
       level=float(allb.new_ret.mean()),kind='improvement',unique_games=all_games(allb))
  e['cash_for_removed_tickets']=dict(n=len(allb),delta=float(dd.mean()),level=float(allb.new_ret.mean()),
       t_game=row['t_game'],t_date=row['t_date'])
 return e

def real_filtered(T,threshold):
 G=ticket_groups(T)
 return eval_ticket_set(G,transform=lambda g:g[(~g.in_game)&(g.ask>=threshold)])

def add_games(R,T,threshold=None):
 if len(R)==0:return R
 G=ticket_groups(T)
 games=[]
 for c in R.combo:
  g=G[c]
  if threshold is not None:g=g[(~g.in_game)&(g.ask>=threshold)]
  games.append(tuple(sorted(set(g.game_key))))
 R=R.copy();R['games']=games
 return R

def stress_legs(T,scope,curve,confirmed=False):
 D=T.drop_duplicates('leg_key').copy()
 D=D[D.ask>=.80].copy()
 if scope=='NBA':D=D[D.sport=='NBA'].copy()
 if confirmed:D=D[(D.timing=='pregame')|D.in_game].copy()
 D=D.reset_index(drop=True)
 keep=((~D.in_game)&(D.ask>=.85)&(~D.nba_prot_yes)&(~D.nba_pts_yes)).values
 K=D[keep].copy().reset_index(drop=True)
 cost=K.ask.values+.07*K.ask.values*(1-K.ask.values)
 pay=K.hit.values/cost
 R=pd.DataFrame(dict(date=K.game_date,anchor=K.game_key,n_legs=1,won=K.hit,indep=K.ask,mult=1/K.ask))
 e=stress_summary(R,pay)
 e['baseline_n']=len(D);e['baseline_roi']=float(D.roi.mean())
 e['improvement']=float(K.roi.mean()-D.roi.mean())
 name=f'C | {scope}'+(' | confirmed timing' if confirmed else '')
 fam='T2_timing_sensitivity' if confirmed else 'T2_primary'
 mean_test('T2',fam,name+' | standalone net ROI',K.roi.values,K.game_date,K.game_key,
   level=float(K.roi.mean()),kind='strategy',primary=not confirmed,ex_top=excl(pay,1),ex_top3=excl(pay,3))
 row=kept_test('T2',fam,name+' | improvement vs baseline',D.roi.values,keep,D.game_date,D.game_key,
   level=float(K.roi.mean()),kind='improvement',primary=not confirmed,ex_top=excl(pay,1),ex_top3=excl(pay,3))
 e['improvement_t_game']=row['t_game'];e['improvement_t_date']=row['t_date']

 def subset_log(label,mask,drop_indices=None):
  DD=D[mask].copy().reset_index(drop=True)
  kk=((~DD.in_game)&(DD.ask>=.85)&(~DD.nba_prot_yes)&(~DD.nba_pts_yes)).values
  if drop_indices is not None:
   remove=set(drop_indices)
   orig=np.where(mask)[0]
   z=np.array([i not in remove for i in orig])
   DD=DD[z].reset_index(drop=True);kk=kk[z]
  if kk.sum()<3:return {}
  yy=DD.roi.values;pp=yy[kk]+1
  lev=mean_test('T2','T2_stress',name+' | '+label+' | standalone net ROI',yy[kk],DD.game_date.values[kk],DD.game_key.values[kk],
      level=float(yy[kk].mean()),kind='strategy',ex_top=excl(pp,1),ex_top3=excl(pp,3))
  de=kept_test('T2','T2_stress',name+' | '+label+' | improvement vs baseline',yy,kk,DD.game_date,DD.game_key,
      level=float(yy[kk].mean()),kind='improvement',ex_top=excl(pp,1),ex_top3=excl(pp,3))
  return dict(n=int(kk.sum()),roi=float(yy[kk].mean()),baseline=float(yy.mean()),delta=float(yy[kk].mean()-yy.mean()),
       delta_t_game=de['t_game'] if de else None,delta_t_date=de['t_date'] if de else None)

 dates=sorted(D.game_date.unique());mid=len(dates)//2
 e['comparison_halves']={}
 for lab,hs in [('first_half',dates[:mid]),('second_half',dates[mid:])]:
  e['comparison_halves'][lab]=subset_log(lab,D.game_date.isin(hs).values)
 ki=np.where(keep)[0]
 order=ki[np.argsort(-pay,kind='stable')]
 e['comparison_ex_top']={}
 for k in [1,3]:
  e['comparison_ex_top'][str(k)]=subset_log(f'exclude_top_{k}',np.ones(len(D),bool),order[:k])

 # Date-cluster bootstrap for paired improvement.
 tmp=pd.DataFrame({'d':D.game_date,'a':np.where(keep,D.roi,0),'na':keep.astype(int),'b':D.roi,'nb':1}).groupby('d').sum()
 rng=np.random.default_rng(300+SHARD)
 ix=rng.integers(0,len(tmp),size=(5000,len(tmp)))
 ar=tmp.values
 sums=ar[ix].sum(axis=1)
 delta=sums[:,0]/np.maximum(sums[:,1],1)-sums[:,2]/sums[:,3]
 e['improvement_ci95']=ci(delta)
 lo=[]
 for d in dates:
  z=D.game_date.values!=d
  if (z&keep).any():
   lo.append(float(D.roi.values[z&keep].mean()-D.roi.values[z].mean()))
 e['improvement_lodo']={'min':min(lo),'max':max(lo),'positive_folds':int(sum(v>0 for v in lo)),'folds':len(lo)}

 # Single legs do not use RFQ. Show a fixed 3-leg combo sensitivity using the same filtered legs.
 combos=daily_tickets(filter_c(D),3,minask=.85)
 sens={'single_leg_direct_taker':{'ev':float(K.roi.mean()),'note':'Standalone singles incur Kalshi taker fee and no RFQ haircut.'}}
 if len(combos):
  for m in MODELS:
   pp=payout(combos,curve,m)
   sens['filtered_3leg_'+m]=basic(combos,pp)
   mean_test('T2','T2_stress',name+f' | filtered 3-leg {m}',pp-1,combos.date,combos.anchor,
      level=float(pp.mean()-1),kind='strategy',ex_top=excl(pp,1),ex_top3=excl(pp,3),unique_games=all_games(combos))
 e['rfq_sensitivity']=sens
 return e

def track2(T,s):
 A,B=rfq_data();curve=Curve(A);old=Haircut(rfq_table())
 out={}
 if 9<=s<=12:
  K=[12,12,16,16][s-9];ex=s in (10,12)
  D=pregame(T);D=D[D.ask>=.80]
  if ex:D=D[D.sport!='NCAAB']
  R=grid_tickets(D,K,teamcap=1)
  name=f'A | K={K} | '+('ex_NCAAB' if ex else 'all_core')
  out[name]=stress_ticket(T,R,name,curve,old)
 elif s in (13,14):
  base=add_games(eval_ticket_set(ticket_groups(T)),T)
  for th in ([.88] if s==13 else [.85,.90]):
   R=add_games(real_filtered(T,th),T,th)
   name=f'B | remove in-game and ask<{th:.2f}'
   out[name]=stress_ticket(T,R,name,curve,old,base=base)
 elif s in (15,16):
  scope='ALL' if s==15 else 'NBA'
  out['C | '+scope]=stress_legs(T,scope,curve)
 elif s==17:
  # Confirmed-timing sensitivity; unknown timing is excluded.
  Tc=T[(T.timing=='pregame')|T.in_game].copy()
  for K in [12,16]:
   D=pregame(Tc,confirmed=True);D=D[(D.ask>=.80)&(D.sport!='NCAAB')]
   R=grid_tickets(D,K,teamcap=1)
   name=f'A confirmed | K={K} | ex_NCAAB'
   out[name]=stress_ticket(Tc,R,name,curve,old,primary=False)
  for scope in ['ALL','NBA']:
   out['C confirmed | '+scope]=stress_legs(T,scope,curve,confirmed=True)
 return {'structures':out}

# ================= TRACK 3 =================
def leg_summary(D):
 if len(D)==0:return {'n':0}
 return dict(n=int(len(D)),games=int(D.game_key.nunique()),dates=int(D.game_date.nunique()),
   bust_rate=float(D.bust.mean()),mean_ask=float(D.ask.mean()),excess_bust=float(D.excess_bust.mean()),
   roi_net=float(D.roi.mean()))

def contrast(D,a,b,label,scope,shadow=False,diagnostic=False):
 a=np.asarray(a,bool);b=np.asarray(b,bool)
 out={'exposed':leg_summary(D[a]),'comparison':leg_summary(D[b])}
 if a.sum()<2 or b.sum()<2:return out
 for col in ['bust','excess_bust']:
  row=diff_test('T3','T3_postgame' if diagnostic else 'T3_pregame',f'{scope} | {label} | {col}',
     D[col].values,a,b,D.game_date.values,D.game_key.values,kind='diagnostic',shadow=shadow)
  if row:
   out[col+'_difference']=dict(effect=row['effect'],t_game=row['t_game'],t_date=row['t_date'],p=row['p_conservative'])
 return out

def add_total_class(D):
 D=D.copy()
 # Compare each total with the median closing total of earlier games in the same sport.
 D['total_class']='unknown'
 games=D[['sport','game_key','game_date','total_line']].drop_duplicates('game_key')
 mapping={}
 for sp,g in games.groupby('sport'):
  g=g[g.total_line.notna()].sort_values('game_date')
  for d,z in g.groupby('game_date'):
   past=g[g.game_date<d].total_line
   if len(past)<5:continue
   med=float(past.median())
   for r in z.itertuples():
    mapping[r.game_key]='high' if r.total_line>med else 'low' if r.total_line<med else 'equal'
 D['total_class']=D.game_key.map(mapping).fillna('unknown')
 return D

def blowout(D,scope,thr,shadow=False):
 P=D[D.is_prop.astype(bool)&(D.ask>=thr)].copy().reset_index(drop=True)
 P=add_total_class(P)
 out={'coverage':{'pregame_props':len(P),'with_closing_spread':int(P.abs_spread.notna().sum()),
      'with_closing_total':int(P.total_line.notna().sum()),'with_favorite_side':int(P.fav_side.isin(['favorite','underdog']).sum())},
      'tests':{}}
 S=P[P.abs_spread.notna()].reset_index(drop=True)
 applicable=S.sport.isin(['NBA','NFL','NCAAB']).values
 for th in [7.5,10.5,13.5]:
  a=applicable&(S.abs_spread.values>=th);b=applicable&(S.abs_spread.values<th)
  lab=f'abs closing spread >= {th}'
  out['tests'][lab]=contrast(S,a,b,lab,f'{scope} ask>={thr}',shadow)
  for side in ['favorite','underdog']:
   aa=a&(S.fav_side.values==side);bb=b&(S.fav_side.values==side)
   lab=f'{side} | abs closing spread >= {th}'
   out['tests'][lab]=contrast(S,aa,bb,lab,f'{scope} ask>={thr}',shadow)
 out['tests']['favorite vs underdog']=contrast(S,S.fav_side.values=='favorite',S.fav_side.values=='underdog',
     'favorite vs underdog',f'{scope} ask>={thr}',shadow)
 out['tests']['high vs low closing total']=contrast(P,P.total_class.values=='high',P.total_class.values=='low',
     'high vs low closing total',f'{scope} ask>={thr}',shadow)
 return out

def microstructure(D,scope,mode,shadow=False):
 D=D[D.ask>=.80].copy().reset_index(drop=True)
 out={}
 cols={'family':['family'],'ask_side':['ask_band','side'],'all':['family','ask_band','side']}[mode]
 for col in cols:
  out[col]={}
  for val in sorted(D[col].dropna().unique()):
   a=(D[col]==val).values
   e=leg_summary(D[a])
   z=D[a]
   if len(z)>=3:
    pay=z.roi.values+1
    row=mean_test('T3','T3_pregame',f'{scope} | {col}={val} | excess bust',z.excess_bust.values,z.game_date,z.game_key,
       kind='diagnostic',shadow=shadow)
    e['excess_t_game']=row['t_game'];e['excess_t_date']=row['t_date']
    row2=mean_test('T3','T3_pregame',f'{scope} | {col}={val} | net ROI',z.roi.values,z.game_date,z.game_key,
       level=float(z.roi.mean()),kind='strategy',shadow=shadow,ex_top=excl(pay,1),ex_top3=excl(pay,3))
    e['roi_t_game']=row2['t_game'];e['roi_t_date']=row2['t_date']
    if (~a).sum()>=3:
     rr=diff_test('T3','T3_pregame',f'{scope} | {col}={val} vs rest | excess bust',D.excess_bust.values,a,~a,
          D.game_date.values,D.game_key.values,kind='diagnostic',shadow=shadow)
     if rr:e['vs_rest_excess']={'effect':rr['effect'],'t_game':rr['t_game'],'t_date':rr['t_date']}
   out[col][str(val)]=e
 return out

def make_pairs(D,seed=42,max_per_game=200):
 # One deterministic YES floor per player/game: highest ask, chosen without outcomes.
 Y=D[D.is_prop.astype(bool)&(D.side=='yes')&D.player_key.notna()].copy()
 Y=Y.sort_values(['ask','leg_key'],ascending=[False,True]).drop_duplicates(['game_key','player_key'])
 Y=Y.sort_values(['game_date','game_key','player_key']).reset_index(drop=True)
 rng=np.random.default_rng(seed)
 rows=[]
 def add(i,j,rel):
  a=Y.iloc[i];b=Y.iloc[j]
  pa=1-a.ask;pb=1-b.ask
  joint=float(a.bust*b.bust)
  rows.append(dict(date=a.game_date,game=a.game_key,game2=b.game_key,sport=a.sport,relation=rel,
    same_team=bool(isinstance(a.mapped_team,str) and a.mapped_team==b.mapped_team),
    joint=joint,expected=float(pa*pb),cov=float((a.bust-pa)*(b.bust-pb)),
    za=float((a.bust-pa)/np.sqrt(pa*a.ask)),zb=float((b.bust-pb)/np.sqrt(pb*b.ask)),
    abs_spread=a.abs_spread,final_margin=a.final_margin))
 for d,S in Y.groupby('game_date',sort=True):
  ix=S.index.values
  for g,G in S.groupby('game_key',sort=True):
   gi=G.index.values
   pairs=[(gi[i],gi[j]) for i in range(len(gi)) for j in range(i+1,len(gi))]
   if len(pairs)>max_per_game:
    pairs=[pairs[k] for k in rng.choice(len(pairs),max_per_game,replace=False)]
   for i,j in pairs:add(i,j,'same_game')
   # Match cross-game sample size to same-game pairs, with at least one per leg when possible.
   other=ix[Y.game_key.values[ix]!=g]
   if len(other)==0:continue
   target=max(len(pairs),len(gi))
   made=0;tries=0
   while made<target and tries<target*20:
    tries+=1
    i=int(rng.choice(gi));j=int(rng.choice(other))
    if Y.player_key.iloc[i]==Y.player_key.iloc[j]:continue
    add(i,j,'cross_game');made+=1
 return pd.DataFrame(rows)

def pair_summary(P):
 if len(P)==0:return {'pairs':0}
 corr=None
 if len(P)>2 and P.za.std()>0 and P.zb.std()>0:
  corr=float(np.corrcoef(P.za,P.zb)[0,1])
 return dict(pairs=int(len(P)),games=int(P.game.nunique()),dates=int(P.date.nunique()),
   joint_bust=float(P.joint.mean()),expected_joint=float(P.expected.mean()),
   covariance=float(P['cov'].mean()),residual_correlation=corr,
   lift=float(P.joint.mean()/P.expected.mean()) if P.expected.mean()>0 else None)

def cobust(D,thr,scope='ALL'):
 P=D[D.ask>=thr].copy()
 pairs=make_pairs(P)
 if len(pairs)==0:return {'pairs':0}
 out={'groups':{},'contrasts':{}}
 same=pairs.relation.values=='same_game';cross=~same
 groups={'same_game_different_players':same,'cross_game':cross,
   'same_game_same_team':same&pairs.same_team.values,
   'same_game_opponents':same&~pairs.same_team.values}
 applicable=pairs.sport.isin(['NBA','NFL','NCAAB']).values
 for th in [7.5,10.5,13.5]:
  known=pairs.abs_spread.notna().values&applicable
  groups[f'same_game_close_ge_{th}']=same&known&(pairs.abs_spread.values>=th)
  groups[f'same_game_close_lt_{th}']=same&known&(pairs.abs_spread.values<th)
  groups[f'cross_game_anchor_close_ge_{th}']=cross&known&(pairs.abs_spread.values>=th)
 final_th=pairs.sport.map({'NBA':20,'NFL':17,'NCAAB':20,'NCAAF':21,'NHL':3,'MLB':5}).values
 fk=pairs.final_margin.notna().values
 groups['same_game_final_blowout']=same&fk&(pairs.final_margin.values>=final_th)
 groups['same_game_final_close']=same&fk&(pairs.final_margin.values<final_th)
 groups['cross_game_anchor_final_blowout']=cross&fk&(pairs.final_margin.values>=final_th)
 for name,z in groups.items():
  Q=pairs[z]
  out['groups'][name]=pair_summary(Q)
  if len(Q)>=3:
   shadow=bool((Q.sport=='NCAAB').all())
   row=mean_test('T3','T3_postgame' if 'final' in name else 'T3_cobust',
      f'{scope} ask>={thr} | {name} | residual covariance',Q['cov'].values,Q.date,Q.game,
      kind='diagnostic',shadow=shadow)
   out['groups'][name].update(t_game=row['t_game'],t_date=row['t_date'])
 tests=[('same_game_different_players','cross_game')]
 for th in [7.5,10.5,13.5]:
  tests += [(f'same_game_close_ge_{th}',f'same_game_close_lt_{th}'),
            (f'same_game_close_ge_{th}',f'cross_game_anchor_close_ge_{th}')]
 tests += [('same_game_final_blowout','same_game_final_close'),
           ('same_game_final_blowout','cross_game_anchor_final_blowout')]
 for a,b in tests:
  row=diff_test('T3','T3_postgame' if 'final' in a else 'T3_cobust',
    f'{scope} ask>={thr} | {a} vs {b} | covariance',pairs['cov'].values,groups[a],groups[b],
    pairs.date.values,pairs.game.values,kind='diagnostic')
  if row:out['contrasts'][a+' vs '+b]={k:row[k] for k in ['effect','t_game','t_date','p_conservative']}
 return out

def veto_mask(D,th):
 if th is None:return np.zeros(len(D),bool)
 return (D.is_prop.astype(bool)&D.sport.isin(['NBA','NFL','NCAAB'])&D.abs_spread.notna()&(D.abs_spread>=th)).values

def walkforward_veto(D,filtered=False,log=True):
 X=filter_c(D) if filtered else D[(D.ask>=.80)&D.is_prop.astype(bool)].copy()
 X=X[~X.in_game].sort_values(['game_date','leg_key']).reset_index(drop=True)
 dates=sorted(X.game_date.unique())
 decisions=[];parts=[]
 for j,d in enumerate(dates):
  if j<8:continue
  past=X[X.game_date<d]
  best=None;best_score=0.
  for th in [7.5,10.5,13.5]:
   v=veto_mask(past,th)
   if v.sum()<30 or past.loc[v,'game_key'].nunique()<10:continue
   kept=past.loc[~v,'roi'].mean();allr=past.roi.mean()
   score=float(kept-allr)
   # Require the vetoed legs themselves to have worse ask-adjusted busts.
   if score>best_score and past.loc[v,'excess_bust'].mean()>past.loc[~v,'excess_bust'].mean():
    best=th;best_score=score
  cur=X[X.game_date==d].copy()
  cur['veto']=veto_mask(cur,best)
  cur['threshold']=np.nan if best is None else best
  parts.append(cur)
  decisions.append(dict(date=d,threshold=best,training_max_date=str(past.game_date.max()) if len(past) else None,
                        legs=len(cur),vetoed=int(cur.veto.sum())))
 if not parts:return {'clears':False},X.iloc[0:0]
 W=pd.concat(parts,ignore_index=True)
 keep=~W.veto.values
 out=dict(filtered=filtered,baseline=leg_summary(W),kept=leg_summary(W[keep]),vetoed=leg_summary(W[~keep]),
          decisions=decisions,delta_roi=float(W.loc[keep,'roi'].mean()-W.roi.mean()))
 row=None
 if log:
  name='filtered' if filtered else 'pregame_props'
  row=kept_test('T3','T3_walkforward',f'{name} | walk-forward blowout veto improvement',W.roi.values,keep,
      W.game_date.values,W.game_key.values,level=float(W.loc[keep,'roi'].mean()),kind='improvement')
  if row:out['test']={k:row[k] for k in ['effect','t_game','t_date','p_conservative']}
  for th in [7.5,10.5,13.5]:
   kk=~veto_mask(W,th)
   rr=kept_test('T3','T3_walkforward',f'{name} | fixed closing spread veto >= {th} | forward improvement',
      W.roi.values,kk,W.game_date.values,W.game_key.values,
      level=float(W.loc[kk,'roi'].mean()) if kk.any() else None,kind='improvement')
   out[f'fixed_{th}']=dict(kept=leg_summary(W[kk]),vetoed=leg_summary(W[~kk]),
       delta=rr['effect'] if rr else None,t_game=rr['t_game'] if rr else None,t_date=rr['t_date'] if rr else None)
 else:
  if keep.sum()>=2 and (~keep).sum()>0:
   y=W.roi.values;inf=-(y-y.mean())/len(y);inf[keep]+=(y[keep]-y[keep].mean())/keep.sum()
   ef=float(y[keep].mean()-y.mean())
   a=test_values(ef,inf,W.game_key.values);b=test_values(ef,inf,W.game_date.values)
   out['test']=dict(effect=ef,t_game=a['t'],t_date=b['t'])
 t=out.get('test',{})
 out['clears']=bool(out['vetoed'].get('n',0)>0 and t.get('t_game') is not None and t.get('t_date') is not None
    and t['t_game']>=2 and t['t_date']>=2 and out['delta_roi']>0)
 out['clearance_rule']='Walk-forward improvement > 0 and game/date clustered t >= 2; promotion still requires the full bar.'
 return out,W

def track3(T,s):
 D=context(pregame(T,confirmed=(s==29)))
 out={'pregame_legs':len(D),'timing':D.timing.value_counts().to_dict()}
 if s in (18,19):
  thr=.80 if s==18 else .85
  out['blowout']=blowout(D,'ALL',thr)
 elif s in (20,21,22):
  sp={20:'NBA',21:'NFL',22:'NCAAB'}[s]
  out['by_threshold']={str(th):blowout(D[D.sport==sp].copy(),sp,th,shadow=sp=='NCAAB') for th in [.80,.85]}
 elif s==23:
  out['by_sport']={}
  for sp in ['NHL','NCAAF','MLB']:
   out['by_sport'][sp]={str(th):blowout(D[D.sport==sp].copy(),sp,th) for th in [.80,.85]}
 elif s==24:
  out['microstructure']=microstructure(D,'ALL','family')
  out['family_by_side']={}
  for side in ['yes','no']:
   out['family_by_side'][side]=microstructure(D[D.side==side].copy(),'ALL '+side,'family')
  out['sog_note']='SOG is reported only if present in the staged real-Kalshi leg exports.'
 elif s==25:
  out['microstructure']=microstructure(D,'ALL','ask_side')
  out['by_sport']={sp:microstructure(D[D.sport==sp].copy(),sp,'ask_side',shadow=sp=='NCAAB') for sp in CORE}
 elif s in (26,27):
  out['cobust']=cobust(D,.80 if s==26 else .85)
 elif s==28:
  out['walkforward'],_=walkforward_veto(D,False,True)
  out['walkforward_filtered'],_=walkforward_veto(D,True,True)
 elif s==29:
  out['blowout']=blowout(D,'confirmed pregame',.80)
  out['microstructure']=microstructure(D,'confirmed pregame','all')
  out['cobust']=cobust(D,.80,'confirmed pregame')
 return out

# ================= TRACK 4 =================
def solve_edge(R,effective):
 if len(R)==0:return {'edge_pp':None,'status':'no_tickets'}
 A=np.array([list(a) for a in R.asks],float)
 m=np.asarray(effective,float)
 def ev(d):
  return float(np.mean(np.prod(np.clip(A+d,0,1),axis=1)*m)-1)
 if ev(1.0)< -1e-12:
  return {'edge_pp':None,'status':'impossible','ev_if_certain':ev(1.0),'ev_at_zero_edge':ev(0)}
 lo,hi=-1.,1.
 for _ in range(70):
  mid=(lo+hi)/2
  if ev(mid)>=0:hi=mid
  else:lo=mid
 d=(lo+hi)/2
 return {'edge_pp':float(d*100),'status':'ok','ev_at_zero_edge':ev(0),'ev_if_certain':ev(1)}

def simulate_portfolio(R,method):
 active=1.;reserve=0.;peak=1.;maxdd=0.;staked=0.;bets=0;ruin=None;stopped=False
 daily_returns=[];stakes=[]
 for j,r in R.iterrows():
  if active<=1e-12:
   if ruin is None:ruin=r.date
   daily_returns.append(0.);continue
  if stopped:
   daily_returns.append(0.);continue
  before=active+reserve
  if method=='flat':
   stake=1.
  elif method=='quarter_kelly':
   m=float(r.effective);p=float(r.p_est)
   f=max(0.,(p*m-1)/(m-1)) if m>1 else 0.
   stake=active*min(.25,.25*f)
  else:stake=active
  pnl=stake*(float(r.effective)*float(r.won)-1)
  staked+=stake
  if stake>0:bets+=1
  if method=='flat':
   active+=pnl
   # Flat accounting tracks cumulative profit from an initial $1; it may go negative.
   daily_returns.append(pnl)
  else:
   active+=pnl
   if method=='bank_50c' and pnl>0:
    take=min(.50,pnl)
    active-=take;reserve+=take
   if method.startswith('stop_') and active+reserve>=float(method.split('_')[1]):
    stopped=True
   daily_returns.append((active+reserve)/before-1 if before>0 else 0.)
  total=active+reserve
  peak=max(peak,total)
  if peak>0:maxdd=max(maxdd,(peak-total)/peak)
 total=active+reserve
 return dict(method=method,slates=int(len(R)),bets=int(bets),ending_total=float(total),
   active=float(active),banked=float(reserve),profit=float(total-1),total_staked=float(staked),
   roi_on_stake=float((total-1)/staked) if staked>0 else 0.,
   max_drawdown=float(maxdd),ruined_on=ruin,stopped_at_target=bool(stopped))

def track4(T,s):
 ks={30:[1,2],31:[3],32:[4,5],33:[10],34:[12],35:[16]}[s]
 A,B=rfq_data()
 D=context(pregame(T))
 vf,Wf=walkforward_veto(D,True,log=False)
 vb,Wb=walkforward_veto(D,False,log=False)
 use_veto=bool(vf.get('clears',False))
 veto_by_date={r['date']:r['threshold'] for r in vf.get('decisions',[])}
 fullcurve=Curve(A)

 # RFQ uncertainty curves for edge sensitivity.
 boot=[]
 for w in bootstrap_weights(A,1000,seed=400+s):
  boot.append(Curve(A,w))

 out={'veto':{'filtered_clears':use_veto,'base_clears':bool(vb.get('clears',False)),
              'filtered_delta':vf.get('delta_roi'),'filtered_test':vf.get('test')},'K':{}}
 dates=sorted(D.game_date.unique())
 forward=dates[8:]
 for K in ks:
  pools={'baseline':D[D.ask>=.80].copy(),'filtered':filter_c(D)}
  if use_veto:
   parts=[]
   for d,S in pools['filtered'].groupby('game_date'):
    th=veto_by_date.get(d)
    parts.append(S[~veto_mask(S,th)])
   pools['filtered_plus_veto']=pd.concat(parts,ignore_index=True) if parts else pools['filtered'].iloc[0:0]
  ko={}
  for pn,P in pools.items():
   R=daily_tickets(P,K,minask=.85 if pn!='baseline' else .80)
   if len(R)==0:
    ko[pn]={'tickets':0};continue
   rows=[]
   for j,r in R.iterrows():
    if r.date not in forward:continue
    past_rfq=A[A.date<r.date]
    if len(past_rfq)<10:continue
    c=Curve(past_rfq)
    if K==1:
     a=float(r.indep);eff=1/(a+.07*a*(1-a))
    else:eff=float(r.mult*c(np.array([r.mult]))[0])
    past=R[R.date<r.date]
    # Shrink historical outcome/implied ratio toward 1 with 10 prior tickets.
    prior=10.
    ratio=(float(past.won.sum())+prior*float(past.indep.mean() if len(past) else r.indep))/(float(past.indep.sum())+prior*float(past.indep.mean() if len(past) else r.indep))
    p_est=float(np.clip(r.indep*ratio,0,1))
    rr=r.to_dict();rr.update(effective=eff,p_est=p_est,rfq_training_max=str(past_rfq.date.max()))
    assert rr['rfq_training_max']<rr['date']
    rows.append(rr)
   W=pd.DataFrame(rows)
   e={}
   if len(W):
    pay=W.won.values.astype(float)*W.effective.values
    e['walkforward']=basic(W,pay)
    e['walkforward']['date_bootstrap_ci95']=date_boot_mean(pay-1,W.date.values)
    e['portfolios']={}
    for method in ['flat','quarter_kelly','bank_50c','stop_2','stop_3','stop_5','compound']:
     sim=simulate_portfolio(W,method)
     e['portfolios'][method]=sim
     if method=='flat':
      yy=pay-1
     elif method=='quarter_kelly':
      # Daily account returns; log each allocation rule.
      active=1.;yy=[]
      for _,r in W.iterrows():
       m=float(r.effective);p=float(r.p_est)
       f=max(0.,(p*m-1)/(m-1)) if m>1 else 0.
       frac=min(.25,.25*f)
       yy.append(frac*(m*float(r.won)-1))
      yy=np.array(yy)
     else:
      # Record ticket returns while the strategy remains active.
      yy=np.zeros(len(W));active=1.;reserve=0.;stop=False
      for j,r in W.iterrows():
       if active<=1e-12 or stop:continue
       before=active+reserve
       pnl=active*(float(r.effective)*float(r.won)-1)
       active+=pnl
       if method=='bank_50c' and pnl>0:
        take=min(.5,pnl);active-=take;reserve+=take
       if method.startswith('stop_') and active+reserve>=float(method.split('_')[1]):stop=True
       yy[j]=(active+reserve)/before-1
      yy=np.asarray(yy)
     # Portfolio account returns are logged, but only flat unit-stake ROI is a promotion candidate.
     mean_test('T4','T4_portfolio',f'{pn} | K={K} | {method}',yy,W.date,W.anchor,
        level=float(np.mean(yy)),kind='strategy' if method=='flat' else 'portfolio_diagnostic',
        ex_top=excl(pay,1) if method=='flat' else None,ex_top3=excl(pay,3) if method=='flat' else None,
        unique_games=all_games(W))

    # Bootstrap portfolio paths over dates for terminal wealth.
    rng=np.random.default_rng(500+s*10+K)
    paths={m:[] for m in ['flat','quarter_kelly','bank_50c','stop_2','stop_3','stop_5','compound']}
    for b in range(500):
     ix=rng.integers(0,len(W),len(W))
     sample=W.iloc[ix].reset_index(drop=True)
     for m in paths:paths[m].append(simulate_portfolio(sample,m)['ending_total'])
    for m in paths:
     e['portfolios'][m]['bootstrap_terminal_ci95']=ci(paths[m])
     e['portfolios'][m]['bootstrap_median_terminal']=float(np.median(paths[m]))
     e['portfolios'][m]['bootstrap_probability_loss']=float(np.mean(np.asarray(paths[m])<1))

   # Break-even calibration edges use the full-sample curve and all available tickets.
   edges={}
   if K==1:
    a=R.indep.values
    edges['posted']=solve_edge(R,R.mult.values)
    edges['allin']=solve_edge(R,1/(a+.07*a*(1-a)))
    edges['extra_fee_double_count']=edges['allin']
   else:
    edges['posted']=solve_edge(R,R.mult.values)
    for model in MODELS:
     edges['allin' if model=='empirical' else model]=solve_edge(R,price(R,fullcurve,model))
    edges['extra_fee_double_count']=solve_edge(R,add_fee_to_allin(price(R,fullcurve)))
    # Lower and upper pointwise RFQ bands.
    mat=np.array([c(R.mult.values) for c in boot])
    edges['rfq_lower_band']=solve_edge(R,R.mult.values*np.quantile(mat,.025,axis=0))
    edges['rfq_upper_band']=solve_edge(R,R.mult.values*np.quantile(mat,.975,axis=0))
   e['breakeven_edge']=edges
   e['mean_ask']=float(np.mean([np.mean(a) for a in R.asks]))
   e['full_sample']=basic(R,payout(R,fullcurve))
   ko[pn]=e
  out['K'][str(K)]=ko
 return out

# ================= main =================
def main():
 global SHARD,ALL_DATES
 ap=argparse.ArgumentParser()
 ap.add_argument('--shard',type=int,default=None)
 a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 t0=time.time();OUT.mkdir(parents=True,exist_ok=True)
 res={'shard':SHARD,'version':'AFL-7'}
 try:
  verification={}
  base=find('ticket_legs.parquet').parent
  for p in sorted(base.iterdir()):
   low=p.name.lower()
   assert not any(x in low for x in ['.db','.sqlite','-wal','-shm','api_key']),p.name
   if p.suffix=='.parquet':
    df=pd.read_parquet(p)
    checks={}
    for c in ['game_date','slate_date_ticket','date_min','date_max','slate_date','date','date_et','close_date','max_game_date']:
     if c in df:
      v=df[c].dropna().astype(str)
      bad=int((v>MAXD).sum())
      assert bad==0,(p.name,c,bad)
      checks[c]={'max':str(v.max()) if len(v) else None,'rows_after_cutoff':bad}
    if 'sport' in df:assert set(df.sport.dropna()).issubset(set(CORE)),p.name
    verification[p.name]={'rows':len(df),'dates':checks}
  T=load()
  ALL_DATES=sorted(T.game_date.unique())
  assert (T.game_date<=MAXD).all()
  res['data']={'rows':len(T),'max_game_date':str(T.game_date.max()),
     'rows_ge_2026_12_27':int((T.game_date>='2026-12-27').sum()),
     'games_spanning_dates':int((T.groupby('game_key').game_date.nunique()>1).sum()),
     'verification':verification}
  if SHARD<=8:res['track']='T1';res['result']=track1(T,SHARD)
  elif SHARD<=17:res['track']='T2';res['result']=track2(T,SHARD)
  elif SHARD<=29:res['track']='T3';res['result']=track3(T,SHARD)
  elif SHARD<=35:res['track']='T4';res['result']=track4(T,SHARD)
  else:raise ValueError('bad shard')
  res['ledger']=LEDGER
  res['status']='ok'
 except Exception as e:
  res['status']='error';res['error']=repr(e);res['traceback']=traceback.format_exc()
 res['seconds']=time.time()-t0
 save('result.json',res)
 print(json.dumps({'shard':SHARD,'status':res['status'],'seconds':res['seconds'],'error':res.get('error')}))
 if res['status']!='ok':sys.exit(1)

if __name__=='__main__':main()
