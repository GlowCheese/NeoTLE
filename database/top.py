# import disnake

# from disnake.ext import tasks
# from disnake.ext import commands

# from lv0.common import chunkify
# from lv0.embeds_etc import embed_random

# from lv1.paginator import tableblock


# bot: commands.AutoShardedInteractionBot = None


# def setup(bot_):
#     global bot
#     bot = bot_


# class duelist:
#     _data: list[dict] = []
#     leaderboard: list[disnake.Embed] = []

#     @staticmethod
#     def add(userid: int, elo: int, tot: int):
#         data = duelist._data

#         for i in range(len(data)):
#             if data[i]["userid"] != userid:
#                 continue
#             for j in range(i + 1, len(data)):
#                 if data[i]["rank"] != data[j]["rank"]:
#                     data[j]["rank"] -= 1
#             data.pop(i)
#             break
#         data.append({"userid": userid, "elo": elo, "tot": tot})

#         i = len(data) - 1
#         while i > 0 and data[i]["elo"] > data[i - 1]["elo"]:
#             data[i], data[i - 1] = data[i - 1], data[i]
#             data[i]["rank"] += 1
#             i -= 1

#         if i == 0:
#             data[i]["rank"] = 1
#         elif data[i]["elo"] == data[i - 1]["elo"]:
#             data[i]["rank"] = data[i - 1]["rank"]
#         else:
#             data[i]["rank"] = data[i - 1]["rank"] + 1

#         if len(data) == 101:
#             data.pop()

#     @staticmethod
#     def get_rank(userid: int) -> int | None:
#         for x in duelist._data:
#             if x["userid"] == userid:
#                 return x["rank"]
#         return None

#     @staticmethod
#     @tasks.loop(minutes=10)
#     async def self_cache():
#         titles = ["Top", "Elo", "Duelist", "Total"]

#         async def get_user(x):
#             return await bot.getch_user(x["userid"])

#         fixed = [[x["rank"], x["elo"], await get_user(x),
#                   f"{x['tot']} duels won"] for x in duelist._data]

#         leaderboard = duelist.leaderboard = []
#         for chunk in chunkify(fixed, 10):
#             table = tableblock(titles, chunk, "^>^^", ">><<")
#             leaderboard.append(embed_random(description=table))
