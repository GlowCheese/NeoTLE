import sqlite3
import atexit
from constants import AUTHOR_DB
from lv0 import namedtuple_factory


_conn = sqlite3.connect(AUTHOR_DB, isolation_level=None)
_conn.row_factory = namedtuple_factory
atexit.register(_conn.close)
_conn.execute("""
    CREATE TABLE IF NOT EXISTS author_by (
        contest_id INTEGER PRIMARY KEY,
        handles    TEXT
    )
""")
_conn.execute("""
    CREATE TABLE IF NOT EXISTS author_of (
        handle      TEXT PRIMARY KEY,
        contest_ids TEXT
    )
""")


def get_authors(contest_id: int) -> list[str] | None:
    cursor = _conn.execute("""
        SELECT handles FROM author_by
        WHERE contest_id = ?
    """, (contest_id,))
    if row := cursor.fetchone():
        res = row.handles.split(';')
        return res if res[0] else []
    return None
    

def get_contests(handle: str) -> list[int] | None:
    cursor = _conn.execute("""
        SELECT contest_ids FROM author_of
        WHERE handle = ?
    """, (handle,))
    if row := cursor.fetchone():
        return list(map(int, row.contest_ids.split(';')))
    return None
    

def is_author_of(handle: str, contest_id: int) -> bool | None:
    if handles := get_authors(contest_id):
        return handle in handles
    return None
    

def new_entry(contest_id: int, handles: list[str]):
    _conn.execute("""
        INSERT INTO author_by (contest_id, handles)
        VALUES (?, ?)
    """, (contest_id, ';'.join(handles)))
    for handle in handles:
        if contest_ids := get_contests(handle):
            contest_ids.append(contest_id)
            contest_ids = list(map(str, contest_ids))
            _conn.execute("""
                UPDATE author_of
                SET contest_ids = ?
                WHERE handle = ?
            """, (';'.join(contest_ids), handle))
        else:
            _conn.execute("""
                INSERT INTO author_of (handle, contest_ids)
                VALUES (?, ?)
            """, (handle, str(contest_id)))
