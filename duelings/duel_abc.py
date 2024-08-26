import time
import disnake
import asyncio
import logging

from disnake import ButtonStyle
from disnake.ext import commands

import database.duel as duo
from api import cf_dat, dc_api

from lv0.error_handler import OrdinaryWarning
from lv0.time_utils import pretty_time_format
from lv0.common import bot, EM, SlashInteraction
from lv0.common import log_error, enhanced_choices
from lv0.embeds_etc import embed_neutral, embed_alert
from lv0.embeds_etc import embed_random, embed_success

from lv1.api_utils import find_problems
from lv1.wrapper import on_button_handler
from lv1.wrapper import user_guard, callback_handler


logger = logging.getLogger(__name__)

def rating_change(player, opponent, verdict, mode):
    actual_outcome = (
        1 if verdict == "Win" else
        0 if verdict == "Loss" else 0.5
    )
    K = 128 if player["total"] < duo.PLACEMENT_DUELS else 32
    if mode == "tictactoe":
        K *= 2
    difference = opponent["elo"] - player["elo"]
    expected_outcome = 1 / (1 + 10**(difference / 400))
    delta = int(K * (actual_outcome - expected_outcome))
    return max(800 - player["elo"], delta)


# ---------------- #
#    Main Class    #
# ---------------- #

