"""Prior-only feature calibration and fixed-rule OOS certification.

Mixed legacy model versions remain diagnostic. Wilson units are distinct games,
not repeated displays, venues, protected duplicates, players, or rungs.
"""
import argparse
from collections import Counter, defaultdict
from datetime import timedelta
import json
import math
from pathlib import Path
import sqlite3
import sys
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
import joblib

sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, HERE, PT, digest, key, now, read, stamp, wilson, write
from research.megaparlay.features import Context, stable_low_rung
from research.megaparlay.score import game_forecasts, canon

NUMERIC = ['logit', 'rung_ratio', 'projected_minutes', 'minutes_sd10', 'minutes_q10',
           'projected_minutes_confidence', 'history_n', 'current_season_games', 'back_to_back',
           'role_change_minutes', 'team_changed', 'injury_news_known', 'injury_news_age_hours',
           'blowout_probability', 'forecast_age_hours', 'few_current_games', 'newcomer_without_prior', 'stat_history_age_days']
CATEGORICAL = ['sport', 'market', 'selection', 'injury_status', 'lineup_status']


def frame(rows, risk=True):
    values=[]
    for r in rows:
        p=min(.999999,max(.000001,r['p'])); f=r.get('risk_features',{})
        mu=r.get('projected_stat'); line=r.get('line')
        d=dict(f, logit=math.log(p/(1-p)), rung_ratio=line/mu if mu and mu>0 and line is not None else None,
               sport=r['sport'],market=r['market'],selection=r['selection'])
        values.append({k:(float(d[k]) if d.get(k) is not None else np.nan) for k in NUMERIC} |
                      {k:str(d.get(k) or 'unknown') for k in CATEGORICAL})
    return pd.DataFrame(values)


def model(risk=True):
    nums=NUMERIC if risk else ['logit']
    return make_pipeline(ColumnTransformer([
        ('num',make_pipeline(SimpleImputer(strategy='constant',fill_value=-1,add_indicator=True),StandardScaler()),nums),
        ('cat',OneHotEncoder(handle_unknown='ignore'),CATEGORICAL if risk else ['sport','market','selection'])]),
        LogisticRegression(C=.1,max_iter=1500))


def summary(rows, pfield='p'):
    n=len(rows);w=sum(r['y'] for r in rows)
    if not n:
        return dict(n=0,games=0,wins=0,hit=None,wilson95=wilson(0,0))
    ps=np.clip([r[pfield] for r in rows],1e-7,1-1e-7); y=np.array([r['y'] for r in rows])
    return dict(n=n,wins=w,hit=w/n,wilson95=wilson(w,n),
                games=len({(r['sport'],r['event_id']) for r in rows}),
                dates=len({r['day'] for r in rows}),mean_p=float(np.mean(ps)),
                brier=float(np.mean((ps-y)**2)),logloss=float(np.mean(-y*np.log(ps)-(1-y)*np.log(1-ps))))


def game_units(rows):
    # Earliest displayed opportunity per physical game; tie-breaks contain no y.
    out={}
    for r in sorted(rows,key=lambda r:(r['issued'],r['player'] or '',r['market'],float(r.get('line') or 0),r['id'])):
        out.setdefault((r['sport'],r['event_id']),r)
    return list(out.values())


def date_interval(rows):
    days=sorted({r['day'] for r in rows})
    if len(days)<2:
        return [0.,1.]
    groups=[[r['y'] for r in rows if r['day']==d] for d in days]
    rng=np.random.default_rng(20261104)
    hits=[]
    for _ in range(2000):
        a=[groups[i] for i in rng.integers(0,len(days),len(days))]
        hits.append(sum(sum(x) for x in a)/sum(len(x) for x in a))
    return np.quantile(hits,[.025,.975]).tolist()


