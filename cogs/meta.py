import os
import time
import disnake
import asyncio
import logging
from db import userdb
from util.cachedat import userdat
from util.components import RATED_RANKS, UNRATED_RANK
from util.wrapper import is_admin
from util.errors import OrdinaryError
from util.cf_common import pretty_time_format
from util.embeds import *
from disnake.ext import commands
from disnake import ApplicationCommandInteraction as CommandInteraction

logger = logging.getLogger(__name__)

ALL_RANKS = list(RATED_RANKS) + [UNRATED_RANK]
ALL_RANKS_NAME = [rank.title for rank in RATED_RANKS] + [UNRATED_RANK.title]



async def _reset_roles(guild: disnake.Guild, member: disnake.Member):
    to_remove = [role for role in member.roles if role.name in ALL_RANKS_NAME]
    if to_remove: await member.remove_roles(*to_remove)

    

class ReplyModal(disnake.ui.Modal):
    def __init__(self, message: disnake.Message) -> None:
        components = [
            disnake.ui.TextInput(
                label="Reply",
                custom_id="reply_message",
                placeholder="Write your reply message",
            )
        ]
        self.message = message
        super().__init__(title="Reply", custom_id="reply", components=components)

    async def callback(self, inter: disnake.ModalInteraction) -> None:
        await self.message.reply(inter.text_values['reply_message'])
        await inter.send("Sent!", ephemeral = True, delete_after=1)

class Meta(commands.Cog, description = "Control the bot with cool commands and automations"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.start_time = time.time()

    @commands.slash_command(description='Bot control')
    async def tle(self, inter: CommandInteraction):
        pass

    @tle.sub_command(description = 'Create Codeforces role for your server')
    @is_admin()
    async def createrole(self, inter: CommandInteraction):
        await inter.response.defer()

        try:
            roles = [role.name for role in inter.guild.roles]
            for rank in ALL_RANKS:
                if rank.title in roles: continue
                await inter.guild.create_role(
                    name=rank.title,
                    colour=disnake.Colour(rank.color_embed)
                )
            await inter.edit_original_message(embed=embed_success("Roles created successfully."))
        except Exception as e:
            await inter.edit_original_message(embed=embed_alert(f"Cannot create roles: {e!r}"))

    @tle.sub_command(description='Update roles for Codeforces handles')
    @is_admin()
    async def roleupdate(self, inter: CommandInteraction):
        await inter.response.defer()

        users = userdb.fetchall_user()
        rank2role = {role.name: role for role in inter.guild.roles if role.name in ALL_RANKS_NAME}

        for user_id, handle in users:
            member = inter.guild.get_member(user_id)
            if member is None: continue
            cfuser, = userdat.get(handle=handle)

            assert isinstance(member, disnake.Member)
            _reset_roles(inter.guild, member)
            await member.add_roles(rank2role[cfuser.rank.title])

        await inter.send(embed=embed_success("Roles updated successfully!"))

    @tle.sub_command(description = 'Is TLE up?')
    async def ping(self, inter: CommandInteraction):
        start = time.perf_counter()
        await inter.send(':ping_pong: Pong!')
        end = time.perf_counter()
        duration = (end - start) * 1000
        await inter.edit_original_message(content=f'REST API latency: {int(duration)}ms\nGateway API latency: {int(self.bot.latency * 1000)}ms')

    @tle.sub_command(description = 'This is owner-only command.')
    @commands.is_owner()
    async def say(self, inter: CommandInteraction, msg: str):
        await inter.channel.send(msg)
        await inter.send("Sent!", ephemeral = True, delete_after=1)

    @commands.message_command(description = 'This is owner-only command.')
    @commands.is_owner()
    async def reply(self, inter: CommandInteraction, message: disnake.Message):
        await inter.response.send_modal(ReplyModal(message))

    @tle.sub_command(description='Print bot guilds')
    @commands.is_owner()
    async def guilds(self, inter: CommandInteraction):
        """Replies with info on the bot's guilds"""
        await inter.send(f'I\'m in {len(self.bot.guilds)} server!')

    @tle.sub_command(description='Print bot users')
    @commands.is_owner()
    async def users(self, inter: CommandInteraction):
        """Replies with info on the bot's guilds"""
        await inter.send(f'I\'m have {sum(guild.member_count for guild in self.bot.guilds)} users!')

    @tle.sub_command(description='Shutdown TLE')
    @commands.is_owner()
    async def kill(self, inter: CommandInteraction):
        embed = disnake.Embed(description='eweeeeeeeh', color=0xff8c00)
        embed.set_image(url='https://cdn3.emoji.gg/emojis/8334-cat-cry.png')
        await inter.send(embed=embed)

        print()
        logger.info('************************************************************')
        logger.info(f'***{f"Bot dying...":^{60 - 6}}***')
        logger.info('************************************************************')
        print()
        
        exit()

    @tle.sub_command(description='Restart TLE')
    @commands.is_owner()
    async def restart(self, inter: CommandInteraction):
        embed = disnake.Embed(description='ご主人 様、 さようなら！', color=0xff8c00)
        embed.set_image(url='https://cdn3.emoji.gg/emojis/4745-cat-leave.gif')
        await inter.send(embed=embed)
         
        print()
        logger.info('************************************************************')
        logger.info(f'***{f"Bot restarting...":^{60 - 6}}***')
        logger.info('************************************************************')
        print()

        exit(17)

    @tle.sub_command(description='Prints bot uptime')
    async def uptime(self, inter: CommandInteraction):
        """Replies with how long TLE has been up."""
        await inter.send('TLE has been running for ' + pretty_time_format(time.time() - self.start_time))

    @tle.sub_command(description='Restart TLE')
    @commands.is_owner()
    async def test(self, inter: CommandInteraction):
        await inter.response.defer()
        await inter.edit_original_message(content="Hello World!", view=view)
    


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Meta(bot))