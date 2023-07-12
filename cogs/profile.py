import disnake
from db import userdb
from util import cf_api
from util.embeds import *
from disnake.ext import commands
from util.wrapper import user_guard, handle_check
from disnake import ApplicationCommandInteraction as CommandInteraction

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
        userdb.set_handle(member.id, user[0])
        await inter.send(embed = embed_success(
            f'Handle for {invoker} is currently set to `{handle}`.'))

    @handle.sub_command(description = "Remove your handle")
    @handle_check(group = 'handle remove')
    async def remove(self, inter: CommandInteraction):
        invoker = inter.author.mention
        userdb.remove_handle(inter.author.id)
        await inter.send(embed = embed_success(
            f'Handle for {invoker} has been removed.'))
    
    @handle.sub_command(description = "Get your handle")
    @handle_check(group = 'handle get')
    async def get(self, inter: CommandInteraction):
        invoker = inter.author.mention
        handle = userdb.fetch_handle(inter.author.id)
        await inter.send(embed = embed_success(
            f'Handle for {invoker} is currently set to `{handle}`.'))

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Profile(bot))