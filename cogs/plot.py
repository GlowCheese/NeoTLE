import io
import disnake
import logging
import itertools
import collections
import datetime as dt
import matplotlib.dates as mdates

from typing import List
from disnake.ext import commands
from matplotlib import pyplot as plt
from matplotlib import lines as mlines
from PIL import Image, ImageFont, ImageDraw
from matplotlib.ticker import MultipleLocator

# local imports
import core.constants as constants
from util import cf_api
from database.cache import *
from util.embeds_etc import *
from util import common_utils
import util.graph_common as gc
from util.error_handler import *

logger = logging.getLogger(__name__)



#----------------------#
#    Plotting utils    #
#----------------------#

def get_party_types(args: List[str]):
    partyTypes = []
    if '+contest' in args: args.remove('+contest'); partyTypes.append('CONTESTANT')
    if '+virtual' in args: args.remove('+virtual'); partyTypes.append('VIRTUAL')
    if '+practice' in args: args.remove('+practice'); partyTypes.append('PRACTICE')
    return partyTypes or ['CONTESTANT', 'OUT_OF_COMPETITION', 'VIRTUAL', 'PRACTICE']


def nice_sub_type(types):
    nice_map = {'CONTESTANT':'Contest: {}',
                'OUT_OF_COMPETITION':'Unofficial: {}',
                'VIRTUAL':'Virtual: {}',
                'PRACTICE':'Practice: {}'}
    return [nice_map[t] for t in types]

def correct_rating_changes(resp: List[List[RatingChange]]):
    adaptO = [1400, 900, 550, 300, 150, 100, 50]
    adaptN = [900, 550, 300, 150, 100, 50, 0]
    for r in resp:
        if (r[0].newRating < 1000):
            for ind in range(0,(min(7, len(r)))):
                r[ind].oldRating += adaptO[ind]
                r[ind].newRating += adaptN[ind]
        else:
            r[0].oldRating += 1500
    for r in resp:
        for ind in range(0,len(r)):
            r[ind].oldRating += 4*(r[ind].newRating-r[ind].oldRating)



#--------------------------#
#    Plotting functions    #
#--------------------------#

def get_leaderboard_image(rows: List[tuple], font: ImageFont.FreeTypeFont) -> Image.Image:
    SMOKE_WHITE = (250, 250, 250)
    BLACK = (0, 0, 0)
    image = Image.new('RGB', (900, 450), color=SMOKE_WHITE)
    draw = ImageDraw.Draw(image)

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
        while font.getlength(name) > width:
            name = name[:-4] + '...'  # "…" is printed as floating dots
        return name

    for i, (handle, count, average, points) in enumerate(rows):
        handle = _trim(handle)
        color = get_rating_color(average).to_rgb()
        count = f"{count} ({average})"
        
        draw_row(str(i + 1), handle, count, str(points), color, y)
        if average and average >= 3000:  # nutella
            nutella_x = START_X + WIDTH_RANK
            draw.text((nutella_x, y), handle[0], fill=BLACK, font=font)

        y += Y_INC

    return image


def plot_extreme(regular: list, fullsolves: list, nosolves: list, handle: str, rating: int):
    solvedcolor = 'tab:orange'
    unsolvedcolor = 'tab:blue'
    linecolor = '#00000022'
    outlinecolor = '#00000022'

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
    gc.plot_rating_bg(RATED_RANKS)

    plt.gcf().autofmt_xdate()
    return gc.get_current_figure_as_file()


