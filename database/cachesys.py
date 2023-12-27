import os
import asyncio
import logging
from disnake.ext import commands

# local imports
from database.cache import *
from util.error_handler import *

logger = logging.getLogger(__name__)


""" ================================================== """
""" |                 CACHING SYSTEM                 | """
""" ================================================== """

class CacheSystem(commands.Cog, description = "Bot API caching system"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.task = None

    @commands.Cog.listener()
    async def on_ready(self):
        self.task = asyncio.create_task(self.renew_database())

    async def renew_database(self):
        forced = True
        while True:
            try:
                await userdat.self_cache()
                await problemdat.self_cache()
                await contestdat.self_cache()
                logger.info(f'Data cached successfully from Codeforces API.')
            except (CfClientError, CallLimitExceededError):
                logger.error(f'Unable to renew database: Codeforces API Error.')
                logger.error(f'Proceeding to restart...')

                if forced: os._exit(17)
            except Exception as e:
                msg = f'Unable to renew database.'
                exc_info = type(e), e, e.__traceback__
                logger.exception(msg, exc_info=exc_info)
                logger.error(f'Proceeding to exit...')

                if forced: os._exit(0)

            forced = False
            await asyncio.sleep(2 * 60 * 60)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(CacheSystem(bot))