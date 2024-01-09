import json
import logging
import requests
import datetime as dt
from pathlib import Path


from lv0.constants import *
from lv0.error_handler import *

logger = logging.getLogger(__name__)
URL_BASE = 'https://clist.by/api/v4'
_CLIST_API_TIME_DIFFERENCE = 10 * 60  # seconds


def _query_api():
    start = dt.datetime.utcnow() - dt.timedelta(days=20)
    start_str = start.strftime("%Y-%m-%dT%H%%3A%M%%3A%S")
    url = f"{URL_BASE}/contest?resource=codeforces.com"\
          f"&start__gte={start_str}&{CLIST_TOKEN}"

    resp = requests.get(url)
    if resp.status_code != 200:
        if resp.status_code == 429:
            raise CallLimitError("clist")
        else:
            raise ApiClientError("clist")
           
    return resp.json()['objects']
    

def cache(forced):
    current_time_stamp = dt.datetime.utcnow().timestamp()
    db_file = Path(CONTESTS_DB)

    db = None
    try:
        with db_file.open() as f:
            db = json.load(f)
    except BaseException:
        pass

    last_time_stamp = db['querytime'] if db and db['querytime'] else 0

    if not forced and current_time_stamp - \
            last_time_stamp < _CLIST_API_TIME_DIFFERENCE:
        return

    contests = _query_api()
    db = {}
    db['querytime'] = current_time_stamp
    db['objects'] = contests
    with open(db_file, 'w') as f:
        json.dump(db, f)

def time_in_seconds(time_str):
    time = dt.datetime.strptime(time_str,'%Y-%m-%dT%H:%M:%S')
    return int((time-dt.datetime(1970,1,1)).total_seconds())