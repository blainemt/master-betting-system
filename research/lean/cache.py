"""Bounded cache metadata; HTTP bodies remain in the existing raw disk archive."""
from collections import OrderedDict
from pathlib import Path
import json
import threading


class LRU(OrderedDict):
    """A dict-compatible LRU; eviction only removes in-memory references."""
    def __init__(self, max_entries=16):
        super().__init__()
        if max_entries < 1:
            raise ValueError('max_entries must be positive')
        self.max_entries = max_entries
        self._lock = threading.RLock()

    def __getitem__(self, key):
        with self._lock:
            value = super().__getitem__(key)
            self.move_to_end(key)
            return value

    def get(self, key, default=None):
        with self._lock:
            try:
                return self[key]
            except KeyError:
                return default

    def __setitem__(self, key, value):
        with self._lock:
            super().__setitem__(key, value)
            self.move_to_end(key)
            while len(self) > self.max_entries:
                self.popitem(last=False)


def load_cached_json(path):
    """Decode one archived response; the caller owns its lifetime."""
    with Path(path).open(encoding='utf-8') as stream:
        return json.load(stream)
