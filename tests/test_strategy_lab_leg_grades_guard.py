"""Bugs Dec 9 2026: old Strategy Lab scorers that treat rows without 'event' as orders must drop row_type=='leg_grades'
(350 such rows since Dec 8 9:56 PM PT; they carry stake/pnl and would double the order rows: 285 -> 635)."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ['exp67_idea104_whole_book_scoreboard.py', 'exp81_idea116_inplay.py',
         'exp130_idea166_win_autopsy.py', 'exp147_struct_build.py']
GUARD = "rows = [r for r in rows if r.get('row_type') != 'leg_grades']"


def test_guard_follows_load():
    for f in FILES:
        lines = (ROOT / 'research/strategy_lab' / f).read_text().splitlines()
        i = next(i for i, l in enumerate(lines) if "real_kalshi_combos.jsonl')) if l.strip()]" in l and l.startswith('rows ='))
        assert lines[i + 1].startswith(GUARD), f
        ast.parse('\n'.join(lines))


def test_guard_semantics():
    rows = [dict(ticker='A', stake=1), dict(row_type='leg_grades', ticker='A', stake=1), dict(event='settlement', ticker='A')]
    exec(GUARD, {}, ns := {'rows': rows})
    assert [r for r in ns['rows'] if 'event' not in r] == [dict(ticker='A', stake=1)]
