# EXPLORATORY: paper ticket price distribution under each pricing variant
import numpy as np, pandas as pd
src=open('run_r035.py').read()
ns={'__file__':'run_r035.py'}; exec(src.split('# ---------- re-price')[0].replace("print(txt)",""),ns)
t=pd.read_csv('../round_031/tickets.csv')
exec(src.split('# ---------- re-price')[1].split("L.append('## Re-pricing")[0],ns)
out=[]
for arm in ['G2@250','G2@500','G2@1000','G3@1000']:
    s=t[t.arm==arm]; q=np.exp(-s.lask.values)
    out.append(f'{arm} (n {len(s)}): ask-product q p10 {np.percentile(q,10):.5f} med {np.median(q):.5f} share q<0.001 {float((q<0.001).mean()):.2f}')
    for kd in ['R032','R034','MECH','CENS']:
        pay,p,M=ns['price'](s,kd); out.append(f'   {kd}: price min {p.min():.5f} p10 {np.percentile(p,10):.5f} med {np.median(p):.5f}; share payout==1000 {float((pay>=999.99).mean()):.3f}; med maker M {np.median(M):.2f}')
print('\n'.join(out))
