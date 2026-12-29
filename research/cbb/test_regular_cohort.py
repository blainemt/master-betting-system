"""Offline checks for the regular-season (non-early) CBB cohort vs Blindspots pass 55 table."""
import math
from research.cbb.regular_cohort import regular_table, bucket_obs

# (kind, bucket, ne_n, ne_pred, ne_obs) from the Blindspots report
EXPECTED = [
    ('synthetic_alt_spread', '70%-75%', 2314, 0.725, 0.627),
    ('synthetic_alt_spread', '75%-80%', 2207, 0.774, 0.681),
    ('synthetic_alt_spread', '80%-85%', 1947, 0.825, 0.734),
    ('synthetic_alt_spread', '85%-90%', 1838, 0.875, 0.792),
    ('synthetic_alt_spread', '90%-95%', 1685, 0.925, 0.866),
    ('moneyline', '80%-85%', 951, 0.825, 0.761),
    ('moneyline', '85%-90%', 932, 0.875, 0.814),
    ('synthetic_alt_total', '80%-85%', 6359, 0.826, 0.822),
]


def test_report_table():
    t = regular_table()
    for kind, bucket, n, pred, obs in EXPECTED:
        row = t[(t.kind == kind) & (t.bucket == bucket)].iloc[0]
        assert abs(row.n - n) < 1, (kind, bucket, row.n, n)
        assert abs(row.predicted - pred) < 0.001, (kind, bucket, row.predicted, pred)
        assert abs(row.observed - obs) < 0.001, (kind, bucket, row.observed, obs)


def test_bucket_obs_midpoints():
    # 0.82 sits in 80-85; regular alt-spread observed is ~.734, not the 'all' .794
    obs, n = bucket_obs('synthetic_alt_spread', 0.82)
    assert abs(obs - 0.734) < 0.001, obs
    assert abs(n - 1947) < 1, n
    obs_t, _ = bucket_obs('synthetic_alt_total', 0.82)
    assert abs(obs_t - 0.822) < 0.001, obs_t
    assert bucket_obs('synthetic_alt_spread', -1)[0] is None


if __name__ == '__main__':
    test_report_table()
    test_bucket_obs_midpoints()
    print('ok', len(EXPECTED), 'rows')
