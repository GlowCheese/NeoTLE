import math
import logging
import itertools
import collections

from disnake.ext import commands
import matplotlib.dates as mdates
from matplotlib import pyplot as plt
from matplotlib import lines as mlines
from PIL import Image, ImageDraw, ImageFont
from datetime import timedelta, datetime, UTC
from matplotlib.ticker import MultipleLocator

import constants
from api import cf_api, cf_dat, dc_api
from cfobjs import Rank, RANKS, rating2color
from cfobjs import Party, RatingChange, Submission

from lv0.common import SlashInteraction
from lv0.embeds_etc import embed_random
from lv0.graphs_utils import rating_color_cycler
from lv0.graphs_utils import StrWrap, draw_line_graph
from lv0.graphs_utils import get_current_figure_as_file
from lv0.embeds_etc import attach_image, set_author_footer
from lv0.graphs_utils import plot_rating_bg, image_to_file
from lv0.error_handler import HandleNotRated, OrdinaryWarning

from lv1.subfilter import SubFilter
from lv1.wrapper import no_dm_channel

logger = logging.getLogger(__name__)


# ----------------------#
#    Plotting utils    #
# ----------------------#

def _nice_sub_type(types):
    t = Party.Type
    nice_map = {
        t.CONTESTANT: "Contest: {}",
        t.OUT_OF_COMPETITION: "Unofficial: {}",
        t.VIRTUAL: "Virtual: {}",
        t.PRACTICE: "Practice: {}"
    }
    return [nice_map[t] for t in types]


def _correct_rating_changes(resp: list[list[RatingChange]]):
    adaptO = [1400, 900, 550, 300, 150, 100, 50]
    adaptN = [900, 550, 300, 150, 100, 50, 0]
    for r in resp:
        if (r[0].newRating < 1000):
            for ind in range(0, (min(7, len(r)))):
                r[ind].oldRating += adaptO[ind]
                r[ind].newRating += adaptN[ind]
        else:
            r[0].oldRating += 1500
    for r in resp:
        for ind in range(0, len(r)):
            r[ind].oldRating += 4 * (r[ind].newRating - r[ind].oldRating)


# --------------------------#
#    Plotting functions    #
# --------------------------#

def _get_leaderboard_image(
        rows: list[tuple], font: ImageFont.FreeTypeFont) -> Image.Image:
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
        color = rating2color(average).to_rgb()
        count = f"{count} ({average})"

        draw_row(str(i + 1), handle, count, str(points), color, y)
        if average and average >= 3000:  # nutella
            nutella_x = START_X + WIDTH_RANK
            draw.text((nutella_x, y), handle[0], fill=BLACK, font=font)

        y += Y_INC

    return image


def _plot_extreme(regular: list, fullsolves: list,
                  nosolves: list, handle: str, rating: int):
    solvedcolor = 'tab:orange'
    unsolvedcolor = 'tab:blue'
    linecolor = '#00000022'
    outlinecolor = '#00000022'

    def scatter_outline(*args, **kwargs):
        plt.scatter(*args, **kwargs)
        kwargs['zorder'] -= 1
        kwargs['color'] = outlinecolor
        if kwargs['marker'] == '*':
            kwargs['s'] *= 3
        elif kwargs['marker'] == 's':
            kwargs['s'] *= 1.5
        else:
            kwargs['s'] *= 2
        if 'alpha' in kwargs:
            del kwargs['alpha']
        if 'label' in kwargs:
            del kwargs['label']
        plt.scatter(*args, **kwargs)

    plt.clf()
    if regular:
        time_scatter, plot_min, plot_max = zip(*regular)
        scatter_outline(
            time_scatter,
            plot_min,
            zorder=10,
            s=14,
            marker='o',
            color=unsolvedcolor,
            label='Easiest unsolved')
        scatter_outline(
            time_scatter,
            plot_max,
            zorder=10,
            s=14,
            marker='o',
            color=solvedcolor,
            label='Hardest solved')

    ax = plt.gca()
    for t, mn, mx in regular:
        ax.add_line(mlines.Line2D((t, t), (mn, mx), color=linecolor))
    if fullsolves:
        scatter_outline(*zip(*fullsolves), zorder=15, s=42,
                        marker='*', color=solvedcolor)
    if nosolves:
        scatter_outline(*zip(*nosolves), zorder=15, s=32,
                        marker='X', color=unsolvedcolor)

    plt.legend(
        title=f'{handle}: {rating}',
        title_fontsize=plt.rcParams['legend.fontsize'],
        loc='upper left').set_zorder(20)
    plot_rating_bg(RANKS)

    plt.gcf().autofmt_xdate()
    return get_current_figure_as_file()


