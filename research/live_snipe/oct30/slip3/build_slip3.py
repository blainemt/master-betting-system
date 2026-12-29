# Oct 30 ~4:05 PM PT Dabble slip 3 (Blaine [pt474u]). READ-ONLY: Dabble latest capture, fresh injury gate, ESPN rosters.
# Places nothing. Does not touch frozen lists / real_bets.
import json,math,sys,sqlite3,urllib.request
from datetime import datetime,timezone,timedelta
ROOT='/workspace/master-betting'; sys.path.insert(0,ROOT)
from engine import injury_gate as ig
from models.harness import norm_name
now=datetime.now(timezone.utc); E=ig.load(now)
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=30); c.row_factory=sqlite3.Row
lat={r[0]:r[1] for r in c.execute("SELECT event_id,max(fetched_at) FROM quotes WHERE book='Dabble' AND fetched_at>'2026-10-30T12' GROUP BY event_id")}
cur={}
for r in c.execute("SELECT event_id,market,player,selection,line,fetched_at FROM quotes WHERE book='Dabble' AND fetched_at>'2026-10-30T12'"):
    if r['fetched_at']!=lat[r['event_id']] or not r['player']: continue
    cur.setdefault((norm_name(r['player']),r['market']),set()).add((r['line'],r['selection']))
def dab(r):  # require exact line AND the side offered on Dabble now
    s=cur.get((norm_name(r['player']),'PROP:player_'+r['stat']))
    if not s: return 'GONE'
    if (r['line'],r['selection']) in s: return 'same'
    if r['line'] in {l for l,_ in s}: return 'SIDE_NOT_OFFERED'
    return 'MOVED:'+','.join(str(l) for l in sorted({l for l,_ in s}))
a=json.load(open(ROOT+'/research/loop_runs/moreless_2026-10-30/preview_contracts_handoff.json'))
def pre(r,mins=8): return datetime.fromisoformat(r['start_utc'].replace('Z','+00:00'))>now+timedelta(minutes=mins)
def ok(r):
    if not (r.get('rankable') and r.get('calibrated') is not None) or not pre(r): return False
    if r['league']=='nhl' and r['side']=='under': return False   # graded weak: SOG 2.5 unders, no-point unders (Mantha)
    if r.get('gap') is not None and r['gap']>=.15: return False
    if r['league']=='nba' and r['side']=='under' and r['stat']=='rebounds': return False
    if r['league']=='nba' and r['side']=='over' and r['stat'] in ('points','points_rebounds_assists'): return False
    return True
# ESPN rosters (current team + ESPN injury flags)
NBA={'NY':'ny','PHI':'phi','ORL':'orl','TOR':'tor','DET':'det','BKN':'bkn','CHI':'chi','BOS':'bos','HOU':'hou','DAL':'dal','LAC':'lac','MIN':'min','IND':'ind','MIA':'mia','DEN':'den','PHX':'phx','LAL':'lal','GS':'gs','CHA':'cha','WSH':'wsh'}
team={};espn_inj={}
def roster(sport,lg,t):
    u=f'https://site.api.espn.com/apis/site/v2/sports/{sport}/{lg}/teams/{t}/roster'
    d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
    ath=d.get('athletes',[])
    if ath and isinstance(ath[0],dict) and 'items' in ath[0]: ath=[x for g in ath for x in g['items']]
    for p in ath:
        k=norm_name(p.get('fullName') or p.get('displayName')); team[(lg,k)]=t.upper()
        inj=p.get('injuries') or []
        if inj: espn_inj[(lg,k)]=inj[0].get('status')
base=[r for r in a if ok(r)]
gms={(r['league'],r['game']) for r in base}
for lg,g in gms:
    for t in g.split('@'):
        try: roster('basketball' if lg=='nba' else 'hockey',lg,t.lower())
        except Exception as e: print('roster fail',lg,t,e)
