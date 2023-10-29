import disnake
import logging
import datetime as dt
import util.cf_common as cf
import util.graph_common as gc

from util import cf_api
from util.embeds import *
from util.cache import userdat 
from disnake.ext import commands
from util.components import User
from matplotlib import pyplot as plt
from util.errors import NoHandleSet, HandleNotFoundError

logger = logging.getLogger(__name__)

def _plot_rating(resp, mark='o'):

    for rating_changes in resp:
        ratings, times = [], []
        for rating_change in rating_changes:
            ratings.append(rating_change.newRating)
            times.append(dt.datetime.fromtimestamp(rating_change.ratingUpdateTimeSeconds))

        plt.plot(times,
                 ratings,
                 linestyle='-',
                 marker=mark,
                 markersize=3,
                 markerfacecolor='white',
                 markeredgewidth=0.5)

    gc.plot_rating_bg(cf.RATED_RANKS)
    plt.gcf().autofmt_xdate()

class Plot(commands.Cog, description = "I plot graphs"):
    def __init__(self, bot: commands.AutoShardedInteractionBot) -> None:
        self.bot = bot

    @commands.slash_command(description="Plot group")
    async def plot(self, inter):
        pass

    @plot.sub_command(description='Plot rating graph')
    async def rating(self, inter: disnake.ApplicationCommandInteraction,
                     handles: str = "", args: str = ""):
        """
        Plots rating graph for the handles provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        args: (+zoom)
        """

        await inter.response.defer()
        
        if handles:
            handles = handles.split(' ')
        else:
            cfuser = userdat.get(user_id=inter.author.id)
            if not cfuser: raise NoHandleSet(inter.author.id)
            handles = [cfuser.handle]

        logger.info(handles)
        args = args.split(' ')
        zoom = '+zoom' in args
        peak = '+peak' in args

        changes: list = []
        for handle in handles:
            change = await cf_api.user.rating(handle=handle)
            if not change:
                await inter.send(embed=embed_alert(f"User {handle} is not rated"))
            changes.append(change)

        def max_prefix(user):
            max_rate = 0
            res = []
            for data in user:
                old_rating = data.oldRating
                if old_rating == 0:
                    old_rating = 1500
                if data.newRating - old_rating >= 0 and data.newRating >= max_rate:
                    max_rate = data.newRating
                    res.append(data)
            return res

        if peak:
            changes = [max_prefix(user) for user in changes]

        plt.clf()
        plt.axes().set_prop_cycle(gc.rating_color_cycler)
        _plot_rating(changes)
        current_ratings = [rating_changes[-1].newRating if rating_changes else 'Unrated' for rating_changes in changes]
        labels = [gc.StrWrap(f'{handle} ({rating})') for handle, rating in zip(handles, current_ratings)]
        plt.legend(labels, bbox_to_anchor=(0, 1, 1, 0), loc='lower left', mode='expand', ncol=2)

        discord_file = gc.get_current_figure_as_file()
        embed = cf_color_embed()
        embed.set_image(url=f'attachment://{discord_file.filename}')
        embed.set_footer(text=f'Requested by {inter.author}', icon_url=inter.author.display_avatar)
        await inter.edit_original_message(embed=embed, file=discord_file)

    
def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Plot(bot))