import disnake
import logging
from db import userdb
from util import cf_api
from util.embeds import *
from disnake.ext import commands
from util.cachedat import userdat
from util.wrapper import user_guard, handle_check
from disnake import ApplicationCommandInteraction as CommandInteraction

logger = logging.getLogger(__name__)

class Profile(commands.Cog, description = "No description"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description='Commands that have to do with handles')
    async def handle(self, inter):
        pass

    @handle.sub_command(description = "Identify yourself")
    @user_guard(group = 'handle', msg = 'Identification is already running for you')
    async def set(self, inter: CommandInteraction, handle: str, member: disnake.Member = None):
        """
        Link a codeforces account to discord account.

        Parameters
        ----------
        handle: Your Codeforces handle
        """

        await inter.response.defer()

        if not member:
            member = inter.author
        invoker = member.mention

        user = await cf_api.user.info(handles=[handle])
        userdat.set_handle(member.id, user[0])
        await inter.send(embed = embed_success(
            f'Handle for {invoker} is currently set to `{handle}`.'))
        logger.info(userdat.users)

    @handle.sub_command(description = "Remove your handle")
    @handle_check()
    async def remove(self, inter: CommandInteraction):
        invoker = inter.author.mention
        userdat.remove_handle(user_id=inter.author.id)
        await inter.send(embed = embed_success(
            f'Handle for {invoker} has been removed.'))
        logger.info(userdat.users)
    
    @handle.sub_command(description = "Get your handle")
    @handle_check()
    async def get(self, inter: CommandInteraction):
        invoker = inter.author.mention
        handle = userdat.get(user_id=inter.author.id)[0].handle
        await inter.send(embed = embed_success(
            f'Handle for {invoker} is currently set to `{handle}`.'))
        logger.info(userdat.users)

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Profile(bot))