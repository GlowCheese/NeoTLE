import io
import disnake
import logging
import collections
import datetime as dt

from typing import List
from disnake.ext import commands
from matplotlib import pyplot as plt
from matplotlib import lines as mlines
from PIL import Image, ImageFont, ImageDraw
from matplotlib.ticker import MultipleLocator

# local imports
import constants
from util import cf_api
from database.cache import *
from util.embeds_etc import *
from util import common_utils
import util.graph_common as gc
from util.error_handler import *

logger = logging.getLogger(__name__)



def draw_line_graph(*, horz: list, vert: list, mark='o'):
    plt.plot(horz, vert,
             linestyle='-', marker=mark, markersize=3,
             markerfacecolor='white', markeredgewidth=0.5)

def correct_rating_changes(resp: List[List[RatingChange]]):
    adaptO = [1400, 900, 550, 300, 150, 100, 50]
    adaptN = [900, 550, 300, 150, 100, 50, 0]
    for r in resp:
        if (r[0].newRating < 1000):
            for ind in range(0,(min(7, len(r)))):
                r[ind] = RatingChange(r[ind].contestId, r[ind].contestName, r[ind].handle, r[ind].rank, r[ind].ratingUpdateTimeSeconds, r[ind].oldRating+adaptO[ind], r[ind].newRating+adaptN[ind])
        else:
            r[0] = RatingChange(r[0].contestId, r[0].contestName, r[0].handle, r[0].rank, r[0].ratingUpdateTimeSeconds, r[0].oldRating+1500, r[0].newRating)
    for r in resp:
        for ind in range(0,len(r)):
            r[ind] = RatingChange(r[ind].contestId, r[ind].contestName, r[ind].handle, r[ind].rank, r[ind].ratingUpdateTimeSeconds, r[ind].oldRating + 4*(r[ind].newRating-r[ind].oldRating), r[ind].newRating)

def get_leaderboard_image(rows: List[tuple], font: ImageFont.FreeTypeFont) -> Image.Image:
    SMOKE_WHITE = (250, 250, 250)
    BLACK = (0, 0, 0)
    img = Image.new('RGB', (900, 450), color=SMOKE_WHITE)
    draw = ImageDraw.Draw(img)

    START_X, START_Y = 20, 20
    Y_INC = 32
    WIDTH_RANK = 64
    WIDTH_NAME = 340

    def draw_row(pos, handle, rating, points, color, y):
        x = START_X
        draw.text((x, y), pos, fill=color, font=font)
        x += WIDTH_RANK
        draw.text((x, y), handle, fill=color, font=font)
        x += WIDTH_NAME
        draw.text((x, y), rating, fill=color, font=font)
        x += WIDTH_NAME
        draw.text((x, y), points, fill=color, font=font)

    y = START_Y
    # draw header
    draw_row('#', 'Username', 'Problems (Rating)', 'Points', BLACK, y)
    y += int(Y_INC * 1.5)

    # trim name to fit in the column width
    def _trim(name):
        width = WIDTH_NAME - 10
        while font.getsize(name)[0] > width:
            name = name[:-4] + '...'  # "…" is printed as floating dots
        return name

    for i, (handle, count, average, points) in enumerate(rows):
        handle = _trim(handle)
        color = common_utils.get_rating_color(average).value
        count = f"{count} ({average})"
        
        draw_row(str(i + 1), handle, count, str(points), color, y)
        if average and average >= 3000:  # nutella
            nutella_x = START_X + WIDTH_RANK
            draw.text((nutella_x, y), handle[0], fill=BLACK, font=font)

        y += Y_INC

    return img

def nice_sub_type(types):
    nice_map = {'CONTESTANT':'Contest: {}',
                'OUT_OF_COMPETITION':'Unofficial: {}',
                'VIRTUAL':'Virtual: {}',
                'PRACTICE':'Practice: {}'}
    return [nice_map[t] for t in types]

