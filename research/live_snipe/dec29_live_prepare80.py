from pathlib import Path
import shutil,json,re
base=Path('/workspace/master-betting/research/live_snipe')
src=base/'dec29_live';dst=base/'dec29_live80'
dst.mkdir(exist_ok=True)
names=['data.py','model.py','props.py','fullmodel.py','build_full.py','execlive.py','place_base.py','runlive.py','fetch.py']
for n in names:
 s=(src/n).read_text()
 s=s.replace('/workspace/master-betting/research/live_snipe/dec29_live','/workspace/master-betting/research/live_snipe/dec29_live80')
 (dst/n).write_text(s)
for n in ['game_forecasts.json','pool_markets.json','boards.json','mapping.json','injuries.json','candidates.json']:
 shutil.copy(src/n,dst/n)

def edit(n,pairs):
 p=dst/n;s=p.read_text()
 for a,b in pairs:
  if a not in s:raise RuntimeError(f'{n}: missing {a!r}')
  s=s.replace(a,b)
 p.write_text(s)

edit('fullmodel.py',[
 ("if ask<.90-1e-9:return False,f'below 90%: {ask}',{}", "if ask<.80-1e-9:return False,f'below 80%: {ask}',{}"),
 ("if bid<.80 or ask-bid>.1001:","if bid<.70 or ask-bid>.1001:"),
 ("if info['live_p']<.90:return","if info['live_p']<.80:return"),
 ("if p<.90-1e-9:return False,f'model below 90%:","if p<.80-1e-9:return False,f'model below 80%:")
])
edit('build_full.py',[
 ("if ask<.9 or ask>=.99:continue","if ask<.8 or ask>=.99:continue"),
 ("model_floor=.9","model_floor=.8")
])
edit('execlive.py',[
 ("D29_LIVE_","D29_LIVE80_"),
 ("def choose(qs,remaining=2.5):","def choose(qs,remaining=2.0):"),
 ("def ask_quote(tier,legs,stake=2.5,wait=7):","def ask_quote(tier,legs,stake=2.0,wait=7):"),
 ("if stake==2.5:","if stake==2.0:")
])
edit('place_base.py',[
 ("D29_LIVE","D29_LIVE80"),
 ("research/live_snipe/dec29_live/place.py","research/live_snipe/dec29_live80/runlive.py"),
 ("l['side_ask']<.90-1e-9","l['side_ask']<.80-1e-9"),
 ("elif l['model_p']<.90-1e-9","elif l['model_p']<.80-1e-9"),
 ("prevspent+info['cost']+info['fee']>2.56","prevspent+info['cost']+info['fee']>2.06"),
 ("model_floor=.90","model_floor=.80"),
 ("$2.50 live/today","$2.00 live/today 80%")
])
edit('runlive.py',[
 ("FLOOR=.90; STAKE=2.50","FLOOR=.80; STAKE=2.00"),
 ("PREFIX='D29_LIVE'","PREFIX='D29_LIVE80'")
])
print('prepared')
