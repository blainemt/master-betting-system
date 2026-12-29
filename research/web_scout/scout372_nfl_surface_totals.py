# scout-2026-12-16-372: NFL outdoor turf vs grass totals residual vs close (read-only, data/raw/nfl_games.csv)
import csv,collections
R=[x for x in csv.DictReader(open('data/raw/nfl_games.csv')) if x['game_type']=='REG' and x['total_line'] and x['total'] and x['result']!='' and x['roof']=='outdoors']
def g(x):
    s=x['surface'].strip()
    return 'grass' if s in ('grass','dessograss') else ('turf' if s else 'na')
d=lambda x: float(x['total'])-float(x['total_line'])
def summ(v,lab):
    n=len(v)
    if n<15: print(lab,'n',n); return
    m=sum(v)/n;sd=(sum((a-m)**2 for a in v)/(n-1))**.5
    print(lab,'n',n,'mean',round(m,2),'se',round(sd/n**.5,2),'over',round(sum(a>0 for a in v)/max(1,sum(a!=0 for a in v)),3),'alt-under line+7 hit',round(sum(a<7 for a in v)/n,3),'alt-over line-7 hit',round(sum(a>-7 for a in v)/n,3))
print('2026 surface counts',collections.Counter(g(x) for x in R if x['season']=='2026'))
for lo,hi in ((2006,2015),(2016,2020),(2021,2025),(2026,2026)):
    for s in ('grass','turf'):
        rows=[x for x in R if lo<=int(x['season'])<=hi and g(x)==s]
        summ([d(x) for x in rows],f'{lo}-{hi} {s}')
        summ([d(x) for x in rows if x['home_team'] not in ('CIN','PHI')],f'{lo}-{hi} {s} excl CIN/PHI home')
# per-venue in 2021-25 turf
v=collections.defaultdict(list)
for x in R:
    if 2021<=int(x['season'])<=2025 and g(x)=='turf': v[x['home_team']].append(d(x))
print('2021-25 outdoor turf by home team',sorted(((k,len(a),round(sum(a)/len(a),2)) for k,a in v.items()),key=lambda t:-t[2]))
