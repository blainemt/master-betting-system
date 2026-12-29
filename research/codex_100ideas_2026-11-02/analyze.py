"""Independent summaries, confidence buckets and the complete experiment ledger."""
from lab import *
from collections import Counter,defaultdict


def run():
    save('trust_spec.json',dict(probability_floor=.8,minimum_rows=200,minimum_games=30,minimum_dates=5,
        hit_lower_95_min=.8,calibration_error_95_within=[-.05,.05],
        scope='Final chronological block, fixed pregame real lines. This certifies a bucket only, never all players/rungs in a stat.',
        note='Thresholds are a conservative reporting standard; they were not used to select a winning model.'))
    rows=read_rows('contracts.jsonl.gz')
    rows.sort(key=lambda r:(r['issued'],r['id']))
    zr=np.load(OUT/'experiment_predictions.npz')
    zi=np.load(OUT/'incumbent_experiment_predictions.npz')
    raw_gate=json.loads((OUT/'promotion.json').read_text())
    inc_gate=json.loads((OUT/'incumbent_promotion.json').read_text())
    pp={'raw':zr['baseline'],'captured_incumbent':zi['baseline'],
        'raw_C21':zr[raw_gate['candidate']],'incumbent_C06':zi[inc_gate['candidate']]}
    y=zr['y'];final=zr['stage']=='final'
    assert np.array_equal(zr['ids'],zi['ids'])
    finals=[r for i,r in enumerate(rows) if final[i]]
    summary={}
    calibration=[]
    for label,p in pp.items():
        summary[label]=dict(overall=metrics(p[final],y[final]),sports={})
        for sport in ['nba','nhl','nfl','cfb']:
            ix=np.array([i for i,r in enumerate(rows) if final[i] and r['sport']==sport],int)
            summary[label]['sports'][sport]=metrics(p[ix],y[ix])
        groups=defaultdict(list)
        for i,r in enumerate(rows):
            if not final[i]:
                continue
            bucket=min(9,int(p[i]*10))
            for dim,value in [('all','all'),('sport',r['sport']),('market',r['sport']+':'+r['market']),
                ('side',r['side']),('venue_evidence',r['venue']+':'+str(r['venue_verified']))]:
                groups[(dim,value,bucket)].append(i)
        for (dim,value,bucket),ix in sorted(groups.items()):
            calibration.append(dict(model=label,dimension=dim,value=value,bucket=f'{bucket*10}-{(bucket+1)*10}',
                games=len({(rows[i]['sport'],rows[i]['event']) for i in ix}),
                dates=len({rows[i]['day'] for i in ix}),**metrics(p[ix],y[ix])))
    save('final_metrics.json',summary)
    table_csv('final_calibration.csv',calibration)
    trusted=[]
    pool=defaultdict(list)
    for i,r in enumerate(rows):
        if final[i]:
            pool[(r['sport'],r['market'],r['side'])].append(i)
    for (sport,market,side),full_ix in sorted(pool.items()):
        ix=np.array([i for i in full_ix if pp['captured_incumbent'][i]>=.8],int)
        p=pp['captured_incumbent'][ix];truth=y[ix]
        games=[rows[i]['sport']+':'+rows[i]['event'] for i in ix]
        dates=[rows[i]['day'] for i in ix]
        ci=wilson(int(truth.sum()),len(ix))
        err=interval(p-truth,games)
        reasons=[]
        if len(ix)<200:reasons.append('n<200')
        if len(set(games))<30:reasons.append('games<30')
        if len(set(dates))<5:reasons.append('dates<5')
        if not ci or ci[0]<.8:reasons.append('hit lower 95%<80%')
        if not err or err[0]<-.05 or err[1]>.05:reasons.append('calibration interval not within +/-5pp')
        trusted.append(dict(kind='prop',sport=sport,market=market,side=side,n=len(ix),
            games=len(set(games)),dates=len(set(dates)),mean_p=float(p.mean()) if len(ix) else None,
            hit=float(truth.mean()) if len(ix) else None,hit_wilson_95=ci,
            calibration_error_game_95=err,certified=not reasons,reasons=reasons))
    game_rows=read_rows('game_predictions.jsonl.gz')
    for sport in ['nba','nhl','nfl','cfb']:
        for market in ['moneyline','spread','total','team_total']:
            rr=[r for r in game_rows if r['experiment']=='G01' and r['sport']==sport and r['market']==market and max(r['p'],1-r['p'])>=.8]
            p=np.array([max(r['p'],1-r['p']) for r in rr])
            truth=np.array([r['y'] if r['p']>=.5 else 1-r['y'] for r in rr])
            trusted.append(dict(kind='game',sport=sport,market=market,side='model_favored',n=len(rr),
                games=len({r['event_key'] for r in rr}),dates=len({r['game_date'] for r in rr}),
                mean_p=float(p.mean()) if len(rr) else None,hit=float(truth.mean()) if len(rr) else None,
                hit_wilson_95=wilson(int(truth.sum()),len(rr)),certified=False,
                reasons=['Game model itself not promoted; insufficient certified independent history.']))
    save('eighty_percent_audit.json',dict(certified=sum(r['certified'] for r in trusted),cells=trusted,
        plain_language='No tested prop/game-line bucket is established as an 80%+ anchor under the stated confidence and coverage gate.'))
    table_csv('eighty_percent_cells.csv',trusted)
    ledger=[]
    raw_results=json.loads((OUT/'experiment_results.json').read_text())
    inc_results=json.loads((OUT/'incumbent_experiment_results.json').read_text())
    for baseline,tests in [('raw',raw_results),('captured_incumbent',inc_results)]:
        for r in tests:
            f=r['stages']['final']
            n=f['after'].get('n',0)
            decision=r['decision']
            if r['type']=='forecast':
                decision='DROP'
                delta_b=f['brier_delta'];delta_l=f['logloss_delta']
            else:
                delta_b=f.get('paired_brier_delta');delta_l=f.get('paired_logloss_delta')
            ledger.append(dict(id=r['id'],baseline=baseline,kind=r['type'],idea=r['idea'],n=n,
                brier_delta=delta_b,logloss_delta=delta_l,ece=f['after'].get('ece'),
                retained_hit=f['after'].get('hit'),coverage=f.get('coverage'),
                decision=decision,reason=r['decision_reason']))
    game_results=json.loads((OUT/'game_results.json').read_text())
    for r in game_results:
        ledger.append(dict(id=r['id'],baseline='recent_official_score_mean',kind='game',
            idea=r['idea'],n=r.get('after',{}).get('n',0),brier_delta=r.get('brier_delta'),
            logloss_delta=r.get('logloss_delta'),ece=r.get('after',{}).get('ece'),
            decision='DROP_INSUFFICIENT_PROOF' if r['status']!='BLOCKED' else 'BLOCKED',
            reason='Game-cluster CIs/coverage do not establish superiority; no production model change.'))
    combo=json.loads((OUT/'combo_results.json').read_text())['allocation']
    for r in combo:
        if r['id']=='K00' or r['stage']!='final':
            continue
        ledger.append(dict(id=r['id'],baseline='fixed_nine_leg_raw',kind='combo',idea=r['idea'],
            n=r['qualified'],combo_hit_delta=r['paired_hit_delta'],retained_hit=r['hit_rate'],
            decision=r['decision'],reason=r['reason']))
    priors=json.loads((OUT/'prior_results.json').read_text())
    for r in priors['results']:
        if r['stage']!='final' or r['market']!='all':
            continue
        ledger.append(dict(id=r['id'],baseline='same_captured_calibration',kind='prior',
            idea='Frozen hierarchy/exposure challenger at strict real lines',n=r['after']['n'],
            brier_delta=r['brier_delta'],logloss_delta=r['logloss_delta'],ece=r['after']['ece'],
            decision='DROP_INSUFFICIENT_PROOF',reason=r['reason']))
    save('test_ledger.json',ledger)
    table_csv('test_ledger.csv',ledger)
    raw_prediction_unique=len({np.round(zr[r[0]],12).tobytes() for r in json.loads((OUT/'experiment_spec.json').read_text())['calibrators']})
    counts=dict(forecast_forms=40,selection_rules=40,
        tested_sport_game_variants=sum(r['status']!='BLOCKED' for r in game_results),
        blocked_CFB_game_variants=sum(r['status']=='BLOCKED' for r in game_results),
        combo_policies=16,combo_policies_with_final_tickets=sum(r['qualified']>0 for r in combo if r['stage']=='final' and r['id']!='K00'),
        fixed_prior_families=len({r['id'] for r in ledger if r['kind']=='prior'}),
        raw_distinct_prediction_vectors=raw_prediction_unique,
        baseline_specific_ledger_rows=len(ledger),conditional_bankroll_simulations=36,
        row_level_scores_are_not_independent_experiments=True)
    save('test_counts.json',counts)
    # Optional scientific artifact; all conclusions and bucket data are also
    # available as standalone tables without a plotting dependency.
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        save('plot_status.json',dict(generated=False,reason='Optional matplotlib dependency is unavailable; all plotted data are in final_calibration.csv and final_metrics.json.'))
        print(json.dumps(counts,indent=2),flush=True)
        return
    fig,axes=plt.subplots(1,2,figsize=(12,4.8))
    colors={'raw':'#b55f47','captured_incumbent':'#1c6077','raw_C21':'#78984b'}
    for model in ['raw','captured_incumbent','raw_C21']:
        rr=[r for r in calibration if r['model']==model and r['dimension']=='all']
        axes[0].plot([r['predicted'] for r in rr],[r['hit'] for r in rr],'o-',label=model.replace('_',' '),color=colors[model])
    axes[0].plot([0,1],[0,1],color='#aaaaaa',linestyle='--')
    axes[0].set(xlabel='Mean forecast probability',ylabel='Observed hit rate',title='Final-block calibration (3 dates)',xlim=(0,1),ylim=(0,1))
    axes[0].legend(fontsize=8)
    stats=sorted({r['market'] for r in finals})
    deltas=[]
    for stat in stats:
        ix=np.array([i for i,r in enumerate(rows) if final[i] and r['market']==stat],int)
        deltas.append(metrics(pp['raw_C21'][ix],y[ix])['logloss']-metrics(pp['captured_incumbent'][ix],y[ix])['logloss'])
    axes[1].barh([s.removeprefix('player_') for s in stats],deltas,color=['#b55f47' if d>0 else '#1c6077' for d in deltas])
    axes[1].axvline(0,color='#777777',linewidth=.8)
    axes[1].set(xlabel='Challenger minus captured incumbent log loss',title='A pooled gain can hide weak stat cells')
    fig.tight_layout()
    fig.savefig(OUT/'calibration_and_stat_deltas.png',dpi=180)
    fig.savefig(OUT/'calibration_and_stat_deltas.pdf')
    plt.close(fig)
    print(json.dumps(counts,indent=2),flush=True)


if __name__=='__main__':
    run()
