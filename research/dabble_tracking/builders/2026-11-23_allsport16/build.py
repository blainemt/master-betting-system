import json,re,math,time,sys
from collections import defaultdict,Counter
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting')
PT=ZoneInfo('America/Los_Angeles'); NOW=time.time()
import unicodedata
def norm(s):
    s=''.join(ch for ch in unicodedata.normalize('NFKD',s or '') if not unicodedata.combining(ch))
    s=re.sub(r"[.'’]","",s.lower()); s=re.sub(r"-"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv)\b","",s); return ' '.join(s.split())
rows=json.load(open('rows.json'))
# market whitelist: dabble raw_type -> (grader stat key, family)
MK={'nba':{'points':('points','pts'),'rebounds':('rebounds','reb'),'assists':('assists','ast'),'three-made':('threes','pts'),
           'steals':('steals','stl'),'blocks':('blocks','blk'),'assists_points':('points_assists','pts'),'points_rebounds':('points_rebounds','pts'),
           'assists_rebounds':('rebounds_assists','reb'),'assists_points_rebounds':('points_rebounds_assists','pts'),'blocks_steals':('blocks_steals','stl'),
           'double-double':('double_double','dd'),'triple-double':('triple_double','dd')},
    'nhl':{'goals':('goals','score'),'assists':('assists','score'),'points':('points','score'),'shots':('shots_on_goal','shots'),'saves':('saves','goalie'),'blocked-shots':('blocks','bs')},
    'nfl':{'receptions':('receptions','receiving'),'receiving-yards':('reception_yds','receiving'),'rushing-yards':('rush_yds','rushing'),'passing-yards':('pass_yds','passing'),
           'passing-touchdowns':('pass_tds','passing'),'rushing-touchdowns':('rush_tds','rushing'),'receiving-touchdowns':('rec_tds','receiving'),'anytime-touchdown':('anytime_td','td'),'sacks':('sacks','defense')}}
MK['cfb']=MK['nfl']
CONF={'receiving':{'receiving','td'},'rushing':{'rushing','td'},'td':{'td','receiving','rushing'},'passing':{'passing'},'defense':{'defense'},
      'pts':{'pts'},'reb':{'reb'},'ast':set(),'stl':{'stl'},'blk':{'blk'},'dd':{'dd'},'score':set(),'shots':{'shots'},'goalie':{'goalie'},'bs':{'bs'}}
# ESPN events & rosters
ros=json.load(open('rosters.json'))
ev={}
for lg in ('cfb','nba','nhl','nfl'):
    for e in json.load(open(f'sb_{lg}.json'))['events']:
        cs=e['competitions'][0]['competitors']
        ev[(lg,frozenset(c['team']['displayName'] for c in cs))]=dict(id=e['id'],state=e['status']['type']['state'],date=e['date'],teams={c['team']['abbreviation'] for c in cs},short=e['shortName'])
roster=defaultdict(list)
for lg,L in ros.items():
    for a in L: roster[(lg,a['event_id'],norm(a['name']))].append(a)
injf={}
for lg in ('nba','nhl','nfl'):
    d=json.load(open(f'inj_{lg}.json'))
    for t in d['injuries']:
        for i in t['injuries']:
            n=norm((i.get('athlete') or {}).get('displayName'))
            injf[(lg,n)]=dict(status=i.get('status'),comment=(i.get('shortComment') or '')[:180],date=i.get('date'))
# models
pred={}
for lg,f in (('nba','nba_2026-11-23.json'),('nhl','nhl_2026-11-23.json'),('nfl','nfl_2026-11-23.json')):
    import os
    if not os.path.exists('/workspace/master-betting/data/predictions/'+f): print('NO MODEL FILE',f); continue
    d=json.load(open('/workspace/master-betting/data/predictions/'+f))
    for p in d['players'].values(): pred[(lg,norm(p['display']))]=p
