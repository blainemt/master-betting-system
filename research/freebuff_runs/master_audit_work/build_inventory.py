#!/usr/bin/env python3
"""Master audit inventory builder (research only, read-only inputs).

Collects captured ideas from:
  - research/freebuff_runs/queue/queue.json (1054 idea specs)
  - research/freebuff_runs/MASTER_FINDINGS.md (1575 sections)
  - research/freebuff_runs top-level *.md / *.json reports
  - other research lane REPORT.md files
  - research/NEGATIVE_RESULTS.md
Writes compact CSV + JSON backing files inside research/freebuff_runs/master_audit_work/.
No production code, protected DBs, or live processes are touched.
"""
import os, re, json, glob, csv, datetime
from collections import Counter, defaultdict

ROOT = '/workspace/master-betting'
FB = os.path.join(ROOT, 'research/freebuff_runs')
WORK = os.path.join(FB, 'master_audit_work')
os.makedirs(WORK, exist_ok=True)

STUDY_RE = re.compile(r'\b((?:FBQ|SLQ|XRES|GH|ESS|EXT|SCOUT|XRES-LIVE)[-_]?[A-Za-z0-9-]*?)\b')


def norm_study_id(s):
    if not s:
        return None
    s = s.strip().upper().replace('_', '-')
    m = re.match(r'^(FBQ|SLQ|XRES-LIVE|XRES|GH|ESS|EXT|SCOUT)-?0*(\d+(?:-\d+)?)', s)
    if m:
        pref, num = m.group(1), m.group(2)
        if pref == 'XRES-LIVE':
            return s
        return f"{pref}-{num}"
    return s


def read_head(path, n=200000):
    try:
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            return f.read(n)
    except Exception:
        return ''


def extract_verdict_from_text(txt):
    """Find first verdict-like phrase in a report head."""
    if not txt:
        return None
    # direct forms: Verdict: ... / **Verdict: ...** / - **Verdict:** ...
    for pat in [r'\*\*Verdict:?\*\*\s*:?\s*([^\n]{0,240})',
                r'\*\*Verdict\s*:\s*([^\n]{0,240})',
                r'Verdict:\s*\*{0,2}\s*([^\n]{0,240})',
                r'Verdict\s*[:=]\s*([^\n]{0,240})',
                r'#+\s*Verdict[^\n]*\n+([^\n]{0,240})']:
        m = re.search(pat, txt, re.I)
        if m:
            v = re.sub(r'^\*+|\*+$', '', m.group(1)).strip()
            v = re.sub(r'\s+', ' ', v)
            if v:
                return v[:240]
    # top line mentions no edge / EDGE
    for line in txt.splitlines()[:40]:
        if re.search(r'\b(EDGE|NO EDGE|DEPLOYABLE|INCONCLUSIVE|REJECTED|RETRACTED|KILLED)\b', line, re.I):
            return re.sub(r'\s+', ' ', line.strip())[:240]
    return None


def classify_verdict(v):
    """Map raw verdict text to the 3 required tags + a detail label."""
    if not v:
        return 'UNTESTED_HIGH_LEVERAGE', 'no verdict'
    u = re.sub(r'\s+', ' ', v.upper())
    inc = ['NOT EVALUABLE', 'NO DATA', 'INCONCLUSIVE', 'TOO SHORT', 'INSUFFICIENT',
           'NEEDS_FORWARD_DATA', 'PENDING', 'HOLD', 'MIXED/LOW-CONFIDENCE', 'NOT ESTIMABLE',
           'INCOMPLETE / SMOKE-ONLY']
    neg = ['NO EDGE', 'NO DEPLOYABLE', 'NO CERTIFIED', 'NO ROI EDGE', 'NO VERIFIED',
           'NO FILTER', 'NO POSITIVE', 'NO-GO', 'REJECTED', 'DEAD', 'LUCK', 'KILLED',
           'RETRACTED', 'DO NOT WIRE', 'FAILED', 'NEGATIVE', 'COUNTERARGUMENT_CONFIRMED',
           'COUNTERARGUMENT SUPPORTED', 'NO CERTIFIED AFTER-FEE EDGE', 'DIAGNOSTIC WATCH',
           'NO STANDALONE EDGE', 'NO EXECUTABLE', 'EDGE=FALSE', 'EDGE GATE FALSE',
           'NO STANDALONE BETTING EDGE', 'EDGE CELLS (POSITIVE POST-FEE ROI, DATE CI>0, BH Q<=0.05): []',
           'ZERO EDGE', 'NOT SUPPORTED', 'NO TRADING EDGE', 'NO DEPLOYABLE EDGE']
    if any(k in u for k in inc):
        return 'UNTESTED_HIGH_LEVERAGE', 'inconclusive/data-gap'
    if any(k in u for k in neg) or re.search(r'\bKILL\b', u):
        return 'TESTED_DEAD_END', 'negative/retracted'
    positive_edge = bool(re.search(r'(^|[^A-Z])EDGE(?:\s*[+/=]|\s*TRUE|[\*\s\-\(:]*$)', u)) or 'PROMOTE' in u
    if positive_edge:
        return 'UNTESTED_HIGH_LEVERAGE', 'claimed-positive-needs-redteam'
    if 'DEPLOYABLE FIX' in u:
        return 'TESTED_DEAD_END', 'deployable_fix_non_edge'
    return 'TESTED_DEAD_END', 'unclassified-negative'


