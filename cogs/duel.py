import asyncio
import time
import disnake
import logging

from disnake import ButtonStyle
from disnake.ext import commands

from api import dc_api
from database import top
import database.duel as duo
from duelings import duel_map

from lv0.embeds_etc import embed_cheese
from lv0.time_utils import pretty_time_format
from lv0.error_handler import OrdinaryWarning
from lv0.common import chunkify, SlashInteraction
from lv0.embeds_etc import embed_random, embed_neutral

from lv1.paginator import paginate
from lv1.wrapper import on_button_handler


logger = logging.getLogger(__name__)

async def duel_register(user_id):
    if not duo.has_duelist(user_id):
        cf = await dc_api.info(user_id)
        duo.create_duelist(user_id, max(800, cf.rating))


# ---------------- #
#    Main Class    #
# ---------------- #

class Duel(commands.Cog, description="Duel challenge with your cp-mates!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot


    async def _room_details(self, room_id: int):
        if not (room := duo.get_room(room_id))['owner']:
            desc = "The room is closed as everyone left."
            return embed_neutral(description = desc), None

        embed = embed_cheese(title="Waiting for players...")
        embed.add_field("Player 1 🔒", f"<@{room['owner']}>")

        # TODO: the number of players is not always 2
        for i in range(1, 2):
            embed.add_field(f"Player {i+1}",
                "<a:Loading:1203230894782160936>"
                if i >= len(room['players'])
                else f"<@{room['players'][i]}>"
            )

        # TODO: the number of players is not always 2
        buttons = disnake.ui.ActionRow(
        ).add_button(
            label="Start",
            style=ButtonStyle.green,
            custom_id=f"room_start_{room_id}",
            disabled=len(room['players']) < 2
        ).add_button(
            label="Join",
            style=ButtonStyle.blurple,
            custom_id=f"room_join_{room_id}"
        ).add_button(
            label="Leave",
            style=ButtonStyle.red,
            custom_id=f"room_leave_{room_id}"
        )

        return embed, buttons
    

    @commands.Cog.listener("on_button_click")
    @on_button_handler
    async def room_buttons_listener(self, inter: disnake.MessageInteraction):
        if not inter.component.custom_id.startswith("room_"):
            return
        
        await inter.response.defer()
        _, button_id, room_id = inter.component.custom_id.split("_")

        room_id = int(room_id)
        room = duo.get_room(room_id)
        
        if room['owner'] is None:
            desc = (
                "Room is deactived due to inactivity."
                "Please join another room to play a duel!"
            )
            return await inter.message.edit(
                components=None,
                embed=embed_neutral(description=desc)
            )
        
        if button_id == "join":
            await duel_register(inter.author.id)
            if not duo.join_room(inter.author.id, room_id):
                raise OrdinaryWarning("You have already joined a room!", True)
            embed, components = await self._room_details(room_id)
            await inter.message.edit(embed=embed, components=components)

        elif button_id == "leave":
            if not duo.leave_room(inter.author.id, room_id):
                return
            embed, components = await self._room_details(room_id)
            await inter.message.edit(embed=embed, components=components)

        elif button_id == "start":
            if inter.author.id != room['owner']:
                raise OrdinaryWarning("Only the owner can start!", True)
            desc = "Duel will start in a few seconds. Good luck! 🤞"
            await inter.message.edit(desc, embed=None, components=None)
            duo.set_message_id(room_id, inter.message.id)

            await duel_map[room['mode']].start(
                room_id, inter.message,
                room['players'], room['avg_rating']
            )


    @commands.slash_command(description="General duel command group")
    async def duel(self, inter):
        pass


    @duel.sub_command(description="Start a new duel")
    @commands.bot_has_permissions(view_channel=True, send_messages=True)
    async def play(
        self, inter: SlashInteraction,
        mode: commands.option_enum(duo.GAME_MODES) = "classic",  # type: ignore
        avg_rating: commands.Range[int, 800, 3500] = None
    ):
        await inter.response.defer()
        await duel_register(inter.author.id)

        if mode == "tictactoe":
            desc = "This mode is currently unavailable.\nPlease come back later!"
            return await inter.send(embed=embed_neutral(description=desc))

        if room := duo.in_room(inter.author.id):
            log = duo.fetch_last_log(inter.author.id)
            if log['status'] == "Ongoing":
                await duel_map[mode].show_status(inter, room, log)
                await inter.delete_original_response()
            else:
                raise OrdinaryWarning("You have already joined a room!")
        elif not isinstance(inter.channel, disnake.TextChannel):
            raise OrdinaryWarning("You should start a duel in a text channel!")
        else:
            room = duo.create_room(inter.author.id, mode, avg_rating)
            duo.set_message_id(room, (await inter.original_response()).id)
            embed, components = await self._room_details(room)
            await inter.send(embed=embed, components=components)


    @duel.sub_command(description="Start a duel challenge!")
    async def start(self, inter: SlashInteraction):
        await inter.send(embed=embed_neutral(description=(
            "This command is deprecated.\n"
            "Please use `/duel play` instead!"
        )))
        

    @duel.sub_command(description="Show recent duel history")
    async def recent(self, inter: SlashInteraction, duelist: disnake.User = None):
        """
        Parameters
        ----------
        duelist: Show history of this duelist (default is you)
        """
        await inter.response.defer()

        if not duelist:
            duelist = inter.author
        await duel_register(duelist.id)

        if not (logs := [
            log
            for log in duo.fetch_logs(duelist.id, 75, False)
            if log["status"] != "Cancelled"
        ]):
            raise OrdinaryWarning(f"{duelist.name} hasn't participated in any duel!")

        pages: list[disnake.Embed] = []
        for chunk in chunkify(list(enumerate(logs, 1)), 15):
            desc = ""
            for i, log in chunk:
                opponent = await self.bot.getch_user(log["opponent"])
                opponent = opponent.name if opponent else "[N/A]"

                if log["status"] == "Ongoing":
                    msg = (
                        f"You're having a {log["mode"]}"
                        f" duel with **{opponent}**\n\n"
                    )
                else:
                    msg = f"{i}. (_{log["mode"]}_) "
                    msg += f"**{inter.author.name}** "
                    if log["status"] == "Win":
                        msg += "won "
                    if log["status"] == "Loss":
                        msg += "lost "
                    if log["status"] == "Draw":
                        msg += "drawn "
                    when = pretty_time_format(
                        significant=1,
                        seconds=time.time() - log["issue_time"]
                    )
                    msg += f"against **{opponent}** {when} ago\n"

                desc += msg
            pages.append(embed_random(description=desc))

        await inter.send(f"Showing recent duels of {duelist.mention}:")
        message = await inter.original_response()
        await paginate(inter.author.id, message, pages)


    @duel.sub_command(description="Show duelist profile")
    async def profile(self, inter: SlashInteraction, duelist: disnake.User = None):
        """
        Parameters
        ----------
        duelist: Show profile of this duelist (default is you)
        """
        await inter.response.defer()

        if not duelist:
            duelist = inter.author

        await duel_register(duelist.id)
        cfuser = await dc_api.info(duelist.id)

        info = duo.fetch(duelist.id)
        if info["total"] == 0:
            raise OrdinaryWarning(
                f"{duelist.mention} hasn't played any duel yet!")

        rating = f"**{info["elo"]}**"
        if rating != "**Unrated**":
            rating += f" (max. **{info["max_elo"]}**)"
        win_rate = int(100 * info["wins"] / info["total"])
        streak = f"**{info["streak"]}** wins (best. **{info["best_streak"]}**)"
        last_duel = duo.fetch_last_log(duelist.id)["issue_time"]

        desc = f"Showing duelist profile of [{cfuser.handle}]({cfuser.url})"
        embed = embed_random(description=desc)
        embed.add_field("Duel Rating", f"**{info["elo"]}**")
        embed.add_field("Duels", f"**{info["total"]}** played")
        embed.add_field("Total Wins", f"**{info["wins"]}** wins ({win_rate}%)")
        embed.add_field("Current Streak", streak)
        embed.add_field("Last duel", f"<t:{last_duel}:R>")
        # if rank := top.duelist.get_rank(duelist.id):
        #     embed.add_field("Rank", f"#{rank}")
        embed.set_thumbnail(url=cfuser.avatar)

        await inter.send(embed=embed)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Duel(bot))
