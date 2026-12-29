"""Paper Less slips. Pure builder; all SQLite access explicitly read-only.

Conservative dependence haircut: remove 100% of a second same-game leg's
incremental selection weight. Thus one/game (stricter than two/game), pending
reliable event-cluster evidence. No independent same-game EV is advertised.
For this feasible set, top probability per game then top games componentwise
stochastically dominates every alternative: exact EV and expected-log optimum
for every monotone saved payout table. Cross-game independence remains assumed.
"""
import json
import math
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import dabble_payouts as dp
from engine import cal_blend, matchup_terms
from models.harness import norm_name
from scripts import fit_cal_blend as fc
from unders_tracking import wilson

ROOT = Path(__file__).resolve().parents[3]
PT = ZoneInfo('America/Los_Angeles')



def registry_review(rows, now=None):
    """Final selected-population review; retains rejected comparator forecasts."""
    from research.calibration_registry.adapters import review
    return review(rows, 'dabble_less', now)

def key(r):
    return (r['league'], str(r['event_id']), norm_name(r['player']), r['market'], r['line'])


def history(dabble_only=False):
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as c:
        c.row_factory = sqlite3.Row
        rows = c.execute("""SELECT p.*,e.start_utc AS event_start FROM pick_log p
          JOIN events e USING(event_id) WHERE selection='under' AND model_prob IS NOT NULL
          AND player IS NOT NULL ORDER BY shown_at,id""").fetchall()
    out = {}
    for rr in rows:
        r = dict(rr); r['start_utc'] = r['event_start']
        if dabble_only and r['venue'] != 'Dabble': continue
        if not r['shown_at'] < r['start_utc'] or 'placed_in_game' in (r['flags'] or ''): continue
        r['date'] = datetime.fromisoformat(r['start_utc']).astimezone(PT).date().isoformat()
        # Earliest capture for training/grades; preserve first observed grade.
        k = key(r)
        if k not in out: out[k] = r
        elif out[k]['result'] not in ('win','loss') and r['result'] in ('win','loss'):
            out[k].update(result=r['result'], graded_at=r['graded_at'], actual=r['actual'])
    return list(out.values())


def training(rows, date):
    cutoff = datetime.fromisoformat(date).replace(tzinfo=PT).astimezone(timezone.utc).isoformat()
    return [r for r in rows if r['date'] < date and r['result'] in ('win','loss')
            and r.get('graded_at') and r['graded_at'] < cutoff]


def qualified(rows):
    groups = defaultdict(list)
    for r in rows: groups[(r['league'],r['market'])].append(r)
    return {k for k,v in groups.items() if len(v)>=100 and wilson(sum(r['result']=='win' for r in v),len(v))[0]>=.60}


def calibration_rows(rows):
    return [dict(side='under',league=r['league'],p=r['model_prob'],m=r['market_nv'] if r['market_nv'] is not None else r['fair_prob'],y=int(r['result']=='win')) for r in rows]


def correlation(rows):
    """Event-mean standardized residual pair products; equal event weight.
    One highest-model contract/player/event avoids repeated ladder pseudo-pairs.
    Event bootstrap CI; diagnostic, not a fitted joint distribution.
    """
    events = defaultdict(dict)
    for r in rows:
        p=r['model_prob']; name=norm_name(r['player']); ev=events[r['event_id']]
        if name not in ev or p>ev[name]['model_prob']: ev[name]=r
    values=[]; pairs=0
    for ev in events.values():
        rs=list(ev.values()); products=[]
        for i,a in enumerate(rs):
            for b in rs[i+1:]:
                p,q=a['model_prob'],b['model_prob']
                denom=math.sqrt(max(1e-8,p*(1-p)*q*(1-q)))
                products.append(((a['result']=='win')-p)*((b['result']=='win')-q)/denom)
        if products: values.append(float(np.mean(products))); pairs+=len(products)
    ci=None
    if len(values)>=2:
        rng=np.random.default_rng(35)
        boot=np.mean(rng.choice(values,(2000,len(values)),replace=True),axis=1)
        ci=list(map(float,np.quantile(boot,[.025,.975])))
    return dict(events=len(values),pairs=pairs,residual_pair_correlation=float(np.mean(values)) if values else None,
                event_bootstrap_95=ci,second_same_game_weight_haircut=1.0,
                policy='One/game: 100% second-slot selection haircut; sparse event evidence cannot certify independent same-game unders.')


