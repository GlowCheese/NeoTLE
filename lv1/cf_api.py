import asyncio
import logging
import aiohttp
import functools

from lv0 import *
from .paginator import chunkify
from .subfilter import SubFilter

logger = logging.getLogger(__name__)


class TrueApiError(OrdinaryError):
    """An error originating from a valid response of the API."""
    def __init__(self, comment, message=None):
        super().__init__(message)
        self.comment = comment

class ApiClientError(OrdinaryError):
    """An error caused by a request to the API failing."""
    def __init__(self):
        super().__init__(f'Error connecting to Codeforces API.')

class CallLimitError(TrueApiError):
    def __init__(self, comment=""):
        super().__init__(comment, f'Codeforces API call limit exceeded')

class ContestNotFoundError(TrueApiError):
    def __init__(self, contest_id, comment=""):
        super().__init__(comment, f'Contest with ID `{contest_id}` not found on Codeforces')

class RatingChangesUnavailable(TrueApiError):
    def __init__(self, contest_id, comment=""):
        super().__init__(comment, f'No rating changes for contest `{contest_id}`')

class HandleInvalidError(TrueApiError):
    def __init__(self, handle, comment=""):
        super().__init__(comment, f'`{handle}` is not a valid CodeForces handle')
        self.handle = handle



""" ===================================================== """
""" |                 RATELIMIT WRAPPER                 | """
""" ===================================================== """

def cf_ratelimit(f):
    tries = 3
    @functools.wraps(f)
    async def wrapped(*args, **kwargs):
        for i in range(tries):
            try:
                return await f(*args, **kwargs)
            except (ApiClientError, CallLimitError) as e:
                if i < tries - 1:
                    await asyncio.sleep(3*(i+1)+2)
                else:
                    raise
    return wrapped



""" ================================================== """
""" |                 HANDLE UNMAGIC                 | """
""" ================================================== """

async def handle_unmagic(handle) -> str:
    url = f'https://codeforces.com/profile/{handle}'
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            redirected = str(response.url)
            if 'profile' not in redirected:
                raise HandleNotFoundError(handle)
            return redirected.split('/')[-1]



""" ================================================= """
""" |                 QUERY HANDLER                 | """
""" ================================================= """

@cf_ratelimit
async def _query_api(path, data=None):
    url = f'https://codeforces.com/api/{path}'

    try:
        headers = {'Accept-Encoding': 'gzip'}

        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=data, headers=headers) as resp:
                try:
                    respjson = await resp.json()
                except aiohttp.ContentTypeError:
                    raise ApiClientError()
                
                if resp.status in [503, 405]:
                    raise CallLimitError("Service Unavailable")
                elif resp.status == 200:
                    return respjson['result']
                
                comment = (
                    f"HTTP Error {resp.status},"
                    f"{respjson.get('comment')}"
                )
                if "limit exceeded" in comment:
                    raise CallLimitError(comment)
                else:
                    raise TrueApiError(comment)

    except (aiohttp.ClientError, aiohttp.ContentTypeError) as e:
        logger.error(f'Request to CF API encountered error: {e!r}')
        raise ApiClientError() from e
    


class problemset:
    @staticmethod
    async def problems(*, tags=None) -> tuple[list[Problem], list[ProblemStatistics]]:
        params = {}
        if tags is not None:
            params["tags"] = ';'.join(tags)
        resp = await _query_api("problemset.problems", params)
        problems = [make_from_dict(Problem, problem_dict) for problem_dict in resp["problems"]]
        problemstats = [make_from_dict(ProblemStatistics, problemstat_dict) for problemstat_dict in
                        resp['problemStatistics']]
        return problems, problemstats
    
