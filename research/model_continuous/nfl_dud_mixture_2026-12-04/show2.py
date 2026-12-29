import json,sys
sys.path.insert(0,'research/model_continuous/nfl_dud_mixture_2026-12-04')
from show import R,MKS,f,cell
A4=['PLAIN','FLAT2','MIX','MIXD']
def sub(title,tabs,kinds=('bands','dist','pos')):
    print('\n###',title)
    for mk in MKS:
        t=tabs[mk]; print('\n**',mk,'**')
        for kd in kinds:
            keys=list(t[kd]['PLAIN'].keys()); print('  [%s] cells: %s'%(kd,keys))
            for a in A4:
                print('   %-6s '%a+' | '.join('%s: %s'%(k,(('n%d %s [%s,%s]'%(t[kd][a][k]['n'],f(t[kd][a][k]['gap']),f(t[kd][a][k]['lo']),f(t[kd][a][k]['hi']))) if t[kd][a][k].get('n',0)>=30 else 'n%d'%t[kd][a][k].get('n',0))) for k in keys))
sub('2025 PRIMARY bands/dist/pos',R['y2025'])
print('\n### V-254a favorites 2025 (primary)')
for mk in MKS:
    for side,v in R['fav'][mk].items():
        t=v['tab']; print(mk,side,'games',v['games'],'nC',v['nC'])
        for a in ['PLAIN','FLAT2','MIX','MIXD']:
            g=t['gap'][a]; print('   %-6s n=%d gap %s [%s,%s]'%(a,g['n'],f(g.get('gap',float('nan'))),f(g.get('lo',float('nan'))),f(g.get('hi',float('nan')))))
        g=v['mixfav_gap']; print('   MIXFAV n=%d gap %s [%s,%s]'%(g['n'],f(g['gap']),f(g['lo']),f(g['hi'])))
        for k,p in v['paired'].items(): print('   LL %s x1e-4: %s [%s,%s]'%(k,f(p['pt'],1e4,1),f(p['lo'],1e4,1),f(p['hi'],1e4,1)))
print('\n### 2026 descriptive')
for vn in ('primary','S-DNP'):
    for mk in MKS:
        v=R['y2026'][vn][mk]; t=v['tab']; print('\n',vn,mk,'anchors',v['anchors'],'games',v['games'],'rung rows',v['rung_rows'],'nC',t['nC'])
        for a in ['PLAIN','FLAT2','MIX','MIXD','PLAIN_D']:
            g=t['gap'][a]; print('   %-8s n=%d g=%s gap %s [%s,%s]  LL(C) %.4f'%(a,g['n'],g.get('games'),f(g.get('gap',float('nan'))),f(g.get('lo',float('nan'))),f(g.get('hi',float('nan'))),t['loss_C'][a]['ll']))
        for k in ('C|MIX-FLAT2','C|MIXD-FLAT2','C|MIX-PLAIN'):
            p=t['paired'][k]['ll']; print('   LL',k,f(p['pt'],1e4,1),'[%s,%s]'%(f(p['lo'],1e4,1),f(p['hi'],1e4,1)))
        for side,c in v['fav'].items(): print('   ',side,{a:(c[a]['n'],f(c[a].get('gap',float('nan')))) for a in ['PLAIN','FLAT2','MIX','MIXD']})
        for a,s in v['rungs'].items(): print('   rung %-9s n=%d games=%d hit=%.3f ask=%.3f R=%s%% [%s,%s]'%(a,s['n'],s['games'],s['hit'],s['ask'],f(s['pt']),f(s['lo']),f(s['hi'])))
