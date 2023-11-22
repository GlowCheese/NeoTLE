import json
import time
import random
import logging
import warnings
import firebase_admin

from typing import List
from ast import literal_eval
from google.cloud.firestore_v1 import Client
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1.query import Query
from google.cloud.firestore_v1.query import DocumentSnapshot

# local imports
from util.cf_compos import Problem
from core.constants import CREDENTIALS_JSON

logger = logging.getLogger(__name__)


# suppress warnings
warnings.filterwarnings("ignore", category=UserWarning,
message="Detected filter using positional arguments. "
"Prefer using the 'filter' keyword argument instead.")


cred_dict = json.loads(CREDENTIALS_JSON)
cred = credentials.Certificate(cred_dict)
if not firebase_admin._apps:
    firebase_admin.initialize_app(cred)
    
client: Client = firestore.client()

    

#------------------#
# users db methods #
#------------------#
    
class users:
    db = client.collection('users')


    @staticmethod
    def remove_handle(handle: str):
        """
        Delete document with specified `handle`.
        """
        query = users.db.where('handle', '==', handle).get()

        for doc in query:
            doc.reference.delete()
            
            
    @staticmethod
    def fetch_handle(user_id: int) -> str | None:
        """
        Return a `handle` associated with specified `user_id`.
        """
        doc = users.db.document(str(user_id)).get()
        return doc.to_dict()['handle'] if doc.exists else None
    

    @staticmethod
    def retrieve_userid(handle: str) -> int | None:
        """
        Return a `user_id` associated with specified `handle`.
        """
        query = users.db.where('handle', '==', handle).get()
        for doc in query: return int(doc.id)
        return None


    @staticmethod
    def set_handle(user_id: int, handle: str):
        """
        Remove old `handle` and set new `handle` for specified `user_id`.
        """
        users.remove_handle(handle)

        doc_ref = users.db.document(str(user_id))
        doc_ref.set({'handle': handle})


    @staticmethod
    def fetchall() -> List[tuple[int, str]]:
        """
        Return a `list` of all pairs `(user_id, handle)` from Firestore.
        """
        query = users.db.get()
        return [(int(doc.id), doc.to_dict()['handle']) for doc in query]
    


#-------------------#
# gitlog db methods #
#-------------------#

class gitlog:
    db = client.collection('gitlog')


    @staticmethod
    def query(user_id: int, status: str | None = None) -> Query:
        """
        Return a `DocumentSnapshot` for specified `user_id` and `status`.
        """

        query = gitlog.db.where('user_id', '==', str(user_id))
        if status: query = query.where('status', '==', status)
        return query


    @staticmethod
    def get_active_problem(user_id: int) -> dict[str, str] | None:
        """
        Return a `dict` with keys `name` and `url` of active problem.
        """

        for doc in gitlog.query(user_id, 'Ongoing').get():
            data = doc.to_dict()
            return {'name': data['prob_name'], 'url': data['prob_url']}
    
        return None
    
    
    @staticmethod
    def new_log_entry(user_id: int, prob: Problem, tag: str):
        """
        Create new gitlog entry for specified `user_id`.
        """

        gitlog.db.document().set({
            'user_id': str(user_id),
            'prob_name': prob.long_name,
            'prob_url': prob.url,
            'prob_tag': tag,
            'prob_rating': prob.rating,
            'issue_time': str(int(time.time())),
            'status': 'Ongoing'
        })


    @staticmethod
    def update_log_status(user_id: int, status: str, finish_time: int = None):
        """
        Update the status ('Ok' or 'Fail') of the `ongoing` challange.

        ### This method is meant to be used in `gitgud.end()`.
        """

        for doc in gitlog.query(user_id, 'Ongoing').get():
            doc.reference.update({
                'status': status,
                'finish_time': str(finish_time)
            })


    @staticmethod
    def time_spent(doc: DocumentSnapshot) -> int | None:
        """
        Return the time spent on a problem.
        """
        data = doc.to_dict()
        if data['status'] != "Ok": return None
        return int(data['finish_time']) - int(data['issue_time'])



    @staticmethod
    def get_log(user_id: int) -> List[dict]:
        """
        Return all gitgud logs for current `user_id`.
        """
        query = gitlog.query(user_id).order_by('issue_time', direction=Query.DESCENDING)

        return [
            {
                'name': data['prob_name'],
                'tag': data['prob_tag'],
                'rating': int(data['prob_rating']),
                'time_spent': gitlog.time_spent(doc),
                'status': data['status']
            }
            for doc in query.get() for data in [doc.to_dict()]
        ]


    @staticmethod
    def get_last_log(user_id: int) -> dict[str]:
        """
        Return the last gitgud log for current `user_id`.
        """
        query = gitlog.query(user_id).order_by('issue_time', direction=Query.DESCENDING)
        
        for doc in query.get():
            data = doc.to_dict()
            return {
                'name': data['prob_name'],
                'tag': data['prob_tag'],
                'rating': int(data['prob_rating']),
                'time_spent': gitlog.time_spent(doc),
                'status': data['status']
            }



#-------------------#
# gitgud db methods #
#-------------------#

MAX_RR = 80
AVG_DELTA = 20
INITIAL_TRIES = 10
GITGUD_TAGS = [
    "probabilities",
    "brute force",
    "geometry",
    "dp",
    "combinatorics",
    "graphs",
    "interactive",
    "math",
    "matrices",
    "data structures",
    "strings",
    "games",
    "greedy"
]

