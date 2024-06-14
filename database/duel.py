import json
import time
import logging

from disnake.ext import tasks

from lv0.common import INF
from cfobjs import Problem
from database import get_cursor


logger = logging.getLogger(__name__)
GAME_MODES = ["classic", "tictactoe"]
PLACEMENT_DUELS = 10


# ------------------- #
#    Create tables    #
# ------------------- #

with get_cursor() as cursor:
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
            logs           INTEGER [],
            room           INTEGER
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS duelroom (
            id             SERIAL PRIMARY KEY,
            mode           TEXT,
            owner          TEXT,
            message_id     TEXT,
            avg_rating     INTEGER,
            active         BOOLEAN,
            issue_time     TEXT,
            players        TEXT []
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


# --------------------- #
#    Duelist methods    #
# --------------------- #

def has_duelist(userid: int):
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT userid FROM duelist
            WHERE userid = %s
        """, (str(userid),))
        return cursor.fetchone() is not None


def create_duelist(userid: int, elo: int):
    with get_cursor() as cursor:
        cursor.execute("""
            INSERT INTO duelist
            VALUES (%s, %s, %s, 0, 0, 0, 0, 0, %s, NULL)
        """, (str(userid), elo, elo, []))


def fetch(userid: int) -> dict[str] | None:
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT * FROM duelist
            WHERE userid = %s
        """, (str(userid),))

        if not (result := cursor.fetchone()):
            return None

    result = dict(result)
    result['userid'] = int(result['userid'])
    result['total'] = result['wins'] + result['losses'] + result['draws']
    result.pop('logs')
    return result


def update_duelist(
    userid: int, *,
    delta: int = 0,
    result: str = "",
):
    info = fetch(userid)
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

    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE duelist
            SET elo = %s, max_elo = %s,
                wins = %s, losses = %s, draws = %s,
                streak = %s, best_streak = %s
            WHERE userid = %s
        """, (
            info['elo'], info['max_elo'],
            info['wins'], info['losses'], info['draws'],
            info['streak'], info['best_streak'],
            str(userid)
        ))


# ---------------------- #
#    Duelroom methods    #
# ---------------------- #

def in_room(userid: int) -> int | None:
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT room FROM duelist
            WHERE userid = %s
        """, (str(userid),))

        return cursor.fetchone()[0]


def create_room(owner: int, mode: str, avg_rating: int) -> int:
    now = int(time.time())
    
    with get_cursor() as cursor:
        cursor.execute("""
            INSERT INTO duelroom
            VALUES (DEFAULT, %s, %s, NULL, %s, FALSE, %s, %s)
            RETURNING id
        """, (mode, str(owner), avg_rating, str(now), []))

        room = cursor.fetchone()[0]
        cursor.execute("""
            UPDATE duelist
            SET room = %s
            WHERE userid = %s
        """, (room, str(owner)))
        
        return room


def join_room(userid: int, room: int):
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT room FROM duelist
            WHERE userid = %s
        """, (str(userid),))

        if cursor.fetchone()[0] is not None:
            return False

        cursor.execute("""
            UPDATE duelroom
            SET players = array_append(players, %s)
            WHERE id = %s
        """, (str(userid), room))

        cursor.execute("""
            UPDATE duelist
            SET room = %s
            WHERE userid = %s
        """, (room, str(userid)))

        return True


def leave_room(userid: int, room: int):
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT owner, players FROM duelroom
            WHERE id = %s
        """, (room,))

        owner, players = cursor.fetchone()
        if str(userid) in players:
            cursor.execute("""
                UPDATE duelroom
                SET players = array_remove(players, %s)
                WHERE id = %s
            """, (str(userid), room))
        elif str(userid) == owner:
            if not players:
                cursor.execute("""
                    UPDATE duelroom
                    SET owner = NULL
                    WHERE id = %s
                """, (room,))
            else:
                cursor.execute("""
                    UPDATE duelroom
                    SET owner = %s,
                        players = array_remove(players, %s)
                    WHERE id = %s
                """, (players[0], players[0], room))
        else:
            return False

        cursor.execute("""
            UPDATE duelist
            SET room = NULL
            WHERE userid = %s
        """, (str(userid),))

        return True
    

