
import pandas as pd, numpy as np
s=pd.read_parquet('/root/batch10/smoke_out/scored_prop_legs.parquet')
print(s.groupby(['sport','protected','side']).size())
print(s.ticker.head(5).tolist())
l=pd.read_json('/root/batch10/data/loss_autopsy/legs_all.jsonl', lines=True)
x=l[l.ticker.astype(str).str.startswith(('KXNBAPTS','KXNBAREB'))]
print(x[['ticker','side','market','line','thr','stat','result','ask','actual','player']].head(12).to_string())
print(x.groupby(['side','market']).size().head(20))
c=pd.read_csv('/root/batch10/data/claude_handoff/real_ticket_legs_export.csv')
y=c[c.market_or_ticker.astype(str).str.startswith(('KXNBAPTS','KXNBAREB'))]
print(y[['market_or_ticker','side','selection_desc','leg_result','notes']].head(12).to_string())
print(y.side.value_counts())
