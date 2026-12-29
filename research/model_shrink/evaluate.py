"""Offline, read-only frozen-pick replay. No app initialization or network."""
import json
import math
import sqlite3
import sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import picks
from models.iterate import metrics, predict, promotion_gate
DEST = Path(__file__).parent


def candidate(v1):
    v = dict(version='model-shrink-r2', params=v1['params'], market_params={})
    for kind, base in v1['params'].items():
        for line in ('main', 'alt', 'unknown'):
            for history in ('low', 'established', 'unknown'):
                if line == 'main' or history == 'low':
                    v['market_params'][f'{kind}|{line}:{history}'] = dict(shrink=.95, w=base['w']/2)
    return v


def score(rows, version):
    rs = [dict(r, probability=predict(r, version)) for r in rows]
    m = metrics(rs, 'probability')
    high = [r for r in rs if r['probability'] >= .89]
    n = len(high); wins = sum(r['result'] == 'win' for r in high)
    interval = None
    if n:
        rate = wins/n; z = 1.95996398454; den = 1+z*z/n
        mid = (rate+z*z/(2*n))/den
        half = z*math.sqrt(rate*(1-rate)/n+z*z/(4*n*n))/den
        interval = [mid-half, mid+half]
    m['high89'] = dict(n=n, wins=wins, hit_rate=wins/n if n else None, wilson95=interval)
    return m


def snapshot_history(row):
    """Read frozen metadata only; never backfill from current history."""
    from models.history_metadata import FIELDS
    try:
        snapshot = json.loads(row.get('entry_snapshot_json') or '{}')
    except (ValueError, TypeError):
        snapshot = {}
    if not isinstance(snapshot, dict): snapshot = {}
    return {k: snapshot[k] for k in FIELDS if k in snapshot}


def main():
    registry = json.loads((ROOT/'data/iteration/registry.json').read_text())
    v1, v2 = [next(v for v in registry['versions'] if v['version'] == name) for name in ('v1', 'v2')]
    v = candidate(v1)
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as db:
        db.row_factory = sqlite3.Row
        source = db.execute("""SELECT p.*, e.start_utc AS event_start_utc FROM pick_log p JOIN events e USING(event_id)
            WHERE p.result IN ('win','loss') AND p.shown_at < e.start_utc
            AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' ORDER BY p.shown_at,p.id""").fetchall()
    unique = {}
    for rr in source:
        r = dict(rr)
        r.update(snapshot_history(r))
        r['start_utc'] = r['event_start_utc']
        if r['fair_prob'] is None: continue
        flags = json.loads(r['flags'] or '[]')
        shrink = next((float(f.split('=',1)[1]) for f in flags if f.startswith('calibration_shrink=')), .85)
        if not shrink: continue
        r['raw_fair'] = .5+(r['fair_prob']-.5)/shrink
        if not 0 <= r['raw_fair'] <= 1: continue
        unique.setdefault((r['event_id'], r['leg_key']), r)
    rows = list(unique.values())
    events = sorted({(r['start_utc'], r['event_id']) for r in rows})
    train_events = {e for t,e in events[:int(.75*len(events))]}
    held = [r for r in rows if r['event_id'] not in train_events]
    gate = promotion_gate(held, v1, v)
    baseline, proposed = score(held, v1), score(held, v)
    success = bool(gate['pass'] and len(held) >= 200 and proposed['log_loss'] < baseline['log_loss'])
    groups = {}
    for key in sorted({picks.shrink_bucket(r) for r in held}):
        rs = [r for r in held if picks.shrink_bucket(r) == key]
        groups[key] = dict(v1=score(rs,v1), candidate=score(rs,v))
    counts = {}
    for r in rows:
        date = datetime.fromisoformat(r['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        counts[date] = counts.get(date,0)+1
    oos = [r for r in rows if r['shown_at'] > v2['fit_window']['eval_end']]
    recheck = {}
    for name, rs in [('all_graded', rows), ('post_v2_eval', oos)]:
        recheck[name] = dict(v1=score(rs,v1), v2=score(rs,v2), gate=promotion_gate(rs,v1,v2))
    coverage = {h: sum(picks.shrink_bucket(r).endswith(':'+h) for r in rows)
                for h in ('low', 'established', 'unknown')}
    output = dict(history_coverage=coverage, candidate=v, status='eligible_for_review' if success else 'rejected_candidate',
                  promoted=False, reason=gate['reason'], baseline=baseline, proposed=proposed,
                  gate=gate, total_n=len(rows), heldout_n=len(held), train_events=len(train_events),
                  heldout_events=len(events)-len(train_events), by_game_date=counts, groups=groups,
                  history_note=f'Frozen history coverage: {coverage}. Unknown is never imputed. History retest waits for sufficient new graded freezes across >=2 dates.',
                  fair_note='Raw market recovered from calibration_shrink flag, default .85 when absent.',
                  v2_recheck=recheck)
    (DEST/'results.json').write_text(json.dumps(output,indent=2)+'\n')
    (DEST/'RESULTS.md').write_text(f'''# Shrink evaluation

Status: {output['status']}; not promoted. Current remains {registry['current']}.
Frozen preregistered policy; no evaluation tuning. Read-only snapshot of locally graded pregame picks.

{len(rows)} unique event/leg outcomes, {len(events)} games; development {len(train_events)} games,
held out {len(held)} legs / {len(events)-len(train_events)} games.
Game dates and counts: {json.dumps(counts, sort_keys=True)}.

Held-out v1 LL {baseline['log_loss']:.8f}; shrink LL {proposed['log_loss']:.8f}.
Paired clustered bootstrap: {gate}.

89%+ v1: {baseline['high89']}; candidate: {proposed['high89']}.
Full Brier, bins and main/alt/history subgroup results are in results.json.

History coverage: {output['history_note']}
Main means raw fair .40–.60, not a verified
DK standard line. Raw fair inversion assumes .85 when a shrink flag is missing.
Event clusters are disjoint across development and holdout. Limited dates and
correlated legs limit confidence; no live forecast or frozen pick was rewritten.
''')
    text = '# v2 recheck across all available graded nights\n\nCurrent already v1; no duplicate demotion performed.\n\n'
    text += 'Game-date leg counts: '+json.dumps(counts,sort_keys=True)+'\n\n'
    for name, result in recheck.items():
        text += f"{name}: n={result['v1']['n']}; v1 LL={result['v1']['log_loss']:.8f}; v2 LL={result['v2']['log_loss']:.8f}; {result['gate']}\n\n"
    text += 'All-graded includes original fit/eval observations and is descriptive. Post-v2-eval is the independent temporal check. Same deduplication, market inversion and game-cluster bootstrap as shrink replay. v2 is not promoted by this script.\n'
    (DEST/'V2_RECHECK.md').write_text(text)
    print(json.dumps({k:output[k] for k in ('status','reason','total_n','heldout_n','gate')}))

if __name__ == '__main__':
    main()
