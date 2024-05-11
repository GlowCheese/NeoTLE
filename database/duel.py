import json
import time
import atexit
import random
import asyncio
import logging

from ast import literal_eval
from dataclasses import dataclass
from firebase_admin import firestore

from database import top
from cfobjs import Problem
from database import _client, conn

from lv0.error_handler import OrdinaryWarning


logger = logging.getLogger(__name__)
GAME_MODES = ["classic", "tictactoe"]
PLACEMENT_DUELS = 10

duelist = _client.collection('duelist')
duellog = _client.collection('duellog')


# ------------- #
# Create tables #
# ------------- #

with conn.cursor() as cursor:
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS duelist (
            userid         TEXT PRIMARY KEY,
            elo            INTEGER,
            max_elo        INTEGER,
            wins           INTEGER,
            losses         INTEGER,
            draws          INTEGER,
            streak         INTEGER,
            best_streak    INTEGER,
            logs           INTEGER []
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS duellog (
            id             SERIAL PRIMARY KEY,
            challenger     TEXT,
            challengee     TEXT,
            mode           TEXT,
            issue_time     TEXT,
            finish_time    TEXT,
            status         TEXT,
            problems       JSONB []
        )
    """)
    cursor.execute("""
        UPDATE duellog
        SET status = 'Cancelled'
        WHERE status = 'Pending'
    """)


# --------------- #
# Duelist methods #
# --------------- #

def has_duelist(userid: int):
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT userid FROM duelist
            WHERE userid = %s
        """, (str(userid),))
        return cursor.fetchone() is not None


def create_duelist(userid: int, elo: int):
    with conn.cursor() as cursor:
        cursor.execute("""
            INSERT INTO duelist
            VALUES (%s, %s, %s, 0, 0, 0, 0, 0, %s)
        """, (str(userid), elo, elo, []))


def get_duelist(userid: int) -> dict[str] | None:
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT * FROM duelist
            WHERE userid = %s
        """, (str(userid),))

        if result := cursor.fetchone():
            result = dict(result)
            result['userid'] = int(result['userid'])
            result['total'] = result['wins'] + result['losses'] + result['draws']
            result.pop('logs')
            return result
        else:
            return None


def update_duelist(
    userid: int, *,
    delta: int = 0,
    result: str = "",
):
    info = get_duelist(userid)
    if result == "Win":
        info["wins"] += 1
        info["streak"] += 1
    if result == "Loss":
        info["losses"] += 1
        info["streak"] = 0
    if result == "Draw":
        info["draws"] += 1

    info["elo"] += delta
    info["max_elo"] = max(info["max_elo"], info["elo"])
    info["best_streak"] = max(info["best_streak"], info["streak"])

    with conn.cursor() as cursor:
        cursor.execute("""
            UPDATE duelist
            SET elo = %s,
                max_elo = %s,
                wins = %s,
                losses = %s,
                draws = %s,
                streak = %s,
                best_streak = %s
            WHERE userid = %s
        """, (
            info['elo'],
            info['max_elo'],
            info['wins'],
            info['losses'],
            info['draws'],
            info['streak'],
            info['best_streak'],
            str(userid)
        ))


# --------------- #
# Duellog methods #
# --------------- #

def get_log_ids(userid: int) -> list[str]:
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT logs FROM duelist
            WHERE userid = %s
        """, (str(userid),))
        return cursor.fetchone()[0]


def add_log_id(userid: int, log_id: int):
    with conn.cursor() as cursor:
        cursor.execute("""
            UPDATE duelist
            SET logs = array_append(logs, %s)
            WHERE userid = %s
        """, (log_id, str(userid)))


def new_log_entry(challenger: int, challengee: int, mode: str):
    with conn.cursor() as cursor:
        cursor.execute("""
            INSERT INTO duellog
            VALUES (DEFAULT, %s, %s, %s, %s, NULL, 'Pending', %s)
            RETURNING id
        """, (str(challenger), str(challengee), mode, int(time.time())), [])

        log_id = cursor.fetchone()[0]
        add_log_id(challenger, log_id)
        add_log_id(challengee, log_id)


def opposite_status(status: str) -> str:
    return {
        "Win": "Loss",
        "Loss": "Win"
    }.get(status, status)


def format_log(userid: int, log: dict) -> dict:
    if log['challenger'] == userid:
        log['opponent'] = log['challengee']
    else:
        log['opponent'] = log['challenger']
        log['status'] = opposite_status(log['status'])

    log.pop('challenger')
    log.pop('challengee')

    log['time_spent'] = None
    if log['finish_time']:
        log['time_spent'] = log['finish_time'] - log['issue_time']

    return log


