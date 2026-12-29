from analyze import *
import hashlib

SETS=("90A","90B","85")
TIERS=(50,100,250,500,1000)

def key(l): return (l["ticker"],l["side"])

def group(l):
 if l["kind"]=="prot_prop":
  return ("prop",l["sport"],l["game_key"],norm(l.get("player")),l["series"])
 return (l["kind"],l["sport"],l["game_key"],l.get("team"),l["side"])

def player(l):
 return (l["sport"],l["game_key"],norm(l["player"])) if l["kind"]=="prot_prop" else None

def h(s):
 return int(hashlib.md5(s.encode()).hexdigest()[:8],16)/0xffffffff

def prepare():
 L=json.load(open(D/"raw_candidates.json"))
 G=json.load(open(D/"games.json"))
 F=injury_map()
 boxes={g["event"]["id"]:box(g) for g in G if "summary" in g}
 pool=json.load(open(B/"data/prewarm_pool/placer_compat_pool.json"))["legs"]
 models={key(l):l for l in pool}
 out=[]; drops=collections.Counter()
 for orig in L:
  l=dict(orig)
  if not re.match(r"^KX(NBA|NFL|NHL)",l["ticker"]) or l["sport"] not in ("NBA","NFL","NHL"):
   drops["sport"]+=1;continue
  g=match_game(l,G)
  if not g:
   drops["unmatched"]+=1;continue
  e=g["event"]; state=e["status"]["type"]["state"]
  if state not in ("pre","in"):
   drops["finished"]+=1;continue
  l["phase"]="live" if state=="in" else "pregame"
  l["start_utc"]=e["date"]
  if e["status"]["type"]["state"]=="pre" and datetime.fromisoformat(e["date"].replace("Z","+00:00"))<=datetime.now(timezone.utc):
   drops["starting"]+=1;continue
  cs=e["competitions"][0]["competitors"]
  scores={ab(c["team"]["abbreviation"]):num(c.get("score")) for c in cs}
  margin=abs(list(scores.values())[0]-list(scores.values())[1])
  l["espn_event_id"]=e["id"]
  l["game_state_detail"]=e["status"]["type"]["detail"]
  probs=fp.standing_rule_problems(l,min_price=.85,max_price=.99,max_spread=.05)
  if probs:
   drops["rules_or_spread"]+=1;continue
  if l["sport"]=="NHL" and l["game_key"]=="26DEC28LAVAN":
   drops["unconfirmed_nhl_goalie"]+=1;continue
  if l["kind"]=="game_total":
   # Previous afternoon pool is used only to honor explicit tail vetoes.
   pass
  quality=0.0
  if l["kind"]=="prot_prop":
   fl=F.get((l["sport"],norm(l["player"])))
   if fl:
    drops["injury_"+l["phase"]]+=1
    continue
   l["injury_status"]="Not listed"
   if state=="in":
    p=boxes.get(e["id"],{}).get(norm(l["player"]))
    blowout={"NBA":15,"NFL":17,"NHL":4}[l["sport"]]
    if margin>=blowout:
     drops["live_blowout"]+=1;continue
    cur=current(l,p)
    rung=l.get("rung") or 0
    if cur is not None and cur>=rung:
     drops["already_hit"]+=1;continue
    if l["sport"]=="NBA":
     if not p or p.get("didNotPlay") or num(p["stats"].get("MIN"))<=0:
      drops["nba_not_playing"]+=1;continue
     if num(p["stats"].get("PF"))>=3:
      drops["foul_trouble"]+=1;continue
    l["live_current_stat"]=cur
    if cur is not None and rung:
     quality+=(cur/rung)*3
    elif not p:
     quality-=1.5
  elif state=="in":
   team=ab(l.get("team") or "")
   # Avoid live team-total overs when the game is already a blowout and starters may sit.
   blowout={"NBA":15,"NFL":17,"NHL":4}[l["sport"]]
   if margin>=blowout and l["side"]=="yes" and l["kind"]=="team_total":
    drops["blowout_team_over"]+=1;continue
   if l["kind"]=="moneyline":
    quality+=1
  m=models.get(key(l))
  if m:
   for k in ("model_p","model_market","model_method","model_source","model_generated","sharp_p","best_p","prob_source","prob_stale_pregame","live_note","tail_vetted","tail_vet_reasons"):
    if k in m:l[k]=m[k]
  if l.get("tail_vetted") is False:
   drops["tail_veto"]+=1;continue
  l["_quality"]=quality
  out.append(l)

 # Keep models for other rungs where possible, without loading forbidden resources.
 try:
  ms=pw.load_models([datetime(2026,12,28).date(),datetime(2026,12,29).date()])
  for l in out:
   if l["kind"]=="prot_prop" and l.get("model_p") is None:
    mp=pw.model_prob_for_prop(l,ms)
    if mp:
     l.update(mp)
     l["best_p"]=l.get("model_p")
     l["prob_source"]="model"
     if l["phase"]=="live":l["prob_stale_pregame"]=True
 except Exception as ex:
  print("model attachment skipped:",type(ex).__name__,str(ex)[:200])
 return out,drops

