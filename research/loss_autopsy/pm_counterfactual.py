"""Missed-leg root causes, opposite-side analysis and passed winning board legs."""
import os, glob, re, collections, datetime as dt
from pm_common import *
from pm_sports import kalshi_box
from pm_kalshi import side_result
import pm_odds

BLOWOUT={'nba':18,'nhl':3,'ncaab':20,'nfl':18,'ncaaf':20,'ncaawb':20}
CONTEXT={
 'f1_matchup':'adverse_matchup','f9_funnel':'adverse_defensive_funnel','f2_rest':'rest_or_back_to_back',
 'f3_usage':'usage_trend','f4_hot':'hot_streak','f6_tail':'tail_volatility','f8_role':'role_change',
 'f10_homeaway':'home_away_travel','f12_vs_opp':'player_vs_opponent','f7_env':'game_environment',
 'f5_teammate_out':'teammate_out','f13_opp_late_out':'opponent_late_out','f14_teammate_cleared':'teammate_cleared',
 'f11_refs':'referee_profile'}

def fmt(x):
    return 'unknown' if x is None else f'{x:.3f}'

def classify(l):
    tags=set(l.get('prior_cause_tags') or [])
    ctx=l.get('context') or {}
    flags=l.get('context_flags') or []
    box=str(l.get('box') or '').lower()
    cats=collections.defaultdict(list)
    if l.get('dnp'):cats['injury'].append('did_not_play')
    if re.search(r'\b(injured|injury|left the game|exited|did not return|dnp|ruled out)\b',box):
        cats['injury'].append('injury_or_exit_in_game_notes')
    if tags & {'injury or role change','injury_usage_shift'}:
        cats['injury'].append('recorded_injury_or_role_change')
    inj=str(l.get('injury_at_entry') or '').lower()
    if re.search(r'\b(questionable|doubtful|out|probable|game.time|gtd)\b',inj):
        cats['injury'].append('pregame_injury_designation')
    if 'f5_teammate_out' in flags:cats['injury'].append('key_teammate_out')
    if 'f13_opp_late_out' in flags:cats['injury'].append('opponent_late_out')

    mins=num(l.get('minutes'));base=first(num(l.get('l5_min')),num(l.get('projected_minutes')),num(l.get('season_min')))
    reduced=mins is not None and base is not None and base>0 and (mins<=base*.8 or base-mins>=5)
    gm=num(l.get('game_margin_abs'));threshold=BLOWOUT.get(l['sport'])
    blowout=gm is not None and threshold is not None and gm>=threshold
    if blowout and (reduced or 'blowout_minutes' in tags):
        cats['blowout_benching'].append('blowout_with_reduced_minutes')
    sub=[]
    if blowout and not cats.get('blowout_benching'):sub.append('blowout_without_confirmed_benching')
    if reduced:sub.append('reduced_minutes')

    if 'foul_trouble' in tags or (l['sport']=='nba' and (num(l.get('fouls')) or 0)>=5):
        cats['ref_goalie_pace'].append('foul_trouble')
    for t in sorted(tags):
        if t.startswith('pace:') or t in ('goalie','ref','referee'):
            cats['ref_goalie_pace'].append(t)
    if 'f11_refs' in flags:cats['ref_goalie_pace'].append('referee_profile')
    if l['sport']=='nhl':
        for g in l.get('goalies') or []:
            if g.get('team') and l.get('team') and team(g['team'])!=team(l['team']):
                if l['side']=='yes' and g.get('save_pct') is not None and g['save_pct']>=.95:
                    cats['ref_goalie_pace'].append('opposing_goalie_save_pct_ge_95')
                if l['side']=='no' and (g.get('goals_against') or 0)>=5:
                    cats['ref_goalie_pace'].append('opposing_goalie_allowed_5plus')
    if l['sport']=='nba' and l.get('game_fga'):
        if l['game_fga']<=155:cats['ref_goalie_pace'].append('low_combined_field_goal_attempts')
        elif l['game_fga']>=195:cats['ref_goalie_pace'].append('high_combined_field_goal_attempts')

    l10=num(l.get('l10_side_rate'))
    if l10 is not None and l10<=.6:cats['projection_error'].append('recent_baseline_below_selected_probability')
    if 'model overconfidence in band' in tags:cats['projection_error'].append('model_overconfidence')
    mg=num(l.get('margin'))
    actual=num(l.get('actual'));avg=num(l.get('l10_mean'))
    if actual is not None and avg is not None and l.get('line') is not None and not is_game_market(l['market']):
        line=l['line']
        if l['platform']=='dabble':
            baseline_bad=(avg<line) if l['side']=='yes' else (avg>line)
        else:
            baseline_bad=(avg<line) if l['side']=='yes' else (avg>=line)
        if baseline_bad:cats['projection_error'].append('pregame_average_on_losing_side_of_line')

    ask=l.get('ask') if l['platform']=='kalshi' else first(l.get('market_p'),l.get('ask'))
    model=l.get('model_p');cal=l.get('cal_use')
    if ask is not None:
        if model is not None and abs(model-ask)>=.05:cats['model_market_disagreement'].append('model_vs_price_ge_5pts')
        if cal is not None and abs(cal-ask)>=.05:cats['model_market_disagreement'].append('calibrated_vs_price_ge_5pts')
    if not l.get('has_model'):cats['model_market_disagreement'].append('unmodeled')
    if l.get('prot_status')=='PROT':cats['model_market_disagreement'].append('protected_market')

    close=mg is not None and -1<=mg<=0
    if l['platform']=='dabble':close=mg is not None and abs(mg)<=.5
    if close:cats['variance'].append('exact_0.5_hook' if l['platform']=='dabble' else 'near_line_0_to_1')
    shooting=[t for t in tags if t.startswith('shooting_variance')]
    for t in sorted(shooting):cats['variance'].append(t)

    # Direct game events take precedence. Close misses remain variance unless a
    # pregame projection problem is supported by historical baseline evidence.
    order=['injury','blowout_benching','ref_goalie_pace','projection_error','variance','model_market_disagreement']
    primary=next((c for c in order if cats.get(c)),None)
    if primary is None:
        primary='variance';cats['variance'].append('unexplained_residual')
    for c in order:
        if c!=primary:sub.extend(f'{c}:{t}' for t in cats.get(c,[]))
    if 'correlated pair' in tags:sub.append('correlated_pair')
    if l.get('in_game'):sub.append('in_game_entry')
    return primary,list(dict.fromkeys(cats[primary]+sub))

