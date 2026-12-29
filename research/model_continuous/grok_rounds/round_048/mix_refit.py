#!/usr/bin/env python3
"""Round 048 T4: legs-per-game slope by fill content, maxgame>=10. Paper only."""
import pandas as pd, numpy as np, math
G='/workspace/master-betting/research/model_continuous/grok_rounds/'
d=pd.read_csv(G+'round_033/fills_sides.csv'); d['nlq']=-np.log(d['prod']); d['K']=np.maximum(0,d.nlq-math.log(1000)); d['lM']=np.log(d.M)
s=d[d.maxgame>=10]; L=[]
for lab,x in [('all',s),('NHL-only (nNHL==n)',s[s.nNHL==s.n]),('some NHL legs',s[s.nNHL>0]),('no NHL legs',s[s.nNHL==0])]:
    if len(x)<6: L.append(f'{lab}: {len(x)} fills (too few to fit)'); continue
    X=np.column_stack([np.ones(len(x))]+[x[c].values for c in ['n','maxgame','nlq','K']]); b=np.linalg.lstsq(X,x.lM.values,rcond=None)[0]
    e=x.lM.values-X@b; se=np.sqrt((e**2).sum()/(len(x)-5))*np.sqrt(np.diag(np.linalg.pinv(X.T@X)))
    L.append(f'{lab}: {len(x)} fills; legs {b[1]:+.4f} (se {se[1]:.4f}); max legs/game {b[2]:+.4f} (se {se[2]:.4f}); -ln q {b[3]:+.4f}; kink {b[4]:+.4f}; maxgame range {x.maxgame.min()}-{x.maxgame.max()}; NHL legs share {x.nNHL.sum()/x.n.sum():.0%}')
txt='\n'.join(L); print(txt); open(G+'round_048/mix_refit.txt','w').write(txt+'\n')