def compatible(l,chosen,game_limit=3):
 gk=(l["sport"],l["game_key"])
 same=[c for c in chosen if (c["sport"],c["game_key"])==gk]
 for c in chosen:
  if c["ticker"]==l["ticker"] or group(c)==group(l):return False
 if l["kind"]=="prot_prop":
  pc=[c for c in same if player(c)==player(l)]
  if len(pc)>=2:return False
  # Avoid stacking a combined stat with one of its components for the same player.
  for c in pc:
   if "PRA" in c["series"] or "PRA" in l["series"]:return False
  return True
 teams=[c for c in same if c["kind"]!="prot_prop"]
 if len(teams)>=game_limit:return False
 for c in teams:
  if l["side"]=="no" and l["series"] in fp.TEAM_TOTAL_SERIES and c["side"]=="no" and c["series"] in fp.TEAM_TOTAL_SERIES:
   return False
  if l["kind"]=="spread" and c["kind"]=="spread" and l.get("team")==c.get("team"):
   return False
  if l.get("team") and l.get("team")==c.get("team") and l["kind"]=="team_total" and c["kind"]=="team_total":
   return False
  if {l["kind"],c["kind"]}=={"moneyline","spread"}:
   return False
 return True

def build():
 L,drops=prepare()
 print("eligible",len(L),dict(drops),collections.Counter(l["phase"] for l in L))
 previous=collections.Counter(); prevplayer=collections.Counter()
 for f in glob.glob(str(B/"data/real_bets/2026-12-28_D28_*.json")):
  for l in json.load(open(f)).get("legs",[]):
   previous[(l.get("ticker"),l.get("side"))]+=1
   if player(l):prevplayer[player(l)]+=1

 allsets={}
 prior_legs=collections.Counter(); prior_players=collections.Counter(); prior_groups=collections.Counter(); prior_games=collections.Counter()
 for st in SETS:
  if st=="85":
   cand=[l for l in L if .85-1e-9<=l["side_ask"]<=.95+1e-9 and l["side_bid"]>=.83-1e-9]
  else:
   cand=[l for l in L if .90-1e-9<=l["side_ask"]<=.99+1e-9 and l["side_bid"]>=.88-1e-9]

  # Fix one rung per underlying market group across each set.
  grouped=collections.defaultdict(list)
  for l in cand:grouped[group(l)].append(l)
  canon=[]
  for gr,ls in grouped.items():
   def rung_score(l):
    a=l["side_ask"]
    if st=="85": target=.895
    elif st=="90B":target=.915
    else:target=.92
    # Give each set a slightly different rung preference while staying safe.
    return abs(a-target)+l["spread"]*1.5
   canon.append(min(ls,key=rung_score))
  # Across sets, never move a NO ceiling to a lower/tighter rung if the earlier rung was used.
  # Instead, preserve the same rung or use a safer higher ceiling.
  fixed=[]
  earlier=[l for tickets in allsets.values() for ls in tickets.values() for l in ls]
  no_floor={}
  for l in earlier:
   if l["side"]=="no":
    gr=group(l)
    line=l.get("floor_strike")
    if line is not None:no_floor[gr]=max(no_floor.get(gr,line),line)
  for l in canon:
   gr=group(l)
   if l["side"]=="no" and gr in no_floor and l.get("floor_strike") is not None and l["floor_strike"]<no_floor[gr]:
    opts=[x for x in grouped[gr] if x.get("floor_strike") is not None and x["floor_strike"]>=no_floor[gr]]
    if not opts:continue
    l=min(opts,key=lambda x:abs(x["side_ask"]-(.91 if st=="85" else .93)))
   fixed.append(l)
  canon=fixed

  usage=collections.Counter(); player_usage=collections.Counter(); game_usage=collections.Counter()
  tickets={}
  for tier in reversed(TIERS):
   target=tier*1.70
   weights={"90A":(.50,.50),"90B":(.68,.32),"85":(.50,.50)}[st]
   chosen=[]; logs={"live":0.0,"pregame":0.0}
   unavailable=set()

   # Start each ticket with representation from different sports.
   same_tier=[l for ts in allsets.values() for l in ts[tier]]
   prev_groups={group(l) for l in same_tier}
   prev_players={player(l) for l in same_tier if player(l)}
   prev_game_counts=collections.Counter((l["sport"],l["game_key"]) for l in same_tier)
   def score(l):
    sc=0.0
    k=key(l); gr=group(l); gk=(l["sport"],l["game_key"])
    if l["phase"]=="pregame":
     today=l["game_key"].startswith("26DEC28")
     if st=="90A":sc += 1.5 if today else 0
     elif st=="90B":sc += 1.5 if not today else 0
     else:sc += .5 if not today else .4
    sc+=min(l.get("_quality",0),2)*.45
    sc-=l["spread"]*18
    sc-=min(previous[k],10)*.035
    if l["kind"]=="prot_prop":
     sc+=.65
     sc-=.7*sum(player(c)==player(l) for c in chosen)
     sc-=.12*player_usage[player(l)]
     sc-= (5.0 if player(l) in prev_players else 0)
    else:
     sc-=.15*game_usage[gk]
    if st=="90B":
     sc += 1.6 if l["side"]=="yes" else -.6
    elif st=="90A":
     sc += .25 if l["side"]=="yes" else 0
    else:
     sc += .3 if l["side"]=="yes" else 0
    sc-= (8.0 if gr in prev_groups else 0)
    sc-=.15*usage[k]
    ng=sum((c["sport"],c["game_key"])==gk for c in chosen)
    sc-=.28*ng
    # Prefer different games across sets, but retain balanced sports.
    sc-=.12*min(prev_game_counts[gk],12)
    if l["sport"]=="NFL":sc+=.15
    sc+=.65*h(st+str(tier)+l["ticker"]+l["side"]) if tier<1000 else .65*h(st+l["ticker"]+l["side"])
    if l["phase"]=="pregame" and l.get("model_p") is not None:
     sc+=max(-1,min(.5,(l["model_p"]-l["side_ask"])*5))
    # Tiny contributions consume leg slots.
    if l["side_ask"]>=.985:sc-=1.5
    return sc

   game_limit=3 if tier<=250 else 4
   while sum(logs.values())<math.log(target):
    total=sum(logs.values())
    phases=sorted(("live","pregame"),key=lambda ph: (sum(c["phase"]==ph for c in chosen)+.01)/weights[0 if ph=="live" else 1])
    picked=None
    for ph in phases:
     if ph in unavailable:continue
     opts=sorted((l for l in canon if l["phase"]==ph),key=score,reverse=True)
     for l in opts:
      if compatible(l,chosen,game_limit):
       picked=l;break
     if picked:break
     unavailable.add(ph)
    if not picked:
     if game_limit<4:
      game_limit+=1;unavailable.clear();continue
     break
    chosen.append(picked)
    logs[picked["phase"]]+=-math.log(picked["side_ask"])
   tickets[tier]=chosen
   for l in chosen:
    usage[key(l)]+=1
    game_usage[(l["sport"],l["game_key"])]+=1
    if player(l):player_usage[player(l)]+=1
   cleaned=[]
   for l in chosen:
    x=dict(l);x.pop("_quality",None);cleaned.append(x)
   json.dump(cleaned,open(D/f"{st}_{tier}.json","w"))
   ph=collections.Counter(l["phase"] for l in chosen)
   print(f"D28_EVE_{st}_{tier}X legs={len(chosen)} live={ph['live']} pre={ph['pregame']} yes={sum(l['side']=='yes' for l in chosen)} posted={fp.posted_multiplier(chosen):.1f} avg={sum(l['side_ask'] for l in chosen)/len(chosen):.3f} min={min(l['side_ask'] for l in chosen):.2f} sports={dict(collections.Counter(l['sport'] for l in chosen))}")
  allsets[st]=tickets
  seen=set()
  for tier in TIERS:
   for l in tickets[1000]:
    if key(l) in seen:continue
    seen.add(key(l))
    prior_legs[key(l)]+=1
    prior_groups[group(l)]+=1
    if player(l):prior_players[player(l)]+=1
  for gk in set((l["sport"],l["game_key"]) for l in tickets[1000]):
   n=sum((l["sport"],l["game_key"])==gk for l in tickets[1000])
   prior_games[gk]+=n/3

 for a,b in (("90A","90B"),("90A","85"),("90B","85")):
  vals=[]
  for t in TIERS:
   A={key(l) for l in allsets[a][t]}; C={key(l) for l in allsets[b][t]}
   vals.append(f"{t}:{len(A&C)}/{min(len(A),len(C))}")
  print("overlap",a,b," ".join(vals))

if __name__=="__main__":build()
