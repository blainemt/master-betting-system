#!/usr/bin/env python3
"""Exp 337 / IDEA-410: model-optimism ratio guard. PAPER ONLY.
Reads local data and saved Kalshi public settlements. Does not write shared caches or live data.
Usage: python3 research/strategy_lab/exp337_idea410_analysis.py
"""
import os, sys, json, math, hashlib, datetime, collections, subprocess
from pathlib import Path
sys.dont_write_bytecode = True
import numpy as np
from math import erfc, sqrt

H = Path(__file__).resolve().parent
ROOT = H.parent.parent
sys.path.insert(0, str(ROOT / 'research' / 'bugs'))
import settle_status as S

SPEC_PATH = H / 'exp337_idea410_spec.json'
SPEC = json.loads(SPEC_PATH.read_text())
SHA = hashlib.sha256(SPEC_PATH.read_bytes()).hexdigest()
assert SHA == (H / 'exp337_idea410_SHA256.txt').read_text().split()[0], 'spec hash mismatch'
PT = datetime.timezone(datetime.timedelta(hours=-8))
C = collections.Counter
B = SPEC['statistics']['bootstrap']
SEED = SPEC['statistics']['seed']

def jl(p):
    with open(p, 'rb') as f:
        for l in f:
            if not l.strip():
                continue
            try:
                r = json.loads(l)
            except Exception:
                continue
            if isinstance(r, dict) and r.get('row_type') != 'leg_grades':
                yield r

def num(x):
    try:
        if x is None or isinstance(x, bool):
            return None
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None

def first(*xs):
    for x in xs:
        v = num(x)
        if v is not None:
            return v
    return None

def dt(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))

def now():
    return subprocess.check_output(['date', '+%-I:%M %p']).decode().strip() + ' PT'

def game(t):
    p = t.split('-')
    return p[1] if len(p) > 1 else t

def bucket(r):
    return 'le1.5' if r <= 1.5 else ('1.5to3' if r <= 3 else 'gt3')

def price(g, forward=False):
    side = str(g.get('side', '')).lower()
    a = num(g.get('side_ask'))
    if a is not None:
        return a
    if side == 'yes' or forward:
        a = num(g.get('ask'))
        if a is not None:
            return a
    if side == 'no':
        b = first(g.get('yes_bid'), None if forward else g.get('bid'))
        if b is not None:
            return 1 - b
    return None

SERIES = {
 'KXNBA3PT': ('nba','player_threes'), 'KXNBAAST': ('nba','player_assists'),
 'KXNBAPTS': ('nba','player_points'), 'KXNBAREB': ('nba','player_rebounds'),
 'KXNCAAMBGAME': ('ncaab','moneyline'), 'KXNCAAMBSPREAD': ('ncaab','spread'),
 'KXNCAAMBTOTAL': ('ncaab','total'), 'KXNHLPTS': ('nhl','player_points')
}
def combo_family(g):
    s = g.get('series') or g['ticker'].split('-')[0]
    if s.endswith('PROT'):
        s = s[:-4]
    side = str(g.get('side','')).lower()
    if s in SERIES:
        return '|'.join((*SERIES[s], side))
    return '|'.join((str(g.get('sport') or g.get('league') or s).lower(), str(g.get('market_type') or g.get('market') or s), side))

# ---------- settlements ----------
settle_path = H / 'exp337_idea410_settlements.json'
saved = json.loads(settle_path.read_text())
public = saved['markets']
cached, cached_voids = S.load_known()

def classify(m):
    s = S.classify_market(m)
    return s

status = {}
conflicts = []
def settle(t):
    if t in status:
        return status[t]
    if t in public:
        s = classify(public[t])
        if t in cached and s in S.SETTLED and s != 'settled_' + cached[t]:
            conflicts.append(t)
    elif 'frozen_cache' in saved:
        s = saved['frozen_cache'].get(t, 'unsettled/unfinalized')
    elif t in cached:
        s = 'settled_' + cached[t]
    else:
        s = 'unsettled/unfinalized'
    if s not in ('settled_yes','settled_no','void_scalar'):
        s = 'unsettled/unfinalized'
    status[t] = s
    return s

def outcome(t, side):
    s = settle(t)
    if s in S.SETTLED:
        return float(s == 'settled_' + side)
    return None

def enrich(x):
    x['status'] = settle(x['ticker'])
    x['y'] = outcome(x['ticker'], x['side'])
    x['score'] = math.log(x['model_p'] / x['price'])
    x['fee'] = .07 * x['price'] * (1-x['price'])
    if x['y'] is not None:
        x['hit_minus_ask'] = x['y'] - x['price']
        x['hit_minus_model'] = x['y'] - x['model_p']
        x['fee_pnl'] = x['y'] - x['price'] - x['fee']
    return x