def _plot_hist(handles: list[str], resp: list[list[Submission]],
               partyTypes: list[Party.Type], phase_time: timedelta):
    plt.clf()
    plt.xlabel('Time')
    plt.ylabel('Number solved')
    if len(handles) == 1:
        handle, submissions = handles[0], resp[0]
        solved_by_type = Submission.classify_by_type(submissions)

        all_times = [
            [
                datetime.fromtimestamp(sub.creationTime)
                for sub in solved_by_type[sub_type]
            ]
            for sub_type in partyTypes
        ]

        nice_names = _nice_sub_type(partyTypes)
        labels = [
            name.format(
                len(times)) for name, times in zip(
                nice_names, all_times)]

        dlo = min(itertools.chain.from_iterable(all_times)).date()
        dhi = (datetime.today() + timedelta(days=1)).date()
        phase_cnt = math.ceil((dhi - dlo) / phase_time)
        plt.hist(
            all_times,
            stacked=True,
            label=labels,
            range=(dhi - phase_cnt * phase_time, dhi),
            bins=min(40, phase_cnt))

        total = sum(map(len, all_times))
        plt.legend(title=f'{handle}: {total}',
                   title_fontsize=plt.rcParams['legend.fontsize'])
    else:
        all_times = [[datetime.fromtimestamp(sub.creationTime) for sub in solved_subs]
                     for solved_subs in resp]

        labels = [StrWrap(f'{handle}: {len(times)}')
                  for handle, times in zip(handles, all_times)]

        dlo = min(itertools.chain.from_iterable(all_times)).date()
        dhi = (datetime.today() + timedelta(days=1)).date()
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
    return get_current_figure_as_file()


def _plot_performance(resp: list[list[RatingChange]],
                      handles: list[str], current_ratings: list[int], norm, zoom):
    plt.clf()
    plt.axes().set_prop_cycle(rating_color_cycler)
    for rating_changes in resp:
        ratings, times = [], []
        for i, rating_change in enumerate(rating_changes, 1):
            ratings.append(rating_change.oldRating)
            if norm:
                times.append(i)
            else:
                times.append(datetime.fromtimestamp(rating_change.updateTime))

        draw_line_graph(horz=times, vert=ratings, mark='o')

    if not zoom:
        min_rating = 9999
        max_rating = 0
        for rating_changes in resp:
            for rating in rating_changes:
                min_rating = min(min_rating, rating.oldRating)
                max_rating = max(max_rating, rating.oldRating)
        plt.ylim(min_rating - 100, max_rating + 200)

    plot_rating_bg(RANKS)
    if not norm: plt.gcf().autofmt_xdate()
    labels = [StrWrap(f'{handle} ({rating})')
              for handle, rating in zip(handles, current_ratings)]
    plt.legend(
        labels,
        bbox_to_anchor=(
            0,
            1,
            1,
            0),
        loc='lower left',
        mode='expand',
        ncol=2)

    return get_current_figure_as_file()


def _plot_rating(changes: list[list[RatingChange]], handles: list[str], norm: bool, zoom: bool):
    plt.clf()
    plt.axes().set_prop_cycle(rating_color_cycler)

    min_rating = 9999
    max_rating = 0
    for rating_changes in changes:
        ratings, times = [], []
        for contest_th, rating_change in enumerate(rating_changes, 1):
            ratings.append(rating_change.newRating)
            min_rating = min(min_rating, rating_change.newRating)
            max_rating = max(max_rating, rating_change.newRating)
            if norm:
                times.append(contest_th)
            else:
                times.append(datetime.fromtimestamp(rating_change.updateTime))

        draw_line_graph(horz=times, vert=ratings, mark='o')

    plot_rating_bg(RANKS)
    if not norm: plt.gcf().autofmt_xdate()
    if zoom:
        plt.ylim(min_rating - 100, max_rating + 100)
        plt.xlim(-2, max(len(x) for x in changes) + 3)

    current_ratings = [
        rating_changes[-1].newRating for rating_changes in changes]
    labels = [StrWrap(f'{handle} ({rating})')
              for handle, rating in zip(handles, current_ratings)]
    plt.legend(
        labels,
        bbox_to_anchor=(
            0,
            1,
            1,
            0),
        loc='lower left',
        mode='expand',
        ncol=2)

    return get_current_figure_as_file()