def get_party_types(args: List[str]):
    partyTypes = []
    if '+contest' in args: args.remove('+contest'); partyTypes.append('CONTESTANT')
    if '+virtual' in args: args.remove('+virtual'); partyTypes.append('VIRTUAL')
    if '+practice' in args: args.remove('+practice'); partyTypes.append('PRACTICE')
    return partyTypes or ['CONTESTANT', 'OUT_OF_COMPETITION', 'VIRTUAL', 'PRACTICE']

class Plot(commands.Cog, description = "I plot graphs"):
    def __init__(self, bot: commands.AutoShardedInteractionBot) -> None:
        self.bot = bot
        self.font = ImageFont.truetype(constants.CJK_BOLD, size=26)

    @commands.slash_command(description="Plot group")
    async def plot(self, inter):
        pass

    @commands.cooldown(1, 120, commands.BucketType.guild)
    @commands.slash_command(description='Show weekly leaderboard')
    async def leaderboard(self, inter):
        await inter.response.defer()

        cfusers = userdat.fetch_guild_cfusers(guild=inter.guild)
        since = (dt.datetime.now() - dt.timedelta(days=7)).timestamp()

        CHUNK_SIZE = 100
        result: List[dict] = []
        for cfuser in cfusers:
            count = points = average = 0

            for start in range(1, 9999, CHUNK_SIZE):
                chunk = await cf_api.user.status(handle=cfuser.handle, from_=start, count=CHUNK_SIZE, silent=True)
                Submission.filter(chunk, verdict='OK', unique=True, rated=True, since=since)
                if not chunk: break

                logger.info(chunk)

                count += len(chunk)
                average += sum(sub.problem.rating for sub in chunk)
                points += sum(sub.problem.rating//100-7 for sub in chunk)
                
            if count == 0: continue
            average = average // count // 100 * 100
            result.append((cfuser.handle, count, average, points))
        
        result.sort(key=lambda row: row[3], reverse=True)
        result = result[: min(10, len(result))]

        img = get_leaderboard_image(result, self.font)
        buffer = io.BytesIO()
        img.save(buffer, 'png')
        buffer.seek(0)
        msg = "Weekly Leaderboard"
        await inter.edit_original_message(msg, file=disnake.File(buffer, 'leaderboard_p1.png'))

    @plot.sub_command(description='Plot rating graph')
    async def rating(self, inter: disnake.ApplicationCommandInteraction,
                     handles: str = "", args: str = "", since: str = None):
        """
        Plots rating graph for the handles provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+zoom) (+peak)
        since: [[[dd]mm]yyyy]
        """

        await inter.response.defer()
        
        if handles:
            handles = handles.split()
        else:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handles = [cfuser.handle]

        args = args.split() if args else []
        since = 0 if not since else parse_date(since)

        changes: List[List[RatingChange]] = []
        for handle in handles:
            rating_changes = await cf_api.user.rating(handle=handle, silent=True)
            RatingChange.filter(rating_changes, since=since)
            if not rating_changes: raise HandleNotRated(handle)

            if '+peak' in args:
                max_rate, res = 0, []
                for change in rating_changes:
                    if change.newRating >= max_rate:
                        max_rate = change.newRating
                        res.append(change)
                change = res
            
            changes.append(rating_changes)

        # plot
        plt.clf()
        plt.axes().set_prop_cycle(gc.rating_color_cycler)

        for rating_changes in changes:
            ratings, times = [], []
            for rating_change in rating_changes:
                ratings.append(rating_change.newRating)
                times.append(dt.datetime.fromtimestamp(rating_change.ratingUpdateTimeSeconds))

            draw_line_graph(horz=times, vert=ratings, mark='o')

        gc.plot_rating_bg(common_utils.RATED_RANKS)
        plt.gcf().autofmt_xdate()

        if '+zoom' not in args:
            min_rating = 9999
            max_rating = 0
            for rating_changes in changes:
                for rating in rating_changes:
                    min_rating = min(min_rating, rating.newRating)
                    max_rating = max(max_rating, rating.newRating)
            plt.ylim(min_rating - 100, max_rating + 200)

        current_ratings = [rating_changes[-1].newRating for rating_changes in changes]
        labels = [gc.StrWrap(f'{handle} ({rating})') for handle, rating in zip(handles, current_ratings)]
        plt.legend(labels, bbox_to_anchor=(0, 1, 1, 0), loc='lower left', mode='expand', ncol=2)

        image = gc.get_current_figure_as_file()

        embed = cf_color_embed()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description='Plot Codeforces extremes graph')
    async def extreme(self, inter: disnake.ApplicationCommandInteraction,
                      handle: str = "", since: str = None):
        """
        Plots pairs of lowest and highest rated solved problem for every participated rated contest.

        Parameters
        ----------
        handle: Handle of the user
        since: [[[dd]mm]yyyy]
        """
        await inter.response.defer()

        if not handle:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handle = cfuser.handle

        changes = await cf_api.user.rating(handle=handle, silent=True)
        if not changes: raise HandleNotRated(handle)
        rating = max(changes, key=lambda change: change.ratingUpdateTimeSeconds).newRating

        since = 0 if not since else parse_date(since)

        RatingChange.filter(changes, since=since)
        contest_ids = [change.contestId for change in changes]
        
        subs_by_contest_id: dict[int, List[Submission]] = {contest_id: [] for contest_id in contest_ids}
        for sub in await cf_api.user.status(handle=handle, silent=True):
            if sub.problem.rating is not None \
            and sub.contestId in subs_by_contest_id \
            and sub.author.participantType == 'CONTESTANT':
                subs_by_contest_id[sub.contestId].append(sub)

        data: List[tuple[dt.datetime, Optional[int], Optional[int]]] = []
        for change in changes:
            contest_id = change.contestId
            if not subs_by_contest_id[contest_id]: continue

            problemset = problemdat.get(contest_id=contest_id)
            contest_date = dt.datetime.fromtimestamp(contestdat.get(contest_id=contest_id)[0].end_time)
            solved = [sub.problem.index for sub in subs_by_contest_id[contest_id] if sub.verdict == 'OK']
            min_unsolved = min((prob.rating for prob in problemset if prob.index not in solved), default=None)
            max_solved   = max((prob.rating for prob in problemset if prob.index     in solved), default=None)
            data.append((contest_date, min_unsolved, max_solved))
                    
        regular, fullsolves, nosolves = [], [], []
        for t, mn, mx in data:
            if mn and mx: regular.append((t, mn, mx))
            elif mx: fullsolves.append((t, mx))
            elif mn: nosolves.append((t, mn))

        solvedcolor = 'tab:orange'
        unsolvedcolor = 'tab:blue'
        linecolor = '#00000022'
        outlinecolor = '#00000022'

        # plot
        def scatter_outline(*args, **kwargs):
            plt.scatter(*args, **kwargs)
            kwargs['zorder'] -= 1
            kwargs['color'] = outlinecolor
            if kwargs['marker'] == '*': kwargs['s'] *= 3
            elif kwargs['marker'] == 's': kwargs['s'] *= 1.5
            else: kwargs['s'] *= 2
            if 'alpha' in kwargs: del kwargs['alpha']
            if 'label' in kwargs: del kwargs['label']
            plt.scatter(*args, **kwargs)

        plt.clf()
        time_scatter, plot_min, plot_max = zip(*regular)
        scatter_outline(time_scatter, plot_min, zorder=10, s=14, marker='o', color=unsolvedcolor, label='Easiest unsolved')
        scatter_outline(time_scatter, plot_max, zorder=10, s=14, marker='o', color=solvedcolor, label='Hardest solved')

        ax = plt.gca()
        for t, mn, mx in regular: ax.add_line(mlines.Line2D((t, t), (mn, mx), color=linecolor)) 
        if fullsolves: scatter_outline(*zip(*fullsolves), zorder=15, s=42, marker='*', color=solvedcolor)
        if nosolves: scatter_outline(*zip(*nosolves), zorder=15, s=32, marker='X', color=unsolvedcolor)

        plt.legend(title=f'{handle}: {rating}', title_fontsize=plt.rcParams['legend.fontsize'], loc='upper left').set_zorder(20)
        gc.plot_rating_bg(common_utils.RATED_RANKS)

        plt.gcf().autofmt_xdate()
        image = gc.get_current_figure_as_file()

        embed = cf_color_embed()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description='Show speed of solving problems by rating')
    async def speed(self, inter: disnake.ApplicationCommandInteraction,
                    handles: str = None, args: str = "", since: str = None):
        """
        Plot average time spent on problems of particular rating during contest.

        Parameters
        ----------
        handles: CodeForces handles (separated by spaces)
        args: (+contest) (+virtual)
        since: [[[dd]mm]yyyy]
        """
        await inter.response.defer()

        if handles:
            handles = handles.split()
        else:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handles = [cfuser.handle]
        
        args = args.split() if args else []
        partyInclude = []
        if '+contest' in args: partyInclude.append('CONTESTANT')
        if '+virtual' in args: partyInclude.append('VIRTUAL')
        since = 0 if not since else parse_date(since)

        resp = [await cf_api.user.status(handle=handle, silent=True) for handle in handles]
        for x in resp: Submission.filter(x, since=since, rated=True, verdict='OK', unique=True,
                                         partyInclude=partyInclude, partyExclude=["PRACTICE"])

        plt.clf()
        plt.xlabel('Rating')
        plt.ylabel('Minutes spent')

        max_time = 0  # for ylim

        for submissions in resp:
            scatter_points = []  # only matters if +scatter

            solved_by_contest = collections.defaultdict(lambda: [])
            for submission in submissions:
                # [solve_time, problem rating, problem index] for each solved problem
                solved_by_contest[submission.contestId].append([
                    submission.relativeTimeSeconds,
                    submission.problem.rating,
                    submission.problem.index
                ])

            time_by_rating = collections.defaultdict(lambda: [])
            for events in solved_by_contest.values():
                events.sort()
                solved_subproblems = dict()
                last_ac_time = 0

                for (current_ac_time, rating, problem_index) in events:
                    time_to_solve = current_ac_time - last_ac_time
                    last_ac_time = current_ac_time

                    # if there are subproblems, add total time for previous subproblems to current one
                    if len(problem_index) == 2 and problem_index[1].isdigit():
                        time_to_solve += solved_subproblems.get(problem_index[0], 0)
                        solved_subproblems[problem_index[0]] = time_to_solve

                    time_by_rating[rating].append(time_to_solve / 60)  # in minutes

            for rating in time_by_rating.keys():
                times = time_by_rating[rating]
                time_by_rating[rating] = sum(times) / len(times)

            xs = sorted(time_by_rating.keys())
            ys = [time_by_rating[rating] for rating in xs]

            max_time = max(max_time, max(ys, default=0))
            plt.plot(xs, ys)

        labels = [gc.StrWrap(handle) for handle in handles]
        plt.legend(labels)
        plt.ylim(0, max_time + 5)

        # make xticks divisible by 100
        ticks = plt.gca().get_xticks()
        base = ticks[1] - ticks[0]
        plt.gca().get_xaxis().set_major_locator(MultipleLocator(base = max(base // 100 * 100, 100)))

        image = gc.get_current_figure_as_file()
        embed = cf_color_embed(title='Plot of average time spent on a problem')
        attach_image(embed, image)
        set_author_footer(embed, inter.author)

        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description='Plot performance graph')
    async def performance(self, inter: disnake.ApplicationCommandInteraction,
                          handles: str = None, args: str = "", since: str = None):
        """
        Plots performance graph for the handles provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+zoom)
        since: [[[dd]mm]yyyy]
        """
        await inter.response.defer()

        if handles:
            handles = handles.split()
        else:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handles = [cfuser.handle]
    
        args = args.split() if args else []
        since = 0 if not since else parse_date(since)

        resp: List[List[RatingChange]] = []
        for handle in handles:
            changes = await cf_api.user.rating(handle=handle, silent=True)
            RatingChange.filter(changes, since=since)
            if not changes: raise HandleNotRated(handle)
            resp.append(changes)

        # extract last rating before corrections
        current_ratings = [rating_changes[-1].newRating for rating_changes in resp]
        correct_rating_changes(resp)

        # plot
        plt.clf()
        plt.axes().set_prop_cycle(gc.rating_color_cycler)
        for rating_changes in resp:
            ratings, times = [], []
            for rating_change in rating_changes:
                ratings.append(rating_change.oldRating)
                times.append(dt.datetime.fromtimestamp(rating_change.ratingUpdateTimeSeconds))

            draw_line_graph(horz=times, vert=ratings, mark='o')
            
        if '+zoom' not in args:
            min_rating = 9999
            max_rating = 0
            for rating_changes in resp:
                for rating in rating_changes:
                    min_rating = min(min_rating, rating.oldRating)
                    max_rating = max(max_rating, rating.oldRating)
            plt.ylim(min_rating - 100, max_rating + 200)

        gc.plot_rating_bg(RATED_RANKS)
        plt.gcf().autofmt_xdate()
        labels = [gc.StrWrap(f'{handle} ({rating})') for handle, rating in zip(handles, current_ratings)]
        plt.legend(labels, loc='upper left') 

        image = gc.get_current_figure_as_file()
        
        embed = cf_color_embed()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description="Show histogram of solved problems' rating on CF")
    async def solved(self, inter: disnake.ApplicationCommandInteraction,
                     handles: str = None, args: str = "", since: str = None,
                     min_rating: commands.Range[int, 800, 3500] = 800,
                     max_rating: commands.Range[int, 800, 3500] = 3500):
        """
        Shows a histogram of solved problems' rating on Codeforces for the handles provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+practice) (+contest) (+virtual) (+tags...)
        since: [[[dd]mm]yyyy]
        min_rating: Minimum rating of solved problems
        max_rating: Maximum rating of solved problems 
        """
        await inter.response.defer()

        if handles:
            handles = handles.split()
        else:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handles = [cfuser.handle]

        args = args.split() if args else []
        partyTypes = get_party_types(args)
        since = 0 if not since else parse_date(since)
        tags = translate_tags([arg[1:] for arg in args])

        all_solved_subs: List[List[Submission]] = []
        for handle in handles:
            submissions = await cf_api.user.status(handle=handle, silent=True)
            Submission.filter(submissions,
                              since=since, verdict='OK', unique=True,
                              min_rating=min_rating, max_rating=max_rating,
                              rated=True, partyInclude=partyTypes, tags=tags)
            if not submissions: raise OrdinaryError(f'No problems solved by `{handle}`')

            all_solved_subs.append(submissions)

        # plot
        plt.clf()
        plt.xlabel('Problem rating')
        plt.ylabel('Number solved')
        if len(handles) == 1:
            # Display solved problem separately by type for a single user.
            handle, solved_by_type = handles[0], Submission.classify(all_solved_subs[0])
            all_ratings = [[sub.problem.rating for sub in solved_by_type[sub_type]]
                           for sub_type in partyTypes]

            nice_names = nice_sub_type(partyTypes)
            labels = [name.format(len(ratings)) for name, ratings in zip(nice_names, all_ratings)]

            step = 100
            # shift the range to center the text
            hist_bins = list(range(min_rating - step // 2, max_rating + step // 2 + 1, step))
            plt.hist(all_ratings, stacked=True, bins=hist_bins, label=labels)
            total = sum(map(len, all_ratings))
            plt.legend(title=f'{handle}: {total}', title_fontsize=plt.rcParams['legend.fontsize'],
                       loc='upper right')

        else:
            all_ratings = [[sub.problem.rating for sub in solved_subs]
                           for solved_subs in all_solved_subs]
            labels = [gc.StrWrap(f'{handle}: {len(ratings)}')
                      for handle, ratings in zip(handles, all_ratings)]

            step = 200 if max_rating - min_rating > 3000 // len(handles) else 100
            hist_bins = list(range(min_rating - step // 2, max_rating + step // 2 + 1, step))
            plt.hist(all_ratings, bins=hist_bins)
            plt.legend(labels, loc='upper right')

        image = gc.get_current_figure_as_file()
        embed = cf_color_embed(title='Histogram of problems solved on Codeforces')
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Plot(bot))