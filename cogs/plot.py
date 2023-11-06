import io
import disnake
import logging
import datetime as dt

from typing import List
from disnake.ext import commands
from matplotlib import pyplot as plt
from matplotlib import lines as mlines
from PIL import Image, ImageFont, ImageDraw

# local imports
import constants
from util import cf_api
from database.cache import *
from util.embeds_etc import *
from util import common_utils
import util.graph_common as gc
from util.error_handler import *

logger = logging.getLogger(__name__)



def _plot_rating(handles, changes, mark='o') -> disnake.File:
    plt.clf()
    plt.axes().set_prop_cycle(gc.rating_color_cycler)

    for rating_changes in changes:
        ratings, times = [], []
        for rating_change in rating_changes:
            ratings.append(rating_change.newRating)
            times.append(dt.datetime.fromtimestamp(rating_change.ratingUpdateTimeSeconds))

        plt.plot(times, ratings,
                 linestyle='-', marker=mark, markersize=2,
                 markerfacecolor='white', markeredgewidth=0.5)

    gc.plot_rating_bg(common_utils.RATED_RANKS)
    plt.gcf().autofmt_xdate()

    current_ratings = [rating_changes[-1].newRating for rating_changes in changes]
    labels = [gc.StrWrap(f'{handle} ({rating})') for handle, rating in zip(handles, current_ratings)]
    plt.legend(labels, bbox_to_anchor=(0, 1, 1, 0), loc='lower left', mode='expand', ncol=2)

    return gc.get_current_figure_as_file()

def _plot_extreme(
    handle: str, rating: int,
    data: List[tuple[dt.datetime, Optional[int], Optional[int]]]
) -> disnake.File:
    regular, fullsolves, nosolves = [], [], []
    for t, mn, mx in data:
        if mn and mx: regular.append((t, mn, mx))
        elif mx: fullsolves.append((t, mx))
        elif mn: nosolves.append((t, mn))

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
    gc.plot_rating_bg(common_utils.RATED_RANKS)

    plt.gcf().autofmt_xdate()
    return gc.get_current_figure_as_file()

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
        since = dt.datetime.now() - dt.timedelta(days=7)

        CHUNK_SIZE = 100
        result: List[dict] = []
        for cfuser in cfusers:
            count = points = average = 0

            for start in range(1, 9999, CHUNK_SIZE):
                chunk = await cf_api.user.status(handle=cfuser.handle, from_=start, count=CHUNK_SIZE)

                chunk = [
                    sub for sub in chunk
                    if sub.verdict == 'OK' and sub.problem.rating
                    and sub.creationTimeSeconds >= since.timestamp()
                ]
                if not chunk: break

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
                     handles: str = "", args: str = ""):
        """
        Plots rating graph for the handles provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+peak)
        """

        await inter.response.defer()
        
        if handles:
            handles = handles.split(' ')
        else:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handles = [cfuser.handle]

        logger.info(handles)
        args = args.split(' ')
        peak = '+peak' in args

        changes: List[RatingChange] = []
        for handle in handles:
            change = await cf_api.user.rating(handle=handle, silent=True)
            if not change: raise HandleNotRated(handle)
            changes.append(change)

        if '+peak' in args:
            max_rate, res = 0, []
            for change in changes:
                if change.newRating >= max_rate:
                    max_rate = change.newRating
                    res.append(change)
            changes = res

        graph_image = _plot_rating(handles, changes)

        embed = cf_color_embed()
        attach_image(embed, graph_image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=graph_image)

    @plot.sub_command(description='Plot Codeforces extremes graph')
    async def extreme(self, inter: disnake.ApplicationCommandInteraction,
                      handle: str = "", since: str = None):
        """
        Plots pairs of lowest and highest rated solved problem for every participated rated contest.

        Parameters
        ----------
        handles: Codechef handles (separated by spaces)
        since: format: ddmmyyyy | mmyyyy | yyyy
        """
        await inter.response.defer()

        if not handle:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author)
            handle = cfuser.handle

        changes = await cf_api.user.rating(handle=handle, silent=True)
        if not changes: raise HandleNotRated(handle)
        rating = max(changes,
                     key=lambda change: change.ratingUpdateTimeSeconds).newRating

        since = 0 if not since else parse_date(since)

        contest_ids = [change.contestId for change in changes
                       if change.ratingUpdateTimeSeconds >= since]
        
        subs_by_contest_id: dict[int, List[Submission]] = {contest_id: [] for contest_id in contest_ids}
        for sub in await cf_api.user.status(handle=handle, silent=True):
            if sub.problem.rating is not None \
            and sub.contestId in subs_by_contest_id \
            and sub.author.participantType == 'CONTESTANT':
                subs_by_contest_id[sub.contestId].append(sub)

        data: List[tuple[dt.datetime, Optional[int], Optional[int]]] = []
        for change in changes:
            if change.ratingUpdateTimeSeconds < since: continue

            contest_id = change.contestId
            if not subs_by_contest_id[contest_id]: continue

            problemset = problemdat.get(contest_id=contest_id)
            contest_date = dt.datetime.fromtimestamp(contestdat.get(contest_id=contest_id)[0].end_time)
            solved = [sub.problem.index for sub in subs_by_contest_id[contest_id] if sub.verdict == 'OK']
            min_unsolved = min((prob.rating for prob in problemset if prob.index not in solved), default=None)
            max_solved   = max((prob.rating for prob in problemset if prob.index     in solved), default=None)
            data.append((contest_date, min_unsolved, max_solved))
                    
        graph_image = _plot_extreme(handle, rating, data)

        embed = cf_color_embed()
        attach_image(embed, graph_image)
        set_author_footer(embed, inter.author)
        await inter.edit_original_message(embed=embed, file=graph_image)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Plot(bot))