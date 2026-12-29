"""Score the full inventory BEFORE admission filters; unsupported stays explicit.

Prices never enter a model probability. Every exact native contract has one
inventory row and both binary sides are exposed where a coherent CDF exists.
The legacy selected-side Platt map is labeled and is not applied to NO sides.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import math
from pathlib import Path
import re
import sys
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from models.serve_cap import serve_p_or_none
from research.megaparlay.common import ROOT, HERE, PT, digest, event_day, key, now, read, stamp, write
from research.megaparlay.features import Context
from models.sport_priors.team_scores import panel, means, score_samples, masses, calibrated_masses
from models.sport_priors.data import load
from models.sport_priors.core import masses as prop_masses
from models.sport_priors.candidates import warm, player_pool
from research.catchup_recovery_2026_11_03.game_models import nba_games

ALIASES = {'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'GS': 'GSW', 'UTAH': 'UTA',
           'LA': 'LAK', 'SJ': 'SJS', 'NJ': 'NJD', 'TB': 'TBL', 'WAS': 'WSH', 'JAC': 'JAX'}
KALSHI = {'WSH': 'WAS', 'SJS': 'SJ', 'LAK': 'LA', 'NJD': 'NJ', 'TBL': 'TB'}
PROPS = {'KXNBAPTS':'player_points', 'KXNBAREB':'player_rebounds', 'KXNBAAST':'player_assists',
         'KXNBA3PT':'player_threes', 'KXNBAPRA':'player_points_rebounds_assists',
         'KXNHLPTS':'player_points', 'KXNHLAST':'player_assists', 'KXNHLGOAL':'player_goals',
         'KXNHLSOG':'player_shots_on_goal', 'KXNHLSHOTS':'player_shots_on_goal', 'KXNHLSAVES':'player_saves',
         'KXNFLRSHYDS':'player_rush_yds', 'KXNFLRECYDS':'player_reception_yds', 'KXNFLPASSYDS':'player_pass_yds',
         'KXNFLREC':'player_receptions', 'KXNFLTD':'player_anytime_td', 'KXNFLANYTD':'player_anytime_td',
         'KXNCAAFRSHYDS':'player_rush_yds', 'KXNCAAFRECYDS':'player_reception_yds',
         'KXNCAAFPASSYDS':'player_pass_yds', 'KXNCAAFREC':'player_receptions', 'KXNCAAFPASSTDS':'player_pass_tds',
         'KXNCAAFPASSCOMP':'player_pass_completions'}
PROPS.update({s+'PROT': m for s, m in list(PROPS.items())})
GAMES = {prefix+suffix: kind for prefix in ('KXNBA', 'KXNHL', 'KXNFL', 'KXNCAAF')
         for suffix, kind in [('GAME','ML'), ('SPREAD','SPREAD'), ('TOTAL','TOTAL'), ('TEAMTOTAL','TEAM_TOTAL')]}


def canon(s):
    return ALIASES.get(s, s)


@lru_cache(maxsize=4)
def history(sport):
    return ([], nba_games()) if sport == 'nba' else load(sport)


def game_forecasts(sport, schedules):
    art = read(ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json')[sport]
    games = [dict(r, home=canon(r['home']), away=canon(r['away'])) for r in history(sport)[1]
             if r.get('home_score') is not None and r.get('away_score') is not None]
    out = {}
    for day in sorted({g['day'] for g in schedules}):
        targets = [dict(gid=g['event_id'], date=day, season=g['season'], home=g['model_home'],
                        away=g['model_away'], home_score=None, away_score=None) for g in schedules if g['day']==day]
        for r in panel([g for g in games if g['date'] < day]+targets, sport):
            if r['date'] != day:
                continue
            mu = means(r, art); sim = score_samples(mu, art)
            out[str(r['gid'])] = (sim, art, dict(home_mean=mu[0], away_mean=mu[1], features_asof=r['features_asof'],
                  blowout_probability=float(np.mean(np.abs(sim[:, 0]-sim[:, 1]) >= (20 if sport=='nba' else 3 if sport=='nhl' else 21)))))
    return out


def schedule(cap, days):
    out = defaultdict(list)
    for sport in ('nba','nhl','nfl','cfb','cbb','wbb'):
        for day in days:
            p = cap/f'espn_{sport}_{day}.json.gz'
            if not p.exists():
                continue
            for e in read(p)['payload'].get('events', []):
                ts = stamp(e['date'])
                if ts.astimezone(PT).date().isoformat() != day:
                    continue
                c = e['competitions'][0]; t = {r['homeAway']: r['team'] for r in c['competitors']}
                if set(t) != {'home','away'}:
                    continue
                home, away = (canon(t[k]['abbreviation']) for k in ('home','away'))
                out[sport].append(dict(event_id=str(e['id']), day=day, home=home, away=away,
                     model_home=t['home']['id'] if sport=='cfb' else home,
                     model_away=t['away']['id'] if sport=='cfb' else away,
                     home_name=t['home']['displayName'], away_name=t['away']['displayName'],
                     home_espn=t['home']['id'], away_espn=t['away']['id'],
                     start_utc=e['date'], state=e['status']['type']['state'],
                     season=int(e.get('season', {}).get('year', int(day[:4])))-(sport=='nba'),
                     game=f'{away} @ {home}'))
    return out


def match_game(m, sport, schedules):
    day = m.get('_slate_day') or event_day(m['ticker'])
    token = m['event_ticker'].split('-')[1] if '-' in m['event_ticker'] else ''
    fixture = token[7:]
    def kteam(t):
        if sport=='nfl' and t=='JAX':
            return 'JAC'
        return (KALSHI.get(t, t) if sport=='nhl' or t=='WSH' else t)
    matches = [g for g in schedules[sport] if g['day']==day and kteam(g['away'])+kteam(g['home'])==fixture]
    if len(matches) == 1:
        return matches[0]
    # Some college aliases differ. Require both full official team names in
    # native settlement rules; never guess a matchup from one player name.
    text = key(m.get('rules_primary', ''))
    matches = [g for g in schedules[sport] if g['day']==day and key(g['home_name']) in text and key(g['away_name']) in text]
    return matches[0] if len(matches)==1 else None


def team_selection(m, g):
    suffix = m['ticker'].split('-')[-1]
    subtitle = m.get('yes_sub_title') or m.get('title', '')
    for side in ('home','away'):
        code = g[side]; native = KALSHI.get(code, code)
        if m['ticker'].startswith('KXNFL') and code=='JAX':
            native='JAC'
        if re.match(re.escape(native)+r'(?:-?\d|$)', suffix) or key(subtitle).startswith(key(g[side+'_name'])):
            return side
    return None


def college_predictions(day):
    """Use the retained CBB round-4 model, never choose among later variants."""
    path = ROOT/'research/overnight_nov3/cbb_round_4'
    sys.path.insert(0, str(path))
    from cbb4_common import ROUND3
    from absence_experiment import incumbent, apply_absence
    import pandas as pd
    cal = read(path/'evaluation/paper_calibration.json')
    rot = pd.read_parquet(path/'features/rotation.parquet')
    frames = {n: pd.read_parquet(ROUND3/f'features_final/{n}.parquet',
               filters=[('season','==',2027), ('game_day','==',day)]).merge(rot,on='game_id',validate='one_to_one')
              for n in ('equal_weight','decay_60d')}
    if frames['equal_weight'].empty:
        return None
    return apply_absence(incumbent(frames['equal_weight'], frames['decay_60d'],cal['incumbent_calibrations']),cal['absence_calibration'])


def score(cap, out, forecast_dir=None):
    cap, out = Path(cap), Path(out)
    markets = read(cap/'markets.json.gz'); days = sorted({m['_slate_day'] for m in markets if m.get('_slate_day')})
    schedules = schedule(cap, days); ctx = Context(); generated = now()
    games = {}; props = {}; source_hashes = {}; adapter_errors = []
    for sport in ('nba','nhl','nfl','cfb'):
        try:
            games[sport] = game_forecasts(sport, schedules[sport])
        except Exception as ex:
            adapter_errors.append(dict(sport=sport, adapter='game', error=str(ex))); games[sport] = {}
        for day in days:
            p = ROOT/f'data/predictions/{sport}_{day}.json'
            if forecast_dir and (Path(forecast_dir)/f'{sport}_{day}.json').exists():
                p = (Path(forecast_dir)/f'{sport}_{day}.json').resolve()
            if p.exists():
                d = read(p); source_hashes[str(p.relative_to(ROOT))] = digest(p)
                props[sport, day] = (d, {key(p['display']): p for p in d['players'].values()})
    # Extra NHL goal/assist/save and football prop models have independent
    # sport-prior CDF artifacts. Their scope stays distinct from production PMFs.
    priors = {}
    for sport in ('nhl','nfl','cfb'):
        try:
            arts = read(ROOT/f'research/codex_allsports_2026-11-02/{sport}_artifacts.json')
            rows = history(sport)[0]
            # Expose prior TOI/snap uncertainty, rather than marking every
            # non-NBA player as a zero-history newcomer. Missing exposure stays
            # missing; it is not replaced with a confident point estimate.
            for h in rows:
                exp=h.get('exposure')
                if exp is None or exp<=0:continue
                ctx.players[sport,str(h['pid'])].append(dict(day=h['date'],gid=h['gid'],team=h['team'],
                    minutes=float(exp),starter=None))
                ctx.team_days[sport,h['team']].add(h['date'])
            for (s,pid), hh in ctx.players.items():
                if s==sport:hh.sort(key=lambda r:(r['day'],r['gid']))
            for day in days:
                state = warm(rows, sport, day)
                events = [dict(g, home=g['model_home'], away=g['model_away']) for g in schedules[sport] if g['day']==day]
                pool = {key(n): r for n, r in player_pool(state,sport,events).items()}
                priors[sport, day] = (state, pool, arts)
        except Exception as ex:
            adapter_errors.append(dict(sport=sport, adapter='sport_priors', error=str(ex)))
    cbb = {}; cbb_api = None
    try:
        for day in days:
            cbb[day] = college_predictions(day)
        from score_kalshi import resolve_game, contract_probability
        cbb_api = (resolve_game, contract_probability)
    except Exception as ex:
        adapter_errors.append(dict(sport='cbb', adapter='retained_round4', error=str(ex)))
    platt = read(ROOT/'research/codex_nov4_mega/model_inputs.json')['data/iteration/cal_blend_v1.json']
    rows = []; unmatched = Counter()
    for m in markets:
        series = m['ticker'].split('-')[0]; sport = m['_sport']; day = m.get('_slate_day')
        r = dict(ticker=m['ticker'], event=m['event_ticker'], series=series, sport=sport, day=day,
                 leg=m.get('yes_sub_title') or m.get('title',''), line=m.get('floor_strike'),
                 captured_at=m['_capture_utc'], status=m.get('status'), selection='yes',
                 combo_eligible=m.get('_combo_rules') is not None,
                 event_size_max=(m.get('_combo_rules') or {}).get('size_max'),
                 price=float(m.get('yes_ask_dollars') or 0), ask_now=float(m.get('yes_ask_dollars') or 0),
                 no_price=float(m.get('no_ask_dollars') or 0), ask_size=float(m.get('yes_ask_size_fp') or 0),
                 model_p=None, p=None, raw_p=None, no_p=None, certified=False,
                 certification=None, market=GAMES.get(series, PROPS.get(series, 'unsupported')),
                 score_status='unsupported_model', probability_source=None, risk_features={},
                 calibration_status='uncertified', paper_only=True)
        g = match_game(m, sport, schedules)
        if g:
            r.update(game=g['game'], game_id=sport+':'+g['event_id'], event_id=g['event_id'],
                     start_utc=g['start_utc'], home_team=g['home'], away_team=g['away'])
        try:
            if sport == 'cbb' and cbb_api and cbb.get(day) is not None:
                game = cbb_api[0](m['event_ticker'], [m], cbb[day])
                p, kind = cbb_api[1](m, game)
                r.update(p=p, model_p=p, raw_p=p, no_p=1-p, market=kind, kind=kind,
                      team=game.away_abbr+'/'+game.home_abbr, player='Game line',
                      game=game.away_abbr+' @ '+game.home_abbr, game_id='cbb:'+str(game.game_id),
                      event_id=str(game.game_id), start_utc=game.start_utc.isoformat(),
                      score_status='scored', probability_source='retained-cbb-round4-prior-season-calibration',
                      features_asof=str(game.features_asof) if hasattr(game,'features_asof') else None)
            elif series in GAMES:
                if not g:
                    raise ValueError('schedule_mapping_unresolved')
                sim, art, meta = games[sport][g['event_id']]; kind = GAMES[series]
                selected = team_selection(m,g) if kind!='TOTAL' else 'over'
                if selected is None:
                    raise ValueError('team_selection_unresolved')
                if kind!='ML' and (m.get('floor_strike') is None or m.get('strike_type')!='greater'):
                    raise ValueError('unsupported_native_inequality')
                line = float(m.get('floor_strike') or 0)
                kw = dict(selection='over' if kind in ('TOTAL','TEAM_TOTAL') else selected)
                if kind == 'TEAM_TOTAL':
                    kw['team'] = selected
                raw = masses(sim, kind, -line if kind=='SPREAD' else line, **kw)
                p = calibrated_masses(raw, art['calibrators'][kind])['win']
                r.update(p=p, model_p=p, raw_p=raw['win'], no_p=1-p, kind=kind,
                     team=g[selected] if selected in ('home','away') else g['away']+'/'+g['home'],
                     player='Game total' if kind=='TOTAL' else g[selected]+' '+kind,
                     score_status='scored', probability_source='joint-team-scores-recovery-v1 frozen 2024 CDF', **meta)
            elif series in PROPS:
                if not g:
                    raise ValueError('schedule_mapping_unresolved')
                if m.get('floor_strike') is None or m.get('strike_type') != 'greater':
                    raise ValueError('unsupported_native_inequality')
                name = m.get('title','').split(':')[0].strip(); market = PROPS[series]
                payload, pool = props.get((sport,day), ({}, {})); player = pool.get(key(name))
                model = (player or {}).get('markets',{}).get(market)
                if model:
                    if canon(player['team']) not in (g['home'], g['away']):
                        raise ValueError('player_team_mismatch')
                    if sport=='nba' and str(player['event_id']) != g['event_id']:
                        raise ValueError('player_event_mismatch')
                    if not stamp(payload.get('generated')) or stamp(payload['generated']) >= stamp(g['start_utc']):
                        raise ValueError('forecast_not_locked_before_start')
                    if model.get('features_asof', day) >= day:
                        raise ValueError('forecast_feature_leakage')
                    pmf = model.get('pmf', [])
                    if not pmf or any(not math.isfinite(x) or x < 0 for x in pmf) or abs(sum(pmf)-1) > .003:
                        raise ValueError('invalid_pmf')
                    raw = float(max(0., 1-sum(pmf[:max(0,math.floor(float(m['floor_strike']))+1)])))
                    a, b = platt['platt'][f'over|{sport}']; q = min(1-1e-6,max(1e-6,raw))
                    p = 1/(1+math.exp(-(a+b*math.log(q/(1-q)))))
                    r.update(p=p, raw_p=raw, model_p=p, player=name, team=canon(player['team']),
                        model_mean=model['mean'], model_generated=payload['generated'],
                        features_asof=model['features_asof'], model_version=payload.get('model_version'),
                        sample_n=model.get('sample_n'), score_status='scored', kind='PROP',
                        probability_source=f'{sport} selected PMF + frozen Nov4 selected-over Platt',
                        calibration_status='legacy pooled selected-over calibration; exact new-model tail uncertified',
                        probability_available_after=platt['fitted_at'])
                    # Selected-side Platt is not a coherent CDF for NO/pushes.
                    r['no_p'] = None
                elif (sport,day) in priors:
                    state, pool, arts = priors[sport,day]; pl = pool.get(key(name)); art = arts.get(market)
                    if not pl or not art:
                        raise ValueError('no_player_or_stat_model')
                    if art['training_cutoff']>=day or art['calibration_cutoff']>=day:
                        raise ValueError('artifact_leakage')
                    f = state.make(dict(pl,date=day,season=int(day[:4]),gid=pl['event_id']),market)
                    if pl['event_id'] != g['event_id']:
                        raise ValueError('player_event_mismatch')
                    p = float(prop_masses(f['mean'],float(m['floor_strike']),art)[0])
                    raw = float(prop_masses(f['mean'],float(m['floor_strike']),art,False)[0])
                    player = dict(athlete_id=f['pid'], projected_minutes_adjusted=f['projected_exposure'])
                    r.update(p=p, raw_p=raw, model_p=p, no_p=1-p, player=name, team=pl['team'],
                         model_mean=f['mean'], features_asof=f['features_asof'], kind='PROP',score_status='scored',
                         probability_source=f'sport-priors-v1 {sport} frozen coherent CDF',
                         model_version='sport-priors-v1', prior_features=f)
                else:
                    raise ValueError('no_player_or_stat_model')
                r['risk_features'] = ctx.features(sport,name,day,m['_capture_utc'],g['event_id'],r['team'],player)
                meta = games.get(sport,{}).get(g['event_id'])
                r['risk_features']['blowout_probability'] = meta[2]['blowout_probability'] if meta else None
            else:
                r['unsupported_reason'] = 'no independent model adapter for this sport/series'
        except (ValueError, KeyError, TypeError, AttributeError) as ex:
            r['score_status'] = 'unscored'; r['unsupported_reason'] = str(ex)
        if r['p'] is not None:
            raw = r['p']
            raw_no = r.get('no_p')
            try:
                p = serve_p_or_none(raw)
                no_p = serve_p_or_none(r['no_p']) if r.get('no_p') is not None else None
            except (ValueError, TypeError):
                r.update(p=None, model_p=None, no_p=None, score_status='unscored', unsupported_reason='invalid_probability')
            else:
                if p is None:
                    r.update(score_status='unscored', unsupported_reason='saturated_model_probability')
                r.update(p=p, model_p=p, model_p_raw=raw, model_p_capped=False, model_p_saturated=(p is None), no_p=no_p, no_p_raw=raw_no, no_p_capped=False, no_p_saturated=(raw_no is not None and no_p is None))
        if r['p'] is not None:
            r['edge'] = r['p']-r['price'] if 0<r['price']<1 else None
        else:
            unmatched[sport, series, r.get('unsupported_reason','unknown')] += 1
        rows.append(r)
    write(out/'scored.json.gz', rows)
    summary = dict(scored_at=generated, markets=len(rows), scored=sum(r['p'] is not None for r in rows),
          above85=sum((r['p'] or 0)>=.85 for r in rows), above90=sum((r['p'] or 0)>=.90 for r in rows),
          by_day={d:dict(markets=sum(r['day']==d for r in rows),scored=sum(r['day']==d and r['p'] is not None for r in rows)) for d in days},
          by_sport={s:dict(markets=sum(r['sport']==s for r in rows),scored=sum(r['sport']==s and r['p'] is not None for r in rows)) for s in sorted({r['sport'] for r in rows})},
          unsupported=[dict(sport=s, series=se, reason=why, markets=n) for (s,se,why),n in sorted(unmatched.items())],
          adapter_errors=adapter_errors, source_hashes=source_hashes,
          certified=0, note='Scoring is separate from certification and prices. Unknown is not a low probability. No market fallback.')
    write(out/'summary.json', summary); print({k:v for k,v in summary.items() if k not in ('unsupported','source_hashes')}, flush=True)
    return rows


if __name__ == '__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--capture',required=True);ap.add_argument('--out',required=True)
    ap.add_argument('--forecast-dir');a=ap.parse_args();score(a.capture,a.out,a.forecast_dir)
