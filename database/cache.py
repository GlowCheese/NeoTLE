import aiohttp

from lv0 import *
from database import users
from bs4 import BeautifulSoup
from disnake.ext import tasks
from database import authordb
from lv1 import cf_api, clist_api
from lv1.paginator import chunkify
from lv1.subfilter import SubFilter
from aiohttp.client import ClientSession

logger = logging.getLogger(__name__)


#---------------#
# Contest cache #
#---------------#

class contestdat:
    _forced: bool = True
    _contests: list[Contest] = []
    _index: dict[int, int] = {}

    @staticmethod
    def get_by_id(contest_id: int = None) -> Contest | None:
        try:
            idx = contestdat._index[contest_id]
            return contestdat._contests[idx]
        except KeyError:
            return None
        
    @staticmethod
    @tasks.loop(hours=12)
    async def self_cache():
        try:
            contestdat._contests = await cf_api.contest.list()
            contestdat._index = {}
            for idx, contest in enumerate(contestdat._contests):
                contestdat._index[contest.id] = idx

            await authordat.self_cache()
            contestdat._forced = False
        except Exception as e:
            if not contestdat._forced: return
            log_error(logger, f"Error while updating contest cache", e)
            exit(1)


#---------------------#
# ContestAuthor cache #
#---------------------#
        
class authordat:
    _forced: bool = True

    @staticmethod
    @cf_api.cf_ratelimit
    async def _update(contest_id: int, session: ClientSession):
        if authordb.get_authors(contest_id) is not None: return
        
        # Fresh data needs to be fetched
        url = f'https://codeforces.com/contests/{contest_id}'
        async with session.get(url) as resp:
            if resp.status in [503, 405]:
                raise cf_api.CallLimitError("Service Unavailable")
            if resp.status != 200:
                raise cf_api.ApiClientError(resp.status)
            if url != str(resp.url): return

            html = await resp.text()
            soup = BeautifulSoup(html, 'html.parser')
            user_tags = soup.find_all('a', {'class': 'rated-user'})
            result = [tag.text for tag in user_tags]
            authordb.new_entry(contest_id, result)

    @staticmethod
    async def self_cache():
        try:
            async with aiohttp.ClientSession() as session:
                for contest in contestdat._contests:
                    if contest.end_time >= time.time(): continue
                    await authordat._update(contest.id, session)
            authordat._forced = False
        except Exception as e:
            if not authordat._forced: return
            log_error(logger, f"Error while updating author cache", e)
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
        except Exception as e:
            if not problemdat._forced: return
            log_error(logger, f"Error while updating problem cache", e)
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
            userdat._index.pop(handle)
            userdat._index.pop(userid)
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
            (member, x[1]) for x in userdat._users
            if x and (member := guild.get_member(x[0]))
        ]

    @staticmethod
    @tasks.loop(hours=1)
    async def self_cache():
        try:
            if userdat._total == 0: user_pairs = users.fetchall()
            else: user_pairs = [(x[0], x[1].handle) for x in userdat._users if x]

            handles = chunkify([x[1] for x in user_pairs], 500)
            resp = [x for chunk in handles for x in await cf_api.user.info(chunk)]

            userdat._clear()
            for (userid, handle), cfuser in zip(user_pairs, resp):
                userdat._new_entry(userid, cfuser)
                if handle == cfuser.handle: continue
                users.set_handle(userid, cfuser.handle)
            userdat._forced = False
        except Exception as e:
            if not userdat._forced: return
            log_error(logger, f"Error while updating user cache", e)
            exit(1)

    @staticmethod
    def handle_check(fun):
        @functools.wraps(fun)
        async def f(self, inter: disnake.ApplicationCommandInteraction, *args, **kwargs):
            userdat.get(userid=inter.author.id)
            await fun(self, inter, *args, **kwargs)
        return f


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
    def future_contests() -> list[ContestRound]:
        return [rounddat._contests[idx] for idx in rounddat._future.values()]
    
    @staticmethod
    def active_contests() -> list[ContestRound]:
        return [rounddat._contests[idx] for idx in rounddat._active.values()]
    
    @staticmethod
    def finished_contests() -> list[ContestRound]:
        return [rounddat._contests[idx] for idx in rounddat._finished.values()]

    @staticmethod
    @tasks.loop(hours=1)
    async def self_cache():
        try:
            rounddat._contests = await clist_api.query()
            rounddat._contests.sort(key=lambda x: x.start_time)

            current_time = datetime.utcnow()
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

        except Exception as e:
            if not rounddat._forced: return
            log_error(logger, f"Error while updating contestround cache", e)
            exit(1)


