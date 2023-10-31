import time
import disnake
import logging
from disnake.ext import commands

# local import
from util.embeds_etc import *
from util.common_utils import *
from database.base import users
from util.wrapper import is_admin
from database.cache import userdat

logger = logging.getLogger(__name__)    



async def update_members_role(guild: disnake.Guild, members: list[disnake.Member]) -> str:
    rank2role = {role.name: role for role in guild.roles if role.name in ALL_RANKS_TITLE}

    for member in members:
        to_remove = [role for role in member.roles if role.name in ALL_RANKS_TITLE]
        if to_remove: await member.remove_roles(*to_remove)
        cfuser = userdat.get(user_id=member.id)
        role = rank2role.get(cfuser.rank.title)
        if role is None: return cfuser.rank.title
        await member.add_roles(role)

    return ""
    


class ReplyModal(disnake.ui.Modal):
    def __init__(self, msg: disnake.Message) -> None:
        components = [
            disnake.ui.TextInput(
                label="Reply",
                custom_id="reply_message",
                placeholder="Write your reply message",
            )
        ]
        self.msg = msg
        super().__init__(title="Reply", custom_id="reply", components=components)

    async def callback(self, inter: disnake.ModalInteraction) -> None:
        await self.msg.reply(inter.text_values['reply_message'])
        await inter.send("Sent!", ephemeral = True, delete_after=1)



