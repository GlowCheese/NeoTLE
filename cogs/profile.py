import asyncio
import random
import time
import disnake
import logging
from db import userdb
from util import cf_api
from util.embeds import *
from util.components import User
from disnake.ext import commands
from util.cachedat import problemdat, userdat
from util.cf_common import pretty_time_format
from util.wrapper import user_guard, handle_check, is_admin
from disnake import ApplicationCommandInteraction as CommandInteraction

logger = logging.getLogger(__name__)

class Profile(commands.Cog, description = "No description"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description='Commands that have to do with handles')
    async def handle(self, inter):
        pass

    @handle.sub_command(description="Set a handle for someone")
    @is_admin()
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

    @handle.sub_command(description="Identify yourself")
    @user_guard(group = 'handle', msg = 'Identification is already running for you')
    async def identify(self, inter: CommandInteraction, handle: str):
        """
        Parameters
        ----------
        handle: Your Codeforces handle
        """

        await inter.response.defer()
        invoker = inter.author.mention

        cfuser, = await cf_api.user.info(handles=[handle])
        problems = [prob for prob in problemdat.problems
                    if prob.rating is not None and prob.rating <= 1200]

        problem = random.choice(problems)
        embed = disnake.Embed(
            color=0xff8c00, title="Handle Identify",
            description=f'{invoker}, submit a compile error '
                        f'within 60 seconds to identify your handle.'
        )
        
        embed.add_field("Handle", handle)
        embed.add_field("Rank", cfuser.rank.title)
        embed.add_field("Status", "Waiting...")
        embed.set_thumbnail(cfuser.titlePhoto)

        view = disnake.ui.View()

        problem_button = disnake.ui.Button(
            url=problem.url,
            label="Open the problem",
        )

        cancel_button = disnake.ui.Button(
            emoji="⛔",
            label="Cancel",
            style=disnake.ButtonStyle.red
        )
        async def cancel_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()

            embed.remove_field(2)
            embed.color = disnake.Color.dark_gray()
            embed.add_field("Status", ":no_entry: Cancelled")
            embed.description = "Identification has been cancelled."

            view.timeout = 1
            problem_button.disabled = True
            view.clear_items().add_item(problem_button)

            await inter.edit_original_message(embed=embed, view=view)

        cancel_button.callback = cancel_callback
        view.add_item(problem_button).add_item(cancel_button)
        await inter.edit_original_message(embed=embed, view=view)

        for _ in range(3):
            timer_task = asyncio.create_task(asyncio.sleep(20))
            view_wait = asyncio.create_task(view.wait())

            done, _ = await asyncio.wait([view_wait, timer_task], return_when=asyncio.FIRST_COMPLETED)
            if view_wait in done: return

            subs = await cf_api.user.status(handle=handle, count=5)
            if any(sub.problem.name == problem.name and sub.verdict == 'COMPILATION_ERROR'
                and time.time() - sub.creationTimeSeconds < 60 for sub in subs):
                userdat.set_handle(inter.author.id, cfuser)

                embed.remove_field(2)
                embed.color = disnake.Color.green()
                embed.add_field("Status", ":white_check_mark: Success")
                embed.description = f"Handle for {invoker} has been set to `{handle}`!"

                problem_button.disabled = True
                view.clear_items().add_item(problem_button)

                await inter.edit_original_message(embed=embed, view=view)
                return

        embed.remove_field(2)
        embed.color = disnake.Color.dark_gray()
        embed.add_field("Status", ":x: Failed")
        embed.description = f"Sorry {invoker}, can you try again?"
        await inter.edit_original_message(embed=embed, view=None)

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