"""Prere-registered deterministic synthetic fixture and exhaustive-oracle tests."""
import itertools
import json
import random
from pathlib import Path
from capacity import select

u = lambda n: ('same_trade', n)
def claim(name, *indices):
    return (name, [u(x) for x in indices])

fixtures = [
    ('empty', [], [], []),
    ('one', [claim('a', 0)], ['a'], []),
    ('disjoint', [claim('a', 0), claim('b', 1)], ['a','b'], []),
    ('same', [claim('a',0), claim('b',0)], ['a'], ['b']),
    ('partial_overlap', [claim('a',0,1),claim('b',1,2)], ['a'], ['b']),
    ('rejected_does_not_reserve', [claim('a',0),claim('b',0,1),claim('c',1)], ['a','c'], ['b']),
    ('greedy_suboptimal', [claim('a',0,1),claim('b',0),claim('c',1)], ['a'], ['b','c']),
    ('different_priority', [claim('b',0),claim('c',1),claim('a',0,1)], ['b','c'], ['a']),
    ('cross_side_alias', [claim('YES',0),claim('NO',0)], ['YES'], ['NO']),
    ('different_trades', [('a',[('t1',0)]),('b',[('t2',0)])], ['a','b'], []),
    ('large_index', [claim('a',0,1000000)], ['a'], []),
]
invalid = [None, (), [('a',[])], [('',[u(0)])], [(' ',[u(0)])],
           [('a',[u(0)]),('a',[u(1)])], [('a',[u(0),u(0)])],
           [('a',[('',0)])], [('a',[(' ',0)])], [('a',[('t',-1)])],
           [('a',[('t',True)])], [('a',[('t',1.0)])], [('a',[['t',0]])],
           [('a',None)], [('a',[u(0)]),('b',[u(-1)])], [('a',)], [('a',u(0))]]
for name, claims, accepted, rejected in fixtures:
    got=select(claims)
    assert got == {'accepted':accepted,'rejected':rejected}, (name,got)
for batch in invalid:
    try:
        select(batch)
    except ValueError:
        continue
    raise AssertionError(('invalid accepted',batch))

rng = random.Random(1332026)
suboptimal=0
for case in range(10000):
    n=rng.randrange(0,9)
    claims=[(f'c{i}', [u(x) for x in sorted(rng.sample(range(7), rng.randrange(1,4)))]) for i in range(n)]
    got=select(claims)
    chosen=set(got['accepted'])
    feasible=[]
    for mask in range(1 << n):
        parts=[set(claims[i][1]) for i in range(n) if mask & (1 << i)]
        if sum(map(len,parts)) == len(set().union(*parts)):
            feasible.append({claims[i][0] for i in range(n) if mask & (1 << i)})
    assert chosen in feasible, case
    assert all(chosen | {name} not in feasible for name in got['rejected']), case
    assert len(chosen) <= max(map(len, feasible)), case
    # Independent priority oracle: lexicographically prefer inclusion at each position.
    priority_best=max(feasible, key=lambda s:tuple(name in s for name,_ in claims))
    assert chosen == priority_best, case
    suboptimal += len(chosen) < max(map(len,feasible))
result={'fixture_checks':len(fixtures),'invalid_batch_checks':len(invalid),
        'randomized_batches':10000,'seed':1332026,'randomized_suboptimal_count':suboptimal,
        'status':'PASS', 'economic_tests':0}
Path(__file__).with_name('test_results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,sort_keys=True))
