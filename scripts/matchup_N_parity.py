"""Read-only numeric current daily-distribution agreement; not serving certification."""
import hashlib
import json
from pathlib import Path
import sys
from collections import Counter,defaultdict

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from models.v2 import runtime
from scripts.matchup_N_run import OUT,stamp
from models.harness import norm_name


def run():
    rows=json.loads((OUT/'N_PREDICTIONS.json').read_text());counts=defaultdict(Counter);files={};comparisons=[]
    for r in rows:
        d=runtime._load('nba',r['date'])
        key=r['route'];counts[key]['rows']+=1
        if not d:counts[key]['missing_payload']+=1;continue
        p=d.get('players',{}).get(norm_name(r['player']),{});m=p.get('markets',{}).get(r['market'],{})
        if not m:counts[key]['missing_player_market']+=1;continue
        if stamp(d['generated'])>stamp(r['capture']):counts[key]['payload_issued_after_capture']+=1;continue
        if not m.get('features_asof') or m['features_asof']>=r['cut']:counts[key]['feature_date_not_earlier']+=1;continue
        if str(p.get('event_id'))!=r['event_id']:counts[key]['event_mismatch']+=1;continue
        raw=runtime.probabilities('nba',r['date'],r['player'],r['market'],r['line'])
        if not raw or raw.get('saturated') or raw.get('rejected'):counts[key]['missing_distribution']+=1;continue
        current=raw[r['side']]
        difference=abs(current-r['p']);match=difference<1e-9
        counts[key]['numeric_match' if match else 'numeric_mismatch']+=1
        # Saved pick_log app under historically used complement including push.
        over=runtime.p_over('nba',r['date'],r['player'],r['market'],r['line'])
        legacy=over if r['side']=='over' else 1-over
        if abs(legacy-r['p'])<1e-9:counts[key]['legacy_complement_match']+=1
        comparisons.append(dict(route=key,event=r['event_id'],date=r['date'],player=r['player'],market=r['market'],side=r['side'],line=r['line'],saved=r['p'],current_daily_mass=current,abs_difference=difference,numeric_match=match))
        path=ROOT/'data/predictions'/('nba_'+r['date']+'.json')
        relative=str(path.relative_to(ROOT))
        if relative not in files:files[relative]=dict(generated=d['generated'],sha256=hashlib.sha256(path.read_bytes()).hexdigest(),model_version=d.get('model_version'))
    result=dict(routes={k:dict(v) for k,v in counts.items()},payloads=files,comparisons=comparisons,
                certified_current_incumbent=False,
                reason='Numeric agreement with retained current daily PMF can identify drift, but saved app/list/tail/cal_blend routes differ. Original historical transform parameters, fallbacks and immutable receipt/artifact chain are incomplete. No matching-subset outcome search or promotion is performed.')
    (OUT/'N_CURRENT_DAILY_PARITY.json').write_text(json.dumps(result,indent=1))
    print(json.dumps(result['routes'],indent=2));print(result['reason'])


if __name__=='__main__':run()
