#!/usr/bin/env python3
"""AFL-18 research and paper simulation only."""
import os,sys,json,math,argparse,hashlib,warnings,itertools
from pathlib import Path
import numpy as np,pandas as pd
from scipy import stats
warnings.filterwarnings('ignore')
IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'));OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
OUT.mkdir(parents=True,exist_ok=True)
ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=int(os.environ.get('AGENT37_SHARD_INDEX','0')))
SHARD=ap.parse_args().shard
CORE=['NBA','NFL','NHL','NCAAB','NCAAF','MLB'];CORE5=['NBA','NFL','NHL','NCAAF','MLB']
def find(n):
 h=sorted(IN.rglob(n))
 if not h:raise FileNotFoundError(n)
 return h[0]
def clean(o):
 if isinstance(o,dict):return {str(k):clean(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean(v) for v in o]
 if isinstance(o,np.ndarray):return clean(o.tolist())
 if isinstance(o,np.integer):return int(o)
 if isinstance(o,np.bool_):return bool(o)
 if isinstance(o,(float,np.floating)):return float(o) if np.isfinite(o) else None
 if o is pd.NA or o is pd.NaT:return None
 return o
def dump(p,o):Path(p).write_text(json.dumps(clean(o),indent=2,allow_nan=False))
PREP=find('preregistration.json');PRE=json.load(open(PREP))
assert len(PRE['primary_hypotheses'])==6
PMAP={h['description']:h['id'] for h in PRE['primary_hypotheses']}
CHECKS={}
def read(n):
 d=pd.read_parquet(find(n))
 for c in ['game_date','date']:
  if c in d:
   v=d[c].dropna().astype(str).str[:10]
   bad=int((v>='2026-12-27').sum());assert bad==0,(n,c,bad)
   CHECKS[n+':'+c]=dict(rows=len(d),max=str(v.max()) if len(v) else None,rows_ge_2026_12_27=bad)
 if 'sport' in d:assert set(d.sport.dropna().astype(str))<=set(CORE)
 return d
D=read('bets18.parquet');S=read('scores18.parquet')
assert (D.t<D.canonical_start).all()
assert (np.isfinite(D.u)&(D.u<=D.t)&(D.t-D.u<=600)).all()
D['book_norm']=D.book.replace({'williamhill_us':'williamhill_us','caesars':'williamhill_us'})
hours=(D.canonical_start-D.signal_t)/3600
D['time_bucket']=np.where(hours>6,'>6h',np.where(hours>=2,'2-6h','<2h'))
D['side_type']=np.where(D.market=='Total',np.where(D['first'],'Over','Under'),
 np.where(D.line<0,'Favorite',np.where(D.line>0,'Dog','Pickem')))
# Classify favorite/dog using the original signal line, even if delayed execution changes the line.
sig=D[D.execution=='contemporaneous'][['cohort','signal_id','side_type','line']].drop_duplicates(['cohort','signal_id'])
D=D.drop(columns='side_type').merge(sig.rename(columns={'line':'signal_line'}),on=['cohort','signal_id'],how='left',validate='many_to_one')
LEDGER=[];DETAILS={}

def cluster(effect,inf,labels):
 codes,uni=pd.factorize(pd.Series(labels).astype(str),sort=False);g=len(uni)
 if len(inf)<3 or g<2:return None,None
 sums=np.bincount(codes,weights=np.asarray(inf,float),minlength=g)
 se=math.sqrt(float((sums**2).sum())*g/(g-1))
 if se<=1e-14:return None,None
 t=float(effect/se)
 return t,float(2*stats.t.sf(abs(t),g-1))
def avg(d,c,scale=1):
 if c not in d or not len(d):return None
 v=pd.to_numeric(d[c],errors='coerce').to_numpy(float);v=v[np.isfinite(v)]
 return float(v.mean()*scale) if len(v) else None

def select(sc='pooled',mk='Total+Spread',bk='overall',ex='next',sp='CORE5',mask=None):
 z=D[D.selection==f'all_pregame|{bk}|clean']
 if sc=='unseen':z=z[z.cohort=='unseen']
 elif sc=='previous':z=z[z.cohort=='previous']
 elif sc=='pooled':z=z[(z.season>=2020)&(z.season<=2026)]
 else:raise ValueError(sc)
 z=z[z.sport.isin(CORE5)] if sp=='CORE5' else z[z.sport==sp]
 if mk!='Total+Spread':z=z[z.market==mk]
 if mask is not None:z=z[mask(z)]
 signals=z[z.execution=='contemporaneous']
 base=ex.replace('_conditional','').replace('_exclude_close','')
 x=z[z.execution==base].copy()
 if ex.endswith('_conditional'):
  lag=np.where(x.market=='Total',x.ref_line-x.line,x.line-x.ref_line)
  lag=np.where(x['first'].to_numpy(bool),lag,-lag)
  x=x[(x.delayed_edge>=.03-1e-12)&(x.delayed_edge<=.15)&(lag>=1-1e-8)].copy()
 if ex.endswith('_exclude_close'):
  x=x[x.close_t.isna()|(x.t<x.close_t)].copy()
 x=x.sort_values(['game_date','signal_t','t','sport','gid','market'],kind='stable').reset_index(drop=True)
 assert not x.duplicated(['sport','gid','market']).any()
 return x,int(len(signals))

def record(track,sc='pooled',mk='Total+Spread',bk='overall',ex='next',sp='CORE5',suffix='',mask=None):
 x,ns=select(sc,mk,bk,ex,sp,mask)
 label=f'{sc}|{mk}|{bk}|{ex}'
 if sp!='CORE5':label+='|sport='+sp
 if suffix:label+='|'+suffix
 pid=PMAP.get(label) if track=='T1' else None
 row=dict(version='AFL-18',track=track,shard=SHARD,hypothesis=f'{track}|{label}',primary=bool(pid),primary_id=pid,
  testing_family='primary_preregistered' if pid else 'exploratory_diagnostic',description=label,scope=sc,sport=sp,market=mk,
  execution=ex,kind='strategy',shadow=bool(sp=='NCAAB' or (len(x) and x.sport.eq('NCAAB').any())),
  forward=bool(pid is not None),n=int(len(x)),games=0,dates=0,signals=ns,fill_rate=float(len(x)/ns) if ns else None,
  roi=None,effect=None,t_game=None,t_date=None,p_game=None,p_date=None,p_conservative=None,ex_top=None,
  lodo_min=None,lodo_max=None,profit=None,stake=None,max_game_date=None)
 if len(x):
  y=x.profit.to_numpy(float);m=float(y.mean());inf=(y-m)/len(y)
  tg,pg=cluster(m,inf,x.game_key);td,pdt=cluster(m,inf,x.game_date)
  top=int(np.nanargmax(x.payout.to_numpy(float)));keep=np.ones(len(x),bool);keep[top]=False
  agg=pd.DataFrame({'d':x.game_date,'y':y}).groupby('d').y.agg(['sum','count'])
  lo=(y.sum()-agg['sum'])/(len(y)-agg['count']).replace(0,np.nan)
  lo=lo.dropna()
  wins=int((x.result==1).sum());losses=int((x.result==-1).sum());pushes=int((x.result==0).sum())
  u=x[x.cohort=='unseen']
  row.update(games=int(x.game_key.nunique()),dates=int(x.game_date.nunique()),roi=m,effect=m,
   t_game=tg,t_date=td,p_game=pg,p_date=pdt,p_conservative=max(pg,pdt) if pg is not None and pdt is not None else None,
   profit=float(y.sum()),stake=float(len(x)),ex_top=float(y[keep].mean()) if keep.any() else None,
   lodo_min=float(lo.min()) if len(lo) else None,lodo_max=float(lo.max()) if len(lo) else None,
   wins=wins,losses=losses,pushes=pushes,hit_rate=wins/len(x),hit_rate_ex_push=wins/(wins+losses) if wins+losses else None,
   clv_n=int(x.clv.notna().sum()),clv_pp=avg(x,'clv',100),exec_clv_pp=avg(x,'exec_clv',100),close_ev=avg(x,'close_ev'),
   line_clv=avg(x,'line_clv'),median_delay_min=float(np.median((x.t-x.signal_t)/60)),
   max_game_date=str(x.game_date.max()),min_game_date=str(x.game_date.min()),
   unseen_n=int(len(u)),unseen_roi=float(u.profit.mean()) if len(u) else None)
 LEDGER.append(clean(row));return row

EX=['contemporaneous','next']
def track1(s):
 if s<6:
  h=PRE['primary_hypotheses'][s]
  record('T1',h['scope'],h['market'],h['book'],h['execution'])
  # Recompute the primary statistic independently from grouped residuals.
  x,_=select(h['scope'],h['market'],h['book'],h['execution'])
  r=LEDGER[-1]
  if len(x)>2:
   y=x.profit.to_numpy(float);m=y.mean()
   for col,key in [('game_key','t_game'),('game_date','t_date')]:
    sums=pd.Series(y-m).groupby(x[col].astype(str).to_numpy()).sum().to_numpy()
    g=len(sums);se=np.sqrt((sums**2).sum()*g/(g-1))/len(y)
    if r[key] is not None:assert abs(m/se-r[key])<1e-8
  DETAILS['primary_recomputed']=True
 elif s<10:
  sc=['unseen','pooled'][(s-6)//2]
  mk=['Total','Spread'][(s-6)%2]
  for bk in ['overall','non_draftkings']:
   for ex in ['contemporaneous','next','delay30']:
    label=f'{sc}|{mk}|{bk}|{ex}'
    if label not in PMAP:record('T1',sc,mk,bk,ex)
 elif s<12:
  sc=['unseen','pooled'][s-10]
  for bk in ['overall','non_draftkings']:
   for ex in ['contemporaneous','next','delay30']:
    label=f'{sc}|Total+Spread|{bk}|{ex}'
    if label not in PMAP:record('T1',sc,'Total+Spread',bk,ex)
 elif s<14:
  sc=['unseen','pooled'][s-12]
  for bk in ['overall','non_draftkings']:
   for ex in ['next_conditional','next_exclude_close']:
    record('T1',sc,'Total+Spread',bk,ex)
  for ex in EX:
   record('T1',sc,'Total+Spread','overall',ex,suffix='anchor=pinnacle',mask=lambda z:z.ref_book.eq('pinnacle'))
   record('T1',sc,'Total+Spread','overall',ex,suffix='anchor=sharp_fallback',mask=lambda z:z.ref_book.ne('pinnacle'))
 elif s==14:
  for mk in ['Total+Spread','Total','Spread']:
   for bk in ['overall','non_draftkings']:
    for ex in EX:record('T1','previous',mk,bk,ex)
 elif s==15:
  for sc in ['unseen','pooled']:
   for ex in EX:
    record('T1',sc,'Total+Spread','draftkings',ex)
  for ex in EX:record('T1','pooled','Total+Spread','overall',ex,sp='NCAAB')

def track2(s):
 if s in [16,17]:
  sc='pooled' if s==16 else 'unseen'
  for se in range(2021,2027):
   for ex in EX:record('T2',sc,ex=ex,suffix=f'season={se}',mask=lambda z,v=se:z.season.eq(v))
 elif s==18:
  for sp in CORE:
   for sc in ['unseen','pooled']:
    if sc=='unseen' and sp not in ['NBA','NHL','MLB']:continue
    for ex in EX:record('T2',sc,ex=ex,sp=sp)
 elif s==19:
  books=['draftkings','fanduel','betmgm','williamhill_us','betrivers','bovada','fanatics']
  for sc in ['unseen','pooled']:
   for b in books:
    for ex in EX:
     record('T2',sc,ex=ex,suffix=f'attributed_book={b}',mask=lambda z,v=b:z.book_norm.eq(v))
 elif s==20:
  for b in ['draftkings','fanduel','betmgm','williamhill_us','betrivers','bovada','fanatics']:
   for ex in EX:record('T2','unseen',bk='book_'+b,ex=ex,suffix='independent_book_selection')
 elif s==21:
  for sc in ['unseen','pooled']:
   for side in ['Over','Under','Favorite','Dog','Pickem']:
    for ex in EX:record('T2',sc,ex=ex,suffix=f'side={side}',mask=lambda z,v=side:z.side_type.eq(v))
 elif s==22:
  for sc in ['unseen','pooled']:
   for tb in ['>6h','2-6h','<2h']:
    for ex in EX:record('T2',sc,ex=ex,suffix=f'time_to_start={tb}',mask=lambda z,v=tb:z.time_bucket.eq(v))
 elif s==23:
  for sp in ['NBA','NHL','MLB','NFL','NCAAF']:
   for se in range(2021,2027):
    mask=lambda z,v=se:z.season.eq(v)
    x,_=select('pooled',ex='next',sp=sp,mask=mask)
    if len(x):record('T2','pooled',ex='next',sp=sp,suffix=f'season={se}',mask=mask)
 elif s==24:
  for sc in ['unseen','pooled']:
   for name,lo,hi in [('2021-2023',2021,2023),('2024',2024,2024),('2025-2026',2025,2026)]:
    for ex in EX:
     record('T2',sc,ex=ex,suffix=f'era={name}',mask=lambda z,a=lo,b=hi:z.season.between(a,b))
 elif s==25:
  for sp in ['NBA','NHL','MLB']:
   for mk in ['Total','Spread']:
    for ex in EX:record('T2','unseen',mk=mk,ex=ex,sp=sp)
  for tb in ['>6h','2-6h','<2h']:
   record('T2','pooled',bk='non_draftkings',ex='next',suffix=f'time_to_start={tb}',mask=lambda z,v=tb:z.time_bucket.eq(v))

def streak(vals):
 best=cur=0
 for v in vals:
  if v< -1e-12:cur+=1;best=max(best,cur)
  else:cur=0
 return best

def make_parlays(x,signals):
 # Choose pairs from contemporaneous signals before checking delayed availability.
 pairs=[]
 executed={(r.cohort,r.signal_id):r for r in x.itertuples(index=False)}
 for date,g in signals.groupby('game_date',sort=True):
  chosen=None
  for (_,_),h in g.groupby(['book','signal_t'],sort=False):
   h=h.drop_duplicates('game_key')
   if len(h)>=2:
    chosen=list(h.iloc[:2].itertuples(index=False));break
  if chosen is None:continue
  a=executed.get((chosen[0].cohort,chosen[0].signal_id));b=executed.get((chosen[1].cohort,chosen[1].signal_id))
  if a is None or b is None:continue
  payout=float(a.payout*b.payout)
  pairs.append(dict(game_date=date,profit=payout-1,payout=payout,price=float(a.price*b.price),
    result=1 if payout>1 else (-1 if payout<1 else 0),game_key=a.game_key,sport=a.sport,
    signal_t=max(a.signal_t,b.signal_t)))
 return pd.DataFrame(pairs)

def daily_units(x,kind,frac=0,cap=0):
 dates=[];rets=[];stakes=[];counts=[]
 for date,g in x.groupby('game_date',sort=True):
  y=g.profit.to_numpy(float)
  if kind=='flat':
   w=np.ones(len(g))
   ret=float(y.sum());stake=float(len(g))
  elif kind=='kelly':
   p=g.signal_sharp_p.to_numpy(float).copy()
   delayed=g.execution.ne('contemporaneous').to_numpy()
   de=pd.to_numeric(g.delayed_edge,errors='coerce').to_numpy(float)
   use=delayed&np.isfinite(de)
   p[use]=g.price.to_numpy(float)[use]+de[use]
   dec=1/g.price.to_numpy(float)
   full=np.where(dec>1,(p*dec-1)/(dec-1),0)
   w=np.minimum(cap,np.maximum(0,frac*full))
   if w.sum()>1:w=w/w.sum()
   ret=float((w*y).sum());stake=float(w.sum())
  elif kind in ['roll_basket','roll_parlay']:
   w=np.ones(len(g))/len(g);ret=float((w*y).sum());stake=1.
  elif kind=='roll_first':
   ret=float(y[0]);stake=1.
  else:raise ValueError(kind)
  dates.append(date);rets.append(ret);stakes.append(stake);counts.append(1 if kind=='roll_first' else len(g))
 return dates,np.asarray(rets,float),np.asarray(stakes,float),np.asarray(counts,int)

def paths(R,kind):
 """R: matrix paths x days. Returns equity matrix and contribution totals."""
 R=np.atleast_2d(np.asarray(R,float))
 n,t=R.shape
 E=np.empty((n,t+1),float)
 if kind.startswith('roll'):
  E[:,0]=1.;con=np.ones(n);resets=np.zeros(n,int)
  for j in range(t):
   prev=E[:,j].copy()
   if j>0:
    reset=R[:,j-1]< -1e-12
    prev=np.where(reset,prev+1.,prev)
    con+=reset;resets+=reset
   # After a losing day the remaining rollover amount is retained and $1 is added?
   # No: the rollover account resets to exactly $1 after a losing day.
   raise RuntimeError('handled below')
  return

def simulate_matrix(R,kind):
 R=np.atleast_2d(np.asarray(R,float));n,t=R.shape
 E=np.zeros((n,t+1),float)
 if kind.startswith('roll'):
  # Rollover stake is the full current amount. On a losing day, withdraw/retain any
  # remainder and start the next day with a fresh $1. Report total economic value
  # as current rollover plus retained remainder.
  roll=np.ones(n);bank=np.zeros(n);con=np.ones(n);resets=np.zeros(n,int)
  E[:,0]=1.
  for j in range(t):
   if j>0:
    reset=R[:,j-1]< -1e-12
    bank=np.where(reset,bank+roll,bank)
    roll=np.where(reset,1.,roll)
    con+=reset;resets+=reset
   roll=np.maximum(0.,roll*(1+R[:,j]))
   E[:,j+1]=bank+roll
  return E,con,resets
 if kind=='flat':
  E[:,0]=100.
  for j in range(t):
   E[:,j+1]=np.maximum(0.,E[:,j]+R[:,j])
  return E,np.full(n,100.),np.zeros(n,int)
 E[:,0]=100.
 with np.errstate(over='ignore',invalid='ignore'):
  E[:,1:]=100.*np.cumprod(np.maximum(0.,1+R),axis=1)
 return E,np.full(n,100.),np.zeros(n,int)

def track3(s):
 configs={
 26:('unseen','Total+Spread','overall','contemporaneous'),
 27:('unseen','Total+Spread','overall','next'),
 28:('pooled','Total+Spread','overall','contemporaneous'),
 29:('pooled','Total+Spread','overall','next'),
 30:('unseen','Total+Spread','non_draftkings','next'),
 31:('pooled','Total+Spread','non_draftkings','next'),
 32:('unseen','Total','overall','next'),
 33:('unseen','Total+Spread','non_draftkings','contemporaneous'),
 34:('pooled','Total+Spread','non_draftkings','contemporaneous'),
 35:('pooled','Total','overall','next')}
 sc,mk,bk,ex=configs[s]
 x,_=select(sc,mk,bk,ex)
 signals,_=select(sc,mk,bk,'contemporaneous')
 portfolio=f'{sc}|{mk}|{bk}|{ex}'
 parlays=make_parlays(x,signals)
 first=x.drop_duplicates('game_date',keep='first').copy()
 strategies=[
 ('flat_1','Flat $1','flat',0,0,x),
 ('kelly25_cap2','0.25 Kelly, 2% cap','kelly',.25,.02,x),
 ('kelly25_cap5','0.25 Kelly, 5% cap','kelly',.25,.05,x),
 ('kelly50_cap2','0.50 Kelly, 2% cap','kelly',.50,.02,x),
 ('kelly50_cap5','0.50 Kelly, 5% cap','kelly',.50,.05,x),
 ('roll_first','$1 rollover, first daily single','roll_first',0,0,first),
 ('roll_basket','$1 rollover, daily equal-weight basket','roll_basket',0,0,x),
 ('roll_parlay','$1 rollover, daily 2-leg parlay','roll_parlay',0,0,parlays)]
 out=[]
 rng=np.random.default_rng(18000+s)
 for sid,name,kind,frac,cap,z in strategies:
  label=f'{portfolio}|{sid}'
  row=dict(version='AFL-18',track='T3',shard=SHARD,hypothesis='T3|'+label,primary=False,primary_id=None,
   testing_family='exploratory_diagnostic',description=label,scope=sc,sport='CORE5',market=mk,execution=ex,
   kind='bankroll',shadow=False,forward=False,strategy=sid,strategy_name=name,portfolio=portfolio,
   n=int(len(z)),games=0,dates=0,roi=None,p_conservative=None)
  if not len(z):
   out.append(clean(row));LEDGER.append(clean(row));continue
  dates,r,w,c=daily_units(z,kind,frac,cap)
  E,con,resets=simulate_matrix(r[None,:],kind)
  eq=E[0];initial=float(eq[0]);terminal=float(eq[-1]);contributed=float(con[0])
  years=max((pd.Timestamp(dates[-1])-pd.Timestamp(dates[0])).days/365.25,1/365.25)
  # Daily investment returns, excluding external reset contributions.
  if kind=='flat':
   daily=np.divide(np.diff(eq),eq[:-1],out=np.zeros(len(r)),where=eq[:-1]>0)
   total_staked=float(len(z));profit=terminal-initial
  elif kind=='kelly':
   daily=r.copy();total_staked=float((w*eq[:-1]).sum());profit=terminal-initial
  else:
   daily=r.copy()
   # Reconstruct actual rollover stakes.
   roll=1.;total_staked=0.
   for j,v in enumerate(r):
    if j>0 and r[j-1]< -1e-12:roll=1.
    total_staked+=roll;roll=max(0.,roll*(1+v))
   profit=terminal-contributed
  peaks=np.maximum.accumulate(eq)
  dd=np.divide(peaks-eq,peaks,out=np.zeros(len(eq)),where=peaks>0)
  sd=float(np.std(daily,ddof=1)) if len(daily)>1 else 0.
  downside=float(np.sqrt(np.mean(np.minimum(daily,0)**2)))
  ann=math.sqrt(len(dates)/years)
  sharpe=float(np.mean(daily)/sd*ann) if sd>0 else None
  sortino=float(np.mean(daily)/downside*ann) if downside>0 else None
  B=1000
  idx=rng.integers(0,len(r),size=(B,len(r)))
  BE,BC,_=simulate_matrix(r[idx],kind)
  bt=BE[:,-1]
  bp=np.maximum.accumulate(BE,axis=1)
  bdd=np.max(np.divide(bp-BE,bp,out=np.zeros_like(BE),where=bp>0),axis=1)
  checkpoints=np.unique(np.linspace(0,len(r),min(21,len(r)+1)).round().astype(int))
  path=[dict(day_index=int(j),date=dates[j-1] if j>0 else dates[0],
    p05=float(np.quantile(BE[:,j],.05)),p50=float(np.quantile(BE[:,j],.5)),p95=float(np.quantile(BE[:,j],.95)),
    actual=float(eq[j])) for j in checkpoints]
  tg,pg=cluster(float(np.mean(r)),(r-np.mean(r))/len(r),dates)
  row.update(games=int(z.game_key.nunique()) if 'game_key' in z else 0,dates=len(dates),
   initial_usd=initial,terminal_usd=terminal,contributed_usd=contributed,profit=profit,
   stake=total_staked,roi=profit/total_staked if total_staked>0 else None,
   return_on_contributed=profit/contributed if contributed else None,
   cagr=float((terminal/initial)**(1/years)-1) if terminal>0 and not kind.startswith('roll') else None,
   max_drawdown=float(dd.max()),max_drawdown_usd=float((peaks-eq).max()),
   longest_losing_streak_bets=streak(z.profit.to_numpy(float)),longest_losing_streak_days=streak(r),
   sharpe=sharpe,sortino=sortino,resets=int(resets[0]),
   bootstrap_p05=float(np.quantile(bt,.05)),bootstrap_p50=float(np.quantile(bt,.5)),bootstrap_p95=float(np.quantile(bt,.95)),
   bootstrap_profit_p05=float(np.quantile(bt-BC,.05)),bootstrap_profit_p50=float(np.quantile(bt-BC,.5)),
   bootstrap_profit_p95=float(np.quantile(bt-BC,.95)),
   bootstrap_loss_probability=float(np.mean(bt<BC)),bootstrap_drawdown_p50=float(np.quantile(bdd,.5)),
   bootstrap_drawdown_p95=float(np.quantile(bdd,.95)),
   t_date=tg,p_date=pg,p_conservative=pg,max_game_date=str(max(dates)),
   start_date=dates[0],end_date=dates[-1])
  if kind=='roll_parlay':
   row['games']=int(len(z)*2)
  LEDGER.append(clean(row));out.append(clean(dict(row,bootstrap_path=path)))
 DETAILS['bankroll']=out

if __name__=='__main__':
 if SHARD<16:track1(SHARD)
 elif SHARD<26:track2(SHARD)
 elif SHARD<36:track3(SHARD)
 else:raise ValueError(SHARD)
 dump(OUT/'ledger.json',LEDGER);dump(OUT/'details.json',DETAILS)
 dates=[v['max'] for v in CHECKS.values() if v['max']]
 dump(OUT/'verification.json',dict(shard=SHARD,preregistration_sha256=hashlib.sha256(PREP.read_bytes()).hexdigest(),
  max_game_date=max(dates),rows_ge_2026_12_27=sum(v['rows_ge_2026_12_27'] for v in CHECKS.values()),checks=CHECKS))
 print('done',SHARD,len(LEDGER))
