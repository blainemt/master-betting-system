#!/usr/bin/env python3
"""Validate fixed ESPN responses; no network or protected datasets."""
import base64,copy,gzip,hashlib,json,math,re
from collections import Counter
from pathlib import Path
from scipy.stats import binomtest,false_discovery_control
P=Path(__file__).resolve().parent

def require(c,msg):
 if not c:raise ValueError(msg)
def minute(x):
 s=str(x)
 if re.fullmatch(r'\d+',s):return int(s)
 m=re.fullmatch(r'(\d+):(\d{2})',s)
 require(m is not None and int(m.group(2))<60,'minute_format');return int(m.group(1))+int(m.group(2))/60

def val(d,r):
 h=d['header'];require(str(h['id'])==r['event_id'],'event_id');cs=h['competitions'];require(len(cs)==1,'competition_count');c=cs[0]
 require(c['status']['type']['completed'] is True,'not_final');require(r['scoreboard_period']>=4,'period');period=int(r['scoreboard_period']);require(period==r['max_period'],'period_disagreement')
 norm=lambda x:'SAS' if x=='SAN' else x
 teams={z['homeAway']:norm(z['team']['abbreviation']) for z in c['competitors']};require(teams==r['expected'],'team_mismatch')
 scores={z['homeAway']:int(z['score']) for z in c['competitors']};require(scores=={s:int(v) for s,v in r['scoreboard_final_scores'].items()},'scoreboard_summary_disagree')
 players=d['boxscore']['players'];require(len(players)==2,'players_sections');out={}
 for section in players:
  team=norm(section['team']['abbreviation']);require(team in teams.values() and team not in out,'player_team')
  groups=section['statistics'];require(len(groups)==1,'statistics_groups');g=groups[0];names=g['names'];require(len(names)==len(set(names)),'duplicate_names');idx={k:names.index(k) for k in ['MIN','PTS','FG','FT','OREB','TO']};n=0;mins=0;points=0;sums={k:0 for k in ['PTS','FGA','FTA','OREB','TO']};ids=set()
  for a in g['athletes']:
   st=a.get('stats',[]);ident=a['athlete']['id'];require(ident not in ids,'duplicate_player');ids.add(ident)
   if a.get('didNotPlay'):
    require(not st or (len(st)==len(names) and all(v in ('0','0-0','0:00','--','-') for v in st)),'dnp_nonzero');continue
   require(len(st)==len(names),'missing_player_stats');m=minute(st[idx['MIN']]);require(m>=0,'negative_minute')
   def num(k):
    raw=st[idx[k]];require(re.fullmatch(r'\d+',str(raw)) is not None,'bad_'+k);return int(raw)
   def att(k):
    q=re.fullmatch(r'(\d+)-(\d+)',str(st[idx[k]]));require(q is not None and int(q.group(1))<=int(q.group(2)),'bad_'+k);return int(q.group(2))
   vals={'PTS':num('PTS'),'FGA':att('FG'),'FTA':att('FT'),'OREB':num('OREB'),'TO':num('TO')}
   if m==0:
    require(not any(vals.values()),'zero_minute_nonzero');continue
   n+=1;mins+=m;points+=vals['PTS']
   for k in sums:sums[k]+=vals[k]
  side=next(s for s,t in teams.items() if t==team);require(n>=5,'too_few_players');require(points==scores[side],'player_score_mismatch');require(abs(mins-(240+25*(period-4)))<=2,'minutes_mismatch');out[team]={'side':side,'players':n,'minutes':mins,'sums':sums}
 require(set(out)==set(teams.values()),'missing_team');return {'teams':out,'scores':scores,'period':period}

