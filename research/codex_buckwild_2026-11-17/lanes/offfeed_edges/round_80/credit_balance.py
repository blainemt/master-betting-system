"""Read live Firecrawl balance; keep the cache inside this round."""
import datetime,json,sys
from pathlib import Path
sys.path.insert(0,'/workspace/master-betting/research/firecrawl_sources')
import fc_common as f
h=Path(__file__).resolve().parent
f.BAL_CACHE=str(h/'fc_balance_cache.json')
remaining=f.live_remaining(max_age_s=0)
out={'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'remaining':remaining,'round_credits_used':0,'floor':f.credit_floor()}
(h/'credit_balance.json').write_text(json.dumps(out,indent=2)+'\n'); print(json.dumps(out))
