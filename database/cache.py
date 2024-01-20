import logging
import aiohttp

from lv0 import *
from bs4 import BeautifulSoup
from disnake.ext import tasks
from lv1 import cf_api, clist_api
from database.firebase import users
from database.firebase import authors
from aiohttp.client import ClientResponse
from aiohttp.client import ClientSession

logger = logging.getLogger(__name__)


#---------------#
# Contest cache #
#---------------#

class contestdat:
    _forced: bool = True
    _contests: list[Contest] = []
    _byid: dict[int, int] = {}
    _byphase: dict[str, list[int]] = {
        phase: [] for phase in Contest.PHASES
    }
    _byphase['RUNNING'] = []

    @staticmethod
    def get_by_id(contest_id: int = None) -> Contest | None:
        try:
            idx = contestdat._byid[contest_id]
            return contestdat._contests[idx]
        except KeyError:
            return None
        
    @staticmethod
    def get_by_phase(phase: str) -> list[Contest]:
        return [
            contestdat._contests[idx]
            for idx in contestdat._byphase[phase]
        ]
        
    @staticmethod
    @tasks.loop(hours=12)
    async def self_cache():
        try:
            contestdat._contests = await cf_api.contest.list()
            contestdat._byid = {}
            contestdat._byphase = {phase: [] for phase in Contest.PHASES}
            contestdat._byphase['RUNNING'] = []
            for idx, contest in enumerate(contestdat._contests):
                contestdat._byid[contest.id] = idx
                contestdat._byphase[contest.phase].append(idx)
                if contest.phase in Contest.RUNNING_PHASES:
                    contestdat._byphase['RUNNING'].append(idx)

            contestdat._forced = False
            logger.info(f"Contest cache updated. Total: {len(contestdat._contests)}")
        except Exception as e:
            if not contestdat._forced: return
            logger.error(f"Error updating contest cache: {e}")
            exit(1)

        await authordat.self_cache()


#---------------------#
# ContestAuthor cache #
#---------------------#
        
class authordat:
    _forced: bool = True
    _data: dict[int, list[str]] = {}
    _invr: dict[str, list[int]] = {}

    @staticmethod
    def get_authors(contest_id: int) -> list[str]:
        return authordat._data.get(contest_id, []).copy()
    
    @staticmethod
    def get_contests_authored_by(handle: str) -> list[int]:
        return authordat._invr.get(handle, []).copy()
    
    @staticmethod
    def is_author_of(handle: str, contest_id: int) -> bool:
        return handle in authordat._data.get(contest_id, [])
    
    @staticmethod
    async def _update(contest_id: int, response: ClientResponse):
        html = await response.text()
        soup = BeautifulSoup(html, 'html.parser')
        user_tags = soup.find_all('a', {'class': 'rated-user'})
        result = [tag.text for tag in user_tags]
        authors.new_entry(contest_id, result)
        logger.info(f"Author cache updated for {contest_id}")

    @staticmethod
    async def _fetch_and_update(contest_id: int, session: ClientSession):
        if authors.contains(contest_id): return
        
        # Fresh data needs to be fetched
        url = f'https://codeforces.com/contests/{contest_id}'
        while True:
            async with session.get(url) as response:
                if response.status != 200:
                    await asyncio.sleep(5)
                    continue
                if url != str(response.url): return
                await authordat._update(contest_id, response)
                return

    @staticmethod
    async def self_cache():
        try:
            authordat._data = authors.data
            authordat._invr = authors.invr
            async with aiohttp.ClientSession() as session:
                tasks = []
                for contest in contestdat._contests:
                    tasks.append(asyncio.ensure_future(
                        authordat._fetch_and_update(contest.id, session)
                    ))
                await asyncio.gather(*tasks)

            authordat._forced = False
            logger.info(f"Author cache updated. Total: {len(authordat._data)}")
        except Exception as e:
            if not authordat._forced: return
            logger.error(f"Error updating author cache: {e}")
            exit(1)

#---------------#
# Problem cache #
#---------------#

