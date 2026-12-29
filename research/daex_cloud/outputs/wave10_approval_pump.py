#!/usr/bin/env python3
import subprocess,re,time,json,os
CHATS={"1c13c6ca-d5cb-4495-a631-b620fcd6db32":"26","d9203587-7b91-46c1-9ad0-2341e7cfc969":"27","e31e7c74-d8f4-4058-bef5-9c35c094cf87":"28"}
ROOT="/home/node/Projects/daex-cloud-bundles"
os.chdir("/workspace/daex-cloud-bundles")
def run(args):
 try:return subprocess.run(["/home/box/.daex/bin/daex"]+args,text=True,capture_output=True,timeout=20).stdout
 except subprocess.TimeoutExpired:return ""
def safe(title,desc,n):
 if ".." in desc:return False
 if title in ("Copilot read permission","Copilot write permission"):
  m=re.fullmatch(r"Allow Copilot to (?:read|edit|write|create) (/\S+?)\??",desc)
  if not m:return False
  p=m.group(1)
  if title=="Copilot read permission":return p==ROOT or p.startswith(ROOT+"/")
  return bool(re.fullmatch(re.escape(ROOT)+r"(?:/\.daex/worktrees/[\w-]+)?/outputs/lane"+n+r"/[\w./-]+",p))
 if title!="Copilot shell permission" or not desc.startswith("Allow Copilot to run: "):return False
 cmd=desc[len("Allow Copilot to run: "):].strip()
 if re.fullmatch(r'daex chat note "[A-Za-z0-9 .,;:_/()%-]+"(?: --session [a-f0-9-]+)?',cmd):return True
 L=r"outputs/lane"+n
 pats=[
 r"mkdir -p "+L,
 r"git (?:--no-pager )?status(?: --short| --branch| -sb)*",
 r"ls(?: -[lah]+)?(?: "+L+r")?",
 r"cat "+L+r"/[\w.-]+",
 r"(?:PYTHONDONTWRITEBYTECODE=1 )?python3(?: -B)? "+L+r"/[\w-]+\.py",
 r"(?:PYTHONDONTWRITEBYTECODE=1 )?python3(?: -B)? -m unittest(?: -v)? "+L+r"/[\w.-]+",
 r"(?:PYTHONDONTWRITEBYTECODE=1 )?python3(?: -B)? -m unittest discover -s "+L+r"(?: -p 'test_[*\w.]+')?(?: -v)?",
 r"git add "+L+r"(?:/[\w.-]+)?",
 r'git commit -m "[A-Za-z0-9 .,;:_/()%-]+"(?: -- '+L+r')?',
 ]
 return all(any(re.fullmatch(p,c.strip()) for p in pats) for c in cmd.split("&&"))
deadline=time.time()+90*60
seen=set()
while time.time()<deadline:
 idle=0
 for chat,n in CHATS.items():
  s=run(["chat","status",chat])
  try:d=json.loads(s[s.index("{"):])
  except Exception:continue
  if d.get("phase")=="idle":
   idle+=1;continue
  if d.get("phase")!="blocked":continue
  lines=run(["chat","pending",chat,"--text"]).splitlines()
  for i,l in enumerate(lines):
   m=re.match(r"Item ([\w-]+) \(approval\): (.+)",l.strip())
   if not m:continue
   item,title=m.groups()
   desc=lines[i+1].strip() if i+1<len(lines) else ""
   following=lines[i+2].strip() if i+2<len(lines) else ""
   ok=safe(title,desc,n) and (following.startswith("(An approval") or following.startswith("1)"))
   if ok:
    run(["chat","respond",chat,"--item",item,"--approve"])
    print(time.strftime("%H:%M:%S"),"approved",n,title,desc,flush=True)
   elif item not in seen:
    print(time.strftime("%H:%M:%S"),"left for review",n,title,desc,flush=True)
    seen.add(item)
 if idle==len(CHATS):break
 time.sleep(8)
print("approval helper finished",flush=True)
