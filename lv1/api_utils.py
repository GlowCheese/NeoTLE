from . import cf_api
from lv0.components import *
from database.cache import problemdat
from database.author_db import AuthorDb


async def find_problem(
    handles: list[str],
    args: str
) -> list[Problem]:
    problemset = problemdat.get(args=args)

    blacklist = set()
    for handle in handles:
        submissions = await cf_api.user.status(
            handle, args=f"{args} +ac +unique")
        blacklist.update(sub.problem.alias for sub in submissions)

    return [p for p in problemset if p.alias not in blacklist
            and not any(AuthorDb.is_author_of(handle, p.contestId)
                        for handle in handles)]