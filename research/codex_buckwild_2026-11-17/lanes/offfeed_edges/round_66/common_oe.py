import datetime as dt, json, os, sqlite3
HERE = os.path.dirname(os.path.abspath(__file__))
def db():
    c = sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro', uri=True, timeout=15)
    c.execute('PRAGMA query_only=ON')
    return c
