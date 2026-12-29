import pandas as pd
o=pd.read_csv('venue_geo.csv')
fix={('University Park','PA'):(40.80,-77.86,'America/New_York'),('Moon Township','PA'):(40.52,-80.21,'America/New_York'),('Lorman','MS'):(31.87,-91.06,'America/Chicago'),('Greenview','SC'):(34.03,-81.00,'America/New_York'),('Normal','AL'):(34.78,-86.57,'America/Chicago'),('South Easton','MA'):(42.03,-71.10,'America/New_York'),('London','England'):(51.51,-0.13,'Europe/London'),('Maui','HI'):(20.89,-156.68,'Pacific/Honolulu'),('Montego Bay','Jamaica'):(18.47,-77.92,'America/Jamaica'),('Dublin','Ireland'):(53.35,-6.26,'Europe/Dublin'),('Rosemont','PA'):(40.03,-75.33,'America/New_York'),('Wilkes Barre Township','PA'):(41.24,-75.86,'America/New_York'),('Lake Buena Vista','FL'):(28.37,-81.52,'America/New_York')}
for (c,s),(la,lo,tz) in fix.items():
    m=(o.city==c)&(o.state==s); o.loc[m,['lat','lon','tz','method']]=[la,lo,tz,'manual_approx']
o.to_csv('venue_geo.csv',index=False); print(o.method.value_counts().to_dict(), o.lat.isna().sum())
