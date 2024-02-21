# import disnake

# from lv0 import *
# from database import gitgud
# from disnake.ext import commands
# from database.cache import userdat

# class Top(commands.Cog, description="Show user leaderboards"):
#     def __init__(self, bot: commands.AutoShardedInteractionBot):
#         self.bot = bot

#     @commands.slash_command(description="Top commands group")
#     async def top(self, inter: disnake.ApplicationCommandInteraction):
#         pass

#     @commands.bot_has_permissions(add_reactions=True)
#     @top.sub_command(description="Show top users by rating")
#     async def rating(self, inter: disnake.ApplicationCommandInteraction):
#         await inter.response.defer()

#         users = [
#             (await self.bot.getch_user(userid), cfuser)
#             for userid, cfuser in userdat._users
#         ]

#         users.sort(key=lambda x: x[1].rating, reverse=True)
#         users = users[:100]

#         titles = ["#", "Username", "Handle", "Rating"]
#         fixed = [
#             [str(i+1), user.name, cf.handle, cf.rating]
#             for i, (user, cf) in enumerate(users)
#         ]
#         chunks: list[list[list[str]]] = chunkify(fixed, 10)

#         pages: list[disnake.Embed] = [
#             embed_cheese(description=tableblock(titles, chunk, ">^^^", "><<<"))
#             for chunk in chunks
#         ]
#         await paginate(inter.author, await inter.original_response(), pages, self.bot)
            

#     @commands.bot_has_permissions(add_reactions=True)
#     @top.sub_command(description="Shop top gitgudders")
#     async def gitgudders(self, inter: disnake.ApplicationCommandInteraction):
#         await inter.response.defer()

#         infos = [
#             (await self.bot.getch_user(int(x['userid'])), x['solved'])
#             for x in gitgud.fetchall()
#         ]

#         infos.sort(key=lambda x: x[1], reverse=True)
#         infos = infos[:100]

#         titles = ["#", "Username", "Has solved"]
#         fixed = [
#             [str(i+1), user.name, f"{solved} challenges"]
#             for i, (user, solved) in enumerate(infos)
#         ]
#         chunks: list[list[list[str]]] = chunkify(fixed, 10)

#         pages: list[disnake.Embed] = [
#             embed_cheese(description=tableblock(titles, chunk, ">^^", "><<"))
#             for chunk in chunks
#         ]
#         await paginate(inter.author, await inter.original_response(), pages, self.bot)


# def setup(bot):
#     bot.add_cog(Top(bot))