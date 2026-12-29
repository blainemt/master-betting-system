"""CLA-019 q00: inspect derived (non-SQLite) inputs. Read-only. No live DBs opened."""
import gzip, json, os, sys
import pandas as pd

ROOT = '/workspace/master-betting'
MR = f'{ROOT}/research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26'
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 80); pd.set_option('display.max_colwidth', 60)

df = pd.read_parquet(f'{MR}/picklog_raw.parquet')
print('picklog_raw', df.shape)
print(df.dtypes.to_string())
print(df.head(3).T.to_string())
for c in ('venue', 'league', 'result', 'page', 'selection'):
    if c in df.columns:
        print(c, df[c].value_counts(dropna=False).head(15).to_dict())
for c in df.columns:
    if 'date' in c.lower() or c in ('d', 'ts', 'shown_at', 'commence', 'start'):
        print(c, df[c].min(), df[c].max())

for name in ('audit_picklog.py', 'audit_breakdown.py', 'eval_picklog_gate.py'):
    print('=' * 30, name)
    print(open(f'{MR}/{name}').read())

snap = f'{ROOT}/research/daily_grading_2026-12-26/dabble_snapshot'
print(os.listdir(snap))
with gzip.open(f'{snap}/pick_log_snapshot.json.gz', 'rt') as f:
    j = json.load(f)
print(type(j), (list(j.keys())[:20] if isinstance(j, dict) else len(j)))
rows = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list) and v and isinstance(v[0], dict)), [])
print('snapshot rows', len(rows))
if rows:
    print(json.dumps(rows[0], default=str)[:2500])
    print(sorted(rows[0].keys()))
