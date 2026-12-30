import sys,json,collections
sys.path.insert(0,'/workspace/master-betting/research/live_snipe/dec29_live')
from pathlib import Path
src=Path('/workspace/master-betting/research/live_snipe/dec29_live/fullmodel.py').read_text()
old="if bid<.85 or ask-bid>.0601:"
assert old in src
import types
mod=types.ModuleType('fullmodel_relaxed')
exec(compile(src.replace(old,"if bid<.70 or ask-bid>.2001:"),'fullmodel_relaxed','exec'),mod.__dict__)
import model as M,props
b,ss,mapping,states=json.load(open(M.D+'fresh.json'))
M.CURRENT_SUMMARIES=ss
props.INJURY_DATA={'NBA':M.getj('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries')}
pool=json.load(open(M.D+'pool_markets.json'))
base={(l['ticker'],l['side']) for l in json.load(open(M.D+'candidates.json'))['legs']}
for s,ms in pool.items():
 sp=M.sport(s)
 if 'PROT' in s and not(s.startswith('KXNBA') and s[5:] in mod.PKEYS):continue
 for m in ms:
  game=str(sp)+':'+m['event_ticker'].split('-')[1];v=mapping.get(game)
  if not v:continue
  for side in ['yes','no']:
   a=float(m.get(side+'_ask_dollars') or 0)
   if not .9<=a<.99 or (m['ticker'],side) in base:continue
   l=dict(ticker=m['ticker'],event_ticker=m['event_ticker'],side=side,series=s,sport=sp,game=game,espn_id=v['id'],
          player=str(m.get('title') or '').split(':')[0].strip() if 'PROT' in s else None)
   ok,why,info=mod.assess(l,m,states,mapping)
   if ok:print(game,side,'ask',a,'bid',info['side_bid'],'model',info.get('model_p'),m.get('title'))
