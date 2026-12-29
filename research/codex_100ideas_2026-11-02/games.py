"""Independent score-history challengers at certified captured game lines.

No SBR scores or fitted serving artifacts are loaded. Historical score residuals
are legitimate training targets; historical unverified betting lines are not
evaluation contracts.
"""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
os.environ.setdefault('OMP_NUM_THREADS','1')
from lab import *
from collections import defaultdict, Counter
from itertools import groupby
import sqlite3
import sys
sys.path.insert(0, str(ROOT))
from scipy.stats import norm, t as student, skellam, poisson
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

METHODS = [
 ('G01','regularized_scores','Ridge expected scores rather than recent score means'),
 ('G02','empirical','Use empirical joint score residuals instead of Normal tails'),
 ('G03','student','Use Student t residuals with five degrees of freedom'),
 ('G04','recency_fit','Downweight score training seasons before 2023'),
 ('G05','robust_residual','Winsorize score residuals before estimating variance'),
 ('G06','heteroskedastic','Scale margin/total variance by forecast pace'),
 ('G07','home_split','Add prior home/away scoring splits'),
 ('G08','rest','Add team rest-day and back-to-back indicators'),
 ('G09','season_shrink','Retain last-season score priors through the first ten games'),
 ('G10','ensemble','Average recent-mean, Gaussian ridge and empirical ridge probabilities'),
 ('G11','discrete_scores','Use Poisson score differences/totals with learned mean scores'),
 ('G12','heavy_tail_mix','Mix 90% Gaussian score residuals with 10% double-variance residuals'),
]


def scores():
    snapshot=OUT/'official_score_history.json.gz'
    if snapshot.exists():
        with gzip.open(snapshot,'rt') as f:
            return json.load(f)
    all_games = {}
    # Independently completed official NBA scoreboard events; no box-derived
    # team-score fabrication, and no game_lines archive-source contamination.
    index = {}
    for folder in ['data/raw/nba_v2/scoreboard','data/raw/nba_v2/scoreboard_updates']:
        for f in sorted((ROOT/folder).glob('*.json')):
            for e in json.loads(f.read_text()).get('events',[]):
                c = e['competitions'][0]
                if not c.get('status',{}).get('type',{}).get('completed'):
                    continue
                teams = c.get('competitors',[])
                if len(teams)!=2 or any(not 1<=int(x['team']['id'])<=30 for x in teams):
                    continue
                h = next(x for x in teams if x['homeAway']=='home')
                a = next(x for x in teams if x['homeAway']=='away')
                day = stamp(e['date']).astimezone(__import__('zoneinfo').ZoneInfo('America/Los_Angeles')).date().isoformat()
                index[str(e['id'])] = dict(sport='nba', gid=str(e['id']), date=day,
                    season=int(day[:4])-(int(day[5:7])<8),
                    home=h['team']['displayName'].replace('LA Clippers','Los Angeles Clippers'),
                    away=a['team']['displayName'].replace('LA Clippers','Los Angeles Clippers'),
                    home_score=float(h['score']), away_score=float(a['score']))
    all_games['nba'] = sorted(index.values(), key=lambda r:(r['date'],r['gid']))
    from models.sport_priors.data import load
    for sport in ('nhl','nfl','cfb'):
        _, gg = load(sport)
        all_games[sport] = [dict(g,sport=sport) for g in gg if g['home_score'] is not None and g['away_score'] is not None]
    with gzip.open(snapshot,'wt') as f:
        json.dump(all_games,f)
    return all_games


