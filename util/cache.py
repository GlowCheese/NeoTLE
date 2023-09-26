import logging
import asyncio
from util.comp import * 
from util import cf_api
import util.database as db
from util.paginator import chunkify

logger = logging.getLogger(__name__)


#---------------#
# contest cache #
#---------------#
class contestdat:
    contests: list[Contest] = []

    @staticmethod
    def get(contest_id: int = None, phase: str = None) -> list[Contest]:
        if contest_id:
            return [x for x in contestdat.contests if x.id == contest_id]
        elif phase:
            return [x for x in contestdat.contests if x.phase == phase]
        else:
            return contestdat.contests
        
    @staticmethod
    async def self_cache():
        try:
            contestdat.contests = await cf_api.contest.list(silent=True)
        except Exception as e:
            logger.error(f'Unable to cache contests: {e!r}')
            raise



#---------------#
# problem cache #
#---------------#
class problemdat:
    problems: list[Problem] = []

    @staticmethod
    def get(*, rating: int = None) -> list[Problem]:
        if rating is None: return problemdat.problems
        return [x for x in problemdat.problems if x.rating == rating]
    
    @staticmethod
    async def self_cache():
        try:
            problemdat.problems, _ = await cf_api.problemset.problems(silent=True)
        except Exception as e:
            logger.error(f'Unable to cache problemset: {e!r}')
            raise



#---------------#
# cf user cache #
#---------------#
class userdat:
    users: list[User] = []

    @staticmethod
    def get(*, handle: str = None, user_id: int = None) -> list[User]:
        if user_id:
            handle = db.users.fetch_handle(user_id=user_id)
        if handle:
            return [x for x in userdat.users if x.handle == handle]
        return userdat.users.copy() if not user_id else []

    @staticmethod
    async def set_handle(user_id: int, cfuser: User):
        await userdat.remove_handle(user_id=user_id)
        db.users.set_handle(user_id, cfuser.handle)
        userdat.users.append(cfuser)

    @staticmethod
    async def remove_handle(*, user_id = None, handle = None):
        if user_id: handle = db.users.fetch_handle(user_id)
        if handle:
            db.users.remove_handle(handle)
            cfuser, = cf_api.user.info(handles=[handle])
            userdat.users.remove(cfuser)

    @staticmethod
    async def self_cache():
        user_pairs = db.users.fetchall()
        db.users.truncate()
        userdat.users.clear()

        for chunk in chunkify(user_pairs, 100):
            handles = [x[1] for x in chunk]
            cfusers = await cf_api.user.info(handles=handles, silent=True)
            for i, (user_id, _) in enumerate(chunk):
                await userdat.set_handle(user_id, cfusers[i])
            await asyncio.sleep(1)