#!/usr/bin/env python3
"""Exposed CBB rotation-by-opponent totals diagnostic, sealed in PREREG."""
import collections,datetime as dt,glob,hashlib,json,math,re,time
from pathlib import Path
from urllib.request import urlopen,Request
import numpy as np
import pandas as pd
from scipy.special import ndtr

ROOT=Path(__file__).resolve().parents[3]; OUT=Path(__file__).resolve().parent
files={s:ROOT/'data/cbb'/f'{s}.parquet' for s in ('games','participation','player_box_2027','closing_lines')}
files['map']=ROOT/'data/cbb/kalshi_event_map.json'; files['closed']=ROOT/'research/model_continuous/round_416/test_rows.csv'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
counts=collections.Counter(); hashes={k:sha(p) for k,p in files.items()}
g=pd.read_parquet(files['games']); g=g[g.season.eq(2027)].copy(); g['date']=g.start_utc.dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d');g=g.sort_values(['start_utc','game_id']); games={int(r.game_id):r for r in g.itertuples(index=False)}
p=pd.read_parquet(files['participation']);p=p[p.season.eq(2027)&p.athlete_id.notna()&p.minutes.notna()&p.minutes.ge(0)].copy();p['athlete_id']=p.athlete_id.astype(int)
b=pd.read_parquet(files['player_box_2027']);b=b[b.athlete_id.notna()&b.minutes.notna()&b.minutes.ge(0)&b.starter.notna()].copy()
parts={k:v for k,v in p.groupby(['game_id','team_id'],sort=False)}; boxes={k:v for k,v in b.groupby(['game_id','team_id'],sort=False)}
shares={}
for key,a in parts.items():
 q=boxes.get(key)
 if q is None or len(a)<5 or len(a)!=a.athlete_id.nunique() or len(q)!=q.athlete_id.nunique(): continue
 aa=a.set_index('athlete_id').minutes; qq=q.set_index('athlete_id')
 if set(aa.index)!=set(qq.index) or not np.allclose(aa.sort_index().to_numpy(),qq.minutes.sort_index().to_numpy(),atol=.01): continue
 total=float(q.minutes.sum())
 if total<=0 or q.starter.sum()!=5: continue
 shares[tuple(map(int,key))]=float(q.loc[~q.starter.astype(bool),'minutes'].sum()/total)
closed=set(pd.read_csv(files['closed']).game_id.astype(int)); prior=collections.defaultdict(list); records=[]
for r in g.itertuples(index=False):
 current=[prior[int(r.home_id)][-3:],prior[int(r.away_id)][-3:]]
 if '2026-11-01'<=r.date<='2026-11-29' and r.final and pd.notna(r.home_score) and pd.notna(r.away_score):
  if any(len(a)!=3 for a in current): counts['missing_three_prior_games']+=1
  elif any(x['date']>=r.date or x['share'] is None for a in current for x in a): counts['invalid_prior_date_or_participation']+=1
  else:
   bs=[np.mean([x['share'] for x in a]) for a in current]; totals=[np.mean([x['total'] for x in a]) for a in current]
   records.append({'game_id':int(r.game_id),'date':r.date,'feature':float((bs[0]*totals[1]+bs[1]*totals[0])/100),'baseline':float((totals[0]+totals[1])/2),'total':float(r.home_score+r.away_score)})
 if r.final and pd.notna(r.home_score) and pd.notna(r.away_score):
  for team in (int(r.home_id),int(r.away_id)):
   prior[team].append({'date':r.date,'share':shares.get((int(r.game_id),team)),'total':float(r.home_score+r.away_score)})
 # A scheduled non-final also occupies the recent slot; do not silently skip it.
 else:
  for team in (int(r.home_id),int(r.away_id)):
   prior[team].append({'date':r.date,'share':None,'total':None})
