"""Dec 11 2026 Bet Placer build (Grok Bot, ~11:10 AM PT). Reuses dec10_gb_fun/build.py logic on fw_pool_mf.json (model legs +
market-fallback legs at ask 0.85-0.95), plus FINDINGS.md screens for NBA props and cal_p/gate logging. Writes gb_tickets.json."""
import json,collections,math,re,sys,unicodedata,urllib.request,pandas as pd
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting')
from engine.alt_ladder import cal_prob, load_params
PT=ZoneInfo('America/Los_Angeles'); now=datetime.now(PT); P=load_params()
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
pool=json.load(open('fw_pool_mf.json'))['legs']
# start times (ESPN) per league
SP={'nba':'basketball/nba','nhl':'hockey/nhl','cbb':'basketball/mens-college-basketball'}
AB={'NY':'NYK','GS':'GSW','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS'}
ST={}
for lg,sp in SP.items():
    for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates=20261211'+('&groups=50&limit=400' if lg=='cbb' else ''))['events']:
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
D=pd.read_pickle('/workspace/master-betting/research/off_on_game/cache/logs.pkl'); D['nk']=D.name.map(norm)
NBA=D[(D.lg=='nba')&(~D.dnp)].sort_values('date')
STC={'KXNBAPTS':'pts','KXNBAREB':'reb','KXNBAAST':'ast','KXNBA3PT':'tpm'}
KEYOUT={'SAS'}   # Kornet, T. Harris, K. Johnson out (ESPN injuries 11:0x AM PT); Wembanyama/Harper DTD (excluded by fwpool injury screen)
drops=collections.Counter(); C=[]; NOteam=collections.Counter()
for l in sorted(pool,key=lambda l:-l['ask']):
    gs=gstart(l['lg'],l['game'])
    if not gs: drops['no start']+=1; continue
    if gs[1]!='STATUS_SCHEDULED' or gs[0]<=now: drops['started']+=1; continue
    l=dict(l,start=gs[0].strftime('%-I:%M %p PT'),start_iso=gs[0].isoformat(),game_name=gs[2],screen='')
    if l['lg']=='nba' and l['ser'] in STC:
        name=l['sub'].split(':')[0]; k=int(re.search(r'(\d+)\+',l['sub']).group(1)); p=NBA[NBA.nk==norm(name)]
        if not len(p): drops['nba no log']+=1; continue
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
            if l3>=k-0.5: drops['nba NO last3 within 0.5']+=1; continue
            if l['team'][:3] in KEYOUT and l['ser'] in ('KXNBAPTS','KXNBA3PT'):
                if NOteam[l['team'][:3]]>=1: drops['nba NO scoring stack on team w/ key out']+=1; continue
                NOteam[l['team'][:3]]+=1
    fam='prop' if l['prop'] else 'game'
    sport=l['lg']
    cp=cal_prob(l['pre'],l['ask'],sport,'PROP' if l['prop'] else l['ser'],P) if sport in ('nba','nhl','nfl') else None
    l['cal_p_prop_family']=cp; l['cal_p_as_wired']=cal_prob(l['pre'],l['ask'],sport,l['ser'],P) if sport in ('nba','nhl','nfl') else None
    l['p_best']=l['pre'] if l['pre'] is not None else l['ask']
    C.append(l)
print(now.strftime('%H:%M'),'cands',len(C),dict(drops)); print(collections.Counter(c['game'] for c in C))
pl=lambda c: c['t'].rsplit('-',2)[1] if len(c['t'].split('-'))>=4 else c['t'].split('-')[0]+c['t'].split('-')[1]
use=collections.Counter(); out={}
SPEC=[('GB250a',250,0),('GB250b',250,1),('GB500',500,2),('GB1000',1000,3)]+[(f'K{m}{s}',m,i+4) for i,(m,s) in enumerate([(10,'a'),(10,'b'),(15,''),(20,''),(25,''),(30,''),(40,''),(50,''),(75,''),(100,''),(12,''),(35,'')])]
for name,tgt,rot in SPEC:
    small=tgt<=100
    for cap in range(4 if small else 8,16):
        sel=[];prod=1;pg=collections.Counter();pls=set()
        key=lambda c:(use[c['t']], (c['pre'] is None or c['pre']<=c['ask']) if small else 0, c.get('rank_down',False), -c['ask'])
        for c in sorted(C,key=key):
            if pg[c['game']]>=cap or pl(c) in pls: continue
            sel.append(c);pg[c['game']]+=1;pls.add(pl(c));prod/=c['ask']
            if prod>=tgt*1.05: break
        if prod>=tgt*1.05: break
    for c in sel: use[c['t']]+=1
    pj=math.prod(c['p_best'] for c in sel); aj=math.prod(c['ask'] for c in sel)
    cw=[c['cal_p_as_wired'] for c in sel]; cpf=[c['cal_p_prop_family'] for c in sel]
    out[name]=dict(target=tgt,cap=cap,posted=prod,model_over_ask=pj/aj,cal_joint_as_wired=(math.prod(cw) if None not in cw else None),cal_joint_prop_family=(math.prod(cpf) if None not in cpf else None),legs=sel)
    print(name,'legs',len(sel),'posted %.1f'%prod,'cap',cap,'model/ask %.3f'%(pj/aj),'calwired',None if None in cw else round(math.prod(cw)*prod,3),'calprop',None if None in cpf else round(math.prod(cpf)*prod,3),dict(pg))
json.dump(dict(ts=now.isoformat(timespec='seconds'),drops=dict(drops),tickets=out),open('gb_tickets.json','w'),indent=1)
