import pandas as pd, numpy as np
l=pd.read_json('loss_autopsy/legs_all.jsonl', lines=True)
s=l.injury_at_entry.dropna().astype(str)
s=s[~s.str.startswith('NCAAB')]
import collections
kw=collections.Counter()
for x in s:
    for part in x.split(';'):
        p=part.strip()
        if ':' in p:
            kw[p.split(':',1)[1].strip()[:40]]+=1
print(kw.most_common(25))
print(l.dnp_reason.astype(str).value_counts().head(8).to_dict())
print(l.starter.value_counts(dropna=False).to_dict())
# legs per game
print(l.groupby('event_id').size().describe().to_dict())
