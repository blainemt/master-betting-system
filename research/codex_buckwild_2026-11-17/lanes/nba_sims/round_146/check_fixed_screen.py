#!/usr/bin/env python3
"""Exercise original nested economics functions with invented rows only.

No network, summaries, receipts, forecasts, target games, or outcomes are opened.
This is an arithmetic regression check, not a market study.
"""
import ast
import hashlib
import json
from decimal import Decimal as D
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

def original(round_no, binary):
    path = BASE / f'round_{round_no}' / 'grade.py'
    source = path.read_bytes()
    tree = ast.parse(source)
    nodes = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'economics']
    assert len(nodes) == 1
    env = {'binary': binary}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[nodes[0]], type_ignores=[])), str(path), 'exec'), env)
    def evaluate(stress):
        return env['economics']('plus', stress) if round_no == 137 else env['economics'](stress)
    return evaluate, hashlib.sha256(source).hexdigest()

def row(yes_ask, no_ask, sides, y):
    return ({'yes_ask':float(yes_ask), 'no_ask':float(no_ask),
             'screen_plus':sides, 'screen':sides, 'adjusted_screen':sides}, y)

def expected(costs, payouts):
    if not costs:
        return {'n':0, 'roi':None, 'ci95':None}
    total = sum(costs, D(0))
    return {'n':len(costs), 'hits':sum(payouts),
            'roi':float((D(sum(payouts))-total)/total), 'ci95':None}

def cost(price):
    p = D(price)
    return p + D('0.07')*p*(1-p)

# Each answer is calculated from declared costs and payouts, not from the extracted code.
cases = {
    'yes_win': ([row('.40','.64',['yes'],1)],
                [expected([cost('.40')],[1]), expected([cost('.41')],[1])]),
    'no_win_as_yes_loses': ([row('.40','.64',['no'],0)],
                [expected([cost('.64')],[1]), expected([cost('.65')],[1])]),
    'fixed_screen_mixed': ([row('.40','.64',['yes'],1), row('.55','.48',['no'],1)],
                [expected([cost('.40'),cost('.48')],[1,0]), expected([cost('.41'),cost('.49')],[1,0])]),
    'ambiguous_double_and_empty': ([row('.40','.64',['yes','no'],1), row('.40','.64',[],0)],
                [expected([],[]), expected([],[])]),
    'one_dollar_stress_boundary': ([row('.99','.02',['yes'],1)],
                [expected([cost('.99')],[1]), expected([],[])]),
}
results = []
for number in (137,138,140):
    for name, (rows, wanted) in cases.items():
        fn, digest = original(number, rows)
        for stress, want in zip((0.0,0.01), wanted):
            actual = fn(stress)
            assert actual.keys() == want.keys(), (number,name,stress,actual,want)
            for key in want:
                if key == 'roi' and want[key] is not None:
                    assert abs(actual[key]-want[key]) < 1e-12, (number,name,stress,actual,want)
                else:
                    assert actual[key] == want[key], (number,name,stress,actual,want)
            results.append({'round':number, 'case':name, 'stress':stress, 'pass':True,
                            'actual':actual, 'source_sha256':digest})
print(json.dumps({'fixture_cases':len(cases),'graders':3,'comparisons':len(results),
                  'all_pass':all(x['pass'] for x in results),'results':results},indent=2,allow_nan=False))