# ---------- forward ----------
def load_forward():
    last = {}
    cnt = C()
    times = {}
    def ptime(s):
        if s not in times:
            times[s] = dt(s)
        return times[s]
    with open(ROOT/'research/forward_tracker/log.jsonl','rb') as f:
        for l in f:
            try:
                r = json.loads(l)
            except Exception:
                cnt['bad_json'] += 1
                continue
            if r.get('row_type') == 'leg_grades':
                cnt['excluded_leg_grades'] += 1
                continue
            try:
                tip = ptime(r['tip']).astimezone(PT)
                logged = ptime(r['logged_at'])
            except Exception:
                cnt['bad_time'] += 1
                continue
            d = tip.date().isoformat()
            if not ('2026-12-03' <= d <= '2026-12-25'):
                continue
            if logged >= tip:
                cnt['post_tip'] += 1
                continue
            if r.get('src') != 'live':
                cnt['nonlive'] += 1
                continue
            side = str(r.get('side','')).lower()
            k = (r.get('ticker'), side)
            if k not in last or logged >= ptime(last[k]['logged_at']):
                r['side'] = side
                r['date'] = d
                last[k] = r
    out = []
    for (t, side), r in last.items():
        p = price(r, forward=True)
        m = num(r.get('model_p'))
        if side not in ('yes','no') or p is None or m is None or not (0 < p < 1 and 0 < m <= 1):
            cnt['invalid_last'] += 1
            continue
        x = dict(ticker=t, side=side, price=p, model_p=m, cal_p=num(r.get('cal_p')),
                 cal_source=r.get('cal_source') or r.get('cal_method'), date=r['date'],
                 game=game(t), family=f"{r.get('sport')}|{r.get('market')}|{side}")
        out.append(enrich(x))
    cnt['last_snapshots'] = len(last)
    return out, dict(cnt)

# ---------- bootstrap ----------
results = {}

def settled(xs):
    return [x for x in xs if x.get('y') is not None]

