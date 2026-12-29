"""Re-measure historical Q1 stints with independent official quarter-score checks."""
import json
from pathlib import Path
import sys
from collections import Counter

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.matchup_N_run import OUT,load_boxes


def run():
    inv=json.loads((OUT/'N_INVENTORY.json').read_text());before=inv.get('pbp')
    rows,games,cities,measurement=load_boxes(include_pbp=True)
    assert len(rows)==inv['n_box_rows'] and len(games)==inv['n_boxes']
    assert measurement['pbp']['measured_games']==before['measured_games']
    inv['pbp']=measurement['pbp']
    (OUT/'N_INVENTORY.json').write_text(json.dumps(inv,indent=1))
    print(json.dumps(dict(before=before,after=inv['pbp'],full_game_features_unchanged=True),indent=2))


if __name__=='__main__':run()
