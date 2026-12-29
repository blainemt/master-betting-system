"""Chronological score forecaster and fail-closed game-line admission.

This module never calls an exchange, opens a DB for writing, or creates a ticket.
Use forecast() for research probabilities; use probability() for ticket admission.
SPREAD line is the signed handicap of the selected home/away team.
"""
from collections import defaultdict
from datetime import date
from itertools import groupby
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import math

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit, ndtr

ROOT = Path(__file__).resolve().parents[1]
VERSION = 'gamelines-rebuild-v2'
ARTIFACT = ROOT / 'research/gamelines_rebuild_2026_11_04/production_artifacts.json'
REGISTRY = ROOT / 'research/gamelines_certified_buckets.json'
BUCKETS = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0000001)]
STALE_SNAPSHOT_DAYS = 3  # nhl/cbb have no refresh path yet; abstain rather than use stale history
DEFAULTS = {'nba': (100., 112., 11.5), 'nhl': (1., 3., 1.8), 'cbb': (68., 105., 11.)}


def bucket(p):
    return next((f'{lo:.0%}-{min(hi,1):.0%}' for lo, hi in BUCKETS if lo <= p < hi), None)


def wilson(wins, n):
    if not n:
        return [None, None]
    z = 1.959963984540054
    p = wins / n
    den = 1 + z*z/n
    center = (p + z*z/(2*n))/den
    radius = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))/den
    return [max(0., center-radius), min(1., center+radius)]


def panel(games, sport):
    """Shrink early pace/efficiency to previous season AND league, date-batched."""
    history, league, out = defaultdict(list), defaultdict(lambda: defaultdict(lambda: [0.,0])), []
    pace0, eff0, _ = DEFAULTS[sport]
    for day, batch in groupby(sorted(games, key=lambda g: (g['date'], g['gid'])), key=lambda g: g['date']):
        batch = list(batch)
        for g in batch:
            def league_mean(field, default):
                old = [league[s][field] for s in range(g['season']-2,g['season'])]
                total, n = (sum(r[i] for r in old) for i in (0,1))
                prior = total/n if n else default
                total, n = league[g['season']][field]
                return (total+200*prior)/(n+200)
            lp = league_mean('pace', pace0)
            le = league_mean('eff', eff0)
            states, asofs = [], []
            for side in ('home', 'away'):
                h = history[g[side]]
                current = [r for r in h if r['season'] == g['season']][-30:]
                prev = [r for r in h if r['season'] == g['season']-1][-60:]
                state = {'n': len(current)}
                for field, default, strength in [('pace', lp, 25.), ('off', le, 20.), ('def', le, 20.)]:
                    vals = [r[field] for r in prev if r.get(field) is not None]
                    prior = .65 * ((sum(vals)+20*default)/(len(vals)+20)) + .35*default
                    vals = [r[field] for r in current if r.get(field) is not None]
                    state[field] = (sum(vals)+strength*prior)/(len(vals)+strength)
                state['rest'] = min(7, (date.fromisoformat(day)-date.fromisoformat(h[-1]['date'])).days) if h else 7
                if h:
                    asofs.append(h[-1]['date'])
                states.append(state)
            h, a = states
            pace = (h['pace']+a['pace'])/2
            if sport == 'cbb':
                bh = (g['raw_total']+g['raw_margin'])/2
                ba = (g['raw_total']-g['raw_margin'])/2
                pace = g['predicted_pace']
                n = g['min_games']
            else:
                multiplier = pace/100 if sport == 'nba' else 1.
                bh = multiplier*(h['off']+a['def']-le)
                ba = multiplier*(a['off']+h['def']-le)
                hca = (1.25 if sport == 'nba' else .08) * (not g.get('neutral', False))
                bh += hca
                ba -= hca
                n = min(h['n'], a['n'])
            early = n < 10
            # No target-game participation/pace/injury outcome enters these fields.
            x = [1., bh+ba, bh-ba, float(h['rest']==1), float(a['rest']==1),
                 min(h['rest'],4), min(a['rest'],4), float(early), pace]
            out.append(dict(g, x=x, base_home=bh, base_away=ba, predicted_pace=pace,
                            min_games=n, early=early, features_asof=max(asofs, default='1900-01-01'),
                            home_rest=h['rest'], away_rest=a['rest'], injury_context='unknown'))
        for g in batch:
            if g.get('home_score') is None or g.get('away_score') is None:
                continue
            gp = g.get('pace')
            if sport == 'nhl':
                gp = 1.
            effs = []
            for side, other in [('home','away'), ('away','home')]:
                if sport == 'nhl':
                    off, defense = g[side+'_score'], g[other+'_score']
                elif sport == 'nba':
                    off, defense = g.get(side+'_eff'), g.get(other+'_eff')
                else:
                    off = defense = None
                history[g[side]].append(dict(date=day, season=g['season'], pace=gp, off=off, **{'def':defense}))
                if off is not None:
                    effs.append(off)
            for field, value in [('pace',gp),('eff',float(np.mean(effs)) if effs else None)]:
                if value is not None:
                    league[g['season']][field][0] += value
                    league[g['season']][field][1] += 1
    return out


