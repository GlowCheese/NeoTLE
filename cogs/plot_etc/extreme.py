import disnake
import datetime as dt
import matplotlib.pyplot as plt
from matplotlib import lines as mlines

# local imports
from util import cf_api
from util.cf_compos import *
from database.cache import *
import util.graph_common as gc
from util.common_utils import *
from util.error_handler import *

async def fun(
    self, inter: disnake.ApplicationCommandInteraction,
    handle: str = "", since: str = None
):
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
    gc.plot_rating_bg(RATED_RANKS)

    plt.gcf().autofmt_xdate()
    image = gc.get_current_figure_as_file()

    embed = cf_color_embed()
    attach_image(embed, image)
    set_author_footer(embed, inter.author)
    await inter.edit_original_message(embed=embed, file=image)
