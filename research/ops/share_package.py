#!/usr/bin/env python3
"""Build the "Algo Pass Off" share package locally (no network, no Drive calls, no DB writes).

Outputs (default OUT=/workspace/share_package, override with --out or SHARE_OUT):
  START_HERE.md                       briefing rendered from research/ops/share_package/START_HERE.template.md
  snapshot/master-betting-code_<date>.tar.zst   sanitized code snapshot (split into .partNN if > --split-mb)
  snapshot/MANIFEST.txt, snapshot/SHA256SUMS.txt, snapshot/EXCLUDED.txt
  secret_scan.txt                     result of the post-staging secret grep (must say 0 hits)
  picks/*.csv + picks/sheet_payload.json   rows for each tab of "Algo Pass Off - Daily Picks"
  state.json                          status line, hashes, sizes; used by the nightly Drive refresh
Databases are opened with sqlite3 mode=ro. Exit code 2 if the secret scan finds anything (do not upload then).
"""
import argparse, csv, datetime as dt, hashlib, io, json, os, re, shutil, sqlite3, subprocess, sys, tarfile, time
from zoneinfo import ZoneInfo

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
PT = ZoneInfo('America/Los_Angeles')
TEMPLATE = os.path.join(REPO, 'research/ops/share_package/START_HERE.template.md')

# ---------------------------------------------------------------- snapshot rules
CODE_EXT = {'.py', '.md', '.sh', '.txt', '.sql', '.toml', '.ini', '.cfg', '.html', '.css', '.js', '.yml', '.yaml', '.example'}
DATA_EXT = {'.json', '.csv', '.tsv'}
SKIP_PREFIX = ('data/', '.git', 'screenshots/', '.firecrawl/', 'research/overnight_nov3/', 'research/live_snipe/',
               'research/dabble_tracking/', 'research/bankroll_scaling/', 'research/postmortems/', 'research/kalshi_postmortem/',
               'research/paper_trading/', 'research/picks_today/', 'research/codex_scale_plan_2026-11-04/',
               'research/codex_portfolio_2026-11-02/', 'research/daily_grading_',
               'research/freebuff_runs/_gh017_libs/')
SKIP_PATH_RE = re.compile(r'(__pycache__|\.pytest_cache|node_modules|box-store-snap|/profiles?/|chrome|cookie|'
                          r'(^|/)\.env|config\.env$|key|secret|token|\.pem$|credential|passw|oauth|'
                          r'ledger|real_bets|real_kalshi|real_entries|receipt|balance|ticket_forensics|live_recap|postmortem|'
                          r'paper_trial|portfolio_live|codex\.log$|run\.log$|\.log$|prompt\.txt$)', re.I)
# Literal-secret and credential-handling patterns. A file matching any of these is left out entirely.
# (Authorization is case-sensitive so prose like "authorization" in docs does not count; the header name does.)
SECRET_PATTERNS = [r'BEGIN RSA', r'BEGIN [A-Z ]*PRIVATE KEY', r'(?i:PRIVATE KEY)', r'(?i:api_key\s*=)', r'Authorization',
                   r'(?i:KALSHI_[A-Z_]*KEY)', r'(?i:KALSHI-ACCESS)', r'\bsk-[A-Za-z0-9_-]{16,}', r'ghp_[A-Za-z0-9]{20,}',
                   r'gho_[A-Za-z0-9]{20,}', r'xox[abprs]-[A-Za-z0-9-]{8,}', r'AKIA[0-9A-Z]{16}', r'AIza[0-9A-Za-z_-]{30,}',
                   r'(?i:bearer\s+[A-Za-z0-9._-]{16,})', r'(?i:(password|passwd|client_secret|access_token|refresh_token)\s*[=:]\s*["\x27][^"\x27\s]{6,})',
                   r'(?i:set-cookie:)', r'(?i:session_?id=[A-Za-z0-9]{12,})']