def fit_mean(rows, sport):
    """Learn rest/mean correction only on earlier games; never fit residual SD here."""
    if len(rows) < 200:
        return None
    x = np.asarray([r['x'] for r in rows], float)
    b = np.asarray([[r['base_home'], r['base_away']] for r in rows])
    y = np.asarray([[r['home_score'], r['away_score']] for r in rows])-b
    center, scale = x.mean(0), np.maximum(x.std(0), .1)
    center[0], scale[0] = 0, 1
    z = (x-center)/scale
    penalty = np.eye(x.shape[1])*100
    penalty[0,0] = 1e-6
    coef = np.linalg.solve(z.T@z+penalty, z.T@y)
    return dict(center=center.tolist(), scale=scale.tolist(), coef=coef.tolist(),
                cutoff=max(r['date'] for r in rows), n=len(rows), sport=sport)


def mean(row, artifact):
    base = np.array([row['base_home'], row['base_away']])
    if artifact is None:
        return base
    if artifact['cutoff'] >= row['date']:
        raise ValueError('Mean fit includes the forecast date')
    return base + ((np.asarray(row['x'])-artifact['center'])/artifact['scale']) @ np.asarray(artifact['coef'])


def mean_bias(prior_predictions, month):
    """Season drift from earlier OOF errors under the SAME monthly mean fit.

    Fifty zero-centered pseudo-games prevent a single surprising result from
    shifting tomorrow's entire slate. Caller scores a whole day before update.
    """
    previous=[r['base_residual'] for r in prior_predictions if r['date'].startswith(month)]
    return np.sum(previous,axis=0)/(len(previous)+50) if previous else np.zeros(2)


def covariance(prior_predictions, sport, early):
    """Paired OOF residuals; early-season variance shrinks to full OOF variance."""
    floor = DEFAULTS[sport][2]
    residuals = np.array([r['residual'] for r in prior_predictions], float)
    if len(residuals) < 100:
        return np.eye(2)*floor*floor, len(residuals)
    # Mean-squared errors retain bias uncertainty instead of silently centering it away.
    full = residuals.T @ residuals / len(residuals)
    local = np.array([r['residual'] for r in prior_predictions if r['early']==early], float)
    cov = (local.T@local + 200*full)/(len(local)+200) if len(local) else full
    sd = np.maximum(np.sqrt(np.diag(cov)), floor)
    rho = float(np.clip(cov[0,1]/math.sqrt(cov[0,0]*cov[1,1]), -.6, .6))
    # Positive definite by construction, with an explicit floor on team-score SD.
    return np.array([[sd[0]**2, rho*sd[0]*sd[1]], [rho*sd[0]*sd[1], sd[1]**2]]), len(residuals)


