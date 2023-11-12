import disnake
import matplotlib.pyplot as plt

# local imports
from util import cf_api
from util.cf_compos import *
import util.graph_common as gc
from util.error_handler import *
from database.cache import userdat

async def fun(self, inter: disnake.ApplicationCommandInteraction, contest_id: int, args: str):
    await inter.response.defer()
    args = args.split() if args else []
    
    rating_changes = await cf_api.contest.ratingChanges(contest_id=contest_id, silent=True)
    if '+server' in args:
        handles = [user.handle for user in userdat.fetch_guild_users(guild=inter.guild)]
        RatingChange.filter(rating_changes, handles=handles)

    if not rating_changes:
        raise RatingChangesUnavailable(f'No rating changes for contest `{contest_id}`')

    for rating_change in rating_changes:
        user_delta = rating_change.newRating - rating_change.oldRating

    ymargin = 50
    xmargin = 50

    ylim = 200
    xmin, xmax = 0, max(rating_change.rank for rating_change in rating_changes)
    ymin, ymax = -ylim, ylim

    ranks = []
    delta = []
    color = []
    for rating_change in rating_changes:
        user_delta = rating_change.newRating - rating_change.oldRating

        if (xmin - xmargin <= rating_change.rank <= xmax + xmargin
                and ymin - ymargin <= user_delta <= ymax + ymargin):
            ranks.append(rating_change.rank)
            delta.append(user_delta)
            color.append(rating2rank(rating_change.oldRating).color_graph)

    title = rating_changes[0].contestName

    plt.clf()
    fig = plt.figure(figsize=(12, 8))
    plt.title(title)
    plt.xlabel('Rank')
    plt.ylabel('Rating Changes')

    mark_size = min(200.0, 2e4 / len(ranks))
    plt.xlim(xmin - xmargin, xmax + xmargin)
    plt.ylim(ymin - ymargin, ymax + ymargin)
    plt.scatter(ranks, delta, s=mark_size, c=color)

    discord_file = gc.get_current_figure_as_file()
    plt.close(fig)

    embed = cf_color_embed(title=title)
    attach_image(embed, discord_file)
    set_author_footer(embed, inter.author)
    await inter.edit_original_message(embed=embed, file=discord_file)