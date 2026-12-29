"""Bounded offline comparisons, each case in a fresh memory-capped child.

Run: python3 -m research.lean.benchmark --output NEW.json
No application/recorder entry point, HTTP, live ledger writes or signals.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def child(case):
    # Bound only OUR disposable benchmark. BLAS threads are capped by the parent.
    # Arrow reserves virtual allocator arenas far larger than physical memory.
    # The parent enforces an actual RSS ceiling; this limits virtual space only.
    resource.setrlimit(resource.RLIMIT_AS, (4096*1024**2,4096*1024**2))
    result = dict(case=case)
    digest = hashlib.sha256()
    if case.startswith('sqlite_'):
        from .sqlite import sqlite_batches, read_connection
        query = 'SELECT * FROM kalshi_ladder_snapshot ORDER BY id LIMIT 12000'
        if case.endswith('eager'):
            with closing(read_connection(ROOT/'data/snapshots.db')) as conn:
                rows = [dict(r) for r in conn.execute(query)]
            batches = [rows]
        else:
            batches = sqlite_batches(ROOT/'data/snapshots.db',query,batch_size=128)
        n = 0
        for batch in batches:
            for row in batch:
                digest.update(json.dumps(dict(row),separators=(',',':')).encode())
                n += 1
        result['rows'] = n
    elif case.startswith('parquet_'):
        import pandas as pd
        from .frames import parquet_batches
        path = ROOT/'data/cbb/player_box_2026.parquet'
        columns = ['game_id','athlete_id','minutes','points','rebounds','assists','three_point_field_goals_made']
        if case.endswith('eager'):
            raw = pd.read_parquet(path)
            batches = [raw[columns]]
            result['full_frame_bytes'] = int(raw.memory_usage(deep=True).sum())
        else:
            batches = parquet_batches(path,columns=columns,batch_size=2048)
        n = 0; largest = 0
        for frame in batches:
            digest.update(pd.util.hash_pandas_object(frame,index=False).values.tobytes())
            n += len(frame); largest = max(largest,int(frame.memory_usage(deep=True).sum()))
        result.update(rows=n, largest_batch_bytes=largest)
    elif case.startswith('bootstrap_'):
        import numpy as np
        from .bootstrap import bootstrap_means
        values = np.random.default_rng(91).normal(size=10000)
        if case.endswith('eager'):
            rng = np.random.default_rng(4401)
            means = values[rng.integers(0,len(values),(2000,len(values)))].mean(1)
        else:
            means = bootstrap_means(values,batch_size=16)
        digest.update(means.tobytes())
        result.update(rows=len(values),reps=len(means),ci95=np.quantile(means,[.025,.975]).tolist())
    elif case.startswith('props_'):
        import pandas as pd
        from .frames import file_sha256, new_artifact
        scratch = ROOT/'data/raw/lean/memtrim_round_1'
        scratch.mkdir(parents=True,exist_ok=True)
        source = scratch/'props_input_4096.parquet'
        if case == 'props_prepare':
            original = ROOT/'research/overnight_nov3/props_round_1/evidence/input_boxes.jsonl.gz'
            if not source.exists():
                panel = pd.read_json(original,lines=True,convert_dates=False,nrows=4096,
                                     dtype={'gid':str,'pid':str,'date':str})
                with new_artifact(source) as partial:
                    panel.to_parquet(partial,index=False)
            result.update(rows=len(pd.read_parquet(source)),input_sha256=file_sha256(source))
        else:
            from models.props_round_1.core import build_features
            from .props import feature_days, feature_schema
            panel = pd.read_parquet(source)
            result['input_sha256'] = file_sha256(source)
            if case.endswith('eager'):
                records,states = build_features(panel)
                batches = [pd.DataFrame(records)]
            else:
                batches = feature_days(panel)
            n = 0; largest = 0
            for frame in batches:
                largest = max(largest,int(frame.memory_usage(deep=True).sum()))
                schema = feature_schema()
                frame = frame.reindex(columns=sorted(schema.names))
                text = {field.name for field in schema if str(field.type)=='string'}
                # Normalize per-batch nullable pandas dtypes only, never round
                # a numeric value. Core feature/State parity has a separate test.
                for name in sorted(frame.columns):
                    col = frame[name]
                    if name not in text:
                        frame[name] = pd.to_numeric(col).astype('float64')
                    else:
                        frame[name] = col.fillna('<NULL>').astype(str)
                digest.update(pd.util.hash_pandas_object(frame[sorted(frame.columns)],index=False).values.tobytes())
                n += len(frame)
            result.update(rows=n,largest_batch_bytes=largest)
    elif case.startswith('labels_'):
        from collections import defaultdict
        from .store import GameRecords
        import tempfile
        def records():
            for i in range(40000):
                yield dict(sport='nba',gid=str(i//40),pid=str(i%40),name=f'Player {i%40}',
                    team='A' if i%40<20 else 'B',date='2025-10-01',opportunity=20.+i%20,
                    starter=i%2==0,position='G',stats={k:i/10 for k in ('points','rebounds','assists','threes')})
        if case.endswith('eager'):
            raw = list(records()); labels = defaultdict(list)
            for row in raw:
                labels[row['sport'],row['gid']].append(row)
            lookup = lambda gid: labels['nba',gid]
        else:
            scratch = ROOT/'data/raw/lean/memtrim_round_1'
            scratch.mkdir(parents=True,exist_ok=True)
            folder = Path(tempfile.mkdtemp(prefix='labels_',dir=scratch))
            store = GameRecords.build(records(),folder/'labels.sqlite',metadata={'synthetic':True})
            lookup = lambda gid:store.for_game('nba',gid)
        for gid in map(str,range(1000)):
            for row in lookup(gid):
                digest.update(json.dumps(row,separators=(',',':')).encode())
        result.update(rows=40000,games=1000,synthetic=True)
    elif case.startswith('http_'):
        from scripts.capture_game_lines import Fetcher, BASE
        import tempfile
        # Scratch responses remain inside the round's evidence; never touch raw archives.
        scratch = ROOT/'data/raw/lean/memtrim_round_1'
        scratch.mkdir(parents=True,exist_ok=True)
        folder = Path(tempfile.mkdtemp(prefix=case+'_',dir=scratch))
        payload = json.dumps({'events':[{'id':str(i),'stats':list(range(200))} for i in range(100)]}).encode()
        class Response:
            content = payload
            def raise_for_status(self):
                pass
        class Session:
            def get(self,*args,**kwargs):
                return Response()
        fetch = Fetcher(folder); fetch.session = Session()
        old = {}
        for i in range(160):
            url = BASE+'basketball/nba/summary?event='+str(i)
            data,receipt = fetch.get(url)
            digest.update(json.dumps(data,separators=(',',':')).encode())
            if case.endswith('eager'):
                old[url] = (i,data,receipt)
        result.update(rows=160,body_bytes=len(payload),retained_entries=len(old or fetch.recent))
    else:
        raise ValueError(case)
    result.update(sha256=digest.hexdigest(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(result))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path)
    p.add_argument('--case')
    p.add_argument('--families',nargs='+',choices=['sqlite','parquet','bootstrap','http','props','labels'],
                   default=['sqlite','parquet','bootstrap','http'])
    args = p.parse_args()
    if args.case:
        child(args.case); return
    if not args.output:
        p.error('--output required')
    from .frames import require_memory
    require_memory()
    env = dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    results = []
    if 'props' in args.families:
        subprocess.run([sys.executable,'-m','research.lean.benchmark','--case','props_prepare'],
            cwd=ROOT,env=env,check=True,capture_output=True,text=True,timeout=60)
    for family in args.families:
        pair = []
        for mode in ('eager','lean'):
            require_memory()
            with subprocess.Popen([sys.executable,'-m','research.lean.benchmark','--case',family+'_'+mode],
                    cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) as proc:
                deadline = time.monotonic()+120
                while True:
                    try:
                        stdout,stderr = proc.communicate(timeout=.25)
                        break
                    except subprocess.TimeoutExpired:
                        status = Path(f'/proc/{proc.pid}/status').read_text()
                        rss = next((int(l.split()[1]) for l in status.splitlines() if l.startswith('VmRSS:')),0)
                        if rss > 1400*1024 or time.monotonic()>deadline:
                            proc.terminate()  # Only our own disposable benchmark.
                            proc.communicate()
                            raise RuntimeError(f'{family}/{mode}: benchmark memory/time cap exceeded')
                if proc.returncode:
                    raise RuntimeError(f'{family}/{mode}: {stderr[-3000:]}')
            item = json.loads(stdout.strip().splitlines()[-1]); pair.append(item)
            print(item['case'],f"peak {item['peak_rss_kib']/1024:.1f} MiB",flush=True)
        if pair[0]['sha256'] != pair[1]['sha256'] or pair[0]['rows'] != pair[1]['rows']:
            raise AssertionError(f'{family}: output mismatch')
        results.append(dict(family=family,exact_output_match=True,
            saved_peak_mib=(pair[0]['peak_rss_kib']-pair[1]['peak_rss_kib'])/1024,cases=pair))
    with args.output.open('x') as stream:
        json.dump(results,stream,indent=2); stream.write('\n')


if __name__ == '__main__':
    main()