@lru_cache(maxsize=8)
def _nhl_mass(mh, ma, vh, va, cv):
    from scipy.stats import multivariate_normal
    bound = np.r_[-np.inf, np.arange(.5, 22, 1), np.inf]
    hh, aa = np.meshgrid(bound,bound,indexing='ij')
    cdf = multivariate_normal.cdf(np.c_[hh.ravel(),aa.ravel()], mean=[mh,ma],
        cov=[[vh,cv],[cv,va]], rng=np.random.default_rng(741)).reshape(hh.shape)
    mass = np.maximum(0.,np.diff(np.diff(cdf,axis=0),axis=1))
    np.fill_diagonal(mass,0.)
    mass /= mass.sum()
    h,a = np.indices(mass.shape)
    return h,a,mass


def raw_probability(mu, cov, sport, market, selection, line=0., team=None):
    """Discrete-score continuity correction; explicit win/loss/push masses.

    NBA/CBB final margin is conditioned on no tie. NHL uses the discrete joint
    rounded-score distribution so team scores cannot go negative and OT finals
    do not tie. The same covariance feeds ALL market projections.
    """
    if not math.isfinite(float(line)) or selection not in ('home','away','over','under'):
        raise ValueError('Invalid selection/line')
    if market in ('ML','SPREAD') and selection not in ('home','away'):
        raise ValueError('Choose home/away for ML/spread')
    if market in ('TOTAL','TEAM_TOTAL') and selection not in ('over','under'):
        raise ValueError('Choose over/under for a total')
    if market == 'TEAM_TOTAL' and team not in ('home','away'):
        raise ValueError('Team total needs home/away team')
    if sport == 'nhl':
        # Deterministic integration of correlated rounded normals on nonnegative
        # score cells. Scores <=0.5 map to 0. Condition full games on no ties.
        h,a,mass = _nhl_mass(float(mu[0]),float(mu[1]),float(cov[0,0]),float(cov[1,1]),float(cov[0,1]))
        if market in ('ML','SPREAD'):
            v = (h-a if selection=='home' else a-h) + (line if market=='SPREAD' else 0)
        elif market == 'TOTAL':
            v = h+a-line
        elif market == 'TEAM_TOTAL':
            v = (h if team=='home' else a)-line
        else:
            raise ValueError('Unsupported market')
        if market in ('TOTAL','TEAM_TOTAL') and selection=='under':
            v = -v
        return dict(win=float(mass[v>0].sum()), loss=float(mass[v<0].sum()), push=float(mass[v==0].sum()))
    if market in ('ML','SPREAD'):
        direction = 1 if selection=='home' else -1
        m = direction*(mu[0]-mu[1])
        variance = cov[0,0]+cov[1,1]-2*cov[0,1]
        threshold = -line if market=='SPREAD' else 0.
        no_ties = True
    elif market == 'TOTAL':
        m = mu[0]+mu[1]
        variance = cov[0,0]+cov[1,1]+2*cov[0,1]
        threshold, no_ties = line, False
    elif market == 'TEAM_TOTAL':
        index = int(team=='away')
        m, variance, threshold, no_ties = mu[index], cov[index,index], line, False
    else:
        raise ValueError('Unsupported market')
    sd = math.sqrt(variance)
    win = ndtr((m-(math.floor(threshold)+.5))/sd)
    loss = ndtr(((math.ceil(threshold)-.5)-m)/sd)
    zero = ndtr((.5-m)/sd)-ndtr((-.5-m)/sd)
    if no_ties:
        win = (win-(zero if threshold < 0 else 0))/(1-zero)
        loss = (loss-(zero if threshold > 0 else 0))/(1-zero)
    push = max(0., 1-float(win)-float(loss))
    if market in ('TOTAL','TEAM_TOTAL') and selection=='under':
        win, loss = loss, win
    return dict(win=float(win), loss=float(loss), push=push)


