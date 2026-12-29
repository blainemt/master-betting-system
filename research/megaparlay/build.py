"""Build four certified research drafts in the unchanged SAFE50 JSON shape.

No network, execution imports, orders, RFQs or combo creation. Example:
 python3 research/megaparlay/build.py --input .../scored.json.gz --out .../drafts \
     --date 2026-11-05 --as-of 2026-11-05T06:30:00Z

Infeasible slots receive draft_TAG.blocked.json, never an executable-looking
chosen file with weaker or empty legs. One leg per physical game is deliberate:
there is no validated pair model for admitting a second leg in this run.
"""
import argparse
from collections import Counter, defaultdict
from datetime import timedelta
import math
from pathlib import Path
import sys
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, HERE, PT, digest, read, stamp, now, wilson, write
from research.megaparlay.features import stable_low_rung

SLOTS = [('CORE_A',100.,None),('CORE_B',100.,None),('BIG_A',250.,None),('BIG_B',500.,None)]
# Certificates must evaluate the actual optimizer-selected contracts, after
# these price/probability filters. A broad tail or maximum-p rule is different.
SELECTION_POLICY = 'megaparlay-100x-one-per-game-v3'
ELIGIBILITY_POLICY = 'yes-p85-edge-gt3pp-disagreement-le15pp-v1'
# An administrative coverage floor, not a claim that 20 dates prove calibration.
MIN_EVIDENCE_DATES = 20
REQUIRED = ('ticker','event','player','team','leg','game','start_utc','sport','p','price')
REGISTRY = HERE/'certified_buckets.json'


def bind_certificate(row, registry):
    """Only a separately supplied registry can authorize a certificate.

    A scored row's embedded certified=True / rule_applies=True is not evidence.
    The CLI reads the task registry by default, including when it is empty.
    """
    r = dict(row, certified=False, certification=None)
    cid = row.get('certificate_id')
    matched = [c for c in registry.get('buckets', []) if cid and c.get('id') == cid]
    if len(matched) != 1:
        return r
    c = dict(matched[0]); rule = c.get('rule')
    c['rule_applies'] = rule == 'all' or (rule == 'stable_low_rung' and stable_low_rung(r))
    r.update(certified=True, certification=c)
    return r


def evidence_ok(r, floor, asof):
    c=r.get('certification') or {}
    if not r.get('certified') or c.get('status') != 'passed':
        return 'no_matching_certificate'
    if not r.get('model_version'):
        return 'missing_frozen_model_version'
    if any(c.get(k)!=r.get(k) for k in ('sport','market','model_version')) or c.get('mode')!='pregame':
        return 'certificate_scope_mismatch'
    if c.get('side')!='yes' or not stamp(c.get('available_after')) or stamp(c['available_after'])>asof:
        return 'certificate_timing_or_side'
    windows = []
    for window in ('validation', 'test'):
        e = c.get(window, {}); start = stamp(e.get('start_at')); end = stamp(e.get('end_at'))
        if not start or not end or start >= end or end > stamp(c['available_after']):
            return 'certificate_missing_or_future_chronology'
        windows.append((start, end))
    if windows[0][1] >= windows[1][0]:
        return 'certificate_overlapping_evaluation_windows'
    required_lower=max(floor,r['p']-.02)
    if c.get('p_min') is None or c.get('p_max') is None or not c['p_min']<=r['p']<=c['p_max']:
        return 'certificate_probability_bucket_mismatch'
    for window in ('validation','test'):
        e=c.get(window,{})
        n=e.get('games',0);w=e.get('wins',-1)
        if not isinstance(n,int) or not isinstance(w,int) or n<100 or not 0<=w<=n:
            return 'insufficient_independent_game_evidence'
        if wilson(w,n)[0]<required_lower or e.get('wilson_lower',0)<required_lower:
            return 'wilson_floor_not_met'
    if not c.get('rule_applies',False):
        return 'certificate_feature_rule_not_met'
    moneyline = str(r.get('kind','')).upper() in ('ML','MONEYLINE')
    if moneyline:
        if r.get('line') is not None or c.get('strike_type') != 'moneyline_no_numeric_strike':
            return 'certificate_moneyline_strike_scope_mismatch'
    else:
        if c.get('min_line') is None or c.get('max_line') is None or r.get('line') is None:
            return 'certificate_native_strike_scope_missing'
        if not c['min_line']<=r['line']<=c['max_line']:
            return 'certificate_native_strike_scope_mismatch'
    if (c.get('evidence_basis') != 'out_of_time_selected_legs'
            or c.get('selection_policy') != SELECTION_POLICY
            or c.get('eligibility_policy') != ELIGIBILITY_POLICY
            or c.get('venue') != 'Kalshi'
            or c.get('combo_collection') != 'KXMVECROSSCATEGORY-R'):
        return 'certificate_selected_policy_scope_missing_or_mismatched'
    for window in ('validation', 'test'):
        e = c[window]
        if e.get('trial_unit') != 'unique_physical_game' or e.get('dates', 0) < MIN_EVIDENCE_DATES:
            return 'insufficient_selected_date_evidence'
        lower = e.get('date_cluster_lower')
        if not isinstance(lower, (int, float)) or not math.isfinite(lower) or not 0 <= lower <= 1:
            return 'missing_selected_date_cluster_check'
        if lower < required_lower:
            return 'selected_date_cluster_floor_not_met'
    return None


