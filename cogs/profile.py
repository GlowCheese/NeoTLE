import time
import asyncio
import disnake
import logging
import datetime as dt
from disnake.ext import commands

# local imports
from typing import List
from util import cf_api
from util.wrapper import *
from database.cache import *
from util.paginator import *
from util.embeds_etc import *
from util.cf_compos import User
from util.common_utils import *
from util.error_handler import *
from database.firebase import users
from cogs.playground import find_problem

logger = logging.getLogger(__name__)


class Profile(commands.Cog, description = "Handle manage utilities"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    def check_handle_availability(self, author_id: int, handle: str):
        user_id = users.retrieve_userid(handle=handle)
        if user_id and user_id != author_id:
            username = self.bot.get_user(user_id).name
            raise HandleAlreadyTaken(username)

    def profile_embed(self, member: disnake.Member, cfuser: User) -> disnake.Embed:
        invoker = member.mention
        description = f"Handle for {invoker} is currently set to [{cfuser.handle}]({cfuser.url})"

        embed = disnake.Embed(description=description, color=cfuser.color)
        embed.add_field("Rating", str(cfuser.rating))
        embed.add_field("Rank", cfuser.rank.title)
        embed.add_field("Contribution", cfuser.contribution)

        embed.set_thumbnail(url=cfuser.titlePhoto)

        last_active = time.time() - cfuser.lastOnlineTimeSeconds
        if last_active < 3600: last_active = "Online now"
        else: last_active = pretty_time_format(last_active, only_most_significant=True)

        return embed.set_footer(text=f"Last active: {last_active}", icon_url=member.display_avatar)

    @commands.slash_command(description='Commands that have to do with handles')
    async def handle(self, inter):
        pass

    @handle.sub_command(description="List server members handle")
    async def list(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        
        user_pairs = users.fetchall()
        users_info: List[tuple[str, User]] = []

        for userid, handle in user_pairs:
            member = inter.guild.get_member(userid)
            if not member: continue

            cfuser = userdat.get(handle=handle)
            users_info.append((member.name, cfuser))

        if not users_info:
            await inter.send(embed=embed_alert(description="No handle set for any member in this server."))
            return
            
        users_info.sort(key=lambda user: user[1].rating, reverse=True)
        fixed = [[str(i+1), x[0], x[1].handle,
                  x[1].ratingrank] for i, x in enumerate(users_info)]

        chunks: List[List[List[str]]] = chunkify(fixed, 15)
        titles = ['#', 'Name', 'Handle', 'Rating']
        pages: List[disnake.Embed] = [
            embed_cheese(description=tableblock(titles, chunk, '><<<'))
            for chunk in chunks
        ]

        await inter.edit_original_message(content="List of server members\' handle")
        await paginate(inter.author, await inter.original_message(), pages, self.bot)

    @handle.sub_command(description="Set a handle for someone")
    @is_owner("**Hint:** Try using </handle identify:1122947470578692126> command instead!")
    async def set(self, inter: disnake.ApplicationCommandInteraction, handle: str, member: disnake.Member = None):
        """
        Link a codeforces account to discord account.

        Parameters
        ----------
        handle: Your Codeforces handle
        """

        await inter.response.defer()

        # fetch user info
        if not member: member = inter.author
        self.check_handle_availability(member.id, handle)
        cfuser, = await cf_api.user.info(handles=[handle], silent=True)

        userdat.set_handle(member.id, cfuser)
        await inter.send(embed = self.profile_embed(member, cfuser))

    @handle.sub_command(description="Identify yourself")
    @user_guard(group = 'handle', msg = 'Identification is already running for you')
    async def identify(self, inter: disnake.ApplicationCommandInteraction, handle: str):
        """
        Parameters
        ----------
        handle: Your Codeforces handle
        """

        await inter.response.defer()
        invoker = inter.author.mention
        self.check_handle_availability(inter.author.id, handle)

        cfuser, = await cf_api.user.info(handles=[handle], silent=True)
        
        problem: Problem = None
        if problems := await find_problem(handle, maxRating=1200):
            problem = problems[0]
        else:
            raise OrdinaryError("Sorry. Could you please try again?")

        embed = embed_cheese(title="Handle Identify",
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
            emoji="⛔", label="Cancel",
            style=disnake.ButtonStyle.red
        )

        @interaction_check(inter, "Hey, don't press this button!")
        async def cancel_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()

            embed.remove_field(2)
            embed.color = disnake.Color.dark_gray()
            embed.add_field("Status", ":no_entry: Cancelled")
            embed.description = "Identification has been cancelled."

            problem_button.disabled = True
            view.clear_items().add_item(problem_button)
            await inter.edit_original_message(embed=embed, view=view)
            
        async def cancelled():
            while not problem_button.disabled:
                await asyncio.sleep(1)

        cancel_button.callback = cancel_callback
        view.add_item(problem_button).add_item(cancel_button)
        await inter.edit_original_message(embed=embed, view=view)

        for _ in range(3):
            cancel_wait = asyncio.create_task(cancelled())
            timer_task = asyncio.create_task(asyncio.sleep(20))

            done, _ = await asyncio.wait([cancel_wait, timer_task], return_when=asyncio.FIRST_COMPLETED)
            if cancel_wait in done: return

            cancel_wait.cancel()
            since = (dt.datetime.now() - dt.timedelta(seconds=60)).timestamp()
            submissions = await cf_api.user.status(handle=handle, count=5, silent=True)
            Submission.filter(submissions, since=since, verdict='COMPILATION_ERROR')
            
            if any(sub.problem.alias == problem.alias for sub in submissions):
                userdat.set_handle(inter.author.id, cfuser)

                embed.remove_field(2)
                embed.color = disnake.Color.green()
                embed.add_field("Status", ":white_check_mark: Success")
                embed.description = f"Handle for {invoker} has been set to `{handle}`!"

                problem_button.disabled = True
                view.clear_items().add_item(problem_button)
                return await inter.edit_original_message(embed=embed, view=view)

        # identification timeout
        embed.remove_field(2)
        embed.color = disnake.Color.dark_gray()
        embed.add_field("Status", ":hourglass: Timeout")
        embed.description = f"Sorry {invoker}, can you try again?"
        await inter.edit_original_message(embed=embed, view=None)

    @handle.sub_command(description = "Remove your handle")
    @handle_check()
    async def remove(self, inter: disnake.ApplicationCommandInteraction, member: disnake.Member = None):
        if member is None or member.id == inter.author.id:
            invoker = inter.author.mention
            userdat.remove_handle(user_id=inter.author.id)
            await inter.send(embed = embed_success(
                description=f'Handle for {invoker} has been removed.'))
        elif await self.bot.is_owner(inter.author):
            if not userdat.get(user_id=member.id): raise NoHandleSet(member)
            userdat.remove_handle(user_id=member.id)
            await inter.send(embed = embed_success(
                description=f'Handle for {member.mention} has been removed.'))
        else:
            await inter.send(embed = embed_alert(
                description="You're not allowed to remove other's handle!"))
    
    @handle.sub_command(description = "Get your handle")
    async def get(self, inter: disnake.ApplicationCommandInteraction, member: disnake.Member = None):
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
        if not cfuser: raise NoHandleSet(member)
        
        # user info fetched into cfuser
        await inter.send(embed = self.profile_embed(member, cfuser))

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Profile(bot))