import random
import disnake
import logging
import asyncio

from disnake.ext import commands
from datetime import datetime, timedelta

from cfobjs import User
from api import dc_api, cf_dat

from lv0.common import EM, chunkify
from lv0.embeds_etc import embed_success
from lv0.embeds_etc import embed_cheese, embed_alert
from lv0.error_handler import OrdinaryWarning, OrdinaryError

from lv1.paginator import paginate, tableblock
from lv1.wrapper import is_owner, no_dm_channel
from lv1.wrapper import user_guard, interaction_check
from lv1.api_utils import find_problems, has_submission


logger = logging.getLogger(__name__)


class Profile(commands.Cog, description="Handle manage utilities"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    async def _check_handle_availability(self, author_id: int, handle: str):
        userid = await dc_api.id(handle)
        if not userid or userid == author_id:
            return
        raise OrdinaryWarning(f"This handle is already taken by <@{userid}>")

    def _profile_embed(self, user: disnake.User, cf: User) -> disnake.Embed:
        desc = (
            f"Handle for {user.mention} is "
            f"currently set to [{cf.handle}]({cf.url})"
        )

        embed = disnake.Embed(description=desc, color=cf.color)
        embed.add_field("Rating", str(cf.rating))
        embed.add_field("Rank", cf.rank.title)
        if cf.country:
            embed.add_field("Country", cf.country)

        embed.set_thumbnail(cf.avatar)
        return embed.set_footer(
            icon_url=user.display_avatar,
            text=f"Contribution: {cf.contribution:+}"
        )

    @commands.slash_command(description='Commands that have to do with handles')
    async def handle(self, inter):
        pass

    @handle.sub_command(description="Set a handle for someone")
    @is_owner("**Hint:** Try using </handle identify:1122947470578692126> command instead!")
    async def set(self, inter: disnake.ApplicationCommandInteraction,
                  handle: str, user: disnake.User = None):
        """
        Link a codeforces account to discord account.

        Parameters
        ----------
        handle: Your Codeforces handle
        """

        await inter.response.defer()

        # fetch user info
        if not user:
            user = inter.author

        cfuser, = await cf_dat.user.info([handle])
        handle = cfuser.handle
        await self._check_handle_availability(user.id, handle)

        await dc_api.add(user.id, handle)
        await inter.send(embed=self._profile_embed(user, cfuser))

    @handle.sub_command(description="Identify yourself")
    @commands.bot_has_permissions(embed_links=True)
    @user_guard(group="handle",
                msg='Identification is already running for you!')
    async def identify(
            self, inter: disnake.ApplicationCommandInteraction, handle: str):
        """
        Parameters
        ----------
        handle: Your Codeforces handle
        """

        await inter.response.defer()
        invoker = inter.author.mention

        cfuser, = await cf_dat.user.info([handle])
        handle = cfuser.handle
        await self._check_handle_availability(inter.author.id, handle)

        if problems := await find_problems([handle], "r<=1200"):
            problem = random.choice(problems)
        else:
            raise OrdinaryError("Sorry. Could you please try again?")

        embed = embed_cheese(title="Handle Identify",
                             description=f'{invoker}, submit a compile error '
                             f'within 60 seconds to identify your handle.'
                             )

        embed.add_field("Handle", handle)
        embed.add_field("Rank", cfuser.rank.title)
        embed.add_field("Status", "Waiting...")
        embed.set_thumbnail(cfuser.avatar)

        view = disnake.ui.View()
        problem_button = disnake.ui.Button(
            url=problem.url,
            label="Open the problem",
        )
        cancel_button = disnake.ui.Button(
            emoji="⛔", label="Cancel",
            style=disnake.ButtonStyle.red
        )

        @interaction_check(inter.author.id)
        async def cancel_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()

            embed.remove_field(2)
            embed.color = disnake.Color.dark_gray()
            embed.add_field("Status", ":no_entry: Cancelled")
            embed.description = "Identification has been cancelled."

            problem_button.disabled = True
            view.clear_items().add_item(problem_button)
            await inter.edit_original_response(embed=embed, view=view)

        async def cancelled():
            while not problem_button.disabled:
                await asyncio.sleep(1)

        cancel_button.callback = cancel_callback
        view.add_item(problem_button).add_item(cancel_button)
        await inter.send(embed=embed, view=view)

        for _ in range(3):
            cancel_wait = asyncio.create_task(cancelled())
            timer_task = asyncio.create_task(asyncio.sleep(20))

            done, _ = await asyncio.wait([cancel_wait, timer_task], return_when=asyncio.FIRST_COMPLETED)
            if cancel_wait in done:
                return

            cancel_wait.cancel()
            since = (datetime.now() - timedelta(seconds=60)).timestamp()

            if await has_submission(handle, problem.long_name, f"+ce df>={since}"):
                await dc_api.add(inter.author.id, handle)

                embed.remove_field(2)
                embed.color = disnake.Color.green()
                embed.add_field("Status", ":white_check_mark: Success")
                embed.description = f"Handle for {invoker} has been " \
                    f"set to [{handle}]({cfuser.url})!"

                problem_button.disabled = True
                view.clear_items().add_item(problem_button)
                return await inter.edit_original_response(embed=embed, view=view)

        # identification timeout
        embed.remove_field(2)
        embed.color = disnake.Color.dark_gray()
        embed.add_field("Status", ":hourglass: Timeout")
        embed.description = f"Sorry {invoker}, can you try again?"
        await inter.edit_original_response(embed=embed, view=None)

    @handle.sub_command(description="Remove your handle")
    async def remove(
            self, inter: disnake.ApplicationCommandInteraction, user: disnake.User = None):
        """
        Parameters
        ----------
        user: (owner-only option)
        """
        await inter.response.defer()

        user = user or inter.author
        if user.id == inter.author.id or await self.bot.is_owner(inter.author):
            await dc_api.remove(user.id)
            desc = f"**ℹ️{EM}|{EM}**Handle for {user.mention} has been removed."
            await inter.send(embed=embed_success(description=desc))
        else:
            desc = f"**⚠️{EM}|{EM}**You're not allowed to remove other's handle!"
            await inter.send(embed=embed_alert(description=desc))

    @handle.sub_command(description="Get your handle")
    async def get(self, inter: disnake.ApplicationCommandInteraction,
                  user: disnake.User = None):
        """
        Parameters
        ----------
        user: Whose profile do you want to show?
        """

        await inter.response.defer()
        if not user:
            user = inter.author

        cfuser = await dc_api.info(user.id)
        embed = self._profile_embed(user, cfuser)

        await inter.send(embed=embed)

    @handle.sub_command(description="List server members handle")
    @no_dm_channel
    async def list(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        if not (users := await dc_api.from_guild(inter.guild)):
            raise OrdinaryWarning(
                "No handle set for any member in this server."
            )

        users.sort(key=lambda user: user[1].rating, reverse=True)
        users = users[:100]

        titles = ["#", "Username", "Handle", "Rating"]
        fixed = [
            [i + 1, x[0].name, x[1].handle, rating]
            for i, x in enumerate(users)
            for rating in [
                "Unrated" if not x[1].rating else
                f"{x[1].rating} ({x[1].rank.abbr})"
            ]
        ]
        chunks: list[list[list[str]]] = chunkify(fixed, 10)

        pages: list[disnake.Embed] = [
            embed_cheese(description=tableblock(titles, chunk, ">^^^", "><<<"))
            for chunk in chunks
        ]
        await inter.send(content="List of server members' handle")
        await paginate(inter.author.id, await inter.original_response(), pages)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Profile(bot))
