#!/usr/bin/env python3
"""Geocode CBB venue (city,state) from ESPN schedule files with GeoNames cities500 (free download). Writes venue_geo.csv."""
import pandas as pd, numpy as np, unicodedata, re, json
R='/workspace/master-betting'
cols=['geonameid','name','asciiname','alt','lat','lon','fclass','fcode','cc','cc2','a1','a2','a3','a4','pop','elev','dem','tz','mod']
G=pd.read_csv('cities500.txt',sep='\t',header=None,names=cols,usecols=['name','asciiname','alt','lat','lon','cc','a1','pop','tz'],dtype=str,keep_default_na=False,quoting=3)
G['pop']=pd.to_numeric(G['pop'],errors='coerce').fillna(0);G['lat']=G.lat.astype(float);G['lon']=G.lon.astype(float)
norm=lambda s:re.sub('[^a-z]','',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower().replace('saint','st').replace('mount','mt').replace('fort','ft'))
foreign={'Bahamas':('BS',None),'Virgin Islands':('VI',None),'Mexico':('MX',None),'Cayman Islands':('KY',None),'Puerto Rico':('PR',None),'Italy':('IT',None),'PQ':('CA','10'),'NB':('CA','04'),'AB':('CA','01'),'ON':('CA','08')}
idx={}
for r in G.itertuples():
    names={norm(r.name),norm(r.asciiname)}|{norm(a) for a in r.alt.split(',')[:40] if a}
    for n in names:
        if n: idx.setdefault((r.cc,n),[]).append(r)
d=pd.concat([pd.read_parquet(f'{R}/data/cbb/schedule_{s}.parquet',columns=['venue_address_city','venue_address_state']) for s in (2023,2024,2025,2026,2027)]).dropna().drop_duplicates()
out=[]
for c,s in d.itertuples(index=False):
    cc,a1=foreign.get(s,('US',s))
    cand=idx.get((cc,norm(c)),[])
    if a1: c2=[x for x in cand if x.a1==a1]; cand=c2 if c2 else ([] if cc=='US' else cand)
    if cand:
        b=max(cand,key=lambda x:x.pop); out.append(dict(city=c,state=s,lat=b.lat,lon=b.lon,tz=b.tz,method='city'))
    else:
        st=G[(G.cc==cc)&((G.a1==a1) if a1 else True)]
        if len(st):
            b=st.sort_values('pop').iloc[-1]; out.append(dict(city=c,state=s,lat=float(st.lat.mean()),lon=float(st.lon.mean()),tz=st.tz.mode().iloc[0],method='state_centroid'))
        else: out.append(dict(city=c,state=s,lat=np.nan,lon=np.nan,tz=None,method='none'))
o=pd.DataFrame(out);o.to_csv('venue_geo.csv',index=False);print(o.method.value_counts().to_dict());print(o[o.method!='city'].to_string())
