from pathlib import Path
p=Path(__file__).resolve().parent
root=p.parents[2]
s=(root/'round_754/study.py').read_text().split('d=pd.DataFrame(rows);assert')[0]
def replace(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
replace('P=Path(__file__).resolve().parent;R=P.parent','P=Path(__file__).resolve().parent;R=P.parents[2]')
replace("assert subprocess.check_output(['git','show','07733eb52687e52a68429b81b41a50e97151a7f9:research/codex_buckwild_2026-11-17/round_754/PREREG.md'])==(P/'PREREG.md').read_bytes()", "assert subprocess.check_output(['git','show','966585868:research/codex_buckwild_2026-11-17/lanes/nba_human/round_135/PREREG.md'])==(P/'PREREG.md').read_bytes()")
replace("archive=R/'lanes/nba_human/round_52/results.json';counts=Counter();rows=[]", "manifest={v['season']:v['sha256'] for v in json.loads((R/'lanes/nba_sims/round_50/sources.json').read_text())}; counts=Counter();rows=[];hashes={}")
replace(" d=pd.read_parquet(path,columns=", " hashes[season]=hashlib.sha256(path.read_bytes()).hexdigest();assert hashes[season]==manifest[season]\n d=pd.read_parquet(path,columns=")
replace("b=int(days==1); travel=distance(h[-1]['venue'],g['home'])/1000; ot=int(h[-1]['minutes']>252.5); return np.mean([v['margin'] for v in h]),b,travel,ot,ot*b*travel", "b=int(days==1); travel=distance(h[-1]['venue'],g['home'])/1000; shift=zone(h[-1]['venue'],g['home'],day); streak=0\n    for v in reversed(h):\n     if not v['away']:break\n     streak+=1\n    return np.mean([v['margin'] for v in h]),b,travel,shift,min(streak,6)")
replace("hm=x[0]/20,am=z[0]/20,hb=x[1],ab=z[1],hd=x[2],ad=z[2],ho=x[3],ao=z[3],hi=x[4],ai=z[4]", "hm=x[0]/20,am=z[0]/20,hb=x[1],ab=z[1],hd=x[2],ad=z[2],hz=x[3],az=z[3],hs=x[4],as_=z[4],he=x[1]*max(x[3],0),ae=z[1]*max(z[3],0),hw=x[1]*max(-x[3],0),aw=z[1]*max(-z[3],0),hr=x[1]*x[4],ar=z[1]*z[4]")
replace("hist[team].append(dict(date=day,venue=g['home'],margin=margin,minutes=minutes))", "hist[team].append(dict(date=day,venue=g['home'],margin=margin,minutes=minutes,away=(team==g['away'])))")
(p/'study.py').write_text(s)
