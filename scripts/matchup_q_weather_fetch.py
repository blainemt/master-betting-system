"""Sequential batched public fixed-lead forecasts, cached without overwrites."""
import json,time,datetime
from pathlib import Path
import requests
OUT=Path('data/raw/matchup_q/weather');OUT.mkdir(exist_ok=True)
coords={}
for path in Path('data/raw/cfb/venue_coordinates').glob('*.json'):
    x=json.loads(path.read_text());coords[path.stem]=(x['latitude'],x['longitude'])
values=sorted(set(coords.values()));(OUT/'coordinates.json').write_text(json.dumps({'venues':coords,'locations':values},indent=2))
for year in [2024,2025,2026]:
    for i in range(0,len(values),10):
        p=OUT/f'{year}_{i//10:02d}.json'
        if p.exists():continue
        batch=values[i:i+10]
        params=dict(latitude=','.join(str(v[0]) for v in batch),longitude=','.join(str(v[1]) for v in batch),start_date=f'{year}-01-01',end_date=f'{year}-10-30' if year==2026 else f'{year}-12-31',hourly='wind_speed_10m_previous_day2,temperature_2m_previous_day2,precipitation_previous_day2',timezone='UTC',models='gfs_seamless')
        url='https://previous-runs-api.open-meteo.com/v1/forecast';r=requests.get(url,params=params,timeout=60)
        receipt=dict(url=r.url,status=r.status_code,fetched=datetime.datetime.now(datetime.timezone.utc).isoformat(),bytes=len(r.content))
        p.with_suffix('.receipt.json').write_text(json.dumps(receipt,indent=2))
        if not r.ok:
            p.with_suffix('.error.txt').write_text(r.text);print('blocked',year,i,r.status_code,flush=True);continue
        p.write_text(r.text);print(year,i,len(r.content),flush=True);time.sleep(.5)
