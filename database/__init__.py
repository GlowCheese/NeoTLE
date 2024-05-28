import atexit
import logging
import psycopg2
import psycopg2.extras

from disnake.ext import tasks
from psycopg2 import OperationalError

from constants import DATABASE_URL


conn = None
logger = logging.getLogger(__name__)


def connect():
    global conn
    conn = psycopg2.connect(DATABASE_URL)
    conn.set_session(1, False, 1, True)
    conn.cursor_factory = psycopg2.extras.DictCursor


def check_connection():
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except (Exception, OperationalError) as e:
        logger.warning(f"Database connection lost: {e}")
        return False
    

def get_cursor():
    if not check_connection():
        connect()
    return conn.cursor()


connect()
atexit.register(conn.close)
