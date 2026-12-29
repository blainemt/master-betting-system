"""Limit the explicitly requested shadow script to two thread workers."""
import concurrent.futures
_original = concurrent.futures.ThreadPoolExecutor
class _TwoWorkerPool(_original):
    def __init__(self, max_workers=None, *args, **kwargs):
        super().__init__(max_workers=min(max_workers or 2, 2), *args, **kwargs)
concurrent.futures.ThreadPoolExecutor = _TwoWorkerPool
