exec(open('band_peek3.py').read().split("for b,x in D.groupby('band'")[0])
def show(tag,X):
    print('==',tag,len(X))
    for b,x in X.groupby('band',observed=True):
        if b.left in (0.35,0.5,0.65,0.87,0.93):
            c=cell(x); print(b,c['n'],c['games'],'ask',c['ask'],'h',c['h'],c['h_ci'],'legs100',c['legs_for_100x'],'ev100',c['ev100'],c['ev100_ci'])
show('tight spread<=0.02',D[D.sp<=0.02])
show('Nov6-16',D[D.day<='2026-11-16']); show('Nov17-27',D[D.day>='2026-11-17'])
