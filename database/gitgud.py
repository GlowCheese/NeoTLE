import atexit
import random
import sqlite3

from database import *
from lv0 import Problem
from lv1.wrapper import *
from database import gitlog
from ast import literal_eval
from database import _client
from constants import GITGUD_DB
from database.cache import userdat

logger = logging.getLogger(__name__)


db = _client.collection('gitgud')
_conn = sqlite3.connect(GITGUD_DB, isolation_level=None)
_conn.row_factory = sqlite3.Row
atexit.register(_conn.close)
_conn.execute("""
    CREATE TABLE IF NOT EXISTS gitgud (
        userid      TEXT PRIMARY KEY,
        prev_tag    TEXT,
        curr_tag    TEXT,
        logs        TEXT,
        solved      INTEGER,
        statistics  TEXT,
        lo          INTEGER,
        hi          INTEGER
    )
""")


#------------------------------------#
#     Caching data from Firestore    #
#------------------------------------#

for doc in db.get():
    data = doc.to_dict()
    _conn.execute("""
        INSERT OR REPLACE INTO gitgud (userid, prev_tag, curr_tag, logs, solved, statistics, lo, hi)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (doc.id, data["prev_tag"], data["curr_tag"], ";".join(data["logs"]), data["solved"], str(data["statistics"]), data["lo"], data["hi"]))


#----------------------#
#    Useful Wrapper    #
#----------------------#
    
def gitgud_register(fun):
    @functools.wraps(fun)
    async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
        if has_user(inter.author.id):
            return await fun(self, inter, *args, **kwargs)
        await inter.response.defer()
        rank = await query_initial_rating(inter)
        if rank: new_user(inter.author.id, max(rank.low, 800))

    msg = "Another gitgud registration is already running for you!"
    return user_guard(group="gitgud register", msg=msg)(userdat.handle_check(f))


#----------------------#
#    Main functions    #
#----------------------#

def has_user(userid: int) -> bool:
    """
    Check if `userid` exists in gitgud database.
    """

    cursor = _conn.execute("""
        SELECT userid FROM gitgud
        WHERE userid = ?
    """, (str(userid),))
    return cursor.fetchone() is not None    


def new_user(userid: int, elo: int):
    """
    Create new gitgud user.
    """

    stats = { "elo": elo, "rr": 0, "tries": 0, "streak": 0, "coef": 0 }

    db.document(str(userid)).set({
        "prev_tag": None,
        "curr_tag": None,
        "logs": [],
        "solved": 0,
        "statistics": {tag: stats for tag in GITGUD_TAGS},
        "lo": 0, "hi": 0
    })
    _conn.execute("""
        INSERT OR REPLACE INTO gitgud (userid, prev_tag, curr_tag, logs, solved, statistics, lo, hi)
        VALUES (?, NULL, NULL, '', 0, ?, 0, 0)
    """, (str(userid), str({tag: stats for tag in GITGUD_TAGS})))


def reset_rating(userid: int, elo: int):
    all_stats = fetch(userid)['statistics']
    for stats in all_stats.values():
        stats["elo"] = elo
    update_stats(userid, all_stats)


def next_tag(userid: int) -> str:
    """
    Return the suggested next tag for specified `userid`.
    """

    cursor = _conn.execute("""
        SELECT curr_tag, prev_tag FROM gitgud
        WHERE userid = ?
    """, (str(userid),))

    row = cursor.fetchone()
    if row['curr_tag'] != row['prev_tag']: return row['curr_tag']

    while True:
        res = random.choice(GITGUD_TAGS)
        if res != row['curr_tag']: return res

        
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
    _conn.execute("""
        UPDATE gitgud
        SET prev_tag = ?, curr_tag = ?
        WHERE userid = ?
    """, (doc.get('curr_tag'), tag, str(userid)))


def update_stats(userid: int, stats: dict):
    """
    Update `tag stats` for specified `userid`.
    """
    db.document(str(userid)).update({
        'statistics': stats
    })
    _conn.execute("""
        UPDATE gitgud
        SET statistics = ?
        WHERE userid = ?
    """, (str(stats), str(userid)))
    

def fetch(userid: int) -> dict | None:
    """
    Return a `dict` containing gitgud info of current `userid`.
    """

    cursor = _conn.execute("""
        SELECT * FROM gitgud
        WHERE userid = ?
    """, (str(userid),))
    if row := cursor.fetchone():
        row = dict(row)
        row['statistics'] = literal_eval(row['statistics'])
        return row
    return None


def get_log_ids(userid: int) -> list[str]:
    """
    Return all log ids for current `userid`.
    """

    cursor = _conn.execute("""
        SELECT logs FROM gitgud
        WHERE userid = ?
    """, (str(userid),))
    res = cursor.fetchone()['logs'].split(';')
    return res if res[0] else []


def add_log_id(userid: int, log_id: str):
    """
    Add a new log id to `logs` list of current `userid`.
    """

    db.document(str(userid)).update({
        'logs': firestore.ArrayUnion([log_id])
    })
    logs = get_log_ids(userid) + [log_id]
    _conn.execute("""
        UPDATE gitgud
        SET logs = ?
        WHERE userid = ?
    """, (";".join(logs), str(userid)))


def end(userid: int, finish_time: int = None) -> int:
    """
    Update `log status` and `tag stats` for current `userid`.
    """

    if w := finish_time is not None:
        db.document(str(userid)).update({
            'solved': firestore.Increment(1)
        })
        _conn.execute("""
            UPDATE gitgud
            SET solved = solved + 1
            WHERE userid = ?
        """, (str(userid),))
    gitlog.update_log_status(userid, finish_time)

    delta = 0
    info = fetch(userid)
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
    elif stats['rr'] < 0:
        stats['elo'] -= 100
        stats['rr'] += MAX_RR

    stats['tries'] += 1
    if stats['tries'] < INITIAL_TRIES:
        if w: stats['coef'] += 4
        else: stats['coef'] -= 5
        stats['coef'] = min( 10, stats['coef'])
        stats['coef'] = max(-12, stats['coef'])
    else:
        if w: stats['coef'] += 2
        else: stats['coef'] -= 3
        stats['coef'] = min( 5, stats['coef'])
        stats['coef'] = max(-5, stats['coef'])

    update_stats(userid, info['statistics'])
    return delta