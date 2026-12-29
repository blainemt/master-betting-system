"""Grade PROTOCOL_2026-11-12 tests 2-5 (+PHI-excluded sensitivity for 2-4) by exec'ing the registered scripts with ONLY input paths /
output filenames substituted. No constants or methods changed. Paper only, read-only DB."""
import sys,os,json,math,gzip,random
H=os.path.dirname(os.path.abspath(__file__));DP=os.path.dirname(H);GW=os.path.dirname(DP)
def sub(src,pairs):
    for a,b in pairs:
        assert a in src,(a[:60]);src=src.replace(a,b)
    return src
res={}
# Test 2: pooled form C Nov10+11+12
for tag,p12 in (('primary','panel_2026-11-12_frozen.jsonl.gz'),('exPHI','grade_2026-11-12/panel_2026-11-12_exPHI.jsonl.gz')):
    os.chdir(DP)
    src=sub(open('formC_pooled.py').read(),[("('2026-11-11','panel_2026-11-11_frozen.jsonl.gz'))",f"('2026-11-11','panel_2026-11-11_frozen.jsonl.gz'),('2026-11-12','{p12}'))"),
      ("for d in ('2026-11-10','2026-11-11')}","for d in ('2026-11-10','2026-11-11','2026-11-12')}"),
      ("open('formC_pooled_1110_1111.json','w')",f"open('grade_2026-11-12/formC_pooled_1110_1112_{tag}.json','w')")])
    ns={};exec(src,ns);res[f'T2_formC_pooled_{tag}']=ns['out']
# Test 3: side asymmetry, Nov 12 alone (protocol: side prob>=0.70, |p-m|<0.10, under side; success iff hit-mid CI>0)
for tag,p in (('primary',f'{DP}/panel_2026-11-12_frozen.jsonl.gz'),('exPHI',f'{H}/panel_2026-11-12_exPHI.jsonl.gz')):
    src=open(f'{DP}/grade_day.py').read().split("out={'date'")[0];sys.argv=['x','2026-11-12',p];ns={};exec(src,ns)
    legs=[]
    for r in ns['rows']:
        for side,ps,ms,ys,a in (('over',r['p'],r['m'],r['y'],r['over_ask']),('under',1-r['p'],1-r['m'],1-r['y'],r['under_ask'])):
            if ps>=0.70 and abs(r['p']-r['m'])<0.10:legs.append(dict(g=r['g'],side=side,p=ps,m=ms,y=ys,a=a))
    o={}
    for side in ('under','over'):
        X=[x for x in legs if x['side']==side];A=[x for x in X if x['a']]
        o[side]=dict(n=len(X),hit=round(sum(x['y'] for x in X)/len(X),3),mid=round(sum(x['m'] for x in X)/len(X),3),model=round(sum(x['p'] for x in X)/len(X),3),
          hit_minus_mid=ns['boot'](X,lambda x:x['y']-x['m']),hit_minus_ask=ns['boot'](A,lambda x:x['y']-x['a']))
    o['success']=o['under']['hit_minus_mid'][1][0]>0;o['point_ge_0.02']=o['under']['hit_minus_mid'][0]>=0.02
    res[f'T3_side_{tag}']=o
# Test 4: injury-tag rule, run.py unchanged except panel and output
for tag,p in (('primary',f'{DP}/panel_2026-11-12_frozen.jsonl.gz'),('exPHI',f'{H}/panel_2026-11-12_exPHI.jsonl.gz')):
    os.chdir(H)
    src=sub(open(f'{GW}/injury_role_2026-11-12/run.py').read(),[("sys.argv=['x','2026-11-11',f'{ROOT}/research/grok_work/daily_panel/panel_2026-11-11_frozen.jsonl.gz']",f"sys.argv=['x','2026-11-12','{p}']"),
      ("open('result.json','w')",f"open('T4_injury_{tag}.json','w')")])
    ns={};exec(src,ns);res[f'T4_injury_{tag}']=ns['out']
# Test 5: total surprise <-> rebounds, run_confirm method on Nov 12 games only; success iff rebounds corr CI<0
os.chdir(f'{GW}/total_prop_corr')
src=open('run_confirm.py').read()
i=src.index("P={'2026-11-05'");j=src.index("}",src.index("'2026-11-11':"))+1
src=src[:i]+"P={'2026-11-12':'../daily_panel/panel_2026-11-12_frozen.jsonl.gz'}"+src[j:]
src=sub(src,[("out['success']=out.get('points',{}).get('ci',[0])[0]>0","out['success']=out.get('rebounds',{}).get('ci',[0,0])[1]<0"),
  ("open('result_confirm.json','w')",f"open('{H}/T5_total_rebounds.json','w')")])
ns={};exec(src,ns);res['T5_total_rebounds']=ns['out']
json.dump(res,open(f'{H}/tests_2to5.json','w'),indent=1)