def panel(games, sport):
    history = defaultdict(list)
    rows = []
    default = dict(nba=112.,nhl=3.,nfl=23.,cfb=28.)[sport]
    for day, gg in groupby(sorted(games,key=lambda r:(r['date'],r['gid'])), key=lambda r:r['date']):
        gg = list(gg)
        for g in gg:
            x, baseline, long_prior = [], [], []
            for side in ['home','away']:
                h = history[g[side]]
                cur = [r for r in h if r['season']==g['season']][-10:]
                prev = [r for r in h if r['season']==g['season']-1][-40:]
                old = h[-10:]
                for field in ['scored','allowed']:
                    prior = (sum(r[field] for r in prev)+5*default)/(len(prev)+5)
                    v = (sum(r[field] for r in cur)+5*prior)/(len(cur)+5)
                    vp = (sum(r[field] for r in cur)+10*prior)/(len(cur)+10)
                    x.append(v);long_prior.append(vp)
                x.append(min(len(cur),10))
                rest = min(14, (datetime.fromisoformat(day)-datetime.fromisoformat(h[-1]['date'])).days) if h else 7
                loc = [r for r in h if r['home']==(side=='home')][-20:]
                x.extend([rest,float(rest==1),
                          (sum(r['scored'] for r in loc)+5*default)/(len(loc)+5),
                          (sum(r['allowed'] for r in loc)+5*default)/(len(loc)+5)])
                baseline.extend([(sum(r[field] for r in old)+5*default)/(len(old)+5) for field in ['scored','allowed']])
            # Each side has seven columns; no current result enters x.
            mu0 = [(baseline[0]+baseline[3])/2, (baseline[2]+baseline[1])/2]
            muprior = [(long_prior[0]+long_prior[3])/2,(long_prior[2]+long_prior[1])/2]
            rows.append(dict(g,x=x,baseline=mu0,season_prior=muprior,
                             features_asof=max((r['date'] for s in ['home','away'] for r in history[g[s]]),default='1900-01-01')))
        for g in gg:
            for side,other in [('home','away'),('away','home')]:
                history[g[side]].append(dict(date=day,season=g['season'],scored=g[side+'_score'],
                    allowed=g[other+'_score'],home=side=='home'))
    return rows


def contracts():
    if (OUT/'game_line_extract.jsonl.gz').exists():
        raw=read_rows('game_line_extract.jsonl.gz')
    else:
      c = sqlite3.connect(f'file:{ROOT}/data/game_lines.db?mode=ro',uri=True)
      c.row_factory = sqlite3.Row
      raw = [dict(r) for r in c.execute("""select l.*,e.source_event_id,e.completed,
       r.home_score,r.away_score from game_lines l join game_events e using(event_key)
       left join game_results r using(event_key)
       order by l.fetched_at,l.event_key,l.market""")]
      c.close()
      write_rows('game_line_extract.jsonl.gz', raw)
    seen, rows, exc = set(), [], Counter()
    for r in raw:
        if r['closing_status'] != 'observed_pregame':
            exc['uncertified_pregame_or_archive'] += 1;continue
        if r['home_score'] is None or r['away_score'] is None or r['game_date'] >= '2026-11-02':
            exc['unsettled_or_incident_day'] += 1;continue
        meta = json.loads(r['notes'] or '{}')
        issue, start = stamp(r['fetched_at']), stamp(meta.get('start_utc'))
        if not issue or not start or issue >= start or not r['source'].startswith('espn_game_capture:pregame:'):
            exc['missing_strict_time_receipt'] += 1;continue
        key = (r['sport'],r['event_key'],r['market'],r['book_or_source'],r['line'])
        if key in seen:
            exc['repeat_contract_captures'] += 1;continue
        seen.add(key)
        if r['market'] == 'moneyline':
            actual, line = r['home_score']-r['away_score'], 0.
            pa,pb = american(r['home_price']),american(r['away_price'])
        elif r['market'] == 'spread':
            actual,line = r['home_score']-r['away_score'],-r['line']
            pa,pb = american(r['home_price']),american(r['away_price'])
        elif r['market'] == 'total':
            actual,line = r['home_score']+r['away_score'],r['line']
            pa,pb = american(r['over_price']),american(r['under_price'])
        else:
            exc['unsupported_market'] += 1;continue
        if actual == line:
            exc['push'] += 1;continue
        if pa is None or pb is None or r['price_assumed']:
            exc['missing_actual_two_sided_price'] += 1;continue
        rows.append(dict(r,sport=r['sport'].lower(),target_line=line,actual=actual,y=int(actual>line),
                         book_p=pa/(pa+pb),issued=issue.isoformat(),start=start.isoformat()))
    return rows, dict(exc), dict(Counter(r['sport']+':'+r['market'] for r in raw))


