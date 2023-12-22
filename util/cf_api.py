import asyncio
import logging
import aiohttp
import functools

logger = logging.getLogger(__name__)

# local imports
from typing import List
from util.cf_compos import *
from util.error_handler import *
from util.common_utils import make_from_dict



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
            except (CfClientError, CallLimitExceededError) as e:
                if i < tries - 1:
                    await asyncio.sleep(i+2)
                else:
                    logger.info(f'{repr(e)}. Aborting...')
                    raise
    return wrapped



""" ================================================== """
""" |                 HANDLE UNMAGIC                 | """
""" ================================================== """

async def handle_unmagic(handle) -> str:
    exc = result = None
    url = f'https://codeforces.com/profile/{handle}'
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            redirected = str(response.url)
            if 'profile' not in redirected:
                exc = HandleNotFoundError(handle)
            result = redirected.split('/')[-1]

    if exc: raise exc
    return result

def handle_unmagic_decor():
    def guard(fun):
        @functools.wraps(fun)
        async def f(*, handle, **kwargs):
            handle = await handle_unmagic(handle)
            return await fun(handle=handle, **kwargs)
        return f
    return guard

def handles_unmagic_decor():
    def guard(fun):
        @functools.wraps(fun)
        async def f(*, handles, **kwargs):
            logger.info(f'Handles before unmagic: {handles}')
            handles = [
                await handle_unmagic(handle)
                for handle in handles
            ]
            logger.info(f'Handles after unmagic: {handles}')
            return await fun(handles=handles, **kwargs)
        return f
    return guard



""" ================================================= """
""" |                 QUERY HANDLER                 | """
""" ================================================= """

@cf_ratelimit
async def _query_api(path, data=None, silent=False):
    url = f'https://codeforces.com/api/{path}'

    try:
        headers = {'Accept-Encoding': 'gzip'}
        if not silent: logger.info(f'Querying CF API at {url} with {data}')

        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=data, headers=headers) as resp:
                if resp.status in [503, 405]:
                    raise CallLimitExceededError('Service Unavailable')
                
                respjson = await resp.json()
                if resp.status == 200:
                    return respjson['result']
                
                comment = f'HTTP Error {resp.status}, {respjson.get("comment")}'
                if 'limit exceeded' in comment:
                    raise CallLimitExceededError(comment)

                raise TrueApiError(comment)

    except (aiohttp.ClientError, aiohttp.ContentTypeError) as e:
        logger.error(f'Request to CF API encountered error: {e!r}')
        raise CfClientError from e
    


class problemset:
    @staticmethod
    async def problems(*, tags=None, silent=False) -> tuple[List[Problem], List[ProblemStatistics]]:
        params = {}
        if tags is not None:
            params['tags'] = ';'.join(tags)
        resp = await _query_api('problemset.problems', params, silent)
        problems = [make_from_dict(Problem, problem_dict) for problem_dict in resp['problems']]
        problemstats = [make_from_dict(ProblemStatistics, problemstat_dict) for problemstat_dict in
                        resp['problemStatistics']]
        return problems, problemstats
    
class user:
    @staticmethod
    @handles_unmagic_decor()
    async def info(*, handles: List[str], silent: bool = False) -> List[User]:
        params = {'handles': ';'.join(handles)}
        try:
            resp = await _query_api('user.info', params, silent)
        except TrueApiError as e:
            if 'not found' in e.comment:
                handle = e.comment.partition('not found')[0].split()[-1]
                raise HandleNotFoundError(e.comment, handle)
            raise
        result = [make_from_dict(User, user_dict) for user_dict in resp]
        
        for cfuser in result:
            if cfuser.titlePhoto.startswith('//'):
                cfuser.titlePhoto = 'https:' + cfuser.titlePhoto
            cfuser.rating = cfuser.rating or 0
        return result
    
    @staticmethod
    @handle_unmagic_decor()
    async def rating(*, handle: str, silent: bool = False) -> List[RatingChange]:
        params = {'handle': handle}
        try:
            resp = await _query_api('user.rating', params, silent)
        except TrueApiError as e:
            if 'not found' in e.comment:
                raise HandleNotFoundError(e.comment, handle)
            if 'should contain' in e.comment:
                raise HandleInvalidError(e.comment, handle)
            raise
        return [make_from_dict(RatingChange, ratingchange_dict) for ratingchange_dict in resp]
    
    @staticmethod
    @handle_unmagic_decor()
    async def status(*, handle: str, from_=None, count=None, silent=False) -> List[Submission]:
        params = {'handle': handle}
        if from_ is not None:
            params['from'] = from_
        if count is not None:
            params['count'] = count
        try:
            resp = await _query_api('user.status', params, silent)
        except TrueApiError as e:
            if 'not found' in e.comment:
                raise HandleNotFoundError(e.comment, handle)
            if 'should contain' in e.comment:
                raise HandleInvalidError(e.comment, handle)
            raise
        for submission in resp:
            submission['problem'] = make_from_dict(Problem, submission['problem'])
            submission['author']['members'] = [make_from_dict(Member, member)
                                               for member in submission['author']['members']]
            submission['author'] = make_from_dict(Party, submission['author'])
        return [make_from_dict(Submission, submission_dict) for submission_dict in resp]

class contest:
    @staticmethod
    async def list(*, gym=None, silent=False) -> List[Contest]:
        params = {}
        resp = await _query_api('contest.list', params, silent=silent)
        return [make_from_dict(Contest, contest_dict) for contest_dict in resp]

    @staticmethod
    async def standings(*, contest_id, from_=None, count=None, handles=None, room=None,
                        show_unofficial=None) -> tuple[Contest, List[Problem], List[RanklistRow]]:
        params = {'contestId': contest_id}
        if from_ is not None:
            params['from'] = from_
        if count is not None:
            params['count'] = count
        if handles is not None:
            params['handles'] = ';'.join(handles)
        if room is not None:
            params['room'] = room
        if show_unofficial is not None:
            params['showUnofficial'] = 'true' if show_unofficial else 'false'
        try:
            resp = await _query_api('contest.standings', params)
        except TrueApiError as e:
            if 'not found' in e.comment:
                raise ContestNotFoundError(e.comment, contest_id)
            raise
        contest_ = make_from_dict(Contest, resp['contest'])
        problems = [make_from_dict(Problem, problem_dict) for problem_dict in resp['problems']]
        for row in resp['rows']:
            row['party']['members'] = [make_from_dict(Member, member)
                                       for member in row['party']['members']]
            row['party'] = make_from_dict(Party, row['party'])
            row['problemResults'] = [make_from_dict(ProblemResult, problem_result)
                                     for problem_result in row['problemResults']]
        ranklist = [make_from_dict(RanklistRow, row_dict) for row_dict in resp['rows']]
        return contest_, problems, ranklist
    
    @staticmethod
    async def ratingChanges(*, contest_id: int, silent: bool = False) -> List[RatingChange]:
        params = {'contestId': contest_id}
        try:
            resp = await _query_api('contest.ratingChanges', params, silent)
        except TrueApiError as e:
            if 'not found' in e.comment:
                raise ContestNotFoundError(e.comment, contest_id)
            if 'Rating changes are unavailable' in e.comment:
                raise RatingChangesUnavailable(e.comment, contest_id)
            raise
        return [make_from_dict(RatingChange, change_dict) for change_dict in resp]