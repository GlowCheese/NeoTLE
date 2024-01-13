import logging
import asyncio

from lv0 import *
from lv1 import cf_api
from database.firebase import users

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
            contestdat.contests = await cf_api.contest.list()
        except Exception as e:
            logger.error(f'Unable to cache contests: {e!r}')
            raise


#---------------#
# problem cache #
#---------------#

class problemdat:
    problems: list[Problem] = []

    @staticmethod
    def get(*, contest_id: int = None, args: str = None) -> list[Problem]:
        resp = [
            x for x in problemdat.problems
            if (not contest_id or x.contestId == contest_id)
        ]
        return resp if not args else SubFilter(args).filter_problems(resp)
    
    @staticmethod
    async def self_cache():
        try:
            problemdat.problems, _ = await cf_api.problemset.problems()
        except Exception as e:
            logger.error(f'Unable to cache problemset: {e!r}')
            raise


#---------------#
# cf user cache #
#---------------#

class userdat:
    _total: int = 0
    _users: list[(int, User)] = []
    _from_userid: dict[int, int] = {}
    _from_handle: dict[str, int] = {}

    @staticmethod
    def _clear():
        userdat._total = 0
        userdat._users.clear()
        userdat._from_userid.clear()
        userdat._from_handle.clear()

    @staticmethod
    def _new_entry(userid: int, cfuser: User):
        handle = cfuser.handle
        userdat._users.append((userid, cfuser))
        userdat._from_userid[userid] = userdat._total
        userdat._from_handle[handle] = userdat._total
        userdat._total += 1

    @staticmethod
    def _del_entry(userid: int = None, cfuser: User = None):
        if not userid: userid = userdat.get_userid(cfuser.handle)
        handle = userdat.get_handle(userid)
        userdat._users[userdat._get_index(userid)] = None
        del userdat._from_userid[userid]
        del userdat._from_handle[handle]

    @staticmethod
    def _get_index(userid: int = None, handle: str = None) -> int:
        if userid in userdat._from_userid:
            return userdat._from_userid[userid]
        if handle in userdat._from_handle:
            return userdat._from_handle[handle]
        return None
    
    @staticmethod
    def get_userid(handle: str) -> int:
        idx = userdat._get_index(handle=handle)
        return userdat._users[idx][0] if idx else None
    
    @staticmethod
    def get_handle(userid: int) -> str:
        idx = userdat._get_index(userid=userid)
        return userdat._users[idx][1].handle if idx else None

    @staticmethod
    def get(*, handle: str = None, user_id: int = None) -> User | None:
        idx = userdat._get_index(user_id=user_id, handle=handle)
        if not idx and user_id: raise NoHandleSet(user_id)
        return userdat._users[idx][1] if idx else None

    @staticmethod
    def set_handle(userid: int, cfuser: User):
        try:
            userdat.remove_handle(userid=userid)
            userdat._new_entry(userid, cfuser)
            users.set_handle(userid, cfuser.handle)
        except NoHandleSet:
            pass

    @staticmethod
    def remove_handle(*, userid = None, handle = None):
        if userid:
            handle = userdat.get_handle(userid)
            if not handle: raise NoHandleSet(userid)
            users.remove_handle(handle)
            userdat._del_entry(userid)
        elif handle:
            userid = userdat.get_userid(handle)
            users.remove_handle(handle)
            userdat._del_entry(userid)

    @staticmethod
    def fetch_guild_users(guild: disnake.Guild) -> list[tuple[disnake.Member, User]]:
        return [
            (member, userdat._users[idx][1])
            for userid, idx in userdat._from_userid.items()
            if (member := guild.get_member(userid))
        ]

    @staticmethod
    async def self_cache():
        userdat._clear()

        for chunk in chunkify(users.fetchall(), 10000):
            handles = [x[1] for x in chunk]
            resp = await cf_api.user.info(handles)

            for (userid, handle), cfuser in zip(chunk, resp):
                userdat._new_entry(userid, cfuser)
                if handle == cfuser.handle: continue
                users.set_handle(userid, cfuser.handle)

            await asyncio.sleep(1)