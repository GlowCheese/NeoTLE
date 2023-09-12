import psycopg2
import logging

from typing import Optional
from util.cache import userdat
from util.components import User
from disnake.ext import commands

logger = logging.getLogger(__name__)



class Database():
    def __init__(self) -> None:
        self.conn = psycopg2.connect(
            database="userdb",
            user="postgres",
            password = "13022004"
        )
        self.conn.autocommit = True
        self.cursor = self.conn.cursor()

        #------------------#
        # initialize table #
        #------------------#
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_profile (
                user_id TEXT,
                handle  TEXT
            )
        ''')
        self.cursor.execute('''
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

    def __del__(self):
        self.conn.close()



db: Database
def init():
    #---------------------#
    # connect to postgres #
    #---------------------#
    conn = psycopg2.connect(
        database="postgres",
        user="postgres",
        password="13022004"
    )
    conn.autocommit = True
    cursor = conn.cursor()

    #------------------------#
    # create database userdb #
    #------------------------#
    cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = 'userdb'")
    exists = cursor.fetchone()
    if exists:
        logger.info("Creating userdb: skipped.")
    else:
        cursor.execute("CREATE DATABASE userdb")
        logger.info("Creating userdb: success!")

    global db
    db = Database()

    

#-----------------------#
# main methods go there #
#-----------------------#
    
def remove_handle(handle: str):
    query = '''
        DELETE FROM user_profile
        WHERE handle = %s
    '''
    db.cursor.execute(query, (handle,))

    query = '''
        DELETE FROM cf_user_profile
        WHERE handle = %s
    '''
    db.cursor.execute(query, (handle,))

    cfuser = userdat.get(handle=handle)
    if cfuser: userdat.users.remove(cfuser[0])
    

def fetch_handle(user_id: int) -> Optional[str]:
    query = '''
        SELECT handle FROM user_profile
        WHERE user_id = %s
    '''

    db.cursor.execute(query, (str(user_id),))
    handle = db.cursor.fetchone()
    return handle[0] if handle else None


def set_handle(user_id: int, user: User):
    handle = fetch_handle(user_id=user_id)
    if handle: remove_handle(handle=handle)

    query = '''
        INSERT INTO user_profile (user_id, handle)
        VALUES (%s, %s)
    '''
    db.cursor.execute(query, (str(user_id), user.handle))

    query = '''
        INSERT INTO cf_user_profile
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    '''
    db.cursor.execute(query, (user.handle, user.firstName, user.lastName, user.country,
                        user.city, user.organization, user.contribution,
                        user.rating, user.maxRating, user.lastOnlineTimeSeconds,
                        user.registrationTimeSeconds, user.friendOfCount, user.titlePhoto))
    
    userdat.users.append(user)


def fetchall() -> list[User]:
    db.cursor.execute('SELECT * from cf_user_profile')

    tmp = db.cursor.fetchall()
    return [User(x[0], x[1], x[2], x[3], x[4], x[5], x[6], x[7],
                x[8], x[9], x[10], x[11], x[12]) for x in tmp]


def fetchall_pairs() -> list[tuple[int, str]]:
    db.cursor.execute('SELECT * from user_profile')

    tmp = db.cursor.fetchall()
    return [(int(x[0]), x[1]) for x in tmp]