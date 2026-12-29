import json
import pandas as pd

J = "/workspace/master-betting/research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl"
rows = []
cols = None
with open(J) as f:
    for ln in f:
        r = json.loads(ln)
        if cols is None:
            cols = list(r.keys())
        rows.append(r)
df = pd.DataFrame(rows)
df['width'] = (df['ask'] - df['bid']).round(4)
def split(d):
    if d <= '2026-09-30': return 'train'
    if d <= '2026-11-30': return 'test'
    if d <= '2026-12-26': return 'holdout'
    return None
df['split'] = df['date'].map(split)
print("width counts: 1c<=0.01:", int((df['width']<=0.01+1e-9).sum()), " 2c<=0.02:", int((df['width']<=0.02+1e-9).sum()))
for lab, mask in [('all', pd.Series(True, index=df.index)),
                  ('w1', df['width'] <= 0.01 + 1e-9),
                  ('w2', df['width'] <= 0.02 + 1e-9)]:
    sub = df[mask]
    sub2 = sub[sub['split'].notna()]
    print(lab, 'total', len(sub), 'split counts', sub2.groupby('split').size().to_dict())
    for sp in ['train','test','holdout']:
        s = sub2[sub2['split']==sp]
        ngames = s.groupby('date')['game'].nunique()
        print('   ', sp, 'legs', len(s), 'dates', s['date'].nunique(), 'games', s['game'].nunique(),
              'elig k>=3/5/8:', int((ngames>=3).sum()), int((ngames>=5).sum()), int((ngames>=8).sum()))
bad = df[~df['kalshi_ticker'].str.contains(df['date'])]
print('ticker/date mismatches:', len(bad))
# duplicate ticker check
print('dup tickers:', df['kalshi_ticker'].duplicated().sum())
# per split per width bucket
print(df.groupby(['split','width']).size().to_string())