class problemdat:
    _forced: bool = True
    _problems: list[Problem] = []

    @staticmethod
    def get(*, contest_id: int = None, args: str = None) -> list[Problem]:
        resp = [
            x for x in problemdat._problems
            if (not contest_id or x.contestId == contest_id)
        ]
        return resp if not args else SubFilter(args).filter_problems(resp)
    
    @staticmethod
    @tasks.loop(hours=1)
    async def self_cache():
        try:
            problemdat._problems, _ = await cf_api.problemset.problems()
            problemdat._forced = False
            logger.info(f"Problem cache updated. Total: {len(problemdat._problems)}")
        except Exception as e:
            if not problemdat._forced: return
            logger.error(f"Error updating problem cache: {e}")
            exit(1)


#---------------#
# cf user cache #
#---------------#

class userdat:
    _forced: bool = True
    _total: int = 0
    _users: list[(int, User)] = []
    _index: dict[int | str, int] = {}

    @staticmethod
    def _clear():
        userdat._total = 0
        userdat._users.clear()
        userdat._index.clear()

    @staticmethod
    def _new_entry(userid: int, cfuser: User):
        handle = cfuser.handle
        userdat._users.append((userid, cfuser))
        userdat._index[userid] = userdat._total
        userdat._index[handle] = userdat._total
        userdat._total += 1

    @staticmethod
    def _del_entry(userid: int):
        try:
            idx = userdat._index[userid]
            handle = userdat.get_handle(userid)
            del userdat._index[handle]
            del userdat._index[userid]
            userdat._users[idx] = None
        except KeyError:
            pass

    @staticmethod
    def get_userid(handle: str) -> int | None:
        try:
            idx = userdat._index[handle]
            return userdat._users[idx][0]
        except KeyError:
            return None
    
    @staticmethod
    def get_handle(userid: int) -> str | None:
        try:
            idx = userdat._index[userid]
            return userdat._users[idx][1].handle
        except KeyError:
            return None

    @staticmethod
    def get(*, handle: str = None, userid: int = None) -> User | None:
        try:
            idx = userdat._index[handle or userid]
            return userdat._users[idx][1]
        except KeyError:
            if userid is not None:
                raise NoHandleSet(userid)
            return None

    @staticmethod
    def set_handle(userid: int, cfuser: User):
        userdat._del_entry(userid)
        userdat._new_entry(userid, cfuser)
        users.set_handle(userid, cfuser.handle)

    @staticmethod
    def remove_handle(userid: int):
        handle = userdat.get_handle(userid)
        if not handle: raise NoHandleSet(userid)
        userdat._del_entry(userid)
        users.remove_handle(handle)

    @staticmethod
    def from_guild(guild: disnake.Guild) -> list[tuple[disnake.Member, User]]:
        """Returns a list of `(member, cfuser)` for all members in a guild"""
        return [
            (member, userdat._users[idx][1])
            for userid, idx in userdat._index.items()
            if isinstance(userid, int)
            and (member := guild.get_member(userid))
        ]

    @staticmethod
    @tasks.loop(hours=1)
    async def self_cache():
        try:
            user_pairs = users.fetchall()
            handles = chunkify([x[1] for x in user_pairs], 1000)
            resp = [x for chunk in handles for x in await cf_api.user.info(chunk)]

            userdat._clear()
            for (userid, handle), cfuser in zip(user_pairs, resp):
                userdat._new_entry(userid, cfuser)
                if handle == cfuser.handle: continue
                users.set_handle(userid, cfuser.handle)

            userdat._forced = False
            logger.info(f"User cache updated. Total: {userdat._total}")
        except Exception as e:
            if not userdat._forced: return
            logger.error(f"Error updating user cache: {e}")
            exit(1)


#--------------------#
# ContestRound cache #
#--------------------#
        
