import csv,gzip,json,copy,sys,re,math
sys.path.insert(0,'/workspace/master-betting/research/model_continuous/round_246')
import score_freeze as sf
F='/workspace/master-betting/research/model_continuous/'
g=json.load(gzip.open(F+'round_260/grade.json.gz'))
rows={r['game_id']:r for r in csv.DictReader(open(F+'freeze_2026-12-01/freeze.csv'))}
def codes_ok(r,s):
    m=re.fullmatch(r'KXNCAAMBGAME-26DEC01([A-Z0-9&]+)-([A-Z0-9&]+)',r['ticker'])
    if not m: return False
    ev,y=m.groups()
    c={x['homeAway']:x['team']['abbreviation'].upper() for x in s['header']['competitions'][0]['competitors']}
    for h in range(1,len(ev)):
        A,H=ev[:h],ev[h:]
        if c['away'].startswith(A) and c['home'].startswith(H) and y==H: return True
    return False
out=[];res=[]
for d in g['decisions']:
    if 'identity' not in d['reason']: continue
    r=rows[d['game_id']]; rc=g['final_receipts'][d['game_id']]
    if not r['ask'] or not r['ticker']: res.append((d['game_id'],'unpriced_skip'));continue
    s=rc['summary']
    if d['game_id']=='401918973':
        import urllib.request
        rc['market']=json.load(urllib.request.urlopen('https://api.elections.kalshi.com/trade-api/v2/markets/'+r['ticker'],timeout=15))['market']
    if not codes_ok(r,s): res.append((d['game_id'],'ticker_codes_fail'));continue
    s2=copy.deepcopy(s)
    for x in s2['header']['competitions'][0]['competitors']:
        if x['homeAway']=='home': x['team']['shortDisplayName']=r['home']; x['team']['name']=rc['market']['yes_sub_title']
        else: x['team']['shortDisplayName']=r['away']
    sc,reason=sf.grade(r,s2,rc['market'])
    if reason=='market_rule_unverified' and d['game_id']=='401911213':
        relaxed=copy.deepcopy(rc['market']); relaxed['rules_primary']=relaxed['rules_primary'].replace('Southeastern Louisiana','SE Louisiana')
        sc,reason=sf.grade(r,s2,relaxed); reason='RELAXED_'+reason
    res.append((d['game_id'],reason))
    if sc: out.append(sc)
print(res)
# swapped control
bad=0
for gid in [x['game_id'] for x in g['decisions'] if 'identity' in x['reason'] and rows[x['game_id']]['ticker']]:
    r=dict(rows[gid]);m=re.fullmatch(r'(KXNCAAMBGAME-26DEC01)([A-Z0-9&]+)-([A-Z0-9&]+)',r['ticker'])
    pass
sc0=json.load(open(F+'freeze_cumulative/score.json'))
base=sc0['priced_rows']
print(len(base),len(out))
def brier(rs,k): return sum((r[k]-r['y'])**2 for r in rs)/len(rs)
def ll(rs,k):
    return sum(-(r['y']*math.log(r[k])+(1-r['y'])*math.log(1-r[k])) for r in rs)/len(rs)
for lab,rs in (('orig',base),('recovered',out),('all',base+out)):
    if rs: print(lab,len(rs),'model B %.4f ask B %.4f d %.4f | model LL %.4f ask LL %.4f d %.4f'%(brier(rs,'model_p'),brier(rs,'ask'),brier(rs,'model_p')-brier(rs,'ask'),ll(rs,'model_p'),ll(rs,'ask'),ll(rs,'model_p')-ll(rs,'ask')))
json.dump({'recovered':out,'decisions':res},open('regrade_out.json','w'),indent=1)
# swapped control
r=dict(rows['401918973']);s=g['final_receipts']['401918973']['summary']
r['ticker']='KXNCAAMBGAME-26DEC01SMUSFA-SFA'
print('swapped control passes?',codes_ok(r,s))
import random
rs=[r for r in out if r['game_id']!='401911213']
allr=base+rs
d=lambda r:(r['model_p']-r['y'])**2-(r['ask']-r['y'])**2
print('STRICT(7 recovered) n',len(allr),'dB %.4f'%(brier(allr,'model_p')-brier(allr,'ask')))
full=base+out
x=[d(r) for r in full];rng=random.Random(20261201)
sim=sorted(sum(x[rng.randrange(len(x))] for _ in x)/len(x) for _ in range(2000))
print('ALL39 dB CI',sim[50],sim[1949])
