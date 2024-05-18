import json
import logging
import requests

from collections import defaultdict
from datetime import datetime, timedelta, UTC

from . import vnoj_api
from lv0.rounds import Round
from constants import CLIST_TOKEN, CONTESTS_DB


logger = logging.getLogger(__name__)
URL_BASE = 'https://clist.by/api/v4'

SUPPORTED_RESOURCES = [
    "codeforces.com",
    "atcoder.jp",
    "oj.vnoi.info",
    "leetcode.com",
    "codechef.com",
    "dmoj.ca",
]


cache: dict[str, list[Round]] = {}
last_query = defaultdict(float)


async def query(resource):
    now = datetime.now(UTC)

    if now.timestamp() - last_query[resource] >= 3600:
        db_file = open(CONTESTS_DB, "r")
        data = json.load(db_file)

        try:
            if resource == "oj.vnoi.info":
                resp = await vnoj_api.query()
                assert resp is not None
                data[resource] = resp
            else:
                start = now - timedelta(days=15)
                start_str = start.strftime("%Y-%m-%dT%H%%3A%M%%3A%S")
                url = (
                    f"{URL_BASE}/contest?resource={resource}"
                    f"&start__gte={start_str}&{CLIST_TOKEN}"
                )

                resp = requests.get(url, timeout=8)
                assert resp.status_code == 200
                resp = resp.json()['objects']
                data[resource] = resp

            db_file = open(CONTESTS_DB, "w")
            json.dump(data, db_file)
            last_query[resource] = now.timestamp()
        except Exception:
            if resource != "oj.vnoi.info":
                logger.error("ClistAPI query failed")
            # TODO: needs to fix vnoj_api

        cache[resource] = [
            Round(contest)
            for contest in data[resource]
        ]

    return cache[resource]


async def future(resources=SUPPORTED_RESOURCES):
    return sorted([
        contest
        for resource in resources
        for contest in await query(resource)
        if contest.startTime > datetime.now(UTC)
    ], key=lambda o: o.startTime)


async def active(resources=SUPPORTED_RESOURCES):
    return [
        contest
        for resource in resources
        for contest in await query(resource)
        if contest.startTime <= datetime.now(UTC) <= contest.endTime
    ]


async def finished(resources=SUPPORTED_RESOURCES):
    return sorted([
        contest
        for resource in resources
        for contest in await query(resource)
        if contest.endTime < datetime.now(UTC)
    ], key=lambda o: o.endTime, reverse=True)
