import json
import time
import random
import logging
import warnings
import firebase_admin

from google.cloud.firestore_v1 import Client
from firebase_admin import credentials, firestore

from lv0.components import Problem
from lv0.constants import CREDENTIALS

logger = logging.getLogger(__name__)


# suppress warnings
warnings.filterwarnings("ignore", category=UserWarning,
message="Detected filter using positional arguments. "
"Prefer using the 'filter' keyword argument instead.")


_cred = json.loads(CREDENTIALS)
_cred = credentials.Certificate(_cred)
if not firebase_admin._apps:
    firebase_admin.initialize_app(_cred)
_client: Client = firestore.client()


# constants
_MAX_RR, _AVG_DELTA, _INITIAL_TRIES = 80, 20, 10
GITGUD_TAGS = "probabilities;brute force;geometry;dp;" \
    "combinatorics;graphs;interactive;math;matrices;" \
    "data structures;strings;games;greedy".split(";")

    

#----------------#
# users db class #
#----------------#
    
class users:
    db = _client.collection('users')


    @staticmethod
    def remove_handle(handle: str):
        """
        Delete document with specified `handle`.
        """
        query = users.db.where('handle', '==', handle).get()

        for doc in query: doc.reference.delete()
            
            
    @staticmethod
    def fetch_handle(userid: int) -> str | None:
        """
        Return a `handle` associated with specified `userid`.
        """
        doc = users.db.document(str(userid)).get()
        return doc.get('handle') if doc.exists else None
    

    @staticmethod
    def retrieve_userid(handle: str) -> int | None:
        """
        Return a `userid` associated with specified `handle`.
        """
        query = users.db.where('handle', '==', handle).get()
        for doc in query: return int(doc.id)
        return None


    @staticmethod
    def set_handle(userid: int, handle: str):
        """
        Remove old `handle` and set new `handle` for specified `userid`.
        """
        users.db.document(str(userid)).set({'handle': handle})


    @staticmethod
    def fetchall() -> list[tuple[int, str]]:
        """
        Return a `list` of all pairs `(userid, handle)` from Firestore.
        """
        query = users.db.get()
        return [(int(doc.id), doc.to_dict()['handle']) for doc in query]
    

    @staticmethod
    def count() -> int:
        """
        Return the number of users in Firestore.
        """
        return len(list(users.db.get()))
    


#-----------------------#
# contest authors class #
#-----------------------#
    
class authors:
    db = _client.collection('authors')
    data = db.document('data').get().to_dict()
    data: dict[int, list[str]] = {int(k): v for k, v in data.items()}
    invr: dict[str, list[int]] = {}
    for contest_id, authors_ in data.items():
        for author in authors_:
            invr.setdefault(author, []).append(contest_id)

    @staticmethod
    def new_entry(contest_id: int, authors_: list[str]):
        """
        Create new entry for specified `contest_id`.
        """
        authors.db.document('data').update({str(contest_id): authors_})
        authors.data[contest_id] = authors_
        for author in authors_:
            authors.invr.setdefault(author, []).append(contest_id)

    @staticmethod
    def fetch(contest_id: int) -> list[str] | None:
        """
        Return a `list` of authors for specified `contest_id`.
        """
        return authors.data.get(contest_id)
    
    @staticmethod
    def contains(contest_id: int) -> bool:
        """
        Return `True` if `contest_id` is in Firestore.
        """
        return contest_id in authors.data


#-----------------#
# gitlog db class #
#-----------------#