def probabilities(mu, residuals, rows, mode, baseline=False):
    out = []
    for i,r in enumerate(rows):
        target = 0 if r['market'] in {'moneyline','spread'} else 1
        center = mu[i,0]-mu[i,1] if target==0 else mu[i,0]+mu[i,1]
        residual = residuals[:,0]-residuals[:,1] if target==0 else residuals[:,0]+residuals[:,1]
        line = r['target_line']
        sd = max(float(np.std(residual)), .5)
        if mode == 'robust_residual':
            sd = max(float(np.std(np.clip(residual,*np.quantile(residual,[.025,.975])))),.5)
        if mode == 'heteroskedastic':
            reference_total = dict(nba=224.,nhl=6.,nfl=46.,cfb=56.)[r['sport']]
            sd *= math.sqrt(max(.5,min(1.5,(mu[i,0]+mu[i,1])/reference_total)))
        if mode == 'empirical':
            # Conditional on no push, retaining empirical lattice mass.
            simulated = np.round(center+residual)
            win = np.mean(simulated>line)
            push = np.mean(simulated==line)
            p = win/max(1-push,1e-9)
        elif mode == 'discrete_scores':
            if target==0:
                win = skellam.sf(math.floor(line),max(mu[i,0],.1),max(mu[i,1],.1))
                push = skellam.pmf(int(line),max(mu[i,0],.1),max(mu[i,1],.1)) if float(line).is_integer() else 0.
            else:
                win = poisson.sf(math.floor(line),max(sum(mu[i]),.1))
                push = poisson.pmf(int(line),max(sum(mu[i]),.1)) if float(line).is_integer() else 0.
            p = win/max(1-push,1e-9)
        else:
            # Integer official score margins/totals require explicit no-push
            # conditioning, not calling a push a losing side.
            def sf(z):
                if mode == 'student':
                    return student.sf(z,5,scale=math.sqrt(3/5))
                if mode == 'heavy_tail_mix':
                    return .9*norm.sf(z)+.1*norm.sf(z/math.sqrt(2))
                return norm.sf(z)
            if float(line).is_integer():
                win = sf((line+.5-center)/sd)
                push = sf((line-.5-center)/sd)-win
                p = win/max(1-push,1e-9)
            else:
                p = sf((line-center)/sd)
        out.append(np.clip(p,1e-6,1-1e-6))
    return np.array(out)


