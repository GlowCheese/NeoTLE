import time
import sqlite3

from lv0 import *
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



#-----------------#
# Duelist methods #
#-----------------#

def create_duelist(userid: int) -> None:
    """
    Create a new duelist with `userid`.
    """
    duelist.document(str(userid)).set({
        'elo': 1200,
        'wins': 0,
        'losses': 0,
        'draws': 0,
        'fans': 0,
        'views': 0,
        'streak': 0,
        'best_streak': 0,
        'logs': []
    })


def get_elo(info: dict) -> int:
    return info['elo'] if info['total'] >= 15 else "Unrated"


def get_duelist(userid: int) -> dict[str] | None:
    """
    Return a `dict` with keys `name` and `url` of active problem.
    """
    doc = duelist.document(str(userid)).get()
    if result := doc.to_dict():
        result['total'] = result['wins'] + result['losses'] + result['draws']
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
    info = duelist.document(str(userid)).get().to_dict()

    if result == "Win": info['wins'] += 1; info['streak'] += 1
    if result == "Loss": info['losses'] += 1; info['streak'] = 0
    if result == "Draw": info['draws'] += 1
    if new_fan: info['fans'] += 1
    if new_view: info['views'] += 1
    info['elo'] += delta
    info['best_streak'] = max(info['best_streak'], info['streak'])

    duelist.document(str(userid)).update(info)


#-----------------#
# Useful Wrappers #
#-----------------#
    
def duel_register():
    def guard(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            userid = inter.author.id
            if not get_duelist(userid):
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

    duelist.document(str(challenger)).update({
        'logs': firestore.ArrayUnion([newlog.id])
    })
    duelist.document(str(challengee)).update({
        'logs': firestore.ArrayUnion([newlog.id])
    })


def cancel_all_pending_logs():
    """
    Cancel all pending duel logs.
    """

    for doc in duellog.stream():
        if doc.get('status') == "Pending":
            doc.reference.update({'status': 'Cancelled'})


def time_spent(log: dict) -> int | None:
    """
    Return the time spent on a duel match.
    """

    try:
        return log['finish_time'] - log['issue_time']
    except KeyError:
        return None


def fetch_logs(userid: int) -> list[dict]:
    doc = duelist.document(str(userid)).get()
    if not (logs := doc.get('logs')): return []
    res = [duellog.document(log_id).get().to_dict() for log_id in logs]
    return list(reversed(res))


def fetch_last_log(userid: int) -> dict[str]:
    logs = fetch_logs(userid)
    return logs[0] if logs else None


def update_last_log(userid: int, newlog: dict):
    doc = duelist.document(str(userid)).get()
    logs = doc.get('logs')
    duellog.document(logs[-1]).update(newlog)


def update_problemset(userid: int, problems: list[Problem]):
    update_last_log(userid, {
        'problems': {
            prob.long_name: {
                'url': prob.url,
                'rating': prob.rating,
                'contestId': prob.contestId,
                'solved': 0,
            }
            for prob in problems
        }
    })


def format_log(userid: int, log: dict) -> dict:
    if log['challenger'] == userid:
        log['opponent'] = log['challengee']
    else:
        log['opponent'] = log['challenger']

    if log['status'] == "Win":
        log['status'] = "Loss"
    elif log['status'] == "Loss":
        log['status'] = "Win"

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
        log and log['status'] 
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