def _plot_solved(all_solved_subs: list[list[Submission]], handles: list[str],
                 partyTypes: list[Party.Type], min_rating: int, max_rating: int):
    plt.clf()
    plt.xlabel('Problem rating')
    plt.ylabel('Number solved')
    if len(handles) == 1:
        # Display solved problem separately by type for a single user.
        handle, solved_by_type = handles[0], Submission.classify_by_type(
            all_solved_subs[0])
        all_ratings = [
            [
                sub.problem.rating
                for sub in solved_by_type[sub_type]
            ]
            for sub_type in partyTypes
        ]

        nice_names = _nice_sub_type(partyTypes)
        labels = [
            name.format(
                len(ratings)) for name, ratings in zip(
                nice_names, all_ratings)]

        step = 100
        # shift the range to center the text
        hist_bins = list(
            range(
                min_rating -
                step //
                2,
                max_rating +
                step //
                2 +
                1,
                step))
        plt.hist(all_ratings, stacked=True, bins=hist_bins, label=labels)
        total = sum(map(len, all_ratings))
        plt.legend(title=f'{handle}: {total}', title_fontsize=plt.rcParams['legend.fontsize'],
                   loc='upper right')

    else:
        all_ratings = [[sub.problem.rating for sub in solved_subs]
                       for solved_subs in all_solved_subs]
        labels = [StrWrap(f'{handle}: {len(ratings)}')
                  for handle, ratings in zip(handles, all_ratings)]

        step = 200 if max_rating - min_rating > 3000 // len(handles) else 100
        hist_bins = list(
            range(
                min_rating -
                step //
                2,
                max_rating +
                step //
                2 +
                1,
                step))
        plt.hist(all_ratings, bins=hist_bins)
        plt.legend(labels, loc='upper right')

    return get_current_figure_as_file()


