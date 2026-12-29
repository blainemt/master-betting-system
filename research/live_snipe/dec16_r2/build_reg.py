"""Dec 16 ~3:10 PM PT Bet Placer: R1-R7 regular (8-20x, $2.50) + D16_NOALT1000 (NBA NO only, $1). EV uses slate_planner p_cal (family_table_shrink) because alt_ladder.cal_prob returns cal_p==ask today (Grok Bot 3:07 PM PT steer)."""
import sys,os,json,math,collections,unicodedata,re,urllib.request
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/preflight')
import preflight as pf
H='/workspace/master-betting/research/live_snipe/dec16_r2/'
L=json.load(open(H+'pool_live.json'))['legs']
for l in L: l.update(mk=l['stat_type'],cal_use=l['p_cal'],p_source='family_table_shrink')
al={a['leg_key'] for a in json.load(open('/workspace/master-betting/research/leg_provenance/2026-12-16_kalshi_w6.json'))['allowlist']}
D=collections.Counter(); D['pool']=len(L)
L=[l for l in L if l['t']+'|'+l['side'] in al]; D['after_prov_w6']=len(L)
inj,gl=pf.load_inj(),pf.load_goalies()
rows=pf.check_legs(pf.norm_pool(dict(legs=L)),0.85,inj,gl,xleg=False)
keep=[]
for l,r in zip(L,rows):
    l['pf_verdict']=r['verdict']; l['pf_flags']=r['flags']
    if r['verdict'] in ('DROP','SWAP'): D['pf_drop']+=1; continue
    if l['lg']=='nba' and l['side']=='yes' and any('CAUTION' in f for f in r['flags']): D['nba_yes_caution']+=1; continue
    if 'pettersson' in l['player'].lower(): D['pett']+=1; continue
    keep.append(l)
def _n(x): x=unicodedata.normalize('NFKD',x).encode('ascii','ignore').decode().lower(); return ' '.join(w for w in re.sub(r'[^a-z ]',' ',x).split() if w not in ('jr','sr','ii','iii','iv'))
INJ={}
for sp in ('basketball/nba','hockey/nhl'):
    d=json.load(urllib.request.urlopen(urllib.request.Request('https://site.api.espn.com/apis/site/v2/sports/'+sp+'/injuries',headers={'User-Agent':'Mozilla/5.0'}),timeout=20))
    for t in d.get('injuries',[]):
        for i in t.get('injuries',[]): INJ[_n(i['athlete']['displayName'])]=i.get('status')
b=len(keep); keep=[l for l in keep if _n(l['player']) not in INJ]; D['espn_listed_removed']=b-len(keep)
D['usable']=len(keep)
pos=[l for l in keep if l['p_cal']>l['ask']]; D['edge_pos']=len(pos)
print(dict(D)); print('usable by kind',collections.Counter((l['lg'],l['stat_type'],l['side']) for l in keep))
def scoring_no(l): return l['side']=='no' and l['stat_type'] in ('points','threes')
def build(cands,lo,hi,maxleg,nhlcap=1,gcap=3):
    sel=[]; post=1.0; g=collections.Counter(); gsc=collections.Counter(); nhl=ast=0; rebno=collections.Counter()
    for l in cands:
        if post>=lo or len(sel)>=maxleg: break
        if l['_k'] in used_local or any(x['player']==l['player'] for x in sel): continue
        if g[l['game']]>=gcap: continue
        if scoring_no(l) and gsc[l['game']]>=3: continue
        if l['lg']=='nhl' and nhl>=nhlcap: continue
        if l['stat_type']=='assists' and ast>=1: continue
        if l['stat_type']=='rebounds' and l['side']=='no' and rebno[l['team'][:3]]>=1: continue
        if post/l['ask']>hi: continue
        sel.append(l); post/=l['ask']; g[l['game']]+=1
        if scoring_no(l): gsc[l['game']]+=1
        if l['lg']=='nhl': nhl+=1
        if l['stat_type']=='assists': ast+=1
        if l['stat_type']=='rebounds' and l['side']=='no': rebno[l['team'][:3]]+=1
    return sel,post,len(g)
for l in keep: l['_k']=l['t']+'|'+l['side']; l['alt_cal_p']=l['ask']
pos.sort(key=lambda l:-(l['p_cal']/l['ask']))
used_local=set(); T={}
for i in range(1,8):
    name='R%d'%i
    sel,post,ng=build(pos,14,20,40)
    pj=math.prod(l['p_cal'] for l in sel) if sel else 0; ok=post>=8
    if ok: used_local|={l['_k'] for l in sel}
    T[name]=dict(kind='regular',target=14,stake=2.50,ok=ok,posted=post,n=len(sel),legs=sel if ok else [],family_joint=pj,ev_at_posted=pj*post,need_mult=(1.05/pj if pj else None),need_pct=(1.05/pj/post if pj else None),model_floor=min([l['p_cal'] for l in sel]) if sel else None,games=ng)
    print(name,'ok' if ok else 'SHORT',len(sel),'posted %.1f'%post,'EV@posted %.3f'%(pj*post),'need fill pct %.2f'%(T[name]['need_pct'] or 0),'floor',T[name]['model_floor'],'games',ng)
# NOALT1000: NBA NO only, may reuse; one leg per player; rank by p_cal then gap
used_local=set()
na=[l for l in keep if l['lg']=='nba' and l['side']=='no' and 0.85<=l['ask']<0.95]
na.sort(key=lambda l:(-l['p_cal'],l['ask']))
sel,post,ng=build(na,900,1100,80,nhlcap=0,gcap=6)
pj=math.prod(l['p_cal'] for l in sel) if sel else 0
T['D16_NOALT1000']=dict(kind='ladder',target=1000,stake=1.00,ok=post>=900,posted=post,n=len(sel),legs=sel if post>=900 else [],family_joint=pj,ev_at_posted=pj*post,need_mult=None,need_pct=None,model_floor=min([l['p_cal'] for l in sel]) if sel else None,games=ng)
print('D16_NOALT1000',len(na),'cands; legs',len(sel),'posted %.1f'%post,'EV@posted %.3f'%(pj*post),'floor',T['D16_NOALT1000']['model_floor'],'games',ng)
json.dump(dict(tickets=T,counts=dict(D)),open(H+'tickets.json','w'),indent=0,default=str)
for n,t in T.items():
    if t['ok']: json.dump(dict(built_pt=n,legs=t['legs']),open('/workspace/master-betting/research/preflight/staged_D16_%s.json'%n,'w'),default=str)

