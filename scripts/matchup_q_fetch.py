"""Public no-key CFB release fetch, sequential, immutable cache, bounded streaming."""
from pathlib import Path
import requests,time,json,datetime,hashlib
OUT=Path('data/raw/matchup_q');OUT.mkdir(exist_ok=True)
for season in [2023,2024,2025,2026]:
    p=OUT/f'play_by_play_{season}.parquet';url=f'https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_cfb_pbp/play_by_play_{season}.parquet'
    if p.exists():continue
    response=requests.get(url,stream=True,timeout=60);response.raise_for_status()
    h=hashlib.sha256()
    with p.with_suffix('.part').open('wb') as f:
        for chunk in response.iter_content(1024*1024):f.write(chunk);h.update(chunk)
    p.with_suffix('.part').replace(p)
    p.with_suffix('.receipt.json').write_text(json.dumps(dict(url=url,fetched=datetime.datetime.now(datetime.timezone.utc).isoformat(),bytes=p.stat().st_size,sha256=h.hexdigest()),indent=2))
    print(season,p.stat().st_size,flush=True);time.sleep(.5)
