"""Oct 28 PT post-mortem: Less board (81), Blaine's Dabble Less slip (16), Kalshi soft stacks. Root-cause rules documented in POSTMORTEM.md."""
import json, sqlite3, sys
sys.path.insert(0, '/workspace/master-betting')
from boxlib import games, nba_expected, norm_name
from dataset import load as load_all
import scripts.fit_cal_blend as fc
G = games(); TONIGHT = set(G)
c = sqlite3.connect('file:/workspace/master-betting/data/master.db?mode=ro', uri=True); c.row_factory = sqlite3.Row
# walk-forward calibrator: trained only on slates before Oct 28
P_wf = fc.fit([r for r in fc.load() if r['slate'] < '2026-10-28'])
QUAL = {'nba · assists', 'nba · threes'}
def mk(r): return f"{r['league']} · {r['market'].removeprefix('PROP:player_').replace('_', ' ')}"
def classify(row, box, exp, game):
    side = row['selection']; gap = None if row.get('mnv') is None else row['model_prob'] - row['mnv']
    mins = box.get('min') if box else None
    if box is None or box.get('dnp'): return 'injury/lineup', 'no box line / DNP'
    if exp and mins is not None:
        ratio = mins / exp['emin'] if exp['emin'] else 1
        if ratio < .5: return 'injury/lineup', f"{mins:.0f} min vs {exp['emin']:.1f} expected (left early / role cut)"
        if side == 'under' and (ratio >= 1.15 or 'OT' in game['status']): return 'variance/minutes/TOI', f"{mins:.0f} min vs {exp['emin']:.1f} expected{' (OT)' if 'OT' in game['status'] else ''}"
        if side == 'over' and ratio <= .85: return ('variance/minutes/TOI' if game['margin'] < 20 else 'game script/blowout'), f"{mins:.0f} min vs {exp['emin']:.1f} exp, margin {game['margin']}"
    if row['league'] == 'nhl' and mk(row) not in QUAL and side == 'under' and row['market'] in ('PROP:player_shots_on_goal', 'PROP:player_points'):
        if gap is not None and gap >= .15: return 'market qualification', f"unqualified NHL market; Model {row['model_prob']:.0%} vs no-vig {row['mnv']:.0%}"
    if gap is not None and gap >= .15: return 'model bias', f"Model {row['model_prob']:.0%} vs no-vig {row['mnv']:.0%} (+{gap*100:.0f}); market was right"
    if row.get('close_fair') is not None and row.get('fair_prob') is not None and row['fair_prob'] - row['close_fair'] >= .05:
        return 'stale line', f"no-vig moved {row['fair_prob']:.0%}→{row['close_fair']:.0%} before tip"
    return 'plain noise', 'normal minutes, small gap'
def enrich(row):
    row = dict(row); row['mnv'] = row.get('market_nv') if row.get('market_nv') is not None else row.get('fair_prob')
    g = G.get(str(row['event_id'])); box = g['players'].get(norm_name(row['player'])) if g else None
    exp = nba_expected(row['player'], TONIGHT) if row['league'] == 'nba' else None
    pr = c.execute('SELECT result, actual, close_fair FROM pick_log WHERE id=?', (row['id'],)).fetchone()
    row['result'] = pr['result'] if pr else None; row['actual'] = pr['actual'] if pr else None; row['close_fair'] = pr['close_fair'] if pr else None
    row['cal_wf'] = fc.apply(P_wf, dict(side=row['selection'], league=row['league'], p=row['model_prob'], m=row['mnv']))
    row['minutes'] = (box or {}).get('min') or (box or {}).get('toi'); row['exp_min'] = exp and round(exp['emin'], 1); row['margin'] = g and g['margin']
    row['cause'], row['why'] = classify(row, box, exp, g) if row['result'] == 'loss' else (None, None)
    return row
out = {}
board = json.load(open('/workspace/master-betting/data/lists/unders_2026-10-28.json'))['rows']
out['less_board'] = [enrich(dict(r, model_prob=r['hit_prob'])) for r in board]
slip_ids = [66131, 66110, 66099, 66097, 66109, 66108, 66122, 65833, 55306, 66429, 67828, 67811, 67822, 67814, 67565, 67531]
out['dabble_slip'] = [enrich(dict(r)) for r in c.execute(f"SELECT * FROM pick_log WHERE id IN ({','.join(map(str, slip_ids))})")]
keep = ('player', 'league', 'market', 'selection', 'line', 'model_prob', 'mnv', 'cal_wf', 'result', 'actual', 'minutes', 'exp_min', 'margin', 'cause', 'why', 'id', 'event_id')
out = {k: [{kk: r.get(kk) for kk in keep} for r in v] for k, v in out.items()}
json.dump(out, open('postmortem_rows.json', 'w'), indent=1)
from collections import Counter
for k, v in out.items():
    g = [r for r in v if r['result'] in ('win', 'loss')]
    print(k, len(v), Counter(r['result'] for r in v), 'mean model %.3f cal_wf %.3f hit %.3f' % (sum(r['model_prob'] for r in g) / len(g), sum(r['cal_wf'] for r in g) / len(g), sum(r['result'] == 'win' for r in g) / len(g)))
    print('  causes', Counter(r['cause'] for r in v if r['cause']))
    for lo, hi in ((0, .7), (.7, .8), (.8, .9), (.9, 1.01)):
        b = [r for r in g if lo <= r['model_prob'] < hi]
        if b: print('   model %.0f-%.0f n%d hit %.3f mean %.3f cal %.3f' % (lo * 100, hi * 100, len(b), sum(r['result'] == 'win' for r in b) / len(b), sum(r['model_prob'] for r in b) / len(b), sum(r['cal_wf'] for r in b) / len(b)))
