import disnake
from typing import List
from disnake.ext import commands

# local imports
from util import paginator
from util.wrapper import interaction_check

_COGS_NAMES = ["Gitgud", "Meta", "Playground", "Plot", "Profile"]


class Help(commands.Cog):
    def __init__(self, bot: commands.AutoShardedInteractionBot):
        self.bot = bot
        self.color = 0xff8c00 # Cheese's color XD

    @commands.slash_command()
    async def help(self, inter: disnake.ApplicationCommandInteraction,
                   plugin: commands.option_enum(_COGS_NAMES) = None):
        """
        NeoTLE help assistant for Plugins Commands
        
        Parameters
        ----------
        plugin: Name of the plugin to get commands for
        """
        await inter.response.defer()

        if plugin == None:
            cogs = []
            for cog in self.bot.cogs.values():
                if cog.qualified_name in _COGS_NAMES:
                    cogs.append(cog)

            embed = disnake.Embed(color = self.color)
            avatar = self.bot.user.display_avatar.url

            embed.set_author(name = 'TLE Plugins Commands', icon_url = avatar)
            embed.set_thumbnail(url = avatar)
            for name in _COGS_NAMES:
                embed.add_field(name = name, value = f"`/help {name.lower()}`")

            select = disnake.ui.Select()
            for cog in cogs:
                select.add_option(
                    label = cog.qualified_name,
                    description = cog.description
                )

            @interaction_check(inter)
            async def select_callback(_: disnake.MessageInteraction):
                for cog in cogs:
                    if cog.qualified_name == select.values[0]:
                        await self._send_cog_help(inter, cog)
            select.callback = select_callback

            view = disnake.ui.View()
            view.add_item(select)
            await inter.edit_original_message(embed = embed, view = view)
        else:
            for cog in self.bot.cogs.values():
                if cog.qualified_name == plugin:
                    await self._send_cog_help(inter, cog)

    async def _send_cog_help(self, inter: disnake.ApplicationCommandInteraction, cog: commands.Cog):
        cmds = []
        for cmd in cog.get_application_commands():
            try:
                if not await cmd.can_run(inter): continue
                if isinstance(cmd, commands.SubCommand) \
                or isinstance(cmd, commands.InvokableSlashCommand) \
                and all(opt.type != disnake.OptionType.sub_command for opt in cmd.body.options):
                    cmds.append(cmd)
            except commands.CommandError:
                pass

        pages: list[disnake.Embed] = []
        for chunk in paginator.chunkify(cmds, 5):
            desc = cog.description
            for cmd in chunk:
                desc += "\n\n"
                desc += "`/" + cmd.qualified_name
                for opt in cmd.body.options:
                    if opt.required:
                        desc += f" [{opt.name}]"
                    else:
                        desc += f" ({opt.name})"
                desc += "`\n" + cmd.body.description
            embed = disnake.Embed(
                description = desc,
                color = self.color,
                title = cog.qualified_name + " Plugin"
            )
            pages.append(embed)

        await inter.edit_original_message("Please wait...", view=None)
        await paginator.paginate(inter.author, await inter.original_response(), pages, self.bot)
        await inter.edit_original_message(content=None)

def setup(bot: commands.AutoShardedInteractionBot):
    bot.add_cog(Help(bot))