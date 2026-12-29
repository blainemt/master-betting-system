#!/usr/bin/env python3
"""Read saved projections and GET receipts; emit review files, never trade."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from zoneinfo import ZoneInfo
import gzip
import hashlib
import json
import math
import re
import unicodedata
import numpy as np
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
CAPTURE = OUT/'capture_20261103'
CONTEXT = OUT/'context_20261103'
PT = ZoneInfo('America/Los_Angeles')
MODEL_PATHS = [
    'data/predictions/nhl_2026-11-03.json',
    'research/codex_allsports_2026-11-02/candidates_nhl_2026-11-03.json',
    'research/codex_allsports_2026-11-02/candidates_cfb_2026-11-03.json.gz',
    'research/codex_allsports_2026-11-02/nhl_game_artifacts.json',
    'research/codex_allsports_2026-11-02/cfb_game_artifacts.json',
]

def read(path):
    p = Path(path)
    return json.loads(gzip.open(p,'rt').read() if p.suffix=='.gz' else p.read_text())

def save(path, value):
    with Path(path).open('x') as f:
        json.dump(value,f,indent=2,allow_nan=False)
        f.write('\n')

def norm(name):
    return ''.join(c.lower() for c in unicodedata.normalize('NFKD',name) if c.isalnum())

def dt(value):
    return datetime.fromisoformat(value.replace('Z','+00:00'))

def blend(model, ask):
    return min((model+ask)/2,ask+.04)

def sf(mean, boundary, artifact, calibrated=True):
    r = artifact['residuals']
    raw = float(1-np.interp(boundary-mean,r,(np.arange(len(r))+.5)/len(r),left=0.,right=1.))
    if not calibrated or raw in (0.,1.):
        return raw
    slope,intercept = artifact['calibration']
    return 1/(1+math.exp(-(slope*math.log(raw/(1-raw))+intercept)))

def maximum_posted(rows):
    """Exact per-game enumeration for a deliberately relaxed payout upper bound.

    Enforces <=4/game, associated-event size_max, one leg/player. Ignoring
    probability/availability gates can only increase this upper bound.
    """
    groups=defaultdict(list)
    for row in rows:
        groups[row['game']].append(row)
    chosen=[]
    for game, options in groups.items():
        best_price,best = 1.,[]
        for n in range(1,min(4,len(options))+1):
            for subset in combinations(options,n):
                counts=Counter(l['event'] for l in subset)
                if any(counts[l['event']]>l.get('event_size_max',999) for l in subset):
                    continue
                players=[l['player_key'] for l in subset if l.get('player_key')]
                if len(set(players))!=len(players):
                    continue
                product=math.prod(l['price'] for l in subset)
                if product<best_price:
                    best_price,best=product,list(subset)
        chosen.extend(best)
    return dict(n_legs=len(chosen),posted_multiplier=1/math.prod(l['price'] for l in chosen),
                tickers=[l['ticker'] for l in chosen])

def main():
    now=datetime.now(timezone.utc)
    inputs={p:read(ROOT/p) for p in MODEL_PATHS}
    prod=inputs[MODEL_PATHS[0]]
    players={norm(p['display']):p for p in prod['players'].values()}
    slates={'nhl':inputs[MODEL_PATHS[1]],'cfb':inputs[MODEL_PATHS[2]]}
    artifacts={s:inputs[MODEL_PATHS[3 if s=='nhl' else 4]] for s in slates}
    means={s:{(g['event_id'],g['market']):g['mean'] for g in d['game_candidates']}
           for s,d in slates.items()}
    priors={}
    for sport,d in slates.items():
        for c in d['candidates']:
            if c['side'] in ('yes','over'):
                priors[(sport,c['event_id'],norm(c['name']),c['market'],c['effective_line'])]=c
    schedules={}
    for sport in ('nhl','cfb'):
        for e in read(CONTEXT/f'espn_{sport}.json')['events']:
            c=e['competitions'][0]
            t={v['homeAway']:v['team']['abbreviation'] for v in c['competitors']}
            home=t['home'].replace('M-OH','MOH')
            away=t['away']
            key=away+home
            schedules[key]=dict(sport=sport,event_id=e['id'],start_utc=e['date'],
                                start_pt=dt(e['date']).astimezone(PT).strftime('%-I:%M %p PT'),
                                game=away+' @ '+home,home=home,away=away,
                                pregame=e['status']['type']['state']=='pre')
    assert Counter(s['sport'] for s in schedules.values())=={'nhl':11,'cfb':2}
    soup=BeautifulSoup((CONTEXT/'rotowire_lineups.html').read_text(),'html.parser')
    goalies={}
    for game in soup.select('.lineup.is-nhl'):
        for side in ('visit','home'):
            team=game.select_one(f'.lineup__team.is-{side} .lineup__abbr')
            box=game.select_one(f'.lineup__list.is-{side} .lineup__player-highlight')
            if team and box:
                name=box.select_one('.lineup__player-highlight-name')
                team_code=team.get_text(strip=True)
                goalies[{'TBL':'TB','NJD':'NJ'}.get(team_code,team_code)]=dict(
                    name=name.get_text(' ',strip=True) if name else None,
                    confirmed=bool(box.select_one('.is-confirmed')))
    save(OUT/'goalie_status.json',dict(source='https://www.rotowire.com/hockey/nhl-lineups.php',
                                    captured_at=read(CONTEXT/'receipts.json')['rotowire_lineups.html']['fetched_at'],teams=goalies))
    rows=[]
    for m in read(CAPTURE/'markets.json'):
        key=m['event_ticker'].split('-')[1].removeprefix('26NOV03')
        if key not in schedules:
            continue
        s=schedules[key]
        ask=float(m.get('yes_ask_dollars') or 0)
        if not (m['_combo_eligible_event'] and m['status']=='active' and .8<=ask<=.96):
            continue
        if not (s['pregame'] and dt(s['start_utc'])>now):
            continue
        series=m['ticker'].split('-')[0]
        r=dict(ticker=m['ticker'],event=m['event_ticker'],series=series,
               league=s['sport'],game=s['game'],start_utc=s['start_utc'],start_pt=s['start_pt'],
               player='Game total' if 'TOTAL' in series else m.get('yes_sub_title'),
               team=s['away']+'/'+s['home'],leg=m['yes_sub_title'],price=ask,
               ask_size=float(m.get('yes_ask_size_fp') or 0),captured_at=m['_capture_utc'],
               side='yes',combo_eligible_event=True,event_size_max=m['_combo_rules'].get('size_max',999),
               model_p=None,raw_model_p=None,p=None,player_key=None,model_source=None,rejection_reasons=[])
        sport=s['sport']; event=s['event_id']; line=m.get('floor_strike')
        if series in ('KXNHLSOG','KXNHLPTS','KXNHLAST','KXNHLSAVE','KXNHLSAVES'):
            name=m['yes_sub_title'].split(':')[0].strip()
            market={'KXNHLSOG':'player_shots_on_goal','KXNHLPTS':'player_points',
                    'KXNHLAST':'player_assists','KXNHLSAVE':'player_saves','KXNHLSAVES':'player_saves'}[series]
            pp=players.get(norm(name))
            prior=priors.get((sport,event,norm(name),market,line))
            r.update(player=name,player_key=norm(name),team=pp['team'] if pp else prior['team'] if prior else '?')
            if pp and market in pp['markets']:
                threshold=int(math.floor(line)+1)
                r['model_p']=max(0.,min(1.,1-sum(pp['markets'][market]['pmf'][:threshold])))
                r['model_source']=MODEL_PATHS[0]+' / '+market+' PMF'
                r['model_features_asof']=pp['markets'][market]['features_asof']
            elif prior:
                r['model_p']=prior['calibrated_p']
                r['model_source']=MODEL_PATHS[1]+' / exact-line saved candidate'
            if prior:
                r['alternative_sport_priors_p']=prior['calibrated_p']
            r['rejection_reasons'].append('no current confirmed skater participation in local snapshots')
            if market=='player_saves' and not goalies.get(r['team'],{}).get('confirmed'):
                r['rejection_reasons'].append('starting goalie unconfirmed')
        elif series in ('KXNHLTOTAL','KXNCAAFTOTAL'):
            mean=means[sport][(event,'TOTAL')]
            boundary=math.floor(line)+.5
            a=artifacts[sport]['total']
            r.update(model_p=sf(mean,boundary,a),raw_model_p=sf(mean,boundary,a,False),
                     model_mean=mean,model_boundary=boundary,
                     model_source=f'{sport}_game_artifacts.json / total / saved residual-CDF pipeline')
        elif series in ('KXNHLGAME','KXNCAAFGAME','KXNCAAFSPREAD'):
            mean=means[sport][(event,'SPREAD')]
            team=re.sub(r'\d+$','',m['ticker'].split('-')[-1])
            r.update(player=team,team=team)
            boundary=.5 if series.endswith('GAME') else math.floor(line)+.5
            a=artifacts[sport]['margin']
            if team==s['home']:
                p,raw=sf(mean,boundary,a),sf(mean,boundary,a,False)
            else:
                p,raw=1-sf(mean,-boundary,a),1-sf(mean,-boundary,a,False)
            r.update(model_p=p,raw_model_p=raw,model_mean=mean,model_boundary=boundary,
                     model_source=f'{sport}_game_artifacts.json / margin / saved residual-CDF pipeline')
        else:
            if series.endswith('TEAMTOTAL'):
                r.update(player='Team total',team=re.sub(r'\d+$','',m['ticker'].split('-')[-1]))
            elif series.endswith('1HTOTAL'):
                r.update(player='First-half total',leg='1H: '+m['yes_sub_title'])
            r['rejection_reasons'].append('no saved model for this team-total or first-half contract')
        if r['model_p'] is None:
            r['rejection_reasons'].append('missing exact-contract model probability')
        else:
            r['p']=blend(r['model_p'],ask)
            if r['p']+1e-12<ask:
                r['rejection_reasons'].append('blended p below ask')
        r['eligible']=not r['rejection_reasons']
        rows.append(r)
    rows.sort(key=lambda l:(l['start_utc'],l['game'],l['series'],l['ticker']))
    eligible=[r for r in rows if r['eligible']]
    # This snapshot has no qualified legs. Fail closed rather than inventing or
    # padding tickets. A changed snapshot must be reviewed with a fresh run.
    assert not eligible, 'Snapshot changed: construct and audit actual overlapping tickets before writing chosen files.'
    upper=maximum_posted(rows)
    raw_sensitivity=[]
    for r in rows:
        # Favorable diagnostic only: also allow the alternative saved McDavid
        # prior, waive availability, and remove the saved CDF calibration layer.
        p=r['raw_model_p'] if r['raw_model_p'] is not None else r.get('alternative_sport_priors_p',r['model_p'])
        if p is not None and blend(p,r['price'])+1e-12>=r['price']:
            raw_sensitivity.append(dict(r,sensitivity_p=p,sensitivity_blend=blend(p,r['price'])))
    sensitivity_upper=maximum_posted(raw_sensitivity)
    save(OUT/'candidate_audit.json',rows)
    save(OUT/'favorable_sensitivity.json',dict(description='Diagnostic only, not a replacement selection model',
        assumptions=['remove game-model CDF calibration','allow alternative saved sport-priors point forecast',
                     'waive skater participation confirmation'],candidates=raw_sensitivity,upper_bound=sensitivity_upper))
    manifest={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in MODEL_PATHS}
    save(OUT/'model_input_hashes.json',manifest)
    summary=dict(generated_at=now.isoformat(),date_PT='2026-11-03',status='INFEASIBLE_UNDER_REQUESTED_RULES',
                 qualified_legs=len(eligible),in_scope_ask_range_combo_eligible_markets=len(rows),
                 supported_model_rows=sum(r['model_p'] is not None for r in rows),
                 price_only_upper_bound=upper,favorable_model_sensitivity_upper_bound=sensitivity_upper,
                 proposed_total_budget=6.,actual_stake=0.,RFQ_requested=False,orders_submitted=False,
                 collection_created=False,accepts_sent=False,partial_overlap_rule='max two of three tickets per leg/player',
                 overlap_exposure_at_equal_2_dollars='at most $4 / $6; one failure can eliminate at most two tickets')
    save(OUT/'summary.json',summary)
    tickets=[]
    for tag,lower,upper_target in [('SAFE',8,12),('MID',30,60),('BIG',150,300)]:
        ticket=dict(prod_ask=None,joint_model=None,legs=[],tag=tag,date_PT='2026-11-03',
                    status='INFEASIBLE_UNDER_REQUESTED_RULES',requested_stake_dollars=2.,actual_stake_dollars=0.,
                    target_posted_multiplier=[lower,upper_target],posted_multiplier=None,
                    probability_product=None,execution_allowed=False,
                    reason='No legs pass the requested blend and availability gates; empty file is not a ticket.',
                    report='research/codex_nov3_nhl/REPORT.md')
        save(ROOT/f'research/live_snipe/nov3/chosen_{tag}.json',ticket)
        tickets.append(ticket)
    write_report(summary,rows,raw_sensitivity,schedules,goalies,prod)
    print(json.dumps(summary,indent=2))

def write_report(summary, rows, sensitivity, schedules, goalies, prod):
    pct=lambda p:'—' if p is None else f'{p:.2%}'
    receipts=read(CAPTURE/'receipts.json')
    lines=['# November 3 NHL / CFB pregame combo review','',
        f"Built {summary['generated_at']} ({dt(summary['generated_at']).astimezone(PT).strftime('%-I:%M %p PT')}).",
        '', '**Result: none of the three requested tickets can be built under the requested rules.** '
        'The three chosen files are explicit infeasibility records with empty `legs`, null multipliers/probability products, '
        'and $0 actual stake. They are not completed parlays. No RFQ, combo creation, order, or accept was sent.',
        '', '| File | Requested posted band | Planned stake | Status | Posted multiplier | Product of blended p |',
        '|---|---:|---:|---|---:|---:|']
    for tag,band in [('SAFE','8–12×'),('MID','30–60×'),('BIG','150–300×')]:
        lines.append(f'| [chosen_{tag}.json](../live_snipe/nov3/chosen_{tag}.json) | {band} | $2 | Infeasible; no legs | N/A | N/A |')
    lines += ['', 'There are no ticket legs to group by game. The complete evaluated shortlist below is grouped in start order (PT); '
              'it records asks, exact lines, teams, model probabilities and capped blends without relabeling rejected legs as a ticket.',
        '', '## What prevents construction','',
        '1. **No SOG series supply:** fully paginated `KXNHLSOG` returned zero open markets. '
        '`KXNHLSAVE` returned 10 November 3 markets, but none has event membership in `KXMVECROSSCATEGORY-R`. '
        '`KXNHLSAVES` returned zero. NHL team totals returned 110 tonight, with zero eligible events.',
        '2. **Very little high-ask prop supply:** among eligible NHL YES contracts in the 80–96¢ band, '
        'only Connor McDavid (EDM) 1+ point is available; no assists contract qualifies on price. '
        'The production PMF gives 65.32% against an 81¢ ask, yielding 73.16% after the blend. '
        'A different saved sport-priors forecast gives 86.67% and an 83.84% blend, but that unvalidated challenger '
        'is not substituted for the production projection. Its most favorable inclusion is quantified below.',
        f"3. **Numeric gates fail:** {summary['supported_model_rows']} in-range rows have a supported saved exact-contract model; "
        'all fail `blended p >= ask`. Other in-range CFB first-half/team-total rows have no supported saved exact-contract model. '
        'No skater has a current confirmed local participation snapshot. No calibration-proof requirement was added to the user’s numeric rules.',
        f"4. **BIG is impossible even before probability/availability gates:** an exact per-game enumeration of all {len(rows)} "
        'in-scope, eligible-event, in-range YES markets, including otherwise unsupported CFB team totals and first halves, '
        'subject only to ≤4/game, event `size_max`, and one leg/player, gives '
        f"a maximum standalone-ask product multiplier of **{summary['price_only_upper_bound']['posted_multiplier']:.2f}×** "
        f"using {summary['price_only_upper_bound']['n_legs']} legs. This is below 150×. "
        'The looser count-only ceiling is 20 legs at 80¢ each, or 86.74×; NHL totals have `size_max=1`, '
        'so nested totals cannot supply extra legs.',
        f"5. **Favorable model sensitivity also misses SAFE:** removing the saved game-model CDF calibration layer, "
        'waiving participation confirmation and allowing the alternative saved McDavid prior leaves '
        f"{len(sensitivity)} numeric candidates and at most **{summary['favorable_model_sensitivity_upper_bound']['posted_multiplier']:.2f}×**. "
        'This is a diagnostic, not a replacement selection policy. There is no supported way to reach 8× by changing only which of these saved forecasts is read.',
        '', '## Method and JSON compatibility','',
        'The current request’s 8–12×, 30–60× and 150–300× bands override the background BLAINE.md preference for ≥250×; '
        'that older preference was not used to reject SAFE or MID. '
        '`p_blend = min(0.5 × p_model + 0.5 × ask, ask + 0.04)`. Asks must be 0.80–0.96 inclusive; '
        'only the selected YES outcome is evaluated. Models, projections and input data are read only. '
        'Player N+ uses `1 − sum(PMF[0:N])`. NHL/CFB totals and CFB margin lines use the saved independent '
        '`sport_priors` game-model mean, empirical residual CDF and its existing slope/intercept transformation '
        'at the exact half-point strike. No fresh fit or tail uplift was performed. These game-line probabilities '
        'are not certified at these alt strikes; no NHL model is claimed calibrated.',
        '', f"The production NHL projection was generated {prod['generated']}; its player features are as of November 1, "
        'and probabilities are conditional on playing. The alternative sport-priors snapshot is dated early November 3. '
        'Missing CFB team-total and first-half models are not imputed from a total/margin forecast; that would require '
        'an additional validated joint or period model.',
        '', '`place_ab.py` consumes `legs`, `ticker`, `event`, `start_utc`, `player`, `price` and `p`; '
        'it always refreshes `yes_ask_dollars` and submits `side="yes"`. Consequently a NO leg inserted in this JSON '
        'would be interpreted as YES by that reader. NO-side points/assists were not disguised as compatible YES legs. '
        'The empty arrays make the existing `leg_floor.check_slip` return `empty_slip`; do not run a placement script '
        'on these infeasibility records.',
        '', '“Posted multiplier” in the supplied builder means `1 / product(selected asks)`, before fees. '
        'It is a calculation, not an executable combo quote. Actual same-game pricing, scalar/DNP settlement '
        'and fees can differ. Product of blended probabilities would also be an independence calculation, not '
        'a calibrated joint win probability. No quote was requested to resolve either uncertainty.',
        '', '## Market capture and eligibility','',
        f"Kalshi GET capture: {receipts[0]['fetched_at']} through {receipts[-1]['fetched_at']}. "
        'Authentication was loaded by executing only the requested `place_ab.py` text before `from datetime`. '
        'Only GET calls followed. All open-market pages were followed to cursor exhaustion. '
        'Associated-event membership and `is_yes_only`/`size_max` were read from '
        '`GET /trade-api/v2/multivariate_event_collections/KXMVECROSSCATEGORY-R`, matching '
        '[the prior discovery method](../codex_100ideas_2026-11-02/tomorrow.py). '
        'Membership establishes event-level eligibility; exact-leg combo acceptance was not tested by creating a market.',
        '', '| Series | Pages | All open | Nov 3 | Eligible-event Nov 3 |',
        '|---|---:|---:|---:|---:|']
    for r in read(CAPTURE/'inventory.json'):
        lines.append(f"| {r['series']} | {r['pages']} | {r['open_markets']} | {r['tonight']} | {r['combo_eligible']} |")
    lines += ['', 'The CFB API also returned other November 3 events; only OHIO@AKR and BUFF@MOH were admitted. '
              'No NBA, NHL spreads, anytime goals or first-goal markets were selected or used to expand the pool.',
        '', '## Evaluated shortlist, grouped by game','',
        'Every row below passed the ask-range and associated-event checks. “Below ask” and missing-model rows '
        'are exclusions, not picks. PT starts come from the dated ESPN scoreboard, not market expiration timestamps.']
    for s in sorted(schedules.values(),key=lambda s:(s['start_utc'],s['game'])):
        lines += ['',f"### {s['start_pt']} — {s['game']} ({s['sport'].upper()})",'']
        if s['sport']=='nhl':
            parts=[]
            for team in (s['away'],s['home']):
                g=goalies.get(team,{})
                parts.append(f"{team}: {g.get('name','unavailable')} ({'confirmed' if g.get('confirmed') else 'unconfirmed'})")
            lines += ['Goalie context: '+'; '.join(parts)+'. No goalie prop is admitted.','']
        lines += ['| Player / participant | Team | Line / YES outcome | Ask | Repo model p | Blended p | Exclusion |',
                  '|---|---|---|---:|---:|---:|---|']
        for r in [r for r in rows if r['game']==s['game']]:
            why='; '.join(r['rejection_reasons'])
            lines.append(f"| {r['player']} | {r['team']} | {r['leg']} | {r['price']:.2f} | {pct(r['model_p'])} | {pct(r['p'])} | {why} |")
    lines += ['', '## Portfolio overlap and limitations','',
        'The [portfolio study](../codex_portfolio_2026-11-02/REPORT.md) and '
        '[builder](../codex_portfolio_2026-11-02/build_portfolio.py) motivate distributing failures across partly overlapping '
        'tickets, tracking each player across stat types and stressing same-game dependence. With exactly three equal $2 '
        'tickets, a shared leg necessarily exposes $4 of $6 (66.7%); the prior study’s 40% stake cap cannot coexist with '
        'any shared leg in this three-ticket request. The applicable design would cap every leg/player at two tickets, '
        'retain at least one shared leg per pair, avoid a universal anchor, use one leg per player per ticket and ≤4/game. '
        'One failed leg could then eliminate at most two tickets. No such portfolio was emitted because the numeric pool '
        'and payout bands are infeasible. No combined “chance any cashes” or Kelly allocation is invented.',
        '', 'The supplied real-leg history (totals 19/24, spreads 2/12, goals 5/42, ML 3/5) informs the exclusions; '
        'it is not a calibrated probability for a new strike. Samples are small and selected, and shared ticket legs '
        'are dependent. “SAFE” is the requested tier name, not a claim of safety or high ticket win probability.',
        '', 'Availability evidence: the read-only local morning extract contains 130 NHL injury observations and no '
        'current NHL lineup or goalie snapshots. The captured '
        '[RotoWire lineup page](https://www.rotowire.com/hockey/nhl-lineups.php) provides the goalie labels above; '
        'expected starters were not promoted to confirmed. Sources can disagree and labels can change before puck drop. '
        'The official [Devils game preview](https://www.nhl.com/devils/news/topic/game-day/njd-vs-edm/11-03-2026/2026020239/preview-2026020239) '
        'was also checked for the Edmonton/New Jersey matchup. No lineup claim rescues a leg that fails the numeric gate.',
        '', '## Artifacts and verification','',
        '- `candidate_audit.json`: exact tickers, fields compatible with the reader, probability provenance and rejection reasons.',
        '- `summary.json`: per-game exhaustive price-only upper bound and favorable-model sensitivity bound.',
        '- `favorable_sensitivity.json`: diagnostic candidate list; not tickets.',
        '- `capture_20261103/`: full tonight market payloads, collection membership, pagination inventory and GET receipts.',
        '- `context_20261103/`: fresh dated schedules, RotoWire response and read-only local participation extract.',
        '- `model_input_hashes.json`, `protected_before_nov3.json`, `protection_audit.json`: source/protected-file verification.',
        '', 'The three chosen JSON files load through the existing reader’s `json.load(...)["legs"]` interface. '
        'Null ticket-level probabilities distinguish infeasibility from the misleading empty-product value of 1. '
        'No existing file was overwritten by this builder. No protected list or real-bet file was modified; '
        'the final hash audit records any concurrent external changes. No service/recorder restart, deletion, push '
        'or trading write was performed. All task artifacts are committed locally only.']
    with (OUT/'REPORT.md').open('x') as f:
        f.write('\n'.join(lines)+'\n')

if __name__=='__main__':
    main()
