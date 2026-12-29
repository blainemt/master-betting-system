"""Live game-state gate: returns set of game keys (as used in pool.json 'game') that have started or tip within MIN minutes, from ESPN scoreboards (state != pre, or start time minus now < MIN)."""
import json,urllib.request,os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from slate_of import espn_dates as _espn_dates
EDATES=_espn_dates()   # Dec 9 2026: ESPN scoreboard date from --date / SLATE_DATE / today PT (was hard-coded 20261208)
from datetime import datetime,timezone,timedelta
FX={'NY':'NYK','UTAH':'UTA','GS':'GSW','SJ':'SJS','NJ':'NJD','SA':'SAS','NO':'NOP','WSH':'WAS'}
def J(u): return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
def blocked(minutes=10):
    now=datetime.now(timezone.utc); bad=set(); info={}
    for sp,lg in (('basketball/nba','nba'),('hockey/nhl','nhl')):
        for e in J(f'https://site.api.espn.com/apis/site/v2/sports/{sp}/scoreboard?dates={EDATES}')['events']:
            c=e['competitions'][0]; t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}; a,h=t['away'],t['home']
            code=(FX.get(a,a)+FX.get(h,h)) if lg=='nba' else a+('UTA' if h=='UTAH' else h)
            tip=datetime.fromisoformat(e['date'].replace('Z','+00:00')); st=e['status']['type']['state']
            ok=(st=='pre' and tip-now>=timedelta(minutes=minutes)); info[(lg,code)]=(st,tip.isoformat(),ok)
            if not ok: bad.add(code)
    try:
        for e in J(f'https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard?dates={EDATES}&groups=50&limit=400')['events']:
            tip=datetime.fromisoformat(e['date'].replace('Z','+00:00')); st=e['status']['type']['state']
            ok=(st=='pre' and tip-now>=timedelta(minutes=minutes)); info[('cbb',str(e['id']))]=(st,tip.isoformat(),ok)
            if not ok: bad.add(str(e['id']))
    except Exception as ex: info['cbb_err']=str(ex)
    return bad,info
if __name__=='__main__':
    bad,info=blocked()
    for k,v in sorted(info.items(),key=lambda x:str(x[1])): 
        if isinstance(v,tuple) and v[2]: print('OK ',k,v[0],v[1][11:16],'UTC')
    print('blocked (started/<10min):',len(bad))
