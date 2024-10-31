import time
import asyncio
import aiohttp
import logging
import functools

from lv1.subfilter import SubFilter
from lv0.common import chunkify, log_error
from lv0.error_handler import OrdinaryWarning, OrdinaryError
from cfobjs import Submission, Contest, Problem, Ranklist, RanklistRow, RatingChange, User

logger = logging.getLogger(__name__)


class TrueApiError(OrdinaryWarning):
    """An error originating from a valid response of the API."""

    def __init__(self, comment: str):
        self.comment = comment
        super().__init__(comment)


class ApiClientError(OrdinaryError):
    """An error caused by a request to the API failing."""

    def __init__(self):
        super().__init__("Error connecting to Codeforces API.")


class CodeforcesUnvailable(OrdinaryError):
    """Error caused due to multiple API failing."""
    
    def __init__(self):
        super().__init__("Codeforces is currently unavailable!")


class CallLimitError(TrueApiError):
    def __init__(self):
        super().__init__("Codeforces API call limit exceeded.")


class ContestNotFoundError(TrueApiError):
    def __init__(self, contest_id: int):
        super().__init__(f"Contest with ID `{contest_id}` not found.")


class RatingChangesUnavailable(TrueApiError):
    def __init__(self, contest_id: int):
        super().__init__(f"No rating changes for contest `{contest_id}`.")


class HandleInvalidError(TrueApiError):
    def __init__(self, handle: str):
        super().__init__(f"`{handle}` is not a valid handle.")


""" ===================================================== """
""" |                 RATELIMIT WRAPPER                 | """
""" ===================================================== """

_danger = {'level': 0, 'release': 0}

def cf_ratelimit(f):
    @functools.wraps(f)
    async def wrapped(*args, **kwargs):
        if time.time() < _danger['release']:
            raise CodeforcesUnvailable()

        if _danger['level'] == 3:
            _danger['level'] = 0

        for i in range(3):
            try:
                return await f(*args, **kwargs)
            except (ApiClientError, CallLimitError) as e:
                if i < 2:
                    await asyncio.sleep(3*i+4)
                    await f(*args, **kwargs)
                else:
                    if _danger['level'] == 2:
                        _danger['level'] = 3
                        _danger['release'] = time.time() + 450
                    else:
                        _danger['level'] += 1
                    raise e

    return wrapped


""" ================================================= """
""" |                 QUERY HANDLER                 | """
""" ================================================= """


@cf_ratelimit
async def _query_api(path, data=None):
    url = f"https://mirror.codeforces.com/api/{path}"
    try:
        headers = {"Accept-Encoding": "gzip"}

        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=data, headers=headers) as resp:
                respjson = await resp.json()
                if resp.status == 200:
                    return respjson["result"]

                comment = f"HTTP Error {
                    resp.status}, {
                    respjson.get("comment")}"

                if "limit exceeded" in comment:
                    raise CallLimitError()
                else:
                    raise TrueApiError(comment)

    except (aiohttp.ClientError, aiohttp.ContentTypeError) as e:
        log_error(logger, "Error requesting CF API", e)
        raise ApiClientError() from e


""" ================================================== """
""" |                 CF API METHODS                 | """
""" ================================================== """


class problemset:
    @staticmethod
    async def problems():
        resp = await _query_api("problemset.problems", {})
        for i in range(len(resp["problems"])):
            resp["problems"][i]["solvedCount"] = \
                resp["problemStatistics"][i]["solvedCount"]
        return [Problem.from_dict(p) for p in resp["problems"]]