def board(date, hist):
    path=ROOT/f'data/lists/unders_{date}.json'
    if path.exists():
        payload=json.loads(path.read_text()); return payload['rows'],str(path.relative_to(ROOT))
    # Missing list: reconstruct earliest Dabble captures, explicitly not exact saved board.
    return [r for r in history(dabble_only=True) if r['date']==date and r['dabble_line']==r['line']], 'RECONSTRUCTED earliest pregame Dabble pick_log; saved Less board missing'


def pool(rows, quals, now=None, params=None, audit=None):
    out=[]; excluded=defaultdict(int)
    if now is not None:
        from engine import injury_gate
        injury = injury_gate.load(now)
        filtered = injury.filter(rows, soft=True)
        excluded['injury tagged/stale/unavailable'] += len(rows)-len(filtered)
        rows = filtered
    for r in rows:
        why=None
        if (r['league'],r['market']) not in quals: why='unqualified market (prior dates only)'
        elif r.get('selection')!='under' or r.get('venue')!='Dabble': why='not Dabble Less'
        elif not r.get('start_utc') or not (r.get('frozen_at') or r.get('shown_at')) or not (r.get('frozen_at') or r.get('shown_at')) < r['start_utc']: why='not pregame capture'
        elif now and datetime.fromisoformat(r['start_utc'])<=now: why='already started'
        elif r.get('blowout_high') or r.get('b2b') or r.get('starter') is False: why='board eligibility flag'
        elif 'placed_in_game' in (r.get('flags') or ''): why='in game'
        elif r.get('line') is None or r.get('dabble_line')!=r.get('line'): why='Dabble strike mismatch'
        # Only standard two-sided evidence; adjusted payout cannot use standard tables.
        elif not (r.get('dabble_other_side') is not None and dp.leg_tier(r.get('venue_price'),r['dabble_other_side'])['status']==dp.STANDARD): why='standard payout unverified/adjusted'
        if why: excluded[why]+=1; continue
        p=r.get('model_prob',r.get('hit_prob'))
        if p is None or not 0<p<1: excluded['invalid probability']+=1; continue
        m=r.get('market_nv') if r.get('market_nv') is not None else r.get('fair_prob')
        cr=dict(side='under',league=r['league'],p=p,m=m)
        cal=fc.apply(params,cr) if params is not None else cal_blend.cal_prob(p,m,'under',r['league'],ctx=matchup_terms.ctx_from_row(r))
        # Less board contains main-line unders, never a Kalshi soft-floor YES rung.
        # floor_cal is intentionally not applied to these distributions (W27 regression).
        if cal<.60: excluded['calibrated below .60']+=1; continue
        out.append(dict(r,player=r['player'],league=r['league'],event_id=str(r['event_id']),market=r['market'],line=r['line'],calibrated=cal,model_raw=p,model_incumbent=r.get('model_incumbent',p),calibration='cal_blend; floor_cal N/A main-line Less',result=r.get('result'),
                        probability_provenance=dict(route='dabble_less_slips',displayed_field='calibrated',ranking_field='calibrated',input_field='model_raw',input_probability=p,transformation='earlier_date_fit' if params is not None else 'cal_blend',output_probability=cal,market_probability=m,model_version=r.get('model_version'),incumbent_field='model_incumbent',incumbent_semantics='upstream pre-repair probability when supplied; otherwise uncalibrated input')))
    out, registry_rejected = registry_review(out, now)
    if audit is not None: audit.extend(registry_rejected)
    for row in registry_rejected: excluded['registry:'+row['registry_reason']] += 1
    return out,dict(excluded)


def distribution(ps):
    dist=[1.]
    for p in ps:
        nxt=[0.]*(len(dist)+1)
        for k,v in enumerate(dist): nxt[k]+=v*(1-p); nxt[k+1]+=v*p
        dist=nxt
    return dist


