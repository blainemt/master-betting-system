"""Pull Firecrawl monitor checks (free to read) into fc_signals.db as docs. The check's finish time is the 'first seen'
timestamp (exact, tz-aware) -> safe no-lookahead stamp. Changed pages keep the diff text; search monitors keep new results.
Monitor ids are listed in MONITORS.md (lines starting '| 01')."""
import json, subprocess, re, os
import fc_common as f, mapper
def cli(*a):
    r = subprocess.run(['firecrawl', 'monitor', *a], capture_output=True, text=True, timeout=120)
    try: d = json.loads(r.stdout); return d.get('data', d)
    except Exception: return None
def main():
    c = f.db(); c.execute('create table if not exists monitor_seen(check_id text primary key, monitor_id text, finished text)'); c.commit()
    ids = re.findall(r'^\| (01[0-9a-f-]{34}) \| ([^|]+)\|', open(os.path.join(f.HERE, 'MONITORS.md')).read(), re.M); n = 0
    for mid, name in ids:
        for ch in (cli('checks', mid, '--limit', '25') or []):
            if ch.get('status') != 'completed' or c.execute('select 1 from monitor_seen where check_id=?', (ch['id'],)).fetchone(): continue
            det = cli('check', mid, ch['id']) or {}
            fin = f.parse_time((ch.get('finishedAt') or '').replace(' ', 'T').replace('+00', '+00:00'))
            for p in det.get('pages', []) or []:
                if p.get('status') not in ('changed', 'new'): continue
                body = json.dumps({'diff': p.get('diff'), 'judgment': p.get('judgment'), 'meta': p.get('metadata')})[:60000]
                did = f.save_doc(c, 'nba' if 'NBA' in name else 'multi', 'monitor', 'firecrawl_monitor:' + name.strip(), p.get('url') + '#' + ch['id'],
                                 (p.get('metadata') or {}).get('title'), fin, 'meta:monitor_check_finished', body, {'status': p.get('status')}, 'monitor_pull')
                mapper.map_doc(c, did); n += 1
            c.execute('insert or replace into monitor_seen values(?,?,?)', (ch['id'], mid, fin)); c.commit()
            if ch.get('actualCredits'):
                cc = f.cdb(); cc.execute('insert into credit_log values(?,?,?,?,?,?,?,?)', (f.now_utc(), f.day_pt(), 'monitor:' + name.strip(), 'monitor_check', ch.get('estimatedCredits'), ch.get('actualCredits'), 1, ch['id'])); cc.commit()
    print('monitor docs', n)
if __name__ == '__main__': main()