def run():
    save('game_experiment_spec.json',dict(methods=METHODS,training='official score histories through 2023',
        residual_calibration='2024-2025 official scores; no historical betting-line labels used',
        evaluation='observed_pregame receipts only, completed before Nov 2 PT; actual captured ML/spread/total',
        normal_lines='captured sportsbook full-game main lines; no synthetic team-total or live lines'))
    gg = scores()
    cc, exclusions, inventory = contracts()
    results, predictions, coverage = [], [], {}
    for sport in ['nba','nhl','nfl','cfb']:
        pp = panel(gg[sport],sport)
        train = [r for r in pp if r['season']<=2023]
        cal = [r for r in pp if r['season'] in (2024,2025)]
        byid = {str(r['gid']):r for r in pp}
        # NHL official API game IDs differ from ESPN; verify exact team/date.
        bymatch = {(r['date'],r['home'],r['away']):r for r in pp}
        joined = []
        for r in cc:
            if r['sport']!=sport:
                continue
            match = byid.get(str(r['source_event_id'])) or bymatch.get((r['game_date'],r['home'],r['away']))
            if match and match['features_asof'] < r['game_date'] and match['date']==r['game_date']:
                if match['home_score']==r['home_score'] and match['away_score']==r['away_score']:
                    joined.append(dict(r,features=match))
        coverage[sport] = dict(score_games=len(pp),train_games=len(train),residual_games=len(cal),
            strict_contracts=sum(r['sport']==sport for r in cc),joined=len(joined),
            games=len({r['event_key'] for r in joined}),markets=dict(Counter(r['market'] for r in joined)))
        if not joined or len(train)<100 or len(cal)<100:
            for ident,mode,desc in METHODS:
                results.append(dict(id=ident+':'+sport,idea=desc,sport=sport,status='BLOCKED',reason='no certified joined contracts or insufficient prior scores'))
            continue
        x,y = np.array([r['x'] for r in train]),np.array([[r['home_score'],r['away_score']] for r in train])
        xc,yc = np.array([r['x'] for r in cal]),np.array([[r['home_score'],r['away_score']] for r in cal])
        xt = np.array([r['features']['x'] for r in joined])
        # Exclude rest/home-split columns from the ordinary baseline model.
        basic = [0,1,2,7,8,9]
        model = make_pipeline(StandardScaler(),Ridge(alpha=100.))
        model.fit(x[:,basic],y)
        resid = yc-model.predict(xc[:,basic])
        mu = model.predict(xt[:,basic])
        mb = np.array([r['features']['baseline'] for r in joined])
        rb = yc-np.array([r['baseline'] for r in cal])
        pb = probabilities(mb,rb,joined,'regularized_scores')
        truth = np.array([r['y'] for r in joined])
        for ident,mode,desc in METHODS:
            means, residuals = mu,resid
            if mode in {'rest','home_split','recency_fit'}:
                cols = [0,1,2,7,8,9]+([3,4,10,11] if mode=='rest' else [5,6,12,13] if mode=='home_split' else [])
                mm = make_pipeline(StandardScaler(),Ridge(alpha=100.))
                weights = np.array([.5 if r['season']<2023 else 1. for r in train]) if mode=='recency_fit' else np.ones(len(train))
                mm.fit(x[:,cols],y,ridge__sample_weight=weights)
                means,residuals = mm.predict(xt[:,cols]),yc-mm.predict(xc[:,cols])
            elif mode=='season_shrink':
                means = np.array([r['features']['season_prior'] for r in joined])
                residuals = yc-np.array([r['season_prior'] for r in cal])
            q = probabilities(means,residuals,joined,mode)
            if mode=='ensemble':
                q = (pb+probabilities(mu,resid,joined,'regularized_scores')+probabilities(mu,resid,joined,'empirical'))/3
            b,a = metrics(pb,truth),metrics(q,truth)
            groups = [r['event_key'] for r in joined]
            output = dict(id=ident+':'+sport,idea=desc,sport=sport,status='TESTED_RESEARCH_ONLY',
                before=b,after=a,brier_delta=a['brier']-b['brier'],logloss_delta=a['logloss']-b['logloss'],
                game_cluster_delta_95=interval(losses(q,truth)-losses(pb,truth),groups),by_market={})
            for market in ['moneyline','spread','total','team_total']:
                ix = np.array([i for i,r in enumerate(joined) if r['market']==market],int)
                output['by_market'][market] = dict(before=metrics(pb[ix],truth[ix]),after=metrics(q[ix],truth[ix]))
            results.append(output)
            for i,r in enumerate(joined):
                predictions.append({k:r[k] for k in ['sport','event_key','game_date','market','line','y','book_p','issued','start']}
                    | dict(experiment=ident,p=float(q[i]),baseline=float(pb[i]),features_asof=r['features']['features_asof']))
        print('game',sport,coverage[sport],flush=True)
    save('game_coverage.json',dict(coverage=coverage,exclusions=exclusions,inventory=inventory,
        live='No certified as-of state joined to live quotes; blocked.',
        team_totals='No captured team-total rows in game_lines.db; blocked.'))
    save('game_results.json',results)
    write_rows('game_predictions.jsonl.gz',predictions)
    table_csv('game_tests.csv',[{k:r.get(k) for k in ['id','sport','idea','status','brier_delta','logloss_delta']} for r in results])


if __name__=='__main__':
    run()
