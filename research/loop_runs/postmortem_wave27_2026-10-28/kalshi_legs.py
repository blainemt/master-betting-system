import json, re, sys
from boxlib import games, norm_name
G = games()
STAT = {'Rebounds': 'rebounds', 'Assists': 'assists', 'Threes': 'threes', 'Points': 'points', 'Goals': 'goals', 'Shots': 'shots_on_goal'}
out = []
for f, tag in (('kalshi_soft_stack_2026-10-28_legs.json', 'soft_stack_$122'), ('kalshi_soft_pg_2026-10-28_legs.json', 'soft_pg_2000x'), ('kalshi_live_soft_2026-10-28_legs.json', 'live_soft_33x')):
    for l in json.load(open('/workspace/master-betting/data/real_bets/' + f)):
        m = re.match(r'(\d+)\+ (\w+)', l['strike']); k, st = int(m.group(1)), STAT.get(m.group(2))
        nhl = 'NHL' in (l.get('kalshi_ticker') or '') or l.get('market', '') .startswith('PROP:nhl')
        rec = None
        for g in G.values():
            if norm_name(l['who']) in g['players']: rec = g['players'][norm_name(l['who'])]; gm = g; break
        if rec is None: out.append(dict(tag=tag, who=l['who'], strike=l['strike'], p=l.get('hit_prob'), ask=l.get('yes_ask'), result='nobox')); continue
        key = st
        if st == 'points' and 'toi' in rec: val = rec.get('goals', 0) + rec.get('assists_h', 0)
        elif st == 'assists' and 'toi' in rec: val = rec.get('assists_h')
        else: val = rec.get(key)
        res = 'win' if val is not None and val >= k else 'loss' if val is not None else 'nostat'
        out.append(dict(tag=tag, who=l['who'], strike=l['strike'], p=l.get('hit_prob'), ask=l.get('yes_ask'), actual=val, result=res,
                        min=rec.get('min') or rec.get('toi'), margin=gm['margin'], live=tag.startswith('live')))
json.dump(out, open('kalshi_legs_graded.json', 'w'), indent=1)
from collections import Counter
for tag in sorted({o['tag'] for o in out}):
    rs = [o for o in out if o['tag'] == tag]
    print(tag, Counter(o['result'] for o in rs), 'mean p %.3f mean ask %.3f' % (sum(o['p'] or 0 for o in rs) / len(rs), sum(o['ask'] or 0 for o in rs) / len(rs)))
    for o in rs:
        if o['result'] != 'win': print('   MISS', o)
