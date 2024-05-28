import disnake

from disnake.ext import commands
from PIL import Image, ImageDraw, ImageFont

import constants

from api import dc_api
import database.duel as duo
from .duel_abc import DuelModeClass

from lv0.graphs_utils import image_to_file
from lv0.common import EM, SlashInteraction

from lv0.embeds_etc import embed_success
from lv0.time_utils import pretty_time_format

from lv1.api_utils import has_submission
from lv1.wrapper import on_button_handler, user_guard


number_emojis = [
    "0️⃣", "1️⃣", "2️⃣", "3️⃣", "4️⃣",
    "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣",
]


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


class TictactoeDuelClass(DuelModeClass):
    def __init__(self):
        self.size = 9
        self.mode = "tictactoe"


    async def make_embed(self, problems: list):
        board = [p["solved"] for p in problems]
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
                    i % 3 * 300 + 75, i // 3 * 300 + 75,
                    i % 3 * 300 + 225, i // 3 * 300 + 225
                ], fill=colo[1], width=10)
                d.line([
                    i % 3 * 300 + 225, i // 3 * 300 + 75,
                    i % 3 * 300 + 75, i // 3 * 300 + 225
                ], fill=colo[1], width=10)
            elif board[i] == 2:
                d.ellipse([
                    i % 3 * 300 + 75, i // 3 * 300 + 75,
                    i % 3 * 300 + 225, i // 3 * 300 + 225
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

        embed = disnake.Embed().set_image(url="attachment://image.png")

        # If the game is ongoing, show the unsolved problems
        if _tictactoe_predict(problems) is None:
            desc = "Solve a problem to make your move!\n"
            for idx, p in enumerate(problems):
                if p['solved'] != 0:
                    continue
                desc += f"{EM}[{idx + 1}](<{p["url"]}>)"
            embed.description = desc

        return {'embeds': [embed], 'file': image}
    

    async def show_status(self, inter: SlashInteraction, room: int, log: dict):
        room = duo.get_room(room)

        try:
            message_id = int(room['message_id'])
            message = await inter.channel.fetch_message(message_id)
            await message.edit(
                "Updating...",
                embed=None, components=None, attachments=None
            )
        except Exception:
            pass

        issue_time = log["issue_time"]
        challenger_handle = await dc_api.handle(log['challenger'])
        challengee_handle = await dc_api.handle(log['challengee'])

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
            message = await inter.followup.send(
                "So far, no update!", wait=True,
                **(await self.make_embed(log['problems'])),
                components=await self.make_buttons(room['id'])
            )
            return duo.set_message_id(room['id'], message.id)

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
        duo.update_problemset(log['challenger'], problems)

        kwargs = await self.make_embed(problems)

        if (result := _tictactoe_predict(problems)) is not None:
            kwargs['embeds'][0].description = "Final result"
            result = ["Draw", "Win", "Loss"][result]
            await self.end(inter, room['id'], log, result)
            await inter.channel.send("Final result", **kwargs)
        else:
            try:
                await message.delete()
            except Exception:
                pass
            kwargs['embeds'] = [embed] + kwargs['embeds']
            message = await inter.followup.send(
                **kwargs,
                components=await self.make_buttons(room['id'])
            )
            duo.set_message_id(room['id'], message.id)


    async def duel_end_listener(self, inter: disnake.MessageInteraction):
        pass

    @commands.Cog.listener("on_button_click")
    @on_button_handler
    @user_guard(group="duel_refresh")
    async def duel_refresh_listener(self, inter: disnake.MessageInteraction):
        if not inter.component.custom_id.startswith(f"duel_refresh_{self.mode}_"):
            return
        
        room_id, log = await super().duel_refresh_listener(inter)
        if room_id is not None:
            await self.show_status(inter, room_id, log)


TictactoeDuel = TictactoeDuelClass()

def setup(bot):
    bot.add_cog(TictactoeDuel)