def plot_hist(handles: List[str], resp: List[List[Submission]], partyTypes: List[str], phase_time: dt.timedelta):
    plt.clf()
    plt.xlabel('Time')
    plt.ylabel('Number solved')
    if len(handles) == 1:
        handle, submissions = handles[0], resp[0]
        solved_by_type = Submission.classify_by_type(submissions)

        all_times = [[dt.datetime.fromtimestamp(sub.creationTimeSeconds) for sub in solved_by_type[sub_type]]
                        for sub_type in partyTypes]

        nice_names = nice_sub_type(partyTypes)
        labels = [name.format(len(times)) for name, times in zip(nice_names, all_times)]

        dlo = min(itertools.chain.from_iterable(all_times)).date()
        dhi = (dt.datetime.today() + dt.timedelta(days=1)).date()
        phase_cnt = math.ceil((dhi - dlo) / phase_time)
        plt.hist(
            all_times,
            stacked=True,
            label=labels,
            range=(dhi - phase_cnt * phase_time, dhi),
            bins=min(40, phase_cnt))

        total = sum(map(len, all_times))
        plt.legend(title=f'{handle}: {total}', title_fontsize=plt.rcParams['legend.fontsize'])
    else:
        all_times = [[dt.datetime.fromtimestamp(sub.creationTimeSeconds) for sub in solved_subs]
                        for solved_subs in resp]

        labels = [gc.StrWrap(f'{handle}: {len(times)}')
                    for handle, times in zip(handles, all_times)]

        dlo = min(itertools.chain.from_iterable(all_times)).date()
        dhi = (dt.datetime.today() + dt.timedelta(days=1)).date()
        phase_cnt = math.ceil((dhi - dlo) / phase_time)
        plt.hist(
            all_times,
            range=(dhi - phase_cnt * phase_time, dhi),
            bins=min(40 // len(handles), phase_cnt))
        plt.legend(labels)

    locator = mdates.AutoDateLocator()
    plt.gca().xaxis.set_major_locator(locator)
    plt.gca().xaxis.set_major_formatter(mdates.AutoDateFormatter(locator))

    plt.gcf().autofmt_xdate()
    return gc.get_current_figure_as_file()


def plot_performance(resp: List[List[RatingChange]], handles: List[str], current_ratings: List[int], zoom):
    plt.clf()
    plt.axes().set_prop_cycle(gc.rating_color_cycler)
    for rating_changes in resp:
        ratings, times = [], []
        for rating_change in rating_changes:
            ratings.append(rating_change.oldRating)
            times.append(dt.datetime.fromtimestamp(rating_change.ratingUpdateTimeSeconds))

        gc.draw_line_graph(horz=times, vert=ratings, mark='o')
        
    if not zoom:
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
    plt.legend(labels, bbox_to_anchor=(0, 1, 1, 0), loc='lower left', mode='expand', ncol=2)

    return gc.get_current_figure_as_file()


def plot_rating(changes: List[List[RatingChange]], handles: List[str], zoom):
    plt.clf()
    plt.axes().set_prop_cycle(gc.rating_color_cycler)

    for rating_changes in changes:
        ratings, times = [], []
        for rating_change in rating_changes:
            ratings.append(rating_change.newRating)
            times.append(dt.datetime.fromtimestamp(rating_change.ratingUpdateTimeSeconds))

        gc.draw_line_graph(horz=times, vert=ratings, mark='o')

    gc.plot_rating_bg(RATED_RANKS)
    plt.gcf().autofmt_xdate()

    if not zoom:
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

    return gc.get_current_figure_as_file()


def plot_solved(all_solved_subs: List[List[Submission]], handles: List[str], partyTypes: List[str],
            min_rating: int, max_rating: int):
    plt.clf()
    plt.xlabel('Problem rating')
    plt.ylabel('Number solved')
    if len(handles) == 1:
        # Display solved problem separately by type for a single user.
        handle, solved_by_type = handles[0], Submission.classify_by_type(all_solved_subs[0])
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

    return gc.get_current_figure_as_file()


def plot_speed(resp: List[List[Submission]], handles: List[str]):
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

    return gc.get_current_figure_as_file()


def plot_visualrank(title: str, rating_changes: list[RatingChange]):
    xmargin = ymargin = 50

    ylim = 200
    ymin, ymax = -ylim, ylim
    xmin, xmax = 0, max(rating_change.rank for rating_change in rating_changes)

    ranks, delta, color = [], [], []
    for rating_change in rating_changes:
        user_delta = rating_change.newRating - rating_change.oldRating

        if (xmin - xmargin <= rating_change.rank <= xmax + xmargin
                and ymin - ymargin <= user_delta <= ymax + ymargin):
            ranks.append(rating_change.rank)
            delta.append(user_delta)
            color.append(rating2rank(rating_change.oldRating).color_graph)

    plt.clf()
    plt.figure(figsize=(12, 8))
    plt.title(title)
    plt.xlabel('Rank')
    plt.ylabel('Rating Changes')

    mark_size = min(200.0, 2e4 / len(ranks))
    plt.xlim(xmin - xmargin, xmax + xmargin)
    plt.ylim(ymin - ymargin, ymax + ymargin)
    plt.scatter(ranks, delta, s=mark_size, c=color)

    return gc.get_current_figure_as_file()



#------------------#
#    Main class    $
#------------------#

class Plot(commands.Cog, description = "Graph plotting and leaderboard"):
    def __init__(self, bot: commands.AutoShardedInteractionBot) -> None:
        self.bot = bot
        self.font = ImageFont.truetype(constants.CJK_BOLD, size=26)

    @commands.slash_command(description="Plot group")
    async def plot(self, inter: disnake.ApplicationCommandInteraction):
        pass

    @commands.cooldown(1, 60, commands.BucketType.guild)
    @commands.slash_command(description='Show weekly leaderboard')
    async def leaderboard(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        cfusers = userdat.fetch_guild_users(guild=inter.guild)
        since = (dt.datetime.now() - dt.timedelta(days=7)).timestamp()

        CHUNK_SIZE = 100
        result: List[dict] = []
        for cfuser in cfusers:
            count = points = average = 0

            for start in range(1, 9999, CHUNK_SIZE):
                chunk = await cf_api.user.status(handle=cfuser.handle, from_=start, count=CHUNK_SIZE, silent=True)
                Submission.filter(chunk, verdict='OK', unique=True, rated=True, since=since)
                if not chunk: break

                count += len(chunk)
                average += sum(sub.problem.rating for sub in chunk)
                points += sum(sub.problem.rating//100-7 for sub in chunk)
                
            if count == 0: continue
            average = average // count // 100 * 100
            result.append((cfuser.handle, count, average, points))
        
        result.sort(key=lambda row: row[3], reverse=True)
        result = result[: min(10, len(result))]

        image = get_leaderboard_image(result, self.font)
        image = gc.image_to_file(image)
        embed = cf_color_embed()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)

        msg = "Weekly Leaderboard"
        await inter.edit_original_message(msg, embed=embed, file=image)

    @plot.sub_command(description='Plot rating graph')
    async def rating(
        self, inter: disnake.ApplicationCommandInteraction,
        handles: str = "", args: str = "", since: str = None
    ):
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
                rating_changes = res
            
            changes.append(rating_changes)

        image = plot_rating(changes, handles, 'zoom' in args)

        embed = cf_color_embed()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description='Plot Codeforces extremes graph')
    async def extreme(
        self, inter: disnake.ApplicationCommandInteraction,
        handle: str = "", since: str = None
    ):
        """
        Lowest and highest solved rated problem for every participated contest.

        Parameters
        ----------
        handle: Codeforces handle
        since: [[[dd]mm]yyyy]
        """

        await inter.response.defer()
    
        if not handle:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handle = cfuser.handle
        else:
            cfuser, = await cf_api.user.info(handles=[handle], silent=True)

        since = 0 if not since else parse_date(since)
        submissions = await cf_api.user.status(handle=handle, silent=True)
        Submission.filter(submissions, rated=True, partyType='CONTESTANT', since=since)

        regular, fullsolves, nosolves = [], [], []
        subs_by_contest = Submission.classify_by_contest(submissions)

        for contest_id, subs in subs_by_contest.items():
            problemset = problemdat.get(contest_id=contest_id)
            contest_date = dt.datetime.fromtimestamp(contestdat.get(contest_id=contest_id)[0].end_time)

            solved = [sub.problem.index for sub in subs if sub.verdict == 'OK']
            mx = max((prob.rating for prob in problemset if prob.index     in solved), default=None)
            mn = min((prob.rating for prob in problemset if prob.index not in solved), default=None)

            if mn and mx: regular.append((contest_date, mn, mx))
            elif mx: fullsolves.append((contest_date, mx))
            elif mn: nosolves.append((contest_date, mn))

        image = plot_extreme(regular, fullsolves, nosolves, handle, cfuser.rating)

        embed = cf_color_embed()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description='Show speed of solving problems by rating')
    async def speed(
        self, inter: disnake.ApplicationCommandInteraction,
        handles: str = None, args: str = "", since: str = None
    ):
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

        image = plot_speed(resp, handles)

        embed = cf_color_embed(title='Plot of average time spent on a problem')
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description='Show performance graph')
    async def performance(
        self, inter: disnake.ApplicationCommandInteraction,
        handles: str = None, args: str = "", since: str = None
    ):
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
            resp.append(changes)

        # extract last rating before corrections
        current_ratings = [rating_changes[-1].newRating for rating_changes in resp]
        correct_rating_changes(resp)
        for i, changes in enumerate(resp):
            RatingChange.filter(changes, since=since)
            if not changes: raise HandleNotRated(handles[i])

        image = plot_performance(resp, handles, current_ratings, 'zoom' in args)
        
        embed = cf_color_embed()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description="Show histogram of solved problems' rating on CF")
    async def solved(
        self, inter: disnake.ApplicationCommandInteraction,
        handles: str = None, args: str = "", since: str = None,
        min_rating: commands.Range[int, 800, 3500] = 800,
        max_rating: commands.Range[int, 800, 3500] = 3500
    ):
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

        image = plot_solved(all_solved_subs, handles, partyTypes, min_rating, max_rating)

        embed = cf_color_embed(title='Histogram of problems solved on Codeforces')
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description="Plot rating changes by rank")
    async def visualrank(
        self, inter: disnake.ApplicationCommandInteraction,
        contest_id: int, args: str = ""
    ):
        """
        Plot rating changes by rank for a given contest.

        Parameters
        ----------
        contest_id: Plot rating changes by rank for this contest
        args: (+server)
        """
        
        await inter.response.defer()
        args = args.split() if args else []
        
        rating_changes = await cf_api.contest.ratingChanges(contest_id=contest_id, silent=True)
        if '+server' in args:
            handles = [user.handle for user in userdat.fetch_guild_users(guild=inter.guild)]
            RatingChange.filter(rating_changes, handles=handles)

        if not rating_changes:
            raise RatingChangesUnavailable(f'No rating changes for contest `{contest_id}`')

        title = rating_changes[0].contestName
        image = plot_visualrank(title, rating_changes)

        embed = cf_color_embed(title=title)
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=image)

    @plot.sub_command(description='Show histogram of solved problems on CF over time')
    async def hist(self, inter: disnake.ApplicationCommandInteraction, handles: str = None):
        """
        Shows a histogram of solved problems on Codeforces over time for the handle provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        """
        
        await inter.response.defer()
        
        phase_time = dt.timedelta(days=1)

        if handles:
            handles = handles.split()
        else:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handles = [cfuser.handle]

        partyTypes = get_party_types([])
        resp = [await cf_api.user.status(handle=handle, silent=True) for handle in handles]
        for submissions in resp: Submission.filter(submissions, verdict='OK')

        image = plot_hist(handles, resp, partyTypes, phase_time)
        embed = cf_color_embed(title='Histogram of number of solved problems over time')

        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.send(embed=embed, file=image)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Plot(bot))