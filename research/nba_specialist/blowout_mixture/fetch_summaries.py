"""Fetch final ESPN NBA game summaries (public site API) into the local cache, for paper grading only.

Event ids come from Kalshi leg game_ids and canonical pregame prediction files (Nov 1 - Dec 13 2026).
Skips ids already cached with STATUS_FINAL. No odds/order endpoints.
"""
import json, time, urllib.request, sys
import common

URL = 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={}'


def event_ids():
    ids = {str(d['game_id']) for d in common.load_legs()}
    for p in sorted(common.PRED.glob('nba_2026-1[12]-[0-9][0-9].json')):
        if p.stem[4:] > '2026-12-13' or p.stem[4:] < '2026-11-01':
            continue
        for row in json.load(open(p))['players'].values():
            if row.get('event_id'):
                ids.add(str(row['event_id']))
    return sorted(ids)


def main():
    out = common.CACHE / 'summary'; out.mkdir(parents=True, exist_ok=True)
    ids = event_ids(); got = fail = skip = 0
    for gid in ids:
        path = out / f'{gid}.json'
        if path.exists():
            st, _ = common.box_lines(gid)
            if st == 'STATUS_FINAL':
                skip += 1; continue
        try:
            req = urllib.request.Request(URL.format(gid), headers={'User-Agent': 'Mozilla/5.0'})
            data = urllib.request.urlopen(req, timeout=30).read()
            json.loads(data); path.write_bytes(data); got += 1
        except Exception as e:
            fail += 1; print('fail', gid, e, file=sys.stderr)
        time.sleep(0.3)
    print(json.dumps(dict(ids=len(ids), fetched=got, cached=skip, failed=fail)))


if __name__ == '__main__':
    main()
