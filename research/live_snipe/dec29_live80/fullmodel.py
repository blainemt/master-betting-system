import sys,json,math,re,collections
from functools import lru_cache
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live80')
sys.path.insert(0,'/workspace/master-betting')
import numpy as np
from scipy.stats import binom, poisson
import model as M
from model import D,mp,phi

GF=json.load(open(D+'game_forecasts.json'))
PRED=json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-29.json'))
assert PRED.get('league')=='nba' and PRED.get('date')=='2026-12-29'
PKEYS={'PTSPROT':'player_points','REBPROT':'player_rebounds','ASTPROT':'player_assists','3PTPROT':'player_threes',
 'STLPROT':'player_steals','BLKPROT':'player_blocks','PRAPROT':'player_points_rebounds_assists','STOCKPROT':'player_stocks'}

@lru_cache(maxsize=20000)
def thinned(name,market,frac):
 import props
 players,_=props.context()
 pmf=np.asarray(players[name]['markets'][market]['pmf'],dtype=float)
 pmf=pmf/pmf.sum()
 if frac>=.999999:return tuple(pmf)
 if frac<=0:return (1.,)
 n=len(pmf)
 idx=np.arange(n)
 dist=np.zeros(n)
 for k in np.flatnonzero(pmf>1e-10):
  dist[:k+1]+=pmf[k]*binom.pmf(idx[:k+1],k,frac)
 dist/=dist.sum()
 return tuple(dist)

def prop_probability(l,m,g,pi):
 import props
 players,_=props.context()
 n=mp.norm(l['player']);p=players.get(n) or {}
 mk=PKEYS.get(l['series'].replace('KXNBA',''))
 mm=(p.get('markets') or {}).get(mk) or {}
 pmf=mm.get('pmf')
 if not pmf:
  return None,'no repository prop distribution',{}
 rung=int(m['ticker'].split('-')[-1])
 if m.get('floor_strike') is not None and abs(float(m['floor_strike'])-(rung-.5))>1e-6:
  return None,'prop threshold mismatch',{}
 total=float(sum(pmf))
 if total<=0:return None,'invalid prop distribution',{}
 pre_yes=float(sum(pmf[rung:]))/total
 pre=pre_yes if l['side']=='yes' else 1-pre_yes
 meta=dict(model_source='data/predictions/nba_2026-12-29.json',model_version=PRED.get('model_version'),
           model_generated=PRED.get('generated'),pregame_model_p=round(pre,6),model_market=mk)
 if g['state']=='pre':
  return pre,'',dict(meta,model_method='repository pregame pmf')
 cur=pi.get('player_current')
 if cur is None:return None,'missing current player statistic',{}
 if cur>=rung:
  prob=1. if l['side']=='yes' else 0.
  return prob,'',dict(meta,model_method='repository prop forecast; threshold already reached',player_already_hit=l['side']=='yes')
 projected=float(p.get('projected_minutes_adjusted') or p['projected_minutes'])
 minutes=float(pi.get('current_minutes') or 0)
 rem=float(g['remaining'])
 expected=max(0.,min(rem,projected*rem/48.,projected-minutes if projected>minutes else projected*rem/48.))
 # Conservative remaining exposure cannot exceed the scheduled remaining game.
 frac=round(min(1.,max(0.,expected/projected)),3)
 dist=np.asarray(thinned(n,mk,frac))
 allowance=int(rung-1-cur)
 under=float(dist[:allowance+1].sum()) if allowance>=0 else 0.
 prob=under if l['side']=='no' else 1-under
 return min(1.,max(0.,prob)),'',dict(meta,model_method='repository pmf updated with live box score and remaining projected minutes',
                                    expected_remaining_minutes=round(expected,2))

