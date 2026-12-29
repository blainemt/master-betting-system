# scout-2026-12-16-373: NFL heavy-favorite ML calibration in the >=0.80 band, and margin sd by spread (read-only, data/raw/nfl_games.csv)
import csv, math
R=[]
for x in csv.DictReader(open('data/raw/nfl_games.csv')):
    if x['game_type']!='REG': continue
    try: hm=float(x['home_moneyline']); am=float(x['away_moneyline']); s=float(x['spread_line']); res=float(x['result'])
    except: continue
    p=lambda o: 100/(o+100) if o>0 else -o/(-o+100)
    ph,pa=p(hm),p(am); ph,pa=ph/(ph+pa),pa/(ph+pa)
    fav_p=max(ph,pa); fav_home=ph>=pa
    fm=res if fav_home else -res   # favorite margin
    R.append((int(x['season']),fav_p,abs(s),fm))
def band(rows,lo,hi):
    b=[r for r in rows if lo<=r[1]<hi and r[3]!=0]
    if not b: return None
    n=len(b); w=sum(r[3]>0 for r in b)/n; m=sum(r[1] for r in b)/n
    return n,round(m,3),round(w,3),round(w-m,3),round(math.sqrt(w*(1-w)/n),3)
for lab,(a,z) in {'2006-15':(2006,2015),'2016-20':(2016,2020),'2021-25':(2021,2025),'2026':(2026,2026)}.items():
    rows=[r for r in R if a<=r[0]<=z]
    for lo,hi in ((0.70,0.80),(0.80,0.85),(0.85,0.90),(0.90,1.0)):
        print(lab,f'nv fav p {lo}-{hi}','n,mean_p,win,win-p,se =',band(rows,lo,hi))
# pooled 2006-2025 >=0.80
rows=[r for r in R if r[0]<=2025]; print('2006-25 >=0.80', band(rows,0.80,1.0)); print('2021-25 >=0.80', band([r for r in R if 2021<=r[0]<=2025],0.80,1.0))
# margin sd around spread by |spread| bucket, 2016-25
for lo,hi in ((0,3.5),(3.5,7.5),(7.5,10.5),(10.5,20)):
    d=[r[3]-r[2] for r in R if 2016<=r[0]<=2025 and lo<=r[2]<hi]
    n=len(d); m=sum(d)/n; sd=math.sqrt(sum((v-m)**2 for v in d)/(n-1))
    print(f'|spread| {lo}-{hi} 2016-25 n {n} mean fav cover margin {m:.2f} sd {sd:.2f}')
