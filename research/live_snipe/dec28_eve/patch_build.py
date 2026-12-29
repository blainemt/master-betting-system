from pathlib import Path
p=Path("/workspace/master-betting/research/live_snipe/dec28_eve/build.py")
s=p.read_text()
s=s.replace('ms=pw.load_models(["2026-12-28"])','ms=pw.load_models([datetime(2026,12,28).date(),datetime(2026,12,29).date()])')
s=s.replace('elif st=="90B":target=.925\n    else:target=.93','elif st=="90B":target=.915\n    else:target=.92')
s=s.replace('target=tier*(1.55 if tier>=500 else 1.45)','target=tier*(1.45 if tier>=500 else 1.40)')
insert='''   same_tier=[l for ts in allsets.values() for l in ts[tier]]
   prev_groups={group(l) for l in same_tier}
   prev_players={player(l) for l in same_tier if player(l)}
   prev_game_counts=collections.Counter((l["sport"],l["game_key"]) for l in same_tier)
'''
s=s.replace("   def score(l):",insert+"   def score(l):")
s=s.replace("sc-=1.25*min(prior_players[player(l)],5)/2","sc-= (5.0 if player(l) in prev_players else 0)")
s=s.replace("sc-=2.4*min(prior_groups[gr],4)/2", "sc-= (8.0 if gr in prev_groups else 0)")
s=s.replace("sc-=.7*usage[k]","sc-=.15*usage[k]")
s=s.replace("sc-=.10*min(prior_games[gk],15)", "sc-=.12*min(prev_game_counts[gk],12)")
s=s.replace('if st=="90A":sc += 2.0 if today else 0','if st=="90A":sc += 1.5 if today else 0')
s=s.replace('elif st=="90B":sc += 2.0 if not today else 0','elif st=="90B":sc += 1.5 if not today else 0')
s=s.replace('game_limit=2 if tier<=100 else 3 if tier<=500 else 4','game_limit=3 if tier<=250 else 4')
s=s.replace('while sum(logs.values())<math.log(target):','while sum(logs.values())<math.log(target):')
# Prefer balance by leg counts rather than only probability contribution.
old='''    phases=sorted(("live","pregame"),key=lambda ph: (logs[ph]+.0001)/weights[0 if ph=="live" else 1])'''
new='''    phases=sorted(("live","pregame"),key=lambda ph: (sum(c["phase"]==ph for c in chosen)+.01)/weights[0 if ph=="live" else 1])'''
assert old in s
s=s.replace(old,new)
p.write_text(s)
