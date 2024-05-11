import json
import atexit
import psycopg2
import firebase_admin
import psycopg2.extras

from google.cloud.firestore_v1 import Client
from constants import CREDENTIALS, DATABASE_URL
from firebase_admin import credentials, firestore


_cred = json.loads(CREDENTIALS)
_cred = credentials.Certificate(_cred)
if not firebase_admin._apps:
    firebase_admin.initialize_app(_cred)


_client: Client = firestore.client()
conn = psycopg2.connect(DATABASE_URL)
conn.autocommit = True
conn.cursor_factory = psycopg2.extras.DictCursor
atexit.register(conn.close)


MAX_RR = 80
AVG_DELTA = 20
INITIAL_TRIES = 5


GITGUD_TAGS = [
    "dp", "math", "games", "graphs",
    "greedy", "strings", "matrices",
    "geometry", "brute force", "interactive",
    "probabilities", "combinatorics",
    "data structures", "constructive algorithms"
]
