import json
import logging
import requests

from collections import defaultdict
from datetime import datetime, timedelta, UTC

from lv0.rounds import ContestRound
from constants import CLIST_TOKEN, CONTESTS_DB


logger = logging.getLogger(__name__)
URL_BASE = 'https://clist.by/api/v4'

SUPPORTED_RESOURCES = [
    "atcoder.jp",
    "codeforces.com"
]


cache: dict[str, list[ContestRound]] = {}
last_query = defaultdict(float)


def query(resource):
    now = datetime.now(UTC)

    if now.timestamp() - last_query[resource] >= 3600:
        last_query[resource] = now.timestamp()

        start = now - timedelta(days=15)
        start_str = start.strftime("%Y-%m-%dT%H%%3A%M%%3A%S")
        url = (
            f"{URL_BASE}/contest?resource={resource}"
            f"&start__gte={start_str}&{CLIST_TOKEN}"
        )

        db_file = open(CONTESTS_DB, "r")
        data = json.load(db_file)

        try:
            resp = requests.get(url, timeout=8)
            assert resp.status_code == 200
            resp = resp.json()['objects']
            data[resource] = resp
            db_file = open(CONTESTS_DB, "w")
            json.dump(data, db_file)
        except Exception:
            pass

        cache[resource] = [
            ContestRound(contest)
            for contest in data[resource]
        ]

    return cache[resource]


def future(resources=SUPPORTED_RESOURCES):
    return [
        contest
        for resource in resources
        for contest in query(resource)
        if contest.startTime > datetime.now()
    ]


def active(resources=SUPPORTED_RESOURCES):
    return [
        contest
        for resource in resources
        for contest in query(resource)
        if contest.startTime <= datetime.now() <= contest.endTime
    ]


def finished(resources=SUPPORTED_RESOURCES):
    return [
        contest
        for resource in resources
        for contest in query(resource)
        if contest.endTime < datetime.now()
    ]
