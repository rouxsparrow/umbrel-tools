"""SQLite storage. Merged items and champions are stored as JSON documents; ingest replaces them in one
transaction, so the app never serves a half-written state."""
import json
import sqlite3
from contextlib import contextmanager

from wr.paths import DB

SCHEMA = """
CREATE TABLE IF NOT EXISTS docs (kind TEXT, slug TEXT, data TEXT, PRIMARY KEY (kind, slug));
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS champ_stats (
    day TEXT, slug TEXT, lane TEXT, position INTEGER, wr REAL, pick REAL, ban REAL,
    PRIMARY KEY (day, slug, lane));
-- official Tencent ranked stats, one row per day, rank bracket (1 Diamond+ .. 4 Legendary), champion and lane
CREATE TABLE IF NOT EXISTS tx_stats (
    day TEXT, bracket TEXT, slug TEXT, lane TEXT, wr REAL, pick REAL, ban REAL, rank INTEGER, tier INTEGER,
    PRIMARY KEY (day, bracket, slug, lane));
-- the China top players of each night, kept so "most used builds" can draw on more players than one night's list
CREATE TABLE IF NOT EXISTS china_snap (
    day TEXT, champ TEXT, grp TEXT, player TEXT, data TEXT, PRIMARY KEY (day, champ, grp, player));
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT, trigger TEXT, started TEXT, finished TEXT,
    status TEXT, summary TEXT, log TEXT);
"""


@contextmanager
def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    try:
        yield con
        con.commit()
    finally:
        con.close()


def get_doc(kind, slug):
    with connect() as con:
        r = con.execute("SELECT data FROM docs WHERE kind=? AND slug=?", (kind, slug)).fetchone()
    return json.loads(r["data"]) if r else None


def get_kv(key, default=None):
    with connect() as con:
        r = con.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
    return json.loads(r["value"]) if r else default


def set_kv(key, value, con=None):
    sql, args = "INSERT OR REPLACE INTO kv (key, value) VALUES (?, ?)", (key, json.dumps(value, ensure_ascii=False))
    if con is not None:
        con.execute(sql, args)
    else:
        with connect() as c:
            c.execute(sql, args)