MODK={'points':'player_points','rebounds':'player_rebounds','assists':'player_assists','threes':'player_threes','points_rebounds_assists':'player_points_rebounds_assists',
      'shots_on_goal':'player_shots_on_goal','receptions':'player_receptions','reception_yds':'player_reception_yds','rush_yds':'player_rush_yds','pass_yds':'player_pass_yds'}
def model_p(lg,name,stat,line,side):
    p=pred.get((lg,name)); 
    if not p: return None
    if lg=='nhl' and stat=='points': mk=p['markets'].get('player_points')
    elif lg=='nhl' and stat!='shots_on_goal': return None
    else: mk=p['markets'].get(MODK.get(stat,'-'))
    if not mk: return None
    if mk.get('pmf'):
        pu=min(1,sum(mk['pmf'][:int(math.floor(line))+1]))
    elif mk.get('quantiles'):
        q=mk['quantiles']; pu=sum(1 for x in q if x<line)/len(q)
    else: return None
    return pu if side=='under' else 1-pu
cands=[];skip=Counter();UNM=set()
today=datetime.now(PT).date()
for r in rows:
    lg=r['league']
    if lg not in MK: skip['league_not_verifiable:'+lg]+=1; continue
    if r['period']: skip['period']+=1; continue
    if r['raw_type'] not in MK[lg]: skip['market_ungradeable:'+r['raw_type']]+=1; continue
    sdt=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))
    if sdt.astimezone(PT).date()!=today: skip['not_today']+=1; continue
    if sdt.timestamp()<NOW+600: skip['started_or_<10min']+=1; continue
    teams=[t.replace('Los Angeles Clippers','LA Clippers') for t in r['game'].split(' @ ')]
    e=ev.get((lg,frozenset(teams)))
    if not e: skip['no_espn_event']+=1; continue
    edt=datetime.fromisoformat(e['date'].replace('Z','+00:00'))
    if e['state']!='pre' or abs(edt.timestamp()-sdt.timestamp())>300: skip['espn_mismatch_or_started']+=1; continue
    n=norm(r['player']); ra=roster.get((lg,e['id'],n))
    if not ra or len(ra)!=1: skip['roster_unmatched']+=1; UNM.add((lg,r['game'],r['player'])); continue
    a=ra[0]
    if a['status']!='Active' or any(s not in (None,'Active') for s,_ in a['inj']): skip['roster_status:'+str(a['status'])]+=1; continue
    ij=injf.get((lg,n))
    if ij and ij['status']!='Active': skip['injury:'+str(ij['status'])]+=1; continue
    o,u=r.get('over_price'),r.get('under_price')
    if not o or not u: skip['one_sided']+=1; continue
    po,pu=1/o,1/u; s=po+pu
    stat,fam=MK[lg][r['raw_type']]
    for side,p,d in (('over',po/s,o),('under',pu/s,u)):
        mp=model_p(lg,n,stat,r['line'],side)
        cands.append(dict(league=lg,game=r['game'],espn_event=e['id'],short=e['short'],start_utc=r['start_utc'],start_pt=r['start_pt'],start_ts=sdt.timestamp(),
            player=r['player'],team=a['team'],pos=a['pos'],raw_type=r['raw_type'],stat=stat,family=fam,line=r['line'],side=side,
            dabble_decimal=d,opp_decimal=(u if side=='over' else o),overround=round(s,4),novig=round(p,4),model_p=None if mp is None else round(mp,4),
            gap=None if mp is None else round(mp-p,4),updated=r.get(side+'_upd'),fixture_id=r['fixture_id'],market_id=r['market_id'],
            selection_id=r.get(side+'_sel'),price_id=r.get(side+'_pid'),injury=(ij or {}).get('status','not on ESPN injury report'),injury_comment=(ij or {}).get('comment')))
print(len(cands),skip.most_common())
json.dump(cands,open('cands.json','w'))
print(sorted(UNM))
