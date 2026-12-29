"""Grader-compatible copies of Blaine's actual Dec 10 entries (slips/2026-12-10_entered_*.json are left untouched)."""
import json, copy
D='/workspace/master-betting/research/dabble_tracking/'
for k in ['300x','500x']:
    s=json.load(open(D+f'slips/2026-12-10_entered_{k}.json')); d=copy.deepcopy(s)
    d['title']=f"Dec 10 Dabble entry {k} as entered by Blaine (grader copy)"
    d['mode']='hedge'; d['cohort']='delivered'; d['source']=f'research/dabble_tracking/slips/2026-12-10_entered_{k}.json'
    for l in d['legs']:
        l['market']='PROP:player_'+l['stat']; l.setdefault('period','full_game'); l['selection']={'more':'over','less':'under'}[l['side']]
    json.dump(d,open(D+f'builders/2026-12-11_dabble_1100/2026-12-10_entered_{k}_gradecopy.json','w'),indent=1)
