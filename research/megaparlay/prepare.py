"""Attach evidence diagnostics, refresh native asks with GETs, build draft slots."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
from datetime import datetime,timezone
from pathlib import Path
import sys
import joblib

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT,HERE,digest,key,now,read,stamp,write
from research.megaparlay.capture import PublicClient
from research.megaparlay.calibrate import frame
from research.megaparlay.build import build,admissible,payout_bound


def prepare(source,calibration,out,day,refresh=True):
    source=Path(source);calibration=Path(calibration);out=Path(out)
    rows=[r for r in read(source/'scored.json.gz') if r.get('day')==day]
    scored_at=read(source/'summary.json')['scored_at'];certs=read(calibration/'certificates.json')
    risk=joblib.load(calibration/'risk_model.joblib');client=PublicClient();failures=[]
    # Keep the rejected risk classifier as an explicit diagnostic. It never
    # replaces an incumbent marginal or creates an evidence certificate.
    model_rows=[r for r in rows if r['p'] is not None]
    prop_rows=[r for r in model_rows if r.get('kind')=='PROP']
    if prop_rows:
        mapped=[dict(r,selection='over',market=r['market'] if r['market'].startswith('PROP:') else 'PROP:'+r['market'],
                     projected_stat=r.get('model_mean')) for r in prop_rows]
        raw=risk['model'].decision_function(frame(mapped));pp=risk['calibrator'].predict_proba(raw.reshape(-1,1))[:,1]
        for r,p in zip(prop_rows,pp):
            r['risk_classifier_diagnostic_p']=float(p);r['risk_classifier_promoted']=False
    if refresh:
        tickers=[r['ticker'] for r in model_rows];batches=[tickers[i:i+100] for i in range(0,len(tickers),100)];quotes={}
        def get(batch):
            d,at=client.get('/markets',tickers=','.join(batch),limit=1000)
            return batch,d,at
        with ThreadPoolExecutor(max_workers=2) as pool:
            fs=[pool.submit(get,b) for b in batches]
            for f in as_completed(fs):
                try:
                    batch,d,at=f.result();qq={m['ticker']:dict(m,_capture_utc=at) for m in d.get('markets',[])}
                    quotes.update(qq)
                    if set(batch)-set(qq):failures.append(dict(missing=sorted(set(batch)-set(qq))))
                except Exception as ex:failures.append(dict(error=str(ex)))
        for r in rows:
            if r['p'] is None:continue
            m=quotes.get(r['ticker'])
            if not m:
                r['status']='refresh_failed';continue
            r.update(price=float(m.get('yes_ask_dollars') or 0),ask_now=float(m.get('yes_ask_dollars') or 0),
                     no_price=float(m.get('no_ask_dollars') or 0),ask_size=float(m.get('yes_ask_size_fp') or 0),
                     status=m.get('status'),captured_at=m['_capture_utc'])
    for r in rows:
        r['certified']=False
        matched=[c for c in certs if c['sport']==r['sport'] and c['market'].removeprefix('PROP:')==r['market'] and c['side']=='over']
        r['certification_audit']=dict(matching_cells=len(matched),statistical_passes=sum(c['statistical_pass'] for c in matched),
            deployable_passes=sum(c['eligible'] for c in matched),reason='No matching current-model certificate')
        if r.get('model_generated') is None and r['p'] is not None:
            # This score is now sealed before the Nov5 game. It is not backdated
            # to a fictitious forecast time for an already-started game.
            r['model_generated']=scored_at
    asof=datetime.now(timezone.utc)
    write(out/'scored_review.json.gz',rows);write(out/'refresh_receipts.json.gz',client.receipts)
    manifest=build(rows,out,asof,day)
    numerical=[]
    for r in rows:
        why=admissible(r,asof,day)
        if why=='no_matching_certificate':numerical.append(r)
    write(out/'review.json',dict(created_at=now(),date=day,markets=len(rows),scored=len(model_rows),
        source=str(source),calibration=str(calibration),refresh_failures=failures,
        source_hashes={str(p):digest(p) for p in [source/'scored.json.gz',calibration/'certificates.json',calibration/'risk_model.joblib']},
        numerical_but_uncertified_capacity=payout_bound(numerical),numerical_but_uncertified_tickers=[r['ticker'] for r in numerical],
        interpretation='Capacity assumes uncertified model probabilities and current native asks. It cannot authorize admission.',
        recommendation='All four slots blocked; no placement. Capture again after new rungs list; new evidence must pass certification first.'))
    print('date',day,'numerical uncertified capacity',payout_bound(numerical),'refresh failures',len(failures),flush=True)
    return manifest


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--source',required=True);ap.add_argument('--calibration',required=True)
    ap.add_argument('--out',required=True);ap.add_argument('--date',required=True);ap.add_argument('--no-refresh',action='store_true')
    a=ap.parse_args();prepare(a.source,a.calibration,a.out,a.date,not a.no_refresh)
