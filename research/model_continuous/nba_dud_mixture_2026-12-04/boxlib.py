import json, os, numpy as np, sys
R='/workspace/master-betting'; D=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,R)
from models.grade_evidence import matched_rows, explicit_dnp
_c={}
def box(e):
    if e in _c: return _c[e]
    _c[e]=None
    for f in (f'{R}/data/raw/grading/espn_nba_{e}.json',f'{D}/../lead_time_calib_2026-12-04/box_cache/espn_nba_{e}.json'):
        if os.path.exists(f):
            b=json.load(open(f)); c=b.get('header',{}).get('competitions',[{}])[0].get('status',{}).get('type',{}).get('completed')
            _c[e]=b if c else None; break
    return _c[e]
def stats(b,pl):
    rows=matched_rows(b,'nba',pl)
    if not rows: return 'nomatch',{}
    if explicit_dnp(b,'nba',pl): return 'dnp',{}
    out={}
    for cat,row in rows:
        lab=cat.get('labels') or cat.get('keys') or []; st=row.get('stats') or []
        if row.get('didNotPlay') or not st or len(st)<len(lab): continue
        v=dict(zip(lab,st))
        try:
            m=str(v.get('MIN','')); mins=(float(m.split(':')[0])+(float(m.split(':')[1])/60 if ':' in m else 0)) if m not in('','--') else np.nan
            out=dict(mins=mins,pts=float(v['PTS']),reb=float(v['REB']),tpm=float(str(v['3PT']).split('-')[0]),pid=str(row['athlete']['id']))
        except Exception: continue
    s='ok' if out else 'nomatch'
    if out and not (out['mins']>0): s='min0'
    return s,out
