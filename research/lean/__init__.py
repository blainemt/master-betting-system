"""Small, lazy data-loading helpers; importing this package is stdlib-only."""
from .sqlite import SQLiteRows, sqlite_batches

__all__ = ['SQLiteRows', 'sqlite_batches']
