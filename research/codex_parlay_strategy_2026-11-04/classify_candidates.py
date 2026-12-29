"""Paper-only CLI for future candidate audits; no exchange access."""
import argparse
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from near_lock import NearLock
from study import load,stamp


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--input',required=True)
    ap.add_argument('--output',required=True)
    ap.add_argument('--as-of',required=True)
    ap.add_argument('--floor',type=float,default=.92)
    a=ap.parse_args();asof=stamp(a.as_of)
    if asof is None or asof<stamp('2026-10-31T06:00:00-07:00'):
        raise ValueError('as-of must follow the calibration embargo')
    out=Path(a.output).resolve()
    if out.parent!=HERE or out.exists():
        raise ValueError('choose a new output filename inside this research folder')
    picks=load('picks.json.gz')
    train=[r for r in picks if r['date']<='2026-10-27']
    cal=[r for r in picks if '2026-10-29'<=r['date']<='2026-10-30'
         and stamp(r['shown_at'])>=stamp('2026-10-29T06:00:00-07:00')]
    clf=NearLock().fit(train,cal)
    source=json.loads(Path(a.input).read_text())
    rows=source.get('candidates',[]) if isinstance(source,dict) else source
    results=[]
    for r in rows:
        if r.get('prob_source')!='model' or not 0<r.get('p',0)<1:
            results.append(dict(candidate=r,admitted=False,reason='own-model provenance required'));continue
        start=stamp(r.get('start_utc'));forecast=stamp(r.get('forecast_at'))
        if start is None or forecast is None or forecast>asof or start<=asof:
            results.append(dict(candidate=r,admitted=False,reason='missing, future or in-game forecast time'));continue
        grade=clf.classify(r,a.floor)
        results.append(dict(candidate=r,classification=grade,admitted=False,
             reason='historical research classifier; no prospective selected-price validation'))
    with out.open('x') as f:json.dump(dict(as_of=a.as_of,floor=a.floor,paper_only=True,
                 suggested_real_stake=0,results=results),f,indent=2)
    print(json.dumps(dict(output=str(out),candidates=len(results),real_admitted=0)))


if __name__=='__main__':main()
