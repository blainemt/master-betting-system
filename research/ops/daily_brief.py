#!/usr/bin/env python3
"""Deterministic daily briefing, dashboard/web-app refresh and agent round-table agenda.
Writes local files only; does not send messages, publish notes, or place bets."""
from __future__ import annotations
import argparse, datetime as dt, fcntl, json, os, re, subprocess, sys
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[2]
PT=ZoneInfo("America/Los_Angeles")
PRIVATE=re.compile(
 r"\bdisk\b|storage space|free space|no space|out of space|\bGB free\b|\bRAM\b|memory usage|\bOOM\b|"
 r"password|secret|api[_ -]?key|private[_ -]?key|credential|bearer\s|-----BEGIN",re.I)

def clean(s,limit=420):
 s=re.sub(r"\s+"," ",str(s)).strip()
 if not s or PRIVATE.search(s): return ""
 if re.search(r"\b\d+(?:\.\d+)?\s*(?:u|units)\b",s,re.I): return ""
 return s if len(s)<=limit else s[:limit-1].rstrip()+"…"

def write(p,text):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 tmp=p.with_name(p.name+".tmp")
 tmp.write_text(text);os.replace(tmp,p)

def read_json(p,default=None):
 try:return json.loads(Path(p).read_text())
 except (OSError,ValueError):return default

def stamp(p):
 return dt.datetime.fromtimestamp(p.stat().st_mtime,PT)

def findings(p):
 try:
  with p.open(errors="replace") as f:lines=f.read(180000).splitlines()
 except OSError:return "",[]
 title=next((clean(x.lstrip("# "),160) for x in lines if x.startswith("# ")),p.stem) or p.stem
 out=[];active=False
 fence=chr(96)*3
 for x in lines:
  if x.startswith("#"):
   active=bool(re.search(r"bottom line|summary|conclusion|key finding|key result|takeaway|decision|lesson",x,re.I))
   continue
  if active:
   t=x.strip()
   if not t or t.startswith(("|","---",fence)):continue
   t=clean(re.sub(r"^[-*]\s+","",t),260)
   if t:out.append(t)
   if len(out)>=3:break
 if not out:
  for x in lines[:30]:
   t=x.strip()
   if t and not t.startswith(("#","|","---")) and re.search(r"\b(found|learned|improved|promot\w*|hit rate|accuracy)\b",t,re.I):
    c=clean(re.sub(r"^[-*]\s+","",t),260)
    if c:out.append(c)
   if len(out)>=2:break
 if not out:
  title_seen=False
  for x in lines:
   if x.startswith("#"):
    title_seen=True
    continue
   t=x.strip()
   if title_seen and len(t)>40 and not t.startswith(("|","---",fence)):
    c=clean(re.sub(r"^[-*]\s+","",t),260)
    if c:
     out.append(c);break
 return title,out

def reports(root,start,end):
 files=set()
 for folder in ("research/ops/llm_routine_dispatcher/reports","research/claude_architect/reports",
                "research/blindspots","research/loss_autopsy","research/execution_audit"):
  d=root/folder
  if d.is_dir():
   for p in d.glob("*.md"):
    try:
     if start<=stamp(p)<end:files.add(p)
    except OSError:pass
 return sorted(files,key=lambda p:p.stat().st_mtime,reverse=True)

def active_rules(root):
 try:lines=(root/"BLAINE_STANDING_ORDERS.md").read_text().splitlines()
 except OSError:return ""
 out=[];on=False
 for x in lines:
  if "CURRENT ACTIVE RULES — READ FIRST" in x:on=True
  elif on and ("END CURRENT ACTIVE RULES" in x or x.startswith("# ")):break
  if on:out.append(x)
 # Internal coordination copy: preserve current rules verbatim.
 return "\n".join(x for x in out if not re.search(r"password|api[_ -]?key|private[_ -]?key|-----BEGIN",x,re.I)).strip()

def tickets(root,day):
 n=0;cost=0.0
 for p in sorted((root/"data/real_bets").glob(day+"_*.json")):
  d=read_json(p,{})
  if isinstance(d,dict) and d.get("placed") is True and d.get("live") is not False:
   n+=1
   v=d.get("all_in") or d.get("stake") or 0
   if isinstance(v,(int,float)):cost+=float(v)
 return n,cost

def current_stake(root):
 try:
  r=subprocess.run([sys.executable,str(root/"research/bankroll/stake_schedule.py")],
                   cwd=root,capture_output=True,text=True,timeout=30)
  if r.returncode==0:
   v=float(json.loads(r.stdout.strip().splitlines()[-1])["stake_per_ticket"])
   if v>0:return v
 except Exception:pass
 return 2.50

