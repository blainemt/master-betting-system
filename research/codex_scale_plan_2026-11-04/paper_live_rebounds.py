"""Offline, append-only live-rebound paper admission engine. No network imports.

Accepts JSONL decision rows from the frozen NBA state model plus native quotes.
It never sends an order/RFQ, pretends a maker fill, or uses final outcomes in
admission. The first qualifying STATE per game is consumed even without a quote.

python3 research/codex_scale_plan_2026-11-04/paper_live_rebounds.py --replay
python3 research/codex_scale_plan_2026-11-04/paper_live_rebounds.py --input /path/to/decision_rows.jsonl

Optional --score-players accepts raw StateModel player feature rows with the
same identity/quote metadata, computes rebound probabilities with the frozen
artifact, then applies admission. Feed timestamps and native mapping must come
from a prospective collector; historical date/tipoff is not a live state clock.
"""
import argparse
import csv
import hashlib
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from common import HERE, ROOT, cost, digest, stamp, day

VERSION='scale-live-rebounds-paper-v1'
RULE='first-per-game-family-92-97-v1'
MODEL_SHA256='13453ed3370c84d174e657a3c044c872aa912a866c1fcb5a681ef2c99ae29a42'
CLOCKS=[12,24,30,36,40,44,46,47]
OUT=ROOT/'research/paper_trading/scale_live_rebounds_v1'

def boolean(v):
    return v is True or str(v).lower()=='true'

def eligibility(r):
    reasons=[]
    def num(k):
        try:
            v=float(r[k]);return v if math.isfinite(v) else None
        except (KeyError,TypeError,ValueError):return None
    p=num('p');elapsed=num('elapsed');remaining=num('remaining');need=num('need')
    if r.get('family')!='reb':reasons.append('wrong_family')
    if p is None or not .92<=p<=.97:reasons.append('p_outside_fixed_rule')
    if elapsed not in CLOCKS:reasons.append('not_a_fixed_clock')
    if remaining is None or remaining<4 or elapsed is None or abs(remaining+elapsed-48)>1e-6:reasons.append('invalid_regulation_clock')
    if num('margin') is None or abs(num('margin'))>=15:reasons.append('blowout_margin')
    for flag in ['on_floor','starter','lineup_valid']:
        if not boolean(r.get(flag)):reasons.append('missing_'+flag)
    if num('fouls') is None or num('fouls')>=4:reasons.append('fouls')
    if num('prior_games') is None or num('prior_games')<5:reasons.append('prior_games')
    if num('team_starters') is None or num('team_starters')<3:reasons.append('team_starters')
    if need is None or need not in [1,2]:reasons.append('need_not_one_or_two')
    if not r.get('game') or not r.get('player'):reasons.append('missing_identity')
    if r.get('model_version')!='nba-pbp-state-2026-11-03-v1' or r.get('rule_id')!=RULE:reasons.append('unverified_model_or_rule')
    return reasons

def decide(r,seen,bankroll=100.,reserve=0.):
    # Do not include hit, final stats, actual, or result in the decision hash.
    inputs={k:v for k,v in r.items() if k not in ['hit','result','actual','final_stats','future_minutes','settlement']}
    identifier=hashlib.sha256(json.dumps(inputs,sort_keys=True,default=str).encode()).hexdigest()
    out=dict(version=VERSION,id=identifier,logged_at=datetime.now(timezone.utc).isoformat(),paper_only=True,
             order_ready=False,game=r.get('game'),player=r.get('player'),ticker=r.get('ticker'),threshold=r.get('threshold'),
             decision_inputs=inputs,action='skip',reasons=[],assumed_filled=False,paper_reserved_dollars=0)
    reasons=eligibility(r)
    if reasons:out['reasons']=reasons;return out
    key=str(r['game'])
    if key in seen:out['reasons']=['first_qualifying_state_already_consumed'];return out
    seen.add(key) # price failures do not permit another look at the same game
    out['consumes_game']=True
    quote=r.get('quote')
    if not isinstance(quote,dict):out['reasons']=['no_synchronized_native_quote'];return out
    for field in ['game','player']:
        if str(quote.get(field))!=str(r.get(field)):reasons.append('quote_identity_'+field)
    try:
        if float(quote['threshold'])!=float(r['threshold']):reasons.append('quote_identity_threshold')
    except (ValueError,TypeError,KeyError):reasons.append('quote_identity_threshold')
    if quote.get('side')!='yes' or not str(quote.get('ticker','')).startswith('KXNBAREB-'):reasons.append('not_native_yes_rebounds')
    try:
        if float(str(quote.get('ticker','')).split('-')[-1])!=float(r['threshold']):reasons.append('ticker_threshold_mismatch')
    except (ValueError,TypeError,KeyError):reasons.append('ticker_threshold_unverified')
    out['ticker']=quote.get('ticker')
    now=stamp(r.get('decision_at'));state=stamp(r.get('state_observed_at'));qt=stamp(quote.get('fetched_at'))
    if None in [now,state,qt] or not (0<=now-state<=5 and 0<=now-qt<=5 and abs(state-qt)<=3):reasons.append('stale_future_or_unsynchronized_clocks')
    # Fair probability remains our model. Market only supplies a veto/value check.
    try:
        ask=float(quote['ask']);size=float(quote['ask_size']);bid=float(quote['bid'])
        if not all(math.isfinite(v) for v in [ask,size,bid]) or not 0<bid<=ask<1 or size<1:raise ValueError()
    except (KeyError,ValueError,TypeError):reasons.append('missing_valid_price_or_depth');ask=size=bid=None
    if quote.get('status') not in ['active','open']:reasons.append('market_not_open')
    p=float(r['p'])
    if ask is not None:
        c=cost(ask)
        # .92 is a historical research floor, not a current-season confidence bound.
        # Test point estimate 160/165 never replaces the row's own forecast.
        conservative=min(p,.92)
        if p-ask>.15:reasons.append('model_market_disagreement')
        if conservative-c<.02:reasons.append('less_than_two_cent_conservative_price_gap')
        f=max(0,(conservative-c)/(1-c))*.25
        dollars=min(bankroll*.01,bankroll*f,max(0,bankroll*.05-reserve),ask*size)
        count=min(math.floor(size),math.floor(dollars/c))
        if count<1:reasons.append('risk_budget_below_one_contract')
        out.update(model_p=p,research_floor=conservative,ask=ask,one_contract_allin=c,
                   hypothetical_roi=conservative/c-1,quarter_kelly_cash_fraction=f)
        if not reasons:
            out.update(action='paper_intent',hypothetical_contracts=count,paper_reserved_dollars=cost(ask,count),
                       fill_status='unverified; need later executable quote/trade evidence',promotion='disabled')
    out['reasons']=reasons
    return out

