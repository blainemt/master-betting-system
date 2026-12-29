#!/usr/bin/env python3
"""Reconstruct R790 pregame selection; never inspect event outcomes or call network."""
import base64, collections, datetime as dt, gzip, hashlib, json, math, re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'round_790'
sha = lambda b: hashlib.sha256(b).hexdigest()
def norm(s): return re.sub(r'[^a-z0-9]', '', str(s).casefold())
def require(test, reason):
    if not test: raise ValueError(reason)
def price(m, side):
    v = m.get('yes_'+side+'_dollars')
    return float(v) if v is not None else float(m['yes_'+side])/100

def run():
    cohort = json.loads((SRC/'cohort.json').read_text())
    compressed = (SRC/'receipt.json.gz').read_bytes()
    require(sha(compressed)==cohort['receipt_sha256'], 'receipt hash')
    receipt = json.loads(gzip.decompress(compressed))
    require(sha((SRC/'PREREG.md').read_bytes()) == receipt['prereg_sha256'], 'prereg hash')
    require(sha((SRC/'capture.py').read_bytes()) == receipt['code_sha256'], 'capture hash')
    require(sha((ROOT/'round_223'/'selector.py').read_bytes()) == receipt['selector_sha256'], 'selector hash')
    require(not cohort['errors'], 'capture error')
    streams = {'schedule': [], 'KXNCAAMBSPREAD': [], 'KXNCAAMBGAME': []}
    cursors = {k: '' for k in streams if k != 'schedule'}
    finished = set(); schedule_pages = 0
    for read in receipt['reads']:
        require(read['status']==200 and not read.get('error'), 'http')
        b = base64.b64decode(read['body_b64'], validate=True)
        require(sha(b)==read['sha256'], 'response hash')
        body = json.loads(b); u=urlsplit(read['url']); q=parse_qs(u.query)
        if u.hostname=='site.api.espn.com':
            require(schedule_pages==0 and q.get('dates')==['20261201'], 'schedule request')
            schedule_pages+=1; streams['schedule'].extend(body['events']); continue
        require(u.hostname=='api.elections.kalshi.com', 'unexpected host')
        series=q.get('series_ticker',[None])[0]
        require(series in cursors and series not in finished, 'series or pagination')
        require(q.get('status')==['open'] and q.get('with_nested_markets')==['true'], 'request options')
        require(q.get('cursor',[''])[0]==cursors[series], 'cursor sequence')
        streams[series].extend(body['events']); cursors[series]=body.get('cursor') or ''
        if not cursors[series]: finished.add(series)
    require(schedule_pages==1 and finished==set(cursors), 'incomplete pages')
    end=dt.datetime.fromisoformat(receipt['reads'][-1]['end'])
    games=[]; ids=set()
    for ev in streams['schedule']:
        try:
            eid=str(ev['id']); start=dt.datetime.fromisoformat(ev['date'].replace('Z','+00:00'))
            require(eid not in ids, 'duplicate schedule event'); ids.add(eid)
            if start.astimezone(ZoneInfo('America/New_York')).date()!=dt.date(2026,12,1): continue
            if ev.get('status',{}).get('type',{}).get('state')!='pre': continue
            comps=ev['competitions'][0]['competitors']
            if len(comps)!=2: continue
            aliases=[]
            for c in comps:
                team=c['team']; names={norm(team.get(k,'')) for k in ('displayName','shortDisplayName','location','name')}; names.discard(''); aliases.append(names)
            games.append((eid,start,aliases))
        except (KeyError,IndexError,TypeError): continue
    maps={}
    for series in cursors:
        out={}; prefix=series+'-'; dateprefix=prefix+'26DEC01'
        for ev in streams[series]:
            ticker=ev.get('event_ticker','')
            if not ticker.startswith(dateprefix): continue
            suffix=ticker[len(prefix):]; require(suffix not in out, 'duplicate event'); out[suffix]=ev
        maps[series]=out
    spreads=maps['KXNCAAMBSPREAD']; wins=maps['KXNCAAMBGAME']
    counts=collections.Counter(schedule_events=len(games),spread_events=len(spreads),game_events=len(wins),shared_events=len(spreads.keys() & wins.keys()))
    selected=[]; used=set()
    for suffix in sorted(spreads.keys() & wins.keys()):
        try:
            ge=wins[suffix]; se=spreads[suffix]; gr={}; names_seen=set()
            require(isinstance(ge.get('markets'),list), 'missing markets')
            for m in ge['markets']:
                if m.get('status') not in ('active','open'): continue
                name=norm(m.get('yes_sub_title','')); ticker=m.get('ticker','')
                require(name and name not in names_seen and ticker.startswith(ge['event_ticker']+'-') and m.get('event_ticker',ge['event_ticker'])==ge['event_ticker'], 'ambiguous market identity')
                names_seen.add(name)
                try: bid=price(m,'bid'); ask=price(m,'ask')
                except (KeyError,TypeError,ValueError): continue
                if math.isfinite(bid) and math.isfinite(ask) and 0<bid<=ask<1:
                    gr[name]={'ticker':ticker,'subtitle':m['yes_sub_title'],'bid':bid,'ask':ask}
            require(len(gr)==2, 'two_moneylines_required'); a,b=gr
            matches=[g for g in games if (a in g[2][0] and b in g[2][1]) or (a in g[2][1] and b in g[2][0])]
            require(len(matches)==1, 'unique_schedule_required'); g=matches[0]
            require(g[0] not in used, 'duplicate_game')
            require((g[1]-end).total_seconds()>=95*60, 'start_too_soon')
            require(isinstance(se.get('markets'),list), 'missing_spread_markets')
            possible=[]; strikes=set()
            for m in se['markets']:
                if m.get('status') not in ('active','open'): continue
                ticker=m.get('ticker',''); sub=str(m.get('yes_sub_title','')).strip()
                require(ticker.startswith(se['event_ticker']+'-') and m.get('event_ticker',se['event_ticker'])==se['event_ticker'], 'spread_identity')
                match=re.fullmatch(r'(.+?)\s+wins\s+by\s+over\s+(\d+(?:\.\d+)?)\s+points',sub,re.I)
                if not match or m.get('strike_type')!='greater' or m.get('cap_strike') is not None: continue
                team=norm(match.group(1))
                if team not in gr: continue
                try: k=float(m['floor_strike']); shown=float(match.group(2)); bid=price(m,'bid'); ask=price(m,'ask')
                except (KeyError,TypeError,ValueError): continue
                if not all(math.isfinite(v) for v in (k,bid,ask)) or k!=shown or not .5<=k<=9.5 or not 0<bid<=ask<1: continue
                require((team,k) not in strikes, 'duplicate_team_strike'); strikes.add((team,k))
                possible.append({'ticker':ticker,'subtitle':sub,'team':team,'strike':k,'bid':bid,'ask':ask,'yes_ask_size':m.get('yes_ask_size_fp',m.get('yes_ask_size')),'quote_time':m.get('last_updated_time',m.get('updated_time'))})
            require(possible, 'no_eligible_spread')
            chosen=min(possible,key=lambda x:(abs(x['ask']-.5),x['strike'],x['ticker']))
            money=gr[chosen['team']]; p=max(.01,min(.99,.8*(money['bid']+money['ask'])/2)); used.add(g[0])
            selected.append({'event_suffix':suffix,'schedule_id':g[0],'start':g[1].isoformat(),'spread':chosen,'moneyline':money,'forecast':p,'ask':chosen['ask'],'gap':p-chosen['ask'],'candidate':p-chosen['ask']>=.05})
        except (ValueError,KeyError,TypeError) as e: counts['excluded_'+str(e)]+=1
    counts['selected_games']=len(selected)
    original={r['event_suffix']:r for r in cohort['selected']}; rebuilt={r['event_suffix']:r for r in selected}
    mismatches=[]
    for key in sorted(original.keys() | rebuilt.keys()):
        if key not in original or key not in rebuilt: mismatches.append({'suffix':key,'reason':'missing from one selection'}); continue
        for field in original[key].keys() | rebuilt[key].keys():
            if original[key].get(field)!=rebuilt[key].get(field): mismatches.append({'suffix':key,'field':field})
    out={'selected_original':len(original),'selected_reconstructed':len(rebuilt),'candidate_count':sum(r['candidate'] for r in selected),'counts_original':cohort['counts'],'counts_reconstructed':dict(counts),'mismatches':mismatches,'counts_match':dict(counts)==cohort['counts'],'http_response_count':len(receipt['reads']),'capture_end':end.isoformat(),'receipt_sha256':sha(compressed),'outcomes_read':False,'limitations':['replicates the stated matching algorithm, not independently authenticated real-world identity','saved clock and displayed size are not independently verified','does not authenticate settlement terms or prove execution','no model scoring before the original embargo']}
    print(json.dumps(out,indent=2,sort_keys=True))
    return 0 if not mismatches and out['counts_match'] else 1
if __name__=='__main__': raise SystemExit(run())
