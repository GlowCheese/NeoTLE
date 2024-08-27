import time
import asyncio
import logging
import aiohttp

from bs4 import BeautifulSoup
from disnake.ext import tasks
from aiohttp.client import ClientSession

from . import cf_api
from database import authordb
from lv0.common import log_error
from lv1.subfilter import SubFilter
from cfobjs import Contest, Problem, Ranklist, User

logger = logging.getLogger(__name__)


class BotUnreadyError(cf_api.TrueApiError):
    def __init__(self):
        super().__init__(
            "NeoTLE is not ready yet. "
            "Please try again later!"
        )


class problem:
    _data: list[Problem] = []

    @staticmethod
    @tasks.loop(hours=5)
    async def _caching():
        data = problem._data
        while True:
            try:
                data[:] = await cf_api.problemset.problems()
                assert len(data) > 0
                break
            except Exception as e:
                log_error(logger, "problem.caching failed", e)
                logger.info("Retrying in 60 seconds...")
                await asyncio.sleep(60)
        logger.info(f"Problemset cached: {len(data)} problems")

    @staticmethod
    async def info(contest_id: int = None, args: str = "") -> list[Problem]:
        data = problem._data.copy()
        if not data:
            raise BotUnreadyError()
        if contest_id:
            data = [p for p in data if p.contestId == contest_id]
        if not args:
            return data
        return SubFilter(args).parse(data)


class user:
    _data: dict[str, tuple[User, int]] = {}

    @staticmethod
    async def update(handles: list[str], all=True):
        data = user._data
        if not all:
            handles = [handle for handle in handles if handle in data]
        now = int(time.time())

        users = await cf_api.user.info(handles)
        for handle, cf in zip(handles, users):
            data[handle] = (cf, now)
        logger.info(f"Users cached: {len(handles)}")

    @staticmethod
    async def info(handles: list[str]):
        data = user._data
        now = int(time.time())

        if uncached := [
            handle for handle in handles
            if handle not in data
            or now - data[handle][1] > 36000
        ]:
            await user.update(uncached)

        return [data[handle][0] for handle in handles]


class contest:
    _data: list[Contest] = []

    @staticmethod
    @tasks.loop(hours=5)
    async def _caching() -> list[Contest]:
        data = contest._data
        while True:
            try:
                data[:] = await cf_api.contest.info()
                assert len(data) > 0
                await author.monitor(data)
                break
            except Exception as e:
                log_error(logger, "contest.caching failed", e)
                logger.info("Retrying in 60 seconds...")
                await asyncio.sleep(60)
        logger.info(f"Contests cached: {len(data)} contests")

    @staticmethod
    async def info(contests: list[int] = []) -> list[Contest]:
        data = contest._data
        if not data:
            raise BotUnreadyError()
        if not contests:
            return data.copy()
        return [contest for contest in data if contest.id in contests]

    @staticmethod
    async def latest() -> list[Contest]:
        data = contest._data
        now = int(time.time())

        if not data:
            raise BotUnreadyError()

        res: list[Contest] = []
        for contest_ in data:
            if contest_.endTime >= now:
                continue
            if res:
                if contest_.startTime == res[0].startTime:
                    res.append(contest_)
                else:
                    break
            else:
                res.append(contest_)
        return res


class ranklist:
    _data: list[tuple[Ranklist, int]] = []

    @staticmethod
    async def info(contest_id: int) -> Ranklist:
        data = ranklist._data
        now = int(time.time())

        for i in range(len(data)):
            if data[i][0].contest.id != contest_id:
                continue
            try:
                assert now - data[i][1] >= 300
                rl = await cf_api.ranklist.info(contest_id)
                data[i] = (rl, now)
                return rl
            except BaseException:
                return data[i][0]
        else:
            try:
                rl = await cf_api.ranklist.info(contest_id)
                data.append((rl, now))
                if len(data) > 20:
                    data.pop(0)
                return rl
            except Exception as e:
                raise BotUnreadyError() from e

    @staticmethod
    async def top() -> Ranklist:
        contests = await contest.latest()
        return await ranklist.info(contests[0].id)

    firstSkip = True
    _monitored = set()

    @staticmethod
    @tasks.loop(minutes=10)
    async def monitor():
        try:
            contests = await contest.latest()
        except BotUnreadyError:
            return
        for contest_ in contests:
            try:
                assert contest_.id not in ranklist._monitored
                changes = await cf_api.contest.ratingChanges(contest_.id)
                ranklist._monitored.add(contest_.id)
                if ranklist.firstSkip:
                    continue
                await user.update([change.handle for change in changes], False)
            except BaseException:
                continue
        ranklist.firstSkip = False


class author:
    @staticmethod
    async def monitor(contests: list[Contest]):
        now = int(time.time())
        contests = [
            contest_.id for contest_ in contests
            if contest_.endTime >= now
            and authordb.get_authors(contest_.id) is None
        ]
        if len(contests) == 0: return

        url = "https://mirror.codeforces.com/contests"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as resp:
                    if resp.status != 200 or url != str(resp.url):
                        raise cf_api.ApiClientError()

                    html = await resp.text()
                    soup = BeautifulSoup(html, 'html.parser')

                    contests = [2001, 2004, 2006]
                    for contest_id in contests:
                        tr = soup.find("tr", {"data-contestid": str(contest_id)})
                        result = tr.find_all('a', class_='rated-user')
                        result = [author.text for author in result]
                        authordb.new_entry(contest_id, result)

        except Exception as e:
            log_error(logger, "author.monitor failed", e)


problem._caching.start()
contest._caching.start()
ranklist.monitor.start()