def generate(root,now=None,out=None,refresh=False):
 root=Path(root)
 now=now or dt.datetime.now(PT)
 day=now.date();prev=day-dt.timedelta(days=1)
 start=dt.datetime.combine(prev,dt.time(),PT)
 mid=dt.datetime.combine(day,dt.time(),PT)
 out=Path(out or root/"research/ops/daily_output")
 reps=reports(root,start,now+dt.timedelta(seconds=1) if refresh else mid)
 chosen=reps[:8]
 if not chosen and not refresh:
  chosen=reports(root,now-dt.timedelta(hours=36),now)[:5]
 learned=[]
 for p in chosen:
  title,items=findings(p)
  learned.append("- **%s** (%s): %s" % (title,p.relative_to(root)," ".join(items) if items else "See report for results."))
 n,cost=tickets(root,prev.isoformat())
 tn,tc=tickets(root,day.isoformat())
 stake=current_stake(root)
 plan=root/"research/slate_planner"/(day.isoformat()+".md")
 heading=("# Betting status update — %s" if refresh else "# Morning learning and work brief — %s")%day.isoformat()
 lines=[heading,"","Generated %s."%now.strftime("%Y-%m-%d %H:%M PT"),"",
        "## Recent research findings" if refresh else "## What we learned (%s)"%prev.isoformat(),""]
 lines+=learned or ["- No research report was recorded for this period."]
 lines+=["","## Results and tickets","",
  "- %s: %d placed Kalshi tickets recorded, $%.2f."%(prev,n,cost),
  "- %s so far: %d placed Kalshi tickets recorded, $%.2f."%(day,tn,tc)]
 diff=read_json(root/"research/live_snipe/side_first_diffs"/(day.isoformat()+".json"),{})
 if diff:
  s=diff.get("pool_stats") or {}
  lines.append("- Side-first check: %s aligned legs, %s legs removed for going against the model's main-line lean."%
               (s.get("aligned",0),s.get("rejected",0)))
 # GB-221 item 8: daily shadow scoreboard (placed vs unplaced pool legs, by sport and market).
 sb=root/"research/accel/scoreboard"/((prev).isoformat()+".md")
 if not sb.exists():sb=root/"research/accel/scoreboard/latest.md"
 if sb.exists():
  try:
   body=[x for x in sb.read_text().splitlines() if not x.startswith("# ")]
   lines+=["","## Shadow scoreboard (%s)"%sb.stem,""]+body+["","Full scoreboard: %s."%sb.relative_to(root)]
  except OSError:pass
 lines+=["","## Today's work","",
  "- Place both automatic Kalshi ladders before other work at 9:30 AM PT and 3:25 PM PT: 50x, 100x, 250x, 500x and 1000x, at $%.2f per ticket."%stake,
  "- Every leg goes through the model; daily ladder legs need at least 85% model probability and ask, and must follow the model's side.",
  "- Continue separate sport-by-sport research toward 75%+ main-line accuracy, including granular matchup factors and right-tail alt lines across all six core sports.",
  "- Daily agent round table at 10:30 AM PT reviews cross-team findings and proposes the next experiments."]
 if plan.exists():lines.append("- Today's slate plan: %s."%plan.relative_to(root))
 rt=sorted((root/"research/ops/llm_routine_dispatcher/reports").glob("*daily_round_table*"),key=lambda p:p.stat().st_mtime)
 if rt:lines.append("- Latest round-table report: %s."%rt[-1].relative_to(root))
 text="\n".join(lines)+"\n"
 if not refresh:
  write(out/"briefs"/(day.isoformat()+".md"),text)
  write(out/"briefs/latest.md",text)
 tracker=read_json(root/"research/live_tracker/latest.json",{}) or {}
 dash={"generated_at_pt":now.isoformat(timespec="seconds"),"date":day.isoformat(),
       "stake_per_ticket_usd":stake,
       "today_tickets":{"count":tn,"cost_usd":round(tc,2)},
       "yesterday_tickets":{"date":prev.isoformat(),"count":n,"cost_usd":round(cost,2)},
       "tracker":{"date":tracker.get("date"),"generated_at":tracker.get("generated_at"),
                  "rows":len(tracker.get("rows") or [])},
       "recent_research":[{"title":findings(p)[0],"path":str(p.relative_to(root))} for p in chosen],
       "brief":"research/ops/daily_output/briefs/latest.md"}
 write(out/"dashboard/latest.json",json.dumps(dash,indent=2)+"\n")
 write(out/"jetpost/daily_update.md",text+"\nPrepared for: Daily Picks, Results & CLV Log (https://www.jetpost.com/notes/owhabzz5e9).\n")
 write(out/"jetpost/current_rules.md",active_rules(root)+"\n")
 return text

