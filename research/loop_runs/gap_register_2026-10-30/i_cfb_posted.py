"""Counterfactual prior-date CFB GLM at newly found actual posted strikes."""
import os
os.environ['OPENBLAS_NUM_THREADS']='2'
import sys,json,hashlib
from pathlib import Path
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
import pandas as pd
from odds_hist.eval import norm
from models.v2.cfb.model import fit_model,export_distribution
from models.v2.cfb.posted_line_grader import over_probability,instant
from models.v2.nfl.v4_metrics import evaluate
OUT=Path(__file__).parent;PT=ZoneInfo('America/Los_Angeles');ET=ZoneInfo('America/New_York')

def main():
    source=ROOT/'data/raw/gap_i_sources/tog_cfb_props.json'
    raw=json.loads(source.read_text());quotes=[q for q in raw['rows'] if q.get('player_id','').startswith('ncaaf:')]
    panel=pd.read_pickle(ROOT/'models/v2/cfb/panel.pkl');panel=panel[panel.market=='player_rush_yds'].copy();panel['name']=panel.display.map(norm)
    games=[json.loads(s) for s in (ROOT/'data/raw/cfb/games.jsonl').read_text().splitlines()]
    gm={g['event']:g for g in games};panel['et_date']=panel.event.map(lambda e:instant(gm[e]['kickoff']).astimezone(ET).date().isoformat())
    from collections import Counter
    skips=Counter();selected={};join=[]
    for q in quotes:
        z=panel[(panel.name==norm(q['player']))&(panel.et_date==q['game_date'])]
        if len(z)!=1:skips['missing_or_ambiguous_exact_name_date']+=1;continue
        row=z.iloc[0];g=gm[row.event];quote=instant(q['ts']);start=instant(g['kickoff']);line=float(q['line'])
        if quote>=start:skips['source_timestamp_not_pregame']+=1;continue
        if line.is_integer():skips['integer_line_not_certified']+=1;continue
        if row.features_asof>=quote.astimezone(PT).date().isoformat():skips['features_not_prior_quote_date']+=1;continue
        key=(row.event,row.player_id,line)
        if key not in selected or quote<instant(selected[key][0]['ts']):selected[key]=(q,row)
    rows=[];fits={}
    for (event,pid,line),(q,row) in sorted(selected.items()):
        date=datetime.fromisoformat(row.date).date();fold=(date-timedelta(days=date.weekday())).isoformat();quote_date=instant(q['ts']).astimezone(PT).date().isoformat();cutoff=min(fold,quote_date)
        if cutoff not in fits:
            train=panel[panel.date<cutoff];assert train.date.max()<cutoff
            fits[cutoff]={f:fit_model(train,'player_rush_yds',f) for f in ['baseline','glm']}
        one=row.to_frame().T;bundle=fits[cutoff];b=export_distribution(bundle['baseline'],one);a=export_distribution(bundle['glm'],one)
        # Outcome consulted only after joining and calculating as-of candidate.
        if row.y==line:skips['push']+=1;continue
        rows.append(dict(game_id=event,player_id=pid,player=row.display,date=row.date,market='player_rush_yds',strike=line,truth=int(row.y>line),actual=float(row.y),incumbent=over_probability(b,line),candidate=over_probability(a,line),market_p=float(q['consensus_fair'])/100 if q.get('consensus_fair') is not None else None,train_max_date=b['train_max_date'],features_asof=row.features_asof,source_quote_at=q['ts'],fold_cutoff=cutoff,source_player_id=q['player_id'],issued_pregame=False,admitted_to_picks=False))
    d=pd.DataFrame(rows)
    report={'raw_rushing_quotes':len(raw['rows']),'explicit_cfb_quotes':len(quotes),'excluded':dict(skips),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'promotion':False,'status':'retrospective selected-recipe diagnostic; not historical published forecasts','fit_cutoffs':list(fits),'model_vs_baseline':evaluate(d,after='candidate',affected=False,seed=10302026) if len(d) else {'n':0}}
    market=d[d.market_p.notna()] if len(d) else d
    if len(market):report['model_vs_market']=evaluate(market,before='market_p',after='candidate',affected=False,seed=10302026)
    d.to_json(OUT/'I_CFB_POSTED_ROWS.jsonl',orient='records',lines=True)
    (OUT/'I_CFB_POSTED_RESULTS.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('CFB actual posted strikes',len(d),'games',d.game_id.nunique() if len(d) else 0,dict(skips),flush=True)
if __name__=='__main__':main()