def family_of(title, domain=''):
    text = f"{title} {domain}".lower()
    rules = [
        ('execution_rfq_maker_microstructure', ['rfq', 'maker', 'passive', 'fill', 'haircut', 'adverse', 'slippage', 'orderbook', 'microprice', 'spread cost', 'taker', 'fee cliff', 'cashout', 'cash-out', 'hedge', 'execution', 'liquidity']),
        ('correlation_parlay_tickets', ['parlay', 'combo', 'sgp', 'correlat', 'copula', 'stack', 'ticket', 'parlay_ladder', 'leg count', 'hedge', 'dabble', 'rollover']),
        ('1q_1h_period_markets', ['1q', '1h', 'first half', 'first quarter', 'period', 'halftime', 'half total', '2h', '2nd half']),
        ('bankroll_kelly_compounding', ['kelly', 'bankroll', 'compounding', '10->1m', '10 to 1m', 'stake', 'portfolio', 'drawdown', 'wealth', 'capital']),
        ('calibration_probability_models', ['calibrat', 'venn', 'brier', 'logit', 'log-loss', 'temperature', 'isotonic', 'beta', 'conformal', 'empirical-bayes', 'dispersion', 'skellam', 'poisson', 'nb2', 'distribution', 'hazard', 'pmf', 'bayesian', 'probabilistic']),
        ('ml_feature_models', ['gbdt', 'catboost', 'lightgbm', 'xgboost', 'mlp', 'resnet', 'neural', 'ridge', 'ensemble', 'feature', 'model', 'residual']),
        ('environment_injury_schedule', ['injur', 'lineup', 'availability', 'rest', 'back-to-back', 'b2b', 'travel', 'altitude', 'schedule', 'weather', 'wind', 'goalie', 'referee', 'umpire', 'coach', 'blowout', 'garbage', 'fatigue', 'circadian', 'density']),
        ('in_game_live_markets', ['live', 'in-game', 'in game', 'second half', '2h', 'half', 'cashout', 'middle corridor', 'halftime']),
        ('prop_markets_alt_lines', ['prop', 'alt', 'over', 'under', 'no leg', 'yes leg', 'points', 'rebounds', 'assists', 'threes', 'shots', 'yards', 'reception', 'strikeout', 'ladder', 'rung', 'high-price', 'longshot']),
        ('game_lines_spread_total', ['spread', 'moneyline', 'ml ', 'total', 'team total', 'puckline', 'runline', 'f5', 'first five']),
        ('longshot_right_tail', ['right-tail', 'right tail', 'ceiling', 'longshot', 'breakout', 'explosive', 'tail']),
    ]
    for fam, kws in rules:
        if any(k in text for k in kws):
            return fam
    return 'other_research'