d=pd.DataFrame(records); train=d[d.date.le('2026-11-24')].copy(); test=d[(d.date=='2026-11-29') & ~d.game_id.isin(closed)].copy()
if len(train)<10: raise RuntimeError('insufficient training rows with three valid prior games')
mat=lambda x,k: np.column_stack(([np.ones(len(x))]+([x.feature.to_numpy()] if k!='intercept' else [])+([x.baseline.to_numpy()] if k=='combined' else [])))
models={}
for k in ('intercept','factor','combined'):
 X=mat(train,k); beta,res,rank,_=np.linalg.lstsq(X,train.total.to_numpy(),rcond=None)
 if rank<X.shape[1]: raise RuntimeError('rank deficient '+k)
 sd=float(np.sqrt(np.mean((train.total.to_numpy()-X@beta)**2)))
 if not sd>0: raise RuntimeError('invalid residual scale')
 models[k]={'coef':beta.tolist(),'sd':sd}
mapping=json.loads(files['map'].read_text()); by_game=collections.defaultdict(list)
pattern=re.compile(r"If over ([0-9]+(?:\.[0-9]+)?) total points are scored in the (.+?) vs (.+?) men's college basketball game originally scheduled for Nov 29, 2026, then the market resolves to Yes\.",re.I)
def norm(x):return re.sub(r'[^a-z0-9]','',str(x).lower())
def match(name,r,side):
 options=[getattr(r,side+'_name'),getattr(r,side+'_display'),getattr(r,side+'_abbr')]
 n=norm(name); return any(n and n==norm(x) for x in options)
for f in sorted(glob.glob(str(ROOT/'data/cbb/kalshi/KXNCAAMBTOTAL-26NOV29*.json'))):
 path=Path(f); raw=json.loads(path.read_text()); fetched=dt.datetime.fromisoformat(raw['fetched_at'].replace('Z','+00:00'))
 for m in raw['response']['markets']:
  event=m.get('event_ticker'); gid=mapping.get(event)
  if gid is None or int(gid) not in games: counts['market_missing_game_map']+=1;continue
  gid=int(gid); r=games[gid]
  if gid not in set(test.game_id): continue
  try:
   strike=float(m['floor_strike']);ask=float(m['yes_ask_dollars']);bid=float(m['yes_bid_dollars']);size=float(m['yes_ask_size_fp']); rule=pattern.fullmatch(m['rules_primary']); subtitle=m['yes_sub_title']
   if not (fetched<r.start_utc and m['status']=='active' and m['strike_type']=='greater' and math.isfinite(strike) and strike%1==.5 and 0<bid<=ask<1 and size>=1 and rule and float(rule[1])==strike and subtitle==f'Over {strike:g} points'): counts['invalid_quote_or_rule']+=1;continue
   if not ((match(rule[2],r,'home') and match(rule[3],r,'away')) or (match(rule[2],r,'away') and match(rule[3],r,'home'))): counts['ambiguous_rule_team_names']+=1;continue
   by_game[gid].append({'game_id':gid,'event':event,'ticker':m['ticker'],'strike':strike,'ask':ask,'bid':bid,'size':size,'fetched_at':fetched.isoformat(),'file':str(path.relative_to(ROOT)),'source_sha256':sha(path),'rule':m['rules_primary'],'secondary':m['rules_secondary']})
  except (KeyError,ValueError,TypeError,OverflowError): counts['invalid_quote_fields']+=1
chosen=[]
for gid,options in sorted(by_game.items()):
 if len({x['event'] for x in options})!=1: counts['ambiguous_multiple_events']+=1;continue
 choice=min(options,key=lambda a:(abs(a['ask']-.5),a['strike'],a['ticker'],a['fetched_at']))
 chosen.append(choice)
