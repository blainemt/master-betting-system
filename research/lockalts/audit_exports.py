"""Inventory and grade the research forecast exports without pooling experiments.

These retrospective outputs are diagnostics, not independent issuance evidence.
Each probability field/version has its own denominator. Row-provided binary y
is honored; unverifiable outcome schemas remain explicitly ungraded.
"""
from collections import defaultdict, Counter
from pathlib import Path
import csv
import gzip
import json
import math

from common import ROOT,HERE,read,write,number,market,distance_bin,wilson

PROBS=('p','prob','probability','model_prob','model_p','raw_p','before','after','after_raw',
       'p_new','p_old','old_p','p_raw','p_cal','calibrated','p_home','p_home_win')


def records(value):
    if isinstance(value,dict):
        if any(k in value for k in PROBS):yield value
        for child in value.values():
            if isinstance(child,(dict,list)):yield from records(child)
    elif isinstance(value,list):
        for child in value:
            if isinstance(child,(dict,list)):yield from records(child)


def stream(path):
    name=path.name.lower()
    opener=gzip.open if path.suffix=='.gz' else open
    if '.jsonl' in name:
        with opener(path,'rt') as f:
            for line in f:
                if line.strip():yield from records(json.loads(line))
    elif '.csv' in name:
        with opener(path,'rt') as f:yield from csv.DictReader(f)
    elif name.endswith('.parquet'):
        import pyarrow.parquet as pq
        for batch in pq.ParquetFile(path).iter_batches(batch_size=20000):yield from batch.to_pylist()
    else:
        yield from records(read(path))


def outcome(r):
    for k in ('y','hit','win','outcome','result'):
        v=r.get(k)
        if isinstance(v,bool):return int(v)
        if str(v).lower() in ('win','won','true'):return 1
        if str(v).lower() in ('loss','lost','false'):return 0
        n=number(v)
        if n in (0.,1.):return int(n)
    return None


def run():
    sources=read(HERE/'research_export_inventory.json');reports=[];coverage=[]
    for j,source in enumerate(sources):
        path=ROOT/source['path'];groups={};counts=Counter();examples=[]
        try:
            for r in stream(path):
                counts['records_examined']+=1;y=outcome(r)
                for field in (key for key in PROBS if key in r):
                    p=number(r.get(field))
                    if p is None or not .95<=p<=1:continue
                    counts['tail_probability_fields']+=1
                    sport=str(r.get('sport') or r.get('league') or 'unknown').lower()
                    mk=market(r.get('market') or r.get('family') or 'unknown')
                    side=str(r.get('side') or r.get('selection') or 'unknown').lower()
                    distance=number(r.get('distance_sd'))
                    if distance is None:distance=number(r.get('projection_margin_sd'))
                    db=distance_bin(distance)
                    bucket='95-97' if p<.97 else '97-99' if p<.99 else '99+'
                    for dimension,key in [('all','all'),('sport_market_side_distance',sport+'|'+mk+'|'+side+'|'+db),('probability_bin',bucket)]:
                        groupkey=(field,dimension,key)
                        if groupkey not in groups:groups[groupkey]=[0,0,0,0.]
                        g=groups[groupkey];g[0]+=1
                        if y is not None:g[1]+=1;g[2]+=y;g[3]+=p
                    if y==0 and len(examples)<4:
                        examples.append(dict(probability_field=field,p=p,sport=sport,market=mk,side=side,
                            game=r.get('event_id') or r.get('gid') or r.get('game'),date=r.get('date'),line=r.get('line')))
            status='parsed'
        except (ValueError,OSError,ImportError,TypeError) as exc:
            status='unsupported_or_unreadable: '+type(exc).__name__+': '+str(exc)[:180]
        for (field,dimension,key),(claims,n,wins,psum) in sorted(groups.items()):
            reports.append(dict(source=source['path'],probability_field=field,dimension=dimension,value=key,
                claims=claims,n=n,wins=wins,losses=n-wins,ungraded=claims-n,
                hit_rate=wins/n if n else None,wilson95=wilson(wins,n),mean_p=psum/n if n else None,
                evidence_class='retrospective_export; row-provided outcomes; correlated contracts and overlapping experiments; no certification'))
        coverage.append(dict(**source,status=status,counts=dict(counts),loss_examples=examples))
        if j%20==0:print('research export',j+1,'/',len(sources),flush=True)
    write(HERE/'export_tail_groups.json.gz',reports)
    write(HERE/'export_coverage.json',coverage)
    print(json.dumps(dict(exports=len(sources),parsed=sum(x['status']=='parsed' for x in coverage),tail_cells=len(reports))),flush=True)


if __name__=='__main__':run()
