"""Lazy pandas/Arrow helpers. Numeric narrowing is strictly lossless by default."""
from contextlib import contextmanager
from pathlib import Path
import fcntl
import hashlib
import os
import uuid


def file_sha256(path, block_bytes=1024*1024):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while block := stream.read(block_bytes):
            digest.update(block)
    return digest.hexdigest()


def available_mib():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            return int(line.split()[1])/1024
    raise RuntimeError('MemAvailable unavailable; check free -m before proceeding')


def require_memory(min_available_mib=2048):
    if available_mib() < min_available_mib:
        raise MemoryError('Less than 2 GiB available; defer a heavy job or use a smaller batch')


@contextmanager
def new_artifact(path):
    """Publish a complete NEW file under a writer lock; never replace an artifact.

    Interrupted .partial files remain for inspection. No input/data is deleted.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with Path(str(path)+'.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if path.exists():
            raise FileExistsError(path)
        partial = path.with_name(path.name+'.'+uuid.uuid4().hex+'.partial')
        yield partial
        os.rename(partial, path)


def parquet_batches(path, *, columns, filters=None, batch_size=4096):
    """Yield pruned pandas frames. Arrow evaluates filters before pandas allocation.

    filters is a pyarrow.dataset expression (e.g. ds.field('date') >= '2026-01-01').
    A dataset scanner avoids reading every column/row group into RAM first.
    """
    import pyarrow as pa
    import pyarrow.dataset as ds
    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    if not columns or batch_size < 1:
        raise ValueError('explicit columns and a positive batch_size required')
    scanner = ds.dataset(path, format='parquet').scanner(
        columns=list(columns), filter=filters, batch_size=batch_size,
        use_threads=False, batch_readahead=1, fragment_readahead=1)
    for batch in scanner.to_batches():
        yield batch.to_pandas()


def write_parquet_batches(frames, target, *, schema=None):
    """Write bounded batches without concat. Supply schema for mixed/null batches.

    Indexes are deliberately omitted: row order and column values are preserved.
    Training code must select date ranges from this file, not concatenate it all.
    """
    import pyarrow as pa
    import pyarrow.parquet as pq
    with new_artifact(target) as partial:
        writer = None
        try:
            for frame in frames:
                if schema is not None:
                    extras = set(frame.columns)-set(schema.names)
                    if extras:
                        raise ValueError(f'columns absent from explicit schema: {sorted(extras)}')
                    frame = frame.reindex(columns=schema.names)
                table = pa.Table.from_pandas(frame, schema=schema, preserve_index=False)
                if writer is None:
                    writer = pq.ParquetWriter(partial, table.schema, compression='zstd')
                writer.write_table(table)
            if writer is None:
                if schema is None:
                    raise ValueError('empty input needs an explicit schema')
                writer = pq.ParquetWriter(partial, schema, compression='zstd')
        finally:
            if writer is not None:
                writer.close()
    return Path(target)


def pickle_to_parquet(source, target, *, columns):
    """One-time trusted-pickle conversion; later readers can prune on disk.

    Pickle cannot be column-pruned during deserialization. Run one conversion
    per fresh process and check its peak RSS. Existing source files stay intact.
    The source hash is embedded for an explicit version/invalidation check.
    """
    import pandas as pd
    import pyarrow as pa
    import pyarrow.parquet as pq
    require_memory()
    before = file_sha256(source)
    with new_artifact(target) as partial:
        frame = pd.read_pickle(source).loc[:, list(columns)]
        table = pa.Table.from_pandas(frame)  # Preserve pandas dtypes and index.
        table = table.replace_schema_metadata({**(table.schema.metadata or {}),
            b'lean_source_sha256': before.encode()})
        pq.write_table(table, partial, compression='zstd', row_group_size=4096)
        if file_sha256(source) != before:
            raise RuntimeError('source changed during conversion; partial was not published')
    return Path(target)


def narrow_exact(frame, *, categorical=()):
    """Copy a frame and narrow floats/integers only when every value roundtrips.

    0.1, fitted probabilities, rates, and most minute fractions stay float64.
    Counts/half-lines often roundtrip exactly as float32. No tolerance/rounding.
    Categoricals are opt-in: they can alter groupby category/order behavior.
    """
    import numpy as np
    import pandas as pd
    out = frame.copy()
    for name in out:
        s = out[name]
        if s.dtype == np.dtype('float64'):
            with np.errstate(over='ignore', invalid='ignore'):
                candidate = s.astype('float32')
                back = candidate.astype('float64')
            equal = (s == back) | (s.isna() & back.isna())
            zeros = (s != 0) | (np.signbit(s) == np.signbit(back))
            if bool((equal & zeros).all()):
                out[name] = candidate
        elif pd.api.types.is_integer_dtype(s.dtype):
            out[name] = pd.to_numeric(s, downcast='integer')
    for name in categorical:
        candidate = out[name].astype('category')
        if candidate.memory_usage(deep=True) < out[name].memory_usage(deep=True):
            out[name] = candidate
    return out
