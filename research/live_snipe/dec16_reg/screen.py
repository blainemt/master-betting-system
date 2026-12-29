import sys,os,json,math,collections,unicodedata,re,urllib.request
sys.path.insert(0,'/workspace/master-betting'); sys.path.insert(0,'/workspace/master-betting/research/preflight')
import preflight as pf
H='/workspace/master-betting/research/live_snipe/dec16_reg/'
L=json.load(open(H+'pool_live.json'))['legs']
for l in L: l.update(mk=l['stat_type'],cal_use=l['p_cal'],p_source='family_table_shrink')
al={a['leg_key'] for a in json.load(open('/workspace/master-betting/research/leg_provenance/2026-12-16_kalshi_w6.json'))['allowlist']}
R1={(l['ticker'],l['side']) for l in json.load(open('/workspace/master-betting/data/real_bets/dec16_R1_receipt.json'))['legs']}
D=collections.Counter(); D['pool']=len(L)
L=[l for l in L if l['t']+'|'+l['side'] in al]; D['after_prov']=len(L)
L=[l for l in L if (l['t'],l['side']) not in R1 and l['t'] not in {t for t,_ in R1}]; D['after_R1_excl']=len(L)
L=[l for l in L if l['lg'] in ('nba','nhl')]; D['nba_nhl']=len(L)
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
json.dump(INJ,open(H+'espn_inj.json','w'))
b=len(keep); keep=[l for l in keep if _n(l['player']) not in INJ]; D['espn_listed_removed']=b-len(keep)
b=len(keep); keep=[l for l in keep if l['p_cal']>=0.80]; D['pcal<0.8']=b-len(keep)
for l in keep: l['_k']=l['t']+'|'+l['side']; l['alt_cal_p']=l['ask']; l['ratio']=l['p_cal']/l['ask']
D['usable']=len(keep)
print(dict(D)); print(collections.Counter((l['lg'],l['stat_type'],l['side']) for l in keep))
print('ratio dist',sorted(round(l['ratio'],3) for l in keep)[::-1][:80])
print('tips',collections.Counter(l['tip'][11:16] for l in keep))
json.dump(keep,open(H+'usable.json','w'),indent=0,default=str)
