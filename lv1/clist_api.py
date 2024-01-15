import logging
import requests
import datetime as dt

from lv0 import *
from disnake.ext import tasks

logger = logging.getLogger(__name__)
URL_BASE = 'https://clist.by/api/v4'


contests: list[ContestRound] = []
def fetch(): return contests.copy()

@tasks.loop(minutes=5)
async def contests_cache_task():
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
    resp = resp.json()['objects']

    global contests
    contests = [ContestRound(contest) for contest in resp]


def start_caching():
    contests_cache_task.start()

def stop_caching():
    contests_cache_task.stop()