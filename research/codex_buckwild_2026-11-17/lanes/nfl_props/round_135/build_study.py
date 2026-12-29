from pathlib import Path
D=Path(__file__).resolve().parent
src=(D.parent/'round_134/study.py').read_text()
needle='records=[]\nfor (yr,team),g in s.groupby'
insert='''inj_parts=[]
for yr in range(2021,2026):
    p=ROOT/f'research/codex_buckwild_2026-11-17/lanes/nfl_props/round_80/injuries_{yr}.csv.gz'
    hashes['injury_'+str(yr)]=hashlib.sha256(p.read_bytes()).hexdigest()
    f=pd.read_csv(p,usecols=['season','game_type','team','week','gsis_id','report_status'],dtype={'gsis_id':str},low_memory=False)
    f=f[(f.season==yr)&(f.game_type=='REG') & f.gsis_id.notna() & f.team.notna() & f.week.notna()]
    inj_parts.append(f)
inj=pd.concat(inj_parts,ignore_index=True)
injs={(int(y),int(w),str(t),str(p)):g for (y,w,t,p),g in inj.groupby(['season','week','team','gsis_id'],sort=False)}
def flag(yr,week,team,pid):
    f=injs.get((yr,week,team,str(pid)))
    if f is None:return 0,'absent'
    if len(f)!=1:return None,'duplicate'
    val=f.report_status.iloc[0]
    if pd.isna(val) or val=='':return 0,'blank'
    if val in ('Questionable','Doubtful','Out'):return 1,val
    return None,'unknown'
records=[]
for (yr,team),g in s.groupby'''
assert src.count(needle)==1
src=src.replace(needle,insert)
needle="        rec=dict(season=yr,game=cur['game'],team=team,home=cur['home'],week=cur['week'],"
replacement="""        rf,rc=flag(yr,cur['week'],team,rid); qf,qc=flag(yr,cur['week'],team,qid)
        if rf is None or qf is None:
            counts['invalid_injury_status_or_duplicate']+=1; continue
        counts['receiver_status_'+rc]+=1; counts['qb_status_'+qc]+=1
        rec=dict(receiver_flag=rf,qb_flag=qf,season=yr,game=cur['game'],team=team,home=cur['home'],week=cur['week'],"""
assert src.count(needle)==1
src=src.replace(needle,replacement)
needle="    conditional=train[train.both==1]\n    assert len(train)>0 and len(conditional)>0 and len(test)>0 and train.season.max()<yr\n    training[str(yr)]={'full':len(train),'filtered':len(conditional),'max_year':int(train.season.max()),'test':len(test)}\n    for name,subset in [('full',train),('filtered',conditional)]:\n        model=make_pipeline(StandardScaler(),LogisticRegression(C=1,solver='lbfgs',max_iter=2000,tol=1e-10,random_state=134))\n        test[name]=model.fit(subset[features],subset.hit).predict_proba(test[features])[:,1]"
replace="""    assert len(train)>0 and len(test)>0 and train.season.max()<yr
    training[str(yr)]={'full':len(train),'max_year':int(train.season.max()),'test':len(test)}
    for name,columns in [('filtered',features),('full',features+['receiver_flag','qb_flag'])]:
        model=make_pipeline(StandardScaler(),LogisticRegression(C=1,solver='lbfgs',max_iter=2000,tol=1e-10,random_state=135))
        test[name]=model.fit(train[columns],train.hit).predict_proba(test[columns])[:,1]"""
assert src.count(needle)==1
src=src.replace(needle,replace).replace('rng=np.random.default_rng(1342026)','rng=np.random.default_rng(1352026)').replace('R134 appearance-filter comparison; no 2026 rows or quotes.','R135 injury flags, no 2026 rows or quotes.')
(D/'study.py').write_text(src)
