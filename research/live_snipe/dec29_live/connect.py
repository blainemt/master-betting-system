from pathlib import Path
import re
D=Path('/workspace/master-betting/research/live_snipe/dec29_live')

p=D/'props.py';s=p.read_text()
a=s.index("  if mean is None:")
a=s.rfind(chr(10),0,a)+1; a=s.rfind(chr(10),0,a-1)+1
b=s.index(" found=None;teamid=None")
s=s[:a]+""" if g['state']=='pre':
  return True,'',dict(projected_minutes=projected,player_current=None)

"""+s[b:]
a=s.index(" expected_remaining=max")
b=s.index("if __name__=='__main__':")
s=s[:a]+""" return True,'',dict(projected_minutes=projected,current_minutes=minutes,fouls=fouls,on_floor=True,
                    player_current=cur,player_team_id=teamid,starter=bool(found.get('starter')))

"""+s[b:]

def replace(text, old, new):
 assert old in text, old
 return text.replace(old,new,1)
anchor="   st=str(i.get('status') or '')"
s=replace(s,anchor,'''   st=str(i.get('status') or '')
   comment=(str(i.get('shortComment') or '')+' '+str(i.get('longComment') or ''))
   if re.search(r'minutes restriction|minute restriction|restricted minutes|limited minutes|on a minutes limit',comment,re.I):
    inj[mp.norm((i.get('athlete') or {}).get('displayName'))]='minutes restriction' ''')
s=replace(s," d=json.load(open(D+'injuries.json'))"," d=INJURY_DATA if INJURY_DATA is not None else json.load(open(D+'injuries.json'))")
s=replace(s,"CTX=None","INJURY_DATA=None; CTX=None")
p.write_text(s)

p=D/'execlive.py';s=p.read_text()
s=replace(s,"def refresh(t,ls):",'''def refresh(t,ls):
 import fullmodel,props
 props.INJURY_DATA={'NBA':getj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')}
 props.CTX=None
 assess=fullmodel.assess''')
p.write_text(s)
