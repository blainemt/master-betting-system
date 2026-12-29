#!/usr/bin/env python3
"""Future-only public GET grader. Refuses partial results, missing certification or early access."""
import base64,datetime as dt,gzip,hashlib,json,math,time,urllib.parse,urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
P=Path(__file__).resolve().parent
API='https://api.elections.kalshi.com/trade-api/v2/markets?'
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return dt.datetime.now(dt.timezone.utc)
def main():
    if now()<dt.datetime(2026,12,2,4,tzinfo=ZoneInfo('America/Los_Angeles')):raise SystemExit('Embargo: no results requested before Dec 2 04:00 PT')
    cohort=P/'frozen_cohort_2026-12-01.json'; rows=json.loads(cohort.read_text())['rows']
    cert=P/'settlement_rule_review.json'
    if not cert.exists():raise SystemExit('Settlement review certificate absent; do not score')
    review=json.loads(cert.read_text())
    if review.get('cohort_sha256')!=digest(cohort) or not all(review.get(x) is True for x in ('identity_checked','thresholds_checked','official_terms_checked','void_and_corrections_checked','all_terminal_checked_without_outcome_access')):
        raise SystemExit('Settlement review incomplete or cohort hash mismatch')
    if not rows:raise SystemExit('Empty cohort')
    reads=[];markets={};failed=False
    for event in sorted({r['event'] for r in rows}):
        cursor='';seen=set()
        for _ in range(20):
            q={'event_ticker':event,'limit':1000}
            if cursor:q['cursor']=cursor
            url=API+urllib.parse.urlencode(q);start=now().isoformat();m=time.monotonic_ns()
            try:
                req=urllib.request.Request(url,headers={'User-Agent':'paper-cbb-liquidity-grade/1.0'})
                with urllib.request.urlopen(req,timeout=20) as f:raw=f.read(12000001)
                if len(raw)>12000000:raise ValueError('oversized')
                b=json.loads(raw);batch=b['markets']
                reads.append({'url':url,'start_utc':start,'end_utc':now().isoformat(),'elapsed_ns':time.monotonic_ns()-m,'sha256':hashlib.sha256(raw).hexdigest(),'body_b64':base64.b64encode(raw).decode()})
                for item in batch:
                    t=item.get('ticker')
                    if t in markets:raise ValueError('duplicate ticker')
                    markets[t]=item
                cursor=b.get('cursor') or ''
                if not cursor:break
                if cursor in seen:raise ValueError('cursor cycle')
                seen.add(cursor)
            except Exception:failed=True;break
        else:failed=True
        time.sleep(.1)
    if failed or any(r['ticker'] not in markets or markets[r['ticker']].get('status') not in ('settled','finalized') for r in rows):
        raise SystemExit('Not all markets terminal or retrieval incomplete; no partial result written')
    out={}; fee=lambda p:.07*p*(1-p)
    for series in ('KXNCAAMBSPREAD','KXNCAAMBTOTAL'):
        group=[r for r in rows if r['series']==series];valid=[];nonbinary=0
        for r in group:
            v=markets[r['ticker']].get('result')
            if v not in ('yes','no'):nonbinary+=1;continue
            valid.append((r,int(v=='yes')))
        result={'n_captured':len(group),'n_binary':len(valid),'n_nonbinary':nonbinary,'tests_scored':0,'p_yes':1.0,'p_no':1.0,'bh_q_yes':1.0,'by_q_yes':1.0,'bh_q_no':1.0,'by_q_no':1.0}
        if valid:
            result['yes_hit_rate']=sum(y for _,y in valid)/len(valid)
            for side in ('yes','no'):
                arr=[(r[side+'_ask'],y if side=='yes' else 1-y) for r,y in valid]
                cost=sum(a+fee(a) for a,_ in arr);stress=sum((a+.01)+fee(a+.01) for a,_ in arr)
                result[side+'_mean_ask']=sum(a for a,_ in arr)/len(arr)
                result[side+'_brier']=sum((a-y)**2 for a,y in arr)/len(arr)
                result[side+'_logloss']=sum(-y*math.log(a)-(1-y)*math.log1p(-a) for a,y in arr)/len(arr)
                result[side+'_roi']=sum(y-a-fee(a) for a,y in arr)/cost
                result[side+'_roi_plus_1c']=sum(y-(a+.01)-fee(a+.01) for a,y in arr)/stress
        out[series]=result
    result={'families':out,'cohort_sha256':digest(cohort),'rule_review_sha256':digest(cert),'generated_utc':now().isoformat(),'planned_tests':4,'actual_scored_tests':0,'reason':'Single date and incomplete book batches plus one tie-break error prohibit inference; descriptive only.', 'inference_eligible':False}
    dest=P/('settlement_'+now().strftime('%Y%m%dT%H%M%SZ')+'.json.gz')
    with dest.open('xb') as f:
        with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z:z.write(json.dumps({'receipts':reads,'result':result},sort_keys=True,separators=(',',':')).encode())
    print(json.dumps(result,sort_keys=True))
if __name__=='__main__':main()