def slips(pool, raw=False):
    pool = [r for r in pool if .60 <= r['calibrated'] < 1]
    # Player normalization first; reject ambiguous player mapped to multiple events.
    byplayer=defaultdict(set)
    for r in pool: byplayer[(r['league'],norm_name(r['player']))].add(r['event_id'])
    ordered=sorted(pool,key=lambda r:(-r['model_raw' if raw else 'calibrated'],key(r)))
    best={}
    for r in ordered:
        if len(byplayer[(r['league'],norm_name(r['player']))])!=1: continue
        best.setdefault(r['event_id'],r)
    legs=list(best.values()); result=[]
    for mode,table in dp.tables().items():
        for n,payout in sorted(table.items()):
            if len(legs)<n:
                result.append(dict(n=n,mode=mode,status='unavailable',eligible_games=len(legs),reason='Insufficient distinct pregame games after conservative same-game haircut')); continue
            chosen=legs[:n]
            from engine.leg_floor import check_slip
            guarded = [dict(r, model_probability=r['calibrated'], entry_mode=mode)
                       for r in chosen]
            violations = check_slip(guarded, 'dabble')
            if violations:
                result.append(dict(n=n, mode=mode, status='unavailable',
                                   reason='Leg floor guard', violations=violations))
                continue
            chosen, registry_rejected = registry_review(chosen)
            if registry_rejected:
                result.append(dict(n=n, mode=mode, status='unavailable', eligible_games=0, reason='Shared registry: no certified selected-policy probabilities', registry_rejected=registry_rejected))
                continue
            dist=distribution([r['calibrated'] for r in chosen])
            tiers={0:payout} if mode=='all_in' else payout
            returns=[tiers.get(n-k,0) for k in range(n+1)]
            ev=sum(p*v for p,v in zip(dist,returns))-1
            # Bounded fractional Kelly; no bankroll/stake recommendation implied.
            def growth(f): return sum(p*math.log(max(1e-15,1+f*(v-1))) for p,v in zip(dist,returns))
            lo,hi=0.,1.-1e-9
            for _ in range(70):
                a=(2*lo+hi)/3;b=(lo+2*hi)/3
                if growth(a)<growth(b): lo=a
                else: hi=b
            f=(lo+hi)/2 if ev>0 else 0.
            result.append(dict(n=n,mode=mode,status='paper',legs=chosen,p_all=dist[-1],p_at_least={str(n-m):sum(dist[n-m:]) for m in tiers},p_exact_hits={str(k):p for k,p in enumerate(dist)},payout_by_misses=tiers,ev_per_dollar=ev,break_even_symmetric_leg=dp.break_even(n,mode),break_even_joint=(1/payout if mode=='all_in' else None),kelly_fraction=f,kelly_log_growth=growth(f),confidence='LOW; paper only. Cross-game independence; sparse OOS slates. Standard saved payouts unverified; no adjusted picks or same-game payout assumed. '+dp.payout_notice(n,mode)))
    return result


def recommend(date, now):
    hist=history(); tr=training(hist,date); rows,source=board(date,hist)
    registry_rejected=[]
    candidates,excluded=pool(rows,qualified(tr),now,audit=registry_rejected)
    return dict(registry_rejected=registry_rejected,paper_only=True,source=source,training_contracts=len(tr),qualified_markets=sorted(map(list,qualified(tr))),candidate_legs=len(candidates),excluded=excluded,correlation=correlation(tr),slips=slips(candidates))


def markdown(result):
    lines=['','## Dabble Less slips (shared registry; independence scenarios only)', '',f"Source: {result['source']}. Eligible legs: {result['candidate_legs']}. {result['correlation']['policy']}", '', '| Size | Mode | P(all) | EV/$1 | Kelly growth | Break-even/leg | Legs / status |','|---:|---|---:|---:|---:|---:|---|']
    for s in result['slips']:
        if s['status']=='unavailable': lines.append(f"| {s['n']} | {s['mode']} | — | — | — | — | {s['reason']} ({s['eligible_games']} games) |"); continue
        desc='; '.join(f"{r['player']} u{r['line']} {r['market']} ({r['calibrated']:.1%})" for r in s['legs'])
        lines.append(f"| {s['n']} | {s['mode']} | {s['p_all']:.3%} | {s['ev_per_dollar']:+.4f} | {s['kelly_log_growth']:.5f} | {s['break_even_symmetric_leg']:.2%} | {desc} |")
        lines.extend(['',f"P(≥k): {json.dumps(s['p_at_least'])}. Confidence: {s['confidence']}",''])
    return lines
