"""Build a common earlier-week snapshot for real contracts, before quote time."""
import copy
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
PT=ZoneInfo('America/Los_Angeles')
ROOT=Path(__file__).resolve().parents[2]

def snapshot(games,players,builder,*args,cutoff='2026-09-14'):
    quotes=[json.loads(s) for s in (ROOT/'research/loop_runs/gap_register_2026-10-30/I_CFB_POSTED_ROWS.jsonl').open()]
    targets={str(q['game_id']) for q in quotes};actual_dates={str(g['event']):g['date'] for g in games}
    assert all(cutoff<datetime.fromisoformat(q['source_quote_at']).astimezone(PT).date().isoformat() for q in quotes)
    selected=[];ids=set()
    for g in games:
        eid=str(g['event'])
        if g['date']<cutoff:selected.append(g);ids.add(eid)
        elif eid in targets:
            gg=dict(g,date=cutoff);selected.append(gg);ids.add(eid)
    rows=[dict(r,date=cutoff) if str(r['event']) in targets else r for r in players if str(r['event']) in ids]
    result=builder(selected,rows,*args,emit_events=targets)
    # Box builder emits dictionaries, PBP builders emit DataFrames.
    import pandas as pd
    if not isinstance(result,pd.DataFrame):result=pd.DataFrame(result)
    result=result[result.event.isin(targets)].copy();result['date']=result.event.map(actual_dates)
    for column in ['feature_max_date','pbp_asof','specific_asof']:
        if column in result:assert (result[column].dropna()<cutoff).all()
    return result