def score_players(rows):
    """Score only current features, never final labels, using the prior artifact."""
    sys.path.insert(0,str(ROOT))
    import joblib
    if digest(ROOT/'research/codex_live_2026-11-03/model.joblib')!=MODEL_SHA256:
        raise ValueError('Frozen model artifact hash changed; create a new version and revalidate.')
    model=joblib.load(ROOT/'research/codex_live_2026-11-03/model.joblib')
    for row in rows:
        raw=float(model.prop_probabilities([row],['reb'],[int(row['need'])])[0])
        yield dict(row,raw_p=raw,p=float(model.calibrate('reb',[raw])[0]),family='reb',
                   model_version='nba-pbp-state-2026-11-03-v1',rule_id=RULE)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--input',type=Path);parser.add_argument('--replay',action='store_true');parser.add_argument('--score-players',action='store_true');parser.add_argument('--bankroll',type=float,default=100.)
    args=parser.parse_args()
    if args.bankroll<=0:raise ValueError('positive hypothetical bankroll required')
    if args.replay:
        with (ROOT/'research/codex_live_2026-11-03/test_safe_legs.csv').open() as stream:
            rows=[dict(r,model_version='nba-pbp-state-2026-11-03-v1',rule_id=RULE) for r in csv.DictReader(stream) if r['family']=='reb']
        source='historical March-April fixed-rule replay; no synthetic quotes'
    elif args.input:
        rows=[json.loads(s) for s in args.input.read_text().splitlines() if s.strip()]
        source=str(args.input)
    else:parser.error('--input or --replay required')
    if args.score_players:rows=list(score_players(rows))
    # The frozen evaluator breaks same-clock ties by threshold, then athlete ID.
    # A collector submits a complete clock bundle, not a winner-selected row.
    rows=sorted(rows,key=lambda r:(str(r.get('slate_date',r.get('date',''))),str(r.get('game','')),
                                  float(r.get('elapsed',0)),float(r.get('threshold',0)),str(r.get('player',''))))
    OUT.mkdir(parents=True,exist_ok=True);journal=OUT/'decisions.jsonl';seen=set();ids=set();reserved_by_slate={}
    if journal.exists():
        for line in journal.read_text().splitlines():
            r=json.loads(line);ids.add(r['id'])
            if r.get('consumes_game'):seen.add(str(r['game']))
            slate=day(r.get('decision_inputs',{}).get('decision_at'))
            reserved_by_slate[slate]=reserved_by_slate.get(slate,0)+r.get('paper_reserved_dollars',0)
    written=0;actions={}
    with journal.open('a') as stream:
        for row in rows:
            slate=day(row.get('decision_at'))
            decision=decide(row,seen,args.bankroll,reserved_by_slate.get(slate,0))
            if decision['id'] in ids:continue
            decision['source']=source
            stream.write(json.dumps(decision,sort_keys=True,allow_nan=False)+'\n');stream.flush()
            ids.add(decision['id']);reserved_by_slate[slate]=reserved_by_slate.get(slate,0)+decision['paper_reserved_dollars'];written+=1
            actions[decision['action']]=actions.get(decision['action'],0)+1
    manifest=dict(version=VERSION,source=source,new_decisions=written,actions=actions,real_allocation=0,
                  all_intents_unfilled=True,model_artifact_sha256=digest(ROOT/'research/codex_live_2026-11-03/model.joblib'),
                  code_sha256=digest(Path(__file__)),input_sha256=digest(args.input if args.input else ROOT/'research/codex_live_2026-11-03/test_safe_legs.csv'),
                  note='Prospective collector required. No current-season quote certification; no strategy promoted.')
    with (OUT/('run_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.json')).open('x') as stream:json.dump(manifest,stream,indent=2)
    print(json.dumps(manifest))

if __name__=='__main__':main()
