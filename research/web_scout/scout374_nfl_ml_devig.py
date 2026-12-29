# scout-2026-12-16-374: NFL ML de-vig method (multiplicative vs power vs additive) calibration, esp. favorites >=0.80 (read-only, data/raw/nfl_games.csv)
import csv, math
R=[]
p=lambda o: 100/(o+100) if o>0 else -o/(-o+100)
def power(a,b):
    lo,hi=0.5,3.0
    for _ in range(60):
        k=(lo+hi)/2
        if a**k+b**k>1: lo=k
        else: hi=k
    return a**k
for x in csv.DictReader(open('data/raw/nfl_games.csv')):
    if x['game_type']!='REG': continue
    try: hm=float(x['home_moneyline']); am=float(x['away_moneyline']); res=float(x['result'])
    except: continue
    if res==0: continue
    a,b=p(hm),p(am); fh=a>=b; f,u=(a,b) if fh else (b,a)
    win=1 if ((res>0)==fh) else 0
    R.append((int(x['season']),f/(f+u),power(f,u),f-(f+u-1)/2,win,f+u-1))
names=['mult','power','additive']
for lab,(lo,hi) in {'2006-20':(2006,2020),'2021-26':(2021,2026)}.items():
    rows=[r for r in R if lo<=r[0]<=hi]
    for i,nm in enumerate(names,1):
        br=sum((r[i]-r[4])**2 for r in rows)/len(rows)
        ll=-sum(math.log(r[i] if r[4] else 1-r[i]) for r in rows)/len(rows)
        hv=[r for r in rows if r[i]>=0.80]
        cal=(sum(r[4] for r in hv)/len(hv)-sum(r[i] for r in hv)/len(hv)) if hv else float('nan')
        print(lab,nm,'n',len(rows),'brier',round(br,5),'logloss',round(ll,5),'| p>=0.80 n',len(hv),'win-p',round(cal,4))
print('mean overround',round(sum(r[5] for r in R)/len(R),4))
