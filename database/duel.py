import time
import sqlite3

from lv0 import *
from ast import literal_eval
from database import _client
from lv1.wrapper import handle_check
from firebase_admin import firestore

logger = logging.getLogger(__name__)
GAME_MODES = ["classic", "tictactoe"]


duelist = _client.collection('duelist')
duellog = _client.collection('duellog')
_conn = sqlite3.connect(DUELING_DB)
_conn.row_factory = namedtuple_factory
_conn.execute("""
    CREATE TABLE IF NOT EXISTS duelist (
        userid      TEXT PRIMARY KEY,
        elo         INTEGER,
        wins        INTEGER,
        losses      INTEGER,
        draws       INTEGER,
        fans        INTEGER,
        views       INTEGER,
        streak      INTEGER,
        best_streak INTEGER,
        logs        TEXT
    )
""")
_conn.execute("""
    CREATE TABLE IF NOT EXISTS duellog (
    id              TEXT PRIMARY KEY,
    challenger      TEXT,
    challengee      TEXT,
    mode            TEXT,
    issue_time      TEXT,
    finish_time     TEXT,
    status          TEXT,
    problems        TEXT
    )
""")


#------------------------------------#
#     Caching data from Firestore    #
#------------------------------------#

for doc in duelist.get():
    data = doc.to_dict()
    logs = ";".join(data['logs'])
    _conn.execute("""
        INSERT OR REPLACE INTO duelist (userid, elo, wins, losses, draws, fans, views, streak, best_streak, logs)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (doc.id, data['elo'], data['wins'], data['losses'], data['draws'], data['fans'], data['views'], data['streak'], data['best_streak'], logs))
    _conn.commit()

for doc in duellog.get():
    data = doc.to_dict()
    finish_time = str(data['finish_time']) if 'finish_time' in data else None
    problems = str(data['problems']) if 'problems' in data else None
    _conn.execute("""
        INSERT OR REPLACE INTO duellog (id, challenger, challengee, mode, issue_time, finish_time, status, problems)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (doc.id, str(data['challenger']), str(data['challengee']), data['mode'], str(data['issue_time']), finish_time, data['status'], problems))
    _conn.commit()


#-----------------#
# Duelist methods #
#-----------------#
    
def has_duelist(userid: int) -> bool:
    """
    Check if `userid` exists in duelist database.
    """

    cursor = _conn.execute("""
        SELECT userid FROM duelist
        WHERE userid = ?
    """, (str(userid),))
    return cursor.fetchone() is not None


def create_duelist(userid: int) -> None:
    """
    Create a new duelist with `userid`.
    """
    duelist.document(str(userid)).set({
        'elo': 1200,
        'wins': 0, 'losses': 0, 'draws': 0,
        'fans': 0, 'views': 0,
        'streak': 0, 'best_streak': 0,
        'logs': []
    })
    _conn.execute("""
        INSERT INTO duelist (userid, elo, wins, losses, draws, fans, views, streak, best_streak, logs)
        VALUES (?, 1200, 0, 0, 0, 0, 0, 0, 0, '')
    """, (str(userid),))
    _conn.commit()


def get_elo(info: dict) -> int:
    return info['elo'] if info['total'] >= 15 else "Unrated"


def get_duelist(userid: int) -> dict[str] | None:
    """
    Return a `dict` with keys `name` and `url` of active problem.
    """
    cursor = _conn.execute("""
        SELECT * FROM duelist WHERE userid = ?
    """, (str(userid),))
    if result := cursor.fetchone():
        result = result._asdict()
        result['userid'] = int(result['userid'])
        result['total'] = result['wins'] + result['losses'] + result['draws']
        result['logs'] = get_log_ids(userid)
        return result
    return None


