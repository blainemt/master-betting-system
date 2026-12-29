"""Stdlib schema shared by app migrations and offline discovery."""
SCHEMA='''CREATE TABLE IF NOT EXISTS angles(id INTEGER PRIMARY KEY,tested_at TEXT,league TEXT,market TEXT,angle TEXT,n INTEGER,effect REAL,delta_logloss REAL,ci_lo REAL,ci_hi REAL,p_value REAL,bh_pass INTEGER,holdout_confirmed INTEGER,verdict TEXT,notes TEXT)'''
