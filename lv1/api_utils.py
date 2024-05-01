from . import cf_api
from cfobjs import *
from lv0.common import LNP
from lv0.components import *
from database import authordb
from database.cache import problemdat


async def find_problems(
    handles: list[str],
    args: str
) -> list[Problem]:
    problemset = problemdat.get(args=args)

    blacklist = set()
    for handle in handles:
        submissions = await cf_api.user.status(
            handle, args=f"{args} +ac +unique")
        blacklist.update(str(sub.problem) for sub in submissions)

    return [p for p in problemset if str(p) not in blacklist
            and not any(authordb.is_author_of(handle, p.contestId)
                        for handle in handles)]

async def has_submission(
    handle: str,
    prob_name: str, args: str
) -> Submission | None:
    contestId = LNP(prob_name)
    for sub in await cf_api.contest.status(
        contestId, handle=handle, args=args):
        if sub.problem.long_name == prob_name:
            return sub
    return None