import os
import time
import disnake
import asyncio
import logging
from util.errors import OrdinaryError
from util.cf_common import pretty_time_format
from util.embeds import *
from disnake.ext import commands
from disnake import ApplicationCommandInteraction as CommandInteraction

logger = logging.getLogger(__name__)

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

    @tle.sub_command(description='Display discord stats')
    async def stats(self, inter: CommandInteraction):
        await inter.response.defer()

        guild = inter.guild
        if guild is None: raise OrdinaryError('No guild found.')

        shard_id = guild.shard_id
        shard = self.bot.get_shard(shard_id)
        if shard is None: raise OrdinaryError('No shard found.')

        shard_ping = shard.latency
        shard_servers = len([guild for guild in self.bot.guilds if guild.shard_id == shard_id])

        dpyVersion = disnake.__version__
        serverCount = len(self.bot.guilds)
        memberCount = len(set(self.bot.get_all_members()))

        embed = disnake.Embed(title=f'{self.bot.user.name} - Stats')

        embed.add_field(name='Disnake.Py Version:', value=dpyVersion)
        embed.add_field(name='Total Guilds:', value=serverCount)
        embed.add_field(name='Total Users:', value=memberCount)
        embed.add_field(name='Shard ID:', value=shard_id)
        embed.add_field(name='Shard Ping:', value=shard_ping)
        embed.add_field(name='Shard Servers:', value=shard_servers)
        embed.add_field(name='Shard Count:', value=self.bot.shard_count)
        
        embed.set_author(name=inter.author.display_name, icon_url=inter.author.display_avatar.url)

        await inter.send(embed=embed)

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
        
    


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Meta(bot))