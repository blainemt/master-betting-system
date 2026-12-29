"""Integrity tests live in the task-owned module; no source database mutations."""
import numpy as np
import pandas as pd
import pytest
from scipy.stats import poisson
from models.accuracy.audit import metrics, chronological, conditional, gate, beta_fit, experiments


def test_endpoint_probabilities_have_finite_loss_and_complete_buckets():
    m = metrics([0, 1, 0, 1], [0, 1, 1, 0])
    assert m['brier'] == .5
    assert np.isfinite(m['log_loss'])
    assert sum(b['n'] for b in m['reliability']) == 4
    assert m['reliability'][-1]['bucket'] == 9


@pytest.mark.parametrize('y,p', [([1], [float('nan')]), ([2], [.5]), ([1], [1.1]), ([1], [])])
def test_invalid_metrics_rejected(y, p):
    with pytest.raises(ValueError):
        metrics(y, p)


def test_split_never_shares_dates():
    d = pd.DataFrame({'date': np.repeat(pd.date_range('2020-01-01', periods=10).strftime('%Y-%m-%d'), 3)})
    tr, va, te = chronological(d)
    assert len(tr) == 18 and len(va) == len(te) == 6
    assert tr.date.max() < va.date.min() < te.date.min()
    assert len(tr)+len(va)+len(te) == len(d)


def test_integer_strike_excludes_push_atom():
    dist = poisson(2)
    expected = dist.sf(2)/(1-dist.pmf(2))
    assert conditional(dist, np.array([2.]))[0] == pytest.approx(expected)
    assert conditional(dist, np.array([2.5]))[0] == pytest.approx(dist.sf(2))


def test_zero_inflation_allocation_at_zero_strike():
    dist = poisson(2)
    # Strict over zero wins only in the positive component; zero is a push.
    assert conditional(dist, np.array([0.]), .3)[0] == pytest.approx(1.)
    assert conditional(dist, np.array([.5]), .3)[0] == pytest.approx(.7*dist.sf(0))


def test_improvement_must_include_reliability():
    before = dict(n=100, brier=.3, log_loss=.8, ece=.1,
                  reliability=[dict(bucket=5, gap=.1)])
    after = dict(n=100, brier=.2, log_loss=.7, ece=.09,
                 reliability=[dict(bucket=5, gap=.09)])
    assert gate(before, after)
    assert not gate(before, dict(after, log_loss=.81))
    assert not gate(before, dict(after, reliability=[dict(bucket=5, gap=.11)]))
    assert not gate(before, dict(after, reliability=[dict(bucket=6, gap=.01)]))


def test_beta_preserves_order_and_probability_bounds():
    p = np.linspace(.01, .99, 400)
    y = (np.arange(400)%3 == 0).astype(float)
    pred = beta_fit(p, y)(p)
    assert np.all(np.diff(pred) >= -1e-12)
    assert np.all((pred >= 0) & (pred <= 1))


def test_test_labels_cannot_change_candidate_selection():
    rng = np.random.default_rng(15)
    p = rng.uniform(.1, .9, 1200)
    d = pd.DataFrame({'date': pd.date_range('2020-01-01', periods=1200).strftime('%Y-%m-%d'),
                      'p': p, 'y': rng.binomial(1, p), 'market_p': .5*p+.25})
    first = experiments(d)
    cutoff = first['split']['test']['dates'][0]
    altered = d.copy()
    ix = altered.date >= cutoff
    altered.loc[ix, 'y'] = 1-altered.loc[ix, 'y']
    second = experiments(altered)
    assert first['chosen'] == second['chosen']
    for k in first['candidates']:
        assert first['candidates'][k]['validation'] == second['candidates'][k]['validation']
    assert not first['shipped'] and not second['shipped']


def test_minimum_sample_guard():
    d = pd.DataFrame({'date': pd.date_range('2020-01-01', periods=10).strftime('%Y-%m-%d'), 'p': .5, 'y': [0, 1]*5})
    assert experiments(d)['status'] == 'minimum N/class guard failed'


def test_frozen_join_dedup_and_void_exclusion(tmp_path, monkeypatch):
    import sqlite3
    import models.accuracy.audit as audit
    (tmp_path/'data').mkdir()
    path = tmp_path/'data/master.db'
    c = sqlite3.connect(path)
    c.execute('CREATE TABLE events(event_id TEXT,start_utc TEXT)')
    c.execute("INSERT INTO events VALUES('e','2020-01-01T12:00:00+00:00')")
    columns = ['id INTEGER', 'shown_at TEXT', 'league TEXT', 'event_id TEXT', 'player TEXT',
               'market TEXT', 'selection TEXT', 'line REAL', 'venue TEXT', 'venue_implied REAL',
               'model_prob REAL', 'blended_prob REAL', 'market_nv REAL', 'result TEXT',
               'start_utc TEXT', 'model_version TEXT', 'flags TEXT']
    c.execute('CREATE TABLE pick_log('+','.join(columns)+')')
    rows = [
        (1, '2020-01-01T13:00:00+00:00', 'nba', 'e', 'A', 'points', 'over', 10.5, 'book', .5, .6, .55, .5, 'win', None, 'v1', '[]'),
        (2, '2020-01-01T14:00:00+00:00', 'nba', 'e', 'A', 'points', 'over', 10.5, 'book', .5, .9, .55, .5, 'win', None, 'v1', '[]'),
        (3, '2020-01-01T11:00:00+00:00', 'nba', 'e', 'B', 'points', 'over', 10.5, 'book', .5, .6, .55, .5, 'void', None, 'v1', '[]')]
    c.executemany('INSERT INTO pick_log VALUES('+','.join('?' for _ in columns)+')', rows)
    c.execute('CREATE TABLE list_grades(result TEXT)')
    c.execute('CREATE TABLE list_row_voids(reason TEXT)')
    c.execute('CREATE TABLE ticket_log(result TEXT)')
    c.commit()
    c.close()
    before = path.read_bytes()
    monkeypatch.setattr(audit, 'ROOT', tmp_path)
    out = audit.frozen_picks()
    assert out['raw_n'] == 3 and out['deduplicated_n'] == 2
    assert out['binary_scored_n'] == 1 and out['result_counts']['void'] == 1
    assert out['timing']['captured_after_start_n'] == 1
    assert out['verified_pregame_n'] == 0
    assert out['overall']['brier'] == pytest.approx(.16)
    assert path.read_bytes() == before
