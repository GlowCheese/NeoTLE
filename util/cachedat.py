import logging
from typing import Optional
from db import userdb, cachedb
from util.components import Contest, Problem, User

logger = logging.getLogger(__name__)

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
    def refresh():
        contestdat.contests = cachedb.contest.fetchall()



class problemdat:
    problems: list[Problem] = []

    @staticmethod
    def get(*, rating: int = None) -> list[Problem]:
        if rating is None:
            return [x for x in problemdat.problems if x.rating == rating]
        else:
            return problemdat.problems
        
    @staticmethod
    def refresh():
        problemdat.problems = cachedb.problem.fetchall()



class userdat:
    users: list[User] = []

    @staticmethod
    def get(*, user_id: int = None, handle: str = None) -> Optional[list[User]]:
        if user_id:
            handle = userdb.fetch_handle(user_id=user_id)
            if not handle: return None
        if handle: return [x for x in userdat.users if x.handle == handle]
        return userdat.users

    @staticmethod
    def set_handle(user_id: int, user: User):
        userdb.set_handle(user_id=user_id, user=user)

    @staticmethod
    def remove_handle(*, user_id = None, handle = None):
        if user_id: handle = userdb.fetch_handle(user_id=user_id)
        if handle: userdb.remove_handle(handle=handle)

    @staticmethod
    def refresh():
        userdat.users = userdb.fetchall()