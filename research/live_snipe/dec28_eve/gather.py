from common import *
from concurrent.futures import ThreadPoolExecutor
import urllib.request, subprocess

def fetch(url, binary=False):
    for i in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"*/*"})
            with urllib.request.urlopen(req,timeout=25) as r:
                b=r.read()
                return b if binary else b.decode("utf-8","replace")
        except Exception as e:
            if i==2: raise
            time.sleep(.5)

def save(name,obj):
    with open(D/name,"w") as f: json.dump(obj,f)

SPORTS={"NBA":"basketball/nba","NHL":"hockey/nhl","NFL":"football/nfl"}

def sports():
    games={}
    injuries={}
    def score(arg):
        sp,day=arg
        return sp,day,json.loads(fetch(f"https://site.api.espn.com/apis/site/v2/sports/{SPORTS[sp]}/scoreboard?dates={day}"))
    def inj(sp):
        return sp,json.loads(fetch(f"https://site.api.espn.com/apis/site/v2/sports/{SPORTS[sp]}/injuries"))
    with ThreadPoolExecutor(12) as ex:
        injf=[ex.submit(inj,sp) for sp in SPORTS]
        for sp,day,d in ex.map(score,[(sp,day) for sp in SPORTS for day in ("20261228","20261229")]):
            for e in d.get("events",[]):
                games[(sp,e["id"])]={"sport":sp,"day":day,"event":e}
        for f in injf:
            sp,d=f.result(); injuries[sp]=d
        live=[g for g in games.values() if g["event"]["status"]["type"]["state"]=="in"]
        def summary(g):
            e=g["event"]
            g["summary"]=json.loads(fetch(f"https://site.api.espn.com/apis/site/v2/sports/{SPORTS[g['sport']]}/summary?event={e['id']}"))
        list(ex.map(summary,live))
    save("games.json",list(games.values()))
    save("injuries.json",injuries)
    return list(games.values())

def kalshi():
    tr=pw.GetOnly(kq.req)
    coll=get("/multivariate_event_collections/"+pw.COLLECTION)
    mc=coll.get("multivariate_contract") or coll
    eligible=set(mc.get("associated_event_tickers") or [])
    events={e for e in eligible if pw.event_date_token(e) in ("26DEC28","26DEC29") and re.match(r"^KX(NBA|NFL|NHL)",e) and pw.market_kind(e.split("-")[0])}
    def one(e):
        try:
            return e,pages("/markets?event_ticker="+e+"&status=open&limit=1000","markets"),None
        except Exception as ex:
            return e,[],str(ex)
    by=collections.defaultdict(list); errors={}
    with ThreadPoolExecutor(20) as ex:
        for e,ms,err in ex.map(one,sorted(events)):
            by[e.split("-")[0]].extend(ms)
            if err: errors[e]=err
    legs,rej=pw.build_candidates(by,datetime.now(timezone.utc),min_price=.85,max_price=.99,max_spread=.08)
    save("raw_candidates.json",legs)
    print("collection", {k:v for k,v in mc.items() if not isinstance(v,(list,dict)) or k not in ("associated_event_tickers","associated_events")})
    print("events",len(events),"markets",sum(map(len,by.values())),"candidates",len(legs),"errors",errors)

def extra():
    try:
        h=fetch("https://www.dailyfaceoff.com/starting-goalies/2026-12-28")
        (D/"df_goalies.html").write_text(h)
        print("goalies fetched",len(h))
    except Exception as e: print("goalies error",e)
    now=datetime.now(ZoneInfo("America/New_York"))
    for back in range(0,180,15):
        from datetime import timedelta
        t=now-timedelta(minutes=back)
        t=t.replace(minute=(t.minute//15)*15,second=0,microsecond=0)
        url="https://ak-static.cms.nba.com/referee/injury/Injury-Report_"+t.strftime("%Y-%m-%d_%I_%M%p")+".pdf"
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req,timeout=8) as r: b=r.read()
            if b[:4]==b"%PDF":
                (D/"nba_injury.pdf").write_bytes(b)
                subprocess.run(["pdftotext","-layout",str(D/"nba_injury.pdf"),str(D/"nba_injury.txt")],check=True)
                print("NBA report",url)
                break
        except Exception:
            continue
    else: print("NBA report not found")

if __name__=="__main__":
  with ThreadPoolExecutor(3) as ex:
    fs=[ex.submit(f) for f in (kalshi,sports,extra)]
    for f in fs:
      try: f.result()
      except Exception as e:
        import traceback; traceback.print_exc()
  print("done",datetime.now(PT).isoformat())