print('training',len(train),'test feature games',len(test),'with candidate',len(chosen),'counts',dict(counts),flush=True)
# Public market endpoint only, no portfolio, orders or database writes.
rows=[]; checks=[]; data_by_id=test.set_index('game_id')
for i,c in enumerate(chosen):
 try:
  url='https://api.elections.kalshi.com/trade-api/v2/markets/'+c['ticker']
  with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=8) as response: market=json.load(response)['market']
  if market.get('ticker')!=c['ticker'] or market.get('status') not in ('settled','finalized') or market.get('result') not in ('yes','no'): checks.append({'ticker':c['ticker'],'reason':'nonterminal'});continue
  if market.get('rules_primary')!=c['rule']: checks.append({'ticker':c['ticker'],'reason':'rule_changed'});continue
  r=data_by_id.loc[c['game_id']]; actual=float(r['total']); y=int(market['result']=='yes')
  if actual==c['strike'] or y!=int(actual>c['strike']): checks.append({'ticker':c['ticker'],'reason':'settlement_score_mismatch_or_push'});continue
  s=dict(c);s.update(date=r['date'],feature=float(r['feature']),baseline=float(r['baseline']),total=actual,y=y,settlement=market['result'],settlement_ts=market.get('settlement_ts'),market_status=market['status'])
  for k,m in models.items():
   xx=[1]+([s['feature']] if k!='intercept' else [])+([s['baseline']] if k=='combined' else [])
   s[k]=float(ndtr((np.dot(xx,m['coef'])-s['strike'])/m['sd']))
  rows.append(s);checks.append({'ticker':c['ticker'],'reason':'scored'})
 except (OSError,ValueError,KeyError,TypeError,TimeoutError) as e: checks.append({'ticker':c['ticker'],'reason':'market_fetch_or_parse_failed','error':type(e).__name__})
 if i%10==0: print('settlements checked',i+1,'of',len(chosen),flush=True)
# Frozen bookmaker comparison is only valid for an exact strike match.
cl=pd.read_parquet(files['closing_lines']);cl=cl[(cl.season==2027)&(cl.phase=='explicit_close')].sort_values(['game_id','priority','provider_id','book'],kind='mergesort')
for s in rows:
 cand=cl[(cl.game_id==s['game_id'])&(cl.total==s['strike']) & cl.over_odds.notna() & cl.under_odds.notna() & cl.over_odds.abs().ge(100) & cl.under_odds.abs().ge(100)]
 if not cand.empty:
  q=cand.iloc[0]; f=lambda x: 100/(x+100) if x>0 else -x/(-x+100); a,b=f(q.over_odds),f(q.under_odds);s['book_p']=float(a/(a+b))
def compare(xs,a,b,seed):
 if not xs:return None
 y=np.array([r['y'] for r in xs]);pa=np.array([r[a] for r in xs]);pb=np.array([r[b] for r in xs]); out={}
 for metric in ('brier','log_loss'):
  if metric=='brier': diff=(pa-y)**2-(pb-y)**2
  else:
   aa=np.clip(pa,.001,.999);bb=np.clip(pb,.001,.999);diff=-(y*np.log(aa)+(1-y)*np.log1p(-aa))+(y*np.log(bb)+(1-y)*np.log1p(-bb))
  rng=np.random.default_rng(seed); means=np.mean(diff[rng.integers(0,len(xs),size=(2000,len(xs)))],axis=1)
  out[metric]={'delta':float(diff.mean()),'ci95':np.quantile(means,[.025,.975]).tolist()}
 return out
book=[x for x in rows if 'book_p' in x]
res={'hashes':hashes,'train_n':len(train),'train_dates':int(train.date.nunique()),'training_feature_range':[float(train.feature.min()),float(train.feature.max())],'test_valid_features_excluding_closed':len(test),'candidate_games':len(chosen),'scored_n':len(rows),'hits':sum(x['y'] for x in rows),'models':models,'exclusions':dict(counts),'settlement_checks':checks,'factor_minus_intercept':compare(rows,'factor','intercept',417),'combined_minus_ask':compare(rows,'combined','ask',417),'book_exact_n':len(book),'combined_minus_book':compare(book,'combined','book_p',417)}
(OUT/'rotation_rows.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n');(OUT/'rotation_results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n'); print(json.dumps(res,indent=2),flush=True)