class gitgud:
    db = client.collection('gitgud')


    @staticmethod
    def new_user(user_id: int, ielo: int):
        """
        Create new gitgud user.
        """

        stats = {tag: {
            "elo": ielo, "rr": 0, "tries": 0,
            "streak": 0, "coef": 0, "cnt": 0
        } for tag in GITGUD_TAGS}

        gitgud.db.document(str(user_id)).set({
            'prev_tag': None,
            'curr_tag': None,
            'statistics': str(stats)
        })


    @staticmethod
    def next_tag(user_id: int) -> str:
        """
        Return the suggested next tag for specified `user_id`.
        """

        doc = gitgud.db.document(str(user_id)).get()
        
        prev_tag = doc.to_dict()['prev_tag']
        curr_tag = doc.to_dict()['curr_tag']

        if prev_tag != curr_tag: return curr_tag

        while True:
            res = random.choice(GITGUD_TAGS)
            if res != curr_tag: return res

            
    @staticmethod
    def set_active_problem(user_id: int, prob: Problem, tag: str):
        """
        Set active problem for specified `user_id`.

        A new log with `Ongoing` status will be created.
        """

        doc = gitgud.db.document(str(user_id)).get()

        doc.reference.update({
            'prev_tag': doc.to_dict()['curr_tag'],
            'curr_tag': tag
        })

        gitlog.new_log_entry(user_id, prob, tag)


    @staticmethod
    def end(user_id: int, w: bool, finish_time: int = None) -> int:
        """
        Update `log status` and `tag stats` for current `user_id`.
        """

        if w: gitlog.update_log_status(user_id, "Ok", finish_time)
        else: gitlog.update_log_status(user_id, "Fail")

        info = gitgud.get_info(user_id)

        delta = 0
        stats = info['statistics'][info['curr_tag']]

        randnum = random.randint(-3, 3)
        if w: delta = max(4, AVG_DELTA + 3*stats['coef'] + randnum)
        elif stats['elo'] > 800:
            delta = min(-4, -AVG_DELTA + 3*stats['coef'] + randnum)
            if stats['rr'] > 0: delta = max(delta, -stats['rr'])

        stats['rr'] += delta
        if w: stats['streak'] += 1
        else: stats['cnt'] = stats['streak'] = 0

        if stats['rr'] >= MAX_RR:
            stats['elo'] += 100
            stats['rr'] -= MAX_RR
            
            if randnum >= 1: pass
            elif stats['cnt'] == 2:
                delta += 80
                stats['cnt'] = 1
                stats['elo'] += 100
            else:
                stats['cnt'] += 1

        elif stats['rr'] < 0:
            stats['elo'] -= 100
            stats['rr'] += MAX_RR

        stats['tries'] += 1
        if stats['tries'] < INITIAL_TRIES:
            if w: stats['coef'] += 2
            else: stats['coef'] -= 4
            stats['coef'] = min( 10, stats['coef'])
            stats['coef'] = max(-12, stats['coef'])
        else:
            if w: stats['coef'] += 1
            else: stats['coef'] -= 2
            stats['coef'] = min( 5, stats['coef'])
            stats['coef'] = max(-5, stats['coef'])

        gitgud.update_stats(user_id, info['statistics'])
        return delta
    
    
    @staticmethod
    def update_stats(user_id: int, stats: dict):
        """
        Update `tag stats` for specified `user_id`.
        """
        gitgud.db.document(str(user_id)).update({
            'statistics': str(stats)
        })
        
    
    @staticmethod
    def get_info(user_id: int) -> dict | None:
        """
        Return a `dict` containing gitgud info of current `user_id`.
        """

        doc = gitgud.db.document(str(user_id)).get()
        data = doc.to_dict()
        if not data: return None
        return {
            'prev_tag': data['prev_tag'],
            'curr_tag': data['curr_tag'],
            'statistics': literal_eval(data['statistics'])
        }



#------------------#
# reminder methods #
#------------------#

class reminder:
    db = client.collection('reminder')

    @staticmethod
    def create(guild_id: int, channel_id: int, role_id: int, before: int, timezone: str):
        """
        Create reminder settings for guild
        """

        reminder.db.document(str(guild_id)).set({
            'channel_id': channel_id,
            'role_id': role_id,
            'before': before,
            'timezone': timezone
        })


    @staticmethod
    def update(
        guild_id: int, *,
        channel_id: int = None,
        role_id: int = None,
        before: int = None,
        timezone: str = None
    ):
        """
        Update reminder settings for guild
        """

        docref = reminder.db.document(str(guild_id))

        if channel_id is not None:
            docref.update({'channel_id': channel_id})
        if role_id is not None:
            docref.update({'role_id': role_id})
        if before is not None:
            docref.update({'before': before})
        if timezone is not None:
            docref.update({'timezone': timezone})

    @staticmethod
    def fetch(guild_id: int) -> dict[str, int | str] | None:
        """
        Return reminder settings for guild
        """

        doc = reminder.db.document(str(guild_id)).get()
        return doc.to_dict() if doc.exists else None
    
    @staticmethod
    def remove(guild_id: int):
        """
        Delete reminder settings for guild
        """

        reminder.db.document(str(guild_id)).delete()