def game_probability(l,m,g):
 f=GF.get(l['sport']+':'+str(l['espn_id']))
 if not f:return None,{}
 per,kind=M.classify(l['series'])
 sp=l['sport']
 home=next(tid for tid,c in g['teams'].items() if c['homeAway']=='home')
 away=next(tid for tid,c in g['teams'].items() if c['homeAway']=='away')
 cov=np.asarray(f['cov'],dtype=float)
 means={home:float(f['home_mean']),away:float(f['away_mean'])}
 rem=M.segment_remaining(sp,g,per)
 if rem<=0:return None,{}
 frac=rem/M.TOTAL[sp]
 # Partial periods use the full-game forecast scaled to that period.
 if g['state']=='pre':
  cur={tid:0. for tid in [home,away]}
 else:
  cur={tid:M.partial_score(g['teams'][tid],sp,per) for tid in [home,away]}
 if any(v is None for v in cur.values()):return None,{}
 future={tid:means[tid]*frac for tid in [home,away]}
 hv,av,cv=cov[0,0],cov[1,1],cov[0,1]
 line=m.get('floor_strike')
 side=l['side']
 meta=dict(model_source=f['source'],model_generated=f['features_asof'],
   model_method='repository pregame forecast' if g['state']=='pre' else 'repository pregame forecast updated with live score and clock',
   model_research_only=bool(f.get('research_only')))
 if kind in ('GAME','SPREAD','1H','2H','1Q','1P','2P','3P'):
  tid=M.team_subject(m,g)
  if not tid or m['ticker'].endswith('-TIE'):return None,{}
  other=away if tid==home else home
  if kind in ('GAME','1H','2H','1Q','1P','2P','3P'):line=0.
  if line is None:return None,{}
  mu=cur[tid]+future[tid]-cur[other]-future[other]
  var=max(.01,(hv+av-2*cv)*frac)
  premu=means[tid]-means[other]
  presd=math.sqrt(max(.01,hv+av-2*cv))
  py=phi((mu-float(line))/math.sqrt(var))
  pre=phi((premu-float(line))/presd)
 elif kind=='TOTAL':
  if line is None:return None,{}
  c=cur[home]+cur[away]
  mu=c+future[home]+future[away]
  var=max(.01,(hv+av+2*cv)*frac)
  py=1. if c>float(line) else phi((mu-float(line))/math.sqrt(var))
  pre=phi((means[home]+means[away]-float(line))/math.sqrt(max(.01,hv+av+2*cv)))
 elif kind=='TEAMTOTAL':
  tid=M.team_subject(m,g)
  if not tid or line is None:return None,{}
  c=cur[tid];v=hv if tid==home else av
  py=1. if c>float(line) else phi((c+future[tid]-float(line))/math.sqrt(max(.01,v*frac)))
  pre=phi((means[tid]-float(line))/math.sqrt(max(.01,v)))
 else:return None,{}
 prob=py if side=='yes' else 1-py
 meta['pregame_model_p']=round(pre if side=='yes' else 1-pre,6) if per=='full' else None
 return float(prob),meta

def locked(l,m,g):
 if g['state']!='in':return False,None,{}
 ev=M.evaluate(l['series'],m,g)
 if ev is None:return False,None,{}
 py,d=ev;p=py if l['side']=='yes' else 1-py
 per,kind=M.classify(l['series'])
 rem=M.segment_remaining(l['sport'],g,per)
 ask=float(m[l['side']+'_ask_dollars'])
 if p<.97 or p<ask-1e-9:return False,p,d
 sp=l['sport']
 if kind in ('TOTAL','TEAMTOTAL'):
  if d.get('already_hit') and l['side']=='yes':return True,p,d
  # Unders are only near-locked very late with a large cushion.
  final_fraction=rem/M.TOTAL[sp]
  if l['side']=='no' and final_fraction<=.15 and p>=.98:return True,p,d
  return False,p,d
 margin=d.get('margin')
 if margin is None:return False,p,d
 line=float(d.get('line') or 0)
 cushion=(margin-line) if l['side']=='yes' else (line-margin)
 late={'NBA':8,'NCAAB':8,'NHL':10,'NCAAF':10}[sp]
 minimum={'NBA':10,'NCAAB':10,'NHL':2,'NCAAF':14}[sp]
 if rem<=late and cushion>=minimum:return True,p,d
 # Very large current leads are near-locked even somewhat earlier.
 huge={'NBA':25,'NCAAB':24,'NHL':4,'NCAAF':28}[sp]
 if rem<=M.TOTAL[sp]*.35 and cushion>=huge and p>=.99:return True,p,d
 return False,p,d

