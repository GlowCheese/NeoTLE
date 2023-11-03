import os
import time
import random
import warnings
import firebase_admin

from ast import literal_eval
from typing import List, Optional
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1 import Client
from google.cloud.firestore_v1.query import Query

# local imports
from util.cf_compos import Problem

# suppress warnings
warnings.filterwarnings("ignore", category=UserWarning,
message="Detected filter using positional arguments. "
"Prefer using the 'filter' keyword argument instead.")



db: Client = None

def firebase_init():
    global db
    if not os.path.exists('firebase-credentials.json'):
        raise FileNotFoundError("The 'firebase-credentials.json' file does not exist.")

    cred = credentials.Certificate('firebase-credentials.json')
    if not firebase_admin._apps:
        firebase_admin.initialize_app(cred)
    
    db = firestore.client()

    

#--------------------#
# profile db methods #
#--------------------#
    
class users:
    @staticmethod
    def remove_handle(handle: str):
        table = db.collection('users')
        query = table.where('handle', '==', handle).get()

        for doc in query:
            doc.reference.delete()

    @staticmethod
    def fetch_handle(user_id: int) -> str:
        table = db.collection('users')
        doc = table.document(str(user_id)).get()
        return doc.to_dict()['handle'] if doc.exists else ""
    
    @staticmethod
    def retrieve_userid(handle: str):
        table = db.collection('users')
        query = table.where('handle', '==', handle).get()
        for doc in query:
            return int(doc.id)
        return None

    @staticmethod
    def set_handle(user_id: int, handle: str):
        users.remove_handle(handle)

        doc_ref = db.collection('users').document(str(user_id))
        doc_ref.set({'handle': handle})

    @staticmethod
    def fetchall() -> List[tuple[int, str]]:
        query = db.collection('users').get()
        return [(int(doc.id), doc.to_dict()['handle']) for doc in query]



#-------------------#
# gitgud db methods #
#-------------------#

INITIAL_TRIES, AVG_DELTA, MAX_RR, GITGUD_TAGS = 10, 20, 80, \
    ["probabilities", "brute force", "geometry", "dp",
    "combinatorics", "graphs", "interactive", "math",
    "matrices", "data structures", "strings", "games"]

