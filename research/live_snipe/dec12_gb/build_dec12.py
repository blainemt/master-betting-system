"""Dec 12 2026 Grok Bot build (~1:10 PM PT). Model-backed legs only (fw_pool.json, ALLOW_MKT_FALLBACK=0; NBA from
data/predictions/nba_2026-12-12.json 12:45 PM run, CBB from cbbpool). Rules: raw model p>=0.50, spread<=0.05 (pool), no CBB total OVER .85-.95,
<=3 same-game NO-scoring props/ticket, game diversification, ESPN injuries (fwpool) + NBA official 1:00 PM report O/Q/D exclusion (BUG-043 workaround).
Writes gb_tickets.json + staged_<NAME>.json for research/preflight/preflight.py staged."""
import json,collections,math,re,sys,unicodedata,urllib.request,glob,os,pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting')
from engine.alt_ladder import cal_prob, load_params
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT); P=load_params()
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
pool=json.load(open('fw_pool.json'))['legs']
SP={'nba':'basketball/nba','nhl':'hockey/nhl','cbb':'basketball/mens-college-basketball'}
AB={'NY':'NYK','GS':'GSW','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS'}
ST={}
for lg,sp in SP.items():
    for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261212'+('&groups=50&limit=400' if lg=='cbb' else ''))['events']:
        t=[x['team']['abbreviation'].upper() for x in e['competitions'][0]['competitors']]
        if lg=='nba': t=[AB.get(x,x) for x in t]
        ST.setdefault(lg,[]).append((t,datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(PT),e['status']['type']['name'],e['shortName']))
def gstart(lg,g):
    for t,dt,s,sh in ST.get(lg,[]):
        alts=[{x,x[:-1] if len(x)==3 else x,{'LA':'LAK','SJ':'SJS'}.get(x,x)} for x in t]
        for i in range(2,len(g)-1):
            a,b=g[:i],g[i:]
            if (a in alts[0] and b in alts[1]) or (a in alts[1] and b in alts[0]): return dt,s,sh
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower(); s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
# NBA official injury report (latest txt)
rep=sorted(glob.glob('/workspace/master-betting/research/availability/snapshots/2026-12-12/nba_official/*.pdf.txt'),key=os.path.getmtime)[-1]
REPTXT=open(rep).read()
OQD=set()
for m in re.finditer(r"([A-Z][A-Za-z'\.\-]+(?: [A-Z][A-Za-z'\.\-]+)*(?: (?:Jr\.|Sr\.|II|III|IV))?),\s*([A-Z][A-Za-z'\.\-]+)\s+(Out|Questionable|Doubtful)",REPTXT):
    OQD.add(norm(m.group(2)+' '+m.group(1)))
