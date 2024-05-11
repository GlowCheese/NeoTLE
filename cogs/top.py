import disnake

from copy import deepcopy
from disnake.ext import commands

from api import dc_api
from database import top

from lv0.embeds_etc import embed_cheese
from lv0.common import chunkify, SlashInteraction

from lv1.paginator import paginate, tableblock


class Top(commands.Cog, description="Show user leaderboards"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    # @commands.slash_command(description="Top commands group")
    # async def top(self, inter):
    #     pass

    # @top.sub_command(description="Show top users by rating")
    # async def rated(self, inter: SlashInteraction):
    #     await inter.response.defer()

    #     users = [
    #         await dc_api.info(id)
    #         for id in dc_api._data
    #     ]
    #     users.sort(key=lambda x: x.rating, reverse=True)
    #     users = users[:100]

    #     titles = ["#", "Handle", "Rating", "Country"]
    #     fixed = [
    #         [str(i + 1), cf.handle, cf.rating, cf.country]
    #         for i, cf in enumerate(users)
    #     ]
    #     chunks: list[list[list[str]]] = chunkify(fixed, 10)

    #     pages: list[disnake.Embed] = [
    #         embed_cheese(description=tableblock(titles, chunk, ">^^^", "><<<"))
    #         for chunk in chunks
    #     ]
    #     await paginate(inter.author.id, await inter.original_response(), pages)

    # @top.sub_command(description="Show top users by DuelRR")
    # async def duelist(self, inter: SlashInteraction):
    #     await inter.response.defer()
    #     message = await inter.original_message()
    #     embeds = deepcopy(top.duelist.leaderboard)
    #     await paginate(inter.author.id, message, embeds)

    # @top.sub_command(description="Shop top gitgudders")
    # async def gitgudders(self, inter: SlashInteraction):
    #     await inter.response.defer()

    #     infos = [
    #         (await self.bot.getch_user(int(x['userid'])), x['solved'])
    #         for x in gitgud.fetchall()
    #     ]

    #     infos.sort(key=lambda x: x[1], reverse=True)
    #     infos = infos[:100]

    #     titles = ["#", "Username", "Solved"]
    #     fixed = [
    #         [str(i+1), user.name, f"{solved} challenges"]
    #         for i, (user, solved) in enumerate(infos)
    #     ]
    #     chunks: list[list[list[str]]] = chunkify(fixed, 10)

    #     pages: list[disnake.Embed] = [
    #         embed_cheese(description=tableblock(titles, chunk, ">^^", "><<"))
    #         for chunk in chunks
    #     ]
    # await paginate(inter.author, await inter.original_response(), pages,
    # self.bot)


def setup(bot):
    bot.add_cog(Top(bot))
