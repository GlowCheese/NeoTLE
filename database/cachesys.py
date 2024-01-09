import os
import asyncio
import logging

from database.cache import *
from disnake.ext import tasks
from lv0.error_handler import *

logger = logging.getLogger(__name__)


""" ================================================== """
""" |                 CACHING SYSTEM                 | """
""" ================================================== """

@tasks.loop(hours=2)
async def renew_database_task():
    try:
        await userdat.self_cache()
        await problemdat.self_cache()
        await contestdat.self_cache()
        logger.info(f'Data cached successfully from Codeforces API.')

    except (ApiClientError, CallLimitError):
        logger.error(f'Unable to renew database: Codeforces API Error.')

        logger.error(f'Proceeding to restart...')
        os._exit(17)

    except Exception as e:
        msg = f'Unable to renew database.'
        exc_info = type(e), e, e.__traceback__
        logger.exception(msg, exc_info=exc_info)

        logger.error(f'Proceeding to exit...')
        os._exit(0)