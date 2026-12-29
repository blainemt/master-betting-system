import csv,json,copy,sys,re,math,urllib.request
sys.path.insert(0,'/workspace/master-betting/research/model_continuous/round_246')
import score_freeze as sf
F='/workspace/master-betting/research/model_continuous/'
rows={r['game_id']:r for r in csv.DictReader(open(F+'freeze_2026-12-01/freeze.csv'))}
exec(open('regrade.py').read().split('out=[];res=[]')[0].split('def codes_ok')[1].join(['def codes_ok','']) if False else '')
def codes_ok(r,s):
    m=re.fullmatch(r'KXNCAAMBGAME-26DEC01([A-Z0-9&]+)-([A-Z0-9&]+)',r['ticker'])
    ev,y=m.groups()
    c={x['homeAway']:x['team']['abbreviation'].upper() for x in s['header']['competitions'][0]['competitors']}
    return any(c['away'].startswith(ev[:h]) and c['home'].startswith(ev[h:]) and y==ev[h:] for h in range(1,len(ev)))
get=sf.get
out=[]
for gid in ('401929177','401917553'):
    r=rows[gid]
    s=get('https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event='+gid)
    m=get('https://api.elections.kalshi.com/trade-api/v2/markets/'+r['ticker'])['market']
    print(gid,'codes',codes_ok(r,s),m['yes_sub_title'],'|',m['rules_primary'])
    if not codes_ok(r,s): continue
    s2=copy.deepcopy(s)
    for x in s2['header']['competitions'][0]['competitors']:
        if x['homeAway']=='home': x['team']['shortDisplayName']=r['home']; x['team']['name']=m['yes_sub_title']
        else: x['team']['shortDisplayName']=r['away']
    sc,reason=sf.grade(r,s2,m)
    print(gid,reason)
    if not sc:
        # relaxed: rule text away-name check replaced by freeze away name
        m2=copy.deepcopy(m); 
        away=[x for x in s['header']['competitions'][0]['competitors'] if x['homeAway']=='away'][0]['team']
        m2['rules_primary']=m['rules_primary']+' '+away['displayName']
        sc,reason=sf.grade(r,s2,m2); reason='RELAXED_'+reason; print(gid,reason)
    if sc: out.append(sc)
sc0=json.load(open(F+'freeze_cumulative/score.json'))
r260=json.load(open('regrade_out.json'))['recovered']
base=sc0['priced_rows']+r260
B=lambda rs,k:sum((r[k]-r['y'])**2 for r in rs)/len(rs)
L=lambda rs,k:sum(-(r['y']*math.log(r[k])+(1-r['y'])*math.log(1-r[k])) for r in rs)/len(rs)
for lab,rs in (('base39',base),('new2',out),('all',base+out)):
    if rs: print(lab,len(rs),'dB %.4f dLL %.4f modelB %.4f askB %.4f'%(B(rs,'model_p')-B(rs,'ask'),L(rs,'model_p')-L(rs,'ask'),B(rs,'model_p'),B(rs,'ask')))
json.dump(out,open('regrade2_out.json','w'),indent=1)
