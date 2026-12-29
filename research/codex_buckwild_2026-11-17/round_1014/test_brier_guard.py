#!/usr/bin/env python3
"""Fictional inputs only; neither sources nor market outcomes are loaded."""
import difflib
import importlib
import json
from pathlib import Path
import sys
import types

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root))
path = root / 'scripts/real_kalshi_leg_loader.py'
source = path.read_text()
old = importlib.import_module('scripts.real_kalshi_leg_loader')
a, b, c = ('KXNBAPTS-26NOV15NYKBOSPLAYERA-20',
           'KXNBAPTS-26NOV15NYKBOSPLAYERB-20',
           'KXNBAPTS-26NOV15LALGSWPLAYERC-20')

def row(ticker, hit, game):
    return {'ticker': ticker, 'hit': hit, 'game': game, 'ticket': 'fiction',
            'p': .8, 'price_used': .5}

fixtures = {
    'one_physical_two_suffixes': [row(a, 1, old.game_of(a)), row(b, 0, old.game_of(b))],
    'one_physical_shared_key': [row(a, 1, 'fiction-game-1'), row(b, 0, 'fiction-game-1')],
    'two_distinct_games': [row(a, 1, 'fiction-game-1'), row(c, 0, 'fiction-game-2')],
    'missing_game_keys': [row(a, 1, None), row(b, 0, None)],
    'empty': [],
}
needle = '    ci = game_clustered_mean_ci(recs, "bd", seed=seed, draws=draws)\n'
assert source.count(needle) == 1
proposed = source.replace(needle, '    # Ticker-derived identifiers have not been validated as physical games.\n    ci = None\n')
needle = '        "games": len({r.get("game") for r in recs}),\n'
assert proposed.count(needle) == 1
proposed = proposed.replace(needle, '        "games": None,  # Unknown until physical game identity is validated.\n')
start = proposed.index('    lo, hi = stats["ci"] if stats["ci"] else (None, None)', proposed.index('def format_brier_report'))
end = proposed.index('\n\n\ndef report_brier_windows', start)
proposed = proposed[:start] + '''    return (
        f"{label}: n={stats['n']:,} legs, physical games unknown, {stats['tickets']} tickets; "
        f"Brier(model)={stats['brier_model']:.4f} vs Brier(price)={stats['brier_price']:.4f}; "
        f"model − price = {stats['diff']:+.4f}, game-clustered 95% CI unavailable "
        "(physical-game identifiers not validated)"
    )''' + proposed[end:]
assert source[source.index('def report_brier_windows'):] == proposed[proposed.index('def report_brier_windows'):]
module = types.ModuleType('fictional_guard_loader')
module.__file__ = str(path)
exec(compile(proposed, str(path), 'exec'), module.__dict__)
results = {}
for name, rows in fixtures.items():
    before = old.brier_model_vs_price(rows, seed=1014, draws=2000)
    after = module.brier_model_vs_price(rows, seed=1014, draws=2000)
    assert all(before[k] == after[k] for k in before if k not in ('games', 'ci'))
    if rows:
        assert after['games'] is None and after['ci'] is None
        assert 'CI unavailable' in module.format_brier_report(after, name)
    else:
        assert before == after and 'n=0' in module.format_brier_report(after, name)
    results[name] = {'input': rows, 'original': before, 'proposed': after,
                     'proposed_text': module.format_brier_report(after, name)}
assert results['one_physical_two_suffixes']['original']['games'] == 2
assert results['one_physical_two_suffixes']['original']['ci'] is not None
assert results['one_physical_shared_key']['original']['games'] == 1
assert results['one_physical_shared_key']['original']['ci'] is not None
assert results['missing_game_keys']['original']['games'] == 1
assert results['missing_game_keys']['original']['ci'] is not None
patch = ''.join(difflib.unified_diff(source.splitlines(True), proposed.splitlines(True),
                                    fromfile='a/scripts/real_kalshi_leg_loader.py',
                                    tofile='b/scripts/real_kalshi_leg_loader.py'))
(Path(__file__).parent / 'proposed_brier_guard.patch').write_text(patch)
(Path(__file__).parent / 'results.json').write_text(json.dumps({'scope': 'fictional inputs only',
    'seed': 1014, 'draws': 2000, 'fixtures': results}, indent=2) + '\n')
print(json.dumps({k: {'original_games': v['original']['games'], 'original_ci': v['original']['ci'],
                      'proposed_games': v['proposed']['games'], 'proposed_ci': v['proposed']['ci']}
                  for k,v in results.items()}, indent=2))
