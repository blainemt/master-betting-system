# Shared NHL PBP parser for historical and strictly earlier-date forward histories.
import datetime as dt, gzip, json
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
def sec(s):
 try:a,b=map(int,s.split(':'));return 60*a+b
 except (TypeError,ValueError,AttributeError):return None
def blank():return dict(games=0,pulls=0,pull_time=0.,two_opp=0,two_pull=0,own_secs=0.,against=0,en_scored=0,opp_secs=0.)
def game_extract(p, cutoff='2026-12-03'):
 with gzip.open(p,'rt') as f:d=json.load(f)
 if d.get('gameType')!=2 or d.get('gameState') not in ('FINAL','OFF'):return None
 h=d['homeTeam'];a=d['awayTeam'];hid=h['id'];aid=a['id'];st=dt.datetime.fromisoformat(d['startTimeUTC'].replace('Z','+00:00'));date=st.astimezone(PT).date().isoformat()
 if date>cutoff:return None
 records={hid:blank(),aid:blank()};score={hid:0,aid:0};leader17=None;seq=[];bad=0
 for z in d['plays']:
  period=z.get('period');t=sec(z.get('time'))
  if period not in (1,2,3) or t is None or not 0<=t<=1200:continue
  seq.append((period,t,z.get('sortOrder') or 0,z))
 seq.sort(key=lambda x:(x[0],x[1],x[2]));third=[x for x in seq if x[0]==3]
 for idx,(per,t,_,p0) in enumerate(seq):
  if leader17 is None and (per>3 or (per==3 and t>1020)):
   dif=score[hid]-score[aid];leader17=hid if dif==1 else aid if dif==-1 else 0
  code=p0.get('situationCode');valid=isinstance(code,str) and len(code)==4 and code[0] in '01' and code[3] in '01' and code[1:3].isdigit()
  if per==3 and t>=900 and valid:
   for tid,oid,pos in ((aid,hid,0),(hid,aid,3)):
    deficit=score[oid]-score[tid];empty=code[pos]=='0'
    if deficit in (1,2):
     if deficit==2:records[tid]['two_opp']=1;records[tid]['two_pull']=max(records[tid]['two_pull'],int(empty))
     if empty:
      remaining=(1200-t)/60
      if not records[tid]['pulls'] or remaining>records[tid]['pull_time']:records[tid]['pull_time']=remaining
      records[tid]['pulls']=1
      if p0.get('type')=='goal' and p0.get('owner')==oid:records[tid]['against']+=1;records[oid]['en_scored']+=1
      # Only carry the current state to the next event within period 3.
      if idx+1<len(seq) and seq[idx+1][0]==3:
       dur=max(0,min(30,seq[idx+1][1]-t,1200-t));records[tid]['own_secs']+=dur;records[oid]['opp_secs']+=dur
  elif per==3 and t>=900 and not valid:bad+=1
  if p0.get('type')=='goal' and p0.get('owner') in score:score[p0['owner']]+=1
 if leader17 is None:
  dif=score[hid]-score[aid];leader17=hid if dif==1 else aid if dif==-1 else 0
 if not third:return None
 # Regulation scores from goal sequence can differ from final only when OT/SO occurred.
 if score[hid]>h.get('score',-1) or score[aid]>a.get('score',-1):return None
 if h.get('score',-1)+a.get('score',-1)-score[hid]-score[aid]>1:return None
 if h.get('score')==a.get('score'):return None
 return {'id':str(d['id']),'season':int(str(d['season'])[:4]),'date':date,'start':st.isoformat(),'home_id':hid,'away_id':aid,'home':h['abbrev'],'away':a['abbrev'],'home_score':h['score'],'away_score':a['score'],'reg_home':score[hid],'reg_away':score[aid],'leader17':leader17,'stats':records,'invalid_late_events':bad}