class gitlog:
    db = _client.collection('gitlog')


    @staticmethod
    def fetch_raw_logs(userid: int, status: str = None) -> list[dict]:
        """
        Return raw gitgud logs for current `userid`.
        """

        doc = gitgud.db.document(str(userid)).get()
        if not (logs := doc.get('logs')): return []
        res = [gitlog.db.document(log_id).get().to_dict() for log_id in logs]
        res.reverse()
        return res if status is None else [log for log in res if log['status'] == status]


    @staticmethod
    def fetch_logs(userid: int) -> list[dict]:
        """
        Return all gitgud logs for current `userid`.
        """

        return [
            {
                'name': log['prob_name'],
                'rating': log['prob_rating'],
                'tag': log['prob_tag'],
                'url': log['prob_url'],
                'time_spent': gitlog.time_spent(log),
                'status': log['status']
            }
            for log in gitlog.fetch_raw_logs(userid)
        ]


    @staticmethod
    def fetch_last_log(userid: int) -> dict[str]:
        """
        Return the last gitgud log for current `userid`.
        """

        logs = gitlog.fetch_logs(userid)
        return logs[0] if logs else None


    @staticmethod
    def get_active_problem(userid: int) -> dict[str, str] | None:
        """
        Return a `dict` with keys `name` and `url` of active problem.
        """

        if not (log := gitlog.fetch_last_log(userid)): return None
        
        if log['status'] != 'Ongoing': return None
        return {'name': log['name'], 'url': log['url']}
    
    
    @staticmethod
    def new_log_entry(userid: int, prob: Problem, tag: str):
        """
        Create new gitlog entry for specified `userid`.
        """

        new_log = gitlog.db.document()
        new_log.set({
            'userid': userid,
            'prob_name': prob.long_name,
            'prob_url': prob.url,
            'prob_tag': tag,
            'prob_rating': prob.rating,
            'issue_time': int(time.time()),
            'status': 'Ongoing'
        })

        gitgud.db.document(str(userid)).update({'logs': firestore.ArrayUnion([new_log.id])})


    @staticmethod
    def update_log_status(userid: int, status: str, finish_time: int = None):
        """
        Update the status ('Ok' or 'Fail') of the `ongoing` challange.

        ### This method is meant to be used in `gitgud.end()`.
        """

        log_id = gitgud.db.document(str(userid)).get().get('logs')[-1]
        doc_ref = gitlog.db.document(log_id)
        doc_ref.update({'status': status})
        if finish_time: doc_ref.update({'finish_time': finish_time})


    @staticmethod
    def time_spent(log: dict) -> int | None:
        """
        Return the time spent on a problem.
        """

        if log['status'] != "Ok": return None
        return log['finish_time'] - log['issue_time']



#-----------------#
# gitgud db class #
#-----------------#