def calibration_key(market, selection):
    return market + ':' + ('home' if market in ('ML','SPREAD') else 'over')


def fit_calibration(rows, method='platt'):
    """Fit only on already OOF, earlier-season rows; one game has total weight 1."""
    rows = [r for r in rows if r['outcome'] in ('win','loss')]
    if len(rows) < 100 or len({r['gid'] for r in rows}) < 100:
        return dict(method='identity', n=len(rows), cutoff=None)
    counts = defaultdict(int)
    for r in rows:
        counts[r['gid']] += 1
    p = np.clip([r['raw_p'] for r in rows], 1e-5, 1-1e-5)
    y = np.array([r['outcome']=='win' for r in rows], float)
    w = np.array([1/counts[r['gid']] for r in rows])
    meta = dict(method=method, n=len(rows), games=len(counts), cutoff=max(r['date'] for r in rows))
    if method == 'isotonic':
        from sklearn.isotonic import IsotonicRegression
        iso = IsotonicRegression(y_min=.001, y_max=.999, out_of_bounds='clip').fit(p, y, sample_weight=w)
        return dict(meta, x=iso.X_thresholds_.tolist(), y=iso.y_thresholds_.tolist())
    x = logit(p)
    def objective(theta):
        a, b = theta
        z = a+b*x
        loss = np.sum(w*(np.logaddexp(0,z)-y*z)) + 2*(a*a+(b-1)**2)
        grad = np.array([np.sum(w*(expit(z)-y)), np.sum(w*(expit(z)-y)*x)])+4*np.array([a,b-1])
        return loss, grad
    result = minimize(objective, [0.,1.], jac=True, bounds=[(-3,3),(.05,3)], method='L-BFGS-B')
    if not result.success:
        raise RuntimeError('Calibration optimizer failed: '+result.message)
    return dict(meta, intercept=float(result.x[0]), slope=float(result.x[1]))


def calibrate(p, artifact):
    if not artifact or artifact['method']=='identity':
        return float(p)
    if artifact['method']=='isotonic':
        return float(np.interp(p, artifact['x'], artifact['y']))
    return float(expit(artifact['intercept'] + artifact['slope']*logit(np.clip(p,1e-6,1-1e-6))))


def calibrated(p, artifact, selection):
    # A single canonical CDF per market: opposite sides remain complementary.
    return 1-calibrate(1-p,artifact) if selection in ('away','under') else calibrate(p,artifact)


def truth(row, contract):
    h, a = row.get('home_score'), row.get('away_score')
    if h is None or a is None:
        return 'pending'
    market, selection, line = contract['market'], contract['selection'], contract.get('line',0.)
    if market in ('ML','SPREAD'):
        v = (h-a if selection=='home' else a-h) + (line if market=='SPREAD' else 0.)
    elif market == 'TOTAL':
        v = h+a-line
    elif market == 'TEAM_TOTAL':
        v = (h if contract['team']=='home' else a)-line
    else:
        raise ValueError(market)
    if market in ('TOTAL','TEAM_TOTAL') and selection=='under':
        v = -v
    return 'win' if v>0 else 'loss' if v<0 else 'push'


def injury_adjustment(mu, cov, context):
    """Explicit pregame replacement-aware impacts, never actual participation.

    Each absent player's prior points must be supplied with expected lost-minute
    fraction and replacement scoring fraction. Such adjustments are research only
    until independently validated; the admission gate checks the context.
    """
    mu, cov = np.array(mu, float).copy(), np.array(cov, float).copy()
    for i, side in enumerate(('home','away')):
        for player in context.get(side+'_absences', []):
            impact = float(player['prior_points'])*float(player['lost_fraction'])*(1-float(player['replacement_fraction']))
            if (not all(math.isfinite(float(player[k])) for k in ('prior_points','lost_fraction','replacement_fraction'))
                    or not 0 <= player['lost_fraction'] <= 1 or not 0 <= player['replacement_fraction'] <= 1 or impact < 0):
                raise ValueError('Invalid replacement-aware injury impact')
            mu[i] -= impact
            cov[i,i] += (.5*impact)**2
    return mu, cov


