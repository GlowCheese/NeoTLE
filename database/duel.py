import time

from database import _client
from lv0.components import Problem
from firebase_admin import firestore
from lv0.error_handler import OrdinaryError

duelist = _client.collection("duelist")
duellog = _client.collection("duellog")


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
        'logs': []
    })


def get_duelist(userid: int) -> dict[str, str] | None:
    """
    Return a `dict` with keys `name` and `url` of active problem.
    """
    doc = duelist.document(str(userid)).get()
    return doc.to_dict()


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
    duelist.document(str(userid)).update({'elo': firestore.Increment(delta)})
    if result == "win":  duelist.document(str(userid)).update({'wins':   firestore.Increment(1)})
    if result == "loss": duelist.document(str(userid)).update({'losses': firestore.Increment(1)})
    if result == "draw": duelist.document(str(userid)).update({'draws':  firestore.Increment(1)})
    if new_fan:  duelist.document(str(userid)).update({'fans':  firestore.Increment(1)})
    if new_view: duelist.document(str(userid)).update({'views': firestore.Increment(1)})


#-----------------#
# Duellog methods #
#-----------------#
    
def new_log_entry(challenger: int, challengee: int,
                  mode: str, problems: list[Problem]):
    """
    Create new duellog entry for specified `userid`.
    """

    newlog = duellog.document()
    newlog.set({
        'challenger': challenger,
        'challengee': challengee,
        'mode': mode,
        'problems': {
            prob.long_name: {
                'url': prob.url,
                'solved': 0,
            }
            for prob in problems
        },
        'issue_time': int(time.time()),
        'status': 'Ongoing'
    })

    duelist.document(str(challenger)).update({
        'logs': firestore.ArrayUnion([newlog.id])
    })
    duelist.document(str(challengee)).update({
        'logs': firestore.ArrayUnion([newlog.id])
    })


def time_spent(log: dict) -> int | None:
    """
    Return the time spent on a duel match.
    """

    if log['status'] == "Ongoing": return None
    return log['finish_time'] - log['issue_time']


def fetch_logs(userid: int) -> list[dict]:
    doc = duelist.document(str(userid)).get()
    if not (logs := doc.get('logs')): return []
    res = [duellog.document(log_id).get().to_dict() for log_id in logs]
    res.reverse()
    return res


def fetch_last_log(userid: int) -> dict[str]:
    logs = fetch_logs(userid)
    return logs[0] if logs else None


def update_last_log(userid: int, newlog: dict):
    doc = duelist.document(str(userid)).get()
    logs = doc.get('logs')
    duellog.document(logs[-1]).update(newlog)


def fetch_formatted_logs(userid: int, status: str = None) -> list[dict]:
    res = fetch_logs(userid)

    for log in res:
        if log['challenger'] == userid:
            log['opponent'] = log['challengee']
        else:
            log['opponent'] = log['challenger']
            if log['status'] == "Win":
                log['status'] = "Loss"
            elif log['status'] == "Loss":
                log['status'] = "Win"
            for _, prob in log['problems'].items():
                prob['solved'] = 3 - prob['solved']
        log['time_spent'] = time_spent(log)
        del log['challenger']
        del log['challengee']

    return [log for log in res if not status or log['status'] == status]


#--------------#
# Duel Manager #
#--------------#

class DuelistBusy(OrdinaryError):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)

_busy: set[int] = set()

def available_for_duel(userid: int) -> bool:
    if userid in _busy:
        raise DuelistBusy("You have already issued a challenge!")
    last_log = fetch_last_log(userid)
    if last_log and last_log['status'] == "Ongoing":
        raise DuelistBusy("You are already in a duel!")

def set_busy(userid: int, busy: bool) -> None:
    if busy: _busy.add(userid)
    else: _busy.discard(userid)