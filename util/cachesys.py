import asyncio
import logging
from db import cachedb
from util import cf_api
from disnake.ext import commands
from util.cachedat import contestdat, problemdat, userdat
from util.errors import ClientError, CallLimitExceededError

logger = logging.getLogger(__name__)



async def cache_problemset():
    try:
        problems, _ = await cf_api.problemset.problems()
        cachedb.problem.truncate_table()
        for problem in problems:
            cachedb.problem.insert(problem)
        problemdat.refresh()
    except Exception as e:
        logger.error(f'Unable to cache problemset: {e!r}')
        raise

async def cache_contests():
    try:
        contests = await cf_api.contest.list()
        cachedb.contest.truncate_table()
        for contest in contests:
            cachedb.contest.insert(contest)
        contestdat.refresh()
    except Exception as e:
        logger.error(f'Unable to cache contests: {e!r}')
        raise



""" ================================================== """
""" |                 CACHING SYSTEM                 | """
""" ================================================== """

class CacheSystem(commands.Cog, description = "Bot API caching system"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.task = None
        self.queue = asyncio.Queue()

    @commands.Cog.listener()
    async def on_ready(self):
        userdat.refresh()
        self.task = asyncio.create_task(self.renew_database())

    async def renew_database(self):
        while True:
            try:
                await cache_contests()
                await cache_problemset()
                logger.info(f'Database renewed.')
            except (ClientError, CallLimitExceededError):
                logger.error(f'Unable to renew database: Codeforces API Error.')
            except Exception as e:
                logger.error(f'Unnable to renew database: {e}')

            await asyncio.sleep(2 * 60 * 60)



def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(CacheSystem(bot))