class Meta(commands.Cog, description = "Control the bot with cool commands and automations"):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.start_time = time.time()

    @commands.slash_command(description='Bot control')
    async def tle(self, inter: disnake.ApplicationCommandInteraction):
        pass

    @tle.sub_command(description = 'Create Codeforces role for your server')
    @is_admin()
    async def createrole(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        try:
            roles = [role.name for role in inter.guild.roles]
            for rank in ALL_RANKS:
                if rank.title in roles: continue
                await inter.guild.create_role(
                    name=rank.title,
                    colour=disnake.Colour(rank.color_embed)
                )
            await inter.send(embed=embed_success(description="Roles created successfully."))
        except Exception as e:
            embeds = [embed_alert(description=str(e))]
            if isinstance(e, disnake.errors.Forbidden) and e.code == 50013:
                msg = "**Hint:** This error usually occurs when:\n" \
                      "- The bot don\'t have `Role Manage` permission, or" \
                      "- A Codeforces rank has a higer role than the bot." \
                      "Please go the Server Settings and check " \
                      "if the conditions are met, then try again."
                embeds.append(disnake.Embed(description=msg, color=0xffffff))
            await inter.send(embeds=embeds)

    @tle.sub_command(description='Update roles for Codeforces handles')
    @is_admin()
    async def roleupdate(self, inter: disnake.ApplicationCommandInteraction):
        await inter.response.defer()

        members: list[disnake.Member] = [
            member for user_id, _ in users.fetchall()
            if (member := inter.guild.get_member(user_id)) is not None
        ]

        try:
            missing_role = await update_members_role(inter.guild, members)
            if missing_role:
                embeds: list[disnake.Embed] = []
                embeds.append(embed_alert(description=f'Role `{missing_role}` is missing in this server.'))
                desc = f'**Hint:** Use </tle createrole:1124243514037911633> to create missing roles.'
                embeds.append(disnake.Embed(description=desc, color=0xffffff))
                await inter.send(embeds=embeds)
            else:
                await inter.send(embed=embed_success(description="Roles updated successfully!"))
        except Exception as e:
            embeds = [embed_alert(description=str(e))]
            if isinstance(e, disnake.errors.Forbidden) and e.code == 50013:
                desc = "**Hint:** This error usually occurs when:\n" \
                       "- The bot don\'t have `Role Manage` permission, or\n" \
                       "- A Codeforces rank has a higer role than the bot.\n" \
                       "Please go the Server Settings and check " \
                       "if the conditions are met, then try again."
                embeds.append(disnake.Embed(description=desc, color=0xffffff))
            await inter.send(embeds=embeds)


    @tle.sub_command(description = 'Is TLE up?')
    async def ping(self, inter: disnake.ApplicationCommandInteraction):
        start = time.perf_counter()
        await inter.send(':ping_pong: Pong!')
        end = time.perf_counter()
        duration = (end - start) * 1000
        await inter.edit_original_message(content=f'REST API latency: {int(duration)}ms\nGateway API latency: {int(self.bot.latency * 1000)}ms')

    @tle.sub_command(description = 'This is owner-only command.')
    @commands.is_owner()
    async def say(self, inter: disnake.ApplicationCommandInteraction, msg: str):
        await inter.channel.send(msg)
        await inter.send("Sent!", ephemeral = True, delete_after=1)

    @tle.sub_command(description = 'This is owner-only command.')
    @commands.is_owner()
    async def send(self, inter: disnake.ApplicationCommandInteraction, user_id: str, msg: str):
        user = await self.bot.fetch_user(int(user_id))
        await user.create_dm()
        await user.send(msg)
        await inter.send("Sent!", ephemeral = True, delete_after=1)
        logger.info(f"Message sent to {user.name}: {msg}")

    @commands.message_command(description = 'This is owner-only command.')
    @commands.is_owner()
    async def reply(self, inter: disnake.ApplicationCommandInteraction, msg: disnake.Message):
        await inter.response.send_modal(ReplyModal(msg))

    @tle.sub_command(description='Print bot guilds')
    @commands.is_owner()
    async def guilds(self, inter: disnake.ApplicationCommandInteraction):
        """Replies with info on the bot's guilds"""
        await inter.send(f'I\'m in {len(self.bot.guilds)} server!')

    @tle.sub_command(description='Print bot users')
    @commands.is_owner()
    async def users(self, inter: disnake.ApplicationCommandInteraction):
        """Replies with info on the bot's guilds"""
        await inter.send(f'I\'m have {sum(guild.member_count for guild in self.bot.guilds)} users!')

    @tle.sub_command(description='Shutdown TLE')
    @commands.is_owner()
    async def kill(self, inter: disnake.ApplicationCommandInteraction):
        embed = embed_cheese(description='eweeeeeeeh')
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
    async def restart(self, inter: disnake.ApplicationCommandInteraction):
        embed = embed_cheese(description='ご主人 様、 さようなら！')
        embed.set_image(url='https://cdn3.emoji.gg/emojis/4745-cat-leave.gif')
        await inter.send(embed=embed)
         
        print()
        logger.info('************************************************************')
        logger.info(f'***{f"Bot restarting...":^{60 - 6}}***')
        logger.info('************************************************************')
        print()

        exit(17)

    @tle.sub_command(description='Prints bot uptime')
    async def uptime(self, inter: disnake.ApplicationCommandInteraction):
        """Replies with how long TLE has been up."""
        await inter.send('TLE has been running for ' + pretty_time_format(time.time() - self.start_time) + '.')

    @tle.sub_command(description='Test')
    async def rr(self, inter: disnake.ApplicationCommandInteraction):
        embed = embed_success(title="Free Robux")
        embed.description = "First Person to click this button win"\
                            "\n5000 robux && 1e9 social credits!!!!"

        button = disnake.ui.Button(label=f"Smash Me!", style=disnake.ButtonStyle.green)
        view = disnake.ui.View()

        async def button_callback(message_inter: disnake.MessageInteraction):
            await message_inter.response.defer()
            await message_inter.author.send(content="There is no robux for u, only a cat :< Enjoy ~~")
            await message_inter.author.send(content="https://pbs.twimg.com/media/F7Ts8elWMAANN7J?format=jpg&name=medium")
            button.disabled = True
            button.label = f"{message_inter.author.name} pressed this button 💀"
            view.clear_items().add_item(button)
            await inter.edit_original_message(view=view)
        button.callback = button_callback

        view.add_item(button)
        await inter.send(embed=embed, view=view)
    


def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Meta(bot))