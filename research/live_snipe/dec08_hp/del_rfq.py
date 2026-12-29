"""Delete one of our unaccepted RFQs (normal flow when we skip a quote). Never call this after an accept."""
import json,sys
sys.path[:0]=['/workspace/master-betting','/workspace/master-betting/research/live_snipe']
import kq
tag=sys.argv[1]
R=json.load(open('rfqs.json'))
r=R.get(tag) or {}
rid=r.get('rfq')
if not rid:
    print('DEL RFQ',tag,'no rfq id'); sys.exit(0)
s,j=kq.req('DELETE','/trade-api/v2/communications/rfqs/'+rid)
print('DEL RFQ',tag,rid,s,j)