def main():
    records = {}

    def upsert(rid, **kw):
        if not rid:
            return
        rid = norm_study_id(rid)
        r = records.get(rid)
        if r is None:
            r = {'id': rid, 'title': '', 'sources': [], 'verdict_raw': '', 'tag': '',
                 'tag_detail': '', 'domain': '', 'pillar': '', 'status': '', 'path': '',
                 'oos_metric': '', 'date': '', 'family': 'other_research'}
            records[rid] = r
        for k, v in kw.items():
            if v in (None, ''):
                continue
            if k == 'sources':
                for sv in (v if isinstance(v, list) else [v]):
                    if sv not in r['sources']:
                        r['sources'].append(sv)
            elif k == 'verdict_raw':
                # keep the newest non-empty verdict (later source overrides)
                if v:
                    r['verdict_raw'] = v
                    r['tag'], r['tag_detail'] = classify_verdict(v)
            elif k == 'title':
                if not r['title']:
                    r['title'] = v
            else:
                r[k] = v

    # 1) queue.json
    q = json.load(open(os.path.join(FB, 'queue/queue.json')))
    qitems = q.get('items', [])
    for it in qitems:
        rid = it.get('id')
        v = it.get('verdict') or ''
        upsert(rid, title=it.get('title') or '', domain=it.get('domain') or '',
               pillar=it.get('pillar') or '', status=it.get('status') or '',
               oos_metric=it.get('oos_metric') or '', sources=['queue.json'],
               path=it.get('output_report') or it.get('output_json') or it.get('prompt_file') or '',
               date=(it.get('created_at') or it.get('created_pt') or '')[:10])
        if v:
            upsert(rid, verdict_raw=v)

    # 2) MASTER_FINDINGS.md sections (append-only; last occurrence wins)
    mf = read_head(os.path.join(FB, 'MASTER_FINDINGS.md'), 5_000_000)
    secs = re.split(r'\n(?=## )', mf)
    for s in secs:
        if not s.startswith('## '):
            continue
        head = s.split('\n', 1)[0]
        m = study_id_from_heading(head)
        if not m:
            continue
        v = extract_verdict_from_text(s[:6000])
        title = re.sub(r'^##\s+', '', head).strip()
        # if heading flags retraction, make that the verdict
        if re.search(r'RETRACT|KILLED|DOWNGRADED|SUPERSEDED', head, re.I):
            v = 'RETRACTED/KILLED: ' + (v or head)
        upsert(m, title=title[:240], verdict_raw=v or '', sources=['MASTER_FINDINGS.md'])

    # 3) top-level freebuff_runs reports (.md and .json)
    for f in sorted(glob.glob(os.path.join(FB, '*.md'))):
        base = os.path.basename(f)
        if base.startswith('MASTER_FINDINGS') or base in ('CHECKLIST.md', 'HARNESS_CONTRACT.md'):
            continue
        rid = study_id_from_filename(base)
        if not rid:
            continue
        head = read_head(f, 60000)
        first = head.splitlines()[0] if head else ''
        title = re.sub(r'^#+\s*', '', first).strip()[:200]
        v = extract_verdict_from_text(head[:12000])
        upsert(rid, title=title or base, verdict_raw=v or '', sources=['freebuff_reports.md'],
               path=os.path.relpath(f, ROOT))

    for f in sorted(glob.glob(os.path.join(FB, '*.json'))):
        base = os.path.basename(f)
        rid = study_id_from_filename(base)
        if not rid:
            continue
        v = None
        title = ''
        try:
            if os.path.getsize(f) > 25_000_000:
                raise ValueError('too big')
            d = json.load(open(f))
            if isinstance(d, dict):
                title = str(d.get('title') or d.get('study') or '')[:200]
                vv = None
                for k in ('verdict', 'final_verdict', 'decision', 'conclusion'):
                    if k in d:
                        vv = d[k]
                        break
                if isinstance(vv, dict):
                    vv = vv.get('label') or vv.get('verdict')
                if isinstance(vv, str):
                    v = vv
                if not v:
                    # nested primary verdict fields
                    for k in ('gates', 'verdict_detail'):
                        if isinstance(d.get(k), str):
                            v = d[k]
                            break
        except Exception:
            pass
        if v or title:
            upsert(rid, verdict_raw=(v or '')[:240], sources=['freebuff_reports.json'],
                   path=os.path.relpath(f, ROOT), title=title)

    # 4) other research lane REPORT.md files (max depth 5, skip freebuff_runs/data)
    lane_reports = []
    for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, 'research')):
        rel = os.path.relpath(dirpath, ROOT)
        depth = rel.count(os.sep)
        if 'freebuff_runs' in rel or depth > 5:
            dirnames[:] = []
            continue
        if os.path.basename(dirpath) in ('data', 'node_modules', '__pycache__'):
            dirnames[:] = []
            continue
        for fn in filenames:
            if fn.lower() == 'report.md':
                lane_reports.append(os.path.join(dirpath, fn))
    for f in lane_reports:
        rel = os.path.relpath(f, ROOT)
        head = read_head(f, 12000)
        v = extract_verdict_from_text(head)
        if not v:
            continue
        rid = 'LANE:' + os.path.dirname(rel).replace('research/', '').replace('/', ':')
        title = re.sub(r'^#+\s*', '', head.splitlines()[0]).strip()[:200] if head else rel
        upsert(rid, title=title, verdict_raw=v, sources=['lane_REPORT.md'], path=rel)

    # 5) NEGATIVE_RESULTS.md table
    neg_count = 0
    neg_rows = []
    neg_path = os.path.join(ROOT, 'research/NEGATIVE_RESULTS.md')
    if os.path.exists(neg_path):
        for line in open(neg_path, encoding='utf-8', errors='ignore'):
            if not line.startswith('|'):
                continue
            parts = [p.strip() for p in line.strip().strip('|').split('|')]
            if len(parts) < 5 or parts[0] in ('Date', '---') or set(parts[0]) <= set('-: '):
                continue
            neg_count += 1
            neg_rows.append(parts[:5])

    # Fill defaults / infer dates
    for rid, r in records.items():
        if not r['tag']:
            r['tag'], r['tag_detail'] = classify_verdict(r['verdict_raw'])
        if not r['family'] or r['family'] == 'other_research':
            r['family'] = family_of(r['title'], r['domain'])
        if not r['date']:
            m = re.search(r'(20\d\d-\d\d-\d\d)', r['verdict_raw'] + ' ' + r['path'])
            r['date'] = m.group(1) if m else ''

    # Output compact CSV + JSON of all idea records
    rows = sorted(records.values(), key=lambda x: x['id'])
    fields = ['id', 'tag', 'tag_detail', 'family', 'title', 'verdict_raw', 'domain', 'pillar',
              'status', 'oos_metric', 'date', 'sources', 'path']
    with open(os.path.join(WORK, 'all_ideas.csv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            out = {k: r.get(k, '') for k in fields}
            out['sources'] = ';'.join(r.get('sources', []))
            w.writerow(out)
    with open(os.path.join(WORK, 'all_ideas.json'), 'w') as fh:
        json.dump(rows, fh)

    tags = Counter(r['tag'] for r in rows)
    fams = Counter(r['family'] for r in rows)
    dead_fams = Counter(r['family'] for r in rows if r['tag'] == 'TESTED_DEAD_END')
    untested = [r for r in rows if r['tag'] == 'UNTESTED_HIGH_LEVERAGE']
    claimed = [r for r in rows if r['tag_detail'] == 'claimed-positive-needs-redteam']
    summary = {
        'generated_utc': datetime.datetime.utcnow().isoformat() + 'Z',
        'n_queue_items': len(qitems),
        'n_master_findings_sections': len([s for s in secs if s.startswith('## ')]),
        'n_lane_report_md': len(lane_reports),
        'n_negative_results_rows': neg_count,
        'n_unique_idea_records': len(rows),
        'tags': dict(tags),
        'families': dict(fams.most_common()),
        'dead_families': dict(dead_fams.most_common()),
        'n_claimed_positive_needs_redteam': len(claimed),
        'claimed_positive_ids': [r['id'] for r in claimed][:80],
        'n_untested_records': len(untested),
    }
    with open(os.path.join(WORK, 'inventory_summary.json'), 'w') as fh:
        json.dump(summary, fh, indent=2)
    print(json.dumps(summary, indent=2)[:4000])


def study_id_from_heading(head):
    # Prefer explicit id after ##
    m = re.search(r'^##\s+(?:[A-Za-z0-9_\-\.]*?\s*)?\b((?:FBQ|SLQ|XRES|GH|ESS|EXT|SCOUT)-?[0-9]{1,4}(?:-[0-9]+)?)\b', head)
    if m:
        return norm_study_id(m.group(1))
    m = re.search(r'\b((?:FBQ|SLQ|XRES|GH|ESS|EXT|SCOUT)-[0-9]{1,4})\b', head)
    if m:
        return norm_study_id(m.group(1))
    # generic heading -> slug id
    slug = re.sub(r'[^A-Za-z0-9]+', '-', head.replace('##', '').strip()).strip('-')[:70]
    return 'MF:' + slug if slug else None


def study_id_from_filename(base):
    m = re.match(r'^(fbq[x]?|slq|gh|xres|ess|ext|disc)[_\-]?0*(\d{1,4})', base, re.I)
    if not m:
        # w1_d27.. w6.. full_season.. etc -> use stem slug
        stem = re.sub(r'\.(md|json)$', '', base)
        stem = re.sub(r'[^A-Za-z0-9]+', '-', stem).strip('-')
        return 'STUDY:' + stem[:80]
    pref = m.group(1).upper().replace('FBQX', 'FBQ')
    num = m.group(2)
    if pref == 'XRES':
        return f'XRES-{num}'
    return f'{pref}-{num}'


if __name__ == '__main__':
    main()
