from . import cf_api
from lv0.components import *
from database.cache import problemdat


async def find_problem(
    handles: list[str],
    minRating: int = 800,
    maxRating: int = 3500,
    tags: list[str] = [],
    excluded: list[str] = [],
    strict: bool = False,
    mini: bool = False
) -> list[Problem]:
    
    problemset = problemdat.get(minRating=minRating, maxRating=maxRating)
    Problem.filter(problemset, tags=tags, excluded=excluded, strict=strict, mini=mini)

    blacklist = set()
    for handle in handles:
        submissions = await cf_api.user.status(handle=handle, silent=True)
        Submission.filter(submissions, rated=True, verdict='OK', unique=True,
                          min_rating=minRating, max_rating=maxRating)
        blacklist.update(sub.problem.alias for sub in submissions)

    problemset = [p for p in problemset if p.alias not in blacklist]
    return problemset