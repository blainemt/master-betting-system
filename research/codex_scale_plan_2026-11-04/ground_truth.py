"""Reconcile every real_bets packet, refresh public settlements via GET only.

No authentication, account access, RFQ or order endpoints. Cached replay by default;
--refresh performs public market-data GET requests and saves new research evidence.
"""
import argparse
import csv
import gzip
import json
import re
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from common import ROOT, HERE, save, load, digest, csvout, wilson

def normleg(r):
    ticker=next((r[k] for k in ['ticker','kalshi_ticker','market_ticker'] if r.get(k)),None)
    p=next((r[k] for k in ['calibrated','cal','honest','model','model_live','blend','shrunk','hit_prob','p'] if r.get(k) is not None),None)
    if r.get('market_probability_fallback') or 'market' in str(r.get('model_source','')).lower():p=None
    return dict(ticker=ticker,side=r.get('side','yes'),player=r.get('player',r.get('who')),team=r.get('team'),
                model_p=p,ask=r.get('ask_now',r.get('ask',r.get('yes_ask',r.get('price')))),start_utc=r.get('start_utc'))

def packets():
    old=json.load(gzip.open(ROOT/'research/codex_parlay_strategy_2026-11-04/tickets.json.gz','rt'))
    bysource={t['source']:t for t in old}
    receipts={}
    for path in sorted((ROOT/'data/real_bets').glob('*receipt*.json')):
        data=json.loads(path.read_text())
        for r in data if isinstance(data,list) else [data]:
            r=r.get('receipt',r)
            if r.get('tag'):receipts[r['tag'].lower()]=(r,str(path.relative_to(ROOT)))
    entry_rows=[json.loads(s) for s in (ROOT/'data/real_entries.jsonl').read_text().splitlines() if s.strip()]
    result=[]
    for path in sorted((ROOT/'data/real_bets').glob('kalshi*_legs.json')):
        source=str(path.relative_to(ROOT));raw=json.loads(path.read_text())
        if source in bysource:
            t=bysource[source]
            if t.get('source_sha256') and t['source_sha256']!=digest(path):raise ValueError('Prior packet hash changed: '+source)
            # The prior Nov3 extract retained cash fields but omitted parent
            # tickers. Restore them from the combined receipt file by exact tag.
            exact_receipts=[(r,rp) for tag,(r,rp) in receipts.items() if path.stem.lower() in
                            [f'kalshi_{tag}_legs',f'kalshi_nov3_{tag}_legs']]
            if len(exact_receipts)==1:
                r,rp=exact_receipts[0]
                t['receipt_source']=rp
                for key in ['market','stake','fees','contracts','yes_price','prod_ask','placed_at']:
                    if r.get(key) is not None:t[key]=r[key]
        else:
            tag=path.stem.removeprefix('kalshi_').removesuffix('_legs')
            r,rp=receipts.get(tag,({},None))
            legs=raw['legs'] if isinstance(raw,dict) else raw
            t=dict(id=path.stem,source=source,receipt_source=rp,legs=[normleg(v) for v in legs],
                   date=(r.get('placed_at') or '')[:10],mode='pregame',**{k:r.get(k) for k in ['market','stake','fees','contracts','yes_price','prod_ask','placed_at']})
        t['source_sha256']=digest(path)
        if t.get('stake') is None:
            target={(v['ticker'],v['side']) for v in t['legs']}
            matches=[r for r in entry_rows if r.get('venue')=='Kalshi' and
                     {(normleg(v)['ticker'],normleg(v)['side']) for v in r.get('legs',[])}==target]
            if len(matches)==1:
                r=matches[0]
                for key in ['contracts','fees','yes_price','prod_ask','placed_at']:t[key]=r.get(key)
                t['market']=r.get('market_ticker')
                t['stake']=r['contracts']*r['yes_price']+r.get('fees',0)
                t['receipt_source']='data/real_entries.jsonl#'+r['id']
                t['reconciliation_note']='Exact ticker/side set matched real_entries. Saved stake equals prefee cost; all-in debit recomputed as contracts*price+saved fees.'
        result.append(t)
    return result

def get_markets(tickets,refresh):
    path=HERE/'settlements.json.gz'
    if path.exists() and not refresh:return load('settlements.json.gz')
    import requests
    needed=sorted({r['ticker'] for t in tickets for r in t['legs']} | {t['market'] for t in tickets if t.get('market') and t['market'].count('-')>=2})
    markets={};requests_log=[]
    for offset in range(0,len(needed),75):
        params={'tickers':','.join(needed[offset:offset+75]),'limit':100}
        url='https://api.elections.kalshi.com/trade-api/v2/markets'
        at=datetime.now(timezone.utc).isoformat()
        for attempt in range(3):
            response=requests.get(url,params=params,timeout=25)
            if response.status_code!=429 and response.status_code<500:break
            time.sleep(attempt+1)
        response.raise_for_status()
        rows=response.json().get('markets',[])
        markets.update({m['ticker']:m for m in rows})
        requests_log.append(dict(method='GET',url=response.url,status=response.status_code,at=at,returned=len(rows),sha256=__import__('hashlib').sha256(response.content).hexdigest()))
        print('settlements',min(offset+75,len(needed)),len(needed),flush=True)
    # Preserve missing/expired markets explicitly; prior evidence can still grade them.
    data=dict(markets=markets,requests=requests_log,missing=sorted(set(needed)-set(markets)),fetched_at=datetime.now(timezone.utc).isoformat())
    save('settlements.json.gz',data)
    return data

def value(m,side='yes'):
    if m.get('status') not in ['settled','finalized']:return None
    v=m.get('settlement_value_dollars')
    if v is None and m.get('result') in ['yes','no']:v=int(m['result']=='yes')
    if v is None:return None
    v=float(v)
    if not 0<=v<=1:raise ValueError('invalid settlement')
    return v if side=='yes' else 1-v

