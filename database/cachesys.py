import os
import asyncio
import logging

from lv1 import clist_api
from database.cache import *
from disnake.ext import tasks
from lv0.error_handler import *

logger = logging.getLogger(__name__)


""" ================================================== """
""" |                 CACHING SYSTEM                 | """
""" ================================================== """

_forced = True

@tasks.loop(hours=2)
async def renew_database_task():
    global _forced
    try:
        clist_api.cache(_forced)
        await userdat.self_cache()
        await rounddat.self_cache()
        await problemdat.self_cache()
        await contestdat.self_cache()
        logger.info(f'Data cached successfully!')

    except (ApiClientError, CallLimitError):
        logger.error(f'Cannot renew database: Codeforces API Error.')
        
        if not _forced: return
        logger.error(f'Proceeding to restart...')
        os._exit(17)

    except Exception as e:
        msg = f'Cannot renew database.'
        exc_info = type(e), e, e.__traceback__
        logger.exception(msg, exc_info=exc_info)

        if not _forced: return
        logger.error(f'Proceeding to exit...')
        os._exit(0)

    _forced = False