SECRET_RE = re.compile('|'.join('(?:%s)' % x for x in SECRET_PATTERNS))
# Account / personal info in docs and data files (real balances, real bet records, order ids, emails, phone numbers).
# Not applied to code (code legitimately mentions the concept of receipts/balances without containing any).
ACCOUNT_RE = re.compile(r'(balance[^\n]{0,40}\$\s?\d|\$12\.73|\$0\.009|portfolio_value|available_cash|real_bets/|real_kalshi|'
                        r'kalshi_nov\d+_T\d|staked \$|\$[\d.,]+ (?:staked|returned|at risk|won|lost)\b|settled tickets|\b12\.73\b|\bpaid \$|\bnet [+-]\$|(?:real|actual|placed) (?:legs|record|tickets|combos|bets|entries|slips)\b|(?:current|present|live|actual)[^\n]{0,25}(?:bankroll|balance|cash)|\<redacted>\.89|member_id|client_order_id|order_id|fill_id|'
                        r'[A-Za-z0-9._%+-]+@(?!example\.)[A-Za-z0-9-]+\.(?:com|net|org|io|co|us|edu|gov|me|ai)\b|'
                        r'\(?\b\d{3}\)?[ .-]\d{3}[ .-]\d{4}\b)', re.I)
PERSONAL_IN_CODE_RE = re.compile(r'(\$12\.73|[A-Za-z0-9._%+-]+@(?!example\.)[A-Za-z0-9-]+\.(?:com|net|org|io|co|us|edu|gov|me|ai)\b)', re.I)
DOC_EXT = {'.md', '.txt'}
MAX_CODE = 1_000_000
MAX_DATA = 150_000
SAMPLE_FILES = [('research/grok_work/edge_hunt_2026-11-22/legs_nfl.json', 'sample_data/legs_nfl.json')]


