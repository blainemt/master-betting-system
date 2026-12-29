#!/usr/bin/env python3
"""Independently reconcile frozen inputs, score arithmetic and saved evidence."""
import csv, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
root=Path(__file__).resolve().parents[3]; out=Path(__file__).resolve().parent
freeze=root/'research/model_continuous/freeze_2026-12-02/freeze.csv'
assert hashlib.sha256(freeze.read_bytes()).hexdigest()=='5c09f3b86d5469a071484c9ac8755d55dc57fd17bd91132fe48589e93141e1ce'
evidence_path=freeze.parent/'evidence.json'
assert hashlib.sha256(evidence_path.read_bytes()).hexdigest()=='e4cf26464cf69a93131faad67035c9c92ae186981c1dbd5c648cdd01110eaaf8'
source=json.loads(evidence_path.read_text())['evidence']
rows={r['game_id']:r for r in csv.DictReader(freeze.open(newline=''))}
with gzip.open(root/'research/codex_buckwild_2026-11-17/round_1287/delta.json.gz','rt') as f: d=json.load(f)
t=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
assert len({s['game_id'] for s in d['scores']})==len(d['scores'])
verified=[]; independent_rejections=[]
for s in d['scores']:
    r=rows[s['game_id']]; e=d['receipts'][s['game_id']]; c=e['summary']['header']['competitions'][0]; m=e['market']
    assert str(e['summary']['header']['id'])==r['game_id'] and r['status']=='INCLUDED'
    assert c['status']['type']['name']=='STATUS_FINAL' and c['status']['type']['state']=='post'
    assert t(c['date'])==t(r['tip_pt'])
    home=next(x for x in c['competitors'] if x['homeAway']=='home'); away=next(x for x in c['competitors'] if x['homeAway']=='away')
    assert int(home['score'])==s['home_score'] and int(away['score'])==s['away_score'] and s['y']==int(int(home['score'])>int(away['score']))
    assert float(r['model_p'])==s['model_p'] and .05<s['model_p']<.95 and float(r['ask'])==s['ask']
    ev=source[r['game_id']]; forecast=ev['forecast']; quote=ev['ask']; mapping=ev['mapping']
    if not (str(forecast['game_id'])==r['game_id'] and forecast['home']==r['home'] and forecast['away']==r['away']):
        independent_rejections.append({'game_id':r['game_id'],'reason':'forecast_freeze_team_name_mismatch',
            'freeze_home':r['home'],'forecast_home':forecast['home'],
            'freeze_away':r['away'],'forecast_away':forecast['away']})
        continue
    assert forecast['price_free'] and forecast['p_home_win']==s['model_p'] and forecast['observed_at']==r['model_observed_at']
    assert quote['ticker']==r['ticker']==mapping['ticker'] and quote['status']=='active' and float(quote['yes_ask_dollars'])==s['ask'] and quote['observed_at']==r['ask_observed_at']
    assert ev['matching_tickers']==[r['ticker']] and mapping['side']=='yes' and mapping['model_p']==s['model_p']
    start=t(s['start_evidence']); assert t('2026-12-02T05:10:53+00:00')<start and t(r['model_observed_at'])<start and t(r['ask_observed_at'])<start
    assert sum(p.get('text')=='Start game' and p.get('period',{}).get('number')==1 and p.get('clock',{}).get('displayValue')=='20:00' and p.get('wallclock')==s['start_evidence'] for p in e['summary']['plays'])==1
    assert m['ticker']==r['ticker'] and m['status'] in ('settled','finalized') and m['result'] in ('yes','no') and (m['result']=='yes')==bool(s['y']) and t(m['settlement_ts'])>start
    verified.append(s)
    print(json.dumps({'game_id':r['game_id'],'freeze_home':r['home'],'freeze_away':r['away'],'espn_home':home['team']['displayName'],'espn_away':away['team']['displayName'],'ticker':r['ticker'],'subtitle':m.get('yes_sub_title'),'rule':m.get('rules_primary'),'secondary_rule':m.get('rules_secondary')}))
if d['scores']:
    scores=d['scores']; n=len(scores); avg=lambda xs:sum(xs)/n
    ll=lambda p,y:-(y*math.log(p)+(1-y)*math.log(1-p))
    b=avg([(s['model_p']-s['y'])**2-(s['ask']-s['y'])**2 for s in scores]); l=avg([ll(s['model_p'],s['y'])-ll(s['ask'],s['y']) for s in scores])
    assert d['metrics']['n']==n and d['metrics']['hits']==sum(s['y'] for s in scores)
    assert math.isclose(d['metrics']['model_minus_ask_brier'],b,abs_tol=1e-12) and math.isclose(d['metrics']['model_minus_ask_log_loss'],l,abs_tol=1e-12)
print('Saved score arithmetic and receipt timing reconciled; inspect displayed identity and full rule independently.')
(out/'verified_delta.json').write_text(json.dumps({'scores':verified,'independent_rejections':independent_rejections},indent=2)+'\n')
