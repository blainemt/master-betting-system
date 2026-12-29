import json, re, unicodedata, math, collections, sys, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, '/workspace/master-betting/research/dabble_tracking/board')
import slip_estimator as se
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT)
D='/workspace/master-betting/research/dabble_tracking/'
def norm(s):
    s=''.join(ch for ch in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(ch))
    s=re.sub(r"[.'’]","",s.lower()); s=re.sub(r"-"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv)\b","",s); return ' '.join(s.split())
def pmf_over(pmf,line):
    k=int(math.floor(line))+1; return sum(pmf[k:]) if k<len(pmf) else 0.0
def ncdf(z): return 0.5*(1+math.erf(z/math.sqrt(2)))
def inv(p):
    lo,hi=-5.0,5.0
    for _ in range(40):
        m=0.5*(lo+hi)
        if ncdf(m)<p: lo=m
        else: hi=m
    return 0.5*(lo+hi)
UA={'User-Agent':'Mozilla/5.0','Accept':'application/json'}
def g(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=20))

# fresh board
fx=[]
for c in g('https://api.dabble.com/competitions/active')['data']['activeCompetitions']:
    if c.get('code')=='NBA': fx+=g(f"https://api.dabble.com/frontend-api/competitions/{c['id']}/sport-fixtures").get('data',[])
live={}
for e in fx:
    st=e.get('advertisedStart') or ''
    if not st.startswith('2026-12-18T0'): continue
    sdt=datetime.fromisoformat(st.replace('Z','+00:00'))
    prices={p['selectionId']:p for p in e.get('prices',[])}
    sb=collections.defaultdict(list)
    for s in e.get('selections',[]):
        p=prices.get(s['id'])
        if p: sb[p['marketId']].append((s,p))
    for m in e.get('markets',[]):
        raw=m.get('resultingType') or ''
        if str(m.get('status','open')).lower()!='open' or m.get('isDisplayed') is False or m.get('isDfsAllowed') is False: continue
        if any(k in (raw+' '+(m.get('name') or '')).lower() for k in ('first-','second-','third-','fourth-','1st','2nd','3rd','quarter','half')): continue
        suffix=r'\s*\+\s*'.join(re.escape(w) for w in raw.split('_'))
        bl={}
        for s,p in sb.get(m['id'],[]):
            if s.get('isScratched') or s.get('isDisplayed') is False: continue
            if str(s.get('status','open')).lower() not in ('open','active','available'): continue
            if str(p.get('status','open')).lower() not in ('open','active','available') or not isinstance(p.get('price'),(int,float)) or p['price']<=1: continue
            sm=re.match(r'(.+)\s+([\d.]+)\s+(over|under)$', s.get('name') or '', re.I)
            if not sm: continue
            pl=re.sub(r'\s+'+suffix+r'$','',sm[1],flags=re.I).strip()
            r=bl.setdefault((pl,float(sm[2])),dict(game=e['name'],start_utc=st,start_pt=sdt.astimezone(PT).strftime('%-I:%M %p PT'),start_ts=sdt.timestamp(),player=pl,line=float(sm[2]),raw_type=raw))
            r[sm[3].lower()+'_price']=p['price']
        for r in bl.values(): live[(norm(r['player']),r['raw_type'])]=r
# fresh ESPN injuries + scoreboard states + rosters
inj=g('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')
INJ={}
for t in inj.get('injuries',[]):
    for i in t.get('injuries',[]):
        if i.get('status') and i.get('status')!='Active': INJ[norm((i.get('athlete') or {}).get('displayName'))]=i.get('status')
