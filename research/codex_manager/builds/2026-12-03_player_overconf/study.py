"""Reproduce retrospective study; the protected ledger is opened read-only."""
import csv, gzip, hashlib, json, math, sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from recal import fit, predict

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]
NBA=ROOT/'research/codex_fix_newplayers_2026-11-02/graded_predictions.jsonl.gz'
OTHER=ROOT/'research/codex_allsports_2026-11-02/graded_rows.jsonl.gz'
ASOF=datetime.fromisoformat('2026-12-03T23:25:00+00:00')

def dt(s):
    try:
        x=datetime.fromisoformat(s.replace('Z','+00:00'))
        return x.astimezone(timezone.utc) if x.tzinfo else None
    except (AttributeError, ValueError, TypeError): return None

def load():
    counts=Counter(); rows=[]
    db=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True)
    db.execute('pragma query_only=on')
    with gzip.open(NBA,'rt') as f:
        for line in f:
            x=json.loads(line); counts['nba_extract']+=1; key=str(x['id'])
            if key.startswith('list:'):
                _,snap,idx=key.split(':')
                grade=db.execute('select graded_at,result from list_grades where snapshot_id=? and idx=?',(snap,idx)).fetchone()
            else:
                grade=db.execute('select graded_at,result from pick_log where id=?',(key,)).fetchone()
            if not grade or grade[1] != ('win' if x['y'] else 'loss'):
                counts['nba_grade_missing_or_changed']+=1; continue
            rows.append(dict(sport='nba',market=x['market'],side='YES' if x['side']=='over' else 'NO',p=x['before'],y=x['y'],issue=dt(x['shown_at']),start=dt(x['start_utc']),grade=dt(grade[0]),event=str(x['event_id']),player=x['player'],line=x['line'],venue=x['venue'],source='nba:'+x['source'],source_id=key))
    db.close()
    with gzip.open(OTHER,'rt') as f:
        for line in f:
            x=json.loads(line); counts['other_extract']+=1
            if x.get('side') not in ('over','under') or not x.get('player') or x.get('line') is None:
                counts['other_not_player_prop']+=1; continue
            rows.append(dict(sport=x['sport'],market=x['market'],side='YES' if x['side']=='over' else 'NO',p=x['p'],y=x['y'],issue=dt(x['issued']),start=dt(x['start']),grade=dt(x['graded']),event=str(x['event']),player=x['player'],line=x['line'],venue=x['venue'],source=x['sport']+':'+x['source'],source_id=str(x['raw_id'])))
    eligible=[]
    for r in rows:
        if not (r['issue'] and r['start'] and r['grade'] and r['issue']<r['start']<r['grade']<=ASOF):
            counts['invalid_or_unavailable_times']+=1; continue
        if r['y'] not in (0,1) or not isinstance(r['p'],(float,int)) or not 0<r['p']<1:
            counts['invalid_probability_or_outcome']+=1; continue
        r['issue_day']=r['issue'].date().isoformat()
        r['phase']='regular_early' if r['sport'] in ('nba','nhl') else 'regular_mid' if r['sport']=='nfl' else 'unknown'
        r['alt_distance']='unknown_no_pregame_main_line'
        eligible.append(r); counts['eligible_'+r['sport']]+=1
    return eligible,counts

def binlabel(p):
    if p<.7:return None
    if p<.75:return '0.70-0.75'
    if p<.8:return '0.75-0.80'
    if p<.85:return '0.80-0.85'
    if p<.9:return '0.85-0.90'
    return '0.90+'

def metrics(rows,key):
    if not rows:return None
    n=len(rows); ps=[r[key] for r in rows]; ys=[r['y'] for r in rows]; bins=defaultdict(list)
    for p,y in zip(ps,ys):bins[min(19,int(p*20))].append((p,y))
    return dict(n=n,mean_p=sum(ps)/n,hit=sum(ys)/n,log_loss=sum(-y*math.log(max(1e-15,p))-(1-y)*math.log(max(1e-15,1-p)) for p,y in zip(ps,ys))/n,brier=sum((p-y)**2 for p,y in zip(ps,ys))/n,ece=sum(abs(sum(p for p,y in v)/len(v)-sum(y for p,y in v)/len(v))*len(v)/n for v in bins.values()),above_80=sum(p>=.8 for p in ps))