def boot(name, a, metric, b=None, cluster_override=None):
    assert name in SPEC['cells'], name
    a = settled(a)
    if b is not None:
        b = settled(b)
    out = dict(n=len(a), n_days=len(set(x['date'] for x in a)), n_games=len(set(x.get('game',x.get('ticket')) for x in a)))
    if b is not None:
        out['n_b'] = len(b)
    if not a or (b is not None and not b):
        out.update(estimate=None, p=1.0, date_ci=None, game_ci=None, note='empty')
        results[name] = out
        return out

    def vals(xs):
        if metric == 'roi':
            return np.array([x['fee_pnl'] for x in xs],float), np.array([x['price']+x['fee'] for x in xs],float)
        return np.array([x[metric] for x in xs],float), np.ones(len(xs))

    av, ad = vals(a)
    est = float(av.sum()/ad.sum())
    if b is not None:
        bv, bd = vals(b)
        est -= float(bv.sum()/bd.sum())
    out['estimate'] = est
    for label, xs in [('a',a)] + ([('b',b)] if b is not None else []):
        desc = dict(n=len(xs), hits=float(sum(x['y'] for x in xs)), hit_rate=float(np.mean([x['y'] for x in xs])))
        for k in ['price','model_p','shrunk','fee_pnl']:
            if all(x.get(k) is not None for x in xs):
                desc['mean_'+k] = float(np.mean([x[k] for x in xs]))
        if all('price' in x and 'fee' in x for x in xs):
            desc['roi'] = float(sum(x['fee_pnl'] for x in xs)/sum(x['price']+x['fee'] for x in xs))
        out['summary_'+label] = desc

    ps = []
    for ci, cl in enumerate(['date','game']):
        keys = sorted(set(x[cl] for x in a) | (set(x[cl] for x in b) if b is not None else set()))
        idx = {k:i for i,k in enumerate(keys)}
        G = len(keys)
        out[cl+'_clusters'] = G
        if G < 2:
            out[cl+'_ci'] = None
            out[cl+'_p'] = 1.0
            ps.append(1.0)
            continue
        agg = np.zeros((G,4))
        np.add.at(agg[:,0], [idx[x[cl]] for x in a], av)
        np.add.at(agg[:,1], [idx[x[cl]] for x in a], ad)
        if b is not None:
            np.add.at(agg[:,2], [idx[x[cl]] for x in b], bv)
            np.add.at(agg[:,3], [idx[x[cl]] for x in b], bd)
        seed = int.from_bytes(hashlib.sha256(f'{SEED}|{name}|{cl}'.encode()).digest()[:8],'little')
        rng = np.random.default_rng(seed)
        draws = []
        chunk = max(1, min(B, 1000000//G))
        for start in range(0,B,chunk):
            n = min(chunk,B-start)
            w = rng.multinomial(G, np.full(G,1/G), size=n)
            z = w @ agg
            ok = z[:,1] > 0
            if b is not None:
                ok &= z[:,3] > 0
            v = z[ok,0]/z[ok,1]
            if b is not None:
                v = v-z[ok,2]/z[ok,3]
            draws.append(v)
        draws = np.concatenate(draws)
        if len(draws) < 20:
            out[cl+'_ci'] = None
            out[cl+'_p'] = 1.0
            ps.append(1.0)
            continue
        out[cl+'_ci'] = [float(v) for v in np.quantile(draws,[.025,.975])]
        se = float(np.std(draws,ddof=1))
        p = 1.0 if se <= 1e-15 else float(erfc(abs(est/se)/sqrt(2)))
        out[cl+'_se'] = se
        out[cl+'_p'] = p
        ps.append(p)
    out['p'] = max(ps)
    miss_games = len(set(x['game'] for x in a if x['y'] < .5))
    hit_games = len(set(x['game'] for x in a if x['y'] >= .5))
    out['low_information'] = bool(out['n_games'] < 5 or miss_games < 5 or hit_games < 5 or out['n_days'] < 5)
    results[name] = out
    return out

def pb(ps, observed):
    dist = np.array([1.0])
    for p in ps:
        nd = np.zeros(len(dist)+1)
        nd[:-1] += dist*(1-p)
        nd[1:] += dist*p
        dist = nd
    k = int(round(observed))
    return float(min(1.0, 2*min(dist[:k+1].sum(),dist[k:].sum())))

# ---------- tickets ----------
def load_tickets():
    rows = list(jl(ROOT/'data/real_kalshi_combos.jsonl'))
    excluded = 0
    with open(ROOT/'data/real_kalshi_combos.jsonl') as f:
        for l in f:
            try:
                if json.loads(l).get('row_type') == 'leg_grades':
                    excluded += 1
            except Exception:
                pass
    confirmed = set(r.get('ticker') for r in rows if r.get('event') in ('accept_fill','fill_reconciliation'))
    cashouts = {r.get('ticker'):r for r in rows if r.get('event')=='close' and r.get('result')=='sold'}
    recon = {r.get('ticker'):r for r in rows if r.get('event')=='fill_reconciliation'}
    main, dec25 = [], []
    seen_m, seen_d = set(), set()
    for r in rows:
        if not r.get('legs'):
            continue
        t = r.get('ticker')
        filled = r.get('event') == 'combo_fill' or (r.get('event') == 'combo_placed' and t in confirmed)
        if not filled:
            continue
        if (num(r.get('fair_mult_model')) or 0)>0 and (num(r.get('posted_mult')) or 0)>0 and t not in seen_m:
            main.append(r); seen_m.add(t)
        if r.get('slate_date')=='2026-12-25' and t not in seen_d:
            dec25.append(r); seen_d.add(t)
    return main, dec25, cashouts, recon, excluded

def build_cohort(rows, cashouts, recon):
    tickets, legs = [], []
    rows = sorted(rows,key=lambda r:r.get('ts_pt') or r.get('logged_at_pt') or '')
    for r in rows:
        tid = r.get('ticket_id') or r.get('tag')
        alllegs, eligible = [], []
        for i,g in enumerate(r['legs']):
            side = str(g.get('side','')).lower()
            t = g['ticker']
            p = price(g)
            m = num(g.get('model_p'))
            modeled = (m is not None and 0 < m <= 1 and g.get('has_model') is not False
                       and g.get('model_source') not in ('live_market_price','market_fallback'))
            base = dict(ticket=tid, ticker=t, side=side, price=p, model_p=m, modeled=modeled,
                        date=r['slate_date'], game=game(t), idx=i, family=combo_family(g),
                        cal_p=first(g.get('cal_p'),g.get('p_cal')),
                        p_cal=num(g.get('p_cal')),
                        cal_source=g.get('cal_source') or g.get('cal_p_source') or g.get('cal_status'),
                        status=settle(t), y=outcome(t,side))
            alllegs.append(base)
            if modeled and side in ('yes','no') and p is not None and 0<p<1:
                eligible.append(enrich(base))
        ranked = sorted(eligible,key=lambda x:(-x['score'],x['idx']))
        for j,x in enumerate(ranked):
            x['top3'] = j < 3

        fair = num(r.get('fair_mult_model'))
        reconstructed = fair is None
        if reconstructed:
            prod = math.prod(first(g.get('p_cal'),g.get('cal_p'),g.get('model_p'),x['price']) for g,x in zip(r['legs'],alllegs))
            fair = 1/prod
        posted = float(r['posted_mult'])
        ratio = posted/fair
        for x in eligible:
            x['ratio'] = ratio
            x['bucket'] = bucket(ratio)

        prod_model = math.prod(x['model_p'] if x['modeled'] else x['price'] for x in alllegs)
        cal = num(r.get('cal_joint'))
        prob = cal if cal is not None else prod_model

        cs = settle(r['ticker'])
        ys = [x['y'] for x in alllegs]
        derived = None
        if any(y == 0 for y in ys):
            derived = 0.0
        elif all(y == 1 for y in ys):
            derived = 1.0
        if cs in S.SETTLED:
            y = float(cs=='settled_yes')
            source = 'public_combo_market'
        elif cs == 'void_scalar':
            y = None
            source = 'void_scalar'
        else:
            y = derived
            source = 'derived_from_public_legs' if y is not None else 'unsettled/unfinalized'

        fills = r.get('fills') or []
        cost = None
        total_cost = None
        contracts = None
        if r['ticker'] in recon and recon[r['ticker']].get('api_contracts'):
            rr = recon[r['ticker']]
            contracts = float(rr['api_contracts'])
            total_cost = float(rr['api_all_in'])
        elif fills:
            contracts = sum(float(f['count_fp']) for f in fills)
            total_cost = sum(float(f['count_fp'])*float(f['yes_price_dollars'])+float(f.get('fee_cost') or 0) for f in fills)
        if contracts and total_cost is not None:
            cost = total_cost/contracts

        co = cashouts.get(r['ticker'])
        tk = dict(ticket=tid,ticker=r['ticker'],date=r['slate_date'],ts=r.get('ts_pt'),
                  ratio=ratio,bucket=bucket(ratio),reconstructed_ratio=reconstructed,
                  posted_mult=posted,fair_mult_model=fair,prob=prob,
                  prob_source='cal_joint' if cal is not None else 'product_model_p',
                  prod_model=prod_model,posted_prob=1/posted,y=y,settlement_source=source,
                  derived_from_legs=derived,cost=cost,total_cost=total_cost,contracts=contracts,
                  fill_multiple=1/cost if cost else None,
                  fee_pnl=(y-cost) if y is not None and cost is not None else None,
                  n_legs=len(alllegs),n_modeled=len(eligible),
                  sum_log_model_ask=float(sum(x['score'] for x in eligible)),
                  top3=[dict(ticker=x['ticker'],side=x['side'],model_p=x['model_p'],price=x['price'],
                             log_model_ask=x['score'],y=x['y'],status=x['status']) for x in ranked[:3]],
                  cashout=None if co is None else dict(closed_pt=co.get('closed_pt'),revenue=co.get('revenue'),pnl=co.get('pnl')),
                  _legs=alllegs)
        tickets.append(tk)
        legs.extend(eligible)

    # Ticket game clusters: connected components of tickets sharing at least one game.
    parent = list(range(len(tickets)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    owner = {}
    for i,t in enumerate(tickets):
        for x in t['_legs']:
            g = x['game']
            if g in owner:
                parent[find(i)] = find(owner[g])
            else:
                owner[g] = i
    for i,t in enumerate(tickets):
        t['game'] = f'component_{find(i)}'
        if t['y'] is not None:
            t['hit_minus_model'] = t['y']-t['prob']
            t['hit_minus_posted'] = t['y']-t['posted_prob']
    return tickets, legs

def cohort_counts(tickets, legs):
    unique = {}
    for x in legs:
        unique.setdefault((x['ticker'],x['side']),x)
    all_unique = {}
    for t in tickets:
        for x in t['_legs']:
            all_unique.setdefault((x['ticker'],x['side']),x)
    sides = collections.defaultdict(set)
    for t in tickets:
        for x in t['_legs']:
            sides[x['ticker']].add(x['side'])
    return dict(
        tickets=len(tickets),ticket_dates=dict(C(t['date'] for t in tickets)),
        ticket_outcomes=dict(C('unsettled/unfinalized' if t['y'] is None else ('win' if t['y']==1 else 'loss') for t in tickets)),
        ticket_game_components=len(set(t['game'] for t in tickets)),
        cashouts=sum(t['cashout'] is not None for t in tickets),
        all_leg_occurrences=sum(t['n_legs'] for t in tickets),
        all_unique_legs=len(all_unique),
        all_unique_status=dict(C(x['status'] for x in all_unique.values())),
        modeled_leg_occurrences=len(legs),
        modeled_status=dict(C(x['status'] for x in legs)),
        modeled_unique=len(unique),
        modeled_unique_status=dict(C(x['status'] for x in unique.values())),
        modeled_by_side=dict(C(x['side'] for x in legs)),
        settled_by_side=dict(C(x['side'] for x in settled(legs))),
        games=len(set(x['game'] for x in legs)),
        settled_games=len(set(x['game'] for x in settled(legs))),
        settled_dates=sorted(set(x['date'] for x in settled(legs))),
        opposite_side_tickers=sum(len(v)>1 for v in sides.values()),
        top3_nonpositive=sum(x['top3'] and x['score']<=0 for x in legs),
        ratio_buckets=dict(C(t['bucket'] for t in tickets)),
        calibration_sources=dict(C(str(x['cal_source']) for x in legs)),
        cal_equals_model=sum(x['cal_p'] is not None and abs(x['cal_p']-x['model_p'])<1e-12 for x in legs),
        ticket_leg_conflicts=[t['ticket'] for t in tickets if t['y'] is not None and t['derived_from_legs'] is not None and t['y']!=t['derived_from_legs']],
        posted_equals_inverse_ask_product=sum(abs(t['posted_mult']*math.prod(x['price'] for x in t['_legs'])-1)<.002 for t in tickets)
    )

def analyze_cohort(name,tickets,legs):
    unique = {}
    for x in legs:
        unique.setdefault((x['ticker'],x['side']),x)
    for side in ['yes','no']:
        top=[x for x in legs if x['side']==side and x['top3']]
        other=[x for x in legs if x['side']==side and not x['top3']]
        for group,xs in [('top3',top),('other',other)]:
            for m in ['hit_minus_ask','hit_minus_model','fee_pnl']:
                boot(f'{name}.{side}.{group}.{m}',xs,m)
        boot(f'{name}.{side}.top3_minus_other.hit_minus_ask',top,'hit_minus_ask',other)
        ut=[x for x in unique.values() if x['side']==side and x['top3']]
        for m in ['hit_minus_ask','hit_minus_model','fee_pnl']:
            boot(f'{name}.{side}.unique_top3.{m}',ut,m)
        for b in ['le1.5','1.5to3','gt3']:
            for m in ['hit_minus_ask','hit_minus_model']:
                boot(f'{name}.{b}.top3_{side}.{m}',[x for x in top if x['bucket']==b],m)

    summary={}
    for b in ['le1.5','1.5to3','gt3']:
        ts=[t for t in tickets if t['bucket']==b]
        rs=settled(ts)
        wins=sum(t['y'] for t in rs)
        summary[b]=dict(tickets=len(ts),resolved=len(rs),unresolved=len(ts)-len(rs),wins=wins,
            sum_prob=sum(t['prob'] for t in rs),sum_prod_model=sum(t['prod_model'] for t in rs),
            sum_posted=sum(t['posted_prob'] for t in rs),sum_actual_fill_cost=sum(t['cost'] for t in rs if t['cost'] is not None),
            all_tickets_sum_prob=sum(t['prob'] for t in ts),
            total_cost=sum(t['total_cost'] for t in rs),
            total_hold_pnl=sum((t['y']-t['cost'])*t['contracts'] for t in rs),
            prob_sources=dict(C(t['prob_source'] for t in ts)),
            cal_joint_equals_posted=sum(t['prob_source']=='cal_joint' and abs(t['prob']-t['posted_prob'])<1e-5 for t in ts))
        for label,key in [('model','prob'),('posted','posted_prob')]:
            cell=f'{name}.ticket.{b}.pb_{label}'
            # Reuse bootstrap machinery under the same predeclared name.
            metric='hit_minus_model' if label=='model' else 'hit_minus_posted'
            o=boot(cell,rs,metric)
            o['bootstrap_p']=o['p']
            o['p']=pb([t[key] for t in rs],wins) if rs else 1.0
            o['observed_wins']=wins
            o['expected_wins']=sum(t[key] for t in rs)
        boot(f'{name}.ticket.{b}.fee_pnl',[t for t in rs if t['fee_pnl'] is not None],'fee_pnl')
    allr=[t for t in settled(tickets) if t['fee_pnl'] is not None]
    boot(f'{name}.cap2.fee_pnl_diff',[t for t in allr if t['ratio']<=2],'fee_pnl',allr)
    return summary

def overlap(a,b):
    a=np.asarray(a,bool); b=np.asarray(b,bool)
    n=len(a)
    if n==0:
        return dict(n=0)
    both=int((a&b).sum()); union=int((a|b).sum())
    den=math.sqrt(float(a.sum())*float((~a).sum())*float(b.sum())*float((~b).sum()))
    phi=float((both*int((~a&~b).sum())-int((a&~b).sum())*int((~a&b).sum()))/den) if den else None
    return dict(n=n,current=int(a.sum()),prior=int(b.sum()),both=both,
                jaccard=both/union if union else None,phi=phi,
                share_current_in_prior=both/int(a.sum()) if a.sum() else None)

def corr(a,b):
    if len(a)<3 or np.std(a)==0 or np.std(b)==0:
        return None
    return float(np.corrcoef(a,b)[0,1])

def corrections():
    names=list(SPEC['cells'])
    m=len(names)
    ps={n:float(results.get(n,{}).get('p',1.0)) for n in names}
    order=sorted(names,key=lambda n:ps[n])
    q=1.0
    for rank in range(m,0,-1):
        n=order[rank-1]
        q=min(q,ps[n]*m/rank)
        if n in results: results[n]['bh_q']=q
    h=0.0
    for i,n in enumerate(order):
        h=max(h,min(1.0,(m-i)*ps[n]))
        if n in results: results[n]['holm_p']=h

def main():
    fw,fc=load_forward()
    train=[x for x in fw if x['date']<='2026-12-14']
    oos=[x for x in fw if x['date']>='2026-12-15']
    thresholds={}
    for side in ['yes','no']:
        tr=[x['score'] for x in train if x['side']==side]
        thresholds[side]={str(q):float(np.quantile(tr,q/100)) for q in [80,90,95]}
    for x in fw:
        x['top']=x['score']>=thresholds[x['side']]['90']

    # V-410b fit on training data only.
    weights={}
    global_w={}
    fit_info={}
    for side in ['yes','no']:
        tr=[x for x in settled(train) if x['side']==side]
        d=np.array([x['model_p']-x['price'] for x in tr])
        e=np.array([x['y']-x['price'] for x in tr])
        gw=float(np.clip((d@e)/(d@d),0,1)) if d@d>0 else 0.0
        global_w[side]=gw
        lam=100*float(np.mean(d*d))
        for fam in sorted(set(x['family'] for x in tr)):
            mask=np.array([x['family']==fam for x in tr])
            dd,ee=d[mask],e[mask]
            w=float(np.clip((dd@ee+lam*gw)/(dd@dd+lam),0,1))
            weights[fam]=w
            fit_info[fam]=dict(n=int(mask.sum()),weight=w,raw_weight=float((dd@ee)/(dd@dd)) if dd@dd else None)

    def shrink(x):
        w=weights.get(x['family'],global_w[x['side']])
        return x['price']+w*(x['model_p']-x['price'])

    for x in fw:
        x['shrunk']=shrink(x)
        if x['y'] is not None:
            x['shrunk_minus_raw_brier']=(x['y']-x['shrunk'])**2-(x['y']-x['model_p'])**2
            x['shrunk_minus_ask_brier']=(x['y']-x['shrunk'])**2-(x['y']-x['price'])**2

    mr,dr,cashouts,recon,excluded=load_tickets()
    cohorts={'main':build_cohort(mr,cashouts,recon),'v410a':build_cohort(dr,cashouts,recon)}
    counts={}
    ticket_summary={}
    for name,(ts,ls) in cohorts.items():
        counts[name]=cohort_counts(ts,ls)
        ticket_summary[name]=analyze_cohort(name,ts,ls)
        for t in ts:
            ps=[]
            raw=[]
            for x in t['_legs']:
                if x['modeled'] and x['price'] is not None and 0<x['price']<1:
                    x['shrunk']=shrink(x)
                    ps.append(x['shrunk']); raw.append(x['model_p'])
                else:
                    ps.append(x['price']); raw.append(x['price'])
            t['shrunk_ratio']=t['posted_mult']*math.prod(ps)
            t['raw_ratio']=t['posted_mult']*math.prod(raw)
        for x in ls:
            if x['y'] is not None:
                x['hit_minus_shrunk']=x['y']-x['shrunk']

    for split,data in [('train',train),('oos',oos)]:
        for side in ['yes','no']:
            xs=[x for x in data if x['side']==side]
            top=[x for x in xs if x['top']]
            rest=[x for x in xs if not x['top']]
            for group,g in [('top',top),('rest',rest)]:
                for m in ['hit_minus_ask','hit_minus_model','fee_pnl']:
                    boot(f'fw.{split}.{side}.{group}.{m}',g,m)
            boot(f'fw.{split}.{side}.top_minus_rest.hit_minus_ask',top,'hit_minus_ask',rest)
            boot(f'fw.{split}.{side}.guard.fee_pnl_diff',rest,'fee_pnl',xs)

    for side in ['yes','no']:
        xs=[x for x in oos if x['side']==side]
        for m in ['shrunk_minus_raw_brier','shrunk_minus_ask_brier']:
            boot(f'v410b.oos.{side}.{m}',xs,m)
        boot(f'v410b.main.{side}.top3.hit_minus_shrunk',
             [x for x in cohorts['main'][1] if x['side']==side and x['top3']],'hit_minus_shrunk')

    shrink_summary={}
    for name,(ts,ls) in cohorts.items():
        d={}
        for key in ['ratio','raw_ratio','shrunk_ratio']:
            vals=[t[key] for t in ts]
            d[key]=dict(median=float(np.median(vals)),maximum=float(max(vals)),minimum=float(min(vals)),
                        median_log=float(np.median(np.log(vals))),buckets=dict(C(bucket(v) for v in vals)))
        rawlog=d['raw_ratio']['median_log']
        reduction=1-d['shrunk_ratio']['median_log']/rawlog if rawlog else None
        d['median_log_reduction_vs_raw']=reduction
        d['collapsed']=bool(d['shrunk_ratio']['median']<=1.5 or (reduction is not None and reduction>=.5))
        d['unseen_family_occurrences']=sum(x['family'] not in weights for x in ls)
        shrink_summary[name]=d

    positive=[]
    for n,o in results.items():
        e=o.get('estimate')
        if e is None or e<=0: continue
        if (n.endswith('.top3.fee_pnl') and n.startswith('main.')) or (n.startswith('fw.oos.') and (n.endswith('.top.fee_pnl') or n.endswith('.guard.fee_pnl_diff'))) or (n=='main.cap2.fee_pnl_diff'):
            positive.append(n)
    curve=dict(triggered=bool(positive),triggers=positive)
    if positive:
        cs=[]
        for side in ['yes','no']:
            for q in [80,90,95]:
                for band in ['all','70_97']:
                    xs=[x for x in oos if x['side']==side and x['score']>=thresholds[side][str(q)]
                        and (band=='all' or .70<=x['price']<=.97)]
                    n=f'curve.{side}.q{q}.{band}.roi'
                    cs.append(boot(n,xs,'roi'))
        comp=[o for o in cs if o['estimate'] is not None]
        pos=sum(o['estimate']>0 for o in comp)
        sig=sum(o.get('date_ci') is not None and o['date_ci'][0]>0 for o in comp)
        curve.update(computable=len(comp),positive=pos,date_ci_positive=sig,
                     passed=bool(comp and pos/len(comp)>=.75 and sig/len(comp)>=.25))

    corrections()

    # Overlap with prior tests; descriptive only.
    def loadmap(path):
        d={}
        for r in jl(path):
            t=r.get('ticker') or r.get('market_ticker')
            if t:
                d[(t,str(r.get('side','')).lower())]=r
        return d
    p279=loadmap(H/'exp279_forward/frozen.jsonl')
    p293=loadmap(H/'exp293_forward/frozen.jsonl')
    p305=loadmap(H/'exp305_data/forward_unique_legs.jsonl')
    p233=loadmap(H/'exp233_forward/frozen.jsonl')
    overlaps={}
    for cohort,data,flag in [
        ('main',cohorts['main'][1],lambda x:x['top3']),
        ('fw.oos',oos,lambda x:x['top'])]:
        uniq={}
        for x in data:
            uniq.setdefault((x['ticker'],x['side']),x)
        for side in ['yes','no']:
            xs=[x for x in uniq.values() if x['side']==side]
            key=f'{cohort}.{side}'
            a=[flag(x) for x in xs]
            o={}
            o['IDEA-305_Exp233']=overlap(a,[x['model_p']-x['price']>=.03 for x in xs])
            o['IDEA-305_Exp233']['continuous_corr']=corr([x['score'] for x in xs],[x['model_p']-x['price'] for x in xs])
            for label,mp,thr in [
                ('IDEA-333_Exp279',p279,.03),
                ('V-333a_Exp286_via_Exp293',p293,.06)]:
                joined=[(x,mp[(x['ticker'],x['side'])]) for x in xs if (x['ticker'],x['side']) in mp and num(mp[(x['ticker'],x['side'])].get('gap')) is not None]
                z=overlap([flag(x) for x,_ in joined],[r['gap']>=thr for _,r in joined])
                z['continuous_corr']=corr([x['score'] for x,_ in joined],[r['gap'] for _,r in joined])
                z['prior_file_side_rows']=sum(k[1]==side for k in mp)
                o[label]=z
            cal=[x for x in xs if x['cal_p'] is not None]
            o['IDEA-369_Exp305_reconstructed']=overlap([flag(x) for x in cal],[x['cal_p']>=x['price'] for x in cal])
            joined=[(x,p305[(x['ticker'],x['side'])]) for x in xs if (x['ticker'],x['side']) in p305]
            o['IDEA-369_Exp305_saved']=overlap([flag(x) for x,_ in joined],[r.get('arm')=='A' for _,r in joined])
            joined233=[(x,p233[(x['ticker'],x['side'])]) for x in xs if (x['ticker'],x['side']) in p233]
            o['IDEA-305_Exp233_saved']=overlap([flag(x) for x,_ in joined233],[bool(r.get('vA')) for _,r in joined233])
            overlaps[key]=o

    for split,data in [('train',train),('oos',oos)]:
        d={}
        for side in ['yes','no']:
            xs=[x for x in data if x['side']==side]
            ss=settled(xs)
            d[side]=dict(n=len(xs),settled=len(ss),status=dict(C(x['status'] for x in xs)),
                dates=sorted(set(x['date'] for x in ss)),games=len(set(x['game'] for x in ss)),
                top=sum(x['top'] for x in xs),top_settled=sum(x['top'] for x in ss),
                brier_raw=float(np.mean([(x['y']-x['model_p'])**2 for x in ss])),
                brier_ask=float(np.mean([(x['y']-x['price'])**2 for x in ss])),
                brier_shrunk=float(np.mean([(x['y']-x['shrunk'])**2 for x in ss])))
        sides=collections.defaultdict(set)
        for x in data:sides[x['ticker']].add(x['side'])
        d['total']=dict(n=len(data),settled=len(settled(data)),status=dict(C(x['status'] for x in data)),
                        dates=sorted(set(x['date'] for x in settled(data))),
                        games=len(set(x['game'] for x in settled(data))),
                        opposite_side_tickers=sum(len(v)>1 for v in sides.values()),
                        calibration_sources=dict(C(str(x['cal_source']) for x in data)),
                        cal_equals_model=sum(x['cal_p']==x['model_p'] for x in data))
        counts['fw_'+split]=d
    counts['forward_loading']=fc
    counts['excluded_combo_leg_grades_rows']=excluded
    counts['settlement_conflicts']=conflicts

    winners=[]
    for n,o in results.items():
        if not (n.startswith('fw.oos.') or n.startswith('curve.')): continue
        if not (n.endswith('.fee_pnl') or n.endswith('.roi') or n.endswith('.guard.fee_pnl_diff')): continue
        if o.get('estimate') is None: continue
        if (o['estimate']>0 and o.get('date_ci') and o.get('game_ci') and o['date_ci'][0]>0 and o['game_ci'][0]>0
            and o.get('bh_q',1)<.05 and o.get('holm_p',1)<.05 and o['n_days']>=14 and curve.get('passed')):
            winners.append(n)

    # Freeze cached settlements used by this run for reproducibility.
    if 'frozen_cache' not in saved:
        saved['frozen_cache']={t:s for t,s in sorted(status.items()) if t not in public}
        settle_path.write_text(json.dumps(saved,separators=(',',':'))+'\n')

    out=dict(experiment=337,spec_sha256=SHA,generated_at=now(),
        N_cells=len(SPEC['cells']),executed_cells=len(results),
        counts=counts,thresholds=thresholds,ticket_summary=ticket_summary,
        shrinkage=dict(global_weights=global_w,families=fit_info,tickets=shrink_summary),
        spec_curve=curve,overlaps=overlaps,winners=winners,cells=results,
        tickets={name:[{k:v for k,v in t.items() if k!='_legs'} for t in ts] for name,(ts,ls) in cohorts.items()},
        significant_bh=[n for n,o in results.items() if o.get('bh_q',1)<.05],
        significant_holm=[n for n,o in results.items() if o.get('holm_p',1)<.05])
    p=H/'exp337_idea410_results.json'
    p.write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print(json.dumps(dict(N_cells=out['N_cells'],executed=len(results),winners=winners,curve=curve,generated_at=out['generated_at'])))

if __name__=='__main__':
    main()
