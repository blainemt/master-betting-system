import pandas as pd, duckdb
c=duckdb.connect(); c.execute('set threads=1')
od=c.sql("select sport, kind, event_id, commence_time, home_team, away_team, market, outcome, player, point, bookmaker, count(*) n from read_parquet('sharp_event_odds.parquet') group by all").df()
od['ct']=pd.to_datetime(od.commence_time,utc=True); od['ldate']=od.ct.dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize()
print(od.groupby(['sport','market']).apply(lambda g: pd.Series({'ev':g.event_id.nunique(),'d0':g.ldate.min().date(),'d1':g.ldate.max().date(),'books':g.bookmaker.nunique()})).to_string())
# two-sidedness of alternate player props
a=od[od.market.str.contains('alternate|anytime') & od.player.notna()]
print(a.groupby(['market','outcome']).size())
# main spreads? 
print(od[od.market=='alternate_spreads'].groupby('sport').point.agg(['min','max']))