def candidates():
    fs = subprocess.run(['git', '-C', REPO, 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
                        capture_output=True, check=True).stdout.decode().split('\0')
    keep, skipped = [], []
    for f in sorted(set(fs)):
        if not f:
            continue
        p = os.path.join(REPO, f)
        if not os.path.isfile(p) or os.path.islink(p):
            continue
        ext = os.path.splitext(f)[1].lower()
        why = None
        if f.startswith(SKIP_PREFIX):
            why = 'excluded dir (data/raw/real bets/logs)'
        elif SKIP_PATH_RE.search(f):
            why = 'name matches secret/personal/log pattern'
        elif ext not in CODE_EXT | DATA_EXT:
            why = 'binary/large-data type'
        else:
            s = os.path.getsize(p)
            if s > (MAX_CODE if ext in CODE_EXT else MAX_DATA):
                why = 'too large (%d bytes)' % s
        (skipped if why else keep).append((f, why))
    return keep, skipped


def stage(tree):
    keep, skipped = candidates()
    excluded = [(f, w) for f, w in skipped if not f.startswith(('data/', '.git'))]
    staged, redacted = [], []
    for f, _ in keep:
        src = os.path.join(REPO, f)
        try:
            txt = open(src, encoding='utf-8').read()
        except (UnicodeDecodeError, OSError):
            excluded.append((f, 'not utf-8 text')); continue
        if SECRET_RE.search(txt):
            excluded.append((f, 'content matches secret pattern')); continue
        ext = os.path.splitext(f)[1].lower()
        is_code = ext in CODE_EXT - DOC_EXT
        if is_code and PERSONAL_IN_CODE_RE.search(txt):
            excluded.append((f, 'code contains personal detail')); continue
        if not is_code and ext in DOC_EXT:
            txt = re.sub(r'\$12\.73', '[starting bankroll]', txt)
        if not is_code and ACCOUNT_RE.search(txt):
            if ext in DOC_EXT:
                txt = re.sub(r'\$12\.73', '[starting bankroll]', txt)
                lines, n = [], 0
                for line in txt.splitlines(True):
                    if ACCOUNT_RE.search(line):
                        lines.append('[line redacted: account/personal detail]\n'); n += 1
                    else:
                        lines.append(line)
                txt = ''.join(lines); redacted.append((f, n))
            else:
                excluded.append((f, 'content has account/personal detail')); continue
        dst = os.path.join(tree, f)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, 'w', encoding='utf-8').write(txt)
        staged.append(f)
    os.makedirs(os.path.join(tree, 'sample_data'), exist_ok=True)
    for src, rel in SAMPLE_FILES:
        p = os.path.join(REPO, src)
        if os.path.exists(p):
            rows = json.load(open(p))
            allowed = {'league', 'ticker', 'event', 'market', 'player', 'line', 'start', 'side', 'ask', 'size', 'mins_before', 'hit'}
            rows = [{k: v for k, v in r.items() if k in allowed} for r in rows]
            dst = os.path.join(tree, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
            json.dump(rows, open(dst, 'w'), separators=(',', ':'))
            staged.append(rel)
    open(os.path.join(tree, 'sample_data', 'README.md'), 'w').write(
        '# Sample data\nPublic Kalshi market data only (last pregame quote per NFL prop rung, Oct 29 - Nov 22 2026, settled 0/1 by Kalshi\'s public results). '
        'No account, bet or personal data.\nFields: league, ticker, event, market, player, line, start (UTC), side, ask (0-1), size (top-of-book contracts), mins_before (quote age vs kickoff), hit.\n')
    staged.append('sample_data/README.md')
    return staged, excluded, redacted


def secret_scan(tree):
    """Independent re-scan of the staged tree: ripgrep for each secret pattern, plus sensitive filenames."""
    hits = []
    for pat in SECRET_PATTERNS + [r'(?i:aws_secret_access)', r'(?i:"private_key"\s*:)']:
        r = subprocess.run(['rg', '-n', '--no-heading', '-e', pat, tree], capture_output=True, text=True)
        if r.returncode == 2:
            raise RuntimeError('rg failed for pattern %s: %s' % (pat, r.stderr))
        if r.stdout.strip():
            hits += [(pat, l) for l in r.stdout.strip().splitlines()]
    for root, _, files in os.walk(tree):
        for n in files:
            if re.search(r'(\.pem$|\.key$|(^|\.)env$|credential|secret|token|cookie|id_rsa|\.p12$|\.pfx$)', n, re.I):
                hits.append(('filename', os.path.join(root, n)))
    return SECRET_PATTERNS, hits


def build_snapshot(out, date, split_mb):
    snapdir = os.path.join(out, 'snapshot')
    shutil.rmtree(snapdir, ignore_errors=True); os.makedirs(snapdir)
    stage_root = os.path.join(out, '_staging'); shutil.rmtree(stage_root, ignore_errors=True)
    tree = os.path.join(stage_root, 'master-betting'); os.makedirs(tree)
    staged, excluded, redacted = stage(tree)
    pats, hits = secret_scan(tree)
    with open(os.path.join(out, 'secret_scan.txt'), 'w') as fh:
        fh.write(f'Secret scan of staged tree ({len(staged)} files) at {dt.datetime.now(PT):%Y-%m-%d %I:%M %p} PT\n')
        fh.write('Patterns (case-insensitive): ' + ' | '.join(pats) + ' | sensitive filenames\n')
        fh.write(f'HITS: {len(hits)}\n'); [fh.write(f'{p}\t{l}\n') for p, l in hits[:200]]
    open(os.path.join(snapdir, 'MANIFEST.txt'), 'w').write('\n'.join(sorted(staged)) + '\n')
    with open(os.path.join(snapdir, 'EXCLUDED.txt'), 'w') as fh:
        fh.write('# Files left out of the snapshot (outside data/ and .git) and why\n')
        for f, w in sorted(excluded): fh.write(f'{f}\t{w}\n')
        fh.write('\n# Markdown/text files with account/personal lines redacted\n')
        for f, n in redacted: fh.write(f'{f}\t{n} line(s)\n')
    if hits:
        return dict(ok=False, hits=len(hits), staged=len(staged))
    name = f'master-betting-code_{date}.tar.zst'
    tarp = os.path.join(stage_root, 'code.tar')
    with tarfile.open(tarp, 'w', format=tarfile.PAX_FORMAT) as tf:
        def clean(ti):
            ti.uid = ti.gid = 0; ti.uname = ti.gname = ''; ti.mtime = int(time.time()); return ti
        tf.add(tree, arcname='master-betting', filter=clean)
    zp = os.path.join(snapdir, name)
    subprocess.run(['zstd', '-q', '-19', '-T0', '-f', tarp, '-o', zp], check=True)
    files = [zp]
    if os.path.getsize(zp) > split_mb * 1024 * 1024:
        subprocess.run(['split', '-b', f'{split_mb}M', '-d', '-a', '2', zp, zp + '.part'], check=True)
        os.remove(zp); files = sorted(os.path.join(snapdir, f) for f in os.listdir(snapdir) if f.startswith(name + '.part'))
    with open(os.path.join(snapdir, 'SHA256SUMS.txt'), 'w') as fh:
        for f in files:
            fh.write(f'{hashlib.sha256(open(f, "rb").read()).hexdigest()}  {os.path.basename(f)}\n')
    shutil.rmtree(stage_root)
    return dict(ok=True, hits=0, staged=len(staged), excluded=len(excluded), redacted=len(redacted),
                files=[os.path.basename(f) for f in files], bytes=sum(os.path.getsize(f) for f in files))


# ---------------------------------------------------------------- picks
def ro(path):
    return sqlite3.connect(f'file:{path}?mode=ro', uri=True, timeout=30)


def pt(ts):
    if not ts: return ''
    try:
        d = dt.datetime.fromisoformat(ts.replace('Z', '+00:00'))
        if d.tzinfo is None: d = d.replace(tzinfo=dt.timezone.utc)
        return d.astimezone(PT).strftime('%Y-%m-%d %I:%M %p PT')
    except ValueError:
        return ts


def mlabel(m):
    return (m or '').replace('PROP:player_', '').replace('PROP:', '').replace('_', ' ')


def pct(x):
    return '' if x is None else round(100 * float(x), 1)


def build_picks(out, now_utc, history_days):
    pdir = os.path.join(out, 'picks'); os.makedirs(pdir, exist_ok=True)
    m = ro(os.path.join(REPO, 'data/master.db'))
    m.row_factory = sqlite3.Row
    events = {r['event_id']: r for r in m.execute(
        "select event_id,league,start_utc,home,away from events where start_utc >= ?",
        ((now_utc - dt.timedelta(days=history_days + 2)).isoformat(),))}
    mx = m.execute('select max(id) from pick_log').fetchone()[0] or 0
    lo_ts = (now_utc - dt.timedelta(days=history_days)).isoformat()
    # model picks = what the app's Picks page shows (/api/picks, /picks) plus gap_scan; dedupe by leg_key (last shown before start)
    rows = m.execute("""select id,shown_at,page,league,event_id,player,market,selection,line,venue,venue_price,
                        fair_prob,model_prob,blended_prob,venue_implied,confidence,result,actual,start_utc
                        from pick_log where id > ? and page in ('/api/picks','/picks','gap_scan') and start_utc >= ?
                        order by id""", (max(0, mx - 120000), lo_ts)).fetchall()
    best = {}
    for r in rows:
        if r['shown_at'] and r['start_utc'] and r['shown_at'] > r['start_utc']:
            continue
        key = (r['league'], r['event_id'], r['player'], r['market'], r['selection'], r['line'])
        best[key] = r
    def game(r):
        e = events.get(r['event_id'])
        return f"{e['away']} @ {e['home']}" if e else r['event_id']
    head = ['Date (PT)', 'Start (PT)', 'Sport', 'Game', 'Player / team', 'Market', 'Side', 'Line', 'Venue', 'Venue price',
            'Model %', 'Blended %', 'Market no-vig %', 'Venue implied %', 'Edge vs venue (pts)', 'Confidence', 'Source']
    now_iso = now_utc.isoformat()
    today, hist = [], []
    for r in sorted(best.values(), key=lambda r: (r['start_utc'], -(r['blended_prob'] or 0))):
        base = [pt(r['start_utc'])[:10], pt(r['start_utc'])[11:], (r['league'] or '').upper(), game(r), r['player'] or '',
                mlabel(r['market']), r['selection'], r['line'], r['venue'] or '', r['venue_price'],
                pct(r['model_prob']), pct(r['blended_prob']), pct(r['fair_prob']), pct(r['venue_implied']),
                '' if r['blended_prob'] is None or r['venue_implied'] is None else round(100 * (r['blended_prob'] - r['venue_implied']), 1),
                r['confidence'] or '', 'model picks (' + r['page'] + ')']
        if r['start_utc'] > now_iso:
            today.append(base)
        elif r['result'] in ('win', 'loss', 'push', 'void'):
            hist.append(base + [r['actual'], r['result']])
    hist.sort(key=lambda x: (x[0], x[1]), reverse=True)
    # lead-strategy watchlist: NFL prop NO 15-60c on the latest Kalshi ladder, receptions first, <=2 per game, distinct players
    watch = []
    s = ro(os.path.join(REPO, 'data/snapshots.db'))
    up = [e for e in events.values() if e['league'] == 'nfl' and e['start_utc'] > now_iso
          and e['start_utc'] < (now_utc + dt.timedelta(days=7)).isoformat()]
    pri = {'PROP:player_receptions': 0, 'PROP:player_reception_yds': 1, 'PROP:player_rush_yds': 2}
    for e in sorted(up, key=lambda e: e['start_utc']):
        last = s.execute('select max(fetched_at) from kalshi_ladder_snapshot where event_id=?', (e['event_id'],)).fetchone()[0]
        if not last: continue
        cutoff = (dt.datetime.fromisoformat(last) - dt.timedelta(minutes=30)).isoformat()
        latest = {}
        for q in s.execute("""select ticker,market,player,line,yes_bid,no_ask,yes_bid_size,fetched_at from kalshi_ladder_snapshot
                              where event_id=? and fetched_at>=? and market like 'PROP:%'""", (e['event_id'], cutoff)):
            latest[q[0]] = q
        cands = []
        for t, mk, pl, line, yb, na, ybs, fa in latest.values():
            if mk not in pri or na is None or not (0.15 <= na <= 0.60): continue
            mid_no = None if yb is None else round(1 - yb, 3)
            cands.append((pri[mk], na, t, mk, pl, line, mid_no, ybs, fa))
        cands.sort(); used = set(); n = 0
        for c in cands:
            if c[4] in used or n >= 2: continue
            used.add(c[4]); n += 1
            fee = 0.07 * c[1] * (1 - c[1])
            watch.append([pt(e['start_utc'])[:10], pt(e['start_utc'])[11:], 'NFL', f"{e['away']} @ {e['home']}", c[4], mlabel(c[3]),
                          'NO', c[5], 'Kalshi', round(c[1] * 100), round(c[1] * 100) - 1, round(100 * (c[1] + fee), 1),
                          '' if c[7] is None else round(c[7] * (c[1]), 0), pt(c[8]), 'lead: NFL prop NO 15-60c (forward test, unproven)'])
    whead = ['Date (PT)', 'Start (PT)', 'Sport', 'Game', 'Player', 'Market', 'Side', 'Line', 'Venue', 'NO ask (c)',
             'Suggested limit (c)', 'Cost incl. fee (c)', 'Top-of-book depth ($)', 'Quote time (PT)', 'Strategy']
    # summary: graded model picks by day x sport, and the lead rule's retro record by slate (public market data)
    agg = {}
    for h in hist:
        if h[-1] not in ('win', 'loss'): continue
        k = (h[0], h[2]); a = agg.setdefault(k, [0, 0, 0.0, 0.0, 0])
        a[0] += h[-1] == 'win'; a[1] += 1
        if h[11] != '': a[2] += h[11]; a[4] += 1
        if h[12] != '': a[3] += h[12]
    summ = [['Model picks graded (win/loss only)', '', '', '', '', ''],
            ['Date (PT)', 'Sport', 'Picks', 'Hit rate %', 'Avg blended %', 'Avg market no-vig %']]
    for (d, sp), a in sorted(agg.items(), reverse=True):
        summ.append([d, sp, a[1], round(100 * a[0] / a[1], 1), round(a[2] / a[4], 1) if a[4] else '', round(a[3] / a[4], 1) if a[4] else ''])
    tot_w = sum(a[0] for a in agg.values()); tot_n = sum(a[1] for a in agg.values())
    summ.insert(2, ['ALL', 'ALL', tot_n, round(100 * tot_w / tot_n, 1) if tot_n else '', '', ''])
    legs_p = os.path.join(REPO, 'research/grok_work/edge_hunt_2026-11-22/legs_nfl.json')
    lead = []
    if os.path.exists(legs_p):
        by = {}
        for l in json.load(open(legs_p)):
            if l['side'] == 'NO' and l['market'].startswith('PROP:') and l['mins_before'] <= 360 and 0.15 <= l['ask'] <= 0.60:
                d = pt(l['start'])[:10]; b = by.setdefault(d, [0, 0, 0.0])
                b[0] += l['hit']; b[1] += 1; b[2] += l['ask'] + 0.07 * l['ask'] * (1 - l['ask'])
        lead = [[d, b[1], round(100 * b[0] / b[1], 1), round(100 * (b[0] / b[2] - 1), 1)] for d, b in sorted(by.items(), reverse=True)]
    summ += [['', '', '', '', '', ''], ['Lead rule retro (all NFL prop NO 15-60c rungs, taker at ask + fee; public data)', '', '', '', '', ''],
             ['Slate date (PT)', 'Rungs', 'Hit rate %', 'ROI %', '', '']] + [r + ['', ''] for r in lead]
    readme = [['Algo Pass Off - Daily Picks'],
              [f'Refreshed {dt.datetime.now(PT):%a %b %d %Y, %I:%M %p} PT. Paper research output, not recommendations. Not financial advice.'],
              ['Honest status: no proven edge yet; our models are currently less accurate than the Kalshi midpoint price on unseen games.'],
              ['Tabs: Today = model picks for games not yet started; Lead watchlist = the one positive lead (NFL prop NO 15-60c, receptions first, max 2 per game, limit 1c under ask); History = graded picks from the app Picks page, last 3 days (newest 60 rows) (full %d-day history for every source is the CSV file "Daily Picks - full history.csv" in this folder); Summary = hit rates by day and sport, and the lead rule retro record.' % history_days],
              ['Model % = raw model; Blended % = calibrated blend with the market (use this); Market no-vig % = de-vigged market; Venue implied % = break-even implied by the venue price; Edge vs venue = Blended - Venue implied, in points (a positive number is the model claim, not proof).'],
              ['Lists are built during the day, so the Today tab can be short or empty when this refreshes at night.']]
    # Sheet History tab stays small (last 3 days, max 150 rows, the app's Picks page only, key columns); the full graded
    # history (all sources, --history-days) goes to picks/history_full.csv, uploaded as a CSV file in the folder.
    cut7 = (dt.datetime.now(PT) - dt.timedelta(days=3)).strftime('%Y-%m-%d')
    hcols = [0, 2, 3, 4, 5, 6, 7, 8, 11, 12, 17, 18]
    hist_tab = [[head[i] if i < len(head) else ['Actual', 'Result'][i - len(head)] for i in hcols]]
    hist_tab += [[h[i] for i in hcols] for h in hist if h[0] >= cut7 and '/picks' in h[16]][:60]
    tabs = {'Read me': readme, 'Today': [head] + today, 'Lead watchlist': [whead] + watch,
            'History': hist_tab, 'Summary': summ}
    with open(os.path.join(pdir, 'history_full.csv'), 'w', newline='') as fh:
        csv.writer(fh).writerows([head + ['Actual', 'Result']] + hist)
    for name, rws in tabs.items():
        with open(os.path.join(pdir, name.lower().replace(' ', '_') + '.csv'), 'w', newline='') as fh:
            csv.writer(fh).writerows(rws)
    json.dump(tabs, open(os.path.join(pdir, 'sheet_payload.json'), 'w'))
    return dict(today=len(today), watch=len(watch), history=len(hist), graded_hit=round(100 * tot_w / tot_n, 1) if tot_n else None, graded_n=tot_n)


# ---------------------------------------------------------------- START_HERE
def build_doc(out, snap, picks):
    commit = subprocess.run(['git', '-C', REPO, 'rev-parse', '--short', 'HEAD'], capture_output=True, text=True).stdout.strip()
    now = dt.datetime.now(PT)
    status = f'Last refreshed: {now:%a %b %d %Y, %I:%M %p} PT (code commit {commit}).'
    live = [f'- Graded model picks, last 14 days: {picks["graded_n"]} picks, {picks["graded_hit"]}% hit (raw hit rate; a ~50% line needs >52-58% to beat the price).',
            f'- Today tab: {picks["today"]} model picks; lead watchlist: {picks["watch"]} candidates.']
    try:
        e = json.load(open(os.path.join(REPO, 'research/grok_work/growth_plan_2026-11-22/edges_measured.json')))
        for k in ('nfl_NO_15_60', 'nfl_NO_15_60_receptions', 'nfl_NO_15_60_hold'):
            v = e.get(k)
            if v: live.append(f'- {v["label"]}: hit - cost {v["hit_minus_cost_pp"]:+.2f} pts per contract (95% CI {v["ci95_pp"][0]:+.2f} to {v["ci95_pp"][1]:+.2f}), n={v["n"]}, {v["games"]} games.')
    except (OSError, ValueError, KeyError):
        pass
    if snap.get('ok'):
        live.append(f'- Code snapshot: {", ".join(snap["files"])} ({snap["bytes"]/1e6:.1f} MB, {snap["staged"]} files, secret scan 0 hits).')
    txt = open(TEMPLATE).read().replace('{{STATUS_LINE}}', status).replace('{{LIVE_BLOCK}}', '\n'.join(live))
    open(os.path.join(out, 'START_HERE.md'), 'w').write(txt)
    return status, live


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.environ.get('SHARE_OUT', '/workspace/share_package'))
    ap.add_argument('--split-mb', type=int, default=90)
    ap.add_argument('--history-days', type=int, default=14)
    ap.add_argument('--skip-snapshot', action='store_true')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    now_utc = dt.datetime.now(dt.timezone.utc)
    date = dt.datetime.now(PT).strftime('%Y-%m-%d')
    prev = {}
    sp = os.path.join(a.out, 'state.json')
    if os.path.exists(sp):
        prev = json.load(open(sp))
    snap = (prev.get('snapshot') or {'ok': True, 'files': [], 'bytes': 0, 'staged': 0}) if a.skip_snapshot else build_snapshot(a.out, date, a.split_mb)
    picks = build_picks(a.out, now_utc, a.history_days)
    status, live = build_doc(a.out, snap, picks)
    state = dict(built_at=dt.datetime.now(PT).isoformat(), date=date, status_line=status,
                 previous_status_line=prev.get('status_line'), live_lines=live,
                 previous_live_lines=prev.get('live_lines'), snapshot=snap, picks=picks,
                 start_here_sha256=hashlib.sha256(open(os.path.join(a.out, 'START_HERE.md'), 'rb').read()).hexdigest(),
                 template_sha256=hashlib.sha256(open(TEMPLATE, 'rb').read()).hexdigest(),
                 previous_template_sha256=prev.get('template_sha256'))
    json.dump(state, open(sp, 'w'), indent=1)
    print(json.dumps(state, indent=1))
    if not snap.get('ok'):
        print('SECRET SCAN FAILED: see secret_scan.txt; do not upload.', file=sys.stderr); sys.exit(2)


if __name__ == '__main__':
    main()
