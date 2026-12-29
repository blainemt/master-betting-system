#!/usr/bin/env python3
"""Independently cross-check all reported prices against archived parsed responses."""
import collections,datetime as dt,gzip,hashlib,json,random,statistics
from pathlib import Path
P=Path(__file__).resolve().parent
D='2026-12-01'
def loadgz(p):return json.load(gzip.open(p,'rt'))
def q(a,p):
    a=sorted(a);return a[round((len(a)-1)*p)]
def main():
    meta=loadgz(P/(D+'.metadata.json.gz'));receipt=loadgz(P/(D+'.books.json.gz'));out=json.load(open(P/(D+'.screen.json')))
    assert receipt['meta_sha256']==hashlib.sha256((P/(D+'.metadata.json.gz')).read_bytes()).hexdigest()
    assert out['receipt_sha256']==hashlib.sha256((P/(D+'.books.json.gz')).read_bytes()).hexdigest()
    reads={r['sha256']:r for r in receipt['reads'] if r.get('status')==200 and 'sha256' in r}
    markets={m['ticker']:m for r in meta['receipts'][1:] for ev in r['body']['events'] for m in ev.get('markets',[])}
    dates={str(e['id']):e for e in meta['receipts'][0]['body']['events']}
    for z in out['pairs']:
        r=reads[z['read_sha256']]; assert r['start_utc']==z['read_start'] and r['end_utc']==z['read_end']
        assert (r['end_mono_ns']-r['start_mono_ns'])<=5_000_000_000
        books={b['ticker']:b['orderbook_fp'] for b in r['body']['orderbooks']}
        def best(t,s):
            levels=[(float(p),float(n)) for p,n in books[t][s+'_dollars'] if 0<float(p)<1 and float(n)>0]; p=max(x[0] for x in levels);return p,sum(n for v,n in levels if v==p)
        yes,size_yes=best(z['easy_yes'],'no');no,size_no=best(z['hard_no'],'yes')
        assert abs(z['ask_yes']-(1-yes))<1e-9 and abs(z['ask_no']-(1-no))<1e-9 and size_yes>=1 and size_no>=1
        ml,mh=markets[z['easy_yes']],markets[z['hard_no']]
        assert ml['event_ticker']==mh['event_ticker']==z['event'] and ml['strike_type']==mh['strike_type']=='greater'
        assert float(ml['floor_strike'])<float(mh['floor_strike'])
        assert ml['rules_secondary']==mh['rules_secondary']
        game=dates[z['game_id']]; assert game['status']['type']['state']=='pre' and game['date']==z['start']
        parse=lambda x:dt.datetime.fromisoformat(x.replace('Z','+00:00'))
        assert (parse(z['start'])-parse(z['read_end'])).total_seconds()>=3600
        a,b=z['ask_yes'],z['ask_no'];fee=lambda x:.07*x*(1-x)
        assert abs(z['margin']-(1-a-b-fee(a)-fee(b)))<1e-9
        a,b=min(.99,a+.01),min(.99,b+.01)
        assert abs(z['stress_margin']-(1-a-b-fee(a)-fee(b)))<1e-9
    rng=random.Random(13700); summary={}
    for fam in ('KXNBASPREAD','KXNBATOTAL','KXNBAPTS'):
        rows=[r for r in out['pairs'] if r['family']==fam];by=collections.defaultdict(list)
        for r in rows:by[r['game_id']].append(r)
        games=list(sorted(by));means=[];medians=[]
        for _ in range(10000):
            sample=[r for _ in games for r in by[rng.choice(games)]]
            means.append(statistics.mean(x['margin'] for x in sample));medians.append(statistics.median(x['margin'] for x in sample))
        vals=[x['margin'] for x in rows];stress=[x['stress_margin'] for x in rows]
        summary[fam]={'pairs':len(rows),'games':len(games),'positive':sum(x>0 for x in vals),'stress_positive':sum(x>0 for x in stress),'mean':statistics.mean(vals),'mean_ci_game':[q(means,.025),q(means,.975)],'median':statistics.median(vals),'median_ci_game':[q(medians,.025),q(medians,.975)],'min':min(vals),'max':max(vals),'stress_mean':statistics.mean(stress)}
    result={'verified_rows':len(out['pairs']),'summary':summary,'caveat':'Parsed response bodies preserved, but exact raw response bytes not retained, so upstream response-byte hashes cannot be independently recalculated. No fills, results, or joint probabilities established.'}
    (P/'verification_summary.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
