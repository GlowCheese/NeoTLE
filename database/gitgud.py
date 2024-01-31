import random
import logging

from database import *
from database import gitlog
from database import _client
from lv0.components import Problem

db = _client.collection('gitgud')
logger = logging.getLogger(__name__)



def new_user(userid: int, elo: int):
    """
    Create new gitgud user.
    """

    stats = { "elo": elo, "rr": 0, "tries": 0, "streak": 0, "coef": 0}

    db.document(str(userid)).set({
        'prev_tag': None,
        'curr_tag': None,
        'logs': [],
        'statistics': { tag: stats for tag in GITGUD_TAGS },
    })


def next_tag(userid: int) -> str:
    """
    Return the suggested next tag for specified `userid`.
    """

    doc = db.document(str(userid)).get()
    
    prev_tag = doc.get('prev_tag')
    curr_tag = doc.get('curr_tag')

    if prev_tag != curr_tag: return curr_tag

    while True:
        res = random.choice(GITGUD_TAGS)
        if res != curr_tag: return res

        
def set_active_problem(userid: int, prob: Problem, tag: str):
    """
    Set active problem for specified `userid`.

    A new log with `Ongoing` status will be created.
    """

    doc = db.document(str(userid)).get()

    doc.reference.update({
        'prev_tag': doc.get('curr_tag'),
        'curr_tag': tag
    })

    gitlog.new_log_entry(userid, prob, tag)


def update_stats(userid: int, stats: dict):
    """
    Update `tag stats` for specified `userid`.
    """
    db.document(str(userid)).update({
        'statistics': stats
    })
    

def fetch(userid: int) -> dict | None:
    """
    Return a `dict` containing gitgud info of current `userid`.
    """

    doc = db.document(str(userid)).get()
    return doc.to_dict()


def end(userid: int, finish_time: int = None) -> int:
    """
    Update `log status` and `tag stats` for current `userid`.
    """

    w = finish_time is not None
    if w: gitlog.update_log_status(userid, "Ok", finish_time)
    else: gitlog.update_log_status(userid, "Fail")

    info = fetch(userid)

    delta = 0
    stats = info['statistics'][info['curr_tag']]

    randnum = random.randint(-3, 3)
    if not w:
        delta = min(-4, -AVG_DELTA + 3*stats['coef'] + randnum)
        if stats['rr'] > 0 or stats['elo'] == 800:
            delta = max(delta, -stats['rr'])
    else: delta = max(4, AVG_DELTA + 3*stats['coef'] + randnum)

    stats['rr'] += delta
    stats['streak'] = w * (stats['streak'] + 1)

    if stats['rr'] >= MAX_RR:
        stats['elo'] += 100
        stats['rr'] -= MAX_RR
        
        if randnum >= 0: pass
        if stats['streak'] >= 7:
            delta += 80
            stats['elo'] += 100

    elif stats['rr'] < 0:
        stats['elo'] -= 100
        stats['rr'] += MAX_RR

    stats['tries'] += 1
    if stats['tries'] < INITIAL_TRIES:
        if w: stats['coef'] += 3
        else: stats['coef'] -= 4
        stats['coef'] = min( 10, stats['coef'])
        stats['coef'] = max(-12, stats['coef'])
    else:
        if w: stats['coef'] += 2
        else: stats['coef'] -= 3
        stats['coef'] = min( 5, stats['coef'])
        stats['coef'] = max(-5, stats['coef'])

    update_stats(userid, info['statistics'])
    return delta