def admissible(r, asof, day=None, floor=.85, max_age_minutes=15):
    from research.calibration_registry.adapters import review
    admitted, rejected = review([r], 'megaparlay', asof)
    if not admitted: return 'shared_registry:' + rejected[0]['registry_reason']
    r = admitted[0]
    if any(k not in r or r[k] is None for k in REQUIRED):return 'missing_legacy_schema_fields'
    if not all(isinstance(r.get(k),(int,float)) and math.isfinite(r[k]) for k in ('p','price')):return 'invalid_numbers'
    if r.get('selection','yes')!='yes':return 'legacy_execution_supports_yes_only'
    if not floor<=r['p']<1:return 'below_calibrated_probability_floor'
    if not 0<r['price']<1 or r['price']>r['p']:return 'no_value_or_no_ask'
    # Explicit conservative allowance, not a claim about an executable maker
    # fee. A current fee/quote check would still be required before any use.
    if r['p']-r['price']<=.01+.02:return 'edge_below_fee_and_uncertainty_margin'
    if r['p']-r['price']>.15:return 'model_market_disagreement'
    if r.get('ask_size',0)<1 or r.get('status')!='active':return 'inactive_or_no_depth'
    if not r.get('combo_eligible'):return 'not_in_combo_collection'
    if not r.get('game_id'):return 'missing_physical_game_id'
    start=stamp(r['start_utc']);capture=stamp(r.get('captured_at'));forecast=stamp(r.get('model_generated'))
    if not start or start<asof+timedelta(minutes=20):return 'already_started_or_near_start'
    if day and start.astimezone(PT).date().isoformat()!=day:return 'wrong_slate_date'
    if not capture or not 0<=(asof-capture).total_seconds()<=max_age_minutes*60:return 'stale_or_future_quote'
    if not forecast or forecast>asof or forecast>=start:return 'missing_or_future_locked_forecast'
    if r.get('probability_available_after'):
        available = stamp(r['probability_available_after'])
        if not available or available>asof:return 'future_or_invalid_calibration_artifact'
    if not r.get('probability_source') or 'market' == r.get('probability_source'):return 'missing_model_probability_provenance'
    f=r.get('risk_features') or {}
    if r.get('kind')=='PROP':
        if str(f.get('injury_status') or '').lower() not in ('active','probable','not listed'):
            return 'unresolved_injury_status'
        if f.get('team_changed') or f.get('newcomer_without_prior'):return 'unverified_role_or_new_player'
    return evidence_ok(r,floor,asof)


def payout_bound(rows,max_legs=101):
    best={}
    for r in rows:
        best[r['game_id']]=max(best.get(r['game_id'],0),-math.log(r['price']))
    value=sum(sorted(best.values(),reverse=True)[:max_legs])
    return dict(games=len(best),eligible_contracts=len(rows),max_legs=min(len(best),max_legs),
                log_posted_upper=value,posted_upper=math.exp(value) if value<700 else None,
                executable70_upper=.70*math.exp(value) if value<700 else None)