def run(refresh=False):
    ts=packets();evidence=get_markets(ts,refresh);markets=evidence['markets']
    ledger=[];legs=[];seen={}
    for t in ts:
        for i,r in enumerate(t['legs']):
            m=markets.get(r['ticker'],{});v=value(m,r['side'])
            basis='public_final_market'
            if v is None:
                prior=r.get('yes_settlement_value')
                if r.get('api_status') in ['settled','finalized'] and prior is not None:
                    v=float(prior) if r['side']=='yes' else 1-float(prior);basis='prior_audited_final_market'
                elif r.get('y') in [0,1]:v=r['y'];basis='prior_audited_binary_grade'
            r['settlement_value']=v
            r['grade']='win' if v==1 else 'loss' if v==0 else 'scalar' if v is not None else 'pending'
            out={**r,'ticket':t['id'],'source':t['source'],'leg_number':i+1,'mode':t['mode'],'grade_basis':basis if v is not None else 'unresolved','clv':None,'clv_status':'exact closing quote unavailable'}
            legs.append(out)
            seen.setdefault((r['ticker'],r['side'],t['mode']),out)
        pm=markets.get(t.get('market'),{});pval=value(pm)
        selected={(x['market_ticker'],x['side']) for x in pm.get('mve_selected_legs',[])}
        exact={(r['ticker'],r['side']) for r in t['legs']}
        match=selected==exact if selected else t.get('combo_legs_match')
        # A parent whose selected components differ is not evidence for this packet.
        pv=pval if match is not False else None
        basis='public_parent_settlement' if pv is not None else None
        if pv is None and t.get('combo_value') is not None and match is True:
            pv=t['combo_value'];basis='prior_parent_settlement'
        values=[r['settlement_value'] for r in t['legs']]
        if pv is None and 0 in values and match is not False:
            pv=0.;basis='component_loss; parent incomplete or unavailable'
        stake=t.get('stake');n=t.get('contracts')
        proceeds=pv*n if pv is not None and n is not None else t.get('official_payout') if match is not False else None
        # A saved stake can establish loss dollars even if exact contract count was omitted.
        if pv==0 and stake is not None:proceeds=0.
        counts=Counter(r['grade'] for r in t['legs'])
        row={k:t.get(k) for k in ['id','source','receipt_source','source_sha256','reconciliation_note','date','mode','market','placed_at','stake','fees','contracts','yes_price','prod_ask']}
        row.update(legs=len(values),counts=dict(counts),parent_legs_match=match,settlement_value=pv,settlement_basis=basis,
                   proceeds=proceeds,pnl=proceeds-stake if proceeds is not None and stake is not None else None,
                   clv=None,clv_status='missing exact preclose parent bid/ask; terminal payout is not CLV',
                   payout_retention=t['prod_ask']/t['yes_price'] if t.get('prod_ask') and t.get('yes_price') else None)
        ledger.append(row)
    unique=list(seen.values());typegroups=defaultdict(list)
    for r in unique:typegroups[(r['mode'],r['ticker'].split('-')[0],r['side'])].append(r)
    types=[]
    for k,rows in sorted(typegroups.items()):
        w=sum(r['grade']=='win' for r in rows);l=sum(r['grade']=='loss' for r in rows)
        types.append(dict(mode=k[0],series=k[1],side=k[2],wins=w,losses=l,n=w+l,scalar_pending=len(rows)-w-l,hit_rate=w/(w+l) if w+l else None,wilson95=wilson(w,w+l)))
    funded=[r for r in ledger if r['stake'] is not None and r['pnl'] is not None and r['parent_legs_match'] is not False]
    totals=dict(packets=len(ledger),reconciled_settled=len(funded),outlay=sum(r['stake'] for r in funded),proceeds=sum(r['proceeds'] for r in funded),pnl=sum(r['pnl'] for r in funded),missing_or_mismatched=[r['id'] for r in ledger if r not in funded],unique_mode_legs=len(unique),leg_appearances=len(legs),clv_available=0)
    totals['roi']=totals['pnl']/totals['outlay'] if totals['outlay'] else None
    save('kalshi_tickets.json',ledger);csvout('kalshi_tickets.csv',ledger);save('kalshi_legs.json.gz',legs);save('kalshi_hit_types.json',types);save('kalshi_totals.json',totals)
    # Union by slip ID, newer grading supersedes original snapshot, never edits sources.
    sources=['data/real_bets/dabble_slips_summary.json','data/iteration/dabble_2026-11-04/dabble_slips_summary.json']
    slips={}
    for source in sources:
        d=json.loads((ROOT/source).read_text())
        for r in d['slips']:slips[r['slip_id']]=dict(r,grade_source=source,clv=None,clv_status='no paired exact-strike entry/close probabilities and actual entry receipt')
    save('dabble_slips.json',list(slips.values()));csvout('dabble_slips.csv',list(slips.values()))
    d=json.loads((ROOT/sources[-1]).read_text())
    save('dabble_scorecards.json',{k:d.get(k) for k in ['window','placement_basis','more_less_scorecard','non_td_scorecard','unique_normal_line_picks','overall_pick_exposures','full_winners','comparisons']})
    save('ground_truth_manifest.json',dict(generated_at=datetime.now(timezone.utc).isoformat(),sources={s:digest(ROOT/s) for s in sources},real_entries_sha256=digest(ROOT/'data/real_entries.jsonl'),real_files={str(p.relative_to(ROOT)):digest(p) for p in (ROOT/'data/real_bets').glob('*') if p.is_file()},market_requests=len(evidence['requests'])))
    print(json.dumps(totals),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--refresh',action='store_true');run(p.parse_args().refresh)
