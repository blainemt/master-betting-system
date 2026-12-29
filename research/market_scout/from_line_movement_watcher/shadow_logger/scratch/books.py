import json,urllib.request,time
def g(u,h=None):
    t=time.time()
    try:
        r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Accept':'application/json',**(h or {})})
        b=urllib.request.urlopen(r,timeout=30).read()
        return 200,len(b),round(time.time()-t,2),b
    except Exception as e: return str(e)[:80],0,round(time.time()-t,2),b''
P='https://guest.api.arcadia.pinnacle.com/0.1'
for nm,u in [('pin_nba_m',P+'/leagues/487/matchups'),('pin_nba_mk',P+'/leagues/487/markets/straight'),('pin_nhl_m',P+'/leagues/1456/matchups'),('pin_nhl_mk',P+'/leagues/1456/markets/straight'),
  ('dk_nba','https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/42648'),
  ('dk_nhl','https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/42133'),
  ('fd_nba','https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page?page=CUSTOM&customPageId=nba&pbHorizontal=false&timezone=America/New_York&_ak=FhMFpcPWXMeyZxOx'),
  ('bov_nba','https://www.bovada.lv/services/sports/event/coupon/events/A/description/basketball/nba?marketFilterId=all'),
  ('espn_odds','https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261208')]:
    s,n,t,b=g(u); print(nm,s,n,t,flush=True)
    open('scratch/'+nm+'.json','wb').write(b)
    time.sleep(1)
