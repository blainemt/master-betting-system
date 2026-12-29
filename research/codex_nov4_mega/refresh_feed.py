"""Refresh every exact-model event, including earlier value exclusions. GET only."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlencode
import json,time,requests

BASE=Path('/workspace/master-betting/research/codex_nov4_mega')
def main():
    original=json.loads((BASE/'capture/markets.json').read_text())
    supported={'KXNBAGAME','KXNBASPREAD','KXNBATOTAL','KXNBATEAMTOTAL','KXNBAPTS','KXNBAREB','KXNBAAST',
      'KXNBA3PT','KXNBAPRA','KXNBAPTSPROT','KXNBAREBPROT','KXNBAASTPROT','KXNBA3PTPROT',
      'KXNHLGAME','KXNHLSPREAD','KXNHLTOTAL','KXNHLTEAMTOTAL','KXNHLPTS','KXNHLGOAL','KXNHLAST',
      'KXNHLSOG','KXNHLSHOTS','KXNCAAMBGAME','KXNCAAMBSPREAD','KXNCAAMBTOTAL','KXNCAAMB1H',
      'KXNCAAFSPREAD','KXNCAAFTOTAL'}
    assoc={m['event_ticker']:m['_combo_rules'] for m in original}
    events=sorted({m['event_ticker'] for m in original if m['ticker'].split('-')[0] in supported})
    receipts=[]
    def pull(event):
        out=[];cursor=''
        while True:
            q=dict(event_ticker=event,limit=1000)
            if cursor:q['cursor']=cursor
            url='https://api.elections.kalshi.com/trade-api/v2/markets?'+urlencode(q)
            for attempt in range(4):
                t=datetime.now(timezone.utc).isoformat();r=requests.get(url,timeout=30)
                receipts.append(dict(method='GET',url=url,status=r.status_code,captured_at=t))
                if r.status_code==200:break
                if attempt==3:r.raise_for_status()
                time.sleep(1)
            d=r.json()
            out.extend(dict(m,_capture_utc=t,_combo_rules=assoc[event]) for m in d['markets'])
            cursor=d.get('cursor')
            if not cursor:return out
    with ThreadPoolExecutor(max_workers=5) as pool:markets=[m for group in pool.map(pull,events) for m in group]
    for name in ('fresh_markets.json','score_input/markets.json'):
        (BASE/name).write_text(json.dumps(markets,indent=1)+'\n')
    (BASE/'refresh_receipts.json').write_text(json.dumps(receipts,indent=2)+'\n')
    print('Refreshed',len(events),'events',len(markets),'markets',flush=True)
if __name__=='__main__':main()
