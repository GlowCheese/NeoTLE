import time
import logging
import disnake

from disnake.ext import commands

from api import dc_api
from cfobjs import RANKS, User

from lv0.common import EM, log_error
from lv0.embeds_etc import embed_alert, embed_success
from lv0.embeds_etc import embed_neutral, embed_cheese

from lv1.wrapper import is_administrator, is_owner


logger = logging.getLogger(__name__)
RANKS_TITLE = [rank.title for rank in RANKS]


async def update_members_role(
        guild: disnake.Guild, guild_users: list[tuple[disnake.Member, User]]) -> str:
    rank2role = {
        role.name: role for role in guild.roles if role.name in RANKS_TITLE}

    for member, cfuser in guild_users:
        to_remove = [role for role in member.roles if role.name in RANKS_TITLE]
        if to_remove:
            await member.remove_roles(*to_remove)
        role = rank2role.get(cfuser.rank.title)
        if role is None:
            return cfuser.rank.title
        await member.add_roles(role)

    return ""


class Meta(commands.Cog, description="Bot controller and automations"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.start_time = time.time()

    @commands.slash_command(description='Bot control')
    async def meta(self, inter: disnake.ApplicationCommandInteraction):
        pass

    @meta.sub_command(description='Create Codeforces role for your server')
    @is_administrator
    async def createrole(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        try:
            roles = [role.name for role in inter.guild.roles]
            for rank in reversed(RANKS):
                if rank.title in roles:
                    continue
                await inter.guild.create_role(
                    name=rank.title,
                    colour=disnake.Colour(rank.color_embed)
                )
            desc = f"**ℹ️{EM}|{EM}**Roles created successfully."
            await inter.send(embed=embed_success(description=desc))
        except Exception as e:
            embeds = [embed_alert(description=str(e))]
            await inter.send(embeds=embeds)

    @meta.sub_command(description='Update roles for Codeforces handles')
    @is_administrator
    @commands.bot_has_permissions(manage_roles=True)
    async def roleupdate(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()
        guild_users = await dc_api.from_guild(inter.guild)

        try:
            missing_role = await update_members_role(inter.guild, guild_users)
            if missing_role:
                embeds: list[disnake.Embed] = []
                desc = f"**⚠️{EM}|{EM}**Role `{missing_role}` is missing in this server."
                embeds.append(embed_alert(description=desc))
                desc = f"**ℹ️{EM}|{EM}Hint:** Use `/meta createrole` to create missing roles!"
                embeds.append(embed_neutral(description=desc))
                await inter.send(embeds=embeds, ephemeral=True)
            else:
                desc = f"**ℹ️{EM}|{EM}**Roles updated successfully!"
                await inter.send(embed=embed_success(description=desc))
        except Exception as e:
            log_error(logger, "Exception raised in roleupdate command.", e)
            embeds = [embed_alert(description=f"**⛔{EM}|**{e}")]
            await inter.send(embeds=embeds)

    @meta.sub_command(description='Is NeoTLE up?')
    async def ping(self, inter: disnake.ApplicationCommandInteraction):
        start = time.perf_counter()
        await inter.send(':ping_pong: Pong!')
        end = time.perf_counter()
        duration = (end - start) * 1000
        await inter.edit_original_response(
            f'REST API latency: {int(duration)}ms\n'
            f'Gateway API latency: {int(self.bot.latency * 1000)}ms'
        )

    @meta.sub_command(description='Shutdown NeoTLE')
    @is_owner()
    async def kill(self, inter: disnake.ApplicationCommandInteraction):
        embed = embed_cheese(description='eweeeeeeeh')
        embed.set_image(url='https://cdn3.emoji.gg/emojis/8334-cat-cry.png')
        await inter.send(embed=embed)
        exit()

    @meta.sub_command(description='Restart NeoTLE')
    @is_owner()
    async def restart(self, inter: disnake.ApplicationCommandInteraction):
        embed = embed_cheese(description='ご主人 様、 さようなら！')
        embed.set_image(url='https://cdn3.emoji.gg/emojis/4745-cat-leave.gif')
        await inter.send(embed=embed)
        exit(17)

    @meta.sub_command(description='Prints bot uptime')
    async def uptime(self, inter: disnake.ApplicationCommandInteraction):
        """Replies with how long NeoTLE has been up."""

        await inter.send(f"NeoTLE has been running since <t:{int(self.start_time)}:R>.")


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Meta(bot))
