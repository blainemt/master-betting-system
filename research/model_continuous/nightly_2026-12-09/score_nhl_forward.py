import json,requests,subprocess
from pathlib import Path
import numpy as np
R=Path('/workspace/master-betting');O=Path(__file__).resolve().parent
z=json.loads((R/'research/nightly_deep_2026-12-04/capture_2026020460.json').read_text());rr=z['records'];tickers=[r['quote']['ticker'] for r in rr]
s=requests.Session();resp=s.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(tickers),'limit':100},timeout=20);resp.raise_for_status();native={m['ticker']:{k:m.get(k) for k in ('ticker','status','result','settlement_ts','close_time')} for m in resp.json().get('markets',[])}
out={'checked_at':subprocess.check_output(['date','-Is'],text=True).strip(),'source':'Kalshi public markets GET','game_id':z['game_id'],'markets':native,'selected':{},'note':'One game/date; no date CI, low power. Prior feature receipt/completeness is unaudited. No promotion possible.'}
for fam in ('spread','total'):
 opts=[r for r in rr if r['quote']['market']==fam and 0<r['quote']['bid']<=r['quote']['ask']<1];opts.sort(key=lambda r:(abs((r['quote']['bid']+r['quote']['ask'])/2-.5),r['quote']['ticker']))
 if not opts:continue
 a=opts[0];q=a['quote'];m=native.get(q['ticker'],{});p=a['forecast']['served_p'];ask=q['ask'];result=m.get('result')
 if p is None or result not in ('yes','no') or m.get('status') not in ('settled','finalized','determined'):continue
 y=int(result=='yes');ap=np.clip(ask,.001,.999);pp=np.clip(p,.001,.999);out['selected'][fam]={'ticker':q['ticker'],'p':p,'ask':ask,'y':y,'brier_candidate':float((p-y)**2),'brier_ask':float((ask-y)**2),'brier_delta':float((p-y)**2-(ask-y)**2),'log_loss_candidate':float(-y*np.log(pp)-(1-y)*np.log1p(-pp)),'log_loss_ask':float(-y*np.log(ap)-(1-y)*np.log1p(-ap))}
(O/'nhl_forward_result.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out['selected'],indent=2))