#----------------#
# Ranklist cache #
#----------------#
        
class ranklistdat:
    _total: int = 0
    _index: dict[int, int] = {}
    _ranklists: list[Ranklist] = []

    @staticmethod
    def _rebalance():
        if ranklistdat._total < 100: return
        idx = ranklistdat._total - 100
        contest_id = ranklistdat._ranklists[idx].contest.id
        ranklistdat._index.pop(contest_id)
        ranklistdat._ranklists[idx] = None

    @staticmethod
    def _new_entry(ranklist: Ranklist):
        contest_id = ranklist.contest.id
        ranklistdat._ranklists.append(ranklist)
        ranklistdat._index[contest_id] = ranklistdat._total
        ranklistdat._total += 1
        ranklistdat._rebalance()

    @staticmethod
    def top() -> Ranklist:
        """Return the ranklist with max contest.end_time"""
        if ranklistdat._total == 0: return None

        best = 0
        for idx in range(ranklistdat._total):
            if (
                ranklistdat._ranklists[idx].contest.end_time >
                ranklistdat._ranklists[best].contest.end_time
            ): best = idx
        return ranklistdat._ranklists[best]

    @staticmethod
    async def get(contest_id: int) -> Ranklist:
        if contest_id in ranklistdat._index:
            idx = ranklistdat._index[contest_id]
            return ranklistdat._ranklists[idx]

        ranklist = await ranklistdat.generate(contest_id)
        ranklistdat._new_entry(ranklist)
        return ranklist

    @staticmethod
    async def generate(contest_id: int) -> Ranklist:
        if contest_id in ranklistdat._index:
            idx = ranklistdat._index[contest_id]
            return ranklistdat._ranklists[idx]

        try:
            contest, problems, standings = \
                await cf_api.contest.standings(contest_id)
            if contest.phase != 'FINISHED':
                raise cf_api.RatingChangesUnavailable(contest_id)
            changes = await cf_api.contest.ratingChanges(contest_id)
            changes = {change.handle: change.newRating - change.oldRating
                       for change in changes}
            ranklist = Ranklist(contest, problems, standings, True)
            ranklist.set_deltas(changes)
        except cf_api.RatingChangesUnavailable:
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

        return ranklist

    @staticmethod
    @tasks.loop(minutes=5)
    async def self_cache():
        for to_remove in range(ranklistdat._total):
            if ranklistdat._ranklists[to_remove] != None:
                ranklistdat._ranklists = ranklistdat._ranklists[to_remove:]
                ranklistdat._total -= to_remove
                break

        now = int(time.time())
        for idx in range(ranklistdat._total):
            ranklist = ranklistdat._ranklists[idx]
            ranklistdat._index[ranklist.contest.id] = idx
            if now - ranklist.cache_time >= 8 * 60:
                contest_id = ranklist.contest.id
                ranklist = await ranklistdat.generate(contest_id)
                ranklistdat._ranklists[idx] = ranklist

        for contest_id in rounddat._active.keys():
            await ranklistdat.get(contest_id)

        try:
            contest_id = list(rounddat._finished.keys())[-1]
            await ranklistdat.get(contest_id)
        except IndexError:
            pass
            