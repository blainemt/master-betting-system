from pathlib import Path
p=Path(__file__).resolve().parent
s=(p.parent/'round_130/study.py').read_text()
s=s[:s.index('D=pd.DataFrame(records)')]
s=s.replace("REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_130/PREREG.md'", "REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_131/PREREG.md'")
s=s.replace("'5a86c97b2:'+REG", "'74fec9b6d:'+REG")
s=s.replace("'prereg_commit':'5a86c97b2'", "'prereg_commit':'74fec9b6d'")
s=s.replace('records=[]','records=[]\ndiagnostic=[]')
needle="   if any(x is None or x[6] is None for x in hh+aa):counts['history_gaps']+=1;continue"
insert="""   if not any(x is None for x in hh+aa):
    compression=int(sum((date-x[0]).days<=3 for x in hh[-3:])>=2)+int(sum((date-x[0]).days<=3 for x in aa[-3:])>=2)
    diagnostic.append(dict(season=season,date=str(date.date()),gid=g['gid'],retained=int(all(x[6] is not None for x in hh+aa)),compression=compression))
"""
assert s.count(needle)==1
s=s.replace(needle,insert+needle)
s += r'''
D=pd.DataFrame(diagnostic)
assert D.gid.is_unique
previous=json.loads((P.parent/'round_130/results.json').read_text())
assert out['source_hashes']==previous['source_hashes'], 'Source files changed since round 130'
for season in out['seasons']:
 assert int(D.loc[D.season.eq(season),'retained'].sum())==previous['seasons'][season]['eligible_games']

def stats(frame, seed):
 rng=np.random.default_rng(seed)
 n=len(frame); a=frame.retained.to_numpy(dtype=int); c=frame.compression.to_numpy(dtype=float)
 date=frame.date.to_numpy(); _,ix=np.unique(date,return_inverse=True); k=ix.max()+1
 assert a.sum()>0 and a.sum()<n
 def arrays(groups, size):
  return np.bincount(groups,weights=a,minlength=size),np.bincount(groups,weights=1-a,minlength=size),np.bincount(groups,weights=a*c,minlength=size),np.bincount(groups,weights=(1-a)*c,minlength=size)
 retained,excluded,rs,es=arrays(ix,k)
 effect1=-(1-a).mean(); effect2=(a*c).sum()/a.sum()-((1-a)*c).sum()/(1-a).sum()
 def bootstrap(groups):
  r,e,x,y=groups; z=len(r); out1=[];out2=[];bad=0
  for _ in range(40):
   draw=rng.integers(0,z,size=(250,z)); rn=r[draw].sum(axis=1);en=e[draw].sum(axis=1);xr=x[draw].sum(axis=1);ye=y[draw].sum(axis=1)
   out1.extend((-en/(rn+en)).tolist());ok=(rn>0)&(en>0);bad+=int((~ok).sum());out2.extend((xr[ok]/rn[ok]-ye[ok]/en[ok]).tolist())
  return np.array(out1),np.array(out2),bad
 b1,b2,bad=bootstrap((retained,excluded,rs,es))
 g1,g2,gbad=bootstrap((a,1-a,a*c,(1-a)*c))
 ge=0
 for _ in range(80):
  signs=rng.choice([-1,1],size=(250,k));ge+=int((np.abs(signs@(-excluded))>=excluded.sum()-1e-12).sum())
 return {'n':n,'dates':int(k),'retained':int(a.sum()),'excluded':int(n-a.sum()),'coverage_difference':float(effect1),'coverage_date_ci':np.quantile(b1,[.025,.975]).tolist(),'coverage_game_ci':np.quantile(g1,[.025,.975]).tolist(),'coverage_p_date_signflip':(ge+1)/20001,'compression_retained':float((a*c).sum()/a.sum()),'compression_excluded':float(((1-a)*c).sum()/(1-a).sum()),'compression_difference':float(effect2),'compression_date_ci':np.quantile(b2,[.025,.975]).tolist(),'compression_game_ci':np.quantile(g2,[.025,.975]).tolist(),'compression_p_centered_bootstrap':float((np.count_nonzero(abs(b2-effect2)>=abs(effect2))+1)/(len(b2)+1)),'bootstrap_zero_group_date':bad,'bootstrap_zero_group_game':gbad}
out['cells']={}
for i,(label,mask) in enumerate([('2022-23',D.season.eq('2022-23')),('2023-24',D.season.eq('2023-24')),('2024-25',D.season.eq('2024-25')),('2025-26',D.season.eq('2025-26')),('validation_pooled',D.season.isin(['2024-25','2025-26']))]):
 out['cells'][label]=stats(D.loc[mask],131000+i)
v=out['cells']['validation_pooled'];p=[v['coverage_p_date_signflip'],v['compression_p_centered_bootstrap'],1,1]
out['planned_diagnostic_tests']=2;out['completed_diagnostic_tests']=2;out['planned_economic_tests']=2;out['completed_economic_tests']=0
out['p_values']=p;out['bh_q']=false_discovery_control(p,method='bh').tolist();out['by_q']=false_discovery_control(p,method='by').tolist()
D.to_csv(P/'coverage.csv.gz',index=False,compression='gzip')
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out['cells'],indent=2));print('p',p,'BH',out['bh_q'],'BY',out['by_q'])
'''
(p/'study.py').write_text(s)