def set_message_id(room: int, message_id: int):
    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE duelroom
            SET message_id = %s
            WHERE id = %s
        """, (str(message_id), room))


def get_room(room: int) -> dict[str] | None:
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT * FROM duelroom
            WHERE id = %s
        """, (room,))

        if not (result := cursor.fetchone()):
            return None
        
    result = dict(result)
    if result['message_id']:
        result['message_id'] = int(result['message_id'])
    result['players'] = [int(userid) for userid in result['players']]

    if result['owner']:
        result['owner'] = int(result['owner'])
        result['players'] = [result['owner']] + result['players']

    return result


def destroy_room(room: int):
    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE duelist
            SET room = NULL
            WHERE room = %s
        """, (room,))

        cursor.execute("""
            UPDATE duelroom
            SET owner = NULL
            WHERE id = %s
        """, (room,))


@tasks.loop(minutes=3)
async def destroy_inactive_rooms():
    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE duelroom
            SET owner = NULL
            WHERE active = FALSE
              AND owner IS NOT NULL
              AND (CAST(issue_time AS INTEGER) <= (EXTRACT(EPOCH FROM NOW()) - 1800))
            RETURNING id
        """)

        if result := cursor.fetchall():
            room_ids = [row[0] for row in result]

            cursor.execute("""
                UPDATE duelist
                SET room = NULL
                WHERE room = ANY(%s)
            """, (room_ids,))

destroy_inactive_rooms.start()
    

# --------------------- #
#    Duellog methods    #
# --------------------- #

def get_log_ids(userid: int) -> list[str]:
    with get_cursor() as cursor:
        cursor.execute("""
            SELECT logs FROM duelist
            WHERE userid = %s
        """, (str(userid),))
        return cursor.fetchone()[0]


def add_log_id(userid: int, log_id: int):
    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE duelist
            SET logs = array_append(logs, %s)
            WHERE userid = %s
        """, (log_id, str(userid)))


def new_log_entry(room: int, challenger: int, challengee: int, mode: str):
    now = int(time.time())
    
    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE duelroom
            SET active = TRUE
            WHERE id = %s
        """, (room,))
        cursor.execute("""
            INSERT INTO duellog
            VALUES (DEFAULT, %s, %s, %s, %s, NULL, 'Ongoing', %s)
            RETURNING id
        """, (str(challenger), str(challengee), mode, str(now), []))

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


def fetch_logs(userid: int, count_: int = INF, raw: bool = True):
    log_ids = list(reversed(get_log_ids(userid)))[:count_]

    with get_cursor() as cursor:
        cursor.execute("""
            SELECT * from duellog
            WHERE id = ANY(%s)
            ORDER BY issue_time DESC
        """, (log_ids,))
        res = [dict(row) for row in cursor.fetchall()]
    
    for log in res:
        log['challenger'] = int(log['challenger'])
        log['challengee'] = int(log['challengee'])
        log['issue_time'] = int(log['issue_time'])
        if log['finish_time']:
            log['finish_time'] = int(log['finish_time'])
        if not raw:
            format_log(userid, log)

    return res


def fetch_last_log(userid: int) -> dict | None:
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
    with get_cursor() as cursor:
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


def update_status(userid: int, room: int, status: str, finish_time: int = None):
    destroy_room(room)
    
    log_id = get_log_ids(userid)[-1]
    if finish_time:
        finish_time = str(finish_time)
    with get_cursor() as cursor:
        cursor.execute("""
            UPDATE duellog
            SET status = %s,
                finish_time = %s
            WHERE id = %s
        """, (status, finish_time, log_id))
