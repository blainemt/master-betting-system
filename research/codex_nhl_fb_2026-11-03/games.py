"""Independent score models, including real football first-half outcomes."""
from collections import defaultdict
from datetime import date
from itertools import groupby
import json
import gzip
import pickle
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from common import ROOT,HERE,CACHE,VERSION,dump,write_rows
from distributions import fit_distribution,calibrate,masses
from models.sport_priors.data import load,num

ALIASES={'LA':'LAK','SJ':'SJS','NJ':'NJD','TB':'TBL','ARI':'UTA'}


def team_key(sport,team):
    return ALIASES.get(team,team) if sport=='nhl' else {'LA':'LAR','JAC':'JAX','SD':'LAC','OAK':'LV','STL':'LAR'}.get(team,team) if sport=='nfl' else team


def load_games(sport):
    if sport=='nfl':
        c=sqlite3.connect(f'file:{ROOT}/data/game_lines.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
        games=[]
        for rr in c.execute("select e.*,r.*,c.features_json from game_events e join game_results r using(event_key) left join game_context c using(event_key) where e.sport='NFL' and e.season>=2008"):
            r=dict(rr);ctx=json.loads(r.get('features_json') or '{}')
            games.append(dict(gid=r['source_event_id'],date=r['game_date'],season=r['season'],home=r['home'],away=r['away'],
                              home_score=r['home_score'],away_score=r['away_score'],h1_home=r['h1_home'],h1_away=r['h1_away'],
                              neutral=ctx.get('location')=='Neutral',start_utc=None))
        c.close()
    elif sport=='nhl':
        _,games=load(sport)
    else:
        by_id={g['event']:g for g in map(json.loads,(ROOT/'data/raw/cfb/games.jsonl').read_text().splitlines())}
        from models.v2.cfb.data import parse_summary
        def merge_doc(doc):
            gs,_=parse_summary(doc)
            comp=doc.get('header',{}).get('competitions',[{}])[0]
            conferences={t['team']['id']:t['team'].get('groups',{}).get('id') for t in comp.get('competitors',[])}
            for g in gs:
                for t in g['teams']:t['conference_id']=conferences.get(t['id'])
            by_id.update({g['event']:g for g in gs})
        extra_docs=[]
        if (HERE/'recent_cfb_summaries.json.gz').exists():
            with gzip.open(HERE/'recent_cfb_summaries.json.gz','rt') as f:extra_docs=json.load(f)
        for p in sorted((ROOT/'research/codex_allsports_2026-11-02/sources/cfb_summary').glob('*.json')):
            if '.receipt.' not in p.name:
                merge_doc(json.loads(p.read_text()))
        for d in extra_docs:
            merge_doc(d)
        halves={}
        for folder in [ROOT/'data/raw/cfb/summary',ROOT/'research/codex_allsports_2026-11-02/sources/cfb_summary']:
            for p in sorted(folder.glob('*.json')):
                if '.receipt.' in p.name:continue
                d=json.loads(p.read_text());comp=d.get('header',{}).get('competitions',[{}])[0]
                if not comp.get('status',{}).get('type',{}).get('completed'):continue
                scores={}
                for t in comp.get('competitors',[]):
                    q=[num(x.get('value',x.get('displayValue'))) for x in t.get('linescores',[])]
                    if len(q)>=4 and None not in q[:2]:scores[t['homeAway']]=sum(q[:2])
                if len(scores)==2:halves[str(comp['id'])]=scores
        games=[]
        for d in extra_docs:
            comp=d.get('header',{}).get('competitions',[{}])[0];scores={}
            for t in comp.get('competitors',[]):
                q=[num(x.get('value',x.get('displayValue'))) for x in t.get('linescores',[])]
                if len(q)>=4 and None not in q[:2]:scores[t['homeAway']]=sum(q[:2])
            if len(scores)==2:halves[str(comp['id'])]=scores
        for g in by_id.values():
            if not g.get('completed') or len(g['teams'])!=2:continue
            h=next((t for t in g['teams'] if t['home']),g['teams'][0]);a=next(t for t in g['teams'] if t['id']!=h['id'])
            if h['score'] is None or a['score'] is None:continue
            half=halves.get(g['event'],{})
            games.append(dict(gid=g['event'],date=g['date'],season=int(g['season']),home=h['id'],away=a['id'],
                              home_name=h.get('abbr'),away_name=a.get('abbr'),home_score=h['score'],away_score=a['score'],
                              h1_home=half.get('home'),h1_away=half.get('away'),neutral=g.get('neutral',False),
                              mac='15' in [str(t.get('conference_id')) for t in [h,a]],start_utc=g.get('kickoff')))
    for g in games:
        g.update(home=team_key(sport,g['home']),away=team_key(sport,g['away']))
    return sorted(games,key=lambda g:(g['date'],g['gid']))


class GameState:
    def __init__(self,sport):
        self.sport=sport;self.hist=defaultdict(list);self.elo=defaultdict(lambda:1500.)
        self.seasons={};self.asof='1900-01-01'

    def make(self,g):
        if self.asof>=g['date']:raise ValueError('Game feature look-ahead')
        default=3.1 if self.sport=='nhl' else 23. if self.sport=='nfl' else 28.
        x=[]
        for side in ['home','away']:
            team=g[side];h=self.hist[team]
            for n in [5,15]:
                current=[r for r in h if r['season']==g['season']][-n:]
                last=[r for r in h if r['season']<g['season']][-n:]
                for k in ['scored','allowed']:
                    prior=(sum(r[k] for r in last)+5*default)/(len(last)+5)
                    x.append((sum(r[k] for r in current)+5*prior)/(len(current)+5))
            x.extend([min(len([r for r in h if r['season']==g['season']]),30),
                      min(30,(date.fromisoformat(g['date'])-date.fromisoformat(h[-1]['date'])).days) if h else 7])
        def rating(team):
            return 1500+.65*(self.elo[team]-1500) if self.seasons.get(team)!=g['season'] else self.elo[team]
        x.extend([(rating(g['home'])-rating(g['away']))/400,float(g.get('neutral',False))])
        r=dict(g,x=x,features_asof=self.asof)
        h,a=g.get('home_score'),g.get('away_score')
        r.update(margin=h-a if None not in (h,a) else None,total=h+a if None not in (h,a) else None)
        hh,ha=g.get('h1_home'),g.get('h1_away')
        r.update(h1_margin=hh-ha if None not in (hh,ha) else None,h1_total=hh+ha if None not in (hh,ha) else None)
        return r

    def update(self,batch):
        days={r['date'] for r in batch}
        if len(days)!=1 or min(days)<=self.asof:raise ValueError('Whole new game date required')
        for g in batch:
            if None in (g.get('home_score'),g.get('away_score')):continue
            for side in ['home','away']:
                t=g[side]
                if self.seasons.get(t)!=g['season']:
                    self.elo[t]=1500+.65*(self.elo[t]-1500);self.seasons[t]=g['season']
            home_edge=35 if not g.get('neutral') else 0
            p=1/(1+10**(-(self.elo[g['home']]-self.elo[g['away']]+home_edge)/400))
            y=float(g['home_score']>g['away_score']) if g['home_score']!=g['away_score'] else .5
            delta=20*(y-p);self.elo[g['home']]+=delta;self.elo[g['away']]-=delta
            for side,other in [('home','away'),('away','home')]:
                self.hist[g[side]].append(dict(date=g['date'],season=g['season'],scored=g[side+'_score'],allowed=g[other+'_score']))
        self.asof=min(days)


def panel(games,sport):
    s=GameState(sport);out=[]
    for _,batch in groupby(games,key=lambda g:g['date']):
        batch=list(batch);out.extend(s.make(g) for g in batch);s.update(batch)
    return out,s


def specs(sport):
    puck=sport=='nhl'
    spread=[-1.5,1.5] if puck else [-13.5,-6.5,-2.5,2.5,6.5,13.5] if sport=='nfl' else [-27.5,-13.5,-6.5,6.5,13.5,27.5]
    totals=[3.5,4.5,5.5,6.5,7.5] if puck else [34.5,41.5,48.5,55.5] if sport=='nfl' else [34.5,41.5,48.5,55.5,62.5,69.5]
    team=[1.5,2.5,3.5,4.5] if puck else [13.5,20.5,27.5,34.5]
    out=[('MONEYLINE','margin',[0.]),('SPREAD','margin',spread),('TOTAL','total',totals),
         ('TEAM_TOTAL_HOME','home_score',team),('TEAM_TOTAL_AWAY','away_score',team)]
    if not puck:
        out.extend([('1H_SPREAD','h1_margin',[-13.5,-6.5,-2.5,2.5,6.5,13.5]),
                    ('1H_TOTAL','h1_total',[13.5,20.5,27.5,34.5]),
                    ('1H_TEAM_TOTAL_HOME','h1_home',[7.5,10.5,13.5,17.5]),
                    ('1H_TEAM_TOTAL_AWAY','h1_away',[7.5,10.5,13.5,17.5])])
    return out


def train_games(sport):
    CACHE.mkdir(exist_ok=True)
    games=load_games(sport);rows,_=panel(games,sport);artifacts={};outputs=[];folds=[]
    for market,target,lines in specs(sport):
        for year in (2025,2026):
            tr=[r for r in rows if r['season']<=year-2 and r.get(target) is not None]
            cal=[r for r in rows if r['season']==year-1 and r.get(target) is not None]
            test=[r for r in rows if r['season']==year and r.get(target) is not None]
            if min(len(tr),len(cal),len(test))<50:
                folds.append(dict(market=market,fold=year,status='insufficient real outcomes',n_train=len(tr),n_cal=len(cal),n_test=len(test)));continue
            assert max(r['date'] for r in tr)<min(r['date'] for r in cal)
            assert max(r['date'] for r in cal)<min(r['date'] for r in test)
            model=make_pipeline(StandardScaler(),Ridge(alpha=100.)).fit([r['x'] for r in tr],[r[target] for r in tr])
            mu=model.predict([r['x'] for r in test]);cmu=model.predict([r['x'] for r in cal])
            art=fit_distribution([r[target] for r in tr],model.predict([r['x'] for r in tr]),market,max(r['date'] for r in tr))
            art=calibrate(art,[r[target] for r in cal],cmu,lines,max(r['date'] for r in cal))
            # Moneylines are binary: the complementary side includes a tie until
            # the venue's actual tie/void rule is verified by the scorer.
            for line in lines:
                p,u,push=masses(mu,line,art);raw=masses(mu,line,art,False)[0]
                for j,r in enumerate(test):
                    if r[target]==line:continue
                    for side,pr,rr,truth in [('More',p[j],raw[j],r[target]>line),('Less',1-p[j] if market=='MONEYLINE' else u[j],1-raw[j],r[target]<line)]:
                        outputs.append(dict(sport=sport,market=market,fold=year,gid=r['gid'],date=r['date'],
                                            home=r['home'],away=r['away'],line=line,side=side,p=float(pr),raw_p=float(rr),
                                            y=int(truth),actual=r[target],mac=r.get('mac',False),weekday=date.fromisoformat(r['date']).weekday()))
            artifacts[(market,year)]=dict(model=model,distribution=art,target=target,lines=lines)
            folds.append(dict(market=market,fold=year,n_train=len(tr),n_cal=len(cal),n_test=len(test),training_cutoff=art['training_cutoff'],calibration_cutoff=art['calibration_cutoff']))
            print(sport,market,year,len(tr),len(cal),len(test),flush=True)
    with (CACHE/f'{sport}_game_models.pkl').open('wb') as f:pickle.dump(artifacts,f)
    write_rows(HERE/f'{sport}_game_oos.jsonl.gz',outputs)
    from common import summarize
    summary=summarize(outputs)
    dump(HERE/f'{sport}_game_metrics.json',dict(version=VERSION,folds=folds,metrics=summary,
         weekday_mac=summarize([r for r in outputs if r['mac'] and r['weekday'] in (1,2,3)]),
         saturday=summarize([r for r in outputs if r['weekday']==5])))
    return rows


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--sport',choices=['nhl','nfl','cfb'],required=True)
    train_games(p.parse_args().sport)
