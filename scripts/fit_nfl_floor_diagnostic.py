"""Offline prior-only reception floor validation."""
import json
from pathlib import Path
from collections import defaultdict
from models import nfl
from engine.floor_cal import evaluate

def reception_mean(row, history):
    h=[x for x in history if x['ko']<row['ko'] and x['team']==row['team'] and (row['ko']-x['ko']).days<=365][-8:]
    if len(h)<3: return None
    targets=sum(x['targets'] for x in h)
    return max(.05,(targets/len(h))*(sum(x['rec'] for x in h)+7)/(targets+10))

def fit():
    rows,_=nfl.load(list(range(2020,2027)))
    history=defaultdict(list); data=[]
    for row in rows:
        h=[x for x in history[row['pid']] if x['ko']<row['ko'] and x['team']==row['team'] and (row['ko']-x['ko']).days<=365][-8:]
        if row['pos'] in ('WR','TE','RB') and len(h)>=3:
            # Fixed Beta(7,3) catch prior; no current-game participation/target filter.
            mu=reception_mean(row,history[row['pid']])
            data.append((row['ko'].date().isoformat(),max(mu,.05),int(row['rec'])))
        history[row['pid']].append(row)
    result=evaluate(data,[1,2,3,4,5],1000000)
    result['mean_model']='prior 8 same-team games within 365 days, >=3 prior; mean targets times Beta(7,3)-shrunk catch rate; WR/TE/RB; no outcome participation filter'
    return result

def main():
    result=fit()
    path=Path('data/iteration/nfl_reception_floor_diagnostic_v1.json')
    path.write_text(json.dumps(result,indent=1))
    print('folds',len(result['oos']),'shape',result['chosen_shape'])
    print('eligibility',result['eligibility'])
if __name__=='__main__':main()
