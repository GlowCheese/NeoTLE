import logging

from database import quest
from database.cache import *
from lv0.error_handler import *

logger = logging.getLogger(__name__)


""" ================================================== """
""" |                 CACHING SYSTEM                 | """
""" ================================================== """

def start_caching():
    userdat.self_cache.start()
    rounddat.self_cache.start()
    contestdat.self_cache.start()
    problemdat.self_cache.start()
    ranklistdat.self_cache.start()
    quest.reset_daily_values.start()

def stop_caching():
    userdat.self_cache.stop()
    rounddat.self_cache.stop()
    contestdat.self_cache.stop()
    problemdat.self_cache.stop()
    ranklistdat.self_cache.stop()
    quest.reset_daily_values.stop()