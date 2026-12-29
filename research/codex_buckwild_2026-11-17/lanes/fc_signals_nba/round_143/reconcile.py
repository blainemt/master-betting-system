"""Reconcile published daily coverage artifacts only; no database or outcomes."""
import csv, json
from collections import defaultdict
from pathlib import Path

base = Path(__file__).resolve().parent.parent
out = Path(__file__).resolve().parent
with (base/'round_139/coverage_daily.csv').open(newline='') as f:
    consensus = [r for r in csv.DictReader(f) if r['table']=='consensus' and r['lead_min']=='30']
with (base/'round_136/coverage_daily.csv').open(newline='') as f:
    notes = list(csv.DictReader(f))
assert len(consensus)==len(notes)==34
lookup={(r['window'],r['date_pt']):r for r in notes}
result=[]
for c in consensus:
    n=lookup[(c['window'],c['date_pt'])]
    assert int(c['scheduled_games'])==int(n['scheduled_games'])
    assert int(c['total'])==sum(int(c[x]) for x in ('flag','tip','known','known_late','close_only','receipt','receipt_late','qualified'))
    assert int(n['nonempty_pairs'])==sum(int(n['30_'+x]) for x in ('ambiguous_tip_or_flag','flag','known_invalid','known_late','scrape_invalid','scrape_late','proxy_pass'))
    result.append({'window':c['window'],'date_pt':c['date_pt'],'scheduled_games':int(c['scheduled_games']),'consensus_rows':int(c['total']),'consensus_failed_flag':int(c['flag']),'consensus_proxy_eligible':int(c['qualified']),'f6_nonempty_pairs':int(n['nonempty_pairs']),'f6_failed_flag':int(n['30_flag']),'f6_late_scrape':int(n['30_scrape_late']),'f6_proxy_eligible':int(n['30_proxy_pass'])})
summary=defaultdict(lambda:defaultdict(int))
for r in result:
    for k,v in r.items():
        if isinstance(v,int): summary[r['window']][k]+=v
with (out/'coverage_daily.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(result[0]));w.writeheader();w.writerows(result)
with (out/'coverage_reconciliation.json').open('w') as f:
    json.dump(dict(summary),f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(dict(summary),indent=2,sort_keys=True))
