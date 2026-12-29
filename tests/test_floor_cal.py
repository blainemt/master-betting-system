from engine.floor_cal import probability, evaluate, metrics
from engine.combo_haircut import fit, haircut

def test_promotion_gate():
    assert probability('nba','points',10,20,{'nba:points':dict(live=False,r=3,floors=[10])}) is not None
    params={'nba:points':dict(live=True,r=3,floors=[10])}
    assert 0<probability('nba','points',10,20,params)<1
    assert probability('nba','points',5,20,params) is None
    assert not evaluate([('2026-01-01',5,4)],[2],2)['live']

def test_walk_forward_only_prior():
    rows=[(f'2026-{month:02d}-{day:02d}',5,day%8) for month in (1,2,3) for day in range(1,20)]
    result=evaluate(rows,[2],2,min_train=10,min_test=10)
    assert [f['train_n'] for f in result['oos']]==[19,38]
    assert [f['month'] for f in result['oos']]==['2026-02','2026-03']
    assert all('buckets' in f['candidate'] for f in result['oos'])

def test_metrics():
    m=metrics([.9,.95],[1,0])
    assert m['n']==2 and m['brier']>0

def test_haircut_raw_table(monkeypatch, tmp_path):
    # Fixed synthetic evidence: this test must not read/write the live combo ledger.
    import json
    from engine import combo_haircut as ch
    data = tmp_path / 'data'
    (data / 'iteration').mkdir(parents=True)
    records = [dict(id=str(i), size=42 if i == 0 else 20, prod_ask=.01,
                    yes_price=.02465 if i == 0 else .01685) for i in range(10)]
    records.append(dict(id='tick', size=20, prod_ask=.0002, yes_price=.0005))
    (data / 'real_kalshi_combos.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records))
    monkeypatch.setattr(ch, 'ROOT', str(tmp_path))
    monkeypatch.setattr(ch, 'PATH', str(data / 'iteration/haircut.json'))
    d=fit()
    assert len(d['raw'])==11
    assert all(r['ratio']>0 and r['n_legs']>0 for r in d['raw'])
    assert len({r['id'] for r in d['raw']})==11
    assert haircut(.01,42)==max(r['ratio'] for r in d['raw'] if not r['live'] and not r['tick_bound'])
    assert 2.46<haircut(.01,42)<2.47
    assert 1.68<haircut(.1,20)<1.69
    assert sum(r['tick_bound'] for r in d['raw'])==1


def test_shape_and_eligibility_independent():
    from engine.floor_cal import choose_shape, calibration, stack_eligible
    def fold(old,new,n=100):
        return dict(v1=dict(log_loss=old,n=n),candidate=dict(log_loss=new,n=n))
    assert choose_shape([fold(.5,.4),fold(.5,.6),fold(.5,.4)])=='candidate'
    assert choose_shape([fold(.5,.4),fold(.5,.4),fold(.5,.6)])=='v1'
    assert choose_shape([fold(.5,.49),fold(.5,.9),fold(.5,.49)])=='v1'
    assert not calibration([(2,.91,1)]*199)['eligible']
    c=calibration([(2,.91,1)]*200)
    assert c['eligible'] and c['wilson_lb']<1
    assert not calibration([(2,.99,0)]*200)['eligible']
    params={'nhl:shots_on_goal':dict(chosen_shape='v1',eligibility={'1':c,'2':dict(eligible=False)})}
    assert stack_eligible('nhl','shots_on_goal',1,params)
    assert not stack_eligible('nhl','shots_on_goal',2,params)
    assert not stack_eligible('nhl','points',1,params)


def test_posthoc_monotone_and_live_switch():
    from engine.floor_cal import correct
    v={'nba:rebounds':dict(r=4,floors=[2],posthoc={'2':dict(slope=1.2,intercept=.2,posthoc_live=True)})}
    raw=probability('nba','rebounds',2,6,v,raw=True)
    assert probability('nba','rebounds',2,6,v)==correct(raw,v['nba:rebounds']['posthoc']['2'])
    assert correct(.8,dict(slope=.1,intercept=1))<correct(.9,dict(slope=.1,intercept=1))
    v['nba:rebounds']['posthoc']['2']['posthoc_live']=False
    assert probability('nba','rebounds',2,6,v)==raw


def test_posthoc_uses_only_prior_oos_folds():
    from engine.floor_cal import evaluate_posthoc
    rows=[(1,.8,int(i%10!=0),month) for month in ('2026-01','2026-02','2026-03') for i in range(220)]
    a=evaluate_posthoc(rows)
    changed=[(k,p,1-y,m) if m=='2026-03' else (k,p,y,m) for k,p,y,m in rows]
    b=evaluate_posthoc(changed)
    assert [f['train_n'] for f in a['oos']]==[220,440]
    assert [f['params'] for f in a['oos']]==[f['params'] for f in b['oos']]
    assert not b['posthoc_live']


def test_nfl_reception_mean_prior_only():
    from scripts.fit_nfl_floor_diagnostic import reception_mean
    from datetime import datetime,timezone,timedelta
    now=datetime(2026,10,29,tzinfo=timezone.utc)
    row=dict(ko=now,team='CAR')
    h=[dict(ko=now-timedelta(days=d),team='CAR',targets=10,rec=7) for d in (7,14,21)]
    assert reception_mean(row,h)==7
    assert reception_mean(row,h+[dict(ko=now,team='CAR',targets=100,rec=0)])==7
    assert reception_mean(row,h[:2]) is None