print('official report',os.path.basename(rep),'O/Q/D names',len(OQD))
D=pd.read_pickle('/workspace/master-betting/research/off_on_game/cache/logs.pkl'); D['nk']=D.name.map(norm)
NBA=D[(D.lg=='nba')&(~D.dnp)].sort_values('date')
STC={'KXNBAPTS':'pts','KXNBAREB':'reb','KXNBAAST':'ast','KXNBA3PT':'tpm'}
drops=collections.Counter(); C=[]
for l in sorted(pool,key=lambda l:-l['ask']):
    if l['pre'] is None or not str(l['src']).startswith('model'): drops['no model p']+=1; continue
    if l['pre']<0.50: drops['model p<0.50']+=1; continue
    if l['ask']-l['bid']>0.20: drops['spread>0.20']+=1; continue
    if l['lg']=='cbb' and l.get('total') and l['side']=='yes' and 0.85<=l['ask']<=0.95: drops['cbb total OVER .85-.95']+=1; continue
    gs=gstart(l['lg'],l['game'])
    if not gs: drops['no start']+=1; continue
    if gs[1]!='STATUS_SCHEDULED' or gs[0]<=now: drops['started']+=1; continue
    l=dict(l,start=gs[0].strftime('%-I:%M %p PT'),start_iso=gs[0].isoformat(),game_name=gs[2],screen='')
    if l['lg']=='nba' and l['ser'] in STC:
        name=l['sub'].split(':')[0]
        if norm(name) in OQD: drops['NBA official report O/Q/D']+=1; continue
        k=int(re.search(r'(\d+)\+',l['sub']).group(1)); l['k']=k; p=NBA[NBA.nk==norm(name)]
        if not len(p): drops['nba no log']+=1; continue
        if (p['date'].max()<pd.Timestamp('2026-12-01')) if 'date' in p else False: drops['nba no recent game']+=1; continue
        v=p[STC[l['ser']]].values; l20=(v[-20:]>=k).mean(); l3=v[-3:].mean(); bench=(1-p.starter.tail(5).mean())*5; low=(p['min'].tail(10)<20).sum(); m10=p['min'].tail(10).mean()
        l['screen']=f'last20 {k}+ rate {l20:.0%}; last3 avg {l3:.1f}; bench {bench:.0f}/5; <20min {low}/10; L10 min {m10:.1f}'
        if l['side']=='yes':
            if bench>=3 or low>=3: drops['nba YES role/minutes']+=1; continue
            if l20<l['ask']-0.10: drops['nba YES own rate < price-10']+=1; continue
            if l3<k: drops['nba YES last3 < line']+=1; continue
            if not (m10>=28 and l20>=0.95): l['rank_down']=True
        else:
            if l['ser']=='KXNBA3PT' and k<=5: drops['nba 3PT NO k<=5']+=1; continue
            if (l20)>(1-l['ask'])+0.10: drops['nba NO reach rate beats implied +10']+=1; continue
            if l3>=k-0.5: drops['nba NO last3 within 0.5 (on-the-line)']+=1; continue
            if l3>=k-1.5: l['rank_down']=True   # near the X+ line
    l['noscore']=(l['side']=='no' and l['prop'] and l['ser'] in ('KXNHLGOAL','KXNHLAST','KXNHLPTS','KXNBAPTS','KXNBA3PT'))
    sport=l['lg']
    l['cal_p_as_wired']=cal_prob(l['pre'],l['ask'],sport,l['ser'],P) if sport in ('nba','nhl','nfl') else l.get('p_cal')
    l['p_best']=l['pre']; l['pmin']=min(l['pre'],l['ask'])
    C.append(l)
print(now.strftime('%H:%M'),'cands',len(C),dict(drops)); print(collections.Counter(c['game'] for c in C))
pl=lambda c: c['t'].rsplit('-',2)[1] if len(c['t'].split('-'))>=4 else c['t'].split('-')[0]+c['t'].split('-')[1]
use=collections.Counter(); out={}
SCALE=float(os.environ.get('SCALE','1.7'))
SPEC=[('D12_100',100),('D12_250',250),('D12_500',500),('D12_750',750),('D12_1000',1000)]
for name,tgt in SPEC:
    post=tgt*SCALE
    for cap in range(3,30):
        sel=[];prod=1;pg=collections.Counter();pls=set();nsg=collections.Counter()
        key=lambda c:(use[c['t']], c.get('rank_down',False), -c['pmin'])
        for c in sorted(C,key=key):
            if pg[c['game']]>=cap or pl(c) in pls: continue
            if c['noscore'] and nsg[c['game']]>=3: continue
            sel.append(c);pg[c['game']]+=1;pls.add(pl(c));prod/=c['ask']
            if c['noscore']: nsg[c['game']]+=1
            if prod>=post: break
        if prod>=post: break
    for c in sel: use[c['t']]+=1
    pj=math.prod(c['p_best'] for c in sel); aj=math.prod(c['ask'] for c in sel)
    out[name]=dict(target=tgt,cap=cap,posted=prod,model_joint=pj,model_over_ask=pj/aj,legs=sel)
    print(name,'legs',len(sel),'posted %.1f'%prod,'cap',cap,'model_joint %.4f'%pj,'model/ask %.3f'%(pj/aj),'games',len(pg))
    stg=dict(built_pt=now.isoformat(timespec='seconds'),games=sorted(pg),legs=[dict(t=c['t'],ev=c['ev'],lg=c['lg'],game=c['game'],tip=c['start_iso'],player=(c['sub'].split(':')[0] if c['prop'] else None),team=c.get('team'),ser=c['ser'],k=c.get('k'),side=c['side'],ask=c['ask'],bid=c['bid'],model_p=c['pre'],p_adj=c['pre'],sub=c['sub']) for c in sel])
    json.dump(stg,open(f'/workspace/master-betting/research/preflight/staged_{name}.json','w'),indent=1)
json.dump(dict(ts=now.isoformat(timespec='seconds'),drops=dict(drops),official_report=rep,tickets=out),open('gb_tickets.json','w'),indent=1,default=str)
