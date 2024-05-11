import logging

from database import _client, conn

db = _client.collection('users')
logger = logging.getLogger(__name__)


# ------------------- #
#    Create tables    #
# ------------------- #

with conn.cursor() as cursor:
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            userid TEXT PRIMARY KEY,
            handle TEXT UNIQUE
        )
    """)


# ------------------ #
#    Main methods    #
# ------------------ #

def set_handle(userid: int, handle: str):
    with conn.cursor() as cursor:
        cursor.execute("""
            INSERT INTO users
            VALUES (%s, %s)
        """, (str(userid), handle))


def remove_handle(handle: str):
    with conn.cursor() as cursor:
        cursor.execute("""
            DELETE FROM users
            WHERE handle = %s
        """, (handle,))


def fetch_handle(userid: int) -> str | None:
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT handle FROM users
            WHERE userid = %s
        """, (str(userid),))
        return cursor.fetchone()[0]


def retrieve_userid(handle: str) -> int | None:
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT userid FROM users
            WHERE handle = %s
        """, (handle,))
        return int(cursor.fetchone()[0])


def fetchall() -> list[tuple[int, str]]:
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT userid, handle FROM users
        """)
        return [
            (int(row[0]), row[1])
            for row in cursor.fetchall()
        ]
