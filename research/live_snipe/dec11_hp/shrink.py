"""Dec 3 per-family shrink (research/model_continuous/reliability_075_095_2026-12-02/shrink_factors.csv): p_adj=(hit/mean_p)*model_p.
Bin-specific multiplier where the family has that bin; else family >=0.80 row; else league/side summary (nba no >=0.80; nba yes 0.90-0.95; all yes 0.85-0.90)."""
import pandas as pd
D=pd.read_csv('/workspace/master-betting/research/model_continuous/reliability_075_095_2026-12-02/shrink_factors.csv')
def _bin(p):
    for lo,hi,b in ((0.75,0.80,'0.75-0.80'),(0.80,0.85,'0.80-0.85'),(0.85,0.90,'0.85-0.90'),(0.90,0.95,'0.90-0.95')):
        if lo<=p<hi: return b
    return None
def adj(lg,fam,side,p):
    b=_bin(p); d=D[D.kind.isin(['served','served_summary'])]
    for cond,lab in (((d.league==lg)&(d.family==fam)&(d.side==side)&(d.bin==b),'family_bin'),((d.league==lg)&(d.family==fam)&(d.side==side)&(d.bin=='>=0.80'),'family_ge080'),
                     ((d.league==lg)&(d.family=='*')&(d.side==side)&(d.bin==b),'league_bin'),((d.league==lg)&(d.family=='*')&(d.side==side)&(d.bin=='>=0.80'),'league_ge080'),
                     ((d.league=='all')&(d.family=='*')&(d.side==side)&(d.bin==b),'all_bin'),((d.league=='all')&(d.family=='*')&(d.side==side)&(d.bin=='>=0.80'),'all_ge080')):
        r=d[cond]
        if len(r): m=float(r.iloc[0]['hit']/r.iloc[0]['mean_model_p']); return min(1.0,m)*p,min(1.0,m),f'{lab}:{lg}|{fam}|{side}|{b}'
    # nothing for this side/bin (e.g. nba yes 0.80-0.85): use the most conservative served yes summary (nba yes 0.90-0.95 = 0.881)
    m=0.9632 if side=='yes' else 0.9583  # all-sports yes 0.85-0.90 / no >=0.80 served summaries
    return m*p,m,f'fallback:{lg}|{fam}|{side}|{b}'