class rounddat:
    _forced: bool = True
    _future: dict[int, int] = {}
    _active: dict[int, int] = {}
    _finished: dict[int, int] = {}
    _contests: list[ContestRound] = []

    @staticmethod
    def future_contests():
        return [rounddat._contests[idx] for idx in rounddat._future.values()]
    
    @staticmethod
    def active_contests():
        return [rounddat._contests[idx] for idx in rounddat._active.values()]
    
    @staticmethod
    def finished_contests():
        return [rounddat._contests[idx] for idx in rounddat._finished.values()]

    @staticmethod
    @tasks.loop(minutes=5)
    async def self_cache():
        try:
            rounddat._contests = await clist_api.query()
            rounddat._contests.sort(key=lambda x: x.start_time)

            current_time = dt.datetime.utcnow()
            rounddat._future = {
                contest.id: id for id, contest
                in enumerate(rounddat._contests)
                if contest.start_time > current_time
            }
            rounddat._active = {
                contest.id: id for id, contest
                in enumerate(rounddat._contests)
                if contest.start_time <= current_time <= contest.start_time + contest.duration
            }
            rounddat._finished = {
                contest.id: id for id, contest
                in enumerate(rounddat._contests[-10:])
                if contest.start_time + contest.duration < current_time
            }

            rounddat._forced = False
            logger.info(f"ContestRound cache updated. Total: {len(rounddat._contests)}")
        except Exception as e:
            if not rounddat._forced: return
            logger.error(f"Error updating contestround cache: {e}")
            exit(1)

        await ranklistdat.self_cache()

#----------------#
# Ranklist cache #
#----------------#
        
class ranklistdat:
    _forced: bool = True
    _total: int = 0
    _index: dict[int, int] = {}
    _ranklists: list[Ranklist] = []

    @staticmethod
    def _clear():
        ranklistdat._total = 0
        ranklistdat._index.clear()
        ranklistdat._ranklists.clear()

    @staticmethod
    def _new_entry(ranklist: Ranklist):
        contest_id = ranklist.contest.id
        ranklistdat._ranklists.append(ranklist)
        ranklistdat._index[contest_id] = ranklistdat._total
        ranklistdat._total += 1

    @staticmethod
    def empty() -> bool:
        return not ranklistdat._ranklists
    
    @staticmethod
    def top() -> Ranklist:
        return ranklistdat._ranklists[0]

    @staticmethod
    async def generate(contest_id: int) -> Ranklist:
        if contest_id in ranklistdat._index:
            idx = ranklistdat._index[contest_id]
            return ranklistdat._ranklists[idx]

        try:
            contest, problems, standings = \
                await cf_api.contest.standings(contest_id)
            if contest.phase != 'FINISHED':
                raise RatingChangesUnavailable("", contest_id)
            changes = await cf_api.contest.ratingChanges(contest_id)
            changes = {change.handle: change.newRating - change.oldRating
                       for change in changes}
            ranklist = Ranklist(contest, problems, standings, True)
            ranklist.set_deltas(changes)
        except RatingChangesUnavailable:
            has_teams = any(row.party.teamId is not None
                            for row in standings)
            is_rated = not (contest.is_nonstandard or has_teams)
            
            ranklist = Ranklist(contest, problems, standings, is_rated)
            if is_rated:
                edu = 'Educational' in contest.name
                handles = [row.party.members[0].handle for row in standings]
                current_ratings = await cf_api.user.ratedList(handles)
                current_ratings = {
                    handle: rating for handle, rating
                    in zip(handles, current_ratings)
                    if not edu or rating < 2100
                }
                ranklist.predict(current_ratings)

        ranklistdat._new_entry(ranklist)
        return ranklist

    @staticmethod
    async def self_cache():
        try:
            ranklistdat._clear()
            current_time = dt.datetime.utcnow()
            for contest in reversed(rounddat._contests):
                if contest.start_time <= current_time:
                    await ranklistdat.generate(contest.id)
            ranklistdat._forced = False
            logger.info(f"Ranklist cache updated. Total: {ranklistdat._total}")
        except Exception as e:
            if not ranklistdat._forced: return
            logger.error(f"Error updating ranklist cache: {e}")
            exit(1)
