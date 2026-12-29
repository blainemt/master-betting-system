import sys,os,json,math,collections
sys.path.insert(0,'/workspace/master-betting')
from scripts.place_combo import enrich_cal_p
H='/workspace/master-betting/research/live_snipe/dec16_bp/'
L=json.load(open(H+'pool_live.json'))['legs']
al={a['leg_key'] if isinstance(a,dict) else a for a in json.load(open('/workspace/master-betting/research/leg_provenance/2026-12-16_kalshi_'+os.environ.get('WAVE','w4')+'.json'))['allowlist']}
L=[l for l in L if l['t']+'|'+l['side'] in al]
import urllib.request,unicodedata,re as _re
def _n(x): x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower(); return ' '.join(w for w in _re.sub(r'[^a-z ]',' ',x).split() if w not in ('jr','sr','ii','iii','iv'))
INJ={}
for sp in ('basketball/nba','hockey/nhl'):
    d=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/'+sp+'/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
    for t in d.get('injuries',[]):
        for i in t.get('injuries',[]): INJ[_n(i['athlete']['displayName'])]=i.get('status')
EXTRA=set(_n(x) for x in os.environ.get('EXPLAYERS','').split(',') if x.strip())
before=len(L); L=[l for l in L if _n(l['player']) not in INJ and _n(l['player']) not in EXTRA]
print('injury-listed/excluded removed',before-len(L),'espn listed',len(INJ))
json.dump(INJ,open(H+'inj_espn_snapshot.json','w'))
for l in L:
    o,j,n=enrich_cal_p([l]); l['alt_cal_p']=j
# prefer high p_cal, off-the-line (low equality risk)
L.sort(key=lambda l:(-l['p_cal'],(l['no_line_equality_risk'] or 0)))
used_players=set()
SPEC=([('R%d'%i,'regular',12,14.0,20.0) for i in range(1,8)] if os.environ.get('WITH_REG')=='1' else [])+[('D16_250','ladder',250,250*1.3,250*2.2),('D16_500','ladder',500,500*1.3,500*2.2),('D16_750','ladder',750,750*1.3,750*2.0),('D16_1000','ladder',1000,1000*1.3,1000*2.0)]
def scoring_no(l): return l['side']=='no' and l['stat_type'] in ('points','threes')
T={}
for name,kind,tgt,lo,hi in SPEC:
    sel=[]; prod=1.0; gcount=collections.Counter(); gsc=collections.Counter(); nhl=0; ast=0; rebno=collections.Counter()
    cap=3 if kind=='regular' else int(os.environ.get('LCAP','5'))
    for l in L:
        if prod>=lo: break
        if l['player'] in used_players or any(x['player']==l['player'] for x in sel): continue
        if gcount[l['game']]>=cap: continue
        if scoring_no(l) and gsc[l['game']]>=3: continue
        if l['lg']=='nhl' and nhl>=1: continue
        if l['stat_type']=='assists' and ast>=1: continue
        if l['stat_type']=='rebounds' and l['side']=='no' and rebno[l['team'][:3]]>=1: continue
        if prod/l['ask']>hi: continue
        sel.append(l); prod/=l['ask']; gcount[l['game']]+=1
        if scoring_no(l): gsc[l['game']]+=1
        if l['lg']=='nhl': nhl+=1
        if l['stat_type']=='assists': ast+=1
        if l['stat_type']=='rebounds' and l['side']=='no': rebno[l['team'][:3]]+=1
    ok=prod>=lo
    if ok:
        for l in sel: used_players.add(l['player'])
    pj=math.prod(l['p_cal'] for l in sel); aj=math.prod(l['alt_cal_p'] for l in sel) if sel and None not in [l['alt_cal_p'] for l in sel] else None
    T[name]=dict(kind=kind,target=tgt,ok=ok,posted=prod,n=len(sel),legs=sel if ok else [],family_joint=pj,alt_joint=aj,model_floor=min([l['p_cal'] for l in sel]) if sel else None,raw_ev_at_posted=pj*prod,alt_ev_at_posted=(aj*prod if aj else None),games=len(gcount))
    print(name,'ok' if ok else 'SHORT','legs',len(sel),'posted %.1f'%prod,'games',len(gcount),'famEV@posted %.3f'%(pj*prod),'altEV@posted',round(aj*prod,3) if aj else None,'floor',T[name]['model_floor'])
print('legs left',sum(1 for l in L if l['player'] not in used_players),'of',len(L))
json.dump(dict(tickets=T),open(H+'tickets.json','w'),indent=0,default=str)
