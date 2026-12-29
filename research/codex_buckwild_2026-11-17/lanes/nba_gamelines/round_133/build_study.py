from pathlib import Path
P=Path(__file__).resolve().parent
s=(P.parent/'round_132/study.py').read_text()
s=s[:s.index('D=pd.DataFrame(diagnostic)')]
s=s.replace("REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_132/PREREG.md'", "REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_133/PREREG.md'")
s=s.replace("'54d48ec5e:'+REG", "'0a18656a5:'+REG").replace("'prereg_commit':'54d48ec5e'", "'prereg_commit':'0a18656a5'")
s=s.replace("hist=defaultdict(list)","hist=defaultdict(list)\n origins=defaultdict(list) # parallel entries: (raw-origin set, adjusted-origin set)")
s=s.replace("diagnostic.append(dict(season=season,date=str(date.date()),gid=g['gid'],retained=retained,warm=warm,gap=gap,elapsed=(date-first_valid[season]).days,compression=compression))", """inherited=set().union(*(v[1] for v in origins[h['team']][-10:]+origins[a['team']][-10:]))
    assert bool(inherited)==bool(gap)
    diagnostic.append(dict(season=season,date=str(date.date()),gid=g['gid'],retained=retained,warm=warm,gap=gap,elapsed=(date-first_valid[season]).days,compression=compression,source_ids='|'.join(sorted(inherited))))""")
s=s.replace("if side['team']!='nan': hist[side['team']].append(None)","""if side['team']!='nan':
      hist[side['team']].append(None)
      reasons=set(g['why']); cats=set()
      if 'final_score_mismatch' in reasons: cats.add('S')
      if reasons & {'missing_pbp','period_gap'}: cats.add('A')
      if reasons-{'final_score_mismatch','missing_pbp','period_gap'}: cats.add('O')
      assert cats
      raw=f\"{g['gid']}~{str(g['date'].date())}~{side['team']}~{''.join(sorted(cats))}\"
      origins[side['team']].append(({raw},set()))""")
s=s.replace("hadj,hflags=adjusted(a['team']);aadj,aflags=adjusted(h['team'])", """hadj,hflags=adjusted(a['team']);aadj,aflags=adjusted(h['team'])
    horig=set().union(*(v[0] for v in origins[a['team']][-10:])); aorig=set().union(*(v[0] for v in origins[h['team']][-10:]))
    assert bool(horig)==bool(hflags[1]) and bool(aorig)==bool(aflags[1])
    origins[h['team']].append((set(),horig));origins[a['team']].append((set(),aorig))""")
s += '''
D=pd.DataFrame(diagnostic)
old=pd.read_csv(P.parent/'round_132/attribution.csv.gz',dtype={'gid':str})
merged=D.merge(old,on=['gid','season','date'],suffixes=('','_old'),validate='one_to_one',how='outer',indicator=True)
assert merged['_merge'].eq('both').all()
for col in ['retained','warm','gap','elapsed','compression']: assert merged[col].eq(merged[col+'_old']).all(),col
prev=json.loads((P.parent/'round_132/results.json').read_text())
assert out['source_hashes']==prev['source_hashes']
for c in 'SAO': D[c]=D.source_ids.map(lambda z: int(any(c in item.rsplit('~',1)[-1] for item in z.split('|') if item)))
assert (D[['S','A','O']].max(axis=1)==D.gap).all()
def stats(d,seed):
 rng=np.random.default_rng(seed);delta=(d.S-d.A).to_numpy();n=len(d)
 _,ix=np.unique(d.date.to_numpy(),return_inverse=True); k=ix.max()+1
 count=np.bincount(ix,minlength=k);sums=np.bincount(ix,weights=delta,minlength=k)
 def boot(num,den):
  a=[]
  for _ in range(40):
   z=rng.integers(0,len(num),size=(250,len(num)));a.extend((num[z].sum(axis=1)/den[z].sum(axis=1)).tolist())
  return np.quantile(a,[.025,.975]).tolist()
 dc=boot(sums,count);gc=boot(delta,np.ones(n));ge=0
 for _ in range(80):
  sign=rng.choice([-1,1],size=(250,k));ge+=int((np.abs(sign@sums)>=abs(delta.sum())-1e-12).sum())
 sc=Counter()
 for line in d.source_ids:
  for x in filter(None,line.split('|')):sc[x]+=1
 combos=Counter(''.join(c for c in 'SAO' if row[c]) or 'none' for _,row in d.iterrows())
 vals=np.array(list(sc.values()),dtype=int)
 return {'n':n,'dates':int(k),'S':int(d.S.sum()),'A':int(d.A.sum()),'O':int(d.O.sum()),'gap':int(d.gap.sum()),'difference':float(delta.mean()),'date_ci':dc,'game_ci':gc,'p':(ge+1)/20001 if (d.S|d.A).any() else None,'categories':dict(combos),'origin_team_records':len(sc),'source_games':len({x.split('~')[0] for x in sc}),'targets_per_origin_team_record_quantiles':np.quantile(vals,[0,.5,.9,1]).tolist() if len(vals) else []}
out['cells']={}
for i,label in enumerate(['2022-23','2023-24','2024-25','2025-26','validation_pooled']):
 m=D.season.isin(['2024-25','2025-26']) if label=='validation_pooled' else D.season.eq(label)
 out['cells'][label]=stats(D.loc[m],133000+i)
p=[out['cells']['validation_pooled']['p'] or 1,1,1]
out.update({'planned_tests':3,'completed_diagnostic_tests':1,'completed_economic_tests':0,'p_values':p,'bh_q':false_discovery_control(p,method='bh').tolist(),'by_q':false_discovery_control(p,method='by').tolist()})
D.to_csv(P/'attribution.csv.gz',index=False,compression='gzip')
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\\n')
print(json.dumps(out['cells'],indent=2)); print('p BH BY',p,out['bh_q'],out['by_q'])
'''
(P/'study.py').write_text(s)