def missed(l,calibration=None):
    cause,sub=classify(l)
    platform=l['platform']
    ask=l.get('ask') if platform=='kalshi' else first(l.get('ask'),l.get('market_p'))
    opp=l.get('opposite_ask')
    opp_implied=opp if opp is not None else (1-ask if ask is not None else None)
    model=l.get('model_p');cal=l.get('cal_use')
    signals=[]
    def sig(name,detail):signals.append(dict(signal=name,detail=detail))
    base=first(l.get('l5_min'),l.get('projected_minutes'))
    if base is not None:
        low={'nba':24,'nhl':14,'ncaab':24}.get(l['sport'])
        if low and base<low and l['side']=='yes':sig('low_pregame_minutes',f'pregame minutes baseline {base:.1f}')
    for f in l.get('context_flags') or []:
        sig(CONTEXT.get(f,f),f'archived context flag {f}')
    ctx=l.get('context') or {}
    sp=num(ctx.get('spread'))
    if sp is not None and abs(sp)>={'nba':10,'nhl':1.5,'ncaab':12,'nfl':10,'ncaaf':14}.get(l['sport'],99):
        sig('pregame_blowout_risk',f'pregame spread {sp:g}')
    if ask is not None:
        for name,p in [('model_p',model),('cal_use',cal)]:
            if p is not None and p<ask-.001:
                sig('negative_'+name+'_edge',f'{name} {p:.3f} < entry/reference {ask:.3f}')
    if l.get('prot_status')=='PROT':sig('protected_market','protected contract; protection may carry additional price/vig')
    if not l.get('has_model'):sig('unmodeled','no model probability recorded')
    if l.get('l10_side_rate') is not None and l['l10_side_rate']<=.6:
        sig('weak_recent_hit_rate',f"last-10 selected-side rate {l['l10_side_rate']:.2f}")
    if l.get('exact_half_hook'):
        sig('exact_half_hook','Dabble result finished exactly 0.5 on the losing side of the line')
    elif l.get('margin') is not None and -1<=l['margin']<0:
        sig('line_hook_vulnerability','finished within one unit of the winning threshold')
    if l.get('in_game'):sig('in_game_entry','entered after game start')

    opposite='no' if l['side']=='yes' else 'yes'
    if platform=='dabble':opposite='less' if l['side']=='yes' else 'more'
    reasons=[]
    if model is not None and model>=.5:
        reasons.append(f'pregame model favored the selected side ({model:.3f} vs {1-model:.3f} opposite)')
    elif cal is not None and cal>=.5:
        reasons.append(f'pregame calibrated probability favored the selected side ({cal:.3f} vs {1-cal:.3f})')
    elif ask is not None and ask>=.5:
        reasons.append(f'selected side was the market favorite ({ask:.3f}); opposite side was the lower-probability outcome')
    elif ask is not None:
        reasons.append(f'selected side price was {ask:.3f}; no recorded majority-probability explanation')
    else:reasons.append('entry price and model probability were not recorded')
    opp_probs=[1-p for p in (cal,model) if p is not None]
    opposite_edge=None
    if opp_probs and opp_implied is not None:opposite_edge=opp_probs[0]-opp_implied
    if opposite_edge is not None:
        reasons.append('opposite side also had negative pregame expected value' if opposite_edge<=0 else
                       'recorded probabilities indicate the opposite side had positive pregame value')
    if signals:
        reasons.append('signals to review: '+', '.join(dict.fromkeys(s['signal'] for s in signals)))
    else:reasons.append('no archived pregame warning signal')
    return dict(type='missed_leg',platform=platform,date=l['date'],ticket=l['ticket'],tag=l['tag'],
        placement=l.get('placement'),ticker=l.get('ticker'),key=l.get('key'),label=l['label'],
        sport=l['sport'],market=l['market'],side=l['side'],prot_status=l['prot_status'],
        line=l.get('line'),actual=l.get('actual'),margin=l.get('margin'),final=l.get('final'),
        minutes=l.get('minutes'),root_cause=cause,sub_tags=sub,
        classification_basis='deterministic rules over recorded pregame data and final results; not a proven causal attribution',
        opposite_side_analysis=dict(
            opposite_side=opposite,opposite_implied_price=opp_implied,
            opposite_price_source=('logged opposite ask or complement of logged bid' if opp is not None else
                                   '1 - selected entry price (theoretical; spread excluded)' if ask is not None else 'unavailable'),
            opposite_model_p=1-model if model is not None else None,
            opposite_cal_use=1-cal if cal is not None else None,
            opposite_pregame_edge=opposite_edge,
            opposite_single_leg_profit_per_contract=(1-opp_implied) if opp_implied is not None else None,
            context_signals=signals,missed_signal_reason='; '.join(reasons)))

