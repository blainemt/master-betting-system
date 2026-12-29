"""Rolling calibration, leakage detection and deterministic improvement queue."""
import collections, math, datetime as dt, hashlib
from pm_common import *

def wilson(k,n):
    if not n:return [None,None]
    z=1.959963984540054
    p=k/n;den=1+z*z/n
    center=(p+z*z/(2*n))/den
    half=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,center-half),min(1,center+half)]

def reference(l):
    if l['platform']=='dabble':
        return first(l.get('market_p'),l.get('ask'))
    return l.get('ask')

def metrics(rows):
    rows=[r for r in rows if r.get('result') in ('hit','miss')]
    n=len(rows);hits=sum(r['result']=='hit' for r in rows)
    out=dict(n=n,hits=hits,actual_hit_rate=hits/n if n else None,wilson95=wilson(hits,n),forecasts={})
    for name in ('model_p','cal_use','ask'):
        pairs=[]
        for r in rows:
            p=reference(r) if name=='ask' and r['platform']=='dabble' else r.get(name)
            if p is not None:pairs.append((p,int(r['result']=='hit'),r))
        if not pairs:
            out['forecasts'][name]=dict(n=0);continue
        m=len(pairs);h=sum(y for _,y,_ in pairs)
        pred=sum(p for p,_,_ in pairs)/m
        brier=sum((p-y)**2 for p,y,_ in pairs)/m
        ll=0
        for p,y,_ in pairs:
            q=min(1-1e-6,max(1e-6,p))
            ll-=y*math.log(q)+(1-y)*math.log(1-q)
        f=dict(n=m,predicted=pred,actual=h/m,calibration_error=h/m-pred,brier=brier,log_loss=ll/m,
               expected_hits=pred*m,surplus_leakage=pred*m-h,wilson95=wilson(h,m))
        if name!='ask':
            paired=[(p,y,reference(r)) for p,y,r in pairs if reference(r) is not None]
            if paired:
                f['paired_n']=len(paired)
                f['brier_minus_market']=sum((p-y)**2-(a-y)**2 for p,y,a in paired)/len(paired)
        out['forecasts'][name]=f
    return out

def dimensions(l):
    price=reference(l) if l['platform']=='kalshi' else first(l.get('p_est'),l.get('cal_use'),l.get('model_p'))
    return dict(sport=l['sport'],market=l['market'],side=l['side'],prot_status=l['prot_status'],price_bucket=bucket(price))

def flags(m):
    out=[]
    if m['n']<15:return out
    a=m['forecasts']['ask']
    if a.get('n',0)>=15:
        diff=a['actual']-a['predicted']
        if diff<=-.03 and a['wilson95'][1]<a['predicted']:
            out.append('hit_rate_significantly_below_price')
        if a['surplus_leakage']>=3:
            out.append('cumulative_surplus_leakage')
    for name in ('model_p','cal_use'):
        f=m['forecasts'][name]
        if f.get('paired_n',0)>=15 and f.get('brier_minus_market',0)>=.015:
            out.append(name+'_brier_worse_than_market')
    if not a.get('n'):
        f=m['forecasts']['cal_use'] if m['forecasts']['cal_use'].get('n') else m['forecasts']['model_p']
        if f.get('n',0)>=15 and f['surplus_leakage']>=3:
            out.append('cumulative_forecast_leakage')
    return out

def ledger(legs,anchor):
    end=dt.date.fromisoformat(anchor)
    windows={
        'latest_slate':lambda d:d==anchor,
        '7d':lambda d:(end-dt.timedelta(days=6)).isoformat()<=d<=anchor,
        '30d':lambda d:(end-dt.timedelta(days=29)).isoformat()<=d<=anchor,
        'all_time':lambda d:d<=anchor}
    result=dict(anchor_slate=anchor,unit='distinct leg (platform, market ticker or Dabble contract, side)',
        definitions=dict(calibration_error='actual hit rate - mean predicted probability',
            surplus_leakage='expected hits - actual hits; positive = fewer hits than expected',
            dabble_ask='Dabble entry market no-vig probability, or inverse offered decimal price',
            dabble_price_bucket='Dabble p_est bucket',
            leakage='n>=15; actual-price <= -0.03 and Wilson upper < price; or paired Brier worse than market by >=0.015; or surplus leakage >=3'),
        windows={})
    flagged=[]
    for w,fn in windows.items():
        result['windows'][w]={}
        for platform in ('kalshi','dabble'):
            raw=[l for l in legs if l['platform']==platform and l.get('date') and fn(l['date'])]
            rows=dedupe(raw)
            block=dict(occurrences=len(raw),overall=metrics(rows),slices={})
            groups=collections.defaultdict(list)
            for l in rows:
                ds=dimensions(l)
                for k,v in ds.items():groups[(k,str(v))].append(l)
                groups[('sport_market_side',f"{l['sport']}|{l['market']}|{l['side']}")].append(l)
            if platform=='dabble':
                for l in rows:groups[('placement',l.get('placement','unknown'))].append(l)
            for (dim,val),rs in sorted(groups.items()):
                m=metrics(rs)
                fl=flags(m)
                m['leakage_flags']=fl
                block['slices'].setdefault(dim,{})[val]=m
                if fl:
                    significant='hit_rate_significantly_below_price' in fl
                    flagged.append(dict(window=w,platform=platform,dimension=dim,value=val,flags=fl,
                        severity='high' if significant else 'medium' if any('brier' in f for f in fl) else 'watch',
                        metrics=m))
            result['windows'][w][platform]=block
    rank={'high':0,'medium':1,'watch':2}
    wr={'7d':0,'30d':1,'latest_slate':2,'all_time':3}
    def leak(f):
        fs=f['metrics']['forecasts']
        return max((fs[k].get('surplus_leakage') or 0) for k in fs)
    flagged.sort(key=lambda f:(rank[f['severity']],wr[f['window']],-leak(f),f['platform'],f['dimension'],f['value']))
    result['flagged']=flagged
    return result

