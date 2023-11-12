import disnake
import datetime as dt
from typing import List
import matplotlib.pyplot as plt

# local imports
from util import cf_api
from util.cf_compos import *
import util.graph_common as gc
from util.common_utils import *
from util.error_handler import *
from database.cache import userdat

def plot(changes: List[List[RatingChange]], handles: List[str], zoom):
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

async def fun(
    self, inter: disnake.ApplicationCommandInteraction,
    handles: str, args: str, since: str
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

    image = plot(changes, handles, 'zoom' in args)

    embed = cf_color_embed()
    attach_image(embed, image)
    set_author_footer(embed, inter.author)
    await inter.edit_original_message(embed=embed, file=image)