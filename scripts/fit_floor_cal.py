"""Offline monthly walk-forward; cached public boxes only, no database writes."""
import json, os, glob, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from collections import defaultdict
from models import nba, nhl
from engine.floor_cal import evaluate, PATH

def main():
    markets={}; coef=json.load(open(nba.COEF)); recs=list(nba.walk(nba.load()))
    for stat,ks in {'points':[10,15,20],'rebounds':[2,4,6],'assists':[2,4],'threes':[1,2]}.items():
        rows=[(r['date'],max(f[stat],.05),int(r[stat])) for r,f in recs if f['emin']>=28]
        markets['nba:'+stat]=evaluate(rows,ks,coef['r'][stat])
    # Prior-only baseline avoids using NHL regression coefficients fitted on future seasons.
    rows=[(r['date'],f['lam0'],r['sog']) for r,f in nhl.build(nhl.load()) if f['n']>=3 and f['toi']>=16]
    markets['nhl:shots_on_goal']=evaluate(rows,[1,2,3],1000000)
    markets['nhl:shots_on_goal']['mean_model']='nhl.feats lam0, prior-only same-season; TOI >=16 and >=3 prior games'
    # Diagnostic points baseline only; never eligible, even if improved.
    points={}
    for path in glob.glob(os.path.join(nhl.RAW,'nhl_box','*.json')):
        d=json.load(open(path))
        for side, groups in d.get('playerByGameStats',{}).items():
            for group in ('forwards','defense'):
                for p in groups.get(group,[]):
                    points[(os.path.basename(path)[:-5],p['playerId'])]=int(p.get('goals',0))+int(p.get('assists',0))
    hist=defaultdict(list); prows=[]
    for row in nhl.load():
        h=hist[(row['pid'],row['season'])]; prev=[x for x in h if x[0]<row['date']][-10:]
        y=points.get((row['gid'],row['pid']),0)
        if len(prev)>=3 and sum(x[2] for x in prev)/len(prev)>=16:
            prows.append((row['date'],(sum(x[1] for x in prev)+5)/ (len(prev)+10),y))
        h.append((row['date'],y,row['toi']))
    markets['nhl:points']=evaluate(prows,[1],1000000)
    markets['nhl:points'].update(live=False,reason='1+ NHL points explicitly excluded; diagnostic prior-only shrunken last-10 mean (prior .5, weight 10) only')
    for stat in ('receptions','reception_yds','rush_yds','pass_yds'):
        markets['nfl:'+stat]=dict(live=False,floors=[],oos=[],reason='No validated monthly easy-floor OOS model; existing models qualify pseudo main lines only (rush unsupported)')
    from scripts.fit_nfl_floor_diagnostic import fit
    markets['nfl:receptions']=fit()
    out=dict(markets=markets,method='Monthly expanding window, full count likelihood r grid; per-floor monotone ridge Platt on prior OOS folds only. NBA prior-only running mean; NBA v1 dispersion comparator fixed historical coefficients. Minimum train 500 player-games/test 100; shape selection by pooled log loss and majority folds including latest; floor eligibility n>=200 and hit>=mean-.02 in chosen-shape >=.90 bucket. Correlated floors are not independent samples.')
    os.makedirs(os.path.dirname(PATH),exist_ok=True); json.dump(out,open(PATH,'w'),indent=1)
    for k,v in markets.items(): print(k,v['live'],len(v['oos']))
if __name__=='__main__': main()
