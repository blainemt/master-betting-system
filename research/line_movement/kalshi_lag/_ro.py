import sqlite3,sys
def ro(path):
    c=sqlite3.connect(f"file:{path}?mode=ro",uri=True,timeout=30)
    c.execute("PRAGMA query_only=1")
    return c
