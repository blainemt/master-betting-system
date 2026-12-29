#!/usr/bin/env python3
"""Independent, offline pregame rung check and future R140 result validator.

Never fetches data; never modifies an existing cohort, preregistration or grader.
"""
import argparse, base64, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
from urllib.parse import urlparse
P=Path(__file__).resolve().parent
R=P.parent/'round_140'

def decode(receipt):
    raw=base64.b64decode(receipt['body_b64'],validate=True)
    if hashlib.sha256(raw).hexdigest()!=receipt['sha256']:
        raise ValueError('raw response hash mismatch')
    return json.loads(raw)

def iso(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))

def audit_pregame():
    cohort=json.loads((R/'cohort.json').read_text())
    receipt=json.loads(gzip.decompress((R/'receipt.json.gz').read_bytes()))
    assert hashlib.sha256((R/'receipt.json.gz').read_bytes()).hexdigest()==cohort['receipt_sha256']
    assert receipt['pagination_complete'] and not receipt['errors']
    events={};books={}
    for rec in receipt['receipts']:
        body=decode(rec)
        path=urlparse(rec['url']).path
        if path.endswith('/events'):
            for event in body['events']:
                key=event['event_ticker']
                if key in events:raise ValueError('duplicate event '+key)
                events[key]=event
        elif path.endswith('/orderbook'):
            key=path.split('/markets/')[1].split('/orderbook')[0]
            if key in books:raise ValueError('duplicate book '+key)
            books[key]=(rec,body)
    results=[]
    for row in cohort['rows']:
        key='KXNBATOTAL-26DEC01'+row['away']+row['home']
        event=events[key]; assert event['series_ticker']=='KXNBATOTAL'
        choices=[]
        for m in event['markets']:
            z=m.get('floor_strike'); ticker=m.get('ticker','')
            if m.get('status')!='active' or m.get('market_type')!='binary' or m.get('strike_type')!='greater' or not isinstance(z,(int,float)) or z%1!=.5:continue
            if m.get('title')!=f'Full Game: Over {z} points scored' or not m.get('rules_primary','').startswith(f'If over {z} total points are scored in the ') or 'official final result' not in m.get('rules_secondary',''):continue
            if ticker not in books:continue
            rec,body=books[ticker]
            if iso(rec['end_utc'])>iso(row['start_utc'])-dt.timedelta(minutes=60):continue
            book=body.get('orderbook_fp',{});best=[]
            for field in ('yes_dollars','no_dollars'):
                entries=[]
                for entry in book.get(field,[]):
                    try:
                        price,size=map(float,entry[:2])
                        if math.isfinite(price) and math.isfinite(size) and 0<price<1 and size>0:entries.append((price,size))
                    except (ValueError,TypeError,IndexError):pass
                if not entries:break
                high=max(p for p,s in entries);depth=sum(s for p,s in entries if p==high)
                best.append((high,depth))
            if len(best)!=2 or min(v[1] for v in best)<1 or sum(v[0] for v in best)>1+1e-9:continue
            ya=round(1-best[1][0],8);na=round(1-best[0][0],8)
            if 0<ya<1 and 0<na<1:choices.append((round(abs(ya-.5),8),ticker,ya,na,best[1][1],best[0][1],rec['sha256']))
        choices.sort(); chosen=choices[0];m=row['market']
        assert len(choices)==row['eligible_rungs'],(key,len(choices),row['eligible_rungs'])
        assert chosen[1]==m['ticker'] and chosen[2:6]==(m['yes_ask'],m['no_ask'],m['yes_depth'],m['no_depth']) and chosen[6]==m['book_sha256'],key
        results.append({'game':row['away']+'@'+row['home'],'eligible_rungs':len(choices),'selected':chosen[1],'yes_ask':chosen[2],'no_ask':chosen[3]})
    return {'selected_games_checked':len(results),'selection_matches':len(results),'receipt_responses_hash_checked':len(receipt['receipts']),'games':results,'limits':'Reconstructs selected games and candidate books, not full schedule completeness, exclusion logic, independent clock, executable fills, or target outcomes.'}