drop=[];pool=[];inj={}
for r in base:
    st=dab(r)
    if st!='same': drop.append((r['player'],r['side'],r['line'],r['stat'],st)); continue
    f=E.fields(r); inj[r['player']]=f.get('injury_status')
    if not (f.get('injury_soft_ok') and not f.get('injury_blocked') and f.get('injury_feed_fresh')): drop.append((r['player'],r['side'],r['line'],r['stat'],'INJ:'+str(f.get('injury_status')))); continue
    k=(r['league'],norm_name(r['player']))
    if k in espn_inj and str(espn_inj[k]).lower() not in ('active','available','probable'): drop.append((r['player'],r['side'],r['line'],r['stat'],'ESPN:'+str(espn_inj[k]))); continue
    tm=team.get(k)
    if not tm or tm not in r['game'].split('@'): drop.append((r['player'],r['side'],r['line'],r['stat'],'TEAM?'+str(tm))); continue
    r['team']=tm; pool.append(r)
pool.sort(key=lambda r:-r['calibrated'])
# Don't hedge Blaine's placed DK slips (Kahuna: Murray 4+ 3PM, Adebayo 2+ 3PM, Garland 4+ 3PM, Brunson 4+ ast, Gordon 4+ ast, KD 6+ ast, Bridges 2+ ast, MPJ 2+ ast;
# $25: Maxey/Adebayo/McDaniels 3+ ast, Garland 2+ 3PM, Braun 4+ reb, Gordon 2+ ast, Brunson 4+ ast, MPJ 2+ ast)
HEDGE={('Jamal Murray','threes','under'),('Bam Adebayo','threes','under'),('Bam Adebayo','assists','under'),('Darius Garland','threes','under'),
 ('Jalen Brunson','assists','under'),('Aaron Gordon','assists','under'),('Kevin Durant','assists','under'),('Mikal Bridges','assists','under'),
 ('Michael Porter Jr.','assists','under'),('Tyrese Maxey','assists','under'),('Jaden McDaniels','assists','under'),('Christian Braun','rebounds','under')}
EARLY=('4:30 PM PT',)
s=[];pl=set();g={};ptsteam=set()
for r in pool:
    if r['league']!='nba': continue   # NHL: unders excluded (graded weak), overs all <53%
    if (r['player'],r['stat'],r['side']) in HEDGE: continue
    early=r['start_pt'] in EARLY
    if early and r['calibrated']<.64: continue
    if r['player'] in pl or g.get(r['event_id'],0)>=(2 if early else 3): continue
    if r['stat'] in ('points','points_rebounds_assists') and r['team'] in ptsteam: continue
    s.append(r);pl.add(r['player']);g[r['event_id']]=g.get(r['event_id'],0)+1
    if r['stat'] in ('points','points_rebounds_assists'): ptsteam.add(r['team'])
    if len(s)==20: break
fm=lambda r,i:dict(rank=i,game=r['game'],start_pt=r['start_pt'],player=r['player'],team=r['team'],pick='More' if r['side']=='over' else 'Less',line=r['line'],stat=r['stat'],cal=round(r['calibrated'],4),book_no_vig=r.get('book_no_vig'),inj=inj.get(r['player']))
res=dict(built_at=now.isoformat(),dabble_capture=max(lat.values()),injury_fetched=E.fields(pool[0]).get('injury_fetched_at'),pool=len(pool),dropped=drop,picks=[fm(r,i+1) for i,r in enumerate(s)],p16=math.prod(r['calibrated'] for r in s[:16]),mean16=sum(r['calibrated'] for r in s[:16])/16)
json.dump(res,open(ROOT+'/research/live_snipe/oct30/slip3/slip3.json','w'),indent=1,default=str)
print('capture',res['dabble_capture'],'inj',res['injury_fetched'],'pool',len(pool),'P16 %.4f%% mean %.1f'%(res['p16']*100,res['mean16']*100))
for p in res['picks']: print(p['rank'],p['game'],p['start_pt'],p['player'],p['team'],p['pick'],p['line'],p['stat'],'%.1f'%(p['cal']*100),p['inj'])
print('drops',len(drop)); import collections; print(collections.Counter(d[4].split(':')[0].split('?')[0] for d in drop))
