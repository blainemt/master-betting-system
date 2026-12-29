"""Bounded public GET fallback; JSON cache only, never writes recorder DBs."""
import json
import os
import time
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlencode
from recorder.http import Client, backoff_seconds
from recorder.kalshi_alt import BASE, parse_market, match_event

ROOT=Path(__file__).resolve().parents[1]

class PublicClient(Client):
    def __init__(self, db, folder):
        super().__init__(limit=18)
        self.db=db
        self.blockfile=folder/'kalshi_nhl_props_backoff.json'
    def block(self, origin, code, retry_after=None):
        super().block(origin,code,retry_after)
        self.blockfile.write_text(json.dumps(dict(until=time.time()+backoff_seconds(code,retry_after),code=code)))
    def get(self,url):
        row=self.db.execute('SELECT blocked_until FROM http_backoff WHERE origin=?',('https://api.elections.kalshi.com',)).fetchone()
        if row and row[0]>time.time(): raise RuntimeError('recorder HTTP backoff active')
        if self.blockfile.exists() and json.loads(self.blockfile.read_text())['until']>time.time():
            raise RuntimeError('fallback HTTP backoff active')
        return super().get(url)

def fetch(date, events, db, folder=None, client=None):
    folder=Path(folder or os.environ.get('MB_DATA_DIR',ROOT/'data'))
    if folder.name!='raw': folder=folder/'raw'
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/f'kalshi_nhl_props_{date}.json'
    if path.exists(): return json.loads(path.read_text())
    client=client or PublicClient(db,folder)
    out=dict(date=date,fetched_at=datetime.now(timezone.utc).isoformat(),rows=[],queries=[],nhl_series=[],truncated=False)
    def query(url):
        data=client.json(url)
        out['queries'].append(dict(url=url,count=len(data.get('series',data.get('events',[]))),cursor=data.get('cursor')))
        return data
    try:
        catalog=query(BASE+'/series?category=Sports')
        out['nhl_series']=[s for s in catalog.get('series',[]) if 'NHL' in s.get('ticker','').upper() or 'hockey' in s.get('title','').lower()]
        out['catalog_complete']=not bool(catalog.get('cursor'))
        # Verify actual series from catalog, including unmodeled points/goals/assists for evidence.
        selected=[s['ticker'] for s in out['nhl_series'] if s.get('ticker') in ('KXNHLSOG','KXNHLPTS','KXNHLGOAL','KXNHLAST')]
        out['verified_prop_series']=selected
        for series in selected:
            cursor=''
            for page in range(3):
                params=dict(series_ticker=series,status='open',with_nested_markets='true',limit=200)
                if cursor: params['cursor']=cursor
                data=query(BASE+'/events?'+urlencode(params))
                for ke in data.get('events',[]):
                    event=match_event(ke,events)
                    if not event: continue
                    for market in ke.get('markets',[]):
                        if series!='KXNHLSOG' or market.get('status') not in ('open','active'): continue
                        row=parse_market(market,series)
                        if not row or row['threshold']!=1: continue
                        row.update(league='nhl',event_id=event['event_id'],start_utc=event['start_utc'],fetched_at=out['fetched_at'])
                        out['rows'].append(row)
                cursor=data.get('cursor')
                if not cursor: break
            if cursor: out['truncated']=True
    except Exception as ex:
        out['error']=f'{type(ex).__name__}: {ex}'
    # Cache failed/incomplete attempts too, avoiding repeated request storms.
    temp=path.with_suffix('.tmp'); temp.write_text(json.dumps(out,indent=1));temp.replace(path)
    return out