def fetch_logs(userid: int, count_: int = None, raw: bool = True):
    res = []
    log_ids = get_log_ids(userid)

    with conn.cursor() as cursor:
        for log_id in reversed(log_ids):
            cursor.execute("""
                SELECT * from duellog
                WHERE id = %s
            """, (log_id,))

            log = dict(cursor.fetchone())
            log['challenger'] = int(log['challenger'])
            log['challengee'] = int(log['challengee'])
            log['issue_time'] = int(log['issue_time'])
            if log['finish_time']:
                log['finish_time'] = int(log['finish_time'])
            res.append(log if raw else format_log(userid, log))
            if count_ and len(res) == count_:
                break

    return res


def fetch_last_log(userid: int) -> dict[str]:
    logs = fetch_logs(userid, 1)
    return logs[0] if logs else None


def attach_problemset(userid: int, problems: list[Problem]):
    problems = [{
        'name': prob.long_name,
        'rating': prob.rating,
        'url': prob.url,
        'contestId': prob.contestId,
        'solved': 0
    } for prob in problems]
    update_problemset(userid, problems)


def update_problemset(userid: int, problems: list[dict]):
    log_id = get_log_ids(userid)[-1]
    with conn.cursor() as cursor:
        cursor.execute("""
            UPDATE duellog
            set problems = %s
            WHERE id = %s
        """, ([], log_id))

        for problem in problems:
            cursor.execute("""
                UPDATE duellog
                SET problems = array_append(problems, %s)
                WHERE id = %s
            """, (json.dumps(problem), log_id))


def update_status(userid: int, status: str, finish_time: int = None):
    log_id = get_log_ids(userid)[-1]
    with conn.cursor() as cursor:
        if finish_time:
            finish_time = str(finish_time)
        cursor.execute("""
            UPDATE duellog
            SET status = %s,
                finish_time = %s
            WHERE id = %s
        """, (status, finish_time, log_id))


# ------------ #
# Duel Manager #
# ------------ #

class DuelistBusy(OrdinaryWarning):
    def __init__(self, userid: int):
        super().__init__(f"<@{userid}> is already in a duel!")


# userid: (mode, time, rating)
_queue: dict[int, tuple[str, int, int]] = {}


def check_available_for_duel(userid: int):
    log = fetch_last_log(userid)
    if log and log["status"] \
            in ["Pending", "Ongoing"]:
        raise DuelistBusy(userid)


fixed_time: int = 0
matching_task: asyncio.Task = None


def _get_time_points(time: int) -> float:
    return 10 if time > 50 \
        else -2 + 0.25 * (time - 2)


def _get_delta_points(delta: int) -> float:
    return -5 if delta > 270 \
        else 20 - 0.1 * (delta - 20)


def _get_queue_points(size: int) -> float:
    return 10 if size > 13 \
        else int(-5 + 1.5 * (size - 3))


def _get_matching_points(
    duel1: tuple[str, int, int],
    duel2: tuple[str, int, int]
) -> int:
    queue_points = _get_queue_points(len(_queue))
    time_points_1 = _get_time_points(fixed_time - duel1[0])
    time_points_2 = _get_time_points(fixed_time - duel2[0])
    delta_points = _get_delta_points(abs(duel1[1] - duel2[1]))
    return 10 + queue_points + time_points_1 + time_points_2 + delta_points


async def matching_loop():
    global fixed_time

    while True:
        await asyncio.sleep(1)
        if len(_queue) < 2:
            continue

        max_points = 0
        fixed_time = int(time.time())
        fixed_queue = list(_queue.items())
        queue_by_mode = {mode: [] for mode in GAME_MODES}
        for userid, (mode, time_, rating) in fixed_queue:
            queue_by_mode[mode].append((userid, (time_, rating)))

        for mode, queue in queue_by_mode.items():
            if len(queue) < 2:
                continue

            max_points = 0
            for j in range(1, len(queue)):
                for i in range(j):
                    duel1, duel2 = queue[i][1], queue[j][1]
                    points = _get_matching_points(duel1, duel2)
                    if points <= max_points:
                        continue
                    max_points = points
                    result = (queue[i][0], queue[j][0])

            if random.randint(1, 100) <= max_points:
                new_log_entry(*result, mode)
                _queue.pop(result[0])
                _queue.pop(result[1])


async def wait_until_matched(userid: int, mode: str):
    global matching_task
    try:
        rating = get_duelist(userid)['elo']
        _queue[userid] = (mode, int(time.time()), rating)
        while userid in _queue:
            await asyncio.sleep(1)
    except asyncio.CancelledError:
        if matching_task:
            matching_task.cancel()
            matching_task = asyncio.create_task(matching_loop())
        raise
    finally:
        _queue.pop(userid, None)
