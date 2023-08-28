import psycopg2
import logging
from typing import Optional
import util.cf_api as cf_api
from util.errors import *
from util.components import User
from util.cachedat import userdat



""" ==================================================== """
""" |                 CONNECT DATABASE                 | """
""" ==================================================== """

logger = logging.getLogger(__name__)

conn = psycopg2.connect(
    database="userdb",
    user="postgres",
    password = "13022004"
)
conn.autocommit = True
cursor = conn.cursor()



""" ================================================= """
""" |                 CREATE TABLES                 | """
""" ================================================= """

def init():
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_profile (
            user_id TEXT,
            handle  TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cf_user_profile (
            handle              TEXT,
            first_name          TEXT,
            last_name           TEXT,
            country             TEXT,
            city                TEXT,
            organization        TEXT,
            contribution        INTEGER,
            rating              INTEGER,
            maxRating           INTEGER,
            last_online_time    INTEGER,
            registration_time   INTEGER,
            friend_of_count     INTEGER,
            title_photo         TEXT
        )
    ''')

def close():
    logger.info("Closing connection to userdb...")
    conn.close()



""" ================================================ """
""" |                 MAIN METHODS                 | """
""" ================================================ """

def set_handle(user_id: int, user: User):
    handle = fetch_handle(user_id=user_id)
    if handle: remove_handle(handle=handle)

    query = '''
        INSERT INTO user_profile (user_id, handle)
        VALUES (%s, %s)
    '''
    cursor.execute(query, (str(user_id), user.handle))

    query = '''
        INSERT INTO cf_user_profile
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    '''
    cursor.execute(query, (user.handle, user.firstName, user.lastName, user.country,
                           user.city, user.organization, user.contribution,
                           user.rating, user.maxRating, user.lastOnlineTimeSeconds,
                           user.registrationTimeSeconds, user.friendOfCount, user.titlePhoto))
    
    userdat.users.append(user)
    

def remove_handle(handle: str):
    query = '''
        DELETE FROM user_profile
        WHERE handle = %s
    '''
    cursor.execute(query, (handle,))

    query = '''
        DELETE FROM cf_user_profile
        WHERE handle = %s
    '''
    cursor.execute(query, (handle,))

    cfuser = userdat.get(handle=handle)[0]
    if cfuser: userdat.users.remove(cfuser)
    

def fetch_handle(user_id: int) -> Optional[str]:
    query = '''
        SELECT handle FROM user_profile
        WHERE user_id = %s
    '''

    cursor.execute(query, (str(user_id),))
    handle = cursor.fetchone()
    return handle[0] if handle else None


def fetchall_user() -> list[tuple[int, str]]:
    cursor.execute('SELECT * from user_profile')

    tmp = cursor.fetchall()
    return [(int(x[0]), x[1]) for x in tmp]


def fetchall_cfuser() -> list[User]:
    cursor.execute('SELECT * from cf_user_profile')

    tmp = cursor.fetchall()
    return [User(x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7],
                 x[8], x[9], x[10], x[11], x[12]) for x in tmp]