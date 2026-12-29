import json, pandas as pd
p='loss_autopsy/legs_all.jsonl'
df=pd.read_json(p, lines=True)
print('legs_all', df.shape); print(list(df.columns))
for c in ['sport','side','result','tag','market','stat','injury_at_entry','kalshi_outcome','dnp','starter']:
    if c in df: print(c, df[c].astype(str).value_counts(dropna=False).head(15).to_dict())
print('dates', df['date'].min(), df['date'].max())
print(df.iloc[0].to_dict())
c=pd.read_csv('claude_handoff/real_ticket_legs_export.csv')
print('ticket', c.shape); print(list(c.columns)); print(c.iloc[0].to_dict())
for col in c.columns:
    if c[col].dtype==object and c[col].nunique()<40: print(col, c[col].value_counts(dropna=False).to_dict())
for f in ['freebuff_runs/fs_parlay_legs.parquet','freebuff_runs/fs_parlay_forward_legs.parquet','freebuff_runs/fs_nhl_dataset.parquet','runpod_gpu/batch03_build/data/kalshi_combo_legs.parquet']:
    x=pd.read_parquet(f); print(f, x.shape); print(list(x.columns)); print({k:(str(v)[:80]) for k,v in x.iloc[0].to_dict().items()})
    for col in ['sport','date','game_date','slate_date']:
        if col in x: print(col, x[col].astype(str).min(), x[col].astype(str).max(), x[col].astype(str).value_counts().head(8).to_dict() if col=='sport' else '')
