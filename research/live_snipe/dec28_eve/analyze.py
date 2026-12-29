from common import *

ALIAS={"GSW":"GS","NOP":"NO","SAS":"SA","NYK":"NY","SJC":"SJ","LAK":"LA","NJD":"NJ","TBL":"TB","WAS":"WSH","MON":"MTL","CAL":"CGY","NJ":"NJ","UTAH":"UTA","WSH":"WSH","JAC":"JAX"}
def ab(s): return ALIAS.get(s,s)

def match_game(l,games):
 parts=l["game_key"]
 for g in games:
  if g["sport"]!=l["sport"]: continue
  e=g["event"]
  day=g["day"]
  tok=day[2:4]+["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"][int(day[4:6])-1]+day[6:]
  if not parts.startswith(tok): continue
  suffix=parts[len(tok):]
  cs=e["competitions"][0]["competitors"]
  home=next(c for c in cs if c["homeAway"]=="home")["team"]["abbreviation"]
  away=next(c for c in cs if c["homeAway"]=="away")["team"]["abbreviation"]
  def variants(x):
   return {x}|{k for k,v in ALIAS.items() if v==x}|{ALIAS.get(x,x)}
  if any(suffix==a+h for a in variants(away) for h in variants(home)):
   return g
 return None

def box(g):
 out={}
 s=g.get("summary") or {}
 for t in (s.get("boxscore") or {}).get("players",[]):
  team=t["team"]["abbreviation"]
  for st in t.get("statistics",[]):
   labels=st.get("labels") or st.get("names") or []
   for a in st.get("athletes",[]):
    name=norm(a["athlete"]["displayName"])
    p=out.setdefault(name,{"name":a["athlete"]["displayName"],"id":str(a["athlete"].get("id")),"team":team,"stats":{},"groups":{}})
    vals=dict(zip(labels,a.get("stats") or []))
    p["groups"][st.get("name") or "main"]=vals
    p["stats"].update(vals)
    for k in ("didNotPlay","reason","active","starter"):
     if k in a: p[k]=a[k]
 return out

def num(x):
 try: return float(str(x).split("-")[0])
 except: return 0.0

def current(l,p):
 if not p:return None
 se=l["series"]; s=p["stats"]; gr=p["groups"]
 if l["sport"]=="NBA":
  mapping={"KXNBAPTSPROT":["PTS"],"KXNBAREBPROT":["REB"],"KXNBAASTPROT":["AST"],"KXNBA3PTPROT":["3PT"],"KXNBAPRAPROT":["PTS","REB","AST"],"KXNBASTLPROT":["STL"],"KXNBABLKPROT":["BLK"]}
  if se in mapping:return sum(num(s.get(k)) for k in mapping[se])
 if l["sport"]=="NFL":
  mapping={"KXNFLRECPROT":("receiving","REC"),"KXNFLRECYDSPROT":("receiving","YDS"),"KXNFLRSHYDSPROT":("rushing","YDS"),"KXNFLPASSYDSPROT":("passing","YDS"),"KXNFLPASSTDSPROT":("passing","TD")}
  if se in mapping:
   a,b=mapping[se];return num(gr.get(a,{}).get(b))
 return None

def injury_map():
 flags={}
 I=json.load(open(D/"injuries.json"))
 def add(sp,n,st,src):
  if not n:return
  if str(st).lower() in ("active","available","probable"):return
  flags.setdefault((sp,norm(n)),[]).append(f"{src}:{st}")
 for sp,d in I.items():
  for t in d.get("injuries",[]):
   for i in t.get("injuries",[]):
    add(sp,(i.get("athlete") or {}).get("displayName"),i.get("status"),"ESPN")
 for g in json.load(open(D/"games.json")):
  for t in (g.get("summary") or {}).get("injuries",[]):
   for i in t.get("injuries",[]):
    add(g["sport"],(i.get("athlete") or {}).get("displayName"),i.get("status"),"ESPN game")
 if (D/"nba_injury.txt").exists():
  for line in (D/"nba_injury.txt").read_text().splitlines():
   m=re.search(r"\s{2,}([A-Z][A-Za-z'\-\. ]*,\s*[A-Za-z'\-\. ]+?)\s{2,}(Out|Doubtful|Questionable|Available|Probable|GTD|DTD)\s{2,}",line)
   if m:
    last,first=[x.strip() for x in m.group(1).split(",",1)]
    add("NBA",first+" "+last,m.group(2),"NBA")
 return flags

if __name__=="__main__":
 L=json.load(open(D/"raw_candidates.json")); G=json.load(open(D/"games.json")); F=injury_map()
 boxes={g["event"]["id"]:box(g) for g in G if "summary" in g}
 unmatched=set()
 for l in sorted(L,key=lambda x:(x["game_key"],x.get("player") or "",x["series"],x["side_ask"])):
  g=match_game(l,G)
  if not g:
   unmatched.add((l["sport"],l["game_key"]));continue
  if l["kind"]!="prot_prop":continue
  state=g["event"]["status"]["type"]["state"]
  p=boxes.get(g["event"]["id"],{}).get(norm(l["player"]))
  extra=""
  if state=="in":
   extra=f" | {p['team'] if p else '?'} cur={current(l,p)} min={p['stats'].get('MIN') if p else None} PF={p['stats'].get('PF') if p else None} starter={p.get('starter') if p else None} active={p.get('active') if p else None} dnp={p.get('didNotPlay') if p else None}"
  fl=F.get((l["sport"],norm(l["player"])))
  print(l["game_key"][7:],state,l["ticker"].split("-")[0][2:],l["title"],l["side_ask"],l["side_bid"],extra,fl or "")
 print("unmatched",unmatched,"injuries",len(F))
