# scout-2026-12-16-371: NFL team-specific home-field ATS residual persistence (read-only, data/raw/nfl_games.csv)
import csv, collections, numpy as np
R=[x for x in csv.DictReader(open('data/raw/nfl_games.csv')) if x['game_type']=='REG' and x['spread_line'] and x['result']!='' and x['location']=='Home']
norm={'OAK':'LV','SD':'LAC','STL':'LA'}; tm=lambda t: norm.get(t,t)
cm=lambda x: float(x['result'])-float(x['spread_line'])  # home cover margin
def hfa(lo,hi):
    # team home cover margin minus same team's road cover margin (as away: -(cm))
    H=collections.defaultdict(list);A=collections.defaultdict(list)
    for x in R:
        if lo<=int(x['season'])<=hi:
            H[tm(x['home_team'])].append(cm(x)); A[tm(x['away_team'])].append(-cm(x))
    return {k:(np.mean(H[k])-np.mean(A[k]))/2 for k in H if k in A}, {k:np.mean(H[k]) for k in H}
for (a,b),(c,e) in [((2006,2010),(2011,2015)),((2011,2015),(2016,2020)),((2016,2020),(2021,2025)),((2021,2025),(2026,2026))]:
    (D1,H1),(D2,H2)=hfa(a,b),hfa(c,e)
    ks=sorted(set(D1)&set(D2))
    x=np.array([D1[k] for k in ks]);y=np.array([D2[k] for k in ks])
    hx=np.array([H1[k] for k in ks]);hy=np.array([H2[k] for k in ks])
    print(f'{a}-{b}->{c}-{e} teams {len(ks)} | home-minus-road ATS corr {np.corrcoef(x,y)[0,1]:.3f} slope {np.polyfit(x,y,1)[0]:.3f} | home-only ATS corr {np.corrcoef(hx,hy)[0,1]:.3f} slope {np.polyfit(hx,hy,1)[0]:.3f}')