def funnel(cmd,timeout=60):
 try:
  # Web-app helpers can print private phone URLs.
  r=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=timeout)
  return r.returncode
 except Exception:return 1

def refresh_apps():
 result={}
 web=ROOT/"research/live_tracker/webapp/ensure_up.sh"
 if web.exists():
  funnel(["bash",str(web)])
  # ensure_up.sh exits 1 when no public tunnel exists; check the local server itself.
  try:
   import urllib.request
   secret=(web.parent/".secret").read_text().strip()
   with urllib.request.urlopen("http://127.0.0.1:8815/t/"+secret+"/status",timeout=10) as r:
    result["webapp"]=0 if r.status==200 else 1
  except Exception:
   result["webapp"]=1
 tracker=Path("/workspace/betting-streamlit/ensure_tracker.sh")
 if tracker.exists():result["published_tracker"]=funnel(["bash",str(tracker)])
 t=read_json(ROOT/"research/live_tracker/latest.json",{}) or {}
 now=dt.datetime.now(PT)
 stale=t.get("date")!=now.date().isoformat()
 try:stale=stale or (now-dt.datetime.fromisoformat(t["generated_at"])).total_seconds()>30*60
 except Exception:stale=True
 if stale:
  result["tracker_compute"]=funnel([sys.executable,str(ROOT/"research/live_tracker/compute.py")],timeout=120)
 return result

def round_table(dry=False,now=None):
 now=now or dt.datetime.now(PT)
 sys.path.insert(0,str(ROOT/"research/ops/llm_routine_dispatcher"))
 import llm_routine_dispatcher as d
 day=now.date().isoformat()
 agenda=ROOT/"research/ops/daily_output/round_table"/(day+".md")
 reps=reports(ROOT,now-dt.timedelta(hours=48),now)[:20]
 lines=["# Daily agent round table — "+day,"",
        "Share each research lane's newest findings, challenge them, and choose the next experiments.",""]
 lines+=["- %s: %s"%(findings(p)[0],p.relative_to(ROOT)) for p in reps]
 name="00_LLMR-daily_round_table-%s-1030.md"%now.strftime("%Y%m%d")
 if (d.BASE/"reports"/name).exists() or (d.FB_QUEUE/name).exists() or list(d.FB_LAUNCHED.glob("*"+name)):
  return name,"exists"
 routine=dict(key="daily_round_table",name="Daily agent round table",lane="freebuff",times=["10:30"],priority=2,
  inputs=[str(agenda.relative_to(ROOT)),"BLAINE_STANDING_ORDERS.md","research/freebuff_runs/MASTER_FINDINGS.md",
          "research/dreamer/hypothesis_families_summary.md","research/ops/daily_output/briefs/latest.md"],
  brief=("Act as the coordinator of today's daily agent board meeting of ideas to try. Read the agenda and the latest "
         "reports from each lane. Present proposed ideas from the perspectives of NBA, NFL, NHL, NCAAB, NCAAF and MLB, "
         "keeping every sport's data and models separate. Include an optimistic case and a skeptical critique for each. "
         "Consider granular matchup factors (height, physicality, recent form, motivation, officials), side-first selection, "
         "and right-tail/alt-line breakouts. Choose the five best experiments to try, assigning an existing research role "
         "to each and giving a leak-free test and success criterion. Write research recommendations only; do not message anyone."))
 if not dry:write(agenda,"\n".join(lines)+"\n")
 return d.enqueue_freebuff(routine,"1030",day,dry)

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("mode",choices=("morning","refresh","round-table"))
 ap.add_argument("--no-app",action="store_true")
 ap.add_argument("--dry-run",action="store_true")
 ap.add_argument("--out-dir")
 a=ap.parse_args()
 out=Path(a.out_dir or ROOT/"research/ops/daily_output")
 out.mkdir(parents=True,exist_ok=True)
 with open(out/(".%s.lock"%a.mode),"w") as lk:
  try:fcntl.flock(lk,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:return 0
  if a.mode=="round-table":
   res=round_table(a.dry_run)
   print(json.dumps({"round_table":res}))
   return 0 if res[1] in ("queued","exists","dry_run") else 3
  apps={} if a.no_app else refresh_apps()
  generate(ROOT,out=out,refresh=a.mode=="refresh")
  write(out/("status_"+a.mode+".json"),json.dumps({"at":dt.datetime.now(PT).isoformat(),"apps":apps},indent=2))
  print(json.dumps({"mode":a.mode,"ok":all(v==0 for v in apps.values()),"apps":apps}))
  return 0 if all(v==0 for v in apps.values()) else 1

if __name__=="__main__":
 raise SystemExit(main())