def update_duelist(
    userid: int, *,
    delta: int = 0,
    result: str = "",
    new_fan: bool = False,
    new_view: bool = False
) -> None:
    """
    Update the `duelist` with given parameters.
    """
    info = get_duelist(userid)
    info.pop('total')

    if result == "Win":
        info['wins'] += 1
        info['streak'] += 1
    if result == "Loss":
        info['losses'] += 1
        info['streak'] = 0
    if result == "Draw":
        info['draws'] = 1
    info['fans'] += new_fan
    info['views'] += new_view
    info['elo'] += delta
    info['best_streak'] = max(info['best_streak'], info['streak'])

    duelist.document(str(userid)).update(info)
    _conn.execute("""
        UPDATE duelist SET
        elo = ?, wins = ?, losses = ?, draws = ?, fans = ?, views = ?, streak = ?, best_streak = ?
        WHERE userid = ?
    """, (info['elo'], info['wins'], info['losses'], info['draws'], info['fans'], info['views'], info['streak'], info['best_streak'], str(userid)))
    _conn.commit()


#-----------------#
# Useful Wrappers #
#-----------------#
    
def duel_register():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            userid = inter.author.id
            if not has_duelist(userid):
                create_duelist(userid)
            await fun(self, inter, *args, **kwargs)
        return handle_check()(f)
    return guard

def has_ongoing_duel():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            userid = inter.author.id
            log = fetch_last_log(userid)
            if not log or log['status'] != "Ongoing":
                raise OrdinaryWarning(f"<@{userid}> doesn't have any ongoing duel!")
            await fun(self, inter, *args, **kwargs)
        return duel_register()(f)
    return guard


#-----------------#
# Duellog methods #
#-----------------#
    
def get_log_ids(userid: int) -> list[str]:
    cursor = _conn.execute("""
        SELECT logs FROM duelist WHERE userid = ?
    """, (str(userid),))
    res = cursor.fetchone().logs.split(';')
    return res if res[0] else []


def add_log_id(userid: int, log_id: str):
    """
    Add a new log id to `logs` list of current `userid`.
    """

    duelist.document(str(userid)).update({
        'logs': firestore.ArrayUnion([log_id])
    })
    log_ids = get_log_ids(userid) + [log_id]
    _conn.execute("""
        UPDATE duelist
        SET logs = ?
        WHERE userid = ?
    """, (";".join(log_ids), str(userid)))


def new_log_entry(challenger: int, challengee: int, mode: str):
    """
    Create new duellog entry for specified `userid`.
    """

    newlog = duellog.document()
    newlog.set({
        'challenger': challenger,
        'challengee': challengee,
        'mode': mode,
        'issue_time': int(time.time()),
        'status': 'Pending'
    })
    _conn.execute("""
        INSERT INTO duellog (id, challenger, challengee, mode, issue_time, status)
        VALUES (?, ?, ?, ?, ?, 'Pending')
    """, (newlog.id, str(challenger), str(challengee), mode, str(int(time.time()))))

    add_log_id(challenger, newlog.id)
    add_log_id(challengee, newlog.id)
    _conn.commit()
    

def cancel_all_pending_logs():
    """
    Cancel all pending duel logs.
    """

    for doc in duellog.get():
        if doc.get('status') != "Pending": continue
        doc.reference.update({'status': 'Cancelled'})
        _conn.execute("""
            UPDATE duellog
            SET status = 'Cancelled'
            WHERE id = ?
        """, (doc.id,))
    _conn.commit()
                          

def time_spent(log: dict) -> int | None:
    """
    Return the time spent on a duel match.
    """

    return None if not log['finish_time'] \
    else log['finish_time'] - log['issue_time']


def fetch_logs(userid: int) -> list[dict]:
    log_ids = get_log_ids(userid)
    res = []
    for log_id in reversed(log_ids):
        cursor = _conn.execute("""
            SELECT * FROM duellog
            WHERE id = ?
        """, (log_id,))
        if log := cursor.fetchone():
            log = log._asdict()
            log['challenger'] = int(log['challenger'])
            log['challengee'] = int(log['challengee'])
            log['issue_time'] = int(log['issue_time'])
            if log['finish_time']:
                log['finish_time'] = int(log['finish_time'])
            if log['problems']:
                log['problems'] = literal_eval(log['problems'])
            res.append(log)
    return res


