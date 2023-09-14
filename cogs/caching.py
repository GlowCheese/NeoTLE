import logging
from util import cf_api
from util import cachesys
from util.embeds import *
import util.database as db
from util.cache import userdat
from disnake.ext import commands
from disnake import ApplicationCommandInteraction

logger = logging.getLogger(__name__)

class Caching(commands.Cog, description = 'Caching database'):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description = 'Base for caching commands')
    async def cache(self, inter: ApplicationCommandInteraction):
        pass

    @commands.is_owner()
    @cache.sub_command(description='Caching problemset')
    async def problemset(self, inter: ApplicationCommandInteraction):
        await inter.response.defer()
        await cachesys.cache_problemset()
        await inter.send(embed=embed_success('Problemset cached!'))

    @commands.is_owner()
    @cache.sub_command(description='Caching contests')
    async def contests(self, inter: ApplicationCommandInteraction):
        await inter.response.defer()
        await cachesys.cache_contests()
        await inter.send(embed=embed_success('Contests cached!'))

    @commands.is_owner()
    @cache.sub_command(description='Caching user database')
    async def users(self, inter: ApplicationCommandInteraction):
        await inter.response.defer()

        user_pairs = db.fetchall_pairs()
        userdat.users.clear()

        for userid, handle in user_pairs:
            user, = await cf_api.user.info(handles=[handle])
            db.set_handle(userid, user)

        await inter.send(embed=embed_success('User database cached!'))

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Caching(bot))