def wilson(w,n):
    z=1.959963984540054; p=w/n; den=1+z*z/n
    mid=(p+z*z/(2*n))/den; half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return mid-half,mid+half

def available_before(rows, cutoff):
    """Only predictions issued and grades recorded strictly before cutoff."""
    return [r for r in rows if r['issue'] < cutoff and r['grade'] < cutoff]

def main():
    rows,counts=load(); out=[]; folds=[]
    for day in sorted({r['issue_day'] for r in rows}):
        cutoff=dt(day+'T00:00:00+00:00')
        train=available_before(rows,cutoff)
        model=fit(train); sports=Counter(r['sport'] for r in train); scored=0
        for r in (x for x in rows if x['issue_day']==day):
            if sports[r['sport']]<100:counts['cold_start_'+r['sport']]+=1;continue
            q=dict(r);q['recal']=predict(r['p'],r['sport'],r['market'],r['side'],model);q['train_sport_n']=sports[r['sport']];out.append(q);scored+=1
        folds.append(dict(issue_day=day,train_n=len(train),train_by_sport=dict(sports),scored=scored))
    with (HERE/'oos_predictions.csv').open('w',newline='') as f:
        fields=['sport','market','side','p','recal','y','issue','start','grade','event','player','line','venue','source','source_id','phase','alt_distance','train_sport_n']
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader();w.writerows(out)
    with (HERE/'reliability.csv').open('w',newline='') as f:
        fields=['cohort','dimension','group','bin','n','mean_p','hit_rate','wilson_low','wilson_high','log_loss','brier'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for cohort,rs in [('eligible_all',rows),('walk_forward_oos',out)]:
            groups=defaultdict(list)
            for r in rs:
                b=binlabel(r['p'])
                if b is None:continue
                for dim,val in [('overall','all'),('sport',r['sport']),('market',r['sport']+':'+r['market']),('side',r['side']),('sport_market_side',':'.join((r['sport'],r['market'],r['side']))),('alt_distance',r['alt_distance']),('season_phase',r['sport']+':'+r['phase'])]:groups[(dim,val,b)].append(r)
            for (dim,val,b),subset in sorted(groups.items()):
                m=metrics(subset,'p');lo,hi=wilson(sum(r['y'] for r in subset),len(subset))
                w.writerow(dict(cohort=cohort,dimension=dim,group=val,bin=b,n=len(subset),mean_p=m['mean_p'],hit_rate=m['hit'],wilson_low=lo,wilson_high=hi,log_loss=m['log_loss'],brier=m['brier']))
    band=[r for r in out if .7<=r['p']<.9];by=defaultdict(list)
    for r in band:by[(r['sport'],r['market'],r['side'])].append(r)
    summary=dict(asof=ASOF.isoformat(),counts=counts,folds=folds,source_counts=dict(Counter(r['source'] for r in rows)),oos_source_counts=dict(Counter(r['source'] for r in out)),raw_70_90=metrics(band,'p'),recal_70_90=metrics(band,'recal'),raw_80_90=metrics([r for r in band if r['p']>=.8],'p'),recal_for_raw_80_90=metrics([r for r in band if r['p']>=.8],'recal'),market_side=[dict(sport=k[0],market=k[1],side=k[2],**metrics(v,'p')) for k,v in sorted(by.items())],input_sha256={str(x.relative_to(ROOT)):hashlib.sha256(x.read_bytes()).hexdigest() for x in (NBA,OTHER)})
    (HERE/'summary.json').write_text(json.dumps(summary,indent=2,default=dict)+'\n')
    print(json.dumps({k:summary[k] for k in ('counts','source_counts','oos_source_counts','raw_70_90','recal_70_90','raw_80_90','recal_for_raw_80_90')},indent=2))

if __name__=='__main__':main()
