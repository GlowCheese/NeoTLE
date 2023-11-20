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


def plot(regular: list, fullsolves: list, nosolves: list, handle: str, rating: int):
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


async def fun(
    self, inter: disnake.ApplicationCommandInteraction,
    handle: str, since: str
):
    await inter.response.defer()

    if not handle:
        cfuser = userdat.get(user_id=inter.author.id)
        handle = cfuser.handle
    else:
        cfuser = userdat.get(handle=handle)

    if not cfuser: raise NoHandleSet(inter.author)
    
    since = 0 if not since else parse_date(since)

    submissions = await cf_api.user.status(handle=handle, silent=True)
    Submission.filter(submissions, rated=True, partyType='CONTESTANT', since=since)

    subs_by_contest = Submission.classify_by_contest(submissions)

    regular, fullsolves, nosolves = [], [], []
    for contest_id, subs in subs_by_contest.items():
        problemset = problemdat.get(contest_id=contest_id)
        contest_date = dt.datetime.fromtimestamp(contestdat.get(contest_id=contest_id)[0].end_time)

        solved = [sub.problem.index for sub in subs if sub.verdict == 'OK']
        mx = max((prob.rating for prob in problemset if prob.index     in solved), default=None)
        mn = min((prob.rating for prob in problemset if prob.index not in solved), default=None)

        if mn and mx: regular.append((contest_date, mn, mx))
        elif mx: fullsolves.append((contest_date, mx))
        elif mn: nosolves.append((contest_date, mn))

    image = plot(regular, fullsolves, nosolves, handle, cfuser.rating)

    embed = cf_color_embed()
    attach_image(embed, image)
    set_author_footer(embed, inter.author)
    await inter.edit_original_message(embed=embed, file=image)
