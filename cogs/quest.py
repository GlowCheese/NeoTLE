import disnake
import logging

from lv0 import *
from lv1.wrapper import *
import database.quest as qu
from disnake.ext import commands

logger = logging.getLogger(__name__)

L1 = "<:lb2_g:1211156454619484240>"
M1 = "<:l2_g:1211161623776198697>"
R1 = "<:lb3_g:1211161654742487050>"
L2 = "<:lb_g:1211161672551628812>"
M2 = "<:l_g:1211161692809990225>"
R2 = "<:lb4_g:1211161712405905428>"


def make_progress_bar(value: int, goal: int):
    bar = ""
    for i in range(10):
        if i >= value / goal * 10:
            bar += L1 if i == 0 else M1 if i != 9 else R1
        else:
            bar += L2 if i == 0 else M2 if i != 9 else R2
    return bar


class Quest(commands.Cog):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot

    @commands.slash_command(description="Show your quests")
    @qu.is_devor()
    async def quest(self, inter: disnake.ApplicationCommandInteraction,
                    member: disnake.Member = None):
        await inter.response.defer(ephemeral=True)
        if not member: member = inter.author

        name = member.name
        embed = embed_random()
        embed.set_author(name=f"{name}'s Quest Log",
                         icon_url=member.display_avatar)
        if qu.is_bot_fanatic(member.id):
            daily = qu.get_daily(member.id)
            duels = daily["duels"]
            gitguds = daily["gitguds"]
            data = (
                "Duels:\n"
                f"{make_progress_bar(duels, qu.DAILY_DUELS_GOAL)}"
                f" ({duels}/{qu.DAILY_DUELS_GOAL})\n"
                "Gitguds:\n"
                f"{make_progress_bar(gitguds, qu.DAILY_GITGUDS_GOAL)}"
                f" ({gitguds}/{qu.DAILY_GITGUDS_GOAL})\n"
            )
            embed.add_field(name="Daily Quests", value=data, inline=False)
        

        data = ""
        if qu.is_beta_tester(member.id):
            points = qu.get_points(member.id)
            data = (
                "Tester Points:\n"
                f"{make_progress_bar(points, qu.WEEKLY_POINTS_GOAL)}"
                f" ({points}/{qu.WEEKLY_POINTS_GOAL})\n"
            )
        if qu.is_bot_fanatic(member.id):
            phase = qu.get_weekly(member.id)
            duels = phase["duels"]
            gitguds = phase["gitguds"]
            data += (
                "Duels:\n"
                f"{make_progress_bar(duels, qu.WEEKLY_DUELS_GOAL)}"
                f" ({duels}/{qu.WEEKLY_DUELS_GOAL})\n"
                "Gitguds:\n"
                f"{make_progress_bar(gitguds, qu.WEEKLY_GITGUDS_GOAL)}"
                f" ({gitguds}/{qu.WEEKLY_GITGUDS_GOAL})\n"
            )
        embed.add_field(name="Weekly Quests", value=data, inline=False)

        await inter.send(embed=embed, ephemeral=True)

    @commands.slash_command(description="Add Points")
    @is_owner()
    async def add_points(self, inter: disnake.ApplicationCommandInteraction,
                         member: disnake.Member, points: int):
        qu.add_points(member.id, points)
        desc = f"Added {points} points to {member.mention}"
        await inter.send(embed=embed_success(description=desc), ephemeral=True)

    @commands.slash_command(description="Clear Quests")
    @is_owner()
    async def clear_quests(self, inter: disnake.ApplicationCommandInteraction):
        qu.clear()
        await inter.send(embed=embed_success(description="Done!"), ephemeral=True)

    @commands.slash_command(description="Check your credit")
    @qu.is_devor()
    async def check_credit(self, inter: disnake.ApplicationCommandInteraction,
                     member: disnake.Member = None):
        await inter.response.defer(ephemeral=True)
        if not member: member = inter.author
        credit = qu.get_credit(member.id)
        EM = '\N{EN SPACE}'
        desc = f"💰{EM}|{EM}{member.name} currently has **{format(credit, ',')}₫**"
        await inter.send(embed=embed_success(description=desc), ephemeral=True)

    @commands.slash_command(description="Clear Credit")
    @is_owner()
    async def clear_credit(self, inter: disnake.ApplicationCommandInteraction,
                           member: disnake.Member):
        qu.clear_credit(member.id)
        await inter.send(embed=embed_success(description="Done!"), ephemeral=True)


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Quest(bot))