import json, collections
def load(pre_holdout=True):
    L = {}
    for l in open('research/loss_autopsy/legs_all.jsonl'):
        d = json.loads(l)
        if pre_holdout and d['slate_date'] >= '2026-12-28':
            continue
        if d['result'] not in ('hit', 'miss'):
            continue
        L.setdefault((d['slate_date'], d['ticker'], d['side']), d)
    return list(L.values())
def mp(d):
    return d.get('cal_p') if d.get('cal_p') is not None else d.get('model_p')
def game_key(t):
    # ticker like KXNBAREB-26DEC01NYKCHI-CHIMBUZELIS14-2
    p = t.split('-')
    return p[1] if len(p) > 1 else t
