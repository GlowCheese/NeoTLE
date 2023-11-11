import disnake
import logging
import datetime as dt
from typing import List
import matplotlib.pyplot as plt

# local imports
from util.cf_compos import *
from database.cache import *
import util.graph_common as gc
from util.common_utils import *
from util.error_handler import *

logger = logging.getLogger(__name__)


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


async def fun(
    self, inter: disnake.ApplicationCommandInteraction,
    handles: str = None, args: str = "", since: str = None
):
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
    for changes in resp:
        RatingChange.filter(changes, since=since)
        if not changes: raise HandleNotRated(handle)

    # plot
    plt.clf()
    plt.axes().set_prop_cycle(gc.rating_color_cycler)
    for rating_changes in resp:
        ratings, times = [], []
        for rating_change in rating_changes:
            ratings.append(rating_change.oldRating)
            times.append(dt.datetime.fromtimestamp(rating_change.ratingUpdateTimeSeconds))

        gc.draw_line_graph(horz=times, vert=ratings, mark='o')
        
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
