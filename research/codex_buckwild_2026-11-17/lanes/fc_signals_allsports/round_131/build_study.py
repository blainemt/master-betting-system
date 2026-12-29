from pathlib import Path
p=Path(__file__).resolve().parent
src=(p.parent/'round_128'/'study.py').read_text()
src=src.replace('round_128\'','round_131\'')
src=src.replace("SOURCE = ROOT / 'research/codex_buckwild_2026-11-17/lanes/offfeed_edges/round_30/nhl_team_games.csv'", "SOURCE = OUT / 'source_slice.csv'")
src=src.replace("'away_sog':shots[1],", "'away_sog':shots[1],")
src=src.replace("rate_home[(old['season'],old['away'])].append((old['away_sog'],old['away_attempts']))", "rate_home[(old['season'],old['away'])].append((old['away_sog'],old['away_attempts'])); home_shots[(old['season'],old['home'])].append(old['away_sog'])")
src=src.replace("last={}\nbyday", "last={}; home_shots=defaultdict(lambda:deque(maxlen=20))\nbyday")
start=src.index('        bref=sum(x[0] for x in rate_league)')
end=src.index("        scored.append(",start)
src=src[:start]+'''        ref=sum(x[0] for x in rate_league)/len(rate_league)
        a=max(-1.,min(1.,(sum(v[0] for v in bhist)/len(bhist)-ref)/10.))
        home_sog=home_shots[(g['season'],g['home'])]
        d=max(-1.,min(1.,(sum(home_sog)/len(home_sog)-ref)/10.))
        s=a*d
        A=(sum(ah)+10*L)/(len(ah)+10); D=(sum(hh)+10*L)/(len(hh)+10)
        mu=max(.5,min(7,A*D/L+.15*a+.15*d))
''' +src[end:]
src=src.replace('mu+s)', 'mu+.15*s)').replace('mu-s)', 'mu-.15*s)')
src=src.replace('128128','131131')
src=src.replace("sum(r['s']!=0 for r in rows)>=20","sum(r['s']!=0 for r in rows)>=30")
src=src.replace('Fixed round-128 historical replay','Fixed round-131 historical replay')
(p/'study.py').write_text(src)
