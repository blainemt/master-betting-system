"""Frozen chronological calibration recovery, separate from operational models."""
from collections import Counter,defaultdict
from datetime import datetime,timezone
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from engine.recovery_calibration import fit,predict
from models.harness import norm_name
from models.sport_priors.validation import metrics,cluster_interval

HERE=Path(__file__).resolve().parent


def stamp(v):
    try:
        t=datetime.fromisoformat(v.replace('Z','+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo else None
    except (TypeError,AttributeError,ValueError):
        return None


def save(name,value):
    with (HERE/name).open('x') as f:
        json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def load():
    excluded=Counter();rows=[]
    with sqlite3.connect((ROOT/'data/master.db').resolve().as_uri()+'?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row
        raw=list(c.execute("select p.*,e.start_utc as event_start from pick_log p left join events e using(event_id) where p.league in ('nba','nhl','nfl','cfb') and p.result in ('win','loss') and model_prob is not null order by shown_at,id"))
    for record in raw:
        r=dict(record);issue=stamp(r['shown_at']);start=stamp(r.get('start_utc') or r['event_start']);graded=stamp(r['graded_at'])
        if not issue or not start or not graded or issue>=start or start.year>2026 or graded<start:
            excluded['timing_missing_invalid_or_live']+=1;continue
        try:
            flags=json.loads(r.get('flags') or '[]');meta=json.loads(r.get('entry_snapshot_json') or '{}')
        except (ValueError,TypeError):
            excluded['invalid_provenance']+=1;continue
        if (r.get('ranking_source') in ('paper_leads','paper:pinnacle_vs_dabble') or
            isinstance(meta,dict) and meta.get('prob_source') not in (None,'model') or
            any('in_game' in str(x).lower() or 'in-game' in str(x).lower() for x in flags)):
            excluded['market_copy_blend_or_live']+=1;continue
        p=r['model_prob']
        if not 0<=p<=1 or not str(r['market']).startswith('PROP:') or r['selection'] not in ('over','under'):
            excluded['unsupported_or_invalid_probability']+=1;continue
        if r.get('actual') is not None and r.get('line') is not None:
            if r['actual']==r['line'] or int(r['actual']>r['line'] if r['selection']=='over' else r['actual']<r['line'])!=int(r['result']=='win'):
                excluded['push_or_grade_conflict']+=1;continue
        rows.append(dict(id=r['id'],sport=r['league'],event=str(r['event_id']),player=r['player'],market=r['market'].removeprefix('PROP:'),
             side=r['selection'],line=r['line'],venue=r['venue'],p=float(p),y=int(r['result']=='win'),
             issued=issue.isoformat(),start=start.isoformat(),graded=graded.isoformat(),day=issue.date().isoformat(),
             model_version=r['model_version']))
    unique={}
    for r in rows:
        key=(r['sport'],r['event'],norm_name(r['player']),r['market'],r['line'],r['side'],r['venue'])
        unique.setdefault(key,r)
    excluded['repeat_capture']=len(rows)-len(unique)
    rows=list(unique.values())
    (HERE/'calibration_rows.json.gz').write_bytes(gzip.compress(json.dumps(rows,separators=(',',':')).encode(),mtime=0))
    return rows,dict(excluded)


def evaluate(rows,coef):
    if not rows:return {'n':0}
    p=np.array([r['p'] for r in rows]);q=np.array([predict(r['p'],coef) for r in rows]);y=np.array([r['y'] for r in rows])
    def ll(x):
        x=np.clip(x,1e-6,1-1e-6);return -y*np.log(x)-(1-y)*np.log1p(-x)
    days=[r['day'] for r in rows];events=[r['event'] for r in rows]
    return dict(before=metrics(p,y,events),after=metrics(q,y,events),dates=len(set(days)),
       logloss_gain_date_95=cluster_interval(ll(p)-ll(q),days),brier_gain_date_95=cluster_interval((p-y)**2-(q-y)**2,days),
       fixed_original_80_90_bucket=dict(n=int(((p>=.8)&(p<.9)).sum()),
          before=metrics(p[(p>=.8)&(p<.9)],y[(p>=.8)&(p<.9)]),
          after=metrics(q[(p>=.8)&(p<.9)],y[(p>=.8)&(p<.9)])))


def run():
    # Declared before fit/test output. No parameter search on final outcomes.
    save('calibration_protocol.json',dict(training='issued before 2026-10-28; grades before 2026-10-28T00:00Z',
       validation='issue dates 2026-10-28 through 2026-10-30; one fixed map per sport/stat/side/venue',
       final_test='issued 2026-10-31 through 2026-11-03; training map unchanged',
       estimator='bounded monotone logistic slope/intercept, clip 1%, 20 identity pseudo-observations',
       admission='>=100 training rows and 8 games; lower 95% date-cluster gain >0 on BOTH validation and test for logloss and Brier; >=3 test dates; no significant venue pooling',
       live='fit Oct21 first unique scans; test unique earliest real Nov2 legs; no chronological generalization claim from one test night'))
    rows,excluded=load();groups=defaultdict(list)
    for r in rows:groups[(r['sport'],r['market'],r['side'],r['venue'])].append(r)
    results=[];artifacts=[];scored=[]
    cutoff=stamp('2026-10-28T00:00:00+00:00')
    for key,group in sorted(groups.items(),key=lambda x:str(x[0])):
        train=[r for r in group if r['day']<'2026-10-28' and stamp(r['graded'])<cutoff]
        validation=[r for r in group if '2026-10-28'<=r['day']<'2026-10-31']
        test=[r for r in group if '2026-10-31'<=r['day']<='2026-11-03']
        record=dict(zip(('sport','market','side','venue'),key),train_n=len(train),train_games=len({r['event'] for r in train}),validation_n=len(validation),test_n=len(test))
        coef=fit(train) if len(train)>=100 and record['train_games']>=8 else None
        if not coef:
            record['status']='insufficient_earlier_evidence';results.append(record);continue
        record['validation']=evaluate(validation,coef);record['test']=evaluate(test,coef)
        promote=bool(validation and test and record['test']['dates']>=3 and all(record[s][m] and record[s][m][0]>0 for s in ['validation','test'] for m in ['logloss_gain_date_95','brier_gain_date_95']))
        record['status']='validated_oos' if promote else 'research_only'
        artifact=dict(coef,**{k:record[k] for k in ('sport','market','side','venue','status')},fit_through='2026-10-27',evaluation_through='2026-11-03',
           supported_model_versions=sorted({r['model_version'] for r in train if r['model_version']}))
        artifacts.append(artifact);results.append(record)
        scored.extend(dict(r,after=predict(r['p'],coef),map_status=record['status']) for r in test)
        if test:print(key,record['status'],record['test']['before']['logloss'],record['test']['after']['logloss'],flush=True)
    aggregate={}
    for sport in ['nba','nhl','nfl','cfb']:
        rs=[r for r in scored if r['sport']==sport]
        if rs:
            p=[r['p'] for r in rs];q=[r['after'] for r in rs];y=[r['y'] for r in rs];ids=[r['event'] for r in rs]
            tail=[r for r in rs if .8<=r['p']<.9]
            aggregate[sport]=dict(before=metrics(p,y,ids),after=metrics(q,y,ids),fixed_original_80_90_bucket=dict(before=metrics([r['p'] for r in tail],[r['y'] for r in tail]),after=metrics([r['after'] for r in tail],[r['y'] for r in tail])))
        else:aggregate[sport]={'n':0,'reason':'no eligible chronological issued calibration panel'}
    with gzip.open(ROOT/'research/codex_kalshi_system_2026-11-02/live_scan_extract.jsonl.gz','rt') as f:
        live_train=[json.loads(line) for line in f]
    live_train=[dict(p=r['model_p'],y=r['y']) for r in live_train]
    live_coef=fit(live_train)
    real=json.loads((HERE/'grading_v2/kalshi_legs.json').read_text());unique={}
    for r in real:
        if r.get('live') and r['result'] in ('win','loss') and isinstance(r.get('p'),(float,int)):
            unique.setdefault((r['ticker'],r.get('side','yes')),dict(p=float(r['p']),y=int(r['result']=='win'),event=''.join(r.get('game','').split()),day='2026-11-02'))
    live=evaluate(list(unique.values()),live_coef) if live_coef and unique else {'n':0}
    live.update(status='research_only',reason='one chronological test night; no date confidence interval or generalization certificate',artifact=live_coef)
    save('calibration_results.json',dict(excluded=excluded,aggregate=aggregate,cells=results,live=live))
    save('calibration_artifacts.json',artifacts)


if __name__=='__main__':run()