def validate_row(row, market_receipt, espn_receipt):
    """Accept only normal final ESPN score consistent with venue binary settlement."""
    problems=[]
    m=decode(market_receipt).get('market',{})
    h=decode(espn_receipt).get('header',{})
    competitions=h.get('competitions',[])
    if len(competitions)!=1:return ['ambiguous ESPN competition']
    c=competitions[0];status=c.get('status',{}).get('type',{})
    if status.get('name')!='STATUS_FINAL' or status.get('completed') is not True:problems.append('ESPN is not normal STATUS_FINAL')
    if str(h.get('id'))!=str(row['game_id']):problems.append('ESPN game identity mismatch')
    if m.get('ticker')!=row['market']['ticker']:problems.append('venue ticker mismatch')
    if m.get('status') not in ('finalized','settled') or m.get('result') not in ('yes','no'):problems.append('venue is not final binary')
    if row.get('y') in (0,1) and m.get('result') in ('yes','no') and row['y']!=int(m['result']=='yes'):problems.append('stored grade disagrees with venue result')
    try:
        competitors=c['competitors']; assert len(competitors)==2
        scores=[int(v['score']) for v in competitors]
        threshold=float(row['market']['threshold'])
        if abs(threshold*2-round(threshold*2))>1e-9 or threshold%1!=.5:raise ValueError('non-half-point threshold')
        expected='yes' if sum(scores)>threshold else 'no'
        if m.get('result')!=expected:problems.append('venue result disagrees with normal final total')
    except (KeyError,TypeError,ValueError,AssertionError):problems.append('missing or invalid normal final scores')
    return problems

def audit_grade(path):
    if dt.datetime.now(dt.timezone.utc)<dt.datetime(2026,12,2,12,tzinfo=dt.timezone.utc):
        raise SystemExit('EMBARGO: no R140 outcome file may be read before 2026-12-02 04:00 PT')
    obj=json.loads(gzip.decompress(Path(path).read_bytes()))
    receipts=obj['receipts'];rows=obj['rows'];assert len(receipts)==2*len(rows)
    issues=[]
    for i,row in enumerate(rows):
        # A pending result is reported as pending, not called an audit failure.
        if row.get('y') is None:continue
        for problem in validate_row(row,receipts[2*i],receipts[2*i+1]):issues.append({'game_id':row['game_id'],'issue':problem})
    return {'graded_rows':sum(r.get('y') in (0,1) for r in rows),'unresolved_rows':sum(r.get('y') is None for r in rows),'issues':issues,'pass':not issues,'limits':'Also independently review identity, arithmetic, source terms, exact fees and any unsettled/void positions before inference.'}

def rec(x):
    raw=json.dumps(x).encode();return {'body_b64':base64.b64encode(raw).decode(),'sha256':hashlib.sha256(raw).hexdigest()}

def self_test():
    row={'game_id':'1','market':{'ticker':'T','threshold':210.5}}
    m=rec({'market':{'ticker':'T','status':'finalized','result':'yes'}})
    def espn(name,completed=True,score='111'):
        return rec({'header':{'id':'1','competitions':[{'status':{'type':{'name':name,'completed':completed}},'competitors':[{'score':score},{'score':'100'}]}]}})
    assert validate_row(row,m,espn('STATUS_FINAL'))==[]
    assert 'ESPN is not normal STATUS_FINAL' in validate_row(row,m,espn('STATUS_CANCELED'))
    assert 'venue result disagrees with normal final total' in validate_row(row,m,espn('STATUS_FINAL',score='90'))
    assert 'missing or invalid normal final scores' in validate_row(row,m,espn('STATUS_FINAL',score='unknown'))
    return {'normal_final_accepted':True,'completed_canceled_rejected':True,'score_disagreement_rejected':True,'missing_score_rejected':True}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--grade');args=ap.parse_args()
    print(json.dumps({'pregame_audit':audit_pregame(),'synthetic_guard_tests':self_test(),'grade_audit':audit_grade(args.grade) if args.grade else 'not run; embargoed and no grade supplied'},indent=2,sort_keys=True))
