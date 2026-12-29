"""Read only first lines to discover NHL snapshots; stream matching receipts."""
import json,sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from engine.matchup.nhl_O2_features import confirmed_starter
latest={};snapshots=observations=0;maxreceipt='';rows=[]
for p in (ROOT/'data/raw/gap_capture/normalized').glob('*.jsonl'):
    with open(p) as f:
        first=f.readline()
        if 'RotoWire NHL roles' not in first:continue
        snapshots+=1
        def use(line):
            global observations,maxreceipt
            r=json.loads(line)
            if r.get('market')!='starting_goalie':return
            observations+=1;k=(str(r.get('event_id')),r.get('team'))
            if r.get('fetched_at','')>latest.get(k,{}).get('fetched_at',''):latest[k]=r
            maxreceipt=max(maxreceipt,r.get('fetched_at',''))
        use(first)
        for line in f:use(line)
summary=dict(snapshots=snapshots,goalie_observations=observations,unique_event_team_memberships=len(latest),events=len({k[0] for k in latest}),latest_status=dict(Counter(r.get('status') for r in latest.values())),latest_receipt=maxreceipt,graded_historical_confirmed_primary_rows=0,notes='Repeated receipts are not independent games; ESPN event and display name need native-ID joins; no final-box starter certified pregame.')
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
(OUT/'O2_CAPTURE_INVENTORY.json').write_text(json.dumps(dict(summary=summary,latest_rows=list(latest.values())),indent=2))
print(summary)