class DuelModeClass(commands.Cog):
    def __init__(self):
        self.size = 0
        self.mode = "N/A"
    
    async def prepare(self, handles, avg_rating: int):
        if self.size <= 5:
            args = f"r>={avg_rating} r<={avg_rating + 100}"
        else:
            args = f"r>={avg_rating - 300} r<={avg_rating + 200}"

        for _ in range(3):
            try:
                problems = await find_problems(handles, args)
                break
            except cf_dat.BotUnreadyError:
                await asyncio.sleep(2.5)
        
        problems.sort(key=lambda x: x.rating)
        return enhanced_choices(problems, self.size)


    async def initialize(
        self,
        room: int, message: disnake.Message,
        players: list[int], avg_rating: int,
    ):
        duo.new_log_entry(room, players[0], players[1], self.mode)

        handles = [await dc_api.handle(id) for id in players]
        if avg_rating is None:
            avg_rating = 0
            for player in players:
                avg_rating += duo.fetch(player)['elo']
            avg_rating = max(avg_rating // len(players), 800)

        try:
            # TODO: different sizes for different modes
            problems = await self.prepare(handles, avg_rating)
            assert len(problems) == self.size
            duo.attach_problemset(players[0], problems)

        except Exception as e:
            duo.update_status(players[0], room, "Cancelled")
            desc = (
                f"**⛔{EM}|{EM}**Failed to prepare problems. If the error persists"
                ", please contact the bot owner (@glowcheese) to report the issue!"
            )
            log_error(logger, "Failed to prepare problems!", e)
            await message.edit(embed_alert(description=desc))


    async def start(
        self,
        room: int, message: disnake.Message,
        players: list[int], avg_rating: int,
    ):
        await self.initialize(room, message, players, avg_rating)

        problems = duo.fetch_last_log(players[0])['problems']

        await message.edit(
            ", ".join(f"<@{player}>" for player in players),
            components=await self.make_buttons(room),
            **(await self.make_embed(problems))
        )


    async def make_buttons(self, room: int):
        return disnake.ui.ActionRow(
        ).add_button(
            emoji="🔄",
            style=ButtonStyle.green,
            custom_id=f"duel_refresh_{self.mode}_{room}"
        ).add_button(
            emoji="🤝",
            style=ButtonStyle.gray,
            custom_id=f"duel_end_draw_{room}"
        ).add_button(
            emoji="🏳️",
            style=ButtonStyle.red,
            custom_id=f"duel_end_resign_{room}"
        )
    

    @commands.Cog.listener("on_button_click")
    @on_button_handler
    @user_guard(group="duel_end")
    async def duel_end_listener(self, inter: disnake.MessageInteraction):
        if not inter.component.custom_id.startswith("duel_end_"):
            return
        
        await inter.response.defer()
        
        _, _, button_id, room_id = inter.component.custom_id.split("_")

        room_id = int(room_id)
        room = duo.get_room(room_id)
        
        if inter.author.id not in room['players']:
            raise OrdinaryWarning("You're not a player in this duel!", True, 5.0)
        
        log = duo.fetch_last_log(inter.author.id)
        if log['status'] != "Ongoing":
            raise OrdinaryWarning("This duel has already ended!")

        if button_id == "draw":
            await self.draw(inter, room, inter.author.id, log)

        elif button_id == "resign":
            if inter.author.id == log['challenger']:
                await self.end(inter, room_id, log, "Loss")
            else:
                await self.end(inter, room_id, log, "Win")


    async def duel_refresh_listener(self, inter: disnake.MessageInteraction):
        await inter.response.defer()

        room_id = int(inter.component.custom_id.split("_")[-1])
        room = duo.get_room(room_id)
        
        if inter.author.id not in room['players']:
            raise OrdinaryWarning("You're not a player in this duel!", True, 5.0)
        
        log = duo.fetch_last_log(inter.author.id)
        if log['status'] != "Ongoing":
            raise OrdinaryWarning("This duel has already ended!")

        return room_id, duo.fetch_last_log(inter.user.id)


    @user_guard(group="duel draw", msg="Draw already offered!")
    async def draw(self, inter: SlashInteraction, room: dict, player: int, log: dict):
        accept_button = disnake.ui.Button(
            label="Accept",
            style=ButtonStyle.green
        )
        decline_button = disnake.ui.Button(
            label="Decline",
            style=ButtonStyle.red
        )

        who_tf_pressed_this_button = inter.author.id

        @callback_handler
        async def on_accept(inter: disnake.MessageInteraction):
            await inter.response.defer()

            if inter.author.id == who_tf_pressed_this_button:
                raise OrdinaryWarning("You can't accept your own draw!", True, 5.0)

            if inter.author.id not in room['players']:
                raise OrdinaryWarning("You're not a player in this duel!", True, 5.0)

            desc = "Accepted. The game ends in a draw!"
            await inter.message.edit(
                embed = embed_success(description = desc),
                view = None, delete_after=None
            )
            await self.end(inter, room['id'], log, "Draw")

        @callback_handler
        async def on_decline(inter: disnake.MessageInteraction):
            await inter.response.defer()

            if inter.author.id == who_tf_pressed_this_button:
                return await inter.message.delete()

            if inter.author.id not in room['players']:
                raise OrdinaryWarning("You're not a player in this duel!", True, 5.0)

            desc = "Draw declined. The game keeps going!"
            await inter.message.edit(
                embed = embed_neutral(description = desc),
                view = None, delete_after=None
            )

        accept_button.callback = on_accept
        decline_button.callback = on_decline

        view = disnake.ui.View(
            timeout=60
        ).add_item(accept_button
        ).add_item(decline_button)

        player = await bot.getch_user(player)
        desc = f"{player.mention} has offered a draw!"
        embed = embed_neutral(description=desc)
        await inter.send(embed=embed, view=view, delete_after=60)

        await asyncio.sleep(60)  # user_guard


    async def end(self, inter: SlashInteraction, room: int, log: dict, status: str):
        finish_time = int(time.time())
        duo.update_status(log['challenger'], room, status, finish_time)

        challenger = duo.fetch(log['challenger'])
        challengee = duo.fetch(log['challengee'])

        status2 = duo.opposite_status(status)
        delta1 = rating_change(challenger, challengee, status,  log["mode"])
        delta2 = rating_change(challengee, challenger, status2, log["mode"])
        new_elo1 = challenger["elo"] + delta1
        new_elo2 = challengee["elo"] + delta2
        duo.update_duelist(log['challenger'], delta=delta1, result=status)
        duo.update_duelist(log['challengee'], delta=delta2, result=status2)

        time_spent = finish_time - log['issue_time']
        desc = (
            "<@{0}> has bested <@{1}> in a duel after "
            f"`{pretty_time_format(time_spent, significant=1)}`!"
        )

        challenger_name = await bot.getch_user(log['challenger'])
        challengee_name = await bot.getch_user(log['challengee'])
        challenger_name = "UNKNOWN" if not challenger_name else challenger_name.name
        challengee_name = "UNKNOWN" if not challengee_name else challengee_name.name

        if status == "Win":
            challenger_name += " 👑"
            desc = desc.format(log['challenger'], log['challengee'])
        elif status == "Loss":
            challengee_name += " 👑"
            desc = desc.format(log['challengee'], log['challenger'])
        else:
            desc = "🤝 The duel has ended in a draw!"

        embed = embed_random(
            title="Rating Change", description=desc
        ).add_field(
            challenger_name,
            f"{challenger['elo']} ({delta1:+}) ‎ ⟶ ‎ **{new_elo1}**"
        ).add_field(
            challengee_name,
            f"{challengee['elo']} ({delta2:+}) ‎ ⟶ ‎ **{new_elo2}**"
        )

        try:
            message_id = duo.get_room(room)['message_id']
            await (await inter.channel.fetch_message(message_id)).delete()
        except Exception:
            pass

        await inter.send(embed=embed)


    # @abstractmethod
    async def show_status(self, inter: SlashInteraction, room: int, log: dict):
        pass


    # @abstractmethod
    async def make_embed(self, problems: list):
        pass


def setup(bot):
    bot.add_cog(DuelModeClass())
