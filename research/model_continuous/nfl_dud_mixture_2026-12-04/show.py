import json,sys
R=json.load(open('research/model_continuous/nfl_dud_mixture_2026-12-04/results.json'))
MKS=['player_receptions','player_reception_yds','player_rush_yds']; ARMS=['PLAIN','FLAT2','MIX','MIXD','PLAIN_D']
f=lambda x,k=100,d=2: ('%.*f'%(d,x*k)) if x is not None and x==x else 'nan'
def cell(c): return 'n=%d g=%s p=%s hit=%s gap=%s [%s,%s]'%(c['n'],c.get('games'),f(c.get('p',0),1,3),f(c.get('hit',0),1,3),f(c['gap']),f(c['lo']),f(c['hi'])) if c.get('n') else 'n=0'
def block(title,tabs):
    print('\n###',title)
    for mk in MKS:
        t=tabs[mk]; print('\n**',mk,'** union set C n=%d games=%d'%(t['nC'],t['gC']))
        print('| arm | own legs | games | mean p | hit | gap pp [95% CI] | LL(C) | Brier(C) | LL(U50) |')
        for a in ARMS:
            g=t['gap'][a]; print('| %s | %d | %s | %s | %s | %s [%s,%s] | %.4f | %.5f | %.4f |'%(a,g['n'],g.get('games'),f(g.get('p',0),1,3),f(g.get('hit',0),1,3),f(g['gap']),f(g['lo']),f(g['hi']),t['loss_C'][a]['ll'],t['loss_C'][a]['br'],t['loss_U'][a]['ll']))
        print('paired LL (C), x1e-4 [CI]  / Brier x1e-4:')
        for k in ['MIX-FLAT2','MIXD-FLAT2','MIX-PLAIN','MIX-PLAIN_D','MIXD-PLAIN_D','FLAT2-PLAIN','MIX-MIXD']:
            p=t['paired']['C|'+k]; q=t['paired']['U50|'+k]
            print('  %-14s LL(C) %s [%s,%s] p=%.3f | Br(C) %s [%s,%s] | LL(U50) %s [%s,%s]'%(k,f(p['ll']['pt'],1e4,1),f(p['ll']['lo'],1e4,1),f(p['ll']['hi'],1e4,1),p['ll']['p2'],f(p['br']['pt'],1e4,2),f(p['br']['lo'],1e4,2),f(p['br']['hi'],1e4,2),f(q['ll']['pt'],1e4,1),f(q['ll']['lo'],1e4,1),f(q['ll']['hi'],1e4,1)))
if __name__=='__main__':
    block('2025 PRIMARY played-only',R['y2025'])
    block('2025 S-DNP (scratches as losses)',R['dnp'])
    print('\nHOLM',json.dumps({k:round(v,4) for k,v in R['holm'].items()},indent=0))
    print('\nVERDICT',json.dumps(R['verdict'],indent=1))
    print('\nPOOLED',json.dumps({nm:{k:(f(v['pt'],1e4,1),f(v['lo'],1e4,1),f(v['hi'],1e4,1)) for k,v in d.items()} for nm,d in R['y2025']['pooled'].items()}))