def solve(rows,target,upper=None,previous=None,used=None,max_legs=101,retention=.70):
    """Binary optimization: one leg/game, target payout, minimum probability cost.

    The solver's optimum is for an independent-marginal scenario, not a claim
    that a fitted joint ticket probability or executable quote exists.
    """
    if not rows:return None,'empty_certified_pool'
    previous=set(previous or []);used=used or Counter()
    # Identical optimization columns (common protected/ordinary duplicates)
    # need only one representative. Preserve prior-core membership and reuse
    # count, because those change a column's constraints or objective.
    columns={}
    for r in rows:
        signature=(r['game_id'],r['price'],r['p'],r['ticker'] in previous,used[r['ticker']])
        columns.setdefault(signature,r)
    rows=list(columns.values());n=len(rows)
    groups=defaultdict(list)
    for i,r in enumerate(rows):groups[r['game_id']].append(i)
    arrays=[];lo=[];hi=[]
    arrays.append(np.ones(n));lo.append(2);hi.append(max_legs)
    logprice=np.array([-math.log(r['price']) for r in rows]);arrays.append(logprice)
    lo.append(math.log(target/retention));hi.append(math.log(upper/retention) if upper else np.inf)
    for indices in groups.values():
        a=np.zeros(n);a[indices]=1;arrays.append(a);lo.append(0);hi.append(1)
    # Each pair intentionally overlaps but cannot be an identical membership.
    if previous:
        a=np.array([r['ticker'] in previous for r in rows],dtype=float)
        arrays.append(a);lo.append(max(1,math.ceil(.25*len(previous))));hi.append(max(1,math.floor(.75*len(previous))))
        arrays.append(1-a);lo.append(1);hi.append(np.inf)
        previous_games={r['game_id'] for r in rows if r['ticker'] in previous}
        # Satellites must differ in physical games, not just alternate rungs of
        # the same player's outcome under a different market ticker.
        arrays.append(np.array([r['game_id'] in previous_games for r in rows],dtype=float))
        lo.append(1);hi.append(max(1,math.floor(.75*len(previous_games))))
    costs=np.array([-math.log(r['p'])+.002*used[r['ticker']]+i*1e-10 for i,r in enumerate(rows)])
    res=milp(costs,integrality=np.ones(n),bounds=Bounds(np.zeros(n),np.ones(n)),
        constraints=LinearConstraint(np.stack(arrays),lo,hi),options={'time_limit':45.,'mip_rel_gap':.001})
    if res.x is None:return None,'solver_infeasible_or_time_limit: '+str(res.message)
    chosen=[r.copy() for r,x in zip(rows,res.x) if x>.5]
    if len(chosen)>max_legs or len(chosen)<2 or len({r['game_id'] for r in chosen})!=len(chosen):
        raise AssertionError('Solver violated game/leg constraint')
    prod=math.prod(r['price'] for r in chosen)
    if retention/prod<target-1e-6 or upper and retention/prod>upper+1e-6:
        raise AssertionError('Solver violated executable-scenario payout constraint')
    chosen.sort(key=lambda r:(r['start_utc'],r['game'],r['ticker']))
    return chosen,dict(optimal=bool(res.success),message=str(res.message),gap=float(res.mip_gap),
                       objective='negative sum log marginal p plus .002 reuse cost')


def ticket_metrics(legs):
    a=math.prod(r['price'] for r in legs);p=math.prod(r['p'] for r in legs)
    selected = []
    lower = []
    for r in legs:
        c = r.get('certification') or {}
        e = c.get('test', {})
        if (c.get('evidence_basis') != 'out_of_time_selected_legs'
                or c.get('selection_policy') != SELECTION_POLICY
                or c.get('eligibility_policy') != ELIGIBILITY_POLICY
                or c.get('venue') != 'Kalshi' or c.get('combo_collection') != 'KXMVECROSSCATEGORY-R'
                or not isinstance(e.get('games'), int) or e['games'] <= 0
                or not isinstance(e.get('wins'), int) or not 0 <= e['wins'] <= e['games']
                or not isinstance(e.get('date_cluster_lower'), (int, float))
                or not 0 <= e['date_cluster_lower'] <= 1):
            break
        selected.append(e['wins']/e['games'])
        lower.append(min(wilson(e['wins'],e['games'])[0],e['date_cluster_lower']))
    empirical = math.prod(selected) if len(selected) == len(legs) and legs else None
    return dict(legs=len(legs),games=len({r['game_id'] for r in legs}),posted_multiple=1/a,
        executable_multiplier_estimate={str(int(r*100)):r/a for r in (.70,.80,.90)},
        honest_hit_probability=None,
        honest_hit_probability_status='No out-of-sample joint-ticket calibration; do not present a product as an honest chance',
        selected_leg_hit_probability_independence_scenario=empirical,
        selected_leg_lower_product_sensitivity=math.prod(lower) if empirical is not None else None,
        selected_leg_evidence_games_by_leg=[r['certification']['test']['games'] for r in legs]
            if empirical is not None else None,
        selected_leg_evidence_note='Evidence games can overlap across legs; do not add counts. Lower products are sensitivity scenarios, not simultaneous ticket confidence bounds.',
        model_hit_probability_independence_scenario=p,
        dependence_free_hit_probability_bounds=[max(0.,1-sum(1-r['p'] for r in legs)),min(r['p'] for r in legs)],
        expected_gross_roi_scenario={str(int(r*100)):p*r/a-1 for r in (.70,.80,.90)},
        quote_status='No RFQ requested; maker retention assumptions, before actual fees',
        model_status='Certified marginals do not establish independent games or a certified joint ticket probability')


def document(legs):
    if not legs or any(any(k not in r or r[k] is None for k in REQUIRED) for r in legs):
        raise ValueError('Nonempty complete SAFE50 leg schema required')
    return dict(prod_ask=math.prod(r['price'] for r in legs),legs=legs)