class user:
    @staticmethod
    async def info(handles: list[str]) -> list[User]:
        users = []
        for chunk in chunkify(handles, 500):
            try:
                params = {"handles": ";".join(chunk)}
                resp = await _query_api("user.info", params)
                users.extend(User.from_dict(cf) for cf in resp)
            except TrueApiError as e:
                if "not found" in e.comment:
                    handle = e.comment.partition("not found")[0].split()[-1]
                    raise HandleInvalidError(handle)
                else:
                    raise

        return users

    @staticmethod
    async def rating(handle: str, args: str = "") -> list[RatingChange]:
        params = {"handle": handle}

        while True:
            try:
                resp = await _query_api("user.rating", params)
                break
            except TrueApiError as e:
                if "should contain" in e.comment:
                    raise HandleInvalidError(handle)
                elif "not found" in e.comment:
                    raise HandleInvalidError(handle)
                else:
                    raise

        resp = [RatingChange.from_dict(change) for change in resp]
        if not args:
            return resp
        return SubFilter(args).parse(resp)

    @staticmethod
    async def status(
        handle: str, args: str = "", *, count=None
    ) -> list[Submission]:
        params = {"handle": handle}
        if count is not None:
            params["count"] = count

        while True:
            try:
                resp = await _query_api("user.status", params)
                break
            except TrueApiError as e:
                if "should contain" in e.comment:
                    raise HandleInvalidError(handle)
                elif "not found" in e.comment:
                    raise HandleInvalidError(handle)
                else:
                    raise

        resp = [sub for sub in resp if sub["problem"].get("contestId")]
        resp = [Submission.from_dict(submission) for submission in resp]
        if not args:
            return resp
        return SubFilter(args).parse(resp)

    @staticmethod
    async def ratedList(handles: list[str]):
        result = []
        for chunk in chunkify(handles, 500):
            resp = await user.info(chunk)
            result.extend(x.rating or 1500 for x in resp)
        return result


class contest:
    @staticmethod
    async def status(
        contest_id, args: str = "", *, handle: str = None
    ) -> list[Submission]:
        params = {"contestId": contest_id}
        if handle:
            params["handle"] = handle

        while True:
            try:
                resp = await _query_api("contest.status", params)
                break
            except TrueApiError as e:
                if "not found" in e.comment:
                    raise HandleInvalidError(handle)
                else:
                    raise

        resp = [Submission.from_dict(submission) for submission in resp]
        if not args:
            return resp
        return SubFilter(args).parse(resp)

    @staticmethod
    async def standings(
        contest_id, *, handles=None
    ) -> tuple[Contest, list[Problem], list[RanklistRow]]:
        params = {"contestId": contest_id}
        if handles is not None:
            params["handles"] = ";".join(handles)
        try:
            resp = await _query_api("contest.standings", params)
        except TrueApiError as e:
            if "not found" in e.comment:
                if "handle" in e.comment:
                    handle = e.comment.partition("not found")[0].split()[-1]
                    raise HandleInvalidError(handle)
                else:
                    raise ContestNotFoundError(contest_id)
            else:
                raise
        contest_ = Contest.from_dict(resp["contest"])
        problems = [Problem.from_dict(prob) for prob in resp["problems"]]
        ranklist = [RanklistRow.from_dict(row_dict)
                    for row_dict in resp["rows"]]
        return contest_, problems, ranklist

    @staticmethod
    async def ratingChanges(
        contest_id: int,
        args: str = ""
    ) -> list[RatingChange]:
        try:
            params = {"contestId": contest_id}
            resp = await _query_api("contest.ratingChanges", params)
        except TrueApiError as e:
            if "not found" in e.comment:
                raise ContestNotFoundError(contest_id)
            if "Rating changes are unavailable" in e.comment:
                raise RatingChangesUnavailable(contest_id)
            raise
        if not resp:
            raise RatingChangesUnavailable(contest_id)

        resp = [RatingChange.from_dict(change_dict) for change_dict in resp]
        if not args:
            return resp
        return SubFilter(args).parse(resp)

    @staticmethod
    async def info() -> list[Contest]:
        resp = await _query_api("contest.list", {})
        return [Contest.from_dict(contest_) for contest_ in resp]


class ranklist:
    @staticmethod
    async def info(contest_id: int) -> Ranklist:
        try:
            contest_, problems, standings = await contest.standings(contest_id)
            if contest_.phase != Contest.Phase.FINISHED:
                raise RatingChangesUnavailable(contest_id)
            changes = await contest.ratingChanges(contest_id)
            changes = {
                change.handle: change.newRating - change.oldRating for change in changes
            }
            rl = Ranklist(contest_, problems, standings, True)
            rl.set_deltas(changes)
        except RatingChangesUnavailable:
            has_teams = any(row.party.teamId is not None for row in standings)
            is_rated = not (contest_.is_nonstandard or has_teams)

            rl = Ranklist(contest_, problems, standings, is_rated)
            if is_rated:
                edu = "Educational" in contest_.name
                handles = [row.party.members[0] for row in standings]
                current_ratings = await user.ratedList(handles)
                current_ratings = {
                    handle: rating
                    for handle, rating in zip(handles, current_ratings)
                    if not edu or rating < 2100
                }
                rl.predict(current_ratings)

        return rl