def _plot_speed(resp: list[list[Submission]], handles: list[str]):
    plt.clf()
    plt.xlabel('Rating')
    plt.ylabel('Minutes spent')

    max_time = 0  # for ylim

    for submissions in resp:
        solved_by_contest = collections.defaultdict(lambda: [])
        for submission in submissions:
            # [solve_time, problem rating, problem index] for each solved problem
            solved_by_contest[submission.contestId].append([
                submission.solveTime,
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

                # if there are subproblems, add total time for previous
                # subproblems to current one
                if len(problem_index) == 2 and problem_index[1].isdigit():
                    time_to_solve += solved_subproblems.get(
                        problem_index[0], 0)
                    solved_subproblems[problem_index[0]] = time_to_solve

                time_by_rating[rating].append(time_to_solve / 60)  # in minutes

        for rating in time_by_rating.keys():
            times = time_by_rating[rating]
            time_by_rating[rating] = sum(times) / len(times)

        xs = sorted(time_by_rating.keys())
        ys = [time_by_rating[rating] for rating in xs]

        max_time = max(max_time, max(ys, default=0))
        plt.plot(xs, ys)

    labels = [StrWrap(handle) for handle in handles]
    plt.legend(labels)
    plt.ylim(0, max_time + 5)

    # make xticks divisible by 100
    ticks = plt.gca().get_xticks()
    base = ticks[1] - ticks[0]
    plt.gca().get_xaxis().set_major_locator(
        MultipleLocator(base=max(base // 100 * 100, 100)))

    return get_current_figure_as_file()


def _plot_visualrank(title: str, rating_changes: list[RatingChange]):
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
            color.append(Rank.from_rating(rating_change.oldRating).color_graph)

    plt.clf()
    plt.figure(figsize=(12, 8))
    plt.title(title)
    plt.xlabel('Rank')
    plt.ylabel('Rating Changes')

    mark_size = min(200.0, 2e4 / len(ranks))
    plt.xlim(xmin - xmargin, xmax + xmargin)
    plt.ylim(ymin - ymargin, ymax + ymargin)
    plt.scatter(ranks, delta, s=mark_size, c=color)

    return get_current_figure_as_file()


# ------------------#
#    Main class    $
# ------------------#

class Plot(commands.Cog, description="Graph plotting and leaderboard"):
    def __init__(self):
        self.font = ImageFont.truetype(constants.CJK_BOLD, size=26)


    @commands.slash_command(description="Plot group")
    async def plot(self, inter: SlashInteraction):
        pass


    @commands.slash_command(description='Show weekly leaderboard')
    @no_dm_channel
    @commands.cooldown(1, 60, commands.BucketType.guild)
    async def leaderboard(self, inter: SlashInteraction):
        await inter.response.defer()

        cfusers = [
            cfuser for _, cfuser
            in await dc_api.from_guild(inter.guild)
        ]
        since = (datetime.now(UTC) - timedelta(days=7)).timestamp()

        result: list[dict] = []
        args = f"+ac +unique +rated df>={since}"
        for cfuser in cfusers:
            if subs := await cf_api.user.status(cfuser.handle, count=200, args=args):
                average = sum(sub.problem.rating for sub in subs)
                average = average // len(subs) // 100 * 100
                points = sum(sub.problem.rating // 100 - 7 for sub in subs)
                result.append((cfuser.handle, len(subs), average, points))

        result.sort(key=lambda row: row[3], reverse=True)
        result = result[: min(10, len(result))]

        image = _get_leaderboard_image(result, self.font)
        image = image_to_file(image)
        embed = embed_random()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)

        msg = "Weekly Leaderboard"
        await inter.edit_original_response(msg, embed=embed, file=image)


    @plot.sub_command(description='Plot rating graph')
    async def rating(
        self, inter: SlashInteraction,
        handles: str = "", args: str = "",
        period: str = "d>=2009 d<=3000"
    ):
        """
        Plots rating graph for the handles provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+norm) (+peak) (+zoom)
        period: (d>=[[dd]mm]yyyy) (d<=[[[dd]mm]yyyy)
        """

        await inter.response.defer()

        if handles:
            handles = handles.split()
        else:
            handles = [await dc_api.handle(inter.author.id)]

        args = args.split() if args else []

        changes: list[list[RatingChange]] = []
        for handle in handles:
            rating_changes = await cf_api.user.rating(handle, args=period)
            if not rating_changes:
                raise HandleNotRated(handle)

            if '+peak' in args:
                max_rate, res = 0, []
                for change in rating_changes:
                    if change.newRating >= max_rate:
                        max_rate = change.newRating
                        res.append(change)
                rating_changes = res

            changes.append(rating_changes)

        image = _plot_rating(changes, handles, '+norm' in args, '+zoom' in args)

        embed = embed_random()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_response(embed=embed, file=image)


    @plot.sub_command(description='Plot Codeforces extremes graph')
    async def extreme(
        self, inter: SlashInteraction,
        handle: str = "", period: str = "d>=2009 d<=3000"
    ):
        """
        Lowest and highest solved rated problem for every participated contest.

        Parameters
        ----------
        handle: Codeforces handle
        period: (d>=[[dd]mm]yyyy) (d<=[[[dd]mm]yyyy)
        """

        await inter.response.defer()

        if not handle:
            cfuser = await dc_api.info(inter.author.id)
            handle = cfuser.handle
        else:
            cfuser, = await cf_dat.user.info([handle])

        submissions = await cf_api.user.status(handle, f"+rated +contest {period}")

        regular, fullsolves, nosolves = [], [], []
        subs_by_contest = Submission.classify_by_contest(submissions)

        for contest_id, subs in subs_by_contest.items():
            problemset = await cf_dat.problem.info(contest_id)
            try:
                contest, = await cf_dat.contest.info([contest_id])
            except ValueError:
                continue
            contest_date = datetime.fromtimestamp(contest.endTime)

            solved = [
                sub.problem.index
                for sub in subs if sub.verdict == Submission.Verdict.OK
            ]
            mx = max(
                (prob.rating for prob in problemset if prob.index in solved),
                default=None)
            mn = min(
                (prob.rating for prob in problemset if prob.index not in solved),
                default=None)

            if mn and mx:
                regular.append((contest_date, mn, mx))
            elif mx:
                fullsolves.append((contest_date, mx))
            elif mn:
                nosolves.append((contest_date, mn))

        image = _plot_extreme(
            regular,
            fullsolves,
            nosolves,
            handle,
            cfuser.rating)

        embed = embed_random()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_response(embed=embed, file=image)


    @plot.sub_command(description='Show speed of solving problems by rating')
    async def speed(
        self, inter: SlashInteraction,
        handles: str = None, args: str = "",
        period: str = "d>=2009 d<=3000"
    ):
        """
        Plot average time spent on problems of particular rating during contest.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+contest) (+virtual)
        period: (d>=[[dd]mm]yyyy) (d<=[[[dd]mm]yyyy)
        """

        await inter.response.defer()

        if handles:
            handles = handles.split()
        else:
            handles = [await dc_api.handle(inter.author.id)]

        args += f" {period} +rated +ac +unique"
        if '+contest' not in args and '+virtual' not in args:
            args += ' +contest +virtual'
        resp = [await cf_api.user.status(handle, args) for handle in handles]

        image = _plot_speed(resp, handles)

        embed = embed_random(title='Plot of average time spent on a problem')
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_response(embed=embed, file=image)


    @plot.sub_command(description='Show performance graph')
    async def performance(
        self, inter: SlashInteraction,
        handles: str = None, args: str = "",
        period: str = "d>=2009 d<=3000"
    ):
        """
        Plots performance graph for the handles provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+norm) (+zoom)
        period: (d>=[[dd]mm]yyyy) (d<=[[[dd]mm]yyyy)
        """

        await inter.response.defer()

        if handles:
            handles = handles.split()
        else:
            handles = [await dc_api.handle(inter.author.id)]

        args = args.split() if args else []

        resp: list[list[RatingChange]] = []
        for handle in handles:
            changes = await cf_api.user.rating(handle)
            if not changes:
                raise HandleNotRated(handle)
            resp.append(changes)

        # extract last rating before corrections
        current_ratings = [
            rating_changes[-1].newRating for rating_changes in resp]
        _correct_rating_changes(resp)
        for i, changes in enumerate(resp):
            SubFilter(period).parse(changes)
            if not changes:
                raise HandleNotRated(handles[i])

        image = _plot_performance(
            resp, handles, current_ratings, '+norm' in args, '+zoom' in args)

        embed = embed_random()
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_response(embed=embed, file=image)


    @plot.sub_command(description="Show histogram of solved problems' rating on CF")
    async def solved(
        self, inter: SlashInteraction,
        handles: str = None, args: str = "",
        period: str = "d>=2009 d<=3000"
    ):
        """
        Shows a histogram of solved problems' rating on Codeforces for the handles provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+practice) (+contest) (+virtual) (+tags) (r>=rating) (r<=rating)
        period: (d>=[[dd]mm]yyyy) (d<=[[[dd]mm]yyyy)
        """

        await inter.response.defer()

        if handles:
            handles = handles.split()
        else:
            handles = [await dc_api.handle(inter.author.id)]

        filt = SubFilter(f"{args} {period} +ac +rated +unique")
        filt.types = filt.types or list(Party.Type)
        if Party.Type.MANAGER in filt.types:
            filt.types.remove(Party.Type.MANAGER)

        all_solved_subs: list[list[Submission]] = []
        for handle in handles:
            submissions = await cf_api.user.status(handle)
            filt.parse(submissions)
            if submissions:
                all_solved_subs.append(submissions)
            else:
                raise OrdinaryWarning(f'No problems solved by `{handle}`')

        image = _plot_solved(
            all_solved_subs,
            handles,
            filt.types,
            filt.rlo,
            filt.rhi)

        embed = embed_random(
            title='Histogram of problems solved on Codeforces')
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_response(embed=embed, file=image)


    @plot.sub_command(description="Plot rating changes by rank")
    @no_dm_channel
    async def visualrank(
        self, inter: SlashInteraction,
        contest_id: int, server: bool = False
    ):
        """
        Plot rating changes by rank for a given contest.

        Parameters
        ----------
        contest_id: Plot rating changes by rank for this contest
        server: Show plot for server members only
        """

        await inter.response.defer()

        rating_changes = await cf_api.contest.ratingChanges(contest_id)
        if server and inter.guild:
            handles = [f"!{cf.handle}" for _, cf in await dc_api.from_guild(inter.guild)]
            SubFilter(" ".join(handles)).parse(rating_changes)

        if not rating_changes:
            raise cf_api.RatingChangesUnavailable(contest_id)

        title = rating_changes[0].contestName
        image = _plot_visualrank(title, rating_changes)

        embed = embed_random(title=title)
        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_response(embed=embed, file=image)


    @plot.sub_command(description='Show histogram of solved problems on CF over time')
    async def hist(self, inter: SlashInteraction,
                   handles: str = None, period: str = "d>=2009 d<=3000"):
        """
        Shows a histogram of solved problems on Codeforces over time for the handle provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        period: (d>=[[dd]mm]yyyy) (d<=[[[dd]mm]yyyy)
        """

        await inter.response.defer()
        phase_time = timedelta(days=1)

        if handles:
            handles = handles.split()
        else:
            handles = [await dc_api.handle(inter.author.id)]

        filt = SubFilter(f"{period} +ac +unique")
        filt.types = list(Party.Type)
        filt.types.remove(Party.Type.MANAGER)

        resp = [await cf_api.user.status(handle) for handle in handles]
        for i, submissions in enumerate(resp):
            filt.parse(submissions)
            if not submissions:
                raise OrdinaryWarning(f'No problems solved by `{handles[i]}`')

        image = _plot_hist(handles, resp, filt.types, phase_time)
        embed = embed_random(
            title='Histogram of number of solved problems over time')

        attach_image(embed, image)
        set_author_footer(embed, inter.author)
        await inter.send(embed=embed, file=image)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Plot())
