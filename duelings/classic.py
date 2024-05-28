import disnake

from disnake.ext import commands

import database.duel as duo
from lv0.error_handler import OrdinaryWarning
from .duel_abc import DuelModeClass
from lv0.common import SlashInteraction

from api import cf_dat, dc_api

from lv0.embeds_etc import embed_cheese, embed_neutral

from lv1.api_utils import has_submission
from lv1.wrapper import on_button_handler


class ClassicDuelClass(DuelModeClass):
    def __init__(self):
        self.size = 1
        self.mode = "classic"


    async def start(
        self,
        room: int, message: disnake.Message,
        players: list[int], avg_rating: int | None
    ):
        await self.initialize(message, players, avg_rating)

        problems = duo.fetch_last_log(players[0])['problems']
        embed = await self.make_embed(problems)
        buttons = await self.make_buttons(room)

        await message.edit(
            ", ".join(f"<@{player}>" for player in players),
            embed=embed, components=buttons
        )


    async def make_embed(self, problems: list):
        prob = problems[0]

        embed = embed_cheese(title=prob["name"], url=prob["url"])
        contest, = await cf_dat.contest.info([prob["contestId"]])
        embed.description = contest.name
        return embed.add_field("Rating", f"`{prob["rating"]}`")


    async def show_status(self, inter: SlashInteraction, room: int, log: dict):
        prob_name = log["problems"][0]["name"]

        room = duo.get_room(room)
        try:
            message_id = int(room['message_id'])
            message = await inter.channel.fetch_message(message_id)
            await message.edit("Updating...", embed=None, components=None)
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
            await message.delete()
        elif sub2:
            await self.end(inter, room['id'], log, "Loss")
            await message.delete()
        else:
            await message.edit(
                "None of the players have solved the challenge!",
                components=await self.make_buttons(room['id']),
                embed=await self.make_embed(log['problems']),
            )


    async def duel_end_listener(self, inter: disnake.MessageInteraction):
        pass


    @commands.Cog.listener("on_button_click")
    @on_button_handler
    async def duel_refresh_listener(self, inter: disnake.MessageInteraction):
        if not inter.component.custom_id.startswith("duel_refresh"):
            return
        
        await inter.response.defer()
        
        _, _, room_id = inter.component.custom_id.split("_")

        room_id = int(room_id)
        room = duo.get_room(room_id)
        
        if inter.author.id not in room['players']:
            raise OrdinaryWarning("You're not a player in this duel!")
        
        log = duo.fetch_last_log(inter.author.id)
        if log['status'] != "Ongoing":
            raise OrdinaryWarning("This duel has already ended!")

        log = duo.fetch_last_log(inter.user.id)
        await self.show_status(inter, room_id, log)


ClassicDuel = ClassicDuelClass()

def setup(bot):
    bot.add_cog(ClassicDuel)