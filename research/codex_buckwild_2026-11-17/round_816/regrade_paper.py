#!/usr/bin/env python3
"""Descriptive arithmetic regrade of published paper-trial NBA/NHL prop grades.
Does not access settlement sources or protected forward cohorts.
"""
import collections, gzip, hashlib, json, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
SRC=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
OUT=Path(__file__).resolve().parent/'paper_regrade.json'

def summarize(rows):
    if not rows:return {'n':0}
    n=len(rows); y=[r['grade']=='win' for r in rows]
    def ll(k):return sum(-math.log(r[k] if hit else 1-r[k]) for r,hit in zip(rows,y))/n
    costs=[r['ask']+math.ceil(.07*r['ask']*(1-r['ask'])*100)/100 for r in rows]
    return {'n':n,'wins':sum(y),'hit_rate':sum(y)/n,
      'mean_model':sum(r['model_p'] for r in rows)/n,'mean_ask':sum(r['ask'] for r in rows)/n,
      'model_log_loss':ll('model_p'),'ask_log_loss':ll('ask'),
      'roi_rounded_fee_proxy':(sum(y)-sum(costs))/sum(costs)}

def main():
    rows=[];files=[];excluded=collections.Counter()
    for day in sorted(SRC.glob('2026-*')):
        fs=sorted(day.glob('leg_grades_*.json.gz'))
        if not fs:continue
        raw=fs[-1].read_bytes(); files.append({'day':day.name,'file':fs[-1].name,'sha256':hashlib.sha256(raw).hexdigest()})
        seen=set()
        for r in json.loads(gzip.decompress(raw)):
            # Filter before accessing outcomes; neither NFL nor game lines are within scope.
            if r.get('league') not in ('nba','nhl') or not r.get('market','').startswith('PROP:'):
                excluded['other_sports_or_nonprop']+=1;continue
            key=(r.get('ticker'),r.get('side'))
            if key in seen:excluded['duplicate_day_ticker_side']+=1;continue
            seen.add(key)
            if r.get('grade') not in ('win','loss'):
                excluded['nonbinary_or_pending']+=1;continue
            try:p=float(r['model_p']);q=float(r['ask'])
            except (KeyError,TypeError,ValueError):excluded['missing_price']+=1;continue
            if not (0<p<1 and 0<q<1):excluded['invalid_price']+=1;continue
            r['model_p']=p;r['ask']=q;r['day']=day.name;rows.append(r)
    groups=collections.defaultdict(list)
    for r in rows:groups[r['league']+'/'+r['market']].append(r)
    latest=max((r['day'] for r in rows),default=None)
    bins=collections.defaultdict(list)
    for r in rows:bins[str(min(int(r['model_p']*10),9)/10)].append(r)
    result={'scope':'Descriptive regrade of existing published selected candidate grades, NBA/NHL props only; no settlement reauthentication, quote chronology, depth or fills; correlated ladders; not a fresh OOS test.',
      'source_files':files,'excluded':dict(excluded),'overall':summarize(rows),
      'latest_day':latest,'latest_day_summary':summarize([r for r in rows if r['day']==latest]),
      'by_sport_market':{k:summarize(v) for k,v in sorted(groups.items())},
      'model_probability_deciles':{k:summarize(v) for k,v in sorted(bins.items())}}
    with OUT.open('x') as f:json.dump(result,f,indent=2,sort_keys=True,allow_nan=False);f.write('\n')
    print(json.dumps({'days':len(files),'last':latest,'all':result['overall'],'latest':result['latest_day_summary'],'excluded':result['excluded']},indent=2))
if __name__=='__main__':main()
