import json,sys,math
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
P='/trade-api/v2'; uid='<redacted>'; SELF='<redacted>'; PT=ZoneInfo('America/Los_Angeles')
LOG='/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
R=json.load(open('rfqs.json')); only=sys.argv[1:]
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
for tag,r in R.items():
    if only and tag not in only: continue
    qs=sorted(quotes(r['rfq']),key=lambda x:1-float(x['no_bid_dollars'])); r['quotes']=[{k:v for k,v in x.items() if k!='creator_id'} for x in qs]
    row=dict(ts_pt=datetime.now(PT).isoformat(timespec='seconds'),source='dec01_today_forced',event='quotes',tag=tag,rfq=r['rfq'],n_quotes=len(qs))
    if qs:
        x=qs[0]; y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp']); fee=math.ceil(0.07*n*y*(1-y)*100)/100
        age=(datetime.now(timezone.utc)-datetime.fromisoformat(x['created_ts'].replace('Z','+00:00'))).total_seconds()
        allin=n*y+fee
        r.update(best_yes=y,quoted_mult=round(1/y,2),contracts=n,est_allin_cost=round(allin,4),allin_mult=round(n/allin,2),pct_of_posted=round((1/y)/r['posted_mult'],4),cal_EV=round(r['cal_joint']*n/allin,3),age_s=round(age))
        row.update({k:r[k] for k in('best_yes','quoted_mult','contracts','est_allin_cost','allin_mult','pct_of_posted','cal_EV','age_s')},quote_id=x['id'])
    open(LOG,'a').write(json.dumps(row)+'\n')
    print(tag,r['n_legs'],'posted',r['posted_mult'],'nq',len(qs),{k:r.get(k) for k in('best_yes','quoted_mult','allin_mult','pct_of_posted','cal_EV','contracts','est_allin_cost','age_s')} if qs else '')
json.dump(R,open('rfqs.json','w'),default=str)
