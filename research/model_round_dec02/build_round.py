"""Dec 2 2026 modeling round (PAPER ONLY, public Kalshi GETs only). Builds ranked legs + tickets. No orders, no RFQs, no DB writes."""
import json,sys,math,re,urllib.request,subprocess,time,itertools,collections
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
from scipy.stats import norm
sys.path.insert(0,'/workspace/master-betting')
from engine.alt_ladder import cal_prob, load_params
from models.serve_cap import serve_p_or_none
PT=ZoneInfo('America/Los_Angeles'); NOW=datetime.now(timezone.utc); MIN_LEAD=timedelta(minutes=6)
ROOT='/workspace/master-betting'; HP=ROOT+'/research/live_snipe/dec02_hp'
P=load_params(); API='https://api.elections.kalshi.com/trade-api/v2'
def J(u,t=40):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=t))
        except Exception as e: err=e; time.sleep(1)
    raise err
def fee(a): return math.ceil(0.07*a*(1-a)*100-1e-9)/100   # per-contract taker fee, Kalshi schedule
def norm_n(n): return re.sub(r'[^a-z ]','',n.lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
# ---------- measured bias offsets (hit - ask), k_legs Nov 6-29 minus barred Nov 28-29, non-saturated, ask .50-.94 ----------
K=pd.read_parquet(ROOT+'/research/mass_search/data/k_legs.parquet')
K=K[~K.model_p_saturated.fillna(False)&~K.day.isin(['2026-11-28','2026-11-29'])&(K.ask>=.5)&(K.ask<=.94)]
OFF={}
for (lg,sd,fam),z in K.groupby(['league','side','family']):
    if len(z)>=300: OFF[(lg,sd,fam)]=(float(z.y.mean()-z.ask.mean()),len(z))
# ---------- pool legs (built 4:09 PM by Bet Placer's pool.py; model_p already serve_cap'd, saturated dropped) ----------
pool=json.load(open(HP+'/pool.json')); L=[dict(l) for l in pool['legs']]
tickers=[l['t'] for l in L]
# game lines
GL=json.load(open(ROOT+'/research/codex_manager/game_market_legs/legs_latest.json'))['legs']
GL=[g for g in GL if g['lg'] in('nba','cbb') and g['mk'] in('game_ml','game_spread','game_total')]
# NHL points YES (report only)
def fetch(ts):
    out={}
    for i in range(0,len(ts),90):
        d=J(API+'/markets?limit=1000&tickers='+','.join(ts[i:i+90]))
        for m in d['markets']: out[m['ticker']]=m
    return out
# NHL YES from live series
nhl_yes=[]; 
games={}
for sp,lg in [('basketball/nba','nba'),('hockey/nhl','nhl'),('basketball/mens-college-basketball','cbb')]:
    try:
        j=J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261202'+('&groups=50&limit=400' if lg=='cbb' else ''))
    except Exception as e: print('espn fail',sp,e); continue
    for e in j['events']:
        c=e['competitions'][0]; games[(lg,e['id'])]=dict(tip=datetime.fromisoformat(e['date'].replace('Z','+00:00')),state=e['status']['type']['state'],name=e['name'])
FX={'NY':'NYK','UTAH':'UTA','SA':'SAS','NO':'NOP'}
HN={}
Hn=json.load(open(ROOT+'/data/predictions/nhl_2026-12-02.json'))['players']
for v in Hn.values(): HN.setdefault(norm_n(v['display']),[]).append(v)
cur=''
nhl_g={g['code']:g for g in pool['games'].values() if g['lg']=='nhl'}
nhl_g={k:v for k,v in {kk.split(':')[1]:vv for kk,vv in pool['games'].items() if vv['lg']=='nhl'}.items()}
while True:
    d=J(API+'/markets?series_ticker=KXNHLPTS&status=open&limit=1000'+(f'&cursor={cur}' if cur else '')); ms=d['markets']
    for m in ms:
        if '-26DEC02' not in m['event_ticker']: continue
        g=m['event_ticker'].split('-')[1][7:]; G=nhl_g.get(g)
        if not G: continue
        ya=float(m['yes_ask_dollars']); 
        if not .5<=ya<=.94: continue
        name=m['title'].split(':')[0].strip(); k=int(m['yes_sub_title'].split(':')[-1].strip().rstrip('+'))
        vs=[x for x in HN.get(norm_n(name),[]) if x['markets'].get('player_points',{}).get('pmf')]
        if len(vs)!=1: continue
        raw=min(1,max(0,sum(vs[0]['markets']['player_points']['pmf'][k:])))
        mp=serve_p_or_none(raw)
        nhl_yes.append(dict(side='yes',t=m['ticker'],ev=m['event_ticker'],lg='nhl',game=g,tip=G['tip'],player=name,team=vs[0].get('team'),ser='KXNHLPTS',mk='player_points',k=k,ask=ya,bid=float(m['yes_bid_dollars'] or 0),model_p=mp,raw=raw,status=m['status']))
    cur=d.get('cursor')
    if not cur or not ms: break
allt=sorted(set(tickers+[g['t'] for g in GL]))
LIVE=fetch(allt)
print('live fetched',len(LIVE),'of',len(allt))
# ---------- injuries refresh (ESPN now + newest official NBA PDF) ----------
def inj():
    EI={}
    for sp in ('basketball/nba','hockey/nhl'):
        j=J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/injuries')
        for t in j.get('injuries',[]):
            for x in t.get('injuries',[]): EI[norm_n(x['athlete']['displayName'])]=x.get('status')
    return EI
EI=inj()
ET=ZoneInfo('America/New_York'); REP={}; repname=None
t0=datetime.now(ET).replace(second=0,microsecond=0); t0-=timedelta(minutes=t0.minute%15)
for i in range(0,12):
    s=(t0-timedelta(minutes=15*i)).strftime('%I_%M%p')
    try:
        dd=urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-02_{s}.pdf',headers={'User-Agent':'Mozilla/5.0'}),timeout=20).read(); open('/tmp/rep_round.pdf','wb').write(dd); repname=s; break
    except Exception: continue
if repname:
    subprocess.run(['pdftotext','-layout','/tmp/rep_round.pdf','/tmp/rep_round.txt'])
    for ln in open('/tmp/rep_round.txt'):
        for m in re.finditer(r"([A-Z][A-Za-z'\.\- ]+?), ([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)?)\s{2,}(Out|Questionable|Doubtful|Probable|Available)",ln):
            last=re.split(r'\s{2,}',m.group(1))[-1].strip(); REP[norm_n(m.group(2)+' '+last)]=m.group(3)
print('official PDF edition ET',repname,'parsed',len(REP),'| ESPN statuses',len(EI))
rows=[]; drops=collections.Counter()
def fam(mk): return mk
for l in L+nhl_yes:
    tip=l['tip'] if isinstance(l['tip'],datetime) else datetime.fromisoformat(l['tip'])
    if tip<=NOW+MIN_LEAD: drops['tipped/<6min']+=1; continue
    m=LIVE.get(l['t'])
    if l['t'] in LIVE:
        if m['status']!='active': drops['not active']+=1; continue
        ask=float(m['yes_ask_dollars'] if l['side']=='yes' else m['no_ask_dollars']); bid=float(m['yes_bid_dollars'] or 0) if l['side']=='yes' else float(m['no_bid_dollars'] or 0)
    else: ask=l['ask']; bid=l['bid']
    if not(.5<=ask<=.94): drops['ask moved out of .50-.94']+=1; continue
    n=norm_n(l['player']); st=EI.get(n,'not listed'); rs=REP.get(n,'not listed')
    if st not in('not listed','Active') or rs not in('not listed','Available'): drops[f'injury {st}/{rs}']+=1; continue
    mp=l['model_p']
    if mp is None: drops['saturated']+=1; continue
    cp=cal_prob(mp,ask,l['lg'],'PROP_'+l['mk'],P)
    o,no=OFF.get((l['lg'],l['side'],'player_'+l['mk'].replace('player_','')) ,(None,0))
    if l['lg']=='nhl' and l['side']=='yes': o,no=-0.0467,1122
    if o is None: o,no=OFF.get((l['lg'],l['side'],l['mk']),(None,0))
    if o is None: drops['no measured offset']+=1; continue
    padj=min(.99,max(.01,ask+o))
    rows.append(dict(ticker=l['t'],game=l['game'],lg=l['lg'],tip_pt=tip.astimezone(PT).strftime('%I:%M %p'),tip_utc=tip.isoformat(),mins_to_tip=round((tip-NOW).total_seconds()/60),player=l['player'],team=l['team'],market=l['mk'],side=l['side'],line=f"{l['k']}+" if l['side']=='yes' else f"under {l['k']}",
      ask=ask,bid=bid,fee=fee(ask),model_p=mp,cal_p=cp,bias_off=o,off_n=no,p_adj=padj,
      edge_cal=cp-ask-fee(ask),edge_adj=padj-ask-fee(ask),model_minus_ask=mp-ask,sign=1 if l['side']=='yes' else -1,kind='prop'))
for g in GL:
    tip=datetime.fromisoformat(g['tip']); 
    if tip<=NOW+MIN_LEAD: drops['gl tipped']+=1; continue
    m=LIVE.get(g['t']); 
    if not m or m['status']!='active': continue
    ask=float(m['yes_ask_dollars'] if g['side']=='yes' else m['no_ask_dollars'])
    if not .5<=ask<=.97: continue
    rows.append(dict(ticker=g['t'],game=g['game'],lg=g['lg'],tip_pt=tip.astimezone(PT).strftime('%I:%M %p'),tip_utc=tip.isoformat(),mins_to_tip=round((tip-NOW).total_seconds()/60),player=g.get('label'),team=g.get('label'),market=g['mk'],side=g['side'],line=str(g.get('k') or ''),
      ask=ask,bid=0,fee=fee(ask),model_p=g.get('model_p'),cal_p=ask,bias_off=0.0,off_n=0,p_adj=ask,edge_cal=-fee(ask),edge_adj=-fee(ask),model_minus_ask=(g.get('model_p')-ask) if g.get('model_p') is not None else None,sign=0,kind='gameline'))
D=pd.DataFrame(rows)
print('drops',dict(drops)); print(D.groupby(['kind','lg','side']).size())
D.to_pickle('/tmp/round_legs.pkl')
json.dump(dict(now_utc=NOW.isoformat(),now_pt=NOW.astimezone(PT).isoformat(),drops=dict(drops),pdf=repname,offsets={f'{a}|{b}|{c}':v for (a,b,c),v in OFF.items()}),open('round_meta.json','w'),indent=1)
