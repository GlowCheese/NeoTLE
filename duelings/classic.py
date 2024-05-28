import disnake

from disnake.ext import commands

import database.duel as duo
from api import cf_dat, dc_api
from .duel_abc import DuelModeClass

from lv0.common import SlashInteraction
from lv0.embeds_etc import embed_cheese
from lv0.error_handler import OrdinaryWarning

from lv1.api_utils import has_submission
from lv1.wrapper import on_button_handler, user_guard


class ClassicDuelClass(DuelModeClass):
    def __init__(self):
        self.size = 1
        self.mode = "classic"


    async def make_embed(self, problems: list):
        prob = problems[0]

        embed = embed_cheese(title=prob["name"], url=prob["url"])
        contest, = await cf_dat.contest.info([prob["contestId"]])
        embed.description = contest.name
        embed.add_field("Rating", f"`{prob["rating"]}`")

        return {'embed': embed}


    async def show_status(self, inter: SlashInteraction, room: int, log: dict):
        prob_name = log["problems"][0]["name"]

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

        sub1 = await has_submission(
            await dc_api.handle(log['challenger']),
            prob_name, f"df>={log["issue_time"]} +ac"
        )
        sub2 = await has_submission(
            await dc_api.handle(log['challengee']),
            prob_name, f"df>={log["issue_time"]} +ac"
        )

        if sub1 and (not sub2 or sub1.creationTime < sub2.creationTime):
            await self.end(inter, room['id'], log, "Win")
        elif sub2:
            await self.end(inter, room['id'], log, "Loss")
        else:
            try:
                await message.delete()
            except Exception:
                pass
            message = await inter.followup.send(
                "So far, no update!", wait=True,
                **(await self.make_embed(log['problems'])),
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


ClassicDuel = ClassicDuelClass()

def setup(bot):
    bot.add_cog(ClassicDuel)