class user:
    @staticmethod
    async def info(handles: list[str]) -> list[User]:
        params = {'handles': ';'.join(handles)}

        while True:
            try:
                resp = await _query_api('user.info', params)
                break
            except TrueApiError as e:
                if 'not found' in e.comment:
                    old_handle = e.comment.partition('not found')[0].split()[-1]
                    new_handle = await handle_unmagic(old_handle)
                    params['handles'] = params['handles'].replace(old_handle, new_handle)
                else:
                    raise

        result = [make_from_dict(User, user_dict) for user_dict in resp]
        for cfuser in result:
            if cfuser.titlePhoto.startswith('//'):
                cfuser.titlePhoto = 'https:' + cfuser.titlePhoto
            cfuser.rating = cfuser.rating or 0

        return result
    
    @staticmethod
    async def rating(handle: str, args: str = None) -> list[RatingChange]:
        params = {'handle': handle}

        while True:
            try:
                resp = await _query_api('user.rating', params)
                break
            except TrueApiError as e:
                if 'should contain' in e.comment:
                    raise HandleInvalidError(handle, e.comment)
                elif 'not found' in e.comment:
                    params['handle'] = await handle_unmagic(handle)
                else:
                    raise
        
        resp = [make_from_dict(RatingChange, ratingchange_dict) for ratingchange_dict in resp]
        return resp if not args else SubFilter(args).filter_rating_changes(resp)

    @staticmethod
    async def status(handle: str, *, from_=None, count=None, args: str = None) -> list[Submission]:
        params = {'handle': handle}
        if from_ is not None:
            params['from'] = from_
        if count is not None:
            params['count'] = count
        
        while True:
            try:
                resp = await _query_api('user.status', params)
                break
            except TrueApiError as e:
                if 'should contain' in e.comment:
                    raise HandleInvalidError(handle, e.comment)
                elif 'not found' in e.comment:
                    params['handle'] = await handle_unmagic(handle)
                else:
                    raise

        for submission in resp:
            submission['problem'] = make_from_dict(Problem, submission['problem'])
            submission['author']['members'] = [make_from_dict(Member, member)
                                               for member in submission['author']['members']]
            submission['author'] = make_from_dict(Party, submission['author'])
        
        resp = [make_from_dict(Submission, submission_dict) for submission_dict in resp]
        return resp if not args else SubFilter(args).filter_submissions(resp)

    @staticmethod
    async def ratedList(handles: list[str]):
        result = []
        for chunk in chunkify(handles, 1000):
            resp = await user.info(chunk)
            result.extend(x.rating or 1500 for x in resp)
        return result

class contest:
    @staticmethod
    async def status(contest_id, *, handle=None, args: str = None) -> list[Submission]:
        params = {'contestId': contest_id}
        if handle is not None: params['handle'] = handle

        while True:
            try:
                resp = await _query_api('contest.status', params)
                break
            except TrueApiError as e:
                if 'should contain' in e.comment:
                    raise HandleInvalidError(handle, e.comment)
                elif 'not found' in e.comment:
                    params['handle'] = await handle_unmagic(handle)
                else:
                    raise

        for submission in resp:
            submission['problem'] = make_from_dict(Problem, submission['problem'])
            submission['author']['members'] = [make_from_dict(Member, member)
                                               for member in submission['author']['members']]
            submission['author'] = make_from_dict(Party, submission['author'])

        resp = [make_from_dict(Submission, submission_dict) for submission_dict in resp]
        return resp if not args else SubFilter(args).filter_submissions(resp)

    @staticmethod
    async def standings(contest_id, *, from_=None, count=None, handles=None, room=None,
                        show_unofficial=None) -> tuple[Contest, list[Problem], list[RanklistRow]]:
        params = {'contestId': contest_id}
        if room is not None: params['room'] = room
        if from_ is not None: params['from'] = from_
        if count is not None: params['count'] = count
        if handles is not None: params['handles'] = ';'.join(handles)
        if show_unofficial is not None:
            params['showUnofficial'] = str(show_unofficial).lower()
        try:
            resp = await _query_api('contest.standings', params)
        except TrueApiError as e:
            if 'not found' in e.comment:
                raise ContestNotFoundError(contest_id, e.comment)
            raise
        contest_ = make_from_dict(Contest, resp['contest'])
        problems = [make_from_dict(Problem, problem_dict) for problem_dict in resp["problems"]]
        for row in resp['rows']:
            row['party']['members'] = [make_from_dict(Member, member)
                                       for member in row['party']['members']]
            row['party'] = make_from_dict(Party, row['party'])
            row['problemResults'] = [make_from_dict(ProblemResult, problem_result)
                                     for problem_result in row['problemResults']]
        ranklist = [make_from_dict(RanklistRow, row_dict) for row_dict in resp['rows']]
        return contest_, problems, ranklist
    
    @staticmethod
    async def ratingChanges(contest_id: int, *, args: str = None) -> list[RatingChange]:
        try:
            params = {'contestId': contest_id}
            resp = await _query_api('contest.ratingChanges', params)
        except TrueApiError as e:
            if 'not found' in e.comment:
                raise ContestNotFoundError(contest_id, e.comment)
            if 'Rating changes are unavailable' in e.comment:
                raise RatingChangesUnavailable(contest_id, e.comment)
            raise

        if not resp: raise RatingChangesUnavailable(contest_id)

        resp = [make_from_dict(RatingChange, change_dict) for change_dict in resp]
        return resp if not args else SubFilter(args).filter_rating_changes(resp)
    
    @staticmethod
    async def list() -> list[Contest]:
        params = {}
        resp = await _query_api('contest.list', params)
        return [make_from_dict(Contest, contest_dict) for contest_dict in resp]