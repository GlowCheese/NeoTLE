import time
import atexit
import logging
import sqlite3

from cfobjs import Problem
from database import gitgud
from database import _client
from constants import GITLOG_DB

logger = logging.getLogger(__name__)


db = _client.collection('gitlog')
_conn = sqlite3.connect(GITLOG_DB, isolation_level=None)
_conn.row_factory = sqlite3.Row
atexit.register(_conn.close)
_conn.execute("""
    CREATE TABLE IF NOT EXISTS gitlog (
        id          TEXT PRIMARY KEY,
        userid      TEXT,
        prob_name   TEXT,
        prob_url    TEXT,
        prob_tag    TEXT,
        prob_rating INTEGER,
        issue_time  TEXT,
        finish_time TEXT,
        status      TEXT
    )
""")


# ------------------------------------#
#     Caching data from Firestore    #
# ------------------------------------#

for doc in db.get():
    data = doc.to_dict()
    finish_time = str(data['finish_time']) if 'finish_time' in data else None
    _conn.execute("""
        INSERT OR REPLACE INTO gitlog (
            id, userid, prob_name,
            prob_url, prob_tag, prob_rating,
            issue_time, finish_time, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        doc.id, str(data['userid']), data['prob_name'],
        data['prob_url'], data['prob_tag'], data['prob_rating'],
        str(data['issue_time']), finish_time, data['status']
    ))


# ----------------------#
#    Main functions    #
# ----------------------#

def new_log_entry(userid: int, prob: Problem, tag: str):
    """
    Create new gitlog entry for specified `userid`.
    """

    issue_time = int(time.time())
    new_log = db.document()
    new_log.set({
        'userid': str(userid),
        'prob_name': prob.long_name,
        'prob_url': prob.url,
        'prob_tag': tag,
        'prob_rating': prob.rating,
        'issue_time': issue_time,
        'status': 'Ongoing'
    })
    gitgud.add_log_id(userid, new_log.id)
    _conn.execute("""
        INSERT INTO gitlog (id, userid, prob_name, prob_url, prob_tag, prob_rating, issue_time, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (new_log.id, str(userid), prob.long_name, prob.url, tag, prob.rating, str(issue_time), 'Ongoing'))


def time_spent(row) -> int | None:
    """
    Return the time spent on a problem.
    """

    if not row['finish_time']:
        return None
    return int(row['finish_time']) - int(row['issue_time'])


def fetch_logs(userid: int, status: str = None) -> list[dict]:
    """
    Return all gitgud logs for current `userid`.
    """

    log_ids = gitgud.get_log_ids(userid)
    res = []
    for log_id in reversed(log_ids):
        cursor = _conn.execute("""
            SELECT * FROM gitlog
            WHERE id = ?
        """, (log_id,))
        row = cursor.fetchone()
        if status and row['status'] != status:
            continue

        res.append({
            'id': log_id,
            'name': row['prob_name'],
            'rating': row['prob_rating'],
            'tag': row['prob_tag'],
            'url': row['prob_url'],
            'time_spent': time_spent(row),
            'status': row['status']
        })

    return res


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

    if not (log := fetch_last_log(userid)):
        return None

    if log['status'] != 'Ongoing':
        return None
    return {'name': log['name'], 'url': log['url']}


def update_log_status(userid: int, finish_time: int = None):
    """
    Update the status ('Ok' or 'Fail') of the `ongoing` challange.

    ### This method is meant to be used in `gitgud.end()`.
    """

    log_id = fetch_last_log(userid)['id']

    doc_ref = db.document(log_id)
    if finish_time:
        doc_ref.update({'status': 'Ok'})
        doc_ref.update({'finish_time': finish_time})
        _conn.execute("""
            UPDATE gitlog
            SET finish_time = ?, status = ?
            WHERE id = ?
        """, (str(finish_time), 'Ok', log_id))
    else:
        doc_ref.update({'status': 'Fail'})
        _conn.execute("""
            UPDATE gitlog
            SET status = ?
            WHERE id = ?
        """, ('Fail', log_id))
