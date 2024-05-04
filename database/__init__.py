import json
import warnings
import firebase_admin

from constants import CREDENTIALS
from google.cloud.firestore_v1 import Client
from firebase_admin import credentials, firestore

# suppress warnings
warnings.filterwarnings("ignore", category=UserWarning,
                        message="Detected filter using positional arguments. "
                        "Prefer using the 'filter' keyword argument instead.")

_cred = json.loads(CREDENTIALS)
_cred = credentials.Certificate(_cred)
if not firebase_admin._apps:
    firebase_admin.initialize_app(_cred)
_client: Client = firestore.client()

MAX_RR, AVG_DELTA, INITIAL_TRIES = 80, 20, 5
GITGUD_TAGS = "probabilities;brute force;geometry;dp;games;" \
    "combinatorics;graphs;interactive;math;matrices;greedy;" \
    "data structures;strings;constructive algorithms".split(';')