def board_rows(dates=None):
    rows={}
    def add(r,priority=0):
        t=r.get('ticker');side=str(r.get('side') or '').lower()
        if not isinstance(t,str) or side not in ('yes','no'):return
        p=parse(t)
        date=r.get('date') or p['date']
        if dates is not None and date not in dates:return
        k=(date,t,side)
        r=dict(r,date=date,side=side)
        old=rows.get(k)
        if old is None:
            r['sources']=[r['source']];rows[k]=r
        else:
            sources=list(dict.fromkeys(old['sources']+[r['source']]))
            # Prefer explicit decision records, then fill missing fields.
            if priority>old.get('_priority',0):
                merged=dict(old)
                merged.update({a:b for a,b in r.items() if b is not None})
            else:
                merged=dict(old)
                for a,b in r.items():
                    if merged.get(a) is None and b is not None:merged[a]=b
            merged['_priority']=max(priority,old.get('_priority',0))
            merged['sources']=sources
            rows[k]=merged

    for (t,s),(a,b) in pm_odds.forward_index().items():
        p=parse(t)
        add(dict(date=p['date'],ticker=t,side=s,player=a.get('player'),team=a.get('team'),
                 ask=prob(a.get('ask')),bid=prob(a.get('bid')),model_p=prob(a.get('model_p')),cal_use=prob(a.get('cal_p')),
                 captured_at=a.get('logged_at'),tip=a.get('tip'),injury=a.get('injury'),
                 source='research/forward_tracker/log.jsonl',timing='pregame'),0)

    for pattern in ('*_leg_pool*.csv','*_cell_pools.csv'):
        for f in sorted(glob.glob(ROOT+'research/slate_planner/'+pattern)):
            date=os.path.basename(f)[:10]
            if dates is not None and date not in dates:continue
            for r in read_csv(f):
                lid=r.get('leg_id') or ''
                if '|' not in lid:continue
                t,s=lid.rsplit('|',1)
                reason=None
                if str(r.get('conflict_with_80_rule') or '').upper()=='YES':reason='filtered_by_rule: conflict with 80% rule'
                add(dict(date=date,ticker=t,side=s.lower(),player=r.get('player'),team=r.get('team'),
                    ask=prob(first(r.get('kalshi_ask'),r.get('ask'))),bid=prob(r.get('kalshi_bid')),
                    model_p=prob(r.get('model_p')),cal_use=prob(first(r.get('model_p_cal'),r.get('calibrated_p'))),
                    injury=r.get('injury_status'),pass_reason=reason,source=rel(f),
                    timing='slate planner archive; capture timestamp not recorded'),1)

    for f in sorted(glob.glob(LA+'board_snapshots/*.jsonl')):
        for r in read_jsonl(f):
            captured,tip=ts(r.get('captured_at')),ts(r.get('tip'))
            if captured and tip and captured>=tip:continue
            add(dict(date=r.get('slate_date') or os.path.basename(f)[:10],ticker=r.get('ticker'),side=r.get('side'),
                player=r.get('player'),team=r.get('team'),ask=prob(r.get('side_ask')),bid=prob(r.get('side_bid')),
                model_p=prob(r.get('model_p')),cal_use=prob(r.get('cal_use')),captured_at=r.get('captured_at'),
                tip=r.get('tip'),pass_reason=r.get('pass_reason'),rank=r.get('rank'),
                source=rel(f),timing='pregame' if captured and tip else 'timestamp incomplete'),3)

    # Attach recorded exclusion reasons from provenance checks.
    for f in sorted(glob.glob(ROOT+'research/leg_provenance/20??-??-??_*.json')):
        date=os.path.basename(f)[:10]
        if dates is not None and date not in dates:continue
        d=read_json(f,{}) or {}
        if d.get('venue')!='kalshi':continue
        for r in d.get('exclude') or []:
            key=r.get('leg_key') or ''
            t=r.get('ticker')
            side=key.rsplit('|',1)[1].lower() if '|' in key else str(r.get('side') or '').lower()
            k=(date,t,side)
            if k in rows:
                codes=[str(c) for c in r.get('reason_codes') or []]
                if codes:
                    old=rows[k].setdefault('provenance_exclusions',[])
                    rows[k]['provenance_exclusions']=list(dict.fromkeys(old+codes))
    return list(rows.values())

