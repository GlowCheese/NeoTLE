import atexit
import sqlite3
import logging

from database import _client
from constants import REMINDER_DB


logger = logging.getLogger(__name__)

db = _client.collection('reminder')
_conn = sqlite3.connect(REMINDER_DB, isolation_level=None)
_conn.row_factory = sqlite3.Row
atexit.register(_conn.close)
_conn.execute("""
    CREATE TABLE IF NOT EXISTS reminder (
        guild_id   TEXT PRIMARY KEY,
        channel_id TEXT,
        role_id    TEXT,
        befores    TEXT,
        resources  TEXT,
        timezone   TEXT
    )
""")


# ---------------------------------- #
#     Caching data from Firestore    #
# ---------------------------------- #

for doc in db.get():
    data = doc.to_dict()

    role_id = str(data['role_id']) if data['role_id'] else None

    _conn.execute("""
        INSERT OR REPLACE INTO reminder (
            guild_id, channel_id, role_id,
            befores, resources, timezone
        ) VALUES (?, ?, ?, ?, ?, ?)
    """, (
        doc.id, str(data['channel_id']), role_id,
        data['befores'], data['resources'], data['timezone']
    ))


# -------------------- #
#    Main functions    #
# -------------------- #

def fetchall() -> list[int]:
    cursor = _conn.execute("""
        SELECT guild_id FROM reminder
    """)
    return [int(row['guild_id']) for row in cursor.fetchall()]


def get(guild_id: int):
    cursor = _conn.execute("""
        SELECT * FROM reminder
        WHERE guild_id = ?
    """, (str(guild_id),))
    if row := cursor.fetchone():
        row = dict(row)
        row['guild_id'] = int(row['guild_id'])
        row['channel_id'] = int(row['channel_id'])
        if row['role_id']:
            row['role_id'] = int(row['role_id'])
        row['befores'] = row['befores'].split(';')
        row['befores'] = list(map(int, row['befores']))
        row['resources'] = row['resources'].split(';')
        return row
    return None


def set(guild_id: int, channel_id: int, role_id: int, befores: list[int]):
    if row := get(guild_id):
        timezone = row['timezone']
        resources = row['resources']
    else:
        timezone = "UTC"
        resources = ["codeforces.com"]

    resources = ";".join(resources)
    befores = ";".join(map(str, befores))

    db.document(str(guild_id)).set({
        'channel_id': channel_id,
        'role_id': role_id,
        'befores': befores,
        'timezone': timezone,
        'resources': resources
    })

    role_id = str(role_id) if role_id else None
    _conn.execute("""
        INSERT OR REPLACE INTO reminder (
            guild_id, channel_id, role_id,
            befores, resources, timezone
        ) VALUES (?, ?, ?, ?, ?, ?)
    """, (
        str(guild_id), str(channel_id), role_id,
        befores, resources, timezone
    ))


def update_timezone(guild_id: int, timezone: str):
    db.document(str(guild_id)).update({'timezone': timezone})
    _conn.execute("""
        UPDATE reminder
        SET timezone = ?
        WHERE guild_id = ?
    """, (timezone, str(guild_id)))


def update_resources(guild_id: int, resources: list[str]):
    resources = ";".join(resources)
    db.document(str(guild_id)).update({'resources': resources})
    _conn.execute("""
        UPDATE reminder
        SET resources = ?
        WHERE guild_id = ?
    """, (resources, str(guild_id)))


def remove(guild_id: int):
    db.document(str(guild_id)).delete()
    _conn.execute("""
        DELETE FROM reminder
        WHERE guild_id = ?
    """, (str(guild_id),))
