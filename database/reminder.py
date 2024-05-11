import logging

from database import conn

logger = logging.getLogger(__name__)


# ------------------- #
#    Create tables    #
# ------------------- #

with conn.cursor() as cursor:
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reminder (
            guild_id   TEXT PRIMARY KEY,
            channel_id TEXT,
            role_id    TEXT,
            befores    INTEGER [],
            resources  TEXT [],
            timezone   TEXT
        )
    """)


# -------------------- #
#    Main functions    #
# -------------------- #

def fetchall():
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT guild_id FROM reminder
        """)
        return [int(row[0]) for row in cursor.fetchall()]


def get(guild_id: int):
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT * FROM reminder
            WHERE guild_id = %s
        """, (str(guild_id),))

        if not (row := cursor.fetchone()):
            return None
    
    row = dict(row)
    row['guild_id'] = int(row['guild_id'])
    row['channel_id'] = int(row['channel_id'])
    if row['role_id']:
        row['role_id'] = int(row['role_id'])
    return row


def set(guild_id: int, channel_id: int, role_id: int, befores: list[int]):
    role_id = str(role_id) if role_id else None
    with conn.cursor() as cursor:
        cursor.execute("""
            INSERT INTO reminder
            VALUES (%s, %s, %s, %s, %s, 'UTC')
            ON CONFLICT (guild_id)
            DO UPDATE SET
                channel_id = EXCLUDED.channel_id,
                role_id = EXCLUDED.role_id,
                befores = EXCLUDED.befores,
        """, (
            str(guild_id),
            str(channel_id),
            role_id, befores,
            ["codeforces"]
        ))


def update_timezone(guild_id: int, timezone: str):
    with conn.cursor() as cursor:
        cursor.execute("""
            UPDATE reminder
            SET timezone = %s
            WHERE guild_id = %s
        """, (timezone, str(guild_id)))


def update_resources(guild_id: int, resources: list[str]):
    with conn.cursor() as cursor:
        cursor.execute("""
            UPDATE reminder
            SET resources = %s
            WHERE guild_id = %s
        """, (resources, str(guild_id)))


def remove(guild_id: int):
    with conn.cursor() as cursor:
        cursor.execute("""
            DELETE FROM reminder
            WHERE guild_id = %s
        """, (str(guild_id),))
