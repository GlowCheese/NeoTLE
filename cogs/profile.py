import time
import disnake
import logging
from db import userdb
from util import cf_api
from util.embeds import *
from util.components import User
from disnake.ext import commands
from util.cachedat import userdat
from util.cf_common import pretty_time_format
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

        # fetch user info
        if not member: member = inter.author

        cfuser = (await cf_api.user.info(handles=[handle]))[0]
        userdat.set_handle(member.id, cfuser)

        await inter.send(embed = self.profile_embed(member, cfuser))

    @handle.sub_command(description = "Remove your handle")
    @handle_check()
    async def remove(self, inter: CommandInteraction):
        invoker = inter.author.mention
        userdat.remove_handle(user_id=inter.author.id)
        await inter.send(embed = embed_success(
            f'Handle for {invoker} has been removed.'))
        logger.info(userdat.users)
    
    @handle.sub_command(description = "Get your handle")
    async def get(self, inter: CommandInteraction, member: disnake.Member = None):
        """
        Show your Codeforces profile

        Parameters
        ----------
        member: Whose profile do you want to show?
        """
        
        await inter.response.defer()
        
        # fetch user info
        if not member: member = inter.author

        cfuser = userdat.get(user_id=member.id)
        if not cfuser:
            await inter.send(embed = embed_neutral(
                f'No handle has been set for {member.mention}.'))
            return
        else:
            cfuser = cfuser[0]
        
        cfuser = (await cf_api.user.info(handles=[cfuser.handle]))[0]
        
        # user info fetched into cfuser
        await inter.send(embed = self.profile_embed(member, cfuser))

    def profile_embed(self, member: disnake.Member, cfuser: User) -> disnake.Embed:
        invoker = member.mention
        description = f"Handle for {invoker} is currently set to [{cfuser.handle}]({cfuser.url})"

        embed = disnake.Embed(description=description, color=cfuser.color)
        embed.add_field(name="Rating", value=str(cfuser.rating))
        embed.add_field(name="Rank", value=cfuser.rank.title)
        embed.add_field(name="Contribution", value=cfuser.contribution)

        embed.set_thumbnail(url=cfuser.titlePhoto)

        last_active = time.time() - cfuser.lastOnlineTimeSeconds
        if last_active < 3600: last_active = "Online now"
        else: last_active = pretty_time_format(last_active, only_most_significant=True)

        embed.set_footer(text=f"Last active: {last_active}", icon_url=member.display_avatar)

        return embed

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Profile(bot))