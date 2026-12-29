"""Same-universe selection drift: legs we bet vs model-rated (cal p >= .80) legs we did not bet, tips Dec 3-7. Run from repo root."""
import sys; sys.path.insert(0, 'research/edge_scout')
import pandas as pd, edge_lib as E
ft = E.ft_legs(); real = E.real_legs(); real = real[real.result.notna()].copy()
real = real[pd.to_numeric(real.ask, errors='coerce').notna()]
bet = set(zip(real.ticker, real.side)); ft['bet'] = [(a, b) in bet for a, b in zip(ft.ticker, ft.side)]
u = ft[(ft.cal_p >= .80) & (ft.tip_date >= '2026-12-03')]
for nm, m in (('bet, cal>=.80', u.bet), ('unbet cal>=.80', ~u.bet), ('unbet cal>=.80 & ask<=cal', (~u.bet) & (u.ask <= u.cal_p)), ('unbet cal>=.80 & cal-ask>=.02', (~u.bet) & (u.gap_cal >= .02))):
    print(nm, {k: round(float(v), 4) for k, v in E.stats(u.y[m], u.ask[m], u.fee[m], u.cluster[m]).items()})