def fetch_last_log(userid: int) -> dict[str]:
    logs = fetch_logs(userid)
    return logs[0] if logs else None


def update_status(userid: int, status: str, finish_time: int = None):
    log_id = get_log_ids(userid)[-1]
    duellog.document(log_id).update({'status': status})
    _conn.execute("""
        UPDATE duellog
        SET status = ?
        WHERE id = ?
    """, (status, log_id))
    if finish_time:
        duellog.document(log_id).update({'finish_time': finish_time})
        _conn.execute("""
            UPDATE duellog
            SET finish_time = ?
            WHERE id = ?
        """, (str(finish_time), log_id))
    _conn.commit()


def update_problemset(userid: int, problems: list[Problem]):
    log_id = get_log_ids(userid)[-1]
    problems = {
        prob.long_name: {
            'url': prob.url,
            'rating': prob.rating,
            'contestId': prob.contestId,
            'solved': 0,
        }
        for prob in problems
    }
    duellog.document(log_id).update({'problems': problems})
    _conn.execute("""
        UPDATE duellog
        SET problems = ?
        WHERE id = ?
    """, (str(problems), log_id))


def opposite_status(status: str) -> str:
    if status == "Win": return "Loss"
    if status == "Loss": return "Win"
    return status


def format_log(userid: int, log: dict) -> dict:
    if log['challenger'] == userid:
        log['opponent'] = log['challengee']
    else:
        log['opponent'] = log['challenger']
        log['status'] = opposite_status(log['status'])

    log.pop('challenger')
    log.pop('challengee')
    log['time_spent'] = time_spent(log)
    return log

def fetch_formatted_logs(userid: int, status: str = None) -> list[dict]:
    res = fetch_logs(userid)
    for log in res: format_log(userid, log)
    return [log for log in res if not status or log['status'] == status]


#--------------#
# Duel Manager #
#--------------#

class DuelistBusy(OrdinaryWarning):
    def __init__(self, userid: int):
        super().__init__(f"<@{userid}> is already in a duel!")


# userid: (mode, time, rating)
_queue: dict[int, tuple[str, int, int]] = {}

def check_available_for_duel(userid: int):
    log = fetch_last_log(userid)
    if userid in _queue or (
        log and log["status"] 
        in ["Pending", "Ongoing"]
    ): raise DuelistBusy(userid)
    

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
    return queue_points + time_points_1 + time_points_2 + delta_points


async def matching_loop():
    global fixed_time
    
    while True:
        await asyncio.sleep(1)
        if len(_queue) < 2: continue

        max_points = 0
        fixed_time = int(time.time())
        fixed_queue = list(_queue.items())
        queue_by_mode = {mode: [] for mode in GAME_MODES}
        for userid, (mode, time_, rating) in fixed_queue:
            queue_by_mode[mode].append((userid, (time_, rating)))

        for mode, queue in queue_by_mode.items():
            if len(queue) < 2: continue

            for j in range(1, len(queue)):
                for i in range(j):
                    duel1, duel2 = queue[i][1], queue[j][1]
                    points = _get_matching_points(duel1, duel2)
                    if points <= max_points: continue
                    max_points = points
                    result = (queue[i][0], queue[j][0])

        if random.randint(1, 100) <= max_points:
            mode = _queue[result[0]][0]
            new_log_entry(*result, mode)
            _queue.pop(result[0])
            _queue.pop(result[1])


async def wait_until_matched(userid: int, mode: str):
    global matching_task
    try:
        rating = get_duelist(userid)['elo']
        _queue[userid] = (mode, int(time.time()), rating)
        while userid in _queue: await asyncio.sleep(1)
    except asyncio.CancelledError:
        matching_task.cancel()
        matching_task = asyncio.create_task(matching_loop())
        raise
    finally:
        _queue.pop(userid, None)