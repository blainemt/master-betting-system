#!/usr/bin/env python3
"""Exercise frozen R140 blend expressions using fabricated outcomes only.

Never imports or invokes a grader, reads a cohort, accesses a database/network,
opens settlement, or writes outside this directory.
"""
import ast
import hashlib
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_140' / 'grade.py'
source_bytes = SOURCE.read_bytes()
tree = ast.parse(source_bytes, filename=str(SOURCE))
main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'main')
expressions = {}
for stmt in main.body:
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
        name = stmt.targets[0].id
        if name in ('blends', 'blends_ask'):
            expressions[name] = stmt.value
if set(expressions) != {'blends', 'blends_ask'}:
    raise RuntimeError('expected both actual blend expressions')

def loss(y, p):
    return -(y * math.log(p) + (1 - y) * math.log1p(-p))

def optimum(rows, comparator, model):
    values = []
    for i in range(101):
        w = i / 100
        total = sum(loss(y, min(1 - 1e-8, max(1e-8, (1 - w) * row[comparator] + w * row[model]))) for row, y in rows)
        values.append((total, w))
    return min(values)[1]

def observed(expr, rows):
    # Only evaluate the two list-comprehension expressions from the local source.
    scope = {'binary': rows, 'loss': loss, 'range': range, 'sum': sum, 'min': min, 'max': max}
    values = eval(compile(ast.Expression(expr), '<R140 expression>', 'eval'), scope)
    return min(values)[1]

fixtures = {
    'all_win_treatment_high': [({'mid': .5, 'yes_ask': .6, 'p_sim': .2, 'p_adjusted': .8}, 1)] * 4,
    'all_lose_treatment_high': [({'mid': .5, 'yes_ask': .6, 'p_sim': .2, 'p_adjusted': .8}, 0)] * 4,
    'identical_models': [({'mid': .5, 'yes_ask': .6, 'p_sim': .7, 'p_adjusted': .7}, 1)] * 4,
}
result = {'source_sha256': hashlib.sha256(source_bytes).hexdigest(), 'source_probability_keys': {}, 'fixtures': {}, 'economic_tests': 0}
for expr_name, comp in [('blends', 'mid'), ('blends_ask', 'yes_ask')]:
    keys = sorted({n.slice.value for n in ast.walk(expressions[expr_name]) if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant) and isinstance(n.slice.value, str)})
    result['source_probability_keys'][expr_name] = keys
    for name, rows in fixtures.items():
        actual = observed(expressions[expr_name], rows)
        baseline = optimum(rows, comp, 'p_sim')
        adjusted = optimum(rows, comp, 'p_adjusted')
        assert actual == baseline
        if name == 'identical_models':
            assert actual == adjusted
        else:
            assert actual != adjusted
        result['fixtures'].setdefault(name, {})[comp] = {'source_output': actual, 'reference_baseline': baseline, 'reference_adjusted': adjusted}
(HERE / 'synthetic_blend_results.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
print(json.dumps(result, indent=2, allow_nan=False))