def joint_probability(mu, cov, sport, contracts, *, draws=100000, seed=714):
    """Research joint score simulation. Never multiply same-game marginals.

    The marginal Platt maps do not define a calibrated joint distribution. Return
    the raw joint as a diagnostic and explicitly deny joint ticket admission.
    """
    if not isinstance(draws,int) or isinstance(draws,bool) or draws < 100000:
        raise ValueError('Joint probabilities require at least 100000 accepted simulations')
    contracts=list(contracts)
    if not contracts:
        raise ValueError('At least one contract required')
    # Validate selections and covariance before simulation. Bound memory even if
    # the caller requests millions of draws; ties do not count toward the minimum.
    mu,cov=np.asarray(mu,float),np.asarray(cov,float)
    if (mu.shape!=(2,) or cov.shape!=(2,2) or not np.isfinite(mu).all() or (mu<0).any() or not np.isfinite(cov).all()
            or not np.allclose(cov,cov.T) or np.linalg.eigvalsh(cov).min()<=0):
        raise ValueError('Finite means and positive definite score covariance required')
    for c in contracts:
        raw_probability(mu,cov,sport,c['market'],c['selection'],c.get('line',0.),c.get('team'))
    rng=np.random.default_rng(seed)
    wins=np.zeros(len(contracts),dtype=np.int64)
    joint_wins=accepted=0
    while accepted < draws:
        scores=np.maximum(0,np.rint(rng.multivariate_normal(mu,cov,size=min(25000,draws-accepted)))).astype(int)
        scores=scores[scores[:,0]!=scores[:,1]]
        h,a=scores.T
        joint=np.ones(len(scores),dtype=bool)
        for i,c in enumerate(contracts):
            market,side,line=c['market'],c['selection'],c.get('line',0.)
            if market in ('ML','SPREAD'):
                v=(h-a if side=='home' else a-h)+(line if market=='SPREAD' else 0.)
            elif market=='TOTAL':v=h+a-line
            else:v=(h if c['team']=='home' else a)-line
            if market in ('TOTAL','TEAM_TOTAL') and side=='under':v=-v
            event=v>0
            wins[i]+=event.sum()
            joint &= event
        joint_wins+=int(joint.sum())
        accepted+=len(scores)
    probabilities=(wins/draws).tolist()
    joint_p=joint_wins/draws
    return dict(raw_joint=joint_p,raw_marginals=probabilities,
        independent_product=float(np.prod(probabilities)),draws=draws,
        monte_carlo_se=math.sqrt(joint_p*(1-joint_p)/draws),
        monte_carlo_wilson_95=wilson(joint_wins,draws),
        eligible=False,reason='same_game_joint_not_certified',version=VERSION)


