import logging
import asyncio

# local imports
from typing import List
from util import cf_api
from util.cf_compos import * 
from util.error_handler import *
from util.paginator import chunkify
from database.firebase import users

logger = logging.getLogger(__name__)


#---------------#
# contest cache #
#---------------#

class contestdat:
    contests: List[Contest] = []

    @staticmethod
    def get(contest_id: int = None, phase: str = None) -> List[Contest]:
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
    problems: List[Problem] = []

    @staticmethod
    def get(
        *, contest_id: int = None,
        minRating: int = None, maxRating: int = None
    ) -> List[Problem]:
        res = [
            x for x in problemdat.problems
            if (not contest_id or x.contestId == contest_id)
            and (
                not minRating and not maxRating or x.rating
                and (not minRating or x.rating >= minRating)
                and (not maxRating or x.rating <= maxRating)
            )
        ]

        return res
    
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
    users: List[User] = []

    @staticmethod
    def get(*, handle: str = None, user_id: int = None) -> User | None:
        if user_id: handle = users.fetch_handle(user_id=user_id)
        if handle:
            for cfuser in userdat.users:
                if cfuser.handle == handle:
                    return cfuser
        if user_id: raise NoHandleSet(user_id)
        return None

    @staticmethod
    def set_handle(user_id: int, cfuser: User):
        try:
            userdat.remove_handle(user_id=user_id)
        except NoHandleSet:
            pass
        users.set_handle(user_id, cfuser.handle)
        userdat.users.append(cfuser)

    @staticmethod
    def remove_handle(*, user_id = None, handle = None):
        if user_id: handle = users.fetch_handle(user_id)
        if handle:
            users.remove_handle(handle)
            for user in userdat.users:
                if user.handle == handle:
                    userdat.users.remove(user)
        elif user_id:
            raise NoHandleSet(user_id)

    @staticmethod
    def fetch_guild_users(*, guild: disnake.Guild) -> list[tuple[Member, User]]:
        return [
            (member, userdat.get(user_id=user_id))
            for user_id, _ in users.fetchall()
            for member in [guild.get_member(user_id)]
            if member
        ]

    @staticmethod
    async def self_cache():
        user_pairs = users.fetchall()
        userdat.users.clear()

        new_users = []
        for chunk in chunkify(user_pairs, 100):
            handles = [x[1] for x in chunk]
            new_users += await cf_api.user.info(handles=handles, silent=True)
            for (user_id, handle), cfuser in zip(chunk, new_users):
                if handle == cfuser.handle: continue
                users.set_handle(user_id, cfuser.handle)
            await asyncio.sleep(1)

        userdat.users = new_users