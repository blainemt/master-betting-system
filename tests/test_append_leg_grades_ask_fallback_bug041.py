"""Bugs BUG-041 Dec 11 2026: leg_grades counted p_cal == side_ask (cal_prob ask fallback) as model fields.
Dec 11 wave: 677 of 876 legs 'with model fields' but only 61 had a model_p."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / 'scripts/results_grading/append_leg_grades.py'


def load():
    src = P.read_text()
    ns = {}
    start = src.index('def num(v):'); end = src.index('def join_model', start)
    exec(src[start:end], ns)
    return ns, src


def test_helpers():
    ns, src = load()
    f, h = ns['p_cal_is_ask'], ns['has_model_fields']
    assert f({'p_cal': 0.89, 'side_ask': 0.89}) is True
    assert f({'p_cal': 0.80, 'side_ask': 0.89}) is False
    assert f({'p_cal': None, 'side_ask': 0.89}) is False
    assert h({'p_cal': 0.89, 'side_ask': 0.89}) is False  # ask fallback only
    assert h({'p_cal': 0.80, 'side_ask': 0.89}) is True
    assert h({'model_p': 0.9, 'p_cal': 0.89, 'side_ask': 0.89}) is True
    assert "leg['p_cal_ask_fallback'] = leg['p_cal']" in src
    assert "'n_legs_with_model_p': n_model_p" in src


def test_dec11_rows_recount():
    ns, _ = load()
    h = ns['has_model_fields']
    path = ROOT / 'data/real_kalshi_combos.jsonl'
    if not path.exists():
        return
    rows = [json.loads(l) for l in path.open() if '"leg_grades"' in l]
    rows = [r for r in rows if r.get('row_type') == 'leg_grades' and str(r.get('ref_id', '')).startswith('dec11_')]
    if not rows:
        return
    legs = [l for r in rows for l in r['legs']]
    old = sum(1 for l in legs if any(l.get(k) is not None for k in ('model_p', 'p_adj', 'cal_use', 'p_cal')))
    new = sum(1 for l in legs if h(l))
    assert new < old
    assert new == sum(1 for l in legs if l.get('model_p') is not None or l.get('p_adj') is not None or l.get('cal_use') is not None
                      or (l.get('p_cal') is not None and not ns['p_cal_is_ask'](l)))
