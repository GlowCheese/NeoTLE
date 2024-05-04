import logging

from lv0.common import LNP
from database import authordb
from api import cf_api, cf_dat


logger = logging.getLogger(__name__)


async def find_problems(handles: list[str], args: str):
    problemset = await cf_dat.problem.info(args=args)

    blacklist = set()
    for handle in handles:
        blacklist.update(
            str(sub.problem) for sub in
            await cf_api.user.status(handle, f"{args} +ac +unique")
        )

    return [
        p for p in problemset
        if str(p) not in blacklist
        and not authordb.check(handles, p.contestId)
    ]


async def has_submission(handle: str, prob_name: str, args: str):
    contestId = LNP(prob_name)
    for sub in await cf_api.contest.status(contestId, args, handle=handle):
        if sub.problem.long_name == prob_name:
            return sub
    return None
