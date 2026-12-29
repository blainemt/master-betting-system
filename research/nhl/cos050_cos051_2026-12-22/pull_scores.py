import json,urllib.request,datetime as dt,time,os
os.makedirs('sched',exist_ok=True)
d=dt.date(2026,9,25); end=dt.date(2026,12,23)
while d<=end:
    f=f'sched/{d}.json'
    if not os.path.exists(f):
        try:
            b=urllib.request.urlopen(urllib.request.Request(f'https://api-web.nhle.com/v1/schedule/{d}',headers={'User-Agent':'research'}),timeout=30).read()
            open(f,'wb').write(b)
        except Exception as e: print(d,e)
        time.sleep(0.25)
    d+=dt.timedelta(days=1)
print('done')