def fix_for(f):
    fl=f['flags'];dim=f['dimension'];val=f['value']
    if any('brier' in x for x in fl) and 'hit_rate_significantly_below_price' not in fl:
        return ('shrink_model_toward_market','model_calibration',
                'Fit a shrinkage weight toward the market price for this slice; retain the raw forecast for comparison.')
    if 'hit_rate_significantly_below_price' in fl:
        return ('veto_or_reprice_slice','bet_placer_filter',
                'Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format.')
    if dim in ('sport','market','sport_market_side'):
        return ('add_context_features','feature_engineering',
                'Test pregame minutes/usage, opponent allowance and rest features for this slice; compare paired Brier against current prices.')
    return ('recalibrate_slice','model_calibration',
            'Refit a slice-specific calibration curve on earlier slates and evaluate on later untouched slates.')

def make_fix(slate,platform,dimension,value,fix_type,target,proposal,evidence,severity):
    ident=f'{slate}|{platform}|{dimension}|{value}|{fix_type}'
    return dict(id=hashlib.sha1(ident.encode()).hexdigest()[:16],slate=slate,status='proposed',
        research_only=True,target=target,fix_type=fix_type,severity=severity,
        affected_slice=dict(platform=platform,dimension=dimension,value=value),
        proposal=proposal,evidence=evidence,
        proposed_oos_test=dict(method='chronological holdout',training='Use only slates through '+slate,
            evaluation='Next 7 available slates after '+slate,
            minimum_sample='At least 30 distinct legs across 10 games',
            success='Improve paired Brier and log-loss versus the current forecast and market price; filter must remove a greater share of misses than hits and improve ROI after fees.',
            grouping='Deduplicate repeated legs and bootstrap by game.'))

def candidates(cal,execution,causes,anchor):
    out={}
    # Prefer recent windows; deduplicate the same slice across rolling windows.
    priority={'7d':0,'30d':1,'latest_slate':2,'all_time':3}
    for f in sorted(cal['flagged'],key=lambda x:priority[x['window']]):
        ft,target,proposal=fix_for(f)
        k=(f['platform'],f['dimension'],f['value'],ft)
        if k in out:
            out[k]['evidence'].setdefault('also_flagged_windows',[]).append(f['window'])
            continue
        fs=f['metrics']['forecasts']
        ev=dict(window=f['window'],n=f['metrics']['n'],actual_hit_rate=f['metrics']['actual_hit_rate'],
                wilson95=f['metrics']['wilson95'],flags=f['flags'],
                forecasts={name:{a:b for a,b in v.items() if a in ('n','predicted','actual','brier','log_loss','surplus_leakage','brier_minus_market')}
                           for name,v in fs.items()})
        out[k]=make_fix(anchor,f['platform'],f['dimension'],f['value'],ft,target,proposal,ev,f['severity'])
    result=list(out.values())
    for maker,s in execution['by_maker'].items():
        if s['computed']>=3 and (s['mean_haircut_pct'] or 0)>=15:
            result.append(make_fix(anchor,'kalshi','maker',maker,'requote_high_haircut','execution_rfq',
                'Paper-test requesting additional RFQ quotes or rejecting fills below 85% of the leg-ask fair multiplier for this maker/channel.',
                {k:s[k] for k in ('computed','mean_haircut_pct','median_haircut_pct','dollar_drag','stake')},'medium'))
    mapping={
      'injury':('injury_recheck','feature_engineering','Add a final pre-tip injury and participation check for the player and key teammates.'),
      'blowout_benching':('blowout_minutes','feature_engineering','Add pregame spread magnitude and conditional minutes in blowouts to player projections.'),
      'projection_error':('baseline_projection','model_calibration','Blend projections with the player recent baseline and test sport-specific error distributions.'),
      'ref_goalie_pace':('environment_features','feature_engineering','Log pregame referee assignments, confirmed goalies and pace; test their incremental predictive value.'),
      'model_market_disagreement':('disagreement_veto','bet_placer_filter','Paper-test vetoing legs where model and market differ by at least 5 points, and separately test unmodeled protected legs.'),
      'variance':('line_cushion','bet_placer_filter','Test requiring more cushion over the line; compare the resulting price and payout, not only hit rate.')}
    for cause,n in sorted(causes.items()):
        if n>=5 and cause in mapping:
            ft,target,proposal=mapping[cause]
            result.append(make_fix(anchor,'all','root_cause',cause,ft,target,proposal,
                                   dict(distinct_missed_legs=n,window='selected_scope'),'watch'))
    rank={'high':0,'medium':1,'watch':2}
    result.sort(key=lambda x:(rank[x['severity']],x['target'],x['id']))
    return result

def update_queue(items):
    p=LA+'feature_improvement_queue.jsonl'
    existing=read_jsonl(p)
    by={r['id']:r for r in existing if 'id' in r}
    added=0
    for r in items:
        if r['id'] in by:
            # Preserve worker status and any worker-added fields.
            old=by[r['id']]
            merged=dict(old);merged.update(r)
            merged['status']=old.get('status','proposed')
            by[r['id']]=merged
        else:
            by[r['id']]=r;added+=1
    write_jsonl(p,list(by.values()))
    return dict(emitted=len(items),added=added,total=len(by))
