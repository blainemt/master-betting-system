import pandas as pd, numpy as np
from scipy import stats
def load():
    S=pd.read_parquet('research/creative/work/sides.parquet')
    S['win']=S.win.astype(bool)
    S['km']=np.where(S.mtype.str.startswith('prop'), S.k_main-0.5, S.k_main)
    # leans: positive = lean OVER (high outcome)
    S['lean_model']=(S.model_mean-S.km)
    S['lean_base']=(S.b_l10-S.km)
    S['lean_book']=(S.book_line-S.km)   # books' main line above Kalshi main => books lean over
    S['lean_model_vs_book']=(S.model_mean-S.book_line)
    # scale by baseline sd for comparability
    sd=S.b_sd.replace(0,np.nan)
    S['lean_model_z']=S.lean_model/sd
    S['lean_base_z']=S.lean_base/sd
    S['aligned']=np.where(S.dir=='over', 1, -1)
    return S
def cluster_stats(d, cluster='event_id'):
    """hit, mean price, gap, cluster-robust SE of gap, CI, one-sided p for gap>0 and gap<0."""
    n=len(d)
    if n==0: return dict(n=0)
    hit=d.win.mean(); pr=d.price.mean(); gap=hit-pr
    r=(d.win.astype(float)-d.price)
    g=r.groupby(d[cluster]).sum(); G=len(g)
    if G>1:
        se=np.sqrt(((g-g.mean()*0)**2).sum()*G/(G-1))/n
    else: se=np.nan
    z=gap/se if se and se>0 else np.nan
    p_two=2*(1-stats.norm.cdf(abs(z))) if pd.notna(z) else np.nan
    return dict(n=n, clusters=G, hit=hit, price=pr, gap=gap, se=se, lo=gap-1.96*se, hi=gap+1.96*se, p=p_two,
                hit_lo=hit-1.96*np.sqrt(max(hit*(1-hit),1e-9)/n), hit_hi=hit+1.96*np.sqrt(max(hit*(1-hit),1e-9)/n))
def diff_cluster(a,b,cluster='event_id'):
    """difference in gap (hit-price) between sets a and b, cluster robust (clusters may overlap; use union influence)."""
    ra=(a.win.astype(float)-a.price); rb=(b.win.astype(float)-b.price)
    da=ra.mean()-rb.mean()
    ia=(ra-ra.mean()).groupby(a[cluster]).sum()/len(a)
    ib=(rb-rb.mean()).groupby(b[cluster]).sum()/len(b)
    infl=ia.sub(-ib, fill_value=0)  # ia - ib
    G=len(infl)
    se=np.sqrt((infl**2).sum()*G/(G-1)) if G>1 else np.nan
    z=da/se if se and se>0 else np.nan
    p=2*(1-stats.norm.cdf(abs(z))) if pd.notna(z) else np.nan
    return dict(diff=da, se=se, lo=da-1.96*se, hi=da+1.96*se, p=p, clusters=G)
def fmt(s):
    if s.get('n',0)==0: return 'n=0'
    return f"n={s['n']} hit={s['hit']:.3f} price={s['price']:.3f} gap={s['gap']:+.3f} [{s['lo']:+.3f},{s['hi']:+.3f}] p={s['p']:.3f}"