def admit(sport, market, selection, p, *, model_version, date, early=True,
          injury_context='unknown', registry_path=REGISTRY, artifact_sha256=None):
    """Every missing, stale, wrong-version or uncertified cell rejects the leg."""
    if (not isinstance(p,(int,float)) or isinstance(p,bool) or not math.isfinite(p) or not 0 <= p <= 1):
        return dict(eligible=False,reason='invalid_model_probability')
    try:
        registry = json.loads(Path(registry_path).read_text())
        if (not isinstance(registry,dict) or not isinstance(registry.get('cells'),dict)
                or not isinstance(registry.get('valid_from'),str) or not isinstance(registry.get('valid_through'),str)):
            raise ValueError('Invalid registry schema')
    except (OSError, ValueError, TypeError):
        return dict(eligible=False, reason='missing_or_invalid_certification_registry')
    if registry.get('model_version') != model_version or model_version != VERSION:
        return dict(eligible=False, reason='model_version_not_certified')
    if artifact_sha256 is None:
        try:
            artifact_sha256=hashlib.sha256(ARTIFACT.read_bytes()).hexdigest()
        except OSError:
            return dict(eligible=False,reason='model_artifact_missing')
    if artifact_sha256 != registry.get('model_artifact_sha256'):
        return dict(eligible=False,reason='model_artifact_hash_not_certified')
    if not registry.get('valid_from','9999') <= date <= registry.get('valid_through','0000'):
        return dict(eligible=False, reason='certification_expired_or_not_yet_valid')
    if injury_context != 'verified_no_material_change':
        return dict(eligible=False, reason='injury_context_not_certified')
    b = bucket(p)
    key = f'{sport.lower()}:{market.upper()}:{selection.lower()}:{b}'
    cell = registry.get('cells', {}).get(key)
    if not isinstance(cell,dict) or cell.get('certified') is not True:
        return dict(eligible=False, reason='uncertified_probability_bucket', cell=key)
    if early and not cell.get('early_certified',False):
        return dict(eligible=False, reason='early_season_bucket_not_certified', cell=key)
    cap=cell.get('max_admitted_p')
    if not isinstance(cap,(int,float)) or not math.isfinite(cap) or p > cap:
        return dict(eligible=False, reason='probability_exceeds_wilson_support', cell=key)
    return dict(eligible=True, reason='certified', cell=key)


