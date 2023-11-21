import os
import json
import logging
import asyncio
import requests
import functools
import datetime as dt

from pathlib import Path
from urllib.parse import urlencode

# local imports
from core.constants import *
from util.error_handler import *


logger = logging.getLogger(__name__)
URL_BASE = 'https://clist.by/api/v4/'
_CLIST_API_TIME_DIFFERENCE = 30 * 60  # seconds


def ratelimit(f):
    tries = 4
    @functools.wraps(f)
    async def wrapped(*args, **kwargs):
        for i in range(tries):
            try:
                return await f(*args, **kwargs)
            except (CallLimitExceededError, ClistClientError) as e:
                logger.info(f'Try {i+1}/{tries} at query failed.')
                if i < tries - 1:
                    await asyncio.sleep(2 + i/2)
                    logger.info(f'Retrying...')
                else:
                    logger.info(f'Aborting.')
                    raise e
    return wrapped


@ratelimit
async def _query_clist_api(path, data):
    url = URL_BASE + path
    if data is None:
        url += '?' + CLIST_TOKEN
    else:
        url += '?'+ str(urlencode(data))
        url+='&' + CLIST_TOKEN
    print("Calling Clist : "+url)
    try:
        resp = requests.get(url)
        if resp.status_code != 200:
            if resp.status_code == 429:
                raise CallLimitExceededError
            else:
                raise TrueApiError
        return resp.json()
    except Exception as e:
        logger.error(f'Request to Clist API encountered error: {e!r}')
        raise ClistClientError from e
    

def _query_api():
    contests_start_time = dt.datetime.utcnow() - dt.timedelta(days=2)
    contests_start_time_string = contests_start_time.strftime(
        "%Y-%m-%dT%H%%3A%M%%3A%S")
    url = URL_BASE + '/contest?limit=200&start__gte=' + \
        contests_start_time_string + '&' + CLIST_TOKEN

    try:
        resp = requests.get(url)
        if resp.status_code != 200:
            raise ClistClientError
        return resp.json()['objects']
    except Exception as e:
        logger.error(f'Request to Clist API encountered error: {e!r}')
        raise ClistClientError from e
    

def cache(forced=False):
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