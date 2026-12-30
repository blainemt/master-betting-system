#!/usr/bin/env python3
"""Keep local betting-bot profiles consistent with Blaine's standing rules. Idempotent."""
import argparse, json, os, re, tempfile
from pathlib import Path

BEGIN = "[Standing bot rules]"
END = "[/Standing bot rules]"
RULES = (
 BEGIN + " Read /workspace/master-betting/BLAINE_STANDING_ORDERS.md CURRENT ACTIVE RULES first."
 " Never ask Blaine questions or offer choice menus; decide and execute. Keep working continuously."
 " When bets are due, put the bets in first."
 " Never raise disk, storage, or plumbing issues with Blaine; fix them silently and log internally."
 " Express stakes, profit, loss, and limits in plain dollars, never betting units."
 " College basketball (NCAAB) is allowed on Kalshi."
 " Do not use or recommend Codex; use Freebuff, OpenCode, or other prepaid research lanes."
 " Be critical and solve problems end to end. Carry confidence and drive: WE hit 75%+ main lines, then near-perfect alt lines."
 " Side-first: never take an alt leg against the model's main-line lean."
 " Never drop to a tighter NO ceiling rung on a capped player; switch players instead."
 " " + END
)
DABBLE = "[Dabble rule] Every Dabble slip has exactly 16 legs. Provide about 20 ranked picks (16 slip legs plus 4 backups) because some picks go off the board. [/Dabble rule]"

REPLACEMENTS = [
 ("Heavy compute goes through Codex via Codex Manager.", "Heavy compute goes through Freebuff, OpenCode, or other prepaid workers via Codex Manager."),
 ("Heavy compute goes through Codex.", "Heavy compute goes through Freebuff, OpenCode, or other prepaid workers."),
 ("heavy compute through Codex via Codex Manager.", "heavy compute through Freebuff, OpenCode, or other prepaid workers via Codex Manager."),
 ("Use Codex for heavy data work.", "Use Freebuff, OpenCode, or other prepaid workers for heavy data work."),
 ("Use Codex for heavy work, not your own usage.", "Use Freebuff, OpenCode, or other prepaid workers for heavy work, not your own usage."),
 ("Use Codex for heavy work.", "Use Freebuff, OpenCode, or other prepaid workers for heavy work."),
 ("excluding NCAAB on Kalshi", "including NCAAB on Kalshi"),
]

def skip(d):
 n = str(d.get("name") or "")
 return n.startswith("Daymaker") or "retired" in n.lower()

def updated(d, roster=None):
 if skip(d):
  return d
 out = dict(d)
 t = str(out.get("description") or "")
 for a,b in REPLACEMENTS:
  t = t.replace(a,b)
 if n_is_dabble(out) and "[Dabble rule]" not in t:
  t = t.rstrip() + "\n" + DABBLE
 personality = (roster or {}).get(str(out.get("name") or ""))
 if personality and "personality:" not in t.lower():
  t = "Personality: " + personality.rstrip() + " " + t
 rules = RULES
 if str(out.get("name") or "") in ("Optimist", "Pessimist"):
  rules = rules.replace(" Carry confidence and drive: WE hit 75%+ main lines, then near-perfect alt lines.", "")
 if BEGIN in t and END in t:
  t = t[:t.index(BEGIN)] + rules + t[t.index(END)+len(END):]
 else:
  t = t.rstrip() + ("\n" if t.strip() else "") + rules
 out["description"] = t
 return out

def n_is_dabble(d):
 return str(d.get("name") or "") in ("Dabble Picks", "Dabble Board Checker")

def write_atomic(path, data):
 p=Path(path)
 fd,tmp=tempfile.mkstemp(prefix=".profile-",dir=str(p.parent))
 try:
  with os.fdopen(fd,"w") as f:
   json.dump(data,f,indent=2,ensure_ascii=False)
   f.write("\n")
  os.chmod(tmp,p.stat().st_mode & 0o777)
  os.replace(tmp,p)
 finally:
  if os.path.exists(tmp):
   os.unlink(tmp)

def sync(root, apply=False, backup=None):
 changed=[]; checked=0
 for p in sorted(Path(root).glob("*/profile.json")):
  before=p.read_text()
  d=json.loads(before)
  if skip(d): continue
  checked+=1
  new=updated(d)
  if new!=d:
   changed.append(str(d.get("name")))
   if apply:
    if backup:
     b=Path(backup)/p.parent.name
     b.mkdir(parents=True,exist_ok=True)
     if not (b/"profile.json").exists():
      (b/"profile.json").write_text(before)
    if p.read_text()!=before:
     raise RuntimeError("profile changed concurrently: "+str(p))
    write_atomic(p,new)
 return checked,changed

def main():
 ap=argparse.ArgumentParser()
 ap.add_argument("--root",default="/home/box/agent-data/agents")
 ap.add_argument("--apply",action="store_true")
 ap.add_argument("--backup")
 a=ap.parse_args()
 n,c=sync(a.root,a.apply,a.backup)
 print(json.dumps({"checked":n,"changed":len(c),"applied":a.apply,"names":c}))

if __name__=="__main__":
 main()
