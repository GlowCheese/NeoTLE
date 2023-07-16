import logging
from util import embeds
from util import cachesys
from disnake.ext import commands
from util.cachedat import userdat
from disnake import ApplicationCommandInteraction as CommandInteraction

logger = logging.getLogger(__name__)

class Caching(commands.Cog, description = 'Caching database'):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description = 'Base for caching commands')
    async def cache(self, inter: CommandInteraction):
        pass


    @cache.sub_command(description='Caching problemset')
    async def problemset(self, inter: CommandInteraction):
        await inter.response.defer()
        await cachesys.cache_problemset()
        await inter.send(embed=embeds.embed_success('Problemset cached!'))

    @cache.sub_command(description='Caching contests')
    async def contests(self, inter: CommandInteraction):
        await inter.response.defer()
        await cachesys.cache_contests()
        await inter.send(embed=embeds.embed_success('Contests cached!'))

    @cache.sub_command(description='Caching user database')
    async def users(self, inter: CommandInteraction):
        await inter.response.defer()
        
        logger.info(userdat.users)
        userdat.refresh()
        logger.info(userdat.users)

        await inter.send(embed=embeds.embed_success('User database cached!'))

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Caching(bot))