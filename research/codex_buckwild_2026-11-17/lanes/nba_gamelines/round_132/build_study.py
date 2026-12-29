from pathlib import Path
p=Path(__file__).resolve().parent
s=(p.parent/'round_131/study.py').read_text()
s=s[:s.index('D=pd.DataFrame(diagnostic)')]
s=s.replace("REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_131/PREREG.md'", "REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_132/PREREG.md'")
s=s.replace("['git','show','74fec9b6d:'+REG]", "['git','show','54d48ec5e:'+REG]")
s=s.replace("'prereg_commit':'74fec9b6d'", "'prereg_commit':'54d48ec5e'")
s=s.replace("diagnostic=[]", "diagnostic=[]\nfirst_valid={}")
s=s.replace("counts['valid_games']+=1\n   h=", "counts['valid_games']+=1\n   first_valid.setdefault(season,date)\n   h=")
old="diagnostic.append(dict(season=season,date=str(date.date()),gid=g['gid'],retained=int(all(x[6] is not None for x in hh+aa)),compression=compression))"
new="""flags=[x[7] for x in hh+aa if x[6] is None]
    retained=int(not flags); warm=int(any(x[0] for x in flags)); gap=int(any(x[1] for x in flags))
    assert retained == int(all(x[6] is not None for x in hh+aa)) and (retained or warm or gap)
    diagnostic.append(dict(season=season,date=str(date.date()),gid=g['gid'],retained=retained,warm=warm,gap=gap,elapsed=(date-first_valid[season]).days,compression=compression))"""
assert old in s;s=s.replace(old,new)
old="""if len(recent)<5 or any(x is None for x in recent): return None
     return pace-np.mean([x[5] for x in recent])
    hadj=adjusted(a['team']);aadj=adjusted(h['team'])
    hist[h['team']].append((date,h['pts'],a['pts'],g['ot'],g['shape'],pace,hadj));hist[a['team']].append((date,a['pts'],h['pts'],g['ot'],g['shape'],pace,aadj))"""
new="""flags=(len(recent)<5,any(x is None for x in recent))
     if any(flags): return None,flags
     return pace-np.mean([x[5] for x in recent]),flags
    hadj,hflags=adjusted(a['team']);aadj,aflags=adjusted(h['team'])
    hist[h['team']].append((date,h['pts'],a['pts'],g['ot'],g['shape'],pace,hadj,hflags));hist[a['team']].append((date,a['pts'],h['pts'],g['ot'],g['shape'],pace,aadj,aflags))"""
assert old in s;s=s.replace(old,new)
s += '''D=pd.DataFrame(diagnostic)
assert D.gid.is_unique
old=pd.read_csv(P.parent/'round_131/coverage.csv.gz',dtype={'gid':str})
merged=D.merge(old,on=['gid','season','date'],suffixes=('','_old'),validate='one_to_one',how='outer',indicator=True)
assert merged['_merge'].eq('both').all() and merged.retained.eq(merged.retained_old).all() and merged.compression.eq(merged.compression_old).all()
prev=json.loads((P.parent/'round_131/results.json').read_text())
assert out['source_hashes']==prev['source_hashes']
for season in out['seasons']:
 v=prev['cells'][season];part=D[D.season.eq(season)]
 assert len(part)==v['n'] and int(part.retained.sum())==v['retained']

def stats(d,seed):
 rng=np.random.default_rng(seed); w=d.warm.to_numpy();g=d.gap.to_numpy(); delta=w-g;n=len(d)
 _,ix=np.unique(d.date.to_numpy(),return_inverse=True); k=ix.max()+1
 count=np.bincount(ix,minlength=k); sums=np.bincount(ix,weights=delta,minlength=k)
 def boot(num,den):
  chunks=[]
  for _ in range(40):
   z=rng.integers(0,len(num),size=(250,len(num)))
   chunks.extend((num[z].sum(axis=1)/den[z].sum(axis=1)).tolist())
  return np.quantile(chunks,[.025,.975]).tolist()
 dc=boot(sums,count); gc=boot(delta,np.ones(n)); ge=0
 for _ in range(80):
  sign=rng.choice([-1,1],size=(250,k));ge+=int((np.abs(sign@sums)>=abs(delta.sum())-1e-12).sum())
 excluded=d[d.retained.eq(0)]; first=d[d.retained.eq(1)]
 return {'n':n,'dates':int(k),'retained':int(d.retained.sum()),'warm_only':int(((w==1)&(g==0)).sum()),'gap_only':int(((w==0)&(g==1)).sum()),'both':int(((w==1)&(g==1)).sum()),'difference':float(delta.mean()),'date_ci':dc,'game_ci':gc,'p':(ge+1)/20001,'first_eligible_elapsed':int(first.elapsed.min()) if len(first) else None,'excluded_before_day45':int((excluded.elapsed<45).sum()),'excluded_from_day45':int((excluded.elapsed>=45).sum())}
out['cells']={}
for i,label in enumerate(['2022-23','2023-24','2024-25','2025-26','validation_pooled']):
 m=D.season.isin(['2024-25','2025-26']) if label=='validation_pooled' else D.season.eq(label)
 out['cells'][label]=stats(D.loc[m],132000+i)
p=[out['cells']['validation_pooled']['p'],1,1]
out.update({'planned_tests':3,'completed_diagnostic_tests':1,'completed_economic_tests':0,'p_values':p,'bh_q':false_discovery_control(p,method='bh').tolist(),'by_q':false_discovery_control(p,method='by').tolist()})
D.to_csv(P/'attribution.csv.gz',index=False,compression='gzip')
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\\n')
print(json.dumps(out['cells'],indent=2)); print('p BH BY',p,out['bh_q'],out['by_q'])
'''
(p/'study.py').write_text(s)
