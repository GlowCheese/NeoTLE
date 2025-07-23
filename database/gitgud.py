import json
import time
import random
import logging

from lv0.common import INF
from cfobjs import Problem
from database import get_cursor


MAX_RR = 80
AVG_DELTA = 25
INITIAL_TRIES = 8

GITGUD_TAGS = [
    "dp", "math", "games", "graphs",
    "greedy", "strings", "matrices",
    "geometry", "brute force", "interactive",
    "probabilities", "combinatorics",
    "data structures", "constructive algorithms",
    "dfs and similar"
]

logger = logging.getLogger(__name__)


# ------------------- #
#    Create tables    #
# ------------------- #

with get_cursor() as cursor:
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS gitgud (
            userid         TEXT PRIMARY KEY,
            solved         INTEGER,
            statistics     JSONB
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS gitlog (
            id             SERIAL PRIMARY KEY,
            userid         TEXT,
            prob_name      TEXT,
            prob_url       TEXT,
            prob_tag       TEXT,
            prob_rating    INTEGER,
            issue_time     TEXT,
            finish_time    TEXT,
            status         TEXT
        )
    """)


# -------------------- #
#    Gitgud methods    #
# -------------------- #

def has_user(userid: int) -> bool:
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT userid FROM gitgud
            WHERE userid = %s
        """, (str(userid),))
        return cursor.fetchone() is not None


def new_user(userid: int, elo: int):
    stats = {"elo": elo, "rr": 0, "tries": 0, "streak": 0}
    stats = json.dumps({tag: stats for tag in GITGUD_TAGS})

    with get_cursor() as cursor:
        cursor.execute("""
            INSERT INTO gitgud
            VALUES (%s, 0, %s)
        """, (str(userid), stats))


# -------------------- #
#    Gitlog methods    #
# -------------------- #

def new_log_entry(userid: int, prob: Problem, tag: str):
    issue_time = int(time.time())
    with get_cursor() as cursor:
        cursor.execute("""
            INSERT INTO gitlog
            VALUES (DEFAULT, %s, %s, %s, %s, %s, %s, NULL, %s)
        """, (str(userid), prob.long_name, prob.url, tag, prob.rating, str(issue_time), 'Ongoing'))


def fetch_logs(userid: int, count_: int = INF, raw: bool = True):
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT * FROM gitlog
            WHERE userid = %s
            ORDER BY issue_time DESC
            LIMIT %s
        """, (str(userid), count_))
        res = [dict(row) for row in cursor.fetchall()]

    for i in range(len(res)):
        row = res[i]
        if raw:
            row['issue_time'] = int(row['issue_time'])
            if row['finish_time']:
                row['finish_time'] = int(row['finish_time'])
        else:
            time_spent = row['finish_time']
            if time_spent:
                time_spent = int(time_spent)
                time_spent -= int(row['issue_time'])
            res[i] = {
                'id': row['id'],
                'name': row['prob_name'],
                'rating': row['prob_rating'],
                'tag': row['prob_tag'],
                'url': row['prob_url'],
                'time_spent': time_spent,
                'status': row['status']
            }

    return res


def fetch_last_log(userid: int) -> dict | None:
    logs = fetch_logs(userid, 1)
    return logs[0] if logs else None


def active_problem(userid: int) -> dict | None:
    if not (log := fetch_last_log(userid)):
        return None
    if log['status'] != 'Ongoing':
        return None
    return {
        'url': log['prob_url'],
        'tag': log['prob_tag'],
        'name': log['prob_name']
    }


def update_stats(userid: int, stats: dict):
    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE gitgud
            SET statistics = %s
            WHERE userid = %s
        """, (json.dumps(stats), str(userid)))


def fetch(userid: int):
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT * FROM gitgud
            WHERE userid = %s
        """, (str(userid),))

        if not (row := cursor.fetchone()):
            return None
        else:
            return dict(row)


def end(userid: int, finish_time: int = None) -> int:
    log = fetch_last_log(userid)
    with get_cursor() as cursor:
        if not finish_time:
            status = "Fail"
        else:
            status = "Ok"
            time_spent = finish_time - log['issue_time']
            finish_time = str(finish_time)
            cursor.execute("""
                UPDATE gitgud
                SET solved = solved + 1
                WHERE userid = %s
            """, (str(userid),))

        cursor.execute("""
            UPDATE gitlog
            SET finish_time = %s, status = %s
            WHERE id = %s
        """, (finish_time, status, log['id']))

    delta = 0
    info = fetch(userid)
    stats = info['statistics'][log['prob_tag']]

    randnum = random.randint(-5, 5)
    if status == "Fail":
        delta = min(-4, -AVG_DELTA + randnum)
        if stats['tries'] < INITIAL_TRIES:
            delta = int(1.5 * delta)
        if stats['rr'] > 0 or stats['elo'] == 800:
            delta = max(delta, -stats['rr'])
    else:
        delta = AVG_DELTA + randnum
        if time_spent <= 10 * 60:
            delta += 10
        elif time_spent <= 25 * 60:
            delta += 5
        elif time_spent >= 80 * 60:
            delta -= 15
        elif time_spent >= 50 * 60:
            delta -= 10
        if stats['tries'] < INITIAL_TRIES:
            delta *= 2
        delta = max(4, delta)

    stats['rr'] += delta
    stats['streak'] = (status == "Ok") * (stats['streak'] + 1)

    if stats['rr'] >= MAX_RR:
        stats['elo'] += 100
        stats['rr'] -= MAX_RR
    elif stats['rr'] < 0:
        stats['elo'] -= 100
        stats['rr'] += MAX_RR

    stats['tries'] += 1
    update_stats(userid, info['statistics'])

    return delta
