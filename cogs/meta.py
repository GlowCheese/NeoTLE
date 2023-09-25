import time
import disnake
import logging
import util.database as db

from util.embeds import *
from util.cf_common import *
from util.cache import userdat
from disnake.ext import commands
from util.wrapper import is_admin
from disnake import ApplicationCommandInteraction

logger = logging.getLogger(__name__)    



async def update_members_role(guild: disnake.Guild, members: list[disnake.Member]) -> str:
    rank2role = {role.name: role for role in guild.roles if role.name in ALL_RANKS_NAME}

    for member in members:
        to_remove = [role for role in member.roles if role.name in ALL_RANKS_NAME]
        if to_remove: await member.remove_roles(*to_remove)
        cfuser, = userdat.get(user_id=member.id)
        role = rank2role.get(cfuser.rank.title)
        if role is None: return cfuser.rank.title
        await member.add_roles(role)

    return ""
    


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
    async def tle(self, inter: ApplicationCommandInteraction):
        pass

    @tle.sub_command(description = 'Create Codeforces role for your server')
    @is_admin()
    async def createrole(self, inter: ApplicationCommandInteraction):
        await inter.response.defer()

        try:
            roles = [role.name for role in inter.guild.roles]
            for rank in ALL_RANKS:
                if rank.title in roles: continue
                await inter.guild.create_role(
                    name=rank.title,
                    colour=disnake.Colour(rank.color_embed)
                )
            await inter.send(embed=embed_success("Roles created successfully."))
        except Exception as e:
            embeds = [embed_alert(f"{e}")]
            if isinstance(e, disnake.errors.Forbidden) and e.code == 50013:
                message = "**Hint:** This error usually occurs when:\n" \
                            "- The bot don\'t have `Role Manage` permission, or" \
                            "- A Codeforces rank has a higer role than the bot." \
                            "Please go the Server Settings and check " \
                            "if the conditions are met, then try again."
                embeds.append(disnake.Embed(description=message, color=0xffffff))
            await inter.send(embeds=embeds)

    @tle.sub_command(description='Update roles for Codeforces handles')
    @is_admin()
    async def roleupdate(self, inter: ApplicationCommandInteraction):
        await inter.response.defer()

        members: list[disnake.Member] = [
            member for user_id, handle in db.fetchall_pairs()
            if (member := inter.guild.get_member(user_id)) is not None
        ]

        try:
            missing_role = await update_members_role(inter.guild, members)
            if missing_role:
                embeds: list[disnake.Embed] = []
                embeds.append(embed_alert(f'Role `{missing_role}` is missing in this server.'))
                message = f'**Hint:** Use </tle createrole:1124243514037911633> to create missing roles.'
                embeds.append(disnake.Embed(description=message, color=0xffffff))
                await inter.send(embeds=embeds)
            else:
                await inter.send(embed=embed_success("Roles updated successfully!"))
        except Exception as e:
            embeds = [embed_alert(f"{e}")]
            if isinstance(e, disnake.errors.Forbidden) and e.code == 50013:
                message = "**Hint:** This error usually occurs when:\n" \
                            "- The bot don\'t have `Role Manage` permission, or\n" \
                            "- A Codeforces rank has a higer role than the bot.\n" \
                            "Please go the Server Settings and check " \
                            "if the conditions are met, then try again."
                embeds.append(disnake.Embed(description=message, color=0xffffff))
            await inter.send(embeds=embeds)


    @tle.sub_command(description = 'Is TLE up?')
    async def ping(self, inter: ApplicationCommandInteraction):
        start = time.perf_counter()
        await inter.send(':ping_pong: Pong!')
        end = time.perf_counter()
        duration = (end - start) * 1000
        await inter.edit_original_message(content=f'REST API latency: {int(duration)}ms\nGateway API latency: {int(self.bot.latency * 1000)}ms')

    @tle.sub_command(description = 'This is owner-only command.')
    @commands.is_owner()
    async def say(self, inter: ApplicationCommandInteraction, msg: str):
        await inter.channel.send(msg)
        await inter.send("Sent!", ephemeral = True, delete_after=1)

    @commands.message_command(description = 'This is owner-only command.')
    @commands.is_owner()
    async def reply(self, inter: ApplicationCommandInteraction, message: disnake.Message):
        await inter.response.send_modal(ReplyModal(message))

    @tle.sub_command(description='Print bot guilds')
    @commands.is_owner()
    async def guilds(self, inter: ApplicationCommandInteraction):
        """Replies with info on the bot's guilds"""
        await inter.send(f'I\'m in {len(self.bot.guilds)} server!')

    @tle.sub_command(description='Print bot users')
    @commands.is_owner()
    async def users(self, inter: ApplicationCommandInteraction):
        """Replies with info on the bot's guilds"""
        await inter.send(f'I\'m have {sum(guild.member_count for guild in self.bot.guilds)} users!')

    @tle.sub_command(description='Shutdown TLE')
    @commands.is_owner()
    async def kill(self, inter: ApplicationCommandInteraction):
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
    async def restart(self, inter: ApplicationCommandInteraction):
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
    async def uptime(self, inter: ApplicationCommandInteraction):
        """Replies with how long TLE has been up."""
        await inter.send('TLE has been running for ' + pretty_time_format(time.time() - self.start_time) + '.')

    @tle.sub_command(description='Test')
    async def test(self, inter: ApplicationCommandInteraction):
        embed = disnake.Embed(title = "Rating Changes")
        embed.description = "RR left until rank-up: 29"

        embed.add_field("Query Tag", "dp")
        embed.add_field("AC Streak", "`2` in a row")
        embed.add_field("ΔRR", "`+29`")
        embed.add_field("New RR", "`1500 (+51)`")

        await inter.send(embed=embed)
    


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Meta(bot))