import json,sys,time
sys.path.insert(0,'/tmp'); import kq
P='/trade-api/v2'; uid='<redacted>'; SELF='<redacted>'
R=json.load(open('rfqs.json'))
def quotes(rid):
    s,q=kq.req('GET',P+f'/communications/quotes?rfq_creator_user_id={uid}&rfq_id={rid}&limit=100')
    return [x for x in q.get('quotes') or [] if x.get('rfq_id')==rid and x.get('status')=='open' and not str(x.get('creator_id','')).startswith(SELF) and x.get('no_bid_dollars') is not None and 0<1-float(x['no_bid_dollars'])<1]
for tag,r in R.items():
    qs=sorted(quotes(r['rfq']),key=lambda x:1-float(x['no_bid_dollars'])); r['quotes']=[{k:v for k,v in x.items() if k!='creator_id'} for x in qs]
    if qs:
        x=qs[0]; y=1-float(x['no_bid_dollars']); n=float(x['no_contracts_fp']); import math; fee=math.ceil(0.07*n*y*(1-y)*100)/100
        r.update(best_yes=y,quoted_mult=round(1/y,2),contracts=n,est_allin_cost=round(n*y+fee,4),allin_mult=round(n/(n*y+fee),2),pct_of_posted=round((1/y)/r['posted_mult'],4),score=round((1/y)*r['ask_joint'],4),model_x_quote=round((1/y)*r['model_joint'],4))
    print(tag,r['n_legs'],'posted',r['posted_mult'],'nq',len(qs),{k:r.get(k) for k in('best_yes','quoted_mult','allin_mult','pct_of_posted','contracts','est_allin_cost','score')})
json.dump(R,open('rfqs.json','w'),default=str)
