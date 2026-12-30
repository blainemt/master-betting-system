from pathlib import Path
R=Path('/workspace/master-betting/research/freebuff_runs')
p=R/'fbq925_env_pretip_bid_momentum_entry_continuation.py'
s=p.read_text()
s2=s.replace('DATE_MIN, DATE_MAX = "2026-12-03", "2026-12-27"','DATE_MIN, DATE_MAX = "2026-12-03", "2026-12-26"  # GB-198: Dec 27+ is the sealed holdout')
s2=s2.replace('TEST_MIN, TEST_MAX = "2026-12-11", "2026-12-27"','TEST_MIN, TEST_MAX = "2026-12-11", "2026-12-26"  # GB-198: Dec 27+ is the sealed holdout')
assert s2!=s and s2.count('2026-12-26"  # GB-198')==2
p.write_text(s2); print('fbq925 capped')
p=R/'fbq889_ml_conformal_abstention_coverage_roi_curve.py'
s=p.read_text()
n=s.count('"2026-12-27"')
s2=s.replace('test_end = min(latest_settled, "2026-12-27")','test_end = min(latest_settled, "2026-12-26")  # GB-198: Dec 27+ is the sealed holdout')
s2=s2.replace('return res, (latest_settled or "2026-12-27")','return res, (latest_settled or "2026-12-26")  # GB-198: sealed holdout starts Dec 27')
print('fbq889 occurrences of 2026-12-27:', n, 'remaining:', s2.count('"2026-12-27"'))
p.write_text(s2)