def passed(kdata,dates,calibration,sports=None,enrich=False):
    rows=board_rows(dates)
    placed=kdata['placed_all']
    outcomes=kdata['outcomes']
    coverage=collections.defaultdict(lambda:dict(board_legs=0,high_probability=0,passed_high_probability=0,graded=0,winners=0))
    winners=[]
    selected=[]
    for r in rows:
        c=coverage[r['date']];c['board_legs']+=1
        if not ((r.get('ask') or 0)>=.8 or (r.get('model_p') or 0)>=.8):continue
        c['high_probability']+=1
        if (r['ticker'],r['side']) in placed:continue
        c['passed_high_probability']+=1
        o=outcomes.get(r['ticker'],{})
        result=side_result(o.get('result'),r['side'])
        r['_result']=result
        r['_value']=o.get('value')
        selected.append(r)

    # Optional box-score enrichment is limited by the caller to a single slate or cached games.
    boxinfo={}
    if sports is not None:
        need=[]
        for r in selected:
            p=parse(r['ticker'])
            if r['_result']=='pending' or (r['_result']=='hit' and num(r.get('_value')) is None):
                if p['sport'] in ('nba','nhl','nfl','ncaab','ncaaf') and p['date']:
                    need.append((p['sport'],p['date'],p['code']))
        need=sorted(set(need))
        # Don't fetch thousands of historical games solely for passed candidates.
        if enrich:
            sports.prefetch_scoreboards((s,d) for s,d,c in need)
        games={}
        for s,d,c in need:
            if enrich:
                g=sports.find_code(s,d,c)
            else:
                # Offline/cache-only lookup: temporarily disable network.
                old=sports.online;sports.online=False
                try:g=sports.find_code(s,d,c)
                finally:sports.online=old
            if g and g.get('final'):games[(s,d,c)]=g['id']
        old=sports.online
        if not enrich:sports.online=False
        try:
            sports.prefetch_boxes((s,e) for (s,d,c),e in games.items())
        finally:sports.online=old
        for r in selected:
            p=parse(r['ticker']);e=games.get((p['sport'],p['date'],p['code']))
            if not e:continue
            old=sports.online;sports.online=False
            try:g=sports.box(p['sport'],e)
            finally:sports.online=old
            l=dict(ticker=r['ticker'],sport=p['sport'],player=r.get('player'),team=r.get('team'))
            info=kalshi_box(g,l)
            boxinfo[(r['date'],r['ticker'],r['side'])]=info
            if r['_result']=='pending' and info.get('actual') is not None:
                a=info['actual'];m=p['market']
                if m in ('MONEYLINE','1H_MONEYLINE'):
                    yes=a>0
                    if a==0:continue
                elif p['line'] is not None:
                    yes=a>p['line']-.5 if is_game_market(m) else a>=p['line']
                else:continue
                r['_result']='hit' if yes==(r['side']=='yes') else 'miss'
                r['_result_source']='ESPN final box score'

    calwin=calibration['windows']['all_time']['kalshi']['slices'].get('sport_market_side',{})
    for r in selected:
        c=coverage[r['date']]
        if r['_result'] in ('hit','miss'):c['graded']+=1
        if r['_result']!='hit':continue
        c['winners']+=1
        p=parse(r['ticker']);ask=r.get('ask');model=r.get('model_p');cal=r.get('cal_use')
        info=boxinfo.get((r['date'],r['ticker'],r['side']),{})
        actual=first(num(r.get('_value')),info.get('actual'))
        mg=margin(p['market'],r['side'],p['line'],actual)
        if mg is not None and mg<0:mg=None
        opposite=(r['ticker'],'no' if r['side']=='yes' else 'yes') in placed
        if r.get('pass_reason'):
            reason=r['pass_reason'];basis='recorded'
        elif ask is None:
            reason='not_priced';basis='inferred'
        elif model is None and cal is None:
            reason='unmodeled';basis='inferred'
        elif (cal if cal is not None else model)<ask:
            reason='filtered_by_model_below_ask';basis='inferred'
        elif r.get('provenance_exclusions'):
            reason='filtered_by_rule: '+','.join(r['provenance_exclusions']);basis='recorded provenance check; may be one wave only'
        elif opposite:
            reason='selected_opposite_side';basis='inferred'
        else:
            reason='not_selected_lower_rank_or_capacity';basis='inferred; no explicit rejection logged'
        key=f"{p['sport']}|{p['market']}|{r['side']}"
        cm=calwin.get(key)
        signals=[]
        if ask is not None and model is not None:
            signals.append(f'model {model:.3f} vs ask {ask:.3f} (difference {model-ask:+.3f})')
        if mg is not None:signals.append(f'won by a margin of {mg:g}')
        if cm and cm.get('n'):
            signals.append(f"{key}: placed distinct legs hit {cm['actual_hit_rate']:.3f} over {cm['n']}")
        winners.append(dict(type='passed_winner',platform='kalshi',date=r['date'],ticker=r['ticker'],side=r['side'],
            sport=p['sport'],market=p['market'],prot_status=p['prot_status'],player=r.get('player'),
            ask=ask,model_p=model,cal_use=cal,actual=actual,winning_margin=mg,
            result_source=r.get('_result_source') or outcomes.get(r['ticker'],{}).get('source'),
            pass_reason=reason,pass_reason_basis=basis,provenance_exclusions=r.get('provenance_exclusions') or [],
            missed_signals=signals,hypothetical_profit_per_contract=1-ask if ask is not None else None,
            sources=r['sources'],snapshot_timing=r.get('timing')))

    # Passed winners are hindsight. Report the full passed cohort too, so the report doesn't imply all passed legs won.
    graded=[r for r in selected if r['_result'] in ('hit','miss')]
    priced=[r for r in graded if r.get('ask') is not None]
    bydate={d:coverage[d] for d in sorted(coverage)}
    wanted=sorted(dates) if dates is not None else sorted(coverage)
    covered=[d for d in wanted if coverage.get(d,{}).get('board_legs')]
    tight=[r for r in priced if r.get('bid') is not None and 0<=r['ask']-r['bid']<=.05+1e-9]
    wide=[r for r in priced if r.get('bid') is not None and r['ask']-r['bid']>.05+1e-9]
    def cohort(rs):
        return dict(n=len(rs),hit_rate=mean([float(r['_result']=='hit') for r in rs]),
                    mean_ask=mean([r['ask'] for r in rs]),
                    hypothetical_profit_per_contract_sum=sum(float(r['_result']=='hit')-r['ask'] for r in rs))
    summary=dict(
        priced_hit_rate=mean([float(r['_result']=='hit') for r in priced]),
        spread_cohorts=dict(spread_le_5c=cohort(tight),spread_gt_5c=cohort(wide)),
        dates=cov(len(covered),len(wanted)),missing_dates=[d for d in wanted if d not in covered],
        board_legs=sum(c['board_legs'] for c in coverage.values()),
        high_probability=sum(c['high_probability'] for c in coverage.values()),
        passed_high_probability=len(selected),graded=cov(len(graded),len(selected)),
        winners=len(winners),losers=sum(r['_result']=='miss' for r in graded),
        passed_hit_rate=len(winners)/len(graded) if graded else None,
        passed_mean_ask=mean([r['ask'] for r in priced]),
        passed_hypothetical_profit_per_contract_sum=sum((1 if r['_result']=='hit' else 0)-r['ask'] for r in priced),
        winner_pass_reasons=dict(collections.Counter(w['pass_reason'] for w in winners).most_common()),
        winner_segments=dict(collections.Counter(f"{w['sport']}|{w['market']}|{w['side']}" for w in winners).most_common(15)),
        by_date=bydate)
    winners.sort(key=lambda w:(w['date'],w['ticker'],w['side']))
    return winners,summary
