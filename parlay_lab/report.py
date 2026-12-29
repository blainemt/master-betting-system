"""Compact, reproducible Markdown rendering of the machine-readable study."""
import json
import numpy as np
from .data import ROOT


def number(v, digits=3):
    return 'NA' if v is None else f'{v:.{digits}f}'


def interval(v, ci, digits=3):
    return number(v,digits)+' ['+', '.join(number(x,digits) for x in ci)+']'


def effect(r):
    return interval(r['roi'],r['ci'],4)+(' †' if r.get('underpowered') else '')


def ladder_diagnostics(wf):
    rows=[]
    for (sport,season),g in wf[(wf.kind=='ALT')&wf.platt.notna()].groupby(['sport','season']):
        total=joint_hits=expected=0.;games=set()
        for _,x in g.sort_values(['contract','side','p']).groupby(['contract','side']):
            if len(x)<2:continue
            y=x.y.to_numpy();p=x.platt.to_numpy();total+=len(x)-1
            joint_hits+=np.sum(y[:-1]*y[1:]);expected+=np.sum(p[:-1]*p[1:]);games.update(x.game)
        rows.append(dict(sport=sport,season=int(season),type='LAD',pairs=int(total),games=len(games),lift=joint_hits/expected if expected else None,rho='mechanical nested thresholds; descriptive',probability_source='walk-forward Platt'))
    return rows


