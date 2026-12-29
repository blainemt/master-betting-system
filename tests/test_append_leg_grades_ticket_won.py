"""Bugs Dec 9 2026: leg_grades ticket_result is the market result; for single-market NO tickets 'yes' means LOST
(6 of 350 rows: 5 'yes' with a missed leg, 1 'no' with all legs hit). New rows carry ticket_won from leg outcomes."""
import importlib.util
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'scripts/results_grading/append_leg_grades.py'


def load():
    src = P.read_text()
    ns = {}
    start = src.index('def ticket_won(cnt):'); end = src.index('\n\n\n', start)
    exec(src[start:end], ns)
    return ns['ticket_won'], src


def test_ticket_won():
    f, src = load()
    assert f({'hit': 1, 'miss': 0, 'void': 0, 'unfinalized': 0}) is True
    assert f({'hit': 0, 'miss': 1, 'void': 0, 'unfinalized': 0}) is False  # NO single, market result 'yes'
    assert f({'hit': 3, 'miss': 1, 'unfinalized': 1}) is None
    assert f({'hit': 2, 'void': 1, 'miss': 0, 'unfinalized': 0}) is True
    assert f({'void': 1}) is None
    assert "'ticket_won': ticket_won(cnt)" in src
