#!/usr/bin/env python3
"""Test a proposed diff in memory, using fictional rows only; no input datasets."""
import difflib, importlib, json, sys, types
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
path = ROOT / 'scripts/daily_model_reliability_20261115.py'
original = path.read_text()
start = original.index('        by_game = defaultdict(list)\n', original.index('def gate_pass_table'))
end = original.index('        result.append(dict(week=week', start)
replacement = '''        # Ticker-derived suffixes are not validated physical-game identifiers.\n        # Do not claim a game count or independent-game interval until a\n        # separately validated physical-game join has been implemented.\n        ci = None\n'''
proposed = original[:start] + replacement + original[end:]
proposed = proposed.replace("selection=selection, n=0, wins=0, games=0,", "selection=selection, n=0, wins=0, games=None,", 1)
proposed = proposed.replace("            games=len(by_game), hit=wins/n,", "            games=None, hit=wins/n,", 1)
assert proposed != original and 'games=len(by_game)' not in proposed[proposed.index('def gate_pass_table'):proposed.index('\ndef main():')]
diff = ''.join(difflib.unified_diff(original.splitlines(True), proposed.splitlines(True), fromfile='a/scripts/daily_model_reliability_20261115.py', tofile='b/scripts/daily_model_reliability_20261115.py'))
(Path(__file__).parent / 'proposed_guard.patch').write_text(diff)
module = types.ModuleType('round1013_proposed_monitor')
module.__file__ = str(path)
exec(compile(proposed, str(path), 'exec'), module.__dict__)
old = importlib.import_module('scripts.daily_model_reliability_20261115')
loader = importlib.import_module('scripts.real_kalshi_leg_loader')
params = {'leg_prob': {'nba|prop': {'w': .5}}}

def row(ticker, y, p=.8, ask=.4, game=None):
    return {'source':'real_kalshi', 'league':'nba', 'key':('R-JSONL',ticker,'yes'),
            'gate_placed_at':'2026-11-15T12:00:00-08:00', 'gate_start_utc':'2026-11-16T04:00:00Z',
            'gate_game_day':'2026-11-15', 'gate_in_game':False, 'p':p, 'gate_ask':ask,
            'y':y, 'game':game}

a='KXNBAPTS-26NOV15NYKBOSPLAYERA-20'
b='KXNBAPTS-26NOV15NYKBOSPLAYERB-20'
c='KXNBAPTS-26NOV15LALGSWPLAYERC-20'
fixtures = {
 'one_physical_game_two_ticker_keys': [row(a,1,game=loader.game_of(a)),row(b,0,game=loader.game_of(b))],
 'two_distinct_games': [row(a,1,game=loader.game_of(a)),row(c,0,game=loader.game_of(c))],
 'unknown_game': [row(a,1,game=None),row(b,0,game='unknown')],
 'empty_pass': [row(a,1,p=.2,ask=.9,game=loader.game_of(a))],
}
results={}
for name, rows in fixtures.items():
    before=old.gate_pass_table(rows,params,draws=40)
    after=module.gate_pass_table(rows,params,draws=40)
    assert before['exclusions']==after['exclusions'] and len(before['rows'])==len(after['rows'])
    for x,y in zip(before['rows'],after['rows']):
        assert all(x[k]==y[k] for k in x if k not in ('games','ev_ci95'))
        assert y['games'] is None and y['ev_ci95'] is None
    results[name]={'rows':len(after['rows']),'point_estimates_preserved':True,'games_suppressed':True,'intervals_suppressed':True}
assert any(x['n']==0 and x['selection']=='pass' for x in module.gate_pass_table(fixtures['empty_pass'],params,draws=40)['rows'])
for target in (old,module):
    try: target.require_seal_safe_sources()
    except RuntimeError as e: assert 'disabled' in str(e)
    else: raise AssertionError('seal guard did not raise')
assert original[original.index('def main():'):] == proposed[proposed.index('def main():'):]
print(json.dumps({'scope':'fictional fixtures only; no outcome or data access', 'cases':results,'seal_guard_preserved':True,'main_unchanged':True},indent=2))
