"""Polite reachability audit of public NBA impact sources. No data from these pages is used in backtests."""
import json, os, re, subprocess, time, urllib.request, urllib.error

OUT = os.path.dirname(os.path.abspath(__file__))
SOURCES = [
 ("DARKO", "https://www.darko.app/"),
 ("DARKO historical as-of page", "https://www.darko.app/?asof=2025-01-01"),
 ("Dunks & Threes EPM", "https://dunksandthrees.com/epm"),
 ("Basketball-Reference advanced 2025-26", "https://www.basketball-reference.com/leagues/NBA_2026_advanced.html"),
 ("ESPN scoreboard", "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261226"),
 ("ESPN summary", "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401584691"),
 ("pbpstats", "https://api.pbpstats.com/get-games/nba?Season=2024-25"),
 ("NBA stats", "https://stats.nba.com/stats/leaguedashptdefend"),
 ("NBA CDN", "https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json"),
]
def check(name, url):
    t=time.time()
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (research audit)","Accept":"*/*"})
    rec={"source":name,"url":url}
    try:
        with urllib.request.urlopen(req,timeout=8) as r:
            body=r.read(250000)
            rec.update(status=r.status,content_type=r.headers.get("Content-Type"),final_url=r.geturl(),bytes_read=len(body))
    except urllib.error.HTTPError as e:
        body=b""
        rec.update(status=e.code,error=str(e))
    except Exception as e:
        body=b""
        rec.update(status=None,error=f"{type(e).__name__}: {e}")
    rec["seconds"]=round(time.time()-t,2)
    if body:
        txt=body.decode("utf-8","replace")
        m=re.search(r"<title[^>]*>(.*?)</title>",txt,re.I|re.S)
        if m: rec["title"]=re.sub(r"\s+"," ",m.group(1)).strip()[:160]
        if "espn.com" in url:
            try:
                d=json.loads(txt)
                if "events" in d: rec["events"]=len(d["events"])
                if "header" in d: rec["has_header"]=True
            except Exception:
                rec["note"]="response truncated at 250000 bytes"
    return rec

if __name__=="__main__":
    from concurrent.futures import ThreadPoolExecutor
    src=list(SOURCES)
    with ThreadPoolExecutor(max_workers=2) as ex:
        rows=list(ex.map(lambda s:check(*s),src))
    for r in rows:
        r["used_in_backtest"]=False
        r["leakage_caveat"]=("Current static web tables cannot be backtested retroactively across 2023-25. "
          "Only genuinely point-in-time snapshots available before the target date, or strictly causal prior-only rebuilds, are leak-free.")
    out={"checked_at":subprocess.check_output(["date","+%Y-%m-%d %H:%M:%S %Z"],text=True).strip(),"sources":rows}
    with open(os.path.join(OUT,"source_audit.json"),"w") as f: json.dump(out,f,indent=2)
    for r in rows: print({k:v for k,v in r.items() if k not in ("leakage_caveat","used_in_backtest")})
