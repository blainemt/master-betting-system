"""Historical alternate-distance diagnostic and quote-evidence audit.

Virtual NFL alternate lines have no captured alternate prices. They test score
tails only and are ineligible for ROI, model-first selection or promotion.
"""
from collections import Counter,defaultdict
import json
import math
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from study import ROOT,load,save,summary,digest


def run():
    rows=load('game_lines.json.gz');unique={}
    for r in rows:
        if r['sport']!='NFL' or r['closing_status']!='documented_close' or r['home_score'] is None:continue
        unique.setdefault((r['event_key'],r['market']),r)
    results=[]
    for family in ['home_spread','over_total','under_total']:
        source=[r for r in unique.values() if r['market']==('spread' if family=='home_spread' else 'total')]
        def at(cushion,season_low,season_hi,p=.95):
            out=[]
            for r in source:
                if not season_low<=r['season']<=season_hi:continue
                if family=='home_spread':
                    # NFLverse spread stored as home-team handicap, validated
                    # against known games in the stored capture.
                    value=r['home_score']-r['away_score']+r['line']+cushion
                elif family=='over_total':value=r['home_score']+r['away_score']-(r['line']-cushion)
                else:value=(r['line']+cushion)-(r['home_score']+r['away_score'])
                # Equality loses in this strict-greater virtual diagnostic.
                # Fractional residual strikes can tie; this conservative rule
                # does not invent refunds for an unobserved native contract.
                out.append(dict(p=p,y=int(value>0),date=r['game_date'],event_id=r['event_key']))
            return out
        for floor in [.92,.95,.97]:
            chosen=None
            for c in np.arange(.5,60,1):
                tr=summary(at(float(c),1999,2018,floor))
                if tr['wilson95'][0]>=floor:chosen=float(c);break
            if chosen is None:continue
            results.append(dict(family=family,floor=floor,cushion=chosen,
                 train=summary(at(chosen,1999,2018,floor)),
                 validation=summary(at(chosen,2019,2021,floor)),
                 test=summary(at(chosen,2022,2026,floor)),
                 executable=False,model_first=False,actual_alt_quote=False))
    save('nfl_distance_results.json',dict(results=results,
         note='Strict-greater virtual cushions around retrospective consensus NFL lines; NOT quoted Kalshi thresholds. No prices, fees or profits inferred. No promotion.'))
    stages=Counter();rfqs=defaultdict(list);paths={}
    for p in sorted((ROOT/'data/live_snipe').glob('combos*.jsonl')):
        paths[str(p.relative_to(ROOT))]=digest(p)
        for line in p.read_text().splitlines():
            try:r=json.loads(line)
            except json.JSONDecodeError:continue
            stages[r.get('stage','legacy')]+=1
            key=r.get('rfq') or r.get('rfq_id')
            if key:rfqs[key].append(r)
    accepted=sum(any(r.get('stage')=='accept_sent' or r.get('placed') is True for r in rs) for rs in rfqs.values())
    panels=sum(any(isinstance(r.get('quotes'),list) and len(r['quotes'])>1 for r in rs) for rs in rfqs.values())
    save('quote_audit.json',dict(source_hashes=paths,stages=dict(stages),rfqs=len(rfqs),
         rfqs_with_accept_attempt=accepted,rfqs_with_full_multiple_quote_panel=panels,
         quote_shopping_edge_identified=False,
         note='Accept attempts do not prove fills. Selected best-quote logs without all simultaneous alternatives cannot identify the gain from shopping or from waiting. No RFQs requested.'))
    save('replay_manifest.json',dict(inputs={p.name:digest(p) for p in HERE.glob('*.gz') if p.name!='news.json.gz'},
          code={p.name:digest(p) for p in HERE.glob('*.py')},
          protection=digest(HERE/'protected_before.json')))
    print(json.dumps(dict(nfl_diagnostics=len(results),rfqs=len(rfqs),full_panels=panels)))


if __name__=='__main__':run()
