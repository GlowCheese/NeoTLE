import time
import random
import disnake
import logging
import asyncio
import functools

from disnake import ButtonStyle
from disnake.ext import commands
from PIL import Image, ImageDraw, ImageFont

import constants
from database import top
import database.duel as duo
from api import cf_dat, dc_api

from lv0.common import enhanced_choices
from lv0.graphs_utils import image_to_file
from lv0.time_utils import pretty_time_format
from lv0.embeds_etc import embed_random, embed_neutral
from lv0.error_handler import OrdinaryWarning, OrdinaryError
from lv0.common import EM, log_error, chunkify, SlashInteraction
from lv0.embeds_etc import embed_alert, embed_cheese, embed_success

from lv1.guide import DUEL_GUIDE
from lv1.paginator import paginate
from lv1.api_utils import find_problems, has_submission
from lv1.wrapper import user_guard, callback_handler, interaction_check

logger = logging.getLogger(__name__)


number_emojis = [
    "0️⃣", "1️⃣", "2️⃣", "3️⃣", "4️⃣",
    "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣",
]


def rating_change(player, opponent, verdict, mode):
    actual_outcome = (
        1 if verdict == "Win" else
        0 if verdict == "Loss" else 0.5
    )
    K = 128 if player["total"] < duo.PLACEMENT_DUELS else 32
    if mode == "tictactoe":
        K *= 3
    difference = opponent["elo"] - player["elo"]
    expected_outcome = 1 / (1 + 10**(difference / 400))
    delta = int(K * (actual_outcome - expected_outcome))
    return max(800 - player["elo"], delta)


async def duel_register(user_id):
    if not duo.has_duelist(user_id):
        cf = await dc_api.info(user_id)
        duo.create_duelist(user_id, max(800, cf.rating))


def has_ongoing_duel(fun):
    @functools.wraps(fun)
    async def f(self, inter: SlashInteraction, *args, **kwargs):
        userid = inter.author.id
        desc = f"<@{userid}> doesn't have any ongoing duel!"
        try:
            assert duo.has_duelist(userid)
            log = duo.fetch_last_log(userid)
            assert log and log["status"] == "Ongoing"
        except AssertionError:
            raise OrdinaryWarning(desc)
        await fun(self, inter, *args, **kwargs)
    return f