class gitgud:
    db = _client.collection('gitgud')


    @staticmethod
    def new_user(userid: int, elo: int):
        """
        Create new gitgud user.
        """

        stats = { "elo": elo, "rr": 0, "tries": 0, "streak": 0, "coef": 0}

        gitgud.db.document(str(userid)).set({
            'prev_tag': None,
            'curr_tag': None,
            'logs': [],
            'statistics': { tag: stats for tag in GITGUD_TAGS },
        })


    @staticmethod
    def next_tag(userid: int) -> str:
        """
        Return the suggested next tag for specified `userid`.
        """

        doc = gitgud.db.document(str(userid)).get()
        
        prev_tag = doc.get('prev_tag')
        curr_tag = doc.get('curr_tag')

        if prev_tag != curr_tag: return curr_tag

        while True:
            res = random.choice(GITGUD_TAGS)
            if res != curr_tag: return res

            
    @staticmethod
    def set_active_problem(userid: int, prob: Problem, tag: str):
        """
        Set active problem for specified `userid`.

        A new log with `Ongoing` status will be created.
        """

        doc = gitgud.db.document(str(userid)).get()

        doc.reference.update({
            'prev_tag': doc.get('curr_tag'),
            'curr_tag': tag
        })

        gitlog.new_log_entry(userid, prob, tag)


    @staticmethod
    def end(userid: int, finish_time: int = None) -> int:
        """
        Update `log status` and `tag stats` for current `userid`.
        """

        w = finish_time is not None
        if w: gitlog.update_log_status(userid, "Ok", finish_time)
        else: gitlog.update_log_status(userid, "Fail")

        info = gitgud.fetch(userid)

        delta = 0
        stats = info['statistics'][info['curr_tag']]

        randnum = random.randint(-3, 3)
        if not w:
            delta = min(-4, -_AVG_DELTA + 3*stats['coef'] + randnum)
            if stats['rr'] > 0 or stats['elo'] == 800:
                delta = max(delta, -stats['rr'])
        else: delta = max(4, _AVG_DELTA + 3*stats['coef'] + randnum)

        stats['rr'] += delta
        stats['streak'] = w * (stats['streak'] + 1)

        if stats['rr'] >= _MAX_RR:
            stats['elo'] += 100
            stats['rr'] -= _MAX_RR
            
            if randnum >= 0: pass
            if stats['streak'] >= 7:
                delta += 80
                stats['elo'] += 100

        elif stats['rr'] < 0:
            stats['elo'] -= 100
            stats['rr'] += _MAX_RR

        stats['tries'] += 1
        if stats['tries'] < _INITIAL_TRIES:
            if w: stats['coef'] += 3
            else: stats['coef'] -= 4
            stats['coef'] = min( 10, stats['coef'])
            stats['coef'] = max(-12, stats['coef'])
        else:
            if w: stats['coef'] += 2
            else: stats['coef'] -= 3
            stats['coef'] = min( 5, stats['coef'])
            stats['coef'] = max(-5, stats['coef'])

        gitgud.update_stats(userid, info['statistics'])
        return delta
    
    
    @staticmethod
    def update_stats(userid: int, stats: dict):
        """
        Update `tag stats` for specified `userid`.
        """
        gitgud.db.document(str(userid)).update({
            'statistics': stats
        })
        
    
    @staticmethod
    def fetch(userid: int) -> dict | None:
        """
        Return a `dict` containing gitgud info of current `userid`.
        """

        doc = gitgud.db.document(str(userid)).get()
        return doc.to_dict()



#----------------#
# reminder class #
#----------------#

class reminder:
    db = _client.collection('reminder')


    @staticmethod
    def create(guild_id: int, channel_id: int, role_id: int, before: int):
        """
        Create reminder settings for guild
        """

        reminder.db.document(str(guild_id)).set({
            'before': before,
            'role_id': role_id,
            'channel_id': channel_id
        })
        reminder.update_timezone(guild_id)


    @staticmethod
    def update_timezone(guild_id: int, timezone: str = None):
        """
        Update timezone for guild.
        """

        doc_ref = reminder.db.document(str(guild_id))
        data = doc_ref.get().to_dict()
        if timezone is None and 'timezone' not in data:
            doc_ref.update({'timezone': 'UTC'})
        elif timezone is not None:
            doc_ref.update({'timezone': timezone})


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



#---------------#
# duelist class #
#---------------#

class duelist:
    db = _client.collection('duelist')


    @staticmethod
    def create_new(userid: int, elo: int):
        """
        Create new duelist profile.
        """

        duelist.db.document(str(userid)).set({
            'elo': elo,
            'wins': 0,
            'losses': 0,
            'draws': 0,
            'fans': 0,
            'views': 0,
            'logs': []
        })

    
    @staticmethod
    def fetch(userid: int) -> dict | None:
        """
        Return duelist info for specified `userid`.
        """

        doc = duelist.db.document(str(userid)).get()
        return doc.to_dict()
    

    @staticmethod
    def update(userid: int, *,
               delta: int = 0,
               result: str = None,
               new_fans: int = 0,
               new_views: int = 0):
        """
        Update duelist info for specified `userid`.
        """

        docref = duelist.db.document(str(userid))

        if result == "win":
            docref.update({'wins': firestore.Increment(1)})
        elif result == "loss":
            docref.update({'losses': firestore.Increment(1)})
        elif result == "draw":
            docref.update({'draws': firestore.Increment(1)})
        docref.update({'elo': firestore.Increment(delta)})
        docref.update({'fans': firestore.Increment(new_fans)})
        docref.update({'views': firestore.Increment(new_views)})