def build(rows,out,asof,day=None,floor=.85,max_legs=101,registry_path=None):
    out=Path(out)
    if floor != .85:raise ValueError('The certified selection policy fixes --min-p at .85; a changed floor needs separate evidence')
    if not isinstance(max_legs,int) or not 2<=max_legs<=101:raise ValueError('Kalshi task limit is 101')
    registry_path = Path(registry_path or REGISTRY)
    registry = read(registry_path)
    if registry.get('schema') != 1 or not isinstance(registry.get('buckets'), list):
        raise ValueError('Invalid certificate registry')
    rejected=Counter();pool=[]
    for row in rows:
        r = bind_certificate(row, registry)
        why=admissible(r,asof,day,floor)
        if why:rejected[why]+=1
        else:pool.append(r)
    # Never count protected/unprotected rungs or repeated captures as independent.
    unique={}
    for r in pool:
        unique.setdefault(r['ticker'],r)
    pool=list(unique.values())
    manifest=dict(created_at=now(),decision_asof=asof.isoformat(),date=day,p_floor=floor,
           max_legs=max_legs,max_per_game=1,input_rows=len(rows),eligible=len(pool),
           rejections=dict(rejected),capacity=payout_bound(pool,max_legs),tickets=[],
           real_placement=False,real_stake=0,code_hash=digest(HERE/'build.py'))
    manifest['certificate_registry'] = dict(path=str(registry_path), sha256=digest(registry_path),
        buckets=len(registry['buckets']))
    manifest['minimum_edge_allowance'] = dict(fee=.01, uncertainty=.02, strictly_greater=True)
    manifest['policy'] = dict(selection_policy=SELECTION_POLICY,eligibility_policy=ELIGIBILITY_POLICY,
        minimum_multiplier=100,stake_cap_dollars=2,daily_cap_dollars=20,
        proposed_stake_dollars=0,approval_to_place=False,
        note='Research drafts only; actual maker quotes, fees, selected calibration, CLV and joint-game evidence are still required.')
    prior={};used=Counter();proposals={}
    for tag,target,upper in SLOTS:
        pair=tag.split('_')[0];prev=prior.get(pair,[]) if tag.endswith('_B') else []
        legs,why=solve(pool,target,upper,prev,used,max_legs)
        if legs is None:
            record=dict(tag=tag,status='blocked',minimum_executable_scenario_multiple=target,
                        reason=why,capacity=manifest['capacity'])
        else:
            for r in legs:r['ask_now']=r['price']
            path=out/f'chosen_{tag}.json'
            proposals[tag]=legs
            record=dict(tag=tag,status='draft',file=str(path),**ticket_metrics(legs),solver=why,
                        overlap_with_pair=sum(r['ticker'] in prev for r in legs))
            prior[pair]=[r['ticker'] for r in legs];used.update(prior[pair])
        manifest['tickets'].append(record)
    for pair in ('CORE','BIG'):
        complete=all(pair+'_'+suffix in proposals for suffix in ('A','B'))
        for record in manifest['tickets']:
            tag=record['tag']
            if not tag.startswith(pair+'_'):continue
            if complete:
                write(out/f'chosen_{tag}.json',document(proposals[tag]))
            else:
                if record['status']=='draft':
                    record.update(status='blocked',reason='overlapping_pair_infeasible')
                    record.pop('file',None)
                write(out/f'draft_{tag}.blocked.json',record)
    manifest['physical_game_overlap'] = [dict(first=a,second=b,
        shared_games=sorted({r['game_id'] for r in proposals[a]} & {r['game_id'] for r in proposals[b]}),
        shared_contracts=sorted({r['ticker'] for r in proposals[a]} & {r['ticker'] for r in proposals[b]}))
        for i,a in enumerate(sorted(proposals)) for b in sorted(proposals)[i+1:]
        if any(t['tag']==a and t['status']=='draft' for t in manifest['tickets'])
        and any(t['tag']==b and t['status']=='draft' for t in manifest['tickets'])]
    write(out/'build_manifest.json',manifest)
    print({k:manifest[k] for k in ('date','eligible','capacity','tickets')},flush=True)
    return manifest


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--input',required=True);ap.add_argument('--out',required=True)
    ap.add_argument('--as-of',required=True);ap.add_argument('--date');ap.add_argument('--min-p',type=float,default=.85)
    ap.add_argument('--max-legs',type=int,default=101);ap.add_argument('--registry');a=ap.parse_args();asof=stamp(a.as_of)
    if asof is None:raise ValueError('timezone-aware --as-of required')
    d=read(a.input);rows=d['legs'] if isinstance(d,dict) else d
    build(rows,a.out,asof,a.date,a.min_p,a.max_legs,a.registry)
