import sqlite3
import logging

from database import _client
from constants import REMINDER_DB
from lv0 import namedtuple_factory

logger = logging.getLogger(__name__)


db = _client.collection('reminder')
_conn = sqlite3.connect(REMINDER_DB)
_conn.row_factory = namedtuple_factory
_conn.execute("""
    CREATE TABLE IF NOT EXISTS reminder (
        guild_id   TEXT PRIMARY KEY,
        channel_id TEXT,
        role_id    TEXT,
        before     INTEGER,
        timezone   TEXT
    )
""")


#------------------------------------#
#     Caching data from Firestore    #
#------------------------------------#

# for doc in db.get():
#     data = doc.to_dict()
#     role_id = str(data['role_id']) if data['role_id'] else None
#     _conn.execute("""
#         INSERT OR REPLACE INTO reminder (guild_id, channel_id, role_id, before, timezone)
#         VALUES (?, ?, ?, ?, ?)
#     """, (doc.id, str(data['channel_id']), role_id, data['before'], data['timezone']))
#     _conn.commit()


#----------------------#
#    Main functions    #
#----------------------#

def get(guild_id: int):
    cursor = _conn.execute("""
        SELECT * FROM reminder
        WHERE guild_id = ?
    """, (str(guild_id),))
    if row := cursor.fetchone():
        row = row._asdict()
        row['channel_id'] = int(row['channel_id'])
        if row['role_id']:
            row['role_id'] = int(row['role_id'])
        return namedtuple_factory(cursor, tuple(row.values()))
    return None


def set(guild_id: int, channel_id: int, role_id: int, before: int):
    if row := get(guild_id):
        timezone = row.timezone
    else:
        timezone = 'UTC'
    db.document(str(guild_id)).set({
        'channel_id': channel_id,
        'role_id': role_id,
        'before': before,
        'timezone': timezone
    })
    role_id = str(role_id) if role_id else None
    _conn.execute("""
        INSERT OR REPLACE INTO reminder (guild_id, channel_id, role_id, before, timezone)
        VALUES (?, ?, ?, ?, ?)
    """, (str(guild_id), str(channel_id), role_id, before, timezone))
    _conn.commit()


def update_timezone(guild_id: int, timezone: str):
    db.document(str(guild_id)).update({'timezone': timezone})
    _conn.execute("""
        UPDATE reminder
        SET timezone = ?
        WHERE guild_id = ?
    """, (timezone, str(guild_id)))
    _conn.commit()


def remove(guild_id: int):
    db.document(str(guild_id)).delete()
    _conn.execute("""
        DELETE FROM reminder
        WHERE guild_id = ?
    """, (str(guild_id),))
    _conn.commit()