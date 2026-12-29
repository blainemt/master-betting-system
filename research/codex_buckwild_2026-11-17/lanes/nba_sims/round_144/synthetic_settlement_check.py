#!/usr/bin/env python3
"""Synthetic-only challenge of existing NBA grader settlement parsing; no network or outcomes."""
import ast
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANE = HERE.parent


def legacy_parser(path):
    source = path.read_text()
    tree = ast.parse(source)
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
    value_assign = next(n for n in ast.walk(main) if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'value' for t in n.targets))
    parsing_try = next(n for n in ast.walk(main) if isinstance(n, ast.Try) and any(isinstance(z, ast.Name) and z.id == 'valid_value' for z in ast.walk(n)))
    fn = ast.FunctionDef(name='parse', args=ast.arguments(posonlyargs=[], args=[ast.arg(arg='m')], kwonlyargs=[], kw_defaults=[], defaults=[]), body=[
        ast.Assign(targets=[ast.Name(id='result',ctx=ast.Store())], value=ast.Call(func=ast.Attribute(value=ast.Name(id='m',ctx=ast.Load()),attr='get',ctx=ast.Load()),args=[ast.Constant(value='result')],keywords=[])),
        value_assign, parsing_try,
        ast.Return(value=ast.BoolOp(op=ast.And(),values=[ast.Compare(left=ast.Name(id='result',ctx=ast.Load()),ops=[ast.In()],comparators=[ast.Tuple(elts=[ast.Constant(value='yes'),ast.Constant(value='no')],ctx=ast.Load())]),ast.Name(id='valid_value',ctx=ast.Load())]))], decorator_list=[])
    module = ast.fix_missing_locations(ast.Module(body=[fn],type_ignores=[]))
    env = {}
    exec(compile(module, str(path), 'exec'), env)
    return env['parse'], hashlib.sha256(source.encode()).hexdigest()


def conservative(m):
    """Return binary only if every supplied value is finite and agrees with result.

    Null or absent numeric payouts are ambiguous; this is a conservative review
    policy, not a claim about venue field requirements or settlement semantics.
    """
    result = m.get('result')
    if result not in ('yes', 'no'):
        return False
    seen = False
    for field, scale in [('settlement_value_dollars', 1), ('settlement_value', 100)]:
        if field not in m:
            continue
        seen = True
        try:
            if isinstance(m[field], bool):
                return False
            v = float(m[field])
            if not math.isfinite(v) or abs(v - (scale if result == 'yes' else 0)) >= 1e-9:
                return False
        except (TypeError, ValueError):
            return False
    return seen


def main():
    fixtures = [
        ('yes_dollars', {'result':'yes','settlement_value_dollars':'1.00'}, True),
        ('no_cents', {'result':'no','settlement_value':0}, True),
        ('consistent_both', {'result':'yes','settlement_value_dollars':'1.00','settlement_value':100}, True),
        ('no_numeric_payout', {'result':'yes'}, False),
        ('null_dollars_with_cents', {'result':'yes','settlement_value_dollars':None,'settlement_value':100}, False),
        ('conflicting_values', {'result':'yes','settlement_value_dollars':'1.00','settlement_value':0}, False),
        ('fractional', {'result':'yes','settlement_value_dollars':'0.50'}, False),
        ('nonfinite', {'result':'yes','settlement_value_dollars':'NaN'}, False),
        ('no_result', {'result':'', 'settlement_value':0}, False),
    ]
    parsers = {str(n): legacy_parser(LANE / ('round_'+str(n)) / 'grade.py') for n in (137,138,140)}
    rows = []
    for name, market, expected in fixtures:
        actual = conservative(market)
        assert actual == expected, (name, actual, expected)
        rows.append({'fixture':name, 'conservative_binary':actual,
                     'existing_binary':{key:fn(market) for key,(fn,_) in parsers.items()}})
    output = {'scope':'synthetic only; no target outcomes, pricing, or provider semantics examined',
              'fixture_count':len(fixtures), 'existing_grader_sha256':{key:h for key,(_,h) in parsers.items()},
              'rows':rows}
    print(json.dumps(output,indent=2,allow_nan=False))

if __name__ == '__main__':
    main()