def extract():
    sys.path.insert(0,str(ROOT/'scripts'))
    from model_reliability import model_source, load as all_sources
    c=sqlite3.connect((ROOT/'data/master.db').resolve().as_uri()+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
    seen=set(); rows=[]; excluded=Counter(); schedules={}
    for row in c.execute("""select p.*,e.start_utc as event_start,e.home_abbr,e.away_abbr from pick_log p
                           join events e using(event_id) where p.result in ('win','loss') and p.model_prob is not null
                           order by p.shown_at,p.id"""):
        r=dict(row); issued=stamp(r['shown_at']);start=stamp(r['event_start']);graded=stamp(r['graded_at'])
        if not issued or not start or issued>=start or 'placed_in_game' in (r['flags'] or ''):
            excluded['in_game_or_missing_time']+=1;continue
        if not model_source(r) or not 0<r['model_prob']<1:
            excluded['not_own_model']+=1;continue
        unit=(r['league'],r['event_id'],key(r['player'] or ''),r['market'],r['selection'],r['line'])
        if unit in seen:
            excluded['duplicate_contract_display_or_venue']+=1;continue
        seen.add(unit);day=start.astimezone(PT).date().isoformat()
        if day>'2026-11-04':
            excluded['future_slate']+=1;continue
        rr=dict(id=r['id'],sport=r['league'],event_id=str(r['event_id']),player=r['player'],market=r['market'],
                selection=r['selection'],line=r['line'],projected_stat=r['projected_stat'],
                p=r['model_prob'],y=int(r['result']=='win'),issued=r['shown_at'],start=r['event_start'],
                graded=r['graded_at'],day=day,venue=r['venue'],model_version=r['model_version'],flags=r['flags'],
                entry_snapshot=json.loads(r['entry_snapshot_json'] or '{}'))
        rows.append(rr)
        if r['league']=='nba' and r['home_abbr'] and r['away_abbr']:
            schedules[r['event_id']]=dict(event_id=str(r['event_id']),day=day,season=int(day[:4])-(int(day[5:7])<8),
                model_home=canon(r['home_abbr']),model_away=canon(r['away_abbr']))
    # All frozen-list/locked-forecast/pick sources are retained in an audit,
    # rather than pooled as independent trials for this prop classifier.
    audit=all_sources(c);c.close()
    return rows, excluded, list(schedules.values()), dict(total=len(audit),by_source=dict(Counter(r['source'] for r in audit)))


def run(out):
    out=Path(out)
    if out.exists():raise ValueError('Use a new calibration run folder')
    write(out/'protocol.json',dict(frozen_at=now(),train_through='2026-10-27',embargo='2026-10-28',
        calibration='2026-10-29 through 2026-10-30; only labels settled before Oct31 00:00 PT',
        test='2026-10-31 through 2026-11-04; never used to fit or choose rules',
        rule='stable_low_rung in features.py, fixed thresholds, no holdout tuning',
        target=.90,min_validation_games=100,min_test_games=100,
        multiplicity='Bonferroni two-sided family 95% for all predeclared sport/stat/side/rule cells',
        limitation='Retrospective OOS windows have been viewed in earlier research. Fresh prospective validation remains required.',
        features=NUMERIC+CATEGORICAL,code_hash={n:digest(HERE/n) for n in ('calibrate.py','features.py')}))
    rows,excluded,schedules,audit=extract();ctx=Context()
    gm=game_forecasts('nba',schedules)
    pred_cache={}
    for r in rows:
        day=r['day'];p=ROOT/f'data/predictions/{r["sport"]}_{day}.json'
        cache_key=(r['sport'],day)
        if cache_key not in pred_cache:
            pred_cache[cache_key]=read(p) if p.exists() else {}
        d=pred_cache[cache_key];player={}
        # As-of capture matters more than date label; never use a regenerated
        # daily prediction from later in the day to explain an earlier pick.
        if stamp(d.get('generated')) and stamp(d['generated'])<=stamp(r['issued']):
            player=next((v for v in d.get('players',{}).values() if key(v['display'])==key(r['player'])),{})
        team=player.get('team')
        if not team and r['sport']=='nba':
            pid=ctx.lookup.get(key(r['player']));h=[x for x in ctx.players.get(('nba',pid),[]) if x['day']<day]
            team=h[-1]['team'] if h else None
        f=ctx.features(r['sport'],r['player'],day,r['issued'],r['event_id'],team,player)
        meta=gm.get(r['event_id']);f['blowout_probability']=meta[2]['blowout_probability'] if meta else None
        f['forecast_age_hours']=(stamp(r['issued'])-stamp(d['generated'])).total_seconds()/3600 if player else None
        r['risk_features']=f
        # News-free snapshots remain unknown. Never turn absence of archived
        # injury evidence into a verified healthy historical observation.
    write(out/'rows.json.gz',rows)
    embargo_end=stamp('2026-10-29T00:00:00-07:00');test_start=stamp('2026-10-31T00:00:00-07:00')
    train=[r for r in rows if r['day']<='2026-10-27' and stamp(r['graded']) and stamp(r['graded'])<embargo_end]
    cal=[r for r in rows if '2026-10-29'<=r['day']<='2026-10-30' and stamp(r['graded']) and stamp(r['graded'])<test_start]
    test=[r for r in rows if '2026-10-31'<=r['day']<='2026-11-04']
    if not train or not cal or not test:raise ValueError('Missing chronological window')
    baseline=model(False).fit(frame(train),[r['y'] for r in train]);risk=model(True).fit(frame(train),[r['y'] for r in train])
    fitted=[]
    for estimator in (baseline,risk):
        z=estimator.decision_function(frame(cal));c=LogisticRegression(C=.1,max_iter=1000).fit(z.reshape(-1,1),[r['y'] for r in cal]);fitted.append(c)
    for subset in (cal,test):
        for est,c,field in zip((baseline,risk),fitted,('baseline_p','risk_p')):
            pp=c.predict_proba(est.decision_function(frame(subset)).reshape(-1,1))[:,1]
            for r,p in zip(subset,pp):r[field]=float(p)
    joblib.dump(dict(model=risk,calibrator=fitted[1],numeric=NUMERIC,categorical=CATEGORICAL,
                    available_after=now(),status='research_only',train_through='2026-10-27'),out/'risk_model.joblib')
    groups=[('nba',m,s,rule) for m in ('PROP:player_points','PROP:player_rebounds','PROP:player_assists','PROP:player_threes')
            for s in ('over','under') for rule in ('raw85','risk90','stable_low_rung')]
    from scipy.stats import norm
    z=float(norm.ppf(1-.05/(2*len(groups))))
    certificates=[]
    for sport,market,side,rule in groups:
        def choose(rr):
            return [r for r in rr if (r['sport'],r['market'],r['selection'])==(sport,market,side)
                    and (r['p']>=.85 if rule=='raw85' else r['risk_p']>=.90 if rule=='risk90' else
                         side=='over' and r['risk_p']>=.90 and stable_low_rung(r))]
        validation=game_units(choose(cal));holdout=game_units(choose(test))
        vc=wilson(sum(r['y'] for r in validation),len(validation),z)
        tc=wilson(sum(r['y'] for r in holdout),len(holdout),z)
        passes=len(validation)>=100 and len(holdout)>=100 and min(vc[0],tc[0])>=.90
        certificates.append(dict(id='|'.join((sport,market,side,rule)),sport=sport,market=market,side=side,rule=rule,
            validation=summary(validation,'risk_p'),test=summary(holdout,'risk_p'),
            simultaneous_validation_wilson95=vc,simultaneous_test_wilson95=tc,
            test_date_block95=date_interval(holdout),statistical_pass=passes,
            eligible=False,why='No matched current-model selected-tail prospective evidence',mode='pregame',floor=.90))
    diagnostics={}
    for label, pred in [('raw85',lambda r:r['p']>=.85),('raw85_90',lambda r:.85<=r['p']<.90),
          ('stable_minutes',lambda r:(r['risk_features'].get('minutes_q10') or 0)>=24),
          ('unstable_minutes',lambda r:(r['risk_features'].get('minutes_q10') or 0)<24),
          ('few_current_games',lambda r:r['risk_features']['few_current_games']),
          ('back_to_back',lambda r:r['risk_features'].get('back_to_back')==1),
          ('role_change_gt3',lambda r:abs(r['risk_features'].get('role_change_minutes') or 0)>3),
          ('blowout_gt25',lambda r:(r['risk_features'].get('blowout_probability') or 0)>.25),
          ('injury_flag',lambda r:str(r['risk_features'].get('injury_status') or '').lower() in ('questionable','doubtful','out'))]:
        rr=[r for r in test if r['sport']=='nba' and r['selection']=='over' and pred(r)]
        diagnostics[label]=dict(all_contracts=summary(rr),game_units=summary(game_units(rr)))
    live=read(ROOT/'research/codex_live_2026-11-03/safe_rules_test.json')
    results=dict(extracted=now(),rows=len(rows),excluded=dict(excluded),all_source_audit=audit,
        train=summary(train),calibration=summary(cal),test_raw=summary(test),
        test_baseline=summary(test,'baseline_p'),test_risk=summary(test,'risk_p'),
        diagnostics=diagnostics,feature_availability={k:sum(r['risk_features'].get(k) is not None for r in rows) for k in NUMERIC[2:]},
        statistical_certified=sum(c['statistical_pass'] for c in certificates),deployable_certified=0,
        live_rebounds_reference=next(x for x in live if x['family']=='reb'),
        live_scope='Fixed live clocks, starter on court, <4 fouls, <15 margin, >=3 teammates starting/on court, >=5 prior games, 1-2 needed, >=4 minutes remaining; not a pregame certificate.',
        explanation='85% -> 70.6% is the legacy pooled-over logistic reliability transform (slope .4776), not a measured causal attribution to any one risk feature. Historical selected models/venues/rungs and conditional participation differ.',
        limitations=['Sparse current-season independent games','Unknown archived injury/lineup states retained as unknown',
                    'Minutes history conditional on positive minutes; DNP/scalar settlement needs separate participation evidence',
                    'Feature associations are descriptive, not causal; legacy model versions not interchangeable',
                    'No fresh unseen prospective outcomes or executable combo quotes'])
    write(out/'results.json',results);write(out/'certificates.json',certificates);write(out/'test_rows.json.gz',test)
    feature_names=risk[0].get_feature_names_out();coef=risk[1].coef_[0]
    write(out/'coefficients.json',dict(zip(feature_names,coef.tolist())))
    print(json.dumps({k:results[k] for k in ('rows','train','calibration','test_raw','test_baseline','test_risk','statistical_certified','deployable_certified')},indent=2))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);a=ap.parse_args();run(a.out)
