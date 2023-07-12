import psycopg2
import logging
from typing import Optional
import util.cf_api as cf_api
from util.errors import *
from util.components import User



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
    remove_handle(user_id)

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


def remove_handle(user_id):
    handle = fetch_handle(user_id)
    if handle is None: return

    query = '''
        DELETE FROM user_profile
        WHERE user_id = %s
    '''
    cursor.execute(query, (str(user_id),))

    query = '''
        DELETE FROM cf_user_profile
        WHERE handle = %s
    '''
    cursor.execute(query, (handle,))
    

def fetch_handle(user_id) -> Optional[str]:
    query = '''
        SELECT handle FROM user_profile
        WHERE user_id = %s
    '''

    cursor.execute(query, (str(user_id),))
    handle = cursor.fetchone()
    return handle[0] if handle else None


def fetch_user(handle) -> Optional[User]:
    query = '''
        SELECT * from cf_user_profile
        WHERE handle = %s
    '''
    cursor.execute(query, (handle,))

    profile = cursor.fetchone()
    if not profile: return None
    
    return User(profile[0], profile[1], profile[2], profile[3], profile[4],
                profile[5], profile[6], profile[7], profile[8], profile[9],
                profile[10], profile[11], profile[12])