"""BP-37 D16_NOSTLBLK builder: live NBA steals/blocks/stocks NO alt rungs, NO ask [0.85,0.95), spread<=0.20, injury-clean, one rung per player-stat."""
import sys,json,math,re,unicodedata,urllib.request,collections
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/live_snipe')
import kq
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles'); P='/trade-api/v2'; H='/workspace/master-betting/research/live_snipe/dec16_nostlblk/'
def n(x): x=unicodedata.normalize('NFKD',x or '').encode('ascii','ignore').decode().lower(); return ' '.join(w for w in re.sub(r'[^a-z ]',' ',x.replace(chr(39),'').replace(chr(8217),'')).split() if w not in ('jr','sr','ii','iii','iv'))
NOW=datetime.now(PT); M={}
for ser in ('KXNBASTL','KXNBABLK','KXNBASTOCK'):
  s,j=kq.req('GET',P+'/events?series_ticker=%s&status=open&limit=200&with_nested_markets=true'%ser)
  for e in j.get('events') or []:
    if '26DEC16' not in e['event_ticker']: continue
    for m in e.get('markets') or []: M[m['ticker']]=m
qts=datetime.now(timezone.utc).isoformat()
INJ={}
for sp in ('basketball/nba',):
  d=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/'+sp+'/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
  for t in d.get('injuries',[]):
    for i in t.get('injuries',[]): INJ[n(i['athlete']['displayName'])]=i.get('status')
PR=json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-16.json'))
PRED={n(k):v.get('injury_effective_status') for k,v in PR['players'].items()}
json.dump(dict(espn=INJ),open(H+'inj_snapshot.json','w'))
ST={'KXNBASTL':'steals','KXNBABLK':'blocks','KXNBASTOCK':'steals_blocks'}
C=[];drops=collections.Counter();dl=[]
for t,m in M.items():
  ser=t.split('-')[0]; a=float(m.get('no_ask_dollars') or 0); b=float(m.get('no_bid_dollars') or 0)
  if m.get('status')!='active': drops['inactive']+=1; continue
  if not (0.85<=a<0.95) or a-b>0.20: drops['band']+=1; continue
  tip=datetime.fromisoformat(m['occurrence_datetime'].replace('Z','+00:00')).astimezone(PT)
  if tip<=NOW: drops['started']+=1; continue
  pl=(m.get('yes_sub_title') or '').rpartition(': ')[0]; k=(m.get('yes_sub_title') or '').rpartition(': ')[2]
  st=INJ.get(n(pl)); ps=PRED.get(n(pl))
  if st is not None or ps!='Not listed':
    drops['injury_or_unmatched']+=1; dl.append((pl,ST[ser],st,ps)); continue
  C.append(dict(t=t,ev=m['event_ticker'],side='no',player=pl,game=t.split('-')[1],tip=tip.isoformat(),lg='nba',sport='nba',stat_type=ST[ser],line=m.get('floor_strike'),k=k,ser=ser,market=ser,team=t.split('-')[2][:3],ask=a,bid=b,mid=round((a+b)/2,4),spread=round(a-b,3),quote_ts=qts,sub=m.get('yes_sub_title'),model_p=None,p_cal=None,cal_status='UNMODELED_BY_BLAINE_REQUEST',cal_source='UNMODELED_BY_BLAINE_REQUEST_MARKET_ASK_FLOOR',no_line_equality_risk=None,model_below_ask=None,inj='espn:%s; forecast-file:%s'%(st or 'not listed',ps)))
best={}
for c in sorted(C,key=lambda c:(c['ask'],c['t'])):
  key=(n(c['player']),c['stat_type'])
  best.setdefault(key,c)
sel=sorted(best.values(),key=lambda c:c['t'])
posted=math.prod(1/c['ask'] for c in sel)
print('markets',len(M),'in band after filters',len(C),'distinct player-stats',len(sel),dict(drops),collections.Counter(c['stat_type'] for c in sel),'posted %.4g'%posted,'min ask',min(c['ask'] for c in sel))
print('injury/unmatched dropped',sorted(set(dl)))
T=dict(kind='ladder',target=round(posted),stake=2.5,posted=posted,n=len(sel),legs=sel,model_floor=None)
json.dump(dict(built_pt=NOW.isoformat(),tickets=dict(D16_NOSTLBLK=T)),open(H+'tickets.json','w'),indent=1)
json.dump(dict(built_pt=NOW.isoformat(),legs=[dict(c,cal_use=None,mk=c['stat_type']) for c in sel]),open('/workspace/master-betting/research/preflight/staged_D16_NOSTLBLK.json','w'),indent=1)
