import atexit
import logging
import psycopg2
import psycopg2.extras

from constants import DATABASE_URL


conn = None
logger = logging.getLogger(__name__)


def connect():
    global conn
    conn = psycopg2.connect(DATABASE_URL)
    conn.set_session(1, False, 1, True)
    conn.cursor_factory = psycopg2.extras.DictCursor
    

def get_cursor():
    try:
        return conn.cursor()
    except Exception:
        connect()
        return conn.cursor()


connect()
atexit.register(conn.close)