sbn=g('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261217')
STATE={}; RT={}
for e in sbn['events']:
    STATE[e['id']]=(e['status']['type']['state'], e['shortName'], e['date'])
    for c in e['competitions'][0]['competitors']:
        rr=g(f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{c['team']['id']}/roster")
        ath=rr.get('athletes',[])
        if ath and isinstance(ath[0],dict) and 'items' in ath[0]: ath=[a for gg in ath for a in gg['items']]
        for a in ath:
            nm=norm(a.get('displayName') or a.get('fullName')); RT[nm]=c['team']['abbreviation']
            if (a.get('status') or {}).get('name','Active')!='Active' or any((i.get('status') or 'Active')!='Active' for i in a.get('injuries',[])):
                INJ.setdefault(nm,'roster:'+str((a.get('status') or {}).get('name')))
# latest official report
pdfname=None
for tm in ['05_30PM','05_00PM']:
    try:
        data=urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-17_{tm}.pdf',headers={'User-Agent':'Mozilla/5.0'}),timeout=15).read()
        if data[:4]==b'%PDF':
            open(f'live_nba_alt/nba_inj_{tm}.pdf','wb').write(data); pdfname=tm; break
    except Exception: pass
import subprocess
subprocess.run(['pdftotext','-layout',f'live_nba_alt/nba_inj_{pdfname}.pdf',f'live_nba_alt/nba_inj_{pdfname}.txt'],check=True)
PDF={}
in_1217=False
for ln in open(f'live_nba_alt/nba_inj_{pdfname}.txt').read().splitlines():
    if '12/17/2026' in ln: in_1217=True
    elif '12/18/2026' in ln: in_1217=False
    if not in_1217: continue
    m=re.search(r'([A-Z][a-zA-Z\'\-\.]*(?:\s+[A-Z][a-zA-Z\'\-\.]*)*,\s*[A-Z][a-zA-Z\'\-\.]*(?:\s+[A-Z][a-zA-Z\'\-\.]*)*)\s+(Out|Doubtful|Questionable|Probable)\b',ln)
    if m:
        rn=m.group(1).strip()
        for tw in ('Mavericks','76ers','Blazers','Pacers','Hawks','Nuggets'):
            if tw in rn: rn=rn.split(tw,1)[1].strip()
        parts=[p.strip() for p in rn.split(',',1)]
        if len(parts)==2: PDF[norm(f"{parts[1]} {parts[0]}")]=m.group(2)
recheck=datetime.now(PT).isoformat(timespec='seconds')
print("recheck",recheck,"official report",pdfname,"| games:",{v[1]:v[0] for v in STATE.values()})

P={norm(k):v for k,v in json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-17.json'))['players'].items()}
MKEY={'points':'player_points','rebounds':'player_rebounds','assists':'player_assists','three-made':'player_threes'}
LBL={'points':'Points','rebounds':'Rebounds','assists':'Assists','three-made':'3-Pointers Made'}
problems=[]
def build(pl,stat,alt,src,note):
    nm=norm(pl); r=live.get((nm,stat))
    if not r: problems.append(f"{pl} {stat}: stat not live"); return None
    if alt>=r['line']: problems.append(f"{pl} {stat}: alt {alt} not below main {r['line']}"); return None
    if nm in PDF or nm in INJ: problems.append(f"{pl}: injury {PDF.get(nm) or INJ.get(nm)}"); return None
    po=P[nm]
    if RT.get(nm) and RT[nm]!=po['team']: problems.append(f"{pl}: team {RT.get(nm)} vs {po['team']}"); return None
    if STATE.get(po['event_id'],('pre',))[0]!='pre': problems.append(f"{pl}: game not pre"); return None
    mk=po['markets'][MKEY[stat]]; pmf=mk['pmf']; sd=max(float(mk['predictive_sd']),0.75)
    op,up=r.get('over_price'),r.get('under_price'); main=float(r['line'])
    pmo=(1/op)/((1/op)+(1/up)); mm=main-inv(min(0.98,max(0.02,1-pmo)))*sd
    pmod=pmf_over(pmf,alt); pk=1-ncdf((alt-mm)/sd)
    dec=round(1/(pk*1.04),2); m,k,_=se.leg_multiplier(dec)
    return dict(player=r['player'],team=po['team'],league='nba',stat=stat,stat_label=LBL[stat],main_line=main,line=alt,delta=alt-main,
        side='more',selection='over',game=r['game'],short=STATE[po['event_id']][1],event_id=po['event_id'],start_pt=r['start_pt'],
        start_utc=r['start_utc'],start_ts=r['start_ts'],model_proj_mean=round(float(mk['mean']),2),model_p=round(pmod,4),
        est_market_p=round(pk,4),main_over_decimal_live=op,est_alt_decimal=dec,est_multiplier=m,multiplier_tag=k,
        source=src,app_alt_verified=False,injury_at_build=f"Active (ESPN + {pdfname[:2]}:{pdfname[3:5]} ET official NBA report)",note=note)

KEEP=[('Kentavious Caldwell-Pope','points',4.5),('Joel Embiid','assists',3.5),('Tyrese Maxey','rebounds',2.5),
      ('Sidy Cissoko','points',6.5),('Kelly Oubre Jr.','points',11.5),('Cameron Johnson','rebounds',2.5),('Jamal Murray','points',19.5)]
ADD=[('Anfernee Simons','points',6.5),('VJ Edgecombe','points',10.5),('Deni Avdija','rebounds',6.5),('LeBron James','three-made',0.5),
     ('Pascal Siakam','assists',1.5),('Ja Morant','rebounds',1.5),('Andrew Nembhard','three-made',0.5),('Aaron Nesmith','three-made',0.5),
     ('Nickeil Alexander-Walker','assists',1.5)]
BK=[('Robert Williams','rebounds',3.5),('Toumani Camara','rebounds',2.5),('Obi Toppin','rebounds',2.5),('Corey Kispert','three-made',0.5)]
legs=[build(p,s,a,'kept from 2026-12-17_dabble_nbaalt_1419','') for p,s,a in KEEP]
legs=[x for x in legs if x]
zub=live.get((norm('Ivica Zubac'),'assists'))
zub_status='still live' if zub else 'no longer on the live board'
legs+= [x for x in (build(p,s,a,'added for 16-pick expansion','') for p,s,a in ADD) if x]
backups=[x for x in (build(p,s,a,'backup','') for p,s,a in BK) if x]
print("Zubac assists:",zub_status)
print("problems:",problems)
assert len(legs)==16 and len({x['player'] for x in legs})==16

est=se.estimate_slip([x['est_multiplier'] for x in legs])
joint=math.prod(x['model_p'] for x in legs); avg=sum(x['model_p'] for x in legs)/16
order={'DAL @ PHI':0,'POR @ IND':1,'ATL @ DEN':2}
legs.sort(key=lambda x:(x['start_ts'],order.get(x['short'],9),x['team']))
slug=f"2026-12-17_dabble16_nbaalt_{now.strftime('%H%M')}"
out=dict(slip_id=slug,date='2026-12-17',built_at_pt=recheck,slip_type='nba_lowered_more_alt_16pick',status='ready_to_enter',
  provenance='nba-p0-cv-selected PMFs + live Dabble main lines + ESPN + latest official NBA injury report + shield_fit multiplier estimate',
  recheck_summary=f"Live recheck {recheck}: 16/16 main lines open on api.dabble.com; all alt lines strictly below main; all players Active on ESPN + official report {pdfname}. Zubac assists (1419 pick) {zub_status}.",
  earliest_start_pt=min(legs,key=lambda x:x['start_ts'])['start_pt'],n_legs=16,nba_count=16,other_count=0,
  avg_model_p=round(avg,4),joint_model_p_independent=joint,estimate=est,
  game_breakdown=dict(collections.Counter(x['short'] for x in legs)),
  caveat='Alt rungs and shield multipliers are NOT exposed by the public API; multipliers are estimates. App must show each lowered More rung.',
  legs=legs,backups=backups)
json.dump(out,open(D+'slips/'+slug+'.json','w'),indent=2)
md=[f"# Dabble 16 — All-NBA Lowered-More Alt Slip — Thu Dec 17 2026 ({now.strftime('%-I:%M %p PT')})",
    f"Live recheck {recheck}. 16/16 NBA lowered-More alt picks; 0 NHL/NFL.",
    f"Earliest tip {out['earliest_start_pt']}. Games: {out['game_breakdown']}.",
    f"Est payout (hedge 16/16 table, anchor 7000x): {est['estimate']:.2f}x (high {est['high']:.2f}x). Joint model hit {joint*100:.3f}% (avg leg {avg*100:.1f}%).",
    "Multipliers estimated (public API has no alt rungs/multipliers).",""]
for i,x in enumerate(legs,1):
    md.append(f"{i}. **{x['player']}** ({x['team']} · {x['short']} {x['start_pt']}) — {x['stat_label']} **More {x['line']:g}** (main {x['main_line']:g}, proj {x['model_proj_mean']:.1f}) · Model **{x['model_p']*100:.1f}%** · est {x['est_multiplier']}x · {x['source']}")
md.append("\n## Backups")
for x in backups:
    md.append(f"- **{x['player']}** ({x['team']} · {x['short']} {x['start_pt']}) — {x['stat_label']} **More {x['line']:g}** (main {x['main_line']:g}) · Model {x['model_p']*100:.1f}% · est {x['est_multiplier']}x")
open(D+'slips/'+slug+'.md','w').write('\n'.join(md)+'\n')
print('\n'.join(md))
