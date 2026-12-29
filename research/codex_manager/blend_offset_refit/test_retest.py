"""Synthetic-only checks for retest.py. Generates fake legs in memory; reads no real outcomes and no tracker files."""
import numpy as np
import retest as T


def fake(train_games, test_games, model_informative, seed=0):
    rng = np.random.default_rng(seed); rows = []
    dates_tr = [f'2026-12-{d:02d}' for d in range(3, 12)]
    dates_te = ['2026-12-12', '2026-12-13', '2026-12-14']
    def add(g, date):
        base = rng.normal(0, 0.6)
        for i in range(30):
            z_ask = 1.4 + base + rng.normal(0, 0.3)
            ask = 1 / (1 + np.exp(-z_ask))
            z_true = z_ask + (rng.normal(0, 0.8) if model_informative else 0.0)
            z_model = z_true + rng.normal(0, 0.1) if model_informative else z_ask + rng.normal(0, 0.8)
            y = int(rng.random() < 1 / (1 + np.exp(-z_true)))
            rows.append(dict(ticker=f't{g}_{i}', side='no', sport='nba', game=f'g{g}', date=date, ask=ask,
                             model_p=1 / (1 + np.exp(-z_model)), p_pre=None, fee=0.01, y=float(y), gk=f'g{g}|{date}', key='under|nba'))
    for g in range(train_games):
        add(g, dates_tr[g % len(dates_tr)])
    for g in range(test_games):
        add(1000 + g, dates_te[g % len(dates_te)])
    return rows


def test_informative_model_passes():
    o = T.evaluate(fake(30, 15, True, seed=3))
    assert o['criteria']['b_pos_ci_excludes_0'] and o['criteria']['test_brier_beats_ask_ci_excludes_0']
    assert o['verdict'] == 'PASS_SHIP_CANDIDATE', o


def test_uninformative_model_fails():
    o = T.evaluate(fake(30, 15, False, seed=4))
    assert o['verdict'] == 'FAIL_NO_SHIP', o


def test_small_train_flagged():
    o = T.evaluate(fake(8, 15, True, seed=3))
    assert o['games_train'] < 15
    assert o['verdict'] in ('PASS_STAT_CRITERIA_BUT_TRAIN_LT_15_GAMES', 'FAIL_NO_SHIP')


def test_split_dates():
    o = T.evaluate(fake(20, 9, True, seed=5))
    assert max(o['train_dates']) <= '2026-12-11' and min(o['test_dates']) >= '2026-12-12'


def test_date_guard():
    assert T.RUN_NOT_BEFORE.isoformat() == '2026-12-13T00:00:00-08:00'
    assert T.date_graded({'legs': 100, 'graded': 90, 'pending': 10}) and not T.date_graded({'legs': 100, 'graded': 89, 'pending': 11})
    assert not T.date_graded(None)
