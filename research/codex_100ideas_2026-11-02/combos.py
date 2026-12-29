"""Near-miss forensics and fixed-nine-leg, fixed-clock allocation replays.

Allocation replays use actual individual contract lines. They are NOT filled
combo backtests: there is no historical RFQ for each counterfactual ticket.
"""
from lab import *
from collections import defaultdict, Counter
from zoneinfo import ZoneInfo
import sys
sys.path.insert(0,str(ROOT))
from models.harness import norm_name

POLICIES = [
 ('K01','calibrated','Rank by the validation-selected prequential calibrator'),
 ('K02','agreement','Cap model-book disagreement at fifteen points'),
 ('K03','multi_book','Require multiple independent book quotes'),
 ('K04','fresh','Require a matching quote no older than fifteen minutes'),
 ('K05','news','Exclude explicit stale/news/injury warnings'),
 ('K06','no_threes','Remove NBA threes before rebuilding nine legs'),
 ('K07','no_pra','Remove NBA PRA before rebuilding nine legs'),
 ('K08','p80','Require all nine legs to have calibrated probability >=80%'),
 ('K09','p65','Require all nine legs to have calibrated probability >=65%'),
 ('K10','one_game','Use at most one leg per game'),
 ('K11','two_game','Use at most two legs per game'),
 ('K12','mixed','Allow independently forecast ML/spread/total legs among props'),
 ('K13','frechet','Require a positive Frechet all-hit lower bound'),
 ('K14','prior_bust','Drop cells with excess busts in prior settled grades'),
 ('K15','lower80','Require a trailing empirical 95% hit-rate lower bound >=80%'),
 ('K16','stat_diversity','Use at most one instance of a stat per game'),
]


def forensics():
    source = ROOT/'research/codex_review_2026-11-02/combos_graded.json'
    tickets = json.loads(source.read_text())
    save('settled_combo_source.json',tickets)
    unique = {}
    for t in tickets:
        for leg in t['legs']:
            key = (leg['ticker'],leg['side'])
            unique.setdefault(key,leg)
    groups = defaultdict(list)
    for leg in unique.values():
        if leg['result'] not in ('win','loss'):
            continue
        groups[(leg['league'],leg['bet_type'],leg['side'])].append(leg)
    busts = []
    for key,legs in sorted(groups.items()):
        p = [r['p'] for r in legs if number(r.get('p'))]
        y = [int(r['result']=='win') for r in legs]
        busts.append(dict(sport=key[0],leg_type=key[1],side=key[2],n=len(legs),losses=len(y)-sum(y),
            bust_rate=1-np.mean(y),expected_bust_rate=1-np.mean(p) if len(p)==len(legs) else None,
            excess_bust_rate=np.mean(p)-np.mean(y) if len(p)==len(legs) else None,
            hit_wilson_95=wilson(sum(y),len(y))))
    summary = dict(tickets=len(tickets),definite_losses=sum(t['status']=='lost' for t in tickets),
        wins=sum(t['status']=='won' for t in tickets),
        combo_hit_rate=sum(t['status']=='won' for t in tickets)/len(tickets),
        dates=sorted({t['date'] for t in tickets}),
        one_to_three_leg_misses=sum(1<=t['counts'].get('loss',0)<=3 for t in tickets),
        unresolved_legs=sum(t['counts'].get('pending',0) for t in tickets),
        unique_contract_sides=len(unique),settled_unique_contract_sides=sum(r['result'] in ('win','loss') for r in unique.values()),
        ticket_hit_interval='Three overlapping outcome dates are insufficient for a defensible independent-ticket confidence interval.',
        note='All 19 have at least one settled loss, so pending other legs cannot rescue them. Earlier review is the settlement snapshot; later results were not fabricated.')
    save('combo_forensics.json',dict(summary=summary,leg_types=busts))
    table_csv('bust_rates.csv',busts)
    return summary


