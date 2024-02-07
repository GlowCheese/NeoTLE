import sqlite3
from constants import AUTHOR_DB
from collections import namedtuple


def namedtuple_factory(cursor, row):
    """Returns sqlite rows as named tuples."""
    fields = [col[0] for col in cursor.description if col[0].isidentifier()]
    Row = namedtuple("Row", fields)
    return Row(*row)


class AuthorDb:
    conn = sqlite3.connect(AUTHOR_DB)
    conn.row_factory = namedtuple_factory
    conn.execute("""
        CREATE TABLE IF NOT EXISTS author_by (
            contest_id INTEGER PRIMARY KEY,
            handles    TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS author_of (
            handle      TEXT PRIMARY KEY,
            contest_ids TEXT
        )
    """)

    @staticmethod
    def get_authors(contest_id: int) -> list[str] | None:
        cursor = AuthorDb.conn.execute("""
            SELECT handles FROM author_by
            WHERE contest_id = ?
        """, (contest_id,))
        if row := cursor.fetchone():
            return row.handles.split(';')
        return None
    
    @staticmethod
    def get_contests(handle: str) -> list[int] | None:
        cursor = AuthorDb.conn.execute("""
            SELECT contest_ids FROM author_of
            WHERE handle = ?
        """, (handle,))
        if row := cursor.fetchone():
            return list(map(int, row.contest_ids.split(';')))
        return None
    
    @staticmethod
    def is_author_of(handle: str, contest_id: int) -> bool | None:
        if handles := AuthorDb.get_authors(contest_id):
            return handle in handles
        return None
    
    @staticmethod
    def new_entry(contest_id: int, handles: list[str]):
        AuthorDb.conn.execute("""
            INSERT INTO author_by (contest_id, handles)
            VALUES (?, ?)
        """, (contest_id, ';'.join(handles)))
        for handle in handles:
            if contest_ids := AuthorDb.get_contests(handle):
                contest_ids.append(contest_id)
                contest_ids = list(map(str, contest_ids))
                AuthorDb.conn.execute("""
                    UPDATE author_of
                    SET contest_ids = ?
                    WHERE handle = ?
                """, (';'.join(contest_ids), handle))
            else:
                AuthorDb.conn.execute("""
                    INSERT INTO author_of (handle, contest_ids)
                    VALUES (?, ?)
                """, (handle, str(contest_id)))
        AuthorDb.conn.commit()
        