def assess(l,m,states,mapping):
 sp=l.get('sport') or M.sport(l['ticker'])
 game=sp+':'+m.get('event_ticker',l.get('event_ticker','')).split('-')[1]
 mapping0=mapping.get(game)
 if not mapping0:return False,'unmapped',{}
 g=states.get(sp+':'+mapping0['id'])
 if not g:return False,'game finished or unavailable',{}
 if '-26DEC29' not in m.get('event_ticker',''):return False,'not today',{}
 try:
  start=datetime.fromisoformat(mapping0['start'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles'))
  if start.date().isoformat()!='2026-12-29':return False,'not today',{}
 except Exception:return False,'invalid start',{}
 if m.get('status') not in ('active','open'):return False,'market closed',{}
 side=l['side']
 try:
  ask=float(m[side+'_ask_dollars']);bid=float(m[side+'_bid_dollars'])
 except Exception:return False,'no price',{}
 if ask<.80-1e-9:return False,f'below 80%: {ask}',{}
 if ask>=.99 and not l.get('_final_check'):return False,'no meaningful payout',{}
 if not l.get('_final_check') and (bid<.70 or ask-bid>.1001):return False,f'weak bid/spread {bid}/{ask}',{}
 if g['state'] not in ('in','pre'):return False,'finished',{}
 info=dict(side_ask=ask,side_bid=bid,phase='live' if g['state']=='in' else 'pregame',
           game_state=M.score_text(g),quoted_state_at=datetime.now(timezone.utc).isoformat(),
           model_p=None,near_locked_fallback=False)
 if g['state']=='pre':
  if mapping0.get('time_valid') is False:return False,'invalid start',{}
  if l.get('pregame_block'):return False,'pregame block',{}

 if 'PROT' in l.get('series',''):
  import props
  if not l.get('player'):return False,'missing player',{}
  ok,why,pi=props.player_check(l,m,g,M.CURRENT_SUMMARIES.get(sp+':'+mapping0['id']))
  if not ok:return False,why,{}
  p,why,meta=prop_probability(l,m,g,pi)
  if p is None:return False,why,{}
  info.update(pi);info.update(meta);info['model_p']=round(p,6)
 elif g['state']=='in':
  p,meta=game_probability(l,m,g)
  ev=M.evaluate(l['series'],m,g)
  if ev is not None:
   py,d=ev
   info.update(live_p=round(py if side=='yes' else 1-py,4),live_detail=d)
  if p is not None:
   info.update(meta);info['model_p']=round(p,6)
   # Require the independent live-state check as an additional safety check.
   if ev is None:return False,'no live state confirmation',{}
   if info['live_p']<.80:return False,f"live state {info['live_p']:.3f}",{}
  else:
   ok,lp,d=locked(l,m,g)
   if not ok:return False,'no repository model and not near-locked',{}
   info.update(near_locked_fallback=True,model_source='near-locked live game state',live_p=round(lp,4),live_detail=d)
   return True,'',info
 else:
  p,meta=game_probability(l,m,g)
  if p is None:return False,'no repository model',{}
  info.update(meta);info['model_p']=round(p,6)

 p=info['model_p']
 if p is None:return False,'no repository model',{}
 if p<.80-1e-9:return False,f'model below 80%: {p:.3f}',{}
 if p<ask-1e-9:return False,f'model below ask: {p:.3f}<{ask:.3f}',{}
 return True,'',info