def build(pool, policy, history):
    candidates = []
    bycell = defaultdict(list)
    for r in history:
        bycell[(r['sport'],r['market'],r['side'])].append(r)
    for r in pool:
        if not number(r.get('market_p')) or not .35<=r['market_p']<=.65:
            continue
        if r['p']<.5 or (policy!='baseline' and r['q']<.5):
            continue
        if policy!='mixed' and r.get('kind')=='game':
            continue
        if policy=='agreement' and abs(r['p']-r['market_p'])>.15:
            continue
        if policy=='multi_book' and r['n_books']<2:
            continue
        if policy=='fresh' and (r.get('quote_age_minutes') is None or r['quote_age_minutes']>15):
            continue
        if policy=='news' and any(s in ' '.join(r['flags']).lower() for s in ['stale','news','injur']):
            continue
        if policy=='no_threes' and r['sport']=='nba' and r['market']=='player_threes':
            continue
        if policy=='no_pra' and r['market']=='player_points_rebounds_assists':
            continue
        if policy in {'p80','p65'} and r['q']<int(policy[1:])/100:
            continue
        if policy in {'prior_bust','lower80'}:
            h = bycell[(r['sport'],r['market'],r['side'])]
            if policy=='prior_bust' and len(h)>=30 and np.mean([x['p']-x['y'] for x in h])>.05:
                continue
            if policy=='lower80':
                ci = wilson(sum(x['y'] for x in h),len(h))
                if len(h)<50 or not ci or ci[0]<.8:
                    continue
        candidates.append(r)
    score = lambda r:r['p'] if policy=='baseline' else r['q']
    chosen, players, games, stats = [],set(),Counter(),set()
    for r in sorted(candidates,key=lambda r:(-score(r),r['issued'],str(r['id']))):
        player = (r['sport'],r['event'],r['player_key'])
        game = (r['sport'],r['event'])
        stat = (game,r['market'])
        if r.get('kind')!='game' and player in players:
            continue
        if policy=='one_game' and games[game]>=1:
            continue
        if policy in {'two_game','mixed'} and games[game]>=2:
            continue
        if policy=='stat_diversity' and stat in stats:
            continue
        if policy=='mixed' and r.get('kind')=='game' and any(x.get('kind')=='game' and x['event']==r['event'] for x in chosen):
            continue
        chosen.append(r);players.add(player);games[game]+=1;stats.add(stat)
        if len(chosen)==9:
            break
    if len(chosen)!=9:
        return dict(status='NO_TICKET',candidate_n=len(candidates),selected_n=len(chosen))
    lower = max(0.,sum(r['q'] for r in chosen)-8)
    if policy=='frechet' and lower<=0:
        return dict(status='NO_TICKET',candidate_n=len(candidates),selected_n=9,reason='unidentified dependence gives zero lower all-hit bound')
    return dict(status='PAPER_ALLOCATION',legs=[{k:r.get(k) for k in ['id','kind','sport','event','player','market','side','line','p','q','y','issued','venue_verified','line_evidence']} for r in chosen],
        n=9,hit=int(all(r['y'] for r in chosen)),failures=sum(1-r['y'] for r in chosen),
        independent_probability_diagnostic=float(np.prod([r['q'] for r in chosen])),
        frechet_lower=lower,frechet_upper=min(r['q'] for r in chosen),
        game_legs=sum(r.get('kind')=='game' for r in chosen),
        price_status='No historical RFQ for this reconstructed combo; no payout, EV or ROI claim.')