def gate_leg(leg):
    """Shared ticket gate; props and sports outside this rebuild retain their rules."""
    sport=str(leg.get('sport') or leg.get('league') or '').lower()
    sport={'ncaab':'cbb','ncaam':'cbb','ncaamb':'cbb'}.get(sport,sport)
    kind=str(leg.get('kind') or leg.get('market') or '').upper()
    aliases={'MONEYLINE':'ML','H2H':'ML','WIN':'ML','TOTALS':'TOTAL','TEAMTOTAL':'TEAM_TOTAL',
             'GAME':None,'GAME_LINE':None,'GAMELINE':None,'1H_ML':'FIRST_HALF_ML','FIRST_HALF_WINNER':'FIRST_HALF_ML'}
    series_market={'KXNBAGAME':'ML','KXNBASPREAD':'SPREAD','KXNBATOTAL':'TOTAL','KXNBATEAMTOTAL':'TEAM_TOTAL',
                   'KXNHLGAME':'ML','KXNHLSPREAD':'SPREAD','KXNHLTOTAL':'TOTAL','KXNHLTEAMTOTAL':'TEAM_TOTAL',
                   'KXNCAAMBGAME':'ML','KXNCAAMBSPREAD':'SPREAD','KXNCAAMBTOTAL':'TOTAL','KXNCAAMB1H':'FIRST_HALF_ML'}
    supported={'ML','SPREAD','TOTAL','TEAM_TOTAL','FIRST_HALF_ML'}
    series={str(leg.get(field) or '').split('-')[0].upper()
            for field in ('ticker','kalshi_ticker','series','stat')}
    native_markets={series_market[s] for s in series if s in series_market}
    declared={aliases.get(value,value) for field in ('market','stat')
              if (value:=str(leg.get(field) or '').upper())}
    declared &= supported
    # Display kind can be generic ("game") or coarse ("total" for a team
    # total). It must not hide the explicit market or native contract identity.
    markets=native_markets | declared
    if not markets:
        value=aliases.get(kind,kind)
        if value in supported:
            markets.add(value)
    native_sports={'nba' if s.startswith('KXNBA') else 'nhl' if s.startswith('KXNHL')
                   else 'cbb' for s in series if s.startswith(('KXNBA','KXNHL','KXNCAAMB'))}
    sports=native_sports | ({sport} if sport in ('nba','nhl','cbb') else set())
    game_row=kind in ('GAME','GAME_LINE','GAMELINE')
    if (markets or game_row) and (len(markets)>1 or len(sports)>1):
        return dict(eligible=False,reason='conflicting_game_line_identity')
    if native_sports:
        sport=next(iter(native_sports)) if len(native_sports)==1 else sport
    market=next(iter(markets)) if len(markets)==1 else None
    if sport in ('nba','nhl','cbb') and game_row and market is None:
        return dict(eligible=False,reason='unsupported_or_missing_game_market')
    if sport not in ('nba','nhl','cbb') or market not in supported:
        return dict(eligible=True,reason='outside_game_line_rebuild_scope')
    if leg.get('live') or leg.get('state')=='in':
        return dict(eligible=False,reason='live_game_lines_not_certified')
    day=leg.get('date') or leg.get('game_date')
    if not day and leg.get('start_utc'):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        try:
            day=datetime.fromisoformat(leg['start_utc'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
        except (TypeError,ValueError):
            pass
    selection=leg.get('model_selection') or leg.get('selection') or leg.get('side')
    if selection not in ('home','away','over','under'):
        return dict(eligible=False,reason='explicit_model_selection_required')
    # Native yes/no labels describe execution, not a home/away or over/under
    # event. Explicit outcome directions must agree across the model and row.
    directions={leg[field] for field in ('model_selection','selection','side')
                if leg.get(field) in ('home','away','over','under')}
    if len(directions)>1:
        return dict(eligible=False,reason='conflicting_game_line_selection')
    allowed=('home','away') if market in ('ML','SPREAD','FIRST_HALF_ML') else ('over','under')
    if selection not in allowed:
        return dict(eligible=False,reason='invalid_game_line_selection')
    # Certify the exact value selected by parlay_rules.model_probability and
    # placeable.fields, including their treatment of explicit null aliases.
    p=next((leg[k] for k in ('model_p','p_model','model_prob','hit_prob','p')
            if leg.get(k) is not None),None)
    if not isinstance(p,(int,float)) or not math.isfinite(p):
        return dict(eligible=False,reason='missing_model_probability')
    return admit(sport,market,selection,p,model_version=leg.get('version') or leg.get('model_version'),date=str(day or ''),
                 early=bool(leg.get('early',True)),injury_context=leg.get('injury_context','unknown'))


def forecast(sport, date, event, market, selection, line=0., *, team=None, artifacts_path=ARTIFACT, context=None):
    """Callable research forecaster; input event has a date-batched panel row.

    Either pass event['panel_row'], or use forecast_game() to construct one from
    strictly earlier history. This makes missing features an explicit abstention.
    """
    artifact_bytes=Path(artifacts_path).read_bytes()
    artifacts = json.loads(artifact_bytes)
    a = artifacts[sport.lower()]
    if a['version']!=VERSION:
        raise ValueError('Artifact model version differs from runtime')
    row = event['panel_row']
    if row['date'] != date or row['features_asof'] >= date or a['cutoff'] >= date:
        raise ValueError('Forecast requires strictly earlier features and fits')
    mu = mean(row,a['mean_model'])+np.asarray(a.get('mean_bias',[0.,0.]))
    cov = np.asarray(a['cov_early' if row['early'] else 'cov_regular'])
    context = context or {}
    mu, cov = injury_adjustment(mu,cov,context)
    raw = raw_probability(mu,cov,sport.lower(),market,selection,float(line or 0),team)
    cal = a['calibrators'].get(calibration_key(market,selection))
    if cal and cal.get('cutoff') and cal['cutoff'] >= date:
        raise ValueError('Calibration contains forecast date')
    # For push lines, preserve the explicit push mass and calibrate conditional win.
    conditional = raw['win']/max(1e-12,1-raw['push'])
    p = calibrated(conditional,cal,selection)*(1-raw['push'])
    gate = admit(sport,market,selection,p,model_version=VERSION,date=date,early=row['early'],
                 injury_context=context.get('injury_context','unknown'),
                 artifact_sha256=hashlib.sha256(artifact_bytes).hexdigest())
    if raw['push']>1e-8:
        gate=dict(eligible=False,reason='push_contract_not_certified')
    if any(context.get(side+'_absences') for side in ('home','away')):
        gate=dict(eligible=False,reason='injury_scenario_not_certified')
    return dict(prob=p, raw_prob=raw['win'], push=raw['push'], version=VERSION,
                sport=sport.lower(),market=market,model_selection=selection,date=date,early=bool(row['early']),
                injury_context=context.get('injury_context','unknown'),
                home_mean=float(mu[0]), away_mean=float(mu[1]), covariance=cov.tolist(),
                features_asof=row['features_asof'], certification=gate, eligible=gate['eligible'])


def forecast_game(sport, day, game, history, market, selection, line=0., **kwargs):
    sport=sport.lower()
    if any(r['date'] >= day for r in history):
        raise ValueError('Supply only strictly earlier game history')
    target = dict(game,date=day,home_score=None,away_score=None)
    row = panel(list(history)+[target],sport)[-1]
    return forecast(sport,day,dict(panel_row=row),market,selection,line,**kwargs)


def probability(league, date, event, market, selection, line=None):
    """Serving adapter: uncertified legs return None, with no fallback model."""
    try:
        sport={'ncaab':'cbb','ncaam':'cbb','ncaamb':'cbb'}.get(league.lower(),league.lower())
        if event.get('state') in ('in','post') or event.get('live'):
            return None
        registry=json.loads(REGISTRY.read_text())
        if not any(c.get('certified') for k,c in registry.get('cells',{}).items() if k.startswith(f'{sport}:{market}:{selection}:')):
            return None
        if 'panel_row' not in event:
            histories=json.loads((ROOT/'research/gamelines_rebuild_2026_11_04/history_snapshot.json').read_text())
            # Freshness (2026-11-10): the snapshot ends 2026-11-04. NBA history is
            # refreshed point-in-time (finals recorded before now) and must pass a
            # loud per-team check; other sports abstain once the snapshot is stale.
            import datetime as _dt, sys
            if sport=='nba':
                from models import history_freshness
                try:
                    histories=dict(histories,nba=history_freshness.fresh_nba_history(_dt.datetime.now(_dt.timezone.utc),date)[0])
                except history_freshness.StaleHistoryError as ex:
                    print('gamelines_certified abstain: '+str(ex),file=sys.stderr)
                    raise
            elif sport=='nhl':
                from models import history_freshness_nhl
                try:
                    histories=dict(histories,nhl=history_freshness_nhl.fresh_nhl_history(_dt.datetime.now(_dt.timezone.utc),date)[0])
                except history_freshness_nhl.StaleHistoryError as ex:
                    print('gamelines_certified abstain: '+str(ex),file=sys.stderr)
                    raise
            elif histories.get(sport) and (_dt.date.fromisoformat(date)-_dt.date.fromisoformat(max(r['date'] for r in histories[sport]))).days>STALE_SNAPSHOT_DAYS:
                raise ValueError(f'{sport} history snapshot stale for {date}')
            aliases={'GS':'GSW','NY':'NYK','SA':'SAS','NO':'NOP','WAS':'WSH','UTAH':'UTA','LA':'LAK','NJ':'NJD','SJ':'SJS','TB':'TBL'}
            home=event.get('home_abbr') or event.get('home')
            away=event.get('away_abbr') or event.get('away')
            game=dict(event,gid=str(event.get('event_id','target')),home=aliases.get(home,home),away=aliases.get(away,away),
                season=int(date[:4])+(1 if sport=='cbb' else 0)-(int(date[5:7])<7))
            result=forecast_game(sport,date,game,[r for r in histories[sport] if r['date']<date],market,selection,line or 0.,
                team=event.get('team'),context=event.get('context'))
        else:
            result = forecast(sport,date,event,market,selection,line or 0.,team=event.get('team'),context=event.get('context'))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return result if result['eligible'] else None
