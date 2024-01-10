from . import cf_api
from lv0.subfilter import SubFilter
from lv0.components import *
from database.cache import problemdat


async def find_problem(
    handles: list[str],
    args: str
) -> list[Problem]:
    problemset = problemdat.get()
    SubFilter(args).filter_problems(problemset)

    blacklist = set()
    for handle in handles:
        submissions = await cf_api.user.status(handle=handle, silent=True)
        SubFilter(f"{args} +ac +unique").filter_submissions(submissions)
        blacklist.update(sub.problem.alias for sub in submissions)

    return [p for p in problemset if p.alias not in blacklist]