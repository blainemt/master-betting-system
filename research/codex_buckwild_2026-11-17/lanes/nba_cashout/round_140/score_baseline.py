#!/usr/bin/env python3
"""Verify retained bytes and summarize the preregistered pregame screen."""
import base64,collections,datetime as dt,gzip,hashlib,json,statistics
from pathlib import Path
R=Path(__file__).resolve().parent
out=R/'baseline_summary.json'
if out.exists(): raise SystemExit('refusing overwrite')
roster=json.loads((R/'roster.json').read_text()); by_ticker={x['ticker']:x for x in roster['roster']}
capture=json.load(gzip.open(R/'capture_baseline.json.gz','rt'))
assert capture['roster_sha256']==hashlib.sha256((R/'roster.json').read_bytes()).hexdigest()
assert [x['ticker'] for x in capture['frames']]==[x['ticker'] for x in roster['roster']][:len(capture['frames'])]
def top(book,side):
    try:
        levels=book['orderbook_fp'][side+'_dollars']
        if not isinstance(levels,list): return None
        parsed=[(float(p),float(s)) for p,s in levels]
        if any(not (0<p<1 and s>0) for p,s in parsed): return None
        if len({p for p,s in parsed})!=len(parsed): return None
        return max(parsed) if parsed else None
    except (KeyError,TypeError,ValueError): return None
def fee(p):return .07*p*(1-p)
rows=[]; response_count=0
for frame in capture['frames']:
    c=by_ticker[frame['ticker']]; expected=[c['ticker']]+[p['ticker'] for p in c['legs']]
    assert [r['ticker'] for r in frame['reads']]==expected
    books={}; errors=[]
    for r in frame['reads']:
        response_count+=1
        assert r['endpoint']=='/orderbook'
        if r.get('http_status')!=200 or 'body_base64' not in r:
            errors.append(r['ticker']); continue
        raw=base64.b64decode(r['body_base64']); assert hashlib.sha256(raw).hexdigest()==r['sha256']
        try: books[r['ticker']]=json.loads(raw)
        except (ValueError,UnicodeDecodeError): errors.append(r['ticker'])
    bid=top(books.get(c['ticker'],{}),'yes'); asks=[]
    for p in c['legs']:
        opposite='no' if p['side']=='yes' else 'yes'
        level=top(books.get(p['ticker'],{}),opposite)
        if level is not None: asks.append({'ticker':p['ticker'],'side':p['side'],'ask':1-level[0],'size':level[1]})
    reasons=[]
    if errors: reasons.append('http_or_body_error')
    if frame['skew_s']>10: reasons.append('skew_gt_10s')
    if not frame['completed_before_first_tip']: reasons.append('not_all_pregame')
    if bid is None: reasons.append('no_combo_yes_bid')
    elif bid[1]<1: reasons.append('combo_bid_size_lt_1')
    if len(asks)!=len(c['legs']): reasons.append('missing_leg_ask')
    elif any(a['size']<1 or not 0<a['ask']<1 for a in asks): reasons.append('leg_ask_size_or_price_invalid')
    row={'ticker':c['ticker'],'n_legs':len(c['legs']),'n_games':len({l['game'] for l in c['legs']}),'skew_s':frame['skew_s'],'combo_bid':bid,'leg_asks_seen':len(asks),'exclusions':reasons}
    if not reasons:
        a=min(asks,key=lambda x:(x['ask'],x['ticker'],x['side'])); A=a['ask']; B=bid[0]
        bs=max(0,B-.01); ass=min(1,A+.01)
        row.update(cheapest=a,gross_gap=B-A,net_gap=B-fee(B)-A-fee(A),stress_gap=bs-fee(bs)-ass-fee(ass))
    rows.append(row)
elig=[x for x in rows if not x['exclusions']]
summary={'prereg_commit':'efbc67567','roster_commit':'693fa9513','roster_count':len(roster['roster']),'frames':len(rows),'requests':response_count,'status':capture['status'],'max_frame_skew_s':max((r['skew_s'] for r in rows),default=None),'with_sized_combo_bid':sum(bool(r['combo_bid'] and r['combo_bid'][1]>=1) for r in rows),'all_leg_asks_seen':sum(r['leg_asks_seen']==r['n_legs'] for r in rows),'exclusion_counts':dict(collections.Counter(reason for r in rows for reason in r['exclusions'])),'eligible_count':len(elig),'net_gap_mean':statistics.mean(x['net_gap'] for x in elig) if elig else None,'net_gap_median':statistics.median(x['net_gap'] for x in elig) if elig else None,'positive':sum(x['net_gap']>0 for x in elig),'negative':sum(x['net_gap']<0 for x in elig),'stress_positive':sum(x['stress_gap']>0 for x in elig),'rows':rows}
with out.open('x') as f:json.dump(summary,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({k:v for k,v in summary.items() if k!='rows'}))
