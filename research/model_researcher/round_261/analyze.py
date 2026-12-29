#!/usr/bin/env python3
"""Frozen retrospective diagnostic: bounded local snapshots and saved public final boxes."""
import collections,datetime,hashlib,json,math,re,sys,unicodedata
from pathlib import Path
import numpy as np
ROOT=Path('/workspace/master-betting'); OUT=ROOT/'research/model_researcher/round_261'; sys.path.insert(0,str(ROOT/'models/v2/nba'))
from data import effective_status
S=ROOT/'research/model_continuous/round_225/paired.jsonl'
DAYS=['2026-11-28','2026-11-30']
EVENTS={'26NOV28BKNCHA':'401910047','26NOV30WASCHA':'401910061','26NOV30OKCBKN':'401910063','26NOV30LALHOU':'401910064'}
MAP={'WSH':'WAS'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def norm(s):return ''.join(c for c in unicodedata.normalize('NFKD',s).upper() if c.isascii() and c.isalnum())
def ticker_key(a):
 name=a['displayName'].split(); name=[x for x in name if norm(x) not in ('JR','SR','II','III','IV')]; j=a.get('jersey')
 if len(name)<2 or j is None:return None
 return norm(name[0][0]+''.join(name[1:])+str(j))
def injury_id(a):
 ids={m.group(1) for x in a.get('links',[]) if (m:=re.search(r'/id/(\d+)',x.get('href','')))}
 return next(iter(ids)) if len(ids)==1 else None
sources=[S,ROOT/'models/v2/nba/data.py']; games={}; exclusions=collections.Counter(); classifications=[]
for date in DAYS:
 ip=ROOT/f'data/raw/nba_v2/injuries/{date}.json'; sp=ROOT/f'data/raw/nba_v2/scoreboard/{date}.json'; sources += [ip,sp]; injuries=json.loads(ip.read_text()); scoreboard=json.loads(sp.read_text()); sched={e['id']:e for e in scoreboard['events']}
 ins={str(t['id']):t['injuries'] for t in injuries['injuries']}
 for g,eid in EVENTS.items():
  if not g.startswith(datetime.datetime.strptime(date,'%Y-%m-%d').strftime('%y%b%d').upper()):continue
  rp=OUT/'receipts'/f'{eid}.json'; sources.append(rp); box=json.loads(rp.read_text()); event=sched[eid]; hc=box['header']['competitions'][0]; assert hc['status']['type']['name']=='STATUS_FINAL'
  scheduled={str(c['team']['id']) for c in event['competitions'][0]['competitors']}; teams={str(c['team']['id']) for c in hc['competitors']}; assert scheduled==teams and len(teams)==2
  game={};
  for tb in box['boxscore']['players']:
   tid=str(tb['team']['id']); assert tid in teams
   ab=MAP.get(tb['team']['abbreviation'],tb['team']['abbreviation']); st=tb['statistics'][0]; mi=st['labels'].index('MIN'); athletes=st['athletes']; byid={a['athlete']['id']:a for a in athletes}; keys=collections.defaultdict(list)
   for a in athletes:
    k=ticker_key(a['athlete']);
    if k:keys[k].append(a['athlete']['id'])
   false=[]; missing=[]; details=[]
   if tid not in ins: missing.append('team absent from injury snapshot')
   for i in ins.get(tid,[]):
    if i.get('status')!='Out':continue
    aid=injury_id(i['athlete']); pl=byid.get(aid); minutes=pl['stats'][mi] if pl and len(pl.get('stats',[]))>mi else None
    try: positive=bool(minutes and float(str(minutes).split(':')[0])>0) or bool(minutes and ':' in str(minutes) and int(str(minutes).split(':')[1])>0)
    except (ValueError,IndexError):positive=False
    if not pl or (not positive and not pl.get('didNotPlay')): missing.append(i['athlete']['displayName'])
    if positive:false.append(aid)
    details.append({'name':i['athlete']['displayName'],'id':aid,'minutes':minutes,'box_match':bool(pl),'effective_status':effective_status(i),'false_out':positive})
   status='false_out' if false else ('unknown' if missing else 'control')
   game[ab]={'id':tid,'false_ids':false,'status':status,'keys':dict(keys)}
   classifications.append({'date':date,'event':eid,'game':g,'team':ab,'status':status,'outs':details,'missing_out_players':missing})
  games[g]=game
rows=[]
for line in S.read_text().splitlines():
 x=json.loads(line)
 if x.get('sport')!='NBA' or not ('2026-11-06'<=x.get('game_date','')<='2026-12-01'):continue
 if x['ticker'].split('-')[0] not in ('KXNBAREB','KXNBAAST','KXNBAPTS','KXNBA3PT'):continue
 if x['game_date'] not in DAYS:exclusions['missing_dated_injury_file']+=1;continue
 if x['game'] not in games:exclusions['game_not_in_bounded_receipts']+=1;continue
 parts=x['ticker'].split('-'); token=parts[2]; matches=[]
 for ab,t in games[x['game']].items():
  if token.startswith(ab):
   for aid in t['keys'].get(norm(token[len(ab):]),[]):matches.append((ab,aid,t))
 if len(matches)!=1:exclusions['unmatched_or_ambiguous_prop_player']+=1;continue
 ab,aid,t=matches[0]
 if t['status']=='unknown':exclusions['unresolved_out_participation_control']+=1;continue
 if aid in t['false_ids']:exclusions['false_out_player_himself']+=1;continue
 rows.append({k:x[k] for k in ('ticker','side','p','ask','hit','game','game_date','ticket','ask_field','settlement_source')}|{'team':ab,'player_id':aid,'group':t['status']})
def metrics(rs):
 if not rs:return {'n':0}
 n=len(rs);avg=lambda v:sum(v)/n
 ll=lambda p,y: -y*math.log(max(.001,min(.999,p)))-(1-y)*math.log1p(-max(.001,min(.999,p)))
 return {'n':n,'unique_ticker_sides':len({(x['ticker'],x['side']) for x in rs}),'games':len({x['game'] for x in rs}),'dates':len({x['game_date'] for x in rs}),'hits':sum(x['hit'] for x in rs),'mean_p':avg([x['p'] for x in rs]),'mean_ask':avg([x['ask'] for x in rs]),'hit_minus_ask':avg([x['hit']-x['ask'] for x in rs]),'p_minus_hit':avg([x['p']-x['hit'] for x in rs]),'brier_p_minus_ask':avg([(x['p']-x['hit'])**2-(x['ask']-x['hit'])**2 for x in rs]),'ll_p_minus_ask':avg([ll(x['p'],x['hit'])-ll(x['ask'],x['hit']) for x in rs])}
def bootstrap(rs):
 gs=sorted({x['game'] for x in rs}); rng=np.random.default_rng(261); draws=collections.defaultdict(list)
 if len(gs)<2:return {'clusters':len(gs),'valid':{}}
 for _ in range(2000):
  sampled=rng.choice(gs,len(gs),replace=True); selected=[x for g in sampled for x in rs if x['game']==g]; a=metrics([x for x in selected if x['group']=='false_out']);b=metrics([x for x in selected if x['group']=='control'])
  for group,met in [('false_out',a),('control',b)]:
   if met['n']:
    for k in ('p_minus_hit','hit_minus_ask','brier_p_minus_ask','ll_p_minus_ask'):draws[group+'_'+k].append(met[k])
  if a['n'] and b['n']:
   for k in ('p_minus_hit','hit_minus_ask','brier_p_minus_ask','ll_p_minus_ask'):draws['difference_'+k].append(a[k]-b[k])
 group_clusters={g:len({x['game'] for x in rs if x['group']==g}) for g in ('false_out','control')}
 if min(group_clusters.values())<2:return {'clusters':len(gs),'group_clusters':group_clusters,'valid':{k:len(v) for k,v in draws.items()},'ci':None,'reason':'Fewer than two games in at least one group; conditional bootstrap quantiles are degenerate and not valid uncertainty intervals.'}
 return {'clusters':len(gs),'group_clusters':group_clusters,'valid':{k:len(v) for k,v in draws.items()},'ci':{k:np.quantile(v,[.025,.975]).tolist() for k,v in draws.items()}}
def tab(rs):return {'false_out':metrics([x for x in rs if x['group']=='false_out']),'control':metrics([x for x in rs if x['group']=='control']),'bootstrap':bootstrap(rs)}
by=collections.defaultdict(list)
for x in rows:by[(x['ticker'],x['side'])].append(x)
unique=[];conflicts=0
for xs in by.values():
 if len({(x['p'],x['ask'],x['hit'],x['group']) for x in xs})>1:conflicts+=1;continue
 unique.append(xs[0])
missing_dates=[(datetime.date(2026,11,6)+datetime.timedelta(days=i)).isoformat() for i in range(26) if not (ROOT/f'data/raw/nba_v2/injuries/{(datetime.date(2026,11,6)+datetime.timedelta(days=i)).isoformat()}.json').exists()]
out={'source_sha256':{str(p.relative_to(ROOT)):sha(p) for p in sources},'missing_injury_dates':missing_dates,'classifications':classifications,'exclusions':dict(exclusions),'occurrences':tab(rows),'unique_conflicts_excluded':conflicts,'unique':tab(unique)}
(OUT/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');(OUT/'rows.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in rows));print(json.dumps(out,indent=2))
