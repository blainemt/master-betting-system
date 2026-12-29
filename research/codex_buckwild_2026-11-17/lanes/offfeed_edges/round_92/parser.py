"""Conservative goalie page parser. All attribution is provisional."""
import re,datetime,collections
HEAD=re.compile(r'(?m)^([^\n]+ at [^\n]+)\n\n([A-Z][a-z]{2} \d{1,2}, \d{4} \\?\| [^\n]+)\n\n')
PLAYER=re.compile(r'!\[([^\]]+)\]\(https://api\.dailyfaceoff\.com/uploads/player/headshot/[^\n]+\)\n\n([^\n]+)\n\n(Confirmed|Unconfirmed|Likely|Expected|Starter)\b')
def parse(received,md,hidden=0):
 errors=collections.Counter();out=[]
 try:
  t=datetime.datetime.fromisoformat(received.replace('Z','+00:00'))
  if t.tzinfo is None:raise ValueError('missing timezone')
 except (ValueError,AttributeError):errors['bad_receipt_time']+=1;return out,errors
 if hidden:errors['hidden_page']+=1;return out,errors
 if not md:errors['empty_page']+=1;return out,errors
 blocks=list(HEAD.finditer(md))
 if not blocks:errors['no_matchup']+=1
 keys=[(b[1].strip(),b[2].replace('\\|','|').strip()) for b in blocks]
 frequencies=collections.Counter(keys)
 for i,b in enumerate(blocks):
  teams=b[1].split(' at ');key=(b[1].strip(),b[2].replace('\\|','|').strip())
  if len(teams)!=2 or not all(x.strip() for x in teams) or frequencies[key]>1:
   errors['ambiguous_matchup']+=1;continue
  players=list(PLAYER.finditer(md[b.end():blocks[i+1].start() if i+1<len(blocks) else len(md)]))
  if len(players)!=2:errors['wrong_player_count']+=1;continue
  if any(x[1].strip()!=x[2].strip() for x in players) or players[0][2].strip()==players[1][2].strip():errors['ambiguous_names']+=1;continue
  for side,team,m in zip(('away','home'),teams,players):
   out.append({'matchup':key[0],'listed_game_time':key[1],'side':side,'team':team.strip(),'goalie':m[2].strip(),'status':m[3],'receipt':received,'team_verified':False,'game_verified':False,'first_public_news_verified':False})
 return out,errors

def transitions(pages):
 prior={};found=[];counts=collections.Counter()
 for timestamp,md,hidden in sorted(pages,key=lambda x:x[0]):
  obs,err=parse(timestamp,md,hidden);counts.update(err);counts['observations']+=len(obs)
  for item in obs:
   key=(item['matchup'],item['listed_game_time'],item['side'],item['goalie']);old=prior.get(key)
   if old and old['status'] in ('Unconfirmed','Likely','Expected','Starter') and item['status']=='Confirmed' and old['receipt']<item['receipt']:
    found.append({**item,'prior_status':old['status'],'prior_receipt':old['receipt']})
   prior[key]=item
 return found,counts
