from pathlib import Path
p = Path('research/live_snipe/fast_parlay_placer.py')
s = p.read_text()
old = 'prior_use = _v2().prior_usage(args.real_bets_dir or (REPO_ROOT / "data" / "real_bets"), slate_date)'
assert s.count(old) == 1, s.count(old)
s = s.replace(old, 'prior_use = _v2().prior_usage(args.real_bets_dir or (REPO_ROOT / "data" / "real_bets"), slate_date,\n                                   ladder_label=getattr(args, "label", None))')
p.write_text(s)
print("ok")
