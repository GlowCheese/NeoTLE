import json
import logging
import requests
import datetime as dt

from lv0 import *

logger = logging.getLogger(__name__)
URL_BASE = 'https://clist.by/api/v4'


async def query():
    start = dt.datetime.utcnow() - dt.timedelta(days=30)
    start_str = start.strftime("%Y-%m-%dT%H%%3A%M%%3A%S")
    url = f"{URL_BASE}/contest?resource=codeforces.com"\
          f"&start__gte={start_str}&{CLIST_TOKEN}"
    
    logger.info(f"Querying clist.by with start__gte={start_str}...")

    resp = requests.get(url)
    if resp.status_code == 200:
        resp = resp.json()['objects']
        db_file = open(CONTESTS_DB, 'w')
        json.dump({'objects': resp}, db_file)
    else:
        logger.error(f"Query failed. Switching to local cache...")
        db_file = open(CONTESTS_DB, 'r')
        resp = json.load(db_file)['objects']
    logger.info(f"Found {len(resp)} contests")

    return [ContestRound(contest) for contest in resp]