def fixtures():
 names=['MIN','PTS','FG','FT','OREB','TO']
 def make(ot=False):
  minutes='53' if ot else '48';a=lambda i:{'athlete':{'id':str(i)},'didNotPlay':False,'stats':[minutes,'20','7-10','6-6','1','0']}
  sec=lambda t:{'team':{'abbreviation':t},'statistics':[{'names':names,'athletes':[a(i) for i in range(5)]}]}
  period=5 if ot else 4
  r={'event_id':'1','scoreboard_period':period,'max_period':period,'expected':{'home':'AAA','away':'BBB'},'scoreboard_final_scores':{'home':'100','away':'100'}}
  d={'header':{'id':'1','competitions':[{'status':{'type':{'completed':True}},'competitors':[{'homeAway':'home','team':{'abbreviation':'AAA'},'score':'100'},{'homeAway':'away','team':{'abbreviation':'BBB'},'score':'100'}]}]},'boxscore':{'players':[sec('AAA'),sec('BBB')]}}
  return d,r
 for ot in (False,True):d,r=make(ot);val(d,r)
 d,r=make();d['boxscore']['players'][0]['statistics'][0]['athletes'].pop()
 try:val(d,r);raise AssertionError('accepted_incomplete')
 except ValueError:pass
 d,r=make();d['boxscore']['players'][0]['statistics'][0]['athletes'][0]['didNotPlay']=True
 try:val(d,r);raise AssertionError('accepted_nonzero_dnp')
 except ValueError:pass
 d,r=make();r['scoreboard_period']=5
 try:val(d,r);raise AssertionError('accepted_period_conflict')
 except ValueError:pass
 return ['regulation','overtime','incomplete','nonzero_dnp','period_disagreement']

ft=fixtures()
with gzip.open(P/'receipts.json.gz','rt') as f:recs=json.load(f)
for x in recs:
 if 'body' in x:assert hashlib.sha256(base64.b64decode(x['body'])).hexdigest()==x['sha256']
rows=json.loads((P/'fetch_results.json').read_text());lookup={x['url']:x for x in recs}
for r in rows:
 r['usable']=False
 if not r['summary_retrieved']:r['validation']='unmapped_or_unretrieved';continue
 url='https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event='+r['event_id'];raw=lookup[url]
 try:
  d=json.loads(base64.b64decode(raw['body']));r['validated']=val(d,r);r['usable']=True;r['validation']='pass'
  if r['reason']=='S' and r['max_period']==4:
   scores=r['validated']['scores'];a=scores==r['box_scores'];b=scores==r['period_scores'];r['agreement']='both' if a and b else 'player_only' if a else 'period_only' if b else 'neither'
 except (KeyError,ValueError,TypeError,OverflowError,IndexError) as e:r['validation']='reject:'+str(e)
a=[r for r in rows if r['reason']=='A'];k=sum(r['usable'] for r in a);n=len(a);retrieved=sum(r['summary_retrieved'] for r in a);ci=binomtest(k,n).proportion_ci(confidence_level=.95,method='exact');p=binomtest(k,n,.5).pvalue if retrieved else None;ps=[p if p is not None else 1,1,1]
res={'prereg_commit':'af7c2b2ff','fixtures_passed':ft,'receipts_sha256_checked':sum('body' in x for x in recs),'rows':rows,'absent':{'n':n,'usable':k,'retrieved_summaries':retrieved,'unresolved':n-k,'ci95_exact':[ci.low,ci.high],'p_two_sided_vs_half':p},'conflict':{'n':2,'usable':sum(r['usable'] for r in rows if r['reason']=='S'),'agreement':dict(Counter(r.get('agreement','unresolved') for r in rows if r['reason']=='S'))},'hypothesis_slots':3,'diagnostic_tests_run':int(p is not None),'economic_tests_run':0,'bh_q':false_discovery_control(ps,method='bh').tolist(),'by_q':false_discovery_control(ps,method='by').tolist(),'historical_availability':'unknown','lineage_independence':'unknown','notes':'Exact binomial interval presumes independent outcomes; unavailable or unmapped records are failure to recover now, not evidence of absence. Prespecified aliases cause unknown mapping, no repair or promotion.'}
(P/'results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n');print(json.dumps({k:res[k] for k in ('fixtures_passed','receipts_sha256_checked','absent','conflict','hypothesis_slots','diagnostic_tests_run','economic_tests_run','bh_q','by_q')},indent=2))
