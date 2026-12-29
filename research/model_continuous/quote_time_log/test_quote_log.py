"""Plumbing tests with SYNTHETIC data only (no real outcomes are scored here; respects the look ledger)."""
import numpy as np, pandas as pd, tempfile, json
from pathlib import Path
import score_quote_log as S


def synth(n_games=120, seed=1):
    rng = np.random.default_rng(seed); rows = []
    for g in range(n_games):
        day = f'2026-12-{1 + g % 20:02d}'
        for k in range(5):
            true_p = rng.uniform(0.2, 0.9)
            y = float(rng.random() < true_p)
            ask = float(np.clip(true_p + rng.normal(0, 0.08), 0.02, 0.98))   # noisy market
            model = float(np.clip(true_p + rng.normal(0, 0.03), 0.01, 0.99))  # sharper model
            for snap, mtt in (('a', 120.0), ('b', 33.0), ('c', 8.0)):
                a2 = ask if snap == 'b' else float(np.clip(ask + rng.normal(0, .05), .02, .98))
                rows.append(dict(snapshot_id=snap, snapshot_ts_utc=f'{day}T{snap}', sport='NBA', market_type='prop_points' if k else 'moneyline',
                                 event_ticker=f'E{g}', game_key=f'NBA|G{g}', ticker=f'T{g}_{k}', side='yes', pregame=True, minutes_to_tip=mtt,
                                 ask=a2, ask_valid=True, bid=a2 - .02, mid=a2 - .01, model_p=model, saturated=False, model_age_min=10.0,
                                 game_date_pt=day, game_start_utc='2026-11-01T00:00:00+00:00', main_line_rank=1.0, _y=y))
    return pd.DataFrame(rows)


def test_selection_and_scoring():
    df = synth()
    sel = S.select_quotes(df, 30.0)
    assert sel.ticker.is_unique and set(sel.minutes_to_tip) == {33.0}      # closest to 30, (ticker, side) unique
    sel = sel.assign(y=sel._y, outcome_state='graded')
    row = S.summarize(sel, 'x')
    L = S.row_losses(sel)
    assert abs(row['bm'] - L.bm.mean()) < 1e-4 and abs(row['ba'] - L.ba.mean()) < 1e-4
    assert row['n'] == len(sel) and row['n_games'] == 120
    assert row['dB_lo'] <= row['dB'] <= row['dB_hi']
    assert row['dB'] < 0 and row['dB_hi'] < 0       # synthetic model is sharper than the market by construction
    assert 'TOO SHORT' not in row['flag']
    # determinism (seed 20261203)
    assert S.summarize(sel, 'x')['dB_lo'] == row['dB_lo']
    # n_ask = 0 -> non-evidence
    assert 'NON-EVIDENCE' in S.summarize(sel.iloc[0:0], 'e')['flag']
    rel = S.reliability(sel)
    assert rel.n.sum() == len(sel)


def test_started_or_late_rows_never_selected():
    df = synth(5)
    df.loc[df.snapshot_id == 'b', 'minutes_to_tip'] = -3.0     # "after tip" rows must be dropped
    sel = S.select_quotes(df, 30.0)
    assert (sel.minutes_to_tip > 0).all() and set(sel.snapshot_id) <= {'a', 'c'}


def test_end_to_end_with_results_file(tmp_path):
    df = synth(40); logd = tmp_path / 'log'; logd.mkdir()
    for sid, g in df.groupby('snapshot_id'):
        g.drop(columns='_y').to_parquet(logd / f'snap_{sid}.parquet')
    y = df[df.snapshot_id == 'b'].drop_duplicates('ticker').set_index('ticker')._y
    rp = tmp_path / 'res.jsonl'
    with open(rp, 'w') as f:
        for i, (t, v) in enumerate(y.items()):
            f.write(json.dumps(dict(ticker=t, status='finalized', result=('yes' if v else 'no') if i % 25 else 'scalar')) + '\n')
    acct, tabs = S.run(str(logd), 30.0, str(rp), False, str(tmp_path / 'out'))
    assert acct['outcome_void_or_scalar'] > 0 and acct['scorable_rows'] > 100
    assert 'ALL main lines' in set(tabs['main_lines_only'].group)