async def _send_tictactoe_board(user: disnake.User, log: dict):
    board = [p["solved"] for p in log["problems"]]
    font = ImageFont.truetype(constants.CJK_REGULAR, size=150)

    image = Image.new("RGB", (900, 900), color=(255, 255, 255))
    d = ImageDraw.Draw(image)

    for i in range(1, 3):
        d.line([i * 300, 0, i * 300, 900], fill=(0, 0, 0), width=10)
        d.line([0, i * 300, 900, i * 300], fill=(0, 0, 0), width=10)

    colo = {1: (255, 0, 0), 2: (0, 0, 255)}
    for i in range(9):
        if board[i] == 1:
            d.line([
                i % 3 * 300 + 75,
                i // 3 * 300 + 75,
                i % 3 * 300 + 225,
                i // 3 * 300 + 225
            ], fill=colo[1], width=10)
            d.line([
                i % 3 * 300 + 225,
                i // 3 * 300 + 75,
                i % 3 * 300 + 75,
                i // 3 * 300 + 225
            ], fill=colo[1], width=10)
        elif board[i] == 2:
            d.ellipse([
                i % 3 * 300 + 75,
                i // 3 * 300 + 75,
                i % 3 * 300 + 225,
                i // 3 * 300 + 225
            ], outline=colo[2], width=10)
        else:
            d.text([i % 3 * 300 + 150, i // 3 * 300 + 150],
                   str(i + 1), fill=(0, 0, 0), font=font, anchor="mm")

    if board[0] == board[4] == board[8] != 0:  # diagonal
        d.line([50, 50, 850, 850], fill=colo[board[0]], width=10)
    if board[2] == board[4] == board[6] != 0:  # diagonal
        d.line([850, 50, 50, 850], fill=colo[board[2]], width=10)
    for i in range(3):
        if board[i * 3] == board[i * 3 + 1] == board[i * 3 + 2] != 0:
            d.line([50, i * 300 + 150, 850, i * 300 + 150],
                   fill=colo[board[i * 3]], width=10)
        if board[i] == board[i + 3] == board[i + 6] != 0:
            d.line([i * 300 + 150, 50, i * 300 + 150, 850],
                   fill=colo[board[i + 3]], width=10)

    image = image.resize((200, 200), Image.LANCZOS)
    image = image_to_file(image)

    player = "X" if log["challenger"] == user.id else "O"
    embed = disnake.Embed() \
        .set_image(url="attachment://image.png") \
        .set_footer(text=f"You're playing as {player}")

    # If the game is ongoing, show the unsolved problems
    if _tictactoe_predict(log["problems"]) is None:
        desc = "Solve a problem to make your move!\n"
        for idx, p in enumerate(log["problems"]):
            if p["solved"] != 0:
                continue
            desc += f"{EM}[{idx + 1}](<{p["url"]}>)"
        embed.description = desc

    return await user.send(embed=embed, file=image)


def _tictactoe_predict(problems: list[tuple[str, dict]]) -> int | None:
    board = [p["solved"] for p in problems]
    for i in range(3):
        if board[i * 3] == board[i * 3 + 1] == board[i * 3 + 2] != 0:
            return board[i * 3]
        if board[i] == board[i + 3] == board[i + 6] != 0:
            return board[i]
    if board[0] == board[4] == board[8] != 0:
        return board[0]
    if board[2] == board[4] == board[6] != 0:
        return board[2]

    def check_line(a, b, c):
        return all(x in [a, b, c] for x in [1, 2])

    drawable = True
    for i in range(3):
        drawable &= check_line(
            board[i * 3], board[i * 3 + 1], board[i * 3 + 2])
        drawable &= check_line(board[i], board[i + 3], board[i + 6])
    drawable &= check_line(board[0], board[4], board[8])
    drawable &= check_line(board[2], board[4], board[6])

    return 0 if drawable else None


class Duel(commands.Cog, description="Duel challenge with your cp-mates!"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    async def _duel_start(
        self, channel: disnake.TextChannel,
        players: list[int],
        mode: str, avg_rating: int | None
    ):
        # TODO: Refactor this function!
        duo.new_log_entry(players[0], players[1], mode)

        handles = [await dc_api.handle(id) for id in players]
        if avg_rating is None:
            avg_rating = 0
            for player in players:
                avg_rating += duo.fetch(player)['elo']
            avg_rating = max(avg_rating // len(players), 800)

        try:
            # TODO: different sizes for different modes
            size = 1 if mode == "classic" else 9
            if size <= 5:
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

            problems = enhanced_choices(problems, size)
            duo.attach_problemset(players[0].id, problems)

        except Exception as e:
            duo.update_status(players[0].id, "Cancelled")
            desc = (
                f"**⛔{EM}|{EM}**Failed to prepare problems. If the error persists"
                ", please contact the bot owner (@glowcheese) to report the issue!"
            )
            log_error(logger, "Failed to prepare problems!", e)
            await channel.send(OrdinaryError(desc))

        else:
            problems = duo.fetch_last_log(players[0].id)['problems']
            if mode == "classic":
                embed, view = await self._embed_classic(problems)
            if mode == "tictactoe":
                embed, view = await self._embed_tictactoe(problems)
            await channel.send(embed=embed, view=view)
            

    async def _duel_classic(self, challenger: disnake.User,
                            challengee: disnake.User):
        log = duo.fetch_last_log(challenger.id)

        prob = log["problems"][0]
        await challenger.send(f"{challenger.mention}, here's your challenge!")
        await challengee.send(f"{challengee.mention}, here's your challenge!")

        embed = embed_cheese(title=prob["name"], url=prob["url"])
        contest, = await cf_dat.contest.info([prob["contestId"]])
        embed.description = contest.name
        embed.add_field("Rating", f"`{prob["rating"]}`")

        view = disnake.ui.View().add_item(
            disnake.ui.Button(
                url=prob["url"],
                label="Open the challenge!"
            )
        )
        await challenger.send(embed=embed, view=view)
        await challengee.send(embed=embed, view=view)

    async def _duel_tictactoe(
            self, challenger: disnake.User, challengee: disnake.User):
        log = duo.fetch_last_log(challenger.id)

        await challenger.send(f"{challenger.mention}, here's your challenge!")
        await challengee.send(f"{challengee.mention}, here's your challenge!")

        await _send_tictactoe_board(challenger, log)
        await _send_tictactoe_board(challengee, log)

    async def _duel_refresh(self, challenger: disnake.User,
                            challengee: disnake.User):
        mode = duo.fetch_last_log(challenger.id)["mode"]
        if mode == "classic":
            return await self._refresh_classic(challenger, challengee)
        if mode == "tictactoe":
            return await self._refresh_tictactoe(challenger, challengee)

    async def _embed_classic(self, problems: list):
        # TODO: the second returned value is View or Component?
        
        prob = problems[0]

        embed = embed_cheese(title=prob["name"], url=prob["url"])
        contest, = await cf_dat.contest.info([prob["contestId"]])
        embed.description = contest.name
        embed.add_field("Rating", f"`{prob["rating"]}`")

        

        return embed, view
    
    async def _embed_tictactoe(self, problems: list):
        # TODO: implement this function!
    
        return None, None

    async def _show_status(self, inter: SlashInteraction, log: dict):
        if log['mode'] == "classic":
            return await self._show_status_classic(inter, log)
        if log['mode'] == "tictactoe":
            return await self._show_status_tictactoe(inter, log)
        
    async def _show_status_classic(self, inter: SlashInteraction, log: dict):
        prob_name = log["problems"][0]["name"]

        sub1 = await has_submission(
            await dc_api.handle(log['challenger']),
            prob_name, f"df>={log["issue_time"]} +ac"
        )
        sub2 = await has_submission(
            await dc_api.handle(log['challengee']),
            prob_name, f"df>={log["issue_time"]} +ac"
        )

        if sub1 and (not sub2 or sub1.creationTime < sub2.creationTime):
            await self._duel_end(inter, log, "Win")
        elif sub2:
            await self._duel_end(inter, log, "Loss")
        else:
            embed, view = await self._embed_classic(log['problems'])
            await inter.send("None of the players have solved the challenge!")
            try:
                message = await inter.channel.fetch_message(log['message_id'])
                await message.delete()
            except Exception:
                pass
            try:
                message = await inter.channel.send(embed = embed, view = view)
                duo.set_message_id(log['challenger'], message.id)
            except Exception:
                pass

    async def _show_status_tictactoe(self, inter: SlashInteraction, log: dict):
        # TODO: Complete this function.
        
        updates = []
        problems = log["problems"]
        for idx, prob in enumerate(problems):
            if prob["solved"] != 0:
                continue
            sub1 = await has_submission(
                challenger_handle, prob["name"],
                f"df>={log["issue_time"]} +ac"
            )
            sub2 = await has_submission(
                challengee_handle, prob["name"],
                f"df>={log["issue_time"]} +ac"
            )

            if sub1 and (not sub2 or sub1.creationTime < sub2.creationTime):
                updates.append((idx, 1, sub1.creationTime))
            elif sub2:
                updates.append((idx, 2, sub2.creationTime))

        if not updates:
            return False

        desc = ""
        updates.sort(key=lambda x: x[2])
        for idx, player, finish_time in updates:
            problems[idx]["solved"] = player
            duration = finish_time - issue_time
            desc += (
                f"- Problem {number_emojis[idx + 1]} has been solved by "
                f"`{challenger_handle if player == 1 else challengee_handle}`"
                f" after `{pretty_time_format(duration, significant=1)}`!\n"
            )
            if _tictactoe_predict(problems) is not None:
                break
        embed = embed_success(description=desc.rstrip())

        duo.update_problemset(challenger.id, problems)
        await challenger.send(embed=embed)
        await challengee.send(embed=embed)

        await _send_tictactoe_board(challenger, log)
        await _send_tictactoe_board(challengee, log)

        result = _tictactoe_predict(problems)
        if result == 1:
            await self._duel_end(challenger, challengee, "Win")
        elif result == 2:
            await self._duel_end(challenger, challengee, "Loss")
        elif result == 0:
            await self._duel_end(challenger, challengee, "Draw")

    async def _refresh_classic(self, challenger: disnake.User, challengee: disnake.User):
        # TODO: Delete this function!
        log = duo.fetch_last_log(challenger.id)
        prob_name = log["problems"][0]["name"]

        sub1 = await has_submission(
            await dc_api.handle(challenger.id),
            prob_name, f"df>={log["issue_time"]} +ac"
        )
        sub2 = await has_submission(
            await dc_api.handle(challengee.id),
            prob_name, f"df>={log["issue_time"]} +ac"
        )

        if sub1 and (not sub2 or sub1.creationTime < sub2.creationTime):
            await self._duel_end(challenger, challengee, "Win")
            return True
        elif sub2:
            await self._duel_end(challenger, challengee, "Loss")
            return True

        return False

    async def _refresh_tictactoe(self, challenger: disnake.User, challengee: disnake.User):
        # TODO: Delete this function!
        log = duo.fetch_last_log(challenger.id)
        issue_time = log["issue_time"]
        challenger_handle = await dc_api.handle(challenger.id)
        challengee_handle = await dc_api.handle(challengee.id)

        updates = []
        problems = log["problems"]
        for idx, prob in enumerate(problems):
            if prob["solved"] != 0:
                continue
            sub1 = await has_submission(
                challenger_handle, prob["name"],
                f"df>={log["issue_time"]} +ac"
            )
            sub2 = await has_submission(
                challengee_handle, prob["name"],
                f"df>={log["issue_time"]} +ac"
            )

            if sub1 and (not sub2 or sub1.creationTime < sub2.creationTime):
                updates.append((idx, 1, sub1.creationTime))
            elif sub2:
                updates.append((idx, 2, sub2.creationTime))

        if not updates:
            return False

        desc = ""
        updates.sort(key=lambda x: x[2])
        for idx, player, finish_time in updates:
            problems[idx]["solved"] = player
            duration = finish_time - issue_time
            desc += (
                f"- Problem {number_emojis[idx + 1]} has been solved by "
                f"`{challenger_handle if player == 1 else challengee_handle}`"
                f" after `{pretty_time_format(duration, significant=1)}`!\n"
            )
            if _tictactoe_predict(problems) is not None:
                break
        embed = embed_success(description=desc.rstrip())

        duo.update_problemset(challenger.id, problems)
        await challenger.send(embed=embed)
        await challengee.send(embed=embed)

        await _send_tictactoe_board(challenger, log)
        await _send_tictactoe_board(challengee, log)

        result = _tictactoe_predict(problems)
        if result == 1:
            await self._duel_end(challenger, challengee, "Win")
        elif result == 2:
            await self._duel_end(challenger, challengee, "Loss")
        elif result == 0:
            await self._duel_end(challenger, challengee, "Draw")

        return True

    async def _duel_end(self, inter: SlashInteraction, log: dict, status: str):
        # TODO: Refactor this function.
        finish_time = int(time.time())
        duo.update_status(log['challenger'], status, finish_time)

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
        desc = f"<@{0}> has bested <@{1}> in a duel after `{
            pretty_time_format(time_spent, significant=1)
        }`!"

        challenger_name = await self.bot.getch_user(log['challenger'])
        challengee_name = await self.bot.getch_user(log['challengee'])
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

        await inter.send(embed=embed)


    async def _room_details(self, room_id: int):
        room = duo.get_room(room_id)
        if room['owner'] is None:
            return None, None

        embed = embed_cheese(title="Waiting for players...")
        embed.add_field("Host 🔑", f"<@{room['owner']}>")

        # TODO: the number of players is not always 2
        for i in range(1):
            embed.add_field("Player",
                "<a:Loading:1203230894782160936>"
                if i >= len(room['players'])
                else f"<@{room['players'][i]}>"
            )

        # TODO: the number of players is not always 2
        buttons = disnake.ui.ActionRow(
        ).add_button(
            label="Start game",
            style=ButtonStyle.green,
            custom_id=f"start_{room_id}",
            disabled=len(room['players']) < 1
        ).add_button(
            label="Join room",
            style=ButtonStyle.blurple,
            custom_id=f"join_{room_id}"
        ).add_button(
            label="Leave room",
            style=ButtonStyle.red,
            custom_id=f"leave_{room_id}"
        )

        return embed, buttons
    

    @commands.Cog.listener("on_button_click")
    @callback_handler
    async def room_buttons_listener(self, inter: disnake.MessageInteraction):
        button_id, room_id = inter.component.custom_id.split("_")[1]
        room = duo.get_room(int(room_id))
        if room['active'] is False:
            raise OrdinaryError("This room is no longer active!")
        
        if button_id == "join":
            if not duo.join_room(inter.author.id, room_id):
                raise OrdinaryError("You have already joined a room!")
            embed, components = self._room_details(room_id)
            await inter.message.edit(embed=embed, components=components)

        elif button_id == "leave":
            if not duo.leave_room(inter.author.id, room_id):
                return
            embed, components = self._room_details(room_id)
            if not embed:
                await inter.message.delete()
            else:
                await inter.message.edit(embed=embed, components=components)

        else:
            desc = "Duel will start in a few seconds. Good luck! 🤞"
            await inter.message.edit(desc, embed=None, components=None)
            players = [room['owner']] + room['players']
            mode, avg = room['mode'], room['avg_rating']
            await self._duel_start(inter.channel, players, mode, avg)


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
        desc = "This command is under development. Please come back later!"
        return await inter.send(embed = embed_neutral(description = desc))
    
        await inter.response.defer()

        if room := duo.get_room(inter.author.id):
            if log := duo.fetch_last_log(inter.author.id):
                await self._show_status(inter, log)
            else:
                raise OrdinaryWarning("You have already joined a room!")
        elif not isinstance(inter.channel, disnake.TextChannel):
            raise OrdinaryWarning("You should start a duel in a text channel!")
        else:
            room = duo.create_room(inter.author.id, mode, avg_rating)
            embed, components = self._room_details(room)
            await inter.delete_original_response()
            await inter.channel.send(embed=embed, components=components)


    @duel.sub_command(description="Offer a draw to your opponent")
    @commands.bot_has_permissions(view_channel=True, send_messages=True)
    @has_ongoing_duel
    @user_guard(group="duel draw", msg="Draw already offered!")
    async def draw(self, inter: SlashInteraction):
        desc = "This command is under development. Please come back later!"
        return await inter.send(embed = embed_neutral(description = desc))
        
        await inter.response.defer()
        log = duo.fetch_last_log(inter.author.id)

        opponent = await self.bot.getch_user(
            inter.author.id ^ log["challenger"] ^ log["challengee"]
        )

        desc = f"{inter.author.mention} has offered a draw!"
        embed = embed_random(description=desc)
        message = await opponent.send(embed=embed, delete_after=110)

        view = disnake.ui.View(timeout=120)
        accept_button = disnake.ui.Button(
            emoji="✅", label="Accept",
            style=disnake.ButtonStyle.green
        )
        decline_button = disnake.ui.Button(
            emoji="⛔", label="Decline",
            style=disnake.ButtonStyle.red
        )
        log_id = duo.fetch_last_log(inter.author.id)["id"]

        async def on_view_timeout():
            accept_button.disabled = True
        view.on_timeout = on_view_timeout

        @callback_handler
        async def draw_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            log = duo.fetch_last_log(inter.author.id)
            if log["id"] != log_id or log["status"] != "Ongoing":
                raise OrdinaryWarning("This duel has already ended!")

            if button_inter.component.custom_id == accept_button.custom_id:
                desc = "Draw accepted! The match has ended."
                embed = embed_success(description=desc)
                try:
                    await message.edit(embed=embed, view=None)
                    await inter.author.send(embed=embed)
                except BaseException:
                    pass
                await self._duel_end(inter.author, opponent, "Draw")
            else:
                embed = embed_neutral(
                    description=f"**ℹ️{EM}|{EM}**Draw declined!")
                await message.edit(embed=embed, view=None)
                embed.description = f"**ℹ️{EM}|{
                    EM}**Draw declined by your opponent!"
                await inter.author.send(embed=embed)

            accept_button.disabled = True

        accept_button.callback = draw_callback
        decline_button.callback = draw_callback
        view.add_item(accept_button).add_item(decline_button)

        await message.edit(view=view)
        desc = "Draw offer has been sent!"
        await inter.send(embed=embed_random(description=desc))
        while not accept_button.disabled:
            await asyncio.sleep(1)

    @duel.sub_command(description="Resign from the ongoing duel")
    @commands.bot_has_permissions(view_channel=True, send_messages=True)
    @has_ongoing_duel
    @user_guard(group="duel resign", msg="Resignation already offered!")
    async def resign(self, inter: SlashInteraction):
        desc = "This command is under development. Please come back later!"
        return await inter.send(embed = embed_neutral(description = desc))
        
        await inter.response.defer()
        log = duo.fetch_last_log(inter.author.id)

        opponent = await self.bot.getch_user(
            inter.author.id ^ log["challenger"] ^ log["challengee"]
        )

        desc = "Are you sure you want to resign?"
        embed = embed_random(description=desc)
        await inter.send(embed=embed, delete_after=110)

        view = disnake.ui.View(timeout=120)
        confirm_button = disnake.ui.Button(
            emoji="✅", label="Confirm",
            style=disnake.ButtonStyle.green
        )
        cancel_button = disnake.ui.Button(
            emoji="⛔", label="Cancel",
            style=disnake.ButtonStyle.red
        )
        log_id = duo.fetch_last_log(inter.author.id)["id"]

        async def on_view_timeout():
            confirm_button.disabled = True
        view.on_timeout = on_view_timeout

        @callback_handler
        async def resign_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            log = duo.fetch_last_log(inter.author.id)
            if log["id"] != log_id or log["status"] != "Ongoing":
                raise OrdinaryWarning("This duel has already ended!")

            if button_inter.component.custom_id == confirm_button.custom_id:
                desc = "You resigned! The match has ended."
                embed = embed_neutral(description=desc)
                try:
                    await inter.edit_original_response(embed=embed, view=None)
                    embed.description = desc.replace("You", "Your opponent")
                    embed.color = disnake.Color.green()
                    await opponent.send(embed=embed)
                except BaseException:
                    pass
                if inter.author.id == log["challenger"]:
                    await self._duel_end(inter.author, opponent, "Loss")
                else:
                    await self._duel_end(opponent, inter.author, "Win")
            else:
                desc = f"**ℹ️{EM}|{EM}**Resignation cancelled!"
                embed = embed_neutral(description=desc)
                await inter.edit_original_response(embed=embed, view=None)
            confirm_button.disabled = True

        confirm_button.callback = resign_callback
        cancel_button.callback = resign_callback
        view.add_item(confirm_button).add_item(cancel_button)

        await inter.edit_original_response(view=view)
        while not confirm_button.disabled:
            await asyncio.sleep(1)

    @duel.sub_command(description="Refresh ongoing duel status")
    @commands.bot_has_permissions(view_channel=True, send_messages=True)
    @has_ongoing_duel
    async def refresh(self, inter: SlashInteraction):
        desc = "This command is under development. Please come back later!"
        return await inter.send(embed = embed_neutral(description = desc))
        
        await inter.response.defer()
        log = duo.fetch_last_log(inter.author.id)

        if inter.author.id == log["challenger"]:
            opponent = await self.bot.getch_user(log["challengee"])
            has_changed = await self._duel_refresh(inter.author, opponent)
        else:
            opponent = await self.bot.getch_user(log["challenger"])
            has_changed = await self._duel_refresh(opponent, inter.author)

        if has_changed:
            desc = f"**ℹ️{EM}|{EM}**Duel status has been updated!"
            embed = embed_success(description=desc)
        else:
            desc = f"**ℹ️{EM}|{EM}**No change in duel status."
            embed = embed_neutral(description=desc)

        await inter.send(embed=embed, ephemeral=True)

    async def _duel_with_user(
            self, inter: SlashInteraction, mode: str, opponent: disnake.Member):
        duo.new_log_entry(inter.author.id, opponent.id, mode)

        accept_button = disnake.ui.Button(
            emoji="✅", label="Accept",
            style=disnake.ButtonStyle.green
        )
        decline_button = disnake.ui.Button(
            emoji="⛔", label="Decline",
            style=disnake.ButtonStyle.red
        )
        readme_button = disnake.ui.Button(
            label="Read Me!",
            style=disnake.ButtonStyle.gray
        )

        @interaction_check(opponent.id)
        async def accept_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()

            desc = f"**✅{EM}|{EM}**Challenge accepted! Check your DMs."
            await inter.edit_original_response(
                None, view=None,
                embed=embed_success(description=desc)
            )
            accept_button.disabled = True
            await self._duel_start(inter.author, opponent, mode)

        @interaction_check(opponent.id, inter.author.id)
        async def decline_callback(button_inter: disnake.MessageInteraction):
            await button_inter.response.defer()
            duo.update_status(inter.author.id, "Cancelled")

            desc = f"**ℹ️{EM}|{EM}**Challenge declined!"
            await inter.edit_original_response(
                None, view=None,
                embed=embed_neutral(description=desc)
            )
            accept_button.disabled = True

        @callback_handler
        async def readme_callback(button_inter: disnake.MessageInteraction):
            await button_inter.send(embed=DUEL_GUIDE, ephemeral=True)

        accept_button.callback = accept_callback
        decline_button.callback = decline_callback
        readme_button.callback = readme_callback

        view = disnake.ui.View(timeout=None)
        view.add_item(accept_button)
        view.add_item(decline_button)
        view.add_item(readme_button)

        content = f"{inter.author.mention} is challenging" \
            f" {opponent.mention} to a {mode.capitalize()} duel."

        await inter.send(content, view=view)

        for _ in range(600):
            if accept_button.disabled:
                return
            await asyncio.sleep(1)
        else:
            duo.update_status(inter.author.id, "Cancelled")
            await inter.edit_original_response(
                embed=embed_neutral(description=(
                    f"**⚠️{EM}|{EM}**Challenge has been cancelled\n"
                    f"because {opponent.mention} didn't ready in time!"
                )), content=None, view=None
            )

    @duel.sub_command(description="Start a duel challenge!")
    @commands.bot_has_permissions(view_channel=True,
                                  send_messages=True, embed_links=True)
    @user_guard(group="duel start", msg="You've already started a duel!")
    async def start(
        self, inter: SlashInteraction, opponent: disnake.Member,
        mode: commands.option_enum(duo.GAME_MODES) = "classic",  # type: ignore
    ):
        """
        Parameters
        ----------
        opponent: Mention the member you want to challenge.
        mode: Gamemode of the challenge (default is `classic`).
        """

        desc = "This command is under development. Please come back later!"
        return await inter.send(embed = embed_neutral(description = desc))

        await inter.author.create_dm()
        await duel_register(inter.author.id)
        duo.check_available_for_duel(inter.author.id)

        if opponent.id == inter.author.id:
            raise OrdinaryWarning("You can't challenge yourself!")
        else:
            await duel_register(opponent.id)
            await opponent.create_dm()
            duo.check_available_for_duel(inter.author.id)
            await self._duel_with_user(inter, mode, opponent)

    @duel.sub_command(description="Show recent duel history")
    async def recent(self, inter: SlashInteraction, duelist: disnake.User = None):
        desc = "This command is under development. Please come back later!"
        return await inter.send(embed = embed_neutral(description = desc))
        
        await inter.response.defer()

        if not duelist:
            duelist = inter.author
        await duel_register(duelist.id)

        if not (logs := [
            log
            for log in duo.fetch_logs(duelist.id, 75, False)
            if log["status"] not in ["Cancelled", "Pending"]
        ]):
            raise OrdinaryWarning("You don't have any duel history!")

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
        desc = "This command is under development. Please come back later!"
        return await inter.send(embed = embed_neutral(description = desc))
        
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
