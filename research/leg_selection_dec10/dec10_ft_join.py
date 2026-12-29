import json,re
FT='/workspace/master-betting/research/forward_tracker/'
G=json.load(open('dec10_graded.json'))
need={(r['ticker'],r['side']) for rows in G.values() for r in rows}
last={}
for l in open(FT+'log.jsonl'):
    r=json.loads(l)
    k=(r['ticker'],r['side'])
    if k in need and r['logged_at']<r['tip']:
        if k not in last or r['logged_at']>last[k]['logged_at']: last[k]=r
print(len(need),len(last))
for tag,rows in G.items():
    for r in rows:
        f=last.get((r['ticker'],r['side']))
        if f: r.update(ft_proj_min=f.get('proj_min'),ft_spread=f.get('spread'),ft_cal_p=f.get('cal_p'),ft_ask=f.get('ask'),ft_injury=f.get('injury'),ft_logged=f['logged_at'])
json.dump(G,open('dec10_graded_ft.json','w'))
for tag,rows in G.items():
    for r in rows:
        if r.get('state2')=='miss': print(tag,r['leg'],r['side'],r['thr'],'ask',r['ask'],'act',r['actual_box'],'min today',r['min'],'proj_min',r.get('ft_proj_min') and round(r['ft_proj_min'],1),'spread',r.get('ft_spread'),'inj',r.get('ft_injury'))
