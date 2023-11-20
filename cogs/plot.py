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
import core.constants as constants
from util import cf_api
from database.cache import *
from util.embeds_etc import *
from util import common_utils
import util.graph_common as gc
from util.error_handler import *

# child imports
from cogs.plot_etc import leaderboard
from cogs.plot_etc import performance
from cogs.plot_etc import rating
from cogs.plot_etc import extreme
from cogs.plot_etc import speed
from cogs.plot_etc import solved
from cogs.plot_etc import visualrank
from cogs.plot_etc import hist

logger = logging.getLogger(__name__)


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
        await leaderboard.fun(self, inter)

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

        await rating.fun(self, inter, handles, args, since)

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

        await extreme.fun(self, inter, handle, since)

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

        await speed.fun(self, inter, handles, args, since)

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

        await performance.fun(self, inter, handles, args, since)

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

        await solved.fun(self, inter, handles, args, since, min_rating, max_rating)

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
        await visualrank.fun(self, inter, contest_id, args)

    @plot.sub_command(description='Show histogram of solved problems on CF over time')
    async def hist(self, inter: disnake.ApplicationCommandInteraction, handles: str = None):
        """
        Shows a histogram of solved problems on Codeforces over time for the handle provided.

        Parameters
        ----------
        handles: List of handles separated by spaces
        """
        await hist.fun(self, inter, handles)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Plot(bot))