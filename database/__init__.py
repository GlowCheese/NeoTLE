import atexit
import psycopg2
import psycopg2.extras

from constants import DATABASE_URL

conn = psycopg2.connect(DATABASE_URL)
conn.set_session(1, False, 1, True)
conn.cursor_factory = psycopg2.extras.DictCursor
atexit.register(conn.close)
