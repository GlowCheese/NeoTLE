import time
import logging

from database import gitgud
from database import _client

from lv0.components import Problem
from firebase_admin import firestore

db = _client.collection('gitlog')
logger = logging.getLogger(__name__)



def time_spent(log: dict) -> int | None:
    """
    Return the time spent on a problem.
    """

    if log['status'] != "Ok": return None
    return log['finish_time'] - log['issue_time']


def fetch_raw_logs(userid: int, status: str = None) -> list[dict]:
    """
    Return raw gitgud logs for current `userid`.
    """

    doc = gitgud.db.document(str(userid)).get()
    if not (logs := doc.get('logs')): return []
    res = [db.document(log_id).get().to_dict() for log_id in logs]
    res.reverse()
    return res if status is None else [log for log in res if log['status'] == status]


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
            'time_spent': time_spent(log),
            'status': log['status']
        }
        for log in fetch_raw_logs(userid)
    ]


def fetch_last_log(userid: int) -> dict[str]:
    """
    Return the last gitgud log for current `userid`.
    """

    logs = fetch_logs(userid)
    return logs[0] if logs else None


def get_active_problem(userid: int) -> dict[str, str] | None:
    """
    Return a `dict` with keys `name` and `url` of active problem.
    """

    if not (log := fetch_last_log(userid)): return None
    
    if log['status'] != 'Ongoing': return None
    return {'name': log['name'], 'url': log['url']}


def new_log_entry(userid: int, prob: Problem, tag: str):
    """
    Create new gitlog entry for specified `userid`.
    """

    new_log = db.document()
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


def update_log_status(userid: int, status: str, finish_time: int = None):
    """
    Update the status ('Ok' or 'Fail') of the `ongoing` challange.

    ### This method is meant to be used in `gitgud.end()`.
    """

    log_id = gitgud.db.document(str(userid)).get().get('logs')[-1]
    doc_ref = db.document(log_id)
    doc_ref.update({'status': status})
    if finish_time: doc_ref.update({'finish_time': finish_time})