def run():
    save('combo_experiment_spec.json',dict(policies=POLICIES,legs=9,
        decision_windows_PT=['09:30','14:00'],normal_line_proxy='exact-strike book no-vig in [35%,65%]; main-line status not independently certified',
        input_rule='Only contracts issued by the decision clock whose event has not started.',
        baseline='Nine highest raw selected-side probabilities, one player per game, same line pool and decision cutoff.',
        price_rule='No product-of-leg-prices payout claim; execution requires a real same-combo RFQ.',
        causal_limit='Counterfactual tickets lack RFQ and issuance receipts; this is allocation research on real graded legs.'))
    summary = forensics()
    rows = read_rows('contracts.jsonl.gz')
    rows.sort(key=lambda r:(r['issued'],r['id']))
    matrix = np.load(OUT/'experiment_predictions.npz')
    promoted = json.loads((OUT/'promotion.json').read_text())
    selected = promoted['candidate']
    for i,r in enumerate(rows):
        assert r['id']==matrix['ids'][i]
        r.update(q=float(matrix[selected][i]) if selected else r['p'],kind='prop')
    game_ids = {r['event_key']:str(r['source_event_id']) for r in read_rows('game_line_extract.jsonl.gz')}
    game_pool = []
    for i,r in enumerate(read_rows('game_predictions.jsonl.gz')):
        if r['experiment']!='G01':
            continue
        over = r['p']>=.5
        market = r['market']
        game_pool.append(dict(id='game:'+str(i),kind='game',sport=r['sport'],event=game_ids[r['event_key']],
            player=None,player_key='',market=market,side=('home' if over else 'away') if market in {'spread','moneyline'} else 'over' if over else 'under',
            line=-r['line'] if market=='spread' and not over else r['line'],
            p=r['p'] if over else 1-r['p'],q=r['p'] if over else 1-r['p'],y=r['y'] if over else 1-r['y'],
            market_p=r['book_p'] if over else 1-r['book_p'],issued=r['issued'],start=r['start'],day=r['game_date'],
            n_books=1,flags=[],quote_age_minutes=0,venue_verified=True,line_evidence='observed_pregame_game_line'))
    decisions = []
    PT = ZoneInfo('America/Los_Angeles')
    for day in sorted({r['day'] for r in rows}):
        for clock in ['09:30','14:00']:
            cutoff = datetime.fromisoformat(day+'T'+clock+':00').replace(tzinfo=PT).astimezone(timezone.utc)
            pool = [r for r in rows if r['day']==day and stamp(r['issued'])<=cutoff<stamp(r['start'])]
            gpool = [r for r in game_pool if r['day']==day and stamp(r['issued'])<=cutoff<stamp(r['start'])]
            history = [r for r in rows if stamp(r['graded'])<cutoff and stamp(r['issued'])<cutoff]
            baseline = build(pool,'baseline',history)
            decisions.append(dict(day=day,clock=clock,policy='K00',**baseline))
            for ident,mode,_ in POLICIES:
                result = build(pool+gpool if mode=='mixed' else pool,mode,history)
                decisions.append(dict(day=day,clock=clock,policy=ident,**result))
    for r in decisions:
        r['stage'] = 'final' if r['day']>='2026-10-30' else 'earlier_diagnostic'
    save('combo_replays.json',decisions)
    aggregate = []
    bases = {(r['day'],r['clock']):r for r in decisions if r['policy']=='K00'}
    for stage in ['all_diagnostic','final']:
      for ident,mode,desc in [('K00','baseline','Raw-probability nine-leg baseline')]+POLICIES:
        ds = [r for r in decisions if r['policy']==ident and (stage=='all_diagnostic' or r['stage']=='final')]
        qualified = [r for r in ds if r['status']=='PAPER_ALLOCATION']
        paired = [r for r in qualified if bases[(r['day'],r['clock'])]['status']=='PAPER_ALLOCATION']
        aggregate.append(dict(id=ident,stage=stage,idea=desc,decision_windows=len(ds),qualified=len(qualified),
            unique_dates=len({r['day'] for r in qualified}),hits=sum(r['hit'] for r in qualified),
            hit_rate=float(np.mean([r['hit'] for r in qualified])) if qualified else None,
            paired_n=len(paired),paired_hit_delta=float(np.mean([r['hit']-bases[(r['day'],r['clock'])]['hit'] for r in paired])) if paired else None,
            mean_failures=float(np.mean([r['failures'] for r in qualified])) if qualified else None,
            game_legs=sum(r['game_legs'] for r in qualified),decision='PAPER_ONLY' if qualified else 'BLOCKED_NO_TICKET',
            reason='No counterfactual RFQ, fee receipt or calibrated full-ticket joint model. Overlapping decision windows are not independent nights.'))
    save('combo_results.json',dict(real_tickets=summary,allocation=aggregate))
    table_csv('combo_tests.csv',aggregate)
    print(json.dumps(aggregate,indent=2),flush=True)


if __name__=='__main__':
    run()
