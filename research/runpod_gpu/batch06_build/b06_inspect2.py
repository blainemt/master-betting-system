import pandas as pd, numpy as np
c=pd.read_csv('claude_handoff/real_ticket_legs_export.csv')
print(c.sport.value_counts().to_dict(), c.is_protected.value_counts(dropna=False).to_dict(), c.leg_result.value_counts(dropna=False).to_dict(), c.platform.value_counts().to_dict())
c['d']=pd.to_datetime(c.time_placed_utc, utc=True, errors='coerce').dt.tz_convert('America/Los_Angeles').dt.date.astype(str)
print('ticket dates', c.d.min(), c.d.max())
print('fill nonnull', c.fill_price.notna().mean(), 'close nonnull', c.closing_market_price.notna().mean(), 'model nonnull', c.model_prob.notna().mean())
print(c.fill_price.describe(), c.closing_market_price.describe())
for prot in ['yes','no']:
  s=c[(c.is_protected==prot)&c.leg_result.isin(['hit','miss'])]
  print(prot, len(s), (s.leg_result=='hit').mean(), s.fill_price.mean(), s.closing_market_price.mean())
s=c[(c.is_protected=='yes')&c.leg_result.isin(['hit','miss'])].drop_duplicates(['market_or_ticker','side'])
print('prot dedup', len(s), (s.leg_result=='hit').mean(), s.fill_price.mean(), s.closing_market_price.mean())
print(c[c.is_protected=='yes'].head(5).to_string())
print(c.market_or_ticker.str.split('-').str[0].value_counts().head(30).to_dict())
l=pd.read_json('loss_autopsy/legs_all.jsonl', lines=True)
l=l[l.result.isin(['hit','miss'])]
l['prot']=l.market.astype(str).str.contains('PROT')
for name,s in [('all',l),('ask>=.75',l[l.ask>=.75]),('ask>=.85',l[l.ask>=.85]),('prot',l[l.prot]),('prot ask>=.85',l[l.prot&(l.ask>=.85)])]:
  d=s.drop_duplicates(['ticker','side'])
  print(name, len(s), (s.result=='hit').mean().round(4), s.ask.mean().round(4), 'dedup', len(d), (d.result=='hit').mean().round(4), d.ask.mean().round(4))
print(l.groupby('sport').apply(lambda s: pd.Series(dict(n=len(s), hit=(s.result=='hit').mean(), ask=s.ask.mean()))))
for col in ['l5_min','season_min','n_prior','l10_side_rate','l10_mean','margin','minutes','starter','spread','lead_h','model_p','cal_p','thr','line','game_margin_abs','team_margin']:
  print(col, l[col].notna().mean().round(3))
print(l.price_source.value_counts().to_dict() if 'price_source' in l else '')
print(l.ask_note.value_counts().head().to_dict())
f=pd.read_parquet('freebuff_runs/fs_parlay_legs.parquet', columns=['sport','date','ask','fair','hit','price_source','side','market'])
print(f.price_source.value_counts().to_dict()); print(f.groupby(['sport','price_source']).size())
print(f.side.value_counts().to_dict(), f.market.value_counts().head(30).to_dict())
fw=pd.read_parquet('freebuff_runs/fs_parlay_forward_legs.parquet')
print(fw.price_source.value_counts().to_dict(), fw.date.min(), fw.date.max())