def write_report(r):
    q={t['id']:t['q'] for t in r['tests']}
    lines=['# Parlay lab R1 results','',
           f"{r['data']['contracts']:,} cached contracts; {r['data']['legs']:,} MAIN/ALT legs. Snapshot through 2026-10-20. Run: {r['runtime_seconds']/60:.1f} min (intermediate frames cached).",
           '', 'Frozen specification: PREREG.md. Full market cells, intervals, scores and test family: results.json. 2025+ was previously examined and is not blind.',
           '', 'Seed 20261021; 9,999 bootstrap replicates, except rho: 999. † = fewer than 30 game clusters (slate clusters for tickets). All tests share BH q=.10.',
           '', '## H1 bucket calibration', '',
           'High-probability buckets below; all buckets and sport×market cells are in JSON. Intervals measure hit − probability, clustered by game.', '',
           '| period | source | group | bucket | N / games | mean p | hit | hit − p [95% CI] |',
           '|---|---|---|---|---:|---:|---:|---|']
    for b in r['H1_buckets']:
        if b['scope'] in ['pooled','sport'] and b['mean_p']>=.70:
            lines.append(f"|{b['period']}|{b['universe']}|{b['key']}|{b['bucket']}|{b['n']} / {b['clusters']}|{b['mean_p']:.3f}|{b['hit']:.3f}|{effect(b)}|")
    lines+=['','ECE uses the registered .50–1 bucket universe; both MAIN sides are loaded, with the sub-.50 side outside these buckets.', '',
            '| period | source | group | ECE |','|---|---|---|---:|']
    for b in r['ECE']:
        if b['scope'] in ['pooled','sport']:lines.append(f"|{b['period']}|{b['universe']}|{b['key']}|{b['ece_component']:.4f}|")
    lines+=['','## Recalibration and adoption','',
            'Differences are recalibrated minus raw; Brier/log-loss and paired top-k intervals cluster by slate. MAIN market probability is the monthly primary source. ALT and C2 are shown separately; strict means earlier-season fits. Full sport breakdowns are in JSON.', '',
            '| variant / period / sport / method | ΔBrier [CI] | ΔLogLoss [CI] | Δtop10 [CI] | Δtop12 [CI] | Δtop16 [CI] |',
            '|---|---|---|---|---|---|']
    for s in r['H1_scores']:
        if s['sport']=='pooled' or s['variant']=='monthly':
            cols=[f"{s['variant']} / {s['period']} / {s['sport']} / {s['method']}",effect(s['brier']),effect(s['logloss'])]+[effect(s['topk'][str(k)]) for k in [10,12,16]]
            lines.append('|'+'|'.join(cols)+'|')
    lines+=['','2025+ gate: negative ΔBrier with 95% CI excluding zero, no top-k point decline greater than 1 pp at any registered k, and global q≤.10. Passing a source sensitivity gate does not make its parameters interchangeable with the MAIN market-p artifact.', '',
            '| source / sport / method | point gate | BH q | final gate |','|---|---|---:|---|']
    for s in r['H1_scores']:
        if s['period']!='2025+' or s['variant'] not in ['monthly','monthly_ALT','C2']:continue
        ident=f"H1:{s['sport']}:{s['method']}" if s['variant']=='monthly' else f"H1:{s['variant']}:{s['sport']}:{s['method']}"
        passed=s['point_gate'] and q.get(ident,1)<=.1
        lines.append(f"|{s['variant']} / {s['sport']} / {s['method']}|{s['point_gate']}|{q.get(ident,1):.4f}|{'PASS' if passed else 'FAIL'}|")
    artifact=json.loads((ROOT/'data/parlay_calib_v1.json').read_text());by_sport={}
    for key,value in artifact['markets'].items():by_sport[key.split(':')[0]]=(value['gate_passed'],value['selected_method'])
    lines+=['', 'Artifact adoption verdict (MAIN market-p, sport-specific): '+ '; '.join(f"{sport}: {'PASS' if g else 'FAIL'}, selected={method}" for sport,(g,method) in by_sport.items())+'. App integration is deferred.', '',
            '## H2 heavy-juice reliability','',
            'Largest 24 cells plus largest 6 MAIN cells, deduplicated. ALT prices are ASSUMED. A MAIN positive claim also needs the executable ROI lower CI >0. Every cell and both periods are in JSON.', '',
            '| cell / period | N / games | hit − implied [CI] | ROI executable or 4.5% [CI] | ALT 8% ROI [CI] | q / verdict |',
            '|---|---:|---|---|---|---|']
    ranked=sorted(r['H2'],key=lambda x:x['edge']['n'],reverse=True);chosen=ranked[:24]+[x for x in ranked if x['kind']=='MAIN'][:6];seen=set()
    for c in chosen:
        if c['id'] in seen:continue
        seen.add(c['id']);ret=next(iter(c['returns'].values()));positive=q[c['id']]<=.1 and (c['kind']!='MAIN' or ret['ci'][0]>0)
        name=' '.join(c[k] for k in ['sport','market','kind','side','band'])+' / '+c['period']
        lines.append(f"|{name}|{c['edge']['n']} / {c['edge']['clusters']}|{effect(c['edge'])}|{effect(ret)}|{effect(c['returns']['0.08']) if '0.08' in c['returns'] else '—'}|{q[c['id']]:.4f} / {'positive claim' if positive else 'no positive claim'}|")
    lines+=['','## H3 dependence','',
            'Pre-2025 fits are confirmatory; 2025+ fitted rhos/lifts are descriptive. Validation gain evaluates the pre-2025 rho on 2025+ against independence. App values are binary Pearson coefficients currently used as latent rho; these are different estimands.', '',
            '| sport / pair / period | pairs / games | latent rho [CI] | lift [CI] | app binary | validation Δlog-likelihood [CI] |',
            '|---|---:|---|---|---:|---|']
    for c in r['H3']:
        app=c.get('app');app=app.get('value') if isinstance(app,dict) else None
        lines.append(f"|{c['sport']} / {c['type']} / {c['period']}|{c['n']} / {c['games']}{' †' if c['underpowered'] else ''}|{interval(c['rho'],c['ci'])}|{interval(c['lift'],c['lift_ci'])}|{number(app)}|{effect(c['validation_gain']) if 'validation_gain' in c else '—'}|")
    lines+=['', 'LAD is descriptive nested-threshold dependence (latent rho mechanically near one); adjacent ladder counts and lift using walk-forward Platt probabilities are in JSON.', '',
            '## H4 tickets','',
            'P1: executable MAIN / ASSUMED ALT and SGP. P2: ASSUMED Dabble line availability; 16-leg primary is the 0-miss hedge tier. P3: ASSUMED Kalshi ask/fee. Correlated probabilities use 20,000 draws; independent tickets and their miss distributions are evaluated exactly. Ratio intervals cluster by slate.', '',
            '| period / rule / size / price | tickets | realized / predicted I / C hits | hit rate | ROI [CI] | median C / I probability | realized / predicted C [CI] |',
            '|---|---:|---|---:|---|---:|---|']
    for c in r['H4']:
        ratio=c['copula_calibration']
        lines.append(f"|{c['period']} / {c['rule']} / {c['size']} / {c['pricing']}|{c['tickets']}|{c['hits']} / {c['pred_independent']:.2f} / {c['pred_copula']:.2f}|{c['hit_rate']:.4f}|{effect(c['roi'])}|{c['median_ratio']:.3f}|{interval(ratio['ratio'],ratio['ci'])}|")
    lines+=['','Independent prediction calibration ratios and intervals are also in JSON. Numerical diagnostics: '+str(r['ticket_diagnostics'])+'.', '',
            '### 16-leg P2 hedge-table secondary results','', '| period / rule | model EV | realized ROI [CI] |','|---|---:|---|']
    for c in r['H4']:
        if 'hedge_ev' in c:lines.append(f"|{c['period']} / {c['rule']}|{c['hedge_ev']:.4f}|{effect(c['hedge_roi'])}|")
    lines+=['','## Survivors after global FDR q=.10','',f"{len(r['survivors'])} of {len(r['tests'])} statistical tests survive. Additional adoption/MAIN-ROI conditions still apply; ALT/assumed-price significance does not establish an executable edge.",'']
    lines += [f"- {ident} (q={q[ident]:.4f})" for ident in r['survivors']]
    lines+=['','## ASSUMPTIONS','']+['- '+a for a in r['assumptions']]
    (ROOT/'research/parlays/RESULTS.md').write_text('\n'.join(lines)+'\n')
