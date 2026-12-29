"""Ingest saved X MCP search results. Usage:
python3 -m models.x_news.ingest FILE [--tag nba] [--observed-at ISO]
``observed_at`` defaults to the file's mtime (when the tool result was written), never to created_at."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from .accounts import BY_ID
from .store import connect


def load(text):
    """Tool output may be wrapped in a fence and followed by a rate-limit footer; take the outer JSON object."""
    start = text.index('{')
    dec = json.JSONDecoder()
    obj, _ = dec.raw_decode(text[start:])
    return obj


def ingest(file, tag='', observed_at=None, c=None):
    p = Path(file)
    raw = p.read_text()
    observed_at = observed_at or datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()
    obj = load(raw)
    posts = obj.get('data') or []
    users = {u['id']: u['username'] for u in (obj.get('includes') or {}).get('users', [])}
    c = c or connect()
    sha = hashlib.sha256(raw.encode()).hexdigest()
    if c.execute('SELECT 1 FROM x_poll WHERE file_sha=?', (sha,)).fetchone():
        return 0
    newest = max((x['created_at'] for x in posts), default=None)
    cur = c.execute('INSERT INTO x_poll(polled_at,query_tag,n,newest_created,file_sha) VALUES(?,?,?,?,?)',
                    (observed_at, tag, len(posts), newest, sha))
    poll = cur.lastrowid
    new = 0
    for x in posts:
        handle, sport, role = BY_ID.get(x.get('author_id'), (users.get(x.get('author_id'), ''), '', ''))
        created = datetime.fromisoformat(x['created_at'].replace('Z', '+00:00')).isoformat()
        old = c.execute('SELECT first_observed_at FROM x_post WHERE post_id=?', (x['id'],)).fetchone()
        if old:
            if observed_at < old[0]:
                c.execute('UPDATE x_post SET first_observed_at=?, first_poll_id=? WHERE post_id=?', (observed_at, poll, x['id']))
            continue
        c.execute('INSERT INTO x_post VALUES(?,?,?,?,?,?,?,?,?,?)', (x['id'], x.get('author_id'), handle, sport, role,
                  created, x.get('text', ''), x.get('url', ''), observed_at, poll))
        new += 1
    c.commit()
    return new


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('files', nargs='+')
    ap.add_argument('--tag', default='')
    ap.add_argument('--observed-at')
    a = ap.parse_args()
    c = connect()
    for f in a.files:
        n = ingest(f, a.tag, a.observed_at, c)
        obj = load(Path(f).read_text())
        d = obj.get('data') or []
        print(Path(f).name, 'new:', n, 'returned:', len(d), 'oldest:', min((x['created_at'] for x in d), default=None),
              'newest:', max((x['created_at'] for x in d), default=None), 'next_token:', (obj.get('meta') or {}).get('next_token'))
    print('total posts:', c.execute('SELECT count(*) FROM x_post').fetchone()[0])


if __name__ == '__main__':
    main()
