"""Exercise actual monitor using invented fixtures only; no data source access."""
import importlib.util
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
path = ROOT / 'scripts/daily_model_reliability_20261115.py'
source = path.read_text()
# Reconstruct the prior gate calculation in memory from git's committed parent,
# while preserving the active worktree's source guard; read code, never data.
import subprocess
old = subprocess.check_output(['git', 'show', '940711994:scripts/daily_model_reliability_20261115.py'], cwd=ROOT, text=True)
def load(name, text):
    module = types.ModuleType(name); module.__file__ = str(path)
    exec(compile(text, str(path), 'exec'), module.__dict__)
    return module
before, after = load('old_gate', old), load('new_gate', source)
from scripts.real_kalshi_leg_loader import game_of
params = {'leg_prob': {'nba|prop': {'w': .5}}}
def row(ticker, y, game, p=.8, ask=.4):
    return {'source':'real_kalshi', 'league':'nba', 'key':('R-JSONL',ticker,'yes'),
            'gate_placed_at':'2026-11-15T12:00:00-08:00', 'gate_start_utc':'2026-11-16T04:00:00Z',
            'gate_game_day':'2026-11-15', 'gate_in_game':False, 'p':p, 'gate_ask':ask,
            'y':y, 'game':game}
a='KXNBAPTS-26NOV15NYKBOSPLAYERA-20'; b='KXNBAPTS-26NOV15NYKBOSPLAYERB-20'; c='KXNBAPTS-26NOV15LALGSWPLAYERC-20'
cases = {
 'same game, player-specific keys': [row(a,1,game_of(a)),row(b,0,game_of(b))],
 'distinct games': [row(a,1,game_of(a)),row(c,0,game_of(c))],
 'missing game keys': [row(a,1,None),row(b,0,'unknown')],
 'empty pass group': [row(a,1,game_of(a),p=.2,ask=.9)],
}
for name, rows in cases.items():
    old_result = before.gate_pass_table(rows,params,draws=40)
    new_result = after.gate_pass_table(rows,params,draws=40)
    assert old_result['exclusions'] == new_result['exclusions']
    assert len(old_result['rows']) == len(new_result['rows'])
    for x,y in zip(old_result['rows'],new_result['rows']):
        assert all(x[k] == y[k] for k in x if k not in ('games','ev_ci95'))
        assert y['games'] == (None if y['n'] else 0) and y['ev_ci95'] is None
    print('PASS:',name)
try:
    after.require_seal_safe_sources()
except RuntimeError as e:
    assert 'disabled' in str(e)
    print('PASS: mixed-source guard refuses ingestion')
else:
    raise AssertionError('source guard did not raise')