class gitguddb:
    @staticmethod
    def new_user(user_id: int, ielo: int):
        stats = {tag: {
            "elo": ielo, "rr": 0, "tries": 0,
            "streak": 0, "coef": 0, "cnt": 0
        } for tag in GITGUD_TAGS}

        table = db.collection('gitgud')
        table.document(str(user_id)).set({
            'prev_tag': None,
            'curr_tag': None,
            'statistics': str(stats)
        })

    @staticmethod
    def get_active_problem(user_id: int) -> Optional[tuple[str, str]]:
        table = db.collection('gitlog')
        query = table.where('user_id', '==', str(user_id)) \
                     .where('status', '==', 'Ongoing').get()
    
        for doc in query:
            data = doc.to_dict()
            return {'name': data['prob_name'], 'url': data['prob_url']}
    
        return None

    @staticmethod
    def next_tag(user_id: int) -> str:
        doc = db.collection('gitgud').document(str(user_id)).get()
        
        prev_tag = doc.to_dict()['curr_tag']
        curr_tag = doc.to_dict()['prev_tag']
        if curr_tag != prev_tag: return curr_tag

        while True:
            res = random.choice(GITGUD_TAGS)
            if res != curr_tag: return res
            
    @staticmethod
    def set_active_prob(user_id: int, prob: Problem, tag: str):
        doc = db.collection('gitgud').document(str(user_id)).get()
        prev_tag = doc.to_dict()['curr_tag']
        issue_time = str(int(time.time()))

        doc.reference.update({
            'prev_tag': prev_tag,
            'curr_tag': tag
        })

        db.collection('gitlog').document().set({
            'user_id': str(user_id),
            'prob_name': prob.long_name,
            'prob_url': prob.url,
            'prob_tag': tag,
            'prob_rating': prob.rating,
            'issue_time': issue_time,
            'status': 'Ongoing'
        })
        
    @staticmethod
    def change_log_status(user_id: int, status: str):
        table = db.collection('gitlog')
        query = table.where('user_id', '==', str(user_id)) \
                     .where('status', '==', 'Ongoing').get()
        for doc in query:
            doc.reference.update({
                'status': status,
                'finish_time': str(int(time.time()))
            })

    @staticmethod
    def end(user_id: int, w: bool) -> int:
        info = gitguddb.get_info(user_id)
        tag, stats = info['curr_tag'], info['statistics']

        delta = 0
        tag_stats = stats[tag]

        randnum = random.randint(-3, 3)
        if w: delta = max(4, AVG_DELTA + 3*tag_stats['coef']) + randnum
        elif tag_stats['elo'] > 800:
            delta = -max(4, AVG_DELTA - 3*tag_stats['coef']) + randnum
            if tag_stats['rr'] > 0: delta = max(delta, -tag_stats['rr'])

        tag_stats['rr'] += delta
        if w: tag_stats['streak'] += 1
        else: tag_stats['cnt'] = tag_stats['streak'] = 0

        if tag_stats['rr'] >= MAX_RR:
            tag_stats['elo'] += 100
            tag_stats['rr'] -= MAX_RR
            
            if random.random() >= 0.8: pass
            elif tag_stats['cnt'] == 2:
                delta += 80
                tag_stats['elo'] += 100
            else:
                tag_stats['cnt'] += 1

        elif tag_stats['rr'] < 0:
            tag_stats['elo'] -= 100
            tag_stats['rr'] += MAX_RR

        tag_stats['tries'] += 1
        if tag_stats['tries'] < INITIAL_TRIES:
            if w: tag_stats['coef'] += 2
            else: tag_stats['coef'] -= 4
            tag_stats['coef'] = min( 10, tag_stats['coef'])
            tag_stats['coef'] = max(-12, tag_stats['coef'])
        else:
            if w: tag_stats['coef'] += 1
            else: tag_stats['coef'] -= 2
            tag_stats['coef'] = min( 5, tag_stats['coef'])
            tag_stats['coef'] = max(-5, tag_stats['coef'])

        gitguddb.change_stats(user_id, stats)
        return delta
    
    @staticmethod
    def change_stats(user_id: int, stats: dict):
        db.collection('gitgud').document(str(user_id)).update({
            'statistics': str(stats)
        })
    
    @staticmethod
    def get_info(user_id: int) -> Optional[dict]:
        doc = db.collection('gitgud').document(str(user_id)).get()
        data = doc.to_dict()
        if not data: return None
        return {
            'prev_tag': data['prev_tag'],
            'curr_tag': data['curr_tag'],
            'statistics': literal_eval(data['statistics'])
        }

    @staticmethod
    def get_log(user_id: int) -> List[dict]:
        table = db.collection('gitlog')
        query = table.where('user_id', '==', str(user_id)) \
                     .order_by('issue_time', direction=Query.DESCENDING).get()

        return [
            {
                'name': doc.to_dict()['prob_name'],
                'tag': doc.to_dict()['prob_tag'],
                'rating': int(doc.to_dict()['prob_rating']),
                'time_spent': int(doc.to_dict()['finish_time']) - int(doc.to_dict()['issue_time']) \
                    if doc.to_dict()['status'] == "Ok" else None,
                'status': doc.to_dict()['status']
            }
            for doc in query
        ]

    @staticmethod
    def get_last_log(user_id: int) -> dict[str]:
        table = db.collection('gitlog')
        query = table.where('user_id', '==', str(user_id)) \
                     .order_by('issue_time', direction=Query.DESCENDING).get()
        for doc in query:
            data = doc.to_dict()
            return {
                'name': data['prob_name'],
                'tag': data['prob_tag'],
                'rating': int(data['prob_rating']),
                'time_spent': int(data['finish_time']) - int(data['issue_time']) \
                    if data['status'] == "Ok" else None,
